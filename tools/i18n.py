#!/usr/bin/env python3
"""Ferramenta de tradução.

  tools/i18n.py extract     gera m811/locale/redragon-m811.pot com os textos do código
  tools/i18n.py update      extrai e atualiza todos os .po (mantém o que já foi traduzido)
  tools/i18n.py new <code>  cria m811/locale/<code>.po a partir do .pot (ex.: nl, pt_PT)
  tools/i18n.py check       mostra quanto de cada idioma está traduzido

Precisa do gettext (xgettext, msgmerge, msginit/msgfmt). Veja docs/TRADUZIR.md.
"""
import glob
import os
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


def check():
    for po in sorted(glob.glob(os.path.join(LOCALE, "*.po"))):
        r = subprocess.run(["msgfmt", "--check", "--statistics", "-o", os.devnull, po],
                           capture_output=True, text=True, env={**os.environ, "LC_ALL": "C"})
        print(f"{os.path.basename(po):10} {(r.stderr or r.stdout).strip().splitlines()[-1]}")
        if r.returncode:
            print(r.stderr)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "extract":
        extract()
    elif cmd == "update":
        update()
    elif cmd == "new" and len(sys.argv) == 3:
        new(sys.argv[2])
    elif cmd == "check":
        check()
    else:
        sys.exit(__doc__)
