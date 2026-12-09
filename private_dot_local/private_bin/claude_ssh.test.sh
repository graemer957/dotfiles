#!/usr/bin/env bash
# Sandbox tests for claude_ssh: throwaway HOME, fake op / ssh / op-ssh-sign, real
# git, ssh-agent and ssh-keygen. SCRIPT names the script under test.
# Run: bash claude_ssh.test.sh (from anywhere).
# ok() takes each check as a string and evals it then, so its $ must not expand here.
# shellcheck disable=SC2016
set -u
D=$(cd "$(dirname "$0")" && pwd); SCRIPT=${SCRIPT:-$D/executable_claude_ssh}
T=$(mktemp -d); export HOME=$T/h XDG_RUNTIME_DIR=$T/r
mkdir -p "$HOME"/{.ssh,.local/bin,dev/work,other} "$T"/{r,bin,keys}; chmod 700 "$HOME/.ssh"
fails=0; AP=''
trap '[[ -n $AP ]] && kill $AP 2>/dev/null; rm -rf "$T"' EXIT
B=$HOME/.local/bin
sed "s|^OP_SSH_SIGN=.*|OP_SSH_SIGN=$T/bin/op-ssh-sign|; s|^OP_TIMEOUT=90 .*|OP_TIMEOUT=\${T_TIMEOUT:-90}|; s|^MIN_PROMPT=15 .*|MIN_PROMPT=\${T_MIN:-15}|; s|^MAX_PROMPT=55 .*|MAX_PROMPT=\${T_MAX:-55}|" "$SCRIPT" >"$B/claude_ssh"; chmod +x "$B/claude_ssh"
for n in claude_sign claude_keys bogus; do ln -s claude_ssh "$B/$n"; done
declare -A PUB BLOB   # each test key's public half: type + blob, and blob alone
for k in auth sign other; do
    ssh-keygen -q -t ed25519 -N '' -C '' -f "$T/keys/$k"
    PUB[$k]=$(cut -d' ' -f1,2 "$T/keys/$k.pub"); BLOB[$k]=$(cut -d' ' -f2 "$T/keys/$k.pub")
done
VA=aaaaaaaaaaaaaaaaaaaaaaaaaa IA=bbbbbbbbbbbbbbbbbbbbbbbbbb VS=cccccccccccccccccccccccccc IS=dddddddddddddddddddddddddd
cat >"$T/bin/op" <<X
#!/usr/bin/env bash
echo "\$*" >>$T/op.calls; ls -l /proc/self/fd >>$T/op.fds; [[ -n \${OP_SLEEP-} ]] && sleep \$OP_SLEEP
[[ -n \${OP_FAIL-} ]] && { echo locked >&2; exit 1; }
case "\$*" in
 "item get claude-"*) jq -n --arg k "\$(cut -d' ' -f1,2 $T/keys/auth.pub)" '{id:"$IA",vault:{id:"$VA"},fields:[{id:"public_key",value:\$k},{purpose:"NOTES",value:"GitHub only - never in \`authorized_keys\`"}]}' ;;
 "read op://$VA/$IA/private key") cat $T/keys/\${AUTH_SERVES:-auth} ;;
 "read op://$VS/$IS/private key") [[ -n \${SIGN_SLEEP-} ]] && sleep \$SIGN_SLEEP; [[ -n \${SIGN_FAIL-} ]] && exit 1; cat $T/keys/\${SIGN_SERVES:-sign} ;;
 *) echo "unexpected op \$*" >&2; exit 9 ;;
