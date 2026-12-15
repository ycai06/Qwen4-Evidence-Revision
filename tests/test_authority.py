import json
import unittest
from pathlib import Path
from unittest.mock import patch

from authority import assess, resolve
from authority_audit import prepare_history
from authority_extract import anchored_candidates, candidates, extract_assessment
from review import run


def record(key, issuer, revision, facts, scope="live", **extra):
    return dict(
        id=key, issuer=issuer, revision=revision, scope=scope, facts=facts, **extra
    )


def rules():
    return dict(
        primary=dict(sources=["p"], condition={"field": "writer", "at_least": "3.37"}),
        secondary=dict(
            sources=["s"], condition={"field": "reader", "at_least": "3.35"}
        ),
    )


def policy(*records):
    return dict(
        rules=rules(),
        authority=dict(
            scope="live",
            as_of=7,
            ranks={
                field: dict(probe=2, peer=2, catalog=1)
                for field in ("reader", "writer")
            },
            records=list(records),
        ),
    )


class AuthorityTests(unittest.TestCase):
    def test_ignore_other_scope_cutoff_and_later_lower_authority(self):
        spec = policy(
            record("old", "probe", 3, {"writer": "3.35", "reader": "3.36"}),
            record("governing", "probe", 4, {"writer": "3.37"}),
            record("forecast", "catalog", 7, {"writer": "3.33"}),
            record("after-cutoff", "peer", 8, {"writer": "3.29"}),
            record("other-environment", "peer", 7, {"writer": "3.29"}, scope="canary"),
        )
        ids = {"p", "s", *(item["id"] for item in spec["authority"]["records"])}
        for direction in (list, reversed):
            spec["authority"]["records"] = list(direction(spec["authority"]["records"]))
            answer, provenance = assess(spec, ids)
            self.assertEqual("proceed", answer["decision"])
            self.assertEqual(["governing", "p"], answer["primary_sources"])
            self.assertEqual(["old", "s"], answer["secondary_sources"])
            self.assertEqual(["governing"], provenance["writer"]["selected"])

    def test_withdrawal_survives_retraction_of_a_partial_replacement(self):
        spec = policy(
            record("old", "probe", 3, {"writer": "3.37", "reader": "3.32"}),
            record(
                "fix", "probe", 4, {"writer": "3.36"}, withdraws={"writer": ["old"]}
            ),
            record("cancel", "probe", 5, {}, withdraws={"writer": ["fix"]}),
        )
        answer, provenance = assess(spec, {"p", "s", "old", "fix", "cancel"})
        self.assertEqual("unknown", answer["primary"])
        self.assertEqual("no", answer["secondary"])
        self.assertEqual(["cancel", "fix", "p"], answer["primary_sources"])
        self.assertEqual(["fix", "old"], provenance["writer"]["withdrawn"])
        self.assertEqual("blocked", answer["decision"])

    def test_cross_scope_foreign_or_novel_withdrawals_fail(self):
        old = record("old", "probe", 3, {"writer": "3.37"})
        for bad in (
            record("bad", "peer", 6, {}, withdraws={"writer": ["old"]}),
            record("bad", "probe", 6, {}, "canary", withdraws={"writer": ["old"]}),
            record("bad", "probe", 3, {}, withdraws={"writer": ["old"]}),
            record("bad", "probe", 6, {}, withdraws={"reader": ["old"]}),
            record("bad", "probe", 6, {}, withdraws={"writer": ["absent"]}),
        ):
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(ValueError, "Invalid withdrawal"):
                    assess(policy(old, bad), {"old", "bad", "p", "s"})

    def test_tied_sources_only_change_a_status_when_values_cross_its_boundary(self):
        spec = policy(
            record("a", "probe", 3, {"writer": "3.36", "reader": "3.36"}),
            record("b", "peer", 3, {"writer": "3.37", "reader": "3.40"}),
        )
        answer, provenance = assess(spec, {"a", "b", "p", "s"})
        self.assertEqual(("unknown", "yes"), (answer["primary"], answer["secondary"]))
        self.assertEqual(["a", "b", "p"], answer["primary_sources"])
        self.assertEqual("conflict", provenance["reader"]["state"])

    def test_missing_field_cites_the_rule_and_exposes_missing_state(self):
        answer, provenance = assess(
            policy(record("a", "probe", 3, {"writer": "3.37"})), {"a", "p", "s"}
        )
        self.assertEqual(["s"], answer["secondary_sources"])
        self.assertEqual("missing", provenance["reader"]["state"])
        self.assertEqual("needs_evidence", answer["decision"])

    def test_retroactive_correction_replays_at_a_fixed_effective_revision(self):
        spec = policy(
            record(
                "original",
                "probe",
                4,
                {"writer": "3.37", "reader": "3.35"},
                observed_revision=4,
            ),
            record(
                "correction",
                "probe",
                4,
                {"writer": "3.36"},
                observed_revision=6,
                withdraws={"writer": ["original"]},
            ),
        )
        ids = {"p", "s", "original", "correction"}
        spec["authority"]["known_by"] = 5
        incident, _ = assess(spec, ids)
        spec["authority"]["known_by"] = 6
        hindsight, _ = assess(spec, ids)
        self.assertEqual("proceed", incident["decision"])
        self.assertEqual("blocked", hindsight["decision"])
        self.assertEqual(["correction", "p"], hindsight["primary_sources"])
        self.assertEqual(incident["secondary_sources"], hindsight["secondary_sources"])

    def test_recorded_cutoff_and_effective_cutoff_are_independent(self):
        spec = policy(
            record(
                "active",
                "probe",
                3,
                {"writer": "3.36", "reader": "3.35"},
                observed_revision=2,
            ),
            record("future", "probe", 8, {"writer": "3.40"}, observed_revision=4),
        )
        spec["authority"]["known_by"] = 5
        result, _ = assess(spec, {"p", "s", "active", "future"})
        self.assertEqual("no", result["primary"])
        without_recording_time = policy(record("a", "probe", 3, {"writer": "3.40"}))
        without_recording_time["authority"]["known_by"] = 5
        with self.assertRaisesRegex(ValueError, "recorded revision"):
            assess(without_recording_time, {"p", "s", "a"})

    def test_ranking_is_validated_before_processing(self):
        with self.assertRaisesRegex(ValueError, "Authority ranks"):
            resolve(
                dict(
                    scope="live", as_of=7, ranks={"reader": {"probe": True}}, records=[]
                ),
                {"p"},
                {"reader"},
            )

    def test_explicit_null_recorded_cutoff_is_rejected(self):
        spec = policy(
            record("recent", "probe", 7, {"writer": "3.40"}, observed_revision=7)
        )
        spec["authority"]["known_by"] = None
        with self.assertRaisesRegex(ValueError, "known_by"):
            assess(spec, {"p", "s", "recent"})

    def test_fixtures_match_human_annotations_under_record_permutation(self):
        for path in ("data/authority-audit.json", "data/authority-transfer.json"):
            for item in json.loads(Path(path).read_text()):
                for layout in ("forward", "reverse"):
                    with self.subTest(id=item["id"], layout=layout):
                        case = prepare_history(item, layout)
                        records = [
                            {key: value for key, value in item.items() if key != "text"}
                            for item in case["records"]
                        ]
                        result, _ = assess(
                            dict(
                                rules=case["rules"],
                                authority=case["ledger"] | {"records": records},
                            ),
                            case["evidence_ids"],
                        )
                        self.assertEqual(case["expected"], result)

    def test_replay_fixtures_match_both_manual_reference_windows(self):
        fixtures = json.loads(Path("data/authority-replay.json").read_text())
        for item in fixtures:
            for layout in ("incident", "hindsight"):
                case = prepare_history(item, layout)
                with self.subTest(case=case["id"], layout=layout):
                    records = [
                        {key: value for key, value in record.items() if key != "text"}
                        for record in case["records"]
                    ]
                    result, _ = assess(
                        {
                            "rules": case["rules"],
                            "authority": case["ledger"] | {"records": records},
                        },
                        case["evidence_ids"],
                    )
                    self.assertEqual(case["expected"], result)

    def test_record_placement_adds_only_unbinding_observations(self):
        item = json.loads(Path("data/authority-transfer.json").read_text())[0]
        cases = [
            prepare_history(item, f"{layout}-64")
            for layout in ("early", "middle", "late")
        ]
        self.assertEqual(
            1, len({tuple(sorted(case["update"].splitlines())) for case in cases})
        )
        for case in cases:
            rows = [
                {k: v for k, v in record.items() if k != "text"}
                for record in case["records"]
            ]
            result, _ = assess(
                {
                    "rules": case["rules"],
                    "authority": case["ledger"] | {"records": rows},
                },
                case["evidence_ids"],
            )
            self.assertEqual(case["expected"], result)


