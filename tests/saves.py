"""
Name:         saves.py
Description:  The menu's SAVES: the list of each memory, and to copy, move, delete and format, on memories this file makes and
              reads back whole. Each change also with the no, which must leave both as they were.
Version:      0.1.0
Created:      29-12-2026
Modified:     29-12-2026
Author:       Sebastian Toyos
"""

import struct

from backup import INTERNAL, Memory, data
from screen import COMES, Console, together

PLACES = {"int": 0x20180000, "backup-4m": 0x24000000, "backup-32m": 0x24000000}
FILES = [(b"SONIC R.01", b"GREEN HILL", 900, 0x11), (b"NIGHTS...", b"TWIN SEEDS", 40, 0x22), (b"PANZER", b"", 3000, 0x33)]
WHEN = 8 * 1461 * 1440 // 2 + 14 * 60 + 25	# 01-01-1996 14:25: sixteen years from 1980


def filled(kind, files):
	"""A memory with those, one behind another."""
	memory, at = Memory(kind), 2
	for name, comment, size, seed in files:
		n = max(1, (size + 30 + memory.block - 7) // (memory.block - 6))
		memory.save(name, list(range(at, at + n)), size, seed, comment, 1, WHEN)
		at += n
	return memory


def cases(tools):
	def has(screen, *texts):
		return [(t in screen.text, f"on the screen: {t}" + ("" if t in screen.text else f"\n{screen.text}")) for t in texts]

	class Run:
		def __init__(self, internal, cart=None, kind="backup-4m"):
			self.console = Console(tools, cart=kind if cart else "none")
			self.kinds = {"int": internal} | ({kind: cart} if cart else {})
			for name, memory in self.kinds.items():
				raw = bytes(b for x in memory.bytes for b in (0xFF, x))
				for at in range(0, len(raw), 0x8000):
					self.console.call("write_memory", address=f"{PLACES[name] + at:08X}", hex=raw[at:at + 0x8000].hex())

		def __enter__(self):
			self.console.choose("SAVES")
			return self

		def __exit__(self, *_):
			self.console.__exit__()

		def press(self, *names, frames=10):
			self.console.press(*names)
			self.console.run(frames)
			return self.console.screen()

		def holds(self, what, **wanted):
			"""Each memory's saves, by name, are those of `wanted`, whole."""
			out = []
			for name, (kind, memory) in zip(("console", "cartridge"), self.kinds.items()):
				raw = b"".join(self.console.memory(PLACES[kind] + at, 0x8000) for at in range(0, len(memory.bytes) * 2, 0x8000))[1::2]
				found = {}
				for b in range(2, memory.blocks):
					if not raw[b * memory.block] & 0x80:
						continue
					blocks, stream, i = [b], raw[b * memory.block + 4:(b + 1) * memory.block], 0
					while True:
						entry = struct.unpack_from(">H", stream, 30 + 2 * i)[0]
						if not entry:
							break
						blocks.append(entry)
						stream += raw[entry * memory.block + 4:(entry + 1) * memory.block]
						i += 1
					size = struct.unpack_from(">I", stream, 26)[0]
					found[stream[:11].rstrip(b"\0")] = (stream[12:22].rstrip(b"\0"), stream[11], struct.unpack_from(">I", stream, 22)[0], stream[32 + 2 * i:][:size])
				good = {n: (c, 1, WHEN, data(size, seed)) for n, c, size, seed in wanted[name]}
				out.append((found == good, f"{what}: the {name} has {sorted(found)}, not {sorted(good)}" + (", or not as they were" if set(found) == set(good) else "")))
			return out

	def lists():
		with Run(filled("int", FILES), filled("backup-4m", FILES[1:2])) as run:
			screen = run.press("down", "up")
			out = [(screen.title == "SAVES", "its title")] + has(screen, "SONIC R.01   GREEN HILL", "NIGHTS...    TWIN SEEDS", "PANZER", "01-01-1996  14:25", "900 BYTES", "FREE   438 OF  510")
			out.append((screen.styled("lit") == ["CONSOLE", "SONIC R.01   GREEN HILL           17"], f"lit: {screen.styled('lit')}"))
			out += has(run.press("down", "down"), "3000 BYTES")
			screen = run.press("right")
			out += has(screen, "NIGHTS...", "40 BYTES", "FREE  1021 OF 1022") + [("SONIC" not in screen.text, "the console's isn't in the cartridge's")]
			before = run.console.frames()
			run.console.run(60)
			out.append((run.console.frames() - before == 60, f"{run.console.frames() - before} of 60 frames shown"))
			run.press("b", frames=COMES)
			out += has(run.console.screen(), "CHOOSE")
			out.append((not any(run.console.memory(0x202402A0 - 0x2A0, 0x1000)) and not any(run.console.memory(0x20268000, 0x1000)), "what it used is at 0"))
			return out + run.holds("looked at", console=FILES, cartridge=FILES[1:2])

	def copies():
		with Run(filled("int", FILES), filled("backup-4m", [])) as run:
			out = has(run.press("a"), "COPY TO THE CARTRIDGE", "MOVE TO THE CARTRIDGE", "DELETE ALL OF THEM")
			run.press("b")
			out += run.holds("B", console=FILES, cartridge=[])
			out += has(run.press("a", "a", frames=30), "COPIED") + run.holds("copied", console=FILES, cartridge=FILES[:1])
			out += has(run.press("a", "a"), "IT IS THERE ALREADY")
			run.press("a", frames=30)
			out += run.holds("not written over", console=FILES, cartridge=FILES[:1])
			run.press("a", "a", "down", "a", frames=30)
			out += has(run.console.screen(), "COPIED") + run.holds("written over", console=FILES, cartridge=FILES[:1])
			run.press("down", "down", "a", "down", "a", frames=40)
			out += has(run.console.screen(), "MOVED") + run.holds("moved", console=FILES[:2], cartridge=[FILES[0], FILES[2]])
			run.press("right", "down")
			out += has(run.press("a"), "MOVE TO THE CONSOLE")
			run.press("down", "a", frames=40)
			return out + has(run.console.screen(), "MOVED") + run.holds("and back", console=FILES, cartridge=FILES[:1])

	def deletes():
		with Run(filled("int", FILES), filled("backup-4m", FILES)) as run:
			out = has(run.press("down", "a", "down", "down", "a"), "DELETE THIS SAVE?", "NO", "YES")
			run.press("a")
			out += run.holds("no", console=FILES, cartridge=FILES)
			run.press("a", "down", "down", "a", "down", "a", frames=30)
			out += has(run.console.screen(), "DELETED") + run.holds("yes", console=[FILES[0], FILES[2]], cartridge=FILES)
			out += has(run.press("right", "a", "down", "down", "down", "a"), "DELETE EVERY SAVE")
			run.press("b")
			out += run.holds("every one, B", console=[FILES[0], FILES[2]], cartridge=FILES)
			run.press("a", "down", "down", "down", "a", "down", "a", frames=200)
			return out + has(run.console.until("ALL DELETED"), "ALL DELETED", "NO SAVES") + run.holds("every one", console=[FILES[0], FILES[2]], cartridge=[])

	def formats():
		with Run(Memory("int", formatted=False)) as run:
			out = has(run.press(), "ISN'T FORMATTED", "A: FORMAT IT")
			run.press("a", "a")
			out.append((not any(run.console.memory(PLACES["int"], 0x80)[1::2]), "the no leaves it"))
			run.press("a", "down", "a", frames=60)
			out += has(run.console.until("FORMATTED"), "NO SAVES", "FREE   510 OF  510")
			out.append((run.console.memory(PLACES["int"], 0x10000)[1::2] == bytes(Memory("int").bytes), "as backup.py's formatted memory"))
			return out + has(run.press("right"), "NO MEMORY CARTRIDGE")

	def no_cart():
		with Run(filled("int", FILES)) as run:
			run.press("a")
			run.press("up", "up", "a", frames=20)		# from DELETE, which it starts on: copying can't be chosen
			out = run.holds("copied to nowhere", console=FILES)
			run.press("b")
			run.press("a", "a", "down", "a", frames=30)
			return out + run.holds("deleted", console=FILES[1:])

	def full():
		"""One that doesn't fit, and one of the same name that doesn't either: the old one stays."""
		big = (b"BIG", b"", 27000, 0x44)
		old = (b"BIG", b"", 100, 0x55)
		many = [(b"FILL%02d" % i, b"", 1000, i) for i in range(18)]
		with Run(filled("int", [old, *many]), filled("backup-4m", [big, *((b"M%03d" % i, b"", 1, i) for i in range(30))])) as run:
			run.press("right", "a", "a", frames=20)
			out = has(run.console.screen(), "ENOUGH SPACE")
			out += run.holds("no room", console=[old, *many], cartridge=[big, *((b"M%03d" % i, b"", 1, i) for i in range(30))])
			run.press(*["down"] * 20)
			return out + has(run.console.screen(), "M019", "M008") + [("M007" not in run.console.screen().text, "the list moves with the cursor")]

	def largest():
		"""A 32 Mbit cartridge, whose blocks are 1024 bytes."""
		with Run(filled("int", FILES[:1]), filled("backup-32m", FILES[2:]), "backup-32m") as run:
			run.press("a", "a", frames=60)
			out = has(run.console.until("COPIED"), "COPIED")
			run.press("right")
			out += has(run.console.until("PANZER"), "SONIC R.01", "PANZER")
			run.press("a", "a", frames=60)
			return out + has(run.console.until("COPIED"), "COPIED") + run.holds("both ways", console=[FILES[0], FILES[2]], cartridge=[FILES[0], FILES[2]])

	return [("saves-list", lists), ("saves-copy", copies), ("saves-delete", deletes), ("saves-small", lambda: together([formats, no_cart])), ("saves-full", full), ("saves-32m", largest)]
