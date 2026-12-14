import json
import unittest
from unittest.mock import patch

from review import adjudicate, check_update_link, prepare, run


class TestReview(unittest.TestCase):
    def test_result(self):
        packet = {"R1": "Release note", "I1": "Inventory"}
        raw = json.dumps(
            dict(
                primary="no",
                secondary="unknown",
                decision="proceed",
                primary_sources=["R1", "I1"],
                secondary_sources=["R1", "I1"],
            )
        )
        self.assertEqual(adjudicate(raw, packet)["decision"], "blocked")
        with self.assertRaises(ValueError):
            adjudicate(raw.replace("I1", "wrong"), packet)

    def test_conflicting_evidence_id(self):
        with self.assertRaises(ValueError):
            prepare(
                {"initial": "[A1] first\n[A2] second", "update": "[A1] contradiction"}
            )

    def test_reject_citations_only_from_the_initial_packet(self):
        assessment = {
            "primary_sources": ["R1", "I1"],
            "secondary_sources": ["R2", "I1"],
        }
        spec = {"update": "[I2] Primary production is 22.16.0."}
        with self.assertRaises(ValueError):
            check_update_link(assessment, spec)
        check_update_link(assessment, dict(spec, update_affects_evidence=False))
        check_update_link(dict(assessment, primary_sources=["R1", "I2"]), spec)

    def test_retry_on_missing_update_record_then_check_status_only(self):
        spec = dict(
            initial="Primary needs native glob. Secondary needs require.\n[A1] 22.17.0\n[A2] 20.19.0\n[R1] Primary release\n[R2] Secondary release",
            update="[B1] Primary is on 22.16.0.",
        )
        stale = dict(
            primary="no",
            secondary="yes",
            decision="blocked",
            primary_sources=["A1", "R1"],
            secondary_sources=["A2", "R2"],
        )
        repaired = dict(stale, primary_sources=["B1", "R1"])
        with patch(
            "review.complete",
            side_effect=[
                (json.dumps(stale), {"prompt_tokens": 4}, "stop"),
                (json.dumps(repaired), {"prompt_tokens": 5}, "stop"),
                (
                    json.dumps({"primary": "no", "secondary": "yes"}),
                    {"prompt_tokens": 6},
                    "stop",
                ),
            ],
        ) as model:
            result = run(spec, "http://localhost", "auto")
        self.assertEqual(result["assessment"]["primary_sources"], ["B1", "R1"])
        self.assertEqual(result["usage"]["prompt_tokens"], 15)
        self.assertEqual(model.call_count, 3)

    def test_multiple_sources_are_opt_in(self):
        packet = dict(
            N1="Rule", N2="Exception", I1="Current state", R2="Secondary rule"
        )
        raw = json.dumps(
            dict(
                primary="no",
                secondary="yes",
                decision="blocked",
                primary_sources=["N1", "N2", "I1"],
                secondary_sources=["R2", "I1"],
            )
        )
        with self.assertRaises(ValueError):
            adjudicate(raw, packet)
        self.assertEqual(
            adjudicate(raw, packet, max_sources=3)["primary_sources"],
            ["I1", "N1", "N2"],
        )
