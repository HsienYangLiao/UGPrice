import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scraper"))
import scrape  # noqa: E402


def jp(pid, code, price, flags=()):
    return {"productId": pid, "l1Id": code, "priceGroup": "00", "name": "JP", "genderName": "MEN",
            "prices": {"base": {"value": price}, "promo": None},
            "representative": {"flags": {"priceFlags": list(flags)}}}


class MergeTest(unittest.TestCase):
    def test_matches_across_region_codes_and_keeps_unmatched(self):
        tw = [{"code": "489682", "productCode": "u1", "name": "A", "minPrice": 590, "originPrice": 790},
              {"code": "111111", "productCode": "u2", "name": "台灣限定", "minPrice": 390}]
        jps = [jp("E469742-000", "469742", 2990), jp("E469742-001", "469742", 1990),
               jp("E222222-000", "222222", 990)]
        items = scrape.merge("uniqlo", tw, jps, {"E469742-000": ["469742", "489682"]}, 0)
        a, tw_only, jp_only = items
        self.assertEqual((a["jp"]["p"], a["jp"]["max"]), (1990, 2990))
        self.assertIn("469742", a["codes"])
        self.assertEqual(a["tw"]["sale"]["t"], "降價")
        self.assertIsNone(tw_only["jp"])
        self.assertIsNone(jp_only["tw"])
        self.assertEqual(jp_only["g"], "男裝")

    def test_codes_from_name(self):
        p = {"code": "469930", "productName": "休閒長褲 469930 / 475382 / 479801 4753820"}
        self.assertEqual(scrape.tw_codes(p), ["469930", "475382", "479801"])

    def test_jp_sale_date(self):
        flag = {"code": "limitedOffer", "name": "1/7まで期間限定価格"}
        self.assertEqual(scrape.jp_sale(jp("E1", "1", 1, [flag])), {"t": "期間限定", "u": "1/7"})

    def test_history_stats(self):
        h = {}
        for day, price in enumerate([990, 990, 790, 990], 1):
            stats = scrape.record(h, "k", price, f"d{day}")
        self.assertEqual((stats["d"], stats["lo"], stats["avg"], stats["pr"]), (4, 790, 940, 38))
        stats = scrape.record(h, "k", 590, "d4")  # 同一天重跑不重複計
        self.assertEqual((stats["d"], stats["lo"], stats["pr"]), (4, 590, 88))

    def test_jp_only_needs_no_overlap_with_any_tw_code(self):
        tw = [{"code": "111111", "styleText": ["222222"], "productCode": "u1"}]
        jps = [jp("E111111-000", "111111", 1), jp("E222222-000", "222222", 1), jp("E333333-000", "333333", 1)]
        flags = {x["c"]: x.get("jpOnly") for x in scrape.merge("gu", tw, jps, {}, 0) if not x["tw"]}
        self.assertEqual(flags, {"222222": False, "333333": True})

    def test_partial_discount_links_to_the_discounted_price_group(self):
        def group(pg, price, color, flags=()):
            it = jp("E471808-000", "471808", price, flags)
            it.update(priceGroup=pg, colors=[{"displayCode": color, "name": "C"}])
            return it
        sale = {"code": "discount", "name": "値下げ"}
        entry = scrape.jp_entry([group("00", 3990, "09"), group("01", 2990, "78", [sale])], "uniqlo")
        self.assertTrue(entry["url"].endswith("/E471808-000/01"))
        self.assertEqual((entry["p"], entry["max"], entry["only"]), (2990, 3990, ["78 C"]))
        self.assertEqual(entry["sale"]["t"], "降價")
        self.assertEqual(entry["key"], "E471808-000/00")


if __name__ == "__main__":
    unittest.main()
