"""Settings window, page navigation and live control updates."""
from concurrent.futures import ThreadPoolExecutor
from functools import partial
import subprocess

import gi
gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
from gi.repository import Adw, GLib, Gtk

import desktop_controls as controls
from session_config import MAX_NIGHT_KELVIN, MIN_NIGHT_KELVIN
import theme
from .preview import ThemePreview
from .recording import RecordingGroup
from .screenshots import screenshot_options
from .session import live_wallpaper_options, lock_options, wallpaper_options
from .shortcuts import ShortcutsPage, read_bindings

ERRORS = (OSError, ValueError, TypeError, KeyError, IndexError, RuntimeError, subprocess.SubprocessError, GLib.Error)


class KeepAwake:
    def __init__(self, app):
        self.app = app
        self.lock = None
        self.pending = False

    def enabled(self):
        return self.pending or self.lock is not None

    def change(self, enabled, window):
        if window.updating or self.pending or enabled == self.enabled():
            return
        if enabled:
            self.pending = True
            self.app.hold()
            window.keep_awake.set_sensitive(False)
            future = window.worker.submit(controls.acquire_idle_inhibitor)
            future.add_done_callback(lambda done: GLib.idle_add(self.acquired, done, window))
        else:
            self.lock = None
            self.app.release()

    def acquired(self, future, window):
        self.pending = False
        try:
            self.lock = future.result()
        except ERRORS as error:
            self.app.release()
            if not window.closed:
                window.overlay.add_toast(Adw.Toast(title=str(error)[:240], use_markup=False))
        if not window.closed:
            window.refresh()
        return False


