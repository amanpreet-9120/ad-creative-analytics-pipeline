import datetime as dt
import unittest

from pipeline import db, ingest, sample_data
from pipeline.meta_api import SampleInsightsClient


def total_purchases(con, day):
    return con.execute("SELECT SUM(purchases) FROM ad_daily WHERE date=?", (day,)).fetchone()[0]


class IngestTest(unittest.TestCase):
    def setUp(self):
        self.con = db.connect(":memory:")
        self.first = "2026-12-01"
        _, self.rows, _ = sample_data.build()

    def run_on(self, day):
        return ingest.load_insights(self.con, SampleInsightsClient(as_of=day), day, self.first)

    def test_late_purchases_are_picked_up_on_later_runs(self):
        self.run_on("2026-12-10")
        early = total_purchases(self.con, "2026-12-10")
        self.run_on("2026-12-11")
        self.run_on("2026-12-12")
        self.run_on("2026-12-13")
        final = sum(int(next(a["value"] for a in r["actions"] if a["action_type"] == "purchase"))
                    for r in self.rows if r["date_start"] == "2026-12-10")
        self.assertLess(early, final)                          # first report was incomplete
        self.assertEqual(total_purchases(self.con, "2026-12-10"), final)   # later runs corrected it

    def test_each_run_only_asks_for_recent_days(self):
        self.run_on("2026-12-10")
        since, until = ingest.window(self.con, "2026-12-11", self.first)
        self.assertEqual((since, until), ("2026-12-08", "2026-12-11"))

    def test_running_twice_does_not_duplicate_rows(self):
        self.run_on("2026-12-13")
        n = self.con.execute("SELECT COUNT(*) FROM ad_daily").fetchone()[0]
        pulled, changed = self.run_on("2026-12-13")
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM ad_daily").fetchone()[0], n)
        self.assertEqual(changed, 0)
        days = (dt.date(2026, 12, 13) - dt.date(2026, 12, 1)).days + 1
        self.assertEqual(n, days * len({r["ad_id"] for r in self.rows}))


if __name__ == "__main__":
    unittest.main()
