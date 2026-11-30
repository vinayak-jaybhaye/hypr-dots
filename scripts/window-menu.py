#!/usr/bin/env python3
"""Open the themed window menu at a Hyprland click position."""
import json
import re
import subprocess
import sys


def run_picker(command, entries):
    import gi
    gi.require_version("Gdk", "3.0")
    gi.require_version("Gtk", "3.0")
    gi.require_version("GtkLayerShell", "0.1")
    from gi.repository import Gdk, Gio, GLib, Gtk, GtkLayerShell as Layer

    # Wofi holds keyboard focus on the overlay layer. Map pointer-only surfaces
    # first so only presses outside Wofi reach them, including over a bar or gap.
    display = Gdk.Display.get_default()
    if not display or not Layer.is_supported():
        raise RuntimeError("The window menu requires a Wayland display with layer shell")
    style = Gtk.CssProvider()
    style.load_from_data(b"window { background: transparent; box-shadow: none; }")
    backdrops = []
    loop = GLib.MainLoop()
    picker = None
    cancelled = False
    result = None

    def cancel(*_):
        nonlocal cancelled
        if not cancelled:
            cancelled = True
            if picker is not None:
                picker.force_exit()
        return True

    def finished(process, task):
        nonlocal result
        try:
            _, output, _ = process.communicate_utf8_finish(task)
            if not cancelled and process.get_successful():
                result = output.rstrip("\n")
        finally:
            loop.quit()

    try:
        for index in range(display.get_n_monitors()):
            window = Gtk.Window(decorated=False)
            backdrops.append(window)
            window.set_visual(window.get_screen().get_rgba_visual())
            window.get_style_context().add_provider(style, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            Layer.init_for_window(window)
            Layer.set_namespace(window, "hypr-dots-window-menu-backdrop")
            Layer.set_monitor(window, display.get_monitor(index))
            Layer.set_layer(window, Layer.Layer.OVERLAY)
            Layer.set_keyboard_mode(window, Layer.KeyboardMode.NONE)
            Layer.set_exclusive_zone(window, -1)
            for edge in (Layer.Edge.LEFT, Layer.Edge.RIGHT, Layer.Edge.TOP, Layer.Edge.BOTTOM):
                Layer.set_anchor(window, edge, True)
            window.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
            window.connect("button-press-event", cancel)
            window.show()
        display.sync()
        if cancelled:
            return None
        picker = Gio.Subprocess.new(command, Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDOUT_PIPE)
        picker.communicate_utf8_async(entries, None, finished)
        loop.run()
    finally:
        for window in backdrops:
            window.destroy()
        display.flush()
    return result


def actions(window):
    floating = window["floating"]
    fullscreen = window["fullscreen"]
    choices = {}
    if not fullscreen:
        choices["Tile window" if floating else "Float window"] = (
            "float", 'action = "disable"' if floating else 'action = "enable"')
        if floating:
            choices["Center window"] = ("center", "")
            pinned = window["pinned"]
            choices["Unpin window" if pinned else "Pin to all workspaces"] = (
                "pin", 'action = "disable"' if pinned else 'action = "enable"')
            choices["Raise window"] = ("alter_zorder", 'mode = "top"')
            choices["Lower window"] = ("alter_zorder", 'mode = "bottom"')
    return choices


def pick(labels, monitor, x, y, monitor_width, monitor_height):
    # Wofi sizes the list first. The shared Wofi stylesheet adds 18px at either side.
    outer_padding = 36
    width = max(1, min(240, monitor_width - outer_padding))
    outer_width = width + outer_padding
    height = min(54 + 44 * len(labels), monitor_height)
    # Flip to the other side of the click near an edge, within the monitor's usable area.
    x = min(x, monitor_width)
    y = min(y, monitor_height)
    xoffset = max(0, x - outer_width if x + outer_width > monitor_width else x)
    yoffset = max(0, y - height if y + height > monitor_height else y)
    label = run_picker([
        "wofi", "--dmenu", "--hide-search", "--no-custom-entry", "--cache-file", "/dev/null",
        "--define", "single_click=true", "--define", "layer=overlay", "--monitor", monitor,
        "--location", "top_left", "--width", str(width), "--height", str(height),
        "--xoffset", str(xoffset), "--yoffset", str(yoffset),
    ], "\n".join(labels) + "\n")
    return label if label in labels else None


def menu(stable_id, monitor, x, y, monitor_width, monitor_height):
    if not re.fullmatch(r"[0-9a-fA-F]+", stable_id):
        raise ValueError("Invalid Hyprland window ID")
    clients = json.loads(subprocess.check_output(["hyprctl", "-j", "clients"]))
    window = next((w for w in clients if w["stableId"] == stable_id and w["mapped"]), None)
    if window is None:
        return
    position = (monitor, x, y, monitor_width, monitor_height)
    choices = actions(window)
    label = pick([*choices, "Opacity…"], *position)
    if label == "Opacity…":
        # Use the same per-window multiplier as the Super+O opacity shortcuts.
        choices = {
            f"{percent}%": ("set_prop", f'prop = "opacity", value = "{percent / 100:g}"')
            for percent in range(100, 0, -10)
        }
        label = pick(choices, *position)
    choice = choices.get(label)
    if choice is None:
        return
    dispatcher, options = choice
    args = ", ".join(filter(None, [f'window = "stableid:{stable_id}"', options]))
    subprocess.run(["hyprctl", "dispatch", f"hl.dsp.window.{dispatcher}({{{args}}})"], check=True)


if __name__ == "__main__":
    if len(sys.argv) != 7:
        sys.exit("Usage: window-menu.py WINDOW_ID MONITOR X Y WIDTH HEIGHT")
    try:
        menu(sys.argv[1], sys.argv[2], *map(int, sys.argv[3:]))
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
