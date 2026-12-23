"""Nomes das teclas conforme o layout de teclado."""
import os
import shutil
import subprocess
import unittest

from m811 import config, i18n, layout
from m811.config import Binding
from m811.macro import Event

ROWS = [(2, 11), (16, 25), (30, 40), (44, 53)]


def keyboard(plain, shifted):
    """Função char() a partir das quatro fileiras, uma string por fileira."""
    chars = {}
    for (first, last), p, s in zip(ROWS, plain, shifted):
        for ev, a, b in zip(range(first, last + 1), p, s):
            chars[ev] = (a, b)
    return lambda ev, shift: chars.get(ev, ("", ""))[shift]


AZERTY = keyboard(["&é\"'(-è_çà", "azertyuiop", "qsdfghjklmù", "wxcvbn,;:!"],
                  ["1234567890", "AZERTYUIOP", "QSDFGHJKLM%", "WXCVBN?./§"])
RUSSIAN = keyboard(["1234567890", "йцукенгшщз", "фывапролджэ", "ячсмитьбю."],
                   ["!\"№;%:?*()", "ЙЦУКЕНГШЩЗ", "ФЫВАПРОЛДЖЭ", "ЯЧСМИТЬБЮ,"])


class TestNomes(unittest.TestCase):
    def setUp(self):
        i18n.setup("en")

    def tearDown(self):
        config.LAYOUT_NAMES = {}

    def test_azerty(self):
        config.LAYOUT_NAMES = layout.names(AZERTY)
        self.assertEqual(Binding.key(0x1A, 1).describe(), "Ctrl+Z")   # posição do W no QWERTY
        self.assertEqual(Binding.key(0x1D, 1).describe(), "Ctrl+W")
        self.assertEqual(Binding.key(0x04).describe(), "Q")
        self.assertEqual(Binding.key(0x33).describe(), "M")
        self.assertEqual(Binding.key(0x1E).describe(), "& / 1")
        self.assertEqual(Binding.key(0x1F).describe(), "é / 2")
        self.assertEqual(Binding.key(0x3A).describe(), "F1")          # não depende do layout
        self.assertEqual(Event(True, 0x1A).label(), "↓ Z")

    def test_alfabeto_nao_latino_mantem_qwerty(self):
        self.assertEqual(layout.names(RUSSIAN), {})

    def test_sem_layout(self):
        self.assertEqual(layout.names(lambda ev, shift: ""), {})
        self.assertEqual(Binding.key(0x1D, 1).describe(), "Ctrl+Z")


@unittest.skipUnless(os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY")
                     and os.environ.get("M811_TEST_XKB") and shutil.which("setxkbmap"),
                     "muda o layout do X: só com M811_TEST_XKB=1 numa tela virtual")
class TestX11(unittest.TestCase):
    def tearDown(self):
        config.LAYOUT_NAMES = {}
        subprocess.run(["setxkbmap", "us"], check=True)

    def test_azerty(self):
        # processo novo a cada vez: o GDK lê o layout ao abrir a tela
        subprocess.run(["setxkbmap", "fr"], check=True)
        out = subprocess.run(["/usr/bin/env", "python3", "-c",
                              "from m811 import layout; from m811.config import key_name;"
                              "layout.refresh(); print(key_name(0x1D), key_name(0x1A),"
                              " key_name(0x1E), key_name(0x2F))"],
                             capture_output=True, text=True, check=True).stdout.strip()
        self.assertEqual(out, "W Z & / 1 ^")
