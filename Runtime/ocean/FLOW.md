# Bay flow and puddle ripples

Current near sea walls, piers and channels, from the depth map the ocean already has. One 256² map, 2 m cells, 512 m window, snapped to 32 m and rebuilt only when that window moves. Channels: flow xz, a foam line a few metres off the wall (the coast mesh covers the first cell), proximity. Eddies sit in the lee of a thin obstacle. Open coast with exposure keeps the shore solver; this map does not run there.

Rain on the bay is in the water fragment: fine rings up close, rings about 1.6 m across from a bridge, a rough skin far, a lighter body, and a darker sky reflection. Calm day roughness stays low so a bridge on screen stays sharp. The day mirror reuses the night view at partial strength.

## Cost

Triangles unchanged: the same clipmap, 262880. No extra geometry.

Flow, only on a rebuild: 1 init, 8 jump-flood passes, 1 flow pass, each 256². Bed samples live in that pass, not on the screen. While the camera stays inside the snap, zero dispatches. The water shader reads the map once. Two more taps only where proximity is above about 0.05.

Night mirror: 1 tap when the pixel is calm, else 5 fixed taps (the old 9 moved every frame and grain was the result). Day: the same 768×304 view, every 8th frame, mixed at 0.42, and skipped in heavy rain. Night still updates every 6th frame.

Puddles: one shared 256² RG16F (height and the previous height), one wave-equation dispatch a frame, 4 neighbours. The road shader takes 3 taps inside the 24 m window. Rain drops and up to 8 wheels write into it. `ripple.gd` starts from the ocean; if it is missing, puddles keep the drawn rings.

## Off

`configure({"flow": false})` sets `flow_on` to 0 and stops the rebuilds. A failed flow compile does the same.

On the ripple node, `on = false` clears the window flag. The include then uses the drawn rings and does not read the sim.
