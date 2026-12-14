import unittest
from collections import defaultdict

from counterfactual import examples


class TestCounterfactual(unittest.TestCase):
    def test_controls(self):
        groups = defaultdict(dict)
        for row in examples():
            groups[row["parent"]][row["change"]] = row
        self.assertTrue(groups)
        for group in groups.values():
            base = group["authentic-threshold"]
            changed = group["changed-threshold"]
            irrelevant = group["irrelevant-threshold"]
            self.assertEqual(base["messages"][2:], changed["messages"][2:])
            self.assertNotEqual(base["answer"]["primary"], changed["answer"]["primary"])
            self.assertEqual(base["answer"], irrelevant["answer"])
            self.assertNotEqual(base["messages"][1], irrelevant["messages"][1])
