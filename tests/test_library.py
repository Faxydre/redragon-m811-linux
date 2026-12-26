"""Saved profiles with the name and icon of a game."""
import os
import sqlite3
import unittest
from unittest import mock

from m811 import factory, games, i18n, library, macro, profile
from m811.config import OFF_PROFILE, General
from m811.library import Entry
from tests.test_gui import HAVE_GTK
from tests.test_profiles import FakeMouse, StateDir, buttons_with_macro


def write(path, data=""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(data)
    return path


class TestGames(StateDir):
    def manifest(self, library_dir, appid, name):
        write(f"{library_dir}/steamapps/appmanifest_{appid}.acf",
              f'"AppState"\n{{\n\t"appid"\t\t"{appid}"\n\t"name"\t\t"{name}"\n}}\n')

    def test_steam(self):
        root, other = f"{self.dir}/.local/share/Steam", f"{self.dir}/disk 2"
        cache = f"{root}/appcache/librarycache"
        write(f"{root}/steamapps/libraryfolders.vdf",
              f'"libraryfolders"\n{{\n"0" {{ "path"\t\t"{root}" }}\n"1" {{ "path" "{other}" }}\n}}')
        self.manifest(root, 10, "Current layout")
        self.manifest(root, 20, 'Old \\"layout\\"')
        self.manifest(other, 30, "Menu shortcut")
        self.manifest(other, 40, "Only a cover")
        self.manifest(other, 50, "No image")
        self.manifest(root, 60, "Proton 9.0")
        write(f"{cache}/10/library_600x900.jpg")
        icon = write(f"{cache}/10/{'0a' * 20}.jpg")
        old = write(f"{cache}/20_icon.jpg")
        write(f"{self.dir}/.local/share/icons/hicolor/32x32/apps/steam_icon_30.png")
        big = write(f"{self.dir}/.local/share/icons/hicolor/256x256/apps/steam_icon_30.png")
        cover = write(f"{cache}/40/abc/library_600x900.jpg")
        self.assertEqual({g.name: g.icon for g in games.steam_games(self.dir)},
                         {"Current layout": icon, 'Old "layout"': old, "Menu shortcut": big,
                          "Only a cover": cover, "No image": ""})

    def test_lutris(self):
        data = f"{self.dir}/.local/share"
        icon = write(f"{data}/icons/hicolor/128x128/apps/lutris_doom.png")
        os.makedirs(f"{data}/lutris")
        con = sqlite3.connect(f"{data}/lutris/pga.db")
        con.execute("CREATE TABLE games (name TEXT, slug TEXT, installed INTEGER)")
        con.executemany("INSERT INTO games VALUES (?, ?, ?)",
                        [("Doom", "doom", 1), ("Removed", "removed", 0)])
        con.commit()
        con.close()
        self.assertEqual(games.lutris_games(self.dir), [games.Game("Doom", icon)])

    def test_nothing_installed(self):
        self.assertEqual(games.steam_games(self.dir) + games.lutris_games(self.dir), [])


class TestLibrary(StateDir):
    def entry(self, icon=""):
        return Entry("Doom", icon, factory.GENERAL, buttons_with_macro(), {9: self.macro})

    def test_save_edit_and_delete(self):
        image = write(f"{self.dir}/a.png", "first")
        library.save(self.entry(image))
        os.remove(image)
        saved, = library.entries()
        self.assertEqual((saved.name, saved.macros), ("Doom", {9: self.macro}))
        with open(saved.icon) as f:
            self.assertEqual(f.read(), "first")
        self.assertEqual(profile.load(saved.path)[0], factory.GENERAL)   # an ordinary profile
        saved.name = "Doom II"
        library.save(saved)             # the image stays
        self.assertTrue(os.path.isfile(library.entries()[0].icon))
        saved.icon = write(f"{self.dir}/b.jpg", "second")
        library.save(saved)             # the old image goes
        self.assertEqual(len(os.listdir(library.directory())), 2)
        library.delete(library.entries()[0])
        self.assertEqual(os.listdir(library.directory()), [])

    def test_theme_icon_and_damaged_file(self):
        library.save(self.entry("steam"))
        write(f"{library.directory()}/broken.json", "[]")
        self.assertEqual([e.icon for e in library.entries()], ["steam"])

    def test_matches(self):
        e = self.entry()
        other = General(factory.GENERAL)
        other.b[OFF_PROFILE] = 0x03     # same settings in the mouse's other profile
        self.assertTrue(e.matches(other.bytes(), e.buttons, {9: self.macro}))
        self.assertFalse(e.matches(other.bytes(), e.buttons, {}))
        self.assertFalse(e.matches(other.bytes(), factory.BUTTONS, {9: self.macro}))


@unittest.skipUnless(HAVE_GTK, "needs GTK 4 and a display")
class TestLibraryPage(StateDir):
    def setUp(self):
        super().setUp()
        from gi.repository import Adw
        from m811 import gui
        Adw.init()
        i18n.setup("en")
        macro.save_store({9: self.macro})
        self.mouse = FakeMouse()
        for name, value in (("Mouse", lambda: self.mouse), ("list_hidraw", lambda: [])):
            p = mock.patch.object(gui, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.win = gui.Window(None)
        self.addCleanup(self.win.destroy)
        self.asked = []
        self.win._ask = lambda _h, _b, _l, action: self.asked.append(action)
        game = General(factory.GENERAL)
        game.dpi_levels = [3200]
        self.game = Entry("Tom & Jerry", "", game.bytes(), factory.BUTTONS)
        library.save(self.game)

    def rows(self):
        self.win._refresh_library()
        return {r.get_title(): r.get_subtitle() for r in self.win.library_rows}

    def test_first_tab(self):
        self.assertEqual(self.win.stack.get_visible_child_name(), "library")
        self.assertEqual(self.win.stack.get_pages().get_item(0).get_name(), "library")

    def test_asks_before_losing_unsaved_settings(self):
        before = self.mouse.read_general()
        self.win.on_library_apply(self.game)
        self.assertEqual(self.mouse.read_general(), before)
        self.asked[0]()
        self.assertEqual(General(self.mouse.read_general()).dpi_levels, [3200])
        self.assertEqual(self.rows(), {"Tom & Jerry": "In use"})

    def test_switches_directly_between_saved_profiles(self):
        library.save(Entry("Desktop", "", *self.win._current_settings()))
        self.assertEqual(self.rows(), {"Desktop": "In use", "Tom & Jerry": ""})
        self.win.on_library_apply(self.game)
        self.assertEqual(self.asked, [])
        self.assertEqual(self.rows(), {"Desktop": "", "Tom & Jerry": "In use"})

    def test_dialog(self):
        from m811 import gui
        done = []
        with mock.patch.object(gui.games, "installed",
                               lambda: [games.Game("Doom", "steam"), games.Game("A <b>", "")]):
            d = gui.ProfileDialog("t", "", "", lambda *a: done.append(a))
        self.assertFalse(d.ok.get_sensitive())
        d.list.emit("row-activated", d.list.get_row_at_index(0))
        self.assertTrue(d.ok.get_sensitive())
        d._finish()
        self.assertEqual(done, [("Doom", "steam")])

    def test_menu_apps(self):
        self.assertIsInstance(games.menu_apps(), list)
