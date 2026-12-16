"""Testes do modelo de configuração com blocos reais lidos do mouse."""
import unittest

from m811.config import Binding, Buttons, General, dpi_to_raw, raw_to_dpi

GENERAL = bytes.fromhex("081100000000000064170415002f002f002f002f002f000000000000000000000000000000000000000000000080ffff00ff80ffff00ff8000ff000000ff00ffffffff460003420010ff00000207ff000000ff000000ffffff0000ffffff4600ff00ff020200ff000000ff000000ffffff0000ffff9f9f9fff00ffffffffff0000ff000001020304050607424202ff000027400102ff0000a500")
BUTTONS = bytes.fromhex("0812000000000000110100001102000011040000110800001110000021004b0021004e005006000022800000224000002208000021004a002100280021003e00220200002200000850010000500100005001000050010000")


class TestGeneral(unittest.TestCase):
    def test_leitura(self):
        g = General(GENERAL)
        self.assertEqual(g.polling_hz, 1000)
        self.assertEqual(g.dpi_levels, [2400] * 5)
        self.assertEqual(g.dpi_color(0), (0x80, 0xFF, 0xFF))
        self.assertEqual(g.led_mode, 3)
        self.assertEqual(g.breathing, (0, 2))

    def test_formula_dpi(self):
        # valores observados no programa oficial
        for dpi, raw in [(50, 0), (26000, 0x207), (2400, 0x2F), (1000, 0x13), (3000, 0x3B), (2750, 0x36)]:
            self.assertEqual(dpi_to_raw(dpi), raw)
            self.assertEqual(raw_to_dpi(raw), dpi)

    def test_ida_e_volta(self):
        g = General(GENERAL)
        g.dpi_levels = g.dpi_levels
        g.polling_hz = g.polling_hz
        self.assertEqual(g.bytes(), GENERAL)

    def test_desativar_nivel_como_o_oficial(self):
        g = General(GENERAL)
        g.dpi_levels = [2400] * 4
        self.assertEqual(g.bytes()[11], 0x14)
        self.assertEqual(g.bytes()[21:23], b"\x00\x00")

    def test_dpi_maximo(self):
        g = General(GENERAL)
        g.dpi_levels = [26000]
        self.assertEqual(g.bytes()[13:15], b"\x07\x02")


class TestLayout(unittest.TestCase):
    def test_numeracao_redragon(self):
        from m811.config import LAYOUT, NUMBER_TO_SLOT
        self.assertEqual(sorted(n for n, _, _ in LAYOUT), list(range(1, 17)))
        self.assertEqual(len({s for _, s, _ in LAYOUT}), 16)
        # 16 = botão de perfil embaixo do mouse = posição 8 da memória (índice 7)
        self.assertEqual(NUMBER_TO_SLOT[16], 7)
        # tecla lateral 1 = posição 9 (Volume − na captura do programa oficial)
        self.assertTrue(Buttons(BUTTONS)[NUMBER_TO_SLOT[1]].describe().startswith("Volume down"))
        self.assertEqual(Buttons(BUTTONS)[NUMBER_TO_SLOT[9]].describe(), "Left click")


class TestMultimidia(unittest.TestCase):
    def test_converte_formato_windows(self):
        b = Buttons(BUTTONS)
        # Volume − / Volume + / Play-Pausa / Faixa anterior / Avançar navegador (formato Windows)
        self.assertEqual(sorted(b.windows_media_slots()), [8, 9, 10, 14, 15])
        b.convert_windows_media()
        self.assertEqual(b[8].raw, bytes.fromhex("2100ee00"))   # Volume −
        self.assertEqual(b[9].raw, bytes.fromhex("2100ed00"))   # Volume +
        self.assertEqual(b[10].raw, bytes.fromhex("2100e800"))  # Play/Pausa
        self.assertEqual(b[8].describe(), "Volume down")
        self.assertEqual(b.windows_media_slots(), [])
        # o resto não muda
        self.assertEqual(b[0].raw, Buttons(BUTTONS)[0].raw)


class TestButtons(unittest.TestCase):
    def test_leitura(self):
        b = Buttons(BUTTONS)
        self.assertEqual(b[0].describe(), "Left click")
        self.assertEqual(b[5].describe(), "Page Up")
        self.assertEqual(b.bytes(), BUTTONS)

    def test_codigos_como_o_oficial(self):
        self.assertEqual(Binding.mouse(0x10).raw, bytes.fromhex("11100000"))
        self.assertEqual(Binding.key(0x4A).raw, bytes.fromhex("21004a00"))

    def test_exige_clique_esquerdo(self):
        b = Buttons(BUTTONS)
        b[0] = Binding.key(0x04)
        with self.assertRaises(ValueError):
            b.validate()


if __name__ == "__main__":
    unittest.main()
