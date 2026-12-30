#!/usr/bin/env python3
"""
Name:         run.py
Description:  Runs the tests on the ROM in chevoz's headless, each disc a run of its own, several at a time; the results
              come out in the cases' order.
Version:      0.1.0
Created:      29-12-2026
Modified:     29-12-2026
Author:       Sebastian Toyos

    python tests/run.py --toolchain <Janus's folder> --rom build/saturn-bios.bin [--only <regex>] [--jobs <n>]
"""

import argparse
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import backup
import boot
import disc
import menu
import music
import saves
import saves_safe
import settings
import slave
import state

HERE = Path(__file__).resolve().parent


def main():
	parser = argparse.ArgumentParser(description="saturn-bios's tests")
	parser.add_argument("--toolchain", default=os.environ.get("SATURN_TOOLCHAIN"), required=not os.environ.get("SATURN_TOOLCHAIN"))
	parser.add_argument("--headless", help="chevoz_headless; default: the toolchain's")
	parser.add_argument("--rom", default=HERE.parent / "build" / "saturn-bios.bin")
	parser.add_argument("--work", type=Path, default=HERE.parent / "build" / "tests")
	parser.add_argument("--only", default="")
	parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 2))
	args = parser.parse_args()
	sys.stdout.reconfigure(encoding="utf-8")	# what a screen says, in its language
	headless = args.headless or Path(args.toolchain) / "bin" / ("chevoz_headless" + (".exe" if os.name == "nt" else ""))
	tools = disc.Tools(args.toolchain, headless, args.rom, args.work)
	cases = [c for c in boot.cases(tools) + menu.cases(tools) + music.cases(tools) + saves.cases(tools) + saves_safe.cases(tools) + settings.cases(tools) + state.cases(tools) + slave.cases(tools) + backup.cases(tools) if re.search(args.only, c[0])]

	def timed(case):
		start = time.monotonic()
		try:
			results = case[1]()
		except Exception as error:	# a case that breaks is a failure, and the others still run
			results = [(False, f"{type(error).__name__}: {error}")]
		return results or [(False, "no check ran")], time.monotonic() - start

	start, passed, failed = time.monotonic(), 0, 0
	with ThreadPoolExecutor(args.jobs) as pool:
		for (name, _), (results, seconds) in zip(cases, pool.map(timed, cases)):
			bad = [what for ok, what in results if not ok]
			passed, failed = passed + len(results) - len(bad), failed + len(bad)
			print(f"{'FAIL' if bad else 'ok  '} {name}: {len(results) - len(bad)} of {len(results)} ({seconds:.0f} s)", flush=True)
			for what in bad:
				print("     FAIL " + what, flush=True)
	print(f"{passed} of {passed + failed} checks pass in {len(cases)} cases, {time.monotonic() - start:.0f} s")
	return 1 if failed or not cases else 0


if __name__ == "__main__":
	sys.exit(main())
