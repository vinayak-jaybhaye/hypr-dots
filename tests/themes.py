#!/usr/bin/env python3
"""Exercise public theme commands and installed application entry points in a temporary home."""
import json
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ThemeTests(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.home = Path(sandbox.name)
        self.repo = self.home / "renamed checkout"
        self.config = self.home / "config with spaces"
        self.current = self.config / "hypr-dots-preferences/theme/current"
        for folder in ("config", "scripts", "themes"):
            shutil.copytree(ROOT / folder, self.repo / folder, symlinks=True)
        self.env = os.environ | {
            "HOME": str(self.home), "XDG_CONFIG_HOME": str(self.config),
            "XDG_DATA_HOME": str(self.home / "data"),
            "XDG_RUNTIME_DIR": str(self.home), "WAYLAND_DISPLAY": "",
            "HYPRLAND_INSTANCE_SIGNATURE": "", "DBUS_SESSION_BUS_ADDRESS": "disabled:",
        }
        self.cli = self.repo / "scripts/theme.py"
        self.command(ROOT / "link-configs.sh", env=self.env | {"HYPR_DOTS": str(self.repo)})

    def command(self, *args, env=None, ok=True):
        result = subprocess.run(args, env=env or self.env, capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode == 0, ok, (args, result.stdout, result.stderr))
        return result.stdout.strip()

    def test_each_theme_and_native_configs(self):
        names = self.command(self.cli, "list").splitlines()
        manifests = (self.repo / "themes").glob("*/theme.toml")
        self.assertEqual(names, sorted(path.parent.name for path in manifests))
        self.assertIn("catppuccin-mocha", names)
        for name in names:
            with self.subTest(name=name):
                self.command(self.cli, "use", name)
                self.assertEqual(self.command(self.cli, "current"), name)
                build = self.current.resolve()
                self.command(self.cli, "init")
                self.assertEqual(self.current.resolve(), build)
                theme = tomllib.loads((self.repo / "themes" / name / "theme.toml").read_text())
                colors = theme["palette"]
                for path, color in (
                    ("waybar/theme.css", "base"), ("wofi/style.css", "base"),
                    ("hypr/appearance.lua", "mauve"), ("swaync/style.css", "red"),
                    ("kitty/kitty.conf", "blue"), ("foot/foot.ini", "blue"),
                ):
                    self.assertIn(colors[color], (self.config / path).read_text())
                calendar = json.loads((self.config / "waybar/theme-calendar.jsonc").read_text())
                self.assertIn(colors["mauve"], calendar["clock"]["calendar"]["format"]["months"])
                wallpaper = tomllib.loads((self.config / "wpaperd/config.toml").read_text())["any"]
                self.assertEqual(wallpaper["duration"], "10m")
                lock = (self.config / "hypr/hyprlock.conf").read_text()
                if "wallpapers" in theme:
                    image = Path(wallpaper["path"]) / "0.png"
                    self.assertEqual(image.read_bytes(), (self.repo / "themes" / name / "wallpaper.png").read_bytes())
                    self.assertIn(str(image), lock)
                else:
                    self.assertEqual(wallpaper["path"], "~/Pictures/wallpapers")
                    self.assertIn("$HOME/Pictures/wallpapers/bg1.jpg", lock)
                for command in (["luac", "-p", self.config / "hypr/appearance.lua"],
                                ["foot", "-C", "-c", self.config / "foot/foot.ini"]):
                    if shutil.which(command[0]):
                        self.command(*command)
                if shutil.which("Hyprland"):
                    self.assertIn("config ok", self.command("Hyprland", "--verify-config", "-c",
                                                           self.config / "hypr/hyprland.lua"))
                if importlib.util.find_spec("gi"):
                    import gi
                    gi.require_version("Gtk", "3.0")
                    from gi.repository import Gtk
                    Gtk.CssProvider().load_from_path(str(self.config / "waybar/style.css"))
                    Gtk.CssProvider().load_from_data((self.config / "wofi/style.css").read_bytes())
                if shutil.which("kitty"):
                    self.command("kitty", "+runpy",
                                 "import os; from kitty.config import load_config; "
                                 "errors=[]; opts=load_config(os.environ['XDG_CONFIG_HOME'] + '/kitty/kitty.conf', "
                                 "accumulate_bad_lines=errors); assert not errors, errors; "
                                 f"assert int(opts.background) == 0x{colors['base']}; assert opts.scrollback_lines == 5000")

    def test_invalid_theme_and_recovery(self):
        self.command(self.cli, "use", "fjord")
        selected = self.current.resolve()
        manifest = self.repo / "themes/fjord/theme.toml"
        original = manifest.read_text()
        for invalid in (original.replace('base = "192932"', 'base = "#000000"'),
                        original.replace('wallpaper.png', '../dune/wallpaper.png'),
                        original + '\n[overrides.foot]\nwindow_opacity = 0.3\n'):
            manifest.write_text(invalid)
            self.command(self.cli, "validate", "fjord", ok=False)
            self.command(self.cli, "use", "fjord", ok=False)
            self.assertEqual(self.current.resolve(), selected)
        manifest.write_text(original)
        (manifest.parent / "wallpaper.png").write_bytes(b"broken")
        self.command(self.cli, "use", "fjord", ok=False)
        self.assertEqual(self.current.resolve(), selected)
        manifest.unlink()
        self.command(self.cli, "init")
        self.assertEqual(self.command(self.cli, "current"), "catppuccin-mocha")
        (self.current / "hyprland.lua").unlink()
        self.command(self.cli, "init")
        self.assertTrue((self.config / "hypr/appearance.lua").is_file())

    def test_migrate_installed_layout(self):
        for name in ("dune", "fjord"):
            self.command(self.cli, "use", name)
        root = self.current.parent.parent
        old_theme = self.config / "hypr-dots-theme"
        old_prefs = self.config / "hypr-dots"
        self.current.parent.rename(old_theme)
        root.rename(old_prefs)
        saved = b'{"night_light_at_login":false,"another_setting":42}\n'
        (old_prefs / "preferences.json").write_bytes(saved)
        options = old_theme / "current/desktop-options.json"
        values = json.loads(options.read_text()) | {
            "wallpaper_source": str(old_theme / "current/wallpapers"), "idle_minutes": [4, 9, 22]}
        options.write_text(json.dumps(values))
        for app in (old_theme / "apps").iterdir():
            target = self.config / app.name
            target.unlink()
            target.symlink_to(app)
        launcher = self.home / "data/applications/io.github.hyprdots.Settings.desktop"
        launcher.unlink()
        launcher.symlink_to(old_theme / "apps/hypr/scripts" / launcher.name)
        marker = old_theme / "pending-wallpaper-another-display"
        marker.touch()

        # Conflicting files survive and the upgrade can be retried.
        root.mkdir()
        conflict = root / "preferences.json"
        conflict.write_text('{"night_light_at_login":true}')
        linker = self.repo / "link-configs.sh"
        shutil.copy2(ROOT / "link-configs.sh", linker)
        self.command(linker, ok=False)
        self.assertEqual((old_prefs / "preferences.json").read_bytes(), saved)
        self.assertTrue(old_theme.is_dir())
        self.assertTrue(json.loads(conflict.read_text())["night_light_at_login"])
        conflict.unlink()

        # Resume after a previous linker completed the move but hadn't switched all app links.
        self.command("python3", "-B", self.repo / "scripts/migrate_config.py", "prepare")
        self.command(linker)
        self.assertFalse(os.path.lexists(old_theme))
        self.assertFalse(os.path.lexists(old_prefs))
        self.assertEqual((root / "preferences.json").read_bytes(), saved)
        self.assertEqual(self.command(self.cli, "current"), "fjord")
        self.assertIn("dune", {p.read_text().strip() for p in (root / "theme/builds").glob("*/theme-id")})
        theme_options = json.loads((self.current / "desktop-options.json").read_text())
        self.assertEqual(theme_options, values | {"wallpaper_source": str(self.current / "wallpapers")})
        self.assertEqual(tomllib.loads((self.config / "wpaperd/config.toml").read_text())["any"]["path"],
                         theme_options["wallpaper_source"])
        self.assertIn("$suspend_seconds = 1320", (self.config / "hypr/hypridle.conf").read_text())
        self.assertTrue((root / "theme" / marker.name).is_file())
        for app in (root / "theme/apps").iterdir():
            self.assertEqual((self.config / app.name).readlink(), app)
        self.assertEqual(launcher.resolve(strict=True), self.repo / "scripts" / launcher.name)
        build = self.current.resolve()
        self.command(linker)
        self.assertEqual(self.current.resolve(), build)

    def test_discovery_overrides_and_concurrent_switches(self):
        folder = self.repo / "themes/local"
        shutil.copytree(self.repo / "themes/dune", folder)
        path = folder / "theme.toml"
        path.write_text(path.read_text().replace('["wallpaper.png"]', '["wallpaper.png", "wallpaper.png"]\nlockscreen = "wallpaper.png"')
                        + '\n[overrides.kitty]\nbase = "123456"\nterminal_size = 17\n')
        self.assertIn("local", self.command(self.cli, "list").splitlines())
        self.command(self.cli, "use", "local", "--no-reload")
        self.assertIn("background #123456", (self.config / "kitty/kitty.conf").read_text())
        self.assertNotIn("123456", (self.config / "foot/foot.ini").read_text())
        self.assertTrue((self.current / "wallpapers/1.png").is_file())
        self.assertTrue((self.current / "lockscreen.png").is_file())
        processes = [subprocess.Popen([self.cli, "use", name, "--no-reload"], env=self.env,
                                      stdout=subprocess.DEVNULL) for name in ("dune", "fjord", "local", "catppuccin-mocha")]
        self.assertEqual([proc.wait(timeout=15) for proc in processes], [0] * len(processes))
        final = self.current.resolve()
        self.command(self.cli, "init")
        self.assertEqual(self.current.resolve(), final)
        self.assertEqual(len(list(final.parent.iterdir())), 2)

    def test_video_wallpaper_defers_static_refresh(self):
        bins = self.home / "bin"
        bins.mkdir()
        probe = bins / "pgrep"
        probe.write_text('#!/bin/sh\ncase "$*" in *wpaperd) echo 2147483647;; *mpvpaper) echo 2147483646;; *) exit 1;; esac\n')
        probe.chmod(0o755)
        signaler = bins / "pkill"
        signaler.write_text("#!/bin/sh\nexit 0\n")
        signaler.chmod(0o755)
        session = self.env | {"WAYLAND_DISPLAY": "test-only", "PATH": str(bins) + ":" + self.env["PATH"]}
        self.command(self.cli, "use", "fjord", env=session)
        marker = self.current.parent / "pending-wallpaper-test-only"
        self.assertTrue(marker.is_file())
        self.command(self.repo / "scripts/toggle-livewall.sh", env=session)
        self.assertFalse(marker.exists())

    def test_live_refresh_failure_can_be_retried(self):
        bins = self.home / "bin"
        bins.mkdir()
        for name, code in (("hyprctl", 3), ("pkill", 1), ("pgrep", 1)):
            helper = bins / name
            helper.write_text(f'#!/bin/sh\necho "{name} $*" >> "$HOME/calls"\nexit {code}\n')
            helper.chmod(0o755)
        session = self.env | {"WAYLAND_DISPLAY": "test-only", "HYPRLAND_INSTANCE_SIGNATURE": "test",
                              "PATH": str(bins) + ":" + self.env["PATH"]}
        self.command(self.cli, "use", "fjord", env=session, ok=False)
        self.assertEqual(self.command(self.cli, "current"), "fjord")
        calls = (self.home / "calls").read_text()
        self.assertIn("hyprctl reload config-only", calls)
        self.assertIn("WAYLAND_DISPLAY=test-only", calls)
        self.command(self.cli, "use", "fjord", "--no-reload", env=session)
        self.assertEqual((self.home / "calls").read_text(), calls)


if __name__ == "__main__":
    unittest.main()
