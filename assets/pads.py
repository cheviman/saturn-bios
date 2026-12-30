"""
Name:         pads.py
Description:  Draws the controllers of the menu's CONTROLLERS screen, all by arithmetic: each kind large and lit as a solid thing,
              every button in six colours of its own, so the ROM lights one by changing them, and what moves (the 3D pad's
              stick) apart, for the ROM to put where it is.
Version:      0.1.0
Created:      29-12-2026
Modified:     29-12-2026
Author:       Sebastian Toyos

build.py calls build(), which writes pads.bin for start.S, big-endian as rom.h's struct picture and struct part have it:
for each of KINDS, where its dots are (a long) and PARTS parts that move, four words each: the middle of its travel, how far it
goes and which of SHAPES it is, or NONE, and the INKS colours of each of its BUTTONS at rest; for each of SHAPES where its dots are (a long), its side (a word) and a word of
nothing; and then the dots. A shape's are a byte each, 0 being nothing. A picture's are packed: a byte under 80H is a dot, and one
from there on is how many times the next byte is repeated.

    python assets/pads.py <folder> [kind ...]		draws them there as .png pictures, to look at them
"""

import math
import os
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shapes import bar, box, circle, cut, join, less, oval, rounded, smooth, traced, whole

WIDTH, HEIGHT = 256, 128
# controllers.c's kinds have these numbers. The first is drawn from a drawing of Sebas's and the second from a photograph in the public domain:
# the screen says the others in words.
KINDS = ["pad", "pad3d"]
BUTTONS = ["up", "down", "left", "right", "start", "a", "b", "c", "x", "y", "z", "l", "r"]	# controllers.c's drawn_buttons
# A dot: 0 what is behind; from BODY on, the body from dark to light; from BUTTON on, INKS colours a button: four from dark to
# light, one between them and its letter, and the letter.
BODY, SHADES, INKS = 1, 44, 6
BUTTON = BODY + SHADES
COLOURS = BUTTON + INKS * len(BUTTONS)
PARTS, NONE = 4, 0xFFFF
SHAPES = ["thumb"]
SIDES = [26]
LIGHT = (-0.42, -0.62, 0.66)	# from the left and above, as the planet's


# ---- letters, by strokes: their width and lines for a height of 1

LETTERS = {
	"A": (0.84, [([(0, 1), (0.42, 0), (0.84, 1)], 0), ([(0.16, 0.66), (0.68, 0.66)], 0)]),
	"B": (0.68, [([(0, 0), (0.62, 0), (0.62, 0.48), (0, 0.48)], 0.24), ([(0, 0.48), (0.68, 0.48), (0.68, 1), (0, 1)], 0.26), ([(0, 0), (0, 1)], 0)]),
	"C": (0.76, [([(0.76, 0.16), (0.66, 0), (0, 0), (0, 1), (0.66, 1), (0.76, 0.84)], 0.4)]),
	"X": (0.74, [([(0, 0), (0.74, 1)], 0), ([(0.74, 0), (0, 1)], 0)]),
	"Y": (0.78, [([(0, 0), (0.39, 0.5), (0.78, 0)], 0), ([(0.39, 0.5), (0.39, 1)], 0)]),
	"Z": (0.72, [([(0, 0), (0.72, 0), (0, 1), (0.72, 1)], 0)]),
	"L": (0.56, [([(0, 0), (0, 1), (0.56, 1)], 0)]),
	"R": (0.68, [([(0, 0), (0.66, 0), (0.66, 0.52), (0, 0.52)], 0.26), ([(0, 0), (0, 1)], 0), ([(0.34, 0.52), (0.68, 1)], 0)]),
}


def letter(name, cx, cy, tall, pen):
	width, lines = LETTERS[name]
	x, y, out = cx - width * tall / 2, cy - tall / 2, []
	for points, r in lines:
		path = rounded(points, r) if r else points
		out += [bar(x + a[0] * tall, y + a[1] * tall, x + b[0] * tall, y + b[1] * tall, pen) for a, b in zip(path, path[1:]) if math.dist(a, b) > 1e-6]
	return whole(*out)


