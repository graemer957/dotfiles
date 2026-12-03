#!/usr/bin/env python3
"""Gate instruction-file edits on bcp having run in this turn or the last.

On an Edit/Write to an instruction file — a SKILL.md, a CLAUDE.md, anything
under a .claude/{skills,rules,hooks}/ directory, or their chezmoi sources
(dot_claude/...) — or a Bash command that both names such a path and carries a
mutating token (sed -i, redirection, tee, an interpreter, cp/mv/rm, or a
segment run by install/truncate/ln/patch, `awk -i inplace` or `nu`), checks the
session transcript for a bcp run (the skill loaded, or its authoring checklist
read) within the last two human turns (the turn that showed a draft and the one
that approved it), or, for a call from a subagent, anywhere in that subagent's
own transcript, since the hook payload carries the main session's. The marker
`bcp-mark.py` touches counts the same way, since the transcript can lag the
hook. Absent both, denies the call with instructions to read the checklist and
retry; present, stays silent.
Non-instruction paths always fall through, as does a Bash command that only
reads (cat/rg/sed -n) an instruction file, including one that redirects stderr
or discards output.

Bash is matched on the command text because its payload carries no file_path:
the path is whatever the command string names, so the same patterns run over
the string, anchored at a path boundary rather than a leading slash so relative
paths (`.claude/skills/x/SKILL.md`) match too. A command run inside an
instruction directory (the payload's cwd, or a leading `cd`) names one through
any relative path, and one run in a .claude or dot_claude directory through a
relative skills/, rules/ or hooks/ path. A false positive costs one
checklist read; a miss costs the audit — so the mutating-token net is broad.
A redirection or `tee` is judged by its target: it counts as a write only when
the target itself names an instruction path, or is a shell variable the command
string cannot resolve. `2>&1` and `/dev/null` are how a read command silences
noise, so counting them as writes would gate reading an instruction file as
well as editing one. A variable the command assigns a literal value exactly
once reads as that value wherever it is used, so a path held in `$D` is
judged as the path; a command holding a here-document is read unexpanded.

Running a script kept under a skills or hooks folder is not an edit, whichever
interpreter or shebang starts it: its text was audited when it was written, so
the command is judged with that run left out. Two things gate a run whatever
starts it: an argument naming an instruction path, since a script handed a
target writes it, and the script's own text naming one outside comments, since
such a script may write it unasked. The gate reads the script to tell; one it
cannot read, one fed a here-document, and a command the shell-word parser
rejects are judged on the command text alone.

An Edit/Write to a CLAUDE.md has a second condition once bcp is seen: the
refute skill must have been invoked somewhere in the session, and its log must
name that file within its window, as a review or a recorded skip. Those files
steer every session that loads them and their author reads the review in place
of the prose, so the edit waits for one. The invocation is looked for across the
whole session because the edit can land many turns after the review, once its
findings have been walked. The log clears a file for its window, since nothing
here can tell two changes to one file apart, so each edit let through is added
to the log, where edits per review can be counted. A Bash command meets the same
condition only for a CLAUDE.md it plainly writes: the target of a redirection or
`tee`, or an argument of `sed -i`, `cp`, `mv`, `install`, `ln`, `patch` or
`truncate`. Its text names CLAUDE.md far more often than it edits one, and a
false positive here costs a review.

Fail-open on a missing or unreadable transcript, and on a refute log module
that cannot be loaded: the gate backstops recall, and locking out every
instruction edit on a harness quirk costs more than one missed audit — the
rule and memory layers still stand.
"""

import importlib.util
import json
import os
import re
import shlex
import sys
from pathlib import Path

CLAUDE_MD = re.compile(r"/CLAUDE\.md$")
REFUTE_COMMAND = "<command-name>/refute</command-name>"
REFUTE_LOG = Path(__file__).resolve().parent.parent / "skills/refute/refute_log.py"

