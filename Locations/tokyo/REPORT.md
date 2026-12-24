# Tokyo report
**Works.** `scene.py`: 60 s loop, departure and arrival. Both links use `tunnel_build.build_link` behind Tokyo's own mouth; the opposing carriageway parts behind a wall. Loop: red-light stop, umbrellas crossing, train, and a 0.5 m lane shift with indicators round night roadworks (each direction has one lane, so there is no true lane change).

**Measured (draft; final pictures still rendering).** Loop state at frame 1800 equals frame 0 for camera, car, people, traffic, lamps, rain and ripples. Arrival frame 360 against loop frame 720 as pictures: mean difference under 0.1/255, 2.9/255 per pixel (render noise and small tuning between the two). Peak memory 5.3 to 5.6 GB at 640x416.

**Wrong or unverified.**
- Hero stores (`World/stores`) and landmarks: not placed yet.
- Traffic is still the first, simple set-up; far-left upper walls are plain.
- Drops show on roof, glass and haunches; hardly on the flat tail.
- Opposing cars inside the links, the train in the finished picture, moving footage, 2560x1664, the Mac: never viewed or run.
- `render_still.py` still uses the old car rain and was not run after the people change.

**Room for rare events.** Sky above the street axis; side streets at lap Y 16.5 and 366.5; roofs at Y 230-330.

Pictures: `Handoff/renders/tokyo/`.
