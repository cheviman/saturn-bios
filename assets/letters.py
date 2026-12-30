#!/usr/bin/env python3
"""
Name:         letters.py
Description:  The titles' letters (art.py) at two sizes to write with, each as wide as it is: what the failures' screen says (boot.c,
              letters.c). Capitals only: a small one is written with its capital's.
Version:      0.1.0
Created:      30-12-2026
Modified:     30-12-2026
Author:       Sebastian Toyos

build.py calls build(), which writes letters.bin for start.S: for each of SIZES, how far apart its lines are and how many rows a letter
has, a byte each, and where the next size begins, a word; for each code of texts.py's from 20H to FFH, where its dots are from this size's start, a word,
how far the next letter goes and the bytes a row takes, a byte each; and the dots, 2 bits each, from 0, nothing, to 3, the letter.

    python assets/letters.py <folder>		also writes every letter there as a .ppm picture, to look at them
"""

import math
import sys
import unicodedata
from pathlib import Path

import art
import texts
from shapes import bar, rounded

SIZES = (0.64, 0.98)			# against a title's
LARGE, SMALL = 1, 0
FIRST, LAST = 0x20, 0xFF
ABOVE, BELOW = 4.8, 3.2			# what an accent and a comma take over and under a capital, in a title's dots
GAP, SPACE, LEAD = 2.3, 6.0, 1.5	# between letters, a space's, and between lines
W, H, M, R = 10.5, art.CAP, art.CAP / 2, 3.6
OVER = {"\u0300": [(-2, -4.2), (0.6, -2.6)], "\u0301": [(-0.6, -2.6), (2, -4.2)], "\u0302": [(-2.8, -2.6), (0, -4.3), (2.8, -2.6)],
	"\u0303": [(-3.2, -2.7), (-1.2, -3.9), (1.2, -2.7), (3.2, -3.9)]}
LITTLE = {"ァ": "ア", "ゥ": "ウ", "ャ": "ヤ", "ョ": "ヨ"}


def dot(x, y):
	return [(x, y), (x, y + 0.1)]


