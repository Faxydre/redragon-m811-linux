"""Macros in saved profiles, and protection of the mouse's other profile."""
import os
import tempfile
import unittest
from unittest import mock

from m811 import cli, factory, macro, profile
from m811.config import OFF_DPI_INFO, Binding, Buttons, General, same_settings
from m811.macro import Event, Macro
from tests.test_gui import HAVE_GTK


def buttons_with_macro():
    b = Buttons(factory.BUTTONS)
    b[8] = Binding.macro(9, 1, 1)
    return b.bytes()


class FakeMouse:
    """A mouse with two profiles; `active` is what the profile button toggles."""
    pid, path, wireless = 0x2E, "/dev/hidraw-test", False

    def __init__(self):
        other = General(factory.GENERAL)
        other.dpi_levels = [800]
        self.profiles = [[factory.GENERAL, buttons_with_macro()], [other.bytes(), factory.BUTTONS]]
        self.active = 0

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        pass

    close = __exit__

    def firmware(self):
        return "2911"

    def battery(self):
        return False, None

    def read_general(self):
        return self.profiles[self.active][0]

    def read_buttons_safe(self):
        return self.profiles[self.active][1]

    def write_config(self, general, buttons, macros=None):
        self.profiles[self.active] = [general, buttons or self.read_buttons_safe()]


class StateDir(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        env = mock.patch.dict(os.environ, XDG_STATE_HOME=self.dir, XDG_CONFIG_HOME=self.dir)
        env.start()
        self.addCleanup(env.stop)
        self.macro = Macro([Event(True, 4), Event(False, 4)])


class TestCommandLine(StateDir):
    def run_cli(self, *args):
        with mock.patch.object(cli, "Mouse", FakeMouse), mock.patch("builtins.print"):
            self.assertEqual(cli.main(args), 0)

    def test_save_includes_only_used_macros(self):
        macro.save_store({9: self.macro, 10: self.macro})
        path = os.path.join(self.dir, "p.json")
        self.run_cli("save", path)
        self.assertEqual(profile.load(path)[2], {9: self.macro})

    def test_load_remembers_macros(self):
        macro.save_store({3: self.macro})
        path = os.path.join(self.dir, "p.json")
        profile.save(path, factory.GENERAL, buttons_with_macro(), "", {9: self.macro})
        self.run_cli("load", path)
        self.assertEqual(sorted(macro.load_store()), [3, 9])


class TestSameSettings(unittest.TestCase):
    def test_ignores_active_dpi_level(self):
        g = bytearray(factory.GENERAL)
        g[OFF_DPI_INFO] = 0x35
        self.assertTrue(same_settings(g, factory.GENERAL))
        g[OFF_DPI_INFO] = 0x14
        self.assertFalse(same_settings(g, factory.GENERAL))


@unittest.skipUnless(HAVE_GTK, "needs GTK 4 and a display")
class TestApply(StateDir):
    def setUp(self):
        super().setUp()
        from gi.repository import Adw
        from m811 import gui
        Adw.init()
        self.mouse = FakeMouse()
        for name, value in (("Mouse", lambda: self.mouse), ("list_hidraw", lambda: [])):
            p = mock.patch.object(gui, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.win = gui.Window(None)
        self.addCleanup(self.win.destroy)
        self.asked = []
        self.win._confirm_overwrite = self.asked.append
        self.before = [list(p) for p in self.mouse.profiles]

    def test_writes_when_nothing_changed(self):
        self.win.dpi_rows[0].set_value(1200)
        self.win.on_apply()
        self.assertEqual(self.asked, [])
        self.assertEqual(General(self.mouse.profiles[0][0]).dpi_levels[0], 1200)
        self.win.on_apply()     # a second Apply doesn't ask either
        self.assertEqual(self.asked, [])

    def test_asks_after_profile_button(self):
        self.mouse.active = 1
        self.win.on_apply()
        self.assertEqual(len(self.asked), 1)
        self.assertEqual(self.mouse.profiles, self.before)   # nothing written
        self.asked[0]()
        self.assertNotEqual(self.mouse.profiles[1], self.before[1])
        self.assertEqual(self.mouse.profiles[0], self.before[0])

    def test_dialog_choices(self):
        from m811 import gui
        for choice, written in (("cancel", 0), ("reload", 0), ("overwrite", 1)):
            calls = []
            shown = []
            with mock.patch.object(gui.Adw.AlertDialog, "present", lambda d, _p: shown.append(d)):
                gui.Window._confirm_overwrite(self.win, lambda: calls.append(1))
            self.mouse.active = 1
            shown[0].emit("response", choice)
            self.assertEqual(len(calls), written, choice)
            if choice == "reload":
                self.assertEqual(int(self.win.dpi_rows[0].get_value()), 800)
