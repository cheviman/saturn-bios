"""
Name:         boot.py
Description:  The start: a disc made here boots on the ROM through its IP.BIN's program, and its own (boot_program.c)
              calls the services, takes SCU interrupts and reads its 450 KB back; the same with the IP.BIN code a real
              disc has. Controls: discs with one thing wrong stop with the reason on the SCI.
Version:      0.3.0
Created:      26-12-2026 (saturn-chevoz's tests/machine/bootrom.py, #335)
Modified:     30-12-2026 (0.3.0: every failure comes up, and its screen in the six languages)
Author:       Sebastian Toyos
"""

import re
import shutil
import struct
import subprocess
from pathlib import Path

import disc
from screen import BITMAP, texts, together
import letters

PATTERN_WORDS = 450 * 1024 // 4
PATTERN_STEP = 0x9E3779B1
CHECKS = ["start", "file", "the SCU's vectors taken", "IP.BIN at 06002000",
	"started by the IP.BIN's program", "clock mode and mask at start",
	"V-blank-in handler", "scu get", "cpu set on the slave's table", "slave at its entry, interrupts open",
	"the slave's start leaves the program's stack", "slave there after a second SSHON",
	"clock change", "V-blank-in after the clock change", "priorities as the console's", "registers kept over a handler",
	"a higher level comes in over a long handler", "a replaced table holds it back", "and lets it in again after",
	"a handler's own mask change stays"]
OVER_IP_AT = 0x06003000
# bios.h's FAIL_*, by its number: the back screen's colour and the words on the serial port, what the screen says happened
# and what to do, and what a disc has for it to come up.
FAILURES = {
	1: (0x801F, "no disc, or the CD block does not answer", "THE DISC CAN'T BE READ", "SEE THAT IT IS IN WITH ITS LABEL UP, AND THE LID CLOSED. IF IT IS DIRTY, CLEAN IT."),
	2: (0xFC1F, "the CD block rejected a command", "THE DRIVE STOPPED READING THE DISC", "TURN THE CONSOLE OFF AND ON. IF IT HAPPENS AGAIN, THE DISC IS INCOMPLETE OR DAMAGED."),
	3: (0x83FF, "the disc has no IP.BIN header", "THIS IS NOT A SATURN DISC", "PUT A SATURN GAME IN. IF YOU BURNED THIS ONE, IT CAME OUT WRONG: BURN IT AGAIN."),
	4: (0xFFE0, "no first file in the disc's root directory", "THERE IS NO GAME TO START ON THE DISC", "CLEAN IT AND TRY AGAIN. IF YOU BURNED IT, BURN IT AGAIN."),
	5: (0xFFFF, "the IP.BIN's 1st read address can't take the first file", "THE GAME DOESN'T FIT WHERE THE DISC SAYS IT GOES", "CLEAN IT AND TRY AGAIN. IF YOU BURNED IT, BURN IT AGAIN."),
	6: (0xFC00, "a CPU exception with no handler", "THE GAME STOPPED WITH AN ERROR", "TURN THE CONSOLE OFF AND ON. IF IT HAPPENS AGAIN, SEND US A PHOTO OF THIS SCREEN:"),
	7: (0x83E0, "a BIOS service this ROM does not have", "THE GAME ASKED FOR SOMETHING THIS BIOS DOESN'T HAVE YET", "SEND US A PHOTO OF THIS SCREEN AND THE GAME'S NAME:"),
	8: (0x81FF, "the IP.BIN is longer than its 16 sectors", "THE START OF THE DISC IS DAMAGED", "CLEAN IT AND TRY AGAIN. IF YOU BURNED IT, BURN IT AGAIN."),
	9: (0xC210, "sector 16 is not an ISO 9660 volume", "THE DISC'S FILES CAN'T BE FOUND", "CLEAN IT AND TRY AGAIN. IF YOU BURNED IT, BURN IT AGAIN."),
}
CUT = 480 * disc.SECTOR	# fits in the work RAM, and the disc ends before
PAST = 0x02000000	# a sector no disc has: its frame address has more bits than the drive's command
FRAMES_TO = {1: 1900}	# it waits 15 s for a sector before it gives the disc up (cdblock.c)
NOT_OF_DISC = (6, 7)	# the program had started: no way back to the menu, and where to write to us
WHERE = b"GITHUB.COM/CHEVIMAN/SATURN-BIOS"


