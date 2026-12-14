"""Plot the held-out and hand-written BF16 comparisons from saved results."""

import argparse
from pathlib import Path

from analyze import metrics
from benchmark import ROOT, rows

CONDITIONS = (
    ("Stock", "", "base-stock"),
    ("Checklist", "", "base-checklist"),
    ("Revision LoRA", "", "tuned-stock"),
    ("Format-only LoRA", "control", "tuned-stock"),
    ("Scope-diverse LoRA", "scope-diversity", "tuned-stock"),
)


def chart(cloud, output):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.1), sharey=True)
    for ax, split, title in zip(
        axes,
        ("test", "audit"),
        ("Generated, unseen software families", "Hand-written revision audit"),
        strict=True,
    ):
        for idx, (name, folder, stem) in enumerate(CONDITIONS):
            filename = ("audit-" if split == "audit" else "") + stem + ".jsonl"
            subset = [r for r in rows(cloud / folder / filename) if r["split"] == split]
            if not subset:
                continue
            n = len(subset)
            correct = sum(metrics(row)["supported"] for row in subset)
            x = 100 * correct / n
            shade = "#161616" if folder or "LoRA" in name else "#767676"
            ax.barh(idx, x, color=shade, height=0.62)
            ax.text(min(x + 2, 104), idx, f"{correct}/{n}", va="center", fontsize=9)
        ax.set_title(title, loc="left", fontsize=11, pad=14)
        ax.set_xlim(0, 115)
        ax.set_xticks(range(0, 101, 25))
        ax.set_xlabel("Fully supported decisions (%)")
        ax.set_yticks(range(len(CONDITIONS)), [item[0] for item in CONDITIONS])
        ax.grid(axis="x", color="#dddddd", linewidth=0.7)
        ax.set_axisbelow(True)
        ax.spines[["right", "top", "left"]].set_visible(False)
        ax.tick_params(axis="y", length=0)
    axes[0].invert_yaxis()
    fig.suptitle(
        "Evidence revision on Qwen4-35B-A3B",
        x=0.13,
        ha="left",
        weight="bold",
        fontsize=14,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.91))
    fig.savefig(output, dpi=190, bbox_inches="tight")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--cloud", type=Path, default=ROOT / "runs" / "cloud-01")
    args = parser.parse_args()
    chart(args.cloud, args.output)
