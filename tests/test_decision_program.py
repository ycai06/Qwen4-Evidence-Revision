import json
import unittest

from decision_program import compose


class TestDecisionComposition(unittest.TestCase):
    raw = json.dumps(
        dict(
            primary="unknown",
            secondary="no",
            decision="needs_evidence",
            primary_sources=["A1", "R3"],
            secondary_sources=["A2", "R2"],
        )
    )

    def test_blocked_takes_priority(self):
        self.assertEqual(
            json.loads(compose(self.raw, ["A1", "A2"]))["decision"], "blocked"
        )

    def test_contradictory_inventory(self):
        self.assertIsNone(compose(self.raw, ["A2", "A1"]))

    def test_no_fabrication(self):
        self.assertIsNone(compose(self.raw, []))
        self.assertIsNone(
            compose(self.raw.replace('"unknown"', '"maybe"'), ["A1", "A2"])
        )
        self.assertIsNone(
            compose(self.raw.replace('["A1", "R3"]', '["A1", "A1"]'), ["A1", "A2"])
        )
