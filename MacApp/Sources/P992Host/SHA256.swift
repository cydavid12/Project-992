import Foundation
#if canImport(CryptoKit)
import CryptoKit
#endif

/// Streaming SHA-256. Uses CryptoKit on the Mac; the plain version exists so the importer also runs on Linux.
struct Checksum {
    #if canImport(CryptoKit)
    private var hash = CryptoKit.SHA256()
    mutating func update(_ data: Data) { hash.update(data: data) }
    mutating func finish() -> String { hash.finalize().map { String(format: "%02x", $0) }.joined() }
    #else
    private var hash = PlainSHA256()
    mutating func update(_ data: Data) { hash.update(data) }
    mutating func finish() -> String { hash.finish() }
    #endif
}

struct PlainSHA256 {
    private static let k: [UInt32] = {
        // First 32 bits of the fractional parts of the cube roots of the first 64 primes.
        var primes: [UInt64] = [], n: UInt64 = 2
        while primes.count < 64 { if !primes.contains(where: { n % $0 == 0 }) { primes.append(n) }; n += 1 }
        return primes.map { p in
            // floor(cbrt(p) * 2^32) by bisection in integers: x^3 <= p * 2^96.
            var lo: UInt64 = 0, hi: UInt64 = 8 << 32
            while hi - lo > 1 {
                let x = (lo + hi) / 2
                let s = x.multipliedFullWidth(by: x)                      // 128 bit
                // Compare x^3 with p << 96 through 192-bit pieces.
                let a = s.low.multipliedFullWidth(by: x), b = s.high.multipliedFullWidth(by: x)
                let (mid, carry) = a.high.addingReportingOverflow(b.low)
                let top = b.high + (carry ? 1 : 0)
                let goalMid = p << 32
                if top > 0 || mid > goalMid || (mid == goalMid && a.low > 0) { hi = x } else { lo = x }
            }
            return UInt32(truncatingIfNeeded: lo)
        }
    }()

    private var h: [UInt32] = [0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19]
    private var pending: [UInt8] = []
    private var length: UInt64 = 0

    mutating func update(_ data: Data) {
        length += UInt64(data.count)
        pending.append(contentsOf: data)
        let whole = pending.count / 64 * 64
        blocks(whole)
        pending.removeFirst(whole)
    }

    private mutating func blocks(_ count: Int) {
        guard count > 0 else { return }
        var w = [UInt32](repeating: 0, count: 64)
        pending.withUnsafeBufferPointer { p in
            Self.k.withUnsafeBufferPointer { k in
                w.withUnsafeMutableBufferPointer { w in
                    var at = 0
                    while at < count {
                        for i in 0..<16 {
                            let j = at + i * 4
                            w[i] = UInt32(p[j]) << 24 | UInt32(p[j + 1]) << 16 | UInt32(p[j + 2]) << 8 | UInt32(p[j + 3])
                        }
                        for i in 16..<64 {
                            let a = w[i - 15], b = w[i - 2]
                            let s0 = (a >> 7 | a << 25) ^ (a >> 18 | a << 14) ^ (a >> 3)
                            let s1 = (b >> 17 | b << 15) ^ (b >> 19 | b << 13) ^ (b >> 10)
                            w[i] = w[i - 16] &+ s0 &+ w[i - 7] &+ s1
                        }
                        var (a, b, c, d, e, f, g, i7) = (h[0], h[1], h[2], h[3], h[4], h[5], h[6], h[7])
                        for i in 0..<64 {
                            let s1 = (e >> 6 | e << 26) ^ (e >> 11 | e << 21) ^ (e >> 25 | e << 7)
                            let t1 = i7 &+ s1 &+ ((e & f) ^ (~e & g)) &+ k[i] &+ w[i]
                            let s0 = (a >> 2 | a << 30) ^ (a >> 13 | a << 19) ^ (a >> 22 | a << 10)
                            let t2 = s0 &+ ((a & b) ^ (a & c) ^ (b & c))
                            i7 = g; g = f; f = e; e = d &+ t1; d = c; c = b; b = a; a = t1 &+ t2
                        }
                        h[0] &+= a; h[1] &+= b; h[2] &+= c; h[3] &+= d; h[4] &+= e; h[5] &+= f; h[6] &+= g; h[7] &+= i7
                        at += 64
                    }
                }
            }
        }
    }

    mutating func finish() -> String {
        let bits = length * 8
        pending.append(0x80)
        while pending.count % 64 != 56 { pending.append(0) }
        for i in (0..<8).reversed() { pending.append(UInt8(truncatingIfNeeded: bits >> UInt64(i * 8))) }
        blocks(pending.count)
        pending = []
        return h.map { String(format: "%08x", $0) }.joined()
    }
}
