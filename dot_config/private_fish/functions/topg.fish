function topg --description 'Run topgrade, logging the session to ~/Documents/system_updates'
    # A dry run changes nothing, so it needs no log, sudo shim or summary.
    if contains -- -n $argv; or contains -- --dry-run $argv
        echo 'topg: for a dry run, use `topgrade -n` directly' >&2
        return 1
    end

    # topgrade treats an unparseable config as absent: one red line, exit 0,
    # then a full run on built-in defaults. Any mention of the config file in
    # a dry run is a load error; a healthy run never names it (unless -v).
    # The probe's output is captured, so topgrade's "Breaking Changes" prompt
    # (first run of a major version) would wait here unseen: skip it, and the
    # real run below shows it. `--` because an output line can start with `-`.
    set -l probe (TOPGRADE_SKIP_BRKC_NOTIFY=true topgrade -n --only rustup 2>&1)
    if string match -q -- '*topgrade.toml*' $probe
        printf '%s\n' $probe >&2
        return 1
    end

    set -l log_dir ~/Documents/system_updates
    mkdir -p $log_dir; or return

    # One log per day; a rerun would silently truncate the earlier one.
    set -l log $log_dir/(date +%Y%m%d).txt
    if test -e $log
        read -l -P "$log exists — overwrite? [y/N] " answer
        string match -qi y $answer; or return 1
    end

    # Fetch now, while someone is likely here to unlock 1Password.
    set -l token (_claude_token)

    # topgrade resolves `sudo` on PATH (no config for an arbitrary path), so
    # a throwaway dir puts sudo-rs ahead of the system sudo for this run only.
    set -l shim (mktemp -d)
    if command -q sudo-rs
        ln -s (command -v sudo-rs) $shim/sudo
    else
        echo 'topg: sudo-rs not on PATH; falling back to sudo' >&2
    end
    set -lx PATH $shim $PATH

    # damp: print each command before running it, so the log records what was
    # invoked, not just what it printed. Extra args pass through (e.g. --only).
    #
    # The system update runs alone first, and a failure stops the run: the
    # other steps assume it succeeded. topgrade has no stop-on-failure
    # setting, but exits non-zero when any step failed. A run already
    # narrowed with --only stays a single pass.
    set -l rc
    if string match -q -- '--only*' $argv
        topgrade -r damp $argv &| tee $log
        set rc $pipestatus[1]
    else
        topgrade -r damp --only system $argv &| tee $log
        set rc $pipestatus[1]
        if test $rc -eq 0
            topgrade -r damp --disable system $argv &| tee -a $log
            set rc $pipestatus[1]
        else
            echo 'topg: system update failed; other steps not run' | tee -a $log >&2
        end
    end
    rm -r $shim

    set -l focus "kernel and Firefox upgrades and Rust toolchain bumps \
explicitly; any other major version bump; steps that failed or were skipped."
    # Elsewhere the summary would report on a warning that can't occur.
    command -q pacman
    and set -a focus "Expected, not a finding: pacman's '/boot' \
directory-permissions warning (/boot is vfat, mounted with dmask=0027 by design)."

    _log_summary $log "$focus" topg $token
    return $rc
end
