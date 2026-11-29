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

        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        inner.set_margin_end(14)
        scroll.add(inner)

        intro = Gtk.Label(
            label="Idle lock and sleep use swayidle. Lid close still sleeps via logind."
        )
        intro.set_name("muted")
        intro.set_xalign(0)
        intro.set_line_wrap(True)
        inner.pack_start(intro, False, False, 0)

        idle_title = Gtk.Label(label="Idle")
        idle_title.set_name("section")
        idle_title.set_xalign(0)
        inner.pack_start(idle_title, False, False, 0)

        self.sw_caffeine = self._switch_row(inner, "Caffeine (keep awake)", self._on_caffeine)

        self._lock = self._combo_row(inner, "Lock screen after", LOCK_CHOICES)
        self._lock.connect("changed", self._on_timeouts)
        self._sleep = self._combo_row(inner, "Suspend after", SLEEP_CHOICES)
        self._sleep.connect("changed", self._on_timeouts)

        hint = Gtk.Label(
            label="Suspend after is total idle time (usually longer than lock). "
            "Caffeine skips both until you turn it off."
        )
        hint.set_name("muted")
        hint.set_xalign(0)
        hint.set_line_wrap(True)
        inner.pack_start(hint, False, False, 0)

        profile_title = Gtk.Label(label="Power profile")
        profile_title.set_name("section")
        profile_title.set_xalign(0)
        inner.pack_start(profile_title, False, False, 0)

        self._profile = Gtk.ComboBoxText()
        self._profile.set_hexpand(True)
        self._profile.connect("changed", self._on_profile)
        prow = Gtk.Box(spacing=8)
        plbl = Gtk.Label(label="Mode")
        plbl.set_xalign(0)
        plbl.set_size_request(160, -1)
        prow.pack_start(plbl, False, False, 0)
        prow.pack_start(self._profile, True, True, 0)
        inner.pack_start(prow, False, False, 0)

        self._status = Gtk.Label(label="")
        self._status.set_name("muted")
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

    def _combo_row(self, parent, label, choices):
        row = Gtk.Box(spacing=8)
        text = Gtk.Label(label=label)
        text.set_xalign(0)
        text.set_size_request(160, -1)
        combo = Gtk.ComboBoxText()
        for name, _sec in choices:
            combo.append_text(name)
        combo.set_hexpand(True)
        row.pack_start(text, False, False, 0)
        row.pack_start(combo, True, True, 0)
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
            self.sw_caffeine.set_active(caffeine_on())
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
