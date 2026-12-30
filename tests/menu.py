"""
Name:         menu.py
Description:  The menu and the dev option: what the disc's screen says against what the disc was made with, and what the
              controllers' screen names, draws and lights against what the emulator has plugged in and held down. Controls: a disc
              with no header, one with no volume, one of music; an empty port; every button alone, with no other one lit.
Version:      0.1.0
Created:      29-12-2026
Modified:     29-12-2026
Author:       Sebastian Toyos
"""

import struct
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import disc
from screen import COMES, DISC_READ, OPTIONS, PICTURE_X, PICTURE_Y, Console, art, buttons, pads, scripted, together

import rain as rain_art

NAME = b"A NAME OF MORE THAN ONE LINE, TO SEE IT CUT WHERE IT SHOULD BE"
FILES = 40
PAD = ["up", "down", "left", "right", "start", "a", "b", "c", "x", "y", "z", "l", "r"]
WHEEL = [b for b in PAD if b not in "lr"]
MD3 = PAD[:8]
MD6 = PAD[:11]
# What the emulator plugs in: the name and ID the screen must give, and the buttons that kind has.
KINDS = {
	"pad": ("SATURN PAD", "02", PAD), "pad3d": ("3D CONTROL PAD", "16", PAD), "wheel": ("ARCADE RACER WHEEL", "13", WHEEL),
	"mission": ("MISSION STICK", "15", PAD), "mission6": ("MISSION STICK, TWO", "19", PAD),
	"md3": ("MEGA DRIVE PAD, 3 BUTTONS", "E1", MD3), "md6": ("MEGA DRIVE PAD, 6 BUTTONS", "E2", MD6 + ["mode"]),
	"mouse": ("MOUSE", "E3", []), "keyboard": ("KEYBOARD", "34", PAD), "gun": ("VIRTUA GUN", "A0", []),
}
# Those of the ones whose buttons a Console can't press: by_input() does.
UNPRESSED = {"mouse": ["a", "b", "c", "start"], "gun": ["a", "start"]}
# Each axis's name on the screen, its column and row there, its bar's cells, the emulator's name for it, the part of the picture it
# moves and which way.
AXES = {
	"pad3d": [("X", 2, 23, 3, "ax", 0, 0), ("Y", 11, 23, 3, "ay", 0, 1), ("L", 20, 23, 3, "al", None, 0), ("R", 29, 23, 3, "ar", None, 0)],
	"wheel": [("W", 2, 23, 30, "wheel", None, 0)],
	"mission": [("X", 2, 23, 6, "ax", None, 0), ("Y", 14, 23, 6, "ay", None, 0), ("Z", 26, 23, 6, "az", None, 0)],
	"mission6": [("X", 2, 22, 6, "ax", None, 0), ("Y", 14, 22, 6, "ay", None, 0), ("Z", 26, 22, 6, "az", None, 0),
		("X", 2, 23, 6, "bx", None, 0), ("Y", 14, 23, 6, "by", None, 0), ("Z", 26, 23, 6, "bz", None, 0)],
}
PORTS_AT = 4


def behind(tools):
	"""The background where a controller is drawn."""
	dots = (Path(tools.rom).parent / "art.bin").read_bytes()[art.BACK_COLOURS * 2:]
	return b"".join(dots[(PICTURE_Y + y) * art.WIDTH + PICTURE_X:][:pads.WIDTH] for y in range(pads.HEIGHT))


def unpacked(tools):
	"""What pads.bin has: each kind's dots, and what moves."""
	made = (Path(tools.rom).parent / "pads.bin").read_bytes()
	out, head = {}, 4 + pads.PARTS * 8 + len(pads.BUTTONS) * pads.INKS * 2
	for i, kind in enumerate(pads.KINDS):
		at, dots = int.from_bytes(made[i * head:][:4], "big"), bytearray()
		while len(dots) < pads.WIDTH * pads.HEIGHT:
			n = made[at] & 0x7F if made[at] & 0x80 else 1
			at += made[at] >> 7
			dots += made[at:at + 1] * n
			at += 1
		out[kind] = bytes(dots)
	return out, {name: pads.moving(name) for name in pads.SHAPES}


