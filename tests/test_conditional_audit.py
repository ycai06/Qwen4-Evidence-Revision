import json
import unittest

from conditional_audit import examples, metric
from shortlist import records


class TestConditionalAudit(unittest.TestCase):
    def test_oracle_and_missing_support(self):
        cases = list(examples())
        self.assertEqual(len(cases), 8)
        for case in cases:
            truth = case["expected"]
            allowed = set(records(case["messages"]))
            self.assertTrue(
                metric(json.dumps(truth), truth, allowed, case["alternatives"])[
                    "supported"
                ]
            )
            self.assertFalse(
                metric(
                    json.dumps(dict(truth, primary_sources=[])),
                    truth,
                    allowed,
                    case["alternatives"],
                )["supported"]
            )
