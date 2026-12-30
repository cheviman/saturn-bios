"""
Name:         settings.py
Description:  The menu's SETTINGS, by what the console's battery keeps after it; what is done at power on by them; a cartridge
              with a program; and that every text of the menu has its five languages.
Version:      0.1.0
Created:      29-12-2026
Modified:     29-12-2026
Author:       Sebastian Toyos
"""

import json
import re
import shutil
import subprocess
import types
from pathlib import Path

import disc
import texts
from screen import COMES, MAP_AT, MAP_BYTES, Console, Screen, buttons, together, walk

SRC = Path(__file__).resolve().parent.parent / "src"
SCREENS = ["menu", "disc", "controllers", "music", "saves", "settings"]	# the sources with words to translate
MARK_AT, MARK = 0x260F0000, bytes.fromhex("49502121")	# what ip_program.S writes
CART_AT, CART_BUS = 0x02400000, 0x22400000	# where chevoz's 4 MB RAM cartridge can be written: it has no ROM cartridge to give a file to
NOT_TEXT = {"SEGA SEGASATURN ", "CD001", "JTUE", "JAMKST", "L", "W", "X", "Y", "Z", "A", "B", "C", "R", "ENGLISH", "DEUTSCH", "FRAN", "AIS", "ESPA", "OL", "ITALIANO",
	"ID", "MODE", "START", "IP.BIN", "0123456789ABCDEF", " "}


def held(*names):
	a, b = buttons(*names)
	return {"pad1a": a, "pad1b": b}


