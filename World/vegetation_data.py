"""Species facts, seasonal states and palettes (no bpy). MEASURED comes from vegetation_check.py over every variant and state."""

_DEC = {"spring": "fresh", "bloom": "fresh", "summer": "leaf", "autumn": "autumn", "late_autumn": "sparse", "winter": "bare"}
_EVER = {s: "leaf" for s in _DEC}
_GRASS = {"spring": "fresh", "bloom": "bloom", "summer": "leaf", "autumn": "autumn", "late_autumn": "bare", "winter": "bare"}
SEASONS = tuple(_DEC)


def _s(kind, seasons, spacing, lods, far, variants=3, lean=0.02):
    return dict(kind=kind, seasons=seasons, spacing=spacing, lod_distances=lods, max_distance=far, variants=variants, lean=lean)


_T, _B, _G = (26, 95, 300), (22, 60, 160), (9, 24, 48)
SPECIES = {
    "palm_royal": _s("palm", _EVER, 4.0, _T, 4000, lean=0.012),
    "palm_coconut": _s("palm", _EVER, 4.0, _T, 4000, lean=0.03),
    "palm_date": _s("palm", _EVER, 5.0, _T, 4000, lean=0.012),
    "palm_fan": _s("palm", _EVER, 3.5, _T, 4000, lean=0.02),
    "spruce": _s("conifer", _EVER, 2.6, _T, 4000),
    "larch": _s("conifer", _DEC, 2.8, _T, 4000),
    "cedar_sugi": _s("conifer", _EVER, 3.0, _T, 4000, lean=0.012),
    "cedar_lebanon": _s("conifer", _EVER, 7.0, _T, 4000),
    "cypress": _s("conifer", _EVER, 1.6, _T, 4000, lean=0.012),
    "stone_pine": _s("conifer", _EVER, 6.0, _T, 4000, lean=0.05),
    "fir": _s("conifer", _EVER, 3.0, _T, 4000, lean=0.015),
    "fir_young": _s("conifer", _EVER, 2.0, (30, 90, 260), 2500, lean=0.025),
    "pine": _s("conifer", _EVER, 3.2, _T, 4000, lean=0.025),
    "laurel": _s("broadleaf", _EVER, 2.6, (30, 90, 260), 2000, variants=1, lean=0.04),
    "birch": _s("broadleaf", _DEC, 2.4, _T, 4000, lean=0.035),
    "birch_dwarf": _s("shrub", _DEC, 0.9, _B, 500, lean=0.03),
    "lemon": _s("broadleaf", {**_EVER, "bloom": "bloom"}, 2.8, (30, 80, 200), 1200),
    "olive": _s("broadleaf", _EVER, 4.5, _T, 2500, lean=0.05),
    "plane": _s("broadleaf", _DEC, 6.0, _T, 4000),
    "ginkgo": _s("broadleaf", _DEC, 5.0, _T, 4000),
    "cherry": _s("broadleaf", {**_DEC, "bloom": "bloom"}, 5.0, _T, 3000),
    "maple": _s("broadleaf", _DEC, 4.0, _T, 3000),
    "locust": _s("broadleaf", _DEC, 5.0, _T, 4000),
    "bougainvillea": _s("shrub", {**{s: "bloom" for s in _DEC}, "winter": "leaf"}, 1.8, _B, 600),
    "bougainvillea_wall": _s("shrub", {**{s: "bloom" for s in _DEC}, "winter": "leaf"}, 3.5, _B, 600, variants=2, lean=0.0),
    "hedge": _s("shrub", _EVER, 0.0, _B, 700, lean=0.0),
    "scrub_salt": _s("shrub", _EVER, 0.9, _B, 500),
    "scrub_thorn": _s("shrub", _EVER, 2.4, _B, 900),
    "fern": _s("shrub", {**_EVER, "spring": "fresh", "autumn": "autumn", "late_autumn": "autumn", "winter": "autumn"}, 0.5, _B, 180),
    "maquis": _s("shrub", _EVER, 1.0, _B, 600, variants=4, lean=0.05),
    "herb": _s("shrub", _EVER, 0.25, _G, 120, variants=4, lean=0.06),
    "grass_verge": _s("ground", _GRASS, 0.0, (7, 20, 48), 130, variants=3, lean=0.0),
    "grass_lawn": _s("ground", {**_EVER, "spring": "fresh"}, 0.0, _G, 90, lean=0.0),
    "grass_meadow": _s("ground", _GRASS, 0.0, _G, 140, lean=0.0),
    "grass_tussock": _s("ground", _GRASS, 0.25, _G, 200, lean=0.02),
    "silver_grass": _s("ground", {**_GRASS, "bloom": "fresh"}, 0.6, (20, 55, 140), 450, lean=0.03),
    "camel_grass": _s("ground", _EVER, 0.4, _G, 250, lean=0.02),
    "moss_carpet": _s("ground", _EVER, 0.0, _G, 200, lean=0.0),
    "moss_cushion": _s("ground", _EVER, 0.0, _G, 150, lean=0.0),
    "litter_broadleaf": _s("ground", _EVER, 0.0, _G, 90, lean=0.0),
    "litter_needle": _s("ground", _EVER, 0.0, _G, 60, lean=0.0),
}

