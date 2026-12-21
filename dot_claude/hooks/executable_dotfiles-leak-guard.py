#!/usr/bin/env python3
"""Block private references from entering the public dotfiles.

The chezmoi source is published as a public GitHub repository, so anything
written into it, or into a live file chezmoi manages or will be asked to add,
is published on the next push. This PreToolUse hook denies a call that would
add a private term there: the employer, colleagues, customers, ticket IDs or
the private notes vault.

Terms come from a private list outside the public tree (TERMS_FILE, or the
path in $DOTFILES_LEAK_TERMS), one Python regex per line, so the list itself
never ships; NOTES_VAULT is the one built-in. A missing list leaves only the
built-in, since a machine without the work tree holds none of its terms.

A guarded path is the chezmoi source, a live file chezmoi manages, or a file
under ~/.claude's authored directories (where new files wait for `chezmoi
add`), judged after resolving symlinks. Only added text counts: a term already
in the file does not block an edit that keeps it, so an edit beside an existing
mention goes through.

- Edit/MultiEdit/Write: a term counted more often in the new text than in the
  text it replaces.
- Bash naming a guarded path (or run from inside the source) with a write
  token: a term in the command text, or in any non-guarded file it names
  (a commit message file, a copy source). A bare word names a file when one
  of that name exists in the cwd. A relative redirect or `tee` target is
  judged from the cwd and from each directory a `cd` in the command moves to.
  `chezmoi add` and `chezmoi re-add`: a term
  counted more often in each named live file than in its source copy, every
  managed file for a `re-add` that names none.

The hook's own files are exempt, since they must name the built-in pattern.
So is the script a command runs when it is in PROFILE_WRITERS: it writes only
under the active profile ($CLAUDE_CONFIG_DIR), which is private in the work
profile, so its arguments never reach the public tree. Every other path the
command names is still judged.
"""

import json
import os
import re
import shlex
import subprocess
import sys

from shell_words import command_words, redirect_targets

HOME = os.path.expanduser("~")
SOURCE = os.path.realpath(HOME + "/.local/share/chezmoi")
CLAUDE_HOME = HOME + "/.claude"
AUTHORED = ("skills", "hooks", "rules", "commands", "agents")
UNMANAGED_ROOTS = (HOME + "/dev/", HOME + "/Documents/", CLAUDE_HOME + "/projects/")
TERMS_FILE = HOME + "/dev/work/.claude/hooks/dotfiles-private-terms.txt"
NOTES_VAULT = re.compile(r"(?i)\bobsidian\b")
SELF = re.compile(r"(?:^|/)(?:executable_)?dotfiles-leak-guard(?:\.test)?\.py$")
MAX_READ = 1 << 20
PROFILE_WRITERS = ("skills/refute/refute_log.py",)
INTERPRETERS = ("python", "python3", "bash", "sh")

# chezmoi's global flags may stand before the subcommand, a value after some.
CHEZMOI = r"\bchezmoi\b(?:\s+-\S+(?:\s+[^-\s;&|]\S*)??)*\s+"
WRITE_TOKEN = re.compile(
    r"\bsed\b[^|;&\n]*\s(?:-[a-zA-Z]*i|--in-place)|\bperl\s+-[a-zA-Z]*i|<<"
    r"|\b(?:cp|mv|rsync|dd|sponge|python3?|perl|ruby|node|commit)\b"
    r"|\bcurl\b.*\s(?:-[a-zA-Z]*o|--output)\b|\bwget\b.*\s(?:-[a-zA-Z]*O|--output-document)\b"
    rf"|commit\.sh|{CHEZMOI}(?:re-)?add\b"
)
# Writers spotted only at a segment's command word, since their names are
# common prose (an `echo "== install"` label).
WRITE_COMMANDS = frozenset({"install", "ln", "patch"})
CHEZMOI_ADD = re.compile(rf"{CHEZMOI}(re-)?add\b(.*?)(?:$|[;&|\n])")
CD = re.compile(r"(?:^|[;&|(\n])\s*(?:cd|pushd)\s+([^\s;&|)]+)")


