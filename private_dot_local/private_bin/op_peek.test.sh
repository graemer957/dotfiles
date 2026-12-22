#!/usr/bin/env bash
# Self-tests for op_peek, against a stub `op` that serves secrets.
# The invariant: no secret op returns reaches op_peek's output, on success or
# on any failure. Run: ./op_peek.test.sh
set -uo pipefail

PEEK=${PEEK:-$(cd "$(dirname "$0")" && pwd)/executable_op_peek}
SECRET=sk-ant-oat01-SECRETVALUE
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
PASS=0
FAIL=0

# The stub's behaviour comes from $T/mode; each mode is one way op can answer.
cat >"$T/op" <<EOF
#!/usr/bin/env bash
case \$(cat "$T/mode") in
    item) printf '%s' '{"fields":[{"label":"username","type":"STRING","value":"graeme","reference":"op://P/x/username"},
                              {"label":"claude setup-token","type":"CONCEALED","section":{"id":"add more"},"value":"$SECRET","reference":"op://P/x/add more/claude setup-token"},
                              {"label":"notesPlain","type":"STRING","reference":"op://P/x/notesPlain"}]}' ;;
    garbage) printf '{\n  "fields": [ {"value": "$SECRET"\n' ;;
    fail) echo '[ERROR] invalid PEM private key passed in' >&2; exit 1 ;;
    read) printf '%s\n' '$SECRET' ;;
esac
EOF
chmod +x "$T/op"
export PATH="$T:$PATH"

# check <name> <mode> <want-rc> <want-pattern> -- args...
check() {
  local name=$1 mode=$2 want_rc=$3 want=$4; shift 5
  local out rc
  echo "$mode" >"$T/mode"
  out=$("$PEEK" "$@" 2>&1); rc=$?
  if [[ $out == *SECRETVALUE* ]]; then
    echo "FAIL $name  → secret in output"; FAIL=$((FAIL+1))
  elif [[ $rc != "$want_rc" ]]; then
    echo "FAIL $name  → rc $rc, want $want_rc: $out"; FAIL=$((FAIL+1))
  elif ! grep -qE -- "$want" <<<"$out"; then
    echo "FAIL $name  → no /$want/ in: $out"; FAIL=$((FAIL+1))
  else
    echo "OK   $name"; PASS=$((PASS+1))
  fi
}

check "item: shapes, no values"      item    0 $'claude setup-token\tCONCEALED\tadd more\top://P/x/add more/claude setup-token\t24\tclaude-oauth-token' -- claude-x
check "item: missing value is empty" item    0 $'notesPlain\tSTRING\t-\top://P/x/notesPlain\t0\tempty'                                       -- claude-x --vault P
check "item: unparseable output"     garbage 1 "couldn't parse"        -- claude-x
check "item: op fails"               fail    1 "invalid PEM"           -- claude-x
check "ref: length and shape"        read    0 '^length 24, shape claude-oauth-token$' -- 'op://P/x/add more/claude setup-token'
check "ref: op fails"                fail    1 "couldn't read"         -- op://P/x/y
# A caller tracing the script must not see the values it assigns.
printf '#!/usr/bin/env bash\nexec bash -x "%s" "$@"\n' "$PEEK" >"$T/traced"
chmod +x "$T/traced"
PEEK=$T/traced check "item: under bash -x"  item 0 'claude-oauth-token'  -- claude-x
PEEK=$T/traced check "ref: under bash -x"   read 0 '^length 24'          -- op://P/x/y
check "usage: no args"               item    1 "op_peek: usage"       --
check "usage: stray flag"            item    1 "op_peek: usage"       -- claude-x --reveal yes

echo
echo "$PASS passed, $FAIL failed"
(( FAIL == 0 ))
