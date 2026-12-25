# The Miami lap by kilometre: what is wrong
Part 1 is from looking at the Mac's day pictures `Handoff/renders/mac/r2_*` at full size. They were taken BEFORE the skyline, murals, new causeway walls and bridges, and contact shade were merged: rows marked (old) may be cured, check them first. Between those 17 places nobody has looked; there only part 2 (data) speaks. Owner = job that should take it.

## 1. Seen
| km | fault | owner |
|---|---|---|
| 0.6 | lawn dark; parked SUVs look like plastic; bright humps blurred | shrubs, cars, sharp |
| 2.2 | blank white stepped slabs with few tiny windows and heavy vertical streaks on both sides, where hotels and trees stand; two lamp posts 3 to 4 m apart in the median next to the lane; saturated green patches on brown soil; bark plates stand off a palm trunk; road empty | fronts, roadside, plants, traffic |
| 4.6 | concrete wall on both sides, wide sand-coloured empty ground, no skyline (old), row of low pale boxes, identical shrubs growing over the wall | bay, skyline, plants |
| 6.5 | dark brown band across the road about 110 m ahead (see also 24.6); plain grid towers; no grass strip on the right | light, skyline, bay |
| 8.0 | solid parapets 2 m high, one cuts through the car (old); white noisy window grids; a train stands on a roof at the right | bridges, skyline, landmarks |
| 8.8 | peach and white blocks without the known buildings; white SUVs repeat; bus shelter against a wall without pavement; empty view ahead | landmarks, traffic, roadside |
| 10.2 | best place; truck with a dark see-through box | trucks |
| 11.8 | signal post in the median next to the car; signal head is a black block; black band at the end of the road; palms where shade trees stand | signals, light, plants |
| 13.4 | branches hang into the lane and over the Porsche (old, wg_clear.py came later); white streaked block; people ghosted | plants, fronts, sharp |
| 15.6 | too dark; row of similar cars; the same shelter advert repeats; facade of bare vertical strips | look, traffic, roadside, fronts |
| 18.2 | no murals (old); brown board windows; about 12 people in one clump; one number plate twice in the picture | wynwood, people, traffic |
| 20.4 | huge sea-grape leaves over the barrier; walls on both sides, narrow | plants, bay |
| 22.8 | rather good; bright empty lawn; brown wall piece far right | plants, bay |
| 24.6 | bush at the lane edge fills the left of the picture; sharp shadow band with dark outline on the road; palms ghosted | plants, light, sharp |
| 26.4 | mounds and a gap at the bridge parapet (old); car with open damaged tail; person walks in the roadway; pavements empty, plain boxes | bridges, traffic, people, fronts |
| 26.55 | loose parapet pieces, open deck edge above the water (old) | bridges |
| 28.2 | 1.5 to 2 stops too dark; all shop fascias equally loud; blank olive windows; a wall strip instead of pavement on the right; lamp decal of an oncoming car floats | look, shops, pavement, traffic |

Parked cars look as if they float at several places. Measured in the pictures and in the model they stand within about 0.1 m of the ground: what is missing there is contact shade.

## 2. From the data (`python3 Runtime/worldgen/route_audit.py miami`)
- **km 14.6 to 28.5 has no measured tree: nearly half the lap is planted by rule.** Cure: the 2024 county scan and `trees_lidar.py miami --fresh` (steps in `Runtime/nature/API.md`); it does not reach km 21.0 to 24.3, which must be fitted to photographs. This changes more of the lap than any other step here.
- **Slabs to dress first** (one wall fills 25 % of the picture or more): km 0.0, 0.25, 1.0, 1.25, 12.75, 14.5, 16.0 (54 %, 3 m away), 17.5, 18.75. Owner fronts, wynwood.
- **height?**: a near house stands on the map, but the laser scan finds no roof there (demolished, built after July 2024, or unreadable). Its height is a guess. Compare with photographs before giving it work. The largest: km 0.0 `598ae893`, 14.5 `d608753b`, 15.5 `f8a81618`, 17.5 `4b0cd9d9` and `7dfdb319`, 18.75 `e9126040`.
- **No trees left at km 4.5 to 5.25, 6.0 to 6.75** is right: the scan covers it and that side is open to the water. Do not plant it.

