"""Wallpaper, idle timer and lock screen controls."""
from functools import partial
from pathlib import Path

from gi.repository import Adw, Gio, GLib, Gtk

import desktop_controls as controls
from session_config import DEFAULTS


def edit_minutes(window, title, key, labels, values):
    dialog = Adw.AlertDialog(heading=title)
    group = Adw.PreferencesGroup()
    fields = []
    for label, value in zip(labels, values, strict=True):
        row = Adw.SpinRow.new_with_range(1, 1440, 1)
        row.set_title(label)
        row.set_value(value)
        group.add(row)
        fields.append(row)
    dialog.set_extra_child(group)
    dialog.add_response("cancel", "Cancel")
    dialog.add_response("save", "Apply")
    dialog.set_response_appearance("save", Adw.ResponseAppearance.SUGGESTED)
    dialog.set_close_response("cancel")

    def minutes():
        return [round(field.get_value()) for field in fields]

    if key == "idle_minutes":
        dialog.set_body("Minutes since the last activity. Lock first, then turn off the display, then suspend.")

        def validate(*_):
            lock, off, suspend = minutes()
            dialog.set_response_enabled("save", lock < off < suspend)
        for field in fields:
            field.connect("notify::value", validate)
        validate()

    def respond(_, response):
        if response == "save":
            values = minutes()
            window.apply(partial(controls.save_desktop_option, key, values if key == "idle_minutes" else values[0]))

    dialog.connect("response", respond)
    dialog.present(window)


def minute_row(window, group, title, key, labels):
    row = Adw.ActionRow(title=title, activatable=True)
    row.add_suffix(Gtk.Image.new_from_icon_name("document-edit-symbolic"))
    group.add(row)
    values = []

    def show(value):
        values[:] = value if isinstance(value, list) else [value]
        row.set_subtitle(" · ".join(f"{label} {n} min" for label, n in zip(labels, values))
                         if len(labels) > 1 else f"{value} minutes")

    row.connect("activated", lambda _: edit_minutes(window, title, key, labels, values))
    window.register(group, key, row, partial(controls.desktop_option, key), show)


def wallpaper_options(window, group):
    row = Adw.ActionRow(title="Wallpaper source")
    image = Gtk.Button(icon_name="image-x-generic-symbolic", tooltip_text="Choose a wallpaper image",
                       valign=Gtk.Align.CENTER)
    choose = Gtk.Button(icon_name="folder-open-symbolic", tooltip_text="Choose a wallpaper folder",
                        valign=Gtk.Align.CENTER)
    reset = Gtk.Button(icon_name="edit-undo-symbolic", tooltip_text="Use the theme’s wallpapers",
                       valign=Gtk.Align.CENTER)
    row.add_suffix(reset)
    row.add_suffix(image)
    row.add_suffix(choose)
    row.set_activatable_widget(choose)
    group.add(row)

    def show(path):
        row.set_subtitle(path or "Use the theme’s wallpapers")
        reset.set_sensitive(path is not None)

    def selected(dialog, result, directory):
        try:
            file = dialog.select_folder_finish(result) if directory else dialog.open_finish(result)
            path = file.get_path()
            if not path:
                raise ValueError("Choose a local wallpaper image or folder")
            window.apply(partial(controls.save_desktop_option, "wallpaper_source", path))
        except GLib.Error as error:
            if not error.matches(Gtk.DialogError.quark(), Gtk.DialogError.DISMISSED):
                window.overlay.add_toast(Adw.Toast(title=str(error), use_markup=False))
        except ValueError as error:
            window.overlay.add_toast(Adw.Toast(title=str(error), use_markup=False))

    def pick(_, directory):
        dialog = Gtk.FileDialog(title="Choose a wallpaper folder" if directory else "Choose a wallpaper image")
        path = Path(row.get_subtitle())
        if path.is_absolute() and path.is_dir():
            dialog.set_initial_folder(Gio.File.new_for_path(str(path)))
        if directory:
            dialog.select_folder(window, None, selected, True)
        else:
            images = Gtk.FileFilter(name="Wallpaper images")
            for mime in ("image/png", "image/jpeg", "image/webp"):
                images.add_mime_type(mime)
            filters = Gio.ListStore.new(Gtk.FileFilter)
            filters.append(images)
            dialog.set_filters(filters)
            dialog.open(window, None, selected, False)

    choose.connect("clicked", pick, True)
    image.connect("clicked", pick, False)
    reset.connect("clicked", lambda _: window.apply(partial(controls.save_desktop_option, "wallpaper_source", None)))
    window.register(group, "wallpaper_source", row, partial(controls.desktop_option, "wallpaper_source"), show)
    minute_row(window, group, "Rotation interval", "rotation_minutes", ["Minutes"])


def lock_options(window, page):
    idle = window.group(page, "Idle timers")
    minute_row(window, idle, "After inactivity", "idle_minutes", ["Lock", "Screen off", "Suspend"])
    window.button_row(idle, "Restore default timers", "edit-undo-symbolic",
                      partial(controls.save_desktop_option, "idle_minutes", DEFAULTS["idle_minutes"]))
    lock = window.group(page, "Lock screen")
    lock.set_description("Changes take effect the next time you lock.")
    window.choice(lock, "Background", ("theme", "desktop-screenshot"),
                  partial(controls.desktop_option, "lock_background"),
                  partial(controls.save_desktop_option, "lock_background"))
    window.switch(lock, "Hide pointer while locked", partial(controls.desktop_option, "hide_lock_cursor"),
                  partial(controls.save_desktop_option, "hide_lock_cursor"))
