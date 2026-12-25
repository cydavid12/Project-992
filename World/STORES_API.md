# Stores and landmarks (lib/stores)
34 hero stores as real rooms (floor, fittings, goods, staff, lamps, glass) for fronts the camera passes at 5 to 20 m, and landmark pieces sized from public facts. All names, logos, prints and films are original.
Files: `stores.py` (API), `stores_fit.py` (goods, fittings), `stores_shops.py` (Tokyo, New York), `stores_places.py` (the rest), `stores_signs.py` + `stores_tex.py` (print), `stores_build.py` (Blender), `stores_sheet.py`, `stores_check.py`, `landmarks.py`, `landmarks_sheet.py`, `landmarks_facts.json`.

```python
import sys; sys.path.insert(0, "<root>/World")
import buildings as B, stores, landmarks as LM
kit, st = B.Kit("ny", seed=3, route=pts), stores.Street("ny_a", seed=3)
s = st.add("deli", at=(14, 40, 0), yaw=B.face(14, 40, 0, 40))      # middle of the front at pavement level, as in buildings.py
st.over(kit, "tenement", s, floors=5)                              # a kit building stands on the shop, same width
LM.prepare(); kit.add("screen_tower", at=(14, 90, 0), yaw=B.face(14, 90, 0, 90), form="round")
kit.build(col); st.build(col, camera=(0, 40, 1.5), season="autumn")
st.set_env(hour=21, wet=.8, grime=.5, gain=1.0)                    # the switchboard of buildings.set_env, plus the shop lamps
st.pose(frame)                                                     # people, before every rendered frame
```

## Stores: `st.add(kind, at, yaw=0, seed=None, people=True, slot=None)`
Front x depth in metres (`stores.SIZE` after importing `stores_shops`, `stores_places`):
- **Tokyo** `konbini` 11x8.5, `ramen` 5.2x7, `arcade` 8.4x8, `drugstore` 8.2x8
- **New York** `deli` 7x9, `diner` 9x6.5, `pizza` 5x7, `sneaker` 7.6x8, `electronics` 6.4x7, `pharmacy` 7.6x8, `theatre` 9x7.5 (foyer), `newsstand` 3.6x1.7 (stands free)
- **Miami** `hotel` 12x7 (terrace), `surf` 6.6x7, `icecream` 5.4x5, `ventanita` 5.6x4.5. **Dubai** `showroom` 17x10 (`cars=((design, colour), ...)` from supercars.py), `jewellery` 5.6x6, `dcafe` 9x7, `metro` 12x9 (stands free)
- **Amalfi** `ceramics` 6x5.5, `lemons` 5.4x5, `gelateria` 5.4x5, `bar` 6.4x5.5, `tabacchi` 4.2x4.5. **Nocturne** `bookshop` 6.4x7, `pawnshop` 5.8x6.5, `courier` 9x8, `nightpharmacy` 7.6x8
- **Alps** `bakery` 5.6x5.5, `ski` 7x6.5. **Norway** `grocery` 7x7, `harbourcafe` 6x5.5, `fuel` 16x15 (stands free, shop 9 m behind the canopy front)

Things stand up to 1.3 m out on the pavement; `hotel` 3.6 m, `bar` 3.3 m, `dcafe` 3.6 m, `theatre` canopy 2.3 m, `metro` 1.9 m. Give each Street its own name.
`over()` returns the Building; it swaps `deco_hotel` for `deco_floors` (landmarks.py: the same look without a porch). Good on shops: `tenement prewar granite_block press_building amalfi alpine_hotel glass_tower condo`; the wall band of the shop hides its footing. Call it before `st.build`. Without a building the roof is open from above. Needs `cycles.transparent_max_bounces >= 24`.
Lamps are created by `build()`: one to fifteen area lamps per shop, hidden from camera and reflections. Night `gain` 1; by day about .55.

## Own signs (local only)
Put pictures in `cache/signs/` (git ignores `cache/`; never commit them). The file name says what is replaced, most exact first:
`<slot>__<sign>.png` one shop, `<store>__<sign>.png` every shop of that kind, `<sign>.png` everywhere. Or `map.json`: `{"ny_a_0/deli": "mine.png"}`.
Slot = the `slot=` you pass, else `<street>_<number>`. Sign names and sizes: `stores_signs.SIGNS` (shop fronts: `konbini ramen arcade drug deli diner pizza sneaker elec pharm theatre hotel surf helado ventanita cars jewel dcafe metro ceramica limoni gelato bar tabacchi books pawn courier nightrx baecker ski grocer_no havn fuel`). Keep the aspect ratio; the picture fills the board, transparency is ignored.

## Print sheets
Drawn once into `cache/stores/` by the system Python with Pillow (`python3 World/stores_tex.py`, 5 s, or by itself on first use; `P992_PYTHON` picks another Python). Fonts are open-licence files from the Google Fonts repository, fetched on first use: needs the network once.

## Landmarks
- Kit styles: `stepped_tower` (`height=443.2` scales everything), `screen_tower` (`width depth height form="round|stack|blade"`; six ten-second films a minute with wipes), `dome_church` (22x34, painted tile dome, separate tower on the +X side), `quay_house` (on piles; `floors stilts snow`; `at` z = quay floor minus stilts).
- `LM.suspension_bridge(col, at, yaw, span=486.3, side=283.5, tower=84.3, clearance=38.7, deck=True, flood=9000)`: runs along +Y, `at` = road surface at mid-span; `deck=False` when road.py brings the road. Hide the eight floodlights by day.
- `LM.fish_racks(col, at, yaw, length=24, width=9, height=5.2, fish=True)`.
- `landmarks_facts.json`: 37 facts with address and number of agreeing sources, and a list of what was not found.

## Report (2026-12-24)
Sheet: `Handoff/renders/stores/sheet.jpg`. Tests: `Tools/bl bg World/stores_check.py`.
**Works.** 34 shops, each viewed at 6 or 15 m; six street rows and six landmark types viewed. Same seed, same shop; frame 1 equals 1801; sign override tested.
**Measured.** Four shops with 19 people: 13 s to build, +173 MB. Test scenes peak at 0.9 to 1.45 GB with buildings; 800x450, 20 to 36 samples, one thread, three or four at once: 67 to 163 s.
**Weak.** Sitting guests are standing figures sunk behind tables. People mostly stand still. Close up, magazine faces are simple, screen films soft, and blade signs on `screen_tower` blank. The jewellery window is sparse, the courier desks dark. Test streets have no parked cars or street furniture.
**Unconfirmed sizes** (estimates): church, racks, bridge tower top, most tower setback depths; `landmarks_facts.json` lists them.
**Not built.** Magazine-reading or seated poses, opening doors, a shutter closing, separate late versions, lamps and signals per city, viaduct of the metro, causeway bridges, Swiss, Icelandic and causeway landmarks.
**Never checked.** Moving shots, flicker, 2560 px, inside a location, snow, Mac. Only some shops were seen both by day and night, or wet; the theatre's `th_*` posters and Arabic lettering were not read by a native speaker, nor was any other language.
