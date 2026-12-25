# Director: where it stands (25 December, 16:50 UTC)
Resume here; the traffic work is handed over in **`HANDOVER.md`**. How things work: `API.md`. Owner's order: version one = the present 29.8 km Miami route (CONTRACT, "Version one"). Other places and the long Miami route wait.

**Done**
- Path and graph travel together: the drive sits in `<place>.ambient.json` beside its `.p9g`, with the graph's MD5. One changed byte and the drive is refused with an error (tested). `build_all.sh` always makes both.
- Miami rebuilt on the current network (`wg_import.py`, then `network.json`): all 221 roads of the published path kept. `tests/check_height.py miami` compares height and lane every 5 m.
- Speed as part of the show (OWN31): `stretches` in `paths/miami.json` (cruise, city, flow, pull; from `pace` in `points.json`), run by `_pace` in `world_director.gd`. In rain no hard pulls. `ego()` also gives `throttle`, `stretch`, `pull`. `speed_choice` (0.6 to 1.2) scales it.
- Overtaking works (it never did before, for anybody): `lane_room` tells how long a lane can be kept.
- Miami's sunshine matched to records (`sunshine.py`).
- Grimsel winter drive, painted parking bays.

- Miami on the measured bridge heights (25 December, 11:40): `tests/check_height.py miami` 99.9 % within 5 cm, worst 10 cm, no point without a street; `tests/low_decks.py miami` finds nothing. Julia Tuttle deck 14.4 m at km 21.2.
- Graph, drive and world are tied by checksums; anything that does not belong together is refused and nothing drives (`tests/mixups.gd`). Likely cause of the floating car on the Mac: a graph built without the city's `network.json`, or one from before 09:31 UTC on 25 December. Both put km 20.4 at 7.8 m and km 22.8 at 17.0 m, where the city has 1.4 and 2.4 m.
- `built.py pack|install miami` packs and unpacks the finished set for the final package. The set does not go into git: every machine builds the city first, then the graph.

- Two traffic versions: `traffic_sim.gd` (default) is f6fc590, the one of the four 7-day runs, plus one fix: the time to a lamp counts braking (it had crossed a red light by 0.04 s on the new graph). Two 7-day runs on the new graph (`reports/miami_2x7_days_new_heights.md`, 33.6 h, seeds 105 and 106): 0 contacts, 0 red lights, longest stand 207 s. `tests/lamps.gd` tries thousands of approaches to a changing light: 0 on red in 11,700 (default) and 9,100 (new version), 5 in 9,100 with the old estimate. `traffic_sim_next.gd` is the one being worked on; switch: `next_traffic` in `world_director.gd`, tests `traffic=next`.

**Tests:** `tests/laps.gd` (one lap, speed per stretch), `tests/longrun.gd` (days), `tests/guests.gd`, `tests/close_lanes.py`.

**Open**
- Default traffic: brake jolts up to 9.5 m/s2, stands over 4 minutes now and then, and a rare red light (1 in 4,500 approaches of `tests/lamps.gd`, seed 22). All three are the reason for the new version: `HANDOVER.md`.
- For others to add, so that a wrong graph can be told from a right one: `network_md5` in `tiles.json` (`Runtime/worldgen/wg_tiles.py`) and `world.json` (`Runtime/worldgen/godot/pack.gd`); `Runtime/app/main.gd` must look at the answer of `director.setup()`. Until then a world without the entry is only warned about.
- Miami, four 7-day runs on f6fc590 (`reports/miami_4x7_days.md`): 67 h, 1,594 km, 0 contacts, 0 red lights, never off the drive, 2 stands over 4 min, both at the light on SE 2nd Avenue (km 10.8): still to fix. No 30-day run finished yet; the other nine places not repeated on this code.
- Other vehicles sometimes touch each other in Miami, mostly NW 1st Place under I-395: that deck is only about 2.3 m above the street in the built network.
- `guests()`: one trial of eight brakes at 4.0 m/s2 (wanted 3.5).
- Long Miami route (first version 125 km, too long) and branches chosen per lap: code is in, planning stopped by order. `miami-long` in `points.json`, `places.json`.
- Elysium, Swiss Alps and Nocturne are shorter than an hour. New York, Tokyo and the rest have no `pace` yet.
- SUMO: builds here used 1.29.0; fresh machines need 1.29.0.1.
