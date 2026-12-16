"""m811ctl — linha de comando do configurador do Redragon M811 Aatrox."""
import argparse
import sys

from . import profile
from .config import (LAYOUT, SLOT_TO_NUMBER, Buttons, General, LED_MODES, LEVEL_MAX,
                     PALETTE_NAMES, POLLING)
from .device import DeviceNotFound, Mouse

MODE_BY_NAME = {"streaming": 1, "steady": 2, "breathing": 3}


def _open():
    m = Mouse()
    g0, b0 = m.read_general(), m.read_buttons()
    profile.ensure_original_backup(g0, b0, m.firmware())
    return m, General(g0), Buttons(b0)


def cmd_info(args):
    m, g, b = _open()
    with m:
        print(f"Dispositivo: {m.path} (258a:{m.pid:04x})  firmware {m.firmware()}")
    print(f"Polling: {g.polling_hz or '?'} Hz (código {g.polling_code})")
    print("DPI:", "  ".join(f"[{i + 1}{'*' if i + 1 == g.dpi_active else ''}] {d}"
                            for i, d in enumerate(g.dpi_levels)))
    mode = LED_MODES.get(g.led_mode, f"? ({g.led_mode})")
    print(f"Luz: {mode} | streaming brilho/vel {g.stream} | steady brilho/cor {g.steady}"
          f" | breathing brilho/vel {g.breathing}")
    print("Botões (numeração da Redragon):")
    for num, slot, where in LAYOUT:
        print(f"  {num:2d} {where:<28} {b[slot].describe()}")
    extra = [i for i in range(len(b)) if i not in SLOT_TO_NUMBER]
    print("Outras posições da memória:", ", ".join(f"{i + 1}={b[i].describe()}" for i in extra))


def cmd_save(args):
    m, g, b = _open()
    with m:
        profile.save(args.arquivo, g.bytes(), b.bytes(), m.firmware())
    print(f"Perfil salvo em {args.arquivo}")


def cmd_load(args):
    general, buttons = profile.load(args.arquivo)
    Buttons(buttons).validate()
    m, _, _ = _open()
    with m:
        m.write_config(general, buttons)
    print("Perfil gravado no mouse.")


def cmd_restore(args):
    args.arquivo = profile.original_backup_path()
    cmd_load(args)


def _apply(m, g, b):
    b.validate()
    with m:
        m.write_config(g.bytes(), b.bytes())


def cmd_dpi(args):
    m, g, b = _open()
    g.dpi_levels = args.niveis
    _apply(m, g, b)
    print("DPI:", g.dpi_levels)


def cmd_polling(args):
    m, g, b = _open()
    g.polling_hz = args.hz
    _apply(m, g, b)
    print(f"Polling: {args.hz} Hz")


def cmd_light(args):
    m, g, b = _open()
    mode = MODE_BY_NAME[args.modo]
    g.led_mode = mode
    if mode == 1:
        bri, spd = g.stream
        g.stream = (args.brilho if args.brilho is not None else bri,
                    args.velocidade if args.velocidade is not None else spd)
    elif mode == 2:
        bri, col = g.steady
        g.steady = (args.brilho if args.brilho is not None else bri,
                    args.cor if args.cor is not None else col)
    else:
        bri, spd = g.breathing
        g.breathing = (args.brilho if args.brilho is not None else bri,
                       args.velocidade if args.velocidade is not None else spd)
    _apply(m, g, b)
    print("Iluminação atualizada.")


def main(argv=None):
    p = argparse.ArgumentParser(prog="m811ctl",
                                description="Configura o mouse Redragon M811 Aatrox (258a:002e).")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("info", help="mostra a configuração atual").set_defaults(f=cmd_info)
    s = sub.add_parser("salvar", help="salva a configuração do mouse num perfil .json")
    s.add_argument("arquivo"); s.set_defaults(f=cmd_save)
    s = sub.add_parser("carregar", help="grava um perfil .json no mouse")
    s.add_argument("arquivo"); s.set_defaults(f=cmd_load)
    sub.add_parser("restaurar", help="volta a configuração salva na primeira execução"
                   ).set_defaults(f=cmd_restore)
    s = sub.add_parser("dpi", help="define os níveis de DPI (1 a 5 valores, 50–26000)")
    s.add_argument("niveis", type=int, nargs="+"); s.set_defaults(f=cmd_dpi)
    s = sub.add_parser("polling", help="taxa de atualização")
    s.add_argument("hz", type=int, choices=sorted(POLLING.values())); s.set_defaults(f=cmd_polling)
    s = sub.add_parser("luz", help="modo de iluminação")
    s.add_argument("modo", choices=MODE_BY_NAME)
    s.add_argument("--brilho", type=int, choices=range(LEVEL_MAX + 1))
    s.add_argument("--velocidade", type=int, choices=range(LEVEL_MAX + 1))
    s.add_argument("--cor", type=int, choices=range(len(PALETTE_NAMES)),
                   help="steady: " + ", ".join(f"{i}={n}" for i, n in enumerate(PALETTE_NAMES)))
    s.set_defaults(f=cmd_light)
    args = p.parse_args(argv)
    try:
        args.f(args)
    except (DeviceNotFound, PermissionError, ValueError, OSError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
