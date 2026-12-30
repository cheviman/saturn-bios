# The clean room

The console's BIOS belongs to Sega. This ROM does its job without a byte of it, and these rules keep it so. They are
saturn-fullset's (`docs/cleanroom.md` there), for a ROM.

- **A session that writes here never opens a console BIOS**: not its bytes, not a disassembly, not a trace of its
  instructions, not another project's listing of it. A BIOS may be on the same machine; its file is not read.
- **What can be used:**
  - the hardware manuals (SH7604; SCU; SMPC ST-169-R1; VDP1 ST-013-R3; VDP2 ST-058-R2) for hardware facts, in our words;
  - the headers of our own libraries (libjanus) for the services' addresses and arguments;
  - black-box measurement: a disc of our own runs on the console's BIOS, makes calls or changes one thing at a time, and
    only its answers are read.
- **Every fact says where it comes from**, in the comment that uses it. What isn't known isn't made up: it is marked `//?`.
- **The disc's own code is run, never copied.** The security code and the area codes are Sega's and are on every disc. This
  ROM doesn't compare them, as the console's does, because it would have to carry them. The tests take libyaul's copies
  from the toolchain's folder when they run.
- **No BIOS, disc or picture of the console's own screens enters the repository.** The logo, the sounds and the CD
  player's pictures, when there are any, are drawn by us.
