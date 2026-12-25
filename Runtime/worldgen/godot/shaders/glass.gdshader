#include common
render_mode blend_mix, depth_draw_never, cull_disabled;
void fragment() { ALBEDO = COLOR.rgb * 0.25; ALPHA = 0.28; ROUGHNESS = 0.05; SPECULAR = 0.6; if (!FRONT_FACING) NORMAL = -NORMAL; }
