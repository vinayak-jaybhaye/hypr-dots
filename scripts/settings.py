#!/usr/bin/env python3
"""Launch Hypr Dots Settings from the command line or desktop menu."""
import sys

sys.dont_write_bytecode = True
import gi
gi.require_version("Adw", "1")
from gi.repository import Adw

from settings_app.recording import Recorder
from settings_app.window import KeepAwake, Settings


def main():
    app = Adw.Application(application_id="io.github.hyprdots.Settings")
    app.keep_awake = KeepAwake(app)
    recorder = Recorder(app)

    def activate(application):
        window = application.get_active_window() or Settings(application, recorder)
        window.present()

    app.connect("activate", activate)
    return app.run(sys.argv)


if __name__ == "__main__":
    raise SystemExit(main())
