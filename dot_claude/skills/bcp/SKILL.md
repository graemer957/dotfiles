---
name: bcp
description: Apply Graeme's Best Current Practices (BCPs) — a registry of durable engineering rules, plus conventions for authoring instruction files. Use when creating or editing any SKILL.md, CLAUDE.md, .claude/rules/ file, or hook; when asked to audit an artifact or diff against the BCPs; or when graduating a new BCP candidate into a home.
model: opus
---

# Best Current Practices

## Scope

1. **Authoring** — writing or editing an instruction file (SKILL.md, CLAUDE.md, rule, hook): apply `authoring.md`.
2. **Auditing** — checking an artifact or diff against the BCPs: apply `registry.md`.
3. **Lifecycle** — intake, graduation, and registry upkeep of BCPs.

## Registry

`registry.md` indexes every BCP: statement, home, trigger, detection hint. Each entry carries a standalone statement so an audit pass runs from the registry alone — but the registry is not the home: the authoritative adherence text lives at each BCP's home (a CLAUDE.md bullet, a path-scoped rule, a supporting file in this skill, or another skill's file), and on wording drift the home wins; an entry whose execution was deliberately dropped names the registry as its home, and its statement is then the whole text. The registry is also the only membership list: a bullet living in a rules file or CLAUDE.md is not a BCP unless indexed here, and homes carry no BCP marker — to check whether something is a BCP, or where its text lives, consult the registry, not the home.

## Workflow

1. Identify the task: authoring, audit, or lifecycle.
2. **Authoring**: read `authoring.md` before drafting — a proposed edit shared for approval is already the artifact, not a preview of it, so the audit checklist runs before any draft is shared (naming which sources ran), never after approval.
3. **Audit**: read `registry.md`; select entries whose trigger matches the artifact; report violations one at a time, most severe first.
4. **Lifecycle** (new BCP candidate): confirm it is durable and cross-project; a practice that is work-specific by nature homes in the work profile (its CLAUDE.md, rules or skills) and gets no registry entry, since the registry is public and loads in the personal profile, which cannot read a work home; otherwise add a registry entry; place its adherence text by trigger shape — file-type-bound → path-scoped rule in `~/.claude/rules/`; task-moment → a supporting file in this skill; unscopeable → a terse CLAUDE.md bullet. A home only counts if it loads: confirm it's discoverable in every launch profile that needs it — a `CLAUDE_CONFIG_DIR` profile sees `~/.claude` skills and rules only via the launcher's symlink bridge. New areas become supporting files here (e.g. `rust.md`), read only when their scope applies. If the new BCP introduces a task-moment trigger for this skill, extend the description's use-when list in the same edit.

## Boundaries

- Don't home a BCP in two places — homes are single; the registry points.
- Don't put provenance (names, PR numbers, incidents) in this skill or the registry — both are public; provenance stays in private session memory.

## Improving this skill

Skills decay. If while running this one you find something that would have sped you up or contradicts what's written here — an auto-load miss on an instruction-file edit, a registry entry left stale after a migration, a BCP violated because its home never loaded, a trigger-shape call that placed a BCP wrongly — surface a proposed edit before moving on:

1. Draft the diff for this file in chat (lines + one-line why).
2. Wait for the user's go-ahead.
3. Edit the chezmoi source, then hand to the user to `chezmoi apply` before continuing.

Don't batch corrections across runs — surface each one the moment you spot it.

Before the final hand-back, look back over this run's tool calls for a mechanical sequence: commands with no decision between them. One qualifies for a script when this file prescribes it, when it ran three times this run, or when it did arithmetic or tallying by hand; a script runs identically every time, where prose drifts. Read this skill's Mechanical cell in the personal skill ledger (`claude_skills.md`, found by `fd`) first: it holds what earlier runs built and declined. Once the run's result is in front of the user, so the build never delays it, turn a sequence you judge worth it into a script, or extend the script that covers it, with a regression test beside it, choosing what to build from `authoring.md`. The scripts beside a skill are yours to maintain, so the build and the line of this file that calls the script need no go-ahead beyond step 3's `chezmoi` hand-off; any other change to this file's text takes the steps above. Record the outcome in the cell whenever it changes, a first check that finds nothing included. Of this check, chat carries a line only for a script change that alters something the reader uses, such as a tool on their PATH, or needs a step from them, worded as the change itself, and any changed line of this file as an inline diff. Every other script built or changed goes in the cell alone, like a declined candidate, and a clean check nowhere, since none of these leaves the reader anything to act on.