def arrow(cx, cy, dx, dy, size):
	"""A small triangle that points there."""
	return cut((cx + dx * size, cy + dy * size, dx + dy, dy + dx), (cx + dx * size, cy + dy * size, dx - dy, dy - dx), (cx - dx * size * 0.3, cy - dy * size * 0.3, -dx, -dy))


# ---- a controller: solids from the back to the front

class Solid:
	"""`tone` how light it is, 0 to 1; `round` how many dots its edge takes to turn; `sunk`: it is a hollow; `button`: which
	one, with its own colours; `ink`: the shape written on it."""

	def __init__(self, shape, tone=0.8, round=8, sunk=False, button=None, ink=None, lift=2.0, bounds=None, edge=0.42):
		self.shape, self.tone, self.round, self.sunk, self.button, self.ink, self.lift = shape, tone, round, sunk, button, ink, lift
		self.bounds = bounds		# (x, y, radius) outside which it isn't asked
		self.edge = edge		# how dark the line around it is, 1 being none


def disc(name, cx, cy, r, tall=None):
	return Solid(circle(cx, cy, r), round=r * 0.75, button=name, ink=letter(name.upper(), cx, cy, tall or r * 0.95, max(0.62, r * 0.085)), bounds=(cx, cy, r + 5))


def directions(cx, cy, reach, w):
	"""One cross of four arms, that meet in the middle along its diagonals."""
	whole_cross = join(box(cx, cy, w, reach, 2.2), box(cx, cy, reach, w, 2.2), soft=3)
	out = []
	for name, dx, dy in (("up", 0, -1), ("down", 0, 1), ("left", -1, 0), ("right", 1, 0)):
		side = cut((cx, cy, -dx + dy, -dy + dx), (cx, cy, -dx - dy, -dy - dx))
		solid = Solid(whole_cross, round=3.4, button=name, ink=arrow(cx + dx * reach * 0.66, cy + dy * reach * 0.66, dx, dy, w * 0.42), bounds=(cx, cy, reach * 1.2 + 4))
		solid.only = side
		out.append(solid)
	return out


# The Saturn's own pad, traced from a drawing of its front that Sebas gave, checked against photographs of a real one: the left
# half of its outline, over and under, and of the line around its face, in that drawing's dots. It is the same on both sides.
MIDDLE, TOP, SCALE = 223.5, 148.3, 0.686
OVER = [(63.6, 262), (64.2, 252), (66, 240.1), (72, 219.4), (78, 207), (84, 197), (90, 188.4), (96, 180.5), (102, 173.6), (108, 167.8), (114, 162.8),
	(120, 158.7), (126, 155.2), (132, 152.6), (138, 150.8), (144, 149.5), (150, 148.6), (162, 148.3), (174, 148.9), (186, 151), (198, 153.6), (210, 155.8), (223.5, 156.7)]
UNDER = [(210, 280.7), (198, 283.5), (186, 287.1), (174, 291.9), (162, 298.1), (156, 301.7), (150, 305.5), (144, 309.4), (138, 313.2), (132, 317),
	(126, 320.2), (120, 322.8), (114, 324.5), (108, 325.5), (102, 325.5), (96, 324.6), (90, 322.8), (84, 320.2), (78, 316.1), (72, 310.3), (66, 297.7), (64, 280)]
FACE = [(144, 304.7), (138, 303), (132, 301), (126, 299), (120, 296.5), (114, 294), (108, 290.6), (102, 287), (96, 282.3), (90, 275.5), (84, 265.3), (80.5, 252), (80, 240),
	(82, 224), (84, 216.6), (90, 205.1), (96, 197.5), (102, 191.5), (108, 186.6), (114, 182.4), (120, 178.7), (126, 176), (132, 173.5), (138, 171.4), (144, 169.7),
	(156, 167.2), (168, 165.4), (180, 164), (198, 163), (223.5, 162.6)]


