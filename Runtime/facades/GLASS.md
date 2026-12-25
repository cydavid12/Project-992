# Shop glass

The nearest large front gets one planar mirror. Every other pane uses the street probes (box projection, so the reflection stays put between stations) and the preset screen-space pass. Probes still draw one cubemap face a frame and do not start a second probe before COOK_FRAMES (10). The crossfade is unchanged.

The planar picture is a second camera, half the eye size, linear tonemap, no SSAO, SSR, glow, or fog. It is sampled twice (the inner pane of double glass, a little greener). Only that front reads it. Specular on that front is pulled down so probes do not add a third copy. Other panes keep F0 at 4% (SPECULAR 0.5) and a small per-pane tilt. Dirt is one noise read, heaviest at the frame. By day the room is darkened so the street wins. At night the same interior emission as before shows through. Upper floors have no second image: only the one chosen front does.

## Cost

Probe read: the engine cubemap, no extra shader samples. SSR is the preset (test 64, low 0, medium 48, high 64, photo 128), not a copy inside the window shader. Planar pass: the visible scene without that front, mesh LOD threshold 2, two texture reads.

Frame triangle counts on the software rasteriser, test preset, mirror forced, 1920×1080 (every viewport drawn that frame, including a probe face): day 84404, dusk 135644, night 190256. Not a Mac figure.

## Off

P992_GLASS=0 dulls every pane and skips the noise. P992_GLASS_MIRROR=0, quality below high (ultra counts as photo), or probes.mirror = false skips the planar pass. Probes and SSR stay. A parent with no quality, and the env unset, builds no mirror viewport.

Pictures are the test cloud preset with the mirror forced, not high or photo clouds. Not checked: a Mac, the packed city, gi_truth, yard, flicker, app.
