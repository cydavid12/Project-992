# Iceland report
Dawn (sun 0.8 degrees up, cloudy). Lap 890 m, 60 s.

**Works (stills only):** mossy lava, black shore with surf, sea stacks, glacier at depth, farm lamp, wet road, basalt tunnel mouth. Steam, gulls and swell share one wind.

**Measured:** frame 0 against 1800: camera 0.003 mm, vehicles 0.03 mm, gulls 0.7 mm; picture difference 0.17/255 mean, 43 max. Final quality, 1280x832, 44 samples, 4 CPU threads: 449 s open road, 609 s at the mouth; peak 5.95 GB (limit 6). Build about 80 s.

**Still wrong:** cliff top above the mouth looks like battlements; bare brown patch at the right cliff foot; surf reads as flat sheets; moss is soft up close; departure frame 0 shows a darker tunnel interior than the loop.

**Never rendered:** any moving clip, frame interpolation, 2560x1664, the coach at close range.

**Workaround:** a dark veil hides the arrival mouth for its first 2 s, because link tunnels must be straight.

**Left out:** truss bridge, braided river, waterfall, snow pass, Swiss concrete and snow markers, tunnel signs.

**Shared-library notes:** tuft tint uses Object Info Random, which changes per lap. `terrain_fetch_assets.py` needs Pillow.

`route.json`, `events.json`, `lighting.json` and `generate.py` are older drafts that this scene does not use.
