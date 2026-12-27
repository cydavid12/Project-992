extends RefCounted
## Dipped beams. The Porsche: ONE spot light for both lamps, with the beam as a projector picture and a shadow, and a patch of backscatter on the road.
## (Two spots before; the engine works out a projector's place only for lights with a shadow, so the second one was lit through leftover numbers.)
## Other cars: a cone that points down, whose upper rim stands where a cut-off would, so it lights the road and bumpers, not crowns and walls.
const PEAK := 42000.0             # candela of both lamps in the hot spot
const HALF := 44.0                # degrees, half angle of the cone the picture covers
const RETRO := 0.008              # cd/m2 of dry asphalt per lux from the lamps, seen from above and behind the car: rough stone throws light back. A smooth surface would give 0.0008 at 30 m, which is why the pool was hardly seen
const PATCH := Vector2(17.0, 58.0); const PATCH_FROM := 2.0; const PATCH_NITS := 5.0
const HEIGHT := 0.685
static var _tex: ImageTexture
static var _road: ImageTexture

## Share of the peak, degrees right and up of straight ahead. Sharp line just under the horizon that climbs to the kerb side, hot spot, broad soft foreground.
static func candela(h: float, v: float) -> float:
	var cut := -0.57 + clampf(h * 0.27, 0.0, 1.0)
	var under := smoothstep(cut + 0.28, cut - 0.28, v)
	var hot := exp(-pow(h / 7.5, 2.0) - pow((v + 1.5) / 2.0, 2.0))
	var wide := 0.42 * exp(-pow(h / 17.0, 2.0) - pow((v + 3.2) / 4.0, 2.0))
	# From the chase camera the car hides the middle of its own beam; what one sees is the broad light on both sides of the bonnet.
	var near := 0.17 * exp(-pow(h / 31.0, 2.0)) * smoothstep(-31.0, -20.0, v) * smoothstep(0.0, -5.0, v)
	var rim := smoothstep(HALF - 1.0, 17.0, Vector2(h, v * 0.85).length())   # nothing is left where the cone ends: at 0.011 of the peak its side stood as a straight line across a dark road
	return rim * maxf(under * minf(hot + wide + near, 1.0), 0.011 * exp(-pow(h / 26.0, 2.0) - pow(v / 7.0, 2.0)))   # stray light above the line

static func beam_picture() -> ImageTexture:
	if _tex: return _tex
	var n := 512; var im := Image.create(n, n, false, Image.FORMAT_RGB8); var t := tan(deg_to_rad(HALF))
	for y in n:
		for x in n:
			var c := candela(rad_to_deg(atan(((x + 0.5) / n * 2.0 - 1.0) * t)), rad_to_deg(atan((1.0 - (y + 0.5) / n * 2.0) * t)))
			im.set_pixel(x, y, Color(c, c, c).linear_to_srgb())
	im.generate_mipmaps(); _tex = ImageTexture.create_from_image(im); return _tex

## The road from PATCH_FROM on, far end at the top: light on an upright card there, times RETRO.
static func road_picture() -> ImageTexture:
	if _road: return _road
	var w := 96; var n := 256; var im := Image.create(w, n, false, Image.FORMAT_RGB8)
	for y in n:
		var d := PATCH_FROM + (1.0 - (y + 0.5) / n) * PATCH.y
		for x in w:
			var s := ((x + 0.5) / w - 0.5) * PATCH.x; var r := Vector2(s, d).length()
			var l := PEAK * candela(rad_to_deg(atan2(s, d)), -rad_to_deg(atan2(HEIGHT, r))) / (r * r + HEIGHT * HEIGHT) * RETRO
			l *= smoothstep(PATCH.x * 0.5, PATCH.x * 0.32, absf(s)) * smoothstep(PATCH_FROM, PATCH_FROM + 2.5, d) * smoothstep(PATCH_FROM + PATCH.y, PATCH.y * 0.55, d)
			l = minf(l / PATCH_NITS, 1.0); im.set_pixel(x, y, Color(l, l, l).linear_to_srgb())
	im.generate_mipmaps(); _road = ImageTexture.create_from_image(im); return _road

