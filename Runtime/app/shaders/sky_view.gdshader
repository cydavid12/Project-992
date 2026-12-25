shader_type canvas_item;
render_mode unshaded, blend_disabled;
// Sky-view table: x = azimuth away from the sun (0..180 degrees), y = height, denser at the horizon. Redrawn only when the sun has moved.
#include "atmosphere.gdshaderinc"
uniform float sun_height = 0.5; // radians
uniform float haze = 1.0;
void fragment() {
	float az = UV.x * A_PI; float v = 1.0 - 2.0 * UV.y; float el = sign(v) * v * v * A_PI * 0.5;
	COLOR = vec4(sky_radiance(vec3(cos(az) * cos(el), sin(el), sin(az) * cos(el)), vec3(cos(sun_height), sin(sun_height), 0.0), haze), 1.0);
}
