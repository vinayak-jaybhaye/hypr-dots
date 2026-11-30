#!/usr/bin/env python3
"""Exercise popup targeting without opening or changing a desktop window."""
from pathlib import Path
import runpy
import unittest
from unittest.mock import Mock, patch

menu = runpy.run_path(Path(__file__).resolve().parents[1] / "scripts/window-menu.py")["menu"]


class WindowMenuTests(unittest.TestCase):
    def setUp(self):
        self.clients = self.enterContext(patch("subprocess.check_output", return_value=(
            b'[{"stableId":"1a","mapped":true,"floating":false,"fullscreen":0,"pinned":false}]')))
        self.run = self.enterContext(patch("subprocess.run"))
        self.picker = Mock()
        self.enterContext(patch.dict(menu.__globals__, run_picker=self.picker))

    def open(self):
        menu("1a", "DP-1", 1919, 1199, 1920, 1200)

    def test_target_is_bound_before_menu_takes_focus(self):
        self.picker.return_value = "Float window"
        self.open()
        entries = self.picker.call_args.args[1].splitlines()
        self.assertIn("Float window", entries)
        self.assertNotIn("Tile window", entries)
        self.run.assert_called_once_with(["hyprctl", "dispatch",
                         'hl.dsp.window.float({window = "stableid:1a", action = "enable"})'], check=True)

    def test_cancel_and_unknown_choice_do_nothing(self):
        for label in (None, "unknown"):
            with self.subTest(label=label):
                self.picker.return_value = label
                self.open()
                self.run.assert_not_called()

    def test_opacity_submenu_targets_original_window(self):
        self.picker.side_effect = ["Opacity…", "70%"]
        self.open()
        self.assertEqual(self.picker.call_args.args[1].splitlines(), [f"{p}%" for p in range(100, 0, -10)])
        self.assertEqual(self.run.call_args.args[0][-1],
                         'hl.dsp.window.set_prop({window = "stableid:1a", prop = "opacity", value = "0.7"})')

    def test_cancelling_opacity_leaves_window_unchanged(self):
        self.picker.side_effect = ["Opacity…", None]
        self.open()
        self.assertEqual(self.picker.call_count, 2)
        self.run.assert_not_called()

    def test_missing_target_does_not_open_menu(self):
        self.clients.return_value = b'[]'
        self.open()
        self.picker.assert_not_called()
        self.run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
