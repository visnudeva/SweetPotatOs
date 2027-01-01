#!/usr/bin/env python3
"""SweetPotatOs Hub — sectioned controls over existing desktop tools.

Pages: controls (landing), look (embedded themer), system, keybinds, help (Resources).
Deep-link: sweetpotatos-settings open controls|look|system|keybinds|help
Toggles stay wrappers around the owning scripts — do not fork state.
Always opens on Controls unless a page is passed explicitly (deep-link).
"""
from __future__ import annotations

import getpass
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
from gi.repository import GLib

GLib.set_prgname("sweetpotato-settings")
from gi.repository import Gdk, Gtk, Pango  # noqa: E402

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import hue as spo_hue  # noqa: E402
_spo_prgname = GLib.get_prgname()
import cheatsheet as spo_cheat  # noqa: E402
GLib.set_prgname(_spo_prgname)
import power_panel as spo_power  # noqa: E402
import spo_ui  # noqa: E402
import system_panel as spo_system  # noqa: E402

ROOT = Path(os.environ.get("SPO_CONFIG_ROOT", Path.home() / ".config"))
FRAME = ROOT / "sweetpotatos" / "frame"
SMART = ROOT / "sweetpotatos" / "smart-brightness" / "enabled"
HOT_CORNER = ROOT / "sweetpotatos" / "hot-corner"
WALL_MODE = ROOT / "sweetpotatos" / "wall-mode"
LOGIN_TIP = ROOT / "sweetpotatos" / "login-tip"
NO_HUB_BUTTON = ROOT / "sweetpotatos" / "no-hub-button"
TITLE = "Hub"
SITE_URL = "https://sweetpotatos.sourceforge.io/"

PAGES = (
    ("controls", "Controls"),
    ("look", "Look"),
    ("system", "System"),
    ("keybinds", "Keybinds"),
    ("help", "Resources"),
)
PAGE_KEYS = {key for key, _ in PAGES}
PAGE_ALIASES = {
    "updates": "help",  # older deep-links / remembered page
    "resources": "help",
    "power": "system",
    "install": "help",  # Extra apps tab removed; Shelly lives under Resources
    "addons": "help",
    "extras": "help",
    "apps": "help",
    "desktop": "controls",
    "home": "controls",
    "landing": "controls",
}
DEFAULT_PAGE = "controls"


def _run_cmd(cmd: list[str], timeout: float = 5.0) -> tuple[int, str, str]:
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


def _bg_cmd(fn, on_done=None):
    def worker():
        result = fn()
        if on_done is not None:
            GLib.idle_add(on_done, result)

    threading.Thread(target=worker, daemon=True).start()


def frames_on():
    if FRAME.is_file() and FRAME.read_text().strip() == "off":
        return False
    return True


def smart_on():
    if SMART.is_file() and SMART.read_text().strip() == "off":
        return False
    return True


def hot_corner_on():
    if HOT_CORNER.is_file() and HOT_CORNER.read_text().strip() == "off":
        return False
    return True


def wall_mode_on():
    return WALL_MODE.is_file() and WALL_MODE.read_text().strip() == "on"


def wall_lab_available():
    """Show Wall only while the wall lab is opted in (sweetpotatos-update --wall)."""
    marker = ROOT / "sweetpotatos" / "wall-lab"
    return marker.is_file() and (SCRIPTS / "wall-mode.sh").is_file()


def open_at_login_on():
    """Default on. login-tip=off disables the once-per-login Settings open."""
    if LOGIN_TIP.is_file() and LOGIN_TIP.read_text().strip() == "off":
        return False
    return True


def set_open_at_login(enabled: bool) -> None:
    LOGIN_TIP.parent.mkdir(parents=True, exist_ok=True)
    LOGIN_TIP.write_text("on\n" if enabled else "off\n")


def normalize_page(key: str | None) -> str:
    if not key:
        return DEFAULT_PAGE
    key = key.strip().lower()
    key = PAGE_ALIASES.get(key, key)
    return key if key in PAGE_KEYS else DEFAULT_PAGE


def parse_page_arg(argv: list[str]) -> str | None:
    """Return a page key from argv, or None to use DEFAULT_PAGE (Controls)."""
    args = list(argv)
    if not args:
        return None
    if args[0] in ("-h", "--help"):
        print(
            "Usage: sweetpotatos-settings [open] <page>\n"
            "Pages: " + ", ".join(key for key, _ in PAGES),
            file=sys.stderr,
        )
        sys.exit(0)
    if args[0] == "open":
        args = args[1:]
    if not args:
        return None
    key = normalize_page(args[0])
    # Reject unknown before alias-normalization ate them into default
    raw = args[0].strip().lower()
    if raw not in PAGE_KEYS and raw not in PAGE_ALIASES:
        print(
            f"settings: unknown page {args[0]!r} "
            f"(try: {', '.join(k for k, _ in PAGES)})",
            file=sys.stderr,
        )
        sys.exit(2)
    return key


def run_script(name, *args):
    path = SCRIPTS / name
    if not path.is_file():
        return
    subprocess.Popen([str(path), *args], start_new_session=True)


