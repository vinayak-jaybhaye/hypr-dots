"""Wallpaper, idle timer and lock screen controls."""
from functools import partial
from pathlib import Path

from gi.repository import Adw, Gio, GLib, Gtk

import desktop_controls as controls
from session_config import DEFAULTS, LOCK_BACKGROUNDS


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


def pick_wallpaper(window, key, current, directory=False):
    video = key == "live_wallpaper_video"
    kind = "video" if video else "wallpaper image"
    def selected(dialog, result, directory):
        try:
            file = dialog.select_folder_finish(result) if directory else dialog.open_finish(result)
            path = file.get_path()
            if not path:
                raise ValueError("Choose a local file or folder")
            if video:
                window.apply(partial(controls.change_live_wallpaper, "select", path))
            else:
                window.apply(partial(controls.save_desktop_option, key, path))
        except GLib.Error as error:
            if not error.matches(Gtk.DialogError.quark(), Gtk.DialogError.DISMISSED):
                window.overlay.add_toast(Adw.Toast(title=str(error), use_markup=False))
        except ValueError as error:
            window.overlay.add_toast(Adw.Toast(title=str(error), use_markup=False))

    dialog = Gtk.FileDialog(title="Choose a wallpaper folder" if directory else f"Choose a {kind}")
    path = Path(current or "")
    if path.is_file():
        path = path.parent
    if path.is_absolute() and path.is_dir():
        dialog.set_initial_folder(Gio.File.new_for_path(str(path)))
    if directory:
        dialog.select_folder(window, None, selected, True)
    else:
        media = Gtk.FileFilter(name="Videos" if video else "Wallpaper images")
        for mime in (("video/*",) if video else ("image/png", "image/jpeg", "image/webp")):
            media.add_mime_type(mime)
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(media)
        dialog.set_filters(filters)
        dialog.open(window, None, selected, False)


def wallpaper_options(window, group):
    row = Adw.ActionRow(title="Wallpaper source", use_markup=False)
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

    choose.connect("clicked", lambda _: pick_wallpaper(window, "wallpaper_source", row.get_subtitle(), True))
    image.connect("clicked", lambda _: pick_wallpaper(window, "wallpaper_source", row.get_subtitle()))
    reset.connect("clicked", lambda _: window.apply(partial(controls.save_desktop_option, "wallpaper_source", None)))
    window.register(group, "wallpaper_source", row, partial(controls.desktop_option, "wallpaper_source"), show)
    minute_row(window, group, "Rotation interval", "rotation_minutes", ["Minutes"])


def live_wallpaper_options(window, page):
    group = window.group(page, "Live wallpaper")
    group.set_description("Choose a local video to loop silently on your desktop.")
    row = Adw.ActionRow(title="Wallpaper video", activatable=True, use_markup=False)
    row.add_suffix(Gtk.Image.new_from_icon_name("folder-open-symbolic"))
    row.connect("activated", lambda _: pick_wallpaper(window, "live_wallpaper_video", row.get_subtitle()))
    group.add(row)
    window.register(group, "live_wallpaper_video", row, controls.live_video,
                    lambda path: row.set_subtitle(path or "Choose a video…"))
    window.switch(group, "Play live wallpaper", controls.live_wallpaper_playing,
                  lambda on: controls.change_live_wallpaper("on" if on else "off"))


def lock_options(window, page):
    idle = window.group(page, "Idle timers")
    minute_row(window, idle, "After inactivity", "idle_minutes", ["Lock", "Screen off", "Suspend"])
    window.button_row(idle, "Restore default timers", "edit-undo-symbolic",
                      partial(controls.save_desktop_option, "idle_minutes", DEFAULTS["idle_minutes"]))
    lock = window.group(page, "Lock screen")
    lock.set_description("Changes take effect the next time you lock.")
    labels = ["Theme wallpaper", "Desktop screenshot", "Same as desktop wallpaper", "Custom image"]
    mode = Adw.ComboRow(title="Background", model=Gtk.StringList.new(labels))
    lock.add(mode)
    image = Adw.ActionRow(title="Choose lock screen image", activatable=True, use_markup=False)
    image.add_suffix(Gtk.Image.new_from_icon_name("folder-open-symbolic"))
    lock.add(image)
    current = None
    saved_mode = "theme"

    def pick(*_):
        pick_wallpaper(window, "lock_wallpaper", current)

    def changed(*_):
        if window.updating:
            return
        choice = LOCK_BACKGROUNDS[mode.get_selected()]
        if choice == "custom-image" and not current:
            # Keep the saved selection visible if the user cancels the picker.
            with mode.handler_block(handler):
                mode.set_selected(LOCK_BACKGROUNDS.index(saved_mode))
            pick()
        else:
            window.apply(partial(controls.save_desktop_option, "lock_background", choice))

    def show_mode(value):
        nonlocal saved_mode
        saved_mode = value
        mode.set_selected(LOCK_BACKGROUNDS.index(value))

    def show_image(path):
        nonlocal current
        current = path
        image.set_subtitle(path or "Select a PNG, JPEG or WebP image")

    handler = mode.connect("notify::selected", changed)
    image.connect("activated", pick)
    window.register(lock, "Background", mode, partial(controls.desktop_option, "lock_background"), show_mode)
    window.register(lock, "lock_wallpaper", image, partial(controls.desktop_option, "lock_wallpaper"), show_image)
    window.switch(lock, "Hide pointer while locked", partial(controls.desktop_option, "hide_lock_cursor"),
                  partial(controls.save_desktop_option, "hide_lock_cursor"))
