"""
Name:         disc.py
Description:  What the tests share: the toolchain's calls, a disc made from nothing, and a run of it in chevoz's headless
              with the text its program sends on the SCI. From saturn-chevoz's tests/machine/bootrom.py (#335).
Version:      0.2.0
Created:      26-12-2026
Modified:     29-12-2026 (0.2.0: an IP.BIN with a program, and one with the blobs a real disc has)
Author:       Sebastian Toyos
"""

import struct
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
SECTOR = 2048
IP_BYTES = 16 * SECTOR
PROGRAM_AT = 0x06004000
PATTERN_AT = 0x06010000
FRAMES = 3000
GOOD_ID = b"SEGA SEGASATURN "
AREAS = b"JTUE"
LINKER = """OUTPUT_FORMAT("elf32-sh")
ENTRY(_main)
SECTIONS { . = 0x06004000; .text : { *(.text.startup .text.startup.*) *(.text .text.*) *(.rodata .rodata.*) }
	.data : { *(.data .data.*) *(.bss .bss.* COMMON) } /DISCARD/ : { *(.comment) *(.eh_frame) } }
"""


class Tools:
	"""The programs a test runs, and the two pieces of SH-2 code every disc takes."""

	def __init__(self, toolchain, headless, rom, work):
		self.bin, self.headless, self.rom, self.work = Path(toolchain) / "bin", str(headless), str(rom), Path(work)
		self.blobs = Path(toolchain) / "share" / "janus" / "ip" / "blobs"
		self.work.mkdir(parents=True, exist_ok=True)
		self.ip_end = self.ip_code("ip_program.S")

	def call(self, tool, *args):
		subprocess.run([str(self.bin / f"sh2eb-elf-{tool}"), *map(str, args)], check=True)

	def ip_code(self, source):
		"""Code of this folder for the IP.BIN's end: the bytes."""
		elf, out = (self.work / (Path(source).stem + s) for s in (".elf", ".code"))
		self.call("gcc", "-m2", "-mb", "-nostdlib", "-Wl,-Ttext=0,-e,0", HERE / source, "-o", elf)
		self.call("objcopy", "-O", "binary", "-j", ".text", elf, out)
		return out.read_bytes()

	def program(self, source):
		"""A program of this folder linked at PROGRAM_AT, its main first (.text.startup): the bytes."""
		script, elf, out = (self.work / (Path(source).stem + s) for s in (".ld", ".elf", ".code"))
		script.write_text(LINKER, encoding="ascii")
		self.call("gcc", "-m2", "-mb", "-Os", "-ffreestanding", "-nostdlib", "-fno-tree-loop-distribute-patterns",
			"-Wall", "-Wl,--no-warn-rwx-segments", "-I", HERE.parent / "src", "-T", script, HERE / source, "-lgcc", "-o",
			elf)
		self.call("objcopy", "-O", "binary", elf, out)
		code = out.read_bytes()
		assert len(code) <= PATTERN_AT - PROGRAM_AT
		return code

	def ip(self, code=True, blobs=False, size=IP_BYTES, start=PROGRAM_AT, ident=GOOD_ID, end=None):
		"""An IP.BIN. The security code's place is empty and each area code is a branch over itself; `blobs`: both, and
		the start-up code behind them, are the ones the toolchain puts on a disc (libyaul's, never in this repository).
		`end`: that code in place of the start-up code and ip_program.S. `code` False: nothing behind the header."""
		header = bytearray(256)
		header[:16] = ident
		header[0x10:0x20] = b"SEGA TP KAISHA-A"
		header[0x20:0x40] = b"T-000000  V1.00020261229CD-1/1  "
		header[0x40:0x50] = AREAS.ljust(16)
		header[0x50:0x60] = b"J".ljust(16)
		header[0x60:0xD0] = b"SATURN-BIOS TEST".ljust(112)
		struct.pack_into(">I", header, 0xE0, size)
		struct.pack_into(">I", header, 0xF0, start)
		if not code:
			return bytes(header)
		if blobs:
			names = ["sys_sec"] + [f"sys_are{chr(a).lower()}" for a in AREAS] + ([] if end else ["sys_init"])
			body = b"".join((self.blobs / f"{n}.bin").read_bytes() for n in names)
			body = body.ljust((len(body) + 3) & ~3, b"\0")
		else:
			body = bytes(0xD00) + (b"\xA0\x0E\x00\x09" + bytes(28)) * len(AREAS)	# bra to the next one; nop
		return bytes(header) + body + (end or self.ip_end)


