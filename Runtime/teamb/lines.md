READY c89274f
# Lines, second round (branch fin/lines)
The set path, `network.json` and `bays.json` are unchanged (compared byte by byte).

**Whole drive, squares of 1 m.** The city of 11:22 is complete; the new tiles are 149 of 158 beside the drive (missing: 14 to 17 east at km 26 to 27, and -15,-14), so a small part of the drop is only missing ground.
| | city of 11:22 | now |
|---|---|---|
| paint sunk, level 0 / 1 | 245 / 133 | 108 / 97 |
| paint closer than 3 mm | 282 / 66 | 38 / 26 |
| paint over 2 cm up | 43 / 33 | 2 / 7 |
| gutter sunk / close / up | 168 / 2599 / 27 | 1 / 316 / 6 |
| double line gone / one of two | 59 / 1 | 26 / 0 |

(Before the first round: 2635 sunk, 2769 close, 674 up at level 0.)

**The list of 10:40**
- km 19.1, 19.26: whole. The turning lane changes sides there; the line now bends once instead of two lines lying over each other and being cut.
- km 20.7: edge line runs through on the outside of the car, dots between the ramp and the lanes.
- km 24.5: one taper instead of a 2 m jump. In general, ends that face each other near the drive are tied by a bend: 102 places.
- km 14.36, 17.71, 17.75, 18.12 ARE junctions (streets that join). The line stops there on purpose, now before the joining street; the loose 10 m stub inside the junction at 14.36 is gone.
- km 7.64: the ground is pushed under the deck, and ground lines no longer hang 36 cm over the gap.
- Road ends at km 15.9 and 17.2: no fault. Side streets the camera never sees, left out by the visibility list. The check knows that now.
- Kerb feet 329 m: almost all a fault of my check (it took a slanting edge for the foot). 19 m are left.

**Rules on the new tiles:** `wg_drive`: path never more than 9 cm off the surface, no hole or step; 2 gaps in a parapet, km 14.13 and 25.72, both also in the city's list. Line rules: 0 across a lane, 0 under the car. `wg_check.py` as a whole and `wg_walls` did NOT finish (stopped after 9.7 and 5 minutes on the loaded machine).

**City's validation.json:** wall in the road: 11 of 41 within 60 m of the drive, none nearer than 10 m. Object on the road: 7 of 20 are lamps or signals within 14 m; the one 1 m from the path (km 16.5) is a lamp 14 m above it. Nearest at road level: a pedestrian signal 2.6 m from the path at km 8.88; lamps 2.5 m from it at km 25.13 and 25.17 stand 0.7 m up on the parapet. The check ignores height.

**Cost, 12 tiles:** level 0 paint 44315 to 43709, gutter 17508 to 18759 triangles, together 0.2 % more of the ground; level 1 less. No draw call or texture read.
**Tests:** `test_lines.py` all good.

**What a driver would still notice** (from about 25 plan drawings)
- 3.43: right edge line stops and starts again 2 m lower where the ramp joins
- 3.4 to 4.1: 44 m of paint still sunk in decks
- 8.02: edge line ends in a small hook, a second short line beside it
- 10.8: parking bays painted between two roads that lie side by side
- 24.5: the taper is short (1.5 m sideways in about 8 m); dots run across the third lane
- 25.72: the turning lane ends dead at the bridge, lanes jump about 1.7 m
- 26.6: 8 m of double line on its own on the bridge, no edge lines
- 28.2: two crosswalks lie across each other
- 10.8, 14.1, 14.2: warning plates stand 3 to 12 cm above the ramp (52 m in all)

**Not checked:** no engine picture, no Mac, no full build. Pictures `Handoff/renders/lines/tiles_*.png` are drawn flat from the real tiles.
**Needs** a new state (about 6.5 minutes here) and the ground tiles, levels 0 and 1. Off switch: none, revert the commits.
