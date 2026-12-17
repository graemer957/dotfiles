#!/usr/bin/env bash
# Self-tests for bcp-instruction-gate.py.
# Feeds the hook synthetic PreToolUse payloads and checks the decision.
# Run: ./bcp-instruction-gate.test.sh
set -uo pipefail

HOOK="$(dirname "$0")/bcp-instruction-gate.py"
REFUTE_LOG="$(dirname "$0")/../skills/refute/refute_log.py"
PASS=0
FAIL=0

# The CLAUDE.md paths the bcp cases edit carry a logged review, so those cases
# turn on bcp alone; the refute cases further down use paths the log lacks.
CONFIG=$(mktemp -d)
export CLAUDE_CONFIG_DIR="$CONFIG"
python3 "$REFUTE_LOG" record --verdict reviewed --note "seeded for the bcp cases" \
  --target /home/g/dev/work/.claude/CLAUDE.md \
  --target /home/g/.local/share/chezmoi/dot_claude/CLAUDE.md \
  --target /home/g/dev/work/platformed/CLAUDE.md >/dev/null
python3 "$REFUTE_LOG" record --verdict skipped --note "link fix" \
  --target /home/g/dev/skipped/CLAUDE.md >/dev/null

HUMAN='{"type":"user","origin":{"kind":"human"},"message":{"content":"go"}}'
# Every fixture opens with the refute skill loaded, so the bcp cases turn on bcp alone.
REFUTE='{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Skill","input":{"skill":"refute"}}]}}'
TYPED_REFUTE='{"type":"user","origin":{"kind":"human"},"message":{"content":"<command-name>/refute</command-name>"}}'
BCP='{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Skill","input":{"skill":"bcp"}}]}}'
READ='{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Read","input":{"file_path":"/x"}}]}}'
NOTIFY='{"type":"user","origin":{"kind":"task-notification"},"message":{"content":"<task-notification>"}}'
READ_CHECKLIST='{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Read","input":{"file_path":"/home/g/.claude/skills/bcp/authoring.md"}}]}}'
CAT_CHECKLIST='{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Bash","input":{"command":"cat /home/g/dev/work/.claude/skills/bcp/authoring.md"}}]}}'
COUNT_CHECKLIST='{"type":"assistant","message":{"content":[{"type":"tool_use","name":"Bash","input":{"command":"rg -c Audit /home/g/.claude/skills/bcp/authoring.md"}}]}}'

WITH_BCP=$(mktemp)
WITHOUT_BCP=$(mktemp)
PREV_TURN_BCP=$(mktemp)
STALE_BCP=$(mktemp)
NOTIFY_BCP=$(mktemp)
CHECKLIST_READ=$(mktemp)
CHECKLIST_CAT=$(mktemp)
CHECKLIST_COUNTED=$(mktemp)
STALE_CHECKLIST=$(mktemp)
printf '%s\n' "$REFUTE" "$HUMAN" "$READ_CHECKLIST" > "$CHECKLIST_READ"
printf '%s\n' "$REFUTE" "$HUMAN" "$CAT_CHECKLIST" > "$CHECKLIST_CAT"
printf '%s\n' "$REFUTE" "$HUMAN" "$COUNT_CHECKLIST" > "$CHECKLIST_COUNTED"
printf '%s\n' "$REFUTE" "$HUMAN" "$READ_CHECKLIST" "$HUMAN" "$READ" "$HUMAN" "$READ" > "$STALE_CHECKLIST"
printf '%s\n' "$REFUTE" "$HUMAN" "$BCP" > "$WITH_BCP"
printf '%s\n' "$REFUTE" "$HUMAN" "$READ" > "$WITHOUT_BCP"
# bcp in the draft turn, edit in the approval turn.
printf '%s\n' "$REFUTE" "$HUMAN" "$BCP" "$HUMAN" "$READ" > "$PREV_TURN_BCP"
# bcp two human turns back.
printf '%s\n' "$REFUTE" "$HUMAN" "$BCP" "$HUMAN" "$READ" "$HUMAN" "$READ" > "$STALE_BCP"
# Notifications don't open a turn, so bcp before two of them still counts.
printf '%s\n' "$REFUTE" "$HUMAN" "$BCP" "$NOTIFY" "$NOTIFY" "$READ" > "$NOTIFY_BCP"
trap 'rm -f "$WITH_BCP" "$WITHOUT_BCP" "$PREV_TURN_BCP" "$STALE_BCP" "$NOTIFY_BCP" "$CHECKLIST_READ" "$CHECKLIST_CAT" "$CHECKLIST_COUNTED" "$STALE_CHECKLIST"' EXIT