# A skill's `runs/` directory holds a script's state between steps, not text
# any session loads.
NOT_RUN_STATE = r"(?!skills/[^/\s'\"]+/runs/)"

INSTRUCTION_PATHS = (
    re.compile(r"/SKILL\.md$"),
    re.compile(r"/CLAUDE\.md$"),
    re.compile(rf"/\.claude/{NOT_RUN_STATE}(skills|rules|hooks)/"),
    re.compile(rf"/dot_claude/{NOT_RUN_STATE}(skills|rules|hooks)/"),
)

# Same set, anchored at a path boundary for scanning a Bash command string; a
# directory named without its trailing slash (a `cd` target) counts too.
DIR_END = r"(?:/|(?=[\s'\";&|)]|$))"
COMMAND_PATHS = (
    re.compile(r"(?:^|[\s/'\"=(])SKILL\.md\b"),
    re.compile(r"(?:^|[\s/'\"=(])CLAUDE\.md\b"),
    re.compile(
        rf"(?:^|[\s/'\"=(])\.claude/{NOT_RUN_STATE}(skills|rules|hooks){DIR_END}"
    ),
    re.compile(
        rf"(?:^|[\s/'\"=(])dot_claude/{NOT_RUN_STATE}(skills|rules|hooks){DIR_END}"
    ),
)
# A path relative to a .claude or dot_claude directory.
PROFILE_RELATIVE = re.compile(r"(?:^|[\s'\"=(])(?:skills|rules|hooks)/")
CD_PREFIX = re.compile(r"^\s*cd\s+(?P<dir>[^\s;&|]+)\s*(?:&&|;)")

MUTATING = re.compile(
    r"(?:sed\s+(?:-[a-zA-Z]*i|--in-place)"
    r"|\bpython[23]?\b|\bperl\b|\bruby\b"
    r"|\bnode\b|\bcp\b|\bmv\b|\brm\b|\bdd\b|\brsync\b"
    r"|\brumdl\s+(?:fmt\b|check\b.*--fix\b)"
    # Downloads write their target: `curl -o`/`--output`, `wget -O`/`--output-document`.
    r"|\bcurl\b.*\s(?:-[a-zA-Z]*o|--output)\b|\bwget\b.*\s(?:-[a-zA-Z]*O|--output-document)\b)"
)

# Writes judged by their target. `(?!>)` keeps `>>` from backtracking to a
# bare `>` and slipping the target check.
TARGETED_WRITE = re.compile(
    r"(?:>>?(?!>)|\btee\b(?:\s+-\S+)*)\s*(?!&\d|/dev/null\b)(\S+)"
)


# Writers spotted only at a segment's command word, since their names are
# common prose (`install`, `patch`) or a file extension (`.nu`).
WRITE_COMMANDS = frozenset({"install", "truncate", "ln", "patch"})
# Words that run the next word as the command.
WRAPPERS = frozenset({"sudo", "env", "command", "exec", "nice", "xargs"})
# What a command the shell-word parser rejects is judged on instead.
UNPARSED_WRITES = re.compile(
    r"\bsed\b[^|;&\n]*\s(?:-[a-zA-Z]*i|--in-place)"
    r"|\bawk\b.*\binplace\b|(?:^|[\s;&|(])(?:install|truncate|ln|patch|nu)\s"
)

INTERPRETERS = frozenset(
    ("python", "python2", "python3", "bash", "sh", "zsh", "fish", "nu")
    + ("node", "perl", "ruby")
)
# Interpreter flags that take no value and leave the next word the script.
PLAIN_FLAGS = frozenset({"-u", "-B", "-E", "-I", "-s", "-x"})
# Words that open a loop or branch body and leave the next word the command.
SHELL_KEYWORDS = frozenset(
    {"do", "then", "else", "elif", "if", "while", "until", "!", "time", "{"}
)
ASSIGNMENT = re.compile(r"^\w+=")
LITERAL_ASSIGNMENT = re.compile(r"^(\w+)=([^$`]*)$")
GATED_SCRIPT = re.compile(
    r"(?:^|/)(?:\.claude|dot_claude)/(?:skills|hooks)/.+(?<!\.md)$"
)
# A file name in a Markdown code span is prose the script prints, not a path it opens.
INSTRUCTION_LITERAL = re.compile(
    r"(?<!`)(?:SKILL|CLAUDE)\.md|(?:\.claude|dot_claude)/(?:skills|rules|hooks)/"
)
SEPARATORS = frozenset(";|&()\n")


