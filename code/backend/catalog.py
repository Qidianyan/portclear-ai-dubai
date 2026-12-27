"""Small local neural ranker. Hard evidence gates all calculations."""

import json
import math
import re
import sys
from decimal import Decimal as D
from pathlib import Path

if sys.platform != "emscripten":
    import numpy as np

# CN8 where resolved, otherwise HS6. Training phrases are authored for this corridor.
PRODUCTS = {
    "72091790": "cold rolled steel coil|cold reduced non alloy steel coil|\u51b7\u8f67\u94a2\u5377|high strength cold rolled coil",
    "76042100": "aluminium alloy hollow profiles|hollow extruded aluminum profiles|\u94dd\u5408\u91d1\u7a7a\u5fc3\u578b\u6750|recycled aluminium hollow profile",
    "76042990": "solid aluminium alloy profile|solid aluminum extrusion|\u5b9e\u5fc3\u94dd\u578b\u6750|solid extruded aluminium profiles",
    "72193310": "cold rolled stainless steel sheet|stainless steel strip|\u4e0d\u9508\u94a2\u51b7\u8f67\u677f|stainless sheet 304",
    "850440": "pv inverter|photovoltaic inverter|static converter|solar power inverter|\u5149\u4f0f\u9006\u53d8\u5668",
    "85076000": "lithium ion battery|lithium ion accumulators|li ion batteries|\u9502\u79bb\u5b50\u7535\u6c60",
    "85414300": "photovoltaic modules|solar panels|solar cell modules|\u5149\u4f0f\u7ec4\u4ef6",
    "850152": "multiphase ac motor|three phase induction motor|three phase electric motor|\u4e09\u76f8\u4ea4\u6d41\u7535\u673a",
    "841370": "centrifugal pump|centrifugal water pumps|\u79bb\u5fc3\u6cf5",
}
CODES = list(PRODUCTS)


def tokens(text):
    return set(re.findall(r"[a-z]+|[\u4e00-\u9fff]", text.lower()))


training = [
    (tokens(t), i) for i, v in enumerate(PRODUCTS.values()) for t in v.split("|")
]
vocab = sorted(set.union(*(t for t, i in training)))


def vector(t):
    return np.array([float(w in t) for w in vocab])


def train():
    rng = np.random.default_rng(33)
    x = np.stack([vector(t) for t, i in training])
    y = np.eye(len(CODES))[[i for t, i in training]]
    a = rng.normal(0, 0.18, (len(vocab), 20))
    b = rng.normal(0, 0.18, (20, len(CODES)))
    for _ in range(180):
        h = np.tanh(x @ a)
        p = np.exp(h @ b)
        grad = (p / p.sum(1, keepdims=True) - y) / len(x)
        a -= 0.8 * x.T @ ((grad @ b.T) * (1 - h * h))
        b -= 0.8 * h.T @ grad
    return a, b


if sys.platform == "emscripten":
    A, B = json.loads(Path(__file__).with_name("weights.json").read_text())
else:
    A, B = train()


def rank(t):
    if sys.platform == "emscripten":
        selected = [row for word, row in zip(vocab, A, strict=True) if word in t]
        hidden = [math.tanh(sum(row[i] for row in selected)) for i in range(20)]
        logits = [
            math.exp(sum(x * y for x, y in zip(hidden, col, strict=True)))
            for col in zip(*B, strict=True)
        ]
        best = max(range(len(logits)), key=logits.__getitem__)
        return best, round(logits[best] / sum(logits), 4)
    p = np.exp(np.tanh(vector(t) @ A) @ B)
    best = int(p.argmax())
    return best, round(float(p[best] / p.sum()), 4)


