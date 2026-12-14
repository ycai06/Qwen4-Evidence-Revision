"""Resolve structured signed inventory records before asking the model to reason."""

import re
from dataclasses import dataclass

from benchmark import decision

REGISTRY = re.compile(
    r"Asset register: live edge is (X\d+), live core is (X\d+), staging edge is (X\d+)\."
)
SIGNED = re.compile(
    r"^Signed Inventory(?: for|,) (X\d+), generation (\d+)(?:, version|\. Actual version:) (.+)\.$"
)


@dataclass(frozen=True)
class Inventory:
    evidence_id: str
    asset: str
    generation: int
    version_text: str


def resolve(record_map, assets):
    candidates = {asset: [] for asset in assets}
    for evidence_id, text in record_map.items():
        match = SIGNED.fullmatch(text)
        if match is None:
            continue
        asset, generation, version = match.groups()
        if asset not in assets:
            continue
        candidates[asset].append(
            Inventory(evidence_id, asset, int(generation), version)
        )
    winners = []
    for asset in assets:
        group = candidates[asset]
        if not group:
            return None
        latest = max(item.generation for item in group)
        finalists = [item for item in group if item.generation == latest]
        if len({item.version_text for item in finalists}) != 1:
            return None
        winners.append(min(finalists, key=lambda item: item.evidence_id))
    return winners


def compile_prompt(case, source_records, plan):
    registry = REGISTRY.search(plan)
    if registry is None:
        return None
    assets = registry.groups()[:2]
    selected = resolve(source_records, assets)
    if selected is None:
        return None
    primary, secondary = selected
    release_notes = [
        f"[{name}] {text}"
        for name, text in source_records.items()
        if re.fullmatch(r"R\d+", name) and text.startswith("Version ")
    ]
    if not release_notes:
        return None
    evidence = "\n".join(
        release_notes
        + [
            f"Primary governing inventory [{primary.evidence_id}]: {source_records[primary.evidence_id]}",
            f"Secondary governing inventory [{secondary.evidence_id}]: {source_records[secondary.evidence_id]}",
        ]
    )
    return [
        case["messages"][0],
        dict(
            role="user",
            content=f"{plan}\n\n{evidence}\n\nAssess both capabilities and the deployment decision.",
        ),
    ], selected


REQUIREMENTS = re.compile(
    r"Primary is live edge and requires (.+)\. Secondary is live core and requires (.+)\.$",
    re.MULTILINE,
)
RELEASE = re.compile(r"^Version (\d+(?:\.\d+)*) (first supports|removes) (.+)\.$")
VERSIONS = re.compile(r"^\d+(?:\.\d+)*(?: or \d+(?:\.\d+)*)*$")


def numeric(version_text):
    parts = [int(part) for part in version_text.split(".")]
    while len(parts) > 1 and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def structured_assessment(case, packet, plan):
    """Evaluate a packet that uses the explicit inventory and release-note record forms."""
    compiled = compile_prompt(case, packet, plan)
    requirement = REQUIREMENTS.search(plan)
    if compiled is None or requirement is None:
        return None
    _, installed = compiled
    findings = {}
    for side, requested, record in zip(
        ("primary", "secondary"), requirement.groups(), installed, strict=True
    ):
        release_matches = [
            (evidence_id, match.groups())
            for evidence_id, text in packet.items()
            if (match := RELEASE.fullmatch(text)) is not None and match[3] == requested
        ]
        if len(release_matches) != 1 or VERSIONS.fullmatch(record.version_text) is None:
            return None
        release_id, (minimum, operation, _) = release_matches[0]
        threshold = numeric(minimum)
        supported = {
            (numeric(each) >= threshold) == (operation == "first supports")
            for each in record.version_text.split(" or ")
        }
        label = "unknown" if len(supported) > 1 else "yes" if supported.pop() else "no"
        findings[side] = label
        findings[f"{side}_sources"] = sorted((release_id, record.evidence_id))
    findings["decision"] = decision(findings["primary"], findings["secondary"])
    return findings
