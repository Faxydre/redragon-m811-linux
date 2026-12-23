"""Interface smoke test: the dialogs open for every kind of button."""
import os
import unittest

try:
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw
    HAVE_GTK = bool(os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY"))
except (ImportError, ValueError):
    HAVE_GTK = False

# in the automated tests on GitHub this test must not be skipped silently
if os.environ.get("M811_REQUIRE_GUI") and not HAVE_GTK:
    raise RuntimeError("M811_REQUIRE_GUI: GTK 4/libadwaita or the display are not available")


@unittest.skipUnless(HAVE_GTK, "needs GTK 4 and a display")
class TestDialogs(unittest.TestCase):
    def test_dialogs(self):
        Adw.init()
        from m811 import factory, gui
        from m811.config import Binding, Buttons
        from m811.macro import Event, Macro
        b = Buttons(factory.BUTTONS)
        extras = [Binding.key(4, 1), Binding.media(0xE8), Binding.macro(3, 1, 2),
                  Binding(bytes([0x22, 0x40, 0, 0])), Binding(bytes([0x99, 1, 2, 3])),
                  Binding.fire(40, 3), Binding.fire(50, 3), Binding.special(2), Binding.dpi_step(0)]
        for binding in [b[i] for i in range(len(b))] + extras:
            gui.ButtonDialog("t", binding, None, lambda *a: None)
        gui.ButtonDialog("t", Binding.macro(3, 1, 2), Macro([Event(True, 4)]), lambda *a: None)
        gui.MacroEditor("m", Macro([Event(True, 4), Event(False, 4)]), lambda *a: None)
