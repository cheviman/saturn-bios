# The plan

What is pending is in the [issues](https://github.com/cheviman/saturn-bios/issues): the specification of what the console's BIOS does
for a program (#1), the ROM (#2), the SDK's own IP.BIN (#3), what commercial games use (#4) and the SAROO's firmware (#5). This is the
order, and what each step still lacks. The ROM's own issue (#2) is done: a console is what it hasn't been measured on.

## Done

| | Step | What says so |
|---|---|---|
| | **An SDK disc starts** through its IP.BIN, with the services and the backup library | `boot-*`, `backup-*`; the colour disc is green on Mednafen |
| 1 | **The state a program finds**, against the console's BIOS ([`first-state.md`](first-state.md)) | `state`, `slave`: the same as the console's, or written down with its reason |
| 4 | **The start and the menu are cubes**: at power on six fall on the water, and each is an option | `menu-cubes`, `menu-fall`, at 60 frames a second on chevoz. //? Not tried on a TV at 50 Hz |
| | **The start with a disc in** (#7): four cubes of each option fall with no floor in sight, for as long as the drive takes; then we look down, and on the floor they say CHEVIMAN PORTS | `menu-rain`, at 60 frames a second on chevoz, with nothing of it left to the program (`state`); seen whole on Mednafen, Ymir and Yabause too, and the disc after it. //? The VDP1's time for its 24 cubes, on a console |
| 5 | **SAVES and SETTINGS** | `saves-*`, `settings-*`. //? Turned off while a save is written over another, the old one is lost: the library can't change a name. What to do at power on is in SMEM1, under a mark of this ROM's: //? what the console's BIOS keeps in SMEM1 to SMEM3 isn't known |
| 5b | **DISC and CONTROLLERS**. The Saturn pad and the 3D Control Pad are drawn, the other nine kinds are in words | `menu-*` |
| 6 | **MUSIC**. The disc is as Sebas asked: the Dreamcast player's, in blue | `music-*`; played on Ymir and Mednafen too |
| | **What to do when a disc doesn't start** (#6): nine screens in the titles' letters, in the six languages | `failure-1` to `failure-9`, dot by dot, each brought up by a disc with that wrong with it |
| | **It builds on Linux, Windows and macOS, the same ROM byte for byte, and its tests pass on the three** (#2) | the `tests` workflow, on every change; on Windows they are run by hand |
| | **A ROM with no menu**, for automated tests: the disc starts by itself, and a failure is a colour and a line on the serial port | `headless-*`: a program finds the same state on both |
| | **Discs with none of Sega's pieces** (#3): the SDK's `IP_CODE OWN` makes them, and they start here | saturn-fullset's `docs/decisions.md`: 59 samples run on this ROM, and the console's BIOS refuses them |
| | **The six languages** ([`assets/texts.py`](../assets/texts.py)) | `texts`, `languages`. //? Left: someone who speaks German, French, Italian and Japanese to read them |

## Going

| | Step | Done when |
|---|---|---|
| 2 | **Commercial games.** `tests/games.py` runs them and writes the report. Daytona USA (American and Japanese) gets to a race: its first file goes to 06003000H, over the rest of the IP.BIN, and the ROM refused it until 29-12-2026. //? Its saves, its music and a whole race weren't checked. The ports made with Janus were run too, and one found the slave's start too fast ([`first-state.md`](first-state.md)) Its save (30-12-2026, the American disc on chevoz): the memory the game leaves at its first start is byte for byte the same on this ROM and on the console's BIOS 1.00 (U+E); DIFFICULTY saved at VERY HARD here is VERY HARD there, and VERY EASY saved there is VERY EASY here; with no save it is NORMAL | ten of them reach their title on chevoz and on Mednafen, or each has an issue that says what it lacks |
| 3 | **No disc, a wrong disc, the lid opened.** With no disc the menu comes up by itself; a wrong disc says what is wrong with it | the disc starts when it is put in later, and the lid opened stops what is being read |
| 7 | **Cartridges.** One with a program of its own starts, by the SAROO's firmware's layout (`cartridge`, on a RAM cartridge the test writes). //? How the console's BIOS enters one, and with what registers, is in no source here | each kind of cartridge at hand does what is written for it, and with no cartridge nothing changes |
| | **Other emulators.** chevoz, Mednafen 1.32.1, Yabause 0.9.15 and Ymir 0.4.4-dev (d82da404) start the disc and show the menu | the settings, the music and the saves are gone through on Yabause; Kronos and YabaSanshiro too |
| 8 | **A console** | the colour disc is green on a real Saturn, and then the slave's start is measured there |

## Open decisions

- **Regions.** The console refuses a disc of another area. This ROM looks at no area, so it starts them all: the American and the
  Japanese Daytona USA start on a Japanese, an American and a European console (Mednafen, 29-12-2026), where the console's BIOS says of
  the Japanese one, on an American console, that the disc is unsuitable.
- **License.** GPL v2 or later came with the code. Emulators under other licenses load the ROM as a file, which it doesn't stop;
  shipping it inside one is easier under MIT, the SDK's.

## Known

- **chevoz takes the SCU's vector even with ICR's VECMD at 0**, where the SH-2 takes the auto-vector (SH7604 hardware
  manual). The ROM didn't set it, every test passed on chevoz, and on Mednafen the first V-blank-in went to the wrong
  stub until the stack ran over the tables. So a pass on chevoz alone isn't enough for a change in the interrupts.
- **Yabause needs three things**: a drive that says it is ready with no disc in is believed only if it has a track list, the track list
  is read by words at 25898000H, and no command is written while the block works on the one before.
