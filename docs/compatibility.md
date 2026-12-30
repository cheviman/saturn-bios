# Compatibility

How far each game gets with this ROM, by emulator. No game was tried on a console: we don't have the hardware to write the ROM to a chip.

| Word | What it means |
|---|---|
| **Complete** | played from the start to the end, with its saves, and nothing was wrong that isn't wrong on the console's own BIOS too |
| **In-game** | it gets to where you play |
| **Title** | it gets to its title or its demo; the game wasn't tried |
| **Starts** | the disc starts, and it doesn't get to its title |
| **No** | it stops before that. The note has what the screen says |
| - | not tried |

## Games

| Game | Code | Area | chevoz | Ymir | Mednafen | Yabause | ROM | Notes |
|---|---|---|---|---|---|---|---|---|
| Daytona USA | MK-81200 | America, Europe | In-game | In-game | Title | No | 0.1.0, saves 0.2.0 | its saves go both ways between this ROM and the console's BIOS (chevoz). Its music and a whole race weren't checked. Yabause doesn't find the disc, with the console's own BIOS either |
| Daytona USA | GS-9013 | Japan | - | - | In-game | - | 0.1.0 | it starts on a Japanese, an American and a European console |

The code and the area are the ones in the disc's header: DISC, in the menu, shows them.

## Adding one

`python tests/games.py <folder with the discs> --console us=<your console's BIOS>` runs every disc of a folder on this ROM and on the
console's, in chevoz, and writes a report with both pictures side by side. A person reads there how far each one got: the script doesn't put
the word. A game that goes wrong here and not on the console's BIOS goes to
[an issue](https://github.com/cheviman/saturn-bios/issues) too, and its number in the notes. No picture of a game goes in this repository.
