"""Persistent wallpaper, lock screen and idle options for the native config build."""
import json
from pathlib import Path

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
MIN_NIGHT_KELVIN = 1000
MAX_NIGHT_KELVIN = 6500
LOCK_BACKGROUNDS = ("theme", "desktop-screenshot", "desktop-wallpaper", "custom-image")

DEFAULTS = {
    "wallpaper_source": None,
    "rotation_minutes": 10,
    "lock_background": "theme",
    "lock_wallpaper": None,
    "hide_lock_cursor": True,
    "idle_minutes": [5, 10, 11],
    "night_temperature": 3000,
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
    for key in ("wallpaper_source", "lock_wallpaper"):
        path = values[key]
        if path is not None and (not isinstance(path, str) or not Path(path).is_absolute()
                                 or any(ord(c) < 32 for c in path)):
            raise ValueError("Choose a local wallpaper path")
    if type(values["rotation_minutes"]) is not int or not 1 <= values["rotation_minutes"] <= 1440:
        raise ValueError("Choose a rotation interval between 1 and 1440 minutes")
    if values["lock_background"] not in LOCK_BACKGROUNDS or type(values["hide_lock_cursor"]) is not bool:
        raise ValueError("Invalid lock screen option")
    if values["lock_background"] == "custom-image" and not values["lock_wallpaper"]:
        raise ValueError("Choose a lock screen image first")
    kelvin = values["night_temperature"]
    if type(kelvin) is not int or not MIN_NIGHT_KELVIN <= kelvin <= MAX_NIGHT_KELVIN:
        raise ValueError(f"Choose a night light temperature between {MIN_NIGHT_KELVIN} and {MAX_NIGHT_KELVIN} K")
    times = values["idle_minutes"]
    if (not isinstance(times, list) or len(times) != 3 or
            any(type(n) is not int or not 1 <= n <= 1440 for n in times) or not times[0] < times[1] < times[2]):
        raise ValueError("Choose increasing lock, screen-off and suspend times between 1 and 1440 minutes")
    return values
