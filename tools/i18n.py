#!/usr/bin/env python3
"""Ferramenta de tradução.

  tools/i18n.py extract     gera m811/locale/redragon-m811.pot com os textos do código
  tools/i18n.py update      extrai e atualiza todos os .po (mantém o que já foi traduzido)
  tools/i18n.py new <code>  cria m811/locale/<code>.po a partir do .pot (ex.: nl, pt_PT)
  tools/i18n.py check       mostra quanto de cada idioma está traduzido
  tools/i18n.py check --strict
                            também falha se faltar tradução ou se um {campo} não bater
                            (usado nos testes automáticos do GitHub)

Precisa do gettext (xgettext, msgmerge, msginit/msgfmt). Veja docs/TRADUZIR.md.
"""
import glob
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCALE = os.path.join(ROOT, "m811", "locale")
POT = os.path.join(LOCALE, "redragon-m811.pot")


def extract():
    sources = sorted(os.path.relpath(p, ROOT) for p in glob.glob(os.path.join(ROOT, "m811", "*.py")))
    subprocess.run(["xgettext", "--language=Python", "--from-code=UTF-8", "--keyword=_",
                    "--keyword=N_", "--add-comments=TRANSLATORS:", "--sort-by-file",
                    "--package-name=redragon-m811-linux", "--msgid-bugs-address="
                    "https://github.com/rhayannss/redragon-m811-linux/issues",
                    "-o", POT, *sources], cwd=ROOT, check=True)
    print("gerado", os.path.relpath(POT, ROOT))


def update():
    extract()
    for po in sorted(glob.glob(os.path.join(LOCALE, "*.po"))):
        subprocess.run(["msgmerge", "--quiet", "--update", "--backup=none", "--no-fuzzy-matching",
                        po, POT], check=True)
        print("atualizado", os.path.relpath(po, ROOT))


def new(code):
    po = os.path.join(LOCALE, code + ".po")
    if os.path.exists(po):
        sys.exit(f"{po} já existe")
    subprocess.run(["msginit", "--no-translator", "--no-wrap", f"--locale={code}.UTF-8",
                    "-i", POT, "-o", po], check=True)
    print("criado", os.path.relpath(po, ROOT), "— agora é só preencher os msgstr")


IGNORE = {"translator-credits"}   # preenchido por quem traduz; pode ficar vazio


def _msgids(path):
    """msgids de um .po/.pot (sem o cabeçalho)."""
    sys.path.insert(0, ROOT)
    from m811.i18n import _unquote
    ids = []
    with open(path, encoding="utf-8") as f:
        for block in f.read().split("\n\n"):
            msgid, inside = None, False
            for line in block.splitlines():
                line = line.strip()
                if line.startswith("msgid "):
                    msgid, inside = _unquote(line[6:]), True
                elif line.startswith('"') and inside:
                    msgid += _unquote(line)
                elif line.startswith("msgstr"):
                    break
            if msgid:
                ids.append(msgid)
    return ids


def check(strict=False):
    sys.path.insert(0, ROOT)
    from m811.i18n import parse_po
    fields = re.compile(r"{[a-z_]*}")
    wanted = [m for m in _msgids(POT) if m not in IGNORE]
    errors = 0
    for po in sorted(glob.glob(os.path.join(LOCALE, "*.po"))):
        name = os.path.basename(po)
        r = subprocess.run(["msgfmt", "--check", "--statistics", "-o", os.devnull, po],
                           capture_output=True, text=True, env={**os.environ, "LC_ALL": "C"})
        print(f"{name:10} {(r.stderr or r.stdout).strip().splitlines()[-1]}")
        if r.returncode:
            print(r.stderr)
            errors += 1
        if not strict:
            continue
        catalog = parse_po(po)
        for msgid in wanted:
            if msgid not in catalog:
                print(f"  {name}: sem tradução: {msgid!r}")
                errors += 1
            elif sorted(fields.findall(msgid)) != sorted(fields.findall(catalog[msgid])):
                print(f"  {name}: campos diferentes em {msgid!r} -> {catalog[msgid]!r}")
                errors += 1
    if errors:
        sys.exit(f"{errors} problema(s) nas traduções")
    print("OK")

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "extract":
        extract()
    elif cmd == "update":
        update()
    elif cmd == "new" and len(sys.argv) == 3:
        new(sys.argv[2])
    elif cmd == "check":
        check(strict="--strict" in sys.argv)
    else:
        sys.exit(__doc__)