def cases(tools):
	def has(screen, *wanted):
		return [(t in screen.text, f"on the screen: {t}" + ("" if t in screen.text else f"\n{screen.text}")) for t in wanted]

	def clock():
		with Console(tools) as console:
			console.choose("SETTINGS")
			console.run(20)
			first = console.screen()
			out = [(first.title == "SETTINGS", "its title")] + has(first, "MONDAY     01-01-1996   12:00", "ENGLISH", "CARTRIDGE, DISC")

			def change(row, way, times, *wanted):
				console.press(*["up"] * 8, *["down"] * row, *[way] * times)
				console.run(20)
				return has(console.screen(), *wanted)
			out += change(2, "left", 1, "WEDNESDAY  31-01-1996")
			out += change(3, "right", 1, "THURSDAY   29-02-1996")
			out += change(4, "right", 1, "FRIDAY     28-02-1997")
			out += change(4, "left", 4, "28-02-2093")
			out += change(4, "right", 1, "28-02-1994")
			out += change(5, "left", 13, "23:00")
			out += change(6, "left", 1, "23:59:0")
			console.run(60 * 62)
			out += has(console.screen(), "TUESDAY    01-03-1994   00:00:0")
			console.press("b")
			console.run(COMES)
			console.press("a")
			console.run(COMES + 20)
			return out + has(console.screen(), "TUESDAY    01-03-1994   00:00:")

	def run(name, keys, smem=None, cue=None, more=200):
		"""(SMEM after a run, its last screen) with those keys from power on, or with none pressed if there are none."""
		folder = tools.work / name
		folder.mkdir(parents=True, exist_ok=True)
		battery, script = folder / "smem.bin", folder / "input.json"
		battery.unlink(missing_ok=True)
		steps, at = walk(keys, held) if keys else ([{"frame": 0, "set": held()}], 0)
		script.write_text(json.dumps(steps), encoding="ascii")
		subprocess.run([tools.headless, str(cue or folder / "none.cue"), str(at + more), str(tools.rom), "--input", str(script), "--smem-file", str(battery), "--dump", str(folder / "dump"),
			*(["--smem", smem] if smem else [])], capture_output=True, check=cue is not None)
		vram = (folder / "dump" / "vdp2-vram.bin").read_bytes()
		return battery.read_bytes().hex(), Screen(vram[MAP_AT:MAP_AT + MAP_BYTES]), (folder / "dump" / "wram-high.bin")

	game = disc.disc(tools.work / "settings-disc", "settings", tools.ip(), None)

	def memory():
		"""Only its own bits of the four bytes change, and at the next power on they are what they were left at."""
		opens = [*[("right", 3, 3)] * 5, ("a", 3, COMES)]

		def keep(name, keys, before, after):
			smem, _, _ = run(name, [*opens, *((k, 3, 3) for k in keys)], before, game, 30)
			return [(smem == after, f"{name}: {before} is left {smem}, not {after}")]
		return together([
			lambda: keep("smem-none", ["up", "b"], "12345673", "12345673"),
			lambda: keep("smem-language", ["right", "right"], "12345671", "12345673"),
			lambda: keep("smem-language-back", ["left"], "a2345670", "a2345675"),
			lambda: keep("smem-start", ["down", "right"], "12345670", "b1345670"),
			lambda: keep("smem-start-left", ["down", "left"], "b0345672", "b2345672")])

	def power_on():
		"""With a disc in and nothing pressed."""
		def one(name, smem, *wanted, menu=True):
			_, screen, _ = run(name, [], smem, game, 1100)
			up = "A: " in screen.text
			return [(up == menu, f"{name}: " + ("the menu" if up else "no menu") + f"\n{screen.text}")] + (has(screen, *wanted) if menu else [])
		return together([
			lambda: one("start-menu", "b2000000", "LEFT RIGHT: CHOOSE"),
			lambda: one("start-menu-es", "b2000003", "←→: ELEGIR   A: ENTRAR"),
			lambda: one("start-disc", "b1000000", menu=False),
			lambda: one("start-none", "00000000", menu=False),
			lambda: one("start-not-ours", "02000000", menu=False),
			lambda: one("start-wrong", "bf00000f", menu=False)])

	def cartridge():
		rom = tools.work / "cart-rom"
		rom.mkdir(parents=True, exist_ok=True)
		for name in ("art.bin", "pads.bin"):		# drawn already for the ROM: they take a while
			if (SRC.parent / "build" / name).is_file():
				shutil.copy2(SRC.parent / "build" / name, rom)
		import build	# this project's: the ROM with the cartridge's place in that RAM
		made = build.build(Path(tools.bin).parent, rom, [f"-DCART_AT={CART_AT:#x}"])
		mine = types.SimpleNamespace(**vars(tools))
		mine.rom = str(made)
		image = tools.ip(end=tools.ip_code("cart_program.S"))

		def start(cue, there, act):
			console = Console(mine, cue, start=False, cart="ram-4m")
			if there:
				console.call("write_memory", address=f"{CART_BUS:08X}", hex=image.hex())
			try:
				return act(console)
			finally:
				console.__exit__()

		def ran(console, frames):
			console.run(frames)
			return console.memory(MARK_AT, 4) == MARK

		def menu(console):
			console.pad("start")
			console.run(20)
			console.pad()
			console.run(3)
			console.press("start")
			console.run(30)

		def by_itself(console):
			return [(ran(console, 300), "a cartridge starts with no disc")]

		def before_disc(console):
			return [(ran(console, 300), "and before a disc")]

		def none(console):
			return [(not ran(console, 300), "with no program in it nothing of it runs")] + has(console.screen(), "CHOOSE") + [
				("CARTRIDGE" not in console.screen().text, "nor is it offered")]

		def asked(console):
			menu(console)
			out = [(not ran(console, 300), "START: the menu")] + has(console.screen(), "C: START THE CARTRIDGE")
			console.press("right", "c")
			out.append((not ran(console, 60), "C on another cube does nothing"))
			console.press("left", "c")
			return out + [(ran(console, 120), "C starts it")]

		return together([lambda: start(None, True, by_itself), lambda: start(game, True, before_disc), lambda: start(None, False, none), lambda: start(None, True, asked)])

	def languages():
		"""Every text of the screens' sources is in texts.py, and every one there is still in a source."""
		source = {name: (SRC / f"{name}.c").read_text(encoding="utf-8") for name in (*SCREENS, "boot")}
		literal = {name: set(re.findall(r'"((?:[^"\\\n]|\\.)*)"', re.sub(r"#include[^\n]*|/\*.*?\*/", "", text, flags=re.S))) for name, text in source.items()}
		known = {row[0] for _, row in texts.rows()}
		shown = {t for name in SCREENS for t in literal[name] if re.search("[A-Z]{2}|^ID$", t)} - NOT_TEXT
		shown = {t for t in shown if "\\" not in t}
		return [(not shown - known, f"with no translation: {sorted(shown - known)}"),
			(not known - set().union(*literal.values()), f"in no source: {sorted(known - set().union(*literal.values()))}"), (len(known) > 100, f"{len(known)} texts")]

	def spoken():
		"""Each language, chosen in the screen: all that the menu says at each of its six options, which is its buttons and, where the
		disc is needed, that there is none."""
		rows = {row[0]: row for _, row in texts.rows()}
		pages = [["LEFT RIGHT: CHOOSE   A: ENTER"]] * 4 + [["NO DISC IN THE DRIVE", "LEFT RIGHT: CHOOSE   A: ENTER"]] * 2

		def said(text):
			return texts.decoded(texts.encoded(text))

		def one(number):
			out = []
			with Console(tools) as console:
				console.choose("SETTINGS")
				console.press(*["right"] * number)
				console.run(20)
				out += has(console.screen(), said(rows["MONDAY"][number]), said(rows["AT POWER ON"][number]))
				console.press("b")
				console.run(COMES)
				for page in pages:
					console.run(10)
					screen = console.screen()
					lines, good = [line.strip() for line in screen.text.split("\n") if line.strip()], [said(rows[text][number]) for text in page]
					out.append((lines == good, f"{texts.LANGUAGES[number]}, {screen.title}: it says {lines}, not {good}"))
					console.press("left")
			return out
		return together([lambda n=n: one(n) for n in range(1, 6)])

	return [("settings-clock", clock), ("settings-memory", memory), ("settings-start", power_on), ("cartridge", cartridge), ("texts", languages), ("languages", spoken)]
