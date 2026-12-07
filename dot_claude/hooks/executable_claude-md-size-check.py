#!/usr/bin/env python3
"""Warn when an edit grows an always-loaded CLAUDE.md past its size limit.

PostToolUse on Edit, Write and Bash: when the call names a file in LIMITS (by
file_path, or anywhere in a Bash command's text) and that file is now over its
limit, adds context asking for a one-line word with Graeme and carrying the
test that decides between raising the limit, trimming, and a fresh
first-principles pass. Rules accrete one reasonable edit at a time, so the
check sits at the edit that grows the file rather than waiting for the next
rebuild. Once per file per session, marked in a tmpfs directory, since a run
of edits past the limit is one conversation, not several.

A limit is raised only on Graeme's word, by editing its number here. REBUILD is
the size at which the growth since the last rebuild calls for a new pass.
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
# path → (limit, rebuild size); the global file was rebuilt at 17.5k chars and
# the work file at 43.5k, past the harness's own 40k warning, with moves parked.
LIMITS = {path: (18_500, 22_000) for path in GLOBAL}
LIMITS[WORK] = (44_000, 54_000)
MARKERS = os.environ.get(
    "CLAUDE_MD_SIZE_MARKERS",
    os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "claude-md-size"),
)

NOTE = (
    "{path} is now {size:,} characters, over its {limit:,} limit. Tell Graeme in "
    "one line what grew it, with your recommendation. Raise the limit when the "
    "new text is needed on every request (not bound to a file type or task), "
    "serves one of his goals or stops a recurring mistake, and no hook, rule or "
    "skill could hold it; otherwise move it to a rule or skill, or cut it. {rebuild}"
)
REBUILD_DUE = (
    "At {rebuild:,} characters or more the file has grown a quarter past its last "
    "rebuild, so recommend a first-principles pass, following the bcp skill's "
    '"Rebuilding a CLAUDE.md".'
)


def named(payload):
    tool_input = payload.get("tool_input") or {}
    text = str(tool_input.get("file_path") or tool_input.get("command") or "")
    return [path for path in LIMITS if path in text or path.replace(HOME, "~") in text]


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
        limit, rebuild = LIMITS[path]
        if size <= limit or not first_time(payload.get("session_id") or "", path):
            continue
        due = REBUILD_DUE.format(rebuild=rebuild) if size >= rebuild else ""
        notes.append(
            NOTE.format(path=path, size=size, limit=limit, rebuild=due).strip()
        )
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
