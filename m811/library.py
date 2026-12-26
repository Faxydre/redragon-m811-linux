"""Profiles saved on this computer, each with a name and an icon (usually a game's).

They are ordinary profile files (see profile.py) with two more fields, "name" and "icon",
so they can also be loaded with "m811ctl load".
"""
import glob
import json
import os
import shutil
import uuid
from dataclasses import dataclass, field

from . import profile
from .config import Buttons, same_settings, with_profile_of
from .macro import used_by


@dataclass
class Entry:
    name: str
    icon: str            # path of an image, or name of a theme icon
    general: bytes
    buttons: bytes
    macros: dict = field(default_factory=dict)
    path: str = ""       # "" until it is saved

    def matches(self, general, buttons, macros):
        """Are these the settings of this profile? macros: {index: Macro} known by the app."""
        if not same_settings(with_profile_of(self.general, general), general):
            return False
        if bytes(buttons[:88]) != self.buttons:
            return False
        return all(i in macros and macros[i].events == m.events
                   for i, m in used_by(Buttons(self.buttons), self.macros).items())


def directory():
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, "redragon-m811", "profiles")


def entries():
    """Saved profiles by name. Damaged files are skipped."""
    found = []
    for path in glob.glob(os.path.join(glob.escape(directory()), "*.json")):
        try:
            general, buttons, macros = profile.load(path)
            with open(path) as f:
                data = json.load(f)
            icon = str(data.get("icon", ""))
            name = str(data.get("name") or os.path.basename(path)[:-5])
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
        if icon.startswith("file:"):   # image kept next to the profile
            icon = os.path.join(directory(), os.path.basename(icon[5:]))
        found.append(Entry(name, icon, general, buttons, macros, path))
    return sorted(found, key=lambda e: e.name.casefold())


def _own_images(path):
    return [p for p in glob.glob(glob.escape(path[:-5]) + ".*") if not p.endswith(".json")]


def save(entry, firmware=""):
    """Writes the entry. An image is copied, so it survives if the game is uninstalled."""
    os.makedirs(directory(), exist_ok=True)
    if not entry.path:
        entry.path = os.path.join(directory(), uuid.uuid4().hex + ".json")
    old = _own_images(entry.path)
    icon = entry.icon
    if os.path.isabs(icon):
        copy = entry.path[:-5] + (os.path.splitext(icon)[1].lower() or ".img")
        if os.path.realpath(copy) != os.path.realpath(icon):
            try:
                shutil.copyfile(icon, copy)
            except OSError:
                copy = ""
        entry.icon = copy
        icon = "file:" + os.path.basename(copy) if copy else ""
    profile.save(entry.path, entry.general, entry.buttons, firmware, entry.macros,
                 {"name": entry.name, "icon": icon})
    for path in old:
        if path != entry.icon:
            os.remove(path)


def delete(entry):
    for path in [entry.path, *_own_images(entry.path)]:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
