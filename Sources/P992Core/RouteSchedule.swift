import Foundation

/// Proleptic Gregorian date without a time zone.
public struct CivilDate: Hashable, Codable, Sendable, Comparable {
    public let year: Int
    public let month: Int
    public let day: Int

    public init(year: Int, month: Int, day: Int) {
        self.year = year; self.month = month; self.day = day
    }

    /// Days since 1970-01-01 (Hinnant's civil calendar algorithm).
    public init(dayNumber: Int) {
        let z = dayNumber + 719_468
        let era = (z >= 0 ? z : z - 146_096) / 146_097
        let doe = z - era * 146_097
        let yoe = (doe - doe / 1460 + doe / 36_524 - doe / 146_096) / 365
        let doy = doe - (365 * yoe + yoe / 4 - yoe / 100)
        let mp = (5 * doy + 2) / 153
        let d = doy - (153 * mp + 2) / 5 + 1
        let m = mp < 10 ? mp + 3 : mp - 9
        self.init(year: yoe + era * 400 + (m <= 2 ? 1 : 0), month: m, day: d)
    }

    public var dayNumber: Int {
        let y = month <= 2 ? year - 1 : year
        let era = (y >= 0 ? y : y - 399) / 400
        let yoe = y - era * 400
        let doy = (153 * (month > 2 ? month - 3 : month + 9) + 2) / 5 + day - 1
        let doe = yoe * 365 + yoe / 4 - yoe / 100 + doy
        return era * 146_097 + doe - 719_468
    }

    /// 1 for January 1st.
    public var dayOfYear: Int { dayNumber - CivilDate(year: year, month: 1, day: 1).dayNumber + 1 }

    /// 1 = Sunday ... 7 = Saturday, matching `Calendar`.
    public var weekday: Int {
        let r = (dayNumber + 4) % 7
        return (r < 0 ? r + 7 : r) + 1
    }

    public static func < (a: CivilDate, b: CivilDate) -> Bool { a.dayNumber < b.dayNumber }
}

public enum TransitionKind: String, Codable, Sendable {
    /// Ordinary end of a 144-minute slot.
    case scheduled
    /// A daylight-saving or zone-offset change moves civil time into another slot.
    case clockChange
}

public struct TunnelState: Hashable, Sendable {
    public enum Phase: String, Sendable {
        case open
        /// On the way in, light and acoustics still belong to the outgoing location.
        case entering
        /// Shared dark section around the cut between the two halves.
        case dark
        /// Past the dark section, architecture belongs to the incoming location.
        case emerging
    }
    public let phase: Phase
    /// 0 at the start of the departure, approaching 1 at the boundary. 0 while open.
    public let progress: Double
    /// Seconds until the next skyline appears. 0 while open.
    public let secondsRemaining: Double
}

public struct SchedulePosition: Hashable, Sendable {
    /// The instant this describes.
    public let date: Date
    /// 0...9
    public let slot: Int
    /// The place the clock names, even when it cannot be played.
    public let scheduledLocationID: String
    /// The place to show. Differs from `scheduledLocationID` only when that one has no playable media and is skipped.
    public let locationID: String
    /// Equal to `locationID` when no change is ahead because only one place is playable.
    public let nextLocationID: String
    public let civilDate: CivilDate
    /// Local civil seconds since midnight, 0..<86400.
    public let secondOfDay: Double
    public let secondsIntoSlot: Double
    /// Real seconds until `locationID` changes, including any clock change on the way. Infinite when it never does.
    public let secondsUntilTransition: Double
    /// `Date.distantFuture` when no change is ahead.
    public let transitionDate: Date
    public let transitionKind: TransitionKind
    public let tunnel: TunnelState
    /// Seconds the zone currently adds for daylight saving.
    public let daylightSavingOffset: Double
    /// The zone this was worked out in, so later instants of the same visit can be dated without a second clock.
    public let timeZone: TimeZone
    /// The last instant at or before `date` at which the clock's slot changed, a clock change included.
    public let slotStartDate: Date
    public var isSubstitute: Bool { locationID != scheduledLocationID }
}

