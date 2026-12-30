#!/usr/bin/env python3
"""
Name:         art.py
Description:  Draws the menu's pictures, all by arithmetic: the background, a ringed planet over water, the cubes' faces and
              the titles. The controllers are pads.py's.
Version:      0.1.0
Created:      29-12-2026
Modified:     29-12-2026
Author:       Sebastian Toyos

build.py calls build(), which writes art.bin for start.S: the background's 128 colours, its 320 by 224 dots of a byte;
then what cubes.c takes: a face of 64 by 64 dots of 4 bits for
each of OPTIONS, a turn's sine in 256 steps (1 is 16384) and fall.py's frames, the fall's and both tosses', seven words a cube: where it is (1 is 2048) and
its quaternion (1 is 16384); and the titles, as titles() has them.

    python assets/art.py <folder>		also writes them there as .ppm pictures, to look at them
"""

import math
import os
import random
import sys
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fall
from shapes import bar, box, circle, cut, join, less, rounded, whole

WIDTH, HEIGHT = 320, 224
BACK_COLOURS = 128
# The cubes, in cubes.c's order, and the dots of a face: its rim, the bevel lit and in shadow, the face, the hollow the sign is in,
# four steps from it to the sign, the sign and its shadow.
OPTIONS = ["start", "disc", "controllers", "saves", "music", "settings"]
FACE_SIZE = 64
RIM, LIT, SHADE, FACE, HOLLOW, STEPS, SIGN, UNDER = 0, 1, 2, 3, 4, 5, 9, 10
HORIZON = 112			# cubes.c's


# ---- the background

def mix(a, b, t):
	t = min(1, max(0, t))
	return tuple(x + (y - x) * t for x, y in zip(a, b))


def sky(x, y, stars):
	"""The colour of the sky at a dot, 0 to 1 a channel, with the planet and its rings."""
	colour = mix((0.01, 0.02, 0.09), (0.10, 0.09, 0.30), (y / HORIZON) ** 1.4)
	colour = mix(colour, (0.55, 0.28, 0.33), max(0, (y - HORIZON * 0.7) / (HORIZON * 0.3)) ** 2.2 * 0.8)
	colour = tuple(c + stars.get((x, int(y)), 0) for c in colour)
	cx, cy, radius = 246, 52, 32
	dx, dy = x - cx, y - cy
	# The rings: a circle seen from a side, leaning.
	lean = math.radians(-20)
	big = radius / 40		# the rings' measures are for a radius of 40
	u, v = dx * math.cos(lean) + dy * math.sin(lean), (-dx * math.sin(lean) + dy * math.cos(lean)) / 0.24
	ring, inside = math.hypot(u, v) / big, math.hypot(dx, dy) / radius
	if inside < 1:
		z = math.sqrt(1 - inside * inside)
		light = max(0, (-0.62 * dx / radius - 0.42 * dy / radius + 0.66 * z))
		bands = 0.5 + 0.5 * math.sin((-dx * math.sin(lean) + dy * math.cos(lean)) * 0.42 + 0.6 * math.sin(dx * 0.05))
		body = mix((0.98, 0.72, 0.36), (0.80, 0.44, 0.26), bands * 0.8)
		planet = mix((0.05, 0.03, 0.12), body, light ** 0.8 * 1.1)
		colour = mix(colour, planet, (1 - inside) * radius)
	if 50 < ring < 88 and not (inside < 1 and v < 0):
		groove = 0.62 + 0.25 * math.sin(ring * 0.9) + 0.13 * math.sin(ring * 2.3)
		solid = 0.12 if 71 < ring < 74 else groove
		solid *= min(1, (ring - 50) / 3, (88 - ring) / 3)
		# The planet's shadow falls away from the light, which comes from the left and above.
		away, aside = (0.62 * dx + 0.42 * dy) / 0.75, abs(0.62 * dy - 0.42 * dx) / 0.75
		shadow = 1 - 0.8 * min(1, max(0, (radius - aside) / 6)) * min(1, max(0, away / 12))
		colour = mix(colour, tuple(c * shadow for c in (0.96, 0.80, 0.58)), solid * 0.9)
	return colour


