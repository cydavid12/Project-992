# Sun shafts and heat haze

Both sit in the lens effect, after the transparent pass and before TAA, FSR 2 and the film curve. The aerial pass is unchanged, including its alpha store.

Shafts are one half-resolution compute march through depth and sky brightness toward the sun. A compositor effect cannot read the sun's shadow cascades, so occlusion is whatever already wrote the depth. Only sky samples count. Jitter is a function of the pixel, not the frame, so a still camera does not flicker; the temporal pass does the rest. A surface nearer than about 16 m stores zero, and the upsample drops a tap whose depth jumps, so a sky ray is not a flat veil on the car. Gain uses sun height, dust, rain, visibility, cover and direct sun: strongest low and murky, not dispatched at clear noon or at night. A sun just outside the picture still marches (the steps stop at the frame).

Heat haze refracts inside the lens fetch that already reads the picture. There is no extra full-screen copy. Amplitude 0 keeps that fetch a texelFetch. It bends dry sunlit asphalt past about 60 m, near the horizon, and the column behind an idling exhaust. The car (under about 20 m), the near road and the sky well above the horizon are not moved. Alpha is the unshifted pixel, the FSR 2 / MetalFX history mask. The phase is tied to the ground and walks away from the camera, which is up the picture. Full heat is about 1.6 px at 1440p, scaled by height.

Zero samples skips the shaft dispatch. Zero haze skips the extra depth read and the linear sample.

Quality follows the app names (battery low, balanced medium, high high, ultra photo). Every preset that runs shafts is half resolution.

| quality | samples | haze | extra passes | shaft reads per full-res pixel |
| test, low | 0 | off | 0 | 0 |
| medium | 6 | on | 1 half-res | about 3.5 in the march, plus 8 to upsample |
| high | 12 | on | 1 | about 6.5, plus 8 |
| photo | 20 | on | 1 | about 10.5, plus 8 |

Haze on replaces the colour fetch with one linear sample and one depth read. The 176-byte block is updated either way so a stale gain cannot linger.

Not measured on Metal or an M5; lavapipe only, and the table is fetches, not milliseconds. Stills are 1280×720 (low sun, night) and 1920×1080 (noon), not 1440p, so noon haze is about 1.1 px: a kink in the dashes at the vanishing point. Sky and the near road match the noon before-picture. Night before and after are the same pixels. The frame is a box, block trees and one house, not the Porsche or Miami. Traffic has no tailpipes. The ego plume is masked while it covers the car, and these stills have no plume. FSR 2 was not run. A two-second pair changed only the far band; the move was under a pixel, so up versus down was not seen as a rigid scroll. Sun just above the frame did dispatch (UV y about −0.04) and is not a handoff still.
