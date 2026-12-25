class_name SkyRig extends "res://light/app_rig.gd"
## Sky, sun, exposure and picture belong to Runtime/light; tools/plug_in.sh puts them in place.

func _init() -> void:
	super()
	lamps.free(); lamps = preload("res://core/lamp_shadows.gd").new()

## Picture value of a white thing in open shade now, for unlit rain and snow.
func grey_card() -> Color:
	var v: Vector3 = sky_klux * kcd_to_picture() / PI
	return Color(v.x, v.y, v.z)