| km | street | trees left | trees right | scan | houses | no roof | largest wall | flags |
|---|---|---|---|---|---|---|---|---|
| 0.00 | Ocean Drive | 58+22 | 22+8 | 100% | 41 | 1 | 34 % at 24 m | slab, height? 598ae893 |
| 0.25 | Ocean Drive | 46+9 | 30+13 | 100% | 46 | 1 | 29 % at 3 m | slab, height? c9746add |
| 0.50 | Ocean Drive | 56+19 | 42+10 | 100% | 15 | 0 | 15 % at 16 m |  |
| 0.75 | Ocean Drive | 58+14 | 19+8 | 100% | 17 | 1 | 13 % at 13 m | height? 329c7458 |
| 1.00 | Ocean Drive | 70+6 | 21+2 | 100% | 10 | 0 | 38 % at 3 m | slab |
| 1.25 | Ocean Drive | 17+4 | 18+3 | 100% | 16 | 0 | 40 % at 2 m | slab |
| 1.50 | 5th Street | 18+12 | 31+6 | 100% | 5 | 0 | 10 % at 17 m |  |
| 1.75 | Ocean Drive | 47+15 | 36+4 | 100% | 6 | 0 | 9 % at 16 m |  |
| 2.00 | Ocean Drive | 36+7 | 29+7 | 100% | 2 | 0 | 11 % at 15 m |  |
| 2.25 | Ocean Drive | 46+2 | 21+14 | 100% | 22 | 2 | 22 % at 7 m | height? e3e506ce 2ac92888 |
| 2.50 | South Pointe Drive | 63+39 | 29+21 | 100% | 26 | 1 | 22 % at 8 m | height? 8286bafd |
| 2.75 | Alton Road | 39+20 | 41+24 | 100% | 0 | 0 | 1 % at 225 m |  |
| 3.00 | Alton Road | 51+18 | 29+31 | 100% | 1 | 0 | 5 % at 43 m |  |
| 3.25 | Alton Road | 26+8 | 26+4 | 100% | 15 | 1 | 23 % at 12 m | height? a496312f |
| 3.50 | 5th Street | 1+0 | 1+1 | 100% | 18 | 0 | 18 % at 21 m |  |
| 3.75 | MacArthur Causeway | 0+0 | 0+0 | 100% | 2 | 0 | 15 % at 22 m | no trees left, no trees right |
| 4.00 | MacArthur Causeway | 9+10 | 7+1 | 100% | 12 | 1 | 19 % at 28 m | height? b8f6f80a |
| 4.25 | MacArthur Causeway | 4+1 | 5+4 | 100% | 3 | 0 | 9 % at 52 m |  |
| 4.50 | MacArthur Causeway | 0+0 | 6+2 | 100% | 0 | 0 | 2 % at 130 m | no trees left |
| 4.75 | MacArthur Causeway | 0+0 | 5+5 | 100% | 0 | 0 | 3 % at 275 m | no trees left |
| 5.00 | MacArthur Causeway | 0+0 | 9+2 | 100% | 0 | 0 | 0 % at 381 m | no trees left |
| 5.25 | MacArthur Causeway | 9+0 | 10+6 | 100% | 0 | 0 | 7 % at 26 m |  |
| 5.50 | MacArthur Causeway | 11+6 | 17+12 | 100% | 3 | 0 | 10 % at 26 m |  |
| 5.75 | MacArthur Causeway | 3+0 | 11+12 | 100% | 1 | 0 | 6 % at 35 m |  |
| 6.00 | MacArthur Causeway | 0+0 | 18+26 | 100% | 1 | 1 | 9 % at 33 m | no trees left, height? 887adca1 |
| 6.25 | MacArthur Causeway | 0+0 | 14+35 | 100% | 0 | 0 | 10 % at 49 m | no trees left |
| 6.50 | MacArthur Causeway | 0+0 | 11+15 | 100% | 2 | 0 | 1 % at 62 m | no trees left |
| 6.75 | MacArthur Causeway | 1+1 | 12+5 | 100% | 0 | 0 | 4 % at 65 m |  |
| 7.00 | MacArthur Causeway | 13+3 | 16+3 | 100% | 1 | 0 | 1 % at 89 m |  |
| 7.25 | MacArthur Causeway | 5+9 | 13+8 | 100% | 0 | 0 | 2 % at 56 m |  |
| 7.50 | MacArthur Causeway | 0+1 | 42+17 | 100% | 0 | 0 | 7 % at 96 m |  |
| 7.75 | MacArthur Causeway | 0+0 | 6+1 | 100% | 0 | 0 | 4 % at 81 m | no trees left |
| 8.00 | MacArthur Causeway | 0+0 | 0+0 | 100% | 5 | 0 | 6 % at 29 m | no trees left, no trees right |
| 8.25 |  | 0+0 | 0+0 | 100% | 3 | 0 | 0 % at 351 m | no trees left, no trees right |
| 8.50 |  | 19+6 | 16+2 | 100% | 1 | 0 | 0 % at 631 m |  |
| 8.75 |  | 10+7 | 24+6 | 100% | 5 | 0 | 9 % at 39 m |  |
| 9.00 | Biscayne Boulevard | 32+6 | 25+15 | 100% | 0 | 0 | 4 % at 29 m |  |
| 9.25 | Biscayne Boulevard | 19+6 | 20+11 | 100% | 0 | 0 | 1 % at 129 m |  |
| 9.50 | Biscayne Boulevard | 18+3 | 36+12 | 100% | 0 | 0 | 0 % at 240 m |  |
| 9.75 | Biscayne Boulevard | 43+0 | 15+3 | 100% | 0 | 0 | 0 % at 219 m |  |
| 10.00 | Biscayne Boulevard | 60+4 | 22+2 | 100% | 0 | 0 | 1 % at 387 m |  |
| 10.25 | Biscayne Boulevard | 63+10 | 15+3 | 100% | 0 | 0 | 0 % at 391 m |  |
| 10.50 | Biscayne Boulevard | 6+2 | 2+0 | 94% | 1 | 0 | 19 % at 23 m |  |
| 10.75 | SE 2nd Street | 11+1 | 41+15 | 100% | 6 | 2 | 12 % at 56 m | height? adc17afa d94e85be |
| 11.00 | Brickell Avenue | 8+3 | 36+9 | 100% | 21 | 1 | 16 % at 13 m | height? 04dfd7b2 |
| 11.25 | Brickell Avenue | 26+6 | 39+17 | 100% | 1 | 0 | 5 % at 76 m |  |
| 11.50 | Brickell Avenue | 75+33 | 43+21 | 100% | 6 | 1 | 13 % at 50 m | height? faf4884c |
| 11.75 | Brickell Avenue | 24+1 | 34+9 | 100% | 4 | 0 | 0 % at 129 m |  |
| 12.00 | Brickell Avenue | 80+14 | 59+17 | 100% | 0 | 0 | none |  |
| 12.25 | Brickell Avenue | 84+26 | 30+18 | 100% | 7 | 0 | 16 % at 25 m |  |
| 12.50 | SE 15th Road | 20+3 | 24+8 | 100% | 7 | 0 | 25 % at 28 m |  |
| 12.75 | South Miami Avenue | 12+9 | 41+9 | 100% | 1 | 0 | 28 % at 6 m | slab |
| 13.00 | Brickell Avenue | 26+8 | 33+12 | 100% | 0 | 0 | 1 % at 445 m |  |
| 13.25 | Brickell Avenue | 40+12 | 63+17 | 100% | 14 | 0 | 16 % at 21 m |  |
| 13.50 | South Miami Avenue | 14+10 | 9+13 | 100% | 0 | 0 | 20 % at 13 m |  |
| 13.75 | South Miami Avenue | 9+3 | 10+5 | 100% | 2 | 0 | 4 % at 198 m |  |
| 14.00 | South Miami Avenue | 7+2 | 5+2 | 100% | 2 | 0 | 7 % at 42 m |  |
| 14.25 |  | 22+7 | 25+13 | 100% | 5 | 0 | 19 % at 13 m |  |
| 14.50 | SW 3rd Street | 8+2 | 20+11 | 56% | 29 | 2 | 44 % at 2 m | slab, height? 1695d8c3 d608753b |
| 14.75 | SW 2nd Avenue | 0+0 | 0+0 | 0% | 7 | 0 | 17 % at 11 m | invented |
| 15.00 | NW 2nd Avenue | 0+0 | 0+0 | 0% | 2 | 0 | 6 % at 53 m | invented |
| 15.25 | NW 2nd Avenue | 0+0 | 0+0 | 0% | 7 | 0 | 15 % at 13 m | invented |
| 15.50 | NW 2nd Avenue | 0+0 | 0+0 | 0% | 6 | 2 | 13 % at 12 m | invented, height? f8a81618 f53ce62c |
| 15.75 | NW 2nd Avenue | 0+0 | 0+0 | 0% | 8 | 0 | 22 % at 4 m | invented |
| 16.00 | NW 2nd Avenue | 0+0 | 0+0 | 0% | 18 | 1 | 54 % at 3 m | invented, slab, height? e9dc6067 |
| 16.25 | NW 1st Place | 0+0 | 0+0 | 0% | 5 | 1 | 5 % at 84 m | invented, height? 4103ea70 |
| 16.50 | NW 1st Place | 0+0 | 0+0 | 0% | 31 | 2 | 18 % at 7 m | invented, height? fb92357c 938e4e2b |
| 16.75 | NW 1st Place | 0+0 | 0+0 | 0% | 12 | 0 | 22 % at 58 m | invented |
| 17.00 | NW 1st Place | 0+0 | 0+0 | 0% | 10 | 0 | 6 % at 18 m | invented |
| 17.25 | NW 1st Place | 0+0 | 0+0 | 0% | 21 | 1 | 19 % at 17 m | invented, height? 078b0557 |
| 17.50 | NW 21st Street | 0+0 | 0+0 | 0% | 25 | 2 | 27 % at 4 m | invented, slab, height? 4b0cd9d9 7dfdb319 |
| 17.75 | NW 2nd Avenue | 0+0 | 0+0 | 0% | 3 | 0 | 15 % at 16 m | invented |
| 18.00 | NW 2nd Avenue | 0+0 | 0+0 | 0% | 8 | 2 | 9 % at 13 m | invented, height? effe97ec 295cff87 |
| 18.25 | NW 2nd Avenue | 0+0 | 0+0 | 0% | 5 | 1 | 6 % at 35 m | invented, height? 9a5a904d |
| 18.50 | NW 2nd Avenue | 0+0 | 0+0 | 0% | 5 | 0 | 16 % at 11 m | invented |
| 18.75 | NW 2nd Avenue | 0+0 | 0+0 | 0% | 20 | 2 | 27 % at 8 m | invented, slab, height? e9126040 116beeca |
| 19.00 | NW 2nd Avenue | 0+0 | 0+0 | 0% | 6 | 0 | 18 % at 16 m | invented |
| 19.25 | NW 36th Street | 0+0 | 0+0 | 0% | 1 | 0 | 3 % at 23 m | invented |
| 19.50 | NE 36th Street | 0+0 | 0+0 | 0% | 8 | 0 | 11 % at 23 m | invented |
| 19.75 | NE 36th Street | 0+0 | 0+0 | 0% | 19 | 2 | 13 % at 24 m | invented, height? a2c5e639 3d9857bc |
| 20.00 | NE 36th Street | 0+0 | 0+0 | 0% | 22 | 0 | 14 % at 32 m | invented |
| 20.25 | NE 36th Street | 0+0 | 0+0 | 0% | 1 | 0 | 19 % at 30 m | invented |
| 20.50 |  | 0+0 | 0+0 | 0% | 3 | 0 | 9 % at 21 m | invented |
| 20.75 |  | 0+0 | 0+0 | 0% | 1 | 0 | 14 % at 20 m | invented |
| 21.00 | Julia Tuttle Causeway | 0+0 | 0+0 | 0% | 4 | 0 | 4 % at 33 m | invented |
| 21.25 | Julia Tuttle Causeway | 0+0 | 0+0 | 0% | 0 | 0 | 5 % at 79 m | invented |
| 21.50 | Julia Tuttle Causeway | 0+0 | 0+0 | 0% | 0 | 0 | 4 % at 59 m | invented |
| 21.75 | Julia Tuttle Causeway | 0+0 | 0+0 | 0% | 3 | 0 | 4 % at 115 m | invented |
| 22.00 | Julia Tuttle Causeway | 0+0 | 0+0 | 0% | 0 | 0 | 9 % at 24 m | invented |
| 22.25 | Julia Tuttle Causeway | 0+0 | 0+0 | 0% | 0 | 0 | 0 % at 309 m | invented |
| 22.50 | Julia Tuttle Causeway | 0+0 | 0+0 | 0% | 0 | 0 | 4 % at 77 m | invented |
| 22.75 | Julia Tuttle Causeway | 0+0 | 0+0 | 0% | 0 | 0 | 0 % at 249 m | invented |
| 23.00 | Julia Tuttle Causeway | 0+0 | 0+0 | 0% | 0 | 0 | 3 % at 133 m | invented |
| 23.25 | Julia Tuttle Causeway | 0+0 | 0+0 | 0% | 0 | 0 | 1 % at 78 m | invented |
| 23.50 | Julia Tuttle Causeway | 0+0 | 0+0 | 0% | 0 | 0 | 0 % at 197 m | invented |
| 23.75 | Julia Tuttle Causeway | 0+0 | 0+0 | 0% | 0 | 0 | 7 % at 36 m | invented |
| 24.00 | Julia Tuttle Causeway | 0+0 | 0+0 | 0% | 2 | 0 | 6 % at 32 m | invented |
| 24.25 | Julia Tuttle Causeway | 0+0 | 0+0 | 0% | 14 | 0 | 20 % at 7 m | invented |
| 24.50 | Julia Tuttle Causeway | 0+0 | 0+0 | 0% | 9 | 1 | 4 % at 27 m | invented, height? 0743238d |
| 24.75 | Julia Tuttle Causeway | 0+0 | 0+0 | 0% | 1 | 0 | 14 % at 11 m | invented |
| 25.00 | Julia Tuttle Causeway | 0+0 | 0+0 | 0% | 12 | 0 | 13 % at 34 m | invented |
| 25.25 | Julia Tuttle Causeway | 0+0 | 0+0 | 0% | 3 | 0 | 3 % at 35 m | invented |
| 25.50 | 41st Street | 0+0 | 0+0 | 0% | 18 | 0 | 24 % at 10 m | invented |
| 25.75 | 41st Street | 0+0 | 0+0 | 0% | 2 | 0 | 11 % at 13 m | invented |
| 26.00 | 41st Street | 0+0 | 0+0 | 0% | 2 | 0 | 23 % at 8 m | invented |
| 26.25 | 41st Street | 0+0 | 0+0 | 0% | 2 | 0 | 9 % at 35 m | invented |
| 26.50 | 41st Street | 0+0 | 0+0 | 0% | 7 | 1 | 13 % at 26 m | invented, height? 796c2b34 |
| 26.75 | Indian Creek Drive | 0+0 | 0+0 | 0% | 2 | 0 | 8 % at 17 m | invented |
| 27.00 | Indian Creek Drive | 0+0 | 0+0 | 0% | 0 | 0 | 2 % at 91 m | invented |
| 27.25 | Indian Creek Drive | 0+0 | 0+0 | 0% | 0 | 0 | 0 % at 118 m | invented |
| 27.50 | Indian Creek Drive | 0+0 | 0+0 | 0% | 5 | 0 | 17 % at 22 m | invented |
| 27.75 | Indian Creek Drive | 0+0 | 0+0 | 0% | 18 | 2 | 18 % at 10 m | invented, height? bd4668b4 c4734cb9 |
| 28.00 | Collins Avenue | 0+0 | 0+0 | 0% | 1 | 0 | 11 % at 25 m | invented |
| 28.25 | Collins Avenue | 0+0 | 0+0 | 0% | 3 | 0 | 10 % at 30 m | invented |
| 28.50 | Collins Avenue | 28+1 | 20+4 | 86% | 26 | 1 | 13 % at 15 m | height? ff51c9e8 |
| 28.75 | Collins Avenue | 47+12 | 23+8 | 100% | 7 | 0 | 10 % at 21 m |  |
| 29.00 | Collins Avenue | 39+6 | 30+9 | 100% | 4 | 0 | 4 % at 26 m |  |
| 29.25 | Collins Avenue | 48+7 | 35+9 | 100% | 4 | 0 | 5 % at 33 m |  |
| 29.50 | Collins Avenue | 51+9 | 31+6 | 100% | 9 | 0 | 16 % at 12 m |  |
| 29.75 | Ocean Drive | 13+2 | 9+1 | 100% | 0 | 0 | none |  |
