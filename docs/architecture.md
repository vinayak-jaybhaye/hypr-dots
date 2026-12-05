# Maintaining the desktop

Edit the checkout. The linker exposes shared source files and generated theme files together under each application’s XDG config directory. Each app keeps a stable entry point while a theme switch replaces the selected build. Rerun the linker if you move the checkout. [Installation and recovery](setup.md)

## Where to make a change

| Change | Source |
|---|---|
| Monitor rules, input, gaps, layouts and animations | [hyprland.lua](../config/hypr/hyprland.lua) |
| Default apps, keyboard shortcuts and mouse bindings | [programs.lua](../config/hypr/programs.lua) and [keybinds.lua](../config/hypr/keybinds.lua) |
| Window context menu | [Mouse binding](../config/hypr/keybinds.lua) captures the window ID and click position. The [Wofi menu](../scripts/window-menu.py) sends the chosen action to that window. |
| Notification popups, actions and center | [SwayNC config](../config/swaync/config.json) sets placement, timeouts and widgets. The [GTK stylesheet](../themes/templates/swaync.css) follows the active theme. The [Waybar bell](../config/waybar/modules/custom.jsonc) reads SwayNC’s status stream and toggles the center. |
| Services launched at login | [exec.lua](../config/hypr/exec.lua). The startup hook runs once per session. |
| Floating dialogs and initial sizing within Waybar’s reserved area | [windowrules.lua](../config/hypr/windowrules.lua) |
| Bar module order, actions and styles | [Waybar configuration](../config/waybar). Both orientations include the shared module fragments. The vertical profile overrides compact formatting. |
| Idle actions, lock widgets and night-light schedule | [Hypridle](../config/hypr/hypridle.conf), [Hyprlock](../config/hypr/hyprlock.conf) and [Hyprsunset](../config/hypr/hyprsunset.conf) |
| Terminal, launcher, notification or wallpaper behavior | The application’s directory under [config](../config) |
| Palettes, fonts, artwork and component-specific style overrides | [Theme guide](theming.md) |

Give each new binding a description so Settings can display its action. Include an Escape binding that resets any new submap. For Waybar, put shared module definitions in `modules/`, selectors in `styles/` and palette tokens in the theme adapter.

## Desktop settings

The desktop entry starts a Python GTK4 and libadwaita application. Its launcher owns the recorder and idle inhibitor so both can survive closing and reopening the window. The window and feature widgets live together. [Launcher](../scripts/settings.py) · [GTK widgets](../scripts/settings_app)

Project configuration lives under `~/.config/hypr-dots-preferences/` by default. Open `preferences.json` for login and recording preferences, or `theme/current/` for the active desktop options and native configs. During deployment the linker migrates earlier layouts. [Migration helper](../scripts/migrate_config.py) · [Directory layout decision](decisions/0018-preferences-directory.md)

| Value | Where it lives |
|---|---|
| Selected theme, wallpaper, lock screen, idle timers and night light temperature | `$XDG_CONFIG_HOME/hypr-dots-preferences/theme/current/` contains `theme-id`, `desktop-options.json` and the generated configs. Settings and the theme CLI publish under the same lock. |
| Screenshots | The [Settings controls](../scripts/settings_app/screenshots.py) and keyboard bindings use the same [capture helper](../scripts/screenshot.sh). |
| Live wallpaper playback | [Desktop controls](../scripts/desktop_controls.py) tracks mpvpaper in the current Wayland session and launches the [video player helper](../scripts/livewall.sh). |
| Per-monitor lock wallpaper | [Wpaperd’s change hook](../scripts/lock_wallpapers.py) maps its current output links to native backgrounds in `theme/lock-outputs.conf`. Hyprlock reads this file in desktop wallpaper mode. |
| Waybar edge | `$XDG_STATE_HOME/hypr-dots/waybar-position.jsonc`. The login helper uses the project’s default edge until the user selects one. |
| Night light at login, screenshot and recording destinations, and live wallpaper video | `$XDG_CONFIG_HOME/hypr-dots-preferences/preferences.json` |
| Active shortcuts, volume and brightness | Settings queries Hyprland, WirePlumber and the backlight device respectively. |
| Notification list and Do Not Disturb | SwayNC keeps the notification list for the session and saves Do Not Disturb in the GSettings key `org.erikreider.swaync dnd-state`. Settings opens the native center and reads the count and DND state through `swaync-client`. |

The XDG config and state directories default to `~/.config` and `~/.local/state`. The controls module routes edits to their owners. Design decisions document why the project uses these boundaries. [Desktop controls](../scripts/desktop_controls.py) · [Decision history](decisions/)

## Validate a change

Run the checks for the component you edited from the checkout root.

| Change | Check |
|---|---|
| Hyprland Lua | `luac -p` on each edited file, then `Hyprland --verify-config -c "$PWD/config/hypr/hyprland.lua"` |
| Window context menu | `python3 tests/window_menu.py` covers target selection and dismissal. |
| Theme manifests and adapters | `./scripts/theme.py validate` and `python3 tests/themes.py` |
| Settings | `python3 tests/settings.py`. Add `--gtk` in a graphical session for widget interactions. |
| Installation or Waybar position switching | `bash tests/deployment.sh` exercises linking, conflict backups and saved edges in a disposable home. |

Repository conventions and the decision-record format are in the [contributor instructions](../AGENTS.md).
