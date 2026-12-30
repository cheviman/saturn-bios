"""
Name:         screen.py
Description:  Drives the ROM's menu and reads what is on the screen: the characters and their styles, out of the VDP2's
              memory. A Console is one run in chevoz_headless --mcp, whose screens are read one after another; scripted() is a
              run with an --input file, for the controllers' fields the first one doesn't take.
Version:      0.1.0
Created:      29-12-2026
Modified:     29-12-2026
Author:       Sebastian Toyos
"""

import json
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "assets"))
import art
import pads
import texts

COLUMNS, ROWS, MAP_AT, MAP_SIDE = 40, 28, 0x4000, 64
MAP_BYTES = ROWS * MAP_SIDE * 2
CELL_EMPTY, CELL_FIRST, BAR_COLUMNS = 0x7F, 0x80, 8	# text.c's
CELL_CORNER, CELL_CODES, CELL_TITLES = 0x89, 0x10, 0x100	# a panel's, texts.py's characters and art.py's titles
STYLES = ["text", "dim", "title", "lit", "mark"]
PICTURE_X, PICTURE_Y = 32, 40	# text.c's: where a controller is drawn
VRAM, CRAM, BITMAP = 0x25E00000, 0x25F00000, 0x40000
PRESS = 3		# frames a press lasts, and the pause behind it
FALLING = 20		# START is held this long at power on, let go, and pressed again to skip the fall
MENU_AT = 40		# the menu is up by this frame
COMES = 40		# a cube has come to the screen, or gone back, and the screen that is up is still
OPTIONS = art.TITLES
TITLE_WIDTHS = [art.title(name)[0] for name in art.TITLES]	# in cells
FRAMES_AT = 0x202010F4	# menu.h's W->frames: the frames it has shown
DISC_READ = 900		# frames enough for the drive to start and the disc to be read


class Screen:
	def __init__(self, vram):
		self.cells = [struct.unpack_from(f">{COLUMNS}H", vram, y * MAP_SIDE * 2) for y in range(ROWS)]
		self.rows = ["".join(self.char(c & 0x3FF) for c in row) for row in self.cells]
		self.text = "\n".join(row.rstrip() for row in self.rows)
		# The title: the one whose first cell is at its place.
		self.title, cell = "", CELL_TITLES
		for name, width in zip(art.TITLES, TITLE_WIDTHS):
			self.title = name if self.cells[1][2] & 0x3FF == cell else self.title
			cell += width * 2

	@staticmethod
	def char(cell):
		if CELL_FIRST + 32 <= cell < CELL_FIRST + 127:
			return chr(cell - CELL_FIRST)
		if CELL_CODES <= cell < CELL_CODES + texts.CODES:
			return texts.NAMED.get(cell - CELL_CODES + texts.FIRST, "?")
		return " " if cell in (CELL_EMPTY, CELL_CORNER) or cell >= CELL_TITLES else "_" if CELL_FIRST <= cell <= CELL_FIRST + BAR_COLUMNS else "?"

	def styled(self, style, rows=None):
		"""The pieces of the screen in that style, in order, without the spaces around them."""
		number, out = STYLES.index(style), []
		for y in rows or range(ROWS):
			piece = ""
			for x in range(COLUMNS + 1):
				cell = self.cells[y][x] if x < COLUMNS else CELL_EMPTY
				if (cell & 0x3FF) != CELL_EMPTY and cell >> 12 == number and self.char(cell & 0x3FF) != "_":
					piece += self.char(cell & 0x3FF)
				elif piece:
					out += [piece.strip()] if piece.strip() else []
					piece = ""
		return out

	def named(self):
		"""The buttons that are lit where a controller with no picture has them in words."""
		return {name.lower() for name in self.styled("lit", range(9, 16))}

	def bar(self, x, y, cells=12):
		"""How many columns of dots of a bar are filled."""
		return sum((c & 0x3FF) - CELL_FIRST for c in self.cells[y][x:x + cells])


def drawn(rows, cram):
	first = 256 + art.BACK_COLOURS + pads.BUTTON
	lit = b"".join((r | g << 5 | b << 10).to_bytes(2, "big") for r, g, b in pads.PRESSED)
	return (b"".join(rows[y * 512 + PICTURE_X:][:pads.WIDTH] for y in range(pads.HEIGHT)),
		{name for i, name in enumerate(pads.BUTTONS) if cram[(first + i * pads.INKS) * 2:][:pads.INKS * 2] == lit})


