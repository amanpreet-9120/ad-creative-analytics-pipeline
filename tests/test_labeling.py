import io
import json
import unittest

from pipeline import db, ingest, labeling, sample_data
from pipeline.taxonomy import TAXONOMY, json_schema, validate

GOOD = {"angle": "discount", "hook_type": "question", "format": "static", "persona": "busy_parent", "emotion": "urgency"}


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeClaude:
    """Answers each request with the next set of labels, as a forced tool call."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.requests = []

    def __call__(self, req, timeout=None):
        self.requests.append(json.loads(req.data))
        body = {"content": [{"type": "tool_use", "name": "record_labels", "input": self.answers.pop(0)}]}
        return FakeResponse(json.dumps(body).encode())


class TaxonomyTest(unittest.TestCase):
    def test_schema_allows_only_taxonomy_values(self):
        schema = json_schema()
        self.assertEqual(schema["properties"]["angle"]["enum"], TAXONOMY["angle"])
        self.assertFalse(schema["additionalProperties"])

    def test_validate_catches_made_up_values_and_extra_fields(self):
        self.assertEqual(validate(GOOD), [])
        self.assertTrue(validate({**GOOD, "angle": "humour"}))
        self.assertTrue(validate({**GOOD, "mood": "happy"}))


class ClaudeLabelerTest(unittest.TestCase):
    def test_forces_the_labels_tool(self):
        fake = FakeClaude(GOOD)
        labels = labeling.ClaudeLabeler(api_key="k", opener=fake).label("script")
        self.assertEqual(labels, GOOD)
        self.assertEqual(fake.requests[0]["tool_choice"], {"type": "tool", "name": "record_labels"})

    def test_repairs_once_when_a_value_is_not_allowed(self):
        fake = FakeClaude({**GOOD, "angle": "humour"}, GOOD)
        labels = labeling.ClaudeLabeler(api_key="k", opener=fake).label("script")
        self.assertEqual(labels, GOOD)
        self.assertIn("humour", fake.requests[1]["messages"][-1]["content"])

    def test_gives_up_after_one_failed_repair(self):
        fake = FakeClaude({**GOOD, "angle": "humour"}, {**GOOD, "angle": "humour"})
        with self.assertRaises(ValueError):
            labeling.ClaudeLabeler(api_key="k", opener=fake).label("script")


class AgreementTest(unittest.TestCase):
    def test_keyword_baseline_is_measured_against_hand_labels(self):
        con = db.connect(":memory:")
        ads, _, _ = sample_data.build()
        ingest.load_scripts(con, ads)
        labeling.label_all(con, labeling.KeywordLabeler())
        agree = labeling.agreement(con, sample_data.hand_labels(ads))
        matched = sum(m for m, _ in agree.values())
        total = sum(t for _, t in agree.values())
        self.assertEqual(total, 60)                 # 12 ads x 5 fields
        self.assertLess(matched, total)             # the baseline is not good enough, and the check shows it

    def test_reference_labels_match_hand_labels(self):
        con = db.connect(":memory:")
        ads, _, _ = sample_data.build()
        ingest.load_scripts(con, ads)
        labeling.label_all(con, labeling.ReferenceLabeler(ads))
        agree = labeling.agreement(con, sample_data.hand_labels(ads))
        self.assertTrue(all(m == t for m, t in agree.values()))


if __name__ == "__main__":
    unittest.main()
