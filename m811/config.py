"""Tradução dos blocos de configuração do M811 <-> valores legíveis.

Só mexe nos bytes cujo significado foi confirmado gravando o programa oficial;
todo o resto do bloco é preservado byte a byte.
"""
from dataclasses import dataclass

# ---------------------------------------------------------------- bloco geral
OFF_POLLING = 10
OFF_DPI_INFO = 11        # nibble baixo: quantidade de níveis; alto: nível ativo
OFF_DPI = 13             # 8 níveis x 2 bytes (little-endian), valor = DPI/50 - 1
OFF_DPI_COLOR = 45       # 8 níveis x RGB
OFF_LED_MODE = 69
OFF_STREAM = 70          # Colorful Streaming: brilho<<4 | velocidade
OFF_STEADY = 72          # Steady: brilho<<4 | índice da cor
OFF_BREATH = 76          # Breathing: brilho<<4 | velocidade
OFF_BREATH_NCOLORS = 77
OFF_PALETTE = 78         # 7 cores RGB

MAX_DPI_LEVELS = 5       # o programa oficial usa 5 dos 8 espaços
DPI_MIN, DPI_MAX, DPI_STEP = 50, 26000, 50

# código -> Hz (4 = 125 Hz confirmado; os demais seguem a ordem do controle)
POLLING = {1: 1000, 2: 500, 3: 250, 4: 125}

LED_MODES = {1: "Colorful Streaming", 2: "Steady", 3: "Breathing"}
LEVEL_MAX = 4            # brilho e velocidade vão de 0 a 4

PALETTE_NAMES = ["Vermelho", "Verde", "Azul", "Amarelo", "Ciano", "Laranja", "Magenta"]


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
            raise ValueError("bloco geral curto demais")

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
            raise ValueError(f"use de 1 a {MAX_DPI_LEVELS} níveis de DPI")
        for i in range(MAX_DPI_LEVELS):
            lo = OFF_DPI + 2 * i
            if i < len(levels):
                raw = dpi_to_raw(levels[i])
                self.b[lo], self.b[lo + 1] = raw & 0xFF, raw >> 8
            else:
                # o programa oficial zera o valor do nível desativado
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

    # iluminação
    @property
    def led_mode(self):
        return self.b[OFF_LED_MODE]

    @led_mode.setter
    def led_mode(self, mode):
        if mode not in LED_MODES:
            raise ValueError("modo de luz inválido")
        self.b[OFF_LED_MODE] = mode

    def _get_pair(self, off):
        return _nib(self.b[off])

    def _set_pair(self, off, hi, lo):
        self.b[off] = ((hi & 0x0F) << 4) | (lo & 0x0F)

    @property
    def stream(self):  # (brilho, velocidade)
        return self._get_pair(OFF_STREAM)

    @stream.setter
    def stream(self, v):
        self._set_pair(OFF_STREAM, *v)

    @property
    def steady(self):  # (brilho, índice da cor)
        return self._get_pair(OFF_STEADY)

    @steady.setter
    def steady(self, v):
        self._set_pair(OFF_STEADY, *v)

    @property
    def breathing(self):  # (brilho, velocidade)
        return self._get_pair(OFF_BREATH)

    @breathing.setter
    def breathing(self, v):
        self._set_pair(OFF_BREATH, *v)

    def palette(self):
        return [tuple(self.b[OFF_PALETTE + 3 * i:OFF_PALETTE + 3 * i + 3]) for i in range(7)]


# --------------------------------------------------------------- bloco botões
N_BUTTONS = 20
OFF_BUTTONS = 8