def at(x, y):
	"""A place of the drawing, in the picture."""
	return 128 + (x - MIDDLE) * SCALE, 5 + (y - TOP) * SCALE


def both(half):
	"""A closed line from its left half, which ends in the middle."""
	return smooth([at(x, y) for x, y in half] + [at(2 * MIDDLE - x, y) for x, y in reversed(half) if x != MIDDLE])


def saturn_pad():
	body = traced(both([(MIDDLE, 279.7), *UNDER, *OVER]))
	face = traced(both([(MIDDLE, 279.7), *UNDER[:7], *FACE]))

	def shoulder(name, x, y, side):
		# Inside the outline, between it and the face, from near the cable to where the pad turns down.
		ends = cut((*at(MIDDLE + side * 40, 0), -side, 0), (*at(MIDDLE + side * 116, 180), side, 0.9), (0, 48, 0, 1))
		strip = lambda px, py: max(body(px, py) + 1.2, -body(px, py) - 10.2, ends(px, py))
		return Solid(strip, round=3.6, button=name, ink=letter(name.upper(), *at(x, y), 5, 0.62), lift=0.8, edge=0.6)

	def button(name, x, y, r):
		x, y = at(x, y)
		return [Solid(circle(x, y, r + 1.6), 0.5, 2.5, sunk=True, bounds=(x, y, r + 4)), disc(name, x, y, r)]
	(px, py), (sx, sy) = at(140.5, 230.3), at(223.2, 254.7)
	return [Solid(bar(128, -6, 128, 4, 2.9), 0.3, 2.9), Solid(box(128, 7, 7, 5, 2), 0.36, 3), Solid(body, 0.66, 11, edge=0.5),
		Solid(face, 0.72, 3, lift=0.5, edge=0.62), shoulder("l", 151, 156.8, -1), shoulder("r", 2 * MIDDLE - 151, 156.8, 1),
		Solid(oval(px, py, 46.4 * SCALE, 36.4 * SCALE, -45), 0.7, 7, sunk=True, edge=1), Solid(circle(px, py, 31.5 * SCALE), 0.3, 5), *directions(px, py, 20, 6.6),
		Solid(oval(sx, sy, 11.6, 5.8), 0.5, 2.5, sunk=True), Solid(oval(sx, sy, 9.8, 4.2), round=4, button="start", bounds=(sx, sy, 15)),
		*button("a", 280.3, 258, 9.9), *button("b", 310.8, 237.7, 9.9), *button("c", 344.8, 225.4, 9.9),
		*button("x", 268.6, 222.5, 8.2), *button("y", 295, 205.5, 8.2), *button("z", 322.3, 195.2, 8.2)]


# The 3D Control Pad, from Evan Amos's photographs of the Japanese one and the American one, which he gave to the public domain
# (commons.wikimedia.org: File:Sega-Saturn-JP-3D-Pad.jpg and File:Sega-Saturn-3D-Controller.jpg). They are turned 8 and 9 degrees,
# and seen from a side: these are what both measure, one with the other, turned back, counted from the middle of the body, a circle of
# 424, and moved so that the maker's name, START and the switch are in the middle. The grip is the mean of the right and the left.
ROUND_AT, ROUND_SCALE, ROUND = (128, 62.5), 0.132, 424
GRIP = [(300, 0), (400, 40), (417, 100), (408, 190), (388, 290), (356, 400), (330, 462), (308, 482), (270, 487), (228, 482), (205, 462), (190, 425), (165, 395), (120, 370), (100, 200)]


