# Camera look API v1: one cinema camera for all ten places
```python
import camera_look                                                   # Effects/ and Motion/ on sys.path
look = camera_look.CameraLook(scene, cam, f"{track_dir}/{clip}.npz", t0=0)     # once, after Motion's apply and the sky; t0=360 for the arrival clip
look.set(f)                                                          # in scene.frame(f), after the camera is in place
```
Neutral is the default. Any value can be passed by name; `look=camera_look.OFF` switches everything off, `look.switch(False)` only the lens part.

| Value | Neutral | Meaning |
|---|---|---|
| `vibration` | 1 | pixels rms in pitch at 20 m/s in the 2560 picture (roll 0.5, yaw 0.8; 0.1 at rest). Below 6 Hz, grows with speed, follows the car's heave |
| `fstop`, `blades` | 5.6, 9 | focus on the car's tail with a slow 1 % drift; real aperture blur. `focus=` metres fixes it; `fstop=None` leaves the scene's own |
| `bloom`, `halation`, `knee` | 0.055, 0.035, 1.6 | glow of light above `knee` (1 = display white); halation is the small orange rim of film |
| `vignette` | 0.17 | light lost in the extreme corner |
| `chroma` | 0.9 | red and blue shift in the corner, pixels at 2560; none in the middle |
| `shimmer` | 0 | hot air near the horizon beyond 40 m, pixels at 2560; 0.9 suits Dubai. The car stays still |
| `grain` | 1.1 | rms in 8-bit steps; **not in the render**, see below |

- **Grain** belongs after interpolation and before encoding, because the pipeline builds every second frame from its neighbours. `camera_look.grain(picture, f)` takes uint8, uint16 or float pictures and repeats after 1800 frames; or `python3 Effects/camera_look.py IN.png OUT.png FRAME`. **Not yet called by Tools/pack_encode.py**: the pipeline's owner has to add it.
- **Exposure:** `camera_look.adapt(stops_per_frame)` turns a target curve into one that follows slowly: 1.3 s to open, 0.55 s to close, joined over the loop. Feed the result to `scene.view_settings.exposure`.
- An earlier compositor chain (haze) is kept in front of the lens. In cropped event patches vignette and colour shift stay in register with the full picture, but glow from lamps outside the crop is missing.

## Cost
Lens part, 2560 x 1664, 4 Linux cores: 1.2 s a frame; with `shimmer` 9.9 s. Grain: 0.34 s for one 2560 x 1664 frame on one Linux core; at equal quality (x265, CRF 18, moving still) the file grew by 18 %.

## Report
Works: vibration closes over the loop (checked as numbers) and joins the clips; the lens part was viewed in the test street, Swiss Alps and Dubai. Never checked: full-size pictures, moving footage at full rate, the interpolation step, event patches, the Mac. Shimmer was viewed only in still frames.
