class_name P992Headlamp
extends RefCounted
## Low beam of a modern LED lamp as a projector picture plus a peak in candela. Pattern after the ECE low beam: sharp cut-off just under the
## horizon, lifted towards the kerb, hot spot straight ahead, broad soft foreground. So the car ahead gets little and the near road is lit.
const PEAK := 21000.0     # candela per lamp in the hot spot
const HALF := 38.0        # degrees, half angle of the cone the picture covers
static var _tex: ImageTexture

static func candela(h: float, v: float) -> float:   # degrees right and up of straight ahead, as a share of the peak
	var cut := -0.57 + clampf(h * 0.27, 0.0, 1.6)     # right-hand traffic: the line climbs to the kerb side
	var under := smoothstep(cut + 0.28, cut - 0.28, v)
	var hot := exp(-pow(h / 7.5, 2.0) - pow((v + 1.5) / 2.0, 2.0))
	var wide := 0.42 * exp(-pow(h / 17.0, 2.0) - pow((v + 3.2) / 4.0, 2.0))
	var near := 0.085 * exp(-pow(h / 25.0, 2.0)) * smoothstep(-31.0, -20.0, v) * smoothstep(0.0, -5.0, v)
	return maxf(under * minf(hot + wide + near, 1.0), 0.011 * exp(-pow(h / 26.0, 2.0) - pow(v / 7.0, 2.0)))   # stray light above the line

static func texture() -> ImageTexture:
	if _tex: return _tex
	var n := 384
	var im := Image.create(n, n, true, Image.FORMAT_RGB8)
	var t := tan(deg_to_rad(HALF))
	for y in n:
		for x in n:
			var c := candela(rad_to_deg(atan(((x + 0.5) / n * 2.0 - 1.0) * t)), rad_to_deg(atan((1.0 - (y + 0.5) / n * 2.0) * t)))
			im.set_pixel(x, y, Color(c, c, c).linear_to_srgb())
	im.generate_mipmaps()
	_tex = ImageTexture.create_from_image(im)
	return _tex

static func fit(l: SpotLight3D) -> void:
	l.light_projector = texture()
	l.spot_angle = HALF; l.spot_angle_attenuation = 0.05; l.spot_attenuation = 2.0; l.spot_range = 130.0
	l.shadow_enabled = true          # the projector needs it
	l.light_color = Color(0.95, 0.97, 1.0); l.light_specular = 1.0; l.light_size = 0.03
	l.rotation.x = 0.0               # the cut-off is in the picture
