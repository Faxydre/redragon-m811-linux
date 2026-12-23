"""Translations.

The app's source text is in English. Each language is a gettext `.po` file in
m811/locale/<code>.po (e.g. pt_BR.po, es.po). The file is read directly, without
compiling, so to add a language just copy m811/locale/redragon-m811.pot to
<code>.po and translate it — see docs/TRANSLATING.md.

The language comes from the app settings (menu → Language) or, if "automatic",
from the system's LANGUAGE / LC_ALL / LC_MESSAGES / LANG variables.
"""
import ast
import json
import os

LOCALE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "locale")

_catalog = {}
current = "en"


# ------------------------------------------------------------------ .po reading
def _unquote(s):
    return ast.literal_eval(s) if s.startswith('"') else ""


def parse_po(path):
    """Reads a .po and returns {msgid: msgstr}. Skips empty entries and those marked 'fuzzy'.

    In the .po format, entries are separated by a blank line.
    """
    with open(path, encoding="utf-8") as f:
        blocks = f.read().replace("\r\n", "\n").split("\n\n")
    catalog = {}
    for block in blocks:
        fields, key, fuzzy = {}, None, False
        for line in block.splitlines():
            line = line.strip()
            if line.startswith("#,") and "fuzzy" in line:
                fuzzy = True
            elif line.startswith("#") or not line:
                continue
            elif line.startswith("msgid "):
                key = "msgid"
                fields[key] = _unquote(line[6:])
            elif line.startswith("msgstr "):
                key = "msgstr"
                fields[key] = _unquote(line[7:])
            elif line.startswith('"') and key:
                fields[key] += _unquote(line)
        if fields.get("msgid") and fields.get("msgstr") and not fuzzy:
            catalog[fields["msgid"]] = fields["msgstr"]
    return catalog


# ------------------------------------------------------------------ languages
def available():
    """Available language codes (includes 'en', the source text)."""
    langs = {"en"}
    if os.path.isdir(LOCALE_DIR):
        langs.update(f[:-3] for f in os.listdir(LOCALE_DIR) if f.endswith(".po"))
    return sorted(langs)


# name of each language written in that language (for the menu)
NATIVE_NAMES = {
    "en": "English", "pt_BR": "Português (Brasil)", "es": "Español", "fr": "Français",
    "de": "Deutsch", "it": "Italiano", "ru": "Русский", "zh_CN": "简体中文", "ja": "日本語",
}


def native_name(code):
    return NATIVE_NAMES.get(code, code)


def _system_languages():
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        val = os.environ.get(var)
        if val:
            for item in val.split(":"):
                item = item.split(".")[0].split("@")[0]
                if item and item not in ("C", "POSIX"):
                    yield item
            if var != "LANGUAGE":
                break


def match(code, langs=None):
    """Best available language for a code such as pt_BR, pt, es_MX."""
    langs = langs or available()
    if code in langs:
        return code
    base = code.split("_")[0]
    if base in langs:
        return base
    for lang in langs:
        if lang.split("_")[0] == base:
            return lang
    return None


def settings_path():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "redragon-m811", "settings.json")


def saved_language():
    try:
        with open(settings_path()) as f:
            return json.load(f).get("language", "auto")
    except (OSError, ValueError):
        return "auto"


def save_language(code):
    path = settings_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        with open(path) as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    data["language"] = code
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def setup(language=None):
    """Chooses and loads the language. language=None uses the saved one / the system's."""
    global _catalog, current
    choice = language or saved_language()
    candidates = [choice] if choice and choice != "auto" else list(_system_languages())
    lang = next((m for m in (match(c) for c in candidates) if m), "en")
    current = lang
    _catalog = {}
    if lang != "en":
        try:
            _catalog = parse_po(os.path.join(LOCALE_DIR, lang + ".po"))
        except OSError:
            _catalog = {}
    return lang


def _(text):
    return _catalog.get(text, text)


def N_(text):
    """Marks a text for translation without translating it now (fixed lists)."""
    return text
