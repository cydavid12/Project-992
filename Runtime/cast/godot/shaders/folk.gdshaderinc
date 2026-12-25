// People: bone matrices from a table of poses. INSTANCE_CUSTOM: row of pose A, row of pose B, share of B, person * 64 + set of colours.
// Modes: FAR (corners come from a table, everybody is one draw call), HAIR (cards with holes), THING (umbrella, phone, cup), FEET (shade under the soles), CAST (only throws a shadow, a little inside the body).
uniform sampler2DArray poses : filter_nearest, repeat_disable;
uniform sampler2D dress : filter_nearest, repeat_disable;       // per person 64 x 1: sixteen tops (a: mean of the own colour, 0 keeps it), sixteen trousers (tint), feet at rest, height
global uniform float p992_night;
global uniform float p992_wetness;

mat4 bone(int b, float row, int who) {
	int r = int(row); float f = row - float(r); b *= 3;
	mat4 m = mat4(texelFetch(poses, ivec3(b, r, who), 0), texelFetch(poses, ivec3(b + 1, r, who), 0), texelFetch(poses, ivec3(b + 2, r, who), 0), vec4(0.0));
	if (f > 0.003) m = m * (1.0 - f) + mat4(texelFetch(poses, ivec3(b, r + 1, who), 0), texelFetch(poses, ivec3(b + 1, r + 1, who), 0), texelFetch(poses, ivec3(b + 2, r + 1, who), 0), vec4(0.0)) * f;
	return m;
}
mat4 posed(int b, vec4 i, int who) {
	mat4 q = bone(b, i.x, who);
	if (i.z > 0.003) q = q * (1.0 - i.z) + bone(b, i.y, who) * i.z;
	return q;
}

#if defined(FEET)
varying flat float dark;
void vertex() {                                 // UV2.x: 0 left sole, 1 right sole, 2 the whole body
	int who = int(INSTANCE_CUSTOM.w) / 64; int k = int(UV2.x + 0.5); vec2 c = UV * 2.0 - 1.0; vec4 at = texelFetch(dress, ivec2(32 + min(k, 1), who), 0);
	mat4 m = posed(k < 2 ? int(at.w + 0.5) : 0, INSTANCE_CUSTOM, who); vec3 p; float big = length(MODEL_MATRIX[1].xyz);
	if (k < 2) {
		p = (vec4(at.xyz, 1.0) * m).xyz; vec3 f = (vec4(0.0, 0.0, -1.0, 0.0) * m).xyz; vec2 d = normalize(f.xz + vec2(0.0, 1e-4)); vec2 q = d * c.y * 0.23 + vec2(-d.y, d.x) * c.x * 0.125;
		dark = 0.80 * (1.0 - smoothstep(0.0, 0.10, p.y)); VERTEX = vec3(p.x + q.x, 0.0, p.z + q.y);
	} else { p = (vec4(0.0, 0.9, 0.0, 1.0) * m).xyz; dark = 0.34 * smoothstep(1.5, 0.5, p.y * 1.0); VERTEX = vec3(p.x + c.x * 0.52, 0.0, p.z + c.y * 0.52); }
	float far = distance(CAMERA_POSITION_WORLD, MODEL_MATRIX[3].xyz); dark *= 1.0 - smoothstep(34.0, 42.0, far); VERTEX.y += (0.010 + 0.0016 * far) / max(big, 0.2);
}
void fragment() { float r = clamp(1.0 - dot(UV - 0.5, UV - 0.5) * 4.0, 0.0, 1.0); ALBEDO = vec3(1.0 - dark * r * r * (3.0 - 2.0 * r)); }

#elif defined(THING)
varying vec4 look;
void vertex() {
	int who = int(INSTANCE_CUSTOM.w) / 64; mat4 m = posed(int(CUSTOM0.x * 255.0 + 0.5), INSTANCE_CUSTOM, who);
	VERTEX = (vec4(VERTEX, 1.0) * m).xyz; NORMAL = normalize((vec4(NORMAL, 0.0) * m).xyz + vec3(0.0, 1e-5, 0.0)); look = COLOR;
	if (look.a > 0.9) { int h = (int(INSTANCE_CUSTOM.w) * 7) % 6; look.rgb *= h < 3 ? vec3(0.016, 0.017, 0.022) : h == 3 ? vec3(0.02, 0.05, 0.12) : h == 4 ? vec3(0.22, 0.02, 0.025) : vec3(0.55, 0.52, 0.45); } else look.rgb = pow(look.rgb, vec3(2.2));
}
void fragment() {
	ALBEDO = look.rgb; ROUGHNESS = look.a > 0.9 ? mix(0.75, 0.35, p992_wetness) : 0.42; SPECULAR = 0.4;
	if (look.a > 0.9) BACKLIGHT = look.rgb * 0.5;                       // the sky shines through the cloth
	if (look.a > 0.4 && look.a < 0.6) EMISSION = vec3(0.62, 0.78, 1.0) * mix(0.10, 0.9, p992_night);
}

