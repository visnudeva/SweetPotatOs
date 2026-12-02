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

        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        inner.set_margin_end(4)
        inner.set_valign(Gtk.Align.START)
        scroll.add(inner)

        for section, apps in INSTALL_GROUPS:
            wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            head = Gtk.Label(label=section.upper())
            head.get_style_context().add_class("spo-card-head")
            head.set_xalign(0)
            wrap.pack_start(head, False, False, 0)

            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            card.get_style_context().add_class("spo-card")
            card.get_style_context().add_class("spo-card-dense")
            wrap.pack_start(card, False, False, 0)
            inner.pack_start(wrap, False, False, 0)

            for idx, (label, pkg) in enumerate(apps):
                if idx > 0:
                    sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
                    sep.get_style_context().add_class("spo-row-sep")
                    card.pack_start(sep, False, False, 0)

                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                text = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
                text.set_hexpand(True)
                text.set_valign(Gtk.Align.CENTER)

                name = Gtk.Label(label=label)
                name.get_style_context().add_class("spo-row-title")
                name.set_xalign(0)
                text.pack_start(name, False, False, 0)

                status = Gtk.Label(label="…")
                status.get_style_context().add_class("spo-row-desc")
                status.set_xalign(0)
                status.set_hexpand(True)
                text.pack_start(status, True, True, 0)
                row.pack_start(text, True, True, 0)

                install_btn = Gtk.Button.new_with_label("Install")
                install_btn.set_size_request(80, -1)
                install_btn.set_valign(Gtk.Align.CENTER)
                install_btn.set_sensitive(False)
                install_btn.set_no_show_all(True)
                install_btn.connect("clicked", self._on_install, pkg)
                row.pack_end(install_btn, False, False, 0)

                remove_btn = Gtk.Button.new_with_label("Remove")
                remove_btn.set_size_request(80, -1)
                remove_btn.set_valign(Gtk.Align.CENTER)
                remove_btn.set_sensitive(False)
                remove_btn.set_no_show_all(True)
                remove_btn.connect("clicked", self._on_remove, pkg)
                row.pack_end(remove_btn, False, False, 0)

                card.pack_start(row, False, False, 0)
                self._rows.append((pkg, status, install_btn, remove_btn))

        actions = Gtk.Box(spacing=6)
        intro = Gtk.Label(label="Optional packages kept off the ISO.")
        intro.get_style_context().add_class("spo-row-desc")
        intro.set_xalign(0)
        actions.pack_start(intro, True, True, 0)
        refresh = Gtk.Button.new_with_label("Refresh")
        refresh.set_size_request(80, -1)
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
                install_btn.set_visible(False)
                install_btn.set_sensitive(False)
                remove_btn.set_visible(True)
                remove_btn.set_sensitive(True)
            else:
                status.set_text("Not installed")
                install_btn.set_visible(True)
                install_btn.set_sensitive(True)
                remove_btn.set_visible(False)
                remove_btn.set_sensitive(False)
        self._busy = False
        return False