test_case() {
  local name="$1" tool="$2" path="$3" transcript="$4" want="$5"
  local out
  if ! out=$(jq -n --arg t "$tool" --arg p "$path" --arg tr "$transcript" \
    '{tool_name:$t,tool_input:{file_path:$p},transcript_path:$tr}' | "$HOOK"); then
    echo "FAIL $name  → hook pipeline exited non-zero"; FAIL=$((FAIL+1)); return
  fi
  if [[ -z "$out" && "$want" == "fall-through" ]]; then
    echo "OK   $name  → silent (fall through)"; PASS=$((PASS+1))
  elif echo "$out" | jq -e '.hookSpecificOutput.permissionDecision == "deny"' >/dev/null 2>&1 && [[ "$want" == "deny" ]]; then
    echo "OK   $name  → deny"; PASS=$((PASS+1))
  else
    echo "FAIL $name  → got: ${out:-<empty>}  | want: $want"; FAIL=$((FAIL+1))
  fi
}

bash_case() {
  local name="$1" cmd="$2" transcript="$3" want="$4"
  local out
  if ! out=$(jq -n --arg c "$cmd" --arg tr "$transcript" \
    '{tool_name:"Bash",tool_input:{command:$c},transcript_path:$tr}' | "$HOOK"); then
    echo "FAIL $name  → hook pipeline exited non-zero"; FAIL=$((FAIL+1)); return
  fi
  if [[ -z "$out" && "$want" == "fall-through" ]]; then
    echo "OK   $name  → silent (fall through)"; PASS=$((PASS+1))
  elif echo "$out" | jq -e '.hookSpecificOutput.permissionDecision == "deny"' >/dev/null 2>&1 && [[ "$want" == "deny" ]]; then
    echo "OK   $name  → deny"; PASS=$((PASS+1))
  else
    echo "FAIL $name  → got: ${out:-<empty>}  | want: $want"; FAIL=$((FAIL+1))
  fi
}

# Instruction files, bcp not invoked → deny.
test_case "personal skill, no bcp"     Edit  "/home/g/dev/work/.claude/skills/review-pr/SKILL.md" "$WITHOUT_BCP" "deny"
test_case "repo skill, no bcp"         Edit  "/home/g/dev/work/platformed/.claude/skills/i18n/SKILL.md" "$WITHOUT_BCP" "deny"
test_case "skill supporting file"      Edit  "/home/g/.claude/skills/bcp/registry.md" "$WITHOUT_BCP" "deny"
test_case "global CLAUDE.md (chezmoi)" Edit  "/home/g/.local/share/chezmoi/dot_claude/CLAUDE.md" "$WITHOUT_BCP" "deny"
test_case "work CLAUDE.md"             Edit  "/home/g/dev/work/.claude/CLAUDE.md" "$WITHOUT_BCP" "deny"
test_case "project CLAUDE.md"          Edit  "/home/g/dev/work/platformed/CLAUDE.md" "$WITHOUT_BCP" "deny"
test_case "rule (chezmoi source)"      Edit  "/home/g/.local/share/chezmoi/dot_claude/rules/ci.md" "$WITHOUT_BCP" "deny"
test_case "hook script"                Write "/home/g/dev/work/.claude/hooks/new-guard.py" "$WITHOUT_BCP" "deny"
test_case "Write of brand-new skill"   Write "/home/g/dev/work/platformed/.claude/skills/new/SKILL.md" "$WITHOUT_BCP" "deny"

# Same paths with bcp invoked → fall through.
test_case "personal skill, bcp ran"    Edit  "/home/g/dev/work/.claude/skills/review-pr/SKILL.md" "$WITH_BCP" "fall-through"
test_case "CLAUDE.md, bcp ran"         Edit  "/home/g/dev/work/.claude/CLAUDE.md" "$WITH_BCP" "fall-through"
test_case "bcp in the previous turn"   Edit  "/home/g/dev/work/.claude/CLAUDE.md" "$PREV_TURN_BCP" "fall-through"
test_case "bcp two turns back"         Edit  "/home/g/dev/work/.claude/CLAUDE.md" "$STALE_BCP" "deny"
test_case "notifications aren't turns" Edit  "/home/g/dev/work/.claude/CLAUDE.md" "$NOTIFY_BCP" "fall-through"

# Reading the authoring checklist counts as a run; a command that prints none of it doesn't.
test_case "checklist read"             Edit  "/home/g/dev/work/.claude/CLAUDE.md" "$CHECKLIST_READ" "fall-through"
test_case "checklist cat"              Edit  "/home/g/dev/work/.claude/CLAUDE.md" "$CHECKLIST_CAT" "fall-through"
test_case "checklist counted, not shown" Edit "/home/g/dev/work/.claude/CLAUDE.md" "$CHECKLIST_COUNTED" "deny"
test_case "checklist read two turns back" Edit "/home/g/dev/work/.claude/CLAUDE.md" "$STALE_CHECKLIST" "deny"

