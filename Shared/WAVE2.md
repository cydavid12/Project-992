# Wave 2 rules (in addition to CONTRACT.md)
Blender ONLY through `Tools/bl bg script.py` (one shared, low-priority slot; expect to wait, so do most work as data and plain Python/numpy). Previews <= 640 px. Never use light or heavy: they belong to the car and Tokyo.
Full scene builds and renders are gated until the user approves the car and then Tokyo. Deliver data, generators and recipes now; label anything unrendered as unrendered.
Brief: /root/.claude/uploads/33cd598c-4113-525d-bfd7-a4fdca5354c3/a4688c8a-Project-992-Codex-Master-Prompt.md. Read only the lines named in your task.
Write tests/assertions alongside, do not execute a test suite. JSON must parse; compiling and sanity-loading your own module is fine.

## Location pack layout (Locations/<slug>/)
location.json  stable slug, agent ID, start minute, traffic side, districts A/B/C + alternate path, segment IDs with allowed successors, weather weights (sum 100), outgoing destination, season profile, fallback segment.
               Follow Shared/schema/ when w11 has published it; until then use the field names in brief lines 157-168.
route.json     per segment: centreline control points in metres [x,y,z], lane widths, lanes, shoulder, bank, speed limit m/s, curvature-consistent (min radius plausible), entry and exit pose/speed/camera. Joined segments must match position, tangent and grade.
events.json    ordinary, rare and traffic cues with anchors, filters, duration range, cooldown, exclusion group, occluders, sound, fallback.
lighting.json  day/twilight/night and seasonal lighting options. audio.json cues. sources.json asset credits.
recipe.py      build(quality) scene recipe using World/ generators, with original geometry; written now, rendered after approval. No real brands, no copyrighted characters.
Original scale and plausible real-world dimensions throughout.
