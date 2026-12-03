#!/usr/bin/env python3
"""Self-tests for load-protocol.py.

Drives the hook's main() with synthetic UserPromptSubmit payloads.
Run: ./load-protocol.test.py
"""

import importlib.util
import io
import json
import os
import sys
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location(
    "hook", os.path.join(HERE, "load-protocol.py")
)
hook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hook)

PASS = FAIL = 0


def fires(prompt):
    sys.stdin = io.StringIO(json.dumps({"prompt": prompt}))
    out = io.StringIO()
    with redirect_stdout(out):
        hook.main()
    text = out.getvalue().strip()
    return (
        bool(text)
        and "this applies"
        in json.loads(text)["hookSpecificOutput"]["additionalContext"]
    )


def check(name, prompt, want):
    global PASS, FAIL
    ok = fires(prompt) == want
    print(("OK   " if ok else "FAIL ") + name)
    PASS, FAIL = PASS + ok, FAIL + (not ok)


# Fires: the ways he says it.
check("bare word", "load", True)
check("that's load", "That's load, you could have settled it", True)
check("cognitive load", "This is too much cognitive load", True)
check("misspelt cognative", "my **cognative load** is not cheap", True)
check("capitalised", "Load. Just pick one.", True)
check("heading it off", "don't ask me the naming question, that's load", True)

# Silent: other words and senses the match must skip.
check("loaded", "the rule loaded fine", False)
check("loads", "it loads on every request", False)
check("upload", "upload the Tolgee keys", False)
check("load-bearing", "annotate the load-bearing moment", False)
check("skill load", "Load the `bcp` skill and follow its authoring.md", False)
check("skill load no article", "load `mise` in their shell", False)
check(
    "pasted block",
    "<pasted_content id=1>cognitive load</pasted_content id=1> ok",
    False,
)
check("system reminder", "<system-reminder>load</system-reminder>", False)
check("quoted line", "> that's load\nagreed", False)
check("no word", "ship it", False)
check("empty", "", False)

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
