"""Conservative recovery for horizontal, marked, searchable bilingual PDF pages."""

import re
import unicodedata

from pypdf._cmap import get_encoding


def runs(page):
    fonts = {
        k: get_encoding(v.get_object()) for k, v in page["/Resources"]["/Font"].items()
    }
    stack = []
    items = []
    reverse = False
    started = False
    for a, op in page.get_contents().operations:
        if op in {b"Do", b"TJ", b"'", b'"', b"T*", b"TD", b"Tr", b"INLINE IMAGE"} or (
            op == b"cm" and started
        ):
            raise ValueError("Unsupported PDF text geometry")
        if op == b"cm" and (a[1] != 0 or a[2] != 0 or a[0] <= 0):
            raise ValueError("Skewed or mirrored page")
        if op == b"BT":
            started = True
            text = []
            x = y = None
        elif op == b"Tf":
            font, size = a
            if not 4 <= size <= 100:
                raise ValueError("Unsupported font scale")
        elif op == b"Tm":
            if x is not None or list(a[:4]) != [1, 0, 0, -1]:
                raise ValueError("Rotated or repositioned text")
            x, y = float(a[4]), float(a[5])
        elif op == b"Td":
            if a[1] != 0 or a[0] < 0:
                raise ValueError("Unsupported text movement")
            if not text:
                x += float(a[0])
        elif op in (b"BDC", b"BMC"):
            stack.append((a[0], a[1].get("/ActualText") if len(a) > 1 else None))
            if a[0] == "/ReversedChars":
                reverse = True
        elif op == b"EMC":
            stack.pop()
        elif op == b"Tj":
            enc, m = fonts[font]
            raw = bytes(a[0].original_bytes)
            coded = (
                raw.decode(enc)
                if isinstance(enc, str)
                else "".join(enc[n] for n in raw)
            )
            seq = [m[c] for c in coded]
            if stack and stack[-1][1] is not None:
                if re.search(r"[0-9\u0660-\u0669\u06f0-\u06f9]", str(stack[-1][1]) + "".join(seq)) and str(
                    stack[-1][1]
                ) != "".join(seq):
                    raise ValueError("Conflicting digit mapping")
                seq = [str(stack[-1][1])]
            text.extend(seq)
        elif op == b"ET":
            if reverse:
                if any(re.search(r"\d", token) for token in text):
                    raise ValueError("Number inside reversed glyph run")
                text.reverse()
            elif re.search(r"[\u0620-\u064a\ufb50-\ufdff\ufe70-\ufefc]", "".join(text)):
                raise ValueError("Unmarked Arabic run")
            items.append((y, x, reverse, unicodedata.normalize("NFKC", "".join(text))))
            reverse = False
    if stack or not any(r for _, _, r, _ in items):
        raise ValueError("Unmarked RTL")
    return items


