# Miami: first real score

Pictures: the owner's Mac, 25 December, 2560x1440, ultra, 60 to 90 frames (`Handoff/renders/mac/`, code 5b0ac3d for Ocean Drive, b31cc1f for the route). Repairs made after that are not in them. Judged by a fresh reviewer who made none of the work and saw no earlier opinion, each picture beside a real photograph. The reviewer is an AI, no human has checked the points; the lab checked the most serious claims in the full pictures and removed one wrong sentence (a "crumpled" car at low sun is an open racing car).

**The most a still can earn is 85.** Natural movement (10) and stability over time (5) were not tested. The goal is 95 of 100 for every place, about 81 of 85 here. Places are never averaged.

| Place | architecture 20 | lighting 20 | materials 15 | geography 15 | vehicle 10 | detail 5 | **of 85** | likeness |
|---|---|---|---|---|---|---|---|---|
| Ocean Drive, day | 9 | 11 | 7 | 7 | 7 | 3 | **44** | +0.32 |
| Ocean Drive, low sun | 9 | 11 | 7 | 7 | 7 | 3 | **44** | +0.38 |
| Ocean Drive, dusk | 8 | 6 | 7 | 5 | 6 | 3 | **35** | +0.85 |
| Ocean Drive, night | 8 | 5 | 7 | 5 | 6 | 3 | **34** | +0.86 |
| Ocean Drive, rain | 8 | 7 | 8 | 5 | 6 | 3 | **37** | +0.97 |
| MacArthur Causeway, km 6.5 | 6 | 10 | 6 | 5 | 7 | 2 | **36** | +0.23 |
| Downtown, km 8.8 | 8 | 11 | 8 | 3 | 7 | 3 | **40** | +0.14 |
| Downtown, km 10.2 | 12 | 12 | 8 | 7 | 7 | 3 | **49** | +0.18 |
| Brickell, km 11.8 | 11 | 11 | 8 | 5 | 7 | 3 | **45** | +0.06 |
| Wynwood, km 18.2 | 10 | 11 | 8 | 3 | 7 | 3 | **42** | +0.47 |
| Julia Tuttle, km 20.4 | 3 | 7 | 6 | 3 | 5 | 1 | **25** | +0.55 |
| Julia Tuttle, km 22.8 | 3 | 8 | 6 | 3 | 5 | 1 | **26** | +0.77 |
| Julia Tuttle, km 24.6 | 8 | 9 | 7 | 5 | 7 | 2 | **38** | +0.25 |
| Collins side, km 26.4 | 8 | 11 | 7 | 4 | 7 | 3 | **40** | +0.54 |

Likeness (`Runtime/reference/likeness.py`, 178 real sequences): 0 = as close to real drives as they are to each other, 1 = as far as the oddest real one. It names no fault. Dusk, night and rain are weak values: only 2 night sequences.

**Not scored:** km 2.2, 4.6, 13.4, 15.6 and 28.2. All five show the same concrete ramp instead of their place (likeness about +1.0).

## The three faults that cost most, per place

### Ocean Drive, day: 44 of 85
A good game picture of Ocean Drive, but the bare park, the plain white wall and the simple parked cars give it away.

- **7 points, nature** (box [0, 220, 1000, 640]): Left side: the park is an open flat lawn with a few thin palms and a large plain block behind it. The photograph shows a closed wall of big dark trees along the whole park edge, with deep shade under them.
- **6 points, facades** (box [1720, 0, 2280, 570]): Right: the big side wall is a flat white sheet with a few small windows and a smeared dirt band. It looks like a box with a picture on it. The photograph shows almost no bare wall here: palms, awnings and shade cover the fronts.
- **6 points, vehicle** (box [1640, 520, 2560, 1440]): Right: the parked cars look like plastic models. The white car has thick smooth panels, blank tail lamps and no badge. The near brown car is a smeared shape with a melted mirror. The photograph shows real makes with crisp trim and lamps.

### Ocean Drive, low sun: 44 of 85
The warm sky is pleasant, but the light does not agree with itself and the cars and park look like a game.

- **7 points, nature** (box [0, 220, 1000, 680]): Left side: the park edge is open lawn with thin palms and a plain block. The photograph (same place, other light) shows a dense row of large trees that hides everything behind it.
- **7 points, vehicle** (box [1300, 450, 2560, 1440]): Right: the parked cars are not believable. The grey off-roader has blank panels, a floating roof rack and a dull clay look. The photograph shows ordinary intact cars.
- **5 points, light** (box [1500, 0, 2560, 1000]): Right and centre: the light does not hold together. The tree at the right edge and the left kerb glow strong orange, while the road, the wall and the cars beside them stay flat blue-grey with almost no long shadows. Real low sun gives clear long streaks and warm edges on everything it reaches.

