"""Shared/EVENTS.md as data: writes Runtime/app/director/events.json.  fields: id, place, rarity, seconds, distance [m], gates."""
import json, os
E = []
def e(place, rarity, *rows):
    for r in rows:
        i, sec, near, far, *g = r; E.append(dict(id=i, place=place, rarity=rarity, seconds=sec, near=near, far=far, **(g[0] if g else {})))
N = {"hours": [20, 5]}; D = {"hours": [7, 19]}; DAWN = {"hours": [5, 8]}
WET = {"weather": ["rain", "heavy-rain", "storm"]}; DRY = {"weather": ["clear", "broken-cloud", "overcast"]}; CLR = {"weather": ["clear", "broken-cloud"]}; SEA = {"road": "waterfront"}; TOWN = {"road": "downtown"}
m = lambda *a: {k: v for d in a for k, v in d.items()}
e("*", "common", ("supercar_pass", 25, 5, 200, m(DRY, {"lanes": 2})), ("supercar_falls_behind", 20, 5, 200, m(DRY, {"lanes": 2})), ("aircraft_lights", 60, 1500, 9000), ("bird_flock", 30, 40, 400, D))
e("*", "uncommon", ("police_passes_on_call", 25, 5, 600, {"lanes": 2}), ("headlamp_flash", 6, 5, 80, N), ("recovery_truck", 40, 8, 300, {"tags": ["aftermath"]}))
e("*", "rare", ("supercar_convoy", 35, 5, 200, m(DRY, {"lanes": 2})), ("classic_racer", 30, 5, 200, DRY), ("junction_bump", 30, 40, 250, {"tags": ["crash"], "road": "town"}), ("load_shed", 25, 60, 300, {"tags": ["crash"], "lanes": 2}), ("supercar_spin", 14, 90, 220, {"tags": ["crash"], "lanes": 2}), ("meteor", 4, 20000, 90000, m(N, CLR)))
e("new-york", "common", ("cab_crosses", 10, 20, 120, TOWN), ("helicopter_rooftops", 45, 300, 1500), ("steam_burst", 15, 15, 120, TOWN))
e("new-york", "uncommon", ("police_side_street", 15, 40, 250, TOWN), ("pigeons_burst", 8, 15, 80, m(D, TOWN)), ("elevated_sparks", 6, 60, 300, N), ("cab_gridlock_parts", 30, 30, 200, TOWN))
e("new-york", "rare", ("acrobat_lines", 14, 60, 300, {"road": "downtown", "unlocks": "acrobat"}), ("cape_partner", 10, 60, 300, m(TOWN, N)), ("ledge_figure", 25, 60, 250, m(TOWN, N)), ("signal_light_clouds", 40, 800, 3000, m(N, {"weather": ["overcast", "mist", "rain"]})), ("airship", 90, 600, 2500), ("hydrant_jet", 30, 20, 120, {"tags": ["crash"], "road": "downtown"}))
e("new-york", "legendary", ("villain_chase", 20, 120, 300, m(TOWN, N)), ("ticker_parade", 60, 60, 300, m({"hours": [9, 12]}, TOWN)))
e("tokyo", "common", ("train_passes", 20, 30, 400), ("umbrellas_cross", 20, 15, 80, m(WET, TOWN)), ("neon_flicker", 10, 20, 150, N))
e("tokyo", "uncommon", ("drift_coupe_idles", 15, 15, 80), ("delivery_drones", 25, 60, 400), ("acrobat_silhouette", 12, 80, 300, {"requires": "acrobat", "hours": [18, 24]}), ("petals", 60, 5, 100, {"months": [3, 4]}))
e("tokyo", "rare", ("hologram_fish", 30, 60, 300, N), ("light_trail_rider", 10, 15, 200, N), ("drift_meet", 18, 40, 150, N), ("tower_lightning", 5, 800, 4000, {"weather": ["storm", "heavy-rain"]}))
e("tokyo", "legendary", ("skyline_shadow", 12, 2500, 8000, {"weather": ["storm", "heavy-rain"]}), ("robot_statue_eyes", 25, 150, 600, N))
e("nocturne", "common", ("freight_train", 45, 80, 600), ("searchlight", 60, 400, 2500), ("motorcyclist", 12, 5, 200))
e("nocturne", "uncommon", ("bats_moon", 20, 80, 500, {"weather": ["clear", "broken-cloud"]}), ("clock_strikes", 30, 150, 800), ("ghost_tram", 25, 20, 200))
e("nocturne", "rare", ("gargoyle_figure", 6, 60, 250, {"weather": ["storm", "heavy-rain", "rain"]}), ("black_car", 10, 5, 200, {"unlocks": "armoured-car"}), ("gliding_hero", 9, 80, 300))
e("miami", "common", ("speedboat", 40, 60, 600, SEA), ("convertible_alongside", 25, 4, 60, m(DRY, {"lanes": 2})), ("seaplane", 40, 300, 2000, m(D, DRY)))
e("miami", "uncommon", ("flamingos", 20, 80, 500, m(D, SEA)), ("airboat", 30, 100, 600, SEA), ("lowrider", 15, 8, 60, {"road": "downtown"}), ("neon_wave", 12, 10, 200, N), ("heat_lightning", 60, 8000, 40000, m(N, {"months": [5, 6, 7, 8, 9, 10]})), ("black_car_again", 10, 5, 200, {"requires": "armoured-car"}))
e("miami", "rare", ("partial_rainbow", 90, 800, 4000, m(D, {"after_rain": True})), ("dolphins", 25, 60, 300, SEA), ("waterspout", 120, 6000, 15000, m(D, {"weather": ["storm", "rain", "heavy-rain", "broken-cloud"], "months": [5, 6, 7, 8, 9]})), ("boat_aground", 40, 80, 400, m(SEA, {"tags": ["crash"]})))
e("miami", "legendary", ("rocket_launch", 120, 90000, 300000, CLR))
e("dubai", "common", ("metro", 25, 30, 300), ("gold_supercar", 20, 5, 150, DRY), ("aircraft_low", 50, 500, 4000))
e("dubai", "uncommon", ("fountain_show", 60, 200, 1200, N), ("falcon", 6, 10, 60, D), ("camels_dune", 40, 200, 1500, D))
e("dubai", "rare", ("jet_wing", 12, 200, 900, m(D, DRY)), ("drone_show", 90, 500, 3000, m(N, DRY)), ("sand_wall", 240, 4000, 20000, {"weather": ["dust", "broken-cloud"]}), ("supercar_parade", 40, 5, 300, m(DRY, {"lanes": 2})), ("balloons", 180, 1000, 6000, m(DAWN, CLR)))
e("amalfi", "common", ("ferry", 90, 400, 4000, m(D, SEA)), ("scooters", 15, 4, 80, DRY), ("classic_roadster", 12, 5, 150, DRY))
e("amalfi", "uncommon", ("sailboats", 120, 500, 4000, m(D, DRY)), ("dolphins_bay", 25, 150, 800, SEA), ("seaplane_lands", 40, 400, 2500, m(D, DRY)), ("lemon_truck", 15, 10, 80, D))
e("amalfi", "rare", ("vintage_line", 40, 5, 300, DRY), ("wedding_fireworks", 60, 500, 3000, N), ("lantern_procession", 60, 30, 300, N))
e("swiss-alps", "common", ("gondola", 90, 100, 1500, D), ("hikers", 20, 6, 80, m(D, {"months": [5, 6, 7, 8, 9, 10]})), ("ski_bus", 12, 5, 150, {"months": [12, 1, 2, 3, 4]}))
e("swiss-alps", "uncommon", ("hot_air_balloon", 180, 800, 5000, m(D, CLR)), ("ice_climbers", 60, 150, 900, {"months": [12, 1, 2, 3]}), ("alpenglow", 240, 2000, 20000, m(CLR, {"sun": [-4, 2]})), ("snowplough", 60, 15, 200, {"weather": ["snow"]}))
e("swiss-alps", "rare", ("powder_slide", 25, 600, 4000, {"months": [12, 1, 2, 3, 4]}), ("wingsuit", 10, 200, 1200, m(D, CLR)), ("ibex", 30, 30, 200), ("steam_train", 50, 200, 1500, D), ("avalanche_helicopter", 60, 500, 3000, m(D, {"months": [12, 1, 2, 3, 4]})), ("snowbank_slide", 15, 60, 250, {"tags": ["crash"], "weather": ["snow"]}))
e("norway", "common", ("fishing_boat", 90, 150, 2000, SEA), ("distant_ferry", 180, 2000, 12000))
e("norway", "uncommon", ("reindeer_shore", 40, 60, 500), ("aurora_surge", 60, 90000, 120000, m(N, CLR, {"months": [9, 10, 11, 12, 1, 2, 3]})), ("ice_hotel_glow", 60, 200, 900, {"months": [12, 1, 2, 3]}))
e("norway", "rare", ("two_whales", 40, 200, 1500, SEA), ("orca_pod", 40, 150, 900, SEA), ("fireball", 5, 60000, 100000, m(N, CLR, {"unlocks": "fireball"})), ("longship", 180, 400, 3000, SEA), ("aurora_corona", 60, 90000, 120000, m(N, {"weather": ["clear"], "months": [9, 10, 11, 12, 1, 2, 3]})))
e("iceland", "common", ("seabirds", 40, 30, 500), ("wind_lifted_fall", 60, 200, 1500, {"wind": 8}))
e("iceland", "uncommon", ("running_horses", 40, 15, 150), ("steam_rainbow", 90, 500, 3000, m(D, CLR)), ("smoke_trail", 240, 40000, 90000, m(DAWN, {"requires": "fireball"})))
e("iceland", "rare", ("fissure_glow", 300, 8000, 30000), ("geyser", 25, 200, 1500), ("lava_river", 300, 8000, 30000, N), ("glacier_calves", 25, 800, 4000))
e("iceland", "legendary", ("troll_rock", 12, 300, 1500))
e("elysium", "common", ("elysium_birds", 40, 80, 900), ("sun_shaft", 90, 500, 5000, D))
e("elysium", "uncommon", ("forest_pulse", 20, 60, 900, N), ("whale_cloud", 180, 3000, 15000, D))
e("elysium", "rare", ("giant_glider", 30, 300, 2000), ("floating_island", 240, 1500, 8000), ("upward_fall", 10, 200, 1200), ("floating_temple", 180, 1500, 8000))
e("elysium", "legendary", ("dragon", 25, 1500, 6000), ("second_moon", 240, 100000, 100000, N))
for p, s in {"new-york": "villain_chase", "tokyo": "robot_statue_eyes", "nocturne": "gliding_hero", "miami": "rocket_launch", "dubai": "camels_dune", "amalfi": "lantern_procession", "swiss-alps": "ibex", "norway": "longship", "iceland": "troll_rock", "elysium": "second_moon"}.items():
    x = next(q for q in E if q["id"] == s); x["secret"] = True; x["rarity"] = "legendary"
e("*", "common", ("new_year_fireworks", 900, 500, 4000, {"dates": ["01-01"], "hours": [0, 0.25], "always": True}), ("halloween_lights", 600, 10, 200, {"dates": ["10-24", "10-25", "10-26", "10-27", "10-28", "10-29", "10-30", "10-31"], "hours": [18, 24]}), ("holiday_lights", 600, 10, 400, {"dates": [f"12-{d}" for d in range(10, 27)], "hours": [17, 24]}))
e("*", "uncommon", ("meteor_shower", 240, 60000, 100000, m({"hours": [22, 5], "weather": ["clear", "broken-cloud"]}, {"dates": ["01-03", "01-04", "04-21", "04-22", "04-23", "05-05", "05-06", "05-07", "08-11", "08-12", "08-13", "10-20", "10-21", "10-22", "11-17", "11-18", "12-13", "12-14"]})))
assert len({q["id"] for q in E}) == len(E)
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "director", "events.json")
open(out, "w").write('{"schema":"p992.world-events/1","events":[\n' + ",\n".join(json.dumps(q, separators=(",", ":")) for q in E) + "\n]}\n"); print(len(E), "events")
