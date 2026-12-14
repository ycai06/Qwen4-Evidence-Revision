"""Measure the rendered llama-server prompt before using a configured context budget."""

import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def post(endpoint, path, payload):
    request = Request(
        endpoint.rstrip("/") + path,
        json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urlopen(request, timeout=25) as response:
            return json.load(response)
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        raise ValueError(
            "Unable to measure the context with the configured llama-server endpoint"
        ) from exc


def count_prompt(endpoint, messages):
    rendered = post(
        endpoint,
        "/apply-template",
        dict(
            messages=messages,
            chat_template_kwargs=dict(enable_thinking=False, reasoning_effort="off"),
        ),
    )
    if not isinstance(rendered, dict) or not isinstance(rendered.get("prompt"), str):
        raise ValueError("The server returned no rendered prompt")
    response = post(
        endpoint, "/tokenize", dict(content=rendered["prompt"], add_special=False)
    )
    tokens = response.get("tokens") if isinstance(response, dict) else None
    if not isinstance(tokens, list):
        raise ValueError("The server returned no token count")
    return len(tokens)


def verify_budget(endpoint, messages, maximum, completion_tokens):
    used = count_prompt(endpoint, messages)
    remaining = maximum - used
    if remaining < completion_tokens:
        raise ValueError(
            f"The rendered packet uses {used:,} of {maximum:,} context tokens and needs "
            f"{completion_tokens:,} more for the response. Supply governing evidence or a larger context budget."
        )
    return used
