shader_type spatial;
render_mode cull_disabled, diffuse_burley;
// Cells that lie wholly inside their level: no discard.
#define N_SOLID
#include "nature.gdshaderinc"
#include "cover_body.gdshaderinc"
