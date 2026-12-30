"""
Name:         boot.py
Description:  The start: a disc made here boots on the ROM through its IP.BIN's program, and its own (boot_program.c)
              calls the services, takes SCU interrupts and reads its 450 KB back; the same with the IP.BIN code a real
              disc has. Controls: discs with one thing wrong stop with the reason on the SCI.
Version:      0.2.0
Created:      26-12-2026 (saturn-chevoz's tests/machine/bootrom.py, #335)
Modified:     29-12-2026
Author:       Sebastian Toyos
"""

import struct

import disc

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


def cases(tools):
	"""(name, function that returns [(ok, what)])."""
	words = b"".join(struct.pack(">I", i * PATTERN_STEP & 0xFFFFFFFF) for i in range(PATTERN_WORDS))
	file = tools.program("boot_program.c").ljust(disc.PATTERN_AT - disc.PROGRAM_AT, b"\0") + words

	missing = tools.program("missing_program.c")

	# The same one read to 06003000H, over the rest of the IP.BIN, as Daytona USA's is: mov.l @(4,pc),r0; jmp @r0; nop; nop.
	over_ip = (b"\xD0\x01\x40\x2B\x00\x09\x00\x09" + struct.pack(">I", disc.PROGRAM_AT)).ljust(disc.PROGRAM_AT - OVER_IP_AT, b"\0") + file

	def runs(name, ip, file=file):
		text, log = disc.boot(tools, disc.disc(tools.work / name, name, ip, file), "DONE")
		out = [(f"ok {check}\n" in text, check) for check in CHECKS]
		ended = text.endswith("DONE\n") and "FAIL" not in text
		return out + [(ended, "the program ran to its end" + ("" if ended else f"\n{text}\n{log[-1500:]}"))]

	def stops(name, why, ip, file=file, volume=True):
		line = f"saturn-bios: {why}"
		text, _ = disc.boot(tools, disc.disc(tools.work / name, name, ip, file, volume), line, frames=900)
		return [(text == line + "\n", f"stops: {why}" + ("" if text == line + "\n" else f", not {text!r}"))]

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
	]
