# Real Miami as the measure
Loop: real pictures -> numbers -> the same view in the engine -> gaps with owner and direction -> change -> render again -> keep only what lowers the gap and looks better.
- `collect.py list | get`: driving sequences from KartaView. `../recon/refs_fetch.py get miami`: 42 chosen photographs (Wikimedia Commons). Pictures stay in `cache/`, for looking and measuring only.
- `calibrate.py build`: real ranges per light in `real.json`. `calibrate.py check picture.jpg --light day|overcast|dusk|night|wet_night [--no-car]`: gaps, worst first.
- A round = one full-size picture before, the change, the same picture after, both checks saved as `reports/<date>_<track>_<what>.json` with the two pictures in `Handoff/renders/calibration/`. A change that lowers a number but looks worse is undone: numbers point, eyes decide.
- A plateau = three rounds with less than 5 percent gain in mean gap and no fault named by an independent reviewer; the owner's eye is the last word.
- The ranges are wide (many cameras): inside the range means "not measurably wrong", never "looks real". The deciding test is our view beside the real picture of the same spot and light.
- Limits: colours of a photograph depend on its camera, so only ratios, hue directions and texture strengths are used; zones are found by simple rules, so look at the picture before trusting a large gap. Movement (traffic, palms, suspension) needs video and is not measured here yet.
- Sources not used: YouTube downloads (terms), Google Street View copies (terms), archives without a stated licence. Mapillary, Pexels and Pixabay need a free key of the owner.
