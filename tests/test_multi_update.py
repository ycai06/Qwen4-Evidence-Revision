import json
import unittest

from multi_update import examples, sample_balanced


class TestMultiUpdate(unittest.TestCase):
    def test_scope_citations(self):
        for row in examples(["git"]):
            previous = json.loads(row["messages"][2]["content"])
            for side in ("primary", "secondary"):
                diff = previous[f"{side}_sources"] != row["answer"][f"{side}_sources"]
                self.assertEqual(diff, row["scope"] in (side, "both"))
                if not diff:
                    self.assertEqual(previous[side], row["answer"][side])

    def test_sample_balances_and_holds_out_families(self):
        train = sample_balanced(["python", "postgresql", "git"], 12, 524)
        test = sample_balanced(["go", "rust"], 2, 829)
        self.assertEqual(len(train), 432)
        self.assertEqual(len(test), 48)
        self.assertFalse({r["family"] for r in train} & {r["family"] for r in test})
