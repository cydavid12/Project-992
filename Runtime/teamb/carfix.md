READY 3a020c2

# carfix: small faults in the middle of every picture

**1. The Porsche.** The bright line beside the number plate is no crack, no hole and no wrong normal. It is the side wall of the plate's recess (34 mm deep, normals right to 0.1 degree). Seen from behind it mirrors what lies ahead of the car: in truth the dark floor of the recess, in the picture the evening sky beyond the car, because a reflection from a map does not know the car stands in the way. The same light shone in arches and ducts.
- Cure: `export/pack.py lean()` asks with 96 rays per corner which half of its sky the body leaves free and stores that direction as two numbers (UV2); `body.gdshader` dims reflections that point the other way. Paint only where much is shut off.
- "Front torn, one sees through the wheel wells": level 1 holds only what the chase camera can see (`export/chase.py`), so any side still showed half a car. `car.gd _look_from()`: a camera that is not behind the car gets level 2, which is whole. Its paint had normals up to 90 degrees off; they now come from the finished car.
- New check `python3 Runtime/vehicle/export/check_car.py [DIR] [PICTURE_PREFIX]`: holes, turned normals, split edges against level 0 from 10 sides, 15 s on a free machine.

| | before | now |
|---|---|---|
| level 1 from the chase camera: holes / turned normals | 0.00 % / 0.06 % | 0.00 % / 0.06 % |
| level 2, worst of six sides: turned normals | 6.67 % | 2.28 % |
| triangles level 1 / level 2 | 342,435 / 93,333 | 342,435 / 98,582 (budget 100,000) |

**2. Rain on the engine lid.** The big blobs were splashes meant for the ROAD: one whose place on the road is hidden by a car is moved on to the car, and kept the size, light and strength of the road's. Now it counts as a splash on a car, and those are smaller (2 to 4 mm instead of 3 to 9) and a fifth as strong, because the upscaler makes 5 even pixels of every point (`app/shaders/fall.glsl splash()`). On the road unchanged. Same count, no read more.

**3. Clouds.** Two causes, none of them blur or phases. (a) The pictures here run with `P992_LIGHT=test`: a cloud map of 576 x 448 points instead of the Mac's 1728 x 1344. Judge skies with `P992_LIGHT=medium`. (b) The map is fine round one heading and up to 5 times as coarse sideways beside it; it was begun with the camera's heading and then shown for 2 to 6 seconds. So behind every corner clouds were smeared sideways on the Mac too. Now the map is laid round the direction the road will have by then (`app_rig.gd _road_soon()`). No cost on the graphics chip; one `atan2` per map.

**4. Lawn.** The mask of the grass does not know verges and islands; the shader read "not in the mask" as "0 m from the kerb", where turf is worn off: 59 % bare soil. Now they are lawn (3 % soil). Everywhere: worn spots 8 % to 2 %, light and dark patches half as strong, no straw-coloured clouds. Blades follow the same rule.

**Cost.** Paint, carbon and plastic of the body: one `reflect`, one `dot`, one `smoothstep` a pixel, no texture read, one varying more; 8 bytes a corner (3 MB for level 1). No draw call more. Not measured on a Mac.

**Pictures** `Handoff/renders/carfix`: `plate_line_before_after.jpg`, `other_cameras_before_after.jpg` (vehicle bench, drawn sunset sky); `clouds_test_mac_cured.jpg` (top: map as in the city still, 75 degrees beside its heading; middle: the Mac's map the same way; bottom: cured; `cloud_desk.py`, shader code as C++); `lid_rain_before_after.jpg` (above the city still, below the app itself on the stand-in road, engine on the processor, other light); `lawn_from_above.jpg` (left before, right now; above a verge outside the mask, below a lawn inside; shader maths in numpy, not the engine).

**Tests.** After `plug_in.sh` with the new car: `run.gd` 300 checks, 0 failed; `steady.gd` 117, 0 failed; `all_scripts.sh` 210 scripts, 145 shaders, 0 bad; `check_assets.py` passed; `check_car.py` 0 faults (the old files: 6, level 2 from every side); `vehicle/check.gd` and `test/habits.gd` ALL PASS; `check_clouds.gd` 7 ok (3 new: corner, standing, no road); `check_smooth.gd` exit 0; `shader_check.py` 0 to look at.

**To do when merging.** `python3 Runtime/vehicle/export/pack.py cache/rtvehicle/final cache/runtime/vehicle` (15 s to 5 min, by load), then `Runtime/vehicle/install.sh`. No city build. Old car files still work: the recess then shines as before.

**Not checked.** The whole city with any of this; a Mac; frame time; splashes in motion; clouds behind a real corner in the engine; lawn in the engine.
**Still fake.** Verges outside the mask have no blades of their own beyond the strip at the kerb (needs `wg_nature.py` to add them to the mask). Level 2 is coarse from 3 m: torn edges along bonnet and door gaps. Level 1 lacks a strip inside the front arch (0.2 %) that only a swing wider than the app's shows.
**Off.** `own_body = 0` in `body.gdshader`; `_look_from()` in `car.gd`; return NAN in `_road_soon()`; revert `ground.gdshader`, `nature.gdshaderinc`, `cover_body.gdshaderinc`, `fall.glsl`.
**Files of others.** `fall.glsl` (rain), `app_rig.gd`, `light_rig.gd`, `cloud_desk.py` (light), three shaders of nature.
