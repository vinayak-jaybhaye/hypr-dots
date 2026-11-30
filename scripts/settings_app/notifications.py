"""Browse Mako's current notifications and history."""
from functools import partial
import json
from xml.etree import ElementTree

import gi
gi.require_version("Adw", "1")
gi.require_version("Gtk", "4.0")
from gi.repository import Adw, Gtk

from desktop_controls import run


def read_notifications(source):
    entries = json.loads(run("makoctl", source, "-j"))
    if not isinstance(entries, list) or not all(
        isinstance(entry, dict) and type(entry.get("id")) is int for entry in entries
    ):
        raise ValueError("Unexpected notification list from Mako")
    return entries


def plain_body(body):
    # Notification bodies may contain the freedesktop markup subset.
    try:
        root = ElementTree.fromstring(f"<body>{body}</body>")
    except ElementTree.ParseError:
        return body
    for tag in root.iter():
        if tag.tag not in {"body", "b", "i", "u", "a", "img"}:
            return body
        if tag.tag == "img":
            tag.text = tag.get("alt", "")
    return "".join(root.itertext())


class NotificationCenter(Adw.PreferencesGroup):
    def __init__(self, window):
        super().__init__(title="Notification center")
        self.window = window
        self.rows = []
        self.last_result = None
        self.views = Adw.ToggleGroup(valign=Gtk.Align.CENTER)
        for name, label in (("list", "Current"), ("history", "History")):
            self.views.add(Adw.Toggle(name=name, label=label))
        self.views.set_active_name("list")
        self.set_header_suffix(self.views)

        self.message = Adw.ActionRow(title="Loading notifications…", use_markup=False)
        self.add(self.message)
        self.restore = Adw.ButtonRow(title="Restore latest notification", start_icon_name="edit-undo-symbolic")
        self.restore.connect("activated", lambda _: window.apply(partial(run, "makoctl", "restore")))
        self.restore.set_visible(False)
        self.add(self.restore)
        self.views.connect("notify::active-name", self.change_view)

    def change_view(self, *_):
        self.window.revision += 1
        self.update(None, None)
        self.window.refresh()

    def update(self, entries, error):
        history = self.views.get_active_name() == "history"
        result = (history, entries, error)
        if result == self.last_result:
            return
        self.last_result = result
        for row in self.rows:
            self.remove(row)
        self.rows.clear()
        self.restore.set_visible(history and bool(entries))
        self.message.set_visible(not entries)
        if not entries:
            if error:
                title = "Could not read notifications from Mako"
            elif entries is None:
                title = "Loading notifications…"
            else:
                title = "No notification history" if history else "No current notifications"
            self.message.set_title(title)
            self.message.set_tooltip_text(error)
            return

        for entry in entries:
            app = entry.get("app_name") or "Unknown app"
            title = entry.get("summary") or "Notification"
            body = plain_body(entry.get("body") or "")
            critical = entry.get("urgency") == "critical"
            sender = f"{app} · Urgent" if critical else app
            row = Adw.ActionRow(title=title, subtitle="\n".join(filter(None, [sender, body])),
                                title_lines=1, subtitle_lines=2, use_markup=False, activatable=True)
            icon = "dialog-warning-symbolic" if critical else "preferences-system-notifications-symbolic"
            row.add_prefix(Gtk.Image.new_from_icon_name(icon))
            actions = {} if history else entry.get("actions") or {}
            row.connect("activated", self.show_details, entry["id"], sender, body, actions)
            if not history:
                dismiss = Gtk.Button(icon_name="window-close-symbolic", tooltip_text="Dismiss notification",
                                     valign=Gtk.Align.CENTER, css_classes=["flat"])
                command = partial(run, "makoctl", "dismiss", "-n", str(entry["id"]))
                dismiss.connect("clicked", lambda _, cmd=command: self.window.apply(cmd))
                row.add_suffix(dismiss)
            self.add(row)
            self.rows.append(row)

    def show_details(self, row, notice_id, sender, body, actions):
        dialog = Adw.AlertDialog(heading=row.get_title(), body="\n\n".join(filter(None, [sender, body])),
                                 heading_use_markup=False, body_use_markup=False)
        dialog.add_response("close", "Close")
        dialog.set_close_response("close")
        action_keys = {}
        for i, (key, label) in enumerate(actions.items()):
            response = f"action-{i}"
            action_keys[response] = key
            dialog.add_response(response, (label or "Open").replace("_", "__"))

        def respond(_, response):
            if response in action_keys:
                self.window.apply(partial(run, "makoctl", "invoke", "-n", str(notice_id), "--", action_keys[response]))

        dialog.connect("response", respond)
        dialog.present(self.window)
