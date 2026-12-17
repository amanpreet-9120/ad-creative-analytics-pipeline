"""Product fit, hypotheses and the learnings library."""
import unittest

from pipeline import db, hypotheses, ingest, labeling, product_fit, sample_data
from pipeline.meta_api import SampleInsightsClient


def sample_db():
    con = db.connect(":memory:")
    ads, _, orders = sample_data.build()
    end = sample_data.END.isoformat()
    ingest.load_scripts(con, ads)
    ingest.load_orders(con, orders)
    ingest.load_insights(con, SampleInsightsClient(as_of=end), end, sample_data.START.isoformat())
    labeling.label_all(con, labeling.ReferenceLabeler(ads))
    return con, end


class ProductFitTest(unittest.TestCase):
    def test_an_idea_that_fits_passes(self):
        ok, reasons = product_fit.check({"angle": "problem_solution", "persona": "sensitive_skin",
                                         "claim": "Calms redness in ten days"})
        self.assertTrue(ok)
        self.assertEqual(reasons, [])

    def test_an_ingredient_the_product_lacks_is_rejected_with_its_reason(self):
        ok, reasons = product_fit.check({"angle": "ingredient_science", "persona": "anti_aging",
                                         "claim": "Retinol night serum"})
        self.assertFalse(ok)
        self.assertIn("retinol", reasons[0])

    def test_banned_claims_are_rejected(self):
        ok, reasons = product_fit.check({"angle": "problem_solution", "persona": "acne_prone",
                                         "claim": "Cures acne permanently"})
        self.assertFalse(ok)
        self.assertEqual(len(reasons), 2)

    def test_unknown_angle_or_persona_is_rejected(self):
        ok, reasons = product_fit.check({"angle": "humour", "persona": "gamers", "claim": "Fun"})
        self.assertFalse(ok)
        self.assertEqual(len(reasons), 2)

    def test_sample_screen(self):
        fits, rejected = product_fit.screen(product_fit.COMPETITOR_IDEAS)
        self.assertEqual([f["id"] for f in fits], ["T1", "T5"])
        self.assertEqual([r["id"] for r in rejected], ["T2", "T3", "T4"])


class HypothesisTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.con, cls.end = sample_db()
        hypotheses.register(cls.con, hypotheses.SAMPLE_HYPOTHESES, on=sample_data.START.isoformat())
        cls.results = {r["id"]: r for r in hypotheses.judge(cls.con, cls.end)}

    def test_verdicts_on_the_sample(self):
        verdicts = {k: v["verdict"] for k, v in self.results.items()}
        self.assertEqual(verdicts, {"H1": "rejected", "H2": "confirmed", "H3": "rejected",
                                    "H4": "rejected", "H5": "not enough data"})

    def test_thin_data_is_not_learned(self):
        keys = {r[0] for r in self.con.execute("SELECT key FROM learnings")}
        self.assertIn("H1", keys)
        self.assertNotIn("H5", keys)

    def test_each_verdict_carries_its_numbers(self):
        self.assertIn("account-wide", self.results["H1"]["detail"])
        self.assertIn("customers", self.results["H1"]["detail"])

    def test_registering_twice_changes_nothing(self):
        hypotheses.register(self.con, hypotheses.SAMPLE_HYPOTHESES, on="2030-01-01")
        on = self.con.execute("SELECT registered_on FROM hypotheses WHERE id='H1'").fetchone()[0]
        self.assertEqual(on, sample_data.START.isoformat())


class BriefTest(unittest.TestCase):
    def test_the_brief_carries_wins_losses_and_misfits(self):
        con, end = sample_db()
        hypotheses.register(con, hypotheses.SAMPLE_HYPOTHESES, on=sample_data.START.isoformat())
        hypotheses.judge(con, end)
        _, rejected = product_fit.screen(product_fit.COMPETITOR_IDEAS)
        hypotheses.record_fit_rejections(con, rejected, end)
        text = hypotheses.build_brief(con, product_fit.BRIEF)
        worked = text.split("## What has worked")[1].split("##")[0]
        failed = text.split("## What has not worked")[1].split("##")[0]
        self.assertIn("H2", worked)
        self.assertIn("H1", failed)
        self.assertIn("retinol", text.split("## Ideas rejected for product fit")[1])
        self.assertNotIn("H5", text)
        self.assertIn("Never claim", text)

    def test_the_brief_can_be_narrowed_to_one_angle(self):
        con, end = sample_db()
        hypotheses.register(con, hypotheses.SAMPLE_HYPOTHESES, on=sample_data.START.isoformat())
        hypotheses.judge(con, end)
        text = hypotheses.build_brief(con, product_fit.BRIEF, angle="discount")
        self.assertIn("H1", text)
        self.assertNotIn("H2", text)


if __name__ == "__main__":
    unittest.main()
