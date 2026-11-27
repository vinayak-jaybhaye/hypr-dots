"""Persistent wallpaper, lock screen and idle options for the native config build."""
import json
from pathlib import Path

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}

DEFAULTS = {
    "wallpaper_source": None,
    "rotation_minutes": 10,
    "lock_background": "theme",
    "hide_lock_cursor": True,
    "idle_minutes": [5, 10, 11],
}


def read(build):
    try:
        saved = json.loads((build / "desktop-options.json").read_text())
    except FileNotFoundError:
        saved = {}
    return validate(saved)


def validate(saved):
    if not isinstance(saved, dict) or saved.keys() - DEFAULTS.keys():
        raise ValueError("Invalid desktop options")
    values = DEFAULTS | saved
    folder = values["wallpaper_source"]
    if folder is not None and (not isinstance(folder, str) or not Path(folder).is_absolute()
                               or any(ord(c) < 32 for c in folder)):
        raise ValueError("Choose a local wallpaper image or folder")
    if type(values["rotation_minutes"]) is not int or not 1 <= values["rotation_minutes"] <= 1440:
        raise ValueError("Choose a rotation interval between 1 and 1440 minutes")
    if values["lock_background"] not in ("theme", "desktop-screenshot") or type(values["hide_lock_cursor"]) is not bool:
        raise ValueError("Invalid lock screen option")
    times = values["idle_minutes"]
    if (not isinstance(times, list) or len(times) != 3 or
            any(type(n) is not int or not 1 <= n <= 1440 for n in times) or not times[0] < times[1] < times[2]):
        raise ValueError("Choose increasing lock, screen-off and suspend times between 1 and 1440 minutes")
    return values
