// Painted metal, wood, plastic, chrome, roofing: COLOR is the colour; roughness and metal per material, UV2.x under 1 overrides roughness.
shader_type spatial;
#include "res://shaders/wet.gdshaderinc"
global uniform float p992_night;
uniform sampler2D noise_t : filter_linear_mipmap, repeat_enable;
uniform float rough = 0.5; uniform float metal = 0.0; uniform float dirt = 0.35;
instance uniform vec4 flood : instance_index(0) = vec4(0.0);
instance uniform vec4 flood_geo : instance_index(1) = vec4(3.6, 3.2, 5.0, 0.0);
instance uniform vec4 cover : instance_index(2) = vec4(0.0);          // porch roof height, porch depth, its two ends along the front: what lies under it gets less sky
float cover_ao(vec3 p, vec4 cv) {
	if (cv.x <= 0.0) return 1.0;
	float inx = smoothstep(cv.z - 0.3, cv.z + 0.3, p.x) * smoothstep(cv.w + 0.3, cv.w - 0.3, p.x);
	float porch = smoothstep(cv.x + 0.05, cv.x - 0.25, p.y) * smoothstep(cv.y + 0.6, cv.y - 2.0, p.z) * step(-0.3, p.z) * inx;
	float awn = smoothstep(cv.x - 0.7, cv.x - 1.1, p.y) * smoothstep(cv.y + 3.0, cv.y + 1.5, p.z) * step(cv.y, p.z) * inx * 0.35;
	return 1.0 - 0.8 * porch - awn;
}
varying vec3 lp; varying vec3 ln;
void vertex() { lp = VERTEX; ln = NORMAL; }
void fragment() {
	float n = texture(noise_t, lp.xy * 0.9 + lp.zz * 0.7).r; float n2 = texture(noise_t, lp.xz * 0.23 + lp.yy * 0.31).g;
	vec3 c = COLOR.rgb * (1.0 - dirt * 0.5 * smoothstep(0.4, 0.75, n2)) * (0.94 + 0.12 * n);
	c = mix(c, c * vec3(0.5, 0.47, 0.4), dirt * smoothstep(0.4, 0.95, ln.y) * 0.7);
	float r = clamp((UV2.x < 1.0 ? UV2.x : rough) + (n - 0.5) * 0.2, 0.04, 1.0), sp = 0.5, dry_in = cover_ao(lp, cover); if (metal < 0.5) wet_wall(c, r, sp, (INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz, lp.x + lp.z, 0.4, 9.0, mix(1.35, 2.1, rough * rough), clamp(dry_in * 1.25 - 0.25, 0.0, 1.0));
	ALBEDO = c; AO = dry_in; AO_LIGHT_AFFECT = 0.3; ROUGHNESS = r; SPECULAR = sp; METALLIC = metal;
	float low = smoothstep(flood_geo.x - 0.9, flood_geo.x + 0.1, lp.y);      // above the porch: the flood colour; below: warm cafe light
	EMISSION = c * mix(vec3(1.0, 0.74, 0.46) * 0.55 * step(0.01, flood.a), flood.rgb * flood.a, low) * p992_night * 3.0;
}