# What the titles don't have: as art.py's strokes().
MORE = {
	"B": (W, [([(0, M), (0, 0), (W - 0.8, 0), (W - 0.8, M), (0, M)], 2.6), ([(0, M), (W, M), (W, H), (0, H), (0, M)], 2.8)]),
	"F": (9, [([(9, 0), (0, 0), (0, H)], 0.5), ([(0, M), (7.6, M)], 0)]),
	"W": (13, [([(0, 0), (0, H), (13, H), (13, 0)], R), ([(6.5, 0), (6.5, H)], 0)]),
	"X": (W, [([(0, 0), (W, H)], 0), ([(W, 0), (0, H)], 0)]),
	"Y": (11, [([(0, 0), (5.5, 6.4), (11, 0)], 0), ([(5.5, 6.4), (5.5, H)], 0)]),
	"0": (9, [([(4.5, 0), (9, 0), (9, H), (0, H), (0, 0), (4.5, 0)], 4)]),
	"1": (3.4, [([(0, 2.6), (3.4, 0), (3.4, H)], 0.3)]),
	"2": (9, [([(0, 0), (9, 0), (9, M), (0, M), (0, H), (9, H)], 2.6)]),
	"3": (9, [([(0, 0), (9, 0), (9, H), (0, H)], R), ([(1.6, M), (9, M)], 0)]),
	"4": (9.6, [([(6.8, H), (6.8, 0), (0, 8.6), (9.6, 8.6)], 0.4)]),
	"5": (9, [([(9, 0), (0, 0), (0, 5), (9, 5), (9, H), (0, H)], 2.4)]),
	"6": (9, [([(8.4, 0), (0, 0), (0, H), (9, H), (9, 5.4), (0, 5.4)], 3)]),
	"7": (9, [([(0, 0), (9, 0), (3, H)], 0.5)]),
	"8": (9, [([(4.5, 0), (8.6, 0), (8.6, 5.6), (0.4, 5.6), (0.4, 0), (4.5, 0)], 2.6), ([(4.5, 5.6), (9, 5.6), (9, H), (0, H), (0, 5.6), (4.5, 5.6)], 2.8)]),
	"9": (9, [([(0.6, H), (9, H), (9, 0), (0, 0), (0, 6.6), (9, 6.6)], 3)]),
	".": (0.2, [(dot(0.1, H - 0.2), 0)]), ",": (0.8, [([(0.8, H - 0.4), (0, H + 2)], 0)]), ":": (0.2, [(dot(0.1, 3.6), 0), (dot(0.1, H - 1.4), 0)]),
	"'": (0.4, [([(0.4, -0.2), (0, 2.4)], 0)]), "-": (5, [([(0, 6.4), (5, 6.4)], 0)]), "/": (6, [([(6, -0.6), (0, H + 0.6)], 0)]),
	"。": (3.2, [([(1.6, 9), (3.2, 9), (3.2, H + 0.2), (0, H + 0.2), (0, 9), (1.6, 9)], 1.5)]), "、": (2, [([(0, 9.4), (2, H)], 0)]),
	"゛": (3.6, [([(0, 0.2), (1.1, 2.4)], 0), ([(2.5, -0.5), (3.6, 1.7)], 0)]),
	"ウ": (W, [([(5.2, -0.4), (5.2, 2.6)], 0), ([(0.4, 6), (0.4, 2.6), (10.2, 2.6), (9, 8), (4, H)], 0)]),
	"エ": (W, [([(1, 1.5), (9.5, 1.5)], 0), ([(5.25, 1.5), (5.25, 10.8)], 0), ([(0, 10.8), (W, 10.8)], 0)]),
	"キ": (W, [([(0.8, 3.6), (9.4, 2.4)], 0), ([(0, 7.6), (W, 6.4)], 0), ([(4.2, 0), (6.2, H)], 0)]),
	"ケ": (W, [([(3, 0), (0, 5.6)], 0), ([(2.2, 3), (W, 3)], 0), ([(7, 3), (6.4, 8), (3, H)], 0)]),
	"サ": (W, [([(0, 3.6), (W, 3.6)], 0), ([(2.9, 0.4), (2.9, 7.4)], 0), ([(7.7, 0), (7.7, 6), (6.6, 9.4), (3.6, H)], 0)]),
	"シ": (W, [([(1.4, 0.6), (4, 2.2)], 0), ([(0, 4.4), (2.8, 6)], 0), ([(0.6, H), (6.4, 9.4), (W, 3)], 0)]),
	"チ": (W, [([(9, 0), (5.4, 1.4), (1.2, 1.8)], 0), ([(0, 5.2), (W, 5.2)], 0), ([(5.4, 1.4), (5.4, 6), (4.6, 9.2), (1.6, H)], 0)]),
	"ツ": (W, [([(0.2, 1), (1.6, 4.4)], 0), ([(4.4, 0.4), (5.6, 3.8)], 0), ([(W, 0.8), (8.4, 7.4), (2.6, H)], 0)]),
	"ナ": (W, [([(0, 3.6), (W, 3.6)], 0), ([(5.6, 0), (5.6, 5), (4.6, 9), (1.4, H)], 0)]),
	"ノ": (9, [([(9, 0), (6.6, 6.6), (0, H)], 0)]),
	"ハ": (W, [([(3, 2), (2.4, 6.4), (0, H)], 0), ([(7, 1.6), (9, 6), (W, H)], 0)]),
	"ヘ": (W, [([(0, 7), (3.6, 3), (W, 9.6)], 0)]),
	"マ": (W, [([(0, 1.4), (W, 1.4), (8, 5), (4.8, 8.2)], 0), ([(3, 6), (6.6, 11.2)], 0)]),
	"ミ": (9.6, [([(1.2, 0.4), (9, 2.4)], 0), ([(1.6, 4.6), (8.4, 6.4)], 0), ([(0, 9), (9.6, H)], 0)]),
	"ム": (W, [([(4.6, 0), (1.2, 10.8), (9.6, 9.8)], 0), ([(7.4, 6), (W, H)], 0)]),
	"モ": (W, [([(1, 1), (9.5, 1)], 0), ([(0, 5.4), (W, 5.4)], 0), ([(4.4, 1), (4.4, 11.4), (10, 11.4)], 2)]),
	"ヤ": (W, [([(0, 4.6), (W, 2.8), (7.8, 6.6)], 0), ([(2.8, 0.4), (5.4, H)], 0)]),
	"ヨ": (9.6, [([(0.4, 0.8), (9.6, 0.8), (9.6, 11.4), (0, 11.4)], 0.5), ([(1, 6), (9.6, 6)], 0)]),
	"リ": (8.2, [([(0.2, 0.4), (0.2, 7)], 0), ([(8.2, 0), (8.2, 6), (7, 9.4), (3.4, H)], 0)]),
	"ル": (W, [([(2.8, 0.6), (2.6, 7), (0, H)], 0), ([(6.2, 0.2), (6.2, 11.4), (W, 7.4)], 0)]),
	"レ": (9, [([(0.4, 0), (0.4, 11.4), (9, 5.6)], 0)]),
	"ワ": (10, [([(0.4, 5.6), (0.4, 1), (10, 1), (8.8, 7), (4, H)], 0)]),
	"ヲ": (10, [([(0.2, 1), (10, 1), (8.8, 7), (4, H)], 0), ([(0.6, 4.9), (9.4, 4.9)], 0)]),
}