# height, crown_radius, canopy_base, trunk_radius at scale 1 (largest over all variants and states; canopy_base smallest)
MEASURED = {
    "palm_royal": (13.1, 3.77, 7.87, 0.22),
    "palm_coconut": (10.97, 5.73, 4.08, 0.22),
    "palm_date": (10.47, 3.68, 4.01, 0.22),
    "palm_fan": (16.54, 2.3, 10.68, 0.22),
    "spruce": (16.37, 2.95, 0.19, 0.22),
    "larch": (14.78, 3.16, 1.21, 0.22),
    "cedar_sugi": (22.25, 2.88, 7.8, 0.47),
    "cedar_lebanon": (14.28, 7.68, 2.13, 0.55),
    "cypress": (11.68, 1.5, 0.94, 0.2),
    "stone_pine": (14.44, 6.59, 7.7, 0.35),
    "fir": (18.62, 3.34, 4.04, 0.3),
    "fir_young": (8.68, 2.67, 0.3, 0.06),
    "pine": (20.05, 4.34, 4.6, 0.3),
    "laurel": (4.96, 2.54, 0.88, 0.3),
    "birch": (11.77, 4.45, 2.26, 0.12),
    "birch_dwarf": (1.56, 1.42, 0.04, 0.03),
    "lemon": (3.86, 2.6, 0.61, 0.1),
    "olive": (5.14, 4.97, 0.54, 0.26),
    "plane": (15.32, 6.96, 3.77, 0.31),
    "ginkgo": (12.12, 4.34, 2.81, 0.22),
    "cherry": (10.07, 6.29, 0.88, 0.25),
    "maple": (8.76, 4.58, 1.36, 0.17),
    "locust": (15.45, 6.19, 2.88, 0.22),
    "bougainvillea": (1.86, 1.82, 0.02, 0.03),
    "bougainvillea_wall": (3.33, 2.03, 0.44, 0.03),
    "hedge": (0.99, 0.61, 0.09, 0.03),
    "scrub_salt": (0.75, 0.7, 0.04, 0.03),
    "scrub_thorn": (2.71, 2.42, 0.14, 0.03),
    "fern": (0.43, 0.79, 0.0, 0.03),
    "maquis": (1.64, 1.21, 0.0, 0.03),
    "herb": (0.41, 0.44, 0.0, 0.03),
    "grass_verge": (0.64, 0.77, 0.0, 0.03),
    "grass_lawn": (0.04, 0.41, 0.0, 0.03),
    "grass_meadow": (0.69, 0.68, 0.0, 0.03),
    "grass_tussock": (0.37, 0.43, 0.0, 0.03),
    "silver_grass": (2.12, 1.2, 0.0, 0.03),
    "camel_grass": (0.65, 0.61, 0.0, 0.03),
    "moss_carpet": (0.08, 0.72, 0.0, 0.03),
    "moss_cushion": (0.16, 0.42, 0.0, 0.03),
    "litter_broadleaf": (0.11, 0.91, 0.0, 0.03),
    "litter_needle": (0.05, 0.85, 0.0, 0.03),
}

for _n, _d in SPECIES.items():
    _h, _c, _b, _r = MEASURED.get(_n, (5.0, 2.0, 0.0, 0.1))
    _d.update(height=_h, crown_radius=_c, canopy_base=_b, trunk_radius=_r, states=tuple(sorted(set(_d["seasons"].values()))))


def resolve_state(species, season):
    if season not in SEASONS:
        raise ValueError(f"unknown season {season!r}; choose from {SEASONS}")
    return SPECIES[species]["seasons"][season]


def season_for(month, latitude, altitude=0.0):
    """Season name for a calendar month. Height and latitude shorten the growing season."""
    if not 1 <= month <= 12:
        raise ValueError("month must be 1..12")
    lat = abs(latitude)
    if lat < 27 and altitude < 1200:            # subtropics: no autumn colour or bare season
        return "bloom" if (month if latitude >= 0 else (month + 5) % 12 + 1) in (2, 3, 4) else "summer"
    m = month if latitude >= 0 else (month + 5) % 12 + 1
    cold = lat + altitude / 150.0               # 150 m of height is taken as one degree poleward
    if cold >= 60:
        return {5: "spring", 6: "bloom", 7: "summer", 8: "summer", 9: "autumn", 10: "late_autumn"}.get(m, "winter")
    if cold >= 52:
        return {4: "spring", 5: "bloom", 6: "summer", 7: "summer", 8: "summer", 9: "autumn", 10: "autumn", 11: "late_autumn"}.get(m, "winter")
    return {3: "spring", 4: "bloom", 5: "spring", 6: "summer", 7: "summer", 8: "summer", 9: "summer", 10: "autumn", 11: "autumn", 12: "late_autumn"}.get(m, "winter")