def board(page):
	"""(the 320 by 224 dots boot.c's fail_show has to draw, where its panel begins and ends): the page laid out again here, from
	letters.py's letters."""
	drawn = [letters.letters(size) for size in range(len(letters.SIZES))]
	places, y = [], 0

	def steps(size, text):
		"""How far each letter's next one is: a voiced kana's two strokes are closer."""
		return [drawn[size][c][0] - (letters.line(size) // 8 if text[n + 1:n + 2] in (b"\xDE", b"\xDF") else 0) for n, c in enumerate(text)]

	for size, ink, text, under in page:
		if isinstance(text, tuple):
			x = 0
			for i, part in zip(ink, text):
				places.append((size, i, x, y, part))
				x += sum(steps(size, part))
			y += letters.line(size)
		else:
			line = b""
			for word in text.upper().split(b" "):
				longer = line + b" " + word if line else word
				if line and sum(steps(size, longer)) > 272:
					places.append((size, ink, 0, y, line))
					y, longer = y + letters.line(size), word
				line = longer
			places.append((size, ink, 0, y, line))
			y += letters.line(size)
		y += under
	high = y + 26
	top, dots, corner = (224 - high) // 2, bytearray(320 * 224), [5, 3, 2, 1, 1, 0, 0, 0]
	for row in range(high):
		out = corner[min(row, high - 1 - row)] if min(row, high - 1 - row) < 8 else 0
		dots[(top + row) * 320 + 12 + out:(top + row) * 320 + 308 - out] = b"\1" * (296 - 2 * out)
	for size, ink, x, y, text in places:
		for c, step in zip(text, steps(size, text)):
			rows = drawn[size][c][1]
			for j, row in enumerate(rows):
				for i, d in enumerate(row):
					if d:
						dots[(top + 12 + y + j) * 320 + 24 + x + i] = ink + d - 1
			x += step
	return bytes(dots), (top, top + high)


def cases(tools):
	"""(name, function that returns [(ok, what)])."""
	words = b"".join(struct.pack(">I", i * PATTERN_STEP & 0xFFFFFFFF) for i in range(PATTERN_WORDS))
	file = tools.program("boot_program.c").ljust(disc.PATTERN_AT - disc.PROGRAM_AT, b"\0") + words

	missing = tools.program("missing_program.c")

	# The same one read to 06003000H, over the rest of the IP.BIN, as Daytona USA's is: mov.l @(4,pc),r0; jmp @r0; nop; nop.
	over_ip = (b"\xD0\x01\x40\x2B\x00\x09\x00\x09" + struct.pack(">I", disc.PROGRAM_AT)).ljust(disc.PROGRAM_AT - OVER_IP_AT, b"\0") + file

	def runs(name, ip, file=file, rom=None):
		text, log = disc.boot(tools, disc.disc(tools.work / name, name, ip, file), "DONE", rom=rom)
		out = [(f"ok {check}\n" in text, check) for check in CHECKS]
		ended = text.endswith("DONE\n") and "FAIL" not in text
		return out + [(ended, "the program ran to its end" + ("" if ended else f"\n{text}\n{log[-1500:]}"))]

	def stops(name, why, ip, file=file, volume=True, frames=900, **how):
		line = f"saturn-bios: {why}"
		text, _ = disc.boot(tools, disc.disc(tools.work / name, name, ip, file, volume, **how), line, frames=frames)
		return [(text == line + "\n", f"stops: {why}" + ("" if text == line + "\n" else f", not {text!r}"))]

	def headless(why):
		"""The ROM with no menu: the failure's words on the serial port, and nothing on the screen but its colour."""
		folder = tools.work / f"headless-{why}"
		cue = disc.disc(folder, "wrong", **{"ip": tools.ip(), "file": b"\0" * 64, **wrong_discs()[why]})
		shutil.rmtree(folder / "dump", ignore_errors=True)
		words = f"saturn-bios: {FAILURES[why][1]}" + (": 06000238" if why == 7 else "")
		text, _ = disc.boot(tools, cue, "no line ends it", ["--dump", str(folder / "dump")], frames=FRAMES_TO.get(why, 600), rom=disc.headless_rom(tools))
		vram, registers = ((folder / "dump" / name).read_bytes() for name in ("vdp2-vram.bin", "vdp2-regs.bin"))
		colour = int.from_bytes(vram[:2], "big")
		return [(text == words + "\n", f"{why}, no menu: its words" + ("" if text == words + "\n" else f", not {text!r}")),
			(colour == FAILURES[why][0], f"{why}, no menu: its colour, {colour:04X}"),
			(registers[:2] == b"\x80\0" and registers[0x20:0x22] == b"\0\0" and not any(registers[0xF0:0xFE]), f"{why}, no menu: nothing over it")]

	def wrong_discs():
		return {1: dict(size=CUT), 2: dict(at=PAST), 3: dict(ip=tools.ip(ident=b"SEGA SEGAMEGACD ")), 4: dict(file=None), 5: dict(ip=tools.ip(start=0)),
			6: dict(ip=tools.ip(code=False)), 7: dict(file=missing), 8: dict(ip=tools.ip(size=0x8001)), 9: dict(volume=False)}

	def screens(why):
		"""That failure's screen in the six languages: its colour, and everything it says, in order and whole."""
		colour, detail, what, then = FAILURES[why]
		folder = tools.work / f"screen-{why}"
		cue = disc.disc(folder, "wrong", **{"ip": tools.ip(), "file": b"\0" * 64, **wrong_discs()[why]})
		rows = {row[0]: row for _, row in texts.rows()}
		version = re.search(r'BIOS_SIGNATURE\s+"([^"]+)"', (Path(__file__).resolve().parent.parent / "src" / "bios.h").read_text(encoding="ascii"))[1]

		def one(number):
			dump = folder / f"dump-{number}"
			shutil.rmtree(dump, ignore_errors=True)	# no other run's is read
			ran = subprocess.run([tools.headless, str(cue), str(FRAMES_TO.get(why, 760)), str(tools.rom), "--smem", f"0000000{number}", "--dump", str(dump), "--png", str(folder / f"{number}.png")], capture_output=True, text=True, errors="replace")
			if ran.returncode:
				return [(False, f"{why}, {number}: the emulator ended with {ran.returncode}: {ran.stderr[-300:]}")]
			vram, cram = ((dump / name).read_bytes() for name in ("vdp2-vram.bin", "cram.bin"))
			language = texts.LANGUAGES[number]

			def said(text):
				return texts.encoded(rows[text][number])
			button, _, does = said("START: MENU").partition(b":")
			small, large = letters.SMALL, letters.LARGE
			# (the letters' size, their ink, the text, the dots left under it); a tuple in place of the text goes on one line.
			page = [(large, 2, said(what), 6), (small, 5, said(then), 0 if why in NOT_OF_DISC else 9)]
			page += [(small, 2, WHERE, 9)] if why in NOT_OF_DISC else []
			page += [(small, 8, f"{version} - {why}".encode(), 0), (small, 8, said(detail), 9 if why not in NOT_OF_DISC else 0)]
			page += [(small, 8, b"06000238", 0)] if why == 7 else []
			page += [] if why in NOT_OF_DISC else [(large, (2, 5), (button, does), 0)]
			wanted, (top, below) = board(page)
			shown = b"".join(vram[BITMAP + y * 512:][:320] for y in range(224))
			wrong = sum(a != b for a, b in zip(shown, wanted))
			return [(wrong == 0, f"{why} in {language}: the screen, dot by dot" + (f", {wrong} differ" if wrong else "")),
				(top >= 8 and below <= 216, f"{why} in {language}: it fits, from {top} to {below}"),
				(int.from_bytes(vram[:2], "big") == colour, f"{why} in {language}: its colour"),
				(cram[(256 + 7) * 2:][:2] == (31 << 10 | 30 << 5 | 30).to_bytes(2, "big"), f"{why} in {language}: the letters are light")]
		return together([lambda n=n: one(n) for n in range(len(texts.LANGUAGES))])

	return [
		("boot", lambda: runs("boot", tools.ip())),
		("boot-real-ip", lambda: runs("boot-real-ip", tools.ip(blobs=True))),
		("boot-over-ip", lambda: runs("boot-over-ip", tools.ip(start=OVER_IP_AT), over_ip)),
		("no-header", lambda: stops("no-header", "the disc has no IP.BIN header", tools.ip(ident=b"SEGA SEGAMEGACD "))),
		("ip-size", lambda: stops("ip-size", "the IP.BIN is longer than its 16 sectors", tools.ip(size=0x8001))),
		("no-volume", lambda: stops("no-volume", "sector 16 is not an ISO 9660 volume", tools.ip(), volume=False)),
		("no-file", lambda: stops("no-file", "no first file in the disc's root directory", tools.ip(), file=None)),
		("bad-address", lambda: stops("bad-address", "the IP.BIN's 1st read address can't take the first file",
			tools.ip(start=0))),
		("bad-address-ip", lambda: stops("bad-address-ip", "the IP.BIN's 1st read address can't take the first file",
			tools.ip(start=0x06002E00))),
		("missing-service", lambda: stops("missing-service", "a BIOS service this ROM does not have: 06000238", tools.ip(),
			file=missing)),
		("no-ip-program", lambda: stops("no-ip-program", "a CPU exception with no handler", tools.ip(code=False))),
		("cut-disc", lambda: stops("cut-disc", FAILURES[1][1], tools.ip(), size=CUT, frames=FRAMES_TO[1])),
		("past-the-disc", lambda: stops("past-the-disc", FAILURES[2][1], tools.ip(), at=PAST)),
		("headless-boot", lambda: runs("headless-boot", tools.ip(), rom=disc.headless_rom(tools))),
		*((f"headless-{why}", lambda why=why: headless(why)) for why in FAILURES),
		*((f"failure-{why}", lambda why=why: screens(why)) for why in FAILURES),
	]
