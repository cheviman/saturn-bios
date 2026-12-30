"""
Name:         saves_safe.py
Description:  The menu's SAVES when something is wrong: two saves of one name, one that says it is longer than it is, one whose list
              is broken, a copy that comes out bad, and a write over another that fails. After each, both memories are compared
              whole, byte for byte, with what they must be: nothing is lost, and nothing but what was asked for changes.
Version:      0.1.0
Created:      29-12-2026
Modified:     29-12-2026
Author:       Sebastian Toyos
"""

import struct

from backup import Memory, SIZES
from saves import PLACES, WHEN, filled
from screen import Console

CART = "backup-4m"
A, B = (b"FIRST", b"ONE", 100, 1), (b"THIRD", b"LAST", 60, 3)
CHUNK = 0x8000


def takes(memory, size):
	"""The blocks a save of that many bytes takes there (backup.c's blocks_for)."""
	return max(1, (size + 30 + memory.block - 7) // (memory.block - 6))


def put(memory, first, name, comment, size, seed):
	memory.save(name, list(range(first, first + takes(memory, size))), size, seed, comment, 1, WHEN)
	return first + takes(memory, size)


class Bench:
	"""A console with both memories as given, in SAVES."""

	def __init__(self, tools, console, cart):
		self.console = Console(tools, cart=CART)
		self.places = [(PLACES["int"], console), (PLACES[CART], cart)]
		for place, memory in self.places:
			raw = bytes(b for x in memory.bytes for b in (0xFF, x))
			for at in range(0, len(raw), CHUNK):
				self.console.call("write_memory", address=f"{place + at:08X}", hex=raw[at:at + CHUNK].hex())
		self.console.choose("SAVES")

	def __enter__(self):
		return self

	def __exit__(self, *_):
		self.console.__exit__()

	def press(self, *names, frames=40):
		self.console.press(*names)
		self.console.run(frames)
		return self.console.screen()

	def are(self, what, console, cart):
		out = []
		for name, (place, _), want in zip(("console", "cartridge"), self.places, (console, cart)):
			got = b"".join(self.console.memory(place + at, CHUNK) for at in range(0, len(want.bytes) * 2, CHUNK))[1::2]
			wrong = [i for i, (a, b) in enumerate(zip(got, want.bytes)) if a != b]
			out.append((not wrong, f"{what}: the {name}'s memory: {len(wrong)} bytes aren't what they must be" + (f", from {wrong[0]:X}" if wrong else "")))
		return out


def says(screen, *texts):
	return [(t in screen.text, f"on the screen: {t}" + ("" if t in screen.text else f"\n{screen.text}")) for t in texts]


def cases(tools):
	def confirmed(bench, screen, question):
		"""The screen once that question, if it was asked, has had its yes."""
		return bench.press("down", "a") if question in screen.text else screen

	def exact():
		"""Copied, written over and deleted: the image the library must leave, and not a byte more."""
		internal, cart = filled("int", [A, B]), Memory(CART)
		put(cart, put(cart, 2, b"THIRD", b"OLDER", 1200, 9), b"OTHER", b"", 700, 8)
		with Bench(tools, internal, cart) as bench:
			out = says(bench.press("a", "a"), "COPIED")
			put(cart, 2 + takes(cart, 1200) + takes(cart, 700), *A)
			out += bench.are("copied", internal, cart)
			out += says(bench.press("down", "a", "a"), "THERE ALREADY")
			out += says(bench.press("down", "a"), "COPIED")
			put(cart, 2, *B)
			out += bench.are("written over", internal, cart)
			out += says(bench.press("a", "down", "down", "a", "down", "a"), "DELETED")
			internal.bytes[(2 + takes(internal, A[2])) * internal.block] &= 0x7F
			return out + bench.are("deleted", internal, cart)

	def twins():
		"""Two of one name, which the library can't tell: the second can't be acted on as if it were the first."""
		internal = Memory("int")
		at = put(internal, 2, *A)
		first = at
		at = put(internal, at, b"SAME", b"OLD", 80, 5)
		put(internal, at, b"SAME", b"NEW", 80, 6)
		cart = filled(CART, [])
		with Bench(tools, internal, cart) as bench:
			screen = bench.press("down", "down", "a", "down", "down", "a")
			out = says(confirmed(bench, screen, "DELETE THIS SAVE?"), "SAME NAME AS ONE ABOVE")
			out += bench.are("the second, deleted", internal, cart)
			out += says(bench.press("a", "a"), "SAME NAME AS ONE ABOVE") + bench.are("the second, copied", internal, cart)
			out += says(bench.press("up", "a", "down", "down", "a", "down", "a"), "DELETED")
			internal.bytes[first * internal.block] &= 0x7F
			return out + bench.are("the first, deleted", internal, cart)

	def twins_there():
		"""Two of that name in the memory it is copied to: writing over would leave one of them, and not be found behind it."""
		internal, cart = filled("int", [(b"SAME", b"MINE", 80, 4)]), Memory(CART)
		put(cart, put(cart, 2, b"SAME", b"OLD", 80, 5), b"SAME", b"NEW", 80, 6)
		with Bench(tools, internal, cart) as bench:
			return says(confirmed(bench, bench.press("a", "a"), "THERE ALREADY"), "THERE TWICE") + bench.are("copied on two", internal, cart)

	def damaged(kind):
		"""One that says 10000 bytes in 4 blocks, which the library reads as good, or whose list leaves the memory."""
		def run():
			internal, cart = filled("int", [(b"HURT", b"", 200, 5), B]), filled(CART, [(b"HURT", b"GOOD", 200, 9)])
			at = 2 * internal.block + 4 + (26 if kind == "short" else 32)
			value = struct.pack(">I", 10000) if kind == "short" else b"\x0F\xFF"
			internal.bytes[at:at + len(value)] = value
			with Bench(tools, internal, cart) as bench:
				screen = confirmed(bench, bench.press("a", "down", "a"), "THERE ALREADY")	# moved: the original would go too
				return says(screen, "DAMAGED") + bench.are(f"{kind}, moved", internal, cart)
		return run

	def damaged_there():
		"""The one it would be written over can't be read whole, so it couldn't be put back: it is left alone."""
		internal, cart = filled("int", [(b"HURT", b"GOOD", 200, 5)]), filled(CART, [(b"HURT", b"", 200, 9), B])
		struct.pack_into(">I", cart.bytes, 2 * cart.block + 4 + 26, 10000)
		with Bench(tools, internal, cart) as bench:
			screen = confirmed(bench, bench.press("a", "a"), "THERE ALREADY")
			return says(screen, "DELETE THE OLD ONE THERE FIRST") + bench.are("over a damaged one", internal, cart)

	def kept():
		"""Written over one of the same name, with no block free that isn't dirty: the library says there is room, deletes the
		old one and then finds none. The old one must be there again."""
		internal, cart = filled("int", [(b"GAME", b"NEW", 2000, 7)]), filled(CART, [(b"GAME", b"OLD", 100, 8), B])
		used = 2 + takes(cart, 100) + takes(cart, B[2])
		for block in range(used, cart.blocks):
			cart.bytes[block * cart.block + 3] = 1
		with Bench(tools, internal, cart) as bench:
			out = says(bench.press("a", "a"), "THERE ALREADY") + says(bench.press("down", "a"), "THE OLD ONE IS KEPT")
			out.append((not any(bench.console.memory(0x20268000, CHUNK * 2)), "what it kept meanwhile is at 0"))
			return out + bench.are("written over with no room", internal, cart)

	def bad_copy():
		"""A memory that loses a byte while it is written: what was read back isn't the same, so it doesn't stay, nor does a move
		delete the original."""
		big = (b"BIG", b"", 27000, 4)
		internal, cart = filled("int", [big]), filled(CART, [B])
		first = 2 + takes(cart, B[2])
		at = PLACES[CART] + (first * cart.block + 400) * 2
		with Bench(tools, internal, cart) as bench:
			bench.console.press("a", "down")
			bench.console.pad("a")
			for _ in range(120):
				bench.console.run(1)
				if bench.console.memory(at, 2)[1]:		# written: spoil it before it is read back
					bench.console.call("write_memory", address=f"{at:08X}", hex="FF00")
					break
			bench.console.pad()
			bench.console.run(120)
			out = says(bench.console.screen(), "COULDN'T BE COPIED")
			got = bench.console.memory(PLACES[CART] + first * cart.block * 2, 2)[1]
			out.append((not got & 0x80, "the bad copy isn't left as a save"))
			raw = bench.console.memory(PLACES["int"], 0x8000)[1::2] + bench.console.memory(PLACES["int"] + 0x8000, 0x8000)[1::2]
			return out + [(raw == bytes(internal.bytes), "and the original is as it was")]

	def named():
		"""While it asks, the save it is about is the only one on the screen; with all of them to go, none."""
		files = [(b"GAME%d" % i, b"NUMBER %d" % i, 40, i) for i in range(1, 15)]
		internal, cart = filled("int", files), filled(CART, [])
		out = []
		with Bench(tools, internal, cart) as bench:
			def shown(screen, *names):
				there = [f[0].decode() for f in files if f[0].decode() + " " in screen.text]
				return [(there == list(names), f"in the list: {there}, not {list(names)}")]

			out += shown(bench.press("down", "down", "a"), "GAME3")
			screen = bench.press("down", "down", "a")
			out += says(screen, "DELETE THIS SAVE?") + shown(screen, "GAME3")
			out.append((screen.styled("lit")[-1] == "NO", "the no is the one it starts on"))
			screen = bench.press("b")
			out += shown(screen, *(f[0].decode() for f in files[:12])) + [("GAME3" in " ".join(screen.styled("lit")), "and back, it is still the one chosen")]
			out += shown(bench.press("a", "down", "down", "down", "a"))
			bench.press("b")
			return out + bench.are("only asked", internal, cart)

	assert SIZES[CART] == (1024, 512)
	return [("saves-named", named), ("saves-exact", exact), ("saves-twins", twins), ("saves-twins-there", twins_there), ("saves-short", damaged("short")),
		("saves-broken", damaged("broken")), ("saves-damaged-there", damaged_there), ("saves-kept", kept), ("saves-bad-copy", bad_copy)]