def load_patterns():
    patterns = [NOTES_VAULT]
    path = os.environ.get("DOTFILES_LEAK_TERMS", TERMS_FILE)
    for line in read(path).splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            patterns.append(re.compile(line))
    return patterns


def read(path):
    try:
        if os.path.isfile(path) and os.path.getsize(path) <= MAX_READ:
            with open(path, encoding="utf-8", errors="ignore") as f:
                return f.read()
    except OSError:
        pass
    return ""


def source_path(real):
    """The chezmoi source file behind a live path, or None when unmanaged."""
    try:
        out = subprocess.run(
            ["chezmoi", "source-path", real],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def guarded(path):
    real = os.path.realpath(path)
    if real == SOURCE or real.startswith(SOURCE + "/"):
        return True
    if real == CLAUDE_HOME + "/CLAUDE.md" or any(
        real.startswith(f"{CLAUDE_HOME}/{d}/") for d in AUTHORED
    ):
        return True
    if not real.startswith(HOME + "/") or real.startswith(UNMANAGED_ROOTS):
        return False
    return source_path(real) is not None


def added(patterns, new, old=""):
    """Matched text of each pattern seen more often in new than in old."""
    hits = []
    for pattern in patterns:
        found = pattern.findall(new) if new else []
        if len(found) > len(pattern.findall(old)):
            first = pattern.search(new).group(0)
            hits.append(first)
    return hits


def words(command):
    try:
        return shlex.split(command, comments=False)
    except ValueError:
        return command.split()


def path_tokens(command, cwd):
    paths = []
    for word in words(command):
        word = word.lstrip("<>").split("=")[-1]
        if (
            "/" not in word
            and word not in (".", "..")
            and not (word and os.path.exists(os.path.join(cwd, word)))
        ):
            continue
        word = os.path.expandvars(os.path.expanduser(word))
        paths.append(word if os.path.isabs(word) else os.path.join(cwd, word))
    return paths


def managed_pairs():
    """(live, source) for every file `re-add` can write; empty when chezmoi cannot say."""
    try:
        out = subprocess.run(
            ["chezmoi", "managed", "-i", "files", "-p", "all", "-f", "json"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        entries = json.loads(out.stdout) if out.returncode == 0 else {}
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
        return []
    return [
        (e["absolute"], e["sourceAbsolute"])
        for e in entries.values()
        if isinstance(e, dict)
        and "absolute" in e
        # re-add leaves a template alone, whose live text renders private data.
        and not e.get("sourceAbsolute", ".tmpl").endswith(".tmpl")
    ]


def files_under(path):
    if os.path.isdir(path):
        for root, _, names in os.walk(path):
            for name in names:
                yield os.path.join(root, name)
    elif os.path.isfile(path):
        yield path


def profile_writer(command, cwd):
    """The resolved script the command's first word runs, when in PROFILE_WRITERS."""
    head = words(command)
    if head and os.path.basename(head[0]) in INTERPRETERS:
        head = [w for w in head[1:] if not w.startswith("-")]
    if not head:
        return None
    script = os.path.realpath(os.path.join(cwd, os.path.expanduser(head[0])))
    writers = {os.path.realpath(f"{CLAUDE_HOME}/{p}") for p in PROFILE_WRITERS}
    return script if script in writers else None


def command_writes(command):
    """Whether a segment's command word is a writer named in WRITE_COMMANDS."""
    try:
        parts = command_words(command)
    except ValueError:
        return bool(re.search(r"(?:^|[\s;&|(])(?:install|ln|patch)\s", command))
    return any(name in WRITE_COMMANDS for name, _ in parts)


def working_dirs(command, cwd):
    """The cwd and each directory a `cd` or `pushd` in the command moves to."""
    dirs = [cwd]
    for target in CD.findall(command):
        target = os.path.expanduser(target.strip("'\""))
        dirs.append(os.path.join(dirs[-1], target))
    return dirs


def redirects_to_guarded(command, cwd):
    """Whether a redirect or `tee` targets a guarded path, or a variable.

    A relative target counts when it is guarded from any directory the command
    runs in, since `cd <guarded dir> && echo X > y.md` writes there.
    """
    dirs = working_dirs(command, cwd)
    for target in redirect_targets(command):
        if "$" in target:
            return True
        path = os.path.expanduser(target)
        if os.path.isabs(path):
            if guarded(path):
                return True
        elif any(guarded(os.path.join(d, path)) for d in dirs):
            return True
    return False


def writes(command, cwd):
    return bool(
        WRITE_TOKEN.search(command)
        or command_writes(command)
        or redirects_to_guarded(command, cwd)
    )


def check_bash(patterns, command, cwd):
    """The terms the command would publish, and where the denial says they are.

    The place names the text each term came from and the guarded path that made
    the command count as writing to the dotfiles, since a path-shaped word in
    the command (a comment in a heredoc) can be what made it count.
    """
    hits, found_in = [], []

    def note(found, where):
        if found:
            hits.extend(found)
            found_in.append(where)

    for match in CHEZMOI_ADD.finditer(command):
        targets = path_tokens(match.group(2), cwd)
        if match.group(1) and not targets:
            pairs = managed_pairs()
        else:
            pairs = [
                (path, source_path(os.path.realpath(path)) or "")
                for target in targets
                for path in files_under(target)
            ]
        for path, source in pairs:
            if not SELF.search(path):
                note(added(patterns, read(path), read(source)), path)
    parts = []
    if found_in:
        parts.append(f"{', '.join(found_in)}, which `chezmoi add` would publish")
    runs = profile_writer(command, cwd)
    paths = [p for p in path_tokens(command, cwd) if os.path.realpath(p) != runs]
    via = cwd if guarded(cwd) else next((p for p in paths if guarded(p)), None)
    written_from = len(found_in)
    if via and writes(command, cwd):
        note(added(patterns, command), "the command text")
        for path in paths:
            if not guarded(path):
                note(added(patterns, read(path)), path)
    if len(found_in) > written_from:
        named = ", ".join(found_in[written_from:])
        parts.append(f"{named} (this command writes to the dotfiles at {via})")
    return hits, "; ".join(parts)


def check_file(patterns, tool, args):
    path = args.get("file_path", "")
    if not path or SELF.search(path) or not guarded(path):
        return []
    if tool == "Write":
        return added(patterns, args.get("content", ""), read(os.path.realpath(path)))
    edits = args.get("edits") if tool == "MultiEdit" else [args]
    new = "\n".join(e.get("new_string", "") for e in edits or [])
    old = "\n".join(e.get("old_string", "") for e in edits or [])
    return added(patterns, new, old)


def main():
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return
    tool = payload.get("tool_name", "")
    args = payload.get("tool_input", {}) or {}
    patterns = load_patterns()
    if tool == "Bash":
        hits, where = check_bash(
            patterns, args.get("command", ""), payload.get("cwd") or os.getcwd()
        )
    elif tool in ("Edit", "MultiEdit", "Write"):
        hits = check_file(patterns, tool, args)
        where = args.get("file_path", "")
    else:
        return
    if not hits:
        return
    terms = ", ".join(sorted({f"`{h}`" for h in hits}))
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": (
                        f"Private reference blocked: {terms} in {where}. The chezmoi "
                        "source and the files it manages are published as a public "
                        "repository. Describe the concept without the private name "
                        "(name a note by its filename only, a person by role, a "
                        "ticket not at all), or keep the text in the private work "
                        "profile under ~/dev/work/.claude. Graeme loosens a term by "
                        "editing the list the hook reads; a rewording that only "
                        "disguises the term defeats the guard."
                    ),
                }
            }
        )
    )


if __name__ == "__main__":
    main()
