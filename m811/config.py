"""Translation of the M811 configuration blocks <-> readable values.

Only touches the bytes whose meaning was confirmed by recording the official
software; the rest of the block is preserved byte for byte.
"""
from dataclasses import dataclass

from .i18n import N_, _

# ---------------------------------------------------------------- general block
OFF_POLLING = 10
OFF_DPI_INFO = 11        # low nibble: number of levels; high: active level
OFF_DPI = 13             # 8 levels x 2 bytes (little-endian), value = DPI/50 - 1
OFF_DPI_COLOR = 45       # 8 levels x RGB
OFF_LED_MODE = 69
OFF_STREAM = 70          # Colorful Streaming: brightness<<4 | speed
OFF_STEADY = 72          # Steady: brightness<<4 | color index
OFF_BREATH = 76          # Breathing: brightness<<4 | speed
OFF_BREATH_NCOLORS = 77
OFF_PALETTE = 78         # 7 RGB colors
OFF_PROFILE = 152        # differs between the two profiles stored in the mouse
PROFILES = {0xA5: 1, 0x03: 2}

MAX_DPI_LEVELS = 5       # the official software uses 5 of the 8 slots
DPI_MIN, DPI_MAX, DPI_STEP = 50, 26000, 50

# code -> Hz. Measured by counting motion reports: 1 = ~128/s, 4 = ~964/s.
POLLING = {1: 125, 2: 250, 3: 500, 4: 1000}

LED_MODES = {1: N_("Colorful Streaming"), 2: N_("Steady"), 3: N_("Breathing")}
LEVEL_MAX = 4            # brightness and speed range from 0 to 4

PALETTE_NAMES = [N_("Red"), N_("Green"), N_("Blue"), N_("Yellow"), N_("Cyan"), N_("Orange"),
                 N_("Magenta")]


def dpi_to_raw(dpi):
    dpi = max(DPI_MIN, min(DPI_MAX, int(round(dpi / DPI_STEP)) * DPI_STEP))
    return dpi // DPI_STEP - 1


def raw_to_dpi(raw):
    return (raw + 1) * DPI_STEP


def _nib(b):
    return b >> 4, b & 0x0F


class General:
    def __init__(self, block):
        self.b = bytearray(block[:154])
        if len(self.b) < 154:
            raise ValueError("general block too short")

    def bytes(self):
        return bytes(self.b)

    # polling
    @property
    def polling_code(self):
        return self.b[OFF_POLLING]

    @property
    def polling_hz(self):
        return POLLING.get(self.b[OFF_POLLING])

    @polling_hz.setter
    def polling_hz(self, hz):
        code = {v: k for k, v in POLLING.items()}[hz]
        self.b[OFF_POLLING] = code

    # DPI
    @property
    def dpi_count(self):
        return self.b[OFF_DPI_INFO] & 0x0F

    @property
    def dpi_active(self):
        return self.b[OFF_DPI_INFO] >> 4

    def dpi_level(self, i):
        lo = OFF_DPI + 2 * i
        return raw_to_dpi(self.b[lo] | (self.b[lo + 1] << 8))

    @property
    def dpi_levels(self):
        return [self.dpi_level(i) for i in range(self.dpi_count)]

    @dpi_levels.setter
    def dpi_levels(self, levels):
        levels = list(levels)
        if not 1 <= len(levels) <= MAX_DPI_LEVELS:
            raise ValueError(_("Use 1 to {n} DPI levels.").format(n=MAX_DPI_LEVELS))
        for i in range(MAX_DPI_LEVELS):
            lo = OFF_DPI + 2 * i
            if i < len(levels):
                raw = dpi_to_raw(levels[i])
                self.b[lo], self.b[lo + 1] = raw & 0xFF, raw >> 8
            else:
                # the official software zeroes the value of a disabled level
                self.b[lo] = self.b[lo + 1] = 0
        active = self.dpi_active
        if not 1 <= active <= len(levels):
            active = 1
        self.b[OFF_DPI_INFO] = (active << 4) | len(levels)

    def dpi_color(self, i):
        o = OFF_DPI_COLOR + 3 * i
        return tuple(self.b[o:o + 3])

    def set_dpi_color(self, i, rgb):
        o = OFF_DPI_COLOR + 3 * i
        self.b[o:o + 3] = bytes(rgb)

    # lighting
    @property
    def led_mode(self):
        return self.b[OFF_LED_MODE]

    @led_mode.setter
    def led_mode(self, mode):
        if mode not in LED_MODES:
            raise ValueError("invalid lighting mode")
        self.b[OFF_LED_MODE] = mode

    def _get_pair(self, off):
        return _nib(self.b[off])

    def _set_pair(self, off, hi, lo):
        self.b[off] = ((hi & 0x0F) << 4) | (lo & 0x0F)

    @property
    def stream(self):  # (brightness, speed)
        return self._get_pair(OFF_STREAM)

    @stream.setter
    def stream(self, v):
        self._set_pair(OFF_STREAM, *v)

    @property
    def steady(self):  # (brightness, color index)
        return self._get_pair(OFF_STEADY)

    @steady.setter
    def steady(self, v):
        self._set_pair(OFF_STEADY, *v)

    @property
    def breathing(self):  # (brightness, speed)
        return self._get_pair(OFF_BREATH)

    @breathing.setter
    def breathing(self, v):
        self._set_pair(OFF_BREATH, *v)

    @property
    def profile(self):
        """Number of the profile this block belongs to (1 or 2), or None if unknown."""
        return PROFILES.get(self.b[OFF_PROFILE])

    def palette(self):
        return [tuple(self.b[OFF_PALETTE + 3 * i:OFF_PALETTE + 3 * i + 3]) for i in range(7)]


