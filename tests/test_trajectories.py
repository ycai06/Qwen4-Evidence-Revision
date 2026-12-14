import unittest

from trajectories import trajectories


class TestTrajectories(unittest.TestCase):
    def test_state_persists_across_updates(self):
        chains = list(trajectories())
        self.assertEqual(len(chains), 12)
        for _, chain in chains:
            self.assertEqual(
                [c["answer"]["decision"] for c in chain],
                ["proceed", "blocked", "blocked", "needs_evidence"],
            )
            self.assertEqual(chain[-1]["answer"]["primary_sources"], ["I3", "R1"])
            self.assertEqual(chain[-1]["answer"]["secondary_sources"], ["I4", "R2"])

    def test_related_notes_leave_controlled_outcomes_unchanged(self):
        for clean, related in zip(trajectories(), trajectories(True), strict=True):
            self.assertEqual(clean[1], related[1])
            self.assertNotEqual(clean[0][1]["content"], related[0][1]["content"])

    def test_conflicting_records_preserve_the_truth(self):
        for original, harder in zip(
            trajectories(True), trajectories(True, True), strict=True
        ):
            for first, second in zip(original[1], harder[1], strict=True):
                self.assertEqual(first["answer"], second["answer"])
                self.assertIn("Signed production manifest", second["update"]["content"])
                self.assertIn("Signed staging manifest", second["update"]["content"])