class Settings(Adw.ApplicationWindow):
    def __init__(self, application, recorder):
        super().__init__(application=application, title="Settings",
                         default_width=690, default_height=640)
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.reading = self.updating = self.closed = False
        self.pending_writes = 0
        self.revision = 0
        self.debounce = {}
        self.readers = {}
        self.theme_names = theme.theme_names()
        self.previous = None

        self.tabs = Adw.ViewStack()
        header = Adw.HeaderBar()
        header.set_title_widget(Adw.ViewSwitcher(stack=self.tabs))
        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(header)
        self.overlay = Adw.ToastOverlay(child=self.tabs)
        toolbar.set_content(self.overlay)
        self.set_content(toolbar)

        page = self.page("appearance", "Appearance", "applications-graphics-symbolic")
        appearance = self.group(page, "Desktop")
        self.preview = ThemePreview()
        appearance.add(self.preview)
        self.choice(appearance, "Theme", self.theme_names, theme.selected, self.apply_theme)
        self.choice(appearance, "Bar position", controls.EDGES, controls.edge,
                    lambda edge: controls.run(controls.SCRIPTS / "waybar-position.sh", edge))
        self.restore = self.button_row(appearance, "Restore previous theme", "edit-undo-symbolic",
                                       lambda: self.apply_theme(self.previous))
        self.restore.set_visible(False)
        self.readers["previous"] = (page, controls.previous_theme, self.show_previous, self.restore)
        wallpaper = self.group(page, "Wallpaper")
        wallpaper_options(self, wallpaper)
        self.wall_row = Adw.ActionRow(title="Wallpaper rotation")
        for label, icon, action in (("Previous wallpaper", "go-previous-symbolic", "previous"),
                                    ("Next wallpaper", "go-next-symbolic", "next")):
            button = Gtk.Button(icon_name=icon, tooltip_text=label, valign=Gtk.Align.CENTER)
            button.connect("clicked", lambda _, cmd=action: self.apply(partial(controls.run, "wpaperctl", cmd)))
            self.wall_row.add_suffix(button)
        wallpaper.add(self.wall_row)
        self.readers["wallpaper"] = (page, partial(controls.run, "wpaperctl", "get-status"), lambda _: None, self.wall_row)

        live_wallpaper_options(self, page)

        page = self.page("display", "Display", "video-display-symbolic")
        screen = self.group(page, "Screen")
        self.slider(screen, "Brightness", controls.brightness, 1,
                    lambda n: controls.run("brightnessctl", "-c", "backlight", "set", f"{n}%"))
        keep_awake = application.keep_awake
        self.keep_awake = Adw.SwitchRow(title="Keep awake", subtitle="Pause automatic locking, screen-off and suspend")
        screen.add(self.keep_awake)
        self.keep_awake.connect("notify::active", lambda row, _: keep_awake.change(row.get_active(), self))
        self.register(screen, "Keep awake", self.keep_awake, keep_awake.enabled, self.keep_awake.set_active)
        lock_options(self, page)
        night = self.group(page, "Night light")
        night.set_description("Lower temperatures make the night profile warmer.")
        self.switch(night, "Night light now", controls.night_light,
                    lambda on: controls.run(controls.SCRIPTS / "hyprsunset-toggle.sh", "on" if on else "off"))
        self.slider(night, "Night light temperature", partial(controls.desktop_option, "night_temperature"),
                    MIN_NIGHT_KELVIN, partial(controls.save_desktop_option, "night_temperature"),
                    maximum=MAX_NIGHT_KELVIN, step=100, unit=" K")
        self.switch(night, "Start enabled at login", controls.night_login, controls.save_night_login)
        screenshot_options(self, page)
        self.recording = RecordingGroup(self, recorder)
        page.add(self.recording)

        page = self.page("sound", "Sound & notifications", "audio-volume-high-symbolic")
        audio = self.group(page, "Audio")
        self.slider(audio, "Output volume", controls.volume, 0,
                    lambda n: controls.run("wpctl", "set-volume", controls.SINK, f"{n}%"))
        self.switch(audio, "Mute microphone", controls.microphone_muted,
                    lambda on: controls.run("wpctl", "set-mute", controls.SOURCE, "1" if on else "0"))
        notifications = self.group(page, "Notifications")
        self.switch(notifications, "Do Not Disturb", controls.dnd,
                    lambda on: controls.run("swaync-client", "--dnd-on" if on else "--dnd-off", "--skip-wait"))
        center = self.button_row(notifications, "Open notification center", "go-next-symbolic",
                                 partial(controls.run, "swaync-client", "--open-panel", "--skip-wait"))
        self.register(notifications, "Notification center", center,
                      lambda: int(controls.run("swaync-client", "--count", "--skip-wait")),
                      lambda n: center.set_subtitle("1 notification" if n == 1 else f"{n} notifications"))

        self.shortcuts = ShortcutsPage()
        self.tabs.add_titled_with_icon(self.shortcuts, "shortcuts", "Shortcuts", "input-keyboard-symbolic")
        if recorder.phase != "idle":
            self.tabs.set_visible_child_name("display")
        self.tabs.connect("notify::visible-child", lambda *_: self.refresh())
        self.connect("close-request", self.close_window)
        self.timer = GLib.timeout_add_seconds(2, self.refresh)
        for _, _, _, row in self.readers.values():
            row.set_sensitive(False)
        self.refresh()

    def page(self, name, title, icon):
        page = Adw.PreferencesPage()
        self.tabs.add_titled_with_icon(page, name, title, icon)
        return page

    def group(self, page, title):
        group = Adw.PreferencesGroup(title=title)
        page.add(group)
        return group

    def register(self, group, key, row, read, show):
        self.readers[key] = (group.get_ancestor(Adw.PreferencesPage), read, show, row)

    def choice(self, group, title, choices, read, save):
        labels = [v.replace("-", " ").title() for v in choices]
        row = Adw.ComboRow(title=title, model=Gtk.StringList.new(labels))

        def changed(*_):
            i = row.get_selected()
            if i < len(choices):
                self.apply(partial(save, choices[i]))

        def show(value):
            row.set_selected(choices.index(value) if value in choices else Gtk.INVALID_LIST_POSITION)

        row.connect("notify::selected", changed)
        group.add(row)
        self.register(group, title, row, read, show)

    def switch(self, group, title, read, save):
        row = Adw.SwitchRow(title=title)
        row.connect("notify::active", lambda *_: self.apply(partial(save, row.get_active())))
        group.add(row)
        self.register(group, title, row, read, row.set_active)

    def slider(self, group, title, read, minimum, save, *, maximum=100, step=1, unit="%"):
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, minimum, maximum, step)
        scale.set_size_request(160, -1)
        scale.set_valign(Gtk.Align.CENTER)
        scale.update_property([Gtk.AccessibleProperty.LABEL], [title])
        row = Adw.ActionRow(title=title)
        row.add_suffix(scale)
        group.add(row)

        def changed(*_):
            if self.updating:
                return
            value = round(scale.get_value())
            row.set_subtitle(f"{value}{unit}")
            if title in self.debounce:
                GLib.source_remove(self.debounce[title][0])
            operation = partial(save, value)

            def submit():
                self.debounce.pop(title, None)
                self.apply(operation)
                return False

            self.debounce[title] = GLib.timeout_add(200, submit), operation

        def show(value):
            # WirePlumber may already be amplified above 100% by another tool.
            scale.set_range(min(minimum, value), max(maximum, value))
            scale.set_value(value)
            row.set_subtitle(f"{value}{unit}")

        scale.connect("value-changed", changed)
        self.register(group, title, row, read, show)

    def button_row(self, group, title, icon, action):
        row = Adw.ActionRow(title=title, activatable=True)
        row.add_suffix(Gtk.Image.new_from_icon_name(icon))
        row.connect("activated", lambda _: self.apply(action))
        group.add(row)
        return row

    def show_previous(self, name):
        self.previous = name
        self.restore.set_visible(bool(name))
        if name:
            self.restore.set_subtitle(name.replace("-", " ").title())

    def apply_theme(self, name):
        controls.run(controls.SCRIPTS / "theme.py", "use", name, timeout=90)

    def apply(self, operation):
        if self.updating or self.closed:
            return
        self.revision += 1
        self.pending_writes += 1
        self.tabs.set_sensitive(False)
        future = self.worker.submit(operation)
        future.add_done_callback(lambda done: GLib.idle_add(self.applied, done))

    def applied(self, future):
        if self.closed:
            return False
        self.pending_writes -= 1
        try:
            future.result()
        except ERRORS as error:
            self.overlay.add_toast(Adw.Toast(title=str(error)[:240], use_markup=False))
        self.tabs.set_sensitive(self.pending_writes == 0)
        self.refresh()
        return False

    def refresh(self):
        if self.closed or self.reading or self.pending_writes or self.debounce:
            return not self.closed
        page = self.tabs.get_visible_child()
        reads = {key: read for key, (owner, read, _, _) in self.readers.items() if owner == page}
        if page == self.shortcuts:
            reads["Shortcuts"] = read_bindings
        revision = self.revision
        self.reading = True

        def collect():
            values = {}
            for key, read in reads.items():
                try:
                    values[key] = (read(), None)
                except ERRORS as error:
                    values[key] = (None, str(error))
            return values

        future = self.worker.submit(collect)
        future.add_done_callback(lambda done: GLib.idle_add(self.render, done, page, revision))
        return True

    def render(self, future, page, revision):
        self.reading = False
        if self.closed:
            return False
        if page != self.tabs.get_visible_child() or revision != self.revision:
            self.refresh()
            return False
        self.updating = True
        try:
            values = future.result()
            if page == self.shortcuts:
                self.shortcuts.update_bindings(*values["Shortcuts"])
                return False
            for key, (value, error) in values.items():
                _, _, show, row = self.readers[key]
                if key in self.debounce:
                    continue
                if not error:
                    try:
                        if row.get_subtitle() == "Unavailable":
                            row.set_subtitle("")
                        show(value)
                    except ValueError as exc:
                        error = str(exc)
                row.set_sensitive(not error and not (row is self.keep_awake and self.get_application().keep_awake.pending))
                row.set_tooltip_text(error)
                if error:
                    row.set_subtitle("Unavailable")
            if "Theme" in values:
                name, edge = values["Theme"][0], values["Bar position"][0]
                variant = self.preview.update_theme(name, edge)
                if variant:
                    scheme = Adw.ColorScheme.FORCE_DARK if variant == "dark" else Adw.ColorScheme.FORCE_LIGHT
                    self.get_application().get_style_manager().set_color_scheme(scheme)
        finally:
            self.updating = False
        return False

    def close_window(self, *_):
        self.closed = True
        self.recording.recorder.disconnect(self.recording.handler)
        GLib.source_remove(self.timer)
        for handle, operation in self.debounce.values():
            GLib.source_remove(handle)
            self.worker.submit(operation)
        self.worker.shutdown(wait=False)
        return False
