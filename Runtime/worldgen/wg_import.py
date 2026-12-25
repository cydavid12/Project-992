"""Step 1: open geodata of one district in local metres -> cache/geo/<geo_slug>/ (read with World/geo.py).

    python3 Runtime/worldgen/wg_import.py miami
Reuses World/geo_fetch.py (USGS / Copernicus terrain, OpenStreetMap extract, Overture buildings). Needs numpy scipy shapely pyproj rasterio osmium pyarrow.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "World")]
import wg_common as C                                                    # noqa: E402


def run(slug):
    import geo_fetch as G
    import geo_places as P
    d = C.district(slug)
    own = C.place_module(slug, "geodata")
    if own:                                                             # a place with its own open data (city surveys): Runtime/places/<slug>/geodata.py
        return own.run(d)
    G.SRC["files"].update(d.get("files", {}))                           # sources only this district needs
    G.SRC["places"][d["geo_slug"]] = {k: d[k] for k in ("origin", "start", "via", "end", "direction", "traffic_side", "credits") if k in d}
    ok = ("motorway", "trunk", "primary", "motorway_link", "trunk_link", "primary_link", "secondary", "secondary_link", "tertiary", "residential")
    P.simple(d["geo_slug"], tuple(d["near_box"]), d["near_step"], d["near_files"], tuple(d["far_box"]), d["far_step"], d["far_files"], d["osm"],
             lambda r: r["kind"] in ok, lambda b: d["default_height"], extra={"half_width": 6.5, "lane_offset": 0.0}, box=tuple(d["box"]))


if __name__ == "__main__":
    run(sys.argv[1])