#else
uniform sampler2DArray sheet : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2DArray relief : filter_linear_mipmap, repeat_disable;      // normal x, y, gloss, cloth (1 top, 0.5 skin, 0 the rest; hair: cover)
#ifdef FAR
uniform sampler2D corners : filter_nearest, repeat_disable;
uniform int level = 0;
#endif
varying flat vec4 top;
varying flat vec3 legs;
varying flat float layer;
varying vec3 how;               // trousers here, open to the sky, height

void vertex() {
	int who = int(INSTANCE_CUSTOM.w) / 64; int set = int(INSTANCE_CUSTOM.w) % 64; mat4 m = mat4(0.0); float open;
#ifdef FAR
	vec4 a = texelFetch(corners, ivec2(VERTEX_ID * 2, who * 2 + level), 0); vec4 b = texelFetch(corners, ivec2(VERTEX_ID * 2 + 1, who * 2 + level), 0); int w = int(a.w + 0.5); float g = float((w >> 6) & 127) / 127.0; open = float(w & 63) / 63.0;
	VERTEX = a.xyz; UV = b.xy; vec3 n = vec3(b.zw, 1.0 - abs(b.z) - abs(b.w)); if (n.z < 0.0) n.xy = (1.0 - abs(n.yx)) * vec2(n.x < 0.0 ? -1.0 : 1.0, n.y < 0.0 ? -1.0 : 1.0); NORMAL = normalize(n);
	m = posed((w >> 18) & 31, INSTANCE_CUSTOM, who) * g; if (g < 0.98) m += posed((w >> 13) & 31, INSTANCE_CUSTOM, who) * (1.0 - g);
#else
	for (int i = 0; i < 4; i++) { float w = CUSTOM1[i]; if (w > 0.004) m += posed(int(CUSTOM0[i] * 255.0 + 0.5), INSTANCE_CUSTOM, who) * w; }
	open = COLOR.r;
#endif
	float tall = texelFetch(dress, ivec2(34, who), 0).x; float h = VERTEX.y / tall;
	how = vec3(smoothstep(0.055, 0.075, h) * (1.0 - smoothstep(0.50, 0.53, h)) * (1.0 - smoothstep(0.17, 0.19, abs(VERTEX.x) / tall)), open, h);
	VERTEX = (vec4(VERTEX, 1.0) * m).xyz; NORMAL = normalize((vec4(NORMAL, 0.0) * m).xyz + vec3(0.0, 1e-5, 0.0));
#ifdef CAST
	VERTEX -= NORMAL * 0.012;
#endif
	top = texelFetch(dress, ivec2(set, who), 0); legs = texelFetch(dress, ivec2(16 + set, who), 0).rgb; layer = float(who);
}

#ifndef CAST
void fragment() {
	vec3 at = vec3(UV, layer); vec3 c = texture(sheet, at).rgb; vec4 r = texture(relief, at);
#ifdef HAIR
	ALPHA = r.a; ALPHA_SCISSOR_THRESHOLD = 0.42; ALPHA_HASH_SCALE = 1.0; ALBEDO = c; ROUGHNESS = 0.55; SPECULAR = 0.35; AO = how.y; BACKLIGHT = c * 0.6;
#else
	float cloth = clamp((r.a - 0.62) * 4.0, 0.0, 1.0); float skin = clamp(1.0 - abs(r.a - 0.5) * 6.0, 0.0, 1.0);
	if (top.a > 0.0) { float l = dot(c, vec3(0.2126, 0.7152, 0.0722)) / top.a; c = mix(c, top.rgb * min(l, 1.0 + (l - 1.0) * 0.55), cloth); }
	c *= mix(vec3(1.0), legs, how.x * (1.0 - skin) * (1.0 - cloth));
#ifndef FAR
	vec2 e = (r.xy * 2.0 - 1.0) * 1.15;                                                 // frame of the sheet from the picture itself: no tangents to carry through four bones
	vec3 px = dFdx(VERTEX); vec3 py = dFdy(VERTEX); vec2 ux = dFdx(UV); vec2 uy = dFdy(UV); vec3 a = cross(py, NORMAL); vec3 b = cross(NORMAL, px); vec3 t = a * ux.x + b * uy.x; vec3 s = a * ux.y + b * uy.y; float k = max(dot(t, t), dot(s, s));
	if (k > 1e-18) NORMAL = normalize(NORMAL * (FRONT_FACING ? 1.0 : 1.0) + (t * e.x + s * e.y) * inversesqrt(k));
#endif
	float wet = p992_wetness * clamp(how.z * 0.9, 0.0, 1.0) * (1.0 - skin * 0.7);
	ALBEDO = c * (1.0 - 0.35 * wet); ROUGHNESS = clamp(mix(0.92 - r.b * 0.9, 0.60 - r.b * 0.55, skin) * (1.0 - 0.35 * wet), 0.22, 1.0); SPECULAR = mix(0.28, 0.42, skin);
	BACKLIGHT = mix(c * 0.06, vec3(0.20, 0.055, 0.03) * (0.4 + c.r), skin);             // light that wanders under the skin: a warm edge where the shade begins
	AO = mix(0.35, 1.0, how.y); AO_LIGHT_AFFECT = 0.3;
#endif
}
#endif
#endif
