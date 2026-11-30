#!/usr/bin/env python3
"""Exercise settings in a disposable XDG home. Pass --gtk to also exercise the window."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "scripts"))
import desktop_controls as controls
import theme

GUI = "--gtk" in sys.argv
if GUI:
    sys.argv.remove("--gtk")


class SettingsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.bin = self.home / "bin"
        self.bin.mkdir()
        config = self.home / "config with spaces"
        store = config / "hypr-dots-preferences/theme"
        state = self.home / "state/hypr-dots"
        self.prefs = config / "hypr-dots-preferences/preferences.json"
        self.enterContext(patch.dict(os.environ, {
            "HOME": str(self.home), "PATH": str(self.bin) + ":" + os.environ["PATH"],
            "XDG_CONFIG_HOME": str(config), "XDG_STATE_HOME": str(state.parent),
            "XDG_DATA_HOME": str(self.home / "data"), "HYPRLAND_INSTANCE_SIGNATURE": "",
            "HYPR_DOTS": str(ROOT),
        }))
        self.enterContext(patch.multiple(theme, CONFIG=config, STORE=store, ACTIVE=store / "current"))
        self.enterContext(patch.multiple(controls, STATE=state, PREFERENCES=self.prefs))

    def command(self, name, body):
        path = self.bin / name
        path.write_text("#!/bin/sh\n" + body + "\n")
        path.chmod(0o755)

    def install(self):
        subprocess.run([ROOT / "link-configs.sh"], check=True, stdout=subprocess.DEVNULL)

    def test_preferences_and_login(self):
        with patch.object(controls, "run") as run:
            controls.start_session()
            run.assert_called_once_with(controls.SCRIPTS / "hyprsunset-toggle.sh", "on")
            self.assertFalse(self.prefs.exists())
            self.prefs.parent.mkdir(parents=True)
            self.prefs.write_text('{"another_setting": 7}')
            controls.save_night_login(False)
            self.assertEqual(json.loads(self.prefs.read_text()), {"another_setting": 7, "night_light_at_login": False})
            run.reset_mock()
            controls.start_session()
            run.assert_not_called()
            self.prefs.write_text('{"night_light_at_login":"off"}')
            with self.assertRaises(ValueError):
                controls.save_night_login(True)
            self.assertEqual(self.prefs.read_text(), '{"night_light_at_login":"off"}')
            with patch("sys.stderr"):
                controls.start_session()
            run.assert_called_once()

    def test_theme_and_edge_owners(self):
        self.install()
        self.assertEqual(controls.edge(), "bottom")
        profile = theme.CONFIG / "waybar/config.jsonc"
        profile.unlink()
        profile.write_text('{"note":"// keep /* strings */", /* first */ "position": "left", // last\n}')
        self.assertEqual(controls.edge(), "left")
        self.assertIsNone(controls.previous_theme())
        with patch.dict(os.environ, WAYLAND_DISPLAY=""):
            for name, previous in (("fjord", theme.DEFAULT), ("dune", "fjord")):
                controls.run(controls.SCRIPTS / "theme.py", "use", name)
                self.assertEqual(controls.previous_theme(), previous)
            for edge in controls.EDGES:
                controls.run(controls.SCRIPTS / "waybar-position.sh", edge)
                self.assertEqual(controls.edge(), edge)
        self.assertFalse(self.prefs.exists())
        (theme.CONFIG / "waybar").unlink()
        with self.assertRaises(ValueError):
            controls.edge()

    def test_session_options_follow_theme_and_native_views(self):
        self.install()
        self.enterContext(patch.dict(os.environ, WAYLAND_DISPLAY=""))
        folder = self.home / 'my "wallpapers"'
        folder.mkdir()
        image = folder / "sample.png"
        image.write_bytes((theme.THEMES / "fjord/wallpaper.png").read_bytes())
        idle = theme.CONFIG / "hypr/hypridle.conf"
        lock = theme.CONFIG / "hypr/hyprlock.conf"
        def wallpaper():
            settings = theme.read_toml(theme.CONFIG / "wpaperd/config.toml")["any"]
            self.assertEqual(settings.pop("exec"), str(ROOT / "scripts/lock_wallpapers.py"))
            return settings

        # Upgrade the old installed link on the first timer edit.
        theme.symlink(ROOT / "config/hypr/hypridle.conf", idle)
        controls.save_desktop_option("idle_minutes", [3, 7, 25])
        self.assertIn("$suspend_seconds = 1500", idle.read_text())
        controls.save_desktop_option("wallpaper_source", str(folder))
        controls.save_desktop_option("rotation_minutes", 32)
        self.assertEqual(wallpaper(), {"path": str(folder), "duration": "32m"})
        controls.save_desktop_option("lock_background", "desktop-screenshot")
        controls.run(controls.SCRIPTS / "theme.py", "use", "fjord")
        controls.save_desktop_option("hide_lock_cursor", False)
        controls.save_desktop_option("wallpaper_source", str(image))
        self.assertEqual(wallpaper(), {"path": str(image)})
        self.assertEqual(controls.previous_theme(), theme.DEFAULT)
        controls.run(controls.SCRIPTS / "theme.py", "init")
        self.assertIn("$theme_image = screenshot", lock.read_text())
        self.assertIn("hide_cursor = false", lock.read_text())
        previous = theme.ACTIVE.resolve()
        for key, value in (("idle_minutes", [10, 8, 15]), ("rotation_minutes", 0),
                           ("wallpaper_source", str(folder / "missing.png"))):
            with self.assertRaises(ValueError):
                controls.save_desktop_option(key, value)
        self.assertEqual(theme.ACTIVE.resolve(), previous)
        controls.save_desktop_option("wallpaper_source", None)
        self.assertEqual(wallpaper(), {"path": str(theme.ACTIVE / "wallpapers"), "duration": "32m"})

    def test_lock_wallpapers(self):
        self.install()
        self.enterContext(patch.dict(os.environ, WAYLAND_DISPLAY=""))
        lock = theme.CONFIG / "hypr/hyprlock.conf"
        image = self.home / "lock #1 $image.png"
        artwork = (theme.THEMES / "fjord/wallpaper.png").read_bytes()
        image.write_bytes(artwork)
        controls.save_desktop_option("lock_wallpaper", str(image))
        self.assertEqual(controls.desktop_option("lock_background"), "custom-image")
        self.assertIn(str(theme.ACTIVE / "custom-lock.png"), lock.read_text())
        image.unlink()
        controls.run(controls.SCRIPTS / "theme.py", "use", "dune")
        self.assertEqual((theme.ACTIVE / "custom-lock.png").read_bytes(), artwork)
        before = theme.ACTIVE.resolve()
        with self.assertRaises(ValueError):
            controls.save_desktop_option("lock_wallpaper", str(image))
        self.assertEqual(theme.ACTIVE.resolve(), before)

        controls.save_desktop_option("lock_background", "desktop-wallpaper")
        include = theme.STORE / "lock-outputs.conf"
        self.assertIn(f"source = {include}", lock.read_text())
        self.assertEqual(include.read_text(), "")
        links = self.home / "state/wpaperd/wallpapers"
        links.mkdir(parents=True)
        hook = theme.read_toml(theme.CONFIG / "wpaperd/config.toml")["any"]["exec"]
        for output, name in (("eDP-1", "fjord"), ("DP-2", "dune")):
            source = theme.THEMES / name / "wallpaper.png"
            (links / output).symlink_to(source)
            controls.run(hook, output, source)
        for entry in links.iterdir():
            self.assertIn(f"monitor = {entry.name}\n  path = {entry}", include.read_text())
        first = links / "eDP-1"
        first.unlink()
        first.symlink_to(theme.THEMES / "dune/wallpaper.png")
        modified = include.stat().st_mtime_ns
        controls.run(hook, first.name, first.resolve())
        self.assertEqual(include.stat().st_mtime_ns, modified)
        controls.save_desktop_option("lock_background", "theme")
        self.assertNotIn(str(include), lock.read_text())
        self.assertIn(str(theme.ACTIVE / "wallpapers/0.png"), lock.read_text())
        controls.save_desktop_option("lock_background", "custom-image")
        self.assertEqual((theme.ACTIVE / "custom-lock.png").read_bytes(), artwork)

    def mock_recorder(self, program="wf-recorder"):
        recorder = self.bin / program
        recorder.write_text(f"#!{sys.executable}\n" + """import json, os, signal, sys, time
