"""Evaluate explicitly encoded release rules against confirmed inventory facts."""

import itertools
import math
import re

from benchmark import decision

VERSION = re.compile(r"\d+(?:\.\d+)*")
LOGICAL = {"all", "any", "not"}
COMPARATORS = {"equals", "at_least", "before"}


def parse_version(value):
    if not isinstance(value, str) or not VERSION.fullmatch(value):
        raise ValueError(f"Expected a dotted numeric version, got {value!r}")
    numbers = [int(part) for part in value.split(".")]
    while len(numbers) > 1 and numbers[-1] == 0:
        numbers.pop()
    return tuple(numbers)


def dependencies(expr):
    if not isinstance(expr, dict):
        raise ValueError("Conditions must be JSON objects")
    keys = expr.keys()
    operand = keys & LOGICAL
    if operand:
        if len(keys) != 1:
            raise ValueError("A logical condition must have exactly one operator")
        operation = next(iter(operand))
        terms = expr[operation]
        if operation == "not":
            return dependencies(terms)
        if not isinstance(terms, list) or not terms:
            raise ValueError(f"{operation} requires a nonempty list")
        return set().union(*(dependencies(term) for term in terms))
    operation = keys & COMPARATORS
    if (
        len(keys) != 2
        or len(operation) != 1
        or "field" not in keys
        or not isinstance(expr["field"], str)
    ):
        raise ValueError("Specify one fact field and one comparison")
    key = next(iter(operation))
    if key == "equals":
        if type(expr[key]) not in (str, bool, int):
            raise ValueError("equals requires an explicit string, boolean, or integer")
    else:
        parse_version(expr[key])
    return {expr["field"]}


def evaluate(expr, state):
    if "all" in expr:
        results = [evaluate(part, state) for part in expr["all"]]
        return False if False in results else None if None in results else True
    if "any" in expr:
        results = [evaluate(part, state) for part in expr["any"]]
        return True if True in results else None if None in results else False
    if "not" in expr:
        result = evaluate(expr["not"], state)
        return None if result is None else not result
    observed = state[expr["field"]]
    if observed is None:
        return None
    if "equals" in expr:
        expected = expr["equals"]
        return type(observed) is type(expected) and observed == expected
    if "at_least" in expr:
        return parse_version(observed) >= parse_version(expr["at_least"])
    return parse_version(observed) < parse_version(expr["before"])


def citation_ids(spec, valid_ids):
    found = spec.get("sources")
    if (
        not isinstance(found, list)
        or not found
        or not all(isinstance(i, str) and i in valid_ids for i in found)
    ):
        raise ValueError("Every fact and rule needs existing evidence IDs")
    return set(found)


def infer(rule, facts, valid_ids, *, allow_missing_sources=False):
    predicate = rule.get("condition")
    names = sorted(dependencies(predicate))
    support = citation_ids(rule, valid_ids)
    options = []
    for name in names:
        if name not in facts:
            raise ValueError(f"Missing confirmed fact descriptor for {name}")
        entry = facts[name]
        if not isinstance(entry, dict):
            raise ValueError(f"Fact {name} must give values and sources")
        values = entry.get("values")
        if (
            not isinstance(values, list)
            or not values
            or any(
                item is not None and type(item) not in (str, bool, int)
                for item in values
            )
        ):
            raise ValueError(f"Fact {name} needs one or more explicit possible values")
        options.append(values)
        if not (
            allow_missing_sources and values == [None] and entry.get("sources") == []
        ):
            support |= citation_ids(entry, valid_ids)
    if math.prod(map(len, options)) > 256:
        raise ValueError(
            "Too many possible inventory combinations for automatic review"
        )
    outcomes = {
        evaluate(predicate, dict(zip(names, values, strict=True)))
        for values in itertools.product(*options)
    }
    status = "yes" if outcomes == {True} else "no" if outcomes == {False} else "unknown"
    return status, sorted(support)


def review_policy(policy, valid_ids, *, allow_missing_sources=False):
    if not isinstance(policy, dict):
        raise ValueError("policy must be a JSON object")
    facts = policy.get("initial_facts")
    changes = policy.get("confirmed_updates", {})
    rules = policy.get("rules")
    if (
        not isinstance(facts, dict)
        or not isinstance(changes, dict)
        or not isinstance(rules, dict)
    ):
        raise ValueError(
            "Provide initial_facts, confirmed_updates, and capability rules"
        )
    if set(rules) != {"primary", "secondary"} or not all(
        isinstance(rule, dict) for rule in rules.values()
    ):
        raise ValueError("Provide exactly the primary and secondary capability rules")
    current = {**facts, **changes}
    p, p_sources = infer(
        rules["primary"],
        current,
        valid_ids,
        allow_missing_sources=allow_missing_sources,
    )
    s, s_sources = infer(
        rules["secondary"],
        current,
        valid_ids,
        allow_missing_sources=allow_missing_sources,
    )
    return dict(
        primary=p,
        secondary=s,
        decision=decision(p, s),
        primary_sources=p_sources,
        secondary_sources=s_sources,
    )
