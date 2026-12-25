shader_type spatial;
render_mode diffuse_burley;
#include "road.gdshaderinc"
void vertex() { ROAD_VERTEX }
void fragment() {
	Road R = road_surface(UV, UV2, COLOR.b, 0., vec3(1.), 0., length(VERTEX), vec4(0.), normalize((INV_VIEW_MATRIX * vec4(VIEW, 0.)).xyz));
	weather(R.alb, R.rough, R.spec, R.n, R.ao, R.h, R.low, R.porous, wpos.xz, p992_time, R.cleared);
	ALBEDO = R.alb; ROUGHNESS = clamp(R.rough, .04, 1.); SPECULAR = R.spec; AO = R.ao; AO_LIGHT_AFFECT = .35;
	vec3 wn = normalize(vec3(R.n.x, 1.6, -R.n.y)); vec3 gn = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.)).xyz);
	wn = normalize(gn + vec3(wn.x, 0., wn.z)); NORMAL = normalize((VIEW_MATRIX * vec4(wn, 0.)).xyz);
}
