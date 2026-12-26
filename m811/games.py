"""Installed games and apps, with their icons, to illustrate the saved profiles.

Everything is read from local files: the Steam and Lutris libraries, and the application
menu (which also has the games other launchers add to it). Nothing is downloaded.
"""
import glob
import os
import re
import sqlite3
from dataclasses import dataclass

STEAM_ROOTS = ("~/.local/share/Steam", "~/.steam/steam", "~/.steam/debian-installation",
               "~/.var/app/com.valvesoftware.Steam/.local/share/Steam",
               "~/snap/steam/common/.local/share/Steam")
# what Steam installs besides games
STEAM_TOOLS = re.compile(r"^(Proton\b|Steam Linux Runtime|Steamworks Common)")
LUTRIS_DATA = ("~/.local/share", "~/.var/app/net.lutris.Lutris/data")
# largest first, when the same icon exists in several sizes
_SIZE = re.compile(r"/(\d+)x\d+/")


@dataclass
class Game:
    name: str
    icon: str = ""        # path of an image, or name of a theme icon; "" if unknown
    is_game: bool = True  # False for the other apps in the menu


def _largest(paths):
    def size(path):
        m = _SIZE.search(path)
        return int(m.group(1)) if m else 0
    return max(paths, key=size, default="")


def _first_file(*patterns):
    for pattern in patterns:
        found = sorted(p for p in glob.glob(pattern) if os.path.isfile(p))
        if found:
            return found[0]
    return ""


def _steam_icon(root, appid, home):
    themed = _largest(glob.glob(os.path.join(
        home, ".local/share/icons/hicolor/*/apps", f"steam_icon_{appid}.png")))
    if themed:
        return themed
    cache = os.path.join(glob.escape(root), "appcache", "librarycache")
    own = os.path.join(cache, appid)
    # the icon is named after its hash; older Steam versions kept every file in one folder
    return _first_file(os.path.join(own, "[0-9a-f]" * 40 + ".jpg"),
                       os.path.join(cache, f"{appid}_icon.jpg"),
                       os.path.join(own, "library_600x900.jpg"),
                       os.path.join(own, "*", "library_600x900.jpg"),
                       os.path.join(own, "*", "library_capsule.jpg"),
                       os.path.join(cache, f"{appid}_library_600x900.jpg"))


def _read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def _vdf_values(text, key):
    return [re.sub(r"\\(.)", r"\1", v)
            for v in re.findall(rf'"{key}"\s+"((?:[^"\\]|\\.)*)"', text, re.IGNORECASE)]


def steam_games(home=None):
    home = home or os.path.expanduser("~")
    games, seen = [], set()
    roots = {os.path.realpath(r.replace("~", home, 1)) for r in STEAM_ROOTS}
    for root in sorted(r for r in roots if os.path.isdir(r)):
        libraries = {root}
        text = _read(os.path.join(root, "steamapps", "libraryfolders.vdf"))
        libraries.update(os.path.realpath(p) for p in _vdf_values(text, "path"))
        for library in sorted(libraries):
            for manifest in sorted(glob.glob(os.path.join(glob.escape(library), "steamapps",
                                                          "appmanifest_*.acf"))):
                text = _read(manifest)
                appid, name = _vdf_values(text, "appid"), _vdf_values(text, "name")
                if not appid or not name or not appid[0].isdigit() or appid[0] in seen:
                    continue
                if STEAM_TOOLS.match(name[0]):
                    continue
                seen.add(appid[0])
                games.append(Game(name[0], _steam_icon(root, appid[0], home)))
    return games


def lutris_games(home=None):
    home = home or os.path.expanduser("~")
    games = []
    for data in LUTRIS_DATA:
        data = data.replace("~", home, 1)
        db = os.path.join(data, "lutris", "pga.db")
        if not os.path.isfile(db):
            continue
        try:
            con = sqlite3.connect(f"file:{db.replace('?', '%3f').replace('#', '%23')}?mode=ro",
                                  uri=True, timeout=1)
            try:
                rows = con.execute("SELECT name, slug FROM games WHERE installed = 1").fetchall()
            finally:
                con.close()
        except sqlite3.Error:
            continue
        for name, slug in rows:
            if not name:
                continue
            icons = os.path.join(data, "icons/hicolor/*/apps", f"lutris_{slug}.png")
            games.append(Game(name, _largest(glob.glob(icons))
                              or _first_file(os.path.join(data, "lutris/coverart",
                                                          f"{slug}.*"))))
    return games


def menu_apps():
    from gi.repository import Gio
    apps = []
    for info in Gio.AppInfo.get_all():
        if not info.should_show():
            continue
        icon = info.get_icon()
        if isinstance(icon, Gio.FileIcon):
            name = icon.get_file().get_path() or ""
        elif isinstance(icon, Gio.ThemedIcon):
            name = icon.get_names()[0]
        else:
            name = ""
        categories = (getattr(info, "get_categories", lambda: "")() or "").split(";")
        apps.append(Game(info.get_display_name(), name, "Game" in categories))
    return apps


def installed():
    """Games first, then the other apps, by name and without repeats."""
    found = {}
    for game in [*steam_games(), *lutris_games(), *menu_apps()]:
        known = found.setdefault(game.name.casefold(), game)
        if not known.icon:
            known.icon = game.icon
    return sorted(found.values(), key=lambda g: (not g.is_game, g.name.casefold()))
