#!/usr/bin/env python3
"""Power page for SweetPotatOs Settings — idle lock/sleep + caffeine + profile."""
from __future__ import annotations

import os
import shutil
import subprocess
import threading
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

SCRIPTS = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("SPO_CONFIG_ROOT", Path.home() / ".config"))
POWER_CONF = ROOT / "sweetpotatos" / "power.conf"
CAFFEINE = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "sweetpotato-caffeine.state"

DEFAULT_LOCK = 300
DEFAULT_SLEEP = 900

LOCK_CHOICES = (
    ("Never", 0),
    ("1 minute", 60),
    ("2 minutes", 120),
    ("5 minutes", 300),
    ("10 minutes", 600),
    ("15 minutes", 900),
    ("30 minutes", 1800),
)

SLEEP_CHOICES = (
    ("Never", 0),
    ("5 minutes", 300),
    ("10 minutes", 600),
    ("15 minutes", 900),
    ("30 minutes", 1800),
    ("1 hour", 3600),
)

PROFILE_LABELS = {
    "power-saver": "Power saver",
    "balanced": "Balanced",
    "performance": "Performance",
}


def _run(cmd: list[str], timeout: float = 5.0) -> tuple[int, str, str]:
    try:
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return res.returncode, res.stdout, res.stderr
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, "", str(exc)


def _bg(fn, on_done=None):
    def worker():
        result = fn()
        if on_done is not None:
            GLib.idle_add(on_done, result)

    threading.Thread(target=worker, daemon=True).start()


def caffeine_on() -> bool:
    return CAFFEINE.is_file() and CAFFEINE.read_text().strip() == "on"


def read_power() -> tuple[int, int]:
    lock_sec, sleep_sec = DEFAULT_LOCK, DEFAULT_SLEEP
    if not POWER_CONF.is_file():
        return lock_sec, sleep_sec
    for line in POWER_CONF.read_text().splitlines():
        line = line.strip()
        if line.startswith("lock_sec="):
            try:
                lock_sec = int(line.split("=", 1)[1].strip())
            except ValueError:
                pass
        elif line.startswith("sleep_sec="):
            try:
                sleep_sec = int(line.split("=", 1)[1].strip())
            except ValueError:
                pass
    return lock_sec, sleep_sec


def write_power(lock_sec: int, sleep_sec: int) -> None:
    POWER_CONF.parent.mkdir(parents=True, exist_ok=True)
    POWER_CONF.write_text(
        "# SweetPotatOs idle power policy (seconds; 0 = never)\n"
        f"lock_sec={int(lock_sec)}\n"
        f"sleep_sec={int(sleep_sec)}\n"
    )


def apply_idle() -> None:
    idle = SCRIPTS / "idle.sh"
    if idle.is_file():
        subprocess.Popen([str(idle), "apply"], start_new_session=True)
        return
    caffeine = SCRIPTS / "caffeine.sh"
    if caffeine.is_file():
        subprocess.Popen(
            [str(caffeine), "on" if caffeine_on() else "off"],
            start_new_session=True,
        )


def _choice_index(choices: tuple[tuple[str, int], ...], value: int) -> int:
    for i, (_, sec) in enumerate(choices):
        if sec == value:
            return i
    # Nearest longer option, else last.
    for i, (_, sec) in enumerate(choices):
        if sec >= value and sec > 0:
            return i
    return len(choices) - 1


