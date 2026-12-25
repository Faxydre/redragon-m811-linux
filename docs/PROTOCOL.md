# Redragon Aatrox Pro (M811RGB-PRO) protocol (258a:002e / 258a:002f)

Found by recording the *feature reports* that the official Windows configurator
(`OemDrv.exe`, firmware `2911`, PAW3395 sensor) sends to the mouse while running in Wine.
Nothing here comes from the manufacturer's documentation.

## Transport

USB interface **1** of the receiver (interface 0 is just the mouse). On Linux, it is the
`/dev/hidrawN` whose folder in `/sys/class/hidraw/hidrawN/device/..` ends in `.1`.

| Report | Size | Use |
|---|---|---|
| `0x05` | 8 bytes | command: `05 <cmd> 00 00 00 00 00 00` |
| `0x08` | 520 bytes | data: reading and writing the blocks |

Reading a block: `SET_FEATURE 05 <cmd>` → wait ~40 ms → `GET_FEATURE 08`.
Writing: 520-byte `SET_FEATURE` `08 <cmd> 00 <size> 00 00 00 00 <data…>`, with zeros in the rest.
There is no checksum.

| Cmd | Reply | Content |
|---|---|---|
| `0x01` | report 05 | firmware version in ASCII in bytes 2–5 (`"2911"`) |
| `0x11` | report 08, 154 bytes | general settings (write with size `0x92`) |
| `0x12` | report 08, 88 bytes | button map (write with size `0x50`) |
| `0x30` | — | macro writing |
| `0x40` | report 05: `05 40 01` | restore factory defaults (the official software sends it and then writes the factory blocks) |
| `0x80` | report 05 | queried before reading/writing; answered `01 01` wirelessly |
| `0x21` / `0x22` | report 08 | **wireless**: general block / buttons (same content as `0x11` / `0x12`) |
| `0x90` | report 05 | connection and battery: `10 02` on the cable, `11 <level %>` wireless (e.g. `11 63` = 99%); queried every ~30 s |

**Wireless** (receiver `258a:002f`; on the cable it is `002e`) the official software reads and
writes the blocks with `0x21` (general) and `0x22` (buttons) instead of `0x11`/`0x12`; the
content is the same. Requesting `0x12` through the receiver fails with `EPIPE`. Macros use the
same `08 30` in both modes.

The official software's **Apply** button always does: read `0x11` → write `0x11` → write `0x12`.

## General block (`0x11`)

Offsets counted from the start of the report (byte 0 = `08`).

