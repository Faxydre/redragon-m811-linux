"""Interface gráfica (GTK4 + libadwaita) do configurador do Redragon M811."""
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from . import __version__, profile  # noqa: E402
from .config import (HID_KEYS, LED_MODES, LEVEL_MAX, MAX_DPI_LEVELS,  # noqa: E402
                     MODIFIERS, MOUSE_FUNCS, PALETTE_NAMES, POLLING, T_KEY,
                     T_MOUSE, Binding, Buttons, General)
from .device import DeviceNotFound, Mouse  # noqa: E402

APP_ID = "io.github.rhayannss.RedragonM811"
VISIBLE_BUTTONS = 15  # o M811 tem 15 botões; os espaços 16–20 ficam em "Outros"

POLLING_LIST = sorted(POLLING.values())
KEY_LIST = sorted(HID_KEYS.items(), key=lambda kv: kv[0])


def _rgba(rgb):
    c = Gdk.RGBA()
    c.red, c.green, c.blue, c.alpha = rgb[0] / 255, rgb[1] / 255, rgb[2] / 255, 1
    return c


def _rgb(rgba):
    return tuple(int(round(x * 255)) for x in (rgba.red, rgba.green, rgba.blue))


def _string_list(items):
    return Gtk.StringList.new(list(items))


# ---------------------------------------------------------------- diálogo botão
class ButtonDialog(Adw.Dialog):
    KIND_MOUSE, KIND_KEY, KIND_KEEP = range(3)

    def __init__(self, index, binding, on_done):
        super().__init__(title=f"Botão {index + 1}", content_width=420)
        self.original = binding
        self.on_done = on_done

        view = Adw.ToolbarView()
        header = Adw.HeaderBar()
        ok = Gtk.Button(label="Concluir", css_classes=["suggested-action"])
        ok.connect("clicked", self._finish)
        header.pack_end(ok)
        view.add_top_bar(header)

        page = Adw.PreferencesPage()
        group = Adw.PreferencesGroup()
        page.add(group)
        view.set_content(page)
        self.set_child(view)

        kinds = ["Função do mouse", "Tecla do teclado"]
        known = binding.kind in (T_MOUSE, T_KEY) and (
            binding.kind == T_KEY or binding.raw[1] in MOUSE_FUNCS)
        if not known:
            kinds.append(f"Manter: {binding.describe()}")
        self.kind_row = Adw.ComboRow(title="Tipo", model=_string_list(kinds))
        group.add(self.kind_row)

        self.mouse_row = Adw.ComboRow(title="Função",
                                      model=_string_list(MOUSE_FUNCS.values()))
        group.add(self.mouse_row)

        self.key_row = Adw.ComboRow(title="Tecla",
                                    model=_string_list(n for _, n in KEY_LIST),
                                    enable_search=True)
        group.add(self.key_row)

        self.mod_rows = []
        for mask, name in MODIFIERS:
            row = Adw.SwitchRow(title=f"Segurar {name}")
            row.mask = mask
            self.mod_rows.append(row)
            group.add(row)

        # estado inicial
        if binding.kind == T_MOUSE and binding.raw[1] in MOUSE_FUNCS:
            self.kind_row.set_selected(self.KIND_MOUSE)
            self.mouse_row.set_selected(list(MOUSE_FUNCS).index(binding.raw[1]))
        elif binding.kind == T_KEY:
            self.kind_row.set_selected(self.KIND_KEY)
            codes = [c for c, _ in KEY_LIST]
            if binding.raw[2] in codes:
                self.key_row.set_selected(codes.index(binding.raw[2]))
            for row in self.mod_rows:
                row.set_active(bool(binding.raw[1] & row.mask))
        else:
            self.kind_row.set_selected(self.KIND_KEEP)
        self.kind_row.connect("notify::selected", lambda *_: self._sync())
        self._sync()

    def _sync(self):
        kind = self.kind_row.get_selected()
        self.mouse_row.set_visible(kind == self.KIND_MOUSE)
        self.key_row.set_visible(kind == self.KIND_KEY)
        for row in self.mod_rows:
            row.set_visible(kind == self.KIND_KEY)

    def _finish(self, *_):
        kind = self.kind_row.get_selected()
        if kind == self.KIND_MOUSE:
            func = list(MOUSE_FUNCS)[self.mouse_row.get_selected()]
            result = Binding.mouse(func)
        elif kind == self.KIND_KEY:
            code = KEY_LIST[self.key_row.get_selected()][0]
            mods = sum(r.mask for r in self.mod_rows if r.get_active())
            result = Binding.key(code, mods)
        else:
            result = self.original
        self.on_done(result)
        self.close()


