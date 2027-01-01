#!/usr/bin/env python3
"""Regression checks for explicit same-item verified sell-price provenance."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from margin import has_verified_sell
from check_privacy import KEY_PATTERNS, scan


def check(condition, message):
    if not condition:
        raise AssertionError(message)


data = json.loads((ROOT / "data/candidates.json").read_text(encoding="utf-8"))
rows = data["candidates"]
check(len(rows) == 100, "candidate count changed")
required = {
    "verified_sell",
    "verified_sell_marketplace",
    "verified_sell_source_url",
    "verified_sell_same_item",
    "verified_sell_checked_at",
}
check(all(required <= row.keys() for row in rows), "candidate missing explicit price-provenance fields")
check(all(row["status"] == "UNVERIFIED" for row in rows), "candidate without evidence is not pending")
check(all(row.get("sell") is None for row in rows), "legacy unverified sell price remains")
check(all(row["verified_sell"] is None for row in rows), "unverified candidate has a verified price")
check(all(row["verified_sell_same_item"] is False for row in rows), "unverified candidate marked as same item")

js = (ROOT / "app/data/candidates.js").read_text(encoding="utf-8")
prefix = "window.APP_CANDIDATES = window.SOURCING_CANDIDATES = "
check(js.startswith(prefix), "candidate JS wrapper changed unexpectedly")
js_data = json.loads(js[len(prefix):].rstrip().removesuffix(";"))
check(js_data == data, "JSON and app JS candidate data are not identical")

# Public Domeggook thumbnail paths contain opaque image IDs, not secrets. Only the
# validated thumb field/domain is exempt from the generic-random-string detector.
opaque = "A" * 32
safe_thumb = f'"thumb":"https://cdn1.domeggook.com/upload/item/{opaque}"'
check(not scan("thumb", safe_thumb, KEY_PATTERNS, keys_only=True), "validated public thumbnail was treated as a key")
check(scan("text", "opaque " + opaque, KEY_PATTERNS, keys_only=True), "generic random-string detection was weakened")

valid = {
    "verified_sell": 30000,
    "verified_sell_marketplace": "naver_shopping",
    "verified_sell_source_url": "https://search.shopping.naver.com/catalog/123",
    "verified_sell_same_item": True,
    "verified_sell_checked_at": "2027-01-01T20:00:00+09:00",
}
check(has_verified_sell(valid), "complete, timestamped Naver same-item evidence rejected")
coupang = dict(valid, verified_sell_marketplace="coupang", verified_sell_source_url="https://www.coupang.com/vp/products/123")
check(has_verified_sell(coupang), "complete, timestamped Coupang same-item evidence rejected")
for label, patch in [
    ("legacy price only", {"sell": 30000, "verified_sell": None, "verified_sell_marketplace": None, "verified_sell_source_url": None, "verified_sell_same_item": False, "verified_sell_checked_at": None}),
    ("missing source", {"verified_sell_source_url": None}),
    ("unapproved host", {"verified_sell_source_url": "https://example.com/item/1"}),
    ("wrong marketplace host", {"verified_sell_marketplace": "naver_shopping", "verified_sell_source_url": "https://www.coupang.com/vp/products/1"}),
    ("same-item not confirmed", {"verified_sell_same_item": False}),
    ("missing timestamp", {"verified_sell_checked_at": None}),
    ("timezone missing", {"verified_sell_checked_at": "2027-01-01T20:00:00"}),
    ("fractional KRW", {"verified_sell": 30000.5}),
]:
    candidate = dict(valid)
    candidate.update(patch)
    check(not has_verified_sell(candidate), f"invalid evidence accepted: {label}")

workflow = (ROOT / ".github/workflows/domeggook-sync.yml").read_text(encoding="utf-8")
for field in required:
    check(field in workflow, f"collector does not preserve {field}")
check("row[\"status\"] = \"UNVERIFIED\"" in workflow, "collector does not keep unsupported rows pending")
readme = (ROOT / "README.md").read_text(encoding="utf-8")
for field in required:
    check(field in readme, f"README does not document {field}")

print("PASS verified-sell schema, provenance gate, collector defaults, and JSON/JS parity")
