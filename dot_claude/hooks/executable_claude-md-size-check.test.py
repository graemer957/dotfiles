#!/usr/bin/env python3
"""Self-tests for claude-md-size-check.py.

Drives the hook's main() with synthetic PostToolUse payloads over fixture files
in a temporary directory, so no real CLAUDE.md is read.
Run: ./claude-md-size-check.test.py
"""

import importlib.util
import io
import json
import os
import sys
import tempfile
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location(
    "hook", os.path.join(HERE, "claude-md-size-check.py")
)
hook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hook)

PASS = FAIL = 0


def run(payload):
    sys.stdin = io.StringIO(json.dumps(payload))
    out = io.StringIO()
    with redirect_stdout(out):
        hook.main()
    text = out.getvalue().strip()
    return json.loads(text)["hookSpecificOutput"]["additionalContext"] if text else ""


def check(name, got, want):
    """want is a substring the output must contain, or "" for silence."""
    global PASS, FAIL
    ok = (got == "") if want == "" else (want in got)
    print(("OK   " if ok else "FAIL ") + name + ("" if ok else f"  → got: {got!r}"))
    PASS, FAIL = PASS + ok, FAIL + (not ok)


with tempfile.TemporaryDirectory(prefix="claude-md-size-test.") as root:
    target = os.path.join(root, "CLAUDE.md")
    other = os.path.join(root, "README.md")
    hook.MARKERS = os.path.join(root, "markers")
    hook.LIMITS = {target: (100, 200)}

    def size(n):
        with open(target, "w") as f:
            f.write("x" * n)

    def edit(path, session="s1"):
        return {
            "session_id": session,
            "tool_name": "Edit",
            "tool_input": {"file_path": path},
        }

    size(50)
    check("under limit is silent", run(edit(target)), "")
    size(150)
    check("over limit warns", run(edit(target)), "over its 100 limit")
    check("second edit same session is silent", run(edit(target)), "")
    check("new session warns again", run(edit(target, "s2")), "what grew it")
    check("other file is silent", run(edit(other, "s3")), "")
    check(
        "bash naming the file warns",
        run({"session_id": "s4", "tool_input": {"command": f"cp x {target}"}}),
        "over its 100 limit",
    )
    below = run(edit(target, "s5"))
    check("below rebuild size still warns", below, "over its 100 limit")
    check(
        "below rebuild size has no rebuild advice",
        "first-principles" if "first-principles" in below else "",
        "",
    )
    size(250)
    check("rebuild size advises a pass", run(edit(target, "s6")), "first-principles")
    os.remove(target)
    check("missing file is silent", run(edit(target, "s7")), "")

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
