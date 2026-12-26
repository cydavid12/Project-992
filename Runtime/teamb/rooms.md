# rooms: hand-in (branch fin/rooms)
READY @@

**The fault.** Every window diced for itself, all lit rooms had one strength, their "2700 K" (1.0, 0.62, 0.32) is really 4000 K as light, so after the night balance of 3900 K it came out blue-white; and 36 cd/m2 (shops 130) at the night's exposure of EV 3.7 (white at 16 cd/m2) burned every pane out.

**Now.** One function decides who has light: `lamps()` in `worldgen/godot/shaders/roomfn.inc` (block LAMPS). It takes the middle of the window in the city, so the near pane, the far wall and the kits find the same rooms, and the share of the hour (`p992_lit_home`, `p992_lit_office`). No table, no texture, no new data in the tiles.
- Homes: room by room, some houses fuller, some emptier; 2700 to 3000 K for four in five, 4200 K for one in eight, one in sixteen a television that changes its shot; strength differs ten times.
- Offices: whole floors, tenants 20 to 40 m wide, some empty rooms; floors go dark one after another.
- Hotels (`Runtime/facades` fronts): follow the hour now (it was always 36 %), fuller late.
- Smooth functions: a window dims in or out, it cannot flicker or show half a pane; at far distance they fade into the mean.
- Rooms behind it (kept from the unfinished commit): two depths, curtains drawn, thin or thick, blinds, lamps, kitchen, sofa, somebody in one room of seven; offices are one hall behind all panes. Thrown away: the invented houses opposite as a mirror picture (probes do that), bay and wall numbers in the tiles.
- By day the room is a few hundredths of the street, the curtain is what one sees.
- `window`, `tower_face`, `tower_rail`, `vitrine`, `wyn_glass`, shop panes of the city: colours and strength put right.
