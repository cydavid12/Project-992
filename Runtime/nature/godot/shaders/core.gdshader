shader_type spatial;
render_mode cull_back, diffuse_burley, specular_schlick_ggx;
// The closed inside of a crown while its level changes
#define N_CORE
#include "nature.gdshaderinc"
#include "leaf_body.gdshaderinc"
