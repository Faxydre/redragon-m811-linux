"""Ilustração esquemática do M811 (desenho próprio) com os números dos botões.

Duas vistas: de cima (cliques, roda e botões de cima) e o lado esquerdo (painel do polegar).
Clicar num número chama on_click(índice); highlight() acende números.
"""
import math

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

W, H = 360, 230  # tamanho do desenho em unidades lógicas

# número do botão -> (x, y) do marcador
MARKERS = {
    # vista de cima
    1: (62, 78), 2: (118, 78), 3: (90, 52),
    11: (66, 42), 14: (90, 98), 15: (90, 118),
    9: (36, 112), 10: (30, 140),
    # lado esquerdo (painel do polegar)
    13: (296, 70), 12: (248, 84),
    4: (244, 120), 5: (272, 120), 6: (300, 120),
    7: (258, 150), 8: (286, 150),
}
R = 10


def _rounded_rect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


class MouseDiagram(Gtk.DrawingArea):
    def __init__(self, on_click):
        super().__init__(content_height=250, hexpand=True)
        self.on_click = on_click
        self.lit = {}
        self.set_draw_func(self._draw)
        click = Gtk.GestureClick()
        click.connect("released", self._on_release)
        self.add_controller(click)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self._on_motion)
        self.add_controller(motion)
        self.hover = None
        self.accent_probe = None

    # ------------------------------------------------------------ geometria
    def _transform(self, width, height):
        s = min(width / W, height / H)
        return s, (width - W * s) / 2, (height - H * s) / 2

    def _hit(self, x, y):
        s, ox, oy = self._transform(self.get_width(), self.get_height())
        lx, ly = (x - ox) / s, (y - oy) / s
        for num, (mx, my) in MARKERS.items():
            if (lx - mx) ** 2 + (ly - my) ** 2 <= (R + 3) ** 2:
                return num
        return None

    # ------------------------------------------------------------ eventos
    def _on_release(self, _g, _n, x, y):
        num = self._hit(x, y)
        if num:
            self.on_click(num - 1)

    def _on_motion(self, _c, x, y):
        num = self._hit(x, y)
        if num != self.hover:
            self.hover = num
            self.set_cursor_from_name("pointer" if num else None)
            self.set_tooltip_text(f"Botão {num}" if num else None)
            self.queue_draw()

    def highlight(self, slots, ms=1500):
        for i in slots:
            num = i + 1
            self.lit[num] = self.lit.get(num, 0) + 1

            def off(n=num):
                self.lit[n] -= 1
                if not self.lit[n]:
                    del self.lit[n]
                self.queue_draw()
                return False
            GLib.timeout_add(ms, off)
        self.queue_draw()

    # ------------------------------------------------------------ desenho
    def _draw(self, _area, cr, width, height):
        fg = self.get_color()
        s, ox, oy = self._transform(width, height)
        cr.translate(ox, oy)
        cr.scale(s, s)

        def ink(alpha):
            cr.set_source_rgba(fg.red, fg.green, fg.blue, alpha)

        cr.set_line_width(1.6)

        # --- vista de cima
        cr.move_to(90, 14)
        cr.curve_to(140, 14, 150, 60, 148, 110)
        cr.curve_to(146, 170, 128, 210, 90, 214)
        cr.curve_to(52, 210, 26, 175, 22, 120)
        cr.curve_to(20, 60, 40, 14, 90, 14)
        cr.close_path()
        ink(0.08)
        cr.fill_preserve()
        ink(0.55)
        cr.stroke()
        # divisão dos cliques
        cr.move_to(90, 14)
        cr.line_to(90, 128)
        cr.move_to(26, 92)
        cr.curve_to(60, 132, 120, 132, 146, 92)
        ink(0.35)
        cr.stroke()
        # roda
        _rounded_rect(cr, 83, 30, 14, 34, 6)
        ink(0.25)
        cr.fill_preserve()
        ink(0.6)
        cr.stroke()
        # botões atrás da roda
        for y in (90, 110):
            _rounded_rect(cr, 83, y, 14, 16, 4)
            ink(0.18)
            cr.fill()
        # botões do canto esquerdo
        for (x, y) in ((36, 112), (30, 140)):
            cr.new_path()
            cr.arc(x, y, 7, 0, 2 * math.pi)
            ink(0.18)
            cr.fill()

        # --- lado esquerdo
        cr.move_to(196, 170)
        cr.curve_to(196, 90, 230, 40, 300, 40)
        cr.curve_to(342, 40, 352, 80, 350, 120)
        cr.curve_to(348, 160, 340, 180, 330, 190)
        cr.line_to(206, 190)
        cr.curve_to(198, 188, 196, 180, 196, 170)
        cr.close_path()
        ink(0.08)
        cr.fill_preserve()
        ink(0.55)
        cr.stroke()
        # painel do polegar
        _rounded_rect(cr, 228, 60, 92, 106, 14)
        ink(0.12)
        cr.fill_preserve()
        ink(0.35)
        cr.stroke()

        # legendas
        cr.select_font_face("Sans")
        cr.set_font_size(10)
        ink(0.55)
        for text, x in (("vista de cima", 90), ("lado esquerdo", 274)):
            cr.new_path()
            ext = cr.text_extents(text)
            cr.move_to(x - ext.width / 2, 228)
            cr.show_text(text)

        # marcadores
        accent = self._accent()
        cr.set_font_size(9.5)
        for num, (x, y) in MARKERS.items():
            lit = num in self.lit
            cr.new_path()
            cr.arc(x, y, R, 0, 2 * math.pi)
            if lit:
                cr.set_source_rgba(*accent, 1)
            elif num == self.hover:
                ink(0.45)
            else:
                cr.set_source_rgba(0.12, 0.12, 0.14, 0.92)
            cr.fill_preserve()
            ink(0.7)
            cr.set_line_width(1.2)
            cr.stroke()
            cr.set_source_rgba(1, 1, 1, 1)
            text = str(num)
            ext = cr.text_extents(text)
            cr.move_to(x - ext.width / 2 - ext.x_bearing, y + ext.height / 2)
            cr.show_text(text)
            cr.new_path()

    def _accent(self):
        # cor de destaque do tema atual (respeita temas personalizados)
        if self.accent_probe is not None:
            c = self.accent_probe.get_color()
            return c.red, c.green, c.blue
        return 0.88, 0.11, 0.14
