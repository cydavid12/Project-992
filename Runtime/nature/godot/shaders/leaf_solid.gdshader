shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;
// Outside a change of level: solid blades have no discard at all, leaf cards only their cut-out.
#define N_SOLID
#include "nature.gdshaderinc"
#include "leaf_body.gdshaderinc"
