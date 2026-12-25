# Tokyo report
**Works.** `scene.py`: 60 s loop, departure, arrival; links use `build_link` behind Tokyo's own mouth. Loop: red light, umbrellas crossing, train, and a 0.5 m lane shift round night roadworks (one lane each way, so no true lane change). Car rain is `car_weather`.

**Measured.** Pictures, mean difference (per pixel) of 255: loop 0/1800 0.04 (1.0); departure 0/loop 0 0.05 (2.8); arrival 360/loop 720 0.05 (2.9, before final tuning). 1280x832: 442 s at 44 samples, peak 5.84 GB; street still 309 s, 5.86 GB. Arrival 5.63 GB, only at 640x416.

**Wrong or unverified.**
- Hero stores and landmarks not placed. Traffic library's second pass not adopted.
- Memory at full size, and in loop frames 500-900 or the arrival at 1280x832, not measured: may pass 6 GB.
- Drops hardly show on the flat tail; pale trousers of the near walker too bright.
- Never viewed: opposing cars in the links, train, indicators, moving footage of this version. Mac not run.
- `render_still.py` keeps the old car rain; not run since the people change.

**Room for rare events.** Sky over the street axis; side streets at lap Y 16.5 and 366.5.

Pictures: `Handoff/renders/tokyo/`.