### Ocean Drive, dusk: 35 of 85
The bright green windows and the green glare on the van destroy the illusion at once.

- **11 points, facades** (box [0, 150, 1120, 530]): Left: about forty windows glow the same bright green, like flat light panels, and tint the whole building green. The photograph shows few lit rooms, in dim warm yellow, with depth behind the glass.
- **7 points, worldgen** (box [0, 90, 1180, 550]): Left and centre: a very large plain apartment slab stands behind the park and closes the view. It does not look like Ocean Drive. The photograph shows low curved Art Deco hotels with balconies, name signs and lit palms.
- **6 points, vehicle** (box [1500, 330, 2170, 890]): Centre right: the white van is a blank smooth box. Its side carries a harsh green smear and a white glare, and its back has no real door gaps, badge or lit lamps. The photograph's cars have clear lamps, trim and soft reflections.

### Ocean Drive, night: 34 of 85
Green window light floods the picture and no real street at night looks like this.

- **12 points, facades** (box [0, 150, 1120, 530]): Left: the apartment block has dozens of equal bright green windows with a green haze over the wall. The photograph shows mostly dark windows and a few warm yellow ones with frames and curtains.
- **7 points, runtime** (box [840, 620, 2560, 1300]): Right: strong green edges run along the near dark car and our car, and the body of the near car is lost in black. The photograph shows neutral street light on the cars, with the paint and shape still readable.
- **6 points, worldgen** (box [0, 90, 1180, 570]): Left: a wide, plain apartment slab and an empty black park stand where Ocean Drive should be recognisable. The photograph shows low Art Deco fronts on one side and a row of palms with lights round the trunks on the other.

### Ocean Drive, rain: 37 of 85
The wet road is the best part, but it mirrors bright green and red windows and so looks false.

- **11 points, facades** (box [0, 140, 1120, 530]): Left: the windows are flat bright green panels and the top row is red. The photograph shows neon only on signs and ledges, and room windows that are dark or warm.
- **6 points, runtime** (box [0, 540, 1120, 920]): Left and centre: the wet road shows separate clean blobs of green and red, like coloured lamps under glass, on a road with few puddles or rough patches. Real wet asphalt pulls lights into long broken vertical streaks.
- **6 points, worldgen** (box [0, 90, 1180, 550]): Left and centre: the place is not recognisable. A plain apartment slab leads the view. The photograph shows a stepped Art Deco hotel with a tall neon name sign, orange lit ledges, wrapped palms and full terraces.

### MacArthur Causeway, km 6.5: 36 of 85
The skyline is made of plain white blocks and the road is a bare grey sheet, so it reads as an older game.

- **9 points, worldgen** (box [0, 310, 1430, 520]): Left and centre: the skyline towers are plain boxes with a fine grid and no glass, tops or setbacks. The photograph shows blue-green glass towers softened by haze.
- **8 points, worldgen** (box [0, 500, 2560, 830]): Left and right: the road edges are wrong. The render has concrete walls and open water close on both sides. The photograph shows a wide grass strip and hedge with a steel rail on the left, cruise ships behind it, and a dense green belt on the right.
- **5 points, runtime** (box [800, 485, 1480, 555]): Centre distance: a hard dark brown band crosses the road and a piece of the left wall is almost black. The car beyond it is deformed, with a broken roof. The photograph shows a clean road that runs on to the horizon.

### Downtown, km 8.8: 40 of 85
A clean sunny junction, but it is not the place in the photograph.

- **10 points, worldgen** (box [1480, 0, 2560, 580]): Right: the landmark buildings are missing. The photograph shows a white eight-sided Art Deco tower, a slanted glass block and a low stone hall with gates. The render has a plain office block with flat window strips.
- **6 points, worldgen** (box [0, 380, 1480, 560]): Left and centre: the view opens to a flat park with rows of thin palms and small white boxes, so it looks like a small town. The photograph is a tight downtown street with tall towers on the left (the building works are not counted).
- **6 points, vehicle** (box [0, 500, 2560, 850]): Left and right: the cars look like models. Panels are wavy, the plate on the white car is half black, and lamps are dead dark strips. The distant red and grey cars are crumpled. The photograph shows sharp real cars with lit red lamps.