/// Maps the Mac's civil clock to the fixed order of ten places. Every call starts from the clock; nothing accumulates.
public struct RouteSchedule: Hashable, Sendable {
    public static let slotMinutes = 144
    public static let slotSeconds = 8640.0
    public static let slotCount = 10
    /// Length of a departure clip and of an arrival clip. Everything about a change of place follows from this number.
    public static let tunnelHalfSeconds = 12.0
    /// Open road at the outer end of each half: before the portal of a departure, after the mouth of an arrival.
    public static let openRoadSeconds = 6.0
    /// Whole change of place: departure, then arrival.
    public static let tunnelSeconds = 2 * tunnelHalfSeconds
    /// Second of a loop on which the arrival joins it, because loops are counted from the start of the departure.
    /// 24 s is frame 720 at 30 fps. Shorter loops wrap round.
    public static let arrivalJoinSeconds = tunnelSeconds
    /// Length of the slow blend between two chapters that do not join.
    public static let dissolveSeconds = 2.0
    public static let darkZoneHalfWidth = 1.0

    /// Location IDs indexed by slot.
    public let order: [String]

    public static let defaultOrder = ["nocturne", "norway", "iceland", "swiss-alps", "amalfi", "elysium",
                                      "miami", "dubai", "new-york", "tokyo"]

    /// - Parameter order: exactly ten location IDs, slot zero first.
    public init(order: [String] = RouteSchedule.defaultOrder) {
        precondition(order.count == RouteSchedule.slotCount, "the route has ten slots")
        self.order = order
    }

    public init(catalog: Catalog) {
        self.init(order: catalog.locations.sorted { $0.startMinute < $1.startMinute }.map(\.id))
    }

    /// Slot for a civil time. Boundaries belong to the slot that starts there.
    public static func slot(hour: Int, minute: Int) -> Int { (hour * 60 + minute) / slotMinutes }

    public func locationID(slot: Int) -> String {
        let r = slot % Self.slotCount
        return order[r < 0 ? r + Self.slotCount : r]
    }

    public func slot(of locationID: String) -> Int? { order.firstIndex(of: locationID) }

    /// - Parameter playable: places that have media. An unplayable place is skipped in favour of the next playable one in
    ///   route order, under that place's own name. Nil or empty means the plain schedule.
    public func position(at date: Date, timeZone: TimeZone, playable: Set<String>? = nil) -> SchedulePosition {
        let civil = Self.civil(date, timeZone)
        let slot = Self.slot(ofSecond: civil.second)
        let shown = shownLocation(slot: slot, playable: playable)

        var transition = nextTransition(from: date, timeZone: timeZone)
        var next = shownLocation(slot: transition.slot, playable: playable)
        // Skipped places merge neighbouring slots, so look past boundaries where the picture stays the same.
        var hops = 0
        while next == shown, hops < 2 * Self.slotCount {
            transition = nextTransition(from: transition.date, timeZone: timeZone)
            next = shownLocation(slot: transition.slot, playable: playable)
            hops += 1
        }
        let changes = next != shown
        let until = changes ? max(0, transition.date.timeIntervalSince(date)) : .infinity
        return SchedulePosition(
            date: date,
            slot: slot,
            scheduledLocationID: locationID(slot: slot),
            locationID: shown,
            nextLocationID: next,
            civilDate: civil.date,
            secondOfDay: civil.second,
            secondsIntoSlot: civil.second - Double(slot) * Self.slotSeconds,
            secondsUntilTransition: until,
            transitionDate: changes ? transition.date : .distantFuture,
            transitionKind: transition.kind,
            tunnel: Self.tunnel(secondsUntilTransition: until),
            daylightSavingOffset: timeZone.daylightSavingTimeOffset(for: date),
            timeZone: timeZone,
            slotStartDate: slotStart(before: date, timeZone: timeZone, into: civil.second - Double(slot) * Self.slotSeconds)
        )
    }

    private func slotStart(before date: Date, timeZone: TimeZone, into: Double) -> Date {
        // Two hours before the civil start of the slot is before its real start, whatever the clock did in between.
        var probe = date.addingTimeInterval(-into - 7200), found = probe
        for _ in 0..<6 {
            let next = nextTransition(from: probe, timeZone: timeZone).date
            if next > date { break }
            found = next; probe = next
        }
        return found
    }

    /// When the place on screen came up. Earlier than `slotStartDate` when it also fills the slots of places without media.
    public func visitStart(of position: SchedulePosition, playable: Set<String>? = nil) -> Date {
        var start = position.slotStartDate
        for _ in 0..<2 * Self.slotCount {
            let before = start.addingTimeInterval(-1)
            let slot = Self.slot(ofSecond: Self.civil(before, position.timeZone).second)
            guard shownLocation(slot: slot, playable: playable) == position.locationID else { break }
            start = slotStart(before: before, timeZone: position.timeZone, into: Self.civil(before, position.timeZone).second - Double(slot) * Self.slotSeconds)
        }
        return start
    }

