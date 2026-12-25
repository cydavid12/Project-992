# Camera look API v2: one real camera for all ten places
```python
import camera_look                                                   # Effects/ and Motion/ on sys.path
look = camera_look.CameraLook(scene, cam, f"{track_dir}/{clip}.npz", t0=0, light="day")     # once, after Motion's apply and the sky; t0=360 for the arrival clip
look.set(f)                                                          # LAST in scene.frame(f): after the camera is in place and the exposure is set
```
`light`: day coast overcast snow golden twilight night. It sets grain, veil, aperture and vignette. Keep AgX with "Medium High Contrast": the film response is fitted to it. **No place calls this yet (checked 25 December): all ten stills on main are bare AgX.**

Neutral (day) is the default. Any value can be passed by name; `look=camera_look.OFF` switches everything off, `look.switch(False)` only the lens part.

| Value | Neutral | Meaning |
|---|---|---|
| `vibration` | 1 | pixels rms in pitch at 20 m/s in the 2560 picture (roll 0.5, yaw 0.8; 0.1 at rest). Below 6 Hz, grows with speed, follows the car's heave |
| `film` | 1 | response of real cameras in front of AgX, see "Film response"; 0 = bare AgX |
| `warm` | 0 (snow 0.25) | white balance in stops of red over blue; minus is cooler |
| `veil` | 0.02 (golden 0.03) | share of all light that glass spreads over the whole picture, without a threshold: lifts blacks beside a bright sky or lamp |
| `fstop`, `blades` | 11 (golden 8, twilight and night 5.6), 9 | far things blur by about 14 / fstop pixels at 2560, so wider than 5.6 softens the whole distance; focus on the car's tail with a slow 1 % drift; real aperture blur. `focus=` metres fixes it; `fstop=None` leaves the scene's own |
| `bloom`, `halation`, `knee` | 0.055, 0.035, 4 | glow of light above `knee`, counted in exposed light (0.18 = middle grey; v1 counted before exposure, so it differed by place); halation is the small orange rim of film |
| `vignette` | 0.17 (snow 0.12, night 0.2) | light lost in the extreme corner |
| `chroma` | 0.9 | red and blue shift in the corner, pixels at 2560; none in the middle |
| `shimmer` | 0 | hot air near the horizon beyond 40 m, pixels at 2560; 0.9 suits Dubai. The car stays still |
| `grain` | 0.7 (snow 0.6, overcast 0.8, golden 0.9, twilight 1.3, night 1.8) | rms in 8-bit steps in the dark tones; **not in the render**, see below |
| `shutter` | None | part of a rendered frame; None leaves Motion's 1.0. Read "Shutter" first |
| `distort` | 0 | barrel distortion at the corner; off, because frame interpolation and event patches assume a straight lens |

## Film response
Fitted to 13 raw photographs (CC0, Poly Haven backplates: day, coast, sunset, overcast, night) with the camera's own picture beside them. On the same light AgX keeps the tone curve within a few levels up to +1 stop, but dulls highlights (level 194 against 204 at +2 stops, 219 against 231 at +3) and bleaches colour: real cameras show 1.15 times its colour in the mid tones, 1.46 times at L 60 to 80 and 1.75 times above. `film` restores that by brightness, less for colours that are already strong. `camera_look.film(x)` is the same in numpy (checked against the compositor: 0.3 levels mean, 1.1 at most).
It lifts sunlit surfaces, so set the exposure again after switching it on: `Effects/photo_judge.py still.png --light day` prints the stops to add.

## Shutter
Motion renders with shutter 1.0 of a 30 fps frame (1/30 s), twice the 180 degrees of a film camera. Verges, rails and shop fronts smear. 0.5 is the photographic value, but with Motion's present wheel rule (spokes must smear a whole pitch) it leaves 0 to 18 % of the odd frames to interpolation instead of 64 to 100 %, and so costs 1.5 to 2 times the render time (computed for Alps, Amalfi, Tokyo). Way out, for Motion's owner: above the spoke threshold spin the wheels at twice their true speed, which smears the same disc in half the time.

- **Grain** belongs after interpolation and before encoding, because the pipeline builds every second frame from its neighbours. `camera_look.grain(picture, f, camera_look.LIGHTS[light].get("grain", .7))` takes uint8, uint16 or float pictures and repeats after 1800 frames; or `python3 Effects/camera_look.py IN.png OUT.png FRAME`. **Not yet called by Tools/pack_encode.py**: the pipeline's owner has to add it.
- **Exposure:** `camera_look.adapt(stops_per_frame)` turns a target curve into one that follows slowly: 1.3 s to open, 0.55 s to close, joined over the loop. Feed the result to `scene.view_settings.exposure`.
- An earlier compositor chain (haze) is kept in front of the lens. In cropped event patches vignette and colour shift stay in register with the full picture, but glow from lamps outside the crop is missing.

## Cost
Lens part, 2560 x 1664, 4 Linux cores: 1.2 s a frame; with `shimmer` 9.9 s. Grain: 0.34 s for one 2560 x 1664 frame on one Linux core; at equal quality (x265, CRF 18, moving still) the file grew by 18 %.

## Report
Works: vibration closes over the loop (checked as numbers) and joins the clips; the lens part was viewed in the test street, Swiss Alps and Dubai. Never checked: full-size pictures, moving footage at full rate, the interpolation step, event patches, the Mac. Shimmer was viewed only in still frames.
