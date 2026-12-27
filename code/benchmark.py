import json
import statistics as stat
import sys
import time
import urllib.request as net
from pathlib import Path

host = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8430") + "/api/"
cases = json.load(net.urlopen(host + "cases"))
net.urlopen(
    net.Request(
        host + "run",
        json.dumps({"text": cases[0]["text"]}).encode(),
        {"content-type": "application/json"},
    )
).read()
records = []
for i in range(24):
    case = cases[i % len(cases)]
    req = net.Request(
        host + "run",
        json.dumps({"text": case["text"]}).encode(),
        {"content-type": "application/json"},
    )
    start = time.perf_counter_ns()
    with net.urlopen(req) as f:
        rows = [json.loads(b) for b in f]
    duration = (time.perf_counter_ns() - start) / 1e6
    assert len(rows) == 5
    d, h, c, g, r = [a["data"] for a in rows]
    records.append(
        {
            "city": case["city"],
            "reference": r["reference"],
            "stages_ms": [a["ms"] for a in rows],
            "compute_ms": round(sum(a["ms"] for a in rows), 6),
            "http_ms": round(duration, 6),
            "risk": g["score"],
            "cbam_eur": c["cost"],
            "mainland_usd": h["mainland"],
        }
    )
    time.sleep(0.08)


def summary(key):
    a = sorted(x[key] for x in records)
    return {
        "median": round(stat.median(a), 3),
        "p95_nearest_rank": round(a[22], 3),
        "max": round(a[-1], 3),
    }


s = {k: summary(k) for k in ["compute_ms", "http_ms"]}
print(s)
print(records[:4])
(Path(__file__).resolve().parents[1] / "materials/evidence/local_runs.json").write_text(
    json.dumps(
        {
            "method": "24 serial loopback POST requests, warm single worker, four cycles through six short synthetic texts. HTTP includes client decoding. Excludes rendering and PDF parsing.",
            "summary": s,
            "runs": records,
        },
        indent=2,
    )
)
