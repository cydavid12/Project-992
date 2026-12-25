# Director: where it stands (25 December, second wave)
Resume here. How things work: `API.md`. One set path per place; the Porsche follows it, everything else stays live.

| Place | km | minutes (estimate) | signals | tiles | ends join by |
|---|---|---|---|---|---|
| miami | 29.8 | 60 | 67 | 127 | loop |
| new-york | 38.7 | 140 | 257 | 170 | loop |
| tokyo | 31.4 | 81 | 119 | 145 | loop |
| dubai | 44.6 | 56 | 20 | 208 | loop |
| amalfi | 28.7 | 48 | 0 | 131 | tunnel |
| norway | 47.8 | 53 | 0 | 194 | tunnel |
| iceland | 93.0 | 85 | 0 | 433 | tunnel |
| swiss-alps | 27.9 | 29 | 0 | 120 | tunnel |
| nocturne | 15.5 | 35 | 29 | 51 | loop |
| elysium | 20.8 | 19 | 0 | 106 | loop |

`paths/<place>.json`. All ten were driven in trials of 1.7 to 2.4 simulated hours: the Porsche touched nothing, ran no red light and, except in Dubai, never left the path. New York's lap really takes about 90 to 100 minutes, thanks to green waves (signals timed along the path).

**Open faults**
1. Dubai: a jam at a roundabout on Al Khaleej Al Tejari 1 Street (6 minutes once); the car left the path twice in that run.
2. Other vehicles still touch each other now and then (0 to 3 pairs in 1.7 h in the cities), mostly long ones in turns or where the map's lanes lie too close. The Porsche has its own guard.
3. A car now and then appears in view by the test's rule (0 to 2 in two hours).
4. `guests()`: 8 trials, never touched, steers round or waits; one braked at 5.6 m/s2 instead of 3.5 (`tests/guests.gd`).
5. Not modelled: Grimsel closed October to May (needs a second, valley path), Tokyo weekend closures, full stops at stop signs.

**Long runs: no result yet.** A 7-day tour and 30 days per place were started in the background at the end of this wave (`/tmp/tools/week.json`, `/tmp/tools/m30_<place>.json` on that machine, lost if it is reclaimed). Table: `tests/report.py`.

**Next**
- Read the long runs, commit the tables to `reports/`.
- rt/venue: tunnel pairs beside the city paths (Miami: the real PortMiami Tunnel) and a look at `Runtime/venue/app_hooks.patch`; not answered yet. Paths also lie beside the graph (`<place>.path.json`), so a build on another machine always fits. `plug_in.sh` should stop copying `*-core.p9g`.
- rt/streets: kerb offset is now half a lane + 1.12 m; still to do: take the bays from `cache/worldgen/miami/bays.json`, and rebuild Miami after `steady.patch`.
- rt/runtime: lamps from `signals(r)`.
- `python3 Runtime/lab/features.py open director`: go through the rows. Names of real businesses are data only, never on signs. SUMO 1.29.0.1 rebuild.
