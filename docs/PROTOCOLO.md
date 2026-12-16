# Protocolo do Redragon Aatrox Pro (M811RGB-PRO) (258a:002e / 258a:002f)

Descoberto gravando os *feature reports* que o configurador oficial para Windows
(`OemDrv.exe`, firmware `2911`, sensor PAW3395) envia ao mouse rodando no Wine.
Nada aqui vem de documentação do fabricante.

## Transporte

Interface USB **1** do receptor (a interface 0 é só o mouse). No Linux, é o
`/dev/hidrawN` cuja pasta em `/sys/class/hidraw/hidrawN/device/..` termina em `.1`.

| Report | Tamanho | Uso |
|---|---|---|
| `0x05` | 8 bytes | comando: `05 <cmd> 00 00 00 00 00 00` |
| `0x08` | 520 bytes | dados: leitura e gravação dos blocos |

Leitura de um bloco: `SET_FEATURE 05 <cmd>` → espera ~40 ms → `GET_FEATURE 08`.
Gravação: `SET_FEATURE` de 520 bytes `08 <cmd> 00 <tamanho> 00 00 00 00 <dados…>`, com zeros no resto.
Não há checksum.

| Cmd | Resposta | Conteúdo |
|---|---|---|
| `0x01` | report 05 | versão do firmware em ASCII nos bytes 2–5 (`"2911"`) |
| `0x11` | report 08, 154 bytes | configuração geral (gravar com tamanho `0x92`) |
| `0x12` | report 08, 88 bytes | mapa de botões (gravar com tamanho `0x50`) |
| `0x30` | — | gravação de macro |
| `0x40` | report 05: `05 40 01` | restaurar padrão de fábrica (o programa oficial manda e em seguida grava os blocos de fábrica) |
| `0x80` | report 05 | consultado antes de ler/gravar; respondeu `01 01` sem fio |
| `0x21` / `0x22` | report 08 | **sem fio**: bloco geral / botões (mesmo conteúdo de `0x11` / `0x12`) |
| `0x90` | report 05 | conexão e bateria: `10 02` no cabo, `11 <nível %>` sem fio (ex.: `11 63` = 99 %); consultado a cada ~30 s |

**Sem fio** (receptor `258a:002f`; no cabo é `002e`) o programa oficial lê e grava os
blocos com `0x21` (geral) e `0x22` (botões) em vez de `0x11`/`0x12`; o conteúdo é o mesmo.
Pedir `0x12` pelo receptor falha com `EPIPE`. Macros usam o mesmo `08 30` nos dois modos.

O botão **Apply** do programa oficial faz sempre: ler `0x11` → gravar `0x11` → gravar `0x12`.

## Bloco geral (`0x11`)

Offsets contados a partir do início do report (byte 0 = `08`).

| Offset | Significado | Confirmado |
|---|---|---|
| 10 | polling: `01` = 125, `02` = 250, `03` = 500, `04` = 1000 Hz (medido contando os relatórios de movimento: ~128/s e ~964/s) | sim |
| 11 | nibble baixo = quantidade de níveis de DPI; nibble alto = nível ativo | sim |
| 13–28 | 8 níveis de DPI, 2 bytes little-endian cada; **DPI = (valor + 1) × 50** | sim (50 → `00 00`, 26000 → `07 02`) |
| 29–44 | sempre zero (provável DPI do eixo Y, não usado) | — |
| 45–68 | cor de cada nível de DPI, 8 × RGB | sim (bate com a tela do programa) |
| 69 | efeito de luz: `01` Colorful Streaming, `02` Steady, `03` Breathing | sim |
| 70 | Streaming: brilho (nibble alto) / velocidade (nibble baixo) | por analogia |
| 72 | Steady: brilho (nibble alto, 0–4) / índice da cor (nibble baixo) | sim |
| 76 | Breathing: brilho (nibble alto) / velocidade (nibble baixo, 0–4) | sim |
| 77 | quantidade de cores do Breathing (`07`) | — |
| 78–98 | paleta de 7 cores RGB | — |
| 152 | `a5`, constante | — |

Ao desativar um nível de DPI, o programa oficial diminui a quantidade no byte 11
e zera o valor do nível.

## Bloco de botões (`0x12`)

20 entradas de 4 bytes a partir do offset 8. A ordem **não** é a numeração da Redragon;
a correspondência vem do `Cfg.ini` do programa oficial (`Kn_1=tipo,função,0,posição`):

| Nº Redragon | Posição (1–20) | Onde fica | Padrão de fábrica |
|---|---|---|---|
| 1–8 | 9–16 | teclas laterais numeradas (grade 4×2) | teclas "1"…"8" |
| 9 | 1 | clique esquerdo | clique esquerdo |
| 10 | 2 | clique direito | clique direito |
| 11 | 3 | roda | clique do meio |
| 12 | 5 | basculante lateral, frente | avançar |
| 13 | 4 | basculante lateral, trás | voltar |
| 14 | 6 | atrás da roda, primeiro | DPI+ |
| 15 | 7 | atrás da roda, segundo | DPI− |
| 16 | 8 | sem botão físico conhecido | ciclo de DPI? |

