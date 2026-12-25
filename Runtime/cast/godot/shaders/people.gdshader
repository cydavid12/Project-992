shader_type spatial;
// People drawn with MultiMesh: bone matrices come from a table of poses. INSTANCE_CUSTOM: row of pose A, row of pose B, share of B, person * 64 + colours.
render_mode cull_back, diffuse_burley;
uniform sampler2DArray poses : filter_nearest, repeat_disable;
uniform sampler2D palette : filter_nearest, repeat_disable;
uniform float colours = 16.0;
global uniform float p992_night;
global uniform float p992_wetness;
global uniform vec3 p992_origin;
#include "neon_light.gdshaderinc"
varying flat vec4 look;          // colour, roughness
varying flat float slot;
varying vec3 tint;
varying vec3 rest;

mat4 bone(int b, float row, int who) {
	int r = int(row); float f = row - float(r); b *= 3;
	mat4 m = mat4(texelFetch(poses, ivec3(b, r, who), 0), texelFetch(poses, ivec3(b + 1, r, who), 0), texelFetch(poses, ivec3(b + 2, r, who), 0), vec4(0.0));
	if (f > 0.003) m = m * (1.0 - f) + mat4(texelFetch(poses, ivec3(b, r + 1, who), 0), texelFetch(poses, ivec3(b + 1, r + 1, who), 0), texelFetch(poses, ivec3(b + 2, r + 1, who), 0), vec4(0.0)) * f;
	return m;
}

void vertex() {
	int who = int(INSTANCE_CUSTOM.w) / 64; int set = int(INSTANCE_CUSTOM.w) % 64;
	mat4 m = mat4(0.0);
	for (int i = 0; i < 4; i++) {
		float w = CUSTOM1[i];
		if (w < 0.004) continue;
		int b = int(CUSTOM0[i] * 255.0 + 0.5);
		mat4 q = bone(b, INSTANCE_CUSTOM.x, who);
		if (INSTANCE_CUSTOM.z > 0.003) q = q * (1.0 - INSTANCE_CUSTOM.z) + bone(b, INSTANCE_CUSTOM.y, who) * INSTANCE_CUSTOM.z;
		m += q * w;
	}
	rest = VERTEX;
	VERTEX = (vec4(VERTEX, 1.0) * m).xyz;
	NORMAL = normalize((vec4(NORMAL, 0.0) * m).xyz + vec3(0.0, 1e-5, 0.0));
	slot = floor(COLOR.a * 255.0 / 8.0);
	look = texelFetch(palette, ivec2(int(slot), who * int(colours) + set), 0);
	tint = COLOR.rgb * 1.3;
}

void fragment() {
	vec3 c = look.rgb * tint; float r = look.a;
	bool cloth = slot > 1.5 && slot < 4.5 || slot > 6.5 && slot < 7.5;
	float near = clamp(1.0 - length(VERTEX) / 14.0, 0.0, 1.0);
	if (cloth && near > 0.0) {                      // weave and soft creases, only where a texel can still show them
		float w = sin(rest.y * 900.0) * sin((rest.x + rest.z) * 900.0);
		c *= 1.0 + 0.10 * w * near;
	}
	float wet = p992_wetness * clamp(NORMAL.y * 0.5 + 0.6, 0.0, 1.0) * (slot < 0.5 ? 0.3 : 1.0);
	ALBEDO = c * (1.0 - 0.38 * wet * float(cloth)); ROUGHNESS = mix(r, r * 0.6, wet);
	SPECULAR = cloth ? 0.22 : 0.42;
	if (slot < 0.5) { ALBEDO *= vec3(1.03, 1.0, 0.98); }
	if (slot > 14.5 && slot < 15.5) EMISSION = vec3(0.62, 0.78, 1.0) * mix(0.25, 1.2, p992_night);
	if (p992_neon_at.w > 0.004) { vec3 at = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz; EMISSION += p992_neon_body(at + p992_origin, normalize(mat3(INV_VIEW_MATRIX) * NORMAL), normalize(at - CAMERA_POSITION_WORLD), ALBEDO, 0.0); }      // colour of signs and lit fronts
}
