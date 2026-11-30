#!/usr/bin/env python3
"""Open the themed window menu at a Hyprland click position."""
import json
import re
import subprocess
import sys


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
    selection = subprocess.run([
        "wofi", "--dmenu", "--hide-search", "--no-custom-entry", "--cache-file", "/dev/null",
        "--define", "single_click=true", "--define", "layer=overlay", "--monitor", monitor,
        "--location", "top_left", "--width", str(width), "--height", str(height),
        "--xoffset", str(xoffset), "--yoffset", str(yoffset),
    ], input="\n".join(labels) + "\n", stdout=subprocess.PIPE, text=True)
    label = selection.stdout.rstrip("\n")
    return label if selection.returncode == 0 and label in labels else None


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
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
