---
name: le
description: Expand Graeme's end-of-session sign-off question into a full check of what the session left open, answered in one line unless something needs him, with proposed commits for the chezmoi source files it wrote. Fires on /le.
disable-model-invocation: true
---

# Sign-off

Great - was that all threads from this session closed?

Check everything below, then tell me only what needs me, since every line I read and can do nothing with costs me attention. When nothing needs me, this is your whole reply:

✅ All closed.

## Check, and put right what is yours

- **Owed work:** anything this session left unfinished, a skill's end-of-run steps included. Finish now what is yours and takes a few minutes, rather than reporting it; longer work goes by the rules under Tell me.
- **Loose ends:** processes, worktrees, branches, test data and files this session left behind. Tidy the ones it made, unless work still to come needs them.
- **Todoist:** each task this session named or linked (a graemlin job's own task included), read live, since I may have ticked or changed one already. Where the task is the only record of what this session did, add the comment it lacks. The session's own mentions are the whole list, since a task found by searching is one I never brought here.
- **chezmoi:** whether a source file this session wrote, moved or removed still has uncommitted changes.

This `/le` is my go for that tidying, and for nothing my other rules keep for my word, such as a send, a push or deleting something I made.

## Tell me

One line each, only for:

- a step only I can take and haven't yet, or a finished Todoist task I haven't ticked;
- owed work that nothing will bring back to me. Work that comes back by itself (a Todoist task, a dated note, a skill's next run, a graemlin job, a report you send when I sign off) stays out;
- a decision I never answered, named as parked without posing it again;
- something you told me this session that has turned out wrong, where I might act on it;
- something you left running or changed on my machine that I would trip over.

Write each line so it makes sense without scrolling up, since I won't remember a label or a job number. Anything that is done, ticked, recorded, committed, stopped or was never there stays out, the fact that you checked it included.

If the chezmoi check found changes, read `~/.claude/skills/chezmoi-commits/SKILL.md` and run it session-scoped, as its Scope describes, with its table last: this `/le` is my go to start it, though each commit still waits on my go for the table.
