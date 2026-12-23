"""Key names for the keyboard layout in use (AZERTY, QWERTZ, Dvorak…).

The mouse stores the key POSITION (HID code), and the system converts it with the active
layout: the "Z" position on QWERTY types "W" on AZERTY. Here the app asks GDK what each
position types and shows that name. Only the names change; the bytes written are the same.
Without a display, without GTK or with a non-Latin alphabet, the US QWERTY names are kept.
"""
import ctypes
import ctypes.util

from . import config
from .keymap import EVDEV_TO_HID

# positions that type characters and vary between layouts (numeric keypad aside)
CHAR_CODES = [*range(0x04, 0x28), *range(0x2D, 0x32), *range(0x33, 0x39), 0x64, 0x87]
HID_TO_EVDEV = {hid: ev for ev, hid in EVDEV_TO_HID.items()}

DEAD = {"dead_circumflex": "^", "dead_diaeresis": "¨", "dead_grave": "`", "dead_acute": "´",
        "dead_tilde": "~", "dead_cedilla": "¸", "dead_caron": "ˇ", "dead_breve": "˘",
        "dead_abovering": "˚", "dead_doubleacute": "˝", "dead_ogonek": "˛",
        "dead_abovedot": "˙", "dead_macron": "¯"}


def label(base, shifted):
    """Name of a key from what it types without and with Shift ("" if nothing)."""
    if base and base != shifted and base.upper() == shifted:
        return shifted              # letter: "a" -> "A"
    if shifted.isdigit() and not base.isdigit():
        return f"{base} / {shifted}" if base else shifted   # AZERTY: "& / 1"
    return base


def names(char):
    """{HID code: name} for a layout; char(evdev, shift) returns what the key types."""
    found = {}
    for code in CHAR_CODES:
        ev = HID_TO_EVDEV[code]
        text = label(char(ev, False), char(ev, True))
        if text:
            found[code] = text
    # non-Latin alphabet (Russian, Greek…): shortcuts are still known by their QWERTY names
    if sum(len(t) == 1 and "A" <= t <= "Z" for t in found.values()) < 20:
        return {}
    # extra key that repeats another position: keep its own name, which tells it apart
    for code in (0x64, 0x87):
        if found.get(code) in [t for c, t in found.items() if c != code]:
            del found[code]
    return found


class _XkbState(ctypes.Structure):
    _fields_ = [("group", ctypes.c_ubyte), ("rest", ctypes.c_ubyte * 63)]


def _x11_group():
    """Active layout on X11, which GTK 4 doesn't report."""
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
    # GTK 4.18+ property; before that, assume the first layout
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
    """Updates the names used by config.key_name; True if they changed."""
    new = _detect()
    changed = new != config.LAYOUT_NAMES
    config.LAYOUT_NAMES = new
    return changed
