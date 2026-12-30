#!/usr/bin/env python3
"""
Name:         build.py
Description:  Builds saturn-bios: build/saturn-bios.bin, the 512 KB of the console's boot ROM, and its .elf and .map; and
              build/saturn-bios-headless.bin, the same with no animation and no menu, for automated tests (rom.h's HEADLESS).
Version:      0.1.0
Created:      29-12-2026
Modified:     30-12-2026
Author:       Sebastian Toyos

    python build.py [--toolchain <folder with bin/sh2eb-elf-gcc>] [--test [--only <regex>]]

The toolchain is Janus's, from saturn-fullset's releases or its sdk/toolchain; SATURN_TOOLCHAIN names it too.
--test then runs tests/run.py on the ROM.
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "assets"))
import art
import cd
import letters
import pads
import rain
import texts

HERE = Path(__file__).resolve().parent
ROM_BYTES = 0x80000
SOURCES = ["boot", "services", "cdblock", "backup", "pads", "text", "letters", "font", "cubes", "rain", "menu", "disc", "controllers", "saves", "music", "settings"]
FLAGS = ["-m2", "-mb", "-Os", "-ffreestanding", "-fno-tree-loop-distribute-patterns", "-nostdlib", "-Wall", "-Wextra",
	"-Werror", "-Wl,--no-warn-rwx-segments"]


def tool(toolchain, name):
	path = Path(toolchain) / "bin" / name
	return str(path.with_suffix(".exe") if os.name == "nt" else path)


def build(toolchain, out, flags=(), name="saturn-bios"):
	out.mkdir(parents=True, exist_ok=True)
	src = HERE / "src"
	elf, raw, rom = out / f"{name}.elf", out / f"{name}.raw", out / f"{name}.bin"
	rom.unlink(missing_ok=True)	# a build that fails leaves no older ROM to be tested
	art.build(out)
	pads.build(out)
	cd.build(out)
	rain.build(out)
	texts.build(out)
	letters.build(out)
	subprocess.run([tool(toolchain, "sh2eb-elf-gcc"), *FLAGS, *flags, f"-Wa,-I{out}", "-T", str(src / "bios.ld"), str(src / "start.S"),
		*(str(src / f"{source}.c") for source in SOURCES), "-lgcc", f"-Wl,-Map={out / (name + '.map')}", "-o", str(elf)],
		check=True)
	subprocess.run([tool(toolchain, "sh2eb-elf-objcopy"), "-O", "binary", str(elf), str(raw)], check=True)
	code = raw.read_bytes()
	raw.unlink()
	rom.write_bytes(code.ljust(ROM_BYTES, b"\xFF"))
	print(f"{rom}: {len(code)} bytes used of {ROM_BYTES}")
	return rom


def main():
	parser = argparse.ArgumentParser(description="Builds saturn-bios")
	parser.add_argument("--toolchain", default=os.environ.get("SATURN_TOOLCHAIN"))
	parser.add_argument("--out", type=Path, default=HERE / "build")
	parser.add_argument("--test", action="store_true")
	parser.add_argument("--only", default="")
	args = parser.parse_args()
	if not args.toolchain or not Path(tool(args.toolchain, "sh2eb-elf-gcc")).is_file():
		parser.error("no sh2eb-elf-gcc: give --toolchain or set SATURN_TOOLCHAIN (README.md)")
	rom = build(args.toolchain, args.out)
	build(args.toolchain, args.out, ["-DHEADLESS=1"], "saturn-bios-headless")
	if args.test:
		return subprocess.run([sys.executable, str(HERE / "tests" / "run.py"), "--toolchain", args.toolchain, "--rom",
			str(rom), "--only", args.only]).returncode
	return 0


if __name__ == "__main__":
	sys.exit(main())