### Downtown, km 10.2: 49 of 85
The most believable city view of the set, but too open, too clean and short of trees.

- **7 points, nature** (box [0, 330, 660, 740]): Left: the row of tall palms and the full car park beside the road are missing. The render shows a bare plaza with a few small thin palms. The photograph has a dense palm row that throws large shadows over the road.
- **6 points, facades** (box [1260, 0, 2560, 580]): Right and centre: the building fronts repeat one flat window tile and have thin, sharp white edges. The near office wall is pale stripes with no depth. The photograph shows deep balconies with glass rails and big red and grey columns at street level.
- **5 points, streets** (box [0, 600, 2560, 1440]): Whole foreground: the road is a wide, nearly even pale sheet with faint marks. The photograph shows darker worn lanes, a yellow edge line, red survey paint, patches and strong palm shadows.

### Brickell, km 11.8: 45 of 85
The street space is plausible, but palms and lawns replace the leafy avenue of the photograph.

- **9 points, nature** (box [200, 0, 1900, 700]): Left and right: the planting is wrong. The render has thin leaning palms on bare lawn. The photograph shows rows of full shade trees on both sides that nearly close over the road, with thick low planting in the median.
- **6 points, facades** (box [0, 0, 1200, 620]): Left and right: the office fronts are flat striped sheets with the same curtains in every bay and little sky in the glass. The photograph shows clear blue-green glass towers and stone bases with steps and entrances.
- **4 points, streets** (box [250, 0, 760, 1100]): Left: a bare grey pole and a signal post with a black block for a head stand large in the foreground. They look like unfinished objects. The photograph shows a planted median with a green road sign there.

### Wynwood, km 18.2: 42 of 85
A fair small-town street, but nothing in it says Wynwood.

- **11 points, facades** (box [0, 0, 2560, 680]): Left and right: the painted buildings are missing. The photograph shows a pink and grey block with deep openings, a bright green building and a dark mural wall. The render has beige and grey boxes with awnings.
- **6 points, cast** (box [0, 340, 2560, 1440]): Left and right: parked cars fill both kerbs and look like toys. The near right open car is a smooth white shell and the van is blank. The photograph shows free kerbs, young trees with wooden stakes and short palms with rough trunks.
- **4 points, streets** (box [1110, 290, 1440, 430]): Centre: a dark signal box hangs in the air with no arm that can be seen, and a dark red board floats next to the mast. Trees near them break into dots. The photograph shows signals on a full mast arm, with poles and wires.

### Julia Tuttle, km 20.4: 25 of 85
Cars fly in the sky and the road is narrower than the traffic needs, so nobody would believe it.

- **12 points, cast** (box [840, 380, 1320, 500]): Upper left and centre: at least three cars hang in the air above the sea and the road. In the photograph all traffic stands on the road.
- **12 points, worldgen** (box [360, 570, 1800, 1440]): Centre and bottom: our car fills a tiny strip of road between two walls, with lawn on both sides, and seems to float above it. The photograph shows a wide highway of several lanes with a broad shoulder and a weathered wall with a steel rail.
- **6 points, runtime** (box [560, 0, 920, 940]): Upper left and right: palms are half dissolved. Ghost fronds and dotted trunks hang in the sky. The photograph shows solid, dense cabbage palms in thick groups.

### Julia Tuttle, km 22.8: 26 of 85
The view floats high above a narrow causeway and a car hangs in the air, so it fails at first sight.

- **13 points, worldgen** (box [380, 530, 1880, 1440]): Whole picture: our car appears to hover high above a road that is too narrow, and we look down on lamps and tree tops. The photograph is at road level on a flat highway with several wide lanes and a shoulder.
- **11 points, cast** (box [1120, 500, 1350, 580]): Centre left: a white car hangs in the air at the height of the palm crowns, and its shadow lies far below it. More cars float at the far end. In the photograph all cars stand on the road.
- **7 points, nature** (box [0, 560, 2560, 1440]): Left and right: smooth empty lawn and open bright water lie on both sides. The photograph shows a high, dense belt of dark trees and a steel rail that hide the water, with green mile signs.

### Julia Tuttle, km 24.6: 38 of 85
The low sun looks fair, but a flying car, dissolving palms and a black wall piece give it away.

