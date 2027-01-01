import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.collect_domesin import SafeError, api_diagnostics, collect, normalize_item, parse_date, product_url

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
        items = []
        for category in CATEGORIES:
            phrase = category["keywords"][0]
            for index in range(9):
                items.append(sample_item(f"TS{CATEGORIES.index(category):02d}{index:06d}", phrase))
        result, stats = collect({"categories": CATEGORIES}, doc,
                                [{"code": "0000", "total_page": 1, "items": items}],
                                "2027-01-01T21:00:00+09:00")
        self.assertEqual(result["candidates"][:len(existing_rows_snapshot)], existing_rows_snapshot)
        self.assertEqual(stats["added"], min(len(CATEGORIES) * 7, 100, 300 - len(existing_rows_snapshot)))
        self.assertEqual(stats["domesin_count"], min(len(CATEGORIES) * 7, 100, 300 - len(existing_rows_snapshot)))
        self.assertEqual(stats["total"], 100 + min(len(CATEGORIES) * 7, 100, 300 - len(existing_rows_snapshot)))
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

    def test_invalid_date_is_rejected(self):
        with self.assertRaises(SafeError):
            parse_date("2027-1-1")
        self.assertEqual(parse_date("2027-01-01"), "2027-01-01")


if __name__ == "__main__":
    unittest.main()