# ---------------------------------------------------------------- janela
class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Redragon M811", default_width=560,
                         default_height=720)
        self.mouse = None
        self.general = None
        self.buttons = None
        self.firmware = ""
        self.loading = False

        self.toasts = Adw.ToastOverlay()
        self.set_content(self.toasts)

        self.view = Adw.ToolbarView()
        self.toasts.set_child(self.view)

        header = Adw.HeaderBar()
        self.stack = Adw.ViewStack()
        switcher = Adw.ViewSwitcher(stack=self.stack, policy=Adw.ViewSwitcherPolicy.WIDE)
        header.set_title_widget(switcher)
        menu = Gio.Menu()
        menu.append("Recarregar do mouse", "win.reload")
        menu.append("Importar perfil…", "win.import")
        menu.append("Exportar perfil…", "win.export")
        menu.append("Restaurar configuração original", "win.restore")
        menu.append("Sobre", "win.about")
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu))
        self.view.add_top_bar(header)

        bottom = Gtk.ActionBar()
        self.apply_btn = Gtk.Button(label="Aplicar", css_classes=["suggested-action", "pill"])
        self.apply_btn.connect("clicked", self.on_apply)
        bottom.pack_end(self.apply_btn)
        self.status_label = Gtk.Label(css_classes=["dim-label"], xalign=0)
        bottom.pack_start(self.status_label)
        self.view.add_bottom_bar(bottom)
        self.bottom = bottom

        for name, cb in (("reload", self.load), ("import", self.on_import),
                         ("export", self.on_export), ("restore", self.on_restore),
                         ("about", self.on_about)):
            act = Gio.SimpleAction.new(name, None)
            act.connect("activate", lambda *_a, cb=cb: cb())
            self.add_action(act)

        self._build_pages()
        self.load()

    # ---------------------------------------------------------- páginas
    def _build_pages(self):
        # Desempenho
        page = Adw.PreferencesPage()
        grp = Adw.PreferencesGroup(title="DPI",
                                   description="De 50 a 26000, em passos de 50. "
                                               "O botão de DPI do mouse alterna entre os níveis ativos.")
        self.dpi_count = Adw.SpinRow.new_with_range(1, MAX_DPI_LEVELS, 1)
        self.dpi_count.set_title("Níveis ativos")
        self.dpi_count.connect("notify::value", lambda *_: self._sync_dpi_rows())
        grp.add(self.dpi_count)
        self.dpi_rows, self.dpi_colors = [], []
        for i in range(MAX_DPI_LEVELS):
            row = Adw.SpinRow.new_with_range(50, 26000, 50)
            row.set_title(f"Nível {i + 1}")
            color = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False),
                                          valign=Gtk.Align.CENTER,
                                          tooltip_text="Cor da luz deste nível")
            row.add_prefix(color)
            grp.add(row)
            self.dpi_rows.append(row)
            self.dpi_colors.append(color)
        page.add(grp)

        grp = Adw.PreferencesGroup(title="Taxa de atualização")
        self.polling_row = Adw.ComboRow(title="Polling rate",
                                        model=_string_list(f"{hz} Hz" for hz in POLLING_LIST))
        grp.add(self.polling_row)
        page.add(grp)
        self.stack.add_titled_with_icon(page, "perf", "Desempenho", "input-mouse-symbolic")

        # Botões
        page = Adw.PreferencesPage()
        grp = Adw.PreferencesGroup(title="Botões",
                                   description="A numeração segue a do programa oficial.")
        self.button_rows = []
        for i in range(20):
            row = Adw.ActionRow(title=f"Botão {i + 1}", activatable=True)
            row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            row.connect("activated", lambda _r, i=i: self.edit_button(i))
            self.button_rows.append(row)
            if i < VISIBLE_BUTTONS:
                grp.add(row)
        page.add(grp)
        others = Adw.PreferencesGroup()
        exp = Adw.ExpanderRow(title="Outros espaços",
                              subtitle="Posições 16–20 da memória do mouse")
        for row in self.button_rows[VISIBLE_BUTTONS:]:
            exp.add_row(row)
        others.add(exp)
        page.add(others)
        self.stack.add_titled_with_icon(page, "buttons", "Botões", "input-keyboard-symbolic")

        # Iluminação
        page = Adw.PreferencesPage()
        grp = Adw.PreferencesGroup(title="Iluminação")
        self.led_row = Adw.ComboRow(title="Efeito", model=_string_list(LED_MODES.values()))
        self.led_row.connect("notify::selected", lambda *_: self._sync_led())
        grp.add(self.led_row)
        self.bright_row = Adw.SpinRow.new_with_range(0, LEVEL_MAX, 1)
        self.bright_row.set_title("Brilho")
        grp.add(self.bright_row)
        self.speed_row = Adw.SpinRow.new_with_range(0, LEVEL_MAX, 1)
        self.speed_row.set_title("Velocidade")
        grp.add(self.speed_row)
        self.color_row = Adw.ComboRow(title="Cor", model=_string_list(PALETTE_NAMES))
        grp.add(self.color_row)
        for w in (self.bright_row, self.speed_row, self.color_row):
            w.connect("notify::value" if isinstance(w, Adw.SpinRow) else "notify::selected",
                      lambda *_: self._store_led())
        page.add(grp)
        self.stack.add_titled_with_icon(page, "light", "Iluminação", "weather-clear-symbolic")

        self.empty = Adw.StatusPage(icon_name="input-mouse-symbolic",
                                    title="Mouse não encontrado")
        retry = Gtk.Button(label="Tentar de novo", halign=Gtk.Align.CENTER,
                           css_classes=["pill", "suggested-action"])
        retry.connect("clicked", lambda *_: self.load())
        self.empty.set_child(retry)

    # ---------------------------------------------------------- dados
    def load(self):
        try:
            if self.mouse is None:
                self.mouse = Mouse()
            g0, b0 = self.mouse.read_general(), self.mouse.read_buttons()
            self.firmware = self.mouse.firmware()
        except (DeviceNotFound, PermissionError, OSError) as e:
            if self.mouse:
                self.mouse.close()
            self.mouse = None
            self.empty.set_description(str(e))
            self.view.set_content(self.empty)
            self.bottom.set_visible(False)
            return
        profile.ensure_original_backup(g0, b0, self.firmware)
        self._show(General(g0), Buttons(b0))
        self.status_label.set_label(f"Firmware {self.firmware}")
        self.view.set_content(self.stack)
        self.bottom.set_visible(True)

    def _show(self, general, buttons):
        self.loading = True
        self.general, self.buttons = general, buttons
        g = general
        self.dpi_count.set_value(max(1, g.dpi_count))
        for i in range(MAX_DPI_LEVELS):
            self.dpi_rows[i].set_value(g.dpi_level(i) if i < g.dpi_count else 800)
            self.dpi_colors[i].set_rgba(_rgba(g.dpi_color(i)))
        if g.polling_hz in POLLING_LIST:
            self.polling_row.set_selected(POLLING_LIST.index(g.polling_hz))
        modes = list(LED_MODES)
        self.led_params = {1: list(g.stream), 2: list(g.steady), 3: list(g.breathing)}
        self.led_row.set_selected(modes.index(g.led_mode) if g.led_mode in modes else 0)
        for i, row in enumerate(self.button_rows):
            row.set_subtitle(buttons[i].describe())
        self.loading = False
        self._sync_dpi_rows()
        self._sync_led()

    def _sync_dpi_rows(self):
        n = int(self.dpi_count.get_value())
        for i, row in enumerate(self.dpi_rows):
            row.set_sensitive(i < n)

    def _current_mode(self):
        return list(LED_MODES)[self.led_row.get_selected()]

    def _sync_led(self):
        mode = self._current_mode()
        hi, lo = self.led_params[mode]
        self.loading, was = True, self.loading
        self.bright_row.set_value(hi)
        self.speed_row.set_visible(mode != 2)
        self.color_row.set_visible(mode == 2)
        if mode == 2:
            self.color_row.set_selected(min(lo, len(PALETTE_NAMES) - 1))
        else:
            self.speed_row.set_value(lo)
        self.loading = was

    def _store_led(self):
        if self.loading:
            return
        mode = self._current_mode()
        lo = self.color_row.get_selected() if mode == 2 else int(self.speed_row.get_value())
        self.led_params[mode] = [int(self.bright_row.get_value()), lo]

    def edit_button(self, i):
        def done(binding):
            self.buttons[i] = binding
            self.button_rows[i].set_subtitle(binding.describe())
        ButtonDialog(i, self.buttons[i], done).present(self)

    def _collect(self):
        g = General(self.general.bytes())
        n = int(self.dpi_count.get_value())
        g.dpi_levels = [int(self.dpi_rows[i].get_value()) for i in range(n)]
        for i in range(MAX_DPI_LEVELS):
            g.set_dpi_color(i, _rgb(self.dpi_colors[i].get_rgba()))
        g.polling_hz = POLLING_LIST[self.polling_row.get_selected()]
        g.led_mode = self._current_mode()
        g.stream, g.steady, g.breathing = (self.led_params[1], self.led_params[2],
                                           self.led_params[3])
        b = Buttons(self.buttons.bytes())
        b.validate()
        return g, b

    # ---------------------------------------------------------- ações
    def toast(self, msg):
        self.toasts.add_toast(Adw.Toast(title=msg, timeout=3))

    def _write(self, general, buttons, msg):
        try:
            self.mouse.write_config(general, buttons)
            g1, b1 = self.mouse.read_general(), self.mouse.read_buttons()
        except OSError as e:
            self.toast(f"Erro ao gravar: {e}")
            self.mouse.close()
            self.mouse = None
            return
        ok = g1[:154] == bytes(general[:154]) and b1[:88] == bytes(buttons[:88])
        self._show(General(g1), Buttons(b1))
        self.toast(msg if ok else "Gravado, mas o mouse devolveu valores diferentes")

    def on_apply(self, *_):
        try:
            g, b = self._collect()
        except ValueError as e:
            self.toast(str(e))
            return
        self._write(g.bytes(), b.bytes(), "Configuração aplicada")

    def _file_dialog(self, title, save):
        dlg = Gtk.FileDialog(title=title)
        f = Gtk.FileFilter(name="Perfil do M811 (*.json)")
        f.add_pattern("*.json")
        store = Gio.ListStore.new(Gtk.FileFilter)
        store.append(f)
        dlg.set_filters(store)
        if save:
            dlg.set_initial_name("perfil-m811.json")
        return dlg

    def on_export(self):
        try:
            g, b = self._collect()
        except ValueError as e:
            self.toast(str(e))
            return

        def done(dlg, res):
            try:
                path = dlg.save_finish(res).get_path()
            except GLib.Error:
                return
            profile.save(path, g.bytes(), b.bytes(), self.firmware)
            self.toast("Perfil exportado")
        self._file_dialog("Exportar perfil", True).save(self, None, done)

    def on_import(self):
        def done(dlg, res):
            try:
                path = dlg.open_finish(res).get_path()
                g, b = profile.load(path)
            except GLib.Error:
                return
            except (OSError, ValueError) as e:
                self.toast(str(e))
                return
            self._show(General(g), Buttons(b))
            self.toast("Perfil carregado — clique em Aplicar para gravar no mouse")
        self._file_dialog("Importar perfil", False).open(self, None, done)

    def on_restore(self):
        dlg = Adw.AlertDialog(heading="Restaurar configuração original?",
                              body="Grava no mouse a configuração que ele tinha na primeira "
                                   "vez que este programa foi aberto.")
        dlg.add_response("cancel", "Cancelar")
        dlg.add_response("restore", "Restaurar")
        dlg.set_response_appearance("restore", Adw.ResponseAppearance.DESTRUCTIVE)

        def response(_d, resp):
            if resp != "restore":
                return
            try:
                g, b = profile.load(profile.original_backup_path())
            except (OSError, ValueError) as e:
                self.toast(str(e))
                return
            self._write(g, b, "Configuração original restaurada")
        dlg.connect("response", response)
        dlg.present(self)

    def on_about(self):
        Adw.AboutDialog(application_name="Redragon M811", application_icon=APP_ID,
                        version=__version__, developer_name="rhayannss",
                        website="https://github.com/rhayannss/redragon-m811-linux",
                        license_type=Gtk.License.GPL_3_0,
                        comments="Configurador nativo para o mouse Redragon M811 Aatrox "
                                 "(258a:002e). Projeto independente, sem vínculo com a Redragon."
                        ).present(self)


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)

    def do_activate(self):
        win = self.get_active_window() or Window(self)
        win.present()


def main():
    return App().run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