def in_instruction_dir(directory):
    """Whether a directory lies inside a skills, rules or hooks folder of a profile."""
    return any(p.search(directory.rstrip("/") + "/") for p in INSTRUCTION_PATHS[2:])


def profile_root(directory):
    return os.path.basename(directory.rstrip("/")) in (".claude", "dot_claude")


def working_dir(command, cwd):
    """The directory relative paths resolve against: a leading `cd <dir>`, else cwd."""
    m = CD_PREFIX.match(command)
    if m:
        return os.path.join(cwd or "", os.path.expanduser(m["dir"].strip("'\"")))
    return cwd or ""


def names_instruction_path(command, cwd):
    """Whether the command names an instruction path, or runs where a relative path is one."""
    if any(p.search(command) for p in COMMAND_PATHS):
        return True
    where = working_dir(command, cwd)
    return in_instruction_dir(where) or (
        profile_root(where) and bool(PROFILE_RELATIVE.search(command))
    )


def instruction_target(target, where):
    """Whether a redirect or `tee` target is an instruction path, or a variable."""
    if "$" in target or any(p.search(target) for p in COMMAND_PATHS):
        return True
    if target.startswith(("/", "~")):
        return False
    return in_instruction_dir(where) or (
        profile_root(where) and bool(PROFILE_RELATIVE.search(target))
    )


def writes_instruction_path(command, cwd):
    """True when a redirect or `tee` targets an instruction path, or a variable."""
    where = working_dir(command, cwd)
    return any(
        instruction_target(t.strip("'\""), where)
        for t in TARGETED_WRITE.findall(command)
    )


def sed_in_place(arguments):
    return any(
        w == "--in-place" or re.fullmatch(r"-[a-zA-Z]*i\S*", w) for w in arguments
    )


def command_writes(command):
    """Whether a segment's command word is a writer MUTATING cannot spot by name."""
    try:
        parts = segments(command)
    except ValueError:
        return bool(UNPARSED_WRITES.search(command))
    for words in parts:
        i = 0
        while i < len(words) and (
            words[i] in SHELL_KEYWORDS
            or words[i] in WRAPPERS
            or ASSIGNMENT.match(words[i])
        ):
            i += 1
        if i == len(words):
            continue
        name, rest = os.path.basename(words[i]), words[i + 1 :]
        if name in WRITE_COMMANDS:
            return True
        if name == "sed" and sed_in_place(rest):
            return True
        if name in ("awk", "gawk") and any(
            w in ("inplace", "-iinplace", "--include=inplace") for w in rest
        ):
            return True
        # nu runs a skill's script, judged above, or code that may write.
        if name == "nu":
            script = next((w for w in rest if not w.startswith("-")), None)
            if "-c" in rest or "--commands" in rest or not script:
                return True
            if not GATED_SCRIPT.search(script):
                return True
    return False


def segments(command):
    """The command's shell words, split at `;`, `&&`, `||`, `|`, newlines and parentheses."""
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


def literal_assignments(words):
    """{name: value} when the words only assign literal values, else None."""
    if words and words[0] == "export":
        words = words[1:]
    found = [LITERAL_ASSIGNMENT.match(w) for w in words]
    if not words or not all(found):
        return None
    return {m.group(1): m.group(2) for m in found}


