#!/usr/bin/env python3
"""
Name:         rain.py
Description:  Draws what the start with a disc in has of its own (rain.c): the faces with the letters of CHEVIMAN PORTS, and the
              floor the cubes are on, seen from straight above.
Version:      0.1.0
Created:      30-12-2026
Modified:     30-12-2026
Author:       Sebastian Toyos

build.py calls build(), which writes rain.bin for start.S: a face as art.py's for each of LETTERS; the floor's 16 colours of 15 bits
and its 320 by 224 dots of 4 bits; and what START does, in the titles' letters: how many cells wide START is and 0, a word each, and its cells;
and in each language the width of MENU and where its cells begin in those behind them all, a word each.

    python assets/rain.py <folder>		also writes it there as a .ppm picture, to look at it
"""

import math
import sys
from pathlib import Path

import art
from shapes import bar, rounded

LETTERS = "CHEVIMANPORTS"
WIDTH, HEIGHT, SHADES = 320, 224, 16
TILE = 256 / 8.8	# dots a cube's side has on the floor: rain.c's LENS and how high the eye is
DARK, LIGHT = (0.03, 0.03, 0.11), (0.33, 0.37, 0.72)
BUTTON, MENU, HINT = "START", ["MENU", "MENÜ", "MENU", "MENÚ", "MENU", "メニュー"], 0.8	# in texts.py's order; and their size against a title's
SIZE, PEN = 2.55, 3.7	# the letters against the titles', and half a stroke's dots


def sign(letter):
	width, lines = art.strokes(letter)
	left, top, parts = 32 - width * SIZE / 2, 32 - art.CAP * SIZE / 2, []
	for points, r in lines:
		path = rounded(points, r) if r else points
		parts += [bar(left + a[0] * SIZE, top + a[1] * SIZE, left + b[0] * SIZE, top + b[1] * SIZE, PEN) for a, b in zip(path, path[1:]) if math.dist(a, b) > 1e-6]
	return lambda x, y: min(p(x, y) for p in parts)


def floor():
	"""Tiles, with a pool of light in the middle: each dot's shade."""
	dither, dots = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5], []
	for y in range(HEIGHT):
		for x in range(WIDTH):
			u, v = x + 0.5 - WIDTH / 2, y + 0.5 - HEIGHT / 2
			light = 0.80 * math.exp(-(u * u / 21000 + v * v / 9500)) + 0.06
			a, b = u / (2 * TILE) % 1 * 2 * TILE, v / (2 * TILE) % 1 * 2 * TILE
			edge = min(a, b, 2 * TILE - a, 2 * TILE - b)
			light *= 0.55 if edge < 0.8 else 1.18 if min(a, b) < 2 else 1.0
			light *= 1.0 if (math.floor(u / (2 * TILE)) + math.floor(v / (2 * TILE))) % 2 else 0.88
			dots.append(min(SHADES - 1, int(light * (SHADES - 1) + (dither[(y & 3) * 4 + (x & 3)] + 0.5) / 16)))
	return dots


def colours():
	out = []
	for i in range(SHADES):
		c = [round(31 * (a + (b - a) * i / (SHADES - 1))) for a, b in zip(DARK, LIGHT)]
		out.append(c[2] << 10 | c[1] << 5 | c[0])
	return out


def hint():
	def head(*words):
		return b"".join(w.to_bytes(2, "big") for w in words)

	width, cells = art.title(BUTTON, HINT)
	made, heads, behind = {}, b"", b""
	for word in MENU:
		if word not in made:
			made[word] = (*art.title(word, HINT), len(behind) // 32)
			behind += made[word][1]
		heads += head(made[word][0], made[word][2])
	return head(width, 0) + cells + heads + behind


def build(out):
	"""Writes rain.bin, unless the one there is newer than what draws it."""
	path, sources = Path(out) / "rain.bin", [Path(__file__).parent / name for name in ("rain.py", "art.py", "shapes.py")]
	if path.is_file() and all(path.stat().st_mtime > s.stat().st_mtime for s in sources):
		return
	dots = floor()
	path.write_bytes(b"".join(art.face(letter, sign(letter)) for letter in LETTERS) + b"".join(c.to_bytes(2, "big") for c in colours()) +
		bytes(a << 4 | b for a, b in zip(dots[::2], dots[1::2])) + hint())


if __name__ == "__main__":
	folder = Path(sys.argv[1])
	folder.mkdir(parents=True, exist_ok=True)
	build(folder)
	table = [tuple((c >> s & 31) * 8 for s in (0, 5, 10)) for c in colours()]
	(folder / "floor.ppm").write_bytes(b"P6 %d %d 255\n" % (WIDTH, HEIGHT) + bytes(v for d in floor() for v in table[d]))
