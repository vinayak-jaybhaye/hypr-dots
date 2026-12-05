#!/usr/bin/env python3
"""Desktop control operations shared by the settings window and session startup."""
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
import theme
import session_config

SCRIPTS = Path(__file__).resolve().parent
STATE = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "hypr-dots"
PREFERENCES = theme.PREFERENCES_DIR / "preferences.json"
EDGES = ("top", "bottom", "left", "right")
SINK = "@DEFAULT_AUDIO_SINK@"
SOURCE = "@DEFAULT_AUDIO_SOURCE@"


def run(*args, timeout=5):
    result = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or f"{Path(args[0]).name} exited with status {result.returncode}")
    return result.stdout.strip()


def previous_theme():
    current = theme.ACTIVE.resolve()
    selected = theme.selected()
    for build in (theme.STORE / "builds").glob("theme-*"):
        if build != current and (build / "theme-id").is_file():
            name = (build / "theme-id").read_text().strip()
            if name != selected and name in theme.theme_names():
                return name
    return None


def desktop_options(key):
    app = "wpaperd" if key in ("wallpaper_source", "rotation_minutes") else "hypr"
    if (theme.CONFIG / app).resolve() != (theme.STORE / "apps" / app).resolve():
        raise ValueError(f"The project {app} configuration is not linked")
    return session_config.read(theme.ACTIVE)


def desktop_option(key):
    return desktop_options(key)[key]


def save_desktop_option(key, value):
    # Share the publisher's lock so a concurrent theme switch carries the newest options.
    with (theme.STORE / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        options = desktop_options(key) | {key: value}
        if key == "lock_wallpaper":
            options["lock_background"] = "custom-image"
        options = session_config.validate(options)
        if key in ("wallpaper_source", "lock_wallpaper") and value is not None:
            path = Path(value)
            if key == "lock_wallpaper" or not path.is_dir():
                if not path.is_file() or path.suffix.lower() not in session_config.IMAGE_SUFFIXES:
                    raise ValueError("Choose an existing PNG, JPEG or WebP image")
                import gi
                gi.require_version("GdkPixbuf", "2.0")
                from gi.repository import GdkPixbuf
                GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), 1, 1, True)
        custom_image = Path(value).read_bytes() if key == "lock_wallpaper" else None
        files = theme.render(theme.selected(), options, custom_image=custom_image)
        theme.publish(files)
        if key in ("idle_minutes", "night_temperature"):
            daemon = "hypridle" if key == "idle_minutes" else "hyprsunset"
            # Upgrade the stable view of installations that linked the stock config directly.
            filename = daemon + ".conf"
            theme.symlink(theme.ACTIVE / filename, theme.STORE / "apps/hypr" / filename)
            if key == "night_temperature" and os.environ.get("WAYLAND_DISPLAY"):
                # Serialize the restart with the toggle helper and the login hook.
                with (Path(os.environ["XDG_RUNTIME_DIR"]) / "hypr-dots-night-light.lock").open("a") as lockfile:
                    fcntl.flock(lockfile, fcntl.LOCK_EX)
                    refresh_session_daemon(daemon)
            elif key == "idle_minutes":
                refresh_session_daemon(daemon)
        elif key in ("wallpaper_source", "rotation_minutes"):
            theme.refresh(wallpaper_only=True)


def refresh_session_daemon(daemon):
    display = os.environ.get("WAYLAND_DISPLAY")
    if not display:
        return
    session = ["-u", str(os.getuid()), "--env", f"WAYLAND_DISPLAY={display}", "-x"]
    for pid in theme.session_pids(session, daemon):
        proc = Path("/proc") / str(pid)
        try:
            args = (proc / "cmdline").read_bytes().rstrip(b"\0").split(b"\0")
            if len(args) != 1 or f"/{daemon}.service" in (proc / "cgroup").read_text():
                raise RuntimeError(f"Settings saved. Restart your separately managed {daemon} to apply them.")
            theme.replace_process(pid, [daemon])
        except (FileNotFoundError, ProcessLookupError):
            continue


def edge():
    if (theme.CONFIG / "waybar").resolve() != (theme.STORE / "apps/waybar").resolve():
        raise ValueError("The project Waybar configuration is not linked")
    profile = STATE / "waybar-position.jsonc"
    if not profile.exists():
        profile = theme.CONFIG / "waybar/config.jsonc"
    # Skip JSON strings when stripping JSONC comments and trailing commas.
    string = r'"(?:\\.|[^"\\])*"'
    text = re.sub(rf'({string})|//[^\n]*|/\*.*?\*/', lambda m: m[1] or " ", profile.read_text(), flags=re.S)
    text = re.sub(rf'({string})|,(?=\s*[}}\]])', lambda m: m[1] or "", text)
    profile_data = json.loads(text)
    if not isinstance(profile_data, dict):
        raise ValueError(f"Expected one Waybar profile in {profile}")
    value = profile_data.get("position")
    if value not in EDGES:
        raise ValueError(f"Unknown Waybar position in {profile}")
    return value


def preferences():
    try:
        values = json.loads(PREFERENCES.read_text())
    except FileNotFoundError:
        return {}
    if not isinstance(values, dict) or type(values.get("night_light_at_login", True)) is not bool:
        raise ValueError(f"Invalid night light preference in {PREFERENCES}")
    return values


def night_login():
    return preferences().get("night_light_at_login", True)


def save_night_login(enabled):
    if type(enabled) is not bool:
        raise ValueError("Expected a boolean night light preference")
    save_preference("night_light_at_login", enabled)


def live_video():
    saved = preferences().get("live_wallpaper_video")
    if saved is not None and (not isinstance(saved, str) or not Path(saved).is_absolute()):
        raise ValueError(f"Invalid wallpaper video path in {PREFERENCES}")
    return saved or os.environ.get("LIVEWALL_VIDEO")