def expand_assignments(command):
    """The command with each variable it assigns a literal value once replaced by that value."""
    # A here-document's body splits into shell words it is not.
    if "<<" in command:
        return command
    try:
        parts = segments(command)
    except ValueError:
        return command
    values, reassigned = {}, set()
    for words in parts:
        for name, value in (literal_assignments(words) or {}).items():
            if name in values:
                reassigned.add(name)
            values[name] = value
    for name in values.keys() - reassigned:
        value = values[name]
        command = re.sub(rf"\$(?:{name}\b|\{{{name}\}})", lambda _, v=value: v, command)
    return command


def script_run(words, cwd=None):
    """(script, arguments) when the words run a script kept under a skills or hooks folder."""
    i = 0
    while i < len(words) and words[i] in SHELL_KEYWORDS:
        i += 1
    while i < len(words) and ASSIGNMENT.match(words[i]):
        i += 1
    if i < len(words) and os.path.basename(words[i]) in INTERPRETERS:
        i += 1
        while i < len(words) and words[i] in PLAIN_FLAGS:
            i += 1
    if i == len(words) or words[i].startswith("-"):
        return None
    script = words[i]
    if not GATED_SCRIPT.search(script) and not (
        not script.startswith(("/", "~", "$"))
        and GATED_SCRIPT.search(os.path.join(cwd or "", script))
    ):
        return None
    return words[i], words[i + 1 :]


def names_instruction_file(script, cwd):
    """Whether the script's text names an instruction path outside comments; None if unreadable."""
    path = Path(os.path.expandvars(os.path.expanduser(script)))
    if not path.is_absolute():
        path = Path(cwd or ".") / path
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError:
        return None
    return any(
        INSTRUCTION_LITERAL.search(line)
        for line in lines
        if not line.lstrip().startswith(("#", "//"))
    )


def judge_script_runs(command, cwd):
    """(gated, rest): whether a script run must be gated, and the command without the harmless runs."""
    try:
        parts = segments(command)
    except ValueError:
        return False, command
    kept, dropped = [], False
    for words in parts:
        if "<<" not in command and literal_assignments(words) is not None:
            dropped = True
            continue
        run = script_run(words, cwd)
        if not run or any(a.startswith("<<") for a in run[1]):
            kept.append(words)
            continue
        script, arguments = run
        if any(p.search(a) for a in arguments for p in COMMAND_PATHS):
            return True, command
        named = names_instruction_file(script, cwd)
        if named:
            return True, command
        if named is None:
            kept.append(words)
        else:
            dropped = True
    if not dropped:
        return False, command
    return False, " ; ".join(" ".join(words) for words in kept)


def bcp_seen(payload):
    """bcp in the last two human turns, or anywhere in the calling subagent's own run."""
    # Imported here so a missing module touches only instruction-path calls.
    from bcp_window import (
        bcp_ran,
        has_origin,
        invokes_bcp,
        load,
        marked_since_window,
        marker_path,
    )

    transcript = payload.get("transcript_path") or ""
    agent_id = payload.get("agent_id")
    if agent_id:
        if marker_path(transcript, agent_id).exists():
            return True
        own = Path(transcript).with_suffix("") / "subagents" / f"agent-{agent_id}.jsonl"
        try:
            entries = load(own)
        except OSError:
            entries = []
        if any(invokes_bcp(e, has_origin(entries)) for e in entries):
            return True
    entries = load(transcript)
    return bcp_ran(entries, 2) or marked_since_window(
        entries, 2, marker_path(transcript)
    )


def refute_log():
    """The refute skill's log module, or None when it won't load."""
    try:
        spec = importlib.util.spec_from_file_location("refute_log", REFUTE_LOG)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    except Exception:  # noqa: BLE001 - any fault in another skill's script fails open
        return None


