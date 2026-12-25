# rt/recon: photographs, reconstruction, aerial textures
**Recommendation (25 December 2026)**
1. **Judge everything against the reference library**: per place 38 to 52 tagged free photographs and a page of facts. Lab: use rows with `chase` = 2.
2. **Do not plan any place on reconstruction from free photographs.** The honest trial failed: of 47 free pictures each of the Vik church and the Reynisdrangar stacks, COLMAP joined **2**. No legally usable set with enough overlap was found for a street in our places.
3. **Build streets as ordinary geometry** from geodata, with facades guided by the photographs. Use splats only if the user films something (`CAPTURE_GUIDE.md`), and then for scenery at the side, never for the road.
4. **Use the aerial textures now** for ground beyond about 500 m, roofs and islands (`aerial_fetch.py`, all nine routes fetched).

## 1. Reference library
```
python3 Runtime/recon/refs_fetch.py get [place..]            # pictures of refs_manifest.csv -> cache/refs/<place>/ (1280 px; --size 1920 is very slow)
python3 Runtime/recon/colour.py miami "causeway carriageway" .25,.8,.6,.9    # median colour of a patch
```
- `refs_manifest.csv`: place, file, topic, time, weather, view, **chase** (2 = road-level view along the road, like our camera; 1 = street level, other direction; 0 = other), note, title, page, author, licence, date, position, heading.
- `FACTS_<slug>.md`: what the pictures show, with sampled colours. Colours are camera values: compare ratios within one picture.
- To extend: `find <slug>` (Commons categories in `refs_places.json`), `sheet <slug>`, then `pick <slug>`. Commons allows about 10 API calls a minute without contact details; the script waits and resumes.
- Only CC0, public domain, CC BY and CC BY-SA. **For looking and measuring only.** Do not put a picture, or a texture cut from it, into the app: CC BY-SA would bind the result, and signs, art and faces have rights of their own.
