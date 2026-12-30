"""
Name:         shapes.py
Description:  The shapes art.py and pads.py draw with: each a function that gives a point's distance to its edge, below 0 inside.
Version:      0.1.0
Created:      29-12-2026
Modified:     29-12-2026
Author:       Sebastian Toyos
"""

import math


def circle(cx, cy, r):
	return lambda x, y: math.hypot(x - cx, y - cy) - r


def box(cx, cy, w, h, r=1.5):
	"""Half its width and half its height, with round corners."""
	def distance(x, y):
		dx, dy = abs(x - cx) - w + r, abs(y - cy) - h + r
		return math.hypot(max(dx, 0), max(dy, 0)) + min(max(dx, dy), 0) - r
	return distance


def bar(x0, y0, x1, y1, r):
	def distance(x, y):
		t = ((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / ((x1 - x0) ** 2 + (y1 - y0) ** 2)
		t = min(1, max(0, t))
		return math.hypot(x - x0 - t * (x1 - x0), y - y0 - t * (y1 - y0)) - r
	return distance


def join(*parts, soft=8):
	"""One shape of several, their joints filled in."""
	def distance(x, y):
		d = parts[0](x, y)
		for part in parts[1:]:
			e = part(x, y)
			h = max(soft - abs(d - e), 0) / soft
			d = min(d, e) - h * h * soft / 4
		return d
	return distance


def cut(*lines):
	"""What is on the inner side of every line: (a point of it, its way out)."""
	def distance(x, y):
		return max(((x - px) * nx + (y - py) * ny) / math.hypot(nx, ny) for px, py, nx, ny in lines)
	return distance


def less(shape, *holes):
	return lambda x, y: max(shape(x, y), *(-h(x, y) for h in holes))


def oval(cx, cy, a, b, turn=0.0):
	"""Its two half lengths, the first one turned that many degrees. The distance is near enough, and exact on the edge."""
	c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))

	def distance(x, y):
		u, v = (x - cx) * c + (y - cy) * s, (y - cy) * c - (x - cx) * s
		k, slope = math.hypot(u / a, v / b), math.hypot(u / (a * a), v / (b * b))
		return k * (k - 1) / slope if slope > 1e-9 else -min(a, b)
	return distance


def smooth(points, steps=3):
	"""A curve through every point of a closed line (Catmull and Rom's)."""
	out, n = [], len(points)
	for i in range(n):
		a, b, c, d = (points[(i + k) % n] for k in (-1, 0, 1, 2))
		for step in range(steps):
			t = step / steps
			out.append(tuple(0.5 * (2 * b[j] + (c[j] - a[j]) * t + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t * t + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * t ** 3) for j in (0, 1)))
	return out


def traced(points):
	"""What a closed line holds. Its distances are worked out once a dot, as they are asked, and in between by halves."""
	lines, known = list(zip(points, points[1:] + points[:1])), {}

	def corner(x, y):
		if (x, y) not in known:
			near, inside = 1e9, False
			for (ax, ay), (bx, by) in lines:
				dx, dy = bx - ax, by - ay
				t = min(1, max(0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
				near = min(near, (x - ax - t * dx) ** 2 + (y - ay - t * dy) ** 2)
				if (ay > y) != (by > y) and x < ax + (y - ay) * dx / dy:
					inside = not inside
			known[x, y] = -math.sqrt(near) if inside else math.sqrt(near)
		return known[x, y]

	def distance(x, y):
		i, j = math.floor(x), math.floor(y)
		u, v = x - i, y - j
		return (corner(i, j) * (1 - u) + corner(i + 1, j) * u) * (1 - v) + (corner(i, j + 1) * (1 - u) + corner(i + 1, j + 1) * u) * v
	return distance


def whole(*parts):
	return lambda x, y: min(p(x, y) for p in parts)


def rounded(points, r):
	"""The line with each corner turned by a curve."""
	out = [points[0]]
	for a, b, c in zip(points, points[1:], points[2:]):
		to_a, to_c = math.dist(a, b), math.dist(b, c)
		k = min(r, to_a / 2 if a != points[0] else to_a, to_c / 2 if c != points[-1] else to_c)
		p = [b[i] + (a[i] - b[i]) * k / to_a for i in (0, 1)]
		q = [b[i] + (c[i] - b[i]) * k / to_c for i in (0, 1)]
		for n in range(9):
			t = n / 8
			# A quarter of a circle, near enough: a cubic curve with its handles at 0.55.
			u = [p[i] + (b[i] - p[i]) * 0.55 for i in (0, 1)], [q[i] + (b[i] - q[i]) * 0.55 for i in (0, 1)]
			out.append(tuple((1 - t) ** 3 * p[i] + 3 * t * (1 - t) ** 2 * u[0][i] + 3 * t * t * (1 - t) * u[1][i] + t ** 3 * q[i] for i in (0, 1)))
	return out + [points[-1]]
