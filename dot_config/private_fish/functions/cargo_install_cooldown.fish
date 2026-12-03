# The cooldown install pipeline. The 7d window leaves time for a compromised
# release to be noticed and yanked. cargo-update picks a version past it and
# hands the install to cargo-binstall whenever that is on PATH and the crate has
# no per-crate config. binstall applies the same 7d floor itself, since
# cargo-update's docs don't say whether binstall fetches the version it picked.
#
# Binaries come only from the crate's own releases, else a source build:
# quickinstall is a third-party build service (and binstall's only telemetry
# destination). On a source build, --locked holds every transitive dependency to
# the crate's tested lockfile, so the window covers the whole graph. nextest
# refuses to build without --locked (its locked-tripwire crate), and its
# per-crate config keeps it a source build.
function cargo_install_cooldown --description 'cargo install with 7d cooldown, prebuilt where published'
    BINSTALL_DISABLE_STRATEGIES=quick-install BINSTALL_MIN_PUBLISH_AGE='7 days' \
        cargo install-update -i --locked --cooldown 7d $argv
end