class Console:
	"""A run that goes on as it is asked. `start`: START held from power on, so the menu comes up."""

	def __init__(self, tools, cue=None, start=True, cart=None):
		self.log = open(tools.work / f"mcp-{cue.stem if cue else 'none'}-{id(self)}.log", "w", encoding="utf-8")
		self.process = subprocess.Popen([tools.headless, "--mcp", "--bios", str(tools.rom), *(["--cart", cart] if cart else [])], stdin=subprocess.PIPE,
			stdout=subprocess.PIPE, stderr=self.log, text=True, encoding="utf-8")
		self.number = 0
		self.rpc("initialize", protocolVersion="2024-11-05", capabilities={}, clientInfo={"name": "saturn-bios", "version": "0"})
		self.call("load", **({"disc": str(cue)} if cue else {}))
		if start:
			self.pad("start")
			self.run(FALLING)
			self.pad()
			self.run(PRESS)
			self.press("start")
			self.run(MENU_AT - FALLING - 3 * PRESS)

	def __enter__(self):
		return self

	def __exit__(self, *_):
		self.process.kill()
		self.process.wait()
		self.log.close()

	def rpc(self, method, **params):
		self.number += 1
		self.process.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.number, "method": method, "params": params}) + "\n")
		self.process.stdin.flush()
		answer = json.loads(self.process.stdout.readline())
		if "error" in answer:
			raise RuntimeError(f"{method}: {answer['error']}")
		return answer["result"]

	def call(self, name, **arguments):
		result = self.rpc("tools/call", name=name, arguments=arguments)
		text = "".join(c.get("text", "") for c in result.get("content", []))
		if result.get("isError"):
			raise RuntimeError(f"{name}: {text}")
		return json.loads(text) if text else {}

	def run(self, frames):
		self.call("run", frames=frames)

	def pad(self, *pressed, port=1, kind="pad", **axes):
		self.call("input", port=port, kind=kind, pressed=list(pressed), **axes)

	def press(self, *names):
		for name in names:
			self.pad(name)
			self.run(PRESS)
			self.pad()
			self.run(PRESS)

	def choose(self, option):
		"""From START, the cube the menu comes up with."""
		self.press(*["right"] * OPTIONS.index(option), "a")
		self.run(3)
		for _ in range(DISC_READ // 10):	# it waits for the drive to have its disc
			if "THE DRIVE IS READING" not in self.screen().text:
				break
			self.run(10)
		self.run(COMES)

	def frames(self):
		return int.from_bytes(self.memory(FRAMES_AT, 4), "big")

	def memory(self, address, length):
		return bytes.fromhex(self.call("read_memory", address=f"{address:08X}", length=length)["hex"])

	def screen(self):
		return Screen(self.memory(0x25E00000 + MAP_AT, MAP_BYTES))

	def picture(self):
		"""(the dots where a controller is drawn, the buttons in the colours of one that is down) behind the characters."""
		return drawn(self.memory(VRAM + BITMAP + PICTURE_Y * 512, 512 * pads.HEIGHT), self.memory(CRAM, 1024))

	def until(self, text, frames=DISC_READ, every=20):
		"""The screen once it has that text, or after so many frames."""
		for _ in range(0, frames, every):
			if text in self.screen().text:
				break
			self.run(every)
		return self.screen()


def buttons(*names):
	"""A pad's two bytes with those down: each is a bit at 0 (ST-169-R1, table 3.10)."""
	order = ["right", "left", "down", "up", "start", "a", "c", "b", "r", "x", "y", "z", "l"]
	down = 0xFFFF
	for name in names:
		down &= ~(0x8000 >> order.index(name))
	return down >> 8, down & 0xFF


def walk(keys, held):
	"""--input's steps from power on: the menu, and each of `keys`, (name, frames down, frames after); the frame it ends at."""
	steps, at = [{"frame": 0, "set": held("start")}, {"frame": FALLING, "set": held()}], FALLING + PRESS
	for key, down, after in [("start", PRESS, MENU_AT - FALLING - PRESS), *keys]:
		steps += [{"frame": at, "set": held(key)}, {"frame": at + down, "set": held()}]
		at += down + after
	return steps, at


def scripted(tools, name, cue, fields, extra=(), then=None):
	"""The controllers' screen with those fields of --input set, and six frames later those of `then`."""
	folder = tools.work / name
	folder.mkdir(parents=True, exist_ok=True)

	def pad(*names):
		a, b = buttons(*names)
		return {"pad1a": a, "pad1b": b}

	steps, at = walk([("right", PRESS, PRESS)] * 2 + [("a", PRESS, COMES)], pad)
	steps.append({"frame": at, "set": fields})
	if then:
		at += 6
		steps.append({"frame": at, "set": then})
	(folder / "input.json").write_text(json.dumps(steps), encoding="ascii")
	r = subprocess.run([tools.headless, str(cue), str(at + 5), str(tools.rom), "--input", str(folder / "input.json"), "--dump",
		str(folder / "dump"), "--png", str(folder / "screen.png"), *extra], capture_output=True, text=True, errors="replace")
	vram = folder / "dump" / "vdp2-vram.bin"
	if r.returncode or not vram.is_file():
		raise RuntimeError(r.stdout[-500:] + r.stderr[-500:])
	made = Screen(vram.read_bytes()[MAP_AT:MAP_AT + MAP_BYTES])
	made.picture, made.pressed = drawn(vram.read_bytes()[BITMAP + PICTURE_Y * 512:][:512 * pads.HEIGHT], (folder / "dump" / "cram.bin").read_bytes())
	return made


def together(jobs):
	"""Runs the functions at the same time and joins their lists of checks in order."""
	with ThreadPoolExecutor(4) as pool:
		return [check for checks in pool.map(lambda job: job(), jobs) for check in checks]
