#!/usr/bin/env python3
"""List and launch .desktop apps for the SweetPotato capsule menu.

Shows "Name · description" (Comment, else GenericName), one app per line.
Sorted by usage log when present, then by name. Hidden / NoDisplay apps
are skipped.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

USAGE_LOG = Path.home() / ".cache" / "sweetpotato-apps.log"
SEP = " · "
DESC_MAX = 140

# Last-resort descriptions when the .desktop has neither Comment nor GenericName.
FALLBACK_DESC = {
    "localsend": "Share files with nearby devices",
    "networkmanager dmenu": "Wi‑Fi and network connections",
    "networkmanager_dmenu": "Wi‑Fi and network connections",
}


def usage_counts() -> dict[str, int]:
    counts: dict[str, int] = {}
    if not USAGE_LOG.is_file():
        return counts
    try:
        for line in USAGE_LOG.read_text(encoding="utf-8", errors="replace").splitlines():
            name = line.strip()
            if name:
                counts[name] = counts.get(name, 0) + 1
    except OSError:
        pass
    return counts


def record_usage(name: str) -> None:
    try:
        USAGE_LOG.parent.mkdir(parents=True, exist_ok=True)
        with USAGE_LOG.open("a", encoding="utf-8") as fh:
            fh.write(name + "\n")
    except OSError:
        pass


def app_description(app: Gio.AppInfo, name: str) -> str:
    desc = (app.get_description() or "").strip()
    if not desc and isinstance(app, Gio.DesktopAppInfo):
        desc = (app.get_generic_name() or "").strip()
        if not desc:
            desc = (app.get_string("Comment") or "").strip()
        if not desc:
            desc = (app.get_string("GenericName") or "").strip()
    if not desc:
        desc = FALLBACK_DESC.get(name.casefold(), "")
    if not desc:
        desktop_id = (app.get_id() or "").casefold().removesuffix(".desktop")
        desc = FALLBACK_DESC.get(desktop_id, "")
    if desc:
        desc = " ".join(desc.split())
        if len(desc) > DESC_MAX:
            desc = desc[: DESC_MAX - 1].rstrip() + "…"
    return desc


def collect_apps() -> list[tuple[str, str, Gio.AppInfo]]:
    """Return (canonical_name, display_label, app) entries."""
    counts = usage_counts()
    seen: set[str] = set()
    rows: list[tuple[int, str, str, str, Gio.AppInfo]] = []
    for app in Gio.AppInfo.get_all():
        if not app.should_show():
            continue
        name = (app.get_display_name() or "").strip()
        if not name or name in seen:
            continue
        if name.casefold() == "about xfce":
            continue
        seen.add(name)
        desc = app_description(app, name)
        label = f"{name}{SEP}{desc}" if desc else name
        rows.append((-counts.get(name, 0), name.casefold(), name, label, app))
    rows.sort()
    return [(name, label, app) for _freq, _key, name, label, app in rows]


def preferred_terminal() -> str | None:
    """SweetPotatOs terminal preference: foot, then kitty, then xterm."""
    return shutil.which("foot") or shutil.which("kitty") or shutil.which("xterm")


def _exec_argv(app: Gio.DesktopAppInfo) -> list[str] | None:
    cmdline = (app.get_commandline() or app.get_executable() or "").strip()
    if not cmdline:
        return None
    # Drop desktop Exec field codes (%f, %U, …); console apps rarely need them.
    cleaned = re.sub(r"\s*%[a-zA-Z@]", "", cmdline).strip()
    if not cleaned:
        return None
    try:
        _ok, argv = GLib.shell_parse_argv(cleaned)
    except GLib.Error:
        return None
    return list(argv) if argv else None


def launch_app(app: Gio.AppInfo) -> bool:
    """Launch app; wrap Terminal=true entries in foot (Gio needs a terminal).

    Stock GLib looks up org.gnome.desktop.default-applications.terminal. On
    SPO that often points at missing xdg-terminal-exec, so btop and friends
    fail from the menu while working fine in an already-open terminal.
    """
    if isinstance(app, Gio.DesktopAppInfo) and app.get_boolean("Terminal"):
        term = preferred_terminal()
        argv = _exec_argv(app)
        if term and argv:
            cmd = [term, "--", *argv] if Path(term).name == "kitty" else [term, *argv]
            try:
                subprocess.Popen(cmd, start_new_session=True)
                return True
            except OSError:
                return False
    try:
        return bool(app.launch([], None))
    except GLib.Error:
        return False


def main() -> int:
    dmenu = os.environ.get("SPO_APP_DMENU", "swirlmenu").strip() or "swirlmenu"
    apps = collect_apps()
    if not apps:
        return 1

    by_label = {label: (name, app) for name, label, app in apps}
    payload = "\n".join(label for _name, label, _app in apps) + "\n"

    try:
        proc = subprocess.run(
            ["bash", "-lc", dmenu],
            input=payload,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return 1

    choice = (proc.stdout or "").strip()
    if proc.returncode != 0 or not choice:
        return proc.returncode if proc.returncode else 1

    hit = by_label.get(choice)
    if hit is None:
        return 1

    name, app = hit
    record_usage(name)
    return 0 if launch_app(app) else 1


if __name__ == "__main__":
    sys.exit(main())
