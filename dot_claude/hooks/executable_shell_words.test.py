#!/usr/bin/env python3
"""Self-tests for shell_words.py.

Pins the parsing cases both bcp-instruction-gate.py and dotfiles-leak-guard.py
judge a Bash command on.
Run: ./shell_words.test.py
"""

import sys

from shell_words import command_words, redirect_targets, segments

PASS = FAIL = 0


def check(name, got, want):
    global PASS, FAIL
    ok = got == want
    print(("OK   " if ok else "FAIL ") + name + ("" if ok else f"  → got {got!r}"))
    PASS, FAIL = PASS + ok, FAIL + (not ok)


def rejects(command):
    try:
        segments(command)
    except ValueError:
        return True
    return False


# Segments: split at every separator, never inside quotes.
check(
    "splits at ; && || | newline and parentheses",
    segments("a 1; b && c || d | e\nf (g)"),
    [["a", "1"], ["b"], ["c"], ["d"], ["e"], ["f"], ["g"]],
)
check(
    "a quoted separator stays in its word",
    segments("echo 'a; b' \"c | d\""),
    [["echo", "a; b", "c | d"]],
)
check("an unbalanced quote is rejected", rejects("echo 'open"), True)

# Command words: past keywords, wrappers and assignments, directory dropped.
check(
    "wrappers and assignments are skipped",
    command_words("sudo env X=1 /usr/bin/install -m644 a b"),
    [("install", ["-m644", "a", "b"])],
)
check(
    "a loop or branch keyword is skipped",
    command_words("if true; then ln -s a b; fi"),
    [("true", []), ("ln", ["-s", "a", "b"]), ("fi", [])],
)
check(
    "a writer's name in quoted prose is an argument",
    command_words('echo "== install"; wc -c f'),
    [("echo", ["== install"]), ("wc", ["-c", "f"])],
)
check("a bare assignment runs no command", command_words("D=/tmp/x"), [])

# Redirect targets: judged by target, read-side noise left out.
check(
    "> and >> give their target",
    redirect_targets("a > out && b >>log"),
    ["out", "log"],
)
check("the clobber >| gives its target", redirect_targets("a >| f.md"), ["f.md"])
check("tee with flags gives its target", redirect_targets("a | tee -a f"), ["f"])
check("a quoted target loses its quotes", redirect_targets('a > "f.md"'), ["f.md"])
check("2>&1 is no target", redirect_targets("rg x 2>&1"), [])
check("/dev/null is no target", redirect_targets("rg x >/dev/null 2>/dev/null"), [])
check(">> /dev/null does not slip to a bare >", redirect_targets("a >> /dev/null"), [])
check("a variable target is kept", redirect_targets('a > "$OUT"'), ["$OUT"])

print(f"\n{PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
