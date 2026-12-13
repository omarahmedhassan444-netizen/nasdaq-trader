#!/usr/bin/env python3
"""The one door to the Claude API in this tool: name the task, and the model and effort follow.

    python3 nasdaq-data/llm_route.py          # prints the routing table

    import llm_route
    api = llm_route.client()
    msg = llm_route.call(api, "news", [{"role": "user", "content": headline}])
    plan = llm_route.ask_json(api, "decision", messages, schema)

The project's model rules (CLAUDE.md) allow three models and nothing else:

    intake   claude-haiku-5-5    effort low                news, calendar, webhook
    engine   claude-sonnet-5-5   effort medium             grade, confluence, decision
    deep     claude-opus-5-5     effort high or medium     brief, vision, review

A caller names a task, never a model: the request is built here, with adaptive thinking
and the tier's effort, and model, thinking, output_config, betas, fallbacks or any other
setting outside OPTIONAL is refused, as is a tool that brings in a model of its own (the
advisor tool). No server-side fallbacks are sent, because a fallback answers on a fourth
model; a reply served by any other model is dropped, and a refusal or an unfinished answer
raises NoAnswer, which means no decision and so no trade.

Today nothing in the tool calls the API: its rules run in plain Python. Any call added
later goes through call() or ask_json(), and tests/test_model_routing.py fails if code
reaches the API another way. The SDK is imported only inside client(), so the rest of
the pack keeps running on the standard library alone. Nothing here places an order.
"""

import base64
import json
import os
import sys

INTAKE, ENGINE, DEEP = "intake", "engine", "deep"

# tier -> (model, efforts it may run at; the first is the default)
TIERS = {
    INTAKE: ("claude-haiku-5-5", ("low",)),
    ENGINE: ("claude-sonnet-5-5", ("medium",)),
    DEEP: ("claude-opus-5-5", ("high", "medium")),
}
# task -> tier: the only names a caller may use
TASKS = {
    "news": INTAKE,         # parsing breaking news
    "calendar": INTAKE,     # economic calendar JSON
    "webhook": INTAKE,      # incoming webhook payloads
    "grade": ENGINE,        # grading a triggered setup
    "confluence": ENGINE,   # checking HTF/LTF confluence
    "decision": ENGINE,     # a structured JSON decision
    "brief": DEEP,          # the scheduled pre-session bias brief
    "vision": DEEP,         # a chart-screenshot vision check
    "review": DEEP,         # the post-session review
}
MODELS = tuple(sorted(model for model, _ in TIERS.values()))
OPTIONAL = ("system", "tools", "tool_choice", "stop_sequences", "metadata", "cache_control")
MAX_TOKENS = {INTAKE: 16000, ENGINE: 16000, DEEP: 64000}
STREAM = {INTAKE: False, ENGINE: False, DEEP: True}       # long answers stream (no request timeout)
IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
               ".gif": "image/gif", ".webp": "image/webp"}


class RouteError(ValueError):
    """A request outside the model rules: an unknown task, a wrong effort, a setting the router owns,
    or an answer from another model."""


class NoAnswer(RuntimeError):
    """The model gave no usable answer (it declined, or was cut off): no decision, so no trade."""


def route(task, effort=None):
    """(model, effort) for a task. Raises RouteError for an unknown task or an effort outside its tier."""
    tier = TASKS.get(task)
    if tier is None:
        raise RouteError("unknown task %r: use one of %s" % (task, ", ".join(sorted(TASKS))))
    model, efforts = TIERS[tier]
    if effort is None:
        effort = efforts[0]
    if effort not in efforts:
        raise RouteError("%s runs on %s at effort %s only, not %r" % (task, model, " or ".join(efforts), effort))
    return model, effort


