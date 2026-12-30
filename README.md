# saturn-bios: an open boot ROM for the Sega Saturn

The Saturn turns on, cubes rain past you, you look down, and there they are. Then your disc starts. Or you press START, and they are
a menu: your saves, your controllers, a music player, your settings. It is 512 KB, the size of the console's own BIOS, with none of Sega's code or
data in it, and it goes where that one goes.

| With a disc in | With none, or with START |
|---|---|
| ![Cubes fall over a ringed planet, and from above they say CHEVIMAN PORTS](docs/img/rain.gif) | ![Six cubes fall on the water and become the menu](docs/img/start.gif) |

[Download](https://github.com/cheviman/saturn-bios/releases) · [Try it in an emulator](#try-it-in-an-emulator) ·
[What starts on it](#what-starts-on-it) · [Build it](#build-it) · [Report a problem](https://github.com/cheviman/saturn-bios/issues)

> **It hasn't been tried on a real Saturn: we don't have the hardware to write it to a chip.** Everything here was seen in emulators:
> chevoz, Ymir, Mednafen and Yabause. If you change
> BIOS chips and want to be the first, [read this](#on-a-console) and tell us what you see.

## What it has

| | |
|---|---|
| ![The menu, with the controllers' cube raised](docs/img/en/menu.png) | ![The controllers' screen: a Saturn pad with the buttons that are down lit](docs/img/en/controllers.png) |
| **The menu.** Each cube is an option: it lights up, rises and comes to the screen. L and R throw them all up again. | **CONTROLLERS.** What is plugged in, in either port or on a multitap, with every button as you press it. |
| ![The music player: a blue and white disc turning over the water](docs/img/en/music.png) | ![The save manager, with the console's saves listed](docs/img/en/saves.png) |
| **MUSIC.** An audio CD, or a game's audio tracks. The disc lies down and turns while it plays. | **SAVES.** The console's memory and a cartridge's: copy, move, delete, format. It asks before anything is lost. |
| ![The disc's header, its areas and its tracks](docs/img/en/disc.png) | ![The language, the clock and what to do at power on](docs/img/en/settings.png) |
| **DISC.** What a disc says of itself: its header, its tracks, its files and its sectors, a byte at a time. | **SETTINGS.** The language, the clock, and what starts at power on: the cartridge, the disc or the menu. |

- **Discs of every region start.** The ROM looks at no area: Japanese, American and European discs, on any console.
- **Six languages**, the ones of the console's own BIOS.
- **Programs find what they expect**: the services in work RAM, the backup library, and the registers as the console leaves them,
  measured one by one ([what a program finds](docs/first-state.md)).
- **When a disc doesn't start, it says what to do**, in your language, and under it the reason for who made the disc, which the serial
  port has too. Each reason has its colour.

  ![This is not a Saturn disc: put a Saturn game in](docs/img/failure.png)

- **A cartridge with a program of its own starts first**, unless SETTINGS says otherwise. Holding C at power on starts it anyway.
  It was tried on an emulator, on RAM made to look like a cartridge, and not on a real one.

### In your language

| | | |
|---|---|---|
| ![English: the menu](docs/img/en/menu.png) | ![Deutsch: the menu](docs/img/de/menu.png) | ![Français: the menu](docs/img/fr/menu.png) |
| **English** | **Deutsch** | **Français** |
| ![Español: the menu](docs/img/es/menu.png) | ![Italiano: the menu](docs/img/it/menu.png) | ![日本語: the menu](docs/img/ja/menu.png) |
| **Español** | **Italiano** | **日本語** |

And every screen, in each one:

<details>
<summary><b>English</b></summary>

| | |
|---|---|
| ![English: menu](docs/img/en/menu.png) | ![English: controllers](docs/img/en/controllers.png) |
| ![English: controllers-3d](docs/img/en/controllers-3d.png) | ![English: music](docs/img/en/music.png) |
| ![English: saves](docs/img/en/saves.png) | ![English: disc](docs/img/en/disc.png) |
| ![English: settings](docs/img/en/settings.png) |  |

</details>

<details>
<summary><b>Deutsch</b></summary>

| | |
|---|---|
| ![Deutsch: menu](docs/img/de/menu.png) | ![Deutsch: controllers](docs/img/de/controllers.png) |
| ![Deutsch: controllers-3d](docs/img/de/controllers-3d.png) | ![Deutsch: music](docs/img/de/music.png) |
| ![Deutsch: saves](docs/img/de/saves.png) | ![Deutsch: disc](docs/img/de/disc.png) |
| ![Deutsch: settings](docs/img/de/settings.png) |  |

</details>

<details>
<summary><b>Français</b></summary>

| | |
|---|---|
| ![Français: menu](docs/img/fr/menu.png) | ![Français: controllers](docs/img/fr/controllers.png) |
| ![Français: controllers-3d](docs/img/fr/controllers-3d.png) | ![Français: music](docs/img/fr/music.png) |
| ![Français: saves](docs/img/fr/saves.png) | ![Français: disc](docs/img/fr/disc.png) |
| ![Français: settings](docs/img/fr/settings.png) |  |

</details>

<details>
<summary><b>Español</b></summary>

| | |
|---|---|
| ![Español: menu](docs/img/es/menu.png) | ![Español: controllers](docs/img/es/controllers.png) |
| ![Español: controllers-3d](docs/img/es/controllers-3d.png) | ![Español: music](docs/img/es/music.png) |
| ![Español: saves](docs/img/es/saves.png) | ![Español: disc](docs/img/es/disc.png) |
| ![Español: settings](docs/img/es/settings.png) |  |

</details>

<details>
<summary><b>Italiano</b></summary>

| | |
|---|---|
| ![Italiano: menu](docs/img/it/menu.png) | ![Italiano: controllers](docs/img/it/controllers.png) |
| ![Italiano: controllers-3d](docs/img/it/controllers-3d.png) | ![Italiano: music](docs/img/it/music.png) |
| ![Italiano: saves](docs/img/it/saves.png) | ![Italiano: disc](docs/img/it/disc.png) |
| ![Italiano: settings](docs/img/it/settings.png) |  |

</details>

<details>
<summary><b>日本語</b></summary>

| | |
|---|---|
| ![日本語: menu](docs/img/ja/menu.png) | ![日本語: controllers](docs/img/ja/controllers.png) |
| ![日本語: controllers-3d](docs/img/ja/controllers-3d.png) | ![日本語: music](docs/img/ja/music.png) |
| ![日本語: saves](docs/img/ja/saves.png) | ![日本語: disc](docs/img/ja/disc.png) |
| ![日本語: settings](docs/img/ja/settings.png) |  |

</details>

No one who speaks German, French, Italian or Japanese has read them
yet: if you do, [tell us what sounds wrong](https://github.com/cheviman/saturn-bios/issues). The words are all in
[`assets/texts.py`](assets/texts.py).

## The buttons

| Button | What it does |
|---|---|
| Left, right | choose a cube, a page or a track |
| Up, down | move in a list |
| A | enter |
| B | back (in CONTROLLERS, held for a second and a half) |
| START | at power on: the menu, in place of the disc |
| L, R | in the menu, throw the cubes up; in MUSIC, ten seconds back or on |
| C | on START's cube, the cartridge; in MUSIC, repeat |

## Try it in an emulator

Download `saturn-bios.bin` and give it to the emulator as its BIOS:

| Emulator | How |
|---|---|
| [chevoz](https://github.com/cheviman/saturn-chevoz) | give it the file as the BIOS. In a [Janus](https://github.com/cheviman/saturn-fullset) project, `default = <the file>` under `[bios]` in `emulator.ini` |
| Ymir | choose the file as the IPL ROM in its settings |
| Mednafen | `mednafen -force_module ss -ss.bios_sanity 0 -ss.bios_jp <the file> -ss.bios_na_eu <the file> <disc.cue>` |
| Yabause | choose the file as the BIOS in its settings |

There is a second ROM, `saturn-bios-headless.bin`, for automated tests and for who writes an emulator: no animation and no menu. It starts the
disc that is in, whatever SETTINGS says, and a failure is a plain colour on the screen and a line on the serial port. A program finds the same
state on both.

It has been tried on chevoz (the one in Janus 0.1.0), Ymir 0.4.4-dev, Mednafen 1.32.1 and Yabause 0.9.15. On Yabause the start, the menu
and a disc of ours were tried, and not yet the music, the saves and the settings. It didn't find Daytona USA's disc, with this ROM or with
the console's own.

## What starts on it

| Disc | What was seen, 29-12-2026 |
|---|---|
| Daytona USA (American) | it gets to a race on chevoz and Ymir, and to its demo on Mednafen |
| Daytona USA (Japanese) | it gets to a race on Mednafen, and starts there on a Japanese, an American and a European console |
| Discs made with [Janus](https://github.com/cheviman/saturn-fullset) | ports being made with it, Diablo, OutRunners, Sonic 2 and Sonic Rush among them. With `IP_CODE OWN` (in its repository, after 0.1.0) a disc carries none of Sega's start-up code, and starts here all the same |

[The compatibility list](docs/compatibility.md) has each game by emulator, and how far it gets. It is one commercial game, so there is a lot left to
find. Daytona's save goes from the console's own BIOS to this ROM and back; its music and a whole race weren't checked. One of
the ports goes black after its title on Ymir, and does so there with the console's own BIOS too. If a game doesn't start,
[open an issue](https://github.com/cheviman/saturn-bios/issues) with its name, its area and what the screen says.

## On a console

**We don't have the hardware to write it to a chip, and we haven't tried it on a Saturn.** Nobody has that we know of. The file is exactly
what a 512 KB boot ROM holds, and it needs nothing from an emulator, but on a console everything is still to be seen: if you try it, it is at
your own risk, so be ready to put the original chip back. The console's BIOS is in a chip that can't be written again: trying this one means changing the
chip, with a socket better than without.

What we'd like to know, in this order: whether there is a picture, whether the menu moves, whether a disc starts, and whether a save
made in a game is there in SAVES. The file to use is `saturn-bios.bin`.

## Build it

Python 3 and the SH-2 toolchain of [Janus](https://github.com/cheviman/saturn-fullset/releases), unpacked anywhere:

    python build.py --toolchain <Janus's folder>

or with `SATURN_TOOLCHAIN` naming the folder. It writes `build/saturn-bios.bin` and `build/saturn-bios-headless.bin`. The pictures are drawn by the build itself, so there
is nothing else to get.

### Test it

    python build.py --toolchain <Janus's folder> --test
    python tests/run.py --only "^boot"

The tests make their own discs, run them on the `chevoz_headless` that comes with Janus, and read what the programs say and what is on
the screen: 2,001 checks. No console BIOS is needed.

| | |
|---|---|
| `tests/games.py` | runs a folder of your discs on this ROM and on a BIOS of yours, and writes a report with both pictures side by side |
| `tests/state.py` | what the ROM leaves for a disc's first program, and with `--against <file>` how another ROM differs |
| `tests/make_disc.py` | writes a disc that turns the screen green, to try the ROM by hand |
| `tests/pictures.py` | takes this page's pictures again |

### Where things are

| Folder | What |
|---|---|
| `src/` | the ROM. `boot.c` starts the console and the disc, `services.c` has what programs call, `cdblock.c` the drive, `backup.c` the saves' library; `rain.c` is the start with a disc in; `letters.c` writes what a failure's screen says; `menu.c`, `disc.c`, `controllers.c`, `saves.c`, `music.c` and `settings.c` are what you see |
| `assets/` | the programs that draw the pictures and the letters, work out the menu cubes' fall and hold the words in each language |
| `tests/` | the checks |
| `docs/` | [the plan](docs/plan.md), [what a program finds](docs/first-state.md) and [the clean room's rules](docs/cleanroom.md) |

## Questions

**Does it have any of Sega's code?** No. It is written from the hardware's manuals, and from what discs of our own measure on the
console's BIOS from the outside. Nobody who writes here opens a console BIOS: [the rules](docs/cleanroom.md).

**Can I use it in place of a BIOS I don't have?** Yes, that is one of the reasons it exists.

**Will all my games start?** We don't know yet. See [the compatibility list](docs/compatibility.md). If a game goes wrong with this ROM and not with
the console's own BIOS, [that is what we want to hear about](https://github.com/cheviman/saturn-bios/issues).

**Are my saves still there if I change from another BIOS?** They should be: they are in the same memory, in the same format. It was seen with
Daytona USA, both ways, in chevoz. An emulator's save states are another thing: each one is for the BIOS it was made with.

**Does it work on a real Saturn?** We don't know: [we don't have the hardware to write it, and haven't tried it](#on-a-console).

## Where it comes from

It began as the small boot ROM [chevoz](https://github.com/cheviman/saturn-chevoz) uses for its checks, and is one of the projects of
[Janus](https://github.com/cheviman/saturn-fullset), an open SDK for the Saturn.

The cubes' idea came from massie's
[colliding cubes](https://massie0414.com/index.php/retro_game_production/segasaturn/19054/); the code and the pictures are this
project's. The music player's disc is in two halves as the Dreamcast's was, in the Saturn's blue. The 3D Control Pad was measured on
Evan Amos's photographs, which are in the public domain, and the small letters are libyaul's, by Israel Jacquez.

## Supporting it

It is free, and stays free. If you want to help bring the Saturn into the 21st century, there is
[Patreon](https://www.patreon.com/ChevimanPorts): entirely optional, and nothing is locked behind it.

## License

GPL v2 or later, as the emulator it comes from. See [`LICENSE`](LICENSE). The small letters are under MIT
([`LICENSES/libyaul-MIT.txt`](LICENSES/libyaul-MIT.txt)). Sega Saturn and the games named here belong to their owners; this project is not
Sega's and has nothing to do with it.