def with_profile_of(general, current):
    """The general block with the profile marker of another block. Settings copied from one
    profile to the other must not carry the marker, or both would look the same."""
    block = bytearray(general)
    block[OFF_PROFILE] = current[OFF_PROFILE]
    return bytes(block)


def same_settings(a, b):
    """Are two general blocks the same, apart from the active DPI level (which the mouse's
    DPI button changes)?"""
    a, b = bytearray(a[:154]), bytearray(b[:154])
    a[OFF_DPI_INFO] &= 0x0F
    b[OFF_DPI_INFO] &= 0x0F
    return a == b


# --------------------------------------------------------------- button block
N_BUTTONS = 20
OFF_BUTTONS = 8

# Redragon numbering (printed on the side keys and used in the official software)
# -> position in the mouse memory. Taken from the official software's Cfg.ini (K1..K16).
# 16 is the "Profile Button" under the mouse; the official software doesn't show it.
# Memory positions 17–20 are spare (the chip reserves 20, the mouse has 16 buttons).
#   (number, position, where it is)
LAYOUT = [
    (1, 8, N_("Side 1")), (2, 9, N_("Side 2")), (3, 10, N_("Side 3")), (4, 11, N_("Side 4")),
    (5, 12, N_("Side 5")), (6, 13, N_("Side 6")), (7, 14, N_("Side 7")), (8, 15, N_("Side 8")),
    (9, 0, N_("Left click")), (10, 1, N_("Right click")), (11, 2, N_("Wheel")),
    (12, 4, N_("Side rocker, front")), (13, 3, N_("Side rocker, rear")),
    (14, 5, N_("Behind the wheel, first")), (15, 6, N_("Behind the wheel, second")),
    (16, 7, N_("Profile button, underneath")),
]
SLOT_TO_NUMBER = {slot: num for num, slot, _ in LAYOUT}
NUMBER_TO_SLOT = {num: slot for num, slot, _ in LAYOUT}

T_MOUSE = 0x11
T_KEY = 0x21
T_MEDIA = 0x22
T_DPI_STEP = 0x41   # 41 01 = DPI +, 41 02 = DPI − (factory default of buttons 14 and 15)
T_FIRE = 0x31       # 31 01 <speed 3–255> <times 0–3> ("Fire key"; smaller = faster)
T_DPI = 0x50        # 50 01 = disabled, 50 02 = lighting on/off
T_MACRO = 0x70

DPI_STEPS = {0x01: N_("DPI +"), 0x02: N_("DPI −"), 0x00: N_("DPI loop")}
SPECIAL = {0x01: N_("Disabled"), 0x02: N_("Lighting on/off"), 0x06: N_("Profile switch")}
FIRE_SPEED = (3, 255)
FIRE_TIMES = (0, 3)
THREE_CLICK = (50, 3)   # the official software's "Three click" = Fire key 50 / 3

MOUSE_FUNCS = {0x01: N_("Left click"), 0x02: N_("Right click"), 0x04: N_("Middle click"),
               0x08: N_("Back"), 0x10: N_("Forward")}

