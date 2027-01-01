# SweetPotatOs: show fastfetch when an interactive terminal starts.
# Opt out: set -gx SWEETPOTATOS_NO_FASTFETCH 1
if status is-interactive
    and not set -q SWEETPOTATOS_NO_FASTFETCH
    and not set -q SWEETPOTATOS_FASTFETCH_DONE
    and test -t 1
    and command -q fastfetch
    set -gx SWEETPOTATOS_FASTFETCH_DONE 1
    # foot starts at 80x24 with no pixel size. fastfetch then asks the
    # terminal for pixels and divides them by those columns and rows,
    # which stretches the logo. Wait until the window size is real.
    set -l spo_ff_tries 0
    while test $spo_ff_tries -lt 30
        if python3 -c 'import os, fcntl, termios, struct
fd = os.open("/dev/tty", os.O_RDONLY)
rows, cols, xpix, ypix = struct.unpack("HHHH", fcntl.ioctl(fd, termios.TIOCGWINSZ, b"\0" * 8))
os.close(fd)
raise SystemExit(0 if xpix > 0 and ypix > 0 else 1)'
            break
        end
        sleep 0.02
        set spo_ff_tries (math $spo_ff_tries + 1)
    end
    fastfetch
end
