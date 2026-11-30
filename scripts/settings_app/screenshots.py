"""Screenshot controls for the Display page."""
from functools import partial
from pathlib import Path
import subprocess
import tempfile
import time

from gi.repository import Adw, Gio, GLib, Gtk

import desktop_controls as controls


def screenshot_options(window, page):
    group = window.group(page, "Screenshots")
    destination = Adw.ActionRow(title="Save screenshots to", activatable=True, use_markup=False)
    destination.add_suffix(Gtk.Image.new_from_icon_name("folder-open-symbolic"))
    group.add(destination)
    window.register(group, "screenshot_directory", destination, controls.screenshot_directory,
                    lambda folder: destination.set_subtitle(str(folder)))

    def selected(dialog, result):
        try:
            path = dialog.select_folder_finish(result).get_path()
            if not path:
                raise ValueError("Choose a local screenshot folder")
            window.apply(partial(controls.save_preference, "screenshot_directory", path))
        except GLib.Error as error:
            if not error.matches(Gtk.DialogError.quark(), Gtk.DialogError.DISMISSED):
                window.overlay.add_toast(Adw.Toast(title=str(error), use_markup=False))
        except ValueError as error:
            window.overlay.add_toast(Adw.Toast(title=str(error), use_markup=False))

    def choose_folder(*_):
        dialog = Gtk.FileDialog(title="Choose a screenshot folder")
        current = Path(destination.get_subtitle())
        if current.is_absolute() and current.is_dir():
            dialog.set_initial_folder(Gio.File.new_for_path(str(current)))
        dialog.select_folder(window, None, selected)

    destination.connect("activated", choose_folder)

    def restore():
        if not window.closed:
            window.present()
        return GLib.SOURCE_REMOVE

    def capture(mode):
        try:
            # Let Hyprland finish the Settings window's fade-out before grim or slurp starts.
            time.sleep(0.35)
            # wl-copy can outlive the helper. Its inherited output must not hold a pipe open.
            with tempfile.TemporaryFile() as log:
                result = subprocess.run([controls.SCRIPTS / "screenshot.sh", mode],
                                        stdout=subprocess.DEVNULL, stderr=log)
                if result.returncode:
                    log.seek(0)
                    raise RuntimeError(log.read().decode(errors="replace").strip() or "Screenshot failed")
        finally:
            GLib.idle_add(restore)

    def take(_, mode):
        window.set_visible(False)
        window.apply(partial(capture, mode))

    for title, mode in (("Save full screen", "full"), ("Save and copy a region", "region"),
                        ("Copy a region to clipboard", "clipboard")):
        row = Adw.ActionRow(title=title, activatable=True)
        row.add_suffix(Gtk.Image.new_from_icon_name("camera-photo-symbolic"))
        row.connect("activated", take, mode)
        group.add(row)