class PowerPanel(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self._setting = False

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_hexpand(True)
        scroll.set_vexpand(True)
        self.pack_start(scroll, True, True, 0)

        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        inner.set_margin_end(6)
        inner.set_valign(Gtk.Align.START)
        scroll.add(inner)

        idle_head = Gtk.Label(label="IDLE")
        idle_head.get_style_context().add_class("spo-card-head")
        idle_head.set_xalign(0)
        inner.pack_start(idle_head, False, False, 0)

        self._lock = self._combo_row(inner, "Lock screen", "After inactivity", LOCK_CHOICES)
        self._lock.connect("changed", self._on_timeouts)

        sep1 = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        sep1.get_style_context().add_class("spo-row-sep")
        inner.pack_start(sep1, False, False, 0)

        self._sleep = self._combo_row(inner, "Suspend", "Total idle time", SLEEP_CHOICES)
        self._sleep.connect("changed", self._on_timeouts)

        sep2 = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        sep2.get_style_context().add_class("spo-row-sep")
        inner.pack_start(sep2, False, False, 0)

        profile_head = Gtk.Label(label="POWER PROFILE")
        profile_head.get_style_context().add_class("spo-card-head")
        profile_head.set_xalign(0)
        inner.pack_start(profile_head, False, False, 0)

        self._profile = Gtk.ComboBoxText()
        self._profile.set_size_request(130, -1)
        self._profile.set_valign(Gtk.Align.CENTER)
        self._profile.connect("changed", self._on_profile)
        prow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        ptext = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        ptext.set_hexpand(True)
        plbl = Gtk.Label(label="Mode")
        plbl.get_style_context().add_class("spo-row-title")
        plbl.set_xalign(0)
        pdesc = Gtk.Label(label="CPU power profile")
        pdesc.get_style_context().add_class("spo-row-desc")
        pdesc.set_xalign(0)
        ptext.pack_start(plbl, False, False, 0)
        ptext.pack_start(pdesc, False, False, 0)
        prow.pack_start(ptext, True, True, 0)
        prow.pack_end(self._profile, False, False, 0)
        inner.pack_start(prow, False, False, 0)

        self._status = Gtk.Label(label="")
        self._status.get_style_context().add_class("spo-row-desc")
        self._status.set_xalign(0)
        self._status.set_line_wrap(True)
        inner.pack_start(self._status, False, False, 0)

        self.refresh()

    def _switch_row(self, parent, label, handler):
        row = Gtk.Box(spacing=8)
        text = Gtk.Label(label=label)
        text.set_xalign(0)
        text.set_hexpand(True)
        switch = Gtk.Switch()
        switch.set_valign(Gtk.Align.CENTER)
        switch.connect("notify::active", handler)
        row.pack_start(text, True, True, 0)
        row.pack_start(switch, False, False, 0)
        parent.pack_start(row, False, False, 0)
        return switch

    def _combo_row(self, parent, label, desc, choices):
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        tbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        tbox.set_hexpand(True)
        text = Gtk.Label(label=label)
        text.get_style_context().add_class("spo-row-title")
        text.set_xalign(0)
        sub = Gtk.Label(label=desc)
        sub.get_style_context().add_class("spo-row-desc")
        sub.set_xalign(0)
        tbox.pack_start(text, False, False, 0)
        tbox.pack_start(sub, False, False, 0)
        combo = Gtk.ComboBoxText()
        for name, _sec in choices:
            combo.append_text(name)
        combo.set_size_request(130, -1)
        combo.set_valign(Gtk.Align.CENTER)
        row.pack_start(tbox, True, True, 0)
        row.pack_end(combo, False, False, 0)
        parent.pack_start(row, False, False, 0)
        combo._spo_choices = choices  # noqa: SLF001
        return combo

    def _combo_seconds(self, combo: Gtk.ComboBoxText) -> int:
        choices = getattr(combo, "_spo_choices", ())
        idx = combo.get_active()
        if idx < 0 or idx >= len(choices):
            return 0
        return int(choices[idx][1])

    def refresh(self):
        self._setting = True
        try:
            lock_sec, sleep_sec = read_power()
            self._lock.set_active(_choice_index(LOCK_CHOICES, lock_sec))
            self._sleep.set_active(_choice_index(SLEEP_CHOICES, sleep_sec))
        finally:
            self._setting = False
        self._refresh_profile()

    def _refresh_profile(self):
        if not shutil.which("powerprofilesctl"):
            self._profile.remove_all()
            self._profile.append_text("Not available")
            self._setting = True
            try:
                self._profile.set_active(0)
                self._profile.set_sensitive(False)
            finally:
                self._setting = False
            return

        def probe():
            rc, cur, _ = _run(["powerprofilesctl", "get"], timeout=3)
            profiles = ["power-saver", "balanced", "performance"]
            current = cur.strip() if rc == 0 else "balanced"
            if current not in profiles:
                current = "balanced"
            return profiles, current

        def done(result):
            profiles, current = result
            self._setting = True
            try:
                self._profile.remove_all()
                self._profile_ids = profiles
                for p in profiles:
                    self._profile.append_text(PROFILE_LABELS.get(p, p))
                self._profile.set_sensitive(True)
                if current in profiles:
                    self._profile.set_active(profiles.index(current))
                elif profiles:
                    self._profile.set_active(0)
            finally:
                self._setting = False

        _bg(probe, done)

    def _on_caffeine(self, switch, _pspec):
        if self._setting:
            return
        script = SCRIPTS / "caffeine.sh"
        if not script.is_file():
            self._status.set_text("caffeine.sh is missing.")
            return
        cmd = "on" if switch.get_active() else "off"
        subprocess.Popen([str(script), cmd], start_new_session=True)
        self._status.set_text("Caffeine on." if cmd == "on" else "Caffeine off.")

    def _on_timeouts(self, _combo):
        if self._setting:
            return
        lock_sec = self._combo_seconds(self._lock)
        sleep_sec = self._combo_seconds(self._sleep)
        # If both set and sleep is shorter than lock, bump sleep to lock.
        if lock_sec > 0 and sleep_sec > 0 and sleep_sec < lock_sec:
            sleep_sec = lock_sec
            self._setting = True
            try:
                self._sleep.set_active(_choice_index(SLEEP_CHOICES, sleep_sec))
            finally:
                self._setting = False
        write_power(lock_sec, sleep_sec)
        apply_idle()
        lock_txt = "never" if lock_sec == 0 else f"{lock_sec // 60}m"
        sleep_txt = "never" if sleep_sec == 0 else f"{sleep_sec // 60}m"
        self._status.set_text(f"Idle policy applied — lock {lock_txt}, suspend {sleep_txt}.")

    def _on_profile(self, combo):
        if self._setting:
            return
        ids = getattr(self, "_profile_ids", [])
        idx = combo.get_active()
        if idx < 0 or idx >= len(ids):
            return
        name = ids[idx]
        self._status.set_text(f"Setting power profile to {PROFILE_LABELS.get(name, name)}…")

        def work():
            return _run(["powerprofilesctl", "set", name], timeout=5)

        def done(res):
            rc, _, err = res
            if rc != 0:
                self._status.set_text(err.strip() or "Could not set power profile.")
                self._refresh_profile()
            else:
                self._status.set_text(f"Power profile: {PROFILE_LABELS.get(name, name)}.")

        _bg(work, done)
