# Filming a street with a phone (only if the user wants to; nothing depends on it)
**What we could make:** splats or textured meshes of facades, walls, cliffs and street furniture seen from the filmed side; seamless textures of the real asphalt, paint and kerbs; true reference for colour. **Not possible:** moving cars, people, water, clean glass, the sky, or anything the camera never saw. The driven road stays ordinary geometry.

## Before
- Legal and safe place, public pavement. The passenger films, never the driver. Check local rules for drones (not needed here).
- **Overcast day, dry, few people and cars, early morning.** Sun bakes hard shadows into the result and they cannot be removed. For night looks take still photographs only, as reference.
- Clean the lens. Main camera (1x), no zoom, no portrait, night, HDR or "action" mode, no filter. 4K at 60 fps (30 if dim). **Lock focus and exposure** (hold a finger on the picture), location on.

## One facade or street side (5 to 10 minutes per 50 m)
1. Walk **sideways**, camera facing the buildings from the opposite pavement, slow (about half a metre a second), no turning on the spot: the camera must *move*.
2. Three passes: level at chest height; arm raised, tilted slightly down; tilted up 20 to 30 degrees for upper floors.
3. Return along the same line looking about 45 degrees ahead, then 45 degrees back. This is what makes a splat hold at driving angles.
4. Every point must be seen from at least 5 positions; neighbouring frames overlap by 80 %. End where you started.
5. Corners: walk a wide arc, never a quick pan.

## A single object (lamp, signal, hydrant, palm trunk, bollard)
Two full circles, low and high, 40 to 60 photographs, object filling half the picture. Avoid thin leaves, chrome and glass.

## Road surface and walls (most useful for the least effort)
Stand on a pavement or a closed, safe spot: 10 to 20 photographs straight down from 1.5 m in a grid, 70 % overlap, overcast, with a **tape measure or a bank card in one picture** for scale. Cover plain asphalt, cracks and patches, lane paint, kerb, manhole.

## Reference from the car
Phone fixed behind the windscreen (passenger's side), 4K, exposure locked, 5 minutes per road, once in daylight and once at night. Good for judging, **not** for reconstruction: forward motion alone gives poor depth, and faces and number plates must not be published.

## Afterwards
Copy the **original** files by cable or AirDrop (not by messenger apps, which shrink them) into `cache/capture/<place>/<date>/`. They stay on the machine: never into this public repo. We take 2 to 3 frames a second, mask people, cars and plates, solve cameras with COLMAP, train on the Mac's GPU, then check from the chase camera.
- **Worth it if** the user lives near one of the seven real places, or for asphalt and wall textures from any street.
- First trial: one 30 m facade, 5 minutes of video. Judge that before filming more.
