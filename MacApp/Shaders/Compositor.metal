// Project 992 compositor. Compiled at launch from the bundled source, so no offline Metal toolchain is needed.
#include <metal_stdlib>
using namespace metal;

struct Uniforms {               // must match CompositorUniforms in Compositor.swift
    float2 cropOrigin;          // visible part of the source, 0..1
    float2 cropSize;
    float2 fitOrigin;           // where the picture lands on the display, 0..1
    float2 fitSize;
    float2 sourcePixels;
    float2 outputPixels;
    float2 rainDrift;           // sideways and downward travel, picture heights per second
    float2 patchOrigin;         // part of the source this picture covers, 0..1
    float2 patchSize;           // 1,1 for a whole picture
    float2 patchPixels;         // size of this picture's own file
    float4 patchFeather;        // left, top, right, bottom fade in patch pixels, 0 for none
    float  exposure;            // startup and wake light cue
    float  opacity;             // fades the whole layer over the ordinary desktop
    float  time;
    float  rainDensity;         // 0 disables the live layer
    uint   frame;
    uint   fullRange;
};

struct Varying { float4 position [[position]]; float2 uv; };

vertex Varying p992_vertex(uint id [[vertex_id]]) {
    float2 p = float2((id << 1) & 2, id & 2);
    Varying o;
    o.position = float4(p * float2(2, -2) + float2(-1, 1), 0, 1);
    o.uv = p;
    return o;
}

constexpr sampler linearClamp(filter::linear, address::clamp_to_edge);

// Catmull-Rom from bilinear taps. Used only when the display is not pixel-for-pixel with the source.
static float sampleSharp(texture2d<float> t, float2 uv, float2 size) {
    float2 p = uv * size, c = floor(p - 0.5) + 0.5, f = p - c;
    float2 w0 = f * (-0.5 + f * (1.0 - 0.5 * f));
    float2 w1 = 1.0 + f * f * (-2.5 + 1.5 * f);
    float2 w2 = f * (0.5 + f * (2.0 - 1.5 * f));
    float2 w3 = f * f * (-0.5 + 0.5 * f);
    float2 w12 = w1 + w2;
    float2 t0 = (c - 1.0) / size, t12 = (c + w2 / w12) / size, t3 = (c + 2.0) / size;
    float v = t.sample(linearClamp, float2(t12.x, t0.y)).r * w12.x * w0.y
            + t.sample(linearClamp, float2(t0.x, t12.y)).r * w0.x * w12.y
            + t.sample(linearClamp, float2(t12.x, t12.y)).r * w12.x * w12.y
            + t.sample(linearClamp, float2(t3.x, t12.y)).r * w3.x * w12.y
            + t.sample(linearClamp, float2(t12.x, t3.y)).r * w12.x * w3.y;
    float s = w12.x * w0.y + w0.x * w12.y + w12.x * w12.y + w3.x * w12.y + w12.x * w3.y;
    // Clamp to the local range so bright signs and the plate letters get no halo.
    float2 h = 0.5 / size;
    float a = t.sample(linearClamp, uv + float2(-h.x, -h.y)).r, b = t.sample(linearClamp, uv + float2(h.x, -h.y)).r;
    float d = t.sample(linearClamp, uv + float2(-h.x, h.y)).r, e = t.sample(linearClamp, uv + float2(h.x, h.y)).r;
    float lo = min(min(a, b), min(d, e)), hi = max(max(a, b), max(d, e)), pad = (hi - lo) * 0.15;
    return clamp(v / s, lo - pad, hi + pad);
}

static float hash(float2 p) {
    float3 q = fract(float3(p.xyx) * 0.1031);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
}

