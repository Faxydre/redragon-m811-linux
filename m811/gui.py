"""Graphical interface (GTK4 + libadwaita) of the Redragon Aatrox Pro configurator."""
import os
import sys
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from . import __version__, battery, factory, games, i18n, layout, library, macro as macros_mod, profile  # noqa: E402
from .config import (BINDABLE_KEYS, DPI_STEPS, FIRE_SPEED, FIRE_TIMES, SPECIAL, T_FIRE, THREE_CLICK, LAYOUT, LED_MODES, LEVEL_MAX,  # noqa: E402
                     MAX_DPI_LEVELS, MEDIA, MEDIA_NAMES, MODIFIERS, MOUSE_FUNCS,
                     NUMBER_TO_SLOT, PALETTE_NAMES, POLLING, SLOT_TO_NUMBER, T_KEY, T_MACRO,
                     T_MEDIA, T_MOUSE, Binding, Buttons, General, key_name, same_settings,
                     with_profile_of)
from .device import CONFIG_INTERFACE, DeviceNotFound, Mouse, find_hidraw, list_hidraw  # noqa: E402
from .diagram import MouseDiagram  # noqa: E402
from .i18n import N_, _  # noqa: E402
from .keymap import MODIFIER_BITS, hid_from_gdk_keycode  # noqa: E402
from .macro import MAX_DELAY, MAX_EVENTS, MIN_DELAY, MODE_REPEAT, MODES, Event, Macro  # noqa: E402

APP_ID = "io.github.rhayannss.RedragonM811"

POLLING_LIST = sorted(POLLING.values())


def _rgba(rgb):
    c = Gdk.RGBA()
    c.red, c.green, c.blue, c.alpha = rgb[0] / 255, rgb[1] / 255, rgb[2] / 255, 1
    return c


def _rgb(rgba):
    return tuple(int(round(x * 255)) for x in (rgba.red, rgba.green, rgba.blue))


def _string_list(items):
    return Gtk.StringList.new(list(items))


def _macro_index(slot):
    """Each button uses its own macro: index = memory position + 1."""
    return slot + 1


# ---------------------------------------------------------------- macro editor
class MacroEditor(Adw.Dialog):
    def __init__(self, title, macro, on_done):
        super().__init__(title=title, content_width=480, content_height=560,
                         follows_content_size=False)
        self.events = [Event(e.down, e.code, e.delay, e.mouse) for e in macro.events]
        self.on_done = on_done
        self.recording = False
        self.last_time = None
        self.held = set()

        view = Adw.ToolbarView()
        header = Adw.HeaderBar(show_end_title_buttons=False, show_start_title_buttons=False)
        cancel = Gtk.Button(label=_("Cancel"))
        cancel.connect("clicked", lambda *_a: self.close())
        header.pack_start(cancel)
        done = Gtk.Button(label=_("Done"), css_classes=["suggested-action"])
        done.connect("clicked", self._finish)
        header.pack_end(done)
        view.add_top_bar(header)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                      margin_top=12, margin_bottom=12, margin_start=12, margin_end=12)
        tools = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, column_spacing=6,
                            row_spacing=6, max_children_per_line=4, homogeneous=False)
        self.rec_btn = Gtk.ToggleButton(label=_("Record"), css_classes=["destructive-action"])
        self.rec_btn.connect("toggled", self._on_record)
        tools.append(self.rec_btn)
        add_click = Gtk.MenuButton(label=_("Add click"))
        menu = Gio.Menu()
        for mask, name in macros_mod.MOUSE_BUTTONS.items():
            menu.append(_(name), f"macro.click::{mask}")
        add_click.set_menu_model(menu)
        tools.append(add_click)
        clear = Gtk.Button(label=_("Clear"))
        clear.connect("clicked", lambda *_a: self._set_events([]))
        tools.append(clear)
        box.append(tools)
        self.count_label = Gtk.Label(xalign=0, css_classes=["dim-label", "caption"])
        box.append(self.count_label)

        self.hint = Gtk.Label(wrap=True, xalign=0, css_classes=["dim-label"],
                              label=_("Click Record and type: keys and the time between them "
                                      "are saved. Delays can be adjusted afterwards (in ms)."))
        box.append(self.hint)

        self.list = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
        self.list.set_placeholder(Gtk.Label(label=_("No events yet"), margin_top=24,
                                            margin_bottom=24, css_classes=["dim-label"]))
        scroller = Gtk.ScrolledWindow(vexpand=True, child=self.list,
                                      hscrollbar_policy=Gtk.PolicyType.NEVER)
        box.append(scroller)
        view.set_content(box)
        self.set_child(view)

        group = Gio.SimpleActionGroup()
        act = Gio.SimpleAction.new("click", GLib.VariantType.new("s"))
        act.connect("activate", lambda _a, p: self._add_click(int(p.get_string())))
        group.add_action(act)
        self.insert_action_group("macro", group)

        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self._on_key, True)
        keys.connect("key-released", self._on_key, False)
        self.add_controller(keys)
        self._refresh()

    # -------------------------------------------------------------- recording
    def _on_record(self, btn):
        self.recording = btn.get_active()
        btn.set_label(_("Stop") if self.recording else _("Record"))
        self.last_time = None
        self.held = set()
        if self.recording:
            self.grab_focus()

    def _on_key(self, _ctrl, _keyval, keycode, _state, down):
        if not self.recording:
            return False
        code = hid_from_gdk_keycode(keycode)
        if code is None:
            return True
        # ignore auto-repeat of a held key
        if down and code in self.held:
            return True
        (self.held.add if down else self.held.discard)(code)
        self._append(Event(down, code))
        return True

    def _append(self, ev):
        if len(self.events) >= MAX_EVENTS:
            return
        now = time.monotonic()
        if self.events and self.last_time is not None:
            # the delay belongs to the PREVIOUS event (wait after it)
            ms = int((now - self.last_time) * 1000)
            self.events[-1].delay = max(MIN_DELAY, min(MAX_DELAY, ms))
        self.last_time = now
        self.events.append(ev)
        self._refresh()

    def _add_click(self, mask):
        self.last_time = None
        for down in (True, False):
            if len(self.events) < MAX_EVENTS:
                self.events.append(Event(down, mask, 50, mouse=True))
        self._refresh()

    def _set_events(self, events):
        self.events = events
        self.last_time = None
        self._refresh()

    # -------------------------------------------------------------- list
    def _refresh(self):
        while (row := self.list.get_row_at_index(0)) is not None:
            self.list.remove(row)
        for i, ev in enumerate(self.events):
            row = Adw.ActionRow(title=ev.label())
            spin = Gtk.SpinButton.new_with_range(MIN_DELAY, MAX_DELAY, 1)
            spin.set_value(ev.delay)
            spin.set_valign(Gtk.Align.CENTER)
            spin.set_tooltip_text(_("Wait after this event (ms)"))
            spin.connect("value-changed", lambda s, e=ev: setattr(e, "delay", int(s.get_value())))
            row.add_suffix(spin)
            row.add_suffix(Gtk.Label(label="ms", css_classes=["dim-label"]))
            rm = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER,
                            css_classes=["flat"], tooltip_text=_("Remove"))
            rm.connect("clicked", lambda _b, i=i: self._remove(i))
            row.add_suffix(rm)
            self.list.append(row)
        self.count_label.set_label(_("{n} of {max} events").format(n=len(self.events),
                                                                   max=MAX_EVENTS))

    def _remove(self, i):
        del self.events[i]
        self._refresh()

    def _finish(self, *_a):
        # make sure no key is left "stuck" down at the end of the macro
        pressed = {}
        for ev in self.events:
            pressed[(ev.mouse, ev.code)] = ev.down
        for (mouse, code), down in pressed.items():
            if down and len(self.events) < MAX_EVENTS:
                self.events.append(Event(False, code, 20, mouse))
        self.on_done(Macro(self.events))
        self.close()


