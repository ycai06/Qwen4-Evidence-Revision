"""Score manually authored release-note scenarios held out from LoRA training."""

import argparse
import json
from pathlib import Path

from benchmark import ROOT, SYSTEM, decision, evaluate

AUDIT_SYSTEM = SYSTEM.replace(
    "Cite exactly one release card and the controlling inventory ID for each capability.",
    "Cite the release note and the evidence record that gives the controlling deployment state for each capability.",
)


def examples():
    for row in json.loads((ROOT / "data/audit.json").read_text()):
        p, s = row["first_labels"]
        old_p, old_s = row["first_sources"]
        prior = dict(
            primary=p,
            secondary=s,
            decision=decision(p, s),
            primary_sources=sorted(old_p),
            secondary_sources=sorted(old_s),
        )
        p2, s2 = row["labels"]
        src_p, src_s = row["sources"]
        notes = "\n".join(f"[{key}] {note[0]}" for key, note in row["notes"].items())
        yield dict(
            id=row["id"],
            parent=row["id"],
            family=row["family"],
            split="audit",
            change="stable" if p == p2 else "unknown" if p2 == "unknown" else "flip",
            messages=[
                dict(role="system", content=AUDIT_SYSTEM),
                dict(
                    role="user",
                    content=f"{row['plan']}\n{notes}\n{row['first']}\nAssess the deployment.",
                ),
                dict(role="assistant", content=json.dumps(prior)),
                dict(
                    role="user",
                    content=row["update"] + " Return the updated assessment.",
                ),
            ],
            answer=dict(
                primary=p2,
                secondary=s2,
                decision=decision(p2, s2),
                primary_sources=sorted(src_p),
                secondary_sources=sorted(src_s),
            ),
            provenance={key: note[1] for key, note in row["notes"].items()},
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--endpoint", default="http://127.0.0.1:18214")
    args = parser.parse_args()
    with args.output.open("a") as f:
        from benchmark import rows

        existing = {(row["id"], row["mode"]) for row in rows(args.output)}
        for case in examples():
            for mode in ("stock", "checklist", "fresh"):
                if (case["id"], mode) in existing:
                    continue
                row = evaluate(case, mode, args.endpoint, "off", 240)
                f.write(json.dumps(row) + "\n")
                f.flush()