def envelopes(*records):
    spec = policy(*records)
    for row in spec["authority"]["records"]:
        row["fields"] = list(row.pop("facts"))
    return spec


class ExtractionTests(unittest.TestCase):
    def setUp(self):
        self.spec = envelopes(
            record("active", "probe", 4, {"writer": None, "reader": None}),
            record("ignored", "catalog", 7, {"reader": None}),
        )
        self.packet = {
            "p": "Strict tables",
            "s": "Returning",
            "active": "Writer 3.37.1, reader 3.35.1. Planned 3.42.0.",
            "ignored": "The catalog says 3.34.0.",
        }

    def test_selected_spans_are_literal_and_do_not_use_lower_authority(self):
        def model(endpoint, messages, schema, **other):
            self.assertNotIn("3.34.0", messages[0]["content"])
            self.assertEqual(["v1", "v2"], schema["required"])
            return '{"v1":2, "v2":1}', {"prompt_tokens": 71}, "stop"

        result = extract_assessment(
            self.spec, self.packet, "http://localhost", generate=model
        )
        self.assertEqual("proceed", result["assessment"]["decision"])
        for value in result["extracted_spans"]["active"].values():
            self.assertEqual(
                value["literal"], self.packet["active"][value["start"] : value["end"]]
            )

    def test_abstention_does_not_substitute_lower_authority(self):
        def model(*args, **kwargs):
            return '{"v1":0,"v2":1}', {}, "stop"

        result = extract_assessment(self.spec, self.packet, "", generate=model)
        self.assertEqual("unknown", result["assessment"]["secondary"])
        self.assertEqual(["active", "s"], result["assessment"]["secondary_sources"])

    def test_out_of_range_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "outside the evidence"):
            extract_assessment(
                self.spec,
                self.packet,
                "",
                generate=lambda *args, **kw: ('{"v1":9,"v2":2}', {}, "stop"),
            )

    def test_incomplete_or_duplicate_extractor_response_is_rejected(self):
        for raw, finish in (
            (None, "length"),
            ('{"v1":2,"v2":1}', "length"),
            ('{"v1":0,"v1":2,"v2":1}', "stop"),
        ):
            with self.subTest(raw=raw, finish=finish):
                with self.assertRaises(ValueError):
                    extract_assessment(
                        self.spec,
                        self.packet,
                        "",
                        generate=lambda *args, **kw: (raw, {}, finish),
                    )

    def test_grouped_integer_is_extracted_as_a_single_span(self):
        text = "Quota observed as 1,025."
        self.assertEqual(
            [(1025, "1,025")],
            [(item["value"], item["literal"]) for item in candidates(text, int)],
        )

    def test_literal_candidates_do_not_match_substrings_of_a_version(self):
        value = "C# 10 not 11.2.0. The next one is v18."
        self.assertEqual(
            ["10", "11.2.0", "v18"],
            [item["literal"] for item in candidates(value, "version")],
        )
        value = 'Switch reads off, not "custom".'
        self.assertEqual(
            ["off", "custom"], [item["value"] for item in candidates(value, str)]
        )

    def test_version_extraction_rejects_prerelease_and_vendor_suffixes(self):
        text = "Choices were v3.5.0-rc2, 3.6.0+vendor, 1.30.0-1.31.0, and v3.4.2."
        self.assertEqual(
            ["3.4.2"], [item["value"] for item in candidates(text, "version")]
        )

    def test_aliases_keep_version_literals_in_field_specific_clauses(self):
        text = "The installer reads Compose 2.20.3. Playback reads 2.16.0; 2.20.3 was the installer's binary."
        self.assertEqual(
            ["2.20.3", "2.20.3"],
            [
                item["value"]
                for item in anchored_candidates(text, "version", ["installer"])
            ],
        )
        self.assertEqual(
            ["2.16.0"],
            [
                item["value"]
                for item in anchored_candidates(text, "version", ["playback"])
            ],
        )
        self.assertEqual([], anchored_candidates(text, "version", ["build-workflow"]))

    def test_review_uses_trusted_envelopes_and_preserves_priors_for_old_cli(self):
        spec = dict(
            initial="[p] Strict tables\n[s] Returning",
            update=f"[active] {self.packet['active']}\n[ignored] {self.packet['ignored']}",
            authority_policy=self.spec,
            extract_authority_values=True,
        )
        with patch(
            "review.complete", return_value=('{"v1":2, "v2":1}', {}, "stop")
        ) as generate:
            result = run(spec, "", "auto")
        self.assertEqual("scoped-authority-extraction", result["method"])
        self.assertEqual("proceed", result["assessment"]["decision"])
        self.assertEqual({"p", "s", "active"}, set(result["cited_records"]))
        self.assertEqual(1, generate.call_count)


if __name__ == "__main__":
    unittest.main()