def classify(description, declared):
    t = tokens(description)
    best, score = rank(t)
    candidate = CODES[best] if score >= 0.50 else None
    subject = re.split(r"\s+for\s+", description, maxsplit=1, flags=re.IGNORECASE)[0]
    if candidate and (
        any(not re.search(rx, subject, re.IGNORECASE) for rx in ANCHORS[candidate])
        or re.search(
            r"\b(?:scrap|parts?|seals?|spares?|repair|chairs?|doors?|wheels?|bolts?|used for|"
            r"accessor(?:y|ies)|mounting|brackets?|clamps?|fasteners?|frames?|kits?|brush(?:es)?|"
            r"housing|casings?|cleaning|packaging|containers?|chargers?|pump motors?|bearings?)\b|"
            r"\u914d\u4ef6|\u9644\u4ef6|\u5916\u58f3|\u652f\u67b6|\u5e9f\u6599|\u5305\u88c5|\u5907\u4ef6|\u96f6\u4ef6",
            subject,
            re.IGNORECASE,
        )
    ):
        candidate = None
    options = [k for k in CODES if declared and k.startswith(declared)]
    # A suggestion can never fill in an absent code or missing CN digits.
    code = declared if options else None
    concerns = technical_conflicts(description, code)
    conflict = bool(concerns or (declared and candidate and candidate not in options))
    return {
        "hs6": code[:6] if code else None,
        "cn8": code if code and len(code) == 8 else None,
        "suggested": candidate,
        "rank_score": score,
        "declared": declared,
        "disagreement": conflict,
        "technical_conflicts": concerns,
        "branches": options,
        "match": PRODUCTS[code].split("|")[0] if code in PRODUCTS else None,
    }


def technical_conflicts(description, code):
    """Only explicit mm dimensions and percent Ni. Silence cannot prove conformity."""
    problems = []
    text = description.lower()
    if code in ("76042100", "76042990"):
        incompatible = "solid" if code == "76042100" else "hollow"
        if incompatible in tokens(text) or re.search(
            r"\b(?:non[- ]alloy|unalloyed)\b", text
        ):
            problems.append("Check alloy and profile geometry")
    if code not in ("72091790", "72193310"):
        return problems
    for match in re.finditer(
        r"(\d+(?:\.\d+)?)\s*(?:mm\s*)?[×x]\s*(\d+(?:\.\d+)?)\s*mm\b", text
    ):
        thickness, width = sorted(D(x) for x in match.groups())
        if width < 600 or not (
            D(".5") <= thickness <= 1 if code == "72091790" else 1 < thickness < 3
        ):
            problems.append("Width or thickness outside CN line")
    for name, value in re.findall(
        r"\b(width|thickness)\s*[:=]?\s*(\d+(?:\.\d+)?)\s*mm", text
    ):
        x = D(value)
        if (name == "width" and x < 600) or (
            name == "thickness"
            and not (D(".5") <= x <= 1 if code == "72091790" else 1 < x < 3)
        ):
            problems.append("Declared dimension outside CN line")
    if code == "72193310":
        nickel = re.search(r"\b(?:ni|nickel)\s*[:=]?\s*(\d+(?:\.\d+)?)\s*%", text)
        if nickel and D(nickel[1]) < D("2.5"):
            problems.append("Nickel below 2.5%")
    return problems


# The neural ranker sees a small vocabulary. Require defining terms as well.
ANCHORS = {
    "72091790": (r"steel|\u94a2", r"cold|\u51b7\u8f67", r"coil|\u5377"),
    "72193310": (r"stainless|\u4e0d\u9508\u94a2", r"sheet|strip|\u677f|\u5e26"),
    "76042100": (r"alumin[i]?um|\u94dd", r"hollow|\u7a7a\u5fc3", r"profile|extrusion|\u578b\u6750"),
    "76042990": (r"alumin[i]?um|\u94dd", r"solid|\u5b9e\u5fc3", r"profile|extrusion|\u578b\u6750"),
    "850440": (r"inverter|converter|\u9006\u53d8\u5668",),
    "85076000": (r"lithium|\bli\b|\u9502", r"batter|accumulator|\u7535\u6c60"),
    "85414300": (r"solar|photovoltaic|\u5149\u4f0f", r"module|panel|\u7ec4\u4ef6"),
    "850152": (r"motor|\u7535\u673a", r"phase|\u4e09\u76f8"),
    "841370": (r"centrifugal|\u79bb\u5fc3", r"pump|\u6cf5"),
}
