"""Macros in saved profiles, and protection of the mouse's other profile."""
import os
import tempfile
import unittest
from unittest import mock

from m811 import cli, factory, i18n, macro, profile
from m811.config import OFF_DPI_INFO, OFF_PROFILE, Binding, Buttons, General, same_settings, with_profile_of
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
        other.b[OFF_PROFILE] = 0x03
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
        general = with_profile_of(general, self.read_general())
        self.profiles[self.active] = [general, buttons or self.read_buttons_safe()]


class StateDir(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        env = mock.patch.dict(os.environ, XDG_STATE_HOME=self.dir, XDG_CONFIG_HOME=self.dir,
                              XDG_DATA_HOME=self.dir)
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


class TestActiveProfile(unittest.TestCase):
    # both profiles of a real mouse, in the order they came when pressing the profile button
    FIRST = bytes.fromhex(
        "08110000000000006417042500130027004f009f00070200000000000000000000000000000000000000000000"
        "ff00000000ff00ffffff00ffff9b0000ff00ffffffff460002420045ff00004207ff000000ff000000ffffff00"
        "00ffffff4600ff00ff020200ff000000ff000000ffffff0000ffffff0000ff00ffffffffff0000ff0000010203"
        "04050607424202ff000027400102ff0000a500")
    SECOND = bytes.fromhex(
        "08110000000000006417011500130027004f009f00070200000000000000000000000000000000000000000000"
        "ff00000000ff00ffffff00ffff9b0000ff00ffffffff460003420040ff00004207ff000000ff000000ffffff00"
        "00ffffff4600ff00ff020200ff000000ff000000ffffff0000ffffff4600ff00ffffffffff0000ff0000010203"
        "04050607424202ff000027400102ff00000300")

    def test_real_blocks(self):
        self.assertEqual(General(self.FIRST).profile, 1)
        self.assertEqual(General(self.SECOND).profile, 2)

    def test_unknown_marker(self):
        g = General(self.FIRST)
        g.b[OFF_PROFILE] = 0
        self.assertIsNone(g.profile)

    def test_write_keeps_the_marker(self):
        from m811.device import CMD_GENERAL, Mouse
        m = Mouse.__new__(Mouse)
        m.pid, m._lock_depth, m._lock_fd, written = 0x2E, 1, None, {}
        m.read_general = lambda: self.SECOND
        m.write_block = lambda cmd, block, _n: written.update({cmd: block})
        m.write_config(self.FIRST, None)
        self.assertEqual(General(written[CMD_GENERAL]).profile, 2)
        self.assertEqual(written[CMD_GENERAL][:OFF_PROFILE], self.FIRST[:OFF_PROFILE])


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
        i18n.setup("en")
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

    def test_follows_the_button(self):
        self.assertTrue(self.win.status_label.get_label().startswith("Profile 1 · "))
        self.mouse.active = 1
        self.win._check_profile()
        self.assertTrue(self.win.status_label.get_label().startswith("Profile 2 · "))
        self.assertEqual(int(self.win.dpi_rows[0].get_value()), 800)
        self.win.on_apply()     # the active profile is on screen: nothing to ask
        self.assertEqual(self.asked, [])
        self.assertEqual(self.mouse.profiles[0], self.before[0])

    def test_keeps_unsaved_changes(self):
        self.win.dpi_rows[0].set_value(1200)
        self.mouse.active = 1
        self.win._check_profile()
        self.assertTrue(self.win.status_label.get_label().startswith("Profile 2 · "))
        self.assertEqual(int(self.win.dpi_rows[0].get_value()), 1200)
        self.win.on_apply()
        self.assertEqual(len(self.asked), 1)
        self.asked[0]()         # overwriting doesn't copy the marker of profile 1
        self.assertEqual(General(self.mouse.profiles[1][0]).profile, 2)
        self.assertTrue(self.win.status_label.get_label().startswith("Profile 2 · "))

    def test_dpi_button_is_not_a_profile_change(self):
        g = bytearray(self.mouse.profiles[0][0])
        g[OFF_DPI_INFO] = 0x35
        self.mouse.profiles[0][0] = bytes(g)
        with mock.patch.object(self.win, "load") as load:
            self.win._check_profile()
        load.assert_not_called()
