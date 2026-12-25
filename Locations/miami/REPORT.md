# Miami report (Cycles pass stopped for Operation 48; for the real-time team)
**Reuse**
- `lap.py`: 850 m layout, signal stop, `drive()` (stateful car following and red lights); `traffic_check.py`: clearances.
- `street.py`: hotel row, worn asphalt, concrete deck, bus lane, stains, signals, signs, litter, cloud shadows, cruise ship.
- Assets: World palms (4 kinds), `deco_hotel`, shops icecream/surf/ventanita, roadster, people.
- Light: 20 June 17:00, sun 41 degrees behind left; AgX, exposure 1.3, white balance 7600.

**Looked most real:** `boulevard.jpg`. Why: grazing sun on pastel fronts, moving cloud shade, palm shadows, olive-straw grass, uneven palms, stained road, layers from kerb to hazy skyline.

**Measured, 1280x832, 48 samples:** peak 12.5 to 7.2 GB (**target 6 missed**; 5.5 GB, 1 sample, with the unmerged chase car); 232-296 s before, 369-383 s now. Haze as emission was sampled as lamps: 6 GB. Loop seam 0.67/255. Twelve frames (1300-1311): no flicker. Traffic check passes in all clips.

**Unfinished:** tunnel interiors too bright from outside; `tunnel_mouth.jpg` shows the inside; library mouth kit unused; dolphins and racer never seen in a render (disabled), seabirds only specks; hotel wave, rainbow, heat lightning not built. `street_detail` and `tunnel_mouth` are smaller, earlier previews. Arrival and departure joins not remeasured.
