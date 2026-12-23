"""Nomes das teclas conforme o layout de teclado em uso (AZERTY, QWERTZ, Dvorak…).

O mouse guarda a POSIÇÃO da tecla (código HID), e o sistema a converte pelo layout ativo:
a posição do "Z" no QWERTY digita "W" no AZERTY. Aqui o app pergunta ao GDK o que cada
posição digita e mostra esse nome. Só os nomes mudam; os bytes gravados são os mesmos.
Sem tela, sem GTK ou com um alfabeto não latino, ficam os nomes do QWERTY americano.
"""
import ctypes
import ctypes.util

from . import config
from .keymap import EVDEV_TO_HID

# posições que digitam caracteres e mudam de layout para layout (fora o teclado numérico)
CHAR_CODES = [*range(0x04, 0x28), *range(0x2D, 0x32), *range(0x33, 0x39), 0x64, 0x87]
HID_TO_EVDEV = {hid: ev for ev, hid in EVDEV_TO_HID.items()}

DEAD = {"dead_circumflex": "^", "dead_diaeresis": "¨", "dead_grave": "`", "dead_acute": "´",
        "dead_tilde": "~", "dead_cedilla": "¸", "dead_caron": "ˇ", "dead_breve": "˘",
        "dead_abovering": "˚", "dead_doubleacute": "˝", "dead_ogonek": "˛",
        "dead_abovedot": "˙", "dead_macron": "¯"}


def label(base, shifted):
    """Nome de uma tecla a partir do que ela digita sem e com Shift ("" se nada)."""
    if base and base != shifted and base.upper() == shifted:
        return shifted              # letra: "a" -> "A"
    if shifted.isdigit() and not base.isdigit():
        return f"{base} / {shifted}" if base else shifted   # AZERTY: "& / 1"
    return base


def names(char):
    """{código HID: nome} para um layout; char(evdev, shift) devolve o que a tecla digita."""
    found = {}
    for code in CHAR_CODES:
        ev = HID_TO_EVDEV[code]
        text = label(char(ev, False), char(ev, True))
        if text:
            found[code] = text
    # alfabeto não latino (russo, grego…): os atalhos continuam conhecidos pelo QWERTY
    if sum(len(t) == 1 and "A" <= t <= "Z" for t in found.values()) < 20:
        return {}
    # tecla extra que repete outra posição: fica com o nome próprio, que a distingue
    for code in (0x64, 0x87):
        if found.get(code) in [t for c, t in found.items() if c != code]:
            del found[code]
    return found


class _XkbState(ctypes.Structure):
    _fields_ = [("group", ctypes.c_ubyte), ("rest", ctypes.c_ubyte * 63)]


def _x11_group():
    """Layout ativo no X11, que o GTK 4 não informa."""
    x = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
    x.XOpenDisplay.restype = ctypes.c_void_p
    x.XOpenDisplay.argtypes = [ctypes.c_char_p]
    x.XkbGetState.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.POINTER(_XkbState)]
    x.XCloseDisplay.argtypes = [ctypes.c_void_p]
    dpy = x.XOpenDisplay(None)
    if not dpy:
        return 0
    try:
        state = _XkbState()
        return state.group if x.XkbGetState(dpy, 0x100, ctypes.byref(state)) == 0 else 0
    finally:
        x.XCloseDisplay(dpy)


def _active_group(display):
    if "X11" in type(display).__name__:
        try:
            return _x11_group()
        except (OSError, AttributeError):
            return 0
    seat = display.get_default_seat()
    keyboard = seat.get_keyboard() if seat else None
    # propriedade do GTK 4.18+; antes disso vale o primeiro layout
    if keyboard and keyboard.find_property("active-layout-index"):
        return max(0, keyboard.get_property("active-layout-index"))
    return 0


def _detect():
    try:
        import gi
        gi.require_version("Gdk", "4.0")
        from gi.repository import Gdk
    except (ImportError, ValueError):
        return {}
    display = Gdk.Display.get_default() or Gdk.Display.open(None)
    if display is None:
        return {}
    group = _active_group(display)

    def char(ev, shift):
        state = Gdk.ModifierType.SHIFT_MASK if shift else Gdk.ModifierType(0)
        ok, keyval, *_rest = display.translate_key(ev + 8, state, group)
        if not ok:
            return ""
        dead = DEAD.get(Gdk.keyval_name(keyval))
        if dead:
            return dead
        uni = Gdk.keyval_to_unicode(keyval)
        text = chr(uni) if uni else ""
        return text if text.isprintable() and not text.isspace() else ""

    return names(char)


def refresh():
    """Atualiza os nomes usados por config.key_name; True se mudaram."""
    new = _detect()
    changed = new != config.LAYOUT_NAMES
    config.LAYOUT_NAMES = new
    return changed
