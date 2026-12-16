"""Teste de fumaça da interface: os diálogos abrem para todo tipo de botão."""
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

# nos testes automáticos do GitHub este teste não pode ser pulado sem aviso
if os.environ.get("M811_REQUIRE_GUI") and not HAVE_GTK:
    raise RuntimeError("M811_REQUIRE_GUI: GTK 4/libadwaita ou a tela não estão disponíveis")


@unittest.skipUnless(HAVE_GTK, "precisa de GTK 4 e de uma tela")
class TestDialogos(unittest.TestCase):
    def test_dialogos(self):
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
