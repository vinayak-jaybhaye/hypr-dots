# 0017 — Publish desktop options with their native configurations

## Context

Wpaperd and Hyprlock combine selected theme artwork with personal preferences. Hypridle reads three related times together at startup. A theme switch can happen while Settings is open.

## Decision

The selected build stores these preferences in `hypr-dots-theme/current/desktop-options.json` under the XDG configuration directory. Settings validates a proposed edit and publishes the options and resulting native files under the theme publisher’s existing lock. Theme switches and initialization read the latest options under that lock. Installations without saved options inherit the stock behavior.

## Alternatives Considered

A second write to the shared preferences file would require reconciliation if a process exited between saving an option and publishing its config. Maintaining personal copies of entire application configs would also duplicate the shared listener commands and lock screen layout.

## Consequences

The selected options survive theme changes, relinking and logins. Keeping the previous distinct theme allows Restore previous theme to work after an edit. Wpaperd uses the existing session refresh and deferral during video playback. Timer edits restart a project-launched Hypridle in the current Wayland session. Hyprlock reads its settings on the next lock. Back up the selected build’s options file alongside the theme selection when migrating a home directory.
