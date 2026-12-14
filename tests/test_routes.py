import unittest

from routes import examples, solve, validate_plan


class TestRoutes(unittest.TestCase):
    def test_cases(self):
        outcomes = {case["id"]: case["expected"] for case in examples()}
        self.assertEqual(len(outcomes), 12)
        self.assertEqual(outcomes["node-bundler-ambiguous"], "prebuilt")
        self.assertEqual(outcomes["ts-typechecking-missing-lib"], "verify")
        self.assertEqual(outcomes["django-generated-older"], "blocked")
        self.assertEqual(outcomes["numpy-migration-older"], "function-cast")

    def test_blocked_beats_unknown_for_route(self):
        outcome, _ = solve(
            [dict(name="release", cost=1, requires=["a", "b"])],
            dict(a="no", b="unknown"),
        )
        self.assertEqual(outcome, "blocked")

    def test_reject_unknown_dependency_in_live_plan(self):
        spec = dict(
            requirements={"a": "first"},
            routes=[dict(name="release", cost=1, requires=["missing"])],
            release_evidence="rule",
            initial="before",
            update="after",
        )
        with self.assertRaises(ValueError):
            validate_plan(spec)
        spec["routes"][0]["requires"] = ["a"]
        self.assertEqual(validate_plan(spec)[0], {"a": "first"})