# Numeração da Redragon (impressa nas teclas laterais e usada no programa oficial)
# -> posição na memória do mouse. Tirado do Cfg.ini do programa oficial (K1..K16).
#   (número, posição, onde fica)
LAYOUT = [
    (1, 8, "Lateral 1"), (2, 9, "Lateral 2"), (3, 10, "Lateral 3"), (4, 11, "Lateral 4"),
    (5, 12, "Lateral 5"), (6, 13, "Lateral 6"), (7, 14, "Lateral 7"), (8, 15, "Lateral 8"),
    (9, 0, "Clique esquerdo"), (10, 1, "Clique direito"), (11, 2, "Roda"),
    (12, 4, "Basculante lateral, frente"), (13, 3, "Basculante lateral, trás"),
    (14, 5, "Atrás da roda, primeiro"), (15, 6, "Atrás da roda, segundo"),
]
SLOT_TO_NUMBER = {slot: num for num, slot, _ in LAYOUT}
NUMBER_TO_SLOT = {num: slot for num, slot, _ in LAYOUT}

T_MOUSE = 0x11
T_KEY = 0x21
T_MEDIA = 0x22
T_DPI = 0x50
T_MACRO = 0x70

MOUSE_FUNCS = {0x01: "Clique esquerdo", 0x02: "Clique direito", 0x04: "Clique do meio",
               0x08: "Voltar", 0x10: "Avançar"}

# Teclas multimídia no formato do Windows (tipo 0x22): máscara de 3 bytes, ordem
# dos bits tirada do descritor HID do mouse (report 0x02, Consumer Page).
# O descritor marca esses campos como "constantes", então o Linux os IGNORA.
WIN_MEDIA = [
    ((0x01, 0, 0), "Próxima faixa"),
    ((0x02, 0, 0), "Faixa anterior"),
    ((0x04, 0, 0), "Parar reprodução"),
    ((0x08, 0, 0), "Play/Pausa"),
    ((0x10, 0, 0), "Mudo"),
    ((0x40, 0, 0), "Volume +"),
    ((0x80, 0, 0), "Volume −"),
    ((0, 0x01, 0), "Player de mídia"),
    ((0, 0x02, 0), "Gerenciador de arquivos"),
    ((0, 0x10, 0), "E-mail"),
    ((0, 0x20, 0), "Calculadora"),
    ((0, 0, 0x01), "Pesquisar"),
    ((0, 0, 0x02), "Navegador"),
    ((0, 0, 0x04), "Voltar (navegador)"),
    ((0, 0, 0x08), "Avançar (navegador)"),
    ((0, 0, 0x10), "Parar (navegador)"),
    ((0, 0, 0x20), "Atualizar (navegador)"),
    ((0, 0, 0x40), "Favoritos"),
]
WIN_MEDIA_NAMES = {bytes(m): n for m, n in WIN_MEDIA}

# Teclas multimídia que FUNCIONAM no Linux: enviadas como tecla do teclado (tipo 0x21)
# com os códigos E8–FB, que o kernel traduz (tabela hid_keyboard em hid-input.c).
MEDIA = [
    (0xE8, "Play/Pausa"),
    (0xE9, "Parar reprodução"),
    (0xEA, "Faixa anterior"),
    (0xEB, "Próxima faixa"),
    (0xED, "Volume +"),
    (0xEE, "Volume −"),
    (0xEF, "Mudo"),
    (0xF0, "Navegador"),
    (0xF1, "Voltar (navegador)"),
    (0xF2, "Avançar (navegador)"),
    (0xF3, "Parar (navegador)"),
    (0xF4, "Pesquisar"),
    (0xFA, "Atualizar (navegador)"),
    (0xFB, "Calculadora"),
    (0xF9, "Bloquear tela"),
]
MEDIA_NAMES = {code: n for code, n in MEDIA}
# equivalente Linux de cada função do formato Windows (quando existe)
WIN_TO_LINUX = {mask: next((c for c, n in MEDIA if n == name), None)
                for mask, name in WIN_MEDIA_NAMES.items()}


MODIFIERS = [(0x01, "Ctrl"), (0x02, "Shift"), (0x04, "Alt"), (0x08, "Super")]

# Códigos de uso HID (teclado) -> nome
HID_KEYS = {}
for _i, _c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
    HID_KEYS[0x04 + _i] = _c
for _i, _c in enumerate("1234567890"):
    HID_KEYS[0x1E + _i] = _c
