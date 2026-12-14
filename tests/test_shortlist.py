import unittest

from audit import examples
from shortlist import evidence_prompt, records


class TestShortlist(unittest.TestCase):
    def test_projected_record_text_and_no_assistant_output(self):
        case = next(examples())
        expected = case["answer"]
        selection = {
            key: value for key, value in expected.items() if key.endswith("sources")
        }
        prompt = evidence_prompt(case, selection)
        self.assertEqual(len(prompt), 2)
        self.assertNotIn(case["messages"][2]["content"], prompt[1]["content"])
        for evidence_ids in selection.values():
            for evidence_id in evidence_ids:
                self.assertIn(
                    records(case["messages"])[evidence_id], prompt[1]["content"]
                )

    def test_invalid_selection(self):
        case = next(examples())
        self.assertIsNone(evidence_prompt(case, None))
        self.assertIsNone(evidence_prompt(case, {"primary_sources": ["unseen", "N6"]}))
        self.assertIsNone(evidence_prompt(case, {"primary_sources": [["N6"], "N2"]}))
