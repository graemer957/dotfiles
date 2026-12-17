#!/usr/bin/env python3
"""Run shellcheck over every shell script an Edit/Write/Bash call touched.

PostToolUse: collects the .sh/.bash paths the call named — file_path for
Edit/Write, any such token in a Bash command, bare ones resolved against the
command's leading `cd <dir> &&` when it has one and the session cwd otherwise —
and runs `shellcheck` on each one that exists, returning findings as additional
context so the hand-back carries them. A file inside a team work tree (a git
repo under TEAM_ROOT other than the work profile's own) reports only findings
the working copy adds over HEAD, keyed on rule + line text so shifted line
numbers don't read as new; pre-existing findings there are the team's, not the
session's. Findings are grouped under the instruction that governs them: fix
every one in a personal script, only the new ones in a team repo. Reads and runs (cat, bash) of a script also trigger a check; that is
one redundant lint, cheaper than a missed one. A missing shellcheck binary
blocks until it is installed.
"""

import json
import os
import re
import shutil
import subprocess
import sys

from lint_common import (
    TEAM_ROOT,  # noqa: F401 - the tests read it here
    block,
    emit,
    head_version,
    new_findings,
    resolve_base,
    team_tree,  # noqa: F401 - the tests read it here
)

SH_TOKEN = re.compile(r"[\w./~-]+\.(?:sh|bash)\b")
FINDING = re.compile(
    r"^.*?:(?P<line>\d+):(?P<col>\d+): (?P<level>\w+): (?P<msg>.*) \[(?P<rule>SC\d+)\]$"
)

# What to do with a file's findings, by where it lives.
FIX_ALL = "Fix every one before hand-back, pre-existing included"
TEAM = (
    "Team repo, listing only what the working copy adds over HEAD: fix these "
    "before hand-back and leave pre-existing ones unmentioned"
)


def run_check(path):
    """shellcheck's findings for path as (line, col, rule, message); a tool failure with no findings surfaces as one."""
    r = subprocess.run(
        ["shellcheck", "-f", "gcc", path],
        capture_output=True,
        text=True,
        check=False,
    )
    out = [
        (int(m["line"]), m["col"], m["rule"], f"{m['level']}: {m['msg']}")
        for m in (FINDING.match(l) for l in r.stdout.splitlines())
        if m
    ]
    if r.returncode not in (0, 1) and not out:
        out.append((0, "0", "SHELLCHECK", (r.stderr or r.stdout).strip()))
    return out


def touched_paths(payload):
    """Existing, non-scratch shell scripts the call named, in first-seen order."""
    tool = payload.get("tool_name")
    tool_input = payload.get("tool_input", {})
    if tool in ("Edit", "Write"):
        candidates = [tool_input.get("file_path", "")]
    elif tool == "Bash":
        candidates = SH_TOKEN.findall(tool_input.get("command", ""))
    else:
        return []

    base = resolve_base(payload)
    paths = []
    for c in candidates:
        c = os.path.normpath(os.path.join(base, os.path.expanduser(c)))
        if c.startswith(("/tmp/", "/var/tmp/")):
            continue  # scratch scripts are not deliverables
        if c.endswith((".sh", ".bash")) and os.path.isfile(c) and c not in paths:
            paths.append(c)
    return paths


def main():
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return

    paths = touched_paths(payload)
    if not paths:
        return

    if shutil.which("shellcheck") is None:
        block(
            "shellcheck is not installed. Stop and ask Graeme to install it, "
            "then re-run this check once he confirms."
        )
        return

    by_mode = {}
    for p in paths:
        found, team = new_findings(p, run_check, head_version(p))
        for line, col, rule, msg in found:
            by_mode.setdefault(TEAM if team else FIX_ALL, []).append(
                f"{p}:{line}:{col}: [{rule}] {msg}"
            )
    if by_mode:
        emit(
            "shellcheck findings on shell scripts this call touched.\n"
            + "\n".join(
                f"{mode}:\n" + "\n".join(lines) for mode, lines in by_mode.items()
            )
        )


if __name__ == "__main__":
    main()
