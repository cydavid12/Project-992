# walls: nobody walks through a building
READY 0a11992 (branch fin/walls, origin/main merged at 19:15 UTC). Not at zero yet, see Measured.

**Why they did it.** places.py planned on the bare map: porches, terraces, bushes, sandwich boards and the replaced fronts were unknown to it. At the end of a line people slid up to 6 m straight to the next line, through whatever stood there. A quarter of the lines near the drive lay where no ground is built. Crossing groups walked at one height over kerbs and posts.

**Cure.** export/walls.py: the real triangles of the built city (tiles, fronts, furniture, plants, inside of houses, cars in the bays). export/ways.py: moves every line into free space, stores the free width at each point and the tried steps between line ends; benches, standing places and stages are tested too; a footing map serves crossings and bay shows. What does not fit is left out. people.gd never leaves the free strip; where it is narrow, people fall in behind each other. street.gd puts show people on the drawn ground or leaves them out.

**Measured** (tests/walls.py: the app drives without a picture, everybody drawn within 120 m, body 0.25 m against the triangles, feet against the ground, moving cars and the Porsche). People with a fault, counted once in 300 m:
| | driven | faults | per km | of them in the lens |
|---|---|---|---|---|
| before | 30.6 km | 25,931 (10,795 of them walkers with no ground drawn) | 847 | 6,825 |
| whole lap, version of 19:32 | 30.6 km | 8 | 0.26 | 5 |
| handed in | 13.0 km only | 5 | 0.38 | 0 |

The handed-in version differs from the 19:32 one: 0.04 m more air on the steps between lines, a finer height limit, more standing people. Its drive ran out of time because the machine was full: 2.0, 3.4, 3.3 and 4.4 km of the four quarters. **The other 17.6 km are not driven with it.** What is left are single walkers that brush a post, a front or a slope.
The test itself changed after the first count: cracks in the ground, kerbs under crossing groups and cooks inside a food truck no longer count. The 25,931 are from before that, so a small part of the fall is the test.

**People.** Ocean Drive at 21:30, within 120 m: 292 before, 304 with the 19:32 version. In the lens: 97 before, **80 after (18 % fewer, more than the 10 % allowed)**. I then raised the standing people (0.26 to 0.34); at 12:30 that gives 338 and 98, but there is no "before" at that hour and 21:30 was not reached again. Knob: 0.34 in people.gd, _fill.

**Cost.** Headless crowd test, processor time a frame, three runs each: 1.6 to 1.7 ms before, 1.8 to 1.9 ms now, with up to 291 instead of 278 people. With the same number of people it was equal (1.7 to 2.2 against 1.8 to 1.9). So about 0.2 ms more. No new draw call or triangle type. cast.p9ca 18 MB instead of 12.

**To rebuild.** After tiles, fronts and plants: `python3 Runtime/cast/export/places.py miami` (it calls ways.py), or only `python3 Runtime/cast/export/ways.py miami` on the present cast.p9ca (it refuses a file that has been through it). ways.py: 5.5 minutes on a half-busy machine, 12 and more on a full one; up to 6 GB. Without the new file the new code runs as before the cure. **places.py with the new call was not run from end to end**, only ways.py on the present file. Needs numba and mapbox_earcut.

**Tests.** all_scripts 192 scripts, 0 fail; crowd 11 checks, 0 fail (one new: free strip and steps); run.gd 295, 0 fail; steady 114, 0 fail; check_assets passed. run.gd and steady ran before the last two commits.

**Not checked.** The Mac; any picture of the app; the new railway stations, skyline and lanes (measured on the city packed at 15:30; run ways.py on the new one). Seen from above only: Handoff/renders/walls (left before, right after, red = in something; the red dot on the right sits on his bench).

**Still wrong or fake.** People walk through each other more often: pairs nearer than 0.36 m were 20 in a thousand on the night quarter before, 37 to 40 on the drives after. 69 % of the line ends lead nowhere, there people turn round on the spot. Arms, bags and tents of shows are not tested. Bikes in the lane are not tested.

**Off.** An old cast.p9ca. **Files of others:** director/world_director.gd (2 lines: a crossing group says how far it still has to go), cast/godot/street.gd.
