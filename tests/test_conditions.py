import unittest

from conditions import infer, parse_version, review_policy


class TestConditions(unittest.TestCase):
    def test_repeated_fact_stays_correlated(self):
        rule = dict(
            condition={
                "all": [
                    {"field": "version", "at_least": "1.88"},
                    {"field": "version", "before": "1.88.0"},
                ]
            },
            sources=["R1"],
        )
        facts = {"version": {"values": ["1.87", "1.88.0"], "sources": ["I1"]}}
        self.assertEqual(infer(rule, facts, {"R1", "I1"}), ("no", ["I1", "R1"]))
        self.assertEqual(parse_version("1.88"), parse_version("1.88.0"))

    def test_unknown_is_blocked_when_independent_requirement_fails(self):
        policy = dict(
            initial_facts={
                "compiler": {"values": ["1.88.0"], "sources": ["I1"]},
                "edition": {"values": ["2024"], "sources": ["I1"]},
            },
            confirmed_updates={
                "edition": {"values": ["2021"], "sources": ["I2"]},
                "compiler": {"values": ["1.86.0", "1.88.0"], "sources": ["I3"]},
            },
            rules=dict(
                primary=dict(
                    condition={
                        "all": [
                            {"field": "compiler", "at_least": "1.88.0"},
                            {"field": "edition", "equals": "2024"},
                        ]
                    },
                    sources=["R1"],
                ),
                secondary=dict(
                    condition={"field": "compiler", "at_least": "1.87.0"},
                    sources=["R2"],
                ),
            ),
        )
        output = review_policy(policy, {"I1", "I2", "I3", "R1", "R2"})
        self.assertEqual(
            (output["primary"], output["secondary"], output["decision"]),
            ("no", "unknown", "blocked"),
        )
        self.assertNotIn("I1", output["primary_sources"])
        self.assertIn("I2", output["primary_sources"])
        with self.assertRaises(ValueError):
            review_policy(policy, {"I1", "I3", "R1", "R2"})