def background():
	"""(128 colours of 15 bits, the dots)."""
	rng = random.Random(1995)
	stars = {(rng.randrange(WIDTH), rng.randrange(HORIZON - 20)): rng.choice((0.15, 0.25, 0.4, 0.8)) for _ in range(170)}
	water, order = HORIZON, [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5]
	dots = []
	for y in range(HEIGHT):
		for x in range(WIDTH):
			if y < water:
				colour = sky(x, y, stars)
			else:
				# The sky upside down, moved by waves that grow towards us.
				depth = y - water
				far = 26 / (depth + 5)
				wave = math.sin(depth * far * 3.1 + math.sin(x * 0.045 * far + depth * 0.4) * 1.7) * (1 + depth * 0.09)
				seen = sky(min(WIDTH - 1, max(0, round(x + wave * 1.6))), max(0, water - 1 - depth * 1.0 + wave), {})
				colour = mix(seen, (0.02, 0.05, 0.16), 0.30 + depth / 210)
				crest = math.sin(x * 0.11 * far + depth * 1.9) * math.sin(depth * far * 5 + x * 0.02)
				colour = tuple(c + max(0, crest - 0.72) * 0.35 for c in colour)
			step = (order[(y & 3) * 4 + (x & 3)] + 0.5) / 16
			dots.append(tuple(min(31, max(0, int(c * 31 + step))) for c in colour))
	# As many colours as fit: the box of colours that is widest is cut at its middle, until there are enough.
	count = {}
	for d in dots:
		count[d] = count.get(d, 0) + 1
	boxes = [list(count)]
	while len(boxes) < BACK_COLOURS - 1:
		def spread(box):
			return max((max(c[i] for c in box) - min(c[i] for c in box)) for i in range(3)) * sum(count[c] for c in box) ** 0.25
		box = max((b for b in boxes if len(b) > 1), key=spread, default=None)
		if not box:
			break
		axis = max(range(3), key=lambda i: max(c[i] for c in box) - min(c[i] for c in box))
		box.sort(key=lambda c: (c[axis], c))
		boxes.remove(box)
		boxes += [box[:len(box) // 2], box[len(box) // 2:]]
	colours, number = [0], {}
	for box in boxes:
		total = sum(count[c] for c in box)
		mean = [round(sum(c[i] * count[c] for c in box) / total) for i in range(3)]
		number.update((c, len(colours)) for c in box)
		colours.append(mean[2] << 10 | mean[1] << 5 | mean[0])
	return (colours + [0] * BACK_COLOURS)[:BACK_COLOURS], bytes(number[d] for d in dots)


# ---- the cubes' faces

def sign(option):
	if option == "start":
		triangle = cut((25, 0, -1, 0), (47, 32, 0.52, 0.86), (47, 32, 0.52, -0.86))
		return lambda x, y: triangle(x, y) - 1.5
	if option == "disc":
		return less(circle(32, 32, 18.5), circle(32, 32, 4), less(circle(32, 32, 8.5), circle(32, 32, 7)),
			less(cut((32, 32, 0.95, 0.3), (32, 32, -0.6, -0.8)), circle(32, 32, 10.5), lambda x, y: 16 - math.hypot(x - 32, y - 32)))
	if option == "controllers":
		body = join(circle(20, 35, 9.5), circle(44, 35, 9.5), box(32, 30, 14, 7, 5), soft=8)
		return less(body, box(20, 33, 5, 1.7, 0.5), box(20, 33, 1.7, 5, 0.5), circle(40, 36, 2.3), circle(46, 32, 2.3), box(32, 32, 2.6, 1.2, 1))
	if option == "saves":
		return less(box(32, 32, 14, 18, 3), box(32, 22, 9.5, 5, 1), box(32, 44, 9.5, 1.2, 0.5), box(32, 39.5, 9.5, 1.2, 0.5), box(46, 34, 2.4, 3, 1))
	if option == "music":
		return whole(join(circle(23, 45, 5.6), circle(22, 45, 5.6)), join(circle(42, 41, 5.6), circle(41, 41, 5.6)), box(27, 31, 1.6, 14, 0.5),
			box(46, 27, 1.6, 14, 0.5), cut((26, 0, -1, 0), (47, 0, 1, 0), (26, 17, -0.2, -1), (26, 24.5, 0.2, 1)))
	teeth = [bar(32 + 11 * math.cos(a), 32 + 11 * math.sin(a), 32 + 15.5 * math.cos(a), 32 + 15.5 * math.sin(a), 3.3)
		for a in (math.pi * i / 4 for i in range(8))]
	return less(whole(circle(32, 32, 13.5), *teeth), circle(32, 32, 6))


def face(option, inside=None):
	"""Two dots a byte, the left one in its upper half. `inside`: what is on it, instead of the option's sign (rain.py)."""
	inside, hollow, dots = inside or sign(option), box(32, 32, 24, 24, 7), []
	for y in range(FACE_SIZE):
		for x in range(FACE_SIZE):
			px, py = x + 0.5, y + 0.5
			edge = min(px, py, 64 - px, 64 - py)
			if edge < 1.5:
				dot = RIM
			elif edge < 5:
				dot = LIT if min(px, py) == edge else SHADE
			elif hollow(px, py) > 0:
				dot = FACE
			else:
				dot = HOLLOW
				if hollow(px, py) > -1.4:
					dot = SHADE if px + py < 64 else LIT
				cover = min(1, max(0, 0.5 - inside(px, py)))
				if cover > 0.9:
					dot = SIGN
				elif cover > 0.1:
					dot = STEPS + min(3, int(cover * 5))
				elif inside(px - 1.6, py - 2) < 0:
					dot = UNDER
			dots.append(dot)
	return bytes(a << 4 | b for a, b in zip(dots[::2], dots[1::2]))


def cubes():
	sine = [round(16384 * math.sin(math.pi * i / 128)) for i in range(256)]
	words = [v for frame in fall.take() + fall.toss(0) + fall.toss(1) for p, q in frame for v in [*(round(a * 2048) for a in p), *(round(a * 16384) for a in q)]]
	return b"".join(face(o) for o in OPTIONS) + b"".join(v.to_bytes(2, "big", signed=True) for v in sine + words)


# ---- the titles

TITLES = ["START", "DISC", "CONTROLLERS", "SAVES", "MUSIC", "SETTINGS"]	# in OPTIONS's order
# And in the console's other languages, in its order (texts.py's LANGUAGES).
TITLES_IN = [
	TITLES,
	["START", "DISC", "CONTROLLER", "SPEICHER", "MUSIK", "OPTIONEN"],
	["DÉMARRER", "DISQUE", "MANETTES", "SAUVEGARDES", "MUSIQUE", "RÉGLAGES"],
	["INICIAR", "DISCO", "CONTROLES", "PARTIDAS", "MÚSICA", "AJUSTES"],
	["AVVIA", "DISCO", "CONTROLLER", "SALVATAGGI", "MUSICA", "OPZIONI"],
	["スタート", "ディスク", "コントローラー", "セーブ", "オンガク", "セッテイ"],
]
TITLE_HEIGHT, CAP, PEN = 16, 12.0, 1.25		# dots: the picture's, a letter's, and half a stroke's
# A title's dots: 0 nothing, 3 its dark edge, 4 to 11 the letter from above to below, 12 to 14 from the edge to the letter.
TITLE_EDGE, TITLE_INK, TITLE_STEPS = 3, 4, 12


# An accent's strokes, from the letter's middle.
MARKS = {"\u0301": [[(-0.6, 1.2), (2, -0.6)]], "\u0308": [[(-2.6, 0.2), (-2.5, 0.2)], [(2.5, 0.2), (2.6, 0.2)]]}


def strokes(letter):
	"""(width, lines) of a letter: each a list of points and how round its corners are. y goes down from 0 to CAP."""
	w, h, m, r = 10.5, CAP, CAP / 2, 3.6
	plain = unicodedata.normalize("NFD", letter)
	if len(plain) == 2 and plain[1] in MARKS:	# an accent, over the letter made lower
		width, lines = strokes(plain[0])
		return width, [([(x, 3.7 + y * (CAP - 3.7) / CAP) for x, y in points], round_ * 0.7) for points, round_ in lines] + [
			([(width / 2 + x, y) for x, y in mark], 0) for mark in MARKS[plain[1]]]
	if len(plain) == 2:		# a voiced kana, with its two strokes
		width, lines = strokes(plain[0])
		return width + 3.4, lines + [([(width - 0.2, 0.2), (width + 0.9, 2.4)], 0), ([(width + 2.4, -0.5), (width + 3.5, 1.7)], 0)]
	return {
		"A": (w, [([(0, h), (0, 0), (w, 0), (w, h)], r + 0.6), ([(0, 7.4), (w, 7.4)], 0)]),
		"C": (w, [([(w, 0), (0, 0), (0, h), (w, h)], r)]),
		"D": (w, [([(0, 0), (w, 0), (w, h), (0, h)], r + 0.6), ([(0, 0), (0, h)], 0)]),
		"E": (9, [([(9, 0), (0, 0), (0, h), (9, h)], 0.5), ([(0, m), (8, m)], 0)]),
		"G": (w, [([(w, 0), (0, 0), (0, h), (w, h), (w, m + 0.6), (5.6, m + 0.6)], r * 0.8)]),
		"I": (0, [([(0, 0), (0, h)], 0)]),
		"L": (8.5, [([(0, 0), (0, h), (8.5, h)], 0.5)]),
		"M": (13, [([(0, h), (0, 0), (13, 0), (13, h)], r), ([(6.5, 0), (6.5, h)], 0)]),
		"N": (w, [([(0, h), (0, 0), (w, 0), (w, h)], r)]),
		"O": (w, [([(w / 2, 0), (w, 0), (w, h), (0, h), (0, 0), (w / 2, 0)], r)]),
		"R": (w, [([(0, h), (0, 0), (w, 0), (w, 7), (0, 7)], 3.2), ([(5.4, 7), (w, h)], 0)]),
		"S": (w, [([(w, 0), (0, 0), (0, m), (w, m), (w, h), (0, h)], 2.9)]),
		"T": (10, [([(0, 0), (10, 0)], 0), ([(5, 0), (5, h)], 0)]),
		"U": (w, [([(0, 0), (0, h), (w, h), (w, 0)], r)]),
		"V": (11, [([(0, 0), (5.5, h), (11, 0)], 0)]),
		"H": (w, [([(0, 0), (0, h)], 0), ([(w, 0), (w, h)], 0), ([(0, m), (w, m)], 0)]),
		"J": (8.5, [([(8.5, 0), (8.5, h), (0, h), (0, 8.5)], r)]),
		"K": (w, [([(0, 0), (0, h)], 0), ([(w - 0.5, 0), (2, m), (w, h)], 0), ([(0, m), (2, m)], 0)]),
		"P": (w, [([(0, h), (0, 0), (w, 0), (w, 7), (0, 7)], 3.2)]),
		"Q": (w, [([(w / 2, 0), (w, 0), (w, h), (0, h), (0, 0), (w / 2, 0)], r), ([(6.6, 8.2), (w + 0.6, h + 0.6)], 0)]),
		"Z": (w, [([(0, 0), (w, 0), (0, h), (w, h)], 0.5)]),
		"ア": (w, [([(0, 1), (w, 1), (8, 5)], 0), ([(5.4, 3.6), (4.8, 8.4), (1.2, h)], 0)]),
		"イ": (9.5, [([(9.5, 0), (5, 4.6), (0, 7)], 0), ([(5.4, 4.4), (5.4, h)], 0)]),
		"ィ": (7.5, [([(7.5, 4.5), (4, 7.4), (0, 9)], 0), ([(4.4, 7.2), (4.4, h)], 0)]),
		"オ": (w, [([(0, 3.4), (w, 3.4)], 0), ([(7, 0), (7, h), (5, h)], 0), ([(7, 3.6), (0.4, 10.5)], 0)]),
		"カ": (9.5, [([(0, 3.2), (9.5, 3.2), (8.6, h), (6.2, 11.4)], 0), ([(4.4, 0), (4, 6), (0.4, h)], 0)]),
		"ク": (10, [([(3.6, 0), (0, 5.4)], 0), ([(2.8, 2), (10, 2), (8, 8), (2.4, h)], 0)]),
		"コ": (10, [([(0, 1), (10, 1), (10, 11.5), (0, 11.5)], 0.5)]),
		"ス": (w, [([(0.5, 1), (9, 1), (6, 7), (0, h)], 0), ([(6, 7), (w, h)], 0)]),
		"セ": (w, [([(3, 0), (3, 11.5), (w, 11.5)], 2.5), ([(0, 5), (w, 3.4), (7.6, 7.4)], 0)]),
		"タ": (10, [([(4, 0), (0, 5.6)], 0), ([(3, 2), (10, 2), (7.6, 8), (2, h)], 0), ([(3.4, 5.4), (7.6, 8)], 0)]),
		"ッ": (8.4, [([(0, 6), (1.2, 8.6)], 0), ([(3.6, 5.4), (4.8, 8)], 0), ([(8.4, 5.6), (6.4, 10), (2.2, h)], 0)]),
		"テ": (w, [([(1.5, 0.5), (9, 0.5)], 0), ([(0, 4.5), (w, 4.5)], 0), ([(5.8, 4.5), (5.2, 8.5), (2, h)], 0)]),
		"ト": (7, [([(1, 0), (1, h)], 0), ([(1, 4.2), (7, 7.4)], 0)]),
		"フ": (9.5, [([(0, 1.5), (9.5, 1.5), (7.8, 7.5), (2, h)], 0)]),
		"ラ": (10, [([(1, 0.5), (9.5, 0.5)], 0), ([(0, 4.2), (10, 4.2), (8.4, 8.6), (2.4, h)], 0)]),
		"ロ": (10, [([(0, 1), (10, 1), (10, 11.5), (0, 11.5), (0, 1)], 0)]),
		"ン": (w, [([(0.5, 1), (4, 3.2)], 0), ([(w, 2.5), (7.5, 8.5), (0.5, h)], 0)]),
		"メ": (w, [([(9, 0), (6, 7), (0, h)], 0), ([(1.5, 3.5), (9.5, 10)], 0)]),
		"ニ": (w, [([(1.2, 2), (9.3, 2)], 0), ([(0, 10.5), (w, 10.5)], 0)]),
		"ュ": (8.6, [([(1, 6), (6.4, 6), (5.8, 11.6)], 0), ([(0, 11.6), (8.6, 11.6)], 0)]),
		"ー": (w, [([(0, 6), (w, 6)], 0)]),
	}[letter]


def title(text, size=1.0):
	"""(its width in cells, its cells row by row): 4 bits a dot. `size`: the letters', the strokes with them."""
	parts, x = [], 2.6
	for letter in text:
		width, lines = strokes(letter)
		for points, r in lines:
			path = rounded(points, r) if r else points
			parts += [bar(x + a[0], 2.2 + a[1], x + b[0], 2.2 + b[1], PEN) for a, b in zip(path, path[1:]) if math.dist(a, b) > 1e-6]
		x += width + 2 * PEN + 2.6
	cells = math.ceil((x + 1) * size / 8)
	dots = bytearray(cells * 8 * TITLE_HEIGHT)
	above = (TITLE_HEIGHT - TITLE_HEIGHT * size) / 2
	if size != 1:
		parts = [lambda px, py, p=p: p(px / size, (py - above) / size) * size for p in parts]
	for y in range(TITLE_HEIGHT):
		for px in range(cells * 8):
			d = min(p(px + 0.5, y + 0.5) for p in parts)
			under = min(p(px - 0.3, y - 0.7) for p in parts)	# its shadow, to the right and below
			cover = 0.5 - d
			if cover > 0.88:
				dots[y * cells * 8 + px] = TITLE_INK + y // 2
			elif cover > 0.12:
				dots[y * cells * 8 + px] = TITLE_STEPS + min(2, int(cover * 3.4))
			elif d < 1.3 or under < 0.8:
				dots[y * cells * 8 + px] = TITLE_EDGE
	return cells, b"".join(bytes(dots[(row * 8 + y) * cells * 8 + c * 8 + i] << 4 | dots[(row * 8 + y) * cells * 8 + c * 8 + i + 1] for i in (0, 2, 4, 6))
		for row in range(TITLE_HEIGHT // 8) for c in range(cells) for y in range(8))


def titles():
	"""For each language its six words' widths in cells, the first one's place in the cells that follow, and two of nothing."""
	every = sorted({t for words in TITLES_IN for t in words})
	with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
		made = dict(zip(every, pool.map(title, every, chunksize=4)))
	heads, cells = b"", b""
	for words in TITLES_IN:
		assert sum(len(made[t][1]) for t in words) <= 256 * 32
		heads += b"".join(v.to_bytes(2, "big") for v in (*(made[t][0] for t in words), len(cells) // 32, 0))
		cells += b"".join(made[t][1] for t in words)
	return heads + cells


def build(out):
	"""Writes art.bin, unless the one there is newer than what draws it."""
	path, sources = Path(out) / "art.bin", [Path(__file__).parent / name for name in ("art.py", "fall.py", "shapes.py")]
	if path.is_file() and all(path.stat().st_mtime > s.stat().st_mtime for s in sources):
		return
	colours, dots = background()
	path.write_bytes(b"".join(c.to_bytes(2, "big") for c in colours) + dots + cubes() + titles())


def show(folder):
	folder.mkdir(parents=True, exist_ok=True)
	build(folder)
	art = (folder / "art.bin").read_bytes()
	colours = [int.from_bytes(art[i * 2:i * 2 + 2], "big") for i in range(BACK_COLOURS)]

	def write(name, width, height, dots):
		(folder / f"{name}.ppm").write_bytes(b"P6 %d %d 255\n" % (width, height) + bytes(v for d in dots for v in d))

	at = BACK_COLOURS * 2
	write("background", WIDTH, HEIGHT, [tuple((colours[d] >> s & 31) * 8 for s in (0, 5, 10)) for d in art[at:at + WIDTH * HEIGHT]])


if __name__ == "__main__":
	show(Path(sys.argv[1]))
