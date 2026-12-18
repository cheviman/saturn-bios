# saturn-bios

An original Sega Saturn boot ROM, written in a clean room from public specifications, for the console and for chevoz.

This repository holds the specification and the implementation of a boot ROM that replaces Sega's on the console and in the emulator. `spec/bios/` (#1) records what Sega's BIOS does for a Janus disc: the machine state at the jump to the program, every BIOS call Janus makes, and the boot steps a program can observe. `bios/` (#2) is the boot ROM itself, written from that specification, the hardware manuals and Janus alone, which boots a Janus disc and leaves it the state `spec/bios/` gives. The SDK (#3) grows an IP.BIN of its own, with none of libyaul's Sega pieces, for discs that boot on this BIOS, and the BIOS (#4) then grows to what commercial games use beyond Janus: the full function table, the backup library, multi-disc boot and the CD player. Our SAROO firmware starting our discs without the BIOS's IP.BIN check is #5. The work goes in that order, the specification first.

This is one of the projects of [saturn-fullset](https://github.com/cheviman/saturn-fullset), the project's home, where the work is planned and the SDK lives.
