---
paths:
  - "**/*.sh"
  - "**/*.bash"
---

# Shell scripts

- Shell linting is `shellcheck`: quoting, word-splitting, and unchecked-exit
  bugs sit silent until an edge case or hostile input hits them. The
  PostToolUse shell hook runs it on every `.sh` or `.bash` path an Edit,
  Write, or Bash call names: the hook's silence after an edit means clean,
  and a hand-run (for a script the hook didn't see, such as an extensionless
  one with a bash shebang) is a bare `shellcheck <file>`. The tool is required
  on this machine: a missing binary blocks the hook, so stop and report it
  rather than hand back unchecked work.
- Each group of findings in the hook's report opens with what to do with it:
  fix all in a personal script, or fix only the listed ones in a team repo.
  Follow that instruction, since the hook's team-repo check puts a script in
  the same group every time, where judging each edit drifts. A hand-run
  follows the instruction the hook would give that path.