# Non-instruction paths → fall through regardless.
test_case "ordinary rust file"         Edit  "/home/g/dev/work/platformed/rust/shared/database/src/lib.rs" "$WITHOUT_BCP" "fall-through"
test_case "memory file"                Write "/home/g/dev/work/.claude/projects/-p/memory/MEMORY.md" "$WITHOUT_BCP" "fall-through"
test_case "settings.json"              Edit  "/home/g/dev/work/.claude/settings.json" "$WITHOUT_BCP" "fall-through"
test_case "docs mentioning skills"     Edit  "/home/g/dev/work/platformed/docs/skills-overview.md" "$WITHOUT_BCP" "fall-through"

# Fail-open: unreadable transcript → fall through.
test_case "missing transcript"         Edit  "/home/g/dev/work/.claude/skills/review-pr/SKILL.md" "/nonexistent/t.jsonl" "fall-through"

# Bash: mutating command naming an instruction path, bcp not invoked → deny.
bash_case "sed -i on SKILL.md"         "sed -i 's/a/b/' /home/g/dev/work/.claude/skills/review-pr/SKILL.md" "$WITHOUT_BCP" "deny"
bash_case "python heredoc, rel path"   $'python3 - <<\'EOF\'\np=\'.claude/skills/security-duty/SKILL.md\'\nEOF' "$WITHOUT_BCP" "deny"
bash_case "redirect into CLAUDE.md"    "printf x >> /home/g/dev/work/.claude/CLAUDE.md" "$WITHOUT_BCP" "deny"
bash_case "cp over chezmoi rule"       "cp /tmp/ci.md /home/g/.local/share/chezmoi/dot_claude/rules/ci.md" "$WITHOUT_BCP" "deny"
bash_case "tee into hook"              "cat /tmp/h.py | tee /home/g/.claude/hooks/new-guard.py" "$WITHOUT_BCP" "deny"
bash_case "stderr append into CLAUDE.md" "build 2>> /home/g/dev/work/.claude/CLAUDE.md" "$WITHOUT_BCP" "deny"
bash_case "both streams into hook"     "build &> /home/g/.claude/hooks/new-guard.py" "$WITHOUT_BCP" "deny"
bash_case "rumdl check --fix on CLAUDE.md" "rumdl check --fix /home/g/dev/work/.claude/CLAUDE.md" "$WITHOUT_BCP" "deny"
bash_case "curl -o over hook"          "curl -sSL https://x/y.py -o /home/g/.claude/hooks/new-guard.py" "$WITHOUT_BCP" "deny"
bash_case "wget -O over rule"          "wget -q https://x/ci.md -O /home/g/.claude/rules/ci.md" "$WITHOUT_BCP" "deny"
bash_case "rsync into skills"          "rsync -a /tmp/skill/ /home/g/dev/work/.claude/skills/new/" "$WITHOUT_BCP" "deny"
bash_case "tee -a into skill"          "echo x | tee -a /home/g/dev/work/.claude/skills/x/SKILL.md" "$WITHOUT_BCP" "deny"
bash_case "redirect to variable, skill named" $'cat > $S/pr.md <<\'EOF\'\nsee .claude/skills/x/SKILL.md\nEOF' "$WITHOUT_BCP" "deny"

