// Project 992 compositor. Compiled at launch from the bundled source, so no offline Metal toolchain is needed.
#include <metal_stdlib>
using namespace metal;

struct Uniforms {               // must match CompositorUniforms in P992Host/Uniforms.swift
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
    float2 parallax;            // shift of the far distance, picture widths and heights
    float4 flare;               // sun x, y in the picture and strength
    float4 drops[6];            // x, y, radius in picture heights, strength
    float  fog;                 // breath on the lens, 0 for none
    float  lookIntensity;       // 0 without a look
    uint   dropCount;
    uint   lookSize;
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

// Metres from the camera. Depth side file: limited-range luma, 0..1 = 0..100 m.
static float metresAt(texture2d<float> depthMap, float2 uv) {
    return saturate((depthMap.sample(linearClamp, uv).r * (65535.0 / 65472.0 * 1023.0) - 64.0) / 876.0) * 100.0;
}

// A drop on the glass works as a tiny wide lens: inside it the view stands on its head. It is far too close to the camera to be
// sharp, so its edge is soft. Returns how much of a drop covers this point; `d` is the place inside it.
static float dropAt(float2 uv, float aspect, float4 drop, thread float2 &d) {
    d = (uv - drop.xy) * float2(aspect, 0.92) / max(drop.z, 1e-4);
    return drop.w * (1.0 - smoothstep(0.45, 1.0, length(d)));
}

// Light scattered in the lens around the sun, and two faint reflections on the line through the middle of the picture.
static float3 flareLight(float2 uv, float aspect, float4 sun) {
    float2 a = float2(aspect, 1.0), p = (uv - sun.xy) * a, middle = float2(0.5, 0.5);
    float veil = 0.55 * exp(-5.0 * length(p)) + 0.16 * exp(-1.6 * length(p));
    float3 light = veil * float3(1.0, 0.93, 0.82);
    float2 axis = middle - sun.xy;
    float one = length((uv - (sun.xy + axis * 1.45)) * a), two = length((uv - (sun.xy + axis * 1.9)) * a);
    light += (1.0 - smoothstep(0.030, 0.055, one)) * float3(0.040, 0.055, 0.050);
    light += (1.0 - smoothstep(0.070, 0.110, two)) * float3(0.030, 0.024, 0.036);
    return light * sun.z;
}

fragment float4 p992_fragment(Varying in [[stage_in]],
                              constant Uniforms &u [[buffer(0)]],
                              texture2d<float> luma [[texture(0)]],
                              texture2d<float> chroma [[texture(1)]],
                              texture2d<float> depthMap [[texture(2)]],
                              texture2d<float> carMask [[texture(3)]],
                              texture3d<float> lookTable [[texture(4)]]) {
    float2 q = (in.uv - u.fitOrigin) / u.fitSize;
    if (any(q < 0.0) || any(q > 1.0)) return float4(0);      // centred fit: the ordinary desktop shows here
    float2 uv = u.cropOrigin + q * u.cropSize;
    float2 glass = uv;                                       // place on the lens, before anything bends the view
    float aspect = u.sourcePixels.x / u.sourcePixels.y;
    bool moved = false;
    if (any(u.parallax != 0.0)) {                            // only set when the clip has a depth file
        // PointerParallax.share in P992Host is the tested form. The shift ends before the border so no edge is uncovered.
        float share = clamp(7.0 / max(metresAt(depthMap, uv), 1.0) - 1.0, -1.0, 1.0);
        float2 border = smoothstep(float2(0.0), float2(0.03), min(uv, 1.0 - uv));
        uv += u.parallax * share * border.x * border.y;
        moved = true;
    }
    float shade = 0.0, glint = 0.0, soft = 0.0;
    for (uint i = 0; i < min(u.dropCount, 6u); i++) {
        float2 d;
        float k = dropAt(glass, aspect, u.drops[i], d);
        if (k <= 0.0) continue;
        float2 seen = u.drops[i].xy - d * u.drops[i].z * 7.0 / float2(aspect, 1.0);
        uv = mix(uv, clamp(seen, 0.0, 1.0), k);
        shade = max(shade, k * smoothstep(0.35, 0.95, length(d)));
        soft = max(soft, k);
        glint = max(glint, k * (1.0 - smoothstep(0.0, 0.40, length(d - float2(-0.28, -0.34)))));
        moved = true;
    }
    float2 own = (uv - u.patchOrigin) / u.patchSize;         // position in this picture's own file
    if (any(own < 0.0) || any(own > 1.0)) return float4(0);
    float2 e = own * u.patchPixels, r = u.patchPixels - e;
    float opacity = u.opacity * ramp(e.x, u.patchFeather.x) * ramp(e.y, u.patchFeather.y) * ramp(r.x, u.patchFeather.z) * ramp(r.y, u.patchFeather.w);

    float2 shown = u.cropSize * u.sourcePixels, target = u.fitSize * u.outputPixels;
    bool exact = !moved && all(abs(shown - target) < 1.0);
    float y = exact ? luma.sample(linearClamp, own).r : sampleSharp(luma, own, u.patchPixels);
    // HEVC 4:2:0 chroma is left-sited: a quarter chroma texel to the right of the sample centre.
    float2 c = chroma.sample(linearClamp, own + float2(0.5 / u.patchPixels.x, 0)).rg;

    if (soft > 0.0) {
        // The view through a drop is squeezed and far out of focus: two rings of samples stand in for both.
        float ys = 0.0; float2 cs = float2(0.0);
        for (int i = 0; i < 16; i++) {
            float a = 0.392699 * float(i);
            float2 at = own + float2(cos(a) / aspect, sin(a)) * (i % 2 == 0 ? 0.028 : 0.013);
            ys += luma.sample(linearClamp, at).r; cs += chroma.sample(linearClamp, at).rg;
        }
        float w = min(1.0, soft * 2.0);
        y = mix(y, ys / 16.0, w); c = mix(c, cs / 16.0, w);
    }

    // 10-bit samples sit in the top bits of 16; 65535/65472 restores exact code values.
    float k = 65535.0 / 65472.0 * 1023.0;
    y *= k; c *= k;
    float Y; float2 C;
    if (u.fullRange != 0) { Y = y / 1023.0; C = (c - 512.0) / 1023.0; }
    else { Y = (y - 64.0) / 876.0; C = (c - 512.0) / 896.0; }
    float3 rgb = float3(Y + 1.5748 * C.y, Y - 0.1873 * C.x - 0.4681 * C.y, Y + 1.8556 * C.x);
    rgb = saturate(rgb);

    if (u.rainDensity > 0.0) {
        float metres = metresAt(depthMap, uv);
        float car = saturate((carMask.sample(linearClamp, uv).r * k - 64.0) / 876.0);
        float streak = farRain(uv, aspect, u, metres) * (1.0 - car);
        // Drops carry the light behind them, so streaks fade out in darkness.
        float light = dot(rgb, float3(0.2126, 0.7152, 0.0722));
        rgb += streak * (0.10 + 0.9 * light) * (1.0 - rgb);
    }

    if (shade > 0.0 || glint > 0.0) {
        float light = dot(rgb, float3(0.2126, 0.7152, 0.0722));
        rgb = rgb * (1.0 - 0.16 * shade) + glint * 0.22 * light * (1.0 - rgb);
    }
    if (u.fog > 0.0) {
        // Mist scatters the light that is there, so it takes its tone from the picture around it and stays dark at night.
        float around = 0.0;
        for (int i = 0; i < 8; i++) {
            float a = 0.785398 * float(i);
            around += luma.sample(linearClamp, own + float2(cos(a) / aspect, sin(a)) * (0.035 + 0.045 * float(i & 1))).r;
        }
        around = around * k / 8.0;
        around = saturate(u.fullRange != 0 ? around / 1023.0 : (around - 64.0) / 876.0);
        float edge = smoothstep(0.20, 0.78, length((glass - 0.5) * float2(1.15, 1.0)));
        rgb = mix(rgb, float3(0.95, 0.98, 1.0) * (0.03 + 0.97 * around), saturate(u.fog * (0.35 + 3.0 * edge)));
    }
    if (u.flare.z > 0.0) rgb = 1.0 - (1.0 - rgb) * (1.0 - saturate(flareLight(glass, aspect, u.flare)));

    // The exposure cue acts on light, not on code values.
    if (u.exposure < 1.0) rgb = pow(pow(rgb, 2.2) * u.exposure, 1.0 / 2.2);

    if (u.lookIntensity > 0.0) {
        float n = float(u.lookSize);
        float3 graded = lookTable.sample(linearClamp, saturate(rgb) * (n - 1.0) / n + 0.5 / n).rgb;
        rgb = mix(rgb, graded, u.lookIntensity);
    }

    // One 10-bit step of triangular noise hides banding in dusk skies and fog.
    float j = float(u.frame % 64);
    float n = hash(in.position.xy + j * 5.588) + hash(in.position.yx + 71.0 + j * 3.17) - 1.0;
    rgb = saturate(rgb + n / 1023.0);
    return float4(rgb * opacity, opacity);
}
