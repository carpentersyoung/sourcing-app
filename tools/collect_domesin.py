#!/usr/bin/env python3
"""Read-only DoMeSin seller product-list collector.

The live API path is deliberately opt-in. It reads the API key only from the
DOMESIN_API_KEY environment variable and never prints or persists it. This
module uses only the seller item-list endpoint, not detail or write APIs.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
API_URL = "https://data.domesin.com/API/v13/item_list.php"
KEY_ENV = "DOMESIN_API_KEY"
MID_ENV = "DOMESIN_M_ID"
MAX_PER_SOURCE = 100
MAX_PER_SPACE = 7
MAX_TOTAL = 300
MAX_PAGES = 1
ROWS_PER_PAGE = 500
PAUSE_SECONDS = 0.5
IMAGE_HOSTS = {"img.domesin.com"}


class SafeError(Exception):
    """An error whose message is safe to print."""


def now_kst() -> dt.datetime:
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=9)))


def parse_date(value: str) -> str:
    try:
        parsed = dt.date.fromisoformat(value)
    except (TypeError, ValueError):
        raise SafeError("start_date_invalid") from None
    if parsed.isoformat() != value:
        raise SafeError("start_date_invalid")
    return value


def clean_text(value: Any, limit: int = 250) -> str:
    text = re.sub(r"[\x00-\x1f\x7f]", " ", str(value or ""))
    return re.sub(r"\s+", " ", text).strip()[:limit]


def int_or_none(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value >= 0 else None
    if isinstance(value, float):
        return int(value) if value >= 0 and value.is_integer() else None
    text = str(value).strip().replace(",", "")
    return int(text) if re.fullmatch(r"\d+", text) else None


def valid_thumb(value: Any) -> bool:
    from urllib.parse import urlparse
    try:
        p = urlparse(str(value or ""))
        return (p.scheme == "https" and (p.hostname or "").lower() in IMAGE_HOSTS
                and p.username is None and p.password is None and p.port in (None, 443))
    except ValueError:
        return False


def product_url(product_code: str) -> str:
    query = urlencode({"qtype": "total", "q": product_code})
    return "https://www.domesin.com/shop.html?p=search4_itemdetail.html&" + query


def normalized(value: Any) -> str:
    return re.sub(r"[^0-9a-z가-힣]", "", str(value or "").lower())


def classify_spaces(name: str, categories: list[dict[str, Any]]) -> list[str]:
    """Return only spaces supported by a direct title/keyword match."""
    title = normalized(name)
    matches: list[tuple[int, str]] = []
    for category in categories:
        code = clean_text(category.get("code"), 80)
        phrases = category.get("keywords")
        if not code or not isinstance(phrases, list):
            continue
        lengths = [len(term) for phrase in phrases
                   if (term := normalized(phrase)) and term in title]
        if lengths:
            matches.append((max(lengths), code))
    if not matches:
        return []
    longest = max(length for length, _ in matches)
    return [code for length, code in matches if length == longest]


def response_items(payload: Any) -> tuple[list[dict[str, Any]], int]:
    if not isinstance(payload, dict):
        raise SafeError("unexpected_response_shape")
    if payload.get("code") != "0000":
        raise SafeError("supplier_api_rejected_request")
    items = payload.get("items")
    if not isinstance(items, list) or not all(isinstance(x, dict) for x in items):
        raise SafeError("unexpected_item_list_shape")
    total_pages = int_or_none(payload.get("total_page")) or 1
    return items, max(1, total_pages)


def api_diagnostics(pages: list[dict[str, Any]], categories: list[dict[str, Any]]) -> dict[str, Any]:
    """Return aggregate-only API diagnostics; never log seller item data."""
    items: list[dict[str, Any]] = []
    for payload in pages:
        page_items, _ = response_items(payload)
        items.extend(page_items)
    category_hits = {clean_text(category.get("code"), 80): 0 for category in categories}
    counts = {
        "items_returned": len(items),
        "items_active": 0,
        "items_valid_code_name_price": 0,
        "items_valid_thumb": 0,
        "items_category_match": 0,
        "items_eligible": 0,
    }
    for item in items:
        code = clean_text(item.get("icode"), 100)
        name = clean_text(item.get("iname"), 250)
        price = int_or_none(item.get("price"))
        active = int_or_none(item.get("status")) == 0
        valid_fields = bool(code and name and price is not None and price > 0)
        thumb = item.get("img")
        thumb_ok = isinstance(thumb, list) and bool(thumb) and valid_thumb(thumb[0])
        spaces = classify_spaces(name, categories) if name else []
        counts["items_active"] += int(active)
        counts["items_valid_code_name_price"] += int(valid_fields)
        counts["items_valid_thumb"] += int(thumb_ok)
        counts["items_category_match"] += int(bool(spaces))
        counts["items_eligible"] += int(active and valid_fields and thumb_ok and bool(spaces))
        for space in spaces:
            if space in category_hits:
                category_hits[space] += 1
    counts["category_matches"] = category_hits
    return counts


def normalize_item(item: dict[str, Any], categories: list[dict[str, Any]], timestamp: str) -> dict[str, Any] | None:
    code = clean_text(item.get("icode"), 100)
    name = clean_text(item.get("iname"), 250)
    price = int_or_none(item.get("price"))
    status = int_or_none(item.get("status"))
    if not code or not name or price is None or price <= 0 or status != 0:
        return None
    images = item.get("img")
    thumb = images[0] if isinstance(images, list) and images else None
    if not valid_thumb(thumb):
        return None
    spaces = classify_spaces(name, categories)
    if not spaces:
        return None
    primary_space = spaces[0]
    legacy_category = {
        "kitchen": "fridge_kitchen", "fridge": "fridge_kitchen", "pantry": "storage_home",
        "bath_laundry": "bath_laundry", "closet": "gap_closet", "entryway": "storage_home",
        "desk_office": "pantry_drawer", "vanity": "pantry_drawer", "kids": "storage_home",
        "camping": "camping", "car_trunk": "storage_home", "tool_pet": "storage_home",
    }.get(primary_space, "storage_home")
    return {
        "id": "domesin-" + code,
        "supplier_id": "domesin",
        "supplier_product_code": code,
        "name": name,
        "supply": price,
        "sell": None,
        "verified_sell": None,
        "verified_sell_marketplace": None,
        "verified_sell_source_url": None,
        "verified_sell_same_item": False,
        "verified_sell_checked_at": None,
        "bundle": False,
        "usable": False,
        "stock": None,
        "moq": None,
        "spec": {"w": 0, "d": 0, "h": 0},
        "url": product_url(code),
        "thumb": str(thumb),
        "source": "도매의신 API 상품목록 · 공급가/썸네일 URL 확인 · 재고/MOQ 미확인 · 시장가 검증 대기 · 이미지 사용권 미확인",
        "category": legacy_category,
        "sourcing_category": primary_space,
        "sourcing_categories": spaces,
        "search_terms": [],
        "status": "UNVERIFIED",
        "shipping_fee": int_or_none(item.get("delivery_amount")),
        "retail_price_verified": False,
        "image_permission_verified": False,
        "collected_at": timestamp,
    }


def source_of(row: dict[str, Any]) -> str | None:
    supplier = row.get("supplier_id")
    if supplier in {"domeggook", "domesin", "ownerclan"}:
        return str(supplier)
    source = str(row.get("source") or "")
    if "도매꾹" in source:
        return "domeggook"
    if "도매의신" in source or "DoMeSin" in source:
        return "domesin"
    if "오너클랜" in source or "OwnerClan" in source:
        return "ownerclan"
    return None


def collect(categories_doc: dict[str, Any], candidate_doc: dict[str, Any],
            pages: list[dict[str, Any]], timestamp: str) -> tuple[dict[str, Any], dict[str, Any]]:
    categories = categories_doc.get("categories")
    existing = candidate_doc.get("candidates")
    if not isinstance(categories, list) or not categories:
        raise SafeError("category_definitions_missing")
    if not isinstance(existing, list) or not all(isinstance(x, dict) for x in existing):
        raise SafeError("candidate_file_shape_invalid")
    existing_codes = {str(r.get("supplier_product_code")) for r in existing if source_of(r) == "domesin"}
    seen_codes = set(existing_codes)
    normalized_rows: list[dict[str, Any]] = []
    for payload in pages:
        items, _ = response_items(payload)
        for item in items:
            row = normalize_item(item, categories, timestamp)
            if row is None or row["supplier_product_code"] in seen_codes:
                continue
            seen_codes.add(row["supplier_product_code"])
            normalized_rows.append(row)
    source_rows = sum(source_of(row) == "domesin" for row in existing)
    total_slots = max(0, MAX_TOTAL - len(existing))
    source_slots = max(0, MAX_PER_SOURCE - source_rows)
    category_counts = {str(c.get("code")): 0 for c in categories}
    for row in existing:
        if source_of(row) != "domesin":
            continue
        codes = row.get("sourcing_categories")
        if not isinstance(codes, list):
            codes = [row.get("sourcing_category")]
        for code in codes:
            if code in category_counts:
                category_counts[code] += 1
    by_space: dict[str, list[dict[str, Any]]] = {code: [] for code in category_counts}
    for row in normalized_rows:
        for code in row["sourcing_categories"]:
            if code in by_space:
                by_space[code].append(row)
    selected: list[dict[str, Any]] = []
    selected_codes: set[str] = set()
    progress = True
    while progress and len(selected) < min(total_slots, source_slots):
        progress = False
        for code in category_counts:
            if category_counts[code] >= MAX_PER_SPACE:
                continue
            candidate = next((r for r in by_space[code]
                              if r["supplier_product_code"] not in selected_codes), None)
            if candidate is None:
                continue
            selected.append(candidate)
            selected_codes.add(candidate["supplier_product_code"])
            for assigned in candidate["sourcing_categories"]:
                if assigned in category_counts:
                    category_counts[assigned] += 1
            progress = True
            if len(selected) >= min(total_slots, source_slots):
                break
    existing.extend(selected)
    if selected:
        candidate_doc["updated_at"] = timestamp
    stats = {
        "added": len(selected),
        "total": len(existing),
        "thumb_count": sum(bool(row.get("thumb")) for row in existing),
        "domesin_count": sum(source_of(row) == "domesin" for row in existing),
        "category_hits": category_counts,
    }
    return candidate_doc, stats


def make_api_call(api_key: str, member_id: str) -> Callable[[int, str], dict[str, Any]]:
    def call(page: int, start_date: str) -> dict[str, Any]:
        body = urlencode({"api_key": api_key, "m_id": member_id, "page": page,
                          "start_date": start_date, "rows": ROWS_PER_PAGE}).encode("ascii")
        req = Request(API_URL, data=body, headers={
            "Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "sourcing-app-domesin-readonly/1.0",
        }, method="POST")
        try:
            with urlopen(req, timeout=25) as response:
                raw = response.read()
        except HTTPError as exc:
            raise SafeError("supplier_http_" + str(exc.code)) from None
        except (URLError, TimeoutError, OSError):
            raise SafeError("supplier_transport_failure") from None
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise SafeError("supplier_non_json_response") from None
    return call


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        stream.write(text)
        temp = Path(stream.name)
    temp.replace(path)


def run_live(start_date: str, max_pages: int) -> int:
    key = os.environ.get(KEY_ENV, "").strip()
    member_id = os.environ.get(MID_ENV, "").strip()
    if not key:
        print("BLOCKED: API credential is not configured.")
        return 2
    if not member_id:
        print("BLOCKED: required member identifier is not configured.")
        return 2
    category_doc = json.loads((ROOT / "data/categories.json").read_text(encoding="utf-8"))
    candidate_doc = json.loads((ROOT / "data/candidates.json").read_text(encoding="utf-8"))
    call = make_api_call(key, member_id)
    pages: list[dict[str, Any]] = []
    first_payload = call(1, start_date)
    _, page_count = response_items(first_payload)
    pages.append(first_payload)
    for page in range(2, min(page_count, max_pages) + 1):
        import time
        time.sleep(PAUSE_SECONDS)
        payload = call(page, start_date)
        response_items(payload)
        pages.append(payload)
    stamp = now_kst().isoformat(timespec="seconds")
    diagnostics = api_diagnostics(pages, category_doc["categories"])
    result, stats = collect(category_doc, candidate_doc, pages, stamp)
    atomic_write(ROOT / "data/candidates.json", json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    js = "window.APP_CANDIDATES = window.SOURCING_CANDIDATES = " + json.dumps(result, ensure_ascii=False, indent=2) + ";\n"
    atomic_write(ROOT / "app/data/candidates.js", js)
    print("RESULT=collection_complete")
    for key in ("items_returned", "items_active", "items_valid_code_name_price", "items_valid_thumb", "items_category_match", "items_eligible"):
        print("API_" + key.upper() + "=" + str(diagnostics[key]))
    for code, count in diagnostics["category_matches"].items():
        print("API_CATEGORY_MATCH_" + code.upper() + "=" + str(count))
    print("NEW_ROWS=" + str(stats["added"]))
    print("TOTAL_ROWS=" + str(stats["total"]))
    print("DOMESIN_ROWS=" + str(stats["domesin_count"]))
    print("THUMB_ROWS=" + str(stats["thumb_count"]) + "/" + str(stats["total"]))
    print("API_LIST_PAGES=" + str(len(pages)))
    print("API_TOTAL_PAGES=" + str(page_count))
    print("API_PARTIAL=" + str(len(pages) < page_count).lower())
    for code, count in stats["category_hits"].items():
        print("CATEGORY_" + code.upper() + "=" + str(count))
    print("VERIFIED_SELL_NEW_ROWS=0")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="make read-only seller item-list calls and write candidates")
    parser.add_argument("--start-date", type=parse_date, help="required API start date (YYYY-MM-DD)")
    parser.add_argument("--max-pages", type=int, default=MAX_PAGES)
    args = parser.parse_args(argv)
    if not args.live:
        print("BLOCKED: no live API request made; use --live only for an approved verification run.")
        return 2
    if not args.start_date or not 1 <= args.max_pages <= 20:
        print("BLOCKED: a valid --start-date and max pages 1..20 are required.")
        return 2
    try:
        return run_live(args.start_date, args.max_pages)
    except SafeError as exc:
        print("RESULT=collection_failed reason=" + str(exc))
        return 1
    except Exception as exc:
        print("RESULT=collection_failed error_type=" + type(exc).__name__)
        return 1


if __name__ == "__main__":
    sys.exit(main())