# Writers seen only at a segment's command word, and sed -i past the first option.
bash_case "sed -i after another option" "sed -E -i 's/a/b/' /home/g/.claude/rules/shell.md" "$WITHOUT_BCP" "deny"
bash_case "sed -i after the script"     "sed -e 's/a/b/' -i /home/g/.claude/rules/shell.md" "$WITHOUT_BCP" "deny"
bash_case "install over a rule"         "install -m 644 /tmp/x /home/g/.claude/rules/shell.md" "$WITHOUT_BCP" "deny"
bash_case "truncate a hook"             "truncate -s 0 /home/g/.claude/hooks/x.py" "$WITHOUT_BCP" "deny"
bash_case "ln over a rule"              "ln -sf /tmp/x /home/g/.claude/rules/shell.md" "$WITHOUT_BCP" "deny"
bash_case "awk -i inplace on a rule"    "awk -i inplace '{print}' /home/g/.claude/rules/shell.md" "$WITHOUT_BCP" "deny"
bash_case "nu inline code saving a rule" "nu -c 'open /tmp/x | save -f /home/g/.claude/rules/x.md'" "$WITHOUT_BCP" "deny"
bash_case "patch a rule"                "patch /home/g/.claude/rules/shell.md < /tmp/d" "$WITHOUT_BCP" "deny"
bash_case "clobber redirect into a rule" "echo hi >| /home/g/.claude/rules/a.md" "$WITHOUT_BCP" "deny"
bash_case "bash script handed a rule"   "bash ~/bin/fix.sh /home/g/.claude/rules/a.md" "$WITHOUT_BCP" "deny"
bash_case "sh script handed a rule"     "sh ./edit.sh /home/g/.claude/rules/a.md" "$WITHOUT_BCP" "deny"
bash_case "fish -c naming a rule"       "fish -c 'string replace a b < /home/g/.claude/rules/a.md'" "$WITHOUT_BCP" "deny"
bash_case "cat a .sh test"              "cat /home/g/.claude/hooks/x.test.sh" "$WITHOUT_BCP" "fall-through"
bash_case "rg for a shell's name"       "rg -n 'bash|sh ' /home/g/.claude/rules/" "$WITHOUT_BCP" "fall-through"
# shellcheck disable=SC2016 # the variable is the command's own, expanded by the hook
bash_case "variable holding a bare hooks dir" 'D=$HOME/.claude/hooks; echo x >> $D/foo.py' "$WITHOUT_BCP" "deny"
bash_case "cd into hooks, sed -i on a bare name" "cd /home/g/.claude/hooks && sed -i 's/a/b/' x.py" "$WITHOUT_BCP" "deny"
bash_case "cd into hooks, redirect to a bare name" "cd /home/g/.claude/hooks && echo x > new.py" "$WITHOUT_BCP" "deny"
bash_case "rg for a writer's name"      "rg -n 'install|patch|ln -s' /home/g/.claude/skills/" "$WITHOUT_BCP" "fall-through"
bash_case "cat a nu script"             "cat /home/g/.claude/skills/x/run.nu" "$WITHOUT_BCP" "fall-through"
bash_case "sed -n with -i in its script" "sed -n '/ -i/p' /home/g/.claude/rules/shell.md" "$WITHOUT_BCP" "fall-through"
bash_case "cd into hooks, read"         "cd /home/g/.claude/hooks && rg foo" "$WITHOUT_BCP" "fall-through"
# A relative path resolves against the payload's cwd.
cwd_case() {
  local name="$1" cmd="$2" cwd="$3" want="$4" out
  out=$(jq -n --arg c "$cmd" --arg cwd "$cwd" --arg tr "$WITHOUT_BCP" \
    '{tool_name:"Bash",tool_input:{command:$c},cwd:$cwd,transcript_path:$tr}' | "$HOOK")
  if [[ -z "$out" && "$want" == "fall-through" ]] || { [[ -n "$out" && "$want" == "deny" ]]; }; then
    echo "OK   $name  → $want"; PASS=$((PASS+1))
  else
    echo "FAIL $name  → got: ${out:-<empty>}  | want: $want"; FAIL=$((FAIL+1))
  fi
}
cwd_case "cwd in hooks, sed -i on a bare name" "sed -i 's/a/b/' x.py" /home/g/.claude/hooks "deny"
cwd_case "cwd in hooks, read"           "rg foo" /home/g/.claude/hooks "fall-through"
cwd_case "cwd in hooks, redirect elsewhere" "echo x > /tmp/out" /home/g/.claude/hooks "fall-through"
cwd_case "cwd in a profile, relative rule" "sed -i s/a/b/ rules/x.md" /home/g/dev/work/.claude "deny"
cwd_case "cwd in a profile, other folder" "sed -i s/a/b/ scripts/x.sh" /home/g/dev/work/.claude "fall-through"
cwd_case "cwd in a skill's run state"   "echo x > out.json" /home/g/.claude/skills/x/runs/r-1 "fall-through"

# Bash: same commands with bcp invoked → fall through.
bash_case "sed -i, bcp ran"            "sed -i 's/a/b/' /home/g/dev/work/.claude/skills/review-pr/SKILL.md" "$WITH_BCP" "fall-through"

