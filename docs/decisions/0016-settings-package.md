# 0016 — Keep Settings widgets in a Python package

## Context

The desktop menu starts Settings through the deployed scripts directory. Login and installation also call commands in that directory. The shortcut browser, recorder and theme preview are internal to the GTK application.

## Decision

Keep `scripts/settings.py` as the executable that owns the application lifetime. Put its window and feature widgets in `scripts/settings_app/` and use relative imports between those modules. Keep the desktop entry and shared commands at their deployed paths.

## Alternatives Considered

A separately installed Python application would add a packaging step. The existing directory symlink already deploys the whole package from any checkout.

## Consequences

Contributors can edit a Settings feature in its own module. Existing launchers, the theme CLI and the login hook keep working when a user updates the checkout.
