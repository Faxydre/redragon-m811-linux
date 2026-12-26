"""Profiles (.json) and automatic backup of the mouse settings."""
import json
import os
import time

from .i18n import _

FORMAT = "redragon-m811-linux"
VERSION = 2  # 2: includes macros


def state_dir():
    base = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
    path = os.path.join(base, "redragon-m811")
    os.makedirs(path, exist_ok=True)
    return path


def save(path, general, buttons, firmware="", macros=None, extra=None):
    data = {
        "format": FORMAT,
        "version": VERSION,
        "firmware": firmware,
        "saved": time.strftime("%Y-%m-%d %H:%M:%S"),
        "general": bytes(general[:154]).hex(),
        "buttons": bytes(buttons[:88]).hex(),
        "macros": {str(i): m.to_json() for i, m in sorted((macros or {}).items())},
        **(extra or {}),
    }
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)


def load(path):
    """Returns (general block, button block, {index: Macro})."""
    from .macro import Macro
    with open(path) as f:
        data = json.load(f)
    if data.get("format") != FORMAT:
        raise ValueError(_("This file is not a redragon-m811-linux profile."))
    general = bytes.fromhex(data["general"])
    buttons = bytes.fromhex(data["buttons"])
    if len(general) != 154 or len(buttons) != 88 or general[:2] != b"\x08\x11" \
            or buttons[:2] != b"\x08\x12":
        raise ValueError(_("The profile is damaged."))
    macros = {int(k): Macro.from_json(v) for k, v in data.get("macros", {}).items()}
    return general, buttons, macros


def original_backup_path():
    return os.path.join(state_dir(), "original.json")


def ensure_original_backup(general, buttons, firmware=""):
    """The first time the program reads the mouse, saves its factory/current settings."""
    path = original_backup_path()
    if not os.path.exists(path):
        save(path, general, buttons, firmware)
    return path


# ------------------------------------------------------------ copy of the buttons
# The button block may not be readable wirelessly; we keep the last one read or
# written (on the cable or by the app) so it can be edited wirelessly.
def _buttons_cache_path():
    return os.path.join(state_dir(), "buttons.json")


def remember_buttons(buttons):
    data = {"saved": time.strftime("%Y-%m-%d %H:%M:%S"), "buttons": bytes(buttons[:88]).hex()}
    path = _buttons_cache_path()
    with open(path + ".tmp", "w") as f:
        json.dump(data, f, indent=2)
    os.replace(path + ".tmp", path)


def remembered_buttons():
    """Last known button block, or None."""
    try:
        with open(_buttons_cache_path()) as f:
            raw = bytes.fromhex(json.load(f)["buttons"])
    except (OSError, ValueError, KeyError):
        return None
    return raw if len(raw) == 88 and raw[:2] == b"\x08\x12" else None