static func spot(skip_layers: int, physical: bool) -> SpotLight3D:
	var b := SpotLight3D.new(); b.position = Vector3(0.0, HEIGHT, 0.0)
	b.spot_range = 85.0; b.spot_angle = HALF; b.spot_angle_attenuation = 0.05; b.spot_attenuation = 2.0 if physical else 1.3
	b.light_color = white(4000.0); b.light_specular = 0.6; b.light_projector = beam_picture(); b.light_cull_mask = 0xFFFFFFFF & ~skip_layers
	b.shadow_enabled = true; b.shadow_blur = 0.8; b.light_size = 0.0
	b.shadow_bias = 0.0016; b.shadow_normal_bias = 0.6      # 6 cm at 15 m; the engine's 0.1 swallowed every shadow beyond 5 m (light/street_lamps.gd shadow_fit)
	return b

## Lies along the car, front to -Z, origin on the road between the axles.
static func patch(front: float, skip_layers: int) -> Decal:
	var d := Decal.new(); d.name = "BeamOnRoad"; d.texture_emission = road_picture(); d.modulate = white(4000.0); d.size = Vector3(PATCH.x, 1.9, PATCH.y)
	d.position = Vector3(0.0, -0.45, -(front + PATCH_FROM + PATCH.y * 0.5))     # from 1.4 m under the road to 0.5 m over it: dips, kerbs, not bonnets
	d.upper_fade = 0.01; d.lower_fade = 0.01; d.normal_fade = 0.88; d.cull_mask = 0xFFFFFFFF & ~skip_layers
	return d

## Wet asphalt is a mirror and sends nearly all of it ahead instead of back.
static func patch_energy(level: float, wet: float) -> float: return PATCH_NITS * level * (1.0 - 0.85 * smoothstep(0.05, 0.6, wet))

## The lamp of another car. age 0..1: under a half older halogen, above white LED.
static func plain(age: float, physical: bool) -> SpotLight3D:
	var b := SpotLight3D.new(); b.spot_range = 24.0; b.spot_angle = 24.0; b.spot_angle_attenuation = 1.0; b.rotation.x = deg_to_rad(-22.5)
	b.light_color = white(lerpf(3050.0, 3500.0, age * 2.0) if age < 0.5 else lerpf(4300.0, 5400.0, age * 2.0 - 1.0)); b.light_specular = 0.3; b.shadow_enabled = false
	b.spot_attenuation = 2.0 if physical else 1.3; b.light_energy = 1.0 if physical else 6.0
	if physical: b.light_intensity_lumens = 14000.0 * PI
	return b

## sRGB colour of light of this temperature, brightest channel 1.
static func white(k: float) -> Color:
	var x := (-0.2661239e9 / k - 0.2343589e6) / (k * k) + 877.6956 / k + 0.179910 if k < 4000.0 else (-4.6070e9 / k + 2.9678e6) / (k * k) + 99.11 / k + 0.244063
	var y := ((-0.9549476 * x - 1.37418593) * x + 2.09137015) * x - 0.16748867 if k < 4000.0 else (-3.0 * x + 2.87) * x - 0.275
	var v := Vector3(x / y, 1.0, (1.0 - x - y) / y); var c := Vector3(Vector3(3.2406, -1.5372, -0.4986).dot(v), Vector3(-0.9689, 1.8758, 0.0415).dot(v), Vector3(0.0557, -0.2040, 1.0570).dot(v))
	c /= maxf(c.x, maxf(c.y, c.z)); return Color(maxf(c.x, 0.0), maxf(c.y, 0.0), maxf(c.z, 0.0)).linear_to_srgb()
