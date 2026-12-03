---
paths:
  - "**/*.md"
---

# Markdown

- Markdown linting is `rumdl`. The PostToolUse markdown hook runs it on every
  `.md` path an Edit, Write, or Bash call names outside its `SKIP` paths, with
  the disable list the hook's `DISABLES` mapping gives that path — the single
  home of those lists. A finding is what `rumdl` reports under that list: the
  hook's silence after an edit means clean, and a hand-run (for a file the
  hook didn't see) takes the same `-d` list, since a bare invocation reports
  rules the mapping exempts.
- Fix findings by hand. `rumdl fmt` and `rumdl check --fix` rewrite every
  fixable rule in the file, including the ones the mapping disables, so an
  auto-fix undoes the deliberate formatting those disables protect.
- Each group of findings in the hook's report opens with what to do with it:
  fix all, raise with the user first, or (in a team repo) fix only the listed
  ones. Follow that instruction, since the hook's `READ` list and team-repo
  check put a file in the same group every time, where judging each edit
  drifts. A hand-run follows the instruction the hook would give that path.
- A repo's own `rumdl` config also applies, since `rumdl` finds it from the
  file's path; the hook's `-d` list sits on top of it, so a rule the mapping
  disables stays off even where the repo enables it.
