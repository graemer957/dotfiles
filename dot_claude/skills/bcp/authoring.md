# Authoring instruction files

Conventions for writing or editing a SKILL.md, CLAUDE.md, path-scoped rule, or hook.

## Frontmatter (SKILL.md)

- Gate a skill that should fire only on explicit invocation with `disable-model-invocation: true` in its frontmatter; prose in the body cannot gate invocation.
- Description = what + when, action-first, third person: it is the surface the model matches to decide relevance.
- A new, renamed, or deleted skill updates its row in the user's skill overview (`skills_overview.md`: model, one-line description) and in the skill ledger (`claude_skills.md`: Headlines, Mechanical), both found by `fd`, in the same edit; the overview is the model authority the harness audit reconciles against.

## Body

- Lean: instructions, each carrying the one-clause why a reader needs to generalise it; the description, the history behind a rule, and tooling the reader's machine may lack stay out.
- Standard section order: Scope → Definitions → Workflow → Output format → Boundaries → Improving this skill. Omit sections with nothing to say.
- Output formats as code-fenced templates so the consumer sees the shape, not prose about it; a format put to the user for approval is shown unfenced, as a filled example as small as still shows the shape, since they judge readability from the rendered view.
- An output template carries only what its reader acts on: the outcome and the pending decisions. What a run produces for its own record (costs, tallies, applied bookkeeping) goes to a file the template names, shown on ask — a block the template lists is produced on every run, whatever a general brevity rule says. A table the reader decides from holds a row per choice, a send the run would make under their name included; each row's evidence stays on ask (a file, a `show` word) rather than inline, no cell repeats a table beside it, and drafted text is shown as it will land, labelled only by what it is. A check table drops a check that found nothing, provided every failed check renders ❌, since silence then reads clean; a Headlines table keeps a row per clean outcome, since that row is the outcome.
- A template for the message a run stops on to hand its reader an outcome and decisions (a review, a triage, an audit), read in chat, has three parts in this order, and a part with nothing in it is left out. The reader skims it in a terminal, and a table is looked up by label where prose is read from start to finish, so the first table alone gives the outcome. The message closes on a `👉 Next` line below the three parts: what the reader does now, then what follows it, since an outcome alone leaves the reader to work out their part, and the last line sits beside where they type, where a table row scrolls out of view. When that step is a question, the line is the question. A row or a footnote states something only the run knows and the reader may act on. Footnotes number three at most, any more given on the reader's ask, since each extra line spends attention the outcome needs. Each cell holds a few words: a row too long for one terminal line turns the whole table into a list. Once the message has been through a real run, the skill keeps that filled message beside its SKILL.md as `headlines-exemplar.md` and the template points at it, since an example settles how brief the message is where an adjective cannot.

  ```markdown
  | | Headlines |
  |---|---|
  | <one emoji> <label> | <a few words> |

  <the table of what the reader decides>

  **Footnotes**
  - **<label>:** <one line>

  👉 Next: <the reader's step now; what follows>
  ```

  A change to this template sets the stamp below to that day, since a work hook raises the Headlines pass again on the next run of each skill whose pass predates it.
  <!-- headlines-template: 2026-12-03 -->
- Boundaries as explicit Don't-X bullets — the one place negative framing belongs.
- A rule that names a command or flag ("never `X`", "don't run `Y`") gets a hook or lint beside it, or states why tooling can't enforce it — a deterministic match left as prose is a fortnightly audit catch instead of a same-day one.
- Every co-authored skill ends with the "Improving this skill" loop: copy the numbered steps and the mechanical-sequence paragraph verbatim from a sibling; adapt only the trigger list to the skill's own failure modes.
- A qualifying mechanical sequence becomes a script matched to the skill's audience, so it runs wherever the skill does: a team-repo skill gets a `just` recipe, the team's standard entry point; a personal skill gets a bash script beside its SKILL.md for glue, and Rust or Python, weighed per case, once the sequence holds logic.

## Rebuilding a CLAUDE.md

A first-principles pass over an always-loaded CLAUDE.md, run when the size hook calls for one or a review shows corrections rising, since rules accrete one reasonable edit at a time until the whole stops being read.

1. Inventory one line per rule, naming the behaviour it drives, and keep a decision log in the scratchpad so a compaction loses nothing.
2. Test each rule: cut one that corrects the model only where Anthropic's guidance for the current model says it now does this by default; move one needed only on a trigger (a file type, a task) to a rule or skill, keeping a one-line core where the behaviour must hold outside that trigger; propose cutting one that serves no goal and prevents no recurring mistake. Before renaming or dropping a section, `rg` for its heading across both profiles' skills and hooks, since scripts parse some by name.
3. Draft the whole change, refute it, then walk Graeme through the behaviour changes alone, each in plain words as now, after, why and a question; reworded rules come as one list for a single OK, so he judges each change once.
4. Restore every clause a refuter shows the rewording lost: no size target outranks a rule.
5. Record the revert point (the chezmoi commit before the edit) in the rebuild's memory note.

## Audit checklist — run before hand-off, naming which sources ran

1. **These conventions** (the sections above).
2. **The instruction-file checklist**: missing why clauses; weasel hedges ("if installed", "where possible"); overlapping or redundant rules; absolutes that should be defaults with an escape hatch; negative framings outside Boundaries; scope ambiguity; contradictions across files; triggers too narrow to justify always-loaded cost.
3. **Anthropic's prompting best-practices doc** — read it, don't paraphrase from memory: <https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices>. It applies to any model-facing instruction text (CLAUDE.md bullets and rules included, not just API prompts); skip it only when the edit adds no new instruction semantics (typo, rewrap, link fix), and name the skip.
4. **The host project's comment/documentation conventions**, when the artifact is checked into a repo.
5. **The ambient BCPs** in the global CLAUDE.md's Best Current Practices, starting with structural fix over doc rule: an instruction edit is itself a doc rule, so name the structural alternative, or why tooling can't enforce the invariant, before sharing the draft.

Reconcile conflicts explicitly — e.g. Don't-X boundaries vs positive framing resolves to: negatives allowed only in Boundaries. Grep the artifact for leftover references to anything the edit changed.
