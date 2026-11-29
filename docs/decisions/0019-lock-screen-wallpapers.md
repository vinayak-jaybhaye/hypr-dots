# 0019 — Follow desktop wallpapers per output

## Context

Wpaperd can show a different image on each monitor and rotate it between locks. Users can also choose a dedicated lock image independently of their desktop and theme.

## Decision

Store the lock background mode and imported image with the existing desktop options and theme build. In desktop wallpaper mode, Hyprlock sources monitor-specific backgrounds pointing at Wpaperd’s stable output links. The theme publisher seeds the include and Wpaperd’s change hook updates it when the output list changes. The shared lock layout supplies the theme background underneath.

## Alternatives Considered

A desktop screenshot includes open windows. Looking up a rotation folder when Settings saves cannot identify the image displayed on each monitor at the next lock.

## Consequences

Keyboard, idle and direct Hyprlock launches all read the same native configuration. Desktop matching picks up the current static image at each lock. Video playback uses the last Wpaperd image when available. Importing a custom image keeps it usable after the original file moves.
