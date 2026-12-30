#!/usr/bin/env python3
"""
Name:         pictures.py
Description:  Takes the README's pictures: each of the ROM's screens in chevoz, in its six languages, and the cubes' fall frame by
              frame.
Version:      0.1.0
Created:      29-12-2026
Modified:     30-12-2026
Author:       Sebastian Toyos

    python tests/pictures.py --toolchain <Janus's folder> [--rom <file>] [--out docs/img] [--languages 0 3] [--video]

They are written as the console's own dots, each made 2 by 2. --video, with ffmpeg: start.gif, the fall and the menu, rain.gif, the
start with a disc in, and both larger in .mp4. What the screens show is made here: no game's disc, name or save is in them.
"""

import argparse
import os
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import disc
import music
from saves import PLACES, filled
from screen import COMES, DISC_READ, OPTIONS, PRESS, Console

HERE = Path(__file__).resolve().parent
SAVES = [(b"MY_GAME_01", b"WORLD 3", 900, 0x11), (b"RACER_TIME", b"BEST LAPS", 300, 0x22), (b"QUEST_A", b"THE CAVE", 3000, 0x33)]
RAIN = 384	# and to the dark before the disc's program
FALL = 230	# frames from power on to the cubes in their row, with some to spare
CARDS = {"int": SAVES, "backup-4m": SAVES[:1]}
CODES = ["en", "de", "fr", "es", "it", "ja"]	# the languages in the console's order, a folder each


def shot(console, path):
	path.unlink(missing_ok=True)	# the emulator writes over none
	console.call("screenshot", file=str(path.resolve()))


def twice(path):
	"""The PNG with each dot 2 by 2, by ffmpeg if there is one: else it stays as it is."""
	if not shutil.which("ffmpeg"):
		return
	large = path.with_suffix(".2x.png")
	subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-vf", "scale=iw*2:ih*2:flags=neighbor", str(large)], check=True)
	large.replace(path)


def main():
	parser = argparse.ArgumentParser(description="The README's pictures")
	parser.add_argument("--toolchain", default=os.environ.get("SATURN_TOOLCHAIN"), required=not os.environ.get("SATURN_TOOLCHAIN"))
	parser.add_argument("--rom", type=Path, default=HERE.parent / "build" / "saturn-bios.bin")
	parser.add_argument("--out", type=Path, default=HERE.parent / "docs" / "img")
	parser.add_argument("--work", type=Path, default=HERE.parent / "build" / "pictures")
	parser.add_argument("--languages", type=int, nargs="*", default=range(len(CODES)), help="their numbers, from 0")
	parser.add_argument("--video", action="store_true")
	args = parser.parse_args()
	exe = "chevoz_headless.exe" if os.name == "nt" else "chevoz_headless"
	tools = disc.Tools(args.toolchain, Path(args.toolchain) / "bin" / exe, args.rom.resolve(), args.work.resolve())
	args.out.mkdir(parents=True, exist_ok=True)
	began = time.time()
	game = disc.disc(args.work / "game", "game", tools.ip(), tools.program("screen_program.c"))
	songs = music.music_disc(tools, "songs")

	def start():
		with Console(tools, start=False) as console:
			console.run(96)
			shot(console, args.out / "start.png")

	class Tour:
		"""A console in that language, that goes into the menu's screens and back to START's cube."""

		def __init__(self, number, cue, cart=None):
			self.folder, self.console = args.out / CODES[number], Console(tools, cue, cart=cart)
			self.folder.mkdir(parents=True, exist_ok=True)
			if number:
				self.enter("SETTINGS")
				self.console.press(*["right"] * number)
				self.console.run(20)
				self.leave("SETTINGS")

		def enter(self, option):
			self.console.press(*["right"] * OPTIONS.index(option), "a")
			self.console.run(COMES)
			for _ in range(DISC_READ // 10):	# while it reads the disc, no frame is shown
				before = self.console.frames()
				self.console.run(10)
				if self.console.frames() - before > 8:
					break
			self.console.run(COMES)

		def leave(self, option):
			self.console.pad("b")
			self.console.run(100 if option == "CONTROLLERS" else PRESS)	# that one is left with B held
			self.console.pad()
			self.console.run(COMES + PRESS)
			self.console.press(*["left"] * OPTIONS.index(option))

		def shot(self, name):
			shot(self.console, self.folder / f"{name}.png")

	def screens(number):
		tour = Tour(number, game, "backup-4m")
		with tour.console as console:
			for kind, files in CARDS.items():
				raw = bytes(b for x in filled(kind, files).bytes for b in (0xFF, x))
				for at in range(0, len(raw), 0x8000):
					console.call("write_memory", address=f"{PLACES[kind] + at:08X}", hex=raw[at:at + 0x8000].hex())
			console.run(DISC_READ)		# the drive has the disc
			console.press("right", "right")
			console.run(COMES)
			tour.shot("menu")
			console.press("left", "left")
			tour.enter("DISC")
			tour.shot("disc")
			tour.leave("DISC")
			tour.enter("CONTROLLERS")
			console.pad("up", "a", "c", "r")
			console.run(20)
			tour.shot("controllers")
			console.pad("y", "z", kind="pad3d", ax=210, ay=60, ar=200)
			console.run(20)
			tour.shot("controllers-3d")
			console.pad()
			console.run(20)
			tour.leave("CONTROLLERS")
			for option in ("SAVES", "SETTINGS"):
				tour.enter(option)
				tour.shot(option.lower())
				tour.leave(option)

	def player(number):
		tour = Tour(number, songs)
		with tour.console as console:
			console.run(DISC_READ)
			tour.enter("MUSIC")
			console.press("right", "a", "a")	# the second one, from a pause to its play
			console.run(170)
			tour.shot("music")

	def video(name):
		frames = args.work / f"frames-{name}"
		shutil.rmtree(frames, ignore_errors=True)
		frames.mkdir(parents=True)
		n = 0

		def film(console, count):
			nonlocal n
			for _ in range(count):
				console.run(1)
				shot(console, frames / f"{n:04d}.png")
				n += 1

		with Console(tools, game if name == "rain" else None, start=False) as console:	# with no disc it stays in the menu
			film(console, RAIN if name == "rain" else FALL + 40)
			for key in ("right", "right", "right", "r") if name == "start" else ():
				console.pad(key)
				film(console, PRESS)
				console.pad()
				film(console, 32 if key != "r" else 190)
		source = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", "60", "-i", str(frames / "%04d.png")]
		subprocess.run([*source, "-vf", "fps=20,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=none",
			str(args.out / f"{name}.gif")], check=True)
		subprocess.run([*source, "-vf", "scale=1280:896:flags=neighbor", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-movflags",
			"+faststart", str(args.work / f"{name}.mp4")], check=True)

	jobs = [start] + [lambda n=n: screens(n) for n in args.languages] + [lambda n=n: player(n) for n in args.languages]
	with ThreadPoolExecutor(5) as pool:
		for done in [pool.submit(job) for job in jobs + ([lambda: video("start"), lambda: video("rain")] if args.video else [])]:
			done.result()
	for path in sorted(p for p in args.out.rglob("*.png") if p.stat().st_mtime >= began):	# the ones there were are large already
		twice(path)
		print(path)


if __name__ == "__main__":
	main()