def spawn(*argv):
    if not argv:
        return
    if shutil.which(argv[0]) is None and not Path(argv[0]).is_file():
        subprocess.run(
            [
                "notify-send",
                "-a",
                "SweetPotato",
                "Settings",
                f"{argv[0]} is not installed.",
            ],
            check=False,
        )
        return
    subprocess.Popen(argv, start_new_session=True)


def open_wallpaper(*_args):
    for candidate in (
        shutil.which("waypaper"),
        "/usr/bin/waypaper",
        "/usr/local/bin/waypaper",
    ):
        if candidate and Path(candidate).is_file():
            spawn(candidate)
            return
    subprocess.run(
        [
            "notify-send",
            "-a",
            "SweetPotatOs",
            TITLE,
            "waypaper is not installed.",
        ],
        check=False,
    )


def open_shelly(*_args):
    """Open Shelly (package manager UI) for installing software."""
    for candidate in ("shelly-ui", "shelly"):
        if shutil.which(candidate):
            spawn(candidate)
            return
    subprocess.run(
        [
            "notify-send",
            "-a",
            "SweetPotatOs",
            TITLE,
            "Shelly is not installed.",
        ],
        check=False,
    )


def open_updates(*_args):
    term = shutil.which("foot") or shutil.which("xterm") or "foot"
    spawn(
        term,
        "-a",
        "sweetpotato-settings-term",
        "-e",
        "bash",
        "-lc",
        'sudo sweetpotatos-update; echo; read -n1 -rsp "Press any key to close…" || true',
    )


def open_user_config(*_args):
    """Open personal Swirl overrides in Geany."""
    spawn("geany", str(ROOT / "swirl" / "config.d" / "user"))


def open_pruning(parent, *_args):
    dlg = Gtk.MessageDialog(
        transient_for=parent,
        modal=True,
        message_type=Gtk.MessageType.WARNING,
        buttons=Gtk.ButtonsType.YES_NO,
        text="Are you sure you want to reset to the default config?",
    )
    dlg.format_secondary_text(
        "All your personal config setup will be lost."
    )
    resp = dlg.run()
    dlg.destroy()
    if resp != Gtk.ResponseType.YES:
        return
    if shutil.which("sweetpotatos-pruning") is None:
        subprocess.run(
            [
                "notify-send",
                "-a",
                "SweetPotatOs",
                TITLE,
                "sweetpotatos-pruning is not installed.",
            ],
            check=False,
        )
        return
    term = shutil.which("foot") or shutil.which("xterm") or "foot"
    spawn(
        term,
        "-a",
        "sweetpotato-settings-term",
        "-e",
        "bash",
        "-lc",
        'sweetpotatos-pruning --yes; echo; read -n1 -rsp "Press any key to close…" || true',
    )


