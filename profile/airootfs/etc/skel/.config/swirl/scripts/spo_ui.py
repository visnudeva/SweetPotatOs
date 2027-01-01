"""Shared SweetPotatOs panel look — Settings, themer, keybinds.

Matches frame.sh chrome: 8px radius, 2px-feel borders, accent switch.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Callable

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

RADIUS = 8


def window_radius() -> int:
    """Window corners follow ~/.config/sweetpotatos/frame. Missing means on."""
    frame = Path(os.environ.get("SPO_CONFIG_ROOT", Path.home() / ".config")) / "sweetpotatos" / "frame"
    try:
        if frame.is_file() and frame.read_text().strip() == "off":
            return 0
    except OSError:
        pass
    return RADIUS
ACCENT_DEFAULT = "a73b50"
HIGHLIGHT_DEFAULT = "f79b29"
ON_HIGHLIGHT_DEFAULT = "1d1f21"


def _icon_label_row(icon: str, label: str, *, center: bool = False) -> Gtk.Box:
    """Power-rail style: Nerd Font glyph + text. Left-aligned unless center."""
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    ic = Gtk.Label(label=icon)
    ic.get_style_context().add_class("hub-power-icon")
    txt = Gtk.Label(label=label)
    row.pack_start(ic, False, False, 0)
    if center:
        row.set_halign(Gtk.Align.CENTER)
        row.set_hexpand(True)
        row.pack_start(txt, False, False, 0)
    else:
        ic.set_xalign(0)
        txt.set_xalign(0)
        txt.set_hexpand(True)
        row.pack_start(txt, True, True, 0)
    return row


def make_on_off_toggle(
    handler: Callable | None = None,
) -> Gtk.ToggleButton:
    """Accent On/Off button used instead of Gtk.Switch in Hub panels."""
    btn = Gtk.ToggleButton.new_with_label("Off")
    btn.get_style_context().add_class("spo-toggle")
    btn.set_valign(Gtk.Align.CENTER)

    def _sync_label(button, *_args):
        button.set_label("On" if button.get_active() else "Off")

    btn.connect("notify::active", _sync_label)
    if handler is not None:
        btn.connect("notify::active", handler)
    return btn


def make_icon_toggle(
    label: str,
    icon: str,
    handler: Callable | None = None,
    *,
    center: bool = False,
    tooltip: str | None = None,
) -> Gtk.ToggleButton:
    """Icon + label toggle; accent fill when on (power-rail layout)."""
    btn = Gtk.ToggleButton()
    btn.get_style_context().add_class("spo-toggle")
    btn.get_style_context().add_class("spo-icon-toggle")
    btn.set_relief(Gtk.ReliefStyle.NONE)
    btn.set_halign(Gtk.Align.FILL)
    btn.set_hexpand(True)
    btn.add(_icon_label_row(icon, label, center=center))
    if tooltip:
        btn.set_tooltip_text(tooltip)
    if handler is not None:
        btn.connect("notify::active", handler)
    return btn


def make_icon_button(
    label: str,
    icon: str,
    handler: Callable | None = None,
    *,
    css_class: str | None = None,
    center: bool = False,
    tooltip: str | None = None,
) -> Gtk.Button:
    """Icon + label action button (Look / Resources rows)."""
    btn = Gtk.Button()
    btn.get_style_context().add_class("spo-icon-btn")
    if css_class:
        btn.get_style_context().add_class(css_class)
    btn.set_relief(Gtk.ReliefStyle.NONE)
    btn.set_halign(Gtk.Align.FILL)
    btn.set_hexpand(True)
    btn.add(_icon_label_row(icon, label, center=center))
    if tooltip:
        btn.set_tooltip_text(tooltip)
    if handler is not None:
        btn.connect("clicked", handler)
    return btn


def set_on_off_active(btn: Gtk.ToggleButton | None, active: bool) -> None:
    if btn is None:
        return
    btn.set_active(active)
    ctx = btn.get_style_context()
    if ctx.has_class("spo-toggle") and not ctx.has_class("spo-icon-toggle"):
        btn.set_label("On" if active else "Off")


def read_fields(path: Path) -> dict[str, str]:
    fields: dict[str, str] = {}
    if path.is_file():
        for line in path.read_text().splitlines():
            if "=" in line:
                key, val = line.split("=", 1)
                fields[key.strip()] = val.strip()
    return fields


def split_theme_id(ident: str) -> tuple[str, str | None]:
    """Theme id and the side it pins, if any. Mirrors resolve_id in theme.sh."""
    if ident == "melon":
        return "sweet-potato", "light"
    if ident == "cyberpunk":
        return "sweet-potato", None
    for side in ("dark", "light"):
        if ident.endswith(f"-{side}"):
            return ident[: -len(side) - 1], side
    return ident, None


def saved_theme(fields: dict[str, str]) -> tuple[str, str]:
    """(id, mode) from a theme or hues file written by theme.sh."""
    ident, pinned = split_theme_id(fields.get("id") or "sweet-potato")
    mode = fields.get("mode", "")
    if mode in ("dark", "light"):
        return ident, mode
    # Files saved before mode= existed: these two themes were light only.
    if pinned:
        return ident, pinned
    return ident, "light" if ident in ("dragon-fruit", "blueberry") else "dark"


def theme_mode(root: Path) -> str:
    return saved_theme(read_fields(root / "sweetpotatos" / "theme"))[1]


def _active_hex(root: Path, key: str, default: str) -> str:
    active = root / "sweetpotatos" / "active.sh"
    if active.is_file():
        for line in active.read_text().splitlines():
            if line.startswith(f"{key}="):
                val = line.split("=", 1)[1].strip().strip("'\"")
                if len(val) == 6:
                    return val
    return default


def accent_hex(root: Path) -> str:
    return _active_hex(root, "SPO_ACCENT", ACCENT_DEFAULT)


def highlight_hex(root: Path) -> str:
    mode = theme_mode(root)
    default = "c45a1a" if mode == "light" else HIGHLIGHT_DEFAULT
    return _active_hex(root, "SPO_HIGHLIGHT", default)


def on_highlight_hex(root: Path) -> str:
    mode = theme_mode(root)
    default = "f4f1ec" if mode == "light" else ON_HIGHLIGHT_DEFAULT
    return _active_hex(root, "SPO_ON_HIGHLIGHT", default)


def on_accent_hex(root: Path) -> str:
    return _active_hex(root, "SPO_ON_ACCENT", "ffffff")


def darken_hex(hex_color: str, factor: float = 0.88) -> str:
    """Slightly deepen a fill so a solid button matches orange text weight."""
    hex_color = hex_color.lstrip("#")
    parts = []
    for i in (0, 2, 4):
        channel = int(hex_color[i : i + 2], 16)
        parts.append(f"{max(0, min(255, round(channel * factor))):02x}")
    return "".join(parts)


def palette(
    mode: str,
    accent: str | None = None,
    highlight: str | None = None,
    on_highlight: str | None = None,
    on_accent: str | None = None,
) -> dict[str, str]:
    accent = (accent or ACCENT_DEFAULT).lstrip("#")
    on_accent = (on_accent or "ffffff").lstrip("#")
    if mode == "light":
        highlight = (highlight or "c45a1a").lstrip("#")
        on_highlight = (on_highlight or "f4f1ec").lstrip("#")
        return {
            "bg": "f4f1ec",
            "fg": "241e20",
            "raised": "e8e2d8",
            "hover": "e0d9cf",
            "border": "d4cdc2",
            "muted": "6e6760",
            "accent": accent,
            "on_accent": on_accent,
            "highlight": highlight,
            "on_highlight": on_highlight,
            "highlight_fill": darken_hex(highlight, 0.9),
        }
    highlight = (highlight or HIGHLIGHT_DEFAULT).lstrip("#")
    on_highlight = (on_highlight or ON_HIGHLIGHT_DEFAULT).lstrip("#")
    return {
        "bg": "1d1f21",
        "fg": "f5e6e8",
        "raised": "222426",
        "hover": "2c3032",
        "border": "2e3234",
        "muted": "aaaaaa",
        "accent": accent,
        "on_accent": on_accent,
        "highlight": highlight,
        "on_highlight": on_highlight,
        # Solid fills read lighter than the same hex as text — deepen a touch.
        "highlight_fill": darken_hex(highlight, 0.88),
    }


def panel_css(
    mode: str,
    accent: str | None = None,
    highlight: str | None = None,
    on_highlight: str | None = None,
    on_accent: str | None = None,
) -> bytes:
    """GTK CSS for floating SPO panels (Settings / themer / keybinds)."""
    p = palette(mode, accent, highlight, on_highlight, on_accent)
    # Charcoal panel ink on the orange Update fill (surface in dark, body text in light).
    charcoal = p["fg"] if mode == "light" else p["bg"]
    r = RADIUS
    wr = window_radius()
    return f"""
            window, decoration.background, .background {{
              background-color: #{p['bg']};
              color: #{p['fg']};
              border-radius: {wr}px;
            }}
            label {{ color: #{p['fg']}; }}
            tooltip {{
              background-color: #{p['raised']};
              border: 1px solid #{p['accent']};
              border-radius: {wr}px;
            }}
            tooltip label {{
              color: #{p['fg']};
              padding: 4px 6px;
            }}
            /* Type scale: title 13pt, row 10pt, hint 8.5pt. */
            #title {{
              color: #{p['fg']};
              font-weight: bold;
              font-size: 13pt;
            }}
            #hub-user {{
              color: #{p['muted']};
              font-size: 8.5pt;
            }}
            #section {{
              color: #{p['highlight']};
              font-weight: bold;
              font-size: 10pt;
              margin-top: 2px;
            }}
            #muted {{
              color: #{p['muted']};
              font-size: 8.5pt;
            }}
            #bind-key {{
              color: #{p['accent']};
              font-family: monospace;
              font-weight: bold;
            }}
            #bind-desc {{ color: #{p['fg']}; }}
            button {{
              background-image: none;
              background-color: #{p['raised']};
              color: #{p['fg']};
              border: 1px solid #{p['border']};
              border-radius: {r}px;
              padding: 3px 8px;
              min-height: 26px;
            }}
            button:hover {{
              background-image: none;
              background-color: #{p['hover']};
              color: #{p['fg']};
              border-color: #{p['accent']};
            }}
            button.suggested-action {{
              background-image: none;
              background-color: #{p['accent']};
              color: #ffffff;
              border-color: #{p['accent']};
            }}
            button.suggested-action:hover {{
              background-image: none;
              background-color: #{p['hover']};
              color: #{p['fg']};
            }}
            button.spo-update {{
              background-image: none;
              background-color: #{p['highlight_fill']};
              color: #{charcoal};
              border-color: #{p['highlight']};
              box-shadow: none;
              text-shadow: none;
              -gtk-icon-shadow: none;
            }}
            button.spo-update label {{
              color: #{charcoal};
              text-shadow: none;
            }}
            button.spo-update:hover {{
              background-image: none;
              background-color: #{p['highlight']};
              color: #{charcoal};
              border-color: #{p['highlight']};
              box-shadow: none;
              text-shadow: none;
              -gtk-icon-shadow: none;
            }}
            button.spo-update:hover label {{
              color: #{charcoal};
              text-shadow: none;
            }}
            switch {{
              background-color: #{p['raised']};
              border-color: #{p['border']};
              border-radius: {r}px;
              min-width: 40px;
              min-height: 22px;
            }}
            switch:checked {{
              background-color: #{p['accent']};
              border-color: #{p['accent']};
            }}
            switch slider {{
              border-radius: {max(2, r - 2)}px;
              min-width: 18px;
              min-height: 18px;
            }}
            /* Dark/Light mode selector — accent track in both positions;
               leave the knob alone so it matches the other (grey) switches. */
            switch.spo-mode,
            switch.spo-mode:checked {{
              background-color: #{p['accent']};
              border-color: #{p['accent']};
            }}
            stackswitcher button {{
              min-height: 24px;
              padding: 2px 8px;
            }}
            scrolledwindow {{
              border: none;
              background-color: #{p['bg']};
            }}
            scrollbar slider {{
              background-color: #{p['border']};
              border-radius: {r}px;
              min-width: 8px;
            }}
            scale {{
              min-height: 28px;
            }}
            scale trough {{
              background-color: #{p['raised']};
              border-radius: {r}px;
              min-height: 6px;
            }}
            scale highlight {{
              background-color: #{p['accent']};
              border-radius: {r}px;
            }}
            radiobutton {{ color: #{p['fg']}; }}
            /* gtk.css is read once at launch; follow the theme applied since. */
            radio {{
              background-image: none;
              background-color: #{p['bg']};
              border-color: #{p['muted']};
            }}
            radio:checked {{
              background-image: none;
              background-color: #{p['accent']};
              border-color: #{p['accent']};
              color: #{p['on_accent']};
            }}
            list {{
              background-color: #{p['bg']};
              border: none;
            }}
            list row {{
              background-color: transparent;
              border-radius: {r}px;
              padding: 1px;
              margin: 0;
              min-height: 26px;
            }}
            list row:hover {{
              background-color: #{p['hover']};
            }}
            list row:selected {{
              background-color: #{p['raised']};
              border: 1px solid #{p['accent']};
            }}
            list row:selected label {{
              color: #{p['fg']};
              font-weight: bold;
            }}
            #hub-rail {{
              background-color: #{p['bg']};
              border: none;
            }}
            /* Selected rows are bold and draw an accent border. The border
               is what adds height, so keep 1px on every row and the tabs
               below stay put when the weight changes. */
            #hub-rail row {{
              border: 1px solid transparent;
            }}
            #hub-rail row:selected {{
              background-color: #{p['raised']};
              border: 1px solid #{p['accent']};
            }}
            #hub-rail-col {{
              border-right: 1px solid #{p['border']};
              padding-right: 10px;
              margin-right: 4px;
            }}
            #hub-power-bar button {{
              background-color: transparent;
              border: 1px solid transparent;
              padding: 3px 6px;
              min-height: 26px;
              min-width: 0;
            }}
            #hub-power-bar .hub-power-icon,
            button.spo-icon-toggle .hub-power-icon,
            button.spo-icon-btn .hub-power-icon {{
              font-family: "Symbols Nerd Font Mono", sans-serif;
              font-size: 11pt;
              min-width: 1.2em;
            }}
            #hub-power-bar button:hover {{
              background-color: #{p['hover']};
              border-color: #{p['border']};
            }}
            /* Power-rail style chrome: quiet when idle, accent when toggled on. */
            button.spo-icon-toggle,
            button.spo-icon-btn {{
              background-color: transparent;
              border: 1px solid transparent;
              border-radius: {r}px;
              padding: 5px 8px;
              min-height: 28px;
              min-width: 0;
            }}
            button.spo-icon-toggle:hover,
            button.spo-icon-btn:hover {{
              background-color: #{p['hover']};
              border-color: #{p['border']};
            }}
            button.spo-icon-btn.spo-update {{
              background-color: #{p['highlight_fill']};
              border-color: #{p['highlight']};
              color: #{p['on_highlight']};
            }}
            button.spo-icon-btn.spo-update label {{
              color: #{p['on_highlight']};
            }}
            button.spo-icon-btn.spo-update:hover {{
              background-color: #{p['highlight']};
              border-color: #{p['highlight']};
            }}
            /* System sub-tabs — same accent segments as Auto updates. */
            #hub-system-switcher {{
              background-color: transparent;
            }}
            #hub-system-switcher > button,
            #hub-system-switcher > radiobutton {{
              background-image: none;
              background-color: #{p['raised']};
              color: #{p['fg']};
              border: 1px solid #{p['border']};
              border-radius: {r}px;
              border-right-width: 1px;
              box-shadow: none;
              margin: 0;
              min-height: 28px;
              min-width: 0;
              padding: 2px 2px;
              font-weight: bold;
              font-size: 8.5pt;
            }}
            #hub-system-switcher > button label,
            #hub-system-switcher > radiobutton label {{
              font-size: 8.5pt;
            }}
            #hub-system-switcher > button:first-child,
            #hub-system-switcher > radiobutton:first-child,
            #hub-system-switcher > button:last-child,
            #hub-system-switcher > radiobutton:last-child {{
              border-radius: {r}px;
              margin: 0;
            }}
            #hub-system-switcher > button:hover,
            #hub-system-switcher > radiobutton:hover {{
              background-image: none;
              background-color: #{p['hover']};
              border-color: #{p['accent']};
            }}
            #hub-system-switcher > button:checked,
            #hub-system-switcher > radiobutton:checked {{
              background-image: none;
              background-color: #{p['accent']};
              border-color: #{p['accent']};
              color: #{p['on_accent']};
            }}
            #hub-system-switcher > button:checked label,
            #hub-system-switcher > radiobutton:checked label {{
              color: #{p['on_accent']};
            }}
            .spo-card {{
              background-color: #{p['raised']};
              border: 1px solid #{p['border']};
              border-radius: {r}px;
              padding: 6px 8px;
            }}
            .spo-card.spo-card-dense {{
              padding: 6px 8px;
            }}
            .spo-card-head {{
              color: #{p['highlight']};
              font-weight: bold;
              font-size: 8.5pt;
              letter-spacing: 0.6px;
              margin-bottom: 0;
            }}
            .spo-row-title {{
              color: #{p['fg']};
              font-weight: bold;
              font-size: 10pt;
            }}
            .spo-row-title.spo-accent {{
              color: #{p['accent']};
            }}
            .spo-row-desc {{
              color: #{p['muted']};
              font-size: 8.5pt;
            }}
            .spo-row-sep {{
              background-color: #{p['border']};
              min-height: 1px;
              margin: 2px 0;
            }}
            .spo-level-label {{
              color: #{p['fg']};
              font-weight: bold;
              font-size: 10pt;
              min-width: 78px;
            }}
            .spo-tile {{
              background-color: #{p['bg']};
              border: 1px solid #{p['border']};
              border-radius: {r}px;
              padding: 6px 8px;
            }}
            button.spo-mute {{
              min-height: 28px;
              min-width: 48px;
              padding: 4px 8px;
            }}
            /* Hub on/off controls — same height as the icon rows. */
            button.spo-toggle {{
              min-height: 28px;
              min-width: 44px;
              padding: 4px 10px;
              font-weight: bold;
            }}
            button.spo-toggle.spo-icon-toggle {{
              font-weight: normal;
              padding: 5px 8px;
              min-height: 28px;
              min-width: 0;
            }}
            /* Equal-width Controls radios — ignore label length for layout. */
            button.spo-icon-toggle {{
              min-width: 0;
            }}
            button.spo-icon-toggle > box {{
              min-width: 0;
            }}
            button.spo-toggle:checked {{
              background-image: none;
              background-color: #{p['accent']};
              color: #{p['on_accent']};
              border-color: #{p['accent']};
            }}
            button.spo-toggle:checked:hover {{
              background-image: none;
              background-color: #{p['accent']};
              color: #{p['on_accent']};
              border-color: #{p['highlight']};
            }}
            button.spo-toggle:checked label {{
              color: #{p['on_accent']};
            }}
            /* Auto updates: same size as the Controls Wi-Fi / Bluetooth buttons. */
            button.spo-seg,
            radiobutton.spo-seg {{
              min-height: 28px;
              min-width: 0;
              padding: 5px 8px;
              font-weight: normal;
              background-image: none;
              background-color: transparent;
              color: #{p['fg']};
              border: 1px solid transparent;
              border-radius: {r}px;
            }}
            button.spo-seg label,
            radiobutton.spo-seg label {{
              color: #{p['fg']};
            }}
            button.spo-seg:hover,
            radiobutton.spo-seg:hover {{
              background-image: none;
              background-color: #{p['hover']};
              border-color: #{p['border']};
            }}
            button.spo-seg:checked,
            radiobutton.spo-seg:checked {{
              background-image: none;
              background-color: #{p['accent']};
              border-color: #{p['accent']};
            }}
            button.spo-seg:checked label,
            radiobutton.spo-seg:checked label {{
              color: #{p['on_accent']};
            }}
            """.encode()


def paint_window_bg(cr, bg_rgb, width: int, height: int) -> None:
    """Fill for set_app_paintable windows. Corners follow the frame setting."""
    import math

    r, g, b = bg_rgb
    rad = float(window_radius())
    cr.set_source_rgb(r, g, b)
    w, h = float(width), float(height)
    if w <= 0 or h <= 0:
        return
    if rad <= 0:
        cr.rectangle(0, 0, w, h)
        cr.fill()
        return
    rad = min(rad, w / 2, h / 2)
    cr.new_sub_path()
    cr.arc(w - rad, rad, rad, -math.pi / 2, 0)
    cr.arc(w - rad, h - rad, rad, 0, math.pi / 2)
    cr.arc(rad, h - rad, rad, math.pi / 2, math.pi)
    cr.arc(rad, rad, rad, math.pi, 3 * math.pi / 2)
    cr.close_path()
    cr.fill()
