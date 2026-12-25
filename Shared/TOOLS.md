# Free tools and assets to raise realism (web research of 25 December 2026, each checked by a second agent)
Assets go to the local cache only, never into git. Buy nothing. Details per finding: Shared/tools_findings.json.

# Project 992: adoption plan (free tools only, findings of 25 Dec 2026)

## 1. Adopt first, ranked by realism per hour

1. **Built-in colour pipeline (AgX/ACES view, Display P3) plus scripted compositor glare, distortion and grain.**
   - Replaces: clipped, over-saturated highlights.
   - First step: set `scene.view_settings` and `scene.display_settings` in the build script; keep Linear Rec.709.
   - Licence and credit: GPL built-in, no credit.
   - Risk: the gain is subjective, and HDR output varies by player, so target SDR sRGB or P3.

2. **Poly Haven HDRIs, asphalt, rock, snow and cliff scans.**
   - Replaces: procedural roads and ground, and fake reflections in the paint.
   - First step: GET `https://api.polyhaven.com/assets?t=textures`, then `/files/{id}`, with a custom User-Agent; cache 2K to 4K JPG.
   - Licence and credit: CC0, no credit; use the API only, never scrape the site.
   - Risk: only about 8 street props, no palms, and trees are very heavy (pine_tree_01 is 17.4 million polygons).

3. **ambientCG road decals (69 RoadLines, 11 ManholeCover, 39 Leaking), asphalt, concrete, facade and carbon sets.**
   - Replaces: the clean uniform road, flat facades and the carbon weave.
   - First step: GET `https://ambientcg.com/api/v2/full_json?type=Material&q=asphalt&include=downloadData`; pin asset IDs.
   - Licence and credit: CC0, no credit.
   - Risk: one-person site, so cache and throttle; national lane-paint style is unchecked; only one tyre-track decal and one carbon set.

4. **Wet asphalt and puddle coat on the Principled BSDF.**
   - Replaces: dry flat night roads.
   - First step: build a puddle mask from the scanned height map, with Coat Weight inside the mask and Coat IOR 1.33.
   - Licence and credit: none needed.
   - Risk: more noise at night; visual gain untested.

5. **Blender 5.1 Sky Texture, Multiple Scattering.**
   - Replaces: the invented sky in the coastal and mountain scenes.
   - First step: add the node by script per location and lower exposure.
   - Licence and credit: GPL built-in, no credit.
   - Risk: very bright by default.

6. **Physically Based material values.**
   - Replaces: guessed IOR and roughness on paint, glass, rubber and brake metal.
   - First step: GET `https://api.physicallybased.info/v2/materials`, cache, map to Principled inputs.
   - Licence and credit: CC0, no credit.
   - Risk: starting points only; flake and clear-coat layers are still ours to build.

7. **BlenderKit "Porsche 911 992" body (742,543 faces), with free wheel, tyre and brake parts if needed.**
   - Replaces: our car model.
   - First step: GET the asset's blend downloadUrl with `?scene_uuid=<uuid>`, fetch the signed link, append with bpy.
   - Licence and credit: BlenderKit Royalty Free; local cache only, never committed; remove all badges.
   - Risk: it is a Carrera, not a GT3 RS; the file was not opened in 5.1; the Terms assume a free account; 455 MB.

8. **Overture Maps buildings and roads.**
   - Replaces: invented street grids and box skylines in every city.
   - First step: `pip install overturemaps`, then `overturemaps download --bbox=… -f geojson --type=building -o out.geojson`.
   - Licence and credit: ODbL; "© OpenStreetMap contributors, Overture Maps Foundation".
   - Risk: heights are missing for a third to a half of buildings, and Dubai supertall towers need hand-set heights.