// Far rain only (28-80 m): short faint streaks, several depth sheets, each tested against scene depth.
static float farRain(float2 uv, float aspect, constant Uniforms &u, float sceneMetres) {
    float sum = 0;
    for (int i = 0; i < 4; i++) {
        float metres = 28.0 + 16.0 * float(i);
        float visible = smoothstep(metres - 3.0, metres + 3.0, sceneMetres);
        float scale = metres * 1.15;                        // cells per picture height
        float2 p = float2(uv.x * aspect, uv.y);
        p -= u.rainDrift * u.time * (28.0 / metres);
        p.x -= p.y * u.rainDrift.x / max(u.rainDrift.y, 0.05);
        float2 g = p * float2(scale, scale * 0.16);
        float2 cell = floor(g), f = fract(g);
        float r = hash(cell + float(i) * 57.0);
        float x = 0.5 + (hash(cell + 11.0 + float(i)) - 0.5) * 0.7;
        float line = (1.0 - smoothstep(0.0, 0.10, abs(f.x - x))) * smoothstep(0.0, 0.25, f.y) * (1.0 - smoothstep(0.55, 1.0, f.y));
        sum += line * step(1.0 - 0.45 * u.rainDensity, r) * visible * 0.055;
    }
    return sum;
}

// PatchFrame.weight in P992Host is the tested form of this.
static float ramp(float d, float f) { return f > 0.0 ? smoothstep(0.0, f, d) : 1.0; }

fragment float4 p992_fragment(Varying in [[stage_in]],
                              constant Uniforms &u [[buffer(0)]],
                              texture2d<float> luma [[texture(0)]],
                              texture2d<float> chroma [[texture(1)]],
                              texture2d<float> depthMap [[texture(2)]],
                              texture2d<float> carMask [[texture(3)]]) {
    float2 q = (in.uv - u.fitOrigin) / u.fitSize;
    if (any(q < 0.0) || any(q > 1.0)) return float4(0);      // centred fit: the ordinary desktop shows here
    float2 uv = u.cropOrigin + q * u.cropSize;
    float2 own = (uv - u.patchOrigin) / u.patchSize;         // position in this picture's own file
    if (any(own < 0.0) || any(own > 1.0)) return float4(0);
    float2 e = own * u.patchPixels, r = u.patchPixels - e;
    float opacity = u.opacity * ramp(e.x, u.patchFeather.x) * ramp(e.y, u.patchFeather.y) * ramp(r.x, u.patchFeather.z) * ramp(r.y, u.patchFeather.w);

    float2 shown = u.cropSize * u.sourcePixels, target = u.fitSize * u.outputPixels;
    bool exact = all(abs(shown - target) < 1.0);
    float y = exact ? luma.sample(linearClamp, own).r : sampleSharp(luma, own, u.patchPixels);
    // HEVC 4:2:0 chroma is left-sited: a quarter chroma texel to the right of the sample centre.
    float2 c = chroma.sample(linearClamp, own + float2(0.5 / u.patchPixels.x, 0)).rg;

    // 10-bit samples sit in the top bits of 16; 65535/65472 restores exact code values.
    float k = 65535.0 / 65472.0 * 1023.0;
    y *= k; c *= k;
    float Y; float2 C;
    if (u.fullRange != 0) { Y = y / 1023.0; C = (c - 512.0) / 1023.0; }
    else { Y = (y - 64.0) / 876.0; C = (c - 512.0) / 896.0; }
    float3 rgb = float3(Y + 1.5748 * C.y, Y - 0.1873 * C.x - 0.4681 * C.y, Y + 1.8556 * C.x);
    rgb = saturate(rgb);

    if (u.rainDensity > 0.0) {
        // Depth side file: limited-range luma, 0..1 = 0..100 m from the camera.
        float metres = saturate((depthMap.sample(linearClamp, uv).r * k - 64.0) / 876.0) * 100.0;
        float car = saturate((carMask.sample(linearClamp, uv).r * k - 64.0) / 876.0);
        float streak = farRain(uv, u.sourcePixels.x / u.sourcePixels.y, u, metres) * (1.0 - car);
        // Drops carry the light behind them, so streaks fade out in darkness.
        float light = dot(rgb, float3(0.2126, 0.7152, 0.0722));
        rgb += streak * (0.10 + 0.9 * light) * (1.0 - rgb);
    }

    // The exposure cue acts on light, not on code values.
    if (u.exposure < 1.0) rgb = pow(pow(rgb, 2.2) * u.exposure, 1.0 / 2.2);

    // One 10-bit step of triangular noise hides banding in dusk skies and fog.
    float j = float(u.frame % 64);
    float n = hash(in.position.xy + j * 5.588) + hash(in.position.yx + 71.0 + j * 3.17) - 1.0;
    rgb = saturate(rgb + n / 1023.0);
    return float4(rgb * opacity, opacity);
}
