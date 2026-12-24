import AppKit
import IOKit.ps
import P992Host

/// Reads public system state. Nothing here needs a permission.
enum SystemSignals {
    /// Seconds that keep counting while the Mac sleeps.
    static func uptime() -> Double {
        var t = timespec()
        clock_gettime(CLOCK_MONOTONIC, &t)
        return Double(t.tv_sec) + Double(t.tv_nsec) / 1e9
    }

    /// Calls back on the main thread when a charger is connected or removed. Nil when macOS offers no source; polling then remains.
    @MainActor
    static func observePower(_ body: @escaping @MainActor () -> Void) -> PowerObserver? { PowerObserver(body) }

    @MainActor
    static func update(_ c: inout HostConditions) {
        c.systemLowPower = ProcessInfo.processInfo.isLowPowerModeEnabled
        switch ProcessInfo.processInfo.thermalState {
        case .nominal: c.thermal = .nominal
        case .fair: c.thermal = .fair
        case .serious: c.thermal = .serious
        case .critical: c.thermal = .critical
        @unknown default: c.thermal = .fair
        }
        c.reduceMotion = NSWorkspace.shared.accessibilityDisplayShouldReduceMotion

        c.onExternalPower = true
        c.batteryFraction = nil
        guard let info = IOPSCopyPowerSourcesInfo()?.takeRetainedValue(),
              let list = IOPSCopyPowerSourcesList(info)?.takeRetainedValue() as? [CFTypeRef] else { return }
        for source in list {
            guard let d = IOPSGetPowerSourceDescription(info, source)?.takeUnretainedValue() as? [String: Any],
                  d[kIOPSTypeKey] as? String == kIOPSInternalBatteryType,
                  let now = d[kIOPSCurrentCapacityKey] as? Int, let full = d[kIOPSMaxCapacityKey] as? Int, full > 0 else { continue }
            c.batteryFraction = Double(now) / Double(full)
            c.onExternalPower = d[kIOPSPowerSourceStateKey] as? String == kIOPSACPowerValue
        }
    }
}

@MainActor
final class PowerObserver {
    private let body: @MainActor () -> Void
    private var source: CFRunLoopSource?

    init?(_ body: @escaping @MainActor () -> Void) {
        self.body = body
        let context = Unmanaged.passUnretained(self).toOpaque()
        guard let source = IOPSNotificationCreateRunLoopSource({ context in
            guard let context else { return }
            let observer = Unmanaged<PowerObserver>.fromOpaque(context).takeUnretainedValue()
            MainActor.assumeIsolated { observer.body() }
        }, context)?.takeRetainedValue() else { return nil }
        self.source = source
        CFRunLoopAddSource(CFRunLoopGetMain(), source, .defaultMode)
    }

    /// Must be called before the last reference goes away.
    func stop() {
        if let source { CFRunLoopRemoveSource(CFRunLoopGetMain(), source, .defaultMode) }
        source = nil
    }
}
