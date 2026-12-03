#!/usr/bin/env python3
"""Run rumdl over every Markdown file an Edit/Write/Bash call touched.

PostToolUse: collects the .md paths the call named — file_path for Edit/Write,
any .md token in a Bash command, bare ones resolved against the command's
leading `cd <dir> &&` when it has one and the session cwd otherwise — and runs
`rumdl check` on each one that exists outside SKIP, with the disable list
DISABLES maps its path to, returning findings as additional context so the
hand-back carries them. A file inside a team work tree (a git repo under
TEAM_ROOT other than the work profile's own) reports only findings the working
copy adds over HEAD, keyed on rule + line text so shifted line numbers don't
read as new; pre-existing findings there are the team's, not the session's.
Findings are grouped under the instruction that governs them: fix every one in
a personal file, raise them first in a file Graeme reads (READ), or fix only
the new ones in a team repo.
Reads (cat, rg) of a Markdown file also trigger a check; that is one redundant
lint, cheaper than a missed one. A missing rumdl binary blocks until it is
installed.
"""

import collections
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

MD_TOKEN = re.compile(r"[\w./~-]+\.md\b")
CD_PREFIX = re.compile(r"^\s*cd\s+(?P<dir>[^\s;&|]+)\s*(?:&&|;)")
FINDING = re.compile(
    r"^.*?:(?P<line>\d+):(?P<col>\d+): \[(?P<rule>MD\d+)\] (?P<msg>.*)$"
)

HOME = os.path.expanduser("~")
TEAM_ROOT = HOME + "/dev/work/"
# The work profile's own repository: personal, though it sits under TEAM_ROOT.
PERSONAL_REPO = ".claude"

# Per-path disable lists — first match wins; ~/.claude/rules/markdown.md defers
# here. MD013 is off everywhere: soft wrapping is the convention, viewers
# handle line length. So is MD076: a tight list with one item holding its own
# paragraph or code block is house style, and the rule would loosen the whole
# list. fnmatch's * crosses /, so patterns match at any depth.
DISABLES = [
    # Obsidian vault notes: H1 section headings; lists flush under headings;
    # Obsidian shows the filename as the title, so a note need not open with one
    (HOME + "/Documents/Obsidian/*.md", "MD013,MD025,MD032,MD041,MD076"),
    (HOME + "/Documents/Personal/*.md", "MD013,MD025,MD032,MD041,MD076"),
]
DEFAULT_DISABLE = "MD013,MD076"
# Paths never linted.
SKIP = [
    "/tmp/*",  # scratch drafts (PR bodies, notes) are not deliverables
    "/var/tmp/*",
    "*/.claude/projects/*/memory/*.md",  # Claude's memory: read raw, never rendered
    "*/.claude/skills/synced/*",  # claude.ai sync owns these; a hand fix would not survive it
]
# Markdown Graeme reads himself. Its findings are raised with him before any
# fix, since a lint rule can fight how he wants the file to read; every other
# personal file gets every finding fixed, since he doesn't read it for layout.
READ = [
    HOME + "/Documents/*",  # his notes vaults
    "*/README.md",
]
FIX_ALL = "Fix every one before hand-back, pre-existing included"
RAISE = (
    "Graeme reads these files: raise the findings with him (whether each rule "
    "suits the file, and whether to fix the older ones) before fixing any"
)
TEAM = (
    "Team repo, listing only what the working copy adds over HEAD: fix these "
    "before hand-back and leave pre-existing ones unmentioned"
)


def disables_for(path):
    for pattern, rules in DISABLES:
        if fnmatch.fnmatch(path, pattern):
            return rules
    return DEFAULT_DISABLE


def run_check(path, disables):
    """rumdl's findings for path as (line, col, rule, message); a tool failure with no findings surfaces as one."""
    r = subprocess.run(
        ["rumdl", "check", "-d", disables, path],
        capture_output=True,
        text=True,
        check=False,
    )
    out = [
        (int(m["line"]), m["col"], m["rule"], m["msg"])
        for m in (FINDING.match(l) for l in r.stdout.splitlines())
        if m
    ]
    if r.returncode != 0 and not out and r.stderr.strip():
        out.append((0, "0", "RUMDL", r.stderr.strip()))
    return out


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


def mode_for(path, team):
    """The instruction for path's findings: TEAM, RAISE for a file Graeme reads, else FIX_ALL."""
    if team:
        return TEAM
    if any(fnmatch.fnmatch(path, p) for p in READ):
        return RAISE
    return FIX_ALL


def new_findings(path, disables):
    """(findings, team): everything for a personal file; for a team-repo file, only those the working copy adds over HEAD."""
    current = run_check(path, disables)
    head = head_version(path)
    if head is None:
        return current, False
    with tempfile.TemporaryDirectory() as td:
        tmp = os.path.join(td, os.path.basename(path))
        with open(tmp, "w") as f:
            f.write(head)
        baseline = run_check(tmp, disables)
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


def main():
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return

    tool = payload.get("tool_name")
    tool_input = payload.get("tool_input", {})
    if tool in ("Edit", "Write"):
        candidates = [tool_input.get("file_path", "")]
    elif tool == "Bash":
        candidates = MD_TOKEN.findall(tool_input.get("command", ""))
    else:
        return

    base = resolve_base(payload)
    paths = []
    for c in candidates:
        c = os.path.normpath(os.path.join(base, os.path.expanduser(c)))
        if any(fnmatch.fnmatch(c, p) for p in SKIP):
            continue
        if c.endswith(".md") and os.path.isfile(c) and c not in paths:
            paths.append(c)
    if not paths:
        return

    if shutil.which("rumdl") is None:
        block(
            "rumdl is not installed. Stop and ask Graeme to install it (`cic rumdl`), "
            "then re-run this check once he confirms."
        )
        return

    by_mode = {}
    for p in paths:
        found, team = new_findings(p, disables_for(p))
        for line, col, rule, msg in found:
            by_mode.setdefault(mode_for(p, team), []).append(
                f"{p}:{line}:{col}: [{rule}] {msg}"
            )
    if by_mode:
        emit(
            "rumdl findings on Markdown this call touched.\n"
            + "\n".join(
                f"{mode}:\n" + "\n".join(lines) for mode, lines in by_mode.items()
            )
        )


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


if __name__ == "__main__":
    main()
