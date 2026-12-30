#!/usr/bin/env python3
"""
Name:         slave.py
Description:  The slave's start against the console's: when it gets to the program after SSHON, and until when a call sent to it
              is kept (slave_program.c).
Version:      0.1.0
Created:      29-12-2026
Modified:     29-12-2026
Author:       Sebastian Toyos

One of the ports made with Janus calls its slave some 1,100 to 1,400 cycles after SSHON. The console's slave is still in its BIOS then and takes the
call at its entry; this ROM's was in the program at 968, and the call was lost.
"""

import disc

THERE = 2808	# cycles, with the console's BIOS 1.00 (U+E) in chevoz (29-12-2026)
SPREAD = 100	# the master looks at its timer every some 30, and chevoz runs the two SH-2s in turns
STEP = 64	# cycles between two of the calls


def cases(tools):
	"""(name, function that returns [(ok, what)])."""
	code = tools.program("slave_program.c")

	def slave():
		text, log = disc.boot(tools, disc.disc(tools.work / "slave", "slave", tools.ip(), code), "DONE")
		said = dict(row.split(" ", 1) for row in text.split("\n") if " " in row)
		if "there" not in said or "kept" not in said:
			return [(False, f"the program ran to its end\n{text}\n{log[-800:]}")]
		at, kept = int(said["there"]), said["kept"]
		sent = THERE // STEP - 1	# the last one sent before the console's slave is there, less one for the turns
		return [(abs(at - THERE) <= SPREAD, f"the slave is in the program {at} cycles after SSHON, the console's {THERE}"),
			(kept[:sent] == "1" * sent, f"each call of the first {sent * STEP} cycles is taken: {kept}"),
			("0" in kept, f"control: one that comes during the program's own start is lost: {kept}")]

	return [("slave", slave)]
