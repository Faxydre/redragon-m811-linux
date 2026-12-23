"""Key names for the keyboard layout."""
import os
import shutil
import subprocess
import unittest

from m811 import config, i18n, layout
from m811.config import Binding
from m811.macro import Event

ROWS = [(2, 11), (16, 25), (30, 40), (44, 53)]


def keyboard(plain, shifted):
    """char() function from the four rows, one string per row."""
    chars = {}
    for (first, last), p, s in zip(ROWS, plain, shifted):
        for ev, a, b in zip(range(first, last + 1), p, s):
            chars[ev] = (a, b)
    return lambda ev, shift: chars.get(ev, ("", ""))[shift]


AZERTY = keyboard(["&é\"'(-è_çà", "azertyuiop", "qsdfghjklmù", "wxcvbn,;:!"],
                  ["1234567890", "AZERTYUIOP", "QSDFGHJKLM%", "WXCVBN?./§"])
RUSSIAN = keyboard(["1234567890", "йцукенгшщз", "фывапролджэ", "ячсмитьбю."],
                   ["!\"№;%:?*()", "ЙЦУКЕНГШЩЗ", "ФЫВАПРОЛДЖЭ", "ЯЧСМИТЬБЮ,"])


class TestNames(unittest.TestCase):
    def setUp(self):
        i18n.setup("en")

    def tearDown(self):
        config.LAYOUT_NAMES = {}

    def test_azerty(self):
        config.LAYOUT_NAMES = layout.names(AZERTY)
        self.assertEqual(Binding.key(0x1A, 1).describe(), "Ctrl+Z")   # position of W on QWERTY
        self.assertEqual(Binding.key(0x1D, 1).describe(), "Ctrl+W")
        self.assertEqual(Binding.key(0x04).describe(), "Q")
        self.assertEqual(Binding.key(0x33).describe(), "M")
        self.assertEqual(Binding.key(0x1E).describe(), "& / 1")
        self.assertEqual(Binding.key(0x1F).describe(), "é / 2")
        self.assertEqual(Binding.key(0x3A).describe(), "F1")          # doesn't depend on the layout
        self.assertEqual(Event(True, 0x1A).label(), "↓ Z")

    def test_non_latin_alphabet_keeps_qwerty(self):
        self.assertEqual(layout.names(RUSSIAN), {})

    def test_no_layout(self):
        self.assertEqual(layout.names(lambda ev, shift: ""), {})
        self.assertEqual(Binding.key(0x1D, 1).describe(), "Ctrl+Z")


@unittest.skipUnless(os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY")
                     and os.environ.get("M811_TEST_XKB") and shutil.which("setxkbmap"),
                     "changes the X layout: only with M811_TEST_XKB=1 on a virtual display")
class TestX11(unittest.TestCase):
    def tearDown(self):
        config.LAYOUT_NAMES = {}
        subprocess.run(["setxkbmap", "us"], check=True)

    def test_azerty(self):
        # new process: independent of any display already opened by the other tests
        subprocess.run(["setxkbmap", "fr"], check=True)
        out = subprocess.run(["/usr/bin/env", "python3", "-c",
                              "from m811 import layout; from m811.config import key_name;"
                              "layout.refresh(); print(key_name(0x1D), key_name(0x1A),"
                              " key_name(0x1E), key_name(0x2F))"],
                             capture_output=True, text=True, check=True).stdout.strip()
        self.assertEqual(out, "W Z & / 1 ^")
