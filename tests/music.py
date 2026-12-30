"""
Name:         music.py
Description:  The menu's music player: what it lists and what each button does, on the screen, and what sounds, in the emulator's
              own sound output. Controls: paused and gone back to the menu, nothing sounds; a disc of data has no music.
Version:      0.1.0
Created:      29-12-2026
Modified:     29-12-2026
Author:       Sebastian Toyos
"""

import array
import json
import math
import subprocess
import sys

import disc
from screen import COMES, PRESS, Console, buttons, together, walk

RATE, FRAME = 44100, 588	# samples a second, and in a frame of the disc
# Each track's seconds and the tone on its left and on its right.
TRACKS = [(5, 441, 630), (9, 700, 900), (4, 1050, 1260), (6, 1470, 1764)]
LEVEL = 9000
FIELDS = 60			# the emulator's frames a second, near enough for a second's window


def tone(seconds, left, right):
	"""Whole periods of both in 0.1 s, again and again."""
	piece = array.array("h", (int(LEVEL * math.sin(math.tau * hz * i / RATE)) for i in range(RATE // 10) for hz in (left, right)))
	if sys.byteorder == "big":
		piece.byteswap()
	return piece.tobytes() * (seconds * 10)


def music_disc(tools, name, first=None):
	"""A .cue of TRACKS; `first`: a data track's .cue they go behind."""
	folder = tools.work / name
	folder.mkdir(parents=True, exist_ok=True)
	text, n = first.read_text(encoding="ascii") if first else "", 2 if first else 1
	for i, (seconds, left, right) in enumerate(TRACKS):
		(folder / f"sound{i}.bin").write_bytes(tone(seconds, left, right))
		text += f'FILE "sound{i}.bin" BINARY\n  TRACK {n + i:02d} AUDIO\n    INDEX 01 00:00:00\n'
	cue = folder / f"{name}.cue"
	cue.write_text(text, encoding="ascii")
	return cue


def loud(samples, hz):
	"""How much of that tone there is, 1 being all of LEVEL (Goertzel)."""
	step, a, b = 2 * math.cos(math.tau * hz / RATE), 0.0, 0.0
	for v in samples:
		a, b = v + step * a - b, a
	return math.sqrt(max(0, a * a + b * b - step * a * b)) * 2 / len(samples) / (LEVEL / 32768)


def cases(tools):
	"""(name, function that returns [(ok, what)])."""
	player = tools.program("music_program.c")

	def has(screen, *texts):
		return [(t in screen.text, f"on the screen: {t}" + ("" if t in screen.text else f"\n{screen.text}")) for t in texts]

	def opened(console):
		console.choose("MUSIC")
		return console.until("PLAY, PAUSE")

	def screens():
		with Console(tools, music_disc(tools, "music-screen")) as console:
			screen = opened(console)
			out = [(screen.title == "MUSIC", "its title")] + has(screen, "STOPPED", "REPEAT: OFF", "TRACK  1  0:00")
			out += has(screen, *(f"{i + 1}  0:{seconds:02d}" for i, (seconds, _, _) in enumerate(TRACKS)))
			console.press("a")
			console.run(150)
			out += has(console.screen(), "PLAYING", "> 1  0:05", "TRACK  1  0:02")
			console.press("a")
			console.run(20)
			held = console.screen()
			console.run(120)
			out += has(held, "PAUSED", "= 1") + [(console.screen().text == held.text, "paused, its time stays")]
			console.press("a")
			console.run(60)
			out += has(console.screen(), "PLAYING", "TRACK  1  0:03")
			console.press("left")
			console.run(50)
			out += has(console.screen(), "PLAYING", "TRACK  1  0:00")
			console.press("left")
			console.run(50)
			out += has(console.screen(), "PLAYING", "TRACK  4  0:00", "> 4")
			console.press("down", "up", "up", "a")
			console.run(50)
			out += has(console.screen(), "PLAYING", "TRACK  2  0:00")
			console.press("r")
			console.run(30)
			out += has(console.screen(), "TRACK  2  0:08")
			console.press("l")
			console.run(30)
			before = console.frames()
			console.run(60)
			out += has(console.screen(), "TRACK  2  0:01") + [(console.frames() - before == 60, f"{console.frames() - before} of 60 frames shown")]
			console.press("b")
			console.run(COMES)
			back = console.screen()
			return out + [(back.title == "MUSIC" and "CHOOSE" in back.text, "B: the menu")]

	def ends():
		"""The end of the last track, with each way to repeat."""
		out = []
		with Console(tools, music_disc(tools, "music-ends")) as console:
			opened(console)
			console.press("left")		# before the first one, the last
			console.run(50)
			out += has(console.screen(), "TRACK  4")
			console.run(FIELDS * 6)
			out += has(console.screen(), "STOPPED", "TRACK  1  0:00")
			console.press("c")
			out += has(console.screen(), "REPEAT: ALL")
			console.press("left")
			console.run(FIELDS * 7)
			out += has(console.screen(), "PLAYING", "TRACK  1")
			console.press("c")
			out += has(console.screen(), "REPEAT: ONE")
			console.press("right", "right")
			console.run(FIELDS * 5)
			out += has(console.screen(), "PLAYING", "TRACK  3")
			console.press("c")
			return out + has(console.screen(), "REPEAT: OFF")

	def sounds():
		"""Track 1, on into track 2, pause, on, and back to the menu: what each second has of each tone on each side."""
		cue, folder = music_disc(tools, "music-sound"), tools.work / "music-sound"

		def held(*names):
			a, b = buttons(*names)
			return {"pad1a": a, "pad1b": b}
		opens = [("right", 3, 3)] * 4 + [("a", 3, COMES + 400)]
		steps, at = walk([*opens, ("a", 3, 420), ("a", 3, 120), ("a", 3, 120), ("b", 3, 120)], held)
		start = at - 4 * 3 - 420 - 3 * 120
		script, wav = folder / "input.json", folder / "sound.wav"
		script.write_text(json.dumps(steps), encoding="ascii")
		subprocess.run([tools.headless, str(cue), str(at), str(tools.rom), "--input", str(script), "--audio", str(wav)], check=True, capture_output=True)
		data = wav.read_bytes()
		samples = array.array("f", data[data.index(b"data") + 8:][:at * 8 * RATE // FIELDS // 8 * 8])
		if sys.byteorder == "big":
			samples.byteswap()

		def heard(frame):
			"""(track's or None, on the left, on the right) in the tenth of a second from a frame on."""
			first = frame * RATE // FIELDS
			sides = [samples[first * 2 + side:(first + RATE // 10) * 2:2] for side in (0, 1)]
			return [[round(loud(side, hz), 2) for hz in (l, r)] for _, l, r in TRACKS[:2] for side in sides]
		out = []
		for what, frame, wanted in (("track 1", 150, 1), ("track 2, behind it", 390, 2), ("paused", 420 + 60, 0), ("track 2 again", 420 + 220, 2), ("in the menu", 420 + 350, 0)):
			levels = heard(start + frame)
			good = [[[1, 0], [0, 1]] if wanted == t else [[0, 0], [0, 0]] for t in (1, 2)]
			good = [side for track in good for side in track]
			out.append((all(abs(a - b) < 0.12 for x, y in zip(levels, good) for a, b in zip(x, y)), f"{what}: {levels}, not {good}"))
		return out

	def others():
		def data_only():
			with Console(tools, disc.disc(tools.work / "music-data", "music-data", tools.ip(), None)) as console:
				console.choose("MUSIC")
				return has(console.until("NO MUSIC"), "NO MUSIC ON THIS DISC")

		def none():
			with Console(tools) as console:
				console.choose("MUSIC")
				out = has(console.until("PUT A"), "PUT A MUSIC CD IN")
				console.press("a", "right", "c", "b")
				console.run(COMES)
				return out + has(console.screen(), "CHOOSE")

		def game():
			"""A game with music behind its data: only the music is there, by its own numbers."""
			first = disc.disc(tools.work / "music-game", "game", tools.ip(), None)
			with Console(tools, music_disc(tools, "music-game", first)) as console:
				out = has(opened(console), "2  0:05", "5  0:06", "TRACK  2  0:00")
				console.press("a")
				console.run(60)
				return out + has(console.screen(), "PLAYING", "TRACK  2")

		def called():
			"""bios_cd_player_execute(), from a program at 352 dots a line."""
			first = disc.disc(tools.work / "music-called", "called", tools.ip(), player)
			with Console(tools, music_disc(tools, "music-called", first), start=False) as console:
				out = has(console.until("PLAY, PAUSE", 1500), "STOPPED", "2  0:05")
				out.append((console.memory(0x25F80000, 2) == b"\x80\x00", "at 320 dots again"))
				console.press("a")
				console.run(60)
				out += has(console.screen(), "PLAYING")
				console.press("b")
				console.run(COMES)
				return out + has(console.screen(), "CHOOSE")
		def by_itself():
			"""At power on with nothing pressed, and from START's cube."""
			with Console(tools, music_disc(tools, "music-power-on"), start=False) as console:
				out = has(console.until("PLAY, PAUSE", 1500), "STOPPED", "4  0:06")
				console.press("b")
				console.run(COMES)
				console.press("right", "right")
				console.run(20)
				out += [(console.screen().title == "START", "START's cube")]
				console.press("a")
				console.run(COMES + 20)
				return out + has(console.until("PLAY, PAUSE"), "STOPPED")
		return together([data_only, none, game, called, by_itself])

	return [("music-screen", screens), ("music-ends", ends), ("music-sound", sounds), ("music-discs", others)]