# Bash: read-only or non-instruction → fall through.
bash_case "cat SKILL.md"               "cat /home/g/dev/work/.claude/skills/review-pr/SKILL.md" "$WITHOUT_BCP" "fall-through"
bash_case "sed -n on CLAUDE.md"        "sed -n '1,20p' /home/g/dev/work/.claude/CLAUDE.md" "$WITHOUT_BCP" "fall-through"
bash_case "rg across skills"           "rg -n foo /home/g/dev/work/.claude/skills/" "$WITHOUT_BCP" "fall-through"
bash_case "sed -i on rust file"        "sed -i 's/a/b/' /home/g/dev/work/platformed/rust/shared/database/src/lib.rs" "$WITHOUT_BCP" "fall-through"
bash_case "redirect to memory file"    "printf x >> /home/g/dev/work/.claude/projects/-p/memory/MEMORY.md" "$WITHOUT_BCP" "fall-through"
bash_case "read, stderr merged"        "cat /home/g/dev/work/.claude/skills/review-pr/SKILL.md 2>&1 | head" "$WITHOUT_BCP" "fall-through"
bash_case "read, stderr discarded"     "ls -1 /home/g/.claude/hooks/ 2>/dev/null" "$WITHOUT_BCP" "fall-through"
bash_case "diff naming CLAUDE.md"      "git diff main HEAD -- CLAUDE.md .claude/ 2>&1" "$WITHOUT_BCP" "fall-through"
bash_case "rg output discarded"        "rg -n foo /home/g/dev/work/.claude/skills/ >/dev/null" "$WITHOUT_BCP" "fall-through"
bash_case "rumdl check (no --fix)"     "rumdl check -d MD013 /home/g/dev/work/.claude/CLAUDE.md" "$WITHOUT_BCP" "fall-through"
bash_case "curl without -o"            "curl -sSL https://x/y | head -5 # see .claude/skills/x/SKILL.md" "$WITHOUT_BCP" "fall-through"
bash_case "redirect to scratchpad, skill named" "nu /home/g/dev/work/.claude/skills/x/inventory.nu > /tmp/claude-1000/s/out.json" "$WITHOUT_BCP" "fall-through"
bash_case "tee to scratchpad, skill named"      "nu /home/g/dev/work/.claude/skills/x/inventory.nu | tee /tmp/claude-1000/s/out.json" "$WITHOUT_BCP" "fall-through"
# A skill's runs/ directory is a script's state, not an instruction file.
bash_case "heredoc into a skill's run state" $'D=/home/g/dev/work/.claude/skills/x/runs/r-1\ncat > $D/spec.json <<\'EOF\'\n{}\nEOF' "$WITHOUT_BCP" "fall-through"
bash_case "script handed its run state"   "python3 /tmp/x.py --out /home/g/dev/work/.claude/skills/x/runs/r-1/42" "$WITHOUT_BCP" "fall-through"
test_case "Write into a skill's run state" Write "/home/g/dev/work/.claude/skills/x/runs/r-1/spec.json" "$WITHOUT_BCP" "fall-through"
bash_case "redirect into a runs/ skill file" "echo x > /home/g/dev/work/.claude/skills/runs/SKILL.md" "$WITHOUT_BCP" "deny"

