#!/bin/sh
# toggle-livewall.sh — Toggle live wallpaper on/off
# Purpose: Starts or kills mpvpaper (live video wallpaper).
# Command-line shortcut for the same controls used by Settings.
# Dependencies: mpvpaper, desktop_controls.py (in the same directory)
exec "$(dirname -- "$0")/desktop_controls.py" toggle-live-wallpaper
