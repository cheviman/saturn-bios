#!/usr/bin/env python3
"""
Name:         fall.py
Description:  The start's cubes: they fall on the water, bounce and hit one another, and then each hops to its place in the
              menu's row; and the menu's tosses, that send them up from the row and back to it. All of it is worked out here once, and the ROM plays it back.
Version:      0.1.0
Created:      29-12-2026
Modified:     29-12-2026
Author:       Sebastian Toyos

A cube is a unit's side, of mass 1. What touches is pushed apart by a spring with a damper at each point of contact (the
corners, and points along the edges), with friction, in steps far shorter than a frame. Only sums, products and square roots:
IEEE 754 gives them alike on every machine, so every machine builds the same ROM.

take() and toss() return the frames, each with every cube's position and rotation (a quaternion, w first).
"""

import random
from math import sqrt

CUBES, FRAMES, HOP = 6, 200, 34
SEED = 12
TOSS_FRAMES, TOSS_SEEDS = 176, (27, 24)	# one for each side
STEPS = 24			# in a frame
SPACING, DEPTH = 1.06, 6.2	# the row's
WALLS = 3.1, 5.2, 7.4		# they stay this near the middle, and between these depths
CORE = 0.98			# no two middles are nearer than a side, less what a contact gives
STIFF, DAMP, RUB, GRAVITY = 5200.0, 13.0, 0.45, 13.0

EDGE = (-0.5, -0.17, 0.17, 0.5)
POINTS = sorted({tuple(p) for a in range(3) for t in EDGE for u in (-0.5, 0.5) for v in (-0.5, 0.5)
	for p in [[t if i == a else (u if i == (a + 1) % 3 else v) for i in range(3)]]})


def product(a, b):
	return (a[0] * b[0] - a[1] * b[1] - a[2] * b[2] - a[3] * b[3], a[0] * b[1] + a[1] * b[0] + a[2] * b[3] - a[3] * b[2],
		a[0] * b[2] - a[1] * b[3] + a[2] * b[0] + a[3] * b[1], a[0] * b[3] + a[1] * b[2] - a[2] * b[1] + a[3] * b[0])


def unit(q):
	n = sqrt(sum(v * v for v in q))
	return tuple(v / n for v in q)


def matrix(q):
	w, x, y, z = q
	return ((1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)),
		(2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)),
		(2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)))


class Cube:
	def __init__(self, rng, i, order):
		self.p = [(order - 2.5) * 0.95 + rng.uniform(-0.2, 0.2), 4.6 + i * 1.25, rng.uniform(5.8, 6.7)]
		self.v = [rng.uniform(-0.8, 0.8), -2.0, rng.uniform(-0.5, 0.5)]
		self.q = unit([rng.uniform(-1, 1) for _ in range(4)])
		self.w = [rng.uniform(-4, 4) for _ in range(3)]

	def ready(self):
		self.m = matrix(self.q)
		m, p = self.m, self.p
		self.arms = [(m[0][0] * a + m[0][1] * b + m[0][2] * c, m[1][0] * a + m[1][1] * b + m[1][2] * c, m[2][0] * a + m[2][1] * b + m[2][2] * c)
			for a, b, c in POINTS]
		self.f, self.t = [0.0, -GRAVITY, 0.0], [0.0, 0.0, 0.0]

	def speed(self, r):
		v, w = self.v, self.w
		return (v[0] + w[1] * r[2] - w[2] * r[1], v[1] + w[2] * r[0] - w[0] * r[2], v[2] + w[0] * r[1] - w[1] * r[0])

	def push(self, r, f):
		for i in range(3):
			self.f[i] += f[i]
		self.t[0] += r[1] * f[2] - r[2] * f[1]
		self.t[1] += r[2] * f[0] - r[0] * f[2]
		self.t[2] += r[0] * f[1] - r[1] * f[0]

	def move(self, dt, calm):
		for i in range(3):
			self.v[i] = (self.v[i] + self.f[i] * dt) * calm
			self.w[i] = (self.w[i] + self.t[i] * 6 * dt) * calm	# a unit cube's inertia is a sixth
			self.p[i] += self.v[i] * dt
		d = product((0.0, *self.w), self.q)
		self.q = unit([a + b * dt / 2 for a, b in zip(self.q, d)])