# Bash: running a script kept under a skills or hooks folder is not an edit,
# unless an argument names an instruction path or the script's own text does.
TMP_RUN=$(mktemp -d)
RUN="$TMP_RUN/.claude/skills/x"
mkdir -p "$RUN"
printf '%s\n' '#!/usr/bin/env python3' '# Step 2 of SKILL.md.' 'print("ok")' > "$RUN/clean.py"
printf '%s\n' '#!/usr/bin/env bash' '# Step 2 of SKILL.md.' 'echo ok' > "$RUN/clean.sh"
printf '%s\n' '#!/usr/bin/env python3' 'TARGET = "SKILL.md"' > "$RUN/writer.py"
printf '%s\n' '#!/usr/bin/env bash' 'echo x >> ~/.claude/rules/ci.md' > "$RUN/writer.sh"
# shellcheck disable=SC2016 # the backticks are the script's literal text
printf '%s\n' '#!/usr/bin/env python3' 'PROMPT = "read the `CLAUDE.md` first"' > "$RUN/prompter.py"
SKILL="/home/g/dev/work/.claude/skills/y/SKILL.md"
bash_case "python3 runs a skill script"  "python3 $RUN/clean.py" "$WITHOUT_BCP" "fall-through"
bash_case "script run with flags"        "python3 -u $RUN/clean.py --write plan.json" "$WITHOUT_BCP" "fall-through"
bash_case "bash runs a skill script"     "bash $RUN/clean.sh" "$WITHOUT_BCP" "fall-through"
bash_case "script run directly"          "$RUN/clean.sh --all" "$WITHOUT_BCP" "fall-through"
bash_case "script run, env prefix"       "DEBUG=1 python3 $RUN/clean.py" "$WITHOUT_BCP" "fall-through"
bash_case "script run piped"             "python3 $RUN/clean.py | head -4" "$WITHOUT_BCP" "fall-through"
bash_case "script run to scratch file"   "python3 $RUN/clean.py > /tmp/claude-1000/s/out.json" "$WITHOUT_BCP" "fall-through"
bash_case "two script runs"              "python3 $RUN/clean.py; bash $RUN/clean.sh" "$WITHOUT_BCP" "fall-through"
bash_case "script runs on two lines"     "python3 $RUN/clean.py"$'\n'"bash $RUN/clean.sh" "$WITHOUT_BCP" "fall-through"
bash_case "script handed a skill"        "python3 $RUN/clean.py --replace OLD NEW $SKILL" "$WITHOUT_BCP" "deny"
bash_case "bash script handed a skill"   "bash $RUN/clean.sh $SKILL" "$WITHOUT_BCP" "deny"
bash_case "direct script handed a skill" "$RUN/clean.sh $SKILL" "$WITHOUT_BCP" "deny"
bash_case "script redirected into skill" "python3 $RUN/clean.py > $SKILL" "$WITHOUT_BCP" "deny"
bash_case "script naming an instruction file" "python3 $RUN/writer.py" "$WITHOUT_BCP" "deny"
bash_case "bash script naming a rule"    "bash $RUN/writer.sh" "$WITHOUT_BCP" "deny"
bash_case "script printing a code span"  "python3 $RUN/prompter.py" "$WITHOUT_BCP" "fall-through"
bash_case "script run, then an edit"     "python3 $RUN/clean.py && sed -i 's/a/b/' $SKILL" "$WITHOUT_BCP" "deny"
bash_case "script fed a here-document"   "python3 $RUN/clean.py <<'EOF'"$'\n'"see $SKILL"$'\n'"EOF" "$WITHOUT_BCP" "deny"
bash_case "inline code beside a script path" "python3 -c 'import sys' $RUN/clean.py" "$WITHOUT_BCP" "deny"
bash_case "unreadable python script"     "python3 $RUN/missing.py" "$WITHOUT_BCP" "deny"
bash_case "script handed a skill, bcp ran" "python3 $RUN/clean.py --replace OLD NEW $SKILL" "$WITH_BCP" "fall-through"
# A variable the command assigns a literal once reads as its value.
bash_case "script run via a variable, in a loop" "S=/tmp/claude-1000/s; D=$RUN; python3 \$D/clean.py && for r in \$(python3 \$D/clean.py); do python3 \$D/clean.py \$r > \$S/\$r.sql || echo fail; wc -c \$S/\$r.sql; done" "$WITHOUT_BCP" "fall-through"
bash_case "edit via a variable"          "D=/home/g/dev/work/.claude/skills/y; sed -i 's/a/b/' \$D/SKILL.md" "$WITHOUT_BCP" "deny"
bash_case "edit via a braced variable"   "D=/home/g/dev/work/.claude/skills/y; sed -i 's/a/b/' \${D}/SKILL.md" "$WITHOUT_BCP" "deny"
bash_case "redirect via a variable"      "export T=$SKILL; echo x > \$T" "$WITHOUT_BCP" "deny"
bash_case "script handed a skill via a variable" "T=$SKILL; python3 $RUN/clean.py \$T" "$WITHOUT_BCP" "deny"
bash_case "reassigned variable stays unresolved" "D=/tmp; D=/home/g/dev/work/.claude/skills/y; echo x > \$D/SKILL.md" "$WITHOUT_BCP" "deny"
bash_case "here-document body is not expanded" $'D=/tmp\ncat > $D/x <<\'EOF\'\nT=/home/g/dev/work/.claude/skills/y/SKILL.md\nEOF\nsed -i s/a/b/ $T' "$WITHOUT_BCP" "deny"
bash_case "keyword before an edit"      "if true; then sed -i 's/a/b/' $SKILL; fi" "$WITHOUT_BCP" "deny"
# A relative script path resolves against the payload's cwd.
out=$(jq -n --arg tr "$WITHOUT_BCP" --arg cwd "$TMP_RUN" \
  '{tool_name:"Bash",tool_input:{command:"python3 .claude/skills/x/clean.py"},transcript_path:$tr,cwd:$cwd}' | "$HOOK")
if [[ -z "$out" ]]; then
  echo "OK   relative script path  → fall-through"; PASS=$((PASS+1))
else
  echo "FAIL relative script path  → got: $out  | want: fall-through"; FAIL=$((FAIL+1))
fi
rm -rf "$TMP_RUN"

