import Foundation

/// Uniformly partitioned FFT convolution, mono in and stereo out. Runs only while the car is in a tunnel.
/// All storage is allocated up front; `process` is safe to call from the audio thread.
final class Convolver {
    static let block = 512
    private let n = Convolver.block * 2
    private let partitions: Int
    private let twRe: UnsafeMutablePointer<Float>, twIm: UnsafeMutablePointer<Float>
    private let irRe: [UnsafeMutablePointer<Float>], irIm: [UnsafeMutablePointer<Float>]
    private let histRe: UnsafeMutablePointer<Float>, histIm: UnsafeMutablePointer<Float>
    private let re: UnsafeMutablePointer<Float>, im: UnsafeMutablePointer<Float>
    private let acRe: UnsafeMutablePointer<Float>, acIm: UnsafeMutablePointer<Float>
    private let previous: UnsafeMutablePointer<Float>
    private var head = 0

    private static func make(_ count: Int) -> UnsafeMutablePointer<Float> {
        let p = UnsafeMutablePointer<Float>.allocate(capacity: count)
        p.initialize(repeating: 0, count: count)
        return p
    }

    init(left: [Float], right: [Float], maximumSeconds: Double, sampleRate: Double) {
        let length = min(max(left.count, right.count), Int(maximumSeconds * sampleRate))
        partitions = max(1, (length + Self.block - 1) / Self.block)
        let bins = n
        twRe = Self.make(n / 2); twIm = Self.make(n / 2)
        for k in 0..<(n / 2) {
            let a = -2 * Double.pi * Double(k) / Double(n)
            twRe[k] = Float(cos(a)); twIm[k] = Float(sin(a))
        }
        re = Self.make(n); im = Self.make(n)
        acRe = Self.make(n); acIm = Self.make(n)
        previous = Self.make(Self.block)
        histRe = Self.make(bins * partitions); histIm = Self.make(bins * partitions)
        var rr: [UnsafeMutablePointer<Float>] = [], ii: [UnsafeMutablePointer<Float>] = []
        for source in [left, right] {
            let r = Self.make(bins * partitions), i = Self.make(bins * partitions)
            for p in 0..<partitions {
                for s in 0..<Self.block {
                    let at = p * Self.block + s
                    guard at < min(length, source.count) else { break }
                    // Fade the truncated end so shortening the response cannot click.
                    let tail = Float(min(1, Double(length - at) / (0.15 * sampleRate)))
                    r[p * bins + s] = source[at] * tail
                }
                Self.fft(r + p * bins, i + p * bins, n, twRe, twIm)
            }
            rr.append(r); ii.append(i)
        }
        irRe = rr; irIm = ii
    }

    deinit {
        for p in irRe + irIm + [twRe, twIm, histRe, histIm, re, im, acRe, acIm, previous] { p.deallocate() }
    }

    func reset() {
        histRe.update(repeating: 0, count: n * partitions)
        histIm.update(repeating: 0, count: n * partitions)
        previous.update(repeating: 0, count: Self.block)
    }

    /// `input`, `left` and `right` hold exactly `block` samples.
    func process(_ input: UnsafePointer<Float>, _ left: UnsafeMutablePointer<Float>, _ right: UnsafeMutablePointer<Float>) {
        let b = Self.block
        head = (head + partitions - 1) % partitions
        let hr = histRe + head * n, hi = histIm + head * n
        for i in 0..<b { hr[i] = previous[i]; hr[b + i] = input[i]; previous[i] = input[i] }
        hi.update(repeating: 0, count: n)
        Self.fft(hr, hi, n, twRe, twIm)

        // Left and right are real, so L + iR shares one inverse transform.
        acRe.update(repeating: 0, count: n); acIm.update(repeating: 0, count: n)
        for p in 0..<partitions {
            let h = ((head + p) % partitions) * n, f = p * n
            let xr = histRe + h, xi = histIm + h
            let lr = irRe[0] + f, li = irIm[0] + f, rr = irRe[1] + f, ri = irIm[1] + f
            for k in 0..<n {
                let gr = lr[k] - ri[k], gi = li[k] + rr[k]      // H_L + i H_R
                acRe[k] += xr[k] * gr - xi[k] * gi
                acIm[k] += xr[k] * gi + xi[k] * gr
            }
        }
        for k in 0..<n { re[k] = acRe[k]; im[k] = -acIm[k] }     // inverse through conjugation
        Self.fft(re, im, n, twRe, twIm)
        let s = 1 / Float(n)
        for i in 0..<b { left[i] = re[b + i] * s; right[i] = -im[b + i] * s }
    }

    private static func fft(_ re: UnsafeMutablePointer<Float>, _ im: UnsafeMutablePointer<Float>, _ n: Int,
                            _ wr: UnsafeMutablePointer<Float>, _ wi: UnsafeMutablePointer<Float>) {
        var j = 0
        for i in 1..<n {
            var bit = n >> 1
            while j & bit != 0 { j ^= bit; bit >>= 1 }
            j |= bit
            if i < j {
                let a = re[i]; re[i] = re[j]; re[j] = a
                let b = im[i]; im[i] = im[j]; im[j] = b
            }
        }
        var len = 2
        while len <= n {
            let half = len / 2, stride = n / len
            var base = 0
            while base < n {
                for k in 0..<half {
                    let c = wr[k * stride], s = wi[k * stride]
                    let a = base + k, b = a + half
                    let tr = re[b] * c - im[b] * s, ti = re[b] * s + im[b] * c
                    re[b] = re[a] - tr; im[b] = im[a] - ti
                    re[a] += tr; im[a] += ti
                }
                base += len
            }
            len <<= 1
        }
    }
}
