# 0020 — Use SwayNC for desktop notifications

## Context

Applications can send several named actions with a notification. Our Mako setup needed an external action picker and a separate GTK view to expose them.

## Decision

Start SwayNC in Hyprland. Use its native action buttons, inline replies and notification center. Settings opens the center and uses the SwayNC client for Do Not Disturb. Each theme supplies colors, typography and borders through a shared CSS adapter.

## Alternatives Considered

Extending the existing picker would keep an extra interaction for each choice. Maintaining a custom notification daemon would duplicate the protocol and UI work provided by SwayNC.

## Consequences

Applications own the available actions and replies. The desktop has one notification list and one owner for Do Not Disturb. Existing installs must switch the service that owns the session notification bus name.
