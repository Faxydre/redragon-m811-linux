# redragon-m811-linux

[![Tests](https://github.com/Faxydre/redragon-m811-linux/actions/workflows/tests.yml/badge.svg)](https://github.com/Faxydre/redragon-m811-linux/actions/workflows/tests.yml)

<table>
  <tr>
    <td><img src="docs/img/perf.png" alt="DPI and polling rate"></td>
    <td><img src="docs/img/buttons.png" alt="Buttons with the mouse drawing"></td>
  </tr>
  <tr>
    <td><img src="docs/img/button.png" alt="Editing a button"></td>
    <td><img src="docs/img/macro.png" alt="Macro editor"></td>
  </tr>
</table>

Native Linux configurator for the **Redragon Aatrox Pro (M811RGB-PRO)** mouse, also sold as
**M811 Aatrox Wireless** (USB `258a:002e` wired / `258a:002f` 2.4G receiver, Sinowealth chip).
No Wine, no Windows software. GTK4/libadwaita app plus a command line tool (`m811ctl`).

This is a fork of [rhayannss/redragon-m811-linux](https://github.com/rhayannss/redragon-m811-linux).

> **Not for the older wired M811** with a Holtek chip (`04d9:fc6d`): that one uses a different
> protocol (see [mouse_m908](https://github.com/dokutan/mouse_m908)). Check with `lsusb`: yours
> should show up as `258a:…`.

> Independent project, not affiliated with Redragon. The protocol was reverse engineered by
> watching the official software; see [docs/PROTOCOL.md](docs/PROTOCOL.md).

## What it configures

- **DPI**: 1 to 5 levels, from 50 to 26000, and the color of each level
- **Polling rate**: 125 to 1000 Hz
- **Lighting**: Colorful Streaming, Steady and Breathing, with brightness, speed and color
- **Buttons** (Redragon numbering, with a drawing of the mouse): mouse functions (including
  DPI +/−/loop, triple click, lighting on/off and disabled), Fire key (rapid fire), keyboard keys
  with Ctrl/Shift/Alt/Super and multimedia keys (volume, play/pause, tracks, browser…)
- **Keyboard layout**: key names follow the layout in use (AZERTY, QWERTZ…), detected
  automatically
- **Macros**: record keys and clicks with the time between them, adjust the delays and choose
  whether the macro runs N times, while the button is held or until another button is pressed
- **Wireless and wired**: switches between the two by itself and shows the battery in the footer
- **Low battery warning**: a background service (`m811-battery`) sends a notification at 20% and
  at 10%, even with the app closed. `make install` enables it; the option in the app menu really
  turns the service on and off (`systemctl --user enable` / `disable` + `mask`)
- **Identify a button**: press a button on the mouse and it lights up on the screen
- **Saved profiles**: keep as many as you like on the computer, each with a name and the icon of a
  game (found in Steam, Lutris and the application menu) or an image of yours, and apply them with
  one click. You can also export and import `.json` files
- **Profile button** (under the mouse): toggles between the **two profiles** stored in the mouse,
  each with its own DPI, lighting and buttons. The app shows which one is active, reads and
  writes that one, and follows the button while its window is in use. If you have unsaved changes
  they stay on screen, and Apply warns you before overwriting the other profile
- **Factory defaults**: menu → Restore factory defaults (or `m811ctl factory`)
- **Restore**: on the first run, the app saves the settings the mouse had
  (`~/.local/state/redragon-m811/original.json`), and you can go back to them from the menu
- **Languages**: English, Português (Brasil), Español, Français, Deutsch, Italiano, Русский,
  简体中文 and 日本語. The system language is used by default; change it in menu → Language.
  Want to add another? See [docs/TRANSLATING.md](docs/TRANSLATING.md)

> Multimedia keys saved by the Windows software don't work on Linux (the mouse itself declares
> them in a way the kernel discards). The app warns you and converts them to a format that works;
> see [docs/PROTOCOL.md](docs/PROTOCOL.md#multimedia-on-linux).

## Installation

Dependencies: Python 3, PyGObject with its cairo support (for the drawing of the mouse), GTK 4 and
libadwaita ≥ 1.5.

| Distro | Packages |
|---|---|
| Arch / CachyOS | `python-gobject gtk4 libadwaita` |
| Fedora | `python3-gobject gtk4 libadwaita` |
| Debian / Ubuntu 24.04+ | `python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-adw-1` |

```sh
git clone https://github.com/Faxydre/redragon-m811-linux
cd redragon-m811-linux
sudo make install
```

Then unplug and replug the receiver or cable (so the udev rule takes effect) and open
**Redragon Aatrox Pro** from the app menu.

To uninstall: `sudo make uninstall`.

For Arch there is also `packaging/arch/PKGBUILD`, which packages the original project.

To try it without installing: `make run` (needs the udev rule installed, or access to
`/dev/hidraw*`).

## Command line

```sh
m811ctl info                       # shows the current settings
m811ctl dpi 800 1600 3200          # 3 DPI levels
m811ctl polling 1000
m811ctl light steady --brightness 4 --color 2
m811ctl save my-profile.json       # includes the macros written by this app
m811ctl load my-profile.json       # also writes the macros in the profile
m811ctl restore                    # goes back to the original settings
```

The old Portuguese names (`luz`, `salvar`, `carregar`, `restaurar`, `--brilho`…) still work.

```sh
make test                          # tests
```

## License

GPL-3.0-or-later.
