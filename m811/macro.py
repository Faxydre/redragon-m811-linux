"""M811 macros.

Format (confirmed by recording the official software, and same as libratbag's Sinowealth driver):

  report 0x08, command 0x30, 520 bytes:
    08 30 02 00 00 00 00 00 <index> 00 <number of events> <events...>
  each event has 3 bytes:
    <command | delay bit 8> <delay in ms, low 8 bits> <code>
    command: 0x50 key down, 0xD0 key up (code = keyboard HID usage)
             0x10 button down, 0x90 button up (code = button mask)
    the delay is the wait AFTER the event; 0 makes the mouse ignore the event.

  in the button block: 70 <index> <mode> <option>
    mode 1 = repeat <option> times, 2 = repeat until another button is pressed,
    4 = repeat while the button is held.

The mouse doesn't allow reading macros back, so the app keeps a local copy.
"""
import json
import os
from dataclasses import dataclass, field

from .i18n import N_, _

MAX_EVENTS = 168
MAX_DELAY = 511   # 9 bits (the official software uses the command's low bit)
MIN_DELAY = 1

CMD_KEY_DOWN, CMD_KEY_UP = 0x50, 0xD0
CMD_BTN_DOWN, CMD_BTN_UP = 0x10, 0x90

MODE_REPEAT, MODE_UNTIL_PRESSED, MODE_WHILE_HELD = 1, 2, 4
MODES = [
    (MODE_REPEAT, N_("Run a number of times")),
    (MODE_WHILE_HELD, N_("Repeat while the button is held")),
    (MODE_UNTIL_PRESSED, N_("Repeat until another button is pressed")),
]

MOUSE_BUTTONS = {0x01: N_("Left click"), 0x02: N_("Right click"), 0x04: N_("Middle click"),
                 0x08: N_("Back"), 0x10: N_("Forward")}


@dataclass
class Event:
    down: bool          # pressed (True) or released (False)
    code: int           # HID usage (key) or mask (mouse button)
    delay: int = 20     # ms to wait after the event
    mouse: bool = False  # True = mouse button, False = key

    def encode(self):
        delay = max(MIN_DELAY, min(MAX_DELAY, int(self.delay)))
        if self.mouse:
            cmd = CMD_BTN_DOWN if self.down else CMD_BTN_UP
        else:
            cmd = CMD_KEY_DOWN if self.down else CMD_KEY_UP
        return bytes([cmd | (delay >> 8), delay & 0xFF, self.code & 0xFF])

    @staticmethod
    def decode(b):
        cmd = b[0] & 0xFE
        delay = ((b[0] & 0x01) << 8) | b[1]
        if cmd in (CMD_KEY_DOWN, CMD_KEY_UP):
            return Event(cmd == CMD_KEY_DOWN, b[2], delay, False)
        if cmd in (CMD_BTN_DOWN, CMD_BTN_UP):
            return Event(cmd == CMD_BTN_DOWN, b[2], delay, True)
        raise ValueError(f"unknown macro event: {bytes(b).hex(' ')}")

    def label(self):
        from .config import HID_KEYS, key_name
        if self.mouse:
            name = _(MOUSE_BUTTONS.get(self.code, N_("Mouse button")))
        else:
            name = key_name(self.code) if HID_KEYS.get(self.code) else f"0x{self.code:02x}"
        return ("↓ " if self.down else "↑ ") + name

    def to_json(self):
        return {"down": self.down, "code": self.code, "delay": self.delay, "mouse": self.mouse}

    @staticmethod
    def from_json(d):
        return Event(bool(d["down"]), int(d["code"]), int(d.get("delay", 20)),
                     bool(d.get("mouse", False)))


@dataclass
class Macro:
    events: list = field(default_factory=list)
    name: str = ""

    def validate(self):
        if not self.events:
            raise ValueError(_("The macro is empty."))
        if len(self.events) > MAX_EVENTS:
            raise ValueError(_("A macro can have at most {n} events.").format(n=MAX_EVENTS))

    def report(self, index):
        """520-byte packet that writes this macro at the given index."""
        self.validate()
        buf = bytearray(520)
        buf[0:3] = b"\x08\x30\x02"
        buf[8] = index
        buf[10] = len(self.events)
        for i, ev in enumerate(self.events):
            buf[11 + 3 * i: 14 + 3 * i] = ev.encode()
        return bytes(buf)

    @staticmethod
    def from_report(data):
        n = data[10]
        return Macro([Event.decode(data[11 + 3 * i: 14 + 3 * i]) for i in range(n)])

    def summary(self):
        downs = [e for e in self.events if e.down]
        names = ", ".join(e.label()[2:] for e in downs[:6])
        if len(downs) > 6:
            names += "…"
        return names

    def to_json(self):
        return {"name": self.name, "events": [e.to_json() for e in self.events]}

    @staticmethod
    def from_json(d):
        return Macro([Event.from_json(e) for e in d.get("events", [])], d.get("name", ""))


# ------------------------------------------------------------ local copy
def _store_path():
    from .profile import state_dir
    return os.path.join(state_dir(), "macros.json")


def load_store():
    """{index: Macro} of the macros this app has written to the mouse."""
    try:
        with open(_store_path()) as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return {int(k): Macro.from_json(v) for k, v in data.items()}


def used_by(buttons, macros):
    """{index: Macro} of the given macros that some button uses."""
    from .config import T_MACRO
    used = {buttons[i].raw[1] for i in range(len(buttons)) if buttons[i].kind == T_MACRO}
    return {i: m for i, m in macros.items() if i in used}


def save_store(macros):
    path = _store_path()
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump({str(k): m.to_json() for k, m in sorted(macros.items())}, f, indent=2)
    os.replace(tmp, path)
