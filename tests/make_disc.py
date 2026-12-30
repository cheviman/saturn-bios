#!/usr/bin/env python3
"""
Name:         make_disc.py
Description:  Writes the disc that says with a colour that the ROM started it (screen_program.c), to try the ROM by hand
              in another emulator or on a console: green is right. --bad: with no IP.BIN header, the ROM's yellow.
              --plain-ip: the IP.BIN is the tests' own code alone, with none of a real disc's.
Version:      0.1.0
Created:      29-12-2026
Modified:     29-12-2026
Author:       Sebastian Toyos

    python tests/make_disc.py [--toolchain <folder>] [--bad] [--plain-ip] <folder for screen.cue and screen.iso>
"""

import argparse
import os
from pathlib import Path

import disc

parser = argparse.ArgumentParser(description="The disc that shows a colour")
parser.add_argument("folder", type=Path)
parser.add_argument("--toolchain", default=os.environ.get("SATURN_TOOLCHAIN"), required=not os.environ.get("SATURN_TOOLCHAIN"))
parser.add_argument("--bad", action="store_true")
parser.add_argument("--plain-ip", action="store_true")
args = parser.parse_args()
tools = disc.Tools(args.toolchain, "", "", args.folder)
ip = tools.ip(blobs=not args.plain_ip, ident=b"SEGA SEGAMEGACD " if args.bad else disc.GOOD_ID)
print(disc.disc(args.folder, "screen", ip, tools.program("screen_program.c")))