# Leaf palettes, sRGB hex, read across the per-leaf tone 0..1. Uneven on purpose: real canopies hold early and late leaves together.
GREEN = ("2f4a1c", "3f5f24", "55752e")
PALETTES = {
    ("default", "leaf"): GREEN, ("default", "fresh"): ("55782a", "6f9436", "8bab49"),
    ("default", "autumn"): ("6b6a2a", "a8842c", "b5682a", "8a4a24"), ("default", "sparse"): ("8a6a30", "80502a", "5f3d24"),
    ("spruce", "leaf"): ("1f3320", "2f4a29", "486536"), ("larch", "leaf"): ("3f5c2c", "56763a", "6d8a48"),
    ("larch", "fresh"): ("66893c", "82a44c", "97b85c"), ("larch", "autumn"): ("a87a22", "c8962a", "d3a63e"), ("larch", "sparse"): ("96682a", "a87a30"),
    ("cedar_sugi", "leaf"): ("1d2f18", "2d4420", "46592c"), ("cedar_lebanon", "leaf"): ("23382c", "33493a", "4a6250"),
    ("cypress", "leaf"): ("1f3320", "304a2a", "4a6238"), ("stone_pine", "leaf"): ("2c4420", "415c2a", "5b7538"),
    ("birch", "autumn"): ("9a9430", "c9a22e", "d8ae36", "c08a28"), ("birch", "sparse"): ("c09a34", "a87a2c", "80592a"),
    ("birch_dwarf", "autumn"): ("8a3a1e", "a8481f", "b8682a", "8f2f22"), ("birch_dwarf", "sparse"): ("70402a", "5c3524"),
    ("lemon", "leaf"): ("274718", "3a5f20", "5b7f2c"), ("lemon", "bloom"): ("274718", "3f6522", "6a8c34"),
    ("olive", "leaf"): ("49583a", "66745a", "8f9a84"),
    ("plane", "autumn"): ("77782e", "a08034", "966030", "70482a"), ("ginkgo", "leaf"): ("4d6e2a", "648636", "7c9c42"),
    ("ginkgo", "autumn"): ("d0b02a", "e2bf30", "ecca44"), ("ginkgo", "sparse"): ("d4b034", "c69a2c"),
    ("cherry", "autumn"): ("96602a", "a84a26", "903222", "b4742e"), ("cherry", "fresh"): ("66702e", "7f8a3c", "8a6a40"),
    ("maple", "autumn"): ("6e1512", "a01f16", "b83a1a", "c8641e"), ("maple", "sparse"): ("7a1c14", "8f3420"), ("maple", "leaf"): ("3f6424", "567c2e", "6f933a"),
    ("locust", "autumn"): ("b0a034", "c9aa34", "d6b83e"), ("locust", "leaf"): ("48692a", "5f8234", "799a42"),
    ("bougainvillea", "leaf"): ("2f5020", "40642a", "5a7c36"), ("bougainvillea", "bloom"): ("2f5020", "40642a", "5a7c36"),
    ("hedge", "leaf"): ("20391a", "2f4d20", "4a692c"), ("scrub_salt", "leaf"): ("69704f", "868a68", "9c9c7c"),
    ("scrub_thorn", "leaf"): ("4d5a32", "667242", "838a58"),
    ("fern", "leaf"): ("35561f", "4a6e28", "648636"), ("fern", "fresh"): ("5c8230", "7aa03e", "8fb24c"), ("fern", "autumn"): ("6a4a24", "8a6230", "6f6a30"),
    ("grass_lawn", "leaf"): ("36541f", "476827", "5d7a34"), ("grass_lawn", "fresh"): ("4a6e26", "5d8430", "75983e"),
    ("grass", "leaf"): ("4c6428", "65793a", "8c8a50"), ("grass", "fresh"): ("4a6e26", "648a34", "7c9c46"), ("grass", "bloom"): ("4a6e26", "648238", "8a9450"),
    ("grass", "autumn"): ("7c7238", "a08c50", "b49c62"), ("grass", "bare"): ("8c7c54", "a6946a", "b8a67e"),
    ("silver_grass", "leaf"): ("4e6a30", "667f3e", "86944e"), ("silver_grass", "autumn"): ("78763c", "9c8a4c", "b49a5c"), ("silver_grass", "bare"): ("a08c60", "b49e70", "c2ae84"),
    ("camel_grass", "leaf"): ("7c7a4c", "9a9260", "b4a676"),
    ("palm", "leaf"): ("2c4a1e", "3f6228", "5c7c36"), ("palm_date", "leaf"): ("3f5438", "556a48", "72835c"), ("palm_fan", "leaf"): ("35521f", "4b6c2c", "6c8840"),
    ("litter", "leaf"): ("5a3a20", "7a4e28", "96682e", "4a2f1c"), ("litter_needle", "leaf"): ("5c3a1e", "744a26", "8a5c30"),
}


_FALLBACK = {"sparse": ("sparse", "autumn"), "fresh": ("fresh", "leaf"), "bloom": ("bloom", "leaf"), "bare": ("bare", "sparse")}


def palette(species, state):
    for st in _FALLBACK.get(state, (state,)):
        for key in (species, species.split("_")[0]):
            if (key, st) in PALETTES:
                return PALETTES[key, st]
    return PALETTES.get(("default", state), PALETTES["default", "leaf"])
