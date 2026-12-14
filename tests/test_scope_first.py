import unittest

from scope_first import resolve


class TestScopeFirst(unittest.TestCase):
    def test_current_scope_does_not_discard_earlier_evidence(self):
        initial = {"R1": "release one", "R2": "release two", "I1": "original state"}
        updates = {"I2": "first state changed"}
        prediction = dict(
            primary=dict(release_id="R1", initial_id="I1", update_id="I2"),
            secondary=dict(release_id="R2", initial_id="I1", update_id=""),
        )
        self.assertEqual(
            resolve(prediction, initial, updates),
            dict(primary_sources=["I2", "R1"], secondary_sources=["I1", "R2"]),
        )
        prediction["secondary"]["update_id"] = "I1"
        with self.assertRaises(ValueError):
            resolve(prediction, initial, updates)
