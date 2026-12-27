"""Bounded CPU-only loopback test for case/assumption isolation and replay."""

import json
import sys
import urllib.request as web
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from verify_receipt import verify

url = sys.argv[1]
root = Path(__file__).resolve().parents[1] / "materials/evidence"
cases = json.load(web.urlopen(url + "/api/cases", timeout=10))


def request(i):
    case = cases[i % len(cases)]
    price = ["75.36", "75.28", "82.32", "100"][i // len(cases)]
    req = web.Request(
        url + "/api/run",
        json.dumps({"text": case["text"], "price": price, "prior": str(i)}).encode(),
        {"Content-Type": "application/json"},
    )
    with web.urlopen(req, timeout=30) as response:
        assert response.headers["Cache-Control"] == "no-store"
        events = [json.loads(line) for line in response]
    obj = {x["stage"]: x["data"] for x in events}
    assert list(obj) == ["documents", "tariff", "carbon", "policy", "dossier"]
    ref = verify(obj)
    assert obj["dossier"]["receipt"]["settings"] == {
        "price_eur": price,
        "prior_t": str(i),
        "year": 2026,
    }
    return {
        "city": case["city"],
        "settings": obj["dossier"]["receipt"]["settings"],
        "reference": ref,
        "decision": obj["dossier"]["decision"],
    }


n = len(cases) * 4
with ThreadPoolExecutor(6) as pool:
    result = list(pool.map(request, [*range(n), *reversed(range(n))]))
assert result[:n] == list(reversed(result[n:]))
assert len({x["reference"] for x in result}) == n
(root / "concurrency.json").write_text(
    json.dumps(
        {"requests": n * 2, "workers": 6, "pairs": n, "results": result[:n]}, indent=2
    )
)
print(n, "pairs verified")
