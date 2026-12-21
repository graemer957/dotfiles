#!/usr/bin/env bash
# shellcheck disable=SC2016  # the commands below are literal payloads, never expanded
# Self-tests for op-secret-guard.py.
# Feeds the hook synthetic PreToolUse payloads and checks the decision.
# Run: ./op-secret-guard.test.sh
set -uo pipefail

HOOK="$(dirname "$0")/op-secret-guard.py"
PASS=0
FAIL=0

test_case() {
  local name="$1"; local cmd="$2"; local want="$3"
  local out
  if ! out=$(printf '%s' "$cmd" | jq -Rsn '{tool_name:"Bash",tool_input:{command:input}}' | "$HOOK"); then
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

# Every route by which op can print a value.
test_case "op read"                  'op read op://Private/x/credential'                                   "deny"
test_case "item get, json"           'op item get claude-trinity --format json | jq .fields'               "deny"
test_case "after timeout"            'timeout 60 op item get x --format json 2>&1 | head'                   "deny"
test_case "in a substitution"        'v=$(op read "op://P/x/y"); echo "${#v}"'                              "deny"
test_case "quoted substitution"      'echo "$(op read op://P/x/y)"'                                         "deny"
test_case "in backticks"             'echo `op read op://P/x/y`'                                            "deny"
test_case "inside fish -c"           "fish -c 'op read op://P/x/y'"                                        "deny"
test_case "by path"                  '/usr/bin/op inject -i tpl.env'                                        "deny"
test_case "env-prefixed"             'OP_ACCOUNT=me op read op://P/x/y'                                     "deny"
test_case "global flag first"        'op --account me item list'                                            "deny"
test_case "signin prints a session"  'op signin --raw'                                                      "deny"
test_case "run exposes env"          'op run --env-file .env -- printenv'                                   "deny"
test_case "document get"             'op document get notes'                                                "deny"
test_case "allowed then not"         'op whoami && op read op://P/x/y'                                      "deny"
test_case "token helper"             'fish -c _claude_token'                                                "deny"

# Metadata-only calls and neighbours that stay allowed.
test_case "item list"                'op item list --vault Private --format json | jq ".[].title"'          "fall-through"
test_case "vault list"               'op vault list'                                                        "fall-through"
test_case "whoami"                   'op whoami'                                                            "fall-through"
test_case "version"                  'op --version'                                                         "fall-through"
test_case "op_peek item"             'op_peek claude-trinity --vault Private'                               "fall-through"
test_case "op_peek ref"              'op_peek op://Private/x/credential'                                    "fall-through"
test_case "word containing op"       'echo operation; ls ./ops; cat op.txt'                                 "fall-through"
test_case "no op at all"             'git push && chezmoi status'                                           "fall-through"

# Non-Bash payloads and bad JSON fall through.
out=$(printf '%s' '{"tool_name":"Read","tool_input":{"file_path":"/x"}}' | "$HOOK")
if [[ -z "$out" ]]; then echo "OK   non-Bash  → silent"; PASS=$((PASS+1)); else echo "FAIL non-Bash  → $out"; FAIL=$((FAIL+1)); fi
out=$(printf 'not json' | "$HOOK")
if [[ -z "$out" ]]; then echo "OK   bad JSON  → silent"; PASS=$((PASS+1)); else echo "FAIL bad JSON  → $out"; FAIL=$((FAIL+1)); fi

echo
echo "$PASS passed, $FAIL failed"
(( FAIL == 0 ))
