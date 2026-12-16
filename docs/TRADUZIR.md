# Como traduzir

O texto do app é escrito em inglês no código e traduzido com arquivos **gettext `.po`**,
um por idioma, em `m811/locale/`. O app lê o `.po` direto, sem compilar nada: basta o
arquivo existir para o idioma aparecer no menu **Idioma**.

Por padrão o app usa o idioma do sistema (`LANGUAGE`, `LC_ALL`, `LC_MESSAGES`, `LANG`).
Se não houver tradução para ele, tenta o idioma base (ex.: `pt_PT` → `pt_BR`) e, por fim,
usa inglês.

## Adicionar um idioma

Precisa do pacote `gettext`.

```sh
python3 tools/i18n.py new nl         # cria m811/locale/nl.po (use o código do idioma: nl, pl, pt_PT, ko…)
```

Abra o `nl.po` num editor de texto ou num programa como Poedit, GTranslator ou Lokalize, e
preencha cada `msgstr`:

```po
#: m811/gui.py:512
msgid "Apply"
msgstr "Toepassen"
```

Regras:

- Mantenha os marcadores entre chaves exatamente iguais (`{n}`, `{path}`, `{error}`…). Eles
  podem mudar de lugar na frase.
- Um `msgstr` vazio fica em inglês. Entradas marcadas `#, fuzzy` são ignoradas.
- `translator-credits`: coloque seu nome (aparece em Sobre).
- Para o nome do idioma aparecer bonito no menu, adicione-o em `NATIVE_NAMES` em
  `m811/i18n.py`.
- Traduza também `GenericName`, `Comment` e `Keywords` em
  `data/io.github.rhayannss.RedragonM811.desktop` (linhas como `Comment[nl]=…`).

Para testar: `make run` e escolha o idioma no menu, ou `LANGUAGE=nl make run`.

Verifique e envie:

```sh
make i18n-check     # mostra quanto está traduzido e valida o arquivo
make test           # inclui um teste que confere os marcadores {…}
```

## Quando o código muda

Depois de adicionar ou mudar textos no código (sempre dentro de `_("…")`, ou `N_("…")` em
listas fixas), atualize o modelo e todos os idiomas:

```sh
make i18n-update
```

Isso regenera `m811/locale/redragon-m811.pot` e acrescenta os textos novos em cada `.po`,
sem perder o que já foi traduzido.
