import Carbon.HIToolbox
import P992Core
import P992Host

/// Global shortcuts through the Carbon hot key call: public, and it needs no permission because it only reports the
/// combinations registered here, never other keys.
@MainActor
final class HotKeys {
    var action: (AppAction) -> Void = { _ in }
    /// Combinations that macOS did not give us, usually because another app has them.
    private(set) var refused: Set<AppAction> = []
    private var keys: [EventHotKeyRef] = []
    private var handler: EventHandlerRef?
    private static let signature: OSType = 0x5039_3932          // "P992"

    func set(_ list: [(action: AppAction, combo: KeyCombo)]) {
        clear()
        guard !list.isEmpty else { return }
        install()
        for (action, combo) in list {
            var ref: EventHotKeyRef?
            let id = EventHotKeyID(signature: Self.signature, id: UInt32(AppAction.allCases.firstIndex(of: action)!))
            let status = RegisterEventHotKey(UInt32(combo.keyCode), combo.carbonModifiers, id, GetApplicationEventTarget(), 0, &ref)
            if status == noErr, let ref { keys.append(ref) } else { refused.insert(action) }
        }
    }

    func clear() {
        keys.forEach { UnregisterEventHotKey($0) }
        keys = []; refused = []
        if let handler { RemoveEventHandler(handler) }
        handler = nil
    }

    private func install() {
        var type = EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))
        InstallEventHandler(GetApplicationEventTarget(), { _, event, context in
            var id = EventHotKeyID()
            guard let event, let context,
                  GetEventParameter(event, EventParamName(kEventParamDirectObject), EventParamType(typeEventHotKeyID), nil,
                                    MemoryLayout<EventHotKeyID>.size, nil, &id) == noErr,
                  AppAction.allCases.indices.contains(Int(id.id)) else { return OSStatus(eventNotHandledErr) }
            let keys = Unmanaged<HotKeys>.fromOpaque(context).takeUnretainedValue(), action = AppAction.allCases[Int(id.id)]
            MainActor.assumeIsolated { keys.action(action) }
            return noErr
        }, 1, &type, Unmanaged.passUnretained(self).toOpaque(), &handler)
    }
}
