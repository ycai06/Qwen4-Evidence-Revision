import json
import unittest

from audit import examples
from transfer import encode, interpret, respecify


class TestTransfer(unittest.TestCase):
    def test_roundtrip(self):
        case = next(examples())
        self.assertEqual(
            json.loads(interpret(json.dumps(encode(case["answer"])))), case["answer"]
        )
        self.assertIsNone(interpret(json.dumps(case["answer"])))
        self.assertIsNone(interpret('{"edge":17,"core":null,"gate":"approve"}'))

    def test_prompt_replaces_old_contract(self):
        case = next(examples())
        transformed = respecify(case)
        self.assertEqual(transformed["messages"][-1], case["messages"][-1])
        self.assertIn('"edge"', transformed["messages"][0]["content"])
        self.assertIn('"edge"', transformed["messages"][2]["content"])
        self.assertEqual(transformed["answer"], case["answer"])
