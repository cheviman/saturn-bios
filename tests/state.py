#!/usr/bin/env python3
"""
Name:         state.py
Description:  What a ROM leaves for the first program (docs/plan.md, step 1): a disc of ours that reads it runs on this ROM
              and on others, a console's BIOS among them, and what differs is listed.
Version:      0.1.0
Created:      29-12-2026
Modified:     29-12-2026
Author:       Sebastian Toyos

    python tests/state.py [--toolchain <folder>] [--rom <ours>] [--against <file> ...] [--all] [--save <file>]

first_state.txt has the console's answers, --save's from the US BIOS 1.01a, so run.py's case needs no BIOS. What may differ
from it is in ACCEPTED, with its reason; docs/first-state.md tells them one by one.

A BIOS given to --against is only handed to the emulator as its boot ROM: neither this script nor the disc shows a byte of
it (state_program.c, docs/cleanroom.md), and what the emulator dumps of the memories is deleted unread.
"""

import argparse
import fnmatch
import json
import os
import shutil
import struct
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import disc
from screen import COMES, buttons, walk

HERE = Path(__file__).resolve().parent
CONSOLE = HERE / "first_state.txt"
ACCEPTED = {
	"master.FTCSR": "how long the timer has run",
	"scu.IST": "what the beam raised since the start",
	"smpc.*": "the ROM asks the SMPC for nothing yet (plan, step 5)",
	"memory.*": "what each ROM's own work left behind",
	"vdp2.010": "the picture the console's BIOS leaves", "vdp2.020": "the same", "vdp2.030": "the same",
	"vdp2.040": "the same", "vdp2.042": "the same", "vdp2.0AE": "the same", "vdp2.0E0": "the same",
	"vdp2.0F8": "the same", "vdp2.110": "the same", "vdp2.114": "the same", "vdp2.116": "the same",
	"vdp2.118": "the same",
}


# What a start later in time may change.
LATER = ("master.FTCSR", "scu.IST", "memory.*")


def held(*names):
	a, b = buttons(*names)
	return {"pad1a": a, "pad1b": b}


def same(name, ours, console):
	"""A pointer is as good to the ROM as to the work RAM; a long that is no pointer in the console's services may be 0."""
	if name.startswith(("vectors.", "services.")):
		def pointers(kinds):
			return kinds.replace("R", "P").replace("W", "P")
		return len(ours) == len(console) and all(a == b or (b == "#" and a == "0" and name.startswith("services."))
			for a, b in zip(pointers(ours), pointers(console)))
	return ours == console


def differing(ours, console):
	"""[(name, ours, the console's)] of what is neither the same nor accepted."""
	return [(n, ours.get(n, "-"), console.get(n, "-")) for n in dict.fromkeys([*console, *ours])
		if not same(n, ours.get(n, "-"), console.get(n, "-")) and not any(fnmatch.fnmatch(n, a) for a in ACCEPTED)]


def read(tools, rom, tag, extra=()):
	"""{name: value}, in the disc's order, or an error in words; `extra`: more options for the emulator."""
	folder = tools.work / f"state-{tag}"
	shutil.rmtree(folder, ignore_errors=True)
	ip = tools.ip(blobs=True, end=tools.ip_state)
	cue = disc.disc(folder, "state", ip, tools.state_program, before=False)
	dump = folder / "dump"
	text, log = disc.boot(tools, cue, "DONE", ["--cart", "none", "--dump", str(dump), *extra], rom=rom)
	registers = (dump / "vdp2-regs.bin").read_bytes() if (dump / "vdp2-regs.bin").is_file() else b""
	shutil.rmtree(dump, ignore_errors=True)
	if not text.startswith("STATE\n") or not text.endswith("DONE\n"):
		return f"{tag}: the disc didn't get to its end: {text[-200:]!r}\n{log[-800:]}"
	state = dict(row.split(" ", 1) for row in text.split("\n") if " " in row)
	for i in range(0, len(registers), 2):
		state[f"vdp2.{i:03X}"] = f"{struct.unpack_from('>H', registers, i)[0]:04X}"
	return state


def prepare(tools):
	tools.ip_state = tools.ip_code("ip_state.S")
	tools.state_program = tools.program("state_program.c")


