import unittest
from unittest.mock import patch

from context_budget import verify_budget
from review import run


class TestContextBudget(unittest.TestCase):
    def test_report_exact_prompt_and_room_for_completion(self):
        with patch("context_budget.count_prompt", return_value=600):
            self.assertEqual(verify_budget("http://localhost", [], 1024, 384), 600)
            with self.assertRaises(ValueError):
                verify_budget("http://localhost", [], 900, 384)

    def test_oversized_review_does_not_call_model(self):
        inputs = dict(
            initial="[A1] Release rule.\n[A2] Initial versions.",
            update="[A3] Corrected versions.",
            context_tokens=800,
        )
        with (
            patch("review.verify_budget", side_effect=ValueError("Oversized packet")),
            patch("review.complete") as model,
        ):
            with self.assertRaisesRegex(ValueError, "Oversized packet"):
                run(inputs, "http://localhost", "auto")
        model.assert_not_called()