esac
X
cat >"$T/bin/ssh" <<X
#!/bin/sh
echo "\$*" >>$T/ssh.calls
case "\$*" in *"-G "*) exit 0;; esac
ls -l /proc/self/fd >$T/ssh.fds
exit 255
X
printf '#!/bin/sh\necho "$*" >>%s/opsign.calls\necho "${SSH_AUTH_SOCK-unset}" >>%s/sock.calls\nexit 7\n' "$T" "$T" >"$T/bin/op-ssh-sign"; chmod +x "$T"/bin/*
export PATH=$T/bin:$PATH GIT_CONFIG_GLOBAL=$T/gc GIT_CONFIG_NOSYSTEM=1 GIT_CEILING_DIRECTORIES=$T; unset GRAEMLIN_JOB SSH_AUTH_SOCK GIT_CONFIG_COUNT
git config --global user.name t; git config --global user.email t@t; git config --global gpg.format ssh; git config --global init.defaultBranch main
L=$HOME/.local/state/claude_ssh/log; AUTHPUB="$HOME/.ssh/claude-${HOSTNAME%%.*}.pub"; n=0
agent() { [[ -n $AP ]] && { kill $AP; wait $AP; } 2>/dev/null; n=$((n+1)); export SSH_AUTH_SOCK=$T/r/s$n; ssh-agent -d -a "$SSH_AUTH_SOCK" >"$T/agent.log" 2>&1 & AP=$!
    for _ in {1..60}; do [[ -S $SSH_AUTH_SOCK ]] && return; sleep .05; done; echo "agent did not start: ${#SSH_AUTH_SOCK}-byte path"; exit 2; }
reset() { rm -f "$T"/*.calls "$T"/*.fds "$AUTHPUB" "$L"; printf '%s op://%s/%s\n' "${PUB[sign]}" "$VS" "$IS" >"$HOME/.ssh/claude-sign.pub"; agent; touch "$T"/{op,ssh,opsign}.calls; mkdir -p "${L%/*}"; touch "$L"; }
ok() { if eval "$2"; then echo "ok   $1"; else echo "FAIL $1"; fails=$((fails+1)); fi; }
W=$HOME/dev/work/r O=$HOME/other/r
for r in "$W" "$O"; do git init -q "$r"; git -C "$r" remote add origin git@github.com:o/r.git; git -C "$r" -c commit.gpgsign=false commit -q --allow-empty -m one; done
git -C "$W" worktree add -q "$T/wt"
push() { GIT_SSH_COMMAND="$B/claude_ssh $2" git -C "$1" push origin HEAD 2>"$T/err"; }
S() { git -C "$1" -c gpg.ssh.program="$B/claude_sign" -c commit.gpgsign=true -c user.signingkey="${PUB[$2]}" "${@:3}" 2>"$T/err"; }
commit() { S "$1" "$2" commit --allow-empty -qm "${3:-two}"; }
nkeys() { local l; l=$(ssh-add -L 2>/dev/null) || true; grep -c ^ssh- <<<"$l"; }   # no keys: ssh-add exits 1
has() { local l; l=$(ssh-add -L 2>/dev/null) || return 1; [[ $l == *"${BLOB[$1]}"* ]]; }
kinds() { local k; k=$(cut -d' ' -f2 "$L") || return 1; echo "${k//$'\n'/ }"; }
lines() { wc -l <"$T/$1.calls"; }
life() { local l; l=$(grep -o 'life: [0-9]*' "$T/agent.log") || true; echo "${l//$'\n'/ }"; }

reset; push "$W" ''
ok "bare: onboards, loads auth only, 15m" '[[ $(nkeys) == 1 && $(life) == "life: 900" ]] && has auth'
ok "bare: kinds logged once each, probe logs nothing" '[[ $(kinds) == "onboarded loaded push" && $(grep -c "^-G" $T/ssh.calls) == 1 ]]'
ok "ssh pinned to this agent and key" 'grep -q -- "-o IdentityAgent=SSH_AUTH_SOCK -o IdentitiesOnly=yes -i $AUTHPUB " $T/ssh.calls'
# shellcheck disable=SC2034  # read by ok's eval
c=$(lines op); push "$W" ''; ok "second push asks nothing" '[[ $(lines op) == $c ]]'
push "$O" ''; ok "bare push outside work allowed" '[[ $(grep -c "push started" $L) == 3 ]]'
GIT_SSH_COMMAND="$B/claude_ssh" git -C "$W" fetch -q 2>/dev/null; ok "fetch logged as fetch" '[[ $(kinds) == *" fetch" ]]'
reset; OP_FAIL=1 push "$W" ''; ok "locked 1Password: one attempt, reason" '[[ $(lines op) == 1 && $(kinds) == FAIL ]] && grep -q "lookup of" $T/err'

reset; GRAEMLIN_JOB=7 push "$W" --shared
ok "shared: loads both, 1h each" '[[ $(nkeys) == 2 && $(life) == "life: 3600 life: 3600" ]]'
ok "shared: job logged, flag not passed on" 'grep -q "push started | job=7 " $L && ! grep -q -- --shared $T/ssh.calls'
ok "no lock fd in op or ssh" '! grep -q claude_ssh- $T/op.fds $T/ssh.fds'
commit "$W" sign "hello subject"; rc=$?; ok "work key signs, by the agent" '[[ $rc == 0 ]] && git -C $W cat-file commit HEAD | grep -q "BEGIN SSH SIG" && [[ $(lines opsign) == 0 ]]'
ok "subject and rc logged" 'grep -q " sign rc=0 | .*| hello subject$" $L'
commit "$W" sign "$(printf 'a\tb')"; ok "control characters stripped" 'grep -q "| ab$" $L'
S "$W" sign tag -s t1 -m tagged; ok "tag signs" 'git -C $W cat-file tag t1 | grep -q "BEGIN SSH SIG"'
commit "$T/wt" sign; rc=$?; ok "work repo's worktree elsewhere signs" '[[ $rc == 0 && $(lines opsign) == 0 ]]'
(cd "$T/wt" && "$B/claude_sign" -Y sign -n git -f /nonexistent /nonexistent) 2>/dev/null; rc=$?; ok "unreadable key file hands off" '[[ $rc == 7 ]]'
echo "t ${PUB[sign]}" >"$T/as"; git -C "$W" -c gpg.ssh.program="$B/claude_sign" -c gpg.ssh.allowedSignersFile="$T/as" verify-commit HEAD 2>"$T/err"; rc=$?; ok "verify passes through" '[[ $rc == 0 ]] && grep -q "Good \"git\" signature" $T/err'
: >"$T/opsign.calls"; commit "$W" other; ok "other key in work: op-ssh-sign, logged" '[[ $(lines opsign) == 1 ]] && grep -q "not the work key" $L'
for k in sign other; do : >"$T/opsign.calls"; commit "$O" $k; ok "outside work, $k key: op-ssh-sign, logged" '[[ $(lines opsign) == 1 ]] && grep -q "outside $HOME/dev/work" $L'; done
ok "hand-offs can't reach the agent holding the work key" 'has sign && [[ $(lines sock) == 4 && $(sort -u $T/sock.calls) == unset ]]'
reset; commit "$O" sign; ok "outside work: work key never loaded" '[[ $(nkeys) == 0 && $(lines op) == 0 ]]'
push "$O" --shared; ok "shared push outside refused, nothing loaded" '[[ $(lines op) == 0 && $(grep -vc "^-G" $T/ssh.calls) == 0 ]] && grep -q "Run the clone from" $T/err'
(cd "$HOME/dev/work" && GIT_SSH_COMMAND="$B/claude_ssh --shared" git clone -q git@github.com:o/x.git "$T/cl" 2>/dev/null); ok "clone run from work reaches ssh" 'grep -q "git-upload-pack .o/x.git" $T/ssh.calls'

reset; commit "$W" sign; ok "sign first on a new host: the other key is not onboarded" '[[ $(nkeys) == 1 && $(lines op) == 1 ]] && has sign'
push "$W" --shared; ssh-add -q -D; commit "$W" sign; ok "sign first: loads both" '[[ $(nkeys) == 2 ]] && has sign'
ssh-add -q -d "$T/keys/auth.pub"; AUTH_SERVES=other push "$W" --shared; ok "auth mismatch: stray removed, work key kept" '[[ $(nkeys) == 1 ]] && has sign && grep -q "^  Graeme: .*replace the key on GitHub" $T/err'
# shellcheck disable=SC2034  # read by ok's eval
h=$(git -C "$W" rev-parse HEAD); reset; SIGN_SERVES=other commit "$W" sign; rc=$?; ok "rotated work key: refused, names chezmoi apply, stray gone" '[[ $rc != 0 && $(git -C $W rev-parse HEAD) == $h ]] && grep -q "^  Graeme: .*chezmoi apply" $T/err && ! has other'
reset; commit "$W" sign; (cd "$W" && cut -d' ' -f1,2 "$T/keys/sign.pub" >"$T/k.pub" && "$B/claude_sign" -Y sign -n git -f "$T/k.pub" -U "$T/nofile") 2>/dev/null; rc=$?; ok "a failed signature's exit status is passed on" '[[ $rc != 0 ]] && grep -q "sign rc=$rc " $L'
# shellcheck disable=SC2034  # read by ok's eval
for bad in 'cut -d" " -f1,2 $T/keys/sign.pub >' 'rm' 'printf "ssh-ed25519 AAAAtrunc op://'$VS/$IS'\n" >' ': >'; do reset; eval "$bad \$HOME/.ssh/claude-sign.pub"; commit "$W" sign; rc=$?; ok "unusable sign .pub ($bad): reason, no hand-off" '[[ $rc != 0 && $(lines opsign) == 0 ]] && grep -q "missing or unusable" $T/err'; done
reset; rm "$HOME/.ssh/claude-sign.pub"; push "$W" --shared; ok "push goes on without the sign .pub, quietly" 'grep -q "push started" $L && ! grep -q claude_ssh: $T/err'
reset; SIGN_FAIL=1 push "$W" --shared; ok "other key's failure: push goes on, quietly, logged" 'grep -q "push started" $L && grep -q FAIL $L && ! grep -q claude_ssh: $T/err'
reset; s=$SECONDS; T_MIN=2 SIGN_SLEEP=9 push "$W" --shared; ok "other key's wait is capped" '(( SECONDS - s < 6 )) && grep -q "push started" $L'

reset; push "$W" --shared; ssh-add -q -D; : >"$T/op.calls"; PIDS=(); for _ in 1 2 3 4; do OP_SLEEP=1 push "$W" --shared & PIDS+=($!); done; wait "${PIDS[@]}"; ok "four at once: each key read once" '[[ $(lines op) == 2 ]]'
reset; s=$SECONDS; T_MAX=2 OP_SLEEP=8 push "$W" --shared; ok "unanswered prompt: ended before op's own timeout" 'grep -q "timed out (2s)" $T/err && (( SECONDS - s < 6 ))'
push "$W" --shared; ssh-add -q -D; s=$SECONDS; T_MAX=2 OP_SLEEP=8 push "$W" --shared; ok "unanswered load prompt: same" 'grep -q "timed out (2s)" $T/err && (( SECONDS - s < 6 ))'
reset; push "$W" --shared; ssh-add -q -D; OP_FAIL=1 push "$W" --shared; ok "refused prompt: hand back, not AFK" 'grep -q "declined" $T/err && ! grep -q AFK $T/err'
reset; s=$SECONDS; T_TIMEOUT=2 T_MIN=1 OP_SLEEP=8 push "$W" --shared; ok "AFK: reason, in time" 'grep -q "timed out (" $T/err && (( SECONDS - s < 6 ))'
reset; push "$W" --shared; ssh-add -q -D; : >"$T/op.calls"; OP_SLEEP=6 push "$W" --shared & P=$!; sleep 1; s=$SECONDS; T_TIMEOUT=3 push "$W" --shared; ok "waiter gives up in time, no prompt of its own" '(( SECONDS - s < 5 )) && [[ $(lines op) == 1 ]] && grep -q "another job" $T/err'; wait $P
reset; push "$W" --shared; ssh-add -q -D; : >"$T/op.calls"; OP_FAIL='' OP_SLEEP=3 AUTH_SERVES=other push "$W" --shared & P=$!; sleep .5; T_TIMEOUT=5 T_MIN=4 push "$W" --shared; ok "waiter too late to prompt says so" 'grep -q "took too long" $T/err'; wait $P
reset; push "$W" --shared; ssh-add -q -D; OP_SLEEP=2 push "$W" --shared & P=$!; sleep .5; T_TIMEOUT=9 T_MIN=8 push "$W" --shared; ok "waiter whose key arrived goes on, however late" '[[ $(grep -c "push started" $L) == 3 ]] || { wait $P; [[ $(grep -c "push started" $L) == 3 ]]; }'; wait $P
# shellcheck disable=SC2034  # read by ok's eval
{ reset; push "$W" --shared; ssh-add -q -D; OP_SLEEP=5 push "$W" --shared & P=$!; sleep 1; J=$SSH_AUTH_SOCK; JP=$AP; AP=''; agent; s=$SECONDS; push "$W" ''; ok "a job's prompt doesn't hold up a bare session" '(( SECONDS - s < 3 ))'; kill $AP; AP=$JP; SSH_AUTH_SOCK=$J; wait $P; }
reset; kill -9 $AP; wait $AP 2>/dev/null; push "$W" --shared; ok "dead agent: named, 1Password not asked" 'grep -q "shared agent .* answering\|shared agent.*isn.t answering" $T/err && [[ $(lines op) == 0 ]]'; AP=''
SSH_AUTH_SOCK=$T/none push "$W" --shared; ok "no agent: reason" 'grep -q "answering" $T/err'
reset; G() { git -C "$W" -c commit.gpgsign=false "$@"; }
G checkout -qb f; echo c >"$W/c"; G add c; G commit -qm c1; G checkout -q main; echo m >"$W/m"; G add m; G commit -qm m1; G checkout -q f
OP_FAIL=1 S "$W" sign rebase -q main >/dev/null; ok "rebase stopped: says --continue, never --skip" 'grep -q "own .--continue" $T/err && grep -q "never .--skip" $T/err'
S "$W" sign -c core.editor=true rebase --continue >/dev/null; ok "and --continue finishes it, signed" '[[ $(git -C $W log -1 --format=%s) == c1 && $(git -C $W status --porcelain -b | head -1) == "## f" ]] && git -C $W cat-file commit HEAD | grep -q "BEGIN SSH SIG"'
"$B/bogus" 2>"$T/err"; ok "unknown name refused" 'grep -q "expected claude_ssh" $T/err'
keys() { "$B/claude_keys" >"$T/keys.out" 2>&1; }
ago() { date -Is -d "-$1 min"; }
row() { local at; at=$(ago "$1"); echo "$at loaded $2 for $3 | job=$4 session=$5 git_pid=1 cwd=/x | y" >>"$L"; }
reset; rm -f "$L"; keys; ok "keys: no log" 'grep -qx "no keys loaded" $T/keys.out'
reset; row 70 auth 1h 1 a; row 16 auth 15m none c; keys; ok "keys: expired loads dropped" 'grep -qx "no keys loaded" $T/keys.out'
reset; row 5 auth 15m none cccccccc-1; row 20 auth 1h 7 b; row 20 sign 1h 7 b; keys
ok "keys: shared agent one row, first, keys in order" '[[ $(sed -n 2p $T/keys.out) == "shared (jobs)      auth, sign"* ]]'
ok "keys: own session by its id, 15m" 'grep -Eq "^session cccccccc   auth .* (9|10)m$" $T/keys.out'
reset; row 20 auth 1h 7 b; row 5 auth 1h 9 c; keys; ok "keys: a reload restarts the hour" 'grep -Eq "shared \(jobs\) .* (54|55)m$" $T/keys.out && [[ $(wc -l <$T/keys.out) == 2 ]]'
reset; row 3 auth 15m 488 e; keys; ok "keys: a job with its own agent" 'grep -Eq "^job 488 .* (11|12)m$" $T/keys.out'
SA=$XDG_RUNTIME_DIR/graemlin-ssh-agent.socket
renew() { SSH_AUTH_SOCK=/nope "$B/claude_keys" --renew >"$T/keys.out" 2>"$T/err"; }
reset; ln -sf "$SSH_AUTH_SOCK" "$SA"; renew
ok "renew: loads both into the shared agent, whatever SSH_AUTH_SOCK says" '[[ $(nkeys) == 2 && $(grep -c ^read $T/op.calls) == 2 ]] && grep -q "^shared (jobs)      auth, sign" $T/keys.out'
renew; ok "renew: reloads keys already held" '[[ $(nkeys) == 2 && $(grep -c ^read $T/op.calls) == 4 && $(grep -c "loaded auth for 1h" $L) == 2 ]]'
reset; rm -f "$SA"; renew; ok "renew: no shared agent named, 1Password not asked" '[[ $(lines op) == 0 ]] && grep -q "is graemlin installed" $T/err'
"$B/claude_keys" --bogus 2>"$T/err"; ok "keys: unknown option refused" 'grep -q "takes only --renew" $T/err'
echo "failures: $fails"; (( fails == 0 ))