# Multimedia keys in the Windows format (type 0x22): 3-byte mask, bit order taken
# from the mouse's HID descriptor (report 0x02, Consumer Page).
# The descriptor marks these fields as "constant", so Linux IGNORES them.
WIN_MEDIA = [
    ((0x01, 0, 0), N_("Next track")),
    ((0x02, 0, 0), N_("Previous track")),
    ((0x04, 0, 0), N_("Stop playback")),
    ((0x08, 0, 0), N_("Play/Pause")),
    ((0x10, 0, 0), N_("Mute")),
    ((0x40, 0, 0), N_("Volume up")),
    ((0x80, 0, 0), N_("Volume down")),
    ((0, 0x01, 0), N_("Media player")),
    ((0, 0x02, 0), N_("File manager")),
    ((0, 0x10, 0), N_("Email")),
    ((0, 0x20, 0), N_("Calculator")),
    ((0, 0, 0x01), N_("Search")),
    ((0, 0, 0x02), N_("Web browser")),
    ((0, 0, 0x04), N_("Browser back")),
    ((0, 0, 0x08), N_("Browser forward")),
    ((0, 0, 0x10), N_("Browser stop")),
    ((0, 0, 0x20), N_("Browser refresh")),
    ((0, 0, 0x40), N_("Favorites")),
]
WIN_MEDIA_NAMES = {bytes(m): n for m, n in WIN_MEDIA}

# Multimedia keys that WORK on Linux: sent as a keyboard key (type 0x21) with codes
# E8–FB, which the kernel translates (hid_keyboard table in hid-input.c).
MEDIA = [
    (0xE8, N_("Play/Pause")),
    (0xE9, N_("Stop playback")),
    (0xEA, N_("Previous track")),
    (0xEB, N_("Next track")),
    (0xED, N_("Volume up")),
    (0xEE, N_("Volume down")),
    (0xEF, N_("Mute")),
    (0xF0, N_("Web browser")),
    (0xF1, N_("Browser back")),
    (0xF2, N_("Browser forward")),
    (0xF3, N_("Browser stop")),
    (0xF4, N_("Search")),
    (0xFA, N_("Browser refresh")),
    (0xFB, N_("Calculator")),
    (0xF9, N_("Lock screen")),
]
MEDIA_NAMES = {code: n for code, n in MEDIA}
# Linux equivalent of each Windows-format function (when there is one)
WIN_TO_LINUX = {mask: next((c for c, n in MEDIA if n == name), None)
                for mask, name in WIN_MEDIA_NAMES.items()}


MODIFIERS = [(0x01, "Ctrl"), (0x02, "Shift"), (0x04, "Alt"), (0x08, "Super")]

# HID usage codes (keyboard) -> name
HID_KEYS = {}
for _i, _c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
    HID_KEYS[0x04 + _i] = _c
for _i, _c in enumerate("1234567890"):
    HID_KEYS[0x1E + _i] = _c
HID_KEYS.update({
    0x28: "Enter", 0x29: "Esc", 0x2A: "Backspace", 0x2B: "Tab", 0x2C: N_("Space"),
    0x2D: "-", 0x2E: "=", 0x2F: "[", 0x30: "]", 0x31: "\\", 0x33: ";", 0x34: "'",
    0x35: "`", 0x36: ",", 0x37: ".", 0x38: "/", 0x39: "Caps Lock",
    0x46: "Print Screen", 0x47: "Scroll Lock", 0x48: "Pause",
    0x49: "Insert", 0x4A: "Home", 0x4B: "Page Up", 0x4C: "Delete", 0x4D: "End",
    0x4E: "Page Down", 0x4F: N_("Right arrow"), 0x50: N_("Left arrow"),
    0x51: N_("Down arrow"), 0x52: N_("Up arrow"), 0x53: "Num Lock",
    0x54: "Num /", 0x55: "Num *", 0x56: "Num -", 0x57: "Num +", 0x58: "Num Enter",
    0x59: "Num 1", 0x5A: "Num 2", 0x5B: "Num 3", 0x5C: "Num 4", 0x5D: "Num 5",
    0x5E: "Num 6", 0x5F: "Num 7", 0x60: "Num 8", 0x61: "Num 9", 0x62: "Num 0",
    0x63: "Num .", 0x64: N_("\\ (ISO key)"), 0x65: "Menu", 0x85: "Num ,",
    0x87: N_("/ (ABNT2 key)"),
    0xE0: N_("Left Ctrl"), 0xE1: N_("Left Shift"), 0xE2: N_("Left Alt"), 0xE3: N_("Left Super"),
    0xE4: N_("Right Ctrl"), 0xE5: N_("Right Shift"), 0xE6: N_("Right Alt"),
    0xE7: N_("Right Super"),
})
for _i in range(12):
    HID_KEYS[0x3A + _i] = f"F{_i + 1}"
