import json
import unittest

from analyze import metrics
from benchmark import (
    FAMILIES,
    SYSTEM,
    availability,
    cases,
    gold,
    messages_for,
    release_card,
    score,
    version,
)
from ledger import ledger_cases


class TestBenchmark(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.short = list(cases())
        cls.ledger = list(
            ledger_cases(
                cls.short,
                FAMILIES,
                version,
                availability,
                release_card,
                gold,
                SYSTEM,
                layout="middle",
                padding=4,
            )
        )

    def test_dataset(self):
        for corpus in (self.short, self.ledger):
            self.assertEqual(len(corpus), len({r["id"] for r in corpus}))
            self.assertEqual(
                len(corpus), len({json.dumps(r["messages"]) for r in corpus})
            )
            for row in corpus:
                self.assertEqual(
                    row["answer"]["primary"] == "unknown", row["change"] == "unknown"
                )
                for citations in (
                    row["answer"]["primary_sources"],
                    row["answer"]["secondary_sources"],
                ):
                    self.assertEqual(len(set(citations) & row["provenance"].keys()), 1)
                    self.assertTrue(
                        all(f"[{item}]" in str(row["messages"]) for item in citations)
                    )

    def test_split(self):
        names = {
            split: {r["family"] for r in self.ledger if r["split"] == split}
            for split in ("train", "dev", "test")
        }
        self.assertFalse(names["train"] & names["test"])
        self.assertFalse(names["dev"] & names["test"])

    def test_revision(self):
        initial = json.loads(self.ledger[0]["messages"][2]["content"])
        row = self.ledger[0]
        self.assertEqual(row["change"], "flip")
        self.assertNotEqual(initial["primary"], row["answer"]["primary"])
        self.assertEqual(initial["secondary"], row["answer"]["secondary"])
        self.assertEqual(
            initial["secondary_sources"], row["answer"]["secondary_sources"]
        )
        self.assertIn("Worksheet", row["messages"][3]["content"])

    def test_abstention_with_removal(self):
        feature = FAMILIES["python"]["features"][0]
        self.assertEqual(availability(feature, ["3.11", "3.12"]), "unknown")
        self.assertEqual(availability(feature, ["3.12", "3.13"]), "no")

    def test_score(self):
        expected = self.short[0]["answer"]
        self.assertTrue(score(json.dumps(expected), expected)["exact"])
        fenced = "```json\n" + json.dumps(expected) + "\n```"
        result = {"raw": fenced, "expected": expected, "score": score(fenced, expected)}
        self.assertEqual(metrics(result)["supported"], 1)
        self.assertEqual(metrics(result)["exact"], 0)
        self.assertFalse(score("null", expected)["json"])
        self.assertFalse(
            score(json.dumps(dict(expected, unexpected="value")), expected)["exact"]
        )

    def test_fresh(self):
        row = self.ledger[0]
        fresh = messages_for(row, "fresh")
        self.assertEqual(len(fresh), 2)
        self.assertTrue(fresh[1]["content"].endswith(row["messages"][-1]["content"]))
        self.assertTrue(
            messages_for(row, "checklist")[-1]["content"].startswith(
                row["messages"][-1]["content"]
            )
        )
