function claude --description 'Claude Code, with work profile under ~/dev/work'
    set -l work_root "$HOME/dev/work"

    # claude runs under its own ssh-agent, filled lazily by claude_ssh with this
    # host's GitHub-only key and gone when the session ends, so git never
    # reaches 1Password's agent and the keys it holds. Started from inside a
    # job, it drops the job's signing override, which needs the job's agent.
    set -l git_ssh $HOME/.local/bin/claude_ssh
    set -l launcher env -u GIT_CONFIG_COUNT GIT_SSH_COMMAND=$git_ssh ssh-agent (command -s claude)

    # --shared-agent <socket>, first on the line: a graemlin job under the work
    # root uses the agent its jobs share, which also signs work commits
    # (claude_sign). Outside the work root the flag is dropped.
    set -l shared_agent
    if test "$argv[1]" = --shared-agent
        set shared_agent "$argv[2]"
        set -e argv[1..2]
    end

    # Profile-independent hooks ride a --settings fragment: hooks in a
    # settings file only load for that profile, and the flag layer merges
    # additively with whichever profile launches.
    set -l shared "$HOME/.claude/settings-shared-hooks.json"
    set -l shared_args
    if test -r $shared
        set shared_args --settings $shared
    end

    if test "$PWD" = "$work_root"; or string match -q "$work_root/*" -- $PWD
        if set -q shared_agent[1]
            if not test -S "$shared_agent"
                echo "claude: --shared-agent: no socket at '$shared_agent'" >&2
                return 1
            end
            set launcher env SSH_AUTH_SOCK=$shared_agent GIT_SSH_COMMAND="$git_ssh --shared" \
                GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=gpg.ssh.program \
                GIT_CONFIG_VALUE_0=$HOME/.local/bin/claude_sign (command -s claude)
        end
        set -l cfg "$work_root/.claude"
        set -l linked (_claude_bridge)
        if set -q linked[1]
            echo "claude: bridged new user-scope items into $cfg:"
            printf '  %s\n' $linked
            # Pause only at an interactive prompt; scripts and pipes launch on.
            if isatty stdin
                read -l -P 'Enter to launch claude (Ctrl-C to abort) ' _reply
            end
        end
        CLAUDE_CONFIG_DIR="$cfg" $launcher $shared_args $argv
    else
        $launcher $shared_args $argv
    end
end
