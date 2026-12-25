"""m811ctl — command line of the Redragon Aatrox Pro (M811RGB-PRO) configurator."""
import argparse
import sys

from . import factory, i18n, layout, macro, profile
from .config import (LAYOUT, LED_MODES, LEVEL_MAX, PALETTE_NAMES, POLLING, SLOT_TO_NUMBER,
                     Buttons, General)
from .device import DeviceNotFound, Mouse
from .i18n import _

MODE_BY_NAME = {"streaming": 1, "steady": 2, "breathing": 3}


def _open(need_buttons=True):
    """Opens the mouse. If it doesn't send its buttons (wireless), the last saved copy is used."""
    m = Mouse()
    g0, b0 = m.read_general(), m.read_buttons_safe()
    if b0 is not None:
        profile.ensure_original_backup(g0, b0, m.firmware())
        profile.remember_buttons(b0)
    else:
        b0 = profile.remembered_buttons()
        if b0 is None and need_buttons:
            m.close()
            raise ValueError(_("Wireless: the mouse doesn't send its button settings. "
                               "Connect the cable once so the app can read them."))
    return m, General(g0), Buttons(b0) if b0 is not None else None


def cmd_info(args):
    m, g, b = _open(need_buttons=False)
    with m:
        print(_("Device: {path} (258a:{pid})  firmware {fw}").format(
            path=m.path, pid=f"{m.pid:04x}", fw=m.firmware()))
        wireless, level = m.battery()
    if wireless:
        print(_("Wireless, battery {n}%").format(n=level if level is not None else "?"))
    else:
        print(_("Wired"))
    if g.profile:
        print(_("Profile {n}").format(n=g.profile))
    print(_("Polling: {hz} Hz (code {code})").format(hz=g.polling_hz or "?",
                                                      code=g.polling_code))
    print("DPI:", "  ".join(f"[{i + 1}{'*' if i + 1 == g.dpi_active else ''}] {d}"
                            for i, d in enumerate(g.dpi_levels)))
    mode = _(LED_MODES[g.led_mode]) if g.led_mode in LED_MODES else f"? ({g.led_mode})"
    print(_("Lighting: {mode}").format(mode=mode))
    if b is None:
        print(_("Wireless: the mouse doesn't send its button settings. "
                "Connect the cable once so the app can read them."))
        return
    if m.wireless:
        print(_("(buttons: last settings seen; the mouse doesn't send them wirelessly)"))
    layout.refresh()
    print(_("Buttons (Redragon numbering):"))
    for num, slot, where in LAYOUT:
        print(f"  {num:2d} {_(where):<28} {b[slot].describe()}")
    extra = [i for i in range(len(b)) if i not in SLOT_TO_NUMBER]
    print(_("Other memory positions:"), ", ".join(f"{i + 1}={b[i].describe()}" for i in extra))


def cmd_save(args):
    m, g, b = _open()
    with m:
        # the mouse can't send macros back: they come from the app's local copy
        profile.save(args.file, g.bytes(), b.bytes(), m.firmware(),
                     macro.used_by(b, macro.load_store()))
    print(_("Profile saved to {path}").format(path=args.file))


def cmd_load(args):
    general, buttons, macros = profile.load(args.file)
    Buttons(buttons).validate()
    m, _g, _b = _open(need_buttons=False)
    with m:
        m.write_config(general, buttons, macros)
    if macros:
        macro.save_store({**macro.load_store(), **macros})
    profile.remember_buttons(buttons)
    print(_("Profile written to the mouse."))


def cmd_restore(args):
    args.file = profile.original_backup_path()
    cmd_load(args)


def cmd_factory(args):
    m, _g, _b = _open(need_buttons=False)
    with m:
        m.write_config(factory.GENERAL, factory.BUTTONS)
    profile.remember_buttons(factory.BUTTONS)
    print(_("Factory defaults restored"))


def _apply(m, g, b):
    # dpi/polling/light only touch the general block; the buttons don't need rewriting
    with m:
        m.write_config(g.bytes(), None)


def cmd_dpi(args):
    m, g, b = _open(need_buttons=False)
    g.dpi_levels = args.levels
    _apply(m, g, b)
    print("DPI:", g.dpi_levels)


def cmd_polling(args):
    m, g, b = _open(need_buttons=False)
    g.polling_hz = args.hz
    _apply(m, g, b)
    print(f"Polling: {args.hz} Hz")


def cmd_light(args):
    m, g, b = _open(need_buttons=False)
    mode = MODE_BY_NAME[args.mode]
    g.led_mode = mode
    if mode == 1:
        bri, spd = g.stream
        g.stream = (args.brightness if args.brightness is not None else bri,
                    args.speed if args.speed is not None else spd)
    elif mode == 2:
        bri, col = g.steady
        g.steady = (args.brightness if args.brightness is not None else bri,
                    args.color if args.color is not None else col)
    else:
        bri, spd = g.breathing
        g.breathing = (args.brightness if args.brightness is not None else bri,
                       args.speed if args.speed is not None else spd)
    _apply(m, g, b)
    print(_("Lighting updated."))


def main(argv=None):
    i18n.setup()
    p = argparse.ArgumentParser(prog="m811ctl",
                                description=_("Configures the Redragon Aatrox Pro (M811RGB-PRO, 258a:002e) mouse."))
    sub = p.add_subparsers(dest="cmd", required=True)
    # the old Portuguese names are still accepted as aliases
    sub.add_parser("info", help=_("show the current settings")).set_defaults(f=cmd_info)
    s = sub.add_parser("save", aliases=["salvar"],
                       help=_("save the mouse settings to a .json profile"))
    s.add_argument("file")
    s.set_defaults(f=cmd_save)
    s = sub.add_parser("load", aliases=["carregar"], help=_("write a .json profile to the mouse"))
    s.add_argument("file")
    s.set_defaults(f=cmd_load)
    sub.add_parser("restore", aliases=["restaurar"],
                   help=_("restore the settings saved on the first run")
                   ).set_defaults(f=cmd_restore)
    sub.add_parser("factory", aliases=["fabrica"], help=_("restore the factory defaults")
                   ).set_defaults(f=cmd_factory)
    s = sub.add_parser("dpi", help=_("set the DPI levels (1 to 5 values, 50–26000)"))
    s.add_argument("levels", type=int, nargs="+")
    s.set_defaults(f=cmd_dpi)
    s = sub.add_parser("polling", help=_("report rate"))
    s.add_argument("hz", type=int, choices=sorted(POLLING.values()))
    s.set_defaults(f=cmd_polling)
    s = sub.add_parser("light", aliases=["luz"], help=_("lighting mode"))
    s.add_argument("mode", choices=MODE_BY_NAME)
    s.add_argument("--brightness", "--brilho", type=int, choices=range(LEVEL_MAX + 1))
    s.add_argument("--speed", "--velocidade", type=int, choices=range(LEVEL_MAX + 1))
    s.add_argument("--color", "--cor", type=int, choices=range(len(PALETTE_NAMES)),
                   help="steady: " + ", ".join(f"{i}={_(n)}" for i, n in enumerate(PALETTE_NAMES)))
    s.set_defaults(f=cmd_light)
    args = p.parse_args(argv)
    try:
        args.f(args)
    except (DeviceNotFound, PermissionError, ValueError, OSError) as e:
        print(_("error: {error}").format(error=e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
