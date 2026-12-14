#!/usr/bin/env python3
"""Say when an always-loaded CLAUDE.md has grown enough to need a rebuild.

PostToolUse on Edit, Write and Bash: when the call names a file in REBUILD_AT
(by file_path, or anywhere in a Bash command's text) and that file has reached
its rebuild size, adds context asking for a first-principles pass to be put to
Graeme. Growth short of that size is silent, since it leaves Graeme nothing to
do. Rules accrete one reasonable edit at a time, so the check sits at the edit
that grows the file. Once per file per session, marked in a tmpfs directory,
since a run of edits past the size is one conversation, not several.

A size changes only on Graeme's word or with a rebuild, by editing its number
here.
"""

import json
import os
import sys

HOME = os.path.expanduser("~")
GLOBAL = (
    os.path.join(HOME, ".claude/CLAUDE.md"),
    os.path.join(HOME, ".local/share/chezmoi/dot_claude/CLAUDE.md"),
)
# The work profile's file, which imports the global one; not managed by chezmoi.
WORK = os.path.join(HOME, "dev/work/.claude/CLAUDE.md")
# path → rebuild size, about a quarter past the size at its last rebuild: 17.5k
# characters for the global file and 43.5k for the work file.
REBUILD_AT = {path: 22_000 for path in GLOBAL}
REBUILD_AT[WORK] = 54_000
MARKERS = os.environ.get(
    "CLAUDE_MD_SIZE_MARKERS",
    os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "claude-md-size"),
)

NOTE = (
    "{path} is now {size:,} characters, past the {rebuild:,} that calls for a "
    "rebuild, about a quarter more than at its last one. Tell Graeme so in one "
    "line and recommend a first-principles pass, following the bcp skill's "
    '"Rebuilding a CLAUDE.md".'
)


def named(payload):
    tool_input = payload.get("tool_input") or {}
    text = str(tool_input.get("file_path") or tool_input.get("command") or "")
    return [
        path for path in REBUILD_AT if path in text or path.replace(HOME, "~") in text
    ]


def first_time(session, path):
    marker = os.path.join(MARKERS, f"{session}-{path.replace('/', '_')}")
    if os.path.exists(marker):
        return False
    os.makedirs(MARKERS, exist_ok=True)
    open(marker, "w").close()
    return True


def main():
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return
    if not isinstance(payload, dict):
        return
    notes = []
    for path in named(payload):
        try:
            with open(path, encoding="utf-8") as f:
                size = len(f.read())
        except OSError:
            continue
        rebuild = REBUILD_AT[path]
        if size < rebuild or not first_time(payload.get("session_id") or "", path):
            continue
        notes.append(NOTE.format(path=path, size=size, rebuild=rebuild))
    if notes:
        print(
            json.dumps(
                {
                    "hookSpecificOutput": {
                        "hookEventName": "PostToolUse",
                        "additionalContext": "\n".join(notes),
                    }
                }
            )
        )


if __name__ == "__main__":
    main()
