# saturn-bios — rules

- **The clean room is not optional**: [`docs/cleanroom.md`](docs/cleanroom.md). Before anything else: no session here opens a
  console BIOS, a disassembly of one or a trace of its code, not even "to check".
- **The hardware is the source of truth.** What isn't known is marked `//?` at the exact spot, with what is known.
- **Nothing twice.** saturn-fullset (`docs/decisions.md`, libjanus's headers) and saturn-chevoz have much of it measured.
- **Two emulators.** A change to the start, the interrupts or the CD passes `tests/run.py` on chevoz and the colour disc
  (`tests/make_disc.py`) on Mednafen: chevoz let a real error through (docs/plan.md, "Known").
- **Every check has its control**: a run where the answer must be the other one.
- **The ROM has no variables**: what it remembers is at a fixed place in work RAM, named in `src/bios.h`.
- **Style**: the repository is in English, conversation with Sebas in Spanish. Tabs. File header with name, description,
  version, dates and author. Comments say why, with the source of the fact.
- **State**: what is pending is in the repository's issues; `docs/plan.md` has the order.
