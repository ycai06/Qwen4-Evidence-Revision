import json
import unittest

from authority_audit import prepare_history
from authority_proof_replay import reference_trace, score
from benchmark import ROOT


class ProofReplayTests(unittest.TestCase):
    def test_false_conjunct_can_settle_a_capability_without_a_runtime_citation(self):
        specs = json.loads((ROOT / "data/authority-transfer.json").read_text())
        spec = next(item for item in specs if item["id"] == "node-poller")
        case = prepare_history(spec, "forward")
        trace = reference_trace(case)
        exact = case["expected"]
        shortened = dict(
            exact,
            primary_sources=sorted(
                set(exact["primary_sources"]) - set(trace["poller"]["sources"])
            ),
        )
        self.assertTrue(score(json.dumps(shortened), case, trace))
        without_switch = dict(
            shortened,
            primary_sources=sorted(
                set(shortened["primary_sources"])
                - set(trace["network_enable"]["sources"])
            ),
        )
        self.assertFalse(score(json.dumps(without_switch), case, trace))


if __name__ == "__main__":
    unittest.main()