def request(task, messages, effort=None, max_tokens=None, schema=None, **extra):
    """The keyword arguments for client.messages.create() or .stream(), built from the rules only.

    schema: a JSON schema for a structured answer (output_config.format). extra: only the
    OPTIONAL settings; anything else, a model above all, raises RouteError."""
    bad = sorted(k for k in extra if k not in OPTIONAL)
    if bad:
        raise RouteError("%s: not the caller's to set (the task decides the model, effort and thinking)"
                         % ", ".join(bad))
    for tool in extra.get("tools") or ():
        if not isinstance(tool, dict) or "model" in tool or str(tool.get("type", "")).startswith("advisor"):
            raise RouteError("tool %r: a tool may not bring in another model" % (tool,))
    model, effort = route(task, effort)
    out = {"model": model, "max_tokens": max_tokens or MAX_TOKENS[TASKS[task]], "messages": messages,
           "thinking": {"type": "adaptive"}, "output_config": {"effort": effort}}
    if schema is not None:
        out["output_config"]["format"] = {"type": "json_schema", "schema": schema}
    for k, v in extra.items():
        if v is not None:
            out[k] = v
    return out


def client():
    """An Anthropic client with the usual credentials: `ant auth login`, or ANTHROPIC_API_KEY."""
    import anthropic                    # only here: nothing else in the pack needs the SDK
    return anthropic.Anthropic()


def call(api, task, messages, effort=None, max_tokens=None, schema=None, stream=None, **extra):
    """Send one request for a task on its own model. -> the reply (an SDK Message).

    Raises RouteError when the request breaks the rules or another model answered, and
    NoAnswer when the model declined."""
    req = request(task, messages, effort, max_tokens, schema, **extra)
    if stream is None:
        stream = STREAM[TASKS[task]]
    if stream:
        with api.messages.stream(**req) as s:
            msg = s.get_final_message()
    else:
        msg = api.messages.create(**req)
    served = getattr(msg, "model", None)
    if not isinstance(served, str) or not (served == req["model"] or served.startswith(req["model"] + "-")):
        raise RouteError("%s was answered by %s, not %s: the reply is dropped" % (task, served, req["model"]))
    if getattr(msg, "stop_reason", None) == "refusal":
        why = getattr(getattr(msg, "stop_details", None), "category", None)
        raise NoAnswer("%s: %s declined (%s): no decision" % (task, req["model"], why or "no category given"))
    return msg


def text(msg):
    """The reply's first text block, or '' if it has none."""
    for block in getattr(msg, "content", None) or ():
        if getattr(block, "type", None) == "text":
            return block.text
    return ""


def ask_json(api, task, messages, schema, effort=None, **extra):
    """A structured answer that follows schema (the first text block is valid JSON). -> its value

    Raises NoAnswer unless the model finished its answer (stop_reason end_turn) and it parses."""
    msg = call(api, task, messages, effort=effort, schema=schema, **extra)
    stop = getattr(msg, "stop_reason", None)
    if stop != "end_turn":
        raise NoAnswer("%s: the answer did not finish (%s): no decision" % (task, stop))
    try:
        return json.loads(text(msg))
    except ValueError:
        raise NoAnswer("%s: the answer is not valid JSON: no decision" % task)


def image(path):
    """A chart screenshot as an image block for a vision check (PNG, JPEG, GIF or WebP)."""
    kind = IMAGE_TYPES.get(os.path.splitext(path)[1].lower())
    if kind is None:
        raise ValueError("not an image type the API reads: %s" % path)
    with open(path, "rb") as fh:
        data = base64.standard_b64encode(fh.read()).decode("ascii")
    return {"type": "image", "source": {"type": "base64", "media_type": kind, "data": data}}


def table():
    """The routing rules as text, one task per line."""
    lines = ["task        model               effort"]
    for task in sorted(TASKS, key=lambda t: (list(TIERS).index(TASKS[t]), t)):
        model, efforts = TIERS[TASKS[task]]
        lines.append("%-11s %-19s %s" % (task, model, " or ".join(efforts)))
    return "\n".join(lines)


if __name__ == "__main__":
    print(table())
    sys.exit(0)
