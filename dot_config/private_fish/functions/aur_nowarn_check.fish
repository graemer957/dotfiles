# NoWarn in paru.conf silences paru's out-of-date warning for a package whose
# AUR flag is wrong (a spam flag on an up-to-date package). The AUR clears the
# flag on the next release, and an entry left after that would hide a real one,
# so this fails when an entry can go and topgrade's summary shows it.
function aur_nowarn_check --description 'Flag paru NoWarn entries the AUR no longer marks out of date'
    # chezmoi deploys paru.conf to every host; only hosts with paru use it.
    command -q paru; or return 0
    set -l conf ~/.config/paru/paru.conf
    test -e $conf; or return 0
    set -l pkgs (string match -rg '^\s*NoWarn\s*=\s*(.*)' <$conf | string split -n ' ')
    set -q pkgs[1]; or return 0

    # -g: the `[]` in `arg[]` is literal, not a curl glob.
    set -l json (curl -gsSf "https://aur.archlinux.org/rpc/v5/info?"(string join '&' 'arg[]='$pkgs))
    or begin
        echo 'aur_nowarn_check: AUR query failed' >&2
        return 1
    end
    set -l flagged (printf '%s\n' $json | jq -r '.results[] | select(.OutOfDate != null) | .Name')

    set -l stale
    for p in $pkgs
        contains -- $p $flagged; or set -a stale $p
    end
    set -q stale[1]; or return 0
    echo "No longer flagged out of date (or gone from the AUR); remove from NoWarn in $conf: $stale"
    return 1
end
