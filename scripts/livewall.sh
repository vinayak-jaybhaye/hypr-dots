#!/bin/sh
# livewall.sh — Start live wallpaper using mpvpaper
# Purpose: Plays a video as the desktop wallpaper on the specified monitor.
# Called by: desktop_controls.py and the live wallpaper toggle
# Dependencies: mpvpaper (aur-pkglist.txt)
# Set LIVEWALL_OUTPUT in the session environment to target one monitor.
# The selected video comes from Settings, with LIVEWALL_VIDEO as a fallback.

MONITOR="${LIVEWALL_OUTPUT:-ALL}"
VIDEO=${1:-}
if [ -z "$VIDEO" ]; then
	VIDEO=$("$(dirname -- "$0")/desktop_controls.py" live-video) || exit 1
fi
if [ ! -f "$VIDEO" ] || [ ! -r "$VIDEO" ]; then
	printf 'Cannot read live wallpaper: %s\n' "$VIDEO" >&2
	exit 1
fi

exec mpvpaper \
	-o "--loop-file=inf \
	    --no-audio \
	    --hwdec=auto \
	    --vo=gpu \
	    --profile=low-latency \
	    --panscan=1 \
	    --scale=bilinear" \
	"$MONITOR" "$VIDEO"