def claude_md_writes(command, cwd):
    """The CLAUDE.md paths a Bash command plainly writes."""
    words = [t.strip("'\"") for t in TARGETED_WRITE.findall(command)]
    try:
        parts = segments(command)
    except ValueError:
        parts = []
    for part in parts:
        name = os.path.basename(part[0])
        in_place = name == "sed" and sed_in_place(part[1:])
        if in_place or name in ("cp", "mv", "install", "ln", "patch", "truncate"):
            words += part[1:]
    paths = []
    for word in words:
        if word == "CLAUDE.md" or CLAUDE_MD.search(word):
            path = Path(os.path.expandvars(os.path.expanduser(word)))
            paths.append(str(path if path.is_absolute() else Path(cwd or ".") / path))
    return list(dict.fromkeys(paths))


def session_entries(payload):
    """The session's transcript, with the calling subagent's own after it."""
    from bcp_window import load

    transcript = payload.get("transcript_path") or ""
    found = load(transcript)
    agent_id = payload.get("agent_id")
    if agent_id:
        own = Path(transcript).with_suffix("") / "subagents" / f"agent-{agent_id}.jsonl"
        try:
            found += load(own)
        except OSError:
            pass
    return found


def refute_invoked(payload):
    """Whether the refute skill was loaded, or typed as a command, in this session."""
    from bcp_window import blocks

    for entry in session_entries(payload):
        for block in blocks(entry):
            if entry.get("type") == "assistant":
                if (
                    block.get("type") == "tool_use"
                    and block.get("name") == "Skill"
                    and (block.get("input") or {}).get("skill") == "refute"
                ):
                    return True
            elif block.get("type") == "text" and REFUTE_COMMAND in block["text"]:
                return True
    return False


def refute_missing(path, payload):
    """What a CLAUDE.md edit still lacks: a phrase for the denial, or None."""
    log = refute_log()
    if log is None:
        return None
    try:
        invoked = refute_invoked(payload)
    except OSError:
        return None
    if not invoked:
        return "the refute skill has not been invoked in this session"
    if not log.cleared(path):
        return (
            "the refute skill's log holds no review or open skip for "
            f"{log.canonical(path)} in the last day"
        )
    try:
        log.passed(path)
    except OSError:
        pass
    return None


def deny(reason):
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": reason,
                }
            }
        )
    )


def main():
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return
    if not isinstance(payload, dict):
        return

    tool = payload.get("tool_name")
    tool_input = payload.get("tool_input", {})
    if tool in ("Edit", "Write"):
        if not any(
            p.search(tool_input.get("file_path", "")) for p in INSTRUCTION_PATHS
        ):
            return
    elif tool == "Bash":
        command = expand_assignments(tool_input.get("command", ""))
        cwd = payload.get("cwd")
        if not names_instruction_path(command, cwd):
            return
        gated, command = judge_script_runs(command, cwd)
        if not gated:
            if not names_instruction_path(command, cwd):
                return
            if not (
                MUTATING.search(command)
                or command_writes(command)
                or writes_instruction_path(command, cwd)
            ):
                return
    else:
        return

    try:
        seen = bcp_seen(payload)
    except OSError:
        return

    if not seen:
        deny(
            "Instruction-file gate: this edit targets a skill/CLAUDE.md/rule/hook, "
            "and the bcp authoring checklist, which instruction files are checked "
            "against, has not been in front of you in this turn or the last. "
            "Read the bcp skill's authoring.md (invoke Skill(bcp) first if "
            "the skill has not loaded this session), apply its checklist to the change "
            "(and to any draft already shared in chat), then retry this exact edit."
        )
        return

    if tool == "Bash":
        paths = claude_md_writes(
            expand_assignments(tool_input.get("command", "")), payload.get("cwd")
        )
    else:
        path = tool_input.get("file_path", "")
        paths = [path] if CLAUDE_MD.search(path) else []
    for path in paths:
        missing = refute_missing(path, payload)
        if missing:
            deny(
                f"Refute gate: this edit changes a CLAUDE.md, and {missing}. Invoke "
                "the refute skill on the change, then retry this exact edit: its "
                "first step records a skip for an edit that alters no instruction, "
                "and carries forward a review of this change that an earlier session "
                "logged. The log is keyed on the path the edit lands on."
            )
            return


if __name__ == "__main__":
    main()
