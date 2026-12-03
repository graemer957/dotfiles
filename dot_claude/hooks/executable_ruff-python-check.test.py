#!/usr/bin/env python3
"""Self-tests for ruff-python-check.py.

Drives the hook's main() with synthetic PostToolUse payloads over fixture files
and checks what it reports. Team-repo cases stub in_team_repo() and today(), so
no git repository or clock change is needed.
Run: ./ruff-python-check.test.py
"""

import datetime
import importlib.util
import io
import json
import os
import sys
import tempfile
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location(
    "hook", os.path.join(HERE, "ruff-python-check.py")
)
hook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hook)

PASS = FAIL = 0
BEFORE = hook.TEAM_SKIP_UNTIL - datetime.timedelta(days=1)


def run_hook(payload, team=False, today=BEFORE):
    """Block reason or additionalContext text the hook emits for payload, or "" when silent."""
    hook.in_team_repo = lambda path: team
    hook.today = lambda: today
    sys.stdin = io.StringIO(json.dumps(payload))
    out = io.StringIO()
    with redirect_stdout(out):
        hook.main()
    text = out.getvalue().strip()
    if not text:
        return ""
    emitted = json.loads(text)
    return emitted.get("reason") or emitted["hookSpecificOutput"]["additionalContext"]


def check(name, got, want):
    """want is a substring the output must contain, or "" for silence."""
    global PASS, FAIL
    ok = (got == "") if want == "" else (want in got)
    print(
        ("OK   " if ok else "FAIL ")
        + name
        + ("" if ok else f"  → got: {got or '<silent>'} | want: {want or '<silent>'}")
    )
    PASS, FAIL = PASS + ok, FAIL + (not ok)


def edit(path, tool="Edit"):
    return {"tool_name": tool, "tool_input": {"file_path": path}}


def bash(command, cwd=None):
    return {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": cwd}


def fixture(root, name, text):
    path = os.path.join(root, name)
    with open(path, "w") as f:
        f.write(text)
    return path


# Fixtures sit under $HOME, not /tmp, because the hook skips /tmp paths as scratch.
with tempfile.TemporaryDirectory(
    prefix=".ruff-hook-test.", dir=os.path.expanduser("~")
) as root:
    clean = fixture(root, "clean.py", 'print("ok")\n')
    unused = fixture(root, "unused.py", 'import os\n\nprint("ok")\n')
    messy = fixture(root, "messy.py", "print( 'ok' )\n")
    notes = fixture(root, "notes.md", "import os\n")
    shebang = fixture(root, "script.py", '#!/usr/bin/env python3\nprint("ok")\n')

    check("findings ask for a fix", run_hook(edit(unused)), "fix every one")
    check("EXE001 reported outside chezmoi source", run_hook(edit(shebang)), "EXE001")
    source = hook.CHEZMOI_SOURCE
    hook.CHEZMOI_SOURCE = root + "/"
    try:
        check("EXE001 ignored in chezmoi source", run_hook(edit(shebang)), "")
    finally:
        hook.CHEZMOI_SOURCE = source

    check("clean file is silent", run_hook(edit(clean)), "")
    check("lint finding reported", run_hook(edit(unused)), "F401")
    check("format finding reported", run_hook(edit(messy)), "would be reformatted")
    check("Write is checked too", run_hook(edit(unused, "Write")), "F401")
    check("non-Python file ignored", run_hook(edit(notes)), "")

    check(
        "Bash naming the file is checked", run_hook(bash(f"python3 {unused}")), "F401"
    )
    both = run_hook(bash(f"cat {unused} {messy}"))
    check("Bash naming two files reports both: lint", both, "F401")
    check("Bash naming two files reports both: format", both, "would be reformatted")
    check(
        "bare path resolves against the session cwd",
        run_hook(bash("cat unused.py", cwd=root)),
        "F401",
    )
    check(
        "bare path resolves against a leading cd",
        run_hook(bash(f"cd {root} && cat unused.py", cwd=os.path.expanduser("~"))),
        "F401",
    )
    check(
        "Bash naming a missing file is silent",
        run_hook(bash(f"cat {root}/nope.py")),
        "",
    )
    check("Bash with no .py token is silent", run_hook(bash(f"ls {root}")), "")
    check("Bash naming a .pyc is silent", run_hook(bash(f"cat {unused}c")), "")

    check("team file skipped before date", run_hook(edit(unused), team=True), "")
    check(
        "team file nudges once date passes",
        run_hook(edit(unused), team=True, today=hook.TEAM_SKIP_UNTIL),
        "start linting team Python",
    )

    which = hook.shutil.which
    hook.shutil.which = lambda name: None
    try:
        check("missing ruff blocks", run_hook(edit(clean)), "cic ruff")
    finally:
        hook.shutil.which = which

    check(
        "no cache left behind",
        "" if not os.path.exists(os.path.join(root, ".ruff_cache")) else "cache",
        "",
    )

with tempfile.NamedTemporaryFile(
    "w", suffix=".py", dir="/tmp", delete=False
) as scratch:
    scratch.write("import os\n")
try:
    check("scratch path skipped", run_hook(edit(scratch.name)), "")
    check("scratch path skipped via Bash", run_hook(bash(f"cat {scratch.name}")), "")
finally:
    os.unlink(scratch.name)

# The work profile's own repository is personal, though it sits under TEAM_ROOT.
check("team repo counts", str(hook.team_tree(hook.TEAM_ROOT + "app")), "True")
check(
    "work profile repo is personal",
    str(hook.team_tree(hook.TEAM_ROOT + ".claude")),
    "False",
)
check(
    "a sibling sharing its prefix is a team repo",
    str(hook.team_tree(hook.TEAM_ROOT + ".claude-tools")),
    "True",
)

print(f"passed={PASS} failed={FAIL}")
sys.exit(FAIL != 0)