def both(value, fmt):
	return struct.pack("<" + fmt, value) + struct.pack(">" + fmt, value)


def record(name, extent, size, flags):
	"""A directory record (ECMA-119 9.1), dated 1996-01-01."""
	length = 33 + len(name) + (1 - len(name) % 2)
	return (bytes([length, 0]) + both(extent, "I") + both(size, "I") + bytes([96, 1, 1, 0, 0, 0, 0, flags, 0, 0]) +
		both(1, "H") + bytes([len(name)]) + name).ljust(length, b"\0")


def disc(folder, name, ip, file, volume=True, before=True, at=None, size=None):
	"""A .cue and its 2048-byte .iso: the IP.BIN at sector 0, the volume descriptor at 16, the root at 18 with a folder
	AAA before the file, when there is one (`before` False: with no folder, as the console's BIOS takes the first entry).
	`at`, `size`: the sector and the bytes the directory says the file has, in place of its own."""
	root_at, sub_at, file_at = 18, 19, 20
	sectors = file_at + (len(file or b"") + SECTOR - 1) // SECTOR + 150
	image = bytearray(sectors * SECTOR)

	def put(sector, data):
		image[sector * SECTOR:sector * SECTOR + len(data)] = data

	assert len(ip) <= IP_BYTES
	put(0, ip)
	root = record(b"\0", root_at, SECTOR, 2) + record(b"\1", root_at, SECTOR, 2)
	if before:
		root += record(b"AAA", sub_at, SECTOR, 2)
	if file is not None:
		root += record(b"B.BIN;1", at or file_at, size or len(file), 0)
		put(file_at, file)
	put(root_at, root)
	put(sub_at, record(b"\0", sub_at, SECTOR, 2) + record(b"\1", root_at, SECTOR, 2))
	pvd = bytearray(SECTOR)
	pvd[:8] = b"\1CD001\1\0" if volume else b"\1CD002\1\0"
	pvd[80:88] = both(sectors, "I")
	pvd[120:124] = both(1, "H")
	pvd[124:128] = both(1, "H")
	pvd[128:132] = both(SECTOR, "H")
	pvd[156:190] = record(b"\0", root_at, SECTOR, 2)
	put(16, pvd)
	put(17, b"\xffCD001\1")
	folder.mkdir(parents=True, exist_ok=True)
	(folder / f"{name}.iso").write_bytes(image)
	cue = folder / f"{name}.cue"
	cue.write_text(f'FILE "{name}.iso" BINARY\n  TRACK 01 MODE1/2048\n    INDEX 01 00:00:00\n', encoding="ascii")
	return cue


def headless_rom(tools):
	"""The ROM with no menu that build.py writes beside the one under test."""
	rom = Path(tools.rom)
	rom = rom.with_name(rom.stem + "-headless.bin")
	if not rom.is_file():
		raise FileNotFoundError(f"{rom}: build.py writes it beside the other")
	return rom


def boot(tools, cue, last, extra=(), frames=FRAMES, rom=None):
	"""The run's SCI text and log: to the SCI's line `last`, or `frames` frames; `extra`: more options; `rom`: another
	than the tools'."""
	sci = cue.with_suffix(".sci")
	sci.unlink(missing_ok=True)
	r = subprocess.run([tools.headless, str(cue), str(frames), str(rom or tools.rom), "--sci-out", str(sci), "--sci-until", last,
		*extra], capture_output=True, text=True, errors="replace")
	# --sci-out has a line a character: the frame, the SH-2, its cycle and the byte in hex.
	rows = sci.read_text(encoding="ascii").split("\n") if sci.is_file() else []
	text = "".join(chr(int(row.split()[3], 16)) for row in rows if row.split()[1:2] == ["master"])
	return text, r.stdout + r.stderr