| Offset | Meaning | Confirmed |
|---|---|---|
| 10 | polling: `01` = 125, `02` = 250, `03` = 500, `04` = 1000 Hz (measured by counting motion reports: ~128/s and ~964/s) | yes |
| 11 | low nibble = number of DPI levels; high nibble = active level | yes |
| 13–28 | 8 DPI levels, 2 little-endian bytes each; **DPI = (value + 1) × 50** | yes (50 → `00 00`, 26000 → `07 02`) |
| 29–44 | always zero (probably Y-axis DPI, unused) | — |
| 45–68 | color of each DPI level, 8 × RGB | yes (matches the software's screen) |
| 69 | lighting effect: `01` Colorful Streaming, `02` Steady, `03` Breathing | yes |
| 70 | Streaming: brightness (high nibble) / speed (low nibble) | by analogy |
| 72 | Steady: brightness (high nibble, 0–4) / color index (low nibble) | yes |
| 76 | Breathing: brightness (high nibble) / speed (low nibble, 0–4) | yes |
| 77 | number of Breathing colors (`07`) | — |
| 78–98 | palette of 7 RGB colors | — |
| 152 | profile marker: `a5` in one profile, `03` in the other | yes, on two mice |

When a DPI level is disabled, the official software decreases the count in byte 11 and zeroes
the level's value.

## Button block (`0x12`)

20 entries of 4 bytes starting at offset 8. The order is **not** the Redragon numbering; the
mapping comes from the official software's `Cfg.ini` (`Kn_1=type,function,0,position`):

| Redragon no. | Position (1–20) | Where it is | Factory default |
|---|---|---|---|
| 1–8 | 9–16 | numbered side keys (4×2 grid) | keys "1"…"8" |
| 9 | 1 | left click | left click |
| 10 | 2 | right click | right click |
| 11 | 3 | wheel | middle click |
| 12 | 5 | side rocker, front | forward |
| 13 | 4 | side rocker, rear | back |
| 14 | 6 | behind the wheel, first | DPI+ |
| 15 | 7 | behind the wheel, second | DPI− |
| 16 | 8 | "Profile Button" under the mouse | profile switch |

| Type | Format | Example |
|---|---|---|
| `0x11` | mouse button (mask) | `11 01` left, `11 02` right, `11 04` middle, `11 08` back, `11 10` forward |
| `0x21` | key: `21 <modifiers> <HID usage> 00` | `21 00 4b 00` = Page Up |
| `0x22` | Windows multimedia (3-byte mask, Consumer Page) | `22 40` = Volume +. **Linux ignores it**: the descriptor declares these fields as constants (`81 03`) |
| `0x31` | Fire key: `31 01 <speed 3–255> <times 0–3>` (smaller = faster) | `31 01 32 03` = "Three click" |
| `0x41` | DPI: `41 01` +, `41 02` −, `41 00` loop | |
| `0x50` | `50 01` disabled, `50 02` lighting on/off, `50 06` profile switch | `50 06` is the default of the "Profile Button" under the mouse |
| `0x70` | macro: `70 <no.> <mode> <repeats>` | `70 01 01 01` |

Rule of the official software: at least one button must be "left click".

### Multimedia on Linux

Since the kernel discards the mouse's Consumer report, the app writes multimedia functions as a
**key** (`21 00 <code> 00`) with codes E8–FB of the keyboard page, which `hid-input` translates:
`E8` Play/Pause, `E9` Stop, `EA` Previous track, `EB` Next track, `ED` Volume +, `EE` Volume −,
`EF` Mute, `F0` Browser, `F1` Back, `F2` Forward, `F3` Stop, `F4` Search, `F9` Lock screen,
`FA` Refresh, `FB` Calculator.
Tested: `EE`/`ED` change the volume and `E8` pauses/resumes playback.

## Macro (`0x30`)

520-byte packet in report `0x08`, with no size byte in `[3]`:

```
08 30 02 00 00 00 00 00 <index> 00 <no. of events> <events…>
```

Each event has 3 bytes, `<command | delay bit 8> <delay, low 8 bits> <code>`:

| command | event | code |
|---|---|---|
| `0x50` | key down | keyboard HID usage |
| `0xD0` | key up | keyboard HID usage |
| `0x10` | mouse button down | mask (`01` left, `02` right, `04` middle, `08` back, `10` forward) |
| `0x90` | mouse button up | mask |

- The delay is the wait **after** the event, in ms (1 to 511). The official software uses the
  command's low bit as the 9th bit: `51 05` = 261 ms. A delay of `0` makes the mouse ignore the
  event.
- At most 168 events (the same limit as libratbag's Sinowealth driver).
- The official software writes the macro **before** the button block (`08 12`).
- Macros **can't be read back**; the app keeps a copy in
  `~/.local/state/redragon-m811/macros.json` and also includes them in exported profiles.

In the button block: `70 <index> <mode> <option>`.

| mode | behavior | option |
|---|---|---|
| `1` | runs N times | N (1–255) |
| `2` | repeats until another button is pressed | `0` |
| `4` | repeats while the button is held | `0` |

The app uses index = the button's memory position + 1 (counting from 0), so each button has its
own macro.
Captured from the official software: index 1, 26 events, button `70 01 01 01`.

## Factory defaults

Read after the official software's "restore defaults" (firmware 2911); they are in
`m811/factory.py`. DPI 1000/2000/4000/8000/26000 (level 1 active), colors red, blue, cyan,
magenta and yellow, 125 Hz (code 1), Colorful Streaming (brightness 4, speed 2).
Buttons 1–8 = keys `1`–`8`; 9–13 = left, right, middle, forward, back;
14/15 = `41 01` / `41 02` (**DPI + / DPI −**); memory position 8 = `50 06` (profile button,
under the mouse); positions 17–20 = `50 01`.

## Profiles (button underneath)

The "Profile Button" under the mouse is the 16th button (`K16` in `Cfg.ini`, memory position 8,
function `50 06`). The official software doesn't show it in the drawing. It toggles between
**two profiles** stored in the mouse, each with its own general block (DPI, colors, polling,
lighting) and button block.

Commands `0x11`/`0x12` (`0x21`/`0x22` wireless) read and write **the active profile**. Measured
on 2026-12-16, reading the general block every 0.7 s while the button was pressed: on each press
the blocks switch between the two profiles. Byte 152 of the general block alternates between
`0xa5` and `0x03`, also on a second mouse (measured on 2026-12-25), so the app uses it to show
Profile 1 or Profile 2. Byte 8 is not reliable: it was `0x64`/`0x00` on the first mouse and `0x64`
in both profiles on the second. The byte is part of the block that gets written, so the app keeps
the active profile's own value when writing. It is not known how to select a profile without
pressing the button.
