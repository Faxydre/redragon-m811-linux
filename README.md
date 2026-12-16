# redragon-m811-linux

Configurador **nativo para Linux** do mouse **Redragon M811 Aatrox** (sem fio e com fio,
USB `258a:002e` / `258a:002f`). Funciona sem Wine e sem o programa do Windows.

Interface em GTK4/libadwaita e uma linha de comando (`m811ctl`).

> Projeto independente, sem vínculo com a Redragon. O protocolo foi descoberto
> observando o configurador oficial; veja [docs/PROTOCOLO.md](docs/PROTOCOLO.md).

## O que configura

- **DPI**: de 1 a 5 níveis, de 50 a 26000, e a cor de cada nível
- **Polling rate**
- **Iluminação**: Colorful Streaming, Steady e Breathing, com brilho, velocidade e cor
- **Botões** (numeração da Redragon, com ilustração do mouse): funções do mouse, teclas do teclado
  com Ctrl/Shift/Alt/Super e teclas multimídia (volume, play/pausa, faixas, navegador…)
- **Identificar botão**: aperte um botão do mouse e ele acende na tela
- **Perfis**: exportar e importar `.json`
- **Restaurar**: na primeira execução, o app guarda a configuração que o mouse tinha
  (`~/.local/state/redragon-m811/original.json`), e dá para voltar a ela pelo menu

Ainda não suportado: criar macros (o app preserva as que já estão no mouse).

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

Depois desconecte e reconecte o receptor (para a regra udev valer) e abra **Redragon M811** no menu.

Para desinstalar: `sudo make uninstall`.

No Arch existe também o `packaging/arch/PKGBUILD`.

Para testar sem instalar: `make run` (precisa da regra udev instalada ou de acesso ao `/dev/hidraw*`).

## Linha de comando

```sh
m811ctl info                       # mostra a configuração atual
m811ctl dpi 800 1600 3200          # 3 níveis de DPI
m811ctl polling 1000
m811ctl luz steady --brilho 4 --cor 2
m811ctl salvar meu-perfil.json
m811ctl carregar meu-perfil.json
m811ctl restaurar                  # volta a configuração original
```

## Licença

GPL-3.0-or-later.
