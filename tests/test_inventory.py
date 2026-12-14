import unittest

from benchmark import FAMILIES, SYSTEM, availability, cases, gold, release_card, version
from inventory import compile_prompt, resolve, structured_assessment
from ledger import ledger_cases
from shortlist import plan_lines, records


class TestInventory(unittest.TestCase):
    def test_valid_evidence(self):
        examples = ledger_cases(
            list(cases()),
            FAMILIES,
            version,
            availability,
            release_card,
            gold,
            SYSTEM,
            layout="early",
            padding=4,
        )
        for case in examples:
            prompt, winners = compile_prompt(
                case, records(case["messages"]), plan_lines(case)
            )
            self.assertIn(winners[0].evidence_id, case["answer"]["primary_sources"])
            self.assertIn(winners[1].evidence_id, case["answer"]["secondary_sources"])
            self.assertEqual(len(prompt), 2)

    def test_disagreement(self):
        conflicting = {
            "A": "Signed Inventory, X23, generation 4. Actual version: 1.1.",
            "B": "Signed Inventory, X23, generation 4. Actual version: 1.2.",
        }
        self.assertIsNone(resolve(conflicting, ["X23"]))

    def test_stale_disagreement_is_superseded(self):
        source = {
            "A": "Signed Inventory, X23, generation 4. Actual version: 1.1.",
            "B": "Signed Inventory, X23, generation 4. Actual version: 1.2.",
            "C": "Signed Inventory, X23, generation 5. Actual version: 1.3.",
        }
        self.assertEqual(resolve(source, ["X23"])[0].evidence_id, "C")

    def test_structured_evaluation_reads_evidence(self):
        examples = ledger_cases(
            list(cases()),
            FAMILIES,
            version,
            availability,
            release_card,
            gold,
            SYSTEM,
            layout="middle",
            padding=4,
        )
        for case in examples:
            expected = case["answer"]
            record_only = {"messages": case["messages"]}
            assessment = structured_assessment(
                record_only, records(case["messages"]), plan_lines(case)
            )
            self.assertEqual(assessment, expected)