# Subagent calls: the payload carries the main transcript plus agent_id, and the
# subagent's own run lives at <main without .jsonl>/subagents/agent-<id>.jsonl.
agent_case() {
  local name="$1" own_line="$2" want="$3" main="$TMP_AGENT/s.jsonl" out
  mkdir -p "$TMP_AGENT/s/subagents"
  printf '%s\n' "$REFUTE" "$HUMAN" "$READ" > "$main"
  printf '%s\n' "$own_line" > "$TMP_AGENT/s/subagents/agent-a1.jsonl"
  out=$(jq -n --arg tr "$main" \
    '{tool_name:"Edit",tool_input:{file_path:"/home/g/dev/work/.claude/skills/x/SKILL.md"},transcript_path:$tr,agent_id:"a1"}' | "$HOOK")
  if [[ -z "$out" && "$want" == "fall-through" ]] || { [[ -n "$out" && "$want" == "deny" ]]; }; then
    echo "OK   $name  → $want"; PASS=$((PASS+1))
  else
    echo "FAIL $name  → got: ${out:-<empty>}  | want: $want"; FAIL=$((FAIL+1))
  fi
}
TMP_AGENT=$(mktemp -d)
agent_case "subagent ran bcp itself"   "$BCP" "fall-through"
agent_case "subagent without bcp"      "$READ" "deny"
rm -rf "$TMP_AGENT"

# The transcript can lag the hook: a marker bcp-mark.py touched since the window
# opened counts in its place; one older than the window doesn't.
TMP_MARK=$(mktemp -d)
H1='{"type":"user","origin":{"kind":"human"},"timestamp":"2026-01-01T01:00:00Z","message":{"content":"go"}}'
H2='{"type":"user","origin":{"kind":"human"},"timestamp":"2026-01-01T02:00:00Z","message":{"content":"go"}}'
for s in fresh stale; do
  printf '%s\n' "$REFUTE" "$HUMAN" "$READ" "$H1" "$READ" "$H2" "$READ" > "$TMP_MARK/$s.jsonl"
  mkdir -p "$TMP_MARK/$s"
done
touch "$TMP_MARK/fresh/bcp-ran"
touch -d 2026-01-01T00:30:00Z "$TMP_MARK/stale/bcp-ran"
test_case "marker, transcript lagging" Edit  "/home/g/dev/work/.claude/CLAUDE.md" "$TMP_MARK/fresh.jsonl" "fall-through"
test_case "marker before the window"   Edit  "/home/g/dev/work/.claude/CLAUDE.md" "$TMP_MARK/stale.jsonl" "deny"
# A subagent's marker carries its agent_id.
mkdir -p "$TMP_MARK/agent/subagents"
printf '%s\n' "$REFUTE" "$HUMAN" "$READ" > "$TMP_MARK/agent.jsonl"
printf '%s\n' "$READ" > "$TMP_MARK/agent/subagents/agent-a1.jsonl"
touch "$TMP_MARK/agent/bcp-ran-a1"
out=$(jq -n --arg tr "$TMP_MARK/agent.jsonl" \
  '{tool_name:"Edit",tool_input:{file_path:"/home/g/dev/work/.claude/skills/x/SKILL.md"},transcript_path:$tr,agent_id:"a1"}' | "$HOOK")
if [[ -z "$out" ]]; then
  echo "OK   subagent marker  → fall-through"; PASS=$((PASS+1))
else
  echo "FAIL subagent marker  → got: $out  | want: fall-through"; FAIL=$((FAIL+1))
fi
rm -rf "$TMP_MARK"

# A CLAUDE.md edit also needs the refute log to name the file; other
# instruction files and Bash commands turn on bcp alone.
test_case "CLAUDE.md, no review logged" Edit "/home/g/dev/unreviewed/CLAUDE.md" "$WITH_BCP" "deny"
test_case "new CLAUDE.md, no review"   Write "/home/g/dev/unreviewed/CLAUDE.md" "$WITH_BCP" "deny"
test_case "CLAUDE.md, skip recorded"   Edit  "/home/g/dev/skipped/CLAUDE.md" "$WITH_BCP" "fall-through"
if rg -q '"verdict": "edit"' "$CONFIG/refute-log.jsonl"; then
  echo "OK   an edit let through is logged"; PASS=$((PASS+1))
else
  echo "FAIL an edit let through is logged"; FAIL=$((FAIL+1))
