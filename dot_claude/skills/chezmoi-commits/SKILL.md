---
name: chezmoi-commits
description: >-
  Split the pending changes in the chezmoi source tree into small, distinct
  commits with house-style subjects — one theme per commit, subject only —
  hand back a table of the proposed commits for approval, then commit and
  push them on the go. Use on /chezmoi-commits after editing dotfiles, skills,
  rules or hooks that chezmoi manages, or from /le for the files the
  session wrote.
disable-model-invocation: true
model: opus
---

# Chezmoi commits

## Scope

Everything pending in the chezmoi source tree, unstaged and untracked;
anything already staged stops the run at step 1. When the source tree is
not the session cwd, every git command runs as `git -C <src>` with `<src>`
from `chezmoi source-path`.

A session-scoped run, which `/le` starts, covers only the source files this
session wrote, moved or removed, by any route (an Edit or Write, a shell
write or `mv`, `chezmoi add`; both paths of a rename), since the sign-off
reviews this session's work alone. A file `chezmoi add` copied counts as
wholly this session's, and a rename it staged with `git mv` is unstaged
(`git -C <src> restore --staged <paths>`) before step 1, since that staging
is its own. A file whose diff also holds a change this session didn't make,
or a change it can't attribute, is left out and named in one line above the
table, for a full run to commit, since its row would present another
session's change as this one's; with no file left, that line is the run's
whole output. The run skips Improving this skill, which would add text
after the table's question or leave fresh changes at sign-off.

## Definitions

House style is what the repo's own log shows (`git log --oneline -40`); when
the log and this list disagree, the log wins.

- The subject is the whole message: the change is small enough for one line
  to carry it, and the diff carries the rest.
- Imperative mood, the verb first and bare (`Add`, `Drop`, `Fix`, `Require`,
  `Skip`), then the effect or the tool by its user-facing name (`ruff`,
  `gh_ssh`, `/le`), under about 40 characters — the effect named once, with
  no qualifier the diff can restate (``Default `cic` to `--locked` ``, not
  ``Require `--locked` for every crate `cic` installs``). The diff carries
  the mechanism, the hook's file name and the files that ride along:
  ``Add `ruff` to lint Python``, not ``Add `ruff-python-check` to lint
  Python files on edit``.
- A colon carries a why only when the diff can't show it — a gotcha, or a
  choice against the obvious: `Skip the retry prompt: two custom steps fail
  on purpose as a signal`; ``Double-quote the `topg` focus: `\` is literal in
  single quotes``. A why the diff or the file's docstring already states stays
  off: ``Block when `rumdl` is missing``.
- Backticks around every command, identifier, filename and flag.
- A row is a theme: one reviewable concern, named by why the edits were made.
  It holds the change plus everything that only makes sense once it lands — a
  hook's test, the rule that names it, the findings a new lint surfaces, the
  guard that keeps a move in place — and every edit made for the same reason,
  whichever files it falls in: one pass of checklist fixes across seven files
  is one row. The log is read by reason, and a row per edit leaves the reader
  to reassemble it. A row that would leave the tree mid-change is a split too
  far.

## Workflow

1. Run `pending.sh` (beside this file) for the status, the diff against
   `HEAD` and every untracked file in full (a binary by its size). A
   session-scoped run passes as arguments those of its source paths that
   `git status` shows pending (`chezmoi source-path <target>` for a file
   written at its live path). The listing opens with any commits not yet
   pushed, which this run's push would publish too. On the staged refusal
   (exit 1), stop and hand its message back, since the staged rows may be
   another run's awaiting commit; on a path error (exit 2), drop that path
   and re-run.
2. Group hunks into themes, not by directory or file. Order the themes so
   each commit leaves the tree coherent: a function before the alias that
   calls it. A file whose hunks serve two themes is split at commit time, by
   hunk number; a single hunk serving two themes means they are one theme, so
   merge them.
3. Hand back the table (Output format) and stop for the go-ahead: the table
   is the review surface, and a subject is cheaper to fix there than after it
   is signed.
4. On the go, invoke `Skill(bcp)` once if any row names a hook, rule or
   skill file: the instruction-file gate holds `commit.sh` on such a path
   until `bcp` has loaded. Then, for each row in order:
   1. For a file split across rows, stage this row's hunks with
      `stage-hunks.sh` (beside this file) by the hunk numbers `pending.sh`
      printed, which hold after earlier rows commit, and leave its path
      off the commit, or `git add` would stage its other hunks too. Its last
      row needs no staging, since by then the file's remaining diff is that
      row's, so its path goes on the command.
   2. Run `commit.sh` (beside this file) with the subject single-quoted
      (backticks in a double-quoted string get command-substituted) and the
      row's whole-file source paths. It parse-checks every staged file as
      the commit will hold it, since a split file's early row commits a
      state that never existed on disk.
   3. On a parse failure nothing is committed and the row stays staged:
      unstage it (`git -C <src> restore --staged <paths>`), move the
      breaking hunk to a later row or merge the two, and re-run.
   4. Commits are signed through the 1Password agent, so run each in the
      foreground and wait for its prompt; a failed prompt leaves `HEAD`
      unchanged, so stop and hand that row back.
5. Once every row has landed, run `git -C <src> push`, since the go on the
   table covers the push. A go that says commit only skips it, and so does
   a run that handed a row back, since the user may want that row fixed
   before the rest is public. If the push fails, stop and hand back git's
   message: a rejected one means another machine pushed first, and how to
   combine the two is the user's call.
6. Close with `git -C <src> log --oneline -<rows>` and whether the push
   went through.

## Output format

```markdown
| # | Subject | Files |
| - | ------- | ----- |
| 1 | Add `cargo_targets` to size `target/` dirs | `cargo_targets.fish` |
| 2 | Gate `rsync` and download-to-file writes | `executable_bcp-instruction-gate.py` + its test |

