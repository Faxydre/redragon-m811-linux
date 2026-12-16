"""Ilustração esquemática do M811 (desenho próprio) com a numeração da Redragon.

Duas vistas: de cima (cliques, roda e os dois botões atrás dela) e o lado esquerdo
(grade de 8 teclas numeradas e a tecla basculante). Clicar num número chama
on_click(número); highlight([números]) acende os números.
"""
import math

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

from .i18n import _  # noqa: E402

W, H = 400, 250  # tamanho do desenho em unidades lógicas
R = 10            # raio das bolinhas numeradas

# ---------------------------------------------------------------- contornos
# vista de cima, frente para cima: frente reta, aba do polegar à esquerda,
# aba menor à direita e traseira em "V"
TOP_BODY = [
    (56, 14), (126, 14), (140, 26), (144, 92), (158, 116), (154, 150),
    (132, 204), (94, 236), (64, 218), (44, 192), (22, 172), (18, 140),
    (30, 116), (38, 98), (42, 28),
]
TOP_SEAM_L = [(82, 130), (62, 130), (40, 108)]   # fim do clique esquerdo
TOP_SEAM_R = [(102, 130), (122, 130), (146, 104)]  # fim do clique direito
TOP_CHANNEL = (80, 18, 24, 114)                   # canal da roda e dos botões 14/15

# lado esquerdo, frente para a esquerda: frente baixa, corcova atrás,
# traseira caindo e a base do polegar saliente
SIDE_BODY = [
    (200, 200), (196, 150), (206, 116), (236, 94), (300, 82), (350, 76),
    (374, 90), (386, 120), (388, 168), (396, 198), (382, 208), (212, 208),
]
SIDE_PANEL = [(240, 100), (366, 92), (372, 192), (246, 198)]  # painel do polegar

# número -> forma clicável: ("circle", cx, cy, r) ou ("rect", x, y, w, h)
SHAPES = {
    9: ("circle", 60, 72, 11),
    10: ("circle", 124, 72, 11),
    11: ("rect", 84, 28, 16, 42),
    14: ("rect", 84, 80, 16, 18),
    15: ("rect", 84, 102, 16, 18),
}
# grade 4 x 2: pares em cima, ímpares embaixo (frente à esquerda)
_GX, _GY, _KW, _KH, _GAP = 250, 134, 26, 24, 8
for _col in range(4):
    _x = _GX + _col * (_KW + _GAP)
    SHAPES[2 * _col + 2] = ("rect", _x, _GY, _KW, _KH)
    SHAPES[2 * _col + 1] = ("rect", _x, _GY + _KH + _GAP, _KW, _KH)
# basculante acima da grade: frente (12, texturizada) e trás (13, pontuda)
SHAPES[12] = ("rect", 250, 106, 56, 20)
SHAPES[13] = ("rect", 310, 103, 62, 22)


def _rounded_rect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


def _poly(cr, pts, r=6):
    """Polígono fechado com cantos levemente arredondados."""
    cr.new_path()
    n = len(pts)
    for i in range(n):
        p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % n]
        d1 = math.hypot(p1[0] - p0[0], p1[1] - p0[1]) or 1
        d2 = math.hypot(p2[0] - p1[0], p2[1] - p1[1]) or 1
        k1, k2 = min(r, d1 / 2) / d1, min(r, d2 / 2) / d2
        a = (p1[0] - (p1[0] - p0[0]) * k1, p1[1] - (p1[1] - p0[1]) * k1)
        b = (p1[0] + (p2[0] - p1[0]) * k2, p1[1] + (p2[1] - p1[1]) * k2)
        if i == 0:
            cr.move_to(*a)
        else:
            cr.line_to(*a)
        cr.curve_to(p1[0], p1[1], p1[0], p1[1], *b)
    cr.close_path()


def _polyline(cr, pts):
    cr.new_path()
    cr.move_to(*pts[0])
    for p in pts[1:]:
        cr.line_to(*p)


