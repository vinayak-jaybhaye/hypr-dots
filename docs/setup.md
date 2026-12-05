# Installation and recovery

Use an up-to-date Arch Linux installation with Git, sudo and a working Wayland graphics stack. Clone into a permanent directory and run the installer as your desktop user.

```sh
git clone https://github.com/vinayak-jaybhaye/hypr-dots.git
cd hypr-dots
./bootstrap.sh
```

Bootstrap runs `./install-packages.sh`, then `./link-configs.sh`. You can run either independently. The default package mode asks before each group. `interactive` uses the package manager’s prompts and `auto` passes `--noconfirm`. If yay or paru is available, the installer offers the AUR packages for the power menu and live wallpaper. The manifests list the exact dependencies. [Official packages](../pkglist.txt) · [AUR packages](../aur-pkglist.txt)

## Existing configurations

The linker installs application directory symlinks under `${XDG_CONFIG_HOME:-$HOME/.config}`. It also registers Settings in the application menu. Keep the checkout in place and rerun the linker after moving it or updating the deployment layout.

On an existing install, run `./link-configs.sh` to move the old `hypr-dots/` preferences and `hypr-dots-theme/` builds under `hypr-dots-preferences/`. The linker preserves saved values and theme history, updates the application and launcher links, and removes the old project directories. Other files you placed in the old preferences directory stay there. If both locations already contain preferences, the linker reports the conflict and preserves both files.

| Command | What happens to conflicting configurations |
|---|---|
| `./link-configs.sh` | Skips conflicts and reports them |
| `./link-configs.sh --force` | Moves conflicts into a unique `~/.config_backup_*` directory and prints the path |
| `./link-configs.sh --force --no-backup` | Deletes conflicts before linking |

To restore an application, use `readlink` on its deployed directory and confirm it points into `hypr-dots-preferences/theme/apps/`. Unlink that symlink, then move the application’s matching backup back to the same path.

### Upgrading notifications from Mako

Install SwayNC with `sudo pacman -S --needed swaync`, then run `./link-configs.sh`. The linker retires the project's old Mako symlink and preserves personal config files. If you maintain your own theme with an `[overrides.mako]` table, rename it to `[overrides.swaync]` and check its tokens against the new stylesheet before linking.

Only one daemon can serve desktop notifications per session. Remove Mako with `sudo pacman -R mako` if you no longer need it. If another desktop uses Mako, keep the package and remove any Mako autostart you added to Hyprland. At the next Hyprland login, SwayNC starts automatically. To switch immediately on the reference Arch setup, run `systemctl --user stop mako.service`, then `systemctl --user start swaync.service`. If you started Mako directly, exit that process first. The old daemon’s in-memory notifications expire when it stops.

## First login

Start a Hyprland session. **Super+Return** opens Foot. Click the Waybar gear for Settings. [Desktop controls and screen recording](workflows.md)

- **Display hardware.** Outputs use their preferred mode. A rule matches the reference Samsung panel for 10-bit SDR at scale 1. Use the description from `hyprctl monitors` when adding a machine-specific rule. [Monitor configuration](../config/hypr/hyprland.lua)
- **Artwork.** Each bundled theme includes a wallpaper for the desktop and lock screen. Choose personal images in Settings under **Appearance → Wallpaper** and **Display → Lock screen**. For video wallpaper, install the optional `mpvpaper` package and choose a video under **Appearance → Live wallpaper**. `LIVEWALL_OUTPUT` can select one monitor.
- **Recording.** Monitor and region capture use wf-recorder. Workspace and window capture use gpu-screen-recorder and Hyprland’s sharing portal. Workspace selection requires Hyprland 0.57 or later and a matching portal with workspace support.

## If something fails

| Symptom | First check |
|---|---|
| Hyprland reports a config error | From the checkout, run `Hyprland --verify-config -c "$PWD/config/hypr/hyprland.lua"`. Inside the session, use `hyprctl configerrors`. |
| Shortcuts stop responding after **Super+O** | Press **Escape** to leave the opacity submap. Inspect registered bindings with `hyprctl binds`. |
| Waybar is missing | If the bar has exited, run `./scripts/waybar-position.sh --start` in a terminal inside the session to see its diagnostics with the saved layout. |
| Settings is missing from the launcher | Rerun `./link-configs.sh`. Launch `./scripts/settings.py` from a terminal to see any missing GTK dependencies. |
| Wallpaper or theme files are missing | Check the selected image or folder in Settings, then follow the [theme recovery steps](theming.md#validation-and-recovery). |
