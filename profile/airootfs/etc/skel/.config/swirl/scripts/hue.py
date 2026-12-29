#!/usr/bin/env python3
"""One list of themes, a dark/light switch, and accent and highlight sliders.
Apply commits.

ThemerPanel is embeddable (Settings Look page). Picker is the standalone window.
"""
import math
import os
import subprocess
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import GLib

GLib.set_prgname("sweetpotato-themes")
from gi.repository import Gdk, Gtk  # noqa: E402

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import spo_ui  # noqa: E402

ROOT = Path(os.environ.get("SPO_CONFIG_ROOT", Path.home() / ".config"))
HUES = ROOT / "sweetpotatos" / "hues"
THEME = ROOT / "sweetpotatos" / "theme"
SCRIPT = SCRIPTS / "theme.sh"
DEFAULT_ACCENT = 348.33
DEFAULT_HIGHLIGHT = 33.20


def shift(hex_color, hue):
    import colorsys

    r, g, b = [int(hex_color[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    _h, light, sat = colorsys.rgb_to_hls(r, g, b)
    r, g, b = colorsys.hls_to_rgb((hue % 360) / 360.0, light, sat)
    return "".join(f"{max(0, min(255, round(c * 255))):02x}" for c in (r, g, b))


def hue_of(hex_color):
    import colorsys

    r, g, b = [int(hex_color[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    hue, _light, _sat = colorsys.rgb_to_hls(r, g, b)
    return (hue * 360) % 360


def carry_hue(value, source, target):
    """Keep a moved slider across dark/light; an untouched one follows the target."""
    d = abs(value - hue_of(source)) % 360
    return hue_of(target) if min(d, 360 - d) < 0.75 else value


def read_hues():
    """Saved sliders for one theme. Older files without an id belong to sweet potato."""
    fields = spo_ui.read_fields(HUES)
    ident, mode = spo_ui.saved_theme(fields)
    values = []
    for key, default in (("accent_hue", DEFAULT_ACCENT), ("highlight_hue", DEFAULT_HIGHLIGHT)):
        try:
            values.append(float(fields.get(key, default)) % 360)
        except ValueError:
            values.append(default)
    return (ident, mode, *values)


def load_presets():
    out = subprocess.check_output([str(SCRIPT), "presets"], text=True)
    rows = []
    for line in out.splitlines():
        if not line.strip():
            continue
        ident, name, mode, surface, accent, highlight = line.split("\t")
        rows.append(
            {
                "id": ident,
                "name": name,
                "mode": mode,
                "surface": surface,
                "accent": accent,
                "highlight": highlight,
            }
        )
    return rows


class ThemerPanel(Gtk.Box):
    """Theme UI without a window chrome — embed in Settings or wrap in Picker."""

    def __init__(self, on_applied=None, show_title: bool = True, compact: bool = False):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=4 if compact else 6)
        self.on_applied = on_applied
        self._compact = compact
        presets = load_presets()
        self._presets = {(row["id"], row["mode"]): row for row in presets}
        self._ids = list(dict.fromkeys(row["id"] for row in presets))
        self._preset_id, self._mode = spo_ui.saved_theme(spo_ui.read_fields(THEME))
        if (self._preset_id, self._mode) not in self._presets:
            self._preset_id, self._mode = presets[0]["id"], presets[0]["mode"]
        self._chips = {}
        self._setting = False
        self._setting_mode = False
        self._ring = spo_ui.palette(self._mode)["fg"]

        if show_title:
            title = Gtk.Label(label="SweetPotato themer")
            title.set_name("title")
            title.set_xalign(0)
            self.pack_start(title, False, False, 0)

        # Dark left / Light right — switch off = dark, on = light.
        modes = Gtk.Box(spacing=8)
        dark_lbl = Gtk.Label(label="Dark")
        dark_lbl.set_xalign(1)
        self.mode_sw = Gtk.Switch()
        self.mode_sw.set_valign(Gtk.Align.CENTER)
        # Mode selector (not on/off) — keep accent fill in both positions.
        self.mode_sw.get_style_context().add_class("spo-mode")
        self.mode_sw.set_tooltip_text("Switch this theme between dark and light.")
        light_lbl = Gtk.Label(label="Light")
        light_lbl.set_xalign(0)
        self.mode_sw.set_active(self._mode == "light")
        dark_hit = Gtk.EventBox()
        dark_hit.set_tooltip_text("Use the dark version of this theme.")
        dark_hit.add(dark_lbl)
        dark_hit.set_above_child(True)
        dark_hit.connect(
            "button-press-event",
            lambda *_: (self._set_mode(False) or True),
        )
        light_hit = Gtk.EventBox()
        light_hit.set_tooltip_text("Use the light version of this theme.")
        light_hit.add(light_lbl)
        light_hit.set_above_child(True)
        light_hit.connect(
            "button-press-event",
            lambda *_: (self._set_mode(True) or True),
        )
        modes.pack_start(dark_hit, False, False, 0)
        modes.pack_start(self.mode_sw, False, False, 0)
        modes.pack_start(light_hit, False, False, 0)
        # Apply/Reset sit on the mode row in compact Hub Look.
        if compact:
            modes.set_hexpand(True)
            apply = Gtk.Button.new_with_label("Apply")
            apply.set_size_request(72, -1)
            apply.set_tooltip_text("Save the chosen colors to the desktop.")
            apply.connect("clicked", lambda *_args: self.apply())
            reset = Gtk.Button.new_with_label("Reset")
            reset.set_size_request(72, -1)
            reset.set_tooltip_text("Put the accent and highlight back to the preset colors.")
            reset.connect("clicked", self._on_reset)
            modes.pack_end(reset, False, False, 0)
            modes.pack_end(apply, False, False, 0)
        self.pack_start(modes, False, False, 0)

        self.preset_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2 if compact else 4)
        self.pack_start(self.preset_box, False, False, 0)

        self.slider_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2 if compact else 4)
        self.accent_scale, self.accent_swatch = self._slider(self.slider_box, "Accent", 0)
        self.highlight_scale, self.highlight_swatch = self._slider(
            self.slider_box, "Highlight", 0
        )
        self.pack_start(self.slider_box, False, False, 0)

        if not compact:
            buttons = Gtk.Box(spacing=8)
            apply = Gtk.Button.new_with_label("Apply")
            apply.connect("clicked", lambda *_args: self.apply())
            reset = Gtk.Button.new_with_label("Reset")
            reset.connect("clicked", self._on_reset)
            buttons.pack_start(apply, False, False, 0)
            buttons.pack_start(reset, False, False, 0)
            self.pack_start(buttons, False, False, 0)

        self.mode_sw.connect("state-set", self._on_mode_state)
        self._build_presets()

    def _slider(self, box, title, value):
        # Compact: label + scale + swatch on one row (matches Hub level rows).
        row = Gtk.Box(spacing=8)
        label = Gtk.Label(label=title)
        label.get_style_context().add_class("spo-level-label")
        label.set_xalign(0)
        label.set_valign(Gtk.Align.CENTER)
        row.pack_start(label, False, False, 0)
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 360, 1)
        scale.set_value(value)
        scale.set_draw_value(False)
        scale.set_hexpand(True)
        scale.set_size_request(-1, 28)
        scale.connect("value-changed", self._on_value)
        scale.set_tooltip_text(
            "Shift the accent color." if title == "Accent" else "Shift the highlight color."
        )
        swatch = self._dot(18 if self._compact else 22)
        swatch.set_valign(Gtk.Align.CENTER)
        row.pack_start(scale, True, True, 0)
        row.pack_start(swatch, False, False, 0)
        box.pack_start(row, False, False, 0)
        return scale, swatch

    def set_ring_color(self, hex_color: str) -> None:
        self._ring = hex_color.lstrip("#")
        self._redraw_dots()

    def _set_mode(self, light: bool):
        if self.mode_sw.get_active() == light:
            return False
        self.mode_sw.set_state(light)
        return True

    def _on_mode_state(self, switch, state):
        # GTK Switch: return False so the slider animation/state can proceed.
        if self._setting_mode:
            return False
        # Defer the apply until after the switch finishes flipping.
        GLib.idle_add(self._apply_mode, state)
        return False

    def _apply_mode(self, light: bool):
        if self._setting_mode:
            return False
        self._setting_mode = True
        try:
            self.mode_sw.set_active(light)
            before = self._preset()
            self._mode = "light" if light else "dark"
            self._carry_hues(
                before, self.accent_scale.get_value(), self.highlight_scale.get_value()
            )
            self.apply()
        finally:
            self._setting_mode = False
        return False

    def _build_presets(self):
        group = None
        for ident in self._ids:
            row = self._presets[(ident, self._mode)]
            radio = Gtk.RadioButton.new_with_label_from_widget(group, row["name"])
            group = radio
            radio.set_tooltip_text(f"Use the {row['name']} colors.")
            radio.set_active(ident == self._preset_id)
            radio.connect("toggled", self._on_preset, ident)
            line = Gtk.Box(spacing=6 if self._compact else 8)
            accent = self._dot(14 if self._compact else 16)
            highlight = self._dot(14 if self._compact else 16)
            accent.set_valign(Gtk.Align.CENTER)
            highlight.set_valign(Gtk.Align.CENTER)
            self._chips[ident] = (accent, highlight)
            # Keep swatches beside the name — expand pushed them under the
            # Settings scrollbar on the Look page.
            line.pack_start(radio, False, False, 0)
            line.pack_start(accent, False, False, 0)
            line.pack_start(highlight, False, False, 0)
            self.preset_box.pack_start(line, False, False, 0)
        self._show_preset_hues()

    def _on_preset(self, button, ident):
        if not button.get_active():
            return
        self._preset_id = ident
        self._show_preset_hues()

    def _preset(self):
        return self._presets[(self._preset_id, self._mode)]

    def _show_preset_hues(self):
        saved_id, saved_mode, accent, highlight = read_hues()
        if saved_id == self._preset_id:
            self._carry_hues(self._presets[(saved_id, saved_mode)], accent, highlight)
        else:
            self._on_reset()

    def _carry_hues(self, source, accent, highlight):
        row = self._preset()
        self._set_hues(
            carry_hue(accent, source["accent"], row["accent"]),
            carry_hue(highlight, source["highlight"], row["highlight"]),
        )

    def _set_hues(self, accent, highlight):
        self._setting = True
        self.accent_scale.set_value(accent)
        self.highlight_scale.set_value(highlight)
        self._setting = False
        self.refresh_swatches()

    def refresh_swatches(self):
        if self._setting:
            return
        row = self._preset()
        accent = shift(row["accent"], self.accent_scale.get_value())
        highlight = shift(row["highlight"], self.highlight_scale.get_value())
        self._paint(self.accent_swatch, accent)
        self._paint(self.highlight_swatch, highlight)
        for ident, (accent_chip, highlight_chip) in self._chips.items():
            other = self._presets[(ident, self._mode)]
            chosen = ident == self._preset_id
            self._paint(accent_chip, accent if chosen else other["accent"])
            self._paint(highlight_chip, highlight if chosen else other["highlight"])

    def _dot(self, size):
        area = Gtk.DrawingArea()
        area.set_size_request(size, size)
        area._spo_hex = "000000"
        area.connect("draw", self._draw_dot)
        return area

    def _redraw_dots(self):
        for widget in (
            getattr(self, "accent_swatch", None),
            getattr(self, "highlight_swatch", None),
        ):
            if widget is not None:
                widget.queue_draw()
        for pair in self._chips.values():
            for widget in pair:
                widget.queue_draw()

    def _draw_dot(self, widget, cr):
        hex_color = widget._spo_hex
        red = int(hex_color[0:2], 16) / 255
        green = int(hex_color[2:4], 16) / 255
        blue = int(hex_color[4:6], 16) / 255
        width = widget.get_allocated_width()
        height = widget.get_allocated_height()
        cx, cy = width / 2, height / 2
        line = 1.25
        radius = min(width, height) / 2 - line / 2 - 0.5
        cr.set_source_rgb(red, green, blue)
        cr.arc(cx, cy, radius, 0, 2 * math.pi)
        cr.fill()
        ring = self._ring
        cr.set_source_rgb(
            int(ring[0:2], 16) / 255,
            int(ring[2:4], 16) / 255,
            int(ring[4:6], 16) / 255,
        )
        cr.set_line_width(line)
        cr.arc(cx, cy, radius, 0, 2 * math.pi)
        cr.stroke()
        return False

    def _paint(self, widget, hex_color):
        widget._spo_hex = hex_color
        widget.queue_draw()

    def _on_value(self, *_args):
        if self._setting:
            return
        self.refresh_swatches()

    def _on_reset(self, *_args):
        row = self._preset()
        self._set_hues(hue_of(row["accent"]), hue_of(row["highlight"]))

    def apply(self):
        row = self._preset()
        subprocess.run(
            [
                str(SCRIPT),
                "--quiet",
                "hue-apply",
                row["id"],
                f"{self.accent_scale.get_value():.2f}",
                f"{self.highlight_scale.get_value():.2f}",
                row["mode"],
            ],
            check=False,
        )
        if self.on_applied is not None:
            self.on_applied(row["mode"])


class Picker(Gtk.Window):
    def __init__(self):
        super().__init__(title="SweetPotato themer")
        self.set_default_size(380, -1)
        self.set_resizable(False)
        self.set_app_paintable(True)
        self._bg = (0x1D / 255, 0x1F / 255, 0x21 / 255)
        self._css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(),
            self._css,
            Gtk.STYLE_PROVIDER_PRIORITY_USER,
        )
        start = spo_ui.theme_mode(ROOT)
        self._apply_css(start)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        outer.set_margin_top(16)
        outer.set_margin_bottom(16)
        outer.set_margin_start(16)
        outer.set_margin_end(16)
        self.add(outer)

        self.panel = ThemerPanel(on_applied=self._on_panel_applied, show_title=True)
        outer.pack_start(self.panel, True, True, 0)
        self.connect("key-press-event", self._on_key)

    def _on_panel_applied(self, mode: str) -> None:
        self._apply_css(mode)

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
        if hasattr(self, "panel"):
            self.panel.set_ring_color(p["fg"])
        self._css.load_from_data(
            spo_ui.panel_css(mode, accent, highlight, on_highlight, on_accent)
        )
        self.queue_draw()


def float_window():
    subprocess.run(
        ["swaymsg", '[app_id="sweetpotato-themes"] floating enable'],
        check=False,
    )
    return False


def main():
    win = Picker()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    GLib.timeout_add(150, float_window)
    Gtk.main()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"themes: {exc}", file=sys.stderr)
        subprocess.run(
            [
                "notify-send",
                "-a",
                "SweetPotato",
                "Themes",
                "The theme window could not open.",
            ],
            check=False,
        )
        sys.exit(1)
