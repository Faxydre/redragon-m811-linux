# redragon-m811-linux

[![Testes](https://github.com/rhayannss/redragon-m811-linux/actions/workflows/testes.yml/badge.svg)](https://github.com/rhayannss/redragon-m811-linux/actions/workflows/testes.yml)

<table>
  <tr>
    <td><img src="docs/img/perf.png" alt="DPI e polling / DPI and polling rate"></td>
    <td><img src="docs/img/buttons.png" alt="Botões com o desenho do mouse / Buttons with the mouse drawing"></td>
  </tr>
  <tr>
    <td><img src="docs/img/botao.png" alt="Editar um botão / Editing a button"></td>
    <td><img src="docs/img/macro.png" alt="Editor de macro / Macro editor"></td>
  </tr>
</table>

## English

Native Linux configurator for the **Redragon Aatrox Pro (M811RGB-PRO)** mouse, also sold as
**M811 Aatrox Wireless** (USB `258a:002e` wired / `258a:002f` 2.4G receiver, Sinowealth chip).
No Wine, no Windows software. GTK4/libadwaita app plus a command line tool (`m811ctl`).

- DPI (1–5 levels, 50–26000) and level colors, polling rate (125–1000 Hz), lighting
- Button remapping with the Redragon numbering and a drawing of the mouse: mouse functions,
  DPI +/−/loop, keyboard keys with modifiers, multimedia keys (in a format Linux accepts),
  fire key and **macros** (recorder with editable delays)
- Works wired and wireless; shows the battery level and warns when it is low, even with the app
  closed
- Profiles (import/export), restore of the original and factory settings
- The **Profile Button** under the mouse toggles between two profiles stored in the mouse; the app
  reads and writes the active one
- Translated into English, Portuguese, Spanish, French, German, Italian, Russian, Chinese and
  Japanese ([how to add a language](docs/TRADUZIR.md))

```sh
git clone https://github.com/rhayannss/redragon-m811-linux
cd redragon-m811-linux
sudo make install        # needs Python 3, PyGObject, GTK 4, libadwaita >= 1.5
```

Then reconnect the receiver/cable and open **Redragon Aatrox Pro** from the app menu.

> **Not for the older wired M811** with a Holtek chip (`04d9:fc6d`): that one uses a different
> protocol (see [mouse_m908](https://github.com/dokutan/mouse_m908)). Check with `lsusb`.

Independent project, not affiliated with Redragon. The protocol was reverse engineered by
watching the official software; it is documented (in Portuguese) in
[docs/PROTOCOLO.md](docs/PROTOCOLO.md). License: GPL-3.0-or-later.

## Português

Configurador **nativo para Linux** do mouse **Redragon Aatrox Pro (M811RGB-PRO, também vendido como M811 Aatrox Wireless)**
(sem fio e com fio, USB `258a:002e` / `258a:002f`, chip Sinowealth). Funciona sem Wine e sem o
programa do Windows.

> **Atenção:** existe um M811 mais antigo, com fio, com chip Holtek (`04d9:fc6d`) e protocolo
> diferente; este app **não** é para ele. Confira com `lsusb`: o seu deve aparecer como `258a:…`.

Interface em GTK4/libadwaita e uma linha de comando (`m811ctl`).

> Projeto independente, sem vínculo com a Redragon. O protocolo foi descoberto
> observando o configurador oficial; veja [docs/PROTOCOLO.md](docs/PROTOCOLO.md).

## O que configura

- **DPI**: de 1 a 5 níveis, de 50 a 26000, e a cor de cada nível
- **Polling rate**
- **Iluminação**: Colorful Streaming, Steady e Breathing, com brilho, velocidade e cor
- **Botões** (numeração da Redragon, com ilustração do mouse): funções do mouse (inclusive DPI +/−/loop, clique triplo, liga/desliga a luz e
  desativar), Fire key (tiro rápido), teclas do teclado
  com Ctrl/Shift/Alt/Super e teclas multimídia (volume, play/pausa, faixas, navegador…)
- **Layout do teclado**: os nomes das teclas seguem o layout em uso (AZERTY, QWERTZ…), detectado
  sozinho
- **Macros**: grave teclas e cliques com o tempo entre eles, ajuste os atrasos e escolha se a
  macro roda N vezes, enquanto o botão estiver apertado ou até apertar outro botão
- **Sem fio e com cabo**: troca sozinho entre os dois e mostra a bateria no rodapé
- **Aviso de bateria baixa**: um serviço em segundo plano (`m811-battery`) manda uma
  notificação em 20% e em 10%, mesmo com o app fechado; liga/desliga no menu do app.
  O `make install` já o ativa; a opção do menu liga e desliga o serviço de verdade
  (`systemctl --user enable` / `disable` + `mask`)
- **Identificar botão**: aperte um botão do mouse e ele acende na tela
- **Perfis**: exportar e importar `.json`
- **Botão de perfil** (embaixo do mouse): alterna entre os **dois perfis** guardados no mouse, cada
  um com DPI, luz e botões próprios. O app lê e grava o perfil que estiver ativo; se a configuração
  parecer ter "sumido", aperte esse botão de novo
- **Padrão de fábrica**: menu → Restaurar padrão de fábrica (ou `m811ctl factory`)
- **Restaurar**: na primeira execução, o app guarda a configuração que o mouse tinha
  (`~/.local/state/redragon-m811/original.json`), e dá para voltar a ela pelo menu

- **Idiomas**: English, Português (Brasil), Español, Français, Deutsch, Italiano, Русский,
  简体中文 e 日本語. Por padrão segue o idioma do sistema; dá para trocar em menu → Idioma.
  Quer adicionar outro? Veja [docs/TRADUZIR.md](docs/TRADUZIR.md).

> As teclas multimídia gravadas pelo programa do Windows não funcionam no Linux (o próprio
> mouse as declara de um jeito que o kernel descarta). O app avisa e converte para um formato
> que funciona; veja [docs/PROTOCOLO.md](docs/PROTOCOLO.md#multimídia-no-linux).

## Instalação

Dependências: Python 3, PyGObject, GTK 4 e libadwaita ≥ 1.5.

| Distro | Pacotes |
|---|---|
| Arch / CachyOS | `python-gobject gtk4 libadwaita` |
| Fedora | `python3-gobject gtk4 libadwaita` |
| Debian / Ubuntu 24.04+ | `python3-gi gir1.2-gtk-4.0 gir1.2-adw-1` |

```sh
git clone https://github.com/rhayannss/redragon-m811-linux
cd redragon-m811-linux
sudo make install
```

Depois desconecte e reconecte o receptor (para a regra udev valer) e abra **Redragon Aatrox Pro** no menu.

Para desinstalar: `sudo make uninstall`.

No Arch existe também o `packaging/arch/PKGBUILD`.

Para testar sem instalar: `make run` (precisa da regra udev instalada ou de acesso ao `/dev/hidraw*`).

## Linha de comando

```sh
m811ctl info                       # mostra a configuração atual
m811ctl dpi 800 1600 3200          # 3 níveis de DPI
m811ctl polling 1000
m811ctl light steady --brightness 4 --color 2
m811ctl save meu-perfil.json
m811ctl load meu-perfil.json       # grava também as macros do perfil
m811ctl restore                    # volta a configuração original
```

Os nomes antigos em português (`luz`, `salvar`, `carregar`, `restaurar`, `--brilho`…)
continuam funcionando.

```sh
make test                          # testes
```

## Licença

GPL-3.0-or-later.
