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