def strokes(c):
	"""As art.py's, or None for what isn't drawn. An accent goes over a letter that keeps its height."""
	if c in MORE:
		return MORE[c]
	if c in LITTLE:
		width, lines = strokes(LITTLE[c])
		return width * 0.76, [([(x * 0.76, H - (H - y) * 0.7) for x, y in points], r * 0.7) for points, r in lines]
	plain = unicodedata.normalize("NFD", c)
	if len(plain) == 2 and plain[0] < "\x7f":
		width, lines = strokes(plain[0])
		if plain[1] == "\u0308":
			return width, lines + [(dot(width / 2 + x, -3.6), 0) for x in (-2.5, 2.5)]
		return (width, lines + [([(width / 2 + x, y) for x, y in OVER[plain[1]]], 0)]) if plain[1] in OVER else None
	try:
		return art.strokes(c)
	except KeyError:
		return None


def letter(c, size):
	"""(how far the next one goes, its rows of dots from 0 to 3), or None."""
	made = strokes(c)
	rows = math.ceil((ABOVE + H + BELOW) * size)
	if c == " ":
		return round(SPACE * size), [[] for _ in range(rows)]
	if not made:
		return None
	width, lines = made
	parts, left = [], art.PEN + 0.4
	for points, r in lines:
		path = rounded(points, r) if r else points
		parts += [bar(*((v + o) * size for p in (a, b) for v, o in zip(p, (left, ABOVE))), art.PEN * size) for a, b in zip(path, path[1:]) if math.dist(a, b) > 1e-6]
	wide = math.ceil((width + 2 * left) * size)
	dots = [[round(3 * min(1, max(0, 0.5 - min(p(x + 0.5, y + 0.5) for p in parts)))) for x in range(wide)] for y in range(rows)]
	return round((width + 2 * art.PEN + GAP) * size), dots


def letters(size):
	return {code: made for code in range(FIRST, LAST + 1) for c in [texts.NAMED.get(code, chr(code) if code < 0x7F else None)] if c and not c.islower()
		and (made := letter(c, SIZES[size]))}


def line(size):
	return math.ceil((ABOVE + H + BELOW + LEAD) * SIZES[size])


def missing(text, drawn):
	return {c for c in texts.encoded(text.upper()) if c not in drawn}


def made(size, last):
	drawn = letters(size)
	for _, row in texts.rows():
		if "START: MENU" == row[0] or _ > 36 or row[0] != row[0].upper():	# the failures' texts
			assert not any(missing(t, drawn) for t in row), [t for t in row if missing(t, drawn)]
	assert not missing("0123456789ABCDEF GITHUB.COM/CHEVIMAN/SATURN-BIOS", drawn)
	heads, dots, start = b"", b"", 4 + (LAST + 1 - FIRST) * 4
	for code in range(FIRST, LAST + 1):
		wide, rows = drawn.get(code, (0, []))
		width = (len(rows[0]) + 3) // 4 if rows else 0
		heads += (start + len(dots)).to_bytes(2, "big") + bytes((wide, width))
		for row in rows:
			row = row + [0] * (width * 4 - len(row))
			dots += bytes(row[i] << 6 | row[i + 1] << 4 | row[i + 2] << 2 | row[i + 3] for i in range(0, width * 4, 4))
	dots += bytes(-len(dots) % 4)
	rows = len(next(iter(drawn.values()))[1])
	return bytes((line(size), rows)) + (0 if last else start + len(dots)).to_bytes(2, "big") + heads + dots


def build(out):
	"""Writes letters.bin, unless the one there is newer than what draws it."""
	path, sources = Path(out) / "letters.bin", [Path(__file__).parent / name for name in ("letters.py", "art.py", "shapes.py", "texts.py")]
	if path.is_file() and all(path.stat().st_mtime > s.stat().st_mtime for s in sources):
		return
	path.write_bytes(b"".join(made(size, size == len(SIZES) - 1) for size in range(len(SIZES))))


if __name__ == "__main__":
	folder = Path(sys.argv[1])
	folder.mkdir(parents=True, exist_ok=True)
	build(folder)
	wide, high, board = 480, 0, []
	for size in range(len(SIZES)):
		x, y = 0, len(board)
		board += [[0] * wide for _ in range(line(size) * 12)]
		for step, rows in letters(size).values():
			if x + 24 > wide:
				x, y = 0, y + line(size)
			for j, row in enumerate(rows):
				for i, d in enumerate(row):
					board[y + j][x + i] = max(d, board[y + j][x + i])
			x += step
	(folder / "letters.ppm").write_bytes(b"P6 %d %d 255\n" % (wide, len(board)) + bytes(d * 85 for row in board for d in row for _ in range(3)))
