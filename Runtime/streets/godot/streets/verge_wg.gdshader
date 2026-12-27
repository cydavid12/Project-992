shader_type spatial;
render_mode diffuse_burley, cull_disabled;
// Edge of the turf beside kerbs and slabs (wg_ground.py, verges). Strip: UV.x = 0, UV.y 0 at the stone .. 1 where it dips under the lawn. Blades: UV.x = 1, UV.y up the blade, COLOR.rgb = way from the root to this corner (metres / 0.4 + 0.5), COLOR.a = own shade.
// No texture. A blade too thin to be drawn draws back into its root: nothing flickers far away and the triangle costs nothing.
#include "surface.gdshaderinc"
uniform vec3 fresh : source_color = vec3(0.31, 0.355, 0.225);
uniform vec3 dry : source_color = vec3(0.47, 0.42, 0.28);
uniform vec3 soil : source_color = vec3(0.34, 0.28, 0.21);
uniform float reach = 26.0;                      // metres to the camera at which the blades are gone
varying vec3 wpos; varying float shade;
void vertex() {
	wpos = WORLD_POS; shade = COLOR.a;
	if (UV.x > .5) {
		float d = length((MODELVIEW_MATRIX * vec4(VERTEX, 1.)).xyz), k = 1. - smoothstep(reach * .55, reach, d); vec3 o = UV.y > .5 ? (COLOR.rgb - .5) * .4 : vec3(0.);
		VERTEX += vec3(o.x, o.z, -o.y) * (k - 1.);
	}
}
void fragment() {
	vec2 p = wpos.xz; float big = vnoise(p * .45), mid = vnoise(p * 3.1), d = length(VERTEX), fine = d < 22. ? vnoise(p * vec2(47., 53.)) : .5;
	float old = clamp(.75 * big + .5 * mid - .32 + .35 * (1. - UV.y) + (UV.x > .5 ? .5 * shade - .2 : 0.), 0., 1.);
	vec3 c = mix(fresh, dry, smoothstep(.35, .85, old)); float r = .9;
	if (UV.x < .5) { c = mix(c, soil, smoothstep(.42, .05, UV.y + .35 * (mid - .5) + .25 * (fine - .5))); c *= .62 + .55 * fine; c *= mix(.72, 1., smoothstep(0., .25, UV.y)); }
	else c *= (.55 + .55 * smoothstep(.15, 1., UV.y)) * (.75 + .5 * shade);
	float w = WET; c *= 1. - .35 * w; r = mix(r, .55, w);
	ALBEDO = c; ROUGHNESS = r; SPECULAR = .25; BACKLIGHT = UV.x > .5 ? c * .5 : vec3(0.);
}
