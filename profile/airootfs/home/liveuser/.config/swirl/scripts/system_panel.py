#!/usr/bin/env python3
"""Native GTK3 System panel for SweetPotatOs Settings.

Sub-tabs: Wi-Fi (nmcli), Bluetooth (bluetoothctl), Sound (pactl), Displays, Time.
All blocking probes run on worker threads with timeouts and marshal back via
GLib.idle_add so the Settings window never freezes.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import threading

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk, Pango  # noqa: E402

from spo_ui import make_icon_button, make_on_off_toggle, set_on_off_active  # noqa: E402


class _FitWidth(Gtk.Bin):
    """Pass the given width to the child. Do not grow the parent to fit it."""

    def __init__(self):
        super().__init__()
        self.set_hexpand(True)

    def do_get_preferred_width(self):
        return 0, 0

    def do_get_preferred_width_for_height(self, _height):
        return 0, 0

    def do_get_preferred_height(self):
        child = self.get_child()
        if child is None:
            return 0, 0
        return child.get_preferred_height()

    def do_get_preferred_height_for_width(self, width):
        child = self.get_child()
        if child is None:
            return 0, 0
        return child.get_preferred_height_for_width(width)

    def do_size_allocate(self, allocation):
        Gtk.Bin.do_size_allocate(self, allocation)
        child = self.get_child()
        if child is not None:
            child.size_allocate(allocation)
            for btn in child.get_children():
                for grand in btn.get_children():
                    if isinstance(grand, Gtk.Label):
                        grand.set_ellipsize(Pango.EllipsizeMode.END)


def _title(text: str) -> Gtk.Label:
    lbl = Gtk.Label(label=text)
    lbl.get_style_context().add_class("spo-row-title")
    lbl.set_xalign(0)
    lbl.set_valign(Gtk.Align.CENTER)
    return lbl


def _note(text: str = "") -> Gtk.Label:
    lbl = Gtk.Label(label=text)
    lbl.get_style_context().add_class("spo-row-desc")
    lbl.set_xalign(0)
    lbl.set_line_wrap(True)
    return lbl


def _quiet(text: str) -> Gtk.Button:
    btn = Gtk.Button.new_with_label(text)
    btn.get_style_context().add_class("spo-icon-btn")
    return btn


def bluetooth_service_active() -> bool:
    """bluetoothctl show blocks for seconds when bluetoothd is not running."""
    rc, _, _ = _run(["systemctl", "is-active", "--quiet", "bluetooth.service"], timeout=2)
    return rc == 0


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


def _clear(box: Gtk.Container):
    for child in list(box.get_children()):
        box.remove(child)


def _scrolled(child: Gtk.Widget) -> Gtk.ScrolledWindow:
    sc = Gtk.ScrolledWindow()
    sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    sc.set_hexpand(True)
    sc.set_vexpand(True)
    sc.add(child)
    return sc


class WifiTab(Gtk.Box):
    def __init__(self, on_advanced):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._busy = False
        self._setting = False

        top = Gtk.Box(spacing=8)
        top.pack_start(_title("Wi-Fi"), True, True, 0)

        self._scan_btn = _quiet("Scan")
        self._scan_btn.connect("clicked", lambda *_: self.refresh(rescan=True))
        top.pack_start(self._scan_btn, False, False, 0)

        self._sw = make_on_off_toggle(self._on_toggle)
        top.pack_start(self._sw, False, False, 0)
        self.pack_start(top, False, False, 0)

        self._status = _note()
        self.pack_start(self._status, False, False, 0)

        self._list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.pack_start(_scrolled(self._list), True, True, 0)

        self.pack_start(make_icon_button("Network menu", "\uf1eb", on_advanced), False, False, 0)

    def _on_toggle(self, sw, _pspec):
        if self._setting:
            return
        state = "on" if sw.get_active() else "off"
        self._status.set_text(f"Turning Wi-Fi {state}…")
        _bg(
            lambda: _run(["nmcli", "radio", "wifi", state], timeout=6),
            lambda _: self.refresh(rescan=(state == "on")),
        )

    def refresh(self, rescan: bool = False):
        if self._busy:
            return
        if not shutil.which("nmcli"):
            self._status.set_text("nmcli (NetworkManager) is not installed.")
            return
        self._busy = True
        self._scan_btn.set_sensitive(False)
        if rescan:
            self._status.set_text("Scanning…")

        def probe():
            _, radio_out, _ = _run(["nmcli", "radio", "wifi"], timeout=4)
            enabled = radio_out.strip().lower() == "enabled"
            if not enabled:
                return (False, [], set())
            _, con_out, _ = _run(["nmcli", "-t", "-f", "NAME", "con", "show"], timeout=4)
            saved = {line.strip() for line in con_out.splitlines() if line.strip()}
            args = [
                "nmcli",
                "-t",
                "-f",
                "IN-USE,SSID,SIGNAL,SECURITY",
                "dev",
                "wifi",
                "list",
                "--rescan",
                "yes" if rescan else "no",
            ]
            _, out, _ = _run(args, timeout=10 if rescan else 5)
            by_ssid = {}
            for raw in out.splitlines():
                parts = raw.split(":")
                if len(parts) < 4:
                    continue
                in_use = parts[0].strip() == "*"
                ssid = parts[1].strip()
                if not ssid:
                    continue
                try:
                    sig = int(parts[2].strip() or "0")
                except ValueError:
                    sig = 0
                sec = ":".join(parts[3:]).strip()
                cur = by_ssid.get(ssid)
                if cur is None or in_use or (not cur["active"] and sig > cur["signal"]):
                    by_ssid[ssid] = {
                        "ssid": ssid,
                        "active": in_use,
                        "signal": sig,
                        "secured": bool(sec and sec != "--"),
                    }
            nets = sorted(
                by_ssid.values(),
                key=lambda n: (not n["active"], -n["signal"], n["ssid"].lower()),
            )
            return (True, nets, saved)

        def done(data):
            self._busy = False
            self._scan_btn.set_sensitive(True)
            enabled, nets, saved = data
            self._setting = True
            set_on_off_active(self._sw, enabled)
            self._setting = False
            _clear(self._list)
            if not enabled:
                self._status.set_text("Wi-Fi is off.")
                self._list.show_all()
                return
            if not nets:
                self._status.set_text("No networks found.")
                self._list.show_all()
                return
            active_net = next((n["ssid"] for n in nets if n["active"]), None)
            self._status.set_text(
                f"Connected to {active_net}" if active_net else f"{len(nets)} networks"
            )
            for net in nets:
                row = Gtk.Box(spacing=8)
                lock = " · lock" if net["secured"] else ""
                tag = " (connected)" if net["active"] else ""
                name = Gtk.Label(label=f"{net['ssid']}{tag}")
                name.get_style_context().add_class("spo-row-title")
                name.set_xalign(0)
                name.set_hexpand(True)
                info = Gtk.Label(label=f"{net['signal']}%{lock}")
                info.get_style_context().add_class("spo-row-desc")
                row.pack_start(name, True, True, 0)
                row.pack_start(info, False, False, 0)
                if net["active"]:
                    btn = _quiet("Disconnect")
                    btn.connect("clicked", lambda _b, s=net["ssid"]: self._disconnect(s))
                else:
                    btn = _quiet("Connect")
                    is_saved = net["ssid"] in saved
                    btn.connect(
                        "clicked",
                        lambda _b, n=net, sv=is_saved: self._connect(n, sv),
                    )
                row.pack_start(btn, False, False, 0)
                self._list.pack_start(row, False, False, 0)
            self._list.show_all()

        _bg(probe, done)

    def _disconnect(self, ssid: str):
        self._status.set_text(f"Disconnecting {ssid}…")
        _bg(
            lambda: _run(["nmcli", "con", "down", ssid], timeout=8),
            lambda _: self.refresh(rescan=False),
        )

    def _connect(self, net: dict, is_saved: bool):
        ssid = net["ssid"]
        password = None
        if net["secured"] and not is_saved:
            password = self._ask_password(ssid)
            if password is None:
                return
        self._status.set_text(f"Connecting to {ssid}…")

        def work():
            if is_saved:
                rc, _, err = _run(["nmcli", "con", "up", ssid], timeout=15)
                if rc == 0:
                    return (0, "")
            cmd = ["nmcli", "dev", "wifi", "connect", ssid]
            if password is not None:
                cmd += ["password", password]
            rc, _, err = _run(cmd, timeout=20)
            return (rc, err.strip())

        def done(res):
            rc, err = res
            if rc != 0:
                self._status.set_text(err or f"Could not connect to {ssid}.")
            self.refresh(rescan=False)

        _bg(work, done)

    def _ask_password(self, ssid: str) -> str | None:
        dlg = Gtk.Dialog(
            title=f"Connect to {ssid}",
            transient_for=self.get_toplevel() if isinstance(self.get_toplevel(), Gtk.Window) else None,
            modal=True,
        )
        dlg.add_buttons(
            Gtk.STOCK_CANCEL,
            Gtk.ResponseType.CANCEL,
            "Connect",
            Gtk.ResponseType.OK,
        )
        dlg.set_default_response(Gtk.ResponseType.OK)
        area = dlg.get_content_area()
        area.set_spacing(8)
        area.set_margin_top(12)
        area.set_margin_bottom(12)
        area.set_margin_start(12)
        area.set_margin_end(12)
        lbl = Gtk.Label(label=f"Password for {ssid}:")
        lbl.set_xalign(0)
        entry = Gtk.Entry()
        entry.set_visibility(False)
        entry.set_activates_default(True)
        area.pack_start(lbl, False, False, 0)
        area.pack_start(entry, False, False, 0)
        dlg.show_all()
        resp = dlg.run()
        pw = entry.get_text() if resp == Gtk.ResponseType.OK else None
        dlg.destroy()
        return pw


class BluetoothTab(Gtk.Box):
    def __init__(self, on_advanced):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._busy = False
        self._setting = False

        top = Gtk.Box(spacing=8)
        top.pack_start(_title("Bluetooth"), True, True, 0)

        self._scan_btn = _quiet("Scan")
        self._scan_btn.connect("clicked", lambda *_: self._scan())
        top.pack_start(self._scan_btn, False, False, 0)

        self._sw = make_on_off_toggle(self._on_toggle)
        top.pack_start(self._sw, False, False, 0)
        self.pack_start(top, False, False, 0)

        self._status = _note()
        self.pack_start(self._status, False, False, 0)

        self._list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.pack_start(_scrolled(self._list), True, True, 0)

        self.pack_start(
            make_icon_button("Advanced (Blueman)", "\uf293", on_advanced), False, False, 0
        )

    def _on_toggle(self, sw, _pspec):
        if self._setting:
            return
        state = "on" if sw.get_active() else "off"
        self._status.set_text(f"Turning Bluetooth {state}…")

        def work():
            # bluetooth.service is masked by default so dbus cannot start it.
            if state == "on":
                _run(["systemctl", "unmask", "bluetooth.service"], timeout=20)
                _run(["systemctl", "enable", "--now", "bluetooth.service"], timeout=20)
                if shutil.which("rfkill"):
                    _run(["rfkill", "unblock", "bluetooth"], timeout=3)
                return _run(["bluetoothctl", "power", "on"], timeout=8)
            _run(["bluetoothctl", "power", "off"], timeout=6)
            _run(["systemctl", "disable", "--now", "bluetooth.service"], timeout=20)
            return _run(["systemctl", "mask", "bluetooth.service"], timeout=20)

        _bg(work, lambda _: self.refresh())

    def _scan(self):
        if not shutil.which("bluetoothctl"):
            return
        self._scan_btn.set_sensitive(False)
        self._status.set_text("Scanning (5s)…")

        def work():
            return _run(["bluetoothctl", "--timeout", "5", "scan", "on"], timeout=8)

        def done(_):
            self._scan_btn.set_sensitive(True)
            self.refresh()

        _bg(work, done)

    def refresh(self):
        if self._busy:
            return
        if not shutil.which("bluetoothctl"):
            self._status.set_text("bluetoothctl is not installed.")
            return
        self._busy = True

        def probe():
            if not bluetooth_service_active():
                # Daemon stopped or masked. Asking bluetoothctl blocks for seconds.
                return (True, False, [])
            rc, show_out, _ = _run(["bluetoothctl", "show"], timeout=4)
            if "No default controller" in show_out:
                return (False, False, [])
            # Daemon stopped or masked. The toggle can start it; this is off, not "no adapter".
            if rc != 0 or not show_out.strip():
                return (True, False, [])
            powered = "Powered: yes" in show_out
            if not powered:
                return (True, False, [])
            _, dev_out, _ = _run(["bluetoothctl", "devices"], timeout=4)
            _, conn_out, _ = _run(["bluetoothctl", "devices", "Connected"], timeout=4)
            connected_macs = set()
            for line in conn_out.splitlines():
                m = re.match(r"^Device\s+([0-9A-Fa-f:]{17})\s+", line.strip())
                if m:
                    connected_macs.add(m.group(1))
            devices = []
            for line in dev_out.splitlines():
                m = re.match(r"^Device\s+([0-9A-Fa-f:]{17})\s+(.+)$", line.strip())
                if m:
                    mac, name = m.group(1), m.group(2).strip()
                    devices.append(
                        {
                            "mac": mac,
                            "name": name,
                            "connected": mac in connected_macs,
                        }
                    )
            devices.sort(key=lambda d: (not d["connected"], d["name"].lower()))
            return (True, True, devices)

        def done(data):
            self._busy = False
            has_adapter, powered, devices = data
            self._setting = True
            set_on_off_active(self._sw, powered)
            self._setting = False
            _clear(self._list)
            if not has_adapter:
                self._status.set_text("No Bluetooth adapter found.")
                self._list.show_all()
                return
            if not powered:
                self._status.set_text("Bluetooth is off.")
                self._list.show_all()
                return
            conn_count = sum(1 for d in devices if d["connected"])
            self._status.set_text(
                f"{conn_count} connected" if conn_count else f"{len(devices)} devices"
            )
            for dev in devices:
                row = Gtk.Box(spacing=8)
                tag = " (connected)" if dev["connected"] else ""
                lbl = Gtk.Label(label=f"{dev['name']}{tag}")
                lbl.get_style_context().add_class("spo-row-title")
                lbl.set_xalign(0)
                lbl.set_hexpand(True)
                row.pack_start(lbl, True, True, 0)
                if dev["connected"]:
                    btn = _quiet("Disconnect")
                    btn.connect("clicked", lambda _b, d=dev: self._act("disconnect", d))
                else:
                    btn = _quiet("Connect")
                    btn.connect("clicked", lambda _b, d=dev: self._act("connect", d))
                row.pack_start(btn, False, False, 0)
                self._list.pack_start(row, False, False, 0)
            self._list.show_all()

        _bg(probe, done)

    def _act(self, action: str, dev: dict):
        verb = "Connecting" if action == "connect" else "Disconnecting"
        self._status.set_text(f"{verb} {dev['name']}…")
        _bg(
            lambda: _run(["bluetoothctl", action, dev["mac"]], timeout=12),
            lambda _: self.refresh(),
        )


class SoundTab(Gtk.Box):
    def __init__(self, on_advanced):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._setting = False
        self._sinks: list[tuple[str, str]] = []
        self._sources: list[tuple[str, str]] = []

        self._status = _note()
        self.pack_start(self._status, False, False, 0)

        self.pack_start(_title("Output"), False, False, 0)

        self._sink_combo = Gtk.ComboBoxText()
        self._sink_combo.connect("changed", self._on_sink_changed)
        self.pack_start(self._sink_combo, False, False, 0)

        out_row = Gtk.Box(spacing=8)
        self._out_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 150, 1)
        self._out_scale.set_draw_value(True)
        self._out_scale.set_value_pos(Gtk.PositionType.RIGHT)
        self._out_scale.set_hexpand(True)
        self._out_scale.set_size_request(-1, 28)
        self._out_scale.connect("value-changed", self._on_out_vol)
        self._out_mute = Gtk.ToggleButton.new_with_label("Mute")
        self._out_mute.get_style_context().add_class("spo-mute")
        self._out_mute.connect("toggled", self._on_out_mute)
        out_row.pack_start(self._out_scale, True, True, 0)
        out_row.pack_start(self._out_mute, False, False, 0)
        self.pack_start(out_row, False, False, 0)

        self.pack_start(_title("Input"), False, False, 0)

        self._src_combo = Gtk.ComboBoxText()
        self._src_combo.connect("changed", self._on_src_changed)
        self.pack_start(self._src_combo, False, False, 0)

        in_row = Gtk.Box(spacing=8)
        self._in_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self._in_scale.set_draw_value(True)
        self._in_scale.set_value_pos(Gtk.PositionType.RIGHT)
        self._in_scale.set_hexpand(True)
        self._in_scale.set_size_request(-1, 28)
        self._in_scale.connect("value-changed", self._on_in_vol)
        self._in_mute = Gtk.ToggleButton.new_with_label("Mute")
        self._in_mute.get_style_context().add_class("spo-mute")
        self._in_mute.connect("toggled", self._on_in_mute)
        in_row.pack_start(self._in_scale, True, True, 0)
        in_row.pack_start(self._in_mute, False, False, 0)
        self.pack_start(in_row, False, False, 0)

        self.pack_start(
            make_icon_button("Advanced (pavucontrol)", "\uf028", on_advanced), False, False, 0
        )

    def _parse_pct(self, text: str) -> int:
        m = re.search(r"(\d+)%", text)
        return int(m.group(1)) if m else 0

    def refresh(self):
        if not shutil.which("pactl"):
            self._status.set_text("pactl is not installed.")
            return

        def probe():
            _, def_sink, _ = _run(["pactl", "get-default-sink"], timeout=3)
            _, def_src, _ = _run(["pactl", "get-default-source"], timeout=3)
            _, out_vol, _ = _run(["pactl", "get-sink-volume", "@DEFAULT_SINK@"], timeout=3)
            _, out_mute, _ = _run(["pactl", "get-sink-mute", "@DEFAULT_SINK@"], timeout=3)
            _, in_vol, _ = _run(["pactl", "get-source-volume", "@DEFAULT_SOURCE@"], timeout=3)
            _, in_mute, _ = _run(["pactl", "get-source-mute", "@DEFAULT_SOURCE@"], timeout=3)

            sinks = self._list_devices("sinks")
            sources = [
                (n, d) for n, d in self._list_devices("sources") if not n.endswith(".monitor")
            ]
            return (
                def_sink.strip(),
                def_src.strip(),
                self._parse_pct(out_vol),
                "yes" in out_mute.lower(),
                self._parse_pct(in_vol),
                "yes" in in_mute.lower(),
                sinks,
                sources,
            )

        def done(data):
            def_sink, def_src, ovol, omute, ivol, imute, sinks, sources = data
            self._setting = True
            self._sinks = sinks
            self._sources = sources
            self._sink_combo.remove_all()
            active_sink = 0
            for i, (name, desc) in enumerate(sinks):
                self._sink_combo.append_text(desc)
                if name == def_sink:
                    active_sink = i
            if sinks:
                self._sink_combo.set_active(active_sink)

            self._src_combo.remove_all()
            active_src = 0
            for i, (name, desc) in enumerate(sources):
                self._src_combo.append_text(desc)
                if name == def_src:
                    active_src = i
            if sources:
                self._src_combo.set_active(active_src)

            self._out_scale.set_value(min(150, max(0, ovol)))
            self._out_mute.set_active(omute)
            self._in_scale.set_value(min(100, max(0, ivol)))
            self._in_mute.set_active(imute)
            self._status.set_text("")
            self._setting = False

        _bg(probe, done)

    def _list_devices(self, kind: str) -> list[tuple[str, str]]:
        rc, out, _ = _run(["pactl", "-f", "json", "list", kind], timeout=4)
        if rc == 0 and out.strip():
            try:
                items = json.loads(out)
                return [
                    (it.get("name", ""), it.get("description") or it.get("name", ""))
                    for it in items
                    if it.get("name")
                ]
            except json.JSONDecodeError:
                pass
        _, short, _ = _run(["pactl", "list", "short", kind], timeout=4)
        res = []
        for line in short.splitlines():
            parts = line.split("\t")
            if len(parts) >= 2:
                res.append((parts[1], parts[1]))
        return res

    def _on_sink_changed(self, combo):
        if self._setting:
            return
        idx = combo.get_active()
        if 0 <= idx < len(self._sinks):
            name = self._sinks[idx][0]
            _bg(lambda: _run(["pactl", "set-default-sink", name], timeout=3))

    def _on_src_changed(self, combo):
        if self._setting:
            return
        idx = combo.get_active()
        if 0 <= idx < len(self._sources):
            name = self._sources[idx][0]
            _bg(lambda: _run(["pactl", "set-default-source", name], timeout=3))

    def _on_out_vol(self, scale):
        if self._setting:
            return
        val = int(round(scale.get_value()))
        _bg(lambda: _run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{val}%"], timeout=3))

    def _on_out_mute(self, btn):
        if self._setting:
            return
        val = "1" if btn.get_active() else "0"
        _bg(lambda: _run(["pactl", "set-sink-mute", "@DEFAULT_SINK@", val], timeout=3))

    def _on_in_vol(self, scale):
        if self._setting:
            return
        val = int(round(scale.get_value()))
        _bg(lambda: _run(["pactl", "set-source-volume", "@DEFAULT_SOURCE@", f"{val}%"], timeout=3))

    def _on_in_mute(self, btn):
        if self._setting:
            return
        val = "1" if btn.get_active() else "0"
        _bg(lambda: _run(["pactl", "set-source-mute", "@DEFAULT_SOURCE@", val], timeout=3))


class DisplaysTab(Gtk.Box):
    def __init__(self, on_open_displays):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.pack_start(_title("Displays"), False, False, 0)

        self._list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.pack_start(_scrolled(self._list), True, True, 0)

        self.pack_start(
            make_icon_button("Arrange displays", "\uf108", on_open_displays), False, False, 0
        )

    def refresh(self):
        def probe():
            if not shutil.which("swaymsg"):
                return []
            rc, out, _ = _run(["swaymsg", "-t", "get_outputs"], timeout=3)
            if rc != 0:
                return []
            try:
                return json.loads(out)
            except json.JSONDecodeError:
                return []

        def done(outputs):
            _clear(self._list)
            if not outputs:
                lbl = _note("Open nwg-displays to configure monitors.")
                self._list.pack_start(lbl, False, False, 0)
            else:
                for out in outputs:
                    name = out.get("name", "?")
                    mode = out.get("current_mode") or {}
                    w, h = mode.get("width", 0), mode.get("height", 0)
                    hz = round((mode.get("refresh", 0) or 0) / 1000)
                    scale = out.get("scale", 1)
                    active = out.get("active", False)
                    detail = f"{w}×{h} @ {hz}Hz · scale {scale}" if active and w else "disabled"
                    row = Gtk.Label(label=f"{name}  —  {detail}")
                    row.get_style_context().add_class("spo-row-title")
                    row.set_xalign(0)
                    self._list.pack_start(row, False, False, 0)
            self._list.show_all()

        _bg(probe, done)


class TimeTab(Gtk.Box):
    """Timezone + NTP via timedatectl (polkit prompts when needed)."""

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._setting = False
        self._zones: list[str] = []

        top = Gtk.Box(spacing=8)
        top.pack_start(_title("Time"), True, True, 0)
        self._refresh_btn = _quiet("Refresh")
        self._refresh_btn.connect("clicked", lambda *_: self.refresh())
        top.pack_start(self._refresh_btn, False, False, 0)
        self.pack_start(top, False, False, 0)

        self._now = _note("…")
        self.pack_start(self._now, False, False, 0)

        tz_row = Gtk.Box(spacing=8)
        tz_lbl = _title("Time zone")
        tz_lbl.set_size_request(90, -1)
        tz_row.pack_start(tz_lbl, False, False, 0)
        self._tz = Gtk.ComboBoxText.new_with_entry()
        self._tz.set_hexpand(True)
        self._tz.connect("changed", self._on_tz_changed)
        tz_row.pack_start(self._tz, True, True, 0)
        self.pack_start(tz_row, False, False, 0)

        ntp_row = Gtk.Box(spacing=8)
        ntp_lbl = _title("Set time automatically (NTP)")
        ntp_lbl.set_hexpand(True)
        self._ntp = make_on_off_toggle(self._on_ntp)
        ntp_row.pack_start(ntp_lbl, True, True, 0)
        ntp_row.pack_start(self._ntp, False, False, 0)
        self.pack_start(ntp_row, False, False, 0)

        self._status = _note()
        self.pack_start(self._status, False, False, 0)

    def _parse_status(self, out: str) -> dict:
        data = {"timezone": "", "ntp": False, "local": "", "sync": False}
        for line in out.splitlines():
            if ":" not in line:
                continue
            key, val = line.split(":", 1)
            key = key.strip().lower()
            val = val.strip()
            if key == "time zone":
                data["timezone"] = val.split(" ", 1)[0]
            elif key == "local time":
                data["local"] = val
            elif key == "ntp service":
                data["ntp"] = val.lower() in ("active", "yes", "on")
            elif key == "system clock synchronized":
                data["sync"] = val.lower() in ("yes", "true")
        return data

    def refresh(self):
        def probe():
            if not shutil.which("timedatectl"):
                return None, []
            rc, st, err = _run(["timedatectl", "status"], timeout=4)
            if rc != 0:
                return {"error": err or st or "timedatectl failed"}, []
            _, zones_out, _ = _run(["timedatectl", "list-timezones"], timeout=6)
            zones = [z.strip() for z in zones_out.splitlines() if z.strip()]
            return self._parse_status(st), zones

        def done(result):
            status, zones = result if isinstance(result, tuple) else (None, [])
            if not status:
                self._status.set_text("timedatectl is not available.")
                return
            if status.get("error"):
                self._status.set_text(str(status["error"]))
                return
            self._zones = zones
            self._setting = True
            try:
                local = status.get("local") or "—"
                sync = "synchronized" if status.get("sync") else "not synchronized"
                self._now.set_text(f"{local}  ·  clock {sync}")
                entry = self._tz.get_child()
                current = status.get("timezone") or ""
                if isinstance(entry, Gtk.Entry):
                    entry.set_text(current)
                # Rebuild model once (or when empty).
                if self._tz.get_model() is None or len(self._tz.get_model()) == 0:
                    self._tz.remove_all()
                    for z in zones:
                        self._tz.append_text(z)
                set_on_off_active(self._ntp, bool(status.get("ntp")))
            finally:
                self._setting = False
            self._status.set_text("")

        _bg(probe, done)

    def _on_tz_changed(self, combo):
        if self._setting:
            return
        # Only apply when the user picks from the list or finishes typing a known zone.
        tree_iter = combo.get_active_iter()
        if tree_iter is not None:
            zone = combo.get_model()[tree_iter][0]
        else:
            entry = combo.get_child()
            zone = entry.get_text().strip() if isinstance(entry, Gtk.Entry) else ""
            if not zone or (self._zones and zone not in self._zones):
                return
        if not zone:
            return
        self._status.set_text(f"Setting time zone to {zone}…")

        def work():
            return _run(["timedatectl", "set-timezone", zone], timeout=10)

        def done(res):
            rc, _, err = res
            if rc != 0:
                self._status.set_text(err.strip() or "Could not set time zone (polkit?).")
            else:
                self._status.set_text(f"Time zone set to {zone}.")
                self.refresh()

        _bg(work, done)

    def _on_ntp(self, switch, _pspec):
        if self._setting:
            return
        enabled = switch.get_active()
        state = "true" if enabled else "false"
        self._status.set_text("Updating NTP…")

        def work():
            return _run(["timedatectl", "set-ntp", state], timeout=10)

        def done(res):
            rc, _, err = res
            if rc != 0:
                self._setting = True
                try:
                    set_on_off_active(switch, not enabled)
                finally:
                    self._setting = False
                self._status.set_text(err.strip() or "Could not change NTP (polkit?).")
            else:
                self._status.set_text("NTP on." if enabled else "NTP off.")
                self.refresh()

        _bg(work, done)


class SystemPanel(Gtk.Box):
    """Native System hub page: Wi-Fi, Bluetooth, Sound, Displays, Time."""

    def __init__(self, on_displays, on_sound_adv, on_wifi_adv, on_bt_adv):
        # Same gap as the other Hub pages.
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.set_hexpand(True)
        self.set_vexpand(True)

        self._stack = Gtk.Stack()
        self._stack.set_transition_type(Gtk.StackTransitionType.NONE)
        self._stack.set_hexpand(True)
        self._stack.set_vexpand(True)

        self._wifi = WifiTab(on_wifi_adv)
        self._bt = BluetoothTab(on_bt_adv)
        self._sound = SoundTab(on_sound_adv)
        self._displays = DisplaysTab(on_displays)
        self._time = TimeTab()
        import power_panel as spo_power
        self._power = spo_power.PowerPanel()

        self._stack.add_titled(self._wifi, "wifi", "Wi-Fi")
        self._stack.add_titled(self._bt, "bluetooth", "BT")
        self._stack.add_titled(self._sound, "sound", "Sound")
        self._stack.add_titled(self._displays, "displays", "Displays")
        self._stack.add_titled(self._time, "time", "Time")
        self._stack.add_titled(self._power, "power", "Power")

        switcher_card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        switcher_card.get_style_context().add_class("spo-tile")
        switcher_card.set_hexpand(True)

        switcher = Gtk.StackSwitcher()
        switcher.set_name("hub-system-switcher")
        switcher.get_style_context().remove_class("linked")
        switcher.set_stack(self._stack)
        switcher.set_orientation(Gtk.Orientation.HORIZONTAL)
        switcher.set_homogeneous(True)
        switcher.set_spacing(4)
        switcher.set_halign(Gtk.Align.FILL)
        switcher.set_hexpand(True)
        fit = _FitWidth()
        fit.add(switcher)
        switcher_card.pack_start(fit, True, True, 0)

        content_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        content_card.get_style_context().add_class("spo-card")
        content_card.get_style_context().add_class("spo-card-dense")
        content_card.set_hexpand(True)
        content_card.set_vexpand(True)
        content_card.pack_start(self._stack, True, True, 0)

        self.pack_start(switcher_card, False, False, 0)
        self.pack_start(content_card, True, True, 0)

        self._stack.connect("notify::visible-child-name", self._on_sub_changed)

    def _on_sub_changed(self, *_args):
        self.refresh_active()

    def refresh_active(self):
        name = self._stack.get_visible_child_name() or "wifi"
        if name == "wifi":
            self._wifi.refresh(rescan=False)
        elif name == "bluetooth":
            self._bt.refresh()
        elif name == "sound":
            self._sound.refresh()
        elif name == "displays":
            self._displays.refresh()
        elif name == "time":
            self._time.refresh()
        elif name == "power":
            self._power.refresh()

    def show_tab(self, name: str):
        self._stack.set_visible_child_name(name)
        self.refresh_active()
