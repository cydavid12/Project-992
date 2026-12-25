class_name Places extends RefCounted
## The ten places in clock order (RouteSchedule.defaultOrder): 144 minutes each, slot 0 at local midnight.
const SLOT_SECONDS := 8640.0
const ORDER := ["nocturne", "norway", "iceland", "swiss-alps", "amalfi", "elysium", "miami", "dubai", "new-york", "tokyo"]
## name, latitude, longitude, standard UTC offset in hours. A world.json overrides these.
const INFO := {
	"nocturne": ["Nocturne", 41.0, -74.0, -5.0], "norway": ["Norway", 62.0, 7.0, 1.0],
	"iceland": ["Iceland", 64.0, -19.0, 0.0], "swiss-alps": ["Swiss Alps", 46.6, 8.4, 1.0],
	"amalfi": ["Amalfi Coast", 40.6, 14.6, 1.0], "elysium": ["Elysium", 38.0, 23.0, 2.0],
	"miami": ["Miami", 25.8, -80.13, -5.0], "dubai": ["Dubai", 25.2, 55.3, 4.0],
	"new-york": ["New York", 40.7, -74.0, -5.0], "tokyo": ["Tokyo", 35.7, 139.7, 9.0],
}

## Place for a second of the civil day. Places without data are skipped in favour of the next one that has it.
static func scheduled(second_of_day: float, playable: Array) -> String:
	var slot := int(second_of_day / SLOT_SECONDS) % 10
	for i in 10:
		var s: String = ORDER[(slot + i) % 10]
		if playable.is_empty() or s in playable: return s
	return ORDER[slot]

static func label(slug: String) -> String: return INFO[slug][0] if INFO.has(slug) else slug.capitalize()