def pad_3d():
	"""L and R are triggers under the real one, that don't show from the front: here they come out behind it, to be seen lit."""
	def here(x, y):
		return ROUND_AT[0] + x * ROUND_SCALE, ROUND_AT[1] + y * ROUND_SCALE
	middle = here(0, 0)
	stick, cross, start, switch = here(-283, -131), here(-198, 112), here(0, 209), here(0, 308)
	grips = [traced(smooth([here(side * x, y) for x, y in GRIP], 2)) for side in (-1, 1)]
	body = join(circle(*middle, ROUND * ROUND_SCALE), circle(*stick, 145 * ROUND_SCALE), soft=3)

	def trigger(name, side):
		ends = cut((middle[0] + side * 11, 0, -side, 0), (*middle, side * 0.74, 0.67))
		x, y = here(side * 209, -405)
		return Solid(lambda px, py: max(math.hypot(px - middle[0], py - middle[1]) - ROUND * ROUND_SCALE - 7.4, ends(px, py)), round=4, button=name,
			ink=letter(name.upper(), x, y, 4.8, 0.55), edge=0.6)

	def button(name, x, y, r=5.3):
		x, y = here(x, y)
		return Solid(circle(x, y, r), round=r * 0.6, button=name, ink=letter(name.upper(), x, y, 5.4, 0.55), bounds=(x, y, r + 5), lift=0.8)
	return [Solid(bar(128, -6, 128, 8, 1.8), 0.4, 1.8), trigger("l", -1), trigger("r", 1), *[Solid(g, 0.7, 6, edge=0.55) for g in grips],
		Solid(body, 0.86, 11, edge=0.6),
		Solid(circle(*stick, 104 * ROUND_SCALE + 1), 0.5, 2, sunk=True, edge=1), Solid(circle(*stick, 104 * ROUND_SCALE), 0.42, 9, sunk=True),
		Solid(circle(*cross, 13.2), 0.6, 2.5, sunk=True, edge=1), Solid(circle(*cross, 12), 0.26, 4), *directions(*cross, 11, 3.7),
		Solid(circle(*start, 6.6), 0.6, 2, sunk=True), Solid(circle(*start, 5.4), round=4, button="start", bounds=(*start, 9)),
		Solid(box(*switch, 6.8, 2.9, 2.9), 0.5, 2, sunk=True), Solid(box(switch[0] + 2.2, switch[1], 4, 2, 2), 0.9, 2),
		button("a", 93, 56), button("b", 187, 6), button("c", 286, -23), button("x", 74, -54), button("y", 162, -94), button("z", 256, -119)], [
		(round(stick[0]), round(stick[1]), 4, 0)]


def solids(kind):
	"""(the solids, the parts that move)."""
	return pad_3d() if kind == "pad3d" else (saturn_pad(), [])


def lit(solid, x, y):
	"""How light that point of it is, 0 to 1."""
	d = solid.shape(x, y)
	gx, gy = solid.shape(x + 0.4, y) - solid.shape(x - 0.4, y), solid.shape(x, y + 0.4) - solid.shape(x, y - 0.4)
	size = math.hypot(gx, gy) or 1
	turn = min(1, max(0, 1 + d / solid.round)) ** 1.25 * (0.75 if solid.sunk else 0.94)
	if solid.sunk:
		turn = -turn
	n = gx / size * turn, gy / size * turn
	up = math.sqrt(max(0, 1 - n[0] * n[0] - n[1] * n[1]))
	facing = max(0, n[0] * LIGHT[0] + n[1] * LIGHT[1] + up * LIGHT[2])
	half = max(0, n[0] * -0.23 + n[1] * -0.34 + up * 0.91)
	return solid.tone * (0.30 + 0.98 * facing) * (1.0 - y / HEIGHT * 0.05) + (0 if solid.sunk else 0.30 * half ** 26 * (0.4 + solid.tone))


def sample(parts, x, y):
	"""(0 nothing, 1 the body or 2 and a button's number, how light, how much of it is ink) at a point."""
	what, level, ink = 0, 0, 0
	for solid in parts:
		if solid.bounds and (abs(x - solid.bounds[0]) > solid.bounds[2] or abs(y - solid.bounds[1]) > solid.bounds[2]):
			continue
		d = solid.shape(x, y)
		if d > 0:
			if what and not solid.sunk and d < 5:
				# The shade it throws, away from the light, and the gap around it.
				under = solid.shape(x - solid.lift * 0.7, y - solid.lift)
				if under < 1.5:
					level *= 1 - 0.42 * min(1, (1.5 - under) / 2.5)
				if d < 1.2 and solid.button:
					level *= 0.45
			continue
		if getattr(solid, "only", None) and solid.only(x, y) > 0:
			continue
		what = 2 + BUTTONS.index(solid.button) if solid.button else 1
		level, ink = lit(solid, x, y), 0
		if not solid.sunk and d > -1:
			level *= solid.edge
		if solid.ink:
			ink = min(1, max(0, 0.5 - solid.ink(x, y) * 1.4))
	return what, level, ink


