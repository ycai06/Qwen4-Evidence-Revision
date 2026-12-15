"""Resolve explicitly scoped inventory attestations before evaluating release rules."""

from collections import defaultdict

from conditions import dependencies, review_policy

FIELDS = {
    "id",
    "issuer",
    "scope",
    "revision",
    "observed_revision",
    "facts",
    "withdraws",
}
REQUIRED = {"id", "issuer", "scope", "revision", "facts"}
LEDGER_FIELDS = {"scope", "as_of", "known_by", "ranks", "records"}


def precedes(prior, record):
    old, new = prior["revision"], record["revision"]
    old_observed, new_observed = (
        event.get("observed_revision") for event in (prior, record)
    )
    if old_observed is None or new_observed is None:
        return old < new
    return (
        old <= new
        and old_observed <= new_observed
        and (old, old_observed) != (new, new_observed)
    )


def resolve(ledger, valid_ids, required_fields):
    """Return per-field possible values and sources under an explicit authority policy.

    A higher-ranked issuer wins even if a lower-ranked issuer is newer. Among
    equally ranked issuers the highest revision wins. Ties preserve uncertainty.
    Withdrawals are field-specific and require the same issuer and scope.
    They follow the observation they withdraw in effective and recorded time. A withdrawal remains effective if the record
    containing it is itself subsequently withdrawn.
    """
    if not isinstance(ledger, dict):
        raise ValueError("authority must be a JSON object")
    if ledger.keys() - LEDGER_FIELDS:
        raise ValueError("Authority ledger contains unrecognized metadata fields")
    scope, as_of, ranks, records = (
        ledger.get(key) for key in ("scope", "as_of", "ranks", "records")
    )
    if not isinstance(scope, str) or not scope or type(as_of) is not int or as_of < 0:
        raise ValueError("Specify a nonempty scope and nonnegative as_of revision")
    known_by = ledger.get("known_by")
    if "known_by" in ledger and (type(known_by) is not int or known_by < 0):
        raise ValueError("known_by must be a nonnegative recorded revision")
    if not isinstance(ranks, dict) or not isinstance(records, list):
        raise ValueError("Specify field authority ranks and a list of records")
    if any(
        not isinstance(field, str)
        or not isinstance(ranking, dict)
        or not ranking
        or any(
            not isinstance(issuer, str)
            or not issuer
            or type(rank) is not int
            or rank < 0
            for issuer, rank in ranking.items()
        )
        for field, ranking in ranks.items()
    ):
        raise ValueError(
            "Authority ranks must map field names and issuers to nonnegative integers"
        )
    if required_fields - ranks.keys():
        raise ValueError("Each required field needs an authority ranking")

    index = {}
    for record in records:
        if not isinstance(record, dict) or not REQUIRED <= record.keys() <= FIELDS:
            raise ValueError("Malformed inventory attestation")
        identifier = record["id"]
        revision = record["revision"]
        if (
            not isinstance(identifier, str)
            or identifier not in valid_ids
            or identifier in index
        ):
            raise ValueError(
                "Inventory identifiers must be distinct existing evidence IDs"
            )
        if any(
            not isinstance(record[key], str) or not record[key]
            for key in ("issuer", "scope")
        ):
            raise ValueError("Each attestation needs an issuer and a scope")
        if type(revision) is not int or revision < 0:
            raise ValueError("Each revision must be a nonnegative integer")
        observed = record.get("observed_revision")
        if (known_by is not None or "observed_revision" in record) and (
            type(observed) is not int or observed < 0
        ):
            raise ValueError(
                "Historical replay requires a recorded revision for each attestation"
            )
        facts = record["facts"]
        withdrawals = record.get("withdraws", {})
        if (
            not isinstance(facts, dict)
            or any(
                name not in ranks
                or (value is not None and type(value) not in (str, bool, int))
                for name, value in facts.items()
            )
            or not isinstance(withdrawals, dict)
            or any(
                name not in ranks
                or not isinstance(targets, list)
                or not targets
                or any(not isinstance(target, str) for target in targets)
                for name, targets in withdrawals.items()
            )
        ):
            raise ValueError("Invalid field values or withdrawal targets")
        index[identifier] = record

    candidates = defaultdict(list)
    withdrawn = defaultdict(set)
    withdrawals_by_field = defaultdict(set)
    for identifier, record in index.items():
        issuer, revision = record["issuer"], record["revision"]
        applicable = (
            record["scope"] == scope
            and revision <= as_of
            and (known_by is None or record["observed_revision"] <= known_by)
        )
        for field, targets in record.get("withdraws", {}).items():
            for target in targets:
                prior = index.get(target)
                if (
                    prior is None
                    or prior["scope"] != record["scope"]
                    or prior["issuer"] != issuer
                    or not precedes(prior, record)
                    or field not in prior["facts"]
                    or issuer not in ranks[field]
                ):
                    raise ValueError(f"Invalid withdrawal of {field} in {identifier}")
            if applicable:
                withdrawn[field].update(targets)
                withdrawals_by_field[field].add(identifier)
        if applicable:
            for field, value in record["facts"].items():
                if issuer in ranks[field]:
                    rank = (ranks[field][issuer], revision)
                    candidates[field].append((rank, identifier, value))

    facts = {}
    trace = {}
    for field in sorted(required_fields):
        eligible = [
            item for item in candidates[field] if item[1] not in withdrawn[field]
        ]
        winners = []
        if eligible:
            winning_rank = max(item[0] for item in eligible)
            winners = sorted(
                (identifier, value)
                for rank, identifier, value in eligible
                if rank == winning_rank
            )
        unique = {(type(value), value): value for _, value in winners}
        sources = sorted(
            {identifier for identifier, _ in winners} | withdrawals_by_field[field]
        )
        trace[field] = dict(
            values=list(unique.values()) or [None],
            sources=sources,
            selected=[identifier for identifier, _ in winners],
            withdrawn=sorted(withdrawn[field]),
            state="missing"
            if not unique
            else "conflict"
            if len(unique) > 1
            else "unresolved"
            if (type(None), None) in unique
            else "selected",
        )
        facts[field] = {key: trace[field][key] for key in ("values", "sources")}
    return facts, trace


def assess(policy, valid_ids):
    if not isinstance(policy, dict):
        raise ValueError("authority_policy must be a JSON object")
    rules = policy.get("rules")
    if (
        not isinstance(rules, dict)
        or set(rules) != {"primary", "secondary"}
        or any(not isinstance(rule, dict) for rule in rules.values())
    ):
        raise ValueError("Provide exactly the primary and secondary capability rules")
    fields = set().union(
        *(dependencies(rule.get("condition")) for rule in rules.values())
    )
    facts, trace = resolve(policy.get("authority"), valid_ids, fields)
    assessment = review_policy(
        dict(initial_facts=facts, rules=rules), valid_ids, allow_missing_sources=True
    )
    return assessment, trace