9. **PLATEAU Shinjuku 2025 CityGML, converted with nusamai v0.1.19.**
   - Replaces: the invented Tokyo.
   - First step: list the zip with `remotezip`, pull tiles 53394535 and 53394536, run `nusamai --help` to find the glTF sink.
   - Licence and credit: Public Data License 1.0 (CC BY 4.0 compatible); "出典：国土交通省 PLATEAUウェブサイト" plus an edited-data note. nusamai is MIT.
   - Risk: nusamai was not run; tiles are heavy; EPSG:6697 needs reprojecting; textures are tiny and may show real signage.

10. **MPFB 2.0.18 with CC0 asset packs and 100STYLE walks.**
    - Replaces: missing or mannequin people.
    - First step: `blender --command extension install-file` on the zip, then test `-b` generation in 5.1.2.
    - Licence and credit: GPL code, CC0 assets and packs; 100STYLE is CC BY 4.0, "The 100STYLE Dataset - Ian Mason".
    - Risk: headless use is unverified; mid-ground and background only; download packs once and slowly, since bot IP ranges were blocked.

## 2. Try later

- **Blender 5.2.6 LTS with Texture Cache and `maketx`:** fixes OIDN corruption on M5 Pro Metal; audit the Python API first.
- **Cycles tuning on the Mac:** OIDN with albedo and normal guide passes; path guiding is CPU only.
- **Terrain:** Copernicus GLO-30 everywhere; swisstopo ("©swisstopo"), Kartverket ("©Kartverket", CC BY 4.0) and IslandsDEM (CC BY 4.0) for near terrain.
- **Manhattan:** NYC Planimetric curbs (layer id 4) and the TUM LoD2 extract. Both rest on a "no restrictions" statement, not a named licence, so the user must accept that knowingly.
- **OSM Overpass tags:** lanes, crossings and furniture positions (ODbL credit).
- **mflux on the Mac, stable-diffusion.cpp on Linux:** Apache 2.0 weights only (Z-Image Turbo, FLUX.2 klein 4B), for baked facade, sign and decal textures; then Marigold IID for PBR maps.
- **Modular Tree v5.6.0:** street trees; headless use untested.
- **CMU mocap and Rocketbox:** idle people and far crowds.
- **JangaFX CC0 cloud VDBs:** manual MediaFire download.
- **BlenderKit paint and carbon shaders:** as worked examples.
- **Pavement albedo targets:** aged asphalt about 0.12, concrete 0.18 to 0.35.
- **Renderpeople free scans:** only if the user accepts a proprietary licence and a manual download.
- **Lower priority:** OSM2World, StableGen, MatFuse, SeedVR2 on textures, Lensfun, RIFE 4.25.

## 3. Rejected

- **Blender Driving Scenario Creator:** Blender 3.6 minimum, mouse-driven, no headless use.
- **tree-gen:** page unreachable, unverified.
- **rife-ncnn-vulkan and Real-ESRGAN ncnn:** not re-checked; licence unconfirmed.
- **FLUX.2 klein 9B, FLUX.1 dev, Qwen Image 2.1, Bria FIBO 2.0, DINOv3/TRELLIS.2:** non-commercial or unchecked licences.
- **BlendSwap car materials, EaryChow AgX, RawTherapee HaldCLUT:** not verified.
- **OSM2World bundled models:** licence not stated.
- **AI repainting or upscaling of rendered frames:** flicker and invented detail.
- **DLSS denoiser (5.3):** NVIDIA viewport only.
- **Dubai Pulse and Miami-Dade data:** not checked.

## 4. What no free tool fixes

- **GT3 RS conversion:** wing, bonnet vents, wing louvres and centre-lock wheels remain our script work.
- **People near the camera:** nothing open-licensed is photoreal up close, and no free crowd add-on was confirmed.
- **Facade structure near the camera and landmark accuracy:** no usable Brooklyn Bridge model; NYC data dates from 2014.
- **Local street furniture:** no traffic lights, road signs or bus stops were found; there is no palm model.
- **Denoising:** no free temporally stable denoiser for Metal, so flicker is controlled only by samples and guide passes.
- **Unknowns:** fine terrain for Amalfi is unverified, and there is no M5 Pro benchmark, so test frames are required.
