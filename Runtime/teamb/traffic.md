READY a55706a
# Traffic (branch fin/traffic)
**Rebuild needed:** the road graph of the city: `Runtime/director/build_all.sh miami` (about 15 min here), then `tests/stop_lines.py miami`. Without it the faults 2 and 3 stay.
1. **Lane 1284 (nocturne).** It was the Porsche itself. The drive uses that road twice, once turning left, once straight on; the table "how long can it stay in this lane" kept only the second visit, so it held the wrong lane at the lights for ever. Now the shorter value counts (world_director.gd), and the four-minute way out also works 24 m before the line. Dubai, Iceland, New York and Norway also use roads twice.
2. **Cars drawn up to 3 m off, touching at the line.** The cut at the stop line left unevenly spaced lane points (2273 lanes, 4094 turns); road_graph.gd counts on even spacing. build_graph.py now spaces them evenly.
3. **Stop lines.** On the drive no lane ends past its line (before: 1); 46 of 50 end 0.4 to 2 m before it. 17 lanes with a lamp have no painted line near.
4. **Red light on a wet road**: fix copied from the new into the default traffic.
5. **Jam.** A dense run on the old graph locked a junction for 19 min (default traffic). Now a car that stands in a junction for 150 s while the Porsche stands 180 s is taken away, also in sight.
6. **Step cost, full causeway, 77 cars** (loaded machine, median / worst): 12.7 / 41.8 ms before, 3.4 / 12.2 after, bit for bit the same traffic. Cause: every car compared box by box over 200 m, not stock.fill. New traffic: 25 to about 13 ms, its far pairs spread over three steps. World conditions moved to a step of their own.
7. **More cars near the Porsche in town**: target 62 to 92, near streets first. Moving cars at 15 to 60 m on 12 places: 2.4 to 3.6 on average, parked ones come on top.
8. places.py: bays on bridges and lowered strips take the height of that surface (not run: needs the city). parked.gd is street's, unchanged.

**Tests**: run.gd 185, 0 failed. Lamps: 6000 approaches, 0 on red, hardest brake 4.1. Nocturne 2.4 h: longest stand 38 s. Miami default 2.4 h (before 5): 0 contacts, 0 red, longest stand 104 s, brake 4.1. New: knot.gd, step_cost.gd, a spacing check in stop_lines.py.
**Not clean**: in that Miami run 3 pairs of other cars brushed and 901 cars appeared, nearly all on the causeways beyond 760 m (stock.gd fills there on purpose). New traffic, two runs of 1 h so far: 0 contacts, camera entered 1 to 3 s against 1243 s in 2.4 h with the default. It is not the default: no 7-day run was made.
**Off**: DENSITY in world_director.gd; next_traffic picks the new version.
