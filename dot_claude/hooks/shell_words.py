"""Shell-command parsing for the PreToolUse hooks that judge a Bash command.

A Bash payload carries no file path, only the command string, so a hook that
guards files reads the string. It splits the string into segments at `;`, `&&`,
`||`, `|`, newlines and parentheses, takes each segment's command word past any
loop or branch keyword, wrapper (`sudo`, `env`, `xargs` ...) and variable
assignment, and judges each redirect or `tee` by its target against its own
guarded paths. `2>&1` and `/dev/null` are left out as targets, since they are how
a read command silences noise.

`segments` and `command_words` raise ValueError when the shell-word parser
rejects the command, so each hook picks what it judges such a command on.
"""

import os
import re
import shlex

# `(?!>)` keeps `>>` from backtracking to a bare `>` and slipping the target check;
# `>|` is the clobber redirect, which writes past `noclobber`.
TARGETED_WRITE = re.compile(
    r"(?:(?:>>|>\|?)(?!>)|\btee\b(?:\s+-\S+)*)\s*(?!&\d|/dev/null\b)(\S+)"
)
# Words that run the next word as the command.
WRAPPERS = frozenset({"sudo", "env", "command", "exec", "nice", "xargs"})
# Words that open a loop or branch body and leave the next word the command.
SHELL_KEYWORDS = frozenset(
    {"do", "then", "else", "elif", "if", "while", "until", "!", "time", "{"}
)
ASSIGNMENT = re.compile(r"^\w+=")
SEPARATORS = frozenset(";|&()\n")


def segments(command):
    """The command's shell words, one list per segment."""
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";|&()<>\n")
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    out, words = [], []
    for token in lexer:
        if set(token) <= SEPARATORS:
            out.append(words)
            words = []
        else:
            words.append(token)
    out.append(words)
    return [w for w in out if w]


def command_words(command):
    """(basename, arguments) of each segment's command word."""
    found = []
    for words in segments(command):
        i = 0
        while i < len(words) and (
            words[i] in SHELL_KEYWORDS
            or words[i] in WRAPPERS
            or ASSIGNMENT.match(words[i])
        ):
            i += 1
        if i < len(words):
            found.append((os.path.basename(words[i]), words[i + 1 :]))
    return found


def redirect_targets(command):
    """Each redirect or `tee` target in the command, quotes stripped."""
    return [t.strip("'\"") for t in TARGETED_WRITE.findall(command)]
