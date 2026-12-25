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

`paths/<place>.json`. **Correction:** the first short trials were clean, but more seeds and the first hours of the 7-day tour were not: the Porsche stood for up to two hours in Norway and Tokyo, touched a car once in Norway and a motorcycle once in Miami. Causes found and repaired: oncoming lanes drawn on top of each other (a fault of our own builder), ramps crossing motorways at the same height, a halt in the middle of a lane change, waiting on road stubs, stand-offs with the contact guard. Norway since then: 15 simulated hours on two seeds, no contact, longest stand 0.6 s. The cities are being rebuilt and rechecked.

**Open faults**
1. Dubai: a roundabout jam (6 minutes once) in an earlier build.
2. Other vehicles sometimes touch each other in the cities, mostly long ones in turns. `tests/close_lanes.py <place>` lists lanes that lie too close.
3. A car now and then appears in view by the test's rule (0 to 2 in two hours).
4. `guests()`: one trial of eight braked at 5.6 m/s2 instead of 3.5 (`tests/guests.gd`).
5. Not modelled: Grimsel closed October to May (needs a second, valley path), Tokyo weekend closures, full stops at stop signs.

**Long runs: no result yet**; restarted after the repairs.

**Next**
- Read the long runs, commit the tables to `reports/`.
- rt/venue: tunnel pairs beside the city paths (Miami: the real PortMiami Tunnel) and a look at `Runtime/venue/app_hooks.patch`; not answered yet. Paths also lie beside the graph (`<place>.path.json`), so a build on another machine always fits. `plug_in.sh` should stop copying `*-core.p9g`.
- rt/streets: kerb offset is now half a lane + 1.12 m; still to do: take the bays from `cache/worldgen/miami/bays.json`, and rebuild Miami after `steady.patch`.
- rt/runtime: lamps from `signals(r)`.
- `python3 Runtime/lab/features.py open director`: go through the rows. Names of real businesses are data only, never on signs. SUMO 1.29.0.1 rebuild.
