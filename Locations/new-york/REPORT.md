# New York: second pass, stopped unfinished
The avenue is invented. It will be rebuilt from the real street on `loc/new-york3`.

**Useful for that session**
1. Tunnel: `ny_tunnel.py`, `ny_plan.shift`, `ny_street.island/ramp_lines`, `ny_places.anchorage`: two tubes, themed lining. The loop tube was viewed; the arrival and departure links were never rendered.
2. Stores: `ny_places.hero_stores/flank/carve`: seven shops and a newsstand; only the deli corner was viewed.
3. Road: `ny_look.rough_up` (breaks reflections, calm puddles), `ny_street.tar/LOWS`, worn paint in `ny_kit.marking`.
4. Signs: TIDE, ORPHEUM, HALCYON, MERIDIAN, ENCORE and WANDER replaced, from memory, not looked up. The shared list in `World/buildings_shops.py` still has SECOND STORY BOOKS, a real shop.
5. Scene: `hide_viewport` on static objects saves about 0.3 GB; `ny_scene.living` adds litter, flags and camera look (built, never rendered). CarWeather is off: the car looked paler.

**Measured.** Preview 960x624, 20 samples: 128 s, peak 5.0 GB. Build 97 s with a saved car.

**Not checked.** Loop closure, joins and flicker since these changes; final code as a picture; full-size crops. Six events are coded but disabled: none was judged.

**Pictures.** `pass2-*` are previews of earlier code; the others are from pass 1 and still show TIDE.

**Still fake.** Dark plain walls, smooth road, dark walkers, soft textures.
