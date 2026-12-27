"""Authored regression examples only. Never consulted by the decision engine."""

import json
from pathlib import Path

ROOT = Path(__file__).with_name("examples")
CASES = [
    (item["city"], item["title"], item["port"], (ROOT / item["file"]).read_text())
    for item in json.loads((ROOT / "manifest.json").read_text())
]
