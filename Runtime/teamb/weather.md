# weather: rain, spray and wind that can be seen
READY __HASH__ (branch fin/weather, origin/main merged)

**Changed.** Rain, splashes and tyre spray are drawn in one pass of their own after the shutter blur (`core/fall.gd`, `fall_effect.gd`, `shaders/fall.glsl`): the ladder pattern came from the blur. Near and far streaks slant with wind and speed and are lit by street lamps and head lamps; splashes on whatever lies level (road, kerb, car roofs); spray of the eight nearest moving cars, red in tail light; low mist (morning, steam on a drying road, cloudburst); swathes 16 to 75 m off that light up under lamps; showers kilometres away over bay, ocean and Everglades; drops from awning rims. Wipers of oncoming cars (`core/wipers.gd`); the Porsche's follow the lab weather too. Umbrellas open one after another, terraces empty out of sight. Awning edges swing with the wind. Lightning of job skyshow lights the drops (hook: group "heavens"); thunder stays with skyshow, none of my own.

**Director** (`director/weather.gd`): Miami, May to October: rain gathers in the afternoon, much of it as heavy showers of 10 to 25 minutes; storms bring 5 to 12 m/s. 120 days a month simulated: January 61 mm, July 151, September 209; July rainy 8 % of the time, clear or cumulus 88 %. Hour pattern, shower and storm strength are my estimate, not data.

**Once after every pack:** `godot --headless --path Runtime/app -s tools/drips.gd -- user://worlds/miami` (47 s here, 634 tiles, 8158 rims, 196 KB). Without `drips.bin` nothing drips. Run it after the facades are packed: the awnings of Ocean Drive were not in the tiles yet when I ran it.

**Cost**, counted, not measured on a Mac. Full storm: 1 pass, at most 7 draw calls, no vertex buffer. 13,200 streaks (most outside the picture and dropped early), 5,200 splashes, 420 swathes, up to 512 puffs, all quads. Overdraw estimated at 1970 x 1281: streaks 0.1 to 0.2 M pixels, swathes 4 M, spray 7 M, mist 2.5 M: about five thin layers, 2 to 4 reads each. Script 0.17 ms here. Gone: up to 9,000 quads in the transparent pass and the Porsche's particle systems in rain. Dry weather without cumulus: pass off. Whether it is cheaper than before only the Mac can say (`--profile`, spot ocean-rain, switch "rain").

**Tests.** `tests/weather_play.gd` (new, real app, headless): 9 kinds, 0 faults. `tests/run.gd`: 247 checks, 0 failed. `tests/weather_view.gd` draws several weathers in one start.

**Files of others:** main.gd, core/lab.gd, core/profile.gd (switch "rain"), tests/run.gd, cast/godot/cast.gd and people.gd (4 lines), vehicle/godot/car.gd (1), facades cloth.gdshader, worldgen awning.gdshader (seen after the next pack; never compiled in a picture).

**Off:** `--no-fall`; `fall.quality` scales numbers; `SHOWERS := {}` in weather.gd for the old rain.