fi
NEVER_INVOKED=$(mktemp)
TYPED=$(mktemp)
printf '%s\n' "$TYPED_REFUTE" "$BCP" > "$TYPED"
sed 1d "$WITH_BCP" > "$NEVER_INVOKED"
test_case "reviewed file, skill never invoked" Edit "/home/g/dev/work/.claude/CLAUDE.md" "$NEVER_INVOKED" "deny"
test_case "reviewed file, /refute typed" Edit "/home/g/dev/work/.claude/CLAUDE.md" "$TYPED" "fall-through"
rm -f "$NEVER_INVOKED" "$TYPED"
test_case "skill beside it, no review" Edit  "/home/g/dev/unreviewed/.claude/skills/x/SKILL.md" "$WITH_BCP" "fall-through"
# A Bash command is held only for a CLAUDE.md it plainly writes.
bash_case "sed -i on CLAUDE.md, no review" "sed -i s/a/b/ /home/g/dev/unreviewed/CLAUDE.md" "$WITH_BCP" "deny"
bash_case "redirect into CLAUDE.md, no review" "cat /tmp/x > /home/g/dev/unreviewed/CLAUDE.md" "$WITH_BCP" "deny"
bash_case "cp over CLAUDE.md, no review" "cp /tmp/x /home/g/dev/unreviewed/CLAUDE.md" "$WITH_BCP" "deny"
bash_case "install over CLAUDE.md, no review" "install /tmp/x /home/g/dev/unreviewed/CLAUDE.md" "$WITH_BCP" "deny"
bash_case "sed -i on a reviewed CLAUDE.md" "sed -i s/a/b/ /home/g/dev/work/.claude/CLAUDE.md" "$WITH_BCP" "fall-through"
bash_case "Bash naming CLAUDE.md in text only" "python3 /tmp/x.py --note 'the work CLAUDE.md' && rm /tmp/y" "$WITH_BCP" "fall-through"
bash_case "sed -n reads CLAUDE.md" "sed -n 1,5p /home/g/dev/unreviewed/CLAUDE.md > /tmp/out" "$WITH_BCP" "fall-through"
# A skip clears one edit.
test_case "second edit on one skip"    Edit  "/home/g/dev/skipped/CLAUDE.md" "$WITH_BCP" "deny"
# A subagent's own invocation of the skill counts.
SUB=$(mktemp -d)
printf '%s\n' "$HUMAN" "$BCP" > "$SUB/main.jsonl"
mkdir -p "$SUB/main/subagents"
printf '%s\n' "$REFUTE" "$BCP" > "$SUB/main/subagents/agent-a2.jsonl"
out=$(jq -n --arg tr "$SUB/main.jsonl" \
  '{tool_name:"Edit",tool_input:{file_path:"/home/g/dev/work/.claude/CLAUDE.md"},transcript_path:$tr,agent_id:"a2"}' | "$HOOK")
if [[ -z "$out" ]]; then
  echo "OK   subagent invoked the skill  → fall-through"; PASS=$((PASS+1))
else
  echo "FAIL subagent invoked the skill  → got: $out  | want: fall-through"; FAIL=$((FAIL+1))
fi
rm -rf "$SUB"
out=$(jq -n --arg tr "$WITH_BCP" \
  '{tool_name:"Edit",tool_input:{file_path:"/home/g/dev/unreviewed/CLAUDE.md"},transcript_path:$tr}' | "$HOOK")
if echo "$out" | jq -e '.hookSpecificOutput.permissionDecisionReason | test("refute skill") and test("/home/g/dev/unreviewed/CLAUDE.md")' >/dev/null 2>&1; then
  echo "OK   refute denial names its remedy and the path"; PASS=$((PASS+1))
else
  echo "FAIL refute denial names its remedy and the path  → got: ${out:-<empty>}"; FAIL=$((FAIL+1))
fi
out=$(jq -n --arg tr "$WITHOUT_BCP" \
  '{tool_name:"Edit",tool_input:{file_path:"/home/g/dev/unreviewed/CLAUDE.md"},transcript_path:$tr}' | "$HOOK")
if echo "$out" | jq -e '.hookSpecificOutput.permissionDecisionReason | test("authoring checklist")' >/dev/null 2>&1; then
  echo "OK   bcp is asked for before a review"; PASS=$((PASS+1))
else
  echo "FAIL bcp is asked for before a review  → got: ${out:-<empty>}"; FAIL=$((FAIL+1))
fi
# A hook installed without the refute skill beside it lets the edit through.
ALONE=$(mktemp -d)
mkdir -p "$ALONE/hooks"
cp "$HOOK" "$(dirname "$0")/bcp_window.py" "$(dirname "$0")/shell_words.py" "$ALONE/hooks/"
out=$(jq -n --arg tr "$WITH_BCP" \
  '{tool_name:"Edit",tool_input:{file_path:"/home/g/dev/unreviewed/CLAUDE.md"},transcript_path:$tr}' | "$ALONE/hooks/bcp-instruction-gate.py")
if [[ -z "$out" ]]; then
  echo "OK   refute log module missing  → fall-through"; PASS=$((PASS+1))
else
  echo "FAIL refute log module missing  → got: $out  | want: fall-through"; FAIL=$((FAIL+1))
fi
rm -rf "$ALONE" "$CONFIG"

# Non-edit tools → fall through.
test_case "Read tool ignored"         Read  "/home/g/dev/work/.claude/skills/review-pr/SKILL.md" "$WITHOUT_BCP" "fall-through"

echo
echo "Pass: $PASS  Fail: $FAIL"
exit $((FAIL > 0))
