#!/usr/bin/env python3
"""Optional one-click add-ons for SweetPotatOs Settings.

Keeps the base ISO lean; packages install/remove via pacman in a terminal.
"""
from __future__ import annotations

import shutil
import subprocess
import threading

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

# (section title, [(label, pacman package), ...])
INSTALL_GROUPS = (
    (
        "Tools",
        (
            ("LocalSend", "localsend-bin"),
            ("yt-dlp", "yt-dlp"),
        ),
    ),
    (
        "Creative",
        (
            ("Inkscape", "inkscape"),
            ("GIMP", "gimp"),
            ("Audacity", "audacity"),
            ("AbiWord", "abiword"),
        ),
    ),
    (
        "Utilities",
        (
            ("Disks", "gnome-disk-utility"),
            ("Disk Usage Analyzer", "baobab"),
        ),
    ),
    (
        "Small extras",
        (
            ("Calculator", "galculator"),
            ("Color picker", "hyprpicker"),
        ),
    ),
)


def _pkg_installed(pkg: str) -> bool:
    try:
        res = subprocess.run(
            ["pacman", "-Q", pkg],
            capture_output=True,
            text=True,
            timeout=4,
            check=False,
        )
        return res.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _open_pacman(action: str, pkg: str) -> None:
    term = shutil.which("foot") or shutil.which("xterm") or "foot"
    if action == "install":
        pacman = f"sudo pacman -S --needed --noconfirm {pkg}"
    else:
        # Only the named package — do not cascade-remove shared deps.
        pacman = f"sudo pacman -R --noconfirm {pkg}"
    cmd = f'{pacman}; echo; read -n1 -rsp "Press any key to close…" || true'
    subprocess.Popen(
        [term, "-a", "sweetpotato-settings-term", "-e", "bash", "-lc", cmd],
        start_new_session=True,
    )


class InstallPanel(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self._rows: list[tuple[str, Gtk.Label, Gtk.Button, Gtk.Button]] = []
        self._busy = False

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_hexpand(True)
        scroll.set_vexpand(True)
        self.pack_start(scroll, True, True, 0)

        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        # Clearance so Install/Remove are not covered by the vertical scrollbar.
        inner.set_margin_end(14)
        scroll.add(inner)

        intro = Gtk.Label(
            label="Optional apps kept off the ISO. Needs your password."
        )
        intro.set_name("muted")
        intro.set_xalign(0)
        intro.set_line_wrap(True)
        inner.pack_start(intro, False, False, 0)

        for section, apps in INSTALL_GROUPS:
            title = Gtk.Label(label=section)
            title.set_name("section")
            title.set_xalign(0)
            inner.pack_start(title, False, False, 0)

            for label, pkg in apps:
                row = Gtk.Box(spacing=8)
                name = Gtk.Label(label=label)
                name.set_xalign(0)
                name.set_hexpand(True)
                row.pack_start(name, True, True, 0)

                status = Gtk.Label(label="…")
                status.set_name("muted")
                status.set_xalign(1)
                row.pack_start(status, False, False, 0)

                install_btn = Gtk.Button.new_with_label("Install")
                install_btn.set_sensitive(False)
                install_btn.connect("clicked", self._on_install, pkg)
                row.pack_start(install_btn, False, False, 0)

                remove_btn = Gtk.Button.new_with_label("Remove")
                remove_btn.set_sensitive(False)
                remove_btn.connect("clicked", self._on_remove, pkg)
                row.pack_start(remove_btn, False, False, 0)

                inner.pack_start(row, False, False, 0)
                self._rows.append((pkg, status, install_btn, remove_btn))

        actions = Gtk.Box(spacing=8)
        refresh = Gtk.Button.new_with_label("Refresh")
        refresh.connect("clicked", lambda *_: self.refresh())
        actions.pack_end(refresh, False, False, 0)
        inner.pack_start(actions, False, False, 0)

        self.refresh()

    def _on_install(self, _btn, pkg: str):
        _open_pacman("install", pkg)
        GLib.timeout_add_seconds(3, self._delayed_refresh)
        GLib.timeout_add_seconds(12, self._delayed_refresh)

    def _on_remove(self, _btn, pkg: str):
        _open_pacman("remove", pkg)
        GLib.timeout_add_seconds(3, self._delayed_refresh)
        GLib.timeout_add_seconds(12, self._delayed_refresh)

    def _delayed_refresh(self):
        self.refresh()
        return False

    def refresh(self):
        if self._busy:
            return
        self._busy = True
        pkgs = [pkg for pkg, *_ in self._rows]

        def work():
            states = {pkg: _pkg_installed(pkg) for pkg in pkgs}
            GLib.idle_add(self._apply, states)

        threading.Thread(target=work, daemon=True).start()

    def _apply(self, states: dict[str, bool]):
        for pkg, status, install_btn, remove_btn in self._rows:
            installed = states.get(pkg, False)
            if installed:
                status.set_text("Installed")
                install_btn.set_sensitive(False)
                remove_btn.set_sensitive(True)
            else:
                status.set_text("Not installed")
                install_btn.set_sensitive(True)
                remove_btn.set_sensitive(False)
        self._busy = False
        return False