| Tipo | Formato | Exemplo |
|---|---|---|
| `0x11` | botão do mouse (máscara) | `11 01` esquerdo, `11 02` direito, `11 04` meio, `11 08` voltar, `11 10` avançar |
| `0x21` | tecla: `21 <modificadores> <uso HID> 00` | `21 00 4b 00` = Page Up |
| `0x22` | multimídia do Windows (máscara de 3 bytes, Consumer Page) | `22 40` = Volume +. **O Linux ignora**: o descritor declara esses campos como constantes (`81 03`) |
| `0x31` | Fire key: `31 01 <velocidade 3–255> <vezes 0–3>` (menor = mais rápido) | `31 01 32 03` = "Three click" |
| `0x41` | DPI: `41 01` +, `41 02` −, `41 00` loop | |
| `0x50` | `50 01` desativado, `50 02` liga/desliga a luz, `50 06` troca de perfil | `50 06` é o padrão do botão "Profile Button" embaixo do mouse |
| `0x70` | macro: `70 <nº> <modo> <repetições>` | `70 01 01 01` |

Regra do programa oficial: pelo menos um botão precisa ser "clique esquerdo".

### Multimídia no Linux

Como o kernel descarta o report de Consumer do mouse, o app grava as funções
multimídia como **tecla** (`21 00 <código> 00`) com os códigos E8–FB da página de teclado,
que o `hid-input` traduz: `E8` Play/Pausa, `E9` Parar, `EA` Faixa anterior, `EB` Próxima,
`ED` Volume +, `EE` Volume −, `EF` Mudo, `F0` Navegador, `F1` Voltar, `F2` Avançar,
`F3` Parar, `F4` Pesquisar, `F9` Bloquear tela, `FA` Atualizar, `FB` Calculadora.
Testado: `EE`/`ED` mudam o volume e `E8` pausa/retoma a reprodução.

## Macro (`0x30`)

Pacote de 520 bytes no report `0x08`, sem byte de tamanho em `[3]`:

```
08 30 02 00 00 00 00 00 <índice> 00 <nº de eventos> <eventos…>
```

Cada evento tem 3 bytes, `<comando | bit 8 do atraso> <atraso, 8 bits baixos> <código>`:

| comando | evento | código |
|---|---|---|
| `0x50` | tecla apertada | uso HID do teclado |
| `0xD0` | tecla solta | uso HID do teclado |
| `0x10` | botão do mouse apertado | máscara (`01` esq., `02` dir., `04` meio, `08` voltar, `10` avançar) |
| `0x90` | botão do mouse solto | máscara |

- O atraso é a espera **depois** do evento, em ms (1 a 511). O programa oficial usa o bit
  baixo do comando como 9º bit: `51 05` = 261 ms. Atraso `0` faz o mouse ignorar o evento.
- No máximo 168 eventos (o mesmo limite do driver Sinowealth do libratbag).
- O programa oficial grava a macro **antes** do bloco de botões (`08 12`).
- As macros **não podem ser lidas de volta**; o app guarda uma cópia em
  `~/.local/state/redragon-m811/macros.json` e também as inclui nos perfis exportados.

No bloco de botões: `70 <índice> <modo> <opção>`.

| modo | comportamento | opção |
|---|---|---|
| `1` | executa N vezes | N (1–255) |
| `2` | repete até apertar outro botão | `0` |
| `4` | repete enquanto o botão estiver pressionado | `0` |

O app usa o índice = posição do botão na memória + 1, então cada botão tem sua macro.
Capturado do programa oficial: índice 1, 26 eventos, botão `70 01 01 01`.

## Padrão de fábrica

Lido depois do "restaurar padrão" do programa oficial (firmware 2911); está em
`m811/factory.py`. DPI 1000/2000/4000/8000/26000 (nível 1 ativo), cores vermelho, azul,
ciano, magenta e amarelo, 125 Hz (código 1), Colorful Streaming (brilho 4, velocidade 2).
Botões 1–8 = teclas `1`–`8`; 9–13 = esquerdo, direito, meio, avançar, voltar;
14/15 = `41 01` / `41 02` (**DPI + / DPI −**); posição 8 da memória = `50 06` (botão de perfil, embaixo do mouse);
posições 17–20 = `50 01`.

## Perfis (botão de baixo)

O botão "Profile Button" embaixo do mouse é o 16º botão (`K16` no `Cfg.ini`, posição 8 da memória,
função `50 06`). O programa oficial não o mostra no desenho. Ele alterna entre **dois perfis**
guardados no mouse, cada um com o seu bloco geral (DPI, cores, polling, luz) e de botões.

Os comandos `0x11`/`0x12` (`0x21`/`0x22` sem fio) leem e gravam **o perfil ativo**. Medido em
16/12/2026, lendo o bloco geral a cada 0,7 s enquanto o botão era apertado: a cada aperto os blocos
trocam entre os dois perfis. O byte 8 do bloco geral foi `0x64` num perfil e `0x00` no outro, e o
byte 152 foi `0xa5`/`0x03`, mas ainda não se sabe se isso indica o número do perfil. Também não se
sabe como escolher um perfil sem apertar o botão.
