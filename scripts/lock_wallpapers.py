#!/usr/bin/env python3
"""Expose Wpaperd's current wallpaper links as native Hyprlock backgrounds."""
import fcntl
import os
from pathlib import Path
import re
import sys
import tempfile


def sync(store, new_output=None):
    directory = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "wpaperd/wallpapers"
    outputs = {link.name for link in directory.glob("*") if link.is_file()}
    if new_output:
        outputs.add(new_output)
    blocks = []
    for name in sorted(outputs):
        if re.fullmatch(r"[\w.-]+", name):
            link = directory / name
            blocks.append(f"background {{\n  monitor = {name}\n  path = {link}\n"
                          "  blur_passes = 0\n  color = rgba(00000000)\n  zindex = -1\n}\n")
    target = store / "lock-outputs.conf"
    contents = "".join(blocks)
    if target.exists() and target.read_text() == contents:
        return
    with tempfile.TemporaryDirectory(dir=store) as tmp:
        staged = Path(tmp) / target.name
        staged.write_text(contents)
        staged.replace(target)


if __name__ == "__main__":
    # Wpaperd passes the output and image. Hyprlock follows its stable output link
    # at lock time, so rotating the image usually requires no config write.
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    store = config / "hypr-dots-preferences/theme"
    if len(sys.argv) == 3 and (store / "lock-outputs.conf").is_file():
        with (store / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            sync(store, sys.argv[1])