def touch(deep, n, v):
	"""The force at a point `deep` inside, pushed towards n, that moves at v against the other."""
	along = v[0] * n[0] + v[1] * n[1] + v[2] * n[2]
	force = max(0.0, STIFF * deep - DAMP * along)
	slide = [v[i] - along * n[i] for i in range(3)]
	fast = sqrt(slide[0] ** 2 + slide[1] ** 2 + slide[2] ** 2)
	rub = min(RUB * force / fast, 12.0) if fast > 1e-9 else 0.0
	return [force * n[i] - rub * slide[i] for i in range(3)]


def step(cubes, dt, calm):
	for c in cubes:
		c.ready()
	for c in cubes:
		x, y, z = c.p
		near = abs(x) > WALLS[0] - 0.9 or z < WALLS[1] + 0.9 or z > WALLS[2] - 0.9
		if y < 0.9 or near:
			for r in c.arms:
				if y + r[1] < 0:
					c.push(r, touch(-(y + r[1]), (0.0, 1.0, 0.0), c.speed(r)))
				if near:
					for deep, n in ((x + r[0] - WALLS[0], (-1.0, 0.0, 0.0)), (-WALLS[0] - x - r[0], (1.0, 0.0, 0.0)),
						(z + r[2] - WALLS[2], (0.0, 0.0, -1.0)), (WALLS[1] - z - r[2], (0.0, 0.0, 1.0))):
						if deep > 0:
							c.push(r, touch(deep, n, c.speed(r)))
	for a in cubes:
		for b in cubes:
			if a is b:
				continue
			d = [a.p[i] - b.p[i] for i in range(3)]
			apart = d[0] * d[0] + d[1] * d[1] + d[2] * d[2]
			if apart > 3.0:
				continue
			if apart < CORE * CORE:
				# Two edges that cross have no point of one inside the other: the balls in the cubes push each other then.
				apart = sqrt(apart)
				n = (d[0] / apart, d[1] / apart, d[2] / apart)
				a.push((0.0, 0.0, 0.0), touch((CORE - apart) * 4, n, [a.v[k] - b.v[k] for k in range(3)]))
			m = b.m
			for r in a.arms:
				e = (d[0] + r[0], d[1] + r[1], d[2] + r[2])
				u = [m[0][i] * e[0] + m[1][i] * e[1] + m[2][i] * e[2] for i in range(3)]
				deep = [0.5 - abs(v) for v in u]
				if min(deep) <= 0:
					continue
				i = deep.index(min(deep))
				side = 1.0 if u[i] > 0 else -1.0
				n = (m[0][i] * side, m[1][i] * side, m[2][i] * side)
				va, vb = a.speed(r), b.speed(e)
				f = touch(deep[i], n, [va[k] - vb[k] for k in range(3)])
				a.push(r, f)
				b.push(e, [-v for v in f])
	for c in cubes:
		c.move(dt, calm)


def turns():
	"""The 24 rotations that leave a cube as it was."""
	h = sqrt(0.5)
	found = [(1.0, 0.0, 0.0, 0.0)]
	for q in found:
		for t in ((h, h, 0.0, 0.0), (h, 0.0, h, 0.0), (h, 0.0, 0.0, h)):
			new = product(q, t)
			if not any(abs(sum(a * b for a, b in zip(new, f))) > 0.99 for f in found):
				found.append(new)
	return found


def run(cubes, count, still):
	"""Their next frames; from the frame `still` on, what is left of the rocking dies."""
	frames = []
	for n in range(count):
		frames.append([(tuple(c.p), c.q) for c in cubes])
		for _ in range(STEPS):
			step(cubes, 1 / 60 / STEPS, 0.9999 if n < still else 0.999)
	return frames


