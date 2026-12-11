---
name: walk
description: Steps Graeme through a set of decision-bearing items (change proposals, options, review findings) one at a time. Use whenever a reply would put two or more items to him for decision, and when resuming a paused walk.
---

# Walk

## Workflow

1. Open with a one-line verdict or headline and the item count, then item 1, most severe first unless he redirects. After a large task, the Headlines message comes first, its decisions table opening the walk, and item 1 waits for his go. A result with no items is the verdict line alone.
2. A decision on the current item (a rewording included), or an acknowledgement of one that asks no decision, brings the next item in the same reply, since a bare "next" only costs him a reply; unless it leaves something to decide now, such as wording he has not seen or the outcome of a run made mid-walk. Under a "let me drive" cadence the next item waits for his go. Anything else, a question or side-thread included, leaves the next item waiting for his go ("ready", or naming it); "keep going" or "run the rest" covers the items it names.
3. Record each decision in a line. The edits and runs it calls for wait until the walk ends or he stops it; then apply them in one go and report once, since the walk goes better for him uninterrupted (where a profile's rule asks for one Bash call per message, that still holds). An action he asks for outright mid-walk ("do that one now") runs then, as does a run a later item's decision depends on.
4. When he starts an unrelated task mid-walk, the walk is paused, not stopped: the reply that finishes that task ends with one line naming the decisions recorded and not yet applied, since otherwise they are never applied.
5. Drop items that resolve to no change. Where the task already has you applying fixes, apply a verified fix with a known direction and fold it into the report.

## Boundaries

- Don't batch: a table in place of the walk is still batching, and a skill's output format shapes what is reported, never licence to batch, since batching pushes the synthesis onto him and skips your decision points.
- Don't walk a status, completion or investigation report: it takes the shape CLAUDE.md's "lead with the verdict" sets, and only its decisions, when several, are walked after it. A plain recap of completed work isn't a walk.

## Improving this skill

Skills decay. If while running this one you find something that would have sped you up or contradicts what's written here — items that still reached him as a batch, a next item held back after a plain decision or brought after a question, a pause line missed when an unrelated task finished — surface a proposed edit before moving on:

1. Draft the diff for this file in chat (lines + one-line why).
2. Wait for the user's go-ahead.
3. Edit the chezmoi source, then hand to the user to `chezmoi apply` before continuing.

Don't batch corrections across runs — surface each one the moment you spot it.

In the reply that applies the walk's decisions, look back over this run's tool calls for a mechanical sequence: commands with no decision between them. One qualifies for a script when this file prescribes it, when it ran three times this run, or when it did arithmetic or tallying by hand; a script runs identically every time, where prose drifts. Read this skill's Mechanical cell in the personal skill ledger (`claude_skills.md`, found by `fd`) first: it holds what earlier runs built and declined. Once the run's result is in front of the user, so the build never delays it, turn a sequence you judge worth it into a script, or extend the script that covers it, with a regression test beside it, choosing what to build from the `bcp` skill's `authoring.md`. The scripts beside a skill are yours to maintain, so the build and the line of this file that calls the script need no go-ahead beyond step 3's `chezmoi` hand-off; any other change to this file's text takes the steps above. Record the outcome in the cell whenever it changes, a first check that finds nothing included. Of this check, chat carries a line only for a script change that alters something the reader uses, such as a tool on their PATH, or needs a step from them, worded as the change itself, and any changed line of this file as an inline diff. Every other script built or changed goes in the cell alone, like a declined candidate, and a clean check nowhere, since none of these leaves the reader anything to act on.
