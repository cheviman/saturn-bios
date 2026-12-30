#!/usr/bin/env python3
"""
Name:         games.py
Description:  Commercial games on this ROM (docs/plan.md, step 2): each disc of a folder runs on it and on the console's BIOS
              in chevoz's headless, and a report says what stopped it, or shows both last pictures side by side.
Version:      0.1.0
Created:      29-12-2026
Modified:     29-12-2026
Author:       Sebastian Toyos

    python tests/games.py <folder with .cue or .chd> --console us=<file> [--console jp=<file>] [--console eu=<file>]
                          [--toolchain <folder>] [--frames 3600] [--only <regex>] [--limit 10] [--jobs <n>]
    python tests/games.py --self-test --console us=<file>

It writes build/games/report.html and report.md. The discs, the BIOSes and the pictures stay on the machine: build/ is out of
the repository. A BIOS is only handed to the emulator (docs/cleanroom.md).

What it can tell by itself:
  stops      the ROM said why on the serial port, a service it doesn't have among the reasons
  no picture nothing but the picture of before the start
  frozen     the picture stopped changing in the first two thirds while the console's went on
  same       at least half of its different pictures are, dot for dot, among the console's
  look       none of those: a person compares the two pictures
"Same" isn't "it reaches its title": that is read in the pictures, and the report leaves its column for it.
//? chevoz takes a console's area from Sega's header in the BIOS, so this ROM's is always North America's: a game of
another area that looks at it may refuse by itself.
"""

import argparse
import html
import os
import re
import shutil
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import disc

HERE = Path(__file__).resolve().parent
AREAS = (("us", "USA"), ("jp", "Japan"), ("eu", "Europe"))
BEFORE_START = 60	# frames in which no program has started yet: their pictures count for nothing


def run(headless, cue, rom, folder, tag, frames):
	"""One run: what the ROM said when it stopped, the frames' hashes and the log."""
	sci, hashes, png = (folder / f"{tag}{s}" for s in (".sci", ".hashes", ".png"))
	try:
		r = subprocess.run([str(headless), str(cue), str(frames), str(rom), "--sci-out", str(sci), "--frame-hashes",
			str(hashes), "--png", str(png)], capture_output=True, text=True, errors="replace", timeout=frames)
		log, code = r.stdout + r.stderr, r.returncode
	except subprocess.TimeoutExpired:
		log, code = "the emulator didn't end in time", -1
	rows = sci.read_text(encoding="ascii").split("\n") if sci.is_file() else []
	text = "".join(chr(int(row.split()[3], 16)) for row in rows if row.split()[1:2] == ["master"])
	why = re.search(r"saturn-bios: ([^\n]*)\n", text)
	pictures = [row.split()[1] for row in hashes.read_text(encoding="ascii").split("\n") if row] if hashes.is_file() else []
	(folder / f"{tag}.log").write_text(f"{log}\nexit code {code}\n", encoding="utf-8")
	return {"why": why.group(1) if why else "", "pictures": pictures, "log": log, "png": png if png.is_file() else None,
		"cut": "" if code == 0 else f"the emulator itself ended at frame {len(pictures)}, exit code {code & 0xFFFFFFFF:X}"}


def last_change(pictures):
	return max((i for i in range(1, len(pictures)) if pictures[i] != pictures[i - 1]), default=0)


def judge(ours, console):
	"""(verdict, what is to be said of it)."""
	if ours["why"]:
		return "stops", ours["why"]
	if not ours["pictures"]:
		return "look", "the run gave no frames: see its log"
	before = set(ours["pictures"][:BEFORE_START])
	own = set(ours["pictures"]) - before
	if not own:
		return "no picture", "nothing drawn"
	last, total = last_change(ours["pictures"]), len(ours["pictures"])
	if console and last < total * 2 // 3 and last_change(console["pictures"]) >= total * 2 // 3:
		return "frozen", f"no new picture since frame {last}"
	if not console:
		return "look", "no console BIOS to compare with"
	shared = len(own & set(console["pictures"]))
	if shared * 2 >= len(own):
		return "same", f"{shared} of {len(own)} pictures are the console's"
	return "look", f"{shared} of {len(own)} pictures are the console's"


def game(args, headless, cue, index):
	folder = args.work / f"{index:02d}"
	shutil.rmtree(folder, ignore_errors=True)
	folder.mkdir(parents=True)
	ours = run(headless, cue, args.rom, folder, "ours", args.frames)
	mounted = re.search(r"disc mounted -> (.*?) \| (.*?) \| .*disc region: (.*)", ours["log"])
	title, serial, regions = (x.strip() for x in mounted.groups()) if mounted else (cue.stem, "-", "")
	area = next((a for a, name in AREAS if name in regions and a in args.consoles), None)
	console = run(headless, cue, args.consoles[area], folder, "console", args.frames) if area else None
	verdict, what = judge(ours, console)
	if not mounted:
		verdict, what = "look", "the disc wasn't mounted: see its log"
	# The emulator's own end is said beside any verdict: it is chevoz's to look into, not the game's.
	for side, name in ((ours, "this ROM"), (console, "the console's")):
		if side and side["cut"]:
			what += f"; on {name} {side['cut']}"
	print(f"{verdict:10} {cue.stem}: {what}", flush=True)
	return {"name": cue.stem, "title": title, "serial": serial, "regions": regions, "area": area or "-", "verdict": verdict,
		"what": what, "ours": ours, "console": console, "folder": folder}