def expected(back, made, kind, ways=()):
	"""The dots there must be: the kind's, with its parts moved by `ways`, a pair of -128 to 127 each, over the background."""
	(kinds, shapes), dots = made, bytearray()
	dots += kinds[kind]
	for (x, y, reach, shape), (across, down) in zip(pads.solids(kind)[1], list(ways) + [(0, 0)] * pads.PARTS):
		side = pads.SIDES[shape]
		x, y = x + (across * reach + 64 >> 7), y + (down * reach + 64 >> 7)
		for i, dot in enumerate(shapes[pads.SHAPES[shape]]):
			at, column = y - side // 2 + i // side, x - side // 2 + i % side
			if dot and 0 <= at < pads.HEIGHT and 0 <= column < pads.WIDTH:
				dots[at * pads.WIDTH + column] = dot
	return bytes(d + art.BACK_COLOURS if d else b for d, b in zip(dots, back))


def cases(tools):
	"""(name, function that returns [(ok, what)])."""
	program = tools.program("screen_program.c")
	content = program.ljust(4096, b"\0") + bytes(range(256)) * 8

	def make(name, ip=None, music=0, files=0, **how):
		ip = bytearray(ip or tools.ip())
		if ip[:16] == disc.GOOD_ID:
			ip[0x60:0xD0] = NAME.ljust(112)
		cue = disc.disc(tools.work / name, name, bytes(ip), content, **how)
		image = cue.with_suffix(".iso")
		data = bytearray(image.read_bytes())
		data[16 * disc.SECTOR + 40:16 * disc.SECTOR + 72] = b"VOLUME_OF_THE_TEST".ljust(32)
		root = b"".join(disc.record(f"FILE{i:02d}.BIN;1".encode(), 20, 1000 + i, 0) for i in range(files))
		at = 18 * disc.SECTOR + len(disc.record(b"\0", 18, disc.SECTOR, 2)) * 2
		if files:
			data[at:19 * disc.SECTOR] = root.ljust(19 * disc.SECTOR - at, b"\0")
		image.write_bytes(data)
		if music:
			sound = cue.with_name(f"{name}-music.bin")
			sound.write_bytes(bytes(2352 * 300))
			with cue.open("a", encoding="ascii") as f:
				for n in range(music):
					f.write(f'FILE "{sound.name}" BINARY\n  TRACK {n + 2:02d} AUDIO\n    INDEX 01 00:00:00\n')
		return cue, bytes(data)

	def has(screen, *texts):
		return [(t in screen.text, f"on the screen: {t}" + ("" if t in screen.text else f"\n{screen.text}")) for t in texts]

	def disc_pages():
		cue, image = make("menu-disc", music=2)
		with Console(tools, cue) as console:
			out = [(console.screen().title == "START", "START held at power on: the menu")]
			console.choose("DISC")
			screen = console.until("TRACKS  ")
			out += has(screen, "NAME      A NAME OF MORE THAN ONE LI", "          NE, TO SEE IT CUT WHERE IT", "           SHOULD BE",
				"MAKER     SEGA TP KAISHA-A", "PRODUCT   T-000000\n", "VERSION   V1.000\n", "DATE      20261229\n", "DISC      CD-1/1\n",
				"AREAS     JTUE\n            JAPAN ASIA AMERICA EUROPE\n", "CONTROLS  J\n            PAD\n", "LOADS AT  06004000  IP.BIN 00008000",
				"VOLUME    VOLUME_OF_THE_TEST")
			sectors = len(image) // disc.SECTOR
			console.press("right")
			tracks = console.screen()

			def time(frames):
				return f"{frames // 4500:02d}:{frames // 75 % 60:02d}:{frames % 75:02d}"
			out.append((tracks.title == "DISC", "its title"))
			out += has(tracks, f" 1     DATA   {time(150)}  {time(sectors)}", f" 2     AUDIO  {time(150 + sectors)}  {time(300)}",
				f" 3     AUDIO  {time(450 + sectors)}  {time(300)}")
			console.press("right")
			out += has(console.screen(), f"B.BIN;1{len(content):28}", "AAA                          FOLDER")
			console.press("a")
			console.run(60)
			folder = console.screen()
			out.append((folder.styled("lit") == ["FILES", "..", "FOLDER"], "a folder opens: its parent alone"))
			console.press("a")
			console.run(60)
			console.press("down", "a")
			console.run(60)
			out += [c for c in has(console.screen(), f"SECTOR     20 OF {sectors:5} ADDRESS 000AA",
				"000 " + " ".join(f"{b:02X}" for b in content[:8]))]
			console.press("right", "right")
			console.run(60)
			console.press("down", "down")
			out += has(console.screen(), "SECTOR     22", "148 48 49 4A 4B 4C 4D 4E 4F HIJKLMNO", "100 00 01 02 03 04 05 06 07 ........")
			console.press("b", "b")
			console.run(COMES)
			out.append((console.screen().title == "DISC", "back at the menu, on the cube it was"))
			console.press("left", "a")
			# From the menu to the disc's own program, which turns the back screen green.
			for _ in range(60):
				console.run(20)
				if console.memory(0x25E00000, 2) == b"\x83\xE0":
					break
			out.append((console.memory(0x25E00000, 2) == b"\x83\xE0", "START THE DISC starts it"))
			return out

	def many_files():
		with Console(tools, make("menu-files", files=FILES, before=False)[0]) as console:
			console.choose("DISC")
			console.until("TRACKS  ")
			console.press("right", "right")
			console.pad("down")
			console.run(24 + 4 * FILES + 10)	# held: it repeats down to the last one
			console.pad()
			console.run(3)
			screen = console.screen()
			return [(screen.styled("lit")[1:] == [f"FILE{FILES - 1}.BIN;1", str(1000 + FILES - 1)], "down held goes to the last file"),
				("FILE21" not in screen.text and "FILE22" in screen.text, "and the list has moved with it")]

	def wrong(name, texts, no, **how):
		with Console(tools, make(name, **how)[0]) as console:
			console.choose("DISC")
			screen = console.until("TRACKS  ")
			console.press("right", "right")
			return has(screen, *texts) + [(no not in screen.text, f"not on the screen: {no}")] + has(console.screen(), "FILES")

	def music():
		cue = tools.work / "menu-music" / "menu-music.cue"
		cue.parent.mkdir(exist_ok=True)
		cue.with_suffix(".bin").write_bytes(bytes(2352 * 600))
		cue.write_text(f'FILE "{cue.stem}.bin" BINARY\n  TRACK 01 AUDIO\n    INDEX 01 00:00:00\n', encoding="ascii")
		with Console(tools, cue) as console:
			console.choose("DISC")
			out = has(console.until("TRACKS  "), "AN AUDIO DISC")
			console.press("right", "right")
			out += has(console.screen(), "NO VOLUME, NO FILES")
			console.press("r")
			return out + has(console.screen(), "NO DATA TRACK")

	def after_failure():
		cue, _ = make("menu-failure", ip=tools.ip(ident=b"SEGA SEGAMEGACD "))
		with Console(tools, cue, start=False) as console:
			for _ in range(DISC_READ // 10):
				if console.memory(0x26000B00, 4) == b"\xB0\x07\x00\x03":	# bios.h's FAIL_WORD
					break
				console.run(10)
			console.run(30)
			out = [(console.memory(0x26000B00, 4) == b"\xB0\x07\x00\x03", "the disc doesn't start, and it is told (boot.py's failure-3 has the screen)")]
			out.append((console.memory(0x25E00000, 2) == b"\x83\xFF", "the failure's colour behind it"))
			console.press("start")
			screen = console.until("CHOOSE", 60)
			return out + [(screen.title == "START", "START: the menu")] + has(screen, "CHOOSE")

	def ports(kinds):
		"""Port 2 with each kind, port 1 with the pad that got here."""
		out, back, made = [], behind(tools), unpacked(tools)
		with Console(tools) as console:
			console.choose("CONTROLLERS")

			def look(frames=4):
				console.run(frames)
				return console.screen()

			console.pad(port=2, kind="none")
			screen = look()
			out.append((screen.styled("lit") == ["PORT 1"] and "PORT 2" in screen.styled("dim"), "port 1 is shown and nothing is in port 2"))
			out.append((console.picture() == (expected(back, made, "pad"), set()), "and its pad is the one drawn"))
			for kind in kinds:
				name, ident, names = KINDS[kind]
				console.pad(port=2, kind=kind)
				screen = look(8)
				row = " ".join(screen.rows[21 if kind == "mission6" else 22].split())
				out.append((row == f"{name} ID {ident}" and screen.styled("lit", [PORTS_AT]) == ["PORT 2"], f"{kind}: plugged in, it is the one shown: {row}"))
				rest = {f: 0x80 for *_, f, _, _ in AXES.get(kind, [])}
				if rest:
					console.pad(port=2, kind=kind, **rest)
					look()
				# One with no picture: the background is whole, and its buttons are in words.
				drawn = kind in pads.KINDS
				dots, lit = console.picture()
				lit = lit if drawn else look().named()
				out.append((dots == (expected(back, made, kind) if drawn else back) and not lit, f"{kind}: {'its picture is the one drawn' if drawn else 'no picture'}, with nothing lit: {lit}"))
				if not drawn:
					words = sorted(" ".join(look().rows[y] for y in (10, 12, 14)).split())
					out.append((words == sorted(b.upper() for b in names or UNPRESSED[kind]), f"{kind}: the buttons it has, and no others: {words}"))
				for button in names:
					console.pad(button, port=2, kind=kind, **rest)
					look()
					lit = console.picture()[1] if drawn else console.screen().named()
					out.append((lit == {button}, f"{kind}: {button} alone lights {lit}"))
				for i, (axis, x, y, cells, field, part, way) in enumerate(AXES.get(kind, [])):
					for value in (0, 0x40 + i, 0xFF):
						console.pad(port=2, kind=kind, **{**rest, field: value})
						screen = look()
						text, filled = screen.rows[y][x:x + 4], (value * cells * 8 + 128) // 256
						out.append((text == f"{axis} {value:02X}" and screen.bar(x + 5, y, cells) == filled,
							f"{kind}: {field} at {value:02X}: {text!r}, its bar at {screen.bar(x + 5, y, cells)} of {cells * 8}"))
						ways = [[0, 0] for _ in range(pads.PARTS)]
						if part is not None:
							ways[part][way] = value - 128
						out.append((console.picture()[0] == (expected(back, made, kind, ways) if drawn else back), f"{kind}: {field} at {value:02X}: the picture's part is where it says"))
			if "mission6" in kinds:
				# All it has moving a little every frame, as a hand does: the screen must keep up with it.
				console.pad(port=2, kind="mission6")
				look(8)			# plugged in again, it is drawn whole, which takes some frames
				before = console.frames()
				for i in range(20):
					console.pad(port=2, kind="mission6", **{f: 0x40 + i * 6 for f in ("ax", "ay", "az", "bx", "by", "bz")})
					console.run(1)
				out.append((console.frames() - before >= 19, f"mission6: {console.frames() - before} frames shown of 20 with both sticks moving"))
			# The one last touched, and not the one that is only there.
			console.pad("a")
			out.append((look().styled("lit") == ["PORT 1"] and console.picture()[1] == {"a"}, "a button of port 1's shows port 1's"))
			console.pad()
			console.pad("up", port=2, kind="pad")
			out.append((look(8).styled("lit") == ["PORT 2"] and console.picture()[1] == {"up"}, "one of port 2's, port 2's"))
			console.pad(port=2, kind="none")
			out.append((look(8).styled("lit") == ["PORT 1"], "unplugged, the one that is left"))
			console.pad(kind="none")
			screen = look(8)
			out.append((not screen.styled("lit") and console.picture()[0] == back, "with none, no picture and the background whole")), out.extend(has(screen, "PLUG A CONTROLLER IN"))
		return out

	def leaving():
		out = []
		with Console(tools) as console:
			console.choose("CONTROLLERS")
			for button, frames, stays in (("start", 130, True), ("b", 60, True), ("b", 100, False)):
				console.pad(button)
				console.run(frames)
				console.pad()
				console.run(COMES)
				out.append(((console.screen().title == "CONTROLLERS" and "PORT 1" in console.screen().text) == stays, f"{button} held {frames} frames {'stays' if stays else 'leaves'}"))
			colours = console.memory(0x25F00200, art.BACK_COLOURS * 2)
			out.append((colours == (Path(tools.rom).parent / "art.bin").read_bytes()[:art.BACK_COLOURS * 2], "and the background has its colours back"))
			return out + has(console.screen(), "CHOOSE")

	def by_input():
		cue, _ = make("menu-input")
		a, b = buttons()

		def one(name, fields, *checks, then=None):
			def job():
				screen = scripted(tools, f"menu-input-{name}", cue, fields, then=then)
				return [(ok(screen), f"{name}: {what}" + ("" if ok(screen) else f"\n{screen.text}\nlit {screen.styled('lit')}, pressed {screen.pressed}")) for what, ok in checks]
			return job

		def lit(*names):
			return f"lights {names}", lambda s: s.styled("lit", [PORTS_AT, 23]) == list(names)

		def pressed(*names):
			return f"shows {names} down", lambda s: s.named() | s.pressed == set(names)

		def says(text, at):
			return f"says {text}", lambda s: text in s.rows[at]

		def taps(port, kinds, down=None):
			"""Six connectors, and the one numbered `down` with its button down."""
			fields = {f"peripheral{port}": "6p"}
			for i, (kind, button) in enumerate(kinds):
				slot = f"{port}_{i + 1}"
				pa, pb = buttons(button) if button and i == down else (a, b)
				fields |= {f"peripheral{slot}": kind, f"pad{slot}a": pa, f"pad{slot}b": pb}
			return fields

		six = [("pad", "up"), ("pad3d", "z"), ("none", None), ("wheel", "start"), ("mouse", None), ("md6", "c")]
		full = [("pad", n) for n in ("up", "down", "left", "right", "a", "b")], [("mission6", n) for n in ("c", "x", "y", "z", "l", "r")]
		names = {"pad": "SATURN PAD", "pad3d": "3D CONTROL PAD", "wheel": "ARCADE RACER WHEEL", "md6": "MEGA DRIVE PAD, 6 BUTTONS", "mission6": "MISSION STICK, TWO"}
		mixed = [one(f"multitap-{i + 1}", taps(1, six), lit("PORT 1", str(i + 1)), pressed(button), says(names[kind], 22), says("PORT 1 1 2 3 4 5 6 PORT 2", PORTS_AT),
			("the empty connector is dim", lambda s: "3" in s.styled("dim", [PORTS_AT])), then=taps(1, six, i)) for i, (kind, button) in enumerate(six) if button]
		twelve = [one(f"twelve-{p + 1}-{i + 1}", taps(1, full[0]) | taps(2, full[1]), lit(f"PORT {p + 1}", str(i + 1)), pressed(button), says(names[kind], 22 - p),
			then=taps(1, full[0], i if p == 0 else None) | taps(2, full[1], i if p else None)) for p in (0, 1) for i, (kind, button) in enumerate(full[p])]
		return together([
			one("mouse", {"peripheral2": "mouse", "mouse2btn": 1, "mouse2dx": 5, "mouse2dy": -3}, lit("PORT 2"), pressed("a"), says("MOVES  X +05 Y -03", 23)),
			one("mouse-right", {"peripheral2": "mouse", "mouse2btn": 2}, pressed("b"), says("MOVES  X +00 Y +00", 23)),
			one("mouse-middle", {"peripheral2": "mouse", "mouse2btn": 4}, pressed("c")),
			one("mouse-start", {"peripheral2": "mouse", "mouse2btn": 8}, pressed("start")),
			one("gun", {"peripheral2": "gun", "gun2trigger": True}, pressed("a"), says("WHERE IT AIMS ISN'T READ", 23)),
			one("gun-start", {"peripheral2": "gun", "gun2start": True}, pressed("start")),
			one("keyboard", {"peripheral2": "keyboard", "key2": 0x1C, "key2make": True, "key2caps": True}, lit("PORT 2", "PRESSED", "CAPS"), says("KEY 1C", 23)),
			one("multitap-mouse", taps(1, six), lit("PORT 1", "5"), pressed("a"), says("MOUSE", 22), then=taps(1, six) | {"mouse1_5btn": 1}),
			*mixed, *twelve,
		])

	def cubes():
		"""The menu's cubes: the one chosen in its colour and the others grey, all the way round, at every frame."""
		def lit(console):
			"""Those whose face isn't grey: blue a good deal over red, and green between, in every grey one."""
			table = console.memory(0x25C02000, 32 * len(OPTIONS))
			faces = [int.from_bytes(table[i * 32 + 6:i * 32 + 8], "big") & 0x7FFF for i in range(len(OPTIONS))]
			return [OPTIONS[i] for i, face in enumerate(faces) if face != (19 << 10 | 11 << 5 | 8)]

		def drawn(console, first):
			"""The cubes in the order the VDP1 draws them, out of its list: a cube's faces have its colours' table (cubes.c)."""
			at = int.from_bytes(console.memory(0x25C00002, 2), "big") * 8	# where the list that is shown begins
			out, tables = [], console.memory(0x25C00000 + at, 0x0C00)
			for k in range(0, len(tables), 32):
				control, colour = (int.from_bytes(tables[k + n:k + n + 2], "big") for n in (0, 6))
				if control & 0x8000:
					return out
				if control & 15 == first and (cube := colour - 0x2000 // 8 >> 2 if first == 2 else (colour & 0x7FF) >> 3) not in out:
					out.append(cube)

		def inwards(order, chosen):
			"""Of the ones in the row, each is drawn after its neighbour farther from the middle, whose side it hides."""
			place = [order.index(i) for i in range(len(OPTIONS))]
			return all(place[a] < place[b] for a, b in ((0, 1), (1, 2), (5, 4), (4, 3)) if chosen not in (a, b))

		with Console(tools) as console:
			out = []
			for option in OPTIONS + OPTIONS[:1]:
				console.run(50)
				for what, kind in (("cubes", 2), ("reflections", 4)):
					order = drawn(console, kind)
					out.append((inwards(order, OPTIONS.index(option)), f"{option}: the {what} from the sides to the middle: {order}"))
				out.append((console.screen().title == option and lit(console) == [option], f"{option}: named, and the only one lit: {lit(console)}"))
				console.press("right")
			console.press("left", "left")
			console.run(50)
			out.append((console.screen().title == "SETTINGS", "to the left of the first is the last"))
			for key in "lr":
				console.press(key)
				console.run(60)
				out.append((lit(console) == OPTIONS and not console.screen().text.strip(), f"{key}: they are up, each in its colour: {lit(console)}"))
				console.run(200)
				out.append((console.screen().title == "SETTINGS" and lit(console) == ["SETTINGS"], f"{key}: and back, the same one chosen"))
			console.press("a")
			console.run(COMES)
			out += [(console.screen().title == "SETTINGS", "its screen")] + has(console.screen(), "AT POWER ON")
			console.press("b")
			console.run(COMES)
			before = console.frames()
			console.run(60)
			out.append((console.frames() - before == 60, f"{console.frames() - before} frames shown of 60"))
		# With no disc and START never pressed they fall, and are the menu by themselves; to start what isn't there says so.
		with Console(tools, start=False) as console:
			console.run(30)
			before = console.frames()
			console.run(150)
			out.append((console.frames() - before == 150, f"falling: {console.frames() - before} frames shown of 150"))
			out.append((not console.screen().text.strip() and not console.screen().title, "nothing written while they fall"))
			console.run(60)
			out.append((console.screen().title == "START", "no disc: the menu"))
			for option in OPTIONS[:2]:
				console.press("a")
				console.run(COMES)
				out += [(console.screen().title == option, f"no disc: {option} doesn't open")] + has(console.screen(), "NO DISC IN THE DRIVE")
				console.press("right")
				console.run(3)
			return out

	def rain():
		"""The start with a disc in: what falls, what is on the floor at the end, read out of the VDP1's list, and what comes after."""
		def sprites(console):
			"""The cubes' faces in the list that is shown: (the option's colours, its letter or "", the middle of it on the screen)."""
			at = int.from_bytes(console.memory(0x25C00002, 2), "big") * 8
			out, tables = [], console.memory(0x25C00000 + at, 0x1400)
			for k in range(0, len(tables), 32):
				control, _, _, colours, picture, _, *corners = struct.unpack_from(">HHHHHH8h", tables, k)
				if control & 0x8000:
					return out
				if control & 15 == 2:
					letter = picture * 8 - 0x7800
					out.append(((colours * 8 - 0x2000) // 32 % len(OPTIONS), rain_art.LETTERS[letter // 0x800] if letter >= 0 else "",
						sum(corners[::2]) / 4, sum(corners[1::2]) / 4))

		def named(faces):
			"""What the letters say, row by row and from the left."""
			letters = sorted((f for f in faces if f[1]), key=lambda f: f[3])
			rows = [sorted(letters[:8], key=lambda f: f[2]), sorted(letters[8:], key=lambda f: f[2])]
			return rows, " ".join("".join(f[1] for f in row) for row in rows)

		cue, _ = make("menu-rain")
		out, options, shown = [], set(), 0
		with Console(tools, cue, start=False) as console:
			for _ in range(100):		# the screen comes on
				console.run(1)
				if console.frames():
					break
			console.run(50)
			before = console.frames()
			for _ in range(10):
				console.run(10)
				faces = sprites(console)
				options |= {f[0] for f in faces}
				shown = max(shown, len(faces))
				out += [(False, "a letter while they fall")] if any(f[1] for f in faces) else []
			out.append((console.frames() - before == 100, f"falling: {console.frames() - before} frames shown of 100"))
			out.append((len(options) == len(OPTIONS) and shown > 30, f"cubes of {len(options)} options fall, {shown} faces of them at once"))
			for _ in range(DISC_READ // 10):
				console.run(10)
				rows, name = named(sprites(console))
				if len(rows[1]) == 5:
					break
			before = console.frames()
			console.run(80)
			out.append((console.frames() - before == 80, f"on the floor: {console.frames() - before} frames shown of 80"))
			rows, name = named(sprites(console))
			out.append((name == "CHEVIMAN PORTS", f"on the floor they say {name}"))
			out.append((all(a[0] != b[0] for row in rows for a, b in zip(row, row[1:])), "and no two together have the same colour"))
			straight = max(max(f[3] for f in row) - min(f[3] for f in row) for row in rows)
			out.append((straight <= 2, f"each row is straight, to {straight} dots"))
			out.append((all(12 <= f[2] <= 308 and 12 <= f[3] <= 212 for row in rows for f in row), "and inside of what a TV shows"))
			for _ in range(60):
				console.run(20)
				if console.memory(0x25E00000, 2) == b"\x83\xE0":
					break
			out.append((console.memory(0x25E00000, 2) == b"\x83\xE0", "and then the disc starts"))
		for when, frames in (("while they fall", 90), ("over the floor", 1)):
			with Console(tools, cue, start=False) as console:
				console.run(frames)
				for _ in range(0 if frames > 1 else DISC_READ // 10):
					console.run(10)
					if named(sprites(console))[1]:
						break
				console.press("start")
				screen = console.until("CHOOSE", 60, 10)
				out.append((screen.title == "START" and "CHOOSE" in screen.text, f"START {when}: the menu"))
				console.run(200)
				out.append((console.screen().title == "START", "and it stays there"))
		return out

	def fall():
		"""The fall and the two tosses as they are in the ROM, before any drawing."""
		with ThreadPoolExecutor(3) as pool:
			made = list(pool.map(lambda take: take(), (art.fall.take, lambda: art.fall.toss(0), lambda: art.fall.toss(1))))
		rom, out = Path(tools.rom).read_bytes(), []
		for name, frames in zip(("fall", "toss to the left", "toss to the right"), made):
			out += [(ok, f"{name}: {what}") for ok, what in flight(frames, rom)]
		out.append((made[1][0] == made[2][0] == [(art.fall.place(i), (1.0, 0.0, 0.0, 0.0)) for i in range(6)], "both tosses start in the row"))
		return out

	def flight(frames, rom):
		out = []
		places = [((i - 2.5) * art.fall.SPACING, 0.5, art.fall.DEPTH) for i in range(art.fall.CUBES)]
		out.append((all(abs(a - b) < 1e-9 for (p, _), to in zip(frames[-1], places) for a, b in zip(p, to)), "it ends in the menu's row"))
		out.append((all(abs(q[0] - 1) < 1e-9 for _, q in frames[-1]), "and upright"))
		low = min(p[1] - sum(abs(v) for v in art.fall.matrix(q)[1]) / 2 for f in frames for p, q in f)
		out.append((low > -0.12, f"no corner goes under the water: {low:.3f}"))
		jump = max(abs(a - b) for f, g in zip(frames, frames[1:]) for (p, _), (o, _) in zip(f, g) for a, b in zip(p, o))
		out.append((jump < 0.35, f"nothing jumps from a frame to the next: {jump:.3f}"))
		near = min(sum((a - b) ** 2 for a, b in zip(f[i][0], f[j][0])) ** 0.5 for f in frames[:-art.fall.HOP] for i in range(6) for j in range(i))
		out.append((near > 0.9, f"no cube goes into another: {near:.3f} apart at the least"))
		words = b"".join(round(v * 2048).to_bytes(2, "big", signed=True) for v in frames[100][3][0])
		return out + [(words in rom, "and it is the one in the ROM")]

	return [
		("menu-cubes", cubes),
		("menu-fall", fall),
		("menu-rain", rain),
		("menu-disc", disc_pages),
		("menu-files", many_files),
		("menu-no-header", lambda: wrong("menu-no-header", ["NO IP.BIN HEADER: NOT A SATURN DISC", "VOLUME    VOLUME_OF_THE_TEST"], "PRODUCT",
			ip=tools.ip(ident=b"SEGA SEGAMEGACD "))),
		("menu-no-volume", lambda: wrong("menu-no-volume", ["PRODUCT   T-000000"], "VOLUME_OF", volume=False)),
		("menu-music", music),
		("menu-failure", after_failure),
		("menu-pads", lambda: ports(["pad", "pad3d", "md3"])),
		("menu-sticks", lambda: ports(["mission", "mission6", "wheel"])),
		("menu-others", lambda: ports(["md6", "keyboard", "mouse", "gun"]) + leaving()),
		("menu-input", by_input),
	]
