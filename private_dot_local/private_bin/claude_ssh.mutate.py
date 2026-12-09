"""Mutation check for claude_ssh.test.sh: each mutant of the script must make a test fail.

Run: python3 claude_ssh.mutate.py (from anywhere).
"""

import concurrent.futures as cf
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
s = pathlib.Path(HERE, "executable_claude_ssh").read_text()
OUT = tempfile.mkdtemp()
M = {  # name: (old,new)
    "lock kept for ssh": ("    ensure auth\n    exec 9>&-", "    ensure auth"),
    "lock leaks to op": ('/private key" 9>&-', '/private key"'),
    "no lock": ('    flock -w "$left" 9 ||', "    true ||"),
    "flock unbounded": ('flock -w "$left" 9', "flock 9"),
    "no recheck after lock": (
        '    is_loaded "$pub" && return\n    (( OP_TIMEOUT',
        "    (( OP_TIMEOUT",
    ),
    "no min prompt": ("    (( OP_TIMEOUT - SECONDS >= MIN_PROMPT )) ||", "    true ||"),
    "lock for bare too": ('if [[ -z $shared ]]; then load "$1"; return; fi', "true"),
    "verify broken": ('|| exec ssh-keygen "$@"', "|| exit 1"),
    "no lifetime": ('-t "$life" -', "-"),
    "shared life 15m": ("SHARED_LIFETIME=1h", "SHARED_LIFETIME=15m"),
    "no IdentityAgent": ("-o IdentityAgent=SSH_AUTH_SOCK ", ""),
    "no IdentitiesOnly": ("-o IdentitiesOnly=yes ", ""),
    "other fatal": (
        '( load "$other" "$MIN_PROMPT" ) 2>/dev/null',
        'load "$other" "$MIN_PROMPT" 2>/dev/null',
    ),
    "other onboards": ('read_pub "$pub" && ( load', "true && ( load"),
    "op cap off": ('budget "${2:-$MAX_PROMPT}"', 'budget "${2:-90}"'),
    "onboard cap off": ('    budget "$MAX_PROMPT"\n', "    budget 90\n"),
    "other noisy": ('"$MIN_PROMPT" ) 2>/dev/null', '"$MIN_PROMPT" )'),
    "other uncapped": ('load "$other" "$MIN_PROMPT"', 'load "$other"'),
    "no budget": ('timeout "$left" op read', "timeout 90 op read"),
    "sign rc lost": ('exit "$rc"', "exit 0"),
    "sign rc log": ("sign rc=$rc", "sign rc=0x"),
    "fetch as push": ('log "fetch started', 'log "push started'),
    "probe loads": ('[[ $arg == -G ]] && exec ssh "$@"', "true"),
    "guard off ssh": ("if [[ -n $shared ]] && ! in_work", "if false"),
    "guard off sign": (
        '    if ! in_work; then\n        log "handed to op-ssh-sign, outside',
        '    if false; then\n        log "handed to op-ssh-sign, outside',
    ),
    "key check off": ('if [[ $asked != "$blob" ]]', "if false"),
    "mismatch keeps stray": ("| ssh-add -q -d - 2>/dev/null", ">/dev/null"),
    "mismatch wipes all": (
        'ssh-add -L 2>/dev/null | grep -vxF -- "$before" | ssh-add -q -d - 2>/dev/null',
        "ssh-add -q -D",
    ),
    "mismatch unchecked": (
        '    if ! is_loaded "$pub"; then\n        # Another',
        "    if false; then\n        # Another",
    ),
    "dead agent unchecked": ("if (( $? == 2 )); then", "if false; then"),
    "ref unchecked": (
        '[[ $ref =~ $ref_re ]] && ssh-keygen -lf "$1"',
        'ssh-keygen -lf "$1"',
    ),
    "blob unchecked": (' && ssh-keygen -lf "$1" >/dev/null 2>&1\n}', "\n}"),
    "no ctrl strip": ("tr -d '[:cntrl:]'", "cat"),
    "no rebase text": ("[[ $me == claude_sign ]] && printf", "false && printf"),
    "handoff unlogged": (
        '        log "handed to op-ssh-sign, not',
        '        : "handed to op-ssh-sign, not',
    ),
}


def run(k):
    a, b = M[k]
    if a not in s:
        return k, "NOT APPLIED"
    f = os.path.join(OUT, k.replace(" ", "_"))
    pathlib.Path(f).write_text(s.replace(a, b))
    p = subprocess.run(
        ["timeout", "280", "bash", os.path.join(HERE, "claude_ssh.test.sh")],
        env={**os.environ, "SCRIPT": f},
        capture_output=True,
        text=True,
        check=False,  # a failing run is a caught mutant, read from its output
    )
    fails = [l[5:60] for l in p.stdout.splitlines() if l.startswith("FAIL")]
    return k, (
        "caught: " + " / ".join(fails[:2])
    ) if fails else f"SURVIVED rc={p.returncode} {p.stdout[-60:]!r}"


survived = 0
with cf.ThreadPoolExecutor(8) as ex:
    for k, r in ex.map(run, M):
        print(f"{k:24} {r}", flush=True)
        survived += not r.startswith("caught")
shutil.rmtree(OUT)
sys.exit(1 if survived else 0)