# ---------------------------------------------------------------- button dialog
class ButtonDialog(Adw.Dialog):
    KIND_MOUSE, KIND_KEY, KIND_MEDIA, KIND_FIRE, KIND_MACRO, KIND_KEEP = range(6)

    def __init__(self, title, binding, macro, on_done):
        super().__init__(title=title, content_width=440)
        self.original = binding
        self.on_done = on_done
        self.macro = macro  # known Macro of this button (or None)
        self.capturing = False

        view = Adw.ToolbarView()
        header = Adw.HeaderBar()
        ok = Gtk.Button(label=_("Done"), css_classes=["suggested-action"])
        ok.connect("clicked", self._finish)
        header.pack_end(ok)
        view.add_top_bar(header)

        # the scroller follows the content height: the dialog grows until everything
        # fits and only scrolls when the window is smaller than that
        group = Adw.PreferencesGroup(margin_top=12, margin_bottom=18, margin_start=12,
                                     margin_end=12)
        scroller = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER,
                                      propagate_natural_height=True,
                                      child=Adw.Clamp(child=group, maximum_size=600))
        view.set_content(scroller)
        self.set_child(view)

        kinds = [_("Mouse function"), _("Keyboard key"), _("Multimedia"), _("Fire key"),
                 _("Macro")]
        media_codes = [c for c, _n in MEDIA]
        # Windows-format multimedia is converted to its Linux equivalent
        linux = binding.linux_equivalent()
        media_code = (linux.raw[2] if linux else
                      binding.raw[2] if binding.kind == T_KEY and binding.raw[1] == 0
                      and binding.raw[2] in MEDIA_NAMES else None)
        # mouse functions + DPI +/− (the factory defaults of buttons 14 and 15)
        self.funcs = ([(Binding.mouse(c), n) for c, n in MOUSE_FUNCS.items()]
                      + [(Binding.fire(*THREE_CLICK), N_("Three click"))]
                      + [(Binding.dpi_step(c), n) for c, n in DPI_STEPS.items()]
                      + [(Binding.special(c), n) for c, n in SPECIAL.items()])
        func_raws = [b.raw for b, _n in self.funcs]
        known = (media_code is not None or binding.kind in (T_KEY, T_MACRO, T_FIRE)
                 or binding.raw in func_raws)
        if not known:
            kinds.append(_("Keep: {what}").format(what=binding.describe()))
        self.kind_row = Adw.ComboRow(title=_("Type"), model=_string_list(kinds))
        group.add(self.kind_row)

        self.mouse_row = Adw.ComboRow(title=_("Function"),
                                      model=_string_list(_(n) for _b, n in self.funcs))
        group.add(self.mouse_row)

        # key: searchable list + button to detect it by pressing the key
        self.key_row = Adw.ComboRow(title=_("Key"),
                                    model=_string_list(key_name(c) for c in BINDABLE_KEYS),
                                    enable_search=True)
        self.detect_btn = Gtk.Button(label=_("Detect"), valign=Gtk.Align.CENTER,
                                     tooltip_text=_("Press the key on the keyboard"))
        self.detect_btn.connect("clicked", self._start_capture)
        self.key_row.add_suffix(self.detect_btn)
        group.add(self.key_row)

        self.media_row = Adw.ComboRow(title=_("Function"),
                                      model=_string_list(_(n) for _c, n in MEDIA))
        group.add(self.media_row)

        self.mod_rows = []
        for mask, name in MODIFIERS:
            row = Adw.SwitchRow(title=_("Hold {key}").format(key=name))
            row.mask = mask
            self.mod_rows.append(row)
            group.add(row)

        # fire key: repeats the left click
        self.fire_speed = Adw.SpinRow.new_with_range(*FIRE_SPEED, 1)
        self.fire_speed.set_title(_("Speed"))
        self.fire_speed.set_subtitle(_("Smaller is faster"))
        self.fire_speed.set_value(40)
        group.add(self.fire_speed)
        self.fire_times = Adw.SpinRow.new_with_range(*FIRE_TIMES, 1)
        self.fire_times.set_title(_("Times"))
        self.fire_times.set_value(3)
        group.add(self.fire_times)

        # macro
        self.macro_row = Adw.ActionRow(title=_("Edit macro…"), activatable=True)
        self.macro_row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
        self.macro_row.connect("activated", self._edit_macro)
        group.add(self.macro_row)
        self.mode_row = Adw.ComboRow(title=_("When the button is pressed"),
                                     model=_string_list(_(n) for _m, n in MODES))
        group.add(self.mode_row)
        self.count_row = Adw.SpinRow.new_with_range(1, 255, 1)
        self.count_row.set_title(_("Times"))
        group.add(self.count_row)
        self.mode_row.connect("notify::selected", lambda *_a: self._sync())

        if linux:
            group.set_description(_("This button used the Windows multimedia format, which "
                                    "Linux ignores. When you finish, it is saved in a format "
                                    "that works on Linux."))

        # initial state
        if media_code is not None:
            self.kind_row.set_selected(self.KIND_MEDIA)
            self.media_row.set_selected(media_codes.index(media_code))
        elif binding.raw in func_raws:
            self.kind_row.set_selected(self.KIND_MOUSE)
            self.mouse_row.set_selected(func_raws.index(binding.raw))
        elif binding.kind == T_FIRE:
            self.kind_row.set_selected(self.KIND_FIRE)
            self.fire_speed.set_value(max(FIRE_SPEED[0], binding.raw[2]))
            self.fire_times.set_value(min(FIRE_TIMES[1], binding.raw[3]))
        elif binding.kind == T_KEY:
            self.kind_row.set_selected(self.KIND_KEY)
            self._select_key(binding.raw[2])
            for row in self.mod_rows:
                row.set_active(bool(binding.raw[1] & row.mask))
        elif binding.kind == T_MACRO:
            self.kind_row.set_selected(self.KIND_MACRO)
            modes = [m for m, _n in MODES]
            if binding.raw[2] in modes:
                self.mode_row.set_selected(modes.index(binding.raw[2]))
            self.count_row.set_value(max(1, binding.raw[3]))
        else:
            self.kind_row.set_selected(self.KIND_KEEP)
        self.kind_row.connect("notify::selected", lambda *_a: self._sync())

        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self._on_key)
        self.add_controller(keys)
        self._update_macro_row()
        self._sync()

    def _select_key(self, code):
        if code in BINDABLE_KEYS:
            self.key_row.set_selected(BINDABLE_KEYS.index(code))

    def _sync(self):
        kind = self.kind_row.get_selected()
        self.mouse_row.set_visible(kind == self.KIND_MOUSE)
        self.key_row.set_visible(kind == self.KIND_KEY)
        self.media_row.set_visible(kind == self.KIND_MEDIA)
        for row in self.mod_rows:
            row.set_visible(kind == self.KIND_KEY)
        self.fire_speed.set_visible(kind == self.KIND_FIRE)
        self.fire_times.set_visible(kind == self.KIND_FIRE)
        is_macro = kind == self.KIND_MACRO
        self.macro_row.set_visible(is_macro)
        self.mode_row.set_visible(is_macro)
        self.count_row.set_visible(is_macro and MODES[self.mode_row.get_selected()][0]
                                   == MODE_REPEAT)

    # -------------------------------------------------------------- key detection
    def _start_capture(self, *_a):
        self.capturing = True
        self.detect_btn.set_label(_("Press a key…"))
        self.grab_focus()

    def _on_key(self, _ctrl, _keyval, keycode, state):
        if not self.capturing:
            return False
        code = hid_from_gdk_keycode(keycode)
        if code is None:
            return True
        if code in MODIFIER_BITS:
            # a modifier alone: wait for the main key
            return True
        self._select_key(code)
        for row in self.mod_rows:
            row.set_active(False)
        mask = 0
        if state & Gdk.ModifierType.CONTROL_MASK:
            mask |= 0x01
        if state & Gdk.ModifierType.SHIFT_MASK:
            mask |= 0x02
        if state & Gdk.ModifierType.ALT_MASK:
            mask |= 0x04
        if state & Gdk.ModifierType.SUPER_MASK:
            mask |= 0x08
        for row in self.mod_rows:
            row.set_active(bool(mask & row.mask))
        self.capturing = False
        self.detect_btn.set_label(_("Detect"))
        return True

    # -------------------------------------------------------------- macro
    def _update_macro_row(self):
        if self.macro and self.macro.events:
            self.macro_row.set_subtitle(_("{n} events: {keys}").format(
                n=len(self.macro.events), keys=self.macro.summary()))
        elif self.original.kind == T_MACRO:
            self.macro_row.set_subtitle(_("Saved on the mouse by another program; the content "
                                          "can't be read back. Record a new one to replace it."))
        else:
            self.macro_row.set_subtitle(_("Empty"))

    def _edit_macro(self, *_a):
        def done(macro):
            self.macro = macro
            self._update_macro_row()
        MacroEditor(_("Macro"), self.macro or Macro(), done).present(self)

    def _finish(self, *_a):
        kind = self.kind_row.get_selected()
        new_macro = None
        if kind == self.KIND_MOUSE:
            result = self.funcs[self.mouse_row.get_selected()][0]
        elif kind == self.KIND_KEY:
            code = BINDABLE_KEYS[self.key_row.get_selected()]
            mods = sum(r.mask for r in self.mod_rows if r.get_active())
            result = Binding.key(code, mods)
        elif kind == self.KIND_MEDIA:
            result = Binding.media(MEDIA[self.media_row.get_selected()][0])
        elif kind == self.KIND_FIRE:
            result = Binding.fire(int(self.fire_speed.get_value()), int(self.fire_times.get_value()))
        elif kind == self.KIND_MACRO:
            mode = MODES[self.mode_row.get_selected()][0]
            count = int(self.count_row.get_value())
            if self.macro and self.macro.events:
                new_macro = self.macro
                result = Binding.macro(0, mode, count)  # index set by the window
            elif self.original.kind == T_MACRO:
                # keep the macro already on the mouse, only change the mode
                result = Binding.macro(self.original.raw[1], mode, count)
            else:
                self.macro_row.set_subtitle(_("Record the macro first."))
                return
        else:
            result = self.original
        self.on_done(result, new_macro)
        self.close()