def auto_update_mode() -> str:
    """daily, weekly, or off. Weekly when nothing has been chosen yet."""
    state = Path(
        os.environ.get("SWEETPOTATOS_AUTO_UPDATE_STATE", "/etc/sweetpotatos/auto-update")
    )
    try:
        mode = state.read_text(encoding="utf-8").strip()
    except OSError:
        mode = ""
    if mode in ("daily", "weekly", "off"):
        return mode
    # No saved choice. The helper asks systemd whether the timer is enabled.
    helper = shutil.which("sweetpotatos-auto-update") or "/usr/local/bin/sweetpotatos-auto-update"
    if os.path.isfile(helper):
        try:
            out = subprocess.run(
                [helper, "get"],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            mode = out.stdout.strip()
            if mode in ("daily", "weekly", "off"):
                return mode
        except (OSError, subprocess.TimeoutExpired):
            pass
    return "weekly"


def reload_shell(*_args):
    """Reload Swirl config and scripts, same as Mod+Shift+c."""
    subprocess.Popen(
        ["swaymsg", "reload"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def open_website(*_args):
    subprocess.Popen(
        ["xdg-open", SITE_URL],
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def open_spore(*_args):
    term = shutil.which("foot") or shutil.which("xterm") or "foot"
    spawn(term, "-e", "spore")


def open_tuber(*_args):
    if shutil.which("tuber-open"):
        spawn("tuber-open")
        return
    term = shutil.which("foot") or shutil.which("xterm") or "foot"
    spawn(term, "-e", "tuber")


def open_peel(*_args):
    if shutil.which("peel-open"):
        spawn("peel-open")
        return
    term = shutil.which("foot") or shutil.which("xterm") or "foot"
    spawn(term, "-e", "peel")


class _HoldSize(Gtk.Bin):
    """Give the child the space it is allocated. Do not ask the window to grow."""

    def __init__(self):
        super().__init__()
        self.set_hexpand(True)
        self.set_vexpand(True)

    def do_get_preferred_width(self):
        return 0, 0

    def do_get_preferred_height(self):
        return 0, 0

    def do_get_preferred_width_for_height(self, _height):
        return 0, 0

    def do_get_preferred_height_for_width(self, _width):
        return 0, 0


class Settings(Gtk.Window):
    def __init__(self, initial_page: str | None = None):
        super().__init__(title=TITLE)
        self.set_default_size(560, 564)
        self.set_resizable(True)
        self.set_app_paintable(True)
        self._bg = (0x1D / 255, 0x1F / 255, 0x21 / 255)
        self._css = Gtk.CssProvider()
        self._setting = False
        self._page = normalize_page(initial_page) if initial_page else DEFAULT_PAGE
        self._stack = None
        self._rail = None
        self._rail_rows = {}
        self._themer = None
        self._system = None
        self._power = None
        self.sw_frames = None
        self.sw_hot = None
        self.sw_wall = None
        self.sw_smart = None
        self.sw_login = None
        self.sw_caffeine = None
        self.sw_hub_btn = None
        self.sw_wifi = None
        self.sw_bt = None
        self._auto_btns = {}
        self._vol_scale = None
        self._vol_mute = None
        self._bright_scale = None
        self._bright_row = None

        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(),
            self._css,
            Gtk.STYLE_PROVIDER_PRIORITY_USER,
        )
        self._apply_css(spo_ui.theme_mode(ROOT))
        self._build()
        self.connect("key-press-event", self._on_key)
        # Gtk.Stack drops set_visible_child before realize/show_all; re-apply on map.
        self.connect("map-event", self._on_map)
        self.show_page(self._page, persist=False)
        self.refresh()
        GLib.timeout_add(1000, self._tick)

    def _build(self):
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        outer.set_margin_top(10)
        outer.set_margin_bottom(10)
        outer.set_margin_start(10)
        outer.set_margin_end(10)
        self.add(outer)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        title = Gtk.Label(label=TITLE)
        title.set_name("title")
        title.set_xalign(0)
        header.pack_start(title, True, True, 0)
        user = Gtk.Label(label=getpass.getuser())
        user.set_name("hub-user")
        user.set_xalign(1)
        user.set_valign(Gtk.Align.CENTER)
        header.pack_end(user, False, False, 0)
        outer.pack_start(header, False, False, 0)

        body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        body.set_margin_top(8)
        outer.pack_start(body, True, True, 0)

        rail_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        rail_col.set_name("hub-rail-col")
        rail_col.set_size_request(128, -1)
        body.pack_start(rail_col, False, False, 0)

        self._rail = Gtk.ListBox()
        self._rail.set_name("hub-rail")
        self._rail.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._rail.set_valign(Gtk.Align.START)
        for key, label in PAGES:
            row = Gtk.ListBoxRow()
            row._spo_page = key  # noqa: SLF001
            text = Gtk.Label(label=label)
            text.set_xalign(0)
            text.set_margin_start(6)
            text.set_margin_end(6)
            text.set_margin_top(3)
            text.set_margin_bottom(3)
            # Hold the bolder face's box so selecting a tab does not reflow the rail.
            bold = text.create_pango_layout(label)
            desc = bold.get_font_description() or text.get_pango_context().get_font_description()
            desc = desc.copy()
            desc.set_weight(Pango.Weight.BOLD)
            bold.set_font_description(desc)
            tw, th = bold.get_pixel_size()
            text.set_size_request(tw, th)
            row.add(text)
            self._rail.add(row)
            self._rail_rows[key] = row
        self._rail.connect("row-selected", self._on_rail_selected)
        rail_col.pack_start(self._rail, True, True, 0)

        sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        rail_col.pack_start(sep, False, False, 1)

        # Session actions — vertical stack with icon + label, left-aligned in the rail.
        power_bar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        power_bar.set_name("hub-power-bar")
        power_bar.set_halign(Gtk.Align.FILL)
        power_bar.set_hexpand(True)
        for label, icon, cmd in (
            ("Lock", "\uf023", ["swaylock", "-f", "-C", str(Path.home() / ".config/swaylock/config")]),
            ("Sleep", "\uf186", [str(SCRIPTS / "suspend.sh")]),
            ("Log out", "\uf2f5", ["swaymsg", "exit"]),
            ("Reboot", "\uf021", [str(SCRIPTS / "poweroff.sh"), "reboot"]),
            ("Power off", "\uf011", [str(SCRIPTS / "poweroff.sh")]),
        ):
            btn = Gtk.Button()
            btn.set_relief(Gtk.ReliefStyle.NONE)
            btn.set_halign(Gtk.Align.FILL)
            btn.set_hexpand(True)
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            ic = Gtk.Label(label=icon)
            ic.get_style_context().add_class("hub-power-icon")
            ic.set_xalign(0)
            txt = Gtk.Label(label=label)
            txt.set_xalign(0)
            txt.set_hexpand(True)
            row.pack_start(ic, False, False, 0)
            row.pack_start(txt, True, True, 0)
            btn.add(row)
            btn.connect("clicked", self._on_power_action, cmd)
            power_bar.pack_start(btn, False, False, 0)
        rail_col.pack_end(power_bar, False, False, 0)

        page_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        page_col.set_hexpand(True)
        body.pack_start(page_col, True, True, 0)

        self._stack = Gtk.Stack()
        self._stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self._stack.set_transition_duration(120)
        self._stack.set_hexpand(True)
        self._stack.set_vexpand(True)
        page_col.pack_start(self._stack, True, True, 0)
        # Only the page that is about to show is built here. The other tabs
        # are realized on first visit, so the window maps with the landing
        # page instead of waiting on every tab.
        self._built_pages: set[str] = set()

    def _page_box(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_valign(Gtk.Align.FILL)
        box.set_vexpand(True)
        return box

    def _scrolled_sheet(self):
        box = self._page_box()
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_hexpand(True)
        scroll.set_vexpand(True)
        box.pack_start(scroll, True, True, 0)
        sheet = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        sheet.set_margin_end(4)
        sheet.set_valign(Gtk.Align.START)
        scroll.add(sheet)
        return box, sheet

    def _card(self, parent, title=None):
        """Dense card. Optional section head only when title is useful grouping."""
        wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        if title:
            head = Gtk.Label(label=title.upper())
            head.get_style_context().add_class("spo-card-head")
            head.set_xalign(0)
            wrap.pack_start(head, False, False, 0)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        card.get_style_context().add_class("spo-card")
        card.get_style_context().add_class("spo-card-dense")
        card._spo_rows = 0  # noqa: SLF001
        wrap.pack_start(card, False, False, 0)
        parent.pack_start(wrap, False, False, 0)
        return card

    def _card_row(self, card, title, desc, control):
        if getattr(card, "_spo_rows", 0) > 0:
            sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
            sep.get_style_context().add_class("spo-row-sep")
            card.pack_start(sep, False, False, 0)
        card._spo_rows = getattr(card, "_spo_rows", 0) + 1  # noqa: SLF001
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        text.set_hexpand(True)
        text.set_valign(Gtk.Align.CENTER)
        lbl = Gtk.Label(label=title)
        lbl.get_style_context().add_class("spo-row-title")
        lbl.set_xalign(0)
        text.pack_start(lbl, False, False, 0)
        if desc:
            sub = Gtk.Label(label=desc)
            sub.get_style_context().add_class("spo-row-desc")
            sub.set_xalign(0)
            sub.set_line_wrap(True)
            text.pack_start(sub, False, False, 0)
        row.pack_start(text, True, True, 0)
        control.set_valign(Gtk.Align.CENTER)
        row.pack_end(control, False, False, 0)
        card.pack_start(row, False, False, 0)
        return control

    def _close_after(self, opener):
        """Run an opener, then close Hub (power-rail style)."""

        def handler(*args):
            opener(*args)
            self.destroy()

        return handler

    def _icon_toggle_card_row(self, card, title, icon, handler, tooltip=None):
        """Full-row icon+label toggle (accent when on) — no separate On/Off chip."""
        if getattr(card, "_spo_rows", 0) > 0:
            sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
            sep.get_style_context().add_class("spo-row-sep")
            card.pack_start(sep, False, False, 0)
        card._spo_rows = getattr(card, "_spo_rows", 0) + 1  # noqa: SLF001
        btn = spo_ui.make_icon_toggle(title, icon, handler, tooltip=tooltip)
        card.pack_start(btn, False, False, 0)
        return btn

    def _icon_action_card_row(self, card, title, icon, handler, css_class=None, tooltip=None):
        """Full-row icon+label action button (Resources / Look)."""
        if getattr(card, "_spo_rows", 0) > 0:
            sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
            sep.get_style_context().add_class("spo-row-sep")
            card.pack_start(sep, False, False, 0)
        card._spo_rows = getattr(card, "_spo_rows", 0) + 1  # noqa: SLF001
        btn = spo_ui.make_icon_button(title, icon, handler, css_class=css_class)
        if tooltip:
            btn.set_tooltip_text(tooltip)
        card.pack_start(btn, False, False, 0)
        return btn

    def _build_look(self):
        # Dense Look: themer in one card, wallpaper as side-by-side icon buttons.
        box, inner = self._scrolled_sheet()
        theme_card = self._card(inner)
        self._themer = spo_hue.ThemerPanel(
            on_applied=self._on_themer_applied,
            show_title=False,
            compact=True,
        )
        theme_card.pack_start(self._themer, False, False, 0)

        walls = self._card(inner)
        walls.set_orientation(Gtk.Orientation.HORIZONTAL)
        walls.set_spacing(6)
        for label, icon, handler, tip in (
            (
                "Laniakea",
                "\uf005",
                self._close_after(lambda *_: spawn("laniakea")),
                "Open Laniakea and draw a wallpaper.",
            ),
            (
                "Waypaper",
                "\uf03e",
                self._close_after(open_wallpaper),
                "Choose the desktop wallpaper.",
            ),
        ):
            btn = spo_ui.make_icon_button(
                label, icon, handler, center=True, tooltip=tip
            )
            walls.pack_start(btn, True, True, 0)

        return box

    def _level_row(self, parent, title, scale, trailing=None):
        """Compact Ryoku-style level: short label + slider (+ optional mute)."""
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        lbl = Gtk.Label(label=title)
        lbl.get_style_context().add_class("spo-level-label")
        lbl.set_xalign(0)
        lbl.set_valign(Gtk.Align.CENTER)
        row.pack_start(lbl, False, False, 0)
        scale.set_hexpand(True)
        scale.set_valign(Gtk.Align.CENTER)
        row.pack_start(scale, True, True, 0)
        if trailing is not None:
            trailing.set_valign(Gtk.Align.CENTER)
            row.pack_start(trailing, False, False, 0)
        parent.pack_start(row, False, False, 0)
        return row

    def _build_controls(self):
        # Landing: radios first, then levels, then former Desktop toggles.
        box, sheet = self._scrolled_sheet()

        tiles = self._card(sheet)
        tiles.set_orientation(Gtk.Orientation.HORIZONTAL)
        tiles.set_spacing(6)
        tiles.set_homogeneous(True)
        self.sw_wifi = spo_ui.make_icon_toggle(
            "Wi-Fi", "\uf1eb", self._on_wifi, center=True,
            tooltip="Turn the wireless radio on or off.",
        )
        self.sw_bt = spo_ui.make_icon_toggle(
            "Bluetooth", "\uf293", self._on_bluetooth, center=True,
            tooltip="Turn Bluetooth on or off.",
        )
        self.sw_caffeine = spo_ui.make_icon_toggle(
            "Caffeine", "\uf0f4", self._on_caffeine, center=True,
            tooltip="Keep the screen awake. Idle lock and sleep stay off while this is on.",
        )
        for btn in (self.sw_wifi, self.sw_bt, self.sw_caffeine):
            btn.set_hexpand(True)
            btn.set_halign(Gtk.Align.FILL)
            tiles.pack_start(btn, True, True, 0)

        levels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        levels.get_style_context().add_class("spo-card")
        levels.get_style_context().add_class("spo-card-dense")
        sheet.pack_start(levels, False, False, 0)

        self._vol_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 150, 1)
        self._vol_scale.set_draw_value(True)
        self._vol_scale.set_value_pos(Gtk.PositionType.RIGHT)
        self._vol_scale.set_size_request(-1, 28)
        self._vol_scale.connect("value-changed", self._on_volume)
        self._vol_scale.set_tooltip_text("Set the speaker volume.")
        self._vol_mute = Gtk.ToggleButton.new_with_label("Mute")
        self._vol_mute.get_style_context().add_class("spo-mute")
        self._vol_mute.set_tooltip_text("Mute or unmute the speakers.")
        self._vol_mute.connect("toggled", self._on_volume_mute)
        self._level_row(levels, "Volume", self._vol_scale, trailing=self._vol_mute)

        self._bright_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 1, 100, 1)
        self._bright_scale.set_draw_value(True)
        self._bright_scale.set_value_pos(Gtk.PositionType.RIGHT)
        self._bright_scale.set_size_request(-1, 28)
        self._bright_scale.connect("value-changed", self._on_brightness)
        self._bright_scale.set_tooltip_text("Set the screen brightness.")
        self._bright_row = self._level_row(levels, "Brightness", self._bright_scale)

        desk = self._card(sheet)
        self.sw_frames = self._icon_toggle_card_row(
            desk, "Rounded corners and gaps", "\uf2d2", self._on_frames,
            tooltip="Round the window corners and keep a gap around windows.",
        )
        self.sw_hot = self._icon_toggle_card_row(
            desk, "Overview hot corner", "\uf00a", self._on_hot_corner,
            tooltip="Move the pointer to the top-left corner to open the overview.",
        )
        if wall_lab_available():
            self.sw_wall = self._icon_toggle_card_row(
                desk, "Wall (2D grid + zoom)", "\uf009", self._on_wall_mode,
                tooltip="Show workspaces as a 2D grid you can zoom.",
            )
        self.sw_smart = self._icon_toggle_card_row(
            desk, "Smart Brightness", "\uf185", self._on_smart,
            tooltip="Fullscreen video raises the backlight to maximum,\nthen your level returns when the video ends.",
        )
        self.sw_hub_btn = self._icon_toggle_card_row(
            desk, "Hub button on topbar", "\uf0c9", self._on_hub_button,
            tooltip="Show or hide the Hub button on the top bar.",
        )

        actions = self._card(sheet)
        self._icon_action_card_row(
            actions,
            "Reload shell",
            "\uf021",
            reload_shell,
            tooltip="Reload Swirl so config and theme changes take effect. Same as Mod+Shift+c.",
        )
        self._icon_action_card_row(
            actions,
            "Update (sudo sweetpotatos-update)",
            "\uf021",
            self._close_after(open_updates),
            css_class="spo-update",
            tooltip="Run the SweetPotatOs update in a terminal.",
        )
        return box

    def _build_system(self):
        box = self._page_box()
        self._system = spo_system.SystemPanel(
            on_displays=self._close_after(lambda *_: run_script("nwg-displays.sh")),
            on_sound_adv=self._close_after(lambda *_: spawn("pavucontrol")),
            on_wifi_adv=self._close_after(lambda *_: spawn("networkmanager_dmenu")),
            on_bt_adv=self._close_after(lambda *_: spawn("blueman-manager")),
        )
        # The Wi-Fi row of tabs is wider than the window Hub opened with.
        # Hold that request so the frame and the tabs stay the size they opened at.
        hold = _HoldSize()
        hold.add(self._system)
        box.pack_start(hold, True, True, 0)
        return box

    def _build_power(self):
        box = self._page_box()
        self._power = spo_power.PowerPanel()
        box.pack_start(self._power, True, True, 0)
        return box

    def _build_keybinds(self):
        box = self._page_box()
        box.pack_start(spo_cheat.CheatsheetPanel(show_close_hint=False), True, True, 0)
        return box

    def _build_help(self):
        box, sheet = self._scrolled_sheet()
        maint = self._card(sheet)
        self._icon_action_card_row(
            maint, "Install software (Shelly)", "\uf1b2", self._close_after(open_shelly),
            tooltip="Open Shelly to install or remove software.",
        )
        self._icon_action_card_row(
            maint,
            "Customize",
            "\uf040",
            self._close_after(open_user_config),
            tooltip="Changes survive updates; later binds win over defaults.",
        )
        self._icon_action_card_row(
            maint,
            "Pruning (sweetpotatos-pruning)",
            "\uf1bb",
            self._close_after(lambda *_a: open_pruning(self)),
            tooltip="Resets shipped desktop config after experiments go wrong.\nOnly keeps your customizations made in config.d/user and kanshi.",
        )

        auto_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        auto_lbl = Gtk.Label(label="Background auto updates")
        auto_lbl.get_style_context().add_class("spo-row-title")
        auto_lbl.get_style_context().add_class("spo-accent")
        auto_lbl.set_xalign(0)
        auto_wrap.pack_start(auto_lbl, False, False, 0)
        auto = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        auto.get_style_context().add_class("spo-card")
        auto.get_style_context().add_class("spo-card-dense")
        auto.set_homogeneous(True)
        auto_wrap.pack_start(auto, False, False, 0)
        sheet.pack_start(auto_wrap, False, False, 0)
        group = None
        for key, label in (("daily", "Daily"), ("weekly", "Weekly"), ("off", "Off")):
            btn = Gtk.RadioButton.new_with_label_from_widget(group, label)
            if group is None:
                group = btn
            btn.set_mode(False)
            btn.set_relief(Gtk.ReliefStyle.NONE)
            btn.set_hexpand(True)
            btn.set_halign(Gtk.Align.FILL)
            child = btn.get_child()
            if child is not None:
                child.set_halign(Gtk.Align.CENTER)
                child.set_hexpand(True)
            btn.get_style_context().add_class("spo-seg")
            btn.connect("toggled", self._on_auto_update, key)
            btn.set_tooltip_text({
                "daily": "Check for updates every day.",
                "weekly": "Check for updates once a week.",
                "off": "Turn off background updates.",
            }[key])
            auto.pack_start(btn, True, True, 0)
            self._auto_btns[key] = btn
        # The first radio lights up as soon as it exists. Mark the saved
        # choice now, before the page is shown, so Daily does not sit there
        # until the next one-second refresh.
        self._set_auto_update(auto_update_mode())

        proj_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        proj_lbl = Gtk.Label(label="Projects")
        proj_lbl.get_style_context().add_class("spo-row-title")
        proj_lbl.get_style_context().add_class("spo-accent")
        proj_lbl.set_xalign(0)
        proj_wrap.pack_start(proj_lbl, False, False, 0)
        proj = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        proj.get_style_context().add_class("spo-card")
        proj.get_style_context().add_class("spo-card-dense")
        proj._spo_rows = 0  # noqa: SLF001
        proj_wrap.pack_start(proj, False, False, 0)
        sheet.pack_start(proj_wrap, False, False, 0)
        self._icon_action_card_row(
            proj,
            "Spore (Mod+r)",
            "\uf001",
            self._close_after(open_spore),
            tooltip="Sweetpotatos CLI web radio and local music player.",
        )
        self._icon_action_card_row(
            proj,
            "tuber (Mod+t)",
            "\uf019",
            self._close_after(open_tuber),
            tooltip="Sweetpotatos CLI bittorrent client.",
        )
        self._icon_action_card_row(
            proj,
            "peel",
            "\uf02d",
            self._close_after(open_peel),
            tooltip="Light terminal reader and viewer for documents and images.",
        )
        self._icon_action_card_row(
            proj, "Website", "\uf0ac", self._close_after(open_website),
            tooltip="Open the SweetPotatOs website.",
        )
        return box

    def _button(self, label, handler):
        button = Gtk.Button.new_with_label(label)
        button.set_hexpand(False)
        button.set_halign(Gtk.Align.START)
        button.set_size_request(104, -1)
        button.connect("clicked", handler)
        return button

    def _button_grid(self, parent, items, columns=2):
        grid = Gtk.Grid()
        grid.set_halign(Gtk.Align.START)
        grid.set_column_homogeneous(True)
        grid.set_column_spacing(6)
        grid.set_row_spacing(4)
        grid.set_hexpand(True)
        for index, (label, handler) in enumerate(items):
            grid.attach(
                self._button(label, handler),
                index % columns,
                index // columns,
                1,
                1,
            )
        parent.pack_start(grid, False, False, 0)
        return grid

    def _switch_row(self, parent, label, handler):
        row = Gtk.Box(spacing=8)
        text = Gtk.Label(label=label)
        text.set_xalign(0)
        text.set_hexpand(True)
        switch = spo_ui.make_on_off_toggle(handler)
        row.pack_start(text, True, True, 0)
        row.pack_start(switch, False, False, 0)
        parent.pack_start(row, False, False, 0)
        return switch

    def _ensure_page(self, key: str) -> None:
        if key in self._built_pages:
            return
        builder = {
            "controls": self._build_controls,
            "look": self._build_look,
            "system": self._build_system,
            "keybinds": self._build_keybinds,
            "help": self._build_help,
        }.get(key)
        if builder is None:
            return
        page = builder()
        self._stack.add_named(page, key)
        # The window is already shown. A child added after that stays hidden,
        # and the stack will not leave Controls for a hidden page.
        page.show_all()
        self._built_pages.add(key)

    def show_page(self, key: str, persist: bool = True):
        key = normalize_page(key)
        self._page = key
        self._ensure_page(key)
        self._stack.set_visible_child_name(key)
        row = self._rail_rows.get(key)
        if row is not None and self._rail.get_selected_row() is not row:
            self._setting = True
            try:
                self._rail.select_row(row)
            finally:
                self._setting = False
        if key == "controls":
            self._refresh_controls()
        if key == "system" and self._system is not None:
            self._system.refresh_active()
        if key == "power" and self._power is not None:
            self._power.refresh()
        # persist kept for API compat; open always defaults to Controls now.

    def _on_rail_selected(self, _listbox, row):
        if self._setting or row is None:
            return
        key = getattr(row, "_spo_page", None)
        if key and key != self._page:
            # Build the page after this signal returns. Building it here
            # cancels the click and the rail falls back to Controls.
            GLib.idle_add(self._open_page, key)

    def _open_page(self, key: str) -> bool:
        if key != self._page:
            self.show_page(key)
        return False

    def _on_power_action(self, _btn, cmd):
        self.destroy()
        subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )

    def _on_map(self, _widget, _event):
        # Re-apply after realize/show_all so stack content matches the rail.
        self.show_page(self._page, persist=False)
        return False

    def _on_themer_applied(self, mode: str) -> None:
        self._apply_css(mode)
        self.refresh()

    def _on_key(self, _widget, event):
        if event.keyval == Gdk.KEY_Escape:
            self.destroy()
            return True
        return False

    def do_draw(self, cr):
        spo_ui.paint_window_bg(
            cr,
            self._bg,
            self.get_allocated_width(),
            self.get_allocated_height(),
        )
        child = self.get_child()
        if child is not None:
            self.propagate_draw(child, cr)
        titlebar = self.get_titlebar()
        if titlebar is not None:
            self.propagate_draw(titlebar, cr)
        return False

    def _apply_css(self, mode):
        accent = spo_ui.accent_hex(ROOT)
        highlight = spo_ui.highlight_hex(ROOT)
        on_highlight = spo_ui.on_highlight_hex(ROOT)
        on_accent = spo_ui.on_accent_hex(ROOT)
        p = spo_ui.palette(mode, accent, highlight, on_highlight, on_accent)
        self._bg = tuple(int(p["bg"][i : i + 2], 16) / 255 for i in (0, 2, 4))
        if self._themer is not None:
            self._themer.set_ring_color(p["fg"])
        self._css.load_from_data(
            spo_ui.panel_css(mode, accent, highlight, on_highlight, on_accent)
        )
        self.queue_draw()

    def _set_switch(self, switch, active):
        if switch is None:
            return
        self._setting = True
        try:
            spo_ui.set_on_off_active(switch, active)
        finally:
            self._setting = False

    def refresh(self):
        self._set_switch(self.sw_frames, frames_on())
        self._set_switch(self.sw_hot, hot_corner_on())
        if self.sw_wall is not None:
            self._set_switch(self.sw_wall, wall_mode_on())
        self._set_switch(self.sw_smart, smart_on())
        self._set_switch(self.sw_caffeine, spo_power.caffeine_on())
        self._set_switch(self.sw_hub_btn, not NO_HUB_BUTTON.exists())
        self._set_auto_update(auto_update_mode())
        self._apply_css(spo_ui.theme_mode(ROOT))

    def _refresh_controls(self):
        if self._vol_scale is None:
            return

        def probe():
            vol = 0
            muted = False
            if shutil.which("pactl"):
                _, out_vol, _ = _run_cmd(
                    ["pactl", "get-sink-volume", "@DEFAULT_SINK@"], timeout=3
                )
                m = re.search(r"(\d+)%", out_vol)
                vol = int(m.group(1)) if m else 0
                _, out_mute, _ = _run_cmd(
                    ["pactl", "get-sink-mute", "@DEFAULT_SINK@"], timeout=3
                )
                muted = "yes" in out_mute.lower()

            bright = None
            if shutil.which("brightnessctl"):
                rc, out, _ = _run_cmd(["brightnessctl", "-m"], timeout=3)
                if rc == 0 and out.strip():
                    parts = out.strip().split(",")
                    if len(parts) >= 4:
                        bright = int(parts[3].rstrip("%") or "0")

            wifi = None
            if shutil.which("nmcli"):
                _, radio, _ = _run_cmd(["nmcli", "radio", "wifi"], timeout=3)
                wifi = radio.strip().lower() == "enabled"

            bt = False
            if shutil.which("bluetoothctl") and spo_system.bluetooth_service_active():
                rc, show, _ = _run_cmd(["bluetoothctl", "show"], timeout=3)
                bt = rc == 0 and "Powered: yes" in show

            return vol, muted, bright, wifi, bt

        def done(data):
            vol, muted, bright, wifi, bt = data
            self._setting = True
            try:
                if self._vol_scale is not None:
                    self._vol_scale.set_value(min(150, max(0, vol)))
                if self._vol_mute is not None:
                    self._vol_mute.set_active(muted)
                if self._bright_scale is not None:
                    if bright is None:
                        self._bright_scale.set_sensitive(False)
                    else:
                        self._bright_scale.set_sensitive(True)
                        self._bright_scale.set_value(min(100, max(1, bright)))
                if wifi is not None and self.sw_wifi is not None:
                    self.sw_wifi.set_active(wifi)
                if bt is not None and self.sw_bt is not None:
                    self.sw_bt.set_active(bt)
            finally:
                self._setting = False

        _bg_cmd(probe, done)

    def _tick(self):
        if self.get_realized():
            self.refresh()
            return True
        return False

    def _on_volume(self, scale):
        if self._setting:
            return
        val = int(round(scale.get_value()))
        _bg_cmd(
            lambda: _run_cmd(
                ["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{val}%"], timeout=3
            )
        )

    def _on_volume_mute(self, btn):
        if self._setting:
            return
        val = "1" if btn.get_active() else "0"
        _bg_cmd(
            lambda: _run_cmd(
                ["pactl", "set-sink-mute", "@DEFAULT_SINK@", val], timeout=3
            )
        )

    def _on_brightness(self, scale):
        if self._setting:
            return
        val = int(round(scale.get_value()))
        _bg_cmd(lambda: _run_cmd(["brightnessctl", "set", f"{val}%"], timeout=3))

    def _on_wifi(self, switch, _pspec):
        if self._setting:
            return
        state = "on" if switch.get_active() else "off"
        _bg_cmd(
            lambda: _run_cmd(["nmcli", "radio", "wifi", state], timeout=6),
            lambda _: self._refresh_controls(),
        )

    def _on_bluetooth(self, switch, _pspec):
        if self._setting:
            return
        state = "on" if switch.get_active() else "off"

        def work():
            # bluetooth.service is masked by default so dbus cannot start it.
            if state == "on":
                _run_cmd(["systemctl", "unmask", "bluetooth.service"], timeout=20)
                _run_cmd(["systemctl", "enable", "--now", "bluetooth.service"], timeout=20)
                if shutil.which("rfkill"):
                    _run_cmd(["rfkill", "unblock", "bluetooth"], timeout=3)
                return _run_cmd(["bluetoothctl", "power", "on"], timeout=8)
            _run_cmd(["bluetoothctl", "power", "off"], timeout=6)
            _run_cmd(["systemctl", "disable", "--now", "bluetooth.service"], timeout=20)
            return _run_cmd(["systemctl", "mask", "bluetooth.service"], timeout=20)

        _bg_cmd(work, lambda _: self._refresh_controls())

    def _on_frames(self, switch, _pspec):
        if self._setting:
            return
        run_script("frame.sh", "on" if switch.get_active() else "off")
        # frame.sh writes the state file immediately; reload corners without
        # waiting for the one-second refresh.
        GLib.timeout_add(200, self._refresh_frame_corners)

    def _refresh_frame_corners(self):
        if self.get_realized():
            self._apply_css(spo_ui.theme_mode(ROOT))
        return False

    def _on_hot_corner(self, switch, _pspec):
        if self._setting:
            return
        run_script("hot-corner.sh", "on" if switch.get_active() else "off")

    def _on_hub_button(self, switch, _pspec):
        if self._setting:
            return
        if switch.get_active():
            NO_HUB_BUTTON.unlink(missing_ok=True)
        else:
            NO_HUB_BUTTON.parent.mkdir(parents=True, exist_ok=True)
            NO_HUB_BUTTON.touch()
        subprocess.Popen(
            ["swaymsg", "reload"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def _set_auto_update(self, mode: str):
        btn = self._auto_btns.get(mode)
        if btn is None:
            return
        self._setting = True
        try:
            btn.set_active(True)
        finally:
            self._setting = False

    def _on_auto_update(self, btn, mode):
        if self._setting or not btn.get_active():
            return
        helper = shutil.which("sweetpotatos-auto-update") or "/usr/local/bin/sweetpotatos-auto-update"
        if not os.path.isfile(helper):
            self._set_auto_update(auto_update_mode())
            return
        runner = ["pkexec", helper, "set", mode] if shutil.which("pkexec") else ["sudo", helper, "set", mode]
        rc = subprocess.run(runner, check=False).returncode
        if rc != 0:
            self._set_auto_update(auto_update_mode())

    def _on_caffeine(self, switch, _pspec):
        if self._setting:
            return
        run_script("caffeine.sh", "on" if switch.get_active() else "off")

    def _on_wall_mode(self, switch, _pspec):
        if self._setting:
            return
        run_script("wall-mode.sh", "on" if switch.get_active() else "off")

    def _on_smart(self, switch, _pspec):
        if self._setting:
            return
        run_script("smart-brightness.sh", "on" if switch.get_active() else "off")

    def _on_open_at_login(self, switch, _pspec):
        if self._setting:
            return
        set_open_at_login(switch.get_active())


def main(argv: list[str] | None = None):
    page = parse_page_arg(list(argv if argv is not None else sys.argv[1:]))
    win = Settings(initial_page=page)
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"settings: {exc}", file=sys.stderr)
        subprocess.run(
            [
                "notify-send",
                "-a",
                "SweetPotatOs",
                TITLE,
                "The settings window could not open.",
            ],
            check=False,
        )
        sys.exit(1)
