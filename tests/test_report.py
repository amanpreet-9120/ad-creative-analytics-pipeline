"""End to end on the reference dataset: the report must find its known effects, and claim nothing it can't support."""
import tempfile
import unittest
from pathlib import Path

from pipeline.__main__ import main


class ReportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        out = Path(cls.tmp.name)
        main(["--db", str(out / "ads.db"), "--report", str(out / "report.md")])
        cls.text = (out / "report.md").read_text()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_discount_is_judged_on_customer_value_not_cost(self):
        self.assertRegex(self.text, r"discount has the best conversion .* Judge it on 60-day value")

    def test_weak_hooks_in_ingredient_science_are_found(self):
        self.assertRegex(self.text, r"\d ingredient_science ads lose people at the hook stage")

    def test_thin_data_is_not_judged(self):
        self.assertIn("Too little data to judge: founder_story", self.text)
        self.assertNotRegex(self.text, r"\| founder_story \|.*\| (above|below) \|")


if __name__ == "__main__":
    unittest.main()
