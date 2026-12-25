# Elysium report (second pass)
**Cost, 1280x832, 48 samples, 4 cores, present car:** before 419 s, 10.65 GB. After: loop 325-379 s, 6.6 GB (6.8 on a second frame); departure 464 s, 6.7 GB; arrival 6.4 GB at 480 px. **Still over 6 GB:** the scene alone is about 3.4 GB; it needs lib/chasecar. Cloud volume: +0.4 GB, about twice the time of the same frame without it (55 s against 26 s at 640 px).

**Done (stills viewed):** haze no longer sampled as lamps; 4096 sky; lighter cloud mesh and scans; clips load only what they see. Cloud sea is a volume within 3 km: towers, valleys, soft drifting tops, wisps at the road edge. Far masses have their own meshes, vines, roots, fall mist, three flocks; haze graded by height. Dense silver grass, stones, moss; damp patches; mist beads on the car. Departure ends dark (0.1 of 255): closed far end, light lock; stone to concrete seen in `exposure_strip.jpg`.

**Measured:** seam 0/1800 0.51 of 255; 12 consecutive frames: steady differences, no popping.

**Wrong or never seen:** moving clips; arrival's first frames; wisps and damp patches in a still; sunlit cloud near white; left rock slope still plain; no ground roots; road patches look black (kept at 5 per km); terrain_far peaks and living-world effects not tried.

**Events:** temple and dragon on (one still each); glider and second moon declared but off: not seen in place. Rising fall and forest pulse left out.
