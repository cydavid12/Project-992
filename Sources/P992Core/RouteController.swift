import Foundation

public enum RouteMode: Hashable, Codable, Sendable {
    case automatic
    /// Stays on this place until automatic mode is restored.
    case manual(locationID: String)
}

public enum RouteCommand: Hashable, Sendable {
    /// Decode the arrival of this place now, before the tunnel starts.
    case preload(locationID: String)
    /// The clock's own 12-second departure tunnel begins.
    case enterScheduledTunnel(to: String)
    /// Neutral tunnel for a manual change or a return to the clock.
    case enterNeutralTunnel(to: String)
    /// The new skyline is visible; this place is now active.
    case arrive(locationID: String)
}

/// Decides which place is on screen. The clock always wins in automatic mode; manual picks travel through a neutral tunnel.
public struct RouteController: Hashable, Sendable {
    public let schedule: RouteSchedule
    /// Lead time for decoding the next arrival.
    public var preloadLead = 30.0
    public private(set) var mode: RouteMode
    public private(set) var activeLocationID: String?

    private enum Travel: Hashable, Sendable {
        case none
        case scheduled(to: String)
        case neutral(to: String, endsAt: Double)
    }
    private var travel: Travel = .none
    private var wanted: RouteMode?
    private var preloaded: String?

    public init(schedule: RouteSchedule, mode: RouteMode = .automatic) {
        self.schedule = schedule
        self.mode = mode
    }

    /// Destination still waiting for a safe join. Show it as pending. Nil when nothing is queued.
    public var pendingTarget: RouteMode? { wanted }

    public mutating func request(locationID: String) {
        guard schedule.slot(of: locationID) != nil else { return }
        wanted = .manual(locationID: locationID)
    }
    public mutating func requestNext() { step(1) }
    public mutating func requestPrevious() { step(-1) }
    public mutating func restoreAutomatic() {
        wanted = mode == .automatic ? nil : .automatic
    }

    /// Rapid clicks move the queued target, so only the last one is ever visited.
    private mutating func step(_ delta: Int) {
        var base = activeLocationID
        if case .neutral(let to, _) = travel { base = to }
        if case .manual(let id)? = wanted { base = id }
        guard let base, let slot = schedule.slot(of: base) else { return }
        wanted = .manual(locationID: schedule.locationID(slot: slot + delta))
    }

    /// Call once per frame or timer tick.
    /// - Parameters:
    ///   - monotonic: continuous seconds, used only for the neutral tunnel's own length.
    ///   - safeToJoin: true when the current movement (stop, crossing, merge) has finished at a physically valid join.
    public mutating func update(position: SchedulePosition, monotonic: Double, safeToJoin: Bool) -> [RouteCommand] {
        var commands: [RouteCommand] = []

        guard activeLocationID != nil else {
            // First update after launch: no tunnel, start where the mode says.
            if let first = wanted { mode = first; wanted = nil }
            return [arrive(at: destination(of: mode, position))]
        }

        if case .neutral(let to, let endsAt) = travel {
            guard monotonic >= endsAt else { return [] }
            travel = .none
            // The clock may have crossed a boundary while inside; honour it at the exit.
            let landing = mode == .automatic ? position.locationID : to
            commands.append(arrive(at: landing))
            return commands
        }

        if case .scheduled(let to) = travel {
            if position.locationID == to || position.tunnel.phase == .open {
                travel = .none
                commands.append(arrive(at: position.locationID))
            }
            return commands
        }

        if let target = wanted {
            // A pick of the place already on screen only changes the mode.
            if destination(of: target, position) == activeLocationID {
                mode = target
                wanted = nil
            } else if safeToJoin {
                mode = target
                wanted = nil
                return [beginNeutral(to: destination(of: target, position), monotonic)]
            } else {
                return commands
            }
        }

        guard mode == .automatic else { return commands }

        if position.locationID != activeLocationID {
            // Clock jump, or a boundary that passed while something else was finishing. The host hides this behind a fade
            // when `ClockMonitor` asked for one.
            commands.append(arrive(at: position.locationID))
            return commands
        }
        if position.secondsUntilTransition <= preloadLead + RouteSchedule.tunnelSeconds, preloaded != position.nextLocationID {
            preloaded = position.nextLocationID
            commands.append(.preload(locationID: position.nextLocationID))
        }
        if position.tunnel.phase != .open {
            travel = .scheduled(to: position.nextLocationID)
            commands.append(.enterScheduledTunnel(to: position.nextLocationID))
        }
        return commands
    }

    /// After wake or a clock jump: drop any travel in progress. The next update arrives at the correct place directly.
    public mutating func resynchronize() {
        travel = .none
        preloaded = nil
        if mode == .automatic { activeLocationID = nil }
    }

    private func destination(of mode: RouteMode, _ position: SchedulePosition) -> String {
        switch mode {
        case .automatic: return position.locationID
        case .manual(let id): return id
        }
    }

    private mutating func arrive(at id: String) -> RouteCommand {
        activeLocationID = id
        preloaded = nil
        return .arrive(locationID: id)
    }

    private mutating func beginNeutral(to id: String, _ now: Double) -> RouteCommand {
        travel = .neutral(to: id, endsAt: now + RouteSchedule.tunnelSeconds)
        return .enterNeutralTunnel(to: id)
    }
}
