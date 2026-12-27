"""Convert a trusted UN consolidated.xml download to a minimal offline index."""

import json
import re
import sys
import unicodedata
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET


def digest(name):
    norm = unicodedata.normalize("NFKD", name.casefold())
    return sha256("".join(c for c in norm if c.isalnum()).encode()).hexdigest()


def build(path):
    raw = Path(path).read_bytes()
    root = ET.fromstring(raw)
    rows = {}
    entries = root.findall("./ENTITIES/ENTITY") + root.findall(
        "./INDIVIDUALS/INDIVIDUAL"
    )
    for entry in entries:
        if not entry.findtext("REFERENCE_NUMBER"):
            raise ValueError("Missing list reference")
        names = [
            " ".join(
                entry.findtext(k) or ""
                for k in ["FIRST_NAME", "SECOND_NAME", "THIRD_NAME", "FOURTH_NAME"]
            ),
            entry.findtext("NAME_ORIGINAL_SCRIPT"),
        ]
        names.extend(a.text for a in entry.findall(".//ALIAS_NAME"))
        for name in names:
            if name and re.search(r"\w", name):
                rows.setdefault(digest(name), set()).add(
                    entry.findtext("REFERENCE_NUMBER")
                )
    if not entries or not rows:
        raise ValueError("Empty UN list")
    return {
        "as_of": root.get("dateGenerated"),
        "source_sha256": sha256(raw).hexdigest(),
        "entries": len(entries),
        "index": {k: sorted(v) for k, v in rows.items()},
    }


def refresh(source, target):
    data = build(source)
    if not data["as_of"]:
        raise ValueError("Undated UN list")
    staging = target.with_suffix(".pending")
    staging.write_text(json.dumps(data, sort_keys=True, indent=1))
    staging.replace(target)
    print(data["entries"], len(data["index"]))


if __name__ == "__main__":
    refresh(
        sys.argv[1],
        Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).with_name("un.json"),
    )