def place(i):
	return ((i - (CUBES - 1) / 2) * SPACING, 0.5, DEPTH)


def hop(last):
	"""From where they were left, each to its place and upright, one after another."""
	out = []
	for n in range(1, HOP + 1):
		row = []
		for i, (p, q) in enumerate(last):
			t = min(1.0, max(0.0, (n - i * 2) / (HOP - 2 * CUBES)))
			s = t * t * (3 - 2 * t)
			at = [a + (b - a) * s for a, b in zip(p, place(i))]
			at[1] += 2.2 * t * (1 - t)
			sign = 1.0 if q[0] > 0 else -1.0
			row.append((tuple(at), unit([a * sign + (b - a * sign) * s for a, b in zip(q, (1.0, 0.0, 0.0, 0.0))])))
		out.append(row)
	return out


def toss(side, seed=None):
	"""The row sent up, more to one side: 0 to the left, 1 to the right. Every cube ends in the place it had."""
	rng = random.Random(TOSS_SEEDS[side] if seed is None else seed)
	cubes = [Cube(rng, 0, 0) for _ in range(CUBES)]
	for i, c in enumerate(cubes):
		c.p, c.q = list(place(i)), (1.0, 0.0, 0.0, 0.0)
		c.v = [(side * 2 - 1) * rng.uniform(0.2, 1.6) + rng.uniform(-0.8, 0.8), rng.uniform(6.2, 9.0), rng.uniform(-0.7, 0.7)]
		c.w = [rng.uniform(-6, 6) for _ in range(3)]
	frames = run(cubes, TOSS_FRAMES - HOP, 95)
	return frames + hop(frames[-1])


def take(seed=SEED):
	rng = random.Random(seed)
	order = list(range(CUBES))
	rng.shuffle(order)
	cubes = [Cube(rng, i, order[i]) for i in range(CUBES)]
	frames = run(cubes, FRAMES - HOP, 110)
	# From left to right as they were left. Every face of a cube is the same: its rotation is told so that it ends the nearest to
	# upright, all along.
	last, places = frames[-1], sorted(range(CUBES), key=lambda i: frames[-1][i][0][0])
	out, same = [[] for _ in frames], turns()
	for i in places:
		turn = max(same, key=lambda t: abs(product(last[i][1], t)[0]))
		sign = 1.0 if product(last[i][1], turn)[0] > 0 else -1.0
		for n, frame in enumerate(frames):
			out[n].append((frame[i][0], tuple(v * sign for v in product(frame[i][1], turn))))
	return out + hop(out[-1])


if __name__ == "__main__":
	# Which seeds do: python assets/fall.py <0 or 1, the toss's side> <seed>...
	import sys
	for seed in map(int, sys.argv[2:]):
		frames = toss(int(sys.argv[1]), seed)
		end, before = frames[TOSS_FRAMES - HOP - 1], frames[TOSS_FRAMES - HOP - 5]
		x = [p[0] for p, _ in end]
		print(seed, "in order" if x == sorted(x) else "crossed", f"moving {max(abs(a - b) for (p, _), (o, _) in zip(end, before) for a, b in zip(p, o)):.4f},",
			f"least upright {min(abs(q[0]) for _, q in end):.2f}, highest {max(p[1] for f in frames for p, _ in f):.2f}, piled {sum(p[1] > 0.9 for p, _ in end)},",
			f"nearest {min(sqrt(sum((a - b) ** 2 for a, b in zip(f[i][0], f[j][0]))) for f in frames[:-HOP] for i in range(CUBES) for j in range(i)):.3f}",
			f"hop's {min(sqrt(sum((a - b) ** 2 for a, b in zip(f[i][0], f[j][0]))) for f in frames[-HOP:] for i in range(CUBES) for j in range(i)):.3f}",
			f"widest {max(abs(p[0]) for f in frames for p, _ in f):.2f}", flush=True)
