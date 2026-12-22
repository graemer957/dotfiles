#!/usr/bin/env python3
"""Block 1Password CLI calls that can print a secret into the transcript.

Whatever a Claude session's command prints is sent to the model and kept in
the session transcript, so a value `op` prints leaks the moment it reaches
the output, whatever filter was meant to follow it: a filter that fails can
echo its input whole. Only `op` subcommands whose output is metadata pass;
any other `op` call, and `_claude_token`, which exists to print a token, gets
a PreToolUse `deny` pointing at `op_peek`, which reduces each value to its
length and shape before printing.

The command is scanned as loose words rather than parsed, so `op` inside
`$(...)`, after `timeout`, inside `fish -c '...'` or named by path still
counts. A quoted mention of the word `op` is denied too: a false deny costs a
rephrase, where a miss costs a key rotation.
"""

import json
import os
import re
import sys

WORD_BREAK = re.compile(r"[\s;&|()`'\"{}]+")
# Subcommands that print names, IDs and categories, never a field's value.
METADATA_ONLY = (
    ("whoami",),
    ("--version",),
    ("--help",),
    ("help",),
    ("item", "list"),
    ("vault", "list"),
    ("account", "list"),
)
# Commands whose only output is a secret.
SECRET_PRINTERS = frozenset({"_claude_token"})


def secret_calls(command):
    """Each call in the command that can print a 1Password value."""
    words = [w for w in WORD_BREAK.split(command) if w]
    found = []
    for i, word in enumerate(words):
        name = os.path.basename(word)
        if name in SECRET_PRINTERS:
            found.append(name)
        elif name == "op" and not any(
            words[i + 1 : i + 1 + len(sub)] == list(sub) for sub in METADATA_ONLY
        ):
            found.append(" ".join(words[i : i + 3]))
    return found


def main():
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return
    if payload.get("tool_name") != "Bash":
        return
    calls = secret_calls(payload.get("tool_input", {}).get("command", ""))
    if not calls:
        return
    named = ", ".join(f"`{c}`" for c in calls)
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": (
                        f"1Password call blocked: {named} can print a secret value, and "
                        "everything a command prints is kept in this session's transcript, "
                        "so a leaked value means rotating it. To see what an item holds, "
                        "run `op_peek <item> [--vault <vault>]`: each field's label, type, "
                        "section, reference, length and shape, never its value. For one "
                        "field, run `op_peek op://<vault>/<item>/<field>`. `op item list`, "
                        "`op vault list` and `op whoami` stay allowed. A command that must "
                        "handle the value itself (writing it to a file, passing it to a "
                        "tool) is Graeme's to run in his own terminal: hand it to him with "
                        "what it does, never as a `!` command, whose output lands in this "
                        "transcript too."
                    ),
                }
            }
        )
    )


if __name__ == "__main__":
    main()
