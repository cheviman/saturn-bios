#!/usr/bin/env python3
"""
Name:         cd.py
Description:  Draws the music player's disc, by arithmetic: one half white, with a small planet on it, and the other blue, its ring of
              clear plastic and its hole. Sebas asked for the Dreamcast player's, in blue: only its two halves are taken from it.
Version:      0.1.0
Created:      29-12-2026
Modified:     29-12-2026
Author:       Sebastian Toyos

build.py calls build(), which writes cd.bin for start.S: SIZE by SIZE dots of 4 bits. Code 0 is nothing, 1 the edge, the STEPS
from FIRST on go from blue to white, and then the plastic, its line, its groove and the planet's gold; music.c has the colours.

    python assets/cd.py <folder>		also writes it there as a .ppm picture, to look at it
"""

import math
import sys
from pathlib import Path

SIZE = 128
EDGE, FIRST, STEPS, PLASTIC, LINE, GROOVE, GOLD = 1, 2, 10, 12, 13, 14, 15
HOLE, HUB, INSIDE, OUTSIDE = 0.12, 0.27, 0.295, 0.965	# of the disc's radius
FINE = 4	# each dot is the mean of FINE by FINE
MARK = (0.0, -0.62)	# the planet's middle, on the white half


def planet(x, y):
	"""The mark on the white half, menu's planet: "gold", how white it is, or None outside it."""
	x, y = x - MARK[0], y - MARK[1]
	turn = math.radians(-20)
	along, over = x * math.cos(turn) + y * math.sin(turn), y * math.cos(turn) - x * math.sin(turn)
	ring = math.hypot(along / 0.27, over / 0.085)
	if 0.78 < ring < 1 and (over > 0 or math.hypot(x, y) > 0.135):	# in front of it below, behind it above
		return 0.1
	return "gold" if math.hypot(x, y) < 0.135 else None


def dot(px, py):
	x, y = (px + 0.5) / (SIZE / 2) - 1, (py + 0.5) / (SIZE / 2) - 1
	r = math.hypot(x, y)
	if r > 0.995 or r < HOLE:
		return 0
	if r > OUTSIDE:
		return EDGE
	if r < HOLE + 0.03 or HUB < r < INSIDE:
		return LINE
	if r < HUB:
		return GROOVE if abs(r - 0.20) < 0.012 else PLASTIC
	white, gold = 0, 0
	for i in range(FINE):
		for j in range(FINE):
			u, v = (px + (i + 0.5) / FINE) / (SIZE / 2) - 1, (py + (j + 0.5) / FINE) / (SIZE / 2) - 1
			there = planet(u, v)
			gold += there == "gold"
			white += there if isinstance(there, float) else v < 0	# one half white and the other blue
	return GOLD if gold * 2 > FINE * FINE else FIRST + round(white / FINE ** 2 * (STEPS - 1))


def build(out):
	path = Path(out) / "cd.bin"
	if path.is_file() and path.stat().st_mtime > Path(__file__).stat().st_mtime:
		return
	dots = [dot(x, y) for y in range(SIZE) for x in range(SIZE)]
	path.write_bytes(bytes(dots[i] << 4 | dots[i + 1] for i in range(0, len(dots), 2)))


if __name__ == "__main__":
	folder = Path(sys.argv[1])
	folder.mkdir(parents=True, exist_ok=True)
	build(folder)
	made = (folder / "cd.bin").read_bytes()
	table = {0: (20, 20, 50), EDGE: (10, 40, 120), PLASTIC: (150, 170, 200), LINE: (90, 110, 160), GROOVE: (120, 150, 210), GOLD: (230, 160, 60)}
	for i in range(STEPS):
		table[FIRST + i] = tuple(int(a + (b - a) * i / (STEPS - 1)) for a, b in zip((8, 60, 230), (250, 252, 255)))
	(folder / "cd.ppm").write_bytes(b"P6 %d %d 255\n" % (SIZE, SIZE) + bytes(v for b in made for d in (b >> 4, b & 15) for v in table[d]))