def live_wallpaper_pids():
    display = os.environ.get("WAYLAND_DISPLAY")
    if not display:
        raise RuntimeError("Live wallpaper requires a Wayland session")
    return theme.session_pids(["-u", str(os.getuid()), "--env", f"WAYLAND_DISPLAY={display}", "-x"], "mpvpaper")


def live_wallpaper_playing():
    if not shutil.which("mpvpaper"):
        raise RuntimeError("Install mpvpaper to play a live wallpaper")
    return bool(live_wallpaper_pids())


def change_live_wallpaper(action, video=None):
    if action not in ("on", "off", "select", "toggle"):
        raise ValueError(f"Unknown live wallpaper action: {action}")
    # Settings and the CLI can both control the player in this Wayland session.
    display = Path(os.environ.get("WAYLAND_DISPLAY") or "").name
    directory = Path(os.environ["XDG_RUNTIME_DIR"])
    with (directory / f"hypr-dots-live-wallpaper-{display}.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        players = live_wallpaper_pids()
        if action == "toggle":
            action = "off" if players else "on"
        if action == "on" and players:
            return
        if action != "off":
            video = video if action == "select" else live_video()
            if not video:
                raise ValueError("Choose a video in Appearance → Live wallpaper first")
            path = Path(video)
            if not path.is_file() or not os.access(path, os.R_OK):
                raise ValueError(f"Cannot read wallpaper video: {path}")
            path = path.absolute()
            if action == "select":
                from gi.repository import Gio
                with path.open("rb") as stream:
                    content_type, _ = Gio.content_type_guess(str(path), stream.read(8192))
                if not Gio.content_type_is_a(content_type, "video/*"):
                    raise ValueError("Choose a video file")
            replacement = None
            if action == "on" or players:
                if not shutil.which("mpvpaper"):
                    raise RuntimeError("Install mpvpaper to play a live wallpaper")
                # Keep the current video running if the replacement fails to launch.
                replacement = theme.start_process([SCRIPTS / "livewall.sh", str(path)])
            if action == "select":
                try:
                    save_preference("live_wallpaper_video", str(path))
                except (ValueError, OSError):
                    if replacement:
                        replacement.terminate()
                    raise
        for pid in players:
            try:
                theme.stop_process(pid)
            except ProcessLookupError:
                continue
        if action == "off":
            run(SCRIPTS / "theme.py", "resume-wallpaper", timeout=15)


def screenshot_directory():
    saved = preferences().get("screenshot_directory")
    if saved is None:
        return Path.home() / "Pictures"
    if not isinstance(saved, str) or not Path(saved).is_absolute():
        raise ValueError(f"Invalid screenshot directory in {PREFERENCES}")
    return Path(saved)


def recording_directory():
    from gi.repository import GLib

    saved = preferences().get("recording_directory")
    if saved is None:
        videos = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_VIDEOS)
        return Path(videos) if videos else Path.home() / "Videos"
    if not isinstance(saved, str) or not Path(saved).is_absolute():
        raise ValueError(f"Invalid recording directory in {PREFERENCES}")
    return Path(saved)


def save_preference(key, value):
    directory = PREFERENCES.parent
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        values = preferences()
        values[key] = value
        stream = tempfile.NamedTemporaryFile(mode="w", dir=directory, delete=False)
        path = Path(stream.name)
        try:
            with stream:
                json.dump(values, stream, indent=2)
                stream.write("\n")
            path.replace(PREFERENCES)
        finally:
            path.unlink(missing_ok=True)


def night_light():
    if not shutil.which("hyprsunset"):
        raise RuntimeError("hyprsunset is unavailable")
    return run(SCRIPTS / "hyprsunset-toggle.sh", "status") == "on"


def brightness():
    # Machine-readable output: name,class,current,percent,max.
    fields = run("brightnessctl", "-c", "backlight", "-m", "info").split(",")
    return int(fields[3].rstrip("%"))


def volume():
    return round(float(run("env", "LC_ALL=C", "wpctl", "get-volume", SINK).split()[1]) * 100)


def microphone_muted():
    return "[MUTED]" in run("env", "LC_ALL=C", "wpctl", "get-volume", SOURCE)


def dnd():
    state = run("swaync-client", "--get-dnd", "--skip-wait")
    if state not in ("true", "false"):
        raise RuntimeError("SwayNC is unavailable")
    return state == "true"


def acquire_idle_inhibitor():
    """Keep the returned FD list alive to hold logind's idle inhibitor."""
    from gi.repository import Gio, GLib

    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    _, fds = bus.call_with_unix_fd_list_sync(
        "org.freedesktop.login1", "/org/freedesktop/login1",
        "org.freedesktop.login1.Manager", "Inhibit",
        GLib.Variant("(ssss)", ("idle", "Hypr Dots Settings", "Keep awake", "block")),
        GLib.VariantType.new("(h)"), Gio.DBusCallFlags.NONE, 3000, None, None)
    return fds


def start_session():
    try:
        enabled = night_login()
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        enabled = True
    if enabled:
        run(SCRIPTS / "hyprsunset-toggle.sh", "on")


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["login"]:
            start_session()
        elif sys.argv[1:] == ["toggle-live-wallpaper"]:
            change_live_wallpaper("toggle")
        elif sys.argv[1:] == ["screenshot-directory"]:
            print(screenshot_directory())
        elif sys.argv[1:] == ["live-video"]:
            video = live_video()
            if not video:
                raise ValueError("Choose a video in Appearance → Live wallpaper first")
            print(video)
        else:
            sys.exit("Usage: desktop_controls.py login|toggle-live-wallpaper|live-video|screenshot-directory")
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
