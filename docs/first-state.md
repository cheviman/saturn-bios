# What a program finds when it starts

Measured on 29-12-2026 with a disc of our own (`tests/state.py`, `tests/state_program.c`): the registers are kept by the last
code of its IP.BIN, before anything else of the disc runs, and the rest is read by its first program. It ran in
chevoz (the headless of Janus 0.1.0) on this ROM and, as black boxes, on two console BIOSes, 1.00 (U+E) and 1.01a.
**The two console BIOSes gave the same answers, all 517.** So what is below is the console's behaviour and not a version's.
//? In one emulator; no console has run the disc, and the Japanese BIOSes haven't been asked.

Of work RAM only kinds are read (0, a pointer to ROM, a pointer to work RAM, another number) and of the memories how many
longs aren't 0: the console's BIOS leaves code of its own there, and none of it is to be seen
([`cleanroom.md`](cleanroom.md)).

The ROM differed in 140 of the 517. 80 were brought to the console's; 60 stay, for the reasons below.

## What was changed in the ROM

| What | It had | The console, and now the ROM | Why it matters |
|---|---|---|---|
| SCU interrupt priorities | each external source at its own level of table 2.1, IMS bit 14 never held back | sources 0 to 8 at their level, holding back from their level down; every other one at level 7, all of them held back together | a cartridge's or a DMA's handler was interrupted by others the console keeps out |
| SCU ASR0, ASR1, AREF, RSEL | 0 | 1FF01FF0, 1FF01FF0, 1F, 1 | the timing a cartridge is read with |
| CD block's HIRQ | DRDY, CSCT and DCHG left set | clear | DCHG says the disc was changed |
| CD block's file scope | the root directory held | none held | the ROM now reads the directory from its sectors |
| The end of the reading | the program could start before the drive paused | PEND waited for | HIRQ moved under the program |
| R0 to R14, MACL and PR, both SH-2s | what the ROM last had in them | 0 | a program that trusts a 0 |
| The slave's SR | F0 | 0 | the slave takes interrupts from its entry |
| TIER, both SH-2s | 01 | 81, the input capture's interrupt on | one SH-2 calling the other |
| The master's DVCR | 0 | 1, the overflow's interrupt on | |
| VDP2's zoom of N0 and N1 | 0 | 1.0 | a program that never sets it has a picture on the console |
| VDP2's display, cycle patterns | off, 0 | on, no access | all its other registers, and VDP1's, are now written too: a console powers on with anything in them |
| The table of services, 06000200H to 06000387H | 0 where the ROM has no service | a pointer in each of the same places | one that is called and isn't here stops the ROM with its address on the serial port, where before it jumped to 0 |

The master's ICR is 8001 and the slave's 8000 on both: VECMD, set on the ROM the same day, is the console's.

## The slave's start

Measured with `tests/slave_program.c` (29-12-2026, chevoz, the console's BIOS 1.00 (U+E) as a black box): from the SMPC's SSHON to the
program's first instruction on the slave there are **2,808 cycles** with the console's BIOS. This ROM took 968, and now takes 2,792.

It matters because a call to the slave (its input capture) that comes before that waits, and is taken at its entry; one that comes
while the program's own start clears the timer's flags is lost. One of the ports made with Janus calls its slave 1,100 to 1,400 cycles after SSHON, so on
this ROM it was lost, and the game stayed black at START GAME. //? The figure is one emulator's; no console has been asked.

Two more faults of the slave's start were found with it: its first push went over the first long of the program's stack, and the
first four vectors of the work RAM's tables, the resets', had a handler where a PC and a stack go.

## What still differs

| What | The ROM | The console | Why it stays |
|---|---|---|---|
| Vectors and services | pointers to the ROM | most to work RAM | the console copies its handlers there; ours run where they are |
| Longs of the services' area that aren't pointers (06000200H to 0600020CH, 0600021CH to 06000228H, 06000240H, 06000290H, 06000388H on) | 0 | a number | //? what they are isn't known, and their values weren't read. A game that needs one will say so (plan, step 2) |
| SMPC's SR, SF and OREG31 | 00, 00, 00 | C0, 10, 10 | an INTBACK was its last command; the ROM makes none until it has a menu that reads the pad (plan, step 5) |
| VDP2: 010, 020, 030, 040, 042, 0AE, 0E0, 0F8, 110, 114 to 118 | 0 (010: no access) | the picture it leaves on | ours is step 4's |
| Work RAM below 06002000H, VDP1 and VDP2 VRAM, color RAM, sound RAM | almost all 0 | its picture, sounds and tables | what each one's own work left |
| FTCSR, the SCU's IST | they move | 0E; it moves | time: how long the timer and the beam have run |

## Asked apart

- **A folder as the root's first entry**: the console's BIOS (1.01a) doesn't start the disc. This ROM goes on to the first
  entry that is a file: it starts what the console starts, and that too.
- **An input capture interrupt nobody has taken** (SR at 0, ICIE set, the master's FTI pulsed): the program doesn't go on, on
  this ROM or on the console's BIOS alike. Nothing was changed.
- **59 of the SDK's samples, frame by frame** (30-12-2026, chevoz of Janus 0.1.0): on this ROM and on the console's BIOS, from the
  program's first frame, which is around frame 720 here and 847 on the console's, 44 show the same pictures in every frame compared. 12 of the 3D demo's draw as fast as they can and differ in some,
  as they do on the console's BIOS alone with another CD drive. The three `editors` discs, which go at the screen's rate, show the same
  pictures in the same order, but one is held a frame longer here. It is when the program is entered, within the frame: with this
  ROM made to wait before it, at 7 of 12 waits every frame is the console's, and at the other 5 a picture is held longer, at one
  place or another. The disc's IP.BIN isn't why (#3): with the usual one it is the same.
