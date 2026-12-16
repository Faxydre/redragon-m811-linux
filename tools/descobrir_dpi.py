"""Ferramenta de desenvolvimento: descobre o que fazem os códigos 0x50 (funções de DPI).

Coloca 50 01..50 05 nos botões 6, 7, 12, 13 e 14, registra por alguns segundos o nível
de DPI ativo (byte 11 do bloco geral) e os relatórios de entrada do mouse, e no fim
devolve a configuração de botões original.
"""
import os
import select
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from m811.config import Buttons  # noqa: E402
from m811.device import Mouse  # noqa: E402

DURATION = float(sys.argv[1]) if len(sys.argv) > 1 else 120
TEST = {5: 0x01, 6: 0x02, 11: 0x03, 12: 0x04, 13: 0x05}

with Mouse() as m:
    g0 = m.read_general()
    b0 = m.read_buttons()
    b = Buttons(b0)
    for slot, code in TEST.items():
        b.b[8 + 4 * slot: 12 + 4 * slot] = bytes([0x50, code, 0, 0])
    try:
        m.write_config(g0[:154], b.bytes())
        print("códigos de teste gravados:", {f"botão {s + 1}": f"50 {c:02x}" for s, c in TEST.items()}, flush=True)
        inp = os.open(m.path, os.O_RDONLY | os.O_NONBLOCK)
        last = g0[11]
        print(time.strftime("%H:%M:%S"), f"byte11 inicial={last:#04x}", flush=True)
        end = time.time() + DURATION
        next_poll = 0
        while time.time() < end:
            r, _, _ = select.select([inp], [], [], 0.05)
            if r:
                try:
                    data = os.read(inp, 64)
                    print(time.strftime("%H:%M:%S"), "entrada:", data.hex(" "), flush=True)
                except BlockingIOError:
                    pass
            if time.time() >= next_poll:
                g = m.read_general()
                if g[11] != last:
                    print(time.strftime("%H:%M:%S"), f"byte11 {last:#04x} -> {g[11]:#04x}", flush=True)
                    last = g[11]
                next_poll = time.time() + 0.3
        os.close(inp)
    finally:
        m.write_config(m.read_general()[:154], b0[:88])
        ok = m.read_buttons() == b0
        print("botões restaurados:", ok, flush=True)