def cases(tools):
	"""(name, function that returns [(ok, what)])."""
	prepare(tools)

	def state(rom=None, tag="run"):
		console = dict(row.split(" ", 1) for row in CONSOLE.read_text(encoding="ascii").splitlines() if row[:1] != "#")
		ours = read(tools, rom or tools.rom, tag)
		if isinstance(ours, str):
			return [(False, ours)]
		out = [(n not in {d[0] for d in differing(ours, console)}, f"{n}: {ours.get(n, '-')}, not {console[n]}") for n in console]
		# The controls: a register, a priority and a service the console has, each changed, are seen.
		for name, value in (("master.ICR", "8000"), ("scu.priority.09", "00603E00"), ("services.20", "RRRR00RR0000R000")):
			out.append(([d[0] for d in differing({**ours, name: value}, console)] == [name], f"control: {name} changed is seen"))
		return out

	def through_the_menu():
		"""The same start with a walk by the menu, the disc's page, the controllers' the music, the saves and the settings before it: nothing of theirs is left."""
		steps, _ = walk([("right", 3, 3), ("a", 3, COMES + 1000), ("r", 3, 3), ("r", 3, 60), ("b", 3, COMES), ("right", 3, 3), ("a", 3, COMES),
			("b", 100, COMES), ("right", 3, 3), ("a", 3, COMES + 30), ("a", 3, 10), ("b", 3, 10), ("right", 3, 20), ("b", 3, COMES),
			("right", 3, 3), ("a", 3, COMES + 60), ("b", 3, COMES), ("right", 3, 3), ("a", 3, COMES + 30), ("b", 3, COMES), *[("left", 3, 3)] * 5, ("a", 3, 0)], held)
		script = tools.work / "state-menu.json"
		script.write_text(json.dumps(steps), encoding="ascii")
		plain, walked = read(tools, tools.rom, "plain"), read(tools, tools.rom, "menu", ["--input", str(script)])
		for answer in (plain, walked):
			if isinstance(answer, str):
				return [(False, answer)]
		return [(plain[n] == walked.get(n) or any(fnmatch.fnmatch(n, a) for a in LATER), f"{n}: {walked.get(n)}, not {plain[n]}") for n in plain]

	return [("state", state), ("headless-state", lambda: state(disc.headless_rom(tools), "headless")), ("state-menu", through_the_menu)]


def main():
	parser = argparse.ArgumentParser(description="What a ROM leaves for the first program")
	parser.add_argument("--toolchain", default=os.environ.get("SATURN_TOOLCHAIN"), required=not os.environ.get("SATURN_TOOLCHAIN"))
	parser.add_argument("--headless")
	parser.add_argument("--rom", default=HERE.parent / "build" / "saturn-bios.bin")
	parser.add_argument("--against", action="append", default=[])
	parser.add_argument("--work", type=Path, default=HERE.parent / "build" / "tests")
	parser.add_argument("--save", type=Path, help="write the last --against's answers there")
	parser.add_argument("--all", action="store_true", help="every line, not only what differs")
	args = parser.parse_args()
	headless = args.headless or Path(args.toolchain) / "bin" / ("chevoz_headless" + (".exe" if os.name == "nt" else ""))
	tools = disc.Tools(args.toolchain, headless, args.rom, args.work)
	prepare(tools)
	roms = [args.rom, *args.against]
	with ThreadPoolExecutor(4) as pool:
		states = list(pool.map(lambda i: read(tools, roms[i], str(i)), range(len(roms))))
	for state in states:
		if isinstance(state, str):
			print(state)
			return 1
	if args.save and args.against:
		args.save.write_text("# What the console's BIOS leaves for the first program (tests/state.py --save; docs/first-state.md)\n" +
			"".join(f"{n} {v}\n" for n, v in states[-1].items()), encoding="ascii", newline="\n")
	differ = 0
	for name in dict.fromkeys(n for s in states for n in s):
		values = [s.get(name, "-") for s in states]
		differ += len(set(values)) > 1
		if args.all or len(set(values)) > 1:
			print(f"{name:26}" + "  ".join(f"{v:20}" for v in values).rstrip())
	print(f"{differ} of {len(states[0])} differ")
	return 0


if __name__ == "__main__":
	sys.exit(main())
