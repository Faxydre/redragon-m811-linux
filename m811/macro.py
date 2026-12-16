"""Macros do M811.

Formato (confirmado gravando o programa oficial e igual ao driver Sinowealth do libratbag):

  report 0x08, comando 0x30, 520 bytes:
    08 30 02 00 00 00 00 00 <índice> 00 <qtd. de eventos> <eventos...>
  cada evento tem 3 bytes:
    <comando | bit 8 do atraso> <atraso em ms, 8 bits baixos> <código>
    comando: 0x50 tecla apertada, 0xD0 tecla solta (código = uso HID do teclado)
             0x10 botão apertado, 0x90 botão solto (código = máscara do botão)
    o atraso é o tempo de espera DEPOIS do evento; 0 faz o mouse ignorar o evento.

  no bloco de botões: 70 <índice> <modo> <opção>
    modo 1 = repetir <opção> vezes, 2 = repetir até apertar outro botão,
    4 = repetir enquanto o botão estiver pressionado.

O mouse não permite ler as macros de volta, então o app guarda uma cópia local.
"""
import json
import os
from dataclasses import dataclass, field

from .i18n import N_, _

MAX_EVENTS = 168
MAX_DELAY = 511   # 9 bits (o programa oficial usa o bit baixo do comando)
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
    down: bool          # apertado (True) ou solto (False)
    code: int           # uso HID (tecla) ou máscara (botão do mouse)
    delay: int = 20     # ms de espera depois do evento
    mouse: bool = False  # True = botão do mouse, False = tecla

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
        raise ValueError(f"evento de macro desconhecido: {bytes(b).hex(' ')}")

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
        """Pacote de 520 bytes para gravar esta macro no índice dado."""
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


# ------------------------------------------------------------ cópia local
def _store_path():
    from .profile import state_dir
    return os.path.join(state_dir(), "macros.json")


def load_store():
    """{índice: Macro} das macros que este app gravou no mouse."""
    try:
        with open(_store_path()) as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return {int(k): Macro.from_json(v) for k, v in data.items()}


def save_store(macros):
    path = _store_path()
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump({str(k): m.to_json() for k, m in sorted(macros.items())}, f, indent=2)
    os.replace(tmp, path)