- **7 points, runtime** (box [1190, 60, 2200, 560]): Centre and right: many palms break into dots or stand half see-through against the sky, and the rest are thin and evenly spread. The photograph shows a few dense, dark clumps of trees and open grass.
- **6 points, cast** (box [910, 440, 945, 465]): Centre left: a car hangs in the air in front of the white building. In the photograph all traffic is on the road.
- **6 points, worldgen** (box [640, 520, 1640, 700]): Centre: a hard brown band lies across the road and one wall piece is almost black. The road itself is bare and pale, with a grass strip on the left. The photograph shows darker worn lanes, a painted chevron area where the roads split, a rumble strip and a large sign.

### Collins side, km 26.4: 40 of 85
Clear daylight and a good own car, but the street ends in strange sand-coloured mounds and is not this spot.

- **9 points, worldgen** (box [0, 0, 2560, 570]): Right and left: the place is wrong. The render has a large plain beige block on the right and dark glass towers. The photograph shows a green lawn with tall royal palms and a low shop building on the right, and a thick wall of trees on the left.
- **7 points, worldgen** (box [1040, 510, 1480, 565]): Centre: curved sand-coloured mounds or walls stand on the road at its end, and the yellow line runs into them. People walk there. The photograph shows a normal street that goes on to the white hotels.
- **5 points, vehicle** (box [1790, 500, 2560, 880]): Right: the bright green open car looks like a toy, with no driver's cabin detail, flat paint and a dark empty underside. The blue car has a half-black plate. The photograph shows ordinary cars with real lamps, badges and dirt.

## Points lost by owner (the 42 faults above, all 14 pictures)

| Owner | Points |
|---|---|
| worldgen | 99 |
| facades | 63 |
| nature | 37 |
| cast | 35 |
| runtime | 31 |
| vehicle | 30 |
| streets | 13 |
| light | 5 |

## Photographs used
`python3 Runtime/lab/same_spot.py` finds and downloads the street pictures again (cache only, not published). Dusk, night and rain photographs show the same street, not the same spot; the low-sun picture was compared with a midday photograph.

- Ocean Drive, day: Mapillary 789413871684076, 2015-02-03, 2 m from our camera, CC BY-SA 4.0, Mapillary contributors
- Ocean Drive, low sun: Mapillary 789413871684076, 2015-02-03, 2 m from our camera, CC BY-SA 4.0, Mapillary contributors
- Ocean Drive, dusk: Ocean drive south beach miami night.JPG, chensiyuan, CC BY-SA 4.0, https://commons.wikimedia.org/wiki/File:Ocean_drive_south_beach_miami_night.JPG
- Ocean Drive, night: Ocean Drive NB past 5th Street Miami Beach at night.jpeg, Dough4872, CC BY-SA 4.0, https://commons.wikimedia.org/wiki/File:Ocean_Drive_NB_past_5th_Street_Miami_Beach_at_night.jpeg
- Ocean Drive, rain: Breakwater Hotel (Miami Beach).jpg, Tamanoeconomico, CC BY-SA 4.0, https://commons.wikimedia.org/wiki/File:Breakwater_Hotel_(Miami_Beach).jpg
- MacArthur Causeway, km 6.5: Mapillary 331096255103172, 2015-01-26, 5 m from our camera, CC BY-SA 4.0, Mapillary contributors
- Downtown, km 8.8: Mapillary 1550337213390518, 2026-06-29, 10 m from our camera, CC BY-SA 4.0, Mapillary contributors
- Downtown, km 10.2: Mapillary 953365205479629, 2015-02-04, 3 m from our camera, CC BY-SA 4.0, Mapillary contributors
- Brickell, km 11.8: Mapillary 824872508459677, 2015-02-07, 2 m from our camera, CC BY-SA 4.0, Mapillary contributors
- Wynwood, km 18.2: Mapillary 502373187572103, 2019-12-15, 3 m from our camera, CC BY-SA 4.0, Mapillary contributors
- Julia Tuttle, km 20.4: Mapillary 961349326932851, 2026-06-29, 14 m from our camera, CC BY-SA 4.0, Mapillary contributors
- Julia Tuttle, km 22.8: Mapillary 1327702002294026, 2026-06-29, 14 m from our camera, CC BY-SA 4.0, Mapillary contributors
- Julia Tuttle, km 24.6: Mapillary 243837420873140, 2015-02-03, 2 m from our camera, CC BY-SA 4.0, Mapillary contributors
- Collins side, km 26.4: Mapillary 1409195516640603, 2023-12-30, 14 m from our camera, CC BY-SA 4.0, Mapillary contributors
