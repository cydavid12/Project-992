extends RefCounted
## Why things flashed as they appeared: the engine hears nothing of the place of a hidden node, and takes a new one for something that stood at the origin of the world. In the first picture in which it is seen it seems to have
## come all that way, hundreds of metres in one picture, so motion blur and upscaler tore it across the street once: plants at a change of level, tiles, cars, people. (Engine 4.8: VisualInstance3D::_notification,
## GeometryInstanceForwardClustered::set_transform.) instance_teleport says: this has no past. Nothing else changes, and it costs one call for each thing that appears.
## Measured with tests/first_sight.gd and nature/tools/flash.gd (Runtime/nature/FLASH.md, 8).
static func watch(tree: SceneTree) -> void:
	if not tree.node_added.is_connected(_came): tree.node_added.connect(_came)

static func leave(tree: SceneTree) -> void:
	if tree.node_added.is_connected(_came): tree.node_added.disconnect(_came)

static func _came(n: Node) -> void:
	if not n is GeometryInstance3D: return
	RenderingServer.instance_teleport((n as GeometryInstance3D).get_instance())
	if not n.has_meta(&"p992_sight"): n.set_meta(&"p992_sight", true); (n as GeometryInstance3D).visibility_changed.connect(_shown.bind(n))

static func _shown(n: GeometryInstance3D) -> void:
	if n.is_visible_in_tree(): RenderingServer.instance_teleport(n.get_instance())