for _i in range(12):
    HID_KEYS[0x68 + _i] = f"F{_i + 13}"
# keys that can be assigned to a button (modifiers are a separate option)
BINDABLE_KEYS = [c for c in sorted(HID_KEYS) if c < 0xE0]


# {code: name} in the current keyboard layout, filled in by layout.refresh()
LAYOUT_NAMES = {}


def key_name(code):
    if code in LAYOUT_NAMES:
        return LAYOUT_NAMES[code]
    return _(HID_KEYS.get(code, "")) or _("key {code}").format(code=f"0x{code:02x}")


@dataclass
class Binding:
    raw: bytes  # 4 bytes

    @property
    def kind(self):
        return self.raw[0]

    def describe(self):
        t, a, b, c = self.raw
        if t == T_MOUSE and a in MOUSE_FUNCS:
            return _(MOUSE_FUNCS[a])
        if t == T_KEY and a == 0 and b in MEDIA_NAMES:
            return _(MEDIA_NAMES[b])
        if t == T_KEY:
            mods = [n for m, n in MODIFIERS if a & m]
            return "+".join(mods + [key_name(b)])
        if t == T_MEDIA:
            name = WIN_MEDIA_NAMES.get(self.raw[1:])
            name = _(name) if name else _("multimedia {code}").format(code=self.raw[1:].hex(" "))
            return _("{name} (Windows format, does not work on Linux)").format(name=name)
        if t == T_DPI_STEP and a in DPI_STEPS:
            return _(DPI_STEPS[a])
        if t == T_DPI and a in SPECIAL:
            return _(SPECIAL[a])
        if t == T_FIRE:
            if (b, c) == THREE_CLICK:
                return _("Three click")
            return _("Fire key (speed {speed}, {times} times)").format(speed=b, times=c)
        if t == T_DPI:
            return _("DPI function ({code})").format(code=f"0x{a:02x}")
        if t == T_MACRO:
            return _("Macro {n}").format(n=a)
        return _("Other ({code})").format(code=self.raw.hex(" "))

    @staticmethod
    def mouse(func):
        return Binding(bytes([T_MOUSE, func, 0, 0]))

    @staticmethod
    def special(code):
        return Binding(bytes([T_DPI, code, 0, 0]))

    @staticmethod
    def fire(speed, times):
        return Binding(bytes([T_FIRE, 0x01, speed, times]))

    @staticmethod
    def dpi_step(step):
        return Binding(bytes([T_DPI_STEP, step, 0, 0]))

    @staticmethod
    def media(code):
        """Multimedia function in the format Linux understands."""
        return Binding(bytes([T_KEY, 0, code, 0]))

    def linux_equivalent(self):
        """For a multimedia key in the Windows format, the equivalent that works on Linux."""
        if self.kind == T_MEDIA:
            code = WIN_TO_LINUX.get(self.raw[1:])
            return Binding.media(code) if code else None
        return None

    @staticmethod
    def key(code, mods=0):
        return Binding(bytes([T_KEY, mods, code, 0]))

    @staticmethod
    def macro(index, mode, option=1):
        """Button that runs the macro stored at the given index (see macro.py)."""
        return Binding(bytes([T_MACRO, index, mode, option if mode == 1 else 0]))


class Buttons:
    def __init__(self, block):
        self.b = bytearray(block[:OFF_BUTTONS + 4 * N_BUTTONS])
        if len(self.b) < OFF_BUTTONS + 4 * N_BUTTONS:
            raise ValueError("button block too short")

    def bytes(self):
        return bytes(self.b)

    def __getitem__(self, i):
        o = OFF_BUTTONS + 4 * i
        return Binding(bytes(self.b[o:o + 4]))

    def __setitem__(self, i, binding):
        o = OFF_BUTTONS + 4 * i
        self.b[o:o + 4] = binding.raw

    def __len__(self):
        return N_BUTTONS

    def windows_media_slots(self):
        """Positions with Windows-format multimedia that can be converted."""
        return [i for i in range(N_BUTTONS) if self[i].linux_equivalent()]

    def convert_windows_media(self):
        slots = self.windows_media_slots()
        for i in slots:
            self[i] = self[i].linux_equivalent()
        return slots

    def validate(self):
        # same rule as the official software: some button must be left click
        if not any(self[i].raw[:2] == bytes([T_MOUSE, 0x01]) for i in range(N_BUTTONS)):
            raise ValueError(_('At least one button must be "Left click".'))
