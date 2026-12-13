#!/usr/bin/env python3
"""PreToolUse hook: no subagent, cloud session or scheduled task on a model outside the project's three.

Claude Code runs it before Agent/Task calls and the remote-session and scheduled-task tools
that take a model (.claude/settings.json). It reads the hook's JSON on stdin and denies the
call when tool_input.model, or the model: line of the subagent being started (in this
project's .claude/agents/ or ~/.claude/agents/), is anything but opus, sonnet, haiku or
their exact IDs claude-opus-5-5, claude-sonnet-5-5, claude-haiku-5-5. A call it cannot read
is denied too, and settings.json blocks the call if this script fails to run. See CLAUDE.md.
"""

import json
import os
import re
import sys

ALLOWED = ("opus", "sonnet", "haiku", "claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5")
RULE = ("This project uses only opus, sonnet or haiku (claude-opus-5-5, claude-sonnet-5-5, "
        "claude-haiku-5-5); see CLAUDE.md for which one fits the job.")


def plain(model):
    """'Claude-Opus-5-5[1m] ' -> 'claude-opus-5-5': lower case, no context-window suffix."""
    return re.sub(r"\[[^\]]*\]$", "", str(model).strip().lower())


def allowed(model, inherit=False):
    """Is this one of the three (or, in an agent's own file, 'inherit': the pinned main model)?"""
    m = plain(model)
    return m in ALLOWED or (inherit and m == "inherit")


def frontmatter(text):
    """The key: value lines between the opening --- lines of an agent file."""
    m = re.match(r"---[ \t]*\r?\n(.*?)\r?\n---", text, re.S)
    out = {}
    for line in (m.group(1).splitlines() if m else ()):
        key, sep, value = line.partition(":")
        if sep and line[:1] not in (" ", "\t", "#"):
            out[key.strip()] = value.strip().strip("'\"")
    return out


def agent_model(name, folders):
    """The model: of the agent called name, the first folder winning. '' if it names none, None if not found."""
    for folder in folders:
        try:
            files = sorted(f for f in os.listdir(folder) if f.endswith(".md"))
        except OSError:
            continue
        for f in files:
            try:
                with open(os.path.join(folder, f), encoding="utf-8") as fh:
                    front = frontmatter(fh.read())
            except (OSError, UnicodeDecodeError):
                continue
            if front.get("name", f[:-3]) == name:
                return front.get("model", "")
    return None


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))
    return 0


def main():
    try:
        event = json.load(sys.stdin)
        tool = str(event.get("tool_name", "this tool"))
        args = event.get("tool_input")
        if not isinstance(args, dict):
            raise ValueError("tool_input is not an object")
    except (ValueError, AttributeError):
        return deny("The model guard could not read this call, so it is blocked. " + RULE)
    model = args.get("model")
    if model is not None and not allowed(model):
        return deny("%s asked for model %r. %s" % (tool, model, RULE))
    kind = args.get("subagent_type")
    if kind and model is None:
        project = os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or os.getcwd()
        folders = [os.path.join(project, ".claude", "agents"), os.path.join(os.path.expanduser("~"), ".claude", "agents")]
        own = agent_model(str(kind), folders)
        if own and not allowed(own, inherit=True):
            return deny("Subagent %r is defined to run on model %r. Pass model: opus, sonnet or haiku, or use "
                        "one of this project's agents in .claude/agents/. %s" % (kind, own, RULE))
    return 0


if __name__ == "__main__":
    sys.exit(main())
