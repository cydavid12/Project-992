shader_type spatial;
// Hemi-octahedral impostor for cache/scans/out/<id>/imp_albedo + imp_normal (8 x 8 views). Use on a QuadMesh of size 1 x 1 whose node sits at the asset's
// pivot with the asset's scale and rotation. Set radius and centre from imp.json. Blends the four nearest views.
render_mode cull_disabled, depth_draw_opaque, diffuse_burley, specular_schlick_ggx;
uniform sampler2D imp_albedo : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D imp_normal : filter_linear_mipmap, repeat_disable;
uniform float radius = 1.0;
uniform vec3 centre = vec3(0.0);
uniform float grid = 8.0;
uniform float roughness = 0.8;
varying flat vec4 cells;
varying flat vec4 weights;
varying vec2 u0; varying vec2 u1; varying vec2 u2; varying vec2 u3;

// the baker works z-up: baker (x, y, z) = object (x, -z, y)
vec3 to_bake(vec3 v) { return vec3(v.x, -v.z, v.y); }
vec3 cell_dir(vec2 c) {
	vec2 e = c / (grid - 1.0) * 2.0 - 1.0;
	vec2 a = vec2(e.x + e.y, e.x - e.y) * 0.5;
	return normalize(vec3(a, 1.0 - abs(a.x) - abs(a.y)));
}
vec2 project_cell(vec3 p, vec2 c) {
	vec3 d = cell_dir(c);
	vec3 up = d.z < 0.999 ? vec3(0.0, 0.0, 1.0) : vec3(0.0, 1.0, 0.0);
	vec3 r = normalize(cross(up, d));
	return vec2(dot(p, r), dot(p, cross(d, r))) * 0.5 + 0.5;
}
void vertex() {
	vec3 cam = (inverse(MODEL_MATRIX) * vec4(CAMERA_POSITION_WORLD, 1.0)).xyz - centre;
	vec3 d = normalize(cam);
	vec3 b = to_bake(d); b.z = max(b.z, 0.001);
	vec2 h = b.xy / (abs(b.x) + abs(b.y) + b.z);
	vec2 g = clamp(vec2(h.x + h.y, h.x - h.y) * 0.5 + 0.5, 0.0, 1.0) * (grid - 1.0);
	vec2 c = min(floor(g), grid - 2.0), f = g - c;
	cells = vec4(c, c + 1.0);
	weights = vec4((1.0 - f.x) * (1.0 - f.y), f.x * (1.0 - f.y), (1.0 - f.x) * f.y, f.x * f.y);
	vec3 up = abs(d.y) < 0.99 ? vec3(0.0, 1.0, 0.0) : vec3(0.0, 0.0, -1.0);
	vec3 r = normalize(cross(up, d)), u = cross(d, r);
	vec3 q = r * VERTEX.x * 2.0 + u * VERTEX.y * 2.0;
	vec3 p = to_bake(q);
	u0 = project_cell(p, cells.xy); u1 = project_cell(p, cells.zy); u2 = project_cell(p, cells.xw); u3 = project_cell(p, cells.zw);
	VERTEX = centre + q * radius;
	NORMAL = d;
}
vec4 view(sampler2D t, vec2 c, vec2 u, vec2 dx, vec2 dy) {
	u = clamp(u, 0.004, 0.996);
	return textureGrad(t, vec2(c.x + u.x, grid - 1.0 - c.y + 1.0 - u.y) / grid, dx, dy);
}
void fragment() {
	vec2 dx = dFdx(u0) / grid, dy = dFdy(u0) / grid;
	vec4 a = view(imp_albedo, cells.xy, u0, dx, dy) * weights.x + view(imp_albedo, cells.zy, u1, dx, dy) * weights.y + view(imp_albedo, cells.xw, u2, dx, dy) * weights.z + view(imp_albedo, cells.zw, u3, dx, dy) * weights.w;
	vec4 n = view(imp_normal, cells.xy, u0, dx, dy) * weights.x + view(imp_normal, cells.zy, u1, dx, dy) * weights.y + view(imp_normal, cells.xw, u2, dx, dy) * weights.z + view(imp_normal, cells.zw, u3, dx, dy) * weights.w;
	if (a.a < 0.5) discard;
	vec3 b = n.rgb * 2.0 - 1.0;
	ALBEDO = a.rgb;
	NORMAL = normalize((VIEW_MATRIX * MODEL_MATRIX * vec4(b.x, b.z, -b.y, 0.0)).xyz);
	ROUGHNESS = roughness;
}