def logical(parts):
    out = []
    parts = list(parts)
    # A contiguous RTL block can span two labelled fields. Preserve the
    # order within each run, including Arabic decimal and grouping marks.
    i = 0
    while i + 2 < len(parts):
        token = parts[i][3].strip()
        if (
            parts[i][2]
            and token.startswith(("|", ";"))
            and re.fullmatch(r"[\d.,\u066b\u066c]+", parts[i + 1][3])
            and parts[i + 2][2]
            and parts[i + 2][3].strip().endswith((":", "="))
        ):
            start = i
            if token.endswith((":", "=")):
                if not i or not re.fullmatch(r"[\d.,\u066b\u066c]+", parts[i - 1][3]):
                    raise ValueError("Unbound number")
                start = i - 1
            combined = " ".join(v[3].strip() for v in reversed(parts[start : i + 3]))
            parts[start : i + 3] = [(0, 0, False, combined)]
        i += 1
    # A marked span may cover the field delimiter. Reverse the surrounding
    # value runs as units, retaining the order of digits within each run.
    for i, (_, _, rtl, t) in enumerate(parts):
        if not rtl:
            continue
        j = i - 2 if i and parts[i - 1][3].strip() in (":", "=") else i - 1
        if t.strip().startswith((";", "|")):
            if (
                j < 0
                or i + 1 >= len(parts)
                or not all(re.fullmatch(r"[\d.,\u066b\u066c]+", parts[n][3]) for n in (j, i + 1))
            ):
                raise ValueError("Ambiguous numeric pair")
            parts[j], parts[i + 1] = parts[i + 1], parts[j]
        if (
            i >= 2
            and parts[i - 1][3].strip() in (";", "|")
            and parts[i - 2][2]
            and not re.search("[:=]", parts[i - 2][3])
            and re.search("[:=]", t)
        ):
            parts[i], parts[i - 2] = parts[i - 2], parts[i]
    for _, _, rtl, t in parts:
        if rtl:
            label = t.strip()
            sep = ""
            if label.endswith((":", "=")):
                sep = label[-1]
                label = label[:-1].strip()
            elif out and out[-1].strip() in (":", "="):
                sep = out.pop().strip()
            if label.startswith((";", "|")):
                out.append(label + sep)
            elif sep and out and re.fullmatch(r"[\d.,\u066b\u066c]+", out[-1].strip()):
                value = out.pop()
                while (
                    len(out) >= 2 and not out[-1].strip() and out[-2].strip().isdigit()
                ):
                    value += out.pop() + out.pop()
                out.append(label + sep + " " + value)
            elif sep and out and re.search(r"[\u0620-\u064a]", out[-1]):
                value = out.pop()
                if (
                    len(out) >= 2
                    and out[-1].strip() in ("|", ";")
                    and re.search(r"[\u0620-\u064a]", out[-2])
                ):
                    value += out.pop() + out.pop()
                out.append(label + sep + " " + value)
            else:
                out.append(label + sep)
        else:
            out.append(t)
    line = " ".join(out).strip()
    return re.sub(r"(\u0627\u0644\u062f\u0631\u062c\u0629\s*[:=]\s*\d+) ([A-Za-z])(?=\b)", r"\1\2", line)


def recover(page):
    rows = []
    if page.rotation or page.get("/Annots"):
        raise ValueError("Rotated page or annotation")
    for a in sorted(runs(page)):
        if not rows or abs(rows[-1][0][0] - a[0]) > 1.5:
            rows.append([])
        if len(rows) > 1 and a[0] - rows[-2][0][0] < 5:
            raise ValueError("Overlapping lines")
        rows[-1].append(a)
    # Fully RTL forms put the document title at the right edge. A marked
    # label must anchor every Arabic row. LTR identifiers stay atomic.
    for row in rows:
        row.sort(key=lambda a: a[1])
    title = rows[0][-1]
    right_to_left = (
        len(rows[0]) > 1
        and title[2]
        and re.match(
            r"^(\u0641\u0627\u062a\u0648\u0631\u0629 \u062a\u062c\u0627\u0631\u064a\u0629|\u0642\u0627\u0626\u0645\u0629 \u0627\u0644\u062a\u0639\u0628\u0626\u0629|\u0634\u0647\u0627\u062f\u0629 \u0627\u0644\u0645\u0635\u0646\u0639)\s*[/#-]", title[3].strip()
        )
    )
    result = []
    for row in rows:
        if len(row) != len({a[1] for a in row}):
            raise ValueError("Overprinted text")
        if right_to_left and any(a[2] for a in row):
            if not row[-1][2] or not re.search(r"[:=/#-]\s*$", row[-1][3]):
                raise ValueError("Uncertain RTL label position")
            line = " ".join(a[3].strip() for a in reversed(row) if a[3].strip())
        else:
            line = logical(row)
        if re.search(r"[\u202a-\u202e\u2066-\u2069\ufffd]", line):
            raise ValueError("Ambiguous direction")
        result.append(line)
    return "\n".join(result)
