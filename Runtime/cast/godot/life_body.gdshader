shader_type spatial;
// No textures: mottling is a slow sine so it does not break into pixels. Kinds live in UV.x.
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;
global uniform vec2 p992_wind;
uniform float pose = -1.0;
uniform float night = 0.0;
varying vec3 v_alb;
varying float v_rough;
varying float v_kind;
varying float v_anim;
varying vec3 v_lp;
#include "life_anim.gdshaderinc"

void vertex() {
	vec3 p = VERTEX;
	vec3 nrm = NORMAL;
	float fade = 1.0;
	life_move(p, nrm, CUSTOM1.xyz, CUSTOM2.xyz, CUSTOM0, UV.y, pose, p992_wind, fade);
	VERTEX = p;
	NORMAL = normalize(nrm + vec3(1e-6));
	v_alb = COLOR.rgb;
	v_rough = COLOR.a;
	v_kind = UV.x;
	v_anim = CUSTOM0.w;
	v_lp = p;
}

void fragment() {
	if (!FRONT_FACING) NORMAL = -NORMAL;
	float k = v_kind;
	vec3 c = v_alb;
	float g = sin(v_lp.x * 5.5 + v_lp.z * 3.7) * sin(v_lp.y * 4.4 + v_lp.x * 2.2);
	METALLIC = 0.0;
	if (k < 0.5) {
		c *= 1.0 + 0.05 * g;
		ROUGHNESS = clamp(v_rough + g * 0.03, 0.38, 0.86);
		SPECULAR = 0.22;
	} else if (k < 1.5) {
		// Wet back: the vertex colour is already dark on the dorsum; the rim is the water sheen.
		float fres = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.2);
		ROUGHNESS = clamp(v_rough, 0.04, 0.32);
		SPECULAR = mix(0.45, 0.72, fres);
		// Physical units: a wet rim is a few tens of nits, not a lamp.
		EMISSION = vec3(0.62, 0.78, 0.88) * fres * 40.0;
	} else if (k < 2.5) {
		c *= 1.0 + 0.04 * g;
		ROUGHNESS = clamp(v_rough * (0.88 + 0.16 * g), 0.14, 0.94);
		SPECULAR = mix(0.5, 0.26, ROUGHNESS);
	} else if (k < 3.5) {
		c *= vec3(0.55, 0.64, 0.68);
		ROUGHNESS = 0.045;
		SPECULAR = 0.74;
		METALLIC = 0.08;
	} else if (k < 4.5) {
		c *= 1.0 + 0.04 * g;
		ROUGHNESS = clamp(v_rough, 0.55, 0.9);
		SPECULAR = 0.16;
	} else if (k < 5.5) {
		c *= 0.94 + 0.06 * g;
		ROUGHNESS = 0.92;
		SPECULAR = 0.1;
	} else if (k < 6.5) {
		// Nits. Shared by landing lights, the police bar and the bolt, so daylight still shows them.
		EMISSION = c * (7000.0 + 9000.0 * night);
		ROUGHNESS = 0.25;
		SPECULAR = 0.45;
	} else {
		EMISSION = c * (6.0 + 380.0 * night);
		c *= 0.3 + 0.7 * night;
		ROUGHNESS = 0.2;
		SPECULAR = 0.4;
	}
	ALBEDO = c;
	if (v_anim > 8.5) EMISSION += vec3(0.9, 0.82, 0.6) * (40.0 + 900.0 * night);
}