The push also publishes 1 earlier commit: Fix `emoji_picker` for `rofi-emoji` 4.2

Commit in this order and push?
```

The line under the table names the unpushed commits `pending.sh` listed, and is left out when there are none: the repo is public, so the table is the user's last look before publishing.

Files by basename — widen to a parent only when two would otherwise render alike; `git add` in step 4 still takes the full source path. A row past four files names the ones the subject is about and counts the rest (`+ 7 scripts it flags`). The question closes the hand-back; an ordering that needs a paragraph after it is a grouping to revisit.

A file split across rows carries `(part)` after its name in each.

## Boundaries

- Don't commit before the go-ahead on the table.
- Don't add a body or a trailer.
- Don't `chezmoi apply` or `chezmoi add`: syncing source and live files is
  the user's step, before or after the commits, and no hook blocks either,
  since a session outside this skill runs `chezmoi add` on a file it creates.
- Don't push without the go on the table, and don't pull, rebase or
  force-push to get a push through.
- Don't amend or rebase to fix a grouping after the fact: a wrong commit is
  followed by a correcting one, or reverted by the user. When the user asks
  to fold a change into an unpushed `HEAD`, amend it with `git -C <src>
  commit --amend --no-edit --only <paths>`; a pushed commit still takes a
  correcting one, since rewriting it would need a force-push.

## Improving this skill

Skills decay. If while running this one you find something that would have
sped you up or contradicts what's written here — a subject the log's style
contradicts, a `chezmoi` or `git` invocation that rotted, a grouping rule
that produced a commit the user re-split, a signing step that misbehaved —
surface a proposed edit before moving on:

1. Draft the diff for this file in chat (lines + one-line why).
2. Wait for the user's go-ahead.
3. Edit the chezmoi source, then hand to the user to `chezmoi apply` before
   continuing.

Don't batch corrections across runs — surface each one the moment you spot
it.

Before the final hand-back, look back over this run's tool calls for a mechanical
sequence: commands with no decision between them. One qualifies for a script when
this file prescribes it, when it ran three times this run, or when it did
arithmetic or tallying by hand; a script runs identically every time, where prose
drifts. Read this skill's Mechanical cell in the personal skill ledger
(`claude_skills.md`, found by `fd`) first: it holds what earlier runs built and
declined. Once the run's result is in front of the user, so the build never
delays it, turn a sequence you judge worth it into a script, or extend the script
that covers it, with a regression test beside it, choosing what to build from
`bcp`'s `authoring.md`. The scripts beside a skill are yours to maintain, so the
build and the line of this file that calls the script need no go-ahead beyond
step 3's `chezmoi` hand-off; any other change to this file's text takes the steps
above. Record the outcome in the cell whenever it changes, a first check that
finds nothing included. Of this check, chat carries a line only for a script
change that alters something the reader uses, such as a tool on their PATH, or
needs a step from them, worded as the change itself, and any changed line of this
file as an inline diff. Every other script built or changed goes in the cell
alone, like a declined candidate, and a clean check nowhere, since none of these
leaves the reader anything to act on.
