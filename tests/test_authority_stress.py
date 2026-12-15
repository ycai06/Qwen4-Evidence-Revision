import json
import unittest

from authority_audit import ROOT, extraction_policy, prepare_history
from authority_extract import extract_assessment
from authority_stress import STRESS_LAYOUTS


def gated_request(case):
    policy, packet = extraction_policy(case)
    captured = []

    def capture(endpoint, messages, schema, **options):
        captured.append((messages, schema, options))
        return json.dumps(dict.fromkeys(schema["required"], 0)), {}, "stop"

    extract_assessment(policy, packet, "", generate=capture)
    (request,) = captured
    return request


class AuthorityPlacementTests(unittest.TestCase):
    def test_nonbinding_padding_does_not_change_the_gated_request(self):
        for fixture in ("authority-audit.json", "authority-transfer.json"):
            for history in json.loads((ROOT / "data" / fixture).read_text()):
                forward = gated_request(prepare_history(history, "forward"))
                for layout in STRESS_LAYOUTS:
                    with self.subTest(history=history["id"], layout=layout):
                        padded = prepare_history(history, layout)
                        self.assertEqual(gated_request(padded), forward)
