"""Move project-owned data from the original layout before the linker rebuilds views."""
from contextlib import ExitStack
import fcntl
import json
import os
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True
import theme


def lock(directory, stack):
    stream = stack.enter_context((directory / ".lock").open("a"))
    fcntl.flock(stream, fcntl.LOCK_EX)


def rebase_artwork(old_theme):
    # Retained builds can refer to their gallery in native paths, TOML strings
    # and JSON strings. Preserve the artwork and all other snapshot contents.
    old, new = str(old_theme) + "/", str(theme.STORE) + "/"
    for build in (theme.STORE / "builds").glob("theme-*"):
        if build.is_symlink() or not (build / "theme-id").is_file():
            continue
        for name in ("hyprlock.conf", "wpaperd.toml", "desktop-options.json"):
            path = build / name
            if path.is_symlink() or not path.is_file():
                continue
            before, after = old, new
            if name != "hyprlock.conf":
                before, after = (json.dumps(s, ensure_ascii=name.endswith(".json"))[1:-1] for s in (old, new))
            data = path.read_text()
            if before in data:
                with tempfile.TemporaryDirectory(dir=build) as tmp:
                    staged = Path(tmp) / name
                    staged.write_text(data.replace(before, after))
                    staged.replace(path)


def prepare():
    old_theme = theme.CONFIG / "hypr-dots-theme"
    old_preferences = theme.CONFIG / "hypr-dots"
    preferences = old_preferences / "preferences.json"
    destination = theme.PREFERENCES_DIR / preferences.name
    # A checkout can itself be named ~/.config/hypr-dots.
    move_preferences = (preferences.is_file() and not old_preferences.is_symlink()
                        and not theme.ROOT.is_relative_to(old_preferences.resolve()))
    move_theme = old_theme.is_dir() and not old_theme.is_symlink()
    # A previous run may have exited between the directory rename and the
    # temporary link. The old generated view still identifies this migration.
    appearance = theme.STORE / "apps/hypr/appearance.lua"
    if (not os.path.lexists(old_theme) and appearance.is_symlink()
            and appearance.readlink() == old_theme / "current/hyprland.lua"):
        old_theme.symlink_to(theme.STORE, target_is_directory=True)
    resumed = old_theme.is_symlink() and old_theme.readlink() == theme.STORE
    if not (move_preferences or move_theme or resumed):
        return
    if theme.PREFERENCES_DIR.resolve().is_relative_to(theme.ROOT):
        raise ValueError("preferences directory must be outside the checkout")
    if move_theme:
        current = old_theme / "current"
        builds = old_theme / "builds"
        if (theme.ROOT.is_relative_to(old_theme.resolve()) or builds.is_symlink() or not builds.is_dir()
                or not current.is_symlink() or not current.resolve().is_relative_to(builds.resolve())):
            raise ValueError(f"Unrecognized theme directory at {old_theme}. Leaving it in place.")
        if os.path.lexists(theme.STORE):
            raise ValueError(f"Both {old_theme} and {theme.STORE} exist. Keeping both theme histories.")
    theme.PREFERENCES_DIR.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        clean_empty_preferences = ((move_theme or resumed) and old_preferences.is_dir()
                                   and not old_preferences.is_symlink()
                                   and {p.name for p in old_preferences.iterdir()} <= {".lock"})
        if move_preferences or clean_empty_preferences:
            lock(old_preferences, stack)
        if move_preferences:
            lock(theme.PREFERENCES_DIR, stack)
            if os.path.lexists(destination):
                raise ValueError(f"Both {preferences} and {destination} exist. Keeping both preferences files.")
        if move_theme:
            lock(old_theme, stack)
            old_theme.rename(theme.STORE)
            # Old app links remain usable until the linker switches them all.
            old_theme.symlink_to(theme.STORE, target_is_directory=True)
        elif resumed:
            lock(theme.STORE, stack)
        if move_theme or resumed:
            rebase_artwork(old_theme)
        if move_preferences:
            preferences.rename(destination)
        if move_preferences or clean_empty_preferences:
            if {entry.name for entry in old_preferences.iterdir()} == {".lock"}:
                (old_preferences / ".lock").unlink()
                old_preferences.rmdir()


def remove_old_notification_links():
    # Only retire links with the exact targets produced by previous linkers.
    old_store = theme.CONFIG / "hypr-dots-theme"
    view = theme.STORE / "apps/mako"
    link = theme.CONFIG / "mako"
    if link.is_symlink() and link.readlink() in (view, old_store / "apps/mako", theme.ROOT / "config/mako"):
        link.unlink()
    if view.is_dir() and not view.is_symlink():
        config = view / "config"
        if config.is_symlink() and config.readlink() in (theme.ACTIVE / "mako.conf", old_store / "current/mako.conf"):
            config.unlink()
        if not any(view.iterdir()):
            view.rmdir()


def finish():
    remove_old_notification_links()
    old_theme = theme.CONFIG / "hypr-dots-theme"
    if old_theme.is_symlink() and old_theme.readlink() == theme.STORE:
        with ExitStack() as stack:
            lock(theme.STORE, stack)
            theme.refresh(wallpaper_only=True)
            old_theme.unlink()


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["prepare"]:
            prepare()
        elif sys.argv[1:] == ["finish"]:
            finish()
        else:
            sys.exit("Usage: migrate_config.py prepare|finish")
    except (ValueError, OSError, RuntimeError) as error:
        sys.exit(f"Configuration migration: {error}")