def dot(parts, x, y):
	"""The dot at a place: what most of its four points are, as light as they are together."""
	four = [sample(parts, x + a, y + b) for a in (0.25, 0.75) for b in (0.25, 0.75)]
	kinds = [s[0] for s in four]
	what = max(set(kinds), key=lambda k: (kinds.count(k), k))
	if not what:
		return 0
	same = [s for s in four if s[0] == what]
	level, ink = sum(s[1] for s in same) / len(same), sum(s[2] for s in same) / len(same)
	if what == 1:
		return BODY + min(SHADES - 1, max(0, round(level * (SHADES - 1))))
	first = BUTTON + (what - 2) * INKS
	if ink > 0.62:
		return first + 5
	if ink > 0.25:
		return first + 4
	return first + (0 if level < 0.34 else 1 if level < 0.66 else 2 if level < 0.92 else 3)


def picture(kind):
	parts, _ = solids(kind)
	return bytes(dot(parts, x, y) for y in range(HEIGHT) for x in range(WIDTH))


def moving(name):
	"""What moves, seen from above, in the body's shades."""
	side = SIDES[SHAPES.index(name)]
	m = side / 2
	parts = {"thumb": [Solid(circle(m, m, 9), 0.66, 4), *[Solid(less(circle(m, m, r + 0.5), circle(m, m, r - 0.5)), 0.3, 1, sunk=True, edge=1) for r in (6, 3)]]}[name]
	return bytes(dot(parts, x, y) for y in range(side) for x in range(side))


def packed(dots):
	out, at = bytearray(), 0
	while at < len(dots):
		n = 1
		while at + n < len(dots) and n < 127 and dots[at + n] == dots[at]:
			n += 1
		out += bytes([dots[at]]) if n == 1 else bytes([0x80 | n, dots[at]])
		at += n
	return bytes(out)


def drawn(kinds=KINDS):
	"""Every kind's dots, one process a kind: it is arithmetic for a third of a million dots."""
	with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
		return dict(zip(kinds, pool.map(picture, kinds)))


def layout(pictures):
	"""pads.bin's bytes."""
	at = len(KINDS) * (4 + PARTS * 8 + len(BUTTONS) * INKS * 2) + len(SHAPES) * 8
	heads, data = b"", b""
	for kind in KINDS:
		heads += (at + len(data)).to_bytes(4, "big")
		moves = solids(kind)[1]
		for words in moves + [(0, 0, 0, NONE)] * (PARTS - len(moves)):
			heads += b"".join(v.to_bytes(2, "big") for v in words)
		heads += b"".join((r | g << 5 | b << 10).to_bytes(2, "big") for inks in resting(kind) for r, g, b in inks)
		data += packed(pictures[kind])
	for name, side in zip(SHAPES, SIDES):
		heads += (at + len(data)).to_bytes(4, "big") + side.to_bytes(2, "big") + bytes(2)
		data += moving(name)
	return heads + data


def build(out):
	"""Writes pads.bin, unless the one there is newer than what draws it."""
	path, sources = Path(out) / "pads.bin", [Path(__file__).parent / name for name in ("pads.py", "shapes.py")]
	if path.is_file() and all(path.stat().st_mtime > s.stat().st_mtime for s in sources):
		return
	path.write_bytes(layout(drawn()))


# ---- the colours, as text.c gives them, for the tests and to look at them

