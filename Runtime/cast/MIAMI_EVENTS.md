# Miami events, weather, hour

Live list: `Runtime/app/director/events.json`. `make_events.py` and `Shared/EVENTS.md` still call the speedboat, convertible and seaplane common; regenerating would wipe metres and rarity. Big = rare, legendary, or a crash: one at a time, crashes ≥ 2400 s apart, bearing within ±0.38 rad. On Miami a drawn wreck is kept about half the time when something quieter is also open, so a lap is not a crash every time. `km` is metres on the car's edge (`_km` in `world_director.gd`), or -1.

Life: `Runtime/cast/godot/miami.gd`. Switch off with `const ON := false` (scheduler, neon, dolphin leap, speedboat plume stay). Steady cost: 0 texture reads, 0 extra passes, 348 triangles on the worst sample in the test (budget 500). Street props share the sun shadow (≤ 10 casters). Birds, boats, the plane and the bolt do not. Neon, only while it plays: 16 unshaded boxes, ~192 tris, 0 textures. Scheduled speedboat plume: 18 particles, one existing puff, only while that event plays.

Baked actors are recipes in `export/actors.py` and are not installed (`CastActor.exists` fails). The chase camera (about 27° each side, 13° up) sees the procedural stand-ins. A 2.6 m rail hides a water-level hull; sea rows are kept only when the top clears it.

Needs a new model: flamingo body, pelican bill, airboat fan and cage, seaplane floats, police livery, performer instruments, dolphin sculpt, speedboat deck, lowrider (a sedan hops today), rocket body, jogger and rider.

Test, no city: `Runtime/director/tests/miami_show.gd`.

| what | code | art | route | often | km / hours | chase sees |
|---|---|---|---|---|---|---|
| speedboat | yes | recipe + plume; life boxes | yes | uncommon | sea 2560–2600, 3400–7900, 7620–18780, 18980–25620; 7–20h | life spray over the rail by day |
| convertible | yes | vehicle scene, not mounted here | yes | uncommon | any km; clear/broken/overcast | in the slot if the car scene loads |
| seaplane | yes | recipe | yes | uncommon | any km; 7–19h; dry cloud | low pass if the actor loads |
| flamingos event | yes | recipe (bird flock tint) | yes | uncommon | shore 3650–7900, 21500–25500; 7–19h | life birds on the beach, not the causeway |
| airboat | yes | recipe | yes | uncommon | same shore; 7–19h | not until a model exists |
| lowrider | yes | sedan hop | yes | uncommon | downtown 0–2200, 8900–13000 | in the slot if the car scene loads |
| neon wave | yes | ledge tubes, else 16 signs | yes | uncommon | 0–1240, 26500–29815; 20–5h | signs in the slot at night |
| heat lightning | yes | sky bolt, ends after the last strike | yes | uncommon | any km; 20–5h; May–Oct | far, inside the slot |
| black car again | yes | suv paint | no on a Miami-only visit | uncommon | needs the armoured-car unlock | would, after that chain |
| partial rainbow | yes | sky | yes | rare | 7–19h, sun 4–38°, wet road, not a dark cloud | waits instead of dying if the sun is wrong |
| dolphins event | yes | recipe + leap | yes | rare | same sea km as the speedboat; 7–19h | life leaps clear the rail by day |
| waterspout | yes | particle column | yes | rare | 7–19h; May–Sep; storm/rain/broken | 1.6–4.2 km, in the slot |
| boat aground | yes | recipe, crash | yes | rare | shore km above | other cars only; the Porsche is not a guest |
| rocket | yes | sky point | yes | legendary, ~monthly | clear or broken | a far point, not a body |
| junction bump | live (crash.gd) | the traffic's own cars | yes | rare, more in the wet | town, away from junctions | rear-end or careless lane change, 75 to 260 m ahead |
| load shed, supercar spin | live (crash.gd) | the traffic's own cars | yes | rare, more in the wet | ≥ 2 lanes | same |
| supercar pass / behind | yes | vehicle | yes | common | dry cloud | in the slot if mounted |
| supercar convoy, classic racer | yes | vehicle | yes | rare | dry cloud | same |
| police pass | yes | vehicle | yes | uncommon | ≥ 2 lanes | same |
| headlamp flash | yes | vehicle | yes | uncommon | 20–5h | same |
| recovery truck | live (crash.gd) | police, lorry with a deck, cones | yes | uncommon | 400 m of straight road | the accident long after: winch, police, drivers waiting |
| bird flock | yes | recipe | yes | common | 7–19h | life gulls and pelicans by day |
| aircraft lights | yes | recipe | yes | common | any | life approach every ~160 s, low |
| meteor | yes | sky | yes | rare | 20–5h; clear/broken | far |
| meteor shower | yes | sky | yes | uncommon | listed nights only; 22–5h | far |
| new year / halloween / holiday lights | yes | strings | yes | common | those dates and hours only | in the slot |
| gulls, pelicans | yes | boxes | yes | steady by day | sea or beach; 6–19.5h | over the rail |
| scooters | yes | boxes | yes | steady | town or beach; 8–21h; rain < 0.45 | sidewalk, not the lane |
| joggers | yes | boxes | yes | steady | 6–10h and 16–19.5h; rain < 0.3 | sidewalk |
| police stop | yes | boxes, steady lamps | yes | ~20 s each 220 s | town or beach | curb, then it ends |
| performer | yes | boxes | yes | steady | beach; 11–23h; rain < 0.5 | sand side |
| beach shade, flamingos | yes | boxes | yes | steady by day | beach only; shade rain < 0.2, 8–18.5h | not on the causeway |
| far storm bolt | yes | one unshaded box | yes | 0.22 s each 7.5 s | sea, storm or heavy rain | ~1.6 km, inside the slot |
| skiff | yes | boxes | yes | steady by day | sea; 6–19.5h | cabin over the rail |

Weather (`climate.json`, not retuned). Shares are the year's months, June vs January: clear 0.42/0.46, broken 0.36/0.28, overcast 0.03/0.17, mist 0.016/0.009, rain 0.16/0.08, heavy rain ~0.006/0.004, storm 0.014/0.003, snow 0, dust 0. Storm steps only to rain or heavy rain. Clearing is that chain plus the road drying over minutes. Rain, cloud and visibility ease (~170 / 480 / 700 s). Holds about 7–25 min.

Hour, from the Miami sun, not a fixed bucket: night elevation below the horizon (about 0–5h), dawn, morning joggers, high sun at 13h, June dusk ~20.2h and December dusk ~17.6h, then neon and summer heat lightning.