    private func shownLocation(slot: Int, playable: Set<String>?) -> String {
        guard let playable, !playable.isEmpty else { return locationID(slot: slot) }
        for step in 0..<Self.slotCount where playable.contains(locationID(slot: slot + step)) {
            return locationID(slot: slot + step)
        }
        return locationID(slot: slot)
    }

    public static func tunnel(secondsUntilTransition until: Double) -> TunnelState {
        guard until <= tunnelSeconds else { return TunnelState(phase: .open, progress: 0, secondsRemaining: 0) }
        let phase: TunnelState.Phase
        if until > tunnelHalfSeconds + darkZoneHalfWidth {
            phase = .entering
        } else if until >= tunnelHalfSeconds - darkZoneHalfWidth {
            phase = .dark
        } else {
            phase = .emerging
        }
        return TunnelState(phase: phase, progress: Num.clamp01(1 - until / tunnelSeconds), secondsRemaining: max(0, until))
    }

    static func civil(_ date: Date, _ zone: TimeZone) -> (date: CivilDate, second: Double) {
        let local = date.timeIntervalSince1970 + Double(zone.secondsFromGMT(for: date))
        let day = (local / 86_400).rounded(.down)
        return (CivilDate(dayNumber: Int(day)), Num.floorMod(local, 86_400))
    }

    static func slot(ofSecond second: Double) -> Int { min(slotCount - 1, max(0, Int(second / slotSeconds))) }

    /// Next instant at which the active location differs.
    private func nextTransition(from start: Date, timeZone: TimeZone) -> (date: Date, slot: Int, kind: TransitionKind) {
        let current = Self.slot(ofSecond: Self.civil(start, timeZone).second)
        let following = (current + 1) % Self.slotCount
        func boundary(from date: Date) -> Date {
            date.addingTimeInterval(Double(current + 1) * Self.slotSeconds - Self.civil(date, timeZone).second)
        }
        var cursor = start
        // One pass per offset change inside the slot; real zones never have more than one.
        for _ in 0..<4 {
            let end = boundary(from: cursor)
            guard let change = timeZone.nextDaylightSavingTimeTransition(after: cursor),
                  change > cursor, change <= end else {
                return (end, following, .scheduled)
            }
            let arrived = Self.slot(ofSecond: Self.civil(change, timeZone).second)
            if arrived != current {
                let ordinary = change == end && arrived == following
                return (change, arrived, ordinary ? .scheduled : .clockChange)
            }
            cursor = change
        }
        return (boundary(from: cursor), following, .scheduled)
    }
}

public enum ResyncAction: Hashable, Sendable {
    /// Keep playing.
    case steady
    /// Short gap, same place. Continue the compatible segment at a safe frame.
    case resume(elapsed: Double)
    /// Long gap, or the clock now names another place. Brief fade, then the correct place.
    /// Skip old events, announcements and the engine start.
    case fadeToCurrent(elapsed: Double)
}

/// Compares the wall clock with a continuous clock to spot sleep, clock edits and zone changes. Never sets system time.
public struct ClockMonitor: Hashable, Sendable {
    /// Longest gap treated as a short sleep.
    public var shortGap = 120.0
    /// Gap between observations that still counts as normal running.
    public var steadyGap = 5.0
    /// Wall clock corrections below this are network time adjustments.
    public var driftTolerance = 2.0

    private struct Observation: Hashable, Sendable {
        var wall: Date
        var uptime: Double
        var position: SchedulePosition
    }
    private var last: Observation?

    public init() {}

    /// - Parameter uptime: seconds from a clock that keeps running during sleep.
    public mutating func observe(wall: Date, uptime: Double, position: SchedulePosition) -> ResyncAction {
        defer { last = Observation(wall: wall, uptime: uptime, position: position) }
        guard let last else { return .steady }
        let elapsed = max(0, uptime - last.uptime)
        let wallSteady = abs(wall.timeIntervalSince(last.wall) - elapsed) <= driftTolerance

        // A daylight-saving change that was announced by the previous position already had its own tunnel.
        let announced = wallSteady && wall >= last.position.transitionDate
            && position.locationID == last.position.nextLocationID
        let samePlace = position.locationID == last.position.locationID

        if elapsed <= steadyGap, wallSteady, samePlace || announced { return .steady }
        return samePlace && elapsed <= shortGap ? .resume(elapsed: elapsed) : .fadeToCurrent(elapsed: elapsed)
    }
}
