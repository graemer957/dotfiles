#!/usr/bin/env bash
# Tests claude.fish with a fake claude and a fake ssh-agent.
# Run: bash claude.test.sh (from anywhere).
set -u
D=$(cd "$(dirname "$0")" && pwd); FISH=${FISH:-$D/claude.fish}
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir -p "$T"/h/dev/work/x "$T"/h/other "$T"/bin; fails=0
cat >"$T/bin/claude" <<'X'
#!/bin/sh
echo "args=[$*] sock=${SSH_AUTH_SOCK##*/} ssh=${GIT_SSH_COMMAND##*/} sign=${GIT_CONFIG_COUNT:+${GIT_CONFIG_VALUE_0##*/}} cfg=${CLAUDE_CONFIG_DIR##*/h/}"
X
cat >"$T/bin/ssh-agent" <<'X'
#!/bin/sh
printf 'agent '; SSH_AUTH_SOCK=own exec "$@"
X
chmod +x "$T"/bin/*
python3 -I -c "import socket,sys; socket.socket(socket.AF_UNIX).bind(sys.argv[1])" "$T/s.sock"
t() {   # <name> <dir> <expected> [args…]
    local name=$1 dir=$2 want=$3 got; shift 3
    # ENV holds a test's extra NAME=value words, split on purpose.
    # shellcheck disable=SC2086
    got=$(cd "$T/h/$dir" && env -u SSH_AUTH_SOCK -u GIT_SSH_COMMAND -u CLAUDE_CONFIG_DIR ${ENV-} HOME="$T/h" PATH="$T/bin:$PATH" \
        fish --no-config -c "function _claude_bridge; end; source $FISH; claude \$argv" -- "$@" 2>&1; echo "rc=$?")
    got=${got//$'\n'/ }
    if [[ $got == "$want" ]]; then echo "ok   $name"; else printf 'FAIL %s\n  want %s\n  got  %s\n' "$name" "$want" "$got"; fails=$((fails+1)); fi
}
K="$T/s.sock" W=dev/work/.claude
t "bare, work"           dev/work/x "agent args=[-c p q] sock=own ssh=claude_ssh sign= cfg=$W rc=0" -c "p q"
t "bare, outside"        other      "agent args=[] sock=own ssh=claude_ssh sign= cfg= rc=0"
t "flag, work"           dev/work/x "args=[--session-id 1] sock=s.sock ssh=claude_ssh --shared sign=claude_sign cfg=$W rc=0" --shared-agent "$K" --session-id 1
t "flag, outside"        other      "agent args=[--session-id 1] sock=own ssh=claude_ssh sign= cfg= rc=0" --shared-agent "$K" --session-id 1
t "dead flag, outside"   other      "agent args=[x] sock=own ssh=claude_ssh sign= cfg= rc=0" --shared-agent /nope x
t "dead flag, work"      dev/work/x "claude: --shared-agent: no socket at '/nope' rc=1" --shared-agent /nope x
t "flag, no value"       dev/work/x "claude: --shared-agent: no socket at '' rc=1" --shared-agent
ENV="GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=gpg.ssh.program GIT_CONFIG_VALUE_0=/x/claude_sign SSH_AUTH_SOCK=/x/job"
t "bare inside a job"    dev/work/x "agent args=[] sock=own ssh=claude_ssh sign= cfg=$W rc=0"
t "bare inside a job, outside" other "agent args=[] sock=own ssh=claude_ssh sign= cfg= rc=0"
echo "failures: $fails"; (( fails == 0 ))
