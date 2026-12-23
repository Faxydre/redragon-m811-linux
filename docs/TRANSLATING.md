# How to translate

The app's text is written in English in the code and translated with **gettext `.po`** files,
one per language, in `m811/locale/`. The app reads the `.po` directly, without compiling
anything: once the file exists, the language appears in the **Language** menu.

By default the app uses the system language (`LANGUAGE`, `LC_ALL`, `LC_MESSAGES`, `LANG`).
If there is no translation for it, it tries the base language (e.g. `pt_PT` → `pt_BR`) and,
finally, English.

## Adding a language

You need the `gettext` package.

```sh
python3 tools/i18n.py new nl         # creates m811/locale/nl.po (use the language code: nl, pl, pt_PT, ko…)
```

Open `nl.po` in a text editor or in a program such as Poedit, GTranslator or Lokalize, and
fill in each `msgstr`:

```po
#: m811/gui.py:512
msgid "Apply"
msgstr "Toepassen"
```

Rules:

- Keep the markers in braces exactly the same (`{n}`, `{path}`, `{error}`…). They can move
  within the sentence.
- An empty `msgstr` stays in English. Entries marked `#, fuzzy` are ignored.
- `translator-credits`: put your name (shown in About).
- For the language name to look right in the menu, add it to `NATIVE_NAMES` in
  `m811/i18n.py`.
- Also translate `GenericName`, `Comment` and `Keywords` in
  `data/io.github.rhayannss.RedragonM811.desktop` (lines such as `Comment[nl]=…`).

To test: `make run` and choose the language in the menu, or `LANGUAGE=nl make run`.

Check and submit:

```sh
make i18n-check     # shows how much is translated and validates the file
make test           # includes a test that checks the {…} markers
```

## When the code changes

After adding or changing text in the code (always inside `_("…")`, or `N_("…")` in fixed
lists), update the template and all languages:

```sh
make i18n-update
```

This regenerates `m811/locale/redragon-m811.pot` and adds the new text to each `.po`, without
losing what is already translated.
