shader_type spatial;
// Wake, steam, leaves, paper. Depth test stays on so a hull covers its own spray; no shadow pass.
render_mode cull_disabled, blend_mix, depth_draw_never, diffuse_burley, shadows_disabled;
global uniform vec2 p992_wind;
uniform float pose = -1.0;
uniform float night = 0.0;
varying vec3 v_alb;
varying float v_fade;
#include "life_anim.gdshaderinc"

void vertex() {
	vec3 p = VERTEX;
	vec3 nrm = NORMAL;
	float fade = 1.0;
	life_move(p, nrm, CUSTOM1.xyz, CUSTOM2.xyz, CUSTOM0, UV.y, pose, p992_wind, fade);
	VERTEX = p;
	NORMAL = normalize(nrm + vec3(1e-6));
	v_alb = COLOR.rgb;
	v_fade = fade;
}

void fragment() {
	if (!FRONT_FACING) NORMAL = -NORMAL;
	ALBEDO = v_alb;
	ALPHA = COLOR.a * v_fade;
	ROUGHNESS = 0.62;
	SPECULAR = 0.18;
}
