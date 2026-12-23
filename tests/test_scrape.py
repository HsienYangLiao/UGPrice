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


if __name__ == "__main__":
    unittest.main()
