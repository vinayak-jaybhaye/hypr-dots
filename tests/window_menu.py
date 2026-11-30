#!/usr/bin/env python3
"""Exercise popup targeting without opening or changing a desktop window."""
from pathlib import Path
import runpy
import subprocess
import unittest
from unittest.mock import patch

menu = runpy.run_path(Path(__file__).resolve().parents[1] / "scripts/window-menu.py")["menu"]


class WindowMenuTests(unittest.TestCase):
    def setUp(self):
        self.clients = self.enterContext(patch("subprocess.check_output", return_value=(
            b'[{"stableId":"1a","mapped":true,"floating":false,"fullscreen":0,"pinned":false}]')))
        self.run = self.enterContext(patch("subprocess.run"))

    def open(self):
        menu("1a", "DP-1", 1919, 1199, 1920, 1200)

    def test_target_is_bound_before_menu_takes_focus(self):
        self.run.return_value = subprocess.CompletedProcess([], 0, stdout="Float window\n")
        self.open()
        picker, dispatch = self.run.call_args_list
        self.assertIn("Float window\n", picker.kwargs["input"])
        self.assertNotIn("Tile window", picker.kwargs["input"])
        self.assertEqual(dispatch.args[0], ["hyprctl", "dispatch",
                         'hl.dsp.window.float({window = "stableid:1a", action = "enable"})'])

    def test_cancel_and_unknown_choice_do_nothing(self):
        for code, text in ((1, "Float window\n"), (0, "unknown\n")):
            with self.subTest(code=code):
                self.run.reset_mock()
                self.run.return_value = subprocess.CompletedProcess([], code, stdout=text)
                self.open()
                self.run.assert_called_once()

    def test_opacity_submenu_targets_original_window(self):
        self.run.side_effect = [subprocess.CompletedProcess([], 0, stdout=text)
                                for text in ("Opacity…\n", "70%\n", "ok")]
        self.open()
        _, picker, dispatch = self.run.call_args_list
        self.assertEqual(picker.kwargs["input"].splitlines(), [f"{p}%" for p in range(100, 0, -10)])
        self.assertEqual(dispatch.args[0][-1],
                         'hl.dsp.window.set_prop({window = "stableid:1a", prop = "opacity", value = "0.7"})')

    def test_cancelling_opacity_leaves_window_unchanged(self):
        self.run.side_effect = [subprocess.CompletedProcess([], 0, stdout="Opacity…\n"),
                                subprocess.CompletedProcess([], 1, stdout="")]
        self.open()
        self.assertEqual([call.args[0][0] for call in self.run.call_args_list], ["wofi", "wofi"])

    def test_missing_target_does_not_open_menu(self):
        self.clients.return_value = b'[]'
        self.open()
        self.run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
