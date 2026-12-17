"""Shared helpers for the PostToolUse lint hooks (ruff, rumdl, shellcheck).

Each hook collects the files a call touched, lints them and hands the findings
back as additional context. They share how a bare path resolves, which repos
count as team work trees, how a team file's findings are cut to those the
working copy adds over HEAD, and how a result is printed, so a fix to any of
those lands once.
"""

import collections
import json
import os
import re
import subprocess
import tempfile

CD_PREFIX = re.compile(r"^\s*cd\s+(?P<dir>[^\s;&|]+)\s*(?:&&|;)")

TEAM_ROOT = os.path.expanduser("~") + "/dev/work/"
# The work profile's own repository: personal, though it sits under TEAM_ROOT.
PERSONAL_REPO = ".claude"


def team_tree(top):
    """Whether a git toplevel is a team work tree."""
    return (top + "/").startswith(TEAM_ROOT) and top != TEAM_ROOT + PERSONAL_REPO


def head_version(path):
    """Committed text of a team-repo file: None outside a team work tree, "" when untracked."""
    d = os.path.dirname(path)
    top = subprocess.run(
        ["git", "-C", d, "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
        check=False,
    )
    if top.returncode != 0 or not team_tree(top.stdout.strip()):
        return None
    rel = os.path.relpath(path, top.stdout.strip())
    shown = subprocess.run(
        ["git", "-C", d, "show", "HEAD:" + rel],
        capture_output=True,
        text=True,
        check=False,
    )
    return shown.stdout if shown.returncode == 0 else ""


def new_findings(path, run_check, head):
    """(findings, team): everything for a personal file; for a team-repo file, only those the working copy adds over HEAD.

    `run_check` lints one path into (line, col, rule, message) tuples; `head` is
    `head_version(path)`, passed in so a hook's tests can stub it. A finding is
    keyed on rule + line text, so shifted line numbers don't read as new.
    """
    current = run_check(path)
    if head is None:
        return current, False
    with tempfile.TemporaryDirectory() as td:
        tmp = os.path.join(td, os.path.basename(path))
        with open(tmp, "w") as f:
            f.write(head)
        baseline = run_check(tmp)
    head_lines = head.splitlines()
    with open(path) as f:
        cur_lines = f.read().splitlines()

    def key(finding, lines):
        line, _, rule, _ = finding
        return (rule, lines[line - 1].strip() if 0 < line <= len(lines) else "")

    seen = collections.Counter(key(f, head_lines) for f in baseline)
    fresh = []
    for f in current:
        k = key(f, cur_lines)
        if seen[k]:
            seen[k] -= 1
        else:
            fresh.append(f)
    return fresh, True


def resolve_base(payload):
    """Directory bare paths resolve against: a Bash command's leading `cd <dir> &&`, else the session cwd."""
    base = payload.get("cwd") or os.getcwd()
    if payload.get("tool_name") == "Bash":
        m = CD_PREFIX.match(payload.get("tool_input", {}).get("command", ""))
        if m:
            base = os.path.join(base, os.path.expanduser(m["dir"].strip("'\"")))
    return base


def emit(text):
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PostToolUse",
                    "additionalContext": text,
                }
            }
        )
    )


def block(reason):
    print(json.dumps({"decision": "block", "reason": reason}))