def report(args, games):
	rows = ["| Game | Serial | Console BIOS | Verdict | What | Reaches its title (by eye) |", "|---|---|---|---|---|---|"]
	page = ["<!doctype html><meta charset=utf-8><title>saturn-bios: games</title><style>body{font:15px sans-serif;margin:2em;"
		"max-width:1100px}img{width:49%;image-rendering:pixelated;background:#000}h2{margin:1.5em 0 .2em}</style>"
		f"<h1>Games on saturn-bios</h1><p>{args.frames} frames each. Left, this ROM; right, the console's BIOS.</p>"]
	for g in games:
		cells = [g["name"], g["serial"], g["area"], g["verdict"], g["what"], ""]
		rows.append("| " + " | ".join(c.replace("|", "/") for c in cells) + " |")
		page.append(f"<h2>{html.escape(g['name'])}</h2><p><b>{g['verdict']}</b>: {html.escape(g['what'])} "
			f"({html.escape(g['serial'])}, {html.escape(g['regions'])})</p>")
		for side in (g["ours"], g["console"]):
			if side and side["png"]:
				page.append(f"<img src='{side['png'].relative_to(args.work).as_posix()}'>")
	(args.work / "report.md").write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
	(args.work / "report.html").write_text("\n".join(page), encoding="utf-8", newline="\n")
	print(f"{args.work / 'report.html'}")


def self_test(args, headless):
	"""Discs made here whose verdicts are known; each is the others' control."""
	tools = disc.Tools(args.toolchain, headless, args.rom, args.work / "discs")
	code = tools.program("game_program.c").ljust(disc.PATTERN_AT - disc.PROGRAM_AT, b"\0")
	folder = args.work / "discs"
	wanted = {"goes-on": "same", "freezes": "frozen", "asks-for-more": "stops"}
	for which, name in enumerate(wanted):
		disc.disc(folder, name, tools.ip(blobs=True), code + struct.pack(">I", which), before=False)
	return [folder / f"{name}.cue" for name in wanted], wanted


def main():
	parser = argparse.ArgumentParser(description="Commercial games on this ROM")
	parser.add_argument("folder", type=Path, nargs="?")
	parser.add_argument("--console", action="append", default=[], metavar="us|jp|eu=FILE")
	parser.add_argument("--toolchain", default=os.environ.get("SATURN_TOOLCHAIN"), required=not os.environ.get("SATURN_TOOLCHAIN"))
	parser.add_argument("--headless", help="a newer chevoz_headless than the toolchain's")
	parser.add_argument("--rom", type=Path, default=HERE.parent / "build" / "saturn-bios.bin")
	parser.add_argument("--work", type=Path)
	parser.add_argument("--frames", type=int)
	parser.add_argument("--only", default="")
	parser.add_argument("--limit", type=int, default=0)
	parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 2))
	parser.add_argument("--self-test", action="store_true")
	args = parser.parse_args()
	args.consoles = dict(c.split("=", 1) for c in args.console if "=" in c)
	if len(args.consoles) != len(args.console) or set(args.consoles) - {a for a, _ in AREAS}:
		parser.error("--console takes us=, jp= or eu= and a file")
	for path in [args.rom, *map(Path, args.consoles.values())]:
		if not path.is_file():
			parser.error(f"no such file: {path}")
	args.work = (args.work or HERE.parent / "build" / ("games-test" if args.self_test else "games")).resolve()
	args.frames = args.frames or (1500 if args.self_test else 3600)
	args.work.mkdir(parents=True, exist_ok=True)
	headless = args.headless or Path(args.toolchain) / "bin" / ("chevoz_headless" + (".exe" if os.name == "nt" else ""))
	wanted = {}
	if args.self_test:
		if "us" not in args.consoles:
			parser.error("--self-test compares with a console's BIOS: --console us=<file>")
		cues, wanted = self_test(args, headless)
	elif args.folder and args.folder.is_dir():
		cues = sorted(p for p in args.folder.rglob("*") if p.suffix.lower() in (".cue", ".chd") and re.search(args.only, p.stem, re.I))
		cues = cues[:args.limit] if args.limit else cues
	else:
		parser.error("give the folder with the discs")
	if not cues:
		parser.error("no .cue or .chd there")
	with ThreadPoolExecutor(args.jobs) as pool:
		games = list(pool.map(lambda i: game(args, headless, cues[i].resolve(), i + 1), range(len(cues))))
	report(args, games)
	wrong = [g for g in games if wanted and g["verdict"] != wanted[g["name"]]]
	if wanted:
		print("self-test: " + ("ok" if not wrong else "FAIL " + ", ".join(g["name"] for g in wrong)))
	return 1 if wrong else 0


if __name__ == "__main__":
	sys.exit(main())
