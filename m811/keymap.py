"""Código de tecla do Linux (evdev) -> código HID de teclado, usado pelo mouse.

O GTK entrega o "hardware keycode", que no Linux é o código evdev + 8.
"""

EVDEV_TO_HID = {
    1: 0x29,  # Esc
    12: 0x2D, 13: 0x2E, 14: 0x2A, 15: 0x2B,  # - = Backspace Tab
    26: 0x2F, 27: 0x30, 28: 0x28,  # [ ] Enter
    29: 0xE0,  # Ctrl esquerdo
    39: 0x33, 40: 0x34, 41: 0x35,  # ; ' `
    42: 0xE1, 43: 0x31,  # Shift esquerdo, barra invertida
    51: 0x36, 52: 0x37, 53: 0x38, 54: 0xE5,  # , . / Shift direito
    55: 0x55, 56: 0xE2, 57: 0x2C, 58: 0x39,  # Num * Alt esquerdo, Espaço, Caps Lock
    69: 0x53, 70: 0x47,  # Num Lock, Scroll Lock
    71: 0x5F, 72: 0x60, 73: 0x61, 74: 0x56,  # Num 7 8 9 -
    75: 0x5C, 76: 0x5D, 77: 0x5E, 78: 0x57,  # Num 4 5 6 +
    79: 0x59, 80: 0x5A, 81: 0x5B, 82: 0x62, 83: 0x63,  # Num 1 2 3 0 .
    86: 0x64,  # tecla extra do teclado ISO (\ |)
    87: 0x44, 88: 0x45,  # F11 F12
    89: 0x87,  # tecla / ? do teclado ABNT2
    96: 0x58, 97: 0xE4, 98: 0x54, 99: 0x46, 100: 0xE6,  # Num Enter, Ctrl dir., Num /, PrtSc, AltGr
    102: 0x4A, 103: 0x52, 104: 0x4B, 105: 0x50, 106: 0x4F,  # Home ↑ PgUp ← →
    107: 0x4D, 108: 0x51, 109: 0x4E, 110: 0x49, 111: 0x4C,  # End ↓ PgDn Insert Delete
    119: 0x48, 121: 0x85,  # Pause, Num ,
    125: 0xE3, 126: 0xE7, 127: 0x65,  # Super esq./dir., Menu
}
# letras (o evdev segue a posição no teclado QWERTY)
for _row, _start in (("qwertyuiop", 16), ("asdfghjkl", 30), ("zxcvbnm", 44)):
    for _i, _ch in enumerate(_row):
        EVDEV_TO_HID[_start + _i] = 0x04 + ord(_ch) - ord("a")
# números 1–9 e 0
for _i in range(9):
    EVDEV_TO_HID[2 + _i] = 0x1E + _i
EVDEV_TO_HID[11] = 0x27
# F1–F10, F13–F24
for _i in range(10):
    EVDEV_TO_HID[59 + _i] = 0x3A + _i
for _i in range(12):
    EVDEV_TO_HID[183 + _i] = 0x68 + _i

# modificadores HID -> bit usado no tipo "tecla" do bloco de botões
MODIFIER_BITS = {0xE0: 0x01, 0xE1: 0x02, 0xE2: 0x04, 0xE3: 0x08,
                 0xE4: 0x01, 0xE5: 0x02, 0xE6: 0x04, 0xE7: 0x08}


def hid_from_gdk_keycode(keycode):
    """Código HID a partir do keycode do GTK (evdev + 8); None se não houver."""
    return EVDEV_TO_HID.get(keycode - 8)