# ---------------------------------------------------------------- saved profiles
def _icon_image(icon, size):
    """Image for an icon given as a path or as a theme icon name."""
    image = Gtk.Image(pixel_size=size)
    if os.path.isabs(icon) and os.path.isfile(icon):
        image.set_from_file(icon)
    elif icon and Gtk.IconTheme.get_for_display(Gdk.Display.get_default()).has_icon(icon):
        image.set_from_icon_name(icon)
    else:
        image.set_from_icon_name("input-gaming-symbolic")
    return image


class ProfileDialog(Adw.Dialog):
    """Name and icon of a saved profile, picked from the installed games or typed in."""

    def __init__(self, title, name, icon, on_done):
        super().__init__(title=title, content_width=460, content_height=600)
        self.icon = icon
        self.on_done = on_done

        view = Adw.ToolbarView()
        header = Adw.HeaderBar(show_end_title_buttons=False, show_start_title_buttons=False)
        cancel = Gtk.Button(label=_("Cancel"))
        cancel.connect("clicked", lambda *_a: self.close())
        header.pack_start(cancel)
        self.ok = Gtk.Button(label=_("Save"), css_classes=["suggested-action"])
        self.ok.connect("clicked", self._finish)
        header.pack_end(self.ok)
        view.add_top_bar(header)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                      margin_top=12, margin_bottom=12, margin_start=12, margin_end=12)
        self.preview = Adw.Bin(halign=Gtk.Align.CENTER)
        box.append(self.preview)
        group = Adw.PreferencesGroup()
        self.name_row = Adw.EntryRow(title=_("Name"), text=name)
        self.name_row.connect("changed", lambda *_a: self._sync())
        browse = Gtk.Button(icon_name="folder-pictures-symbolic", valign=Gtk.Align.CENTER,
                            css_classes=["flat"], tooltip_text=_("Choose an image…"))
        browse.connect("clicked", self._browse)
        self.name_row.add_suffix(browse)
        group.add(self.name_row)
        box.append(group)

        self.search = Gtk.SearchEntry(placeholder_text=_("Search games and apps"))
        self.search.connect("search-changed", lambda *_a: self.list.invalidate_filter())
        box.append(self.search)
        self.list = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
        self.list.set_filter_func(lambda row: self.search.get_text().strip().casefold()
                                  in row.game.name.casefold())
        self.list.connect("row-activated", lambda _l, row: self._pick(row.game))
        for game in games.installed():
            row = Adw.ActionRow(title=game.name, use_markup=False, activatable=True)
            row.add_prefix(_icon_image(game.icon, 32))
            row.game = game
            self.list.append(row)
        box.append(Gtk.ScrolledWindow(vexpand=True, child=self.list,
                                      hscrollbar_policy=Gtk.PolicyType.NEVER))
        view.set_content(box)
        self.set_child(view)
        self._sync()

    def _sync(self):
        self.preview.set_child(_icon_image(self.icon, 64))
        self.ok.set_sensitive(bool(self.name_row.get_text().strip()))

    def _pick(self, game):
        self.icon = game.icon
        self.name_row.set_text(game.name)
        self._sync()

    def _browse(self, *_a):
        dlg = Gtk.FileDialog(title=_("Choose an image…"))
        images = Gtk.FileFilter(name=_("Images"))
        images.add_pixbuf_formats()
        store = Gio.ListStore.new(Gtk.FileFilter)
        store.append(images)
        dlg.set_filters(store)

        def done(dlg, res):
            try:
                path = dlg.open_finish(res).get_path()
            except GLib.Error:
                return
            if path:
                self.icon = path
                self._sync()
        dlg.open(self.get_root(), None, done)

    def _finish(self, *_a):
        self.on_done(self.name_row.get_text().strip(), self.icon)
        self.close()