from pathlib import Path
portal = Path(sys.argv[0]).name == "gpu-screen-recorder"
output = Path(sys.argv[sys.argv.index("-o" if portal else "-f") + 1])
stopped = False
def stop(*args):
    global stopped
    stopped = True
signal.signal(signal.SIGINT, stop)
Path(os.environ["HOME"], "recorder-args").write_text(json.dumps(sys.argv[1:]))
if portal:
    while not Path(os.environ["HOME"], "portal-approved").exists():
        if stopped:
            sys.exit(1)
        time.sleep(.02)
    output.write_bytes(b"header")
while not stopped:
    time.sleep(.02)
output.write_bytes(b"finalized")
""")
        recorder.chmod(0o755)

    def test_recording_lifecycle(self):
        from gi.repository import GLib
        from unittest.mock import Mock
        from settings_app.recording import Recorder

        app = Mock()
        app.get_windows.return_value = [object()]
        recorder = Recorder(app)
        self.mock_recorder()
        folder = self.home / "video clips & demos"
        controls.save_preference("recording_directory", str(folder))
        controls.save_night_login(False)
        self.assertEqual(controls.recording_directory(), folder)
        args_file = self.home / "recorder-args"

        def wait(check):
            end = time.monotonic() + 5
            while time.monotonic() < end:
                while GLib.MainContext.default().iteration(False):
                    pass
                if check():
                    return
                time.sleep(.02)
            self.fail(f"Recorder did not reach expected state ({recorder.phase}, {recorder.message})")

        self.command("slurp", "exit 1")
        recorder.start(folder, False)
        wait(lambda: recorder.phase == "idle")
        self.assertFalse(folder.exists())
        self.assertEqual(recorder.message, "")
        self.command("slurp", "echo '20,30 300x200'")
        for monitor, target in (("test-panel", ["-o", "test-panel"]), (None, ["-g", "20,30 300x200"])):
            with self.subTest(target=target):
                recorder.start(folder, True, monitor)
                wait(args_file.exists)
                args = json.loads(args_file.read_text())
                self.assertEqual(args[:2], target)
                self.assertIn("--audio", args)
                output = Path(args[args.index("-f") + 1])
                self.assertEqual(output.parent, folder)
                self.assertEqual(output.suffix, ".mp4")
                recorder.start(folder, True, monitor)
                recorder.stop()
                wait(lambda: recorder.phase == "idle")
                self.assertIn(str(output), recorder.message)
                self.assertEqual(output.read_bytes(), b"finalized")
                args_file.unlink()
        self.command("wf-recorder", "echo 'capture failed' >&2; exit 1")
        recorder.start(folder, False, "test-panel")
        wait(lambda: recorder.phase == "idle")
        self.assertIn("capture failed", recorder.message)
        self.assertEqual(len(list(folder.iterdir())), 2)
        recorder.start(output, False, "test-panel")
        self.assertEqual(recorder.phase, "idle")

        self.mock_recorder("gpu-screen-recorder")
        recorder.start(folder, False, portal=True)
        wait(args_file.exists)
        self.assertEqual(recorder.phase, "sharing")
        self.assertNotIn("-a", json.loads(args_file.read_text()))
        # Shutdown can end the event loop before child-exit callbacks run.
        event, shutdown = app.connect.call_args.args
        self.assertEqual(event, "shutdown")
        shutdown(app)
        self.assertFalse(recorder.output.exists())
        wait(lambda: recorder.phase == "idle")
        self.assertEqual(recorder.portal_watch, 0)
        args_file.unlink()
        recorder.start(folder, True, portal=True)
        wait(args_file.exists)
        args = json.loads(args_file.read_text())
        self.assertEqual(args[args.index("-w") + 1], "portal")
        self.assertEqual(args[args.index("-restore-portal-session") + 1], "no")
        self.assertEqual(args[args.index("-a") + 1], "default_output")
        (self.home / "portal-approved").touch()
        wait(lambda: recorder.phase == "recording")
        recorder.stop()
        wait(lambda: recorder.phase == "idle")
        self.assertEqual(recorder.output.read_bytes(), b"finalized")
        self.command("gpu-screen-recorder", "echo 'picker canceled by the user' >&2; exit 1")
        recorder.start(folder, False, portal=True)
        wait(lambda: recorder.phase == "idle")
        self.assertIn("cancelled", recorder.message)
        self.assertFalse(recorder.output.exists())
        self.assertEqual(app.hold.call_count, app.release.call_count)

    def test_screenshot_modes_and_saved_directory(self):
        self.install()
        self.enterContext(patch.dict(os.environ, XDG_RUNTIME_DIR=str(self.home)))
        helper = theme.CONFIG / "hypr/scripts/screenshot.sh"
        self.command("slurp", 'echo "12,34 56x78"')
        self.command("grim", 'echo "$*" > "$HOME/geometry"; printf image')
        self.command("wl-copy", 'cat > "$HOME/clipboard"')
        self.command("notify-send", "exit 0")
        controls.run(helper, "full")
        self.assertEqual(list((self.home / "Pictures").glob("*.png"))[0].read_bytes(), b"image")
        self.assertFalse(self.prefs.exists())

        folder = self.home / "screen shots & captures"
        controls.save_preference("screenshot_directory", str(folder))
        controls.run(helper, "region")
        self.assertEqual(len(list(folder.glob("*.png"))), 1)
        self.assertEqual((self.home / "geometry").read_text().strip(), "-g 12,34 56x78 -")
        clipboard = self.home / "clipboard"
        self.assertEqual(clipboard.read_bytes(), b"image")
        clipboard.unlink()
        controls.run(helper, "clipboard")
        self.assertEqual(clipboard.read_bytes(), b"image")
        self.assertEqual(len(list(folder.iterdir())), 1)

        clipboard.write_bytes(b"previous")
        self.command("slurp", "exit 1")
        controls.run(helper, "region")
        self.assertEqual(clipboard.read_bytes(), b"previous")
        self.command("grim", "exit 2")
        with self.assertRaises(RuntimeError):
            controls.run(helper, "full")
        self.assertEqual(len(list(folder.iterdir())), 1)

    def test_live_wallpaper_selection_and_playback(self):
        self.install()
        display = f"live-test-{os.getpid()}"
        self.enterContext(patch.dict(os.environ, WAYLAND_DISPLAY=display, XDG_RUNTIME_DIR=str(self.home),
                                     LIVEWALL_VIDEO="", LIVEWALL_OUTPUT="DP-2"))
        player = self.bin / "mpvpaper"
        player.write_text(f"#!{sys.executable}\nimport time,sys\n"
                          "if sys.argv[-1].endswith('broken.mp4'): sys.exit(1)\ntime.sleep(45)\n")
        player.chmod(0o755)
        first = self.home / "video #1's.mp4"
        second = self.home / "second video.webm"
        broken = self.home / "broken.mp4"
        for path in (first, second, broken):
            path.touch()
        with self.assertRaisesRegex(ValueError, "Choose a video"):
            controls.change_live_wallpaper("on")
        with patch("shutil.which", return_value=None):
            controls.change_live_wallpaper("select", first)
            self.assertEqual(controls.live_video(), str(first))
            with self.assertRaisesRegex(RuntimeError, "Install mpvpaper"):
                controls.change_live_wallpaper("on")
        self.assertFalse(controls.live_wallpaper_playing())
        with subprocess.Popen([player], env=os.environ | {"WAYLAND_DISPLAY": display + "-other"}) as other:
            try:
                controls.run(controls.SCRIPTS / "toggle-livewall.sh")
                pid, = controls.live_wallpaper_pids()
                args = (Path("/proc") / str(pid) / "cmdline").read_bytes().split(b"\0")
                self.assertEqual(args[-3:-1], [b"DP-2", os.fsencode(first)])
                self.assertIn(b"--panscan=1", args[args.index(b"-o") + 1].split())
                controls.change_live_wallpaper("on")
                with self.assertRaises(RuntimeError):
                    controls.change_live_wallpaper("select", broken)
                self.assertEqual(controls.live_wallpaper_pids(), [pid])
                self.assertEqual(controls.live_video(), str(first))
                controls.change_live_wallpaper("select", second)
                self.assertEqual(len(controls.live_wallpaper_pids()), 1)
                self.assertNotIn(pid, controls.live_wallpaper_pids())
                marker = theme.STORE / ("pending-wallpaper-" + display)
                marker.touch()
                controls.change_live_wallpaper("off")
                self.assertFalse(marker.exists())
                self.assertFalse(controls.live_wallpaper_playing())
                self.assertEqual(controls.run(controls.SCRIPTS / "desktop_controls.py", "live-video"), str(second))
                self.assertIsNone(other.poll())
            finally:
                other.terminate()
                controls.change_live_wallpaper("off")

    def test_night_light_session_operations(self):
        # Linux keeps the script name in /proc for the lifetime of its interpreter.
        daemon = self.bin / "hyprsunset"
        daemon.write_text(f"#!{sys.executable}\nimport time\ntime.sleep(20)\n")
        daemon.chmod(0o755)
        helper = controls.SCRIPTS / "hyprsunset-toggle.sh"
        with patch.dict(os.environ, WAYLAND_DISPLAY=f"hypr-dots-test-{os.getpid()}", XDG_RUNTIME_DIR=str(self.home)):
            try:
                self.assertFalse(controls.night_light())
                for _ in range(2):
                    controls.run(helper, "on")
                    self.assertTrue(controls.night_light())
                pids = controls.run("pgrep", "-u", str(os.getuid()), "--env",
                                    "WAYLAND_DISPLAY=" + os.environ["WAYLAND_DISPLAY"], "-x", "hyprsunset")
                self.assertEqual(len(pids.splitlines()), 1)
            finally:
                controls.run(helper, "off")
            controls.run(helper, "off")
            self.assertFalse(controls.night_light())

    def test_night_temperature_persists_and_refreshes_only_a_running_daemon(self):
        self.install()
        config = theme.CONFIG / "hypr/hyprsunset.conf"
        theme.symlink(ROOT / "config/hypr/hyprsunset.conf", config)
        self.enterContext(patch.dict(os.environ, WAYLAND_DISPLAY=f"night-test-{os.getpid()}",
                                     XDG_RUNTIME_DIR=str(self.home)))
        replace = self.enterContext(patch.object(theme, "replace_process"))
        self.assertEqual(controls.desktop_option("night_temperature"), 3000)
        controls.save_desktop_option("night_temperature", 4100)
        replace.assert_not_called()
        self.assertEqual(config.resolve(), (theme.ACTIVE / "hyprsunset.conf").resolve())
        self.assertIn("$night_temperature = 4100", config.read_text())
        self.assertIn("time = 21:00", config.read_text())
        self.assertIn("gamma = 0.85", config.read_text())

        # A process with the daemon's name in a private display, with no display access.
        daemon = self.bin / "hyprsunset"
        daemon.symlink_to("/usr/bin/cat")
        with subprocess.Popen([daemon], stdin=subprocess.PIPE) as proc:
            try:
                controls.save_desktop_option("night_temperature", 4700)
                replace.assert_called_once_with(proc.pid, ["hyprsunset"])
            finally:
                proc.terminate()
        controls.run(controls.SCRIPTS / "theme.py", "use", "fjord", "--no-reload")
        self.assertEqual(controls.desktop_option("night_temperature"), 4700)
        self.assertIn("$night_temperature = 4700", config.read_text())
        for invalid in (999, 6501, True, "4500"):
            with self.assertRaises(ValueError):
                controls.save_desktop_option("night_temperature", invalid)
        self.assertEqual(controls.desktop_option("night_temperature"), 4700)

    @unittest.skipUnless(GUI, "use --gtk with a display to exercise the window")
    def test_window_controls(self):
        import cairo
        from settings_app.window import KeepAwake, Settings
        from settings_app.recording import Recorder
        from gi.repository import Adw, GLib, Gtk

        self.install()
        self.command("pgrep", "exit 1")
        self.command("pkill", "exit 1")
        self.command("wpaperctl", 'echo "$*" >> "$HOME/wallpaper-calls"')
        self.command("wpctl", """case "$1 $2" in
            'get-volume @DEFAULT_AUDIO_SINK@') echo 'Volume: 0.55';;
            'get-volume @DEFAULT_AUDIO_SOURCE@') echo 'Volume: 1.00 [MUTED]';;
            *) echo "$*" >> "$HOME/audio-writes";;
        esac""")
        self.command("brightnessctl", """case "$*" in
            *info) echo 'panel,backlight,35,35%,100';;
            *) echo "$*" >> "$HOME/light-writes";;
        esac""")
        notices = self.home / "notices"
        history = self.home / "history"
        notices.write_text(json.dumps([{"id": 42, "app_name": "Files", "summary": "Saved <draft>",
                                       "body": "<b>report</b> &amp; notes", "actions": {"-open": "Open file"}}]))
        history.write_text("[]")
        self.command("makoctl", """case "$*" in
            mode) echo default; [ ! -f "$HOME/dnd" ] || echo do-not-disturb;;
            'mode -a do-not-disturb') touch "$HOME/dnd";;
            'mode -r do-not-disturb') rm -f "$HOME/dnd";;
            'list -j') cat "$HOME/notices";;
            'history -j') cat "$HOME/history";;
            'invoke -n 42 -- -open') touch "$HOME/opened";;
            'dismiss -n 42') cp "$HOME/notices" "$HOME/history"; echo '[]' > "$HOME/notices";;
            restore) cp "$HOME/history" "$HOME/notices"; echo '[]' > "$HOME/history";;
            *) exit 1;;
        esac""")

        callback_errors = []
        self.enterContext(patch.object(sys, "excepthook", lambda kind, err, tb: callback_errors.append(err)))
        app = Adw.Application(application_id="io.github.hyprdots.Settings.Test")
        app.keep_awake = KeepAwake(app)
        app.register()
        window = Settings(app, Recorder(app))
        self.addCleanup(window.close)
        window.present()

        def until(check):
            deadline = time.monotonic() + 8
            context = GLib.MainContext.default()
            while time.monotonic() < deadline:
                while context.iteration(False):
                    pass
                if not (window.reading or window.pending_writes or window.debounce) and check():
                    return
                time.sleep(0.02)
            self.fail("Window did not reach expected state")

        def row(key):
            return window.readers[key][3]

        def descendants(widget):
            for child in widget:
                yield child
                yield from descendants(child)

        def scale(key):
            return next(w for w in descendants(row(key)) if isinstance(w, Gtk.Scale))

        until(lambda: row("Theme").get_sensitive())
        self.command("hyprctl", """echo '[{"modmask":65,"key":"Return","description":"Open terminal"},
            {"submap":"opacity","keycode":42,"dispatcher":"exec","arg":"custom <action>"}]'""")
        window.tabs.set_visible_child_name("shortcuts")
        shortcuts = window.shortcuts
        until(lambda: len(shortcuts.rows) == 2)
        self.assertEqual(shortcuts.rows[0][1].get_subtitle(), "Super + Shift + Enter")
        self.assertEqual(shortcuts.rows[1][1].get_title(), "exec custom <action>")
        shortcuts.search.set_text("shift+Win+Enter")
        until(lambda: not shortcuts.rows[1][1].get_visible())
        self.assertTrue(shortcuts.rows[0][1].get_visible())
        shortcuts.search.set_text("opacity")
        until(lambda: not shortcuts.rows[0][1].get_visible())
        self.assertTrue(shortcuts.rows[1][1].get_visible())
        self.command("hyprctl", "exit 1")
        window.refresh()
        until(lambda: bool(shortcuts.error))
        self.assertFalse(shortcuts.rows)
        self.command("hyprctl", """echo '[{"submap":"opacity","key":"escape","description":"Exit submap"}]'""")
        window.refresh()
        until(lambda: len(shortcuts.rows) == 1 and shortcuts.search.get_sensitive())
        self.assertTrue(shortcuts.rows[0][1].get_visible())
        window.tabs.set_visible_child_name("appearance")
        until(lambda: row("Theme").get_sensitive())
        self.assertEqual(theme.selected(), theme.DEFAULT)
        self.assertFalse(controls.STATE.exists())
        self.assertFalse(window.restore.get_visible())
        buttons = [w for w in descendants(window.wall_row) if isinstance(w, Gtk.Button)]
        for action, label in (("next", "Next wallpaper"), ("previous", "Previous wallpaper")):
            next(b for b in buttons if b.get_tooltip_text() == label).emit("clicked")
            until(lambda: action in (self.home / "wallpaper-calls").read_text().splitlines())
        from gi.repository import Gio
        from unittest.mock import Mock
        source_buttons = [w for w in descendants(row("wallpaper_source")) if isinstance(w, Gtk.Button)]
        picker = Mock()
        image = theme.THEMES / "fjord/wallpaper.png"
        picker.open_finish.return_value = Gio.File.new_for_path(str(image))
        with patch("settings_app.session.Gtk.FileDialog", return_value=picker):
            next(b for b in source_buttons if b.get_tooltip_text() == "Choose a wallpaper image").emit("clicked")
            _, _, selected, directory = picker.open.call_args.args
            selected(picker, None, directory)
        until(lambda: row("wallpaper_source").get_subtitle() == str(image))
        next(b for b in source_buttons if b.get_tooltip_text() == "Use the theme’s wallpapers").emit("clicked")
        until(lambda: controls.desktop_option("wallpaper_source") is None)
        row("Theme").set_selected(window.theme_names.index("dune"))
        until(lambda: window.previous == theme.DEFAULT)
        row("Bar position").set_selected(controls.EDGES.index("right"))
        until(lambda: controls.edge() == "right")
        self.assertEqual(window.preview.key[2], "right")
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 480, 140)
        window.preview.draw_preview(window.preview, cairo.Context(surface), 480, 140)
        self.assertTrue(any(surface.get_data()))
        window.restore.emit("activated")
        until(lambda: theme.selected() == theme.DEFAULT)
        window.tabs.set_visible_child_name("display")
        until(lambda: row("Start enabled at login").get_active())
        row("idle_minutes").emit("activated")
        dialog = window.get_visible_dialog()
        fields = [w for w in descendants(dialog.get_extra_child()) if isinstance(w, Adw.SpinRow)]
        self.assertEqual([field.get_value() for field in fields], [5, 10, 11])
        fields[0].set_value(12)
        self.assertFalse(dialog.get_response_enabled("save"))
        fields[0].set_value(3)
        dialog.emit("response", "save")
        dialog.force_close()
        until(lambda: controls.desktop_option("idle_minutes") == [3, 10, 11])
        row("Background").set_selected(1)
        until(lambda: controls.desktop_option("lock_background") == "desktop-screenshot")
        row("Background").set_selected(2)
        until(lambda: controls.desktop_option("lock_background") == "desktop-wallpaper")
        with patch("settings_app.session.Gtk.FileDialog", return_value=picker):
            row("Background").set_selected(3)
            self.assertEqual(row("Background").get_selected(), 2)
            _, _, selected, directory = picker.open.call_args.args
            selected(picker, None, directory)
        until(lambda: row("Background").get_selected() == 3)
        self.assertEqual(controls.desktop_option("lock_wallpaper"), str(image))
        with patch.object(controls, "acquire_idle_inhibitor", return_value=object()) as acquire:
            row("Keep awake").set_active(True)
            until(lambda: app.keep_awake.lock is not None)
            acquire.assert_called_once()
        self.assertEqual(row("Brightness").get_subtitle(), "35%")
        self.assertFalse(self.prefs.exists())
        self.assertFalse((self.home / "light-writes").exists())
        self.assertEqual(row("Night light temperature").get_subtitle(), "3000 K")
        scale("Night light temperature").set_value(4300)
        until(lambda: controls.desktop_option("night_temperature") == 4300)
        self.assertEqual(row("Night light temperature").get_subtitle(), "4300 K")
        self.assertFalse(row("Night light now").get_active())
        scale("Brightness").set_value(45)
        scale("Brightness").set_value(46)
        until(lambda: (self.home / "light-writes").exists())
        self.assertEqual((self.home / "light-writes").read_text().splitlines(), ["-c backlight set 46%"])
        row("Start enabled at login").set_active(False)
        until(lambda: not controls.night_login())
        window.tabs.set_visible_child_name("sound")
        until(lambda: row("Mute microphone").get_active())
        self.assertEqual(row("Output volume").get_subtitle(), "55%")
        self.assertFalse((self.home / "audio-writes").exists())
        scale("Output volume").set_value(65)
        until(lambda: (self.home / "audio-writes").exists())
        self.assertEqual((self.home / "audio-writes").read_text().strip(), "set-volume @DEFAULT_AUDIO_SINK@ 65%")
        row("Do Not Disturb").set_active(True)
        until(lambda: controls.dnd())
        (self.home / "dnd").unlink()
        until(lambda: not row("Do Not Disturb").get_active())
        center = window.notification_center
        notice = center.rows[0]
        self.assertEqual(notice.get_title(), "Saved <draft>")
        self.assertFalse(notice.get_use_markup())
        notice.emit("activated")
        dialog = window.get_visible_dialog()
        self.assertEqual(dialog.get_body(), "Files\n\nreport & notes")
        self.assertEqual(dialog.get_response_label("action-0"), "Open file")
        dialog.emit("response", "action-0")
        dialog.force_close()
        until(lambda: (self.home / "opened").exists())
        next(w for w in descendants(notice) if isinstance(w, Gtk.Button)).emit("clicked")
        until(lambda: center.message.get_title() == "No current notifications")
        center.views.set_active_name("history")
        until(lambda: center.restore.get_visible() and len(center.rows) == 1)
        center.rows[0].emit("activated")
        dialog = window.get_visible_dialog()
        self.assertFalse(dialog.has_response("action-0"))
        dialog.force_close()
        center.restore.emit("activated")
        until(lambda: center.message.get_title() == "No notification history")
        center.views.set_active_name("list")
        until(lambda: len(center.rows) == 1)
        notices.write_text("invalid json")
        window.refresh()
        until(lambda: not center.rows and center.message.get_title() == "Could not read notifications from Mako")
        self.assertTrue(row("Do Not Disturb").get_sensitive())
        notices.write_text("[]")
        window.refresh()
        until(lambda: center.message.get_title() == "No current notifications")
        row("Mute microphone").set_active(False)
        until(lambda: (self.home / "audio-writes").exists())
        self.assertIn("set-mute @DEFAULT_AUDIO_SOURCE@ 0", (self.home / "audio-writes").read_text())
        self.command("wpctl", "exit 2")
        window.refresh()
        until(lambda: not row("Output volume").get_sensitive())
        self.assertTrue(row("Do Not Disturb").get_sensitive())

        # Close the window during capture and stop from a freshly opened one.
        self.mock_recorder("gpu-screen-recorder")
        folder = self.home / "recorded clips"
        folder.mkdir()
        window.tabs.set_visible_child_name("display")
        group = window.recording
        dialog = Mock()
        dialog.select_folder_finish.return_value = Gio.File.new_for_path(str(folder))
        group.folder_selected(dialog, None)
        self.assertEqual(controls.recording_directory(), folder)
        group.area.set_selected(2)
        group.audio.set_active(True)
        group.button.emit("clicked")
        until(lambda: group.recorder.phase == "sharing" and (self.home / "recorder-args").exists())
        self.assertFalse(group.button.get_sensitive())
        (self.home / "portal-approved").touch()
        until(lambda: group.recorder.phase == "recording" and (self.home / "recorder-args").exists())
        window.close()
        window = Settings(app, group.recorder)
        self.addCleanup(window.close)
        window.present()
        self.assertEqual(window.tabs.get_visible_child_name(), "display")
        self.assertEqual(window.recording.button.get_label(), "Stop recording")
        self.assertEqual(window.recording.area.get_selected(), 2)
        self.assertTrue(window.recording.audio.get_active())
        until(lambda: row("Keep awake").get_active())
        row("Keep awake").set_active(False)
        self.assertFalse(app.keep_awake.enabled())
        window.recording.button.emit("clicked")
        until(lambda: group.recorder.phase == "idle")
        self.assertEqual(group.recorder.output.read_bytes(), b"finalized")
        window.tabs.set_visible_child_name("appearance")
        until(lambda: row("live_wallpaper_video").get_sensitive())
        video = self.home / "my wallpaper.webm"
        video.touch()
        picker.open_finish.return_value = Gio.File.new_for_path(str(video))
        with patch("settings_app.session.Gtk.FileDialog", return_value=picker):
            row("live_wallpaper_video").emit("activated")
            _, _, selected, directory = picker.open.call_args.args
            selected(picker, None, directory)
        until(lambda: row("live_wallpaper_video").get_subtitle() == str(video))
        with patch.object(controls, "change_live_wallpaper") as change:
            row("Play live wallpaper").set_active(True)
            until(lambda: change.called)
            change.assert_called_once_with("on")
        window.tabs.set_visible_child_name("display")
        until(lambda: row("screenshot_directory").get_subtitle() == str(self.home / "Pictures"))
        shots = self.home / "screenshots"
        shots.mkdir()
        dialog = Mock()
        dialog.select_folder_finish.return_value = Gio.File.new_for_path(str(shots))
        with patch("settings_app.screenshots.Gtk.FileDialog", return_value=dialog):
            row("screenshot_directory").emit("activated")
            dialog.select_folder.call_args.args[2](dialog, None)
        until(lambda: controls.screenshot_directory() == shots and row("screenshot_directory").get_subtitle() == str(shots))
        self.command("notify-send", "exit 0")
        self.command("grim", "printf screenshot")
        save = next(w for w in descendants(window.tabs.get_visible_child())
                    if isinstance(w, Adw.ActionRow) and w.get_title() == "Save full screen")
        save.emit("activated")
        self.assertFalse(window.get_visible())
        until(lambda: window.get_visible() and len(list(shots.glob("*.png"))) == 1)
        self.command("slurp", "exit 1")
        region = next(w for w in descendants(window.tabs.get_visible_child())
                      if isinstance(w, Adw.ActionRow) and w.get_title() == "Save and copy a region")
        region.emit("activated")
        until(window.get_visible)
        self.assertEqual(len(list(shots.iterdir())), 1)
        self.assertEqual(callback_errors, [])


if __name__ == "__main__":
    unittest.main()