def _key_path(cr, num, shape):
    cr.new_path()
    if shape[0] == "circle":
        return
    _kind, x, y, w, h = shape
    if num == 13:
        # parte de trás da basculante, com a ponta voltada para trás
        _poly(cr, [(x, y + 3), (x + w - 12, y), (x + w, y + h / 2),
                   (x + w - 12, y + h), (x, y + h - 2)], 4)
    else:
        _rounded_rect(cr, x, y, w, h, 4)


def _center(shape):
    if shape[0] == "circle":
        return shape[1], shape[2]
    _kind, x, y, w, h = shape
    return x + w / 2, y + h / 2


def _inside(shape, px, py):
    if shape[0] == "circle":
        _kind, x, y, r = shape
        return (px - x) ** 2 + (py - y) ** 2 <= (r + 2) ** 2
    _kind, x, y, w, h = shape
    return x - 2 <= px <= x + w + 2 and y - 2 <= py <= y + h + 2


class MouseDiagram(Gtk.DrawingArea):
    def __init__(self, on_click):
        super().__init__(content_height=380, hexpand=True)
        self.on_click = on_click
        # a altura acompanha a largura (o desenho é 400x250 + legenda)
        self.connect("resize", self._on_resize)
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
            self.set_tooltip_text(_("Button {n}").format(n=num) if num else None)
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

    def _on_resize(self, _area, width, _height):
        want = max(220, min(380, int(width * 0.72)))
        if want != self.get_content_height():
            GLib.idle_add(self.set_content_height, want)

    def _draw(self, _area, cr, width, height):
        fg = self.get_color()
        s, ox, oy = self._transform(width, height)
        cr.translate(ox, oy)
        cr.scale(s, s)
        cr.set_line_join(1)  # ROUND

        def ink(alpha):
            cr.set_source_rgba(fg.red, fg.green, fg.blue, alpha)

        def body(pts, r):
            _poly(cr, pts, r)
            ink(0.08)
            cr.fill_preserve()
            ink(0.55)
            cr.set_line_width(1.6)
            cr.stroke()

        # --- vista de cima
        body(TOP_BODY, 10)
        for seam in (TOP_SEAM_L, TOP_SEAM_R):
            _polyline(cr, seam)
            ink(0.35)
            cr.set_line_width(1.2)
            cr.stroke()
        _rounded_rect(cr, *TOP_CHANNEL, 6)
        ink(0.12)
        cr.fill_preserve()
        ink(0.35)
        cr.stroke()

        # --- lado esquerdo
        body(SIDE_BODY, 12)
        _poly(cr, SIDE_PANEL, 14)
        ink(0.07)
        cr.fill_preserve()
        ink(0.3)
        cr.set_line_width(1.0)
        cr.stroke()

        # legendas
        cr.select_font_face("Sans")
        cr.set_font_size(10)
        ink(0.55)
        for text, x in ((_("top view"), 90), (_("left side (front to the left)"), 296)):
            cr.new_path()
            ext = cr.text_extents(text)
            cr.move_to(x - ext.width / 2, 248)
            cr.show_text(text)

        # teclas (formato real, desenhadas de leve)
        for num, shape in SHAPES.items():
            if shape[0] != "rect":
                continue
            _key_path(cr, num, shape)
            ink(0.16)
            cr.fill_preserve()
            ink(0.4)
            cr.set_line_width(1.0)
            cr.stroke()
        # textura da parte da frente da basculante
        _kind, x, y, w, h = SHAPES[12]
        ink(0.3)
        for i in range(6):
            for j in range(2):
                cr.new_path()
                cr.arc(x + 9 + i * 7.5, y + 7 + j * 6, 0.9, 0, 2 * math.pi)
                cr.fill()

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
            if num in self.lit:
                cr.set_source_rgba(0, 0, 0, 1)
            else:
                cr.set_source_rgba(1, 1, 1, 1)
            text = str(num)
            ext = cr.text_extents(text)
            cr.new_path()
            cr.move_to(x - ext.width / 2 - ext.x_bearing, y + ext.height / 2)
            cr.show_text(text)
            cr.new_path()