def body_colour(i):
	"""One of the body's shades, 0 the darkest, in the VDP2's 15 bits: a grey that is bluer the darker it is."""
	return min(31, 4 + i * 28 // 43) << 10 | min(31, (i * 30 + 21) // 43 + 1) << 5 | min(31, (i * 30 + 10) // 43)


# As the grey Japanese pad has them: the cross and A, B and C nearly black, X, Y and Z pale, and START, L and R blue.
DARK = [(1, 1, 2), (4, 4, 5), (7, 7, 9), (13, 13, 16), (14, 14, 17), (25, 26, 29)]
PALE = [(6, 8, 15), (11, 14, 23), (15, 19, 29), (23, 26, 31), (10, 12, 20), (3, 4, 9)]
BLUE = [(0, 3, 12), (1, 7, 21), (3, 12, 29), (13, 21, 31), (15, 20, 30), (31, 31, 31)]
# And as the Japanese 3D pad has them in the photograph: a colour each for A, B, C and START, and grey ones. //? L and R aren't in it.
GREY = [(4, 4, 4), (9, 9, 9), (14, 14, 14), (20, 20, 20), (10, 10, 10), (31, 31, 31)]
GREEN = [(0, 6, 4), (0, 11, 7), (1, 17, 11), (10, 25, 19), (12, 23, 18), (31, 31, 31)]
YELLOW = [(16, 12, 0), (25, 19, 0), (31, 26, 2), (31, 30, 16), (19, 15, 1), (4, 3, 0)]
COBALT = [(0, 3, 10), (0, 6, 18), (1, 11, 26), (12, 20, 31), (14, 20, 29), (31, 31, 31)]
MAGENTA = [(9, 0, 4), (16, 0, 7), (23, 1, 11), (30, 13, 20), (26, 14, 19), (31, 31, 31)]
USUAL = {"start": BLUE, "l": BLUE, "r": BLUE, "x": PALE, "y": PALE, "z": PALE}
OF_3D = {"start": MAGENTA, "a": GREEN, "b": YELLOW, "c": COBALT, "x": GREY, "y": GREY, "z": GREY, "l": GREY, "r": GREY}


def resting(kind):
	"""The colours of each of its buttons, when none is pressed."""
	return [(OF_3D if kind == "pad3d" else USUAL).get(name, DARK) for name in BUTTONS]


PRESSED = [(18, 6, 0), (27, 11, 0), (31, 17, 2), (31, 26, 13), (18, 9, 2), (5, 2, 2)]


def png(path, width, height, colours):
	"""Rows of (r, g, b)."""
	def chunk(name, data):
		return len(data).to_bytes(4, "big") + name + data + zlib.crc32(name + data).to_bytes(4, "big")
	rows = b"".join(b"\0" + bytes(v for c in colours[y * width:(y + 1) * width] for v in c) for y in range(height))
	path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", width.to_bytes(4, "big") + height.to_bytes(4, "big") + bytes([8, 2, 0, 0, 0])) +
		chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def show(folder, kinds=KINDS):
	folder.mkdir(parents=True, exist_ok=True)
	made = drawn(kinds)
	for number, kind in enumerate(kinds):
		dots = bytearray(made[kind])
		for x, y, reach, shape in solids(kind)[1]:
			side = SIDES[shape]
			part = moving(SHAPES[shape])
			for i, v in enumerate(part):
				if v:
					dots[(y - side // 2 + i // side) * WIDTH + x - side // 2 + i % side] = v
		held = {"a", "up"}

		def colour(d):
			if not d:
				return (12, 14, 34)
			if d < BUTTON:
				c = body_colour(d - BODY)
				return tuple((c >> s & 31) * 255 // 31 for s in (0, 5, 10))
			inks = PRESSED if BUTTONS[(d - BUTTON) // INKS] in held else resting(kind)[(d - BUTTON) // INKS]
			return tuple(v * 255 // 31 for v in inks[(d - BUTTON) % INKS])
		png(folder / f"{number}-{kind}.png", WIDTH, HEIGHT, [colour(d) for d in dots])
	if len(made) == len(KINDS):
		print(len(layout(made)), "bytes")


if __name__ == "__main__":
	show(Path(sys.argv[1]), sys.argv[2:] or KINDS)