HID_KEYS.update({
    0x28: "Enter", 0x29: "Esc", 0x2A: "Backspace", 0x2B: "Tab", 0x2C: "Espaço",
    0x2D: "-", 0x2E: "=", 0x2F: "[", 0x30: "]", 0x31: "\\", 0x33: ";", 0x34: "'",
    0x35: "`", 0x36: ",", 0x37: ".", 0x38: "/", 0x39: "Caps Lock",
    0x46: "Print Screen", 0x47: "Scroll Lock", 0x48: "Pause",
    0x49: "Insert", 0x4A: "Home", 0x4B: "Page Up", 0x4C: "Delete", 0x4D: "End",
    0x4E: "Page Down", 0x4F: "Seta direita", 0x50: "Seta esquerda",
    0x51: "Seta abaixo", 0x52: "Seta acima", 0x53: "Num Lock",
    0x54: "Num /", 0x55: "Num *", 0x56: "Num -", 0x57: "Num +", 0x58: "Num Enter",
    0x59: "Num 1", 0x5A: "Num 2", 0x5B: "Num 3", 0x5C: "Num 4", 0x5D: "Num 5",
    0x5E: "Num 6", 0x5F: "Num 7", 0x60: "Num 8", 0x61: "Num 9", 0x62: "Num 0",
    0x63: "Num .", 0x65: "Menu",
})
for _i in range(12):
    HID_KEYS[0x3A + _i] = f"F{_i + 1}"
for _i in range(12):
    HID_KEYS[0x68 + _i] = f"F{_i + 13}"


@dataclass
class Binding:
    raw: bytes  # 4 bytes

    @property
    def kind(self):
        return self.raw[0]

    def describe(self):
        t, a, b, c = self.raw
        if t == T_MOUSE and a in MOUSE_FUNCS:
            return MOUSE_FUNCS[a]
        if t == T_KEY and a == 0 and b in MEDIA_NAMES:
            return MEDIA_NAMES[b]
        if t == T_KEY:
            mods = [n for m, n in MODIFIERS if a & m]
            return "+".join(mods + [HID_KEYS.get(b, f"tecla {b:#04x}")])
        if t == T_MEDIA:
            name = WIN_MEDIA_NAMES.get(self.raw[1:], f"multimídia {self.raw[1:].hex(' ')}")
            return f"{name} (formato do Windows, não funciona no Linux)"
        if t == T_DPI:
            return f"Função DPI ({a:#04x})"
        if t == T_MACRO:
            return f"Macro {a}"
        return f"Outro ({self.raw.hex(' ')})"

    @staticmethod
    def mouse(func):
        return Binding(bytes([T_MOUSE, func, 0, 0]))

    @staticmethod
    def media(code):
        """Função multimídia no formato que o Linux entende."""
        return Binding(bytes([T_KEY, 0, code, 0]))

    def linux_equivalent(self):
        """Para uma tecla multimídia no formato do Windows, o equivalente que funciona no Linux."""
        if self.kind == T_MEDIA:
            code = WIN_TO_LINUX.get(self.raw[1:])
            return Binding.media(code) if code else None
        return None

    @staticmethod
    def key(code, mods=0):
        return Binding(bytes([T_KEY, mods, code, 0]))


class Buttons:
    def __init__(self, block):
        self.b = bytearray(block[:OFF_BUTTONS + 4 * N_BUTTONS])
        if len(self.b) < OFF_BUTTONS + 4 * N_BUTTONS:
            raise ValueError("bloco de botões curto demais")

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
        """Posições com multimídia no formato do Windows que dá para converter."""
        return [i for i in range(N_BUTTONS) if self[i].linux_equivalent()]

    def convert_windows_media(self):
        slots = self.windows_media_slots()
        for i in slots:
            self[i] = self[i].linux_equivalent()
        return slots

    def validate(self):
        # mesma regra do programa oficial: algum botão precisa ser clique esquerdo
        if not any(self[i].raw[:2] == bytes([T_MOUSE, 0x01]) for i in range(N_BUTTONS)):
            raise ValueError('Pelo menos um botão precisa ser "Clique esquerdo".')
