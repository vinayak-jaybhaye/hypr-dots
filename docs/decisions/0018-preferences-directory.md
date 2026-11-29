# 0018 — Give project configuration one directory

## Context

Settings and the theme compiler originally created separate top-level XDG config directories. Finding an option required knowing which feature had introduced it.

## Decision

Use `hypr-dots-preferences/` as the common root. Keep `preferences.json` at its top level and keep the atomic theme publisher’s `apps/`, `builds/` and `current` together under `theme/`. Applications retain their native XDG entry points. The Waybar edge continues to use XDG state.

## Alternatives Considered

Putting every preference in one JSON document would give independently updated settings and generated theme options a shared write lifecycle. Grouping their storage directories preserves both writers and the native configuration formats.

## Consequences

Running the linker upgrades existing installations, carries forward retained builds and preferences, and retargets managed links. Future boots and theme switches use the same paths as a fresh installation.
