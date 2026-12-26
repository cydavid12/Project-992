READY 7f4707d
# Street: painted lines, utility marks, street life (branch fin/street)
**Lines.** Cause: each road painted its own edge and centre lines from node to node; where roads part or join the carriageways overlap, so the lines of one ran over the lanes of the other. New `Runtime/worldgen/wg_paint.py`: edge and centre lines are cut where they run at a small angle over the lanes of another road on the same level, and in a 2.3 m strip where the set path crosses them; doubled lane dashes and stop lines of the lesser road go too. Hooks: `plan_marks()` in wg_ground.py, state hash in wg_state.py.
- Check in wg_check.py ("line across a lane", "line under the car"), 60 m to each side of the whole path, counted per road and 100 m: before 86 + 49, after 0 + 0. It measures the paint plan kept in the state, not the paint in the .glb files.
- Picture: `Handoff/renders/street/lines_before_after.jpg` (left before, right after; km 8.0, 8.95, 9.0; bench light, not the app).
- Cost: about 12 s more once per ground build; slightly less paint, no new draw calls.

**Utility marks** (`Runtime/streets/street_paint.py`): 1273 marks, 784 m2 before; 34 marks, 5 m2 after; thinner, mostly road colour. None stood in the pictures drawn, so their faded look is not judged.

**Street life** (earlier worker's commits, read through now): kerbs 80 to 95 percent full, cars stand on their bay, causeway filled out of sight (`stock.gd`), pavements and clutter by street and hour. Off switch: `Busy.life = false`.
- MacArthur at 13 h, one short trial: 7.9 cars seen ahead (15.8 within 150 m) against 1.4 (2.6) with it off.
- COST: the simulation step took 20 ms against 3.8 ms with it off on this overloaded machine. The Mac must measure this first; lower `Busy.causeway()` if it hitches.

**Tests**: tests/run.gd 182 checks, 0 failed (7 parts missing here: no city, no cast). tests/street_life.gd 658 checks, 0 failed.

**Not checked**: wg_check.py as a whole (no full city here), only its new part; the app with the built city; parked cars, people and clutter in a picture; cost on a GPU; triangles of the added clutter.

**Still wrong or fake**
- km 20.6 to 20.8, 24.5 and 19.1: the set path itself runs along an edge or centre line, so that line is missing there for up to 100 m or more. The path should move into a lane.
- Edge lines jump sideways where the lane count changes at a node (km 5.9, 7.9).
- Small hook of yellow at the gore of km 9.0; no white chevrons in the gores; paint is too clean and even.
