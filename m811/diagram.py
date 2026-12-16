"""Ilustração esquemática do M811 (desenho próprio) com a numeração da Redragon.

Duas vistas: de cima (cliques, roda e os dois botões atrás dela) e o lado esquerdo
(grade de 8 teclas numeradas e a tecla basculante). Clicar num número chama
on_click(número); highlight([números]) acende os números.
"""
import math

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

W, H = 400, 250  # tamanho do desenho em unidades lógicas
R = 10            # raio das bolinhas numeradas


def _rounded_rect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


# número -> forma clicável: ("circle", cx, cy, r) ou ("rect", x, y, w, h)
SHAPES = {
    # vista de cima (frente para cima)
    9: ("circle", 58, 72, 11),
    10: ("circle", 122, 72, 11),
    11: ("rect", 82, 34, 16, 36),
    14: ("rect", 82, 84, 16, 18),
    15: ("rect", 82, 106, 16, 18),
}
# lado esquerdo (frente para a esquerda): grade 4 x 2, pares em cima, ímpares embaixo
_GX, _GY, _KW, _KH, _GAP = 226, 118, 30, 26, 8
for _col in range(4):
    _x = _GX + _col * (_KW + _GAP)
    SHAPES[2 * _col + 2] = ("rect", _x, _GY, _KW, _KH)
    SHAPES[2 * _col + 1] = ("rect", _x, _GY + _KH + _GAP, _KW, _KH)
# tecla basculante acima da grade: frente (12) e trás (13)
SHAPES[12] = ("rect", 226, 84, 66, 22)
SHAPES[13] = ("rect", 296, 84, 50, 22)


def _path(cr, shape):
    cr.new_path()
    if shape[0] == "circle":
        _, x, y, r = shape
        cr.arc(x, y, r, 0, 2 * math.pi)
    else:
        _, x, y, w, h = shape
        _rounded_rect(cr, x, y, w, h, 5)


def _center(shape):
    if shape[0] == "circle":
        return shape[1], shape[2]
    _, x, y, w, h = shape
    return x + w / 2, y + h / 2


def _inside(shape, px, py):
    if shape[0] == "circle":
        _, x, y, r = shape
        return (px - x) ** 2 + (py - y) ** 2 <= (r + 2) ** 2
    _, x, y, w, h = shape
    return x - 2 <= px <= x + w + 2 and y - 2 <= py <= y + h + 2


class MouseDiagram(Gtk.DrawingArea):
    def __init__(self, on_click):
        super().__init__(content_height=380, hexpand=True)
        self.on_click = on_click
        self.lit = {}
        self.hover = None
        self.accent_probe = None
        self.set_draw_func(self._draw)
        click = Gtk.GestureClick()
        click.connect("released", self._on_release)
        self.add_controller(click)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self._on_motion)
        motion.connect("leave", lambda *_: self._set_hover(None))
        self.add_controller(motion)

    # ------------------------------------------------------------ geometria
    def _transform(self, width, height):
        s = min(width / W, height / H)
        return s, (width - W * s) / 2, (height - H * s) / 2

    def _hit(self, x, y):
        s, ox, oy = self._transform(self.get_width(), self.get_height())
        lx, ly = (x - ox) / s, (y - oy) / s
        for num, shape in SHAPES.items():
            if _inside(shape, lx, ly):
                return num
        return None

    # ------------------------------------------------------------ eventos
    def _on_release(self, _g, _n, x, y):
        num = self._hit(x, y)
        if num:
            self.on_click(num)

    def _set_hover(self, num):
        if num != self.hover:
            self.hover = num
            self.set_cursor_from_name("pointer" if num else None)
            self.set_tooltip_text(f"Botão {num}" if num else None)
            self.queue_draw()

    def _on_motion(self, _c, x, y):
        self._set_hover(self._hit(x, y))

    def highlight(self, numbers, ms=1500):
        for num in numbers:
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
    def _accent(self):
        # cor de destaque do tema atual (respeita temas personalizados)
        if self.accent_probe is not None:
            c = self.accent_probe.get_color()
            return c.red, c.green, c.blue
        return 0.88, 0.11, 0.14

    def _draw(self, _area, cr, width, height):
        fg = self.get_color()
        s, ox, oy = self._transform(width, height)
        cr.translate(ox, oy)
        cr.scale(s, s)

        def ink(alpha):
            cr.set_source_rgba(fg.red, fg.green, fg.blue, alpha)

        cr.set_line_width(1.6)

        # --- vista de cima
        cr.new_path()
        cr.move_to(90, 14)
        cr.curve_to(140, 14, 152, 60, 150, 112)
        cr.curve_to(148, 175, 130, 222, 90, 226)
        cr.curve_to(50, 222, 28, 180, 26, 120)
        cr.curve_to(24, 60, 40, 14, 90, 14)
        cr.close_path()
        ink(0.08)
        cr.fill_preserve()
        ink(0.55)
        cr.stroke()
        cr.move_to(90, 14)
        cr.line_to(90, 132)
        cr.move_to(28, 100)
        cr.curve_to(60, 140, 120, 140, 150, 100)
        ink(0.35)
        cr.stroke()

        # --- lado esquerdo (frente à esquerda)
        cr.new_path()
        cr.move_to(204, 200)
        cr.curve_to(198, 120, 220, 64, 290, 52)
        cr.curve_to(350, 42, 384, 70, 388, 120)
        cr.curve_to(392, 170, 380, 196, 366, 210)
        cr.line_to(214, 210)
        cr.curve_to(207, 209, 204, 205, 204, 200)
        cr.close_path()
        ink(0.08)
        cr.fill_preserve()
        ink(0.55)
        cr.stroke()
        # área do polegar
        _rounded_rect(cr, 216, 76, 142, 114, 14)
        ink(0.06)
        cr.fill()

        # legendas
        cr.select_font_face("Sans")
        cr.set_font_size(10)
        ink(0.55)
        for text, x in (("vista de cima", 90), ("lado esquerdo (frente à esquerda)", 296)):
            cr.new_path()
            ext = cr.text_extents(text)
            cr.move_to(x - ext.width / 2, 246)
            cr.show_text(text)

        # teclas (formato real, desenhadas de leve)
        for num, shape in SHAPES.items():
            if shape[0] == "rect":
                _path(cr, shape)
                ink(0.14)
                cr.fill_preserve()
                ink(0.35)
                cr.set_line_width(1.0)
                cr.stroke()

        # marcadores numerados (bolinha escura com número branco)
        accent = self._accent()
        cr.set_font_size(9.5)
        for num, shape in SHAPES.items():
            x, y = _center(shape)
            cr.new_path()
            cr.arc(x, y, R, 0, 2 * math.pi)
            if num in self.lit:
                cr.set_source_rgba(*accent, 1)
            elif num == self.hover:
                ink(0.45)
            else:
                cr.set_source_rgba(0.12, 0.12, 0.14, 0.92)
            cr.fill_preserve()
            ink(0.7)
            cr.set_line_width(1.2)
            cr.stroke()
            cr.set_source_rgba(0, 0, 0, 1) if num in self.lit else cr.set_source_rgba(1, 1, 1, 1)
            text = str(num)
            ext = cr.text_extents(text)
            cr.move_to(x - ext.width / 2 - ext.x_bearing, y + ext.height / 2)
            cr.show_text(text)
            cr.new_path()
