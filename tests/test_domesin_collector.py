import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.collect_domesin import (SafeError, api_diagnostics, classify_spaces, collect,
                                   normalize_item, parse_date, product_url)

CATEGORIES = json.loads((ROOT / "data/categories.json").read_text(encoding="utf-8"))["categories"]


def sample_item(code, name, price="12,500", status=0):
    return {
        "icode": code,
        "iname": name,
        "price": price,
        "status": status,
        "cid": "001001001",
        "img": ["https://img.domesin.com/example.jpg"],
        "stock": 50,
        "delivery_amount": "3000",
    }


class DomesinCollectorTests(unittest.TestCase):
    def test_mapping_uses_all_sixteen_explicit_category_keyword_sets(self):
        codes = [category.get("code") for category in CATEGORIES]
        self.assertEqual(len(CATEGORIES), 16)
        self.assertEqual(len(set(codes)), 16)
        self.assertTrue(all(isinstance(category.get("keywords"), list)
                            and category["keywords"]
                            and all(isinstance(term, str) and term.strip()
                                    for term in category["keywords"])
                            for category in CATEGORIES))

    def test_api_diagnostics_distinguish_empty_and_unmatched_results(self):
        pages = [{"code": "0000", "total_page": 1, "items": [
            sample_item("TS12345678", "싱크대 하부 선반"),
            sample_item("TS12345679", "미분류 상품"),
        ]}]
        stats = api_diagnostics(pages, CATEGORIES)
        self.assertEqual(stats["items_returned"], 2)
        self.assertEqual(stats["items_active"], 2)
        self.assertEqual(stats["items_valid_code_name_price"], 2)
        self.assertEqual(stats["items_valid_thumb"], 2)
        self.assertEqual(stats["items_category_match"], 1)
        self.assertEqual(stats["items_eligible"], 1)
        self.assertEqual(stats["category_matches"]["kitchen"], 1)

    def test_api_diagnostics_handle_empty_page(self):
        stats = api_diagnostics([{"code": "0000", "total_page": 1, "items": []}], CATEGORIES)
        self.assertEqual(stats["items_returned"], 0)
        self.assertEqual(stats["items_category_match"], 0)
        self.assertEqual(stats["items_eligible"], 0)
        self.assertTrue(all(count == 0 for count in stats["category_matches"].values()))

    def test_collect_skips_unmatched_rows_and_duplicate_codes(self):
        doc = {"updated_at": "old", "candidates": []}
        items = [
            sample_item("TS12345678", "싱크대 하부 선반"),
            sample_item("TS12345678", "싱크대 하부 선반"),
            sample_item("TS12345679", "미분류 상품"),
        ]
        result, stats = collect({"categories": CATEGORIES}, doc,
                                [{"code": "0000", "total_page": 1, "items": items}],
                                "2027-01-01T21:00:00+09:00")
        self.assertEqual(stats["added"], 1)
        self.assertEqual([row["supplier_product_code"] for row in result["candidates"]], ["TS12345678"])
        self.assertEqual(stats["category_hits"]["kitchen"], 1)

    def test_collect_does_not_append_existing_supplier_code(self):
        existing = {"supplier_id": "domesin", "supplier_product_code": "TS12345678",
                    "sourcing_category": "kitchen", "sourcing_categories": ["kitchen"]}
        doc = {"candidates": [copy.deepcopy(existing)]}
        result, stats = collect({"categories": CATEGORIES}, doc,
                                [{"code": "0000", "total_page": 1,
                                  "items": [sample_item("TS12345678", "싱크대 하부 선반")]}],
                                "2027-01-01T21:00:00+09:00")
        self.assertEqual(stats["added"], 0)
        self.assertEqual(result["candidates"], [existing])
        self.assertEqual(stats["domesin_count"], 1)

    def test_listing_rows_keep_only_supported_values_and_thumbnail(self):
        row = normalize_item(sample_item("TS12345678", "싱크대 하부 선반", "12,500"), CATEGORIES,
                             "2027-01-01T21:00:00+09:00")
        self.assertIsNotNone(row)
        self.assertEqual(row["supplier_id"], "domesin")
        self.assertEqual(row["supplier_product_code"], "TS12345678")
        self.assertEqual(row["supply"], 12500)
        self.assertEqual(row["thumb"], "https://img.domesin.com/example.jpg")
        self.assertIsNone(row["stock"])
        self.assertIsNone(row["moq"])
        self.assertIsNone(row["verified_sell"])
        self.assertFalse(row["verified_sell_same_item"])
        self.assertEqual(row["status"], "UNVERIFIED")
        self.assertFalse(row["image_permission_verified"])
        self.assertIn("이미지 사용권", row["source"])
        self.assertEqual(row["sourcing_category"], "kitchen")
        self.assertEqual(row["url"], product_url("TS12345678"))
        self.assertIn("TS12345678", row["url"])

    def test_invalid_or_missing_thumbnail_is_rejected(self):
        no_thumb = sample_item("TS12345682", "싱크대 하부 선반")
        no_thumb["img"] = []
        self.assertIsNone(normalize_item(no_thumb, CATEGORIES, "now"))
        bad_thumb = sample_item("TS12345683", "싱크대 하부 선반")
        bad_thumb["img"] = ["https://attacker.invalid/image.jpg"]
        self.assertIsNone(normalize_item(bad_thumb, CATEGORIES, "now"))
        bad_thumb["img"] = ["http://img.domesin.com/image.jpg"]
        self.assertIsNone(normalize_item(bad_thumb, CATEGORIES, "now"))

    def test_unmatched_or_unavailable_rows_are_not_guessed(self):
        self.assertIsNone(normalize_item(sample_item("TS12345679", "미분류 상품"), CATEGORIES, "now"))
        self.assertIsNone(normalize_item(sample_item("TS12345680", "양념통 정리대", status=1), CATEGORIES, "now"))
        self.assertIsNone(normalize_item(sample_item("TS12345681", "식기 건조대", price="문의"), CATEGORIES, "now"))

    def test_balanced_append_preserves_existing_and_caps_each_space(self):
        original = json.loads((ROOT / "data/candidates.json").read_text(encoding="utf-8"))
        existing = copy.deepcopy(original["candidates"])
        doc = {"updated_at": original["updated_at"], "note": original["note"], "candidates": existing}
        existing_rows_snapshot = copy.deepcopy(existing)
        # Live candidates may already hold DoMeSin rows from an earlier run, which
        # consume the per-source cap, so derive the expectation from the file.
        existing_domesin = sum(1 for row in existing_rows_snapshot
                               if str(row.get("supplier_id")) == "domesin"
                               or "도매의신" in str(row.get("source") or ""))
        expected_added = min(len(CATEGORIES) * 7, 100 - existing_domesin,
                             300 - len(existing_rows_snapshot))
        items = []
        for category in CATEGORIES:
            phrase = category["keywords"][0]
            for index in range(9):
                items.append(sample_item(f"TS{CATEGORIES.index(category):02d}{index:06d}", phrase))
        result, stats = collect({"categories": CATEGORIES}, doc,
                                [{"code": "0000", "total_page": 1, "items": items}],
                                "2027-01-01T21:00:00+09:00")
        self.assertEqual(result["candidates"][:len(existing_rows_snapshot)], existing_rows_snapshot)
        self.assertEqual(stats["added"], expected_added)
        self.assertEqual(stats["domesin_count"], existing_domesin + expected_added)
        self.assertEqual(stats["total"], len(existing_rows_snapshot) + expected_added)
        self.assertEqual(len(stats["category_hits"]), len(CATEGORIES))
        self.assertTrue(all(v <= 7 for v in stats["category_hits"].values()))
        self.assertEqual(sum(stats["category_hits"].values()), stats["added"])
        added = result["candidates"][len(existing_rows_snapshot):]
        self.assertTrue(all(r["supplier_id"] == "domesin" for r in added))
        self.assertTrue(all(r["thumb"] == "https://img.domesin.com/example.jpg" and r["stock"] is None and r["moq"] is None for r in added))

    def test_source_and_global_caps_are_hard(self):
        rows = []
        for i in range(99):
            rows.append({"supplier_id": "domesin", "supplier_product_code": f"old-{i}",
                         "source": "DoMeSin", "sourcing_category": "kitchen",
                         "sourcing_categories": ["kitchen"]})
        # Keep the current global count high enough to exercise the 300-row cap.
        rows.extend({"id": f"old-dg-{i}", "supplier_id": "domeggook"} for i in range(199))
        doc = {"candidates": rows}
        page = {"code": "0000", "total_page": 1,
                "items": [sample_item("TS00000001", CATEGORIES[5]["keywords"][0])]}
        out, stats = collect({"categories": CATEGORIES}, doc, [page], "now")
        self.assertEqual(stats["added"], 1)
        self.assertEqual(stats["domesin_count"], 100)
        self.assertEqual(stats["total"], 299)
        doc["candidates"].append({"id": "fill-total"})
        out, stats = collect({"categories": CATEGORIES}, doc, [page], "now2")
        self.assertEqual(stats["added"], 0)
        self.assertEqual(stats["total"], 300)

    def test_probe_titles_map_through_evidence_keywords(self):
        # Every keyword added on 2027-01-02 is grounded in a real DoMeSin title
        # from data/domesin-title-probe.json; each case below is that title.
        cases = [
            ("속옷 양말 서랍정리 칸막이 조립식 분리판 옷장 공간 구분 정리판", "closet"),
            ("시스템 멀티박스2 대형 4단 (ICE)", "closet"),
            ("투명보관케이스 뚜껑형 잠금 소형 정사각 9x9x6cm", "closet"),
            ("무빙 멀티탭 정리함 (ICE)", "desk_office"),
            ("부착식서랍 히든서랍 미니 붙이는 접착식 책상밑 슬라이딩 (ICE)", "desk_office"),
            ("다모아 우산정리함 27구 (ICE)", "entryway"),
            ("진공 옷걸이형 여행용 이불 압축 파우치 (ICE)", "travel_pouch"),
            ("무타공 화장실 드라이기 거치대 홀더 고데기 걸이 드라이거치대 85mm (ICE)", "bath_laundry"),
        ]
        for title, expected in cases:
            self.assertEqual(classify_spaces(title, CATEGORIES), [expected], title)

    def test_non_storage_titles_stay_unmatched(self):
        # Same probe: packaging, gifts, toys, hooks and pouches are not storage
        # spaces, so they must not be pulled in by the widened keyword set.
        for title in [
            "크리스마스 원형 기프트박스 (30장 1세트) (ICE)",
            "할로윈 미니 사탕 바구니 (단체 선물) (ICE)",
            "밈큐브M 피라밍크스마그네틱 스티커리스 박스(6개입) (ICE)",
            "크리스마스 투명 선물 상자 (간식 포장, 구디백 포장 박스) (ICE)",
            "무타공 욕실 수건걸이 접착식 화장실 타올걸이 (ICE)",
            "타원행거 HB-04 (ICE)",
            "산리오 비누 케이스 (헬로키티/마이멜로디) (ICE)",
            "데일리 펜슬 파우치 (ICE)",
            "포장 지퍼백(소/중) 택1 (ICE)",
        ]:
            self.assertEqual(classify_spaces(title, CATEGORIES), [], title)

    def test_invalid_date_is_rejected(self):
        with self.assertRaises(SafeError):
            parse_date("2027-1-1")
        self.assertEqual(parse_date("2027-01-01"), "2027-01-01")


if __name__ == "__main__":
    unittest.main()
