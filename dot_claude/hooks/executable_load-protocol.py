#!/usr/bin/env python3
"""Add the "load" protocol to a prompt that uses the word "load".

UserPromptSubmit: Graeme calls something "load" when it cost him attention he
didn't need to spend, and the protocol for that moment is long enough to cost
every request it would sit in, so it rides in only when the word does. The
word is matched as `\\bload\\b` (not "loaded", "loads", "upload" or
"load-bearing") outside pasted, command and system-reminder blocks and quoted
`>` lines, skipping "load (the) `name`", which is how job prompts tell a
session to load a skill. The protocol's first sentence gates itself, so a
match on another sense of the word costs only its length; a miss would cost
the protocol, so the match stays broad.
"""

import json
import re
import sys

BLOCKS = re.compile(
    r"<(pasted_content|system-reminder|command-[\w-]+|local-command-[\w-]+)\b[^>]*>.*?</\1[^>]*>",
    re.DOTALL,
)
QUOTED = re.compile(r"^\s*>.*$", re.MULTILINE)
SKILL_LOAD = re.compile(r"\bload\s+(?:the\s+)?`", re.IGNORECASE)
LOAD = re.compile(r"\bload\b(?!-)", re.IGNORECASE)

PROTOCOL = (
    'If this message calls something "load" (cognitive load Graeme didn\'t need, '
    "whether or not you brought it), this applies; otherwise ignore it. You need "
    "not have brought it to him, whether your last message put it to him or he is "
    "heading it off, and the word gives no permission you did not already have. "
    "What you could have done without asking was yours to settle: settle it as "
    'CLAUDE.md\'s "Settle what is yours to settle" says, recording the call, and '
    "fix the memory note that led you to ask, if one did. Anything else stays "
    'undone, since "load" is not the go for it, and one line says so: what you '
    "offered unasked is dropped for the session, and what his own ask depends on "
    "stays owed, the line naming what it waits on. Where a memory note led to the "
    "offer, fix it so the offer is not made again; no note says the thing may "
    "happen without his go, and an offer one of his rules prescribes returns next "
    "session. Either way, no apology or explanation."
)


def calls_load(prompt):
    text = QUOTED.sub("", BLOCKS.sub("", prompt))
    text = SKILL_LOAD.sub("", text)
    return bool(LOAD.search(text))


def main():
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return
    if not isinstance(payload, dict) or not calls_load(
        str(payload.get("prompt") or "")
    ):
        return
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "UserPromptSubmit",
                    "additionalContext": PROTOCOL,
                }
            }
        )
    )


if __name__ == "__main__":
    main()
