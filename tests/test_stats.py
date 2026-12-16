import unittest

from pipeline import db, stats


def add_ad(con, ad_id, angle, days, impressions, views, thruplays, clicks, purchases, spend=100.0, value=0.0):
    con.execute("INSERT INTO ads (ad_id, ad_name) VALUES (?,?)", (ad_id, f"ad_{ad_id}"))
    con.execute("INSERT INTO labels VALUES (?,?,?,?,?,?,?)", (ad_id, angle, "question", "static", "busy_parent", "relief", "test"))
    for d in days:
        con.execute("INSERT INTO ad_daily VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (ad_id, d, spend, impressions, views, thruplays, clicks, purchases, value, "now"))


class WilsonTest(unittest.TestCase):
    def test_known_interval(self):
        lo, hi = stats.wilson(10, 100)
        self.assertAlmostEqual(lo, 0.0552, places=3)
        self.assertAlmostEqual(hi, 0.1744, places=3)

    def test_small_samples_give_wide_intervals(self):
        lo, hi = stats.wilson(1, 10)
        self.assertGreater(hi - lo, 0.3)


class FunnelTest(unittest.TestCase):
    def test_finds_the_stage_furthest_below_the_median(self):
        con = db.connect(":memory:")
        day = ["2026-12-13"]
        add_ad(con, "1", "routine", day, 30000, 9000, 2700, 300, 10)
        add_ad(con, "2", "routine", day, 30000, 9000, 2700, 300, 10)
        add_ad(con, "3", "routine", day, 30000, 3000, 900, 300, 10)     # hook rate a third of the others
        add_ad(con, "4", "routine", day, 5000, 100, 10, 5, 0)          # too small to judge
        ads, bench = stats.funnel(con, "2026-12-13", "2026-12-13")
        by_id = {a["ad_id"]: a for a in ads}
        self.assertIsNone(by_id["1"]["weak_stage"])
        self.assertEqual(by_id["3"]["weak_stage"], "hook")
        self.assertFalse(by_id["4"]["enough_data"])
        self.assertIsNone(by_id["4"]["weak_stage"])


class AngleTest(unittest.TestCase):
    def test_angles_below_the_minimum_are_not_judged(self):
        con = db.connect(":memory:")
        add_ad(con, "1", "routine", ["2026-12-13"], 30000, 9000, 2700, 1000, 60)
        add_ad(con, "2", "founder_story", ["2026-12-13"], 30000, 9000, 2700, 1000, 49)
        costs, _ = stats.angle_costs(con, "2026-12-01", "2026-12-13")
        verdicts = {c["angle"]: c["verdict"] for c in costs}
        self.assertNotEqual(verdicts["routine"], "not enough data")
        self.assertEqual(verdicts["founder_story"], "not enough data")

    def test_customer_value_joins_orders_to_ads_and_counts_only_60_days(self):
        con = db.connect(":memory:")
        add_ad(con, "ad1", "discount", ["2026-09-01"], 1000, 300, 90, 30, 1, spend=50)
        orders = [
            ("O1", "C1", "2026-09-01", 40.0, "facebook", "ad1", 1, 0, 0),
            ("O2", "C1", "2026-10-15", 30.0, "direct", "", 0, 0, 0),    # day 44: counts
            ("O3", "C1", "2026-11-30", 30.0, "direct", "", 0, 0, 0),    # day 90: outside 60 days
            ("O4", "C2", "2026-09-01", 40.0, "facebook", "ad1", 1, 0, 1),  # chargeback: worth nothing
        ]
        con.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?,?,?)", orders)
        value, overall, cutoff = stats.angle_value(con, "2026-12-13")
        v = value[0]
        self.assertEqual(v["angle"], "discount")
        self.assertEqual(v["customers"], 2)
        self.assertAlmostEqual(v["value"], (40 + 30 + 0) / 2)
        self.assertEqual(v["repeat_rate"], 0.5)
        self.assertEqual(v["chargeback_rate"], 0.5)
        self.assertAlmostEqual(v["roas_60d"], 70 / 50)


if __name__ == "__main__":
    unittest.main()
