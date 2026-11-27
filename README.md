# hypr-dots

A Hyprland desktop with Catppuccin Mocha as its default theme for Arch Linux. Foot opens on Super+Return, Wofi launches applications, and Waybar can sit on any of the four screen edges. The master and dwindle layouts, Vim-style window controls, clipboard history, and wallpaper controls are configured in native Lua and shell.

## Install

From an up-to-date Arch system, run these commands as your desktop user.

```sh
git clone https://github.com/vinayak-jaybhaye/hypr-dots.git
cd hypr-dots
./bootstrap.sh
```

Keep the checkout in place. The installer links each application under your XDG config directory and skips existing configurations. See the setup guide before replacing an existing desktop configuration. [Installation, backups and recovery](docs/setup.md)

## Using the desktop

Press **Super+Return** for a terminal, **Super+E** for the file manager and **Super+R** for the application launcher. Click the Waybar gear to open **Settings**, or search for **Settings** in the launcher. Its **Shortcuts** page shows the bindings active in your session.

## Documentation

| I want to… | Guide |
|---|---|
| Install, restore a previous config or diagnose a startup problem | [Installation and recovery](docs/setup.md) |
| Change wallpaper or idle timers, find shortcuts or record my screen | [Using the desktop](docs/workflows.md) |
| Switch themes, create a palette or override one application’s styling | [Desktop themes](docs/theming.md) |
| Change a default, find where a setting is saved or run the relevant tests | [Maintaining the desktop](docs/architecture.md) |
