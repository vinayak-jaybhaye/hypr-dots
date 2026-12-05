# hypr-dots

A Hyprland desktop for Arch Linux with switchable themes and a built-in Settings app. Use Settings to move Waybar to any screen edge, choose desktop and lock-screen wallpapers, manage notifications, take screenshots, or record a window, workspace, region, or monitor.

## Themes

| Catppuccin Mocha · dark (default) | Fjord · dark | Dune · light |
|:---:|:---:|:---:|
| ![Moonlit lake framed by pines](themes/catppuccin-mocha/wallpaper.png) | ![Layers of blue mountain ridges](themes/fjord/wallpaper.png) | ![Sand dunes beneath a pale sky](themes/dune/wallpaper.png) |

| Tokyo Night · dark | Gruvbox Dark · dark | Rosé Pine Dawn · light |
|:---:|:---:|:---:|
| ![Midnight railway over a Tokyo canal](themes/tokyo-night/wallpaper.png) | ![Fire lookout above a forest at dusk](themes/gruvbox-dark/wallpaper.png) | ![Windswept coastal pine at dawn](themes/rose-pine-dawn/wallpaper.png) |

Choose a theme under **Settings → Appearance**. It coordinates the window borders, bar, terminals, launcher, notifications and lock screen. Your selection survives logout, and any wallpaper you chose yourself carries over. [Theme customization guide](docs/theming.md)

## Install

Start with an up-to-date Arch Linux system, working Wayland graphics, Git and sudo. Run these commands as your desktop user from a directory where you can keep the checkout.

```sh
git clone https://github.com/vinayak-jaybhaye/hypr-dots.git
cd hypr-dots
./bootstrap.sh
```

The installer prompts before installing packages, then links the desktop configuration under `~/.config` (or `$XDG_CONFIG_HOME`). It reports and skips conflicting app configs, so an existing Hyprland config will still be active. To adopt the project config for skipped apps, review the backup and restore steps first. [Installation and recovery](docs/setup.md#existing-configurations)

## First session

Start a **Hyprland** session. **Super** is the Windows or logo key.

| Action | Control |
|---|---|
| Open a terminal (Foot) | **Super+Return** |
| Open the file manager (Thunar) | **Super+E** |
| Launch an app (Wofi) | **Super+R** |
| Open Settings | Click the Waybar gear, or search for **Settings** in Wofi |
| Toggle the notification center | Click the bell beside the clock, or press **Super+N** |
| Float a window or change its opacity | **Super+right-click** the window |

Open **Settings → Shortcuts** to search the bindings active in your session. For capture controls, idle timers and other daily tasks, see [Using the desktop](docs/workflows.md). To edit the underlying configuration, see [Maintaining the desktop](docs/architecture.md).
