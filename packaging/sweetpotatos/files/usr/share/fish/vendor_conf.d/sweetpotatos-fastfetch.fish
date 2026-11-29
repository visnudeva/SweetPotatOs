# SweetPotatOs: show fastfetch when an interactive terminal starts.
# Opt out: set -gx SWEETPOTATOS_NO_FASTFETCH 1
if status is-interactive
    and not set -q SWEETPOTATOS_NO_FASTFETCH
    and not set -q SWEETPOTATOS_FASTFETCH_DONE
    and test -t 1
    and command -q fastfetch
    set -gx SWEETPOTATOS_FASTFETCH_DONE 1
    fastfetch
end