# ---------------------------------------------------------------- window
class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Redragon Aatrox Pro", default_width=720,
                         default_height=720)
        self.mouse = None
        self.general = None
        self.buttons = None
        self.firmware = ""
        self.loading = False
        self.macros = macros_mod.load_store()   # {index: Macro} already written by this app
        self.pending_macros = {}                # {index: Macro} to write on the next Apply

        self.toasts = Adw.ToastOverlay()
        self.set_content(self.toasts)

        self.view = Adw.ToolbarView()
        self.toasts.set_child(self.view)

        header = Adw.HeaderBar()
        self.stack = Adw.ViewStack()
        switcher = Adw.ViewSwitcher(stack=self.stack, policy=Adw.ViewSwitcherPolicy.WIDE)
        header.set_title_widget(switcher)
        # narrow window: the tabs move to a bar at the bottom
        self.switcher_bar = Adw.ViewSwitcherBar(stack=self.stack)
        menu = Gio.Menu()
        section = Gio.Menu()
        section.append(_("Reload from mouse"), "win.reload")
        section.append(_("Import profile…"), "win.import")
        section.append(_("Export profile…"), "win.export")
        section.append(_("Restore original settings"), "win.restore")
        section.append(_("Restore factory defaults"), "win.factory")
        menu.append_section(None, section)
        langs = Gio.Menu()
        langs.append(_("Automatic (system language)"), "win.language::auto")
        for code in i18n.available():
            langs.append(i18n.native_name(code), f"win.language::{code}")
        menu.append_submenu(_("Language"), langs)
        section = Gio.Menu()
        section.append(_("Low battery warning (works with the app closed)"),
                       "win.battery-warning")
        menu.append_section(None, section)
        section = Gio.Menu()
        section.append(_("About"), "win.about")
        menu.append_section(None, section)
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu))
        self.view.add_top_bar(header)
        self.banner = Adw.Banner(button_label=_("Convert"))
        self.banner.connect("button-clicked", lambda *_a: self.on_convert_media())
        self.view.add_top_bar(self.banner)
        # the buttons may not be readable wirelessly (see Mouse.read_buttons_safe)
        self.wireless_banner = Adw.Banner()
        self.view.add_top_bar(self.wireless_banner)
        self.buttons_known = True
        self.battery_text = ""
        self.last_battery = 0
        self.closed = False
        self.status_text = ""
        self.active_general = None   # last general block read from the mouse
        self.shown_state = None      # what the screen held right after loading
        GLib.timeout_add_seconds(5, self._watch_device)
        GLib.timeout_add_seconds(2, self._watch_profile)

        bottom = Gtk.ActionBar()
        self.apply_btn = Gtk.Button(label=_("Apply"), css_classes=["suggested-action", "pill"])
        self.apply_btn.connect("clicked", self.on_apply)
        bottom.pack_end(self.apply_btn)
        self.status_label = Gtk.Label(css_classes=["dim-label"], xalign=0, ellipsize=3)
        bottom.pack_start(self.status_label)
        self.view.add_bottom_bar(self.switcher_bar)
        self.view.add_bottom_bar(bottom)
        bp = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 660sp"))
        bp.add_setter(header, "title-widget", Adw.WindowTitle(title="Redragon Aatrox Pro"))
        bp.add_setter(self.switcher_bar, "reveal", True)
        self.add_breakpoint(bp)
        self.set_size_request(360, 360)
        self.bottom = bottom

        for name, cb in (("reload", self.load), ("import", self.on_import),
                         ("export", self.on_export), ("restore", self.on_restore),
                         ("factory", self.on_factory), ("about", self.on_about)):
            act = Gio.SimpleAction.new(name, None)
            act.connect("activate", lambda *_a, cb=cb: cb())
            self.add_action(act)
        lang = Gio.SimpleAction.new_stateful("language", GLib.VariantType.new("s"),
                                             GLib.Variant("s", i18n.saved_language()))
        lang.connect("activate", self.on_language)
        self.add_action(lang)
        warn = Gio.SimpleAction.new_stateful("battery-warning", None,
                                             GLib.Variant("b", battery.enabled()
                                                          and battery.service_enabled()))
        warn.connect("activate", self.on_battery_warning)
        self.add_action(warn)

        css = Gtk.CssProvider()
        css.load_from_string(".m811-hit { background-color: alpha(@accent_bg_color, 0.45); "
                             "transition: background-color 300ms; }")
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.watch_fds = []
        self.device_buttons = None
        self.device_general = None
        self.prev_mouse_mask = 0
        self.prev_report = {}
        layout.refresh()
        self._build_pages()
        self.load()
        self.connect("notify::is-active", self._on_active)
        self.connect("close-request", self._on_close)

    # ---------------------------------------------------------- pages
    def _build_pages(self):
        # Saved profiles
        page = Adw.PreferencesPage()
        self.library_group = Adw.PreferencesGroup(
            title=_("Saved profiles"),
            description=_("Kept on this computer, for example one per game. Applying one "
                          "replaces the settings of the mouse's active profile."))
        add = Gtk.Button(label=_("Save current settings…"), valign=Gtk.Align.CENTER)
        add.connect("clicked", lambda *_a: self.on_library_add())
        self.library_group.set_header_suffix(add)
        self.library_rows = []
        page.add(self.library_group)
        self.stack.add_titled_with_icon(page, "library", _("Profiles"), "input-gaming-symbolic")

        # Performance
        page = Adw.PreferencesPage()
        grp = Adw.PreferencesGroup(title="DPI",
                                   description=_("From 50 to 26000, in steps of 50. The mouse's "
                                                 "DPI button cycles through the active levels."))
        self.dpi_count = Adw.SpinRow.new_with_range(1, MAX_DPI_LEVELS, 1)
        self.dpi_count.set_title(_("Active levels"))
        self.dpi_count.connect("notify::value", lambda *_a: self._sync_dpi_rows())
        grp.add(self.dpi_count)
        self.dpi_rows, self.dpi_colors = [], []
        for i in range(MAX_DPI_LEVELS):
            row = Adw.SpinRow.new_with_range(50, 26000, 50)
            row.set_title(_("Level {n}").format(n=i + 1))
            color = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False),
                                          valign=Gtk.Align.CENTER,
                                          tooltip_text=_("Light color for this level"))
            row.add_prefix(color)
            grp.add(row)
            self.dpi_rows.append(row)
            self.dpi_colors.append(color)
        page.add(grp)

        grp = Adw.PreferencesGroup(title=_("Report rate"))
        self.polling_row = Adw.ComboRow(title=_("Polling rate"),
                                        model=_string_list(f"{hz} Hz" for hz in POLLING_LIST))
        grp.add(self.polling_row)
        page.add(grp)
        self.stack.add_titled_with_icon(page, "perf", _("Performance"), "input-mouse-symbolic")

        # Buttons
        page = Adw.PreferencesPage()
        pic = Adw.PreferencesGroup(description=_("Click a number to edit that button. The "
                                                 "numbering is the same as Redragon's."))
        self.diagram = MouseDiagram(lambda num: self.edit_button(NUMBER_TO_SLOT[num]))
        pic.add(self.diagram)
        probe = Gtk.Label(css_classes=["accent"], visible=False)
        pic.add(probe)
        self.diagram.accent_probe = probe
        page.add(pic)
        grp = Adw.PreferencesGroup(title=_("Buttons"),
                                   description=_("Press a button on the mouse to find it in the "
                                                 "list (left and right clicks are ignored)."))
        # rows indexed by memory position, shown in Redragon order
        self.button_rows = [None] * 20
        self.button_titles = {}
        for num, slot, where in LAYOUT:
            title = f"{num} · {_(where)}"
            row = Adw.ActionRow(title=title, activatable=True)
            row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            row.connect("activated", lambda _r, s=slot: self.edit_button(s))
            self.button_rows[slot] = row
            self.button_titles[slot] = title
            grp.add(row)
        page.add(grp)
        others = Adw.PreferencesGroup()
        exp = Adw.ExpanderRow(title=_("Other memory positions"),
                              subtitle=_("Spare slots: the mouse has 16 buttons, no button "
                                         "uses these"))
        for slot in range(20):
            if self.button_rows[slot] is None:
                title = _("Memory position {n}").format(n=slot + 1)
                row = Adw.ActionRow(title=title, activatable=True)
                row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
                row.connect("activated", lambda _r, s=slot: self.edit_button(s))
                self.button_rows[slot] = row
                self.button_titles[slot] = title
                exp.add_row(row)
        others.add(exp)
        page.add(others)
        self.buttons_page = page
        self.stack.add_titled_with_icon(page, "buttons", _("Buttons"), "input-keyboard-symbolic")

        # Lighting
        page = Adw.PreferencesPage()
        grp = Adw.PreferencesGroup(title=_("Lighting"))
        self.led_row = Adw.ComboRow(title=_("Effect"),
                                    model=_string_list(_(n) for n in LED_MODES.values()))
        self.led_row.connect("notify::selected", lambda *_a: self._sync_led())
        grp.add(self.led_row)
        self.bright_row = Adw.SpinRow.new_with_range(0, LEVEL_MAX, 1)
        self.bright_row.set_title(_("Brightness"))
        grp.add(self.bright_row)
        self.speed_row = Adw.SpinRow.new_with_range(0, LEVEL_MAX, 1)
        self.speed_row.set_title(_("Speed"))
        grp.add(self.speed_row)
        self.color_row = Adw.ComboRow(title=_("Color"),
                                      model=_string_list(_(n) for n in PALETTE_NAMES))
        grp.add(self.color_row)
        for w in (self.bright_row, self.speed_row, self.color_row):
            w.connect("notify::value" if isinstance(w, Adw.SpinRow) else "notify::selected",
                      lambda *_a: self._store_led())
        page.add(grp)
        self.stack.add_titled_with_icon(page, "light", _("Lighting"), "weather-clear-symbolic")

        self.empty = Adw.StatusPage(icon_name="input-mouse-symbolic",
                                    title=_("Mouse not found"))
        retry = Gtk.Button(label=_("Try again"), halign=Gtk.Align.CENTER,
                           css_classes=["pill", "suggested-action"])
        retry.connect("clicked", lambda *_a: self.load())
        self.empty.set_child(retry)

    # ---------------------------------------------------------- data
    def load(self):
        try:
            if self.mouse is None:
                self.mouse = Mouse()
            g0, b0 = self.mouse.read_general(), self.mouse.read_buttons_safe()
            self.firmware = self.mouse.firmware()
        except (DeviceNotFound, PermissionError, OSError) as e:
            if self.mouse:
                self.mouse.close()
            self.mouse = None
            self.empty.set_description(str(e))
            self.view.set_content(self.empty)
            self.bottom.set_visible(False)
            return
        if b0 is not None:
            profile.ensure_original_backup(g0, b0, self.firmware)
            profile.remember_buttons(b0)
            self.wireless_banner.set_revealed(False)
        else:
            b0 = profile.remembered_buttons()
            if b0 is not None:
                self.wireless_banner.set_title(_("Wireless: the mouse doesn't send its button "
                                                 "settings, so the last ones seen are shown."))
            else:
                self.wireless_banner.set_title(_("Wireless: the mouse doesn't send its button "
                                                 "settings. Connect the cable once so the app "
                                                 "can read them."))
            self.wireless_banner.set_revealed(True)
        self._set_buttons_known(b0 is not None)
        if b0 is None:
            b0 = bytes([0x08, 0x12]) + bytes(86)
        self._start_identify()
        self.pending_macros = {}
        self._show(General(g0), Buttons(b0))
        self._poll_status(reconnect=False)
        if self.view.get_content() is not self.stack:
            self.view.set_content(self.stack)
        self.bottom.set_visible(True)

    def _set_buttons_known(self, known):
        self.buttons_known = known
        self.buttons_page.set_sensitive(known)
        if known and self.wireless_banner.get_revealed() and self.buttons is not None:
            self.wireless_banner.set_revealed(False)

    def _reconnect(self):
        if self.mouse:
            self.mouse.close()
        self.mouse = None
        self._stop_identify()
        self.load()

    def _watch_device(self):
        """Every 5 s: switches to the cable when it is plugged in (the receiver keeps
        answering, so the old connection doesn't drop) and updates the battery every minute."""
        try:
            path, _pid = find_hidraw()
        except DeviceNotFound:
            path = None
        if self.mouse is None:
            if path is not None and self.view.get_content() is self.empty:
                self.load()
            return True
        if path is not None and path != self.mouse.path:
            self._reconnect()
            return True
        if time.monotonic() - self.last_battery >= 60:
            self._poll_status()
        return True

    def _screen_state(self):
        """Everything Apply would write, to tell whether there are unsaved changes."""
        try:
            g, b, _m = self._collect()
        except ValueError:
            return None
        return g.bytes(), b.bytes() if b is not None else None

    def _unsaved_changes(self):
        return (self.shown_state is None or bool(self.pending_macros)
                or self.get_visible_dialog() is not None
                or self._screen_state() != self.shown_state)

    def _watch_profile(self):
        """Every 2 s while the window is in use: follows the profile button."""
        if self.closed:
            return False
        if self.is_active():
            self._check_profile()
        return True

    def _check_profile(self):
        if self.mouse is None or self.active_general is None:
            return
        try:
            general = self.mouse.read_general()
        except OSError:
            return   # _watch_device deals with a mouse that is gone
        if same_settings(general, self.active_general):
            return
        self.active_general = general
        n = General(general).profile
        if self._unsaved_changes():
            self._show_status()
            self.toast(_("Profile {n} is now active. Your unsaved changes are still shown")
                       .format(n=n) if n else _("The mouse has switched to other settings"))
            return
        self.load()
        if self.mouse is not None:
            self.toast(_("Profile {n} is now active").format(n=n) if n
                       else _("The mouse has switched to other settings"))

    def _show_status(self):
        n = General(self.active_general).profile if self.active_general else None
        parts = [_("Profile {n}").format(n=n)] if n else []
        self.status_label.set_label(" · ".join(parts + [self.status_text]))

    def _poll_status(self, reconnect=True):
        """Updates the footer with firmware and battery; reconnects if the mouse changed."""
        if self.mouse is None:
            return True
        try:
            wireless, level = self.mouse.battery()
        except OSError:
            if reconnect:
                self._reconnect()   # the device is gone (cable ↔ wireless)
            return True
        self.last_battery = time.monotonic()
        if wireless and level is not None:
            bat = _("Battery {n}%").format(n=level)
        elif wireless:
            bat = _("Wireless")
        else:
            bat = _("Wired")
        self.status_text = f"{bat} · " + _("Firmware {version}").format(version=self.firmware)
        self._show_status()
        return True

    def _show(self, general, buttons, from_device=True):
        self.loading = True
        self.general, self.buttons = general, buttons
        if from_device:
            # the mouse sends what is stored in it, not what was edited on screen
            self.device_buttons = Buttons(buttons.bytes())
            self.device_general = General(general.bytes())
            self.active_general = general.bytes()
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
        self._refresh_buttons()
        self.loading = False
        self._sync_dpi_rows()
        self._sync_led()
        self.shown_state = self._screen_state() if from_device else None
        self._refresh_library()

    def _macro_for(self, binding):
        if binding.kind != T_MACRO:
            return None
        idx = binding.raw[1]
        return self.pending_macros.get(idx) or self.macros.get(idx)

    def _describe(self, slot):
        if not self.buttons_known:
            return "—"
        b = self.buttons[slot]
        m = self._macro_for(b)
        if m and m.events:
            return _("Macro: {keys}").format(keys=m.summary())
        return b.describe()

    def _refresh_buttons(self):
        for i, row in enumerate(self.button_rows):
            row.set_subtitle(self._describe(i))
        n = len(self.buttons.windows_media_slots())
        self.banner.set_title(
            _("1 button uses the Windows multimedia format, which Linux ignores") if n == 1 else
            _("{n} buttons use the Windows multimedia format, which Linux ignores").format(n=n))
        self.banner.set_revealed(n > 0)

    def _on_active(self, *_a):
        # the keyboard layout may have changed while another window was in use
        if self.is_active() and layout.refresh() and self.buttons:
            self._refresh_buttons()

    def on_convert_media(self):
        slots = self.buttons.convert_windows_media()
        self._refresh_buttons()
        if slots:
            self.toast(_("Converted. Click Apply to save it to the mouse"))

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
        def done(binding, new_macro):
            if new_macro is not None:
                idx = _macro_index(i)
                self.pending_macros[idx] = new_macro
                binding = Binding.macro(idx, binding.raw[2], binding.raw[3])
            self.buttons[i] = binding
            self._refresh_buttons()
        if layout.refresh():
            self._refresh_buttons()
        binding = self.buttons[i]
        ButtonDialog(self.button_titles[i], binding, self._macro_for(binding), done).present(self)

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
        if not self.buttons_known:
            return g, None, {}
        b = Buttons(self.buttons.bytes())
        b.validate()
        # only write the macros some button still uses
        macros = macros_mod.used_by(b, self.pending_macros)
        for m in macros.values():
            m.validate()
        return g, b, macros

    # ---------------------------------------------------------- identify button
    def _start_identify(self):
        """Listens to the mouse's input reports to find the pressed button."""
        if self.watch_fds:
            return
        for path, iface in list_hidraw():
            try:
                fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            except OSError:
                continue
            src = GLib.unix_fd_add_full(GLib.PRIORITY_DEFAULT, fd, GLib.IOCondition.IN,
                                        self._on_input, iface)
            self.watch_fds.append((fd, src))

    def _stop_identify(self):
        for fd, src in self.watch_fds:
            GLib.source_remove(src)
            os.close(fd)
        self.watch_fds = []

    def _on_close(self, *_a):
        self.closed = True
        self._stop_identify()
        if self.mouse:
            self.mouse.close()
            self.mouse = None
        return False

    def _on_input(self, fd, _cond, iface):
        try:
            data = os.read(fd, 64)
        except BlockingIOError:
            return True
        except OSError:
            # mouse disconnected
            self._stop_identify()
            return False
        if not data or self.device_buttons is None:
            return True
        wanted = None
        if iface != CONFIG_INTERFACE:
            # mouse interface: byte 0 = mask of the 5 buttons
            mask = data[0] & 0x1F
            pressed = mask & ~self.prev_mouse_mask
            self.prev_mouse_mask = mask
            pressed &= ~0x03  # ignore left/right click (used in the window itself)
            if pressed:
                wanted = lambda b: b.raw[0] == T_MOUSE and b.raw[1] & pressed  # noqa: E731
        elif data[0] == 0x01 and len(data) >= 3:
            mods, keys = data[1], {k for k in data[2:8] if k}
            new = keys - self.prev_report.get(1, set())
            self.prev_report[1] = keys
            if new:
                wanted = lambda b: (b.raw[0] == T_KEY and b.raw[2] in new  # noqa: E731
                                    and b.raw[1] == mods)
        elif data[0] == 0x02 and len(data) >= 4:
            mask = bytes(data[1:4])
            prev = self.prev_report.get(2, bytes(3))
            self.prev_report[2] = mask
            new = bytes(a & ~b & 0xFF for a, b in zip(mask, prev))
            if any(new):
                wanted = lambda b: (b.raw[0] == T_MEDIA  # noqa: E731
                                    and any(x & y for x, y in zip(b.raw[1:], new)))
        if wanted:
            dev = self.device_buttons
            self._highlight([i for i in range(len(dev)) if wanted(dev[i])])
        return True

    def _highlight(self, slots):
        if not slots:
            return
        if self.stack.get_visible_child_name() != "buttons":
            return
        self.diagram.highlight([SLOT_TO_NUMBER[i] for i in slots if i in SLOT_TO_NUMBER])
        for i in slots:
            row = self.button_rows[i]
            row.add_css_class("m811-hit")
            GLib.timeout_add(1500, lambda r=row: (r.remove_css_class("m811-hit"), False)[1])
        self.button_rows[slots[0]].grab_focus()
        names = ", ".join(self.button_titles[i] for i in slots)
        self.toast(names if len(slots) == 1 else _("{names} (same function)").format(names=names))

    # ---------------------------------------------------------- actions
    def toast(self, msg):
        self.toasts.add_toast(Adw.Toast(title=msg, timeout=3, use_markup=False))

    def _write_failed(self, error):
        self.toast(_("Error while saving: {error}").format(error=error))
        if self.mouse:
            self.mouse.close()
        self.mouse = None

    def _write(self, general, buttons, macros, msg):
        try:
            self.mouse.write_config(general, buttons, macros)
            g1 = self.mouse.read_general()
            b1 = self.mouse.read_buttons_safe() if buttons is not None else None
        except ValueError as e:
            self.toast(str(e))
            return
        except OSError as e:
            self._write_failed(e)
            return
        if macros:
            self.macros.update(macros)
            macros_mod.save_store(self.macros)
        self.pending_macros = {}
        general = with_profile_of(general, g1)
        if buttons is not None:
            self._set_buttons_known(True)
            if b1 is None:
                b1 = bytes(buttons[:88])   # wireless: the buttons can't be verified
            profile.remember_buttons(b1)
            ok = g1[:154] == bytes(general[:154]) and b1[:88] == bytes(buttons[:88])
        else:
            b1 = self.buttons.bytes()
            ok = g1[:154] == bytes(general[:154])
        self._show(General(g1), Buttons(b1))
        self._show_status()
        self.toast(msg if ok else _("Saved, but the mouse returned different values"))

    def on_apply(self, *_a):
        if self.mouse is None:
            self.load()
            if self.mouse is None:
                return
        try:
            g, b, macros = self._collect()
        except ValueError as e:
            self.toast(str(e))
            return

        def write():
            self._write(g.bytes(), b.bytes() if b is not None else None, macros,
                        _("Settings applied"))
        try:
            changed = self._changed_on_mouse()
        except OSError as e:
            self._write_failed(e)
            return
        if changed:
            self._confirm_overwrite(write)
        else:
            write()

    def _changed_on_mouse(self):
        """Do the active settings differ from the ones loaded on screen? Happens after the
        profile button is pressed: writing now would overwrite the other profile."""
        g = self.mouse.read_general()
        if not same_settings(g, self.device_general.bytes()):
            return True
        b = self.mouse.read_buttons_safe() if self.buttons_known else None
        return b is not None and b[:88] != self.device_buttons.bytes()

    def _confirm_overwrite(self, write):
        dlg = Adw.AlertDialog(heading=_("The mouse has switched to other settings"),
                              body=_("The active profile is not the one shown here, probably "
                                     "because the profile button was pressed. Applying now "
                                     "would overwrite it. Reloading shows the active profile "
                                     "and discards your unsaved changes."))
        dlg.add_response("cancel", _("Cancel"))
        dlg.add_response("overwrite", _("Overwrite"))
        dlg.add_response("reload", _("Reload"))
        dlg.set_response_appearance("overwrite", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_response_appearance("reload", Adw.ResponseAppearance.SUGGESTED)

        def response(_d, resp):
            if self.mouse is None:
                return
            if resp == "overwrite":
                write()
            elif resp == "reload":
                self.load()
        dlg.connect("response", response)
        dlg.present(self)

    # ---------------------------------------------------------- saved profiles
    def _refresh_library(self):
        for row in self.library_rows:
            self.library_group.remove(row)
        self.library_rows = []
        for entry in library.entries():
            row = Adw.ActionRow(title=entry.name, use_markup=False)
            row.add_prefix(_icon_image(entry.icon, 48))
            if self.buttons_known and entry.matches(self.device_general.bytes(),
                                                    self.device_buttons.bytes(), self.macros):
                row.set_subtitle(_("In use"))
            apply_btn = Gtk.Button(label=_("Apply"), valign=Gtk.Align.CENTER)
            apply_btn.connect("clicked", lambda _b, e=entry: self.on_library_apply(e))
            row.add_suffix(apply_btn)
            row.add_suffix(self._library_menu(entry))
            self.library_group.add(row)
            self.library_rows.append(row)
        if not self.library_rows:
            row = Adw.ActionRow(title=_("No saved profiles yet"), css_classes=["dim-label"])
            self.library_group.add(row)
            self.library_rows.append(row)

    def _library_menu(self, entry):
        menu, group = Gio.Menu(), Gio.SimpleActionGroup()
        for name, label, cb in (("edit", _("Edit name and icon…"), self.on_library_edit),
                                ("update", _("Replace with the current settings"),
                                 self.on_library_update),
                                ("delete", _("Delete"), self.on_library_delete)):
            menu.append(label, f"entry.{name}")
            act = Gio.SimpleAction.new(name, None)
            act.connect("activate", lambda _a, _p, cb=cb: cb(entry))
            group.add_action(act)
        btn = Gtk.MenuButton(icon_name="view-more-symbolic", menu_model=menu,
                             valign=Gtk.Align.CENTER, css_classes=["flat"],
                             tooltip_text=_("Options"))
        btn.insert_action_group("entry", group)
        return btn

    def _current_settings(self):
        """(general, buttons, macros) on screen, or None (with a message) if not available."""
        try:
            g, b, _m = self._collect()
        except ValueError as e:
            self.toast(str(e))
            return None
        if b is None:
            self.toast(_("Connect the cable once so the app can read the buttons first"))
            return None
        return (g.bytes(), b.bytes(),
                macros_mod.used_by(b, {**self.macros, **self.pending_macros}))

    def _library_change(self, change, message=None):
        try:
            change()
        except OSError as e:
            self.toast(_("Error while saving: {error}").format(error=e))
        else:
            if message:
                self.toast(message)
        self._refresh_library()

    def on_library_add(self):
        current = self._current_settings()
        if current is None:
            return

        def done(name, icon):
            entry = library.Entry(name, icon, *current)
            self._library_change(lambda: library.save(entry, self.firmware),
                                 _("Profile “{name}” saved").format(name=name))
        ProfileDialog(_("New profile"), "", "", done).present(self)

    def on_library_edit(self, entry):
        def done(name, icon):
            entry.name, entry.icon = name, icon
            self._library_change(lambda: library.save(entry, self.firmware))
        ProfileDialog(_("Edit profile"), entry.name, entry.icon, done).present(self)

    def _ask(self, heading, body, label, action):
        dlg = Adw.AlertDialog(heading=heading, body=body)
        dlg.add_response("cancel", _("Cancel"))
        dlg.add_response("ok", label)
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.connect("response", lambda _d, resp: action() if resp == "ok" else None)
        dlg.present(self)

    def on_library_update(self, entry):
        current = self._current_settings()
        if current is None:
            return

        def update():
            entry.general, entry.buttons, entry.macros = current
            self._library_change(lambda: library.save(entry, self.firmware),
                                 _("Profile “{name}” saved").format(name=entry.name))
        self._ask(_("Replace the profile “{name}”?").format(name=entry.name),
                  _("Its settings will be replaced with the ones on the screen."),
                  _("Replace"), update)

    def on_library_delete(self, entry):
        self._ask(_("Delete the profile “{name}”?").format(name=entry.name),
                  _("The mouse keeps its current settings."), _("Delete"),
                  lambda: self._library_change(lambda: library.delete(entry)))

    def on_library_apply(self, entry):
        if self.mouse is None:
            self.load()
            if self.mouse is None:
                return
        try:
            changed = self._changed_on_mouse()
        except OSError as e:
            self._write_failed(e)
            return

        def write():
            if self.mouse is not None:
                self._write(entry.general, entry.buttons, entry.macros,
                            _("Profile “{name}” applied").format(name=entry.name))
        if changed:
            self._confirm_overwrite(write)
        elif self._settings_are_saved():
            write()
        else:
            self._ask(_("Replace the current settings?"),
                      _("The settings on the screen are not in any saved profile and will be "
                        "lost. To keep them, cancel and save them first."),
                      _("Replace"), write)

    def _settings_are_saved(self):
        """Are the settings on screen also in a saved profile?"""
        try:
            g, b, _m = self._collect()
        except ValueError:
            return False
        macros = {**self.macros, **self.pending_macros}
        return b is not None and any(e.matches(g.bytes(), b.bytes(), macros)
                                     for e in library.entries())

    def _file_dialog(self, title, save):
        dlg = Gtk.FileDialog(title=title)
        f = Gtk.FileFilter(name=_("M811 profile (*.json)"))
        f.add_pattern("*.json")
        store = Gio.ListStore.new(Gtk.FileFilter)
        store.append(f)
        dlg.set_filters(store)
        if save:
            dlg.set_initial_name(_("m811-profile") + ".json")
        return dlg

    def on_export(self):
        try:
            g, b, _m = self._collect()
        except ValueError as e:
            self.toast(str(e))
            return
        if b is None:
            self.toast(_("Connect the cable once so the app can read the buttons first"))
            return
        macros = macros_mod.used_by(b, {**self.macros, **self.pending_macros})

        def done(dlg, res):
            try:
                path = dlg.save_finish(res).get_path()
            except GLib.Error:
                return
            profile.save(path, g.bytes(), b.bytes(), self.firmware, macros)
            self.toast(_("Profile exported"))
        self._file_dialog(_("Export profile"), True).save(self, None, done)

    def on_import(self):
        def done(dlg, res):
            try:
                path = dlg.open_finish(res).get_path()
                g, b, macros = profile.load(path)
            except GLib.Error:
                return
            except (OSError, ValueError) as e:
                self.toast(str(e))
                return
            self.pending_macros = dict(macros)
            self._set_buttons_known(True)
            self._show(General(g), Buttons(b), from_device=False)
            self.toast(_("Profile loaded. Click Apply to save it to the mouse"))
        self._file_dialog(_("Import profile"), False).open(self, None, done)

    def on_restore(self):
        dlg = Adw.AlertDialog(heading=_("Restore original settings?"),
                              body=_("Saves to the mouse the settings it had the first time "
                                     "this program was opened."))
        dlg.add_response("cancel", _("Cancel"))
        dlg.add_response("restore", _("Restore"))
        dlg.set_response_appearance("restore", Adw.ResponseAppearance.DESTRUCTIVE)

        def response(_d, resp):
            if resp != "restore" or self.mouse is None:
                return
            try:
                g, b, macros = profile.load(profile.original_backup_path())
            except (OSError, ValueError) as e:
                self.toast(str(e))
                return
            self._write(g, b, macros, _("Original settings restored"))
        dlg.connect("response", response)
        dlg.present(self)

    def on_battery_warning(self, action, _param):
        on = not action.get_state().get_boolean()
        if not battery.set_service(on):
            self.toast(_("Couldn't change the battery service (systemctl --user)"))
            return
        action.set_state(GLib.Variant("b", on))
        self.toast(_("Warning on: you'll be notified at {low}% and {critical}%, even with the app closed").format(
            low=battery.LOW, critical=battery.CRITICAL) if on
            else _("Low battery warning turned off"))

    def on_factory(self):
        dlg = Adw.AlertDialog(heading=_("Restore factory defaults?"),
                              body=_("DPI 1000/2000/4000/8000/26000, 1000 Hz, colorful lighting, "
                                     "side buttons 1–8 as the number keys and the buttons "
                                     "behind the wheel as DPI +/−. Your button settings will "
                                     "be lost; export a profile first if you want to keep them."))
        dlg.add_response("cancel", _("Cancel"))
        dlg.add_response("restore", _("Restore"))
        dlg.set_response_appearance("restore", Adw.ResponseAppearance.DESTRUCTIVE)

        def response(_d, resp):
            if resp == "restore" and self.mouse is not None:
                self._write(factory.GENERAL, factory.BUTTONS, {},
                            _("Factory defaults restored"))
        dlg.connect("response", response)
        dlg.present(self)

    def on_language(self, action, param):
        code = param.get_string()
        if code == action.get_state().get_string():
            return
        action.set_state(param)
        i18n.save_language(code)
        i18n.setup(code)
        # rebuild the window in the new language
        app = self.get_application()
        self._on_close()
        new = Window(app)
        new.present()
        self.destroy()

    def on_about(self):
        about = Adw.AboutDialog(
            application_name="Redragon Aatrox Pro", application_icon=APP_ID,
            version=__version__, developer_name="rhayannss",
            website="https://github.com/rhayannss/redragon-m811-linux",
            issue_url="https://github.com/rhayannss/redragon-m811-linux/issues",
            license_type=Gtk.License.GPL_3_0,
            comments=_("Native configurator for the Redragon Aatrox Pro (M811RGB-PRO, 258a:002e) mouse. "
                       "Independent project, not affiliated with Redragon."))
        # translator-credits: name of the translator, in the language's .po
        credits = _("translator-credits")
        if credits != "translator-credits":
            about.set_translator_credits(credits)
        about.present(self)


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)

    def do_activate(self):
        win = self.get_active_window() or Window(self)
        win.present()


def main():
    i18n.setup()
    return App().run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
