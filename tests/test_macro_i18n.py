import glob
import os
import re
import tempfile
import unittest

from m811 import i18n
from m811.config import T_MACRO, Binding, Buttons
from m811.macro import MAX_EVENTS, Event, Macro

# macro recorded by the official software (index 1, 26 events), useful bytes only
CAPTURED = bytes.fromhex(
    "0830020000000000 01 00 1a"
    "510504 d04404 502007 509c16 d06016 503f09 d08d07 d00c09".replace(" ", ""))


class TestMacro(unittest.TestCase):
    def test_captured_events(self):
        data = CAPTURED + bytes(3 * 18)
        data = data[:11] + data[11:]
        ev = [Event.decode(data[11 + 3 * i:14 + 3 * i]) for i in range(8)]
        # 0x51 0x05: the command's low bit is the 9th bit of the delay -> 261 ms
        self.assertEqual((ev[0].down, ev[0].code, ev[0].delay), (True, 0x04, 261))
        self.assertEqual((ev[1].down, ev[1].delay), (False, 68))

    def test_round_trip(self):
        m = Macro([Event(True, 0x04, 261), Event(False, 0x04, 1),
                   Event(True, 0x01, 50, mouse=True), Event(False, 0x01, 511, mouse=True)])
        rep = m.report(3)
        self.assertEqual(len(rep), 520)
        self.assertEqual(rep[:11], bytes([8, 0x30, 2, 0, 0, 0, 0, 0, 3, 0, 4]))
        self.assertEqual(rep[11:14], bytes([0x51, 0x05, 0x04]))
        self.assertEqual(rep[17:20], bytes([0x10, 50, 0x01]))
        self.assertEqual(rep[20:23], bytes([0x91, 0xFF, 0x01]))
        self.assertEqual(Macro.from_report(rep).events, m.events)

    def test_delay_never_zero(self):
        # a delay of 0 makes the mouse ignore the event
        self.assertEqual(Event(True, 4, 0).encode()[1], 1)

    def test_limits(self):
        with self.assertRaises(ValueError):
            Macro().report(1)
        with self.assertRaises(ValueError):
            Macro([Event(True, 4)] * (MAX_EVENTS + 1)).report(1)

    def test_binding(self):
        b = Binding.macro(5, 1, 3)
        self.assertEqual(b.raw, bytes([T_MACRO, 5, 1, 3]))
        self.assertEqual(Binding.macro(5, 4, 9).raw, bytes([T_MACRO, 5, 4, 0]))

    def test_profile_with_macro(self):
        from m811 import profile
        from tests.test_config import BUTTONS, GENERAL
        m = Macro([Event(True, 4), Event(False, 4)], "test")
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "p.json")
            profile.save(path, GENERAL, BUTTONS, "2911", {2: m})
            g, b, macros = profile.load(path)
        self.assertEqual((g, b), (GENERAL, BUTTONS))
        self.assertEqual(macros[2].events, m.events)
        Buttons(b).validate()


class TestI18n(unittest.TestCase):
    def tearDown(self):
        i18n.setup("en")

    def test_valid_po_files(self):
        pos = glob.glob(os.path.join(i18n.LOCALE_DIR, "*.po"))
        self.assertTrue(pos)
        for po in pos:
            for msgid, msgstr in i18n.parse_po(po).items():
                self.assertEqual(set(re.findall(r"\{\w+\}", msgid)),
                                 set(re.findall(r"\{\w+\}", msgstr)),
                                 f"{os.path.basename(po)}: {msgid!r}")

    def test_system_language(self):
        env = dict(os.environ)
        try:
            for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES"):
                os.environ.pop(var, None)
            os.environ["LANG"] = "pt_BR.UTF-8"
            self.assertEqual(i18n.setup("auto"), "pt_BR")
            self.assertEqual(i18n._("Apply"), "Aplicar")
            os.environ["LANG"] = "pt_PT.UTF-8"   # no pt_PT: falls back to pt_BR
            self.assertEqual(i18n.setup("auto"), "pt_BR")
            os.environ["LANG"] = "xx_YY.UTF-8"   # nonexistent language: English
            self.assertEqual(i18n.setup("auto"), "en")
            self.assertEqual(i18n._("Apply"), "Apply")
        finally:
            os.environ.clear()
            os.environ.update(env)

    def test_manual_choice(self):
        self.assertEqual(i18n.setup("pt_BR"), "pt_BR")
        self.assertEqual(Binding.mouse(1).describe(), "Clique esquerdo")


if __name__ == "__main__":
    unittest.main()


class TestFactory(unittest.TestCase):
    def test_factory_defaults(self):
        from m811 import factory
        from m811.config import NUMBER_TO_SLOT, General
        g, b = General(factory.GENERAL), Buttons(factory.BUTTONS)
        self.assertEqual(g.dpi_levels, [1000, 2000, 4000, 8000, 26000])
        self.assertEqual(g.polling_hz, 125)   # measured: code 1 = ~125 reports/s
        b.validate()
        self.assertEqual(b[NUMBER_TO_SLOT[1]].describe(), "1")
        self.assertEqual(b[NUMBER_TO_SLOT[14]].raw, Binding.dpi_step(1).raw)
        self.assertEqual(b[NUMBER_TO_SLOT[15]].describe(), "DPI −")


class TestBatteryWarning(unittest.TestCase):
    def test_warns_once_and_rearms(self):
        from m811.battery import Watcher

        class Fake:
            def __init__(self):
                self.sent = []

            def send(self, title, body, critical=False):
                self.sent.append(critical)
                return True

        n = Fake()
        w = Watcher(n)
        seq = [(True, 50), (True, 21), (True, 20), (True, 19), (True, 15), (True, 10),
               (True, 9), (False, None), (True, 30), (True, 20), (True, 5)]
        got = [w.update(*x) for x in seq]
        self.assertEqual(got, [None, None, 20, None, None, 10, None, None, None, 20, 10])
        self.assertEqual(n.sent, [False, True, False, True])

    def test_starts_already_critical(self):
        from m811.battery import Watcher

        class Fake:
            sent = 0

            def send(self, *a, **k):
                Fake.sent += 1
                return True
        w = Watcher(Fake())
        self.assertEqual(w.update(True, 8), 10)
        self.assertIsNone(w.update(True, 7))
        self.assertEqual(Fake.sent, 1)   # doesn't send the 20% warning as well
