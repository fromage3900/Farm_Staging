"""GLSL shaders for the Film 304 Shot-Specific VFX subsystem (stage 4.5)."""

SHD_PLATE_NORMALIZE_V2 = r"""// Normalize input Beauty plate (optional Arnold contour-alpha ink + linear EXR ACES tone map + EV trim)
uniform vec4 uPlate; // x: autoExrToneMap (0/1), y: evTrim, z: contourAlphaInk (0..1), w: reserved
layout(location = 0) out vec4 oColor;

void main() {
    vec2 uv = vUV.st;
    vec4 src = texture(sTD2DInputs[0], uv);
    vec3 c = max(src.rgb, vec3(0.0));
    if (uPlate.z > 0.001) {
        c *= (1.0 - clamp(src.a, 0.0, 1.0) * clamp(uPlate.z, 0.0, 1.0));
    }
    c *= pow(2.0, uPlate.y);
    if (uPlate.x > 0.5) {
        // ACES-inspired soft highlight rolloff + linear -> sRGB 2.2 encoding
        c = (c * (2.51 * c + 0.03)) / (c * (2.43 * c + 0.59) + 0.14);
        c = pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2));
    }
    oColor = vec4(clamp(c, 0.0, 4.0), 1.0);
}
"""

SHD_SPIDER_FX = r"""// Film 304 Shot FX -- Stage A: Spider Hero Rim, Chitin Lift, Halo Guard, Gloss, Hatch & Eye Throb
// inputs: 0 = beauty, 1 = depth (alpha>0.05 when valid), 2 = normal, 3 = cryptomatte id matte
uniform vec4 uTime;     // x: deterministic time (sec), y: frame, z/w: reserved
uniform vec4 uRim;      // x: Spiderrim, y: Spiderlift, z: Rimdarkgate, w: Haloguard
uniform vec4 uRimColor; // rgb: Rimcolor, w: Spidergloss
uniform vec4 uHatch;    // x: Hatchamt, y: Hatchangle (deg), z: Hatchscale, w: Eyemode index
uniform vec4 uEye0;     // x: Eyethrob, y: Eyegain, z: Eyethrobrate, w: Eyethrobdepth
uniform vec4 uEye1;     // x: Eyeposx, y: Eyeposy, z: Eyeradius, w: reserved
uniform vec4 uEyeColor; // rgb: Eyecolor, w: reserved
layout(location = 0) out vec4 oColor;

float luma(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }

void main() {
    vec2 uv = vUV.st;
    vec4 src = texture(sTD2DInputs[0], uv);
    vec3 col = max(src.rgb, vec3(0.0));
    ivec2 tsz = textureSize(sTD2DInputs[0], 0);
    vec2 texel = 1.0 / vec2(tsz);
    float aspect = float(tsz.x) / max(1.0, float(tsz.y));
    vec4 dSamp = texture(sTD2DInputs[1], uv);
    vec4 nSamp = texture(sTD2DInputs[2], uv);
    vec4 idSamp = texture(sTD2DInputs[3], uv);
    float hasId = step(0.05, idSamp.a);
    float charMask = smoothstep(0.20, 0.65, idSamp.g) * hasId;
    float lum = luma(col);
    float t = uTime.x;

    // ---- eroded character silhouette rim from cryptomatte idSamp.g (8-tap ring min at 3.5 px) ----
    float minG = idSamp.g;
    for (int j = 0; j < 8; j++) {
        float ja = float(j) * 0.7853982;
        vec2 joff = vec2(cos(ja), sin(ja)) * texel * 3.5;
        minG = min(minG, texture(sTD2DInputs[3], uv + joff).g);
    }
    float silRim = clamp(charMask - smoothstep(0.20, 0.65, minG) * hasId, 0.0, 1.0);
    float charGate = mix(1.0, charMask, hasId);

    // ---- 8-tap ring neighborhood luminance at 10 px ----
    float bgLuma = 0.0;
    for (int i = 0; i < 8; i++) {
        float a = float(i) * 0.7853982;
        vec2 off = vec2(cos(a), sin(a)) * texel * 10.0;
        bgLuma += luma(texture(sTD2DInputs[0], uv + off).rgb);
    }
    bgLuma /= 8.0;
    float brightBg = smoothstep(0.55, 0.80, bgLuma);
    float haloSuppress = 1.0 - clamp(uRim.w, 0.0, 1.0) * brightBg;

    // ---- local edge gradient: Sobel-ish luma + depth/normal edges when AOVs valid ----
    float gx = luma(texture(sTD2DInputs[0], uv + vec2(texel.x, 0.0)).rgb)
             - luma(texture(sTD2DInputs[0], uv - vec2(texel.x, 0.0)).rgb);
    float gy = luma(texture(sTD2DInputs[0], uv + vec2(0.0, texel.y)).rgb)
             - luma(texture(sTD2DInputs[0], uv - vec2(0.0, texel.y)).rgb);
    float edge = length(vec2(gx, gy)) * 4.0;
    if (dSamp.a > 0.05) {
        float dx = texture(sTD2DInputs[1], uv + vec2(texel.x, 0.0)).r - texture(sTD2DInputs[1], uv - vec2(texel.x, 0.0)).r;
        float dy = texture(sTD2DInputs[1], uv + vec2(0.0, texel.y)).r - texture(sTD2DInputs[1], uv - vec2(0.0, texel.y)).r;
        edge += length(vec2(dx, dy)) * 2.0;
    }
    float nEdge = 0.0;
    if (nSamp.a > 0.05) {
        vec3 nx = texture(sTD2DInputs[2], uv + vec2(texel.x, 0.0)).rgb - texture(sTD2DInputs[2], uv - vec2(texel.x, 0.0)).rgb;
        vec3 ny = texture(sTD2DInputs[2], uv + vec2(0.0, texel.y)).rgb - texture(sTD2DInputs[2], uv - vec2(0.0, texel.y)).rgb;
        nEdge = (length(nx) + length(ny)) * 0.8;
        edge += nEdge;
    }
    edge = clamp(edge, 0.0, 1.0);

    // ---- 1. Dark-gated rim + chitin shadow lift + halo guard ----
    float darkMask = 1.0 - smoothstep(uRim.z * 0.45, uRim.z * 1.15, lum);
    col += vec3(0.85, 0.90, 1.0) * uRim.y * darkMask * charGate * smoothstep(0.002, 0.025, lum + edge * 0.15) * haloSuppress;
    // cryptomatte path: eroded silhouette rim + grazing normal curvature, strictly on character/spider
    float rimEdgeCrypto = clamp(silRim * 1.4 + nEdge * charMask * 0.6, 0.0, 1.0) * charMask * darkMask;
    float rimEdgeFallback = edge * darkMask;
    float rimEdge = mix(rimEdgeFallback, rimEdgeCrypto, hasId);
    col += uRimColor.rgb * rimEdge * (1.0 - smoothstep(0.55, 0.88, lum)) * uRim.x * 0.65 * haloSuppress;
    if (uRim.w > 0.01 && brightBg > 0.55 && lum < 0.35) {
        col *= 1.0 - edge * 0.22 * uRim.w * brightBg;
    }

    // ---- 2. Carapace gloss + diagonal engraving hatch ----
    float glossMask = smoothstep(0.05, 0.18, lum) * (1.0 - smoothstep(0.35, 0.65, lum)) * smoothstep(0.08, 0.32, edge) * charGate;
    col += mix(vec3(0.88, 0.93, 1.0), uRimColor.rgb, 0.4) * glossMask * uRimColor.w * 0.55;

    if (uHatch.x > 0.001) {
        float ang = radians(uHatch.y);
        vec2 fc = gl_FragCoord.xy;
        mat2 rot = mat2(cos(ang), -sin(ang), sin(ang), cos(ang));
        vec2 rp = rot * fc;
        float freq = max(4.0, uHatch.z);
        float band = fract(rp.x / freq);
        float aa = fwidth(band) + 0.02;
        float line = 1.0 - smoothstep(0.0, aa * 2.0, abs(band - 0.5) - 0.06);
        float penumbra = smoothstep(0.04, 0.14, lum) * (1.0 - smoothstep(0.32, 0.58, lum)) * charGate;
        float hatchMask = line * penumbra;
        if (lum < 0.22) {
            float band2 = fract(rp.y / freq);
            float line2 = 1.0 - smoothstep(0.0, aa * 2.0, abs(band2 - 0.5) - 0.05);
            hatchMask = max(hatchMask, line2 * penumbra * 0.7);
        }
        col *= (1.0 - hatchMask * uHatch.x * 0.42);
    }

    // ---- 3. Spider-eye throb & flicker ----
    if (uEye0.x > 0.001) {
        float wave = 0.5 + 0.5 * (0.72 * sin(t * 6.28318 * uEye0.z) + 0.28 * sin(t * 6.28318 * uEye0.z * 2.31 + 1.1));
        float pulse = (1.0 - uEye0.w) + uEye0.w * wave;
        vec2 ep = vec2(uEye1.x, uEye1.y);
        vec2 asp = vec2(aspect, 1.0);
        float rdist = length((uv - ep) * asp) / max(0.02, uEye1.z);
        float roi = 1.0 - smoothstep(0.85, 1.0, rdist);
        int mode = int(uHatch.w + 0.5);
        float gain = uEye0.y * pulse * uEye0.x;

        if (mode == 0) {
            // auto_luma_roi: amplify compact specular glints on dark chitin + subtle twin-eye hotspots
            float glinty = smoothstep(0.10, 0.45, lum) * (1.0 - smoothstep(0.18, 0.50, bgLuma)) * charGate;
            col += uEyeColor.rgb * glinty * roi * gain * 0.35;
            // real specular glints on dark chitin pulse (cryptomatte-gated when available)
            float chitinGlint = smoothstep(0.08, 0.42, lum) * charGate * roi;
            col += uEyeColor.rgb * chitinGlint * gain * 0.30;
        } else if (mode == 1) {
            // macro_twin: compound wet speculars -- anterior median pair + smaller lateral pair
            float acc = 0.0;
            vec3 irisAcc = vec3(0.0);
            for (int e = 0; e < 4; e++) {
                float sgn = (e == 0 || e == 2) ? -1.0 : 1.0;
                float lateral = e < 2 ? 0.0 : 1.0;
                float ex = sgn * mix(0.30, 0.62, lateral) * uEye1.z;
                float ey = mix(0.06, -0.10, lateral) * uEye1.z;
                vec2 eyeC = ep + vec2(ex, ey) / asp;
                float er = uEye1.z * mix(0.20, 0.115, lateral);
                float ed = length((uv - eyeC) * asp) / max(0.004, er);
                // iris: colored emissive ring
                float ring = smoothstep(1.05, 0.82, ed) - smoothstep(0.62, 0.30, ed);
                irisAcc += uEyeColor.rgb * ring * 0.9;
                // wet catchlight crescent, upper-left
                vec2 cdir = normalize(vec2(-0.5, 0.62));
                vec2 luv = (uv - eyeC) * asp / max(0.004, er);
                float cres = pow(max(0.0, dot(normalize(luv + vec2(1e-4)), cdir)), 6.0) * smoothstep(0.95, 0.45, ed);
                acc += cres * 1.4 + exp(-ed * ed * 1.8) * 0.35;
            }
            col += (uEyeColor.rgb * acc + irisAcc) * gain * roi;
        } else {
            // glint_only: strictly amplify existing specular/emission hotspots inside ROI
            float hot = smoothstep(0.35, 0.85, lum) * mix(1.0, charMask, hasId);
            col += uEyeColor.rgb * hot * roi * gain * 0.5;
        }
    }

    oColor = vec4(clamp(col, 0.0, 4.0), 1.0);
}
"""

SHD_ATMOSPHERE_FX = r"""// Film 304 Shot FX -- Stage B: Motivated Buzz-Lamp Flicker + Stylized Toon Coffee Steam
// inputs: 0 = beauty (post spider fx), 1 = depth, 2 = raw normalized beauty
uniform vec4 uTime;      // x: deterministic time (sec), y: frame
uniform vec4 uBuzz0;     // x: Buzzflicker, y: Buzzrate, z: Buzzdepth, w: Buzzradius
uniform vec4 uBuzz1;     // x: Buzzposx, y: Buzzposy, z/w: reserved
uniform vec4 uBuzzColor; // rgb: Buzzcolor
uniform vec4 uSteam0;    // x: Steamamt, y: Steamposx, z: Steamposy, w: Steamscale
uniform vec4 uSteam1;    // x: Steamspeed, y: Steamcurl, z: Steamink, w: reserved
layout(location = 0) out vec4 oColor;

float luma(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
float hash12(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash12(i), hash12(i + vec2(1.0, 0.0)), f.x),
               mix(hash12(i + vec2(0.0, 1.0)), hash12(i + vec2(1.0, 1.0)), f.x), f.y);
}
float fbm(vec2 p) {
    float v = 0.0;
    float a = 0.5;
    for (int i = 0; i < 4; i++) {
        v += a * vnoise(p);
        p = p * 2.03 + vec2(17.3, 9.1);
        a *= 0.5;
    }
    return v;
}

void main() {
    vec2 uv = vUV.st;
    vec4 src = texture(sTD2DInputs[0], uv);
    vec3 col = max(src.rgb, vec3(0.0));
    ivec2 tsz = textureSize(sTD2DInputs[0], 0);
    float aspect = float(tsz.x) / max(1.0, float(tsz.y));
    float lum = luma(col);
    float t = uTime.x;

    // ---- 1. Motivated buzz-lamp flicker (authentic ~11 Hz ballast waveform) ----
    float mains = sin(t * 6.28318 * uBuzz0.y);
    float jitter = sin(t * 6.28318 * uBuzz0.y * 2.09 + 0.7) * 0.45;
    float dip = -pow(0.5 + 0.5 * sin(t * 3.7 + sin(t * 1.9)), 6.0) * 0.65;
    float flickerDelta = (mains * 0.55 + jitter + dip) * uBuzz0.z;

    if (uBuzz0.x > 0.001) {
        vec2 bp = vec2(uBuzz1.x, uBuzz1.y);
        float bd = length((uv - bp) * vec2(aspect, 1.0)) / max(0.05, uBuzz0.w);
        float pool = exp(-bd * bd * 1.6);
        float midtone = smoothstep(0.03, 0.25, lum) * (1.0 - smoothstep(0.88, 1.05, lum));
        float w = pool * midtone;
        col += uBuzzColor.rgb * uBuzz0.x * w * (1.0 + flickerDelta) * 0.22;
        col += col * flickerDelta * pool * uBuzz0.x;
    }

    // ---- 2. Stylized toon coffee steam ----
    if (uSteam0.x > 0.001) {
        vec2 origin = vec2(uSteam0.y, uSteam0.z);
        vec2 p = (uv - origin) * vec2(aspect, 1.0) / max(0.05, uSteam0.w);
        if (p.y > -0.15 && p.y < 1.25) {
            float rise = t * uSteam1.x;
            float d = 0.0;
            for (int k = 0; k < 3; k++) {
                float fk = float(k);
                float xoff = (fk - 1.0) * 0.30;
                // rising wavy ribbon centerline with FBM domain warp
                float wav = sin(p.y * 5.2 + rise * 2.4 + fk * 2.1) * 0.10
                          + (fbm(vec2(p.y * 2.6 - rise * 1.7, fk * 7.7)) - 0.5) * uSteam1.y * 0.42;
                float cx = xoff + wav * (0.25 + p.y * 0.9);
                float rw = 0.085 + p.y * 0.16; // widening ribbon with height
                float rd = abs(p.x - cx);
                float body = smoothstep(rw, rw * 0.35, rd);
                // inner turbulence erodes the ribbon
                float turb = fbm(vec2(p.x * 3.0 + fk * 3.3, p.y * 3.4 - rise * 2.2));
                body *= smoothstep(0.28, 0.62, turb + body * 0.35);
                // tapered base & dissolving top
                body *= smoothstep(0.0, 0.14, p.y) * (1.0 - smoothstep(0.62, 1.15, p.y));
                d += body * (1.0 - fk * 0.22);
            }
            d = clamp(d, 0.0, 1.0) * uSteam0.x;
            // crisp 3-step anime toon bands with anti-aliased edges
            float dq = floor(d * 3.0 + 0.35) / 3.0;
            float aaB = fwidth(d) * 2.0 + 0.015;
            float dToon = mix(dq, d, smoothstep(0.0, aaB, abs(d - dq)));
            // thin darker warm-taupe contour silhouette band where density gradient peaks
            float inkBand = smoothstep(0.18, 0.30, d) * (1.0 - smoothstep(0.34, 0.55, d));
            // amber buzz-lamp backlight
            vec3 steamCol = (1.0 + flickerDelta * uBuzz0.x) * mix(vec3(0.95, 0.94, 0.92), uBuzzColor.rgb, 0.42);
            vec3 inkCol = vec3(0.32, 0.26, 0.22);
            vec3 steamFinal = mix(steamCol, inkCol, inkBand * uSteam1.z);
            float comp = clamp(dToon, 0.0, 1.0) * 0.85;
            col = mix(col, steamFinal, comp);
            col += steamCol * comp * 0.12; // gentle warm backlit screen
        }
    }

    oColor = vec4(clamp(col, 0.0, 4.0), 1.0);
}
"""

SHD_GRAPHIC_FX = r"""// Film 304 Shot FX -- Stage C: Impact Shake & Glints, Floor Chase Legibility, Frosted Glass
// inputs: 0 = beauty (post atmosphere fx), 1 = id_matte, 2 = depth
uniform vec4 uTime;    // x: deterministic time (sec), y: frame
uniform vec4 uImpact0; // x: Impactamt, y: Impactposx, z: Impactposy, w: Impactframe
uniform vec4 uImpact1; // x: Impactdur, y: Impactshake, z: Slamframe, w: Slamshake
uniform vec4 uChase;   // x: Chaseboost, y: Chasespeedlines, z/w: reserved
uniform vec4 uFrost0;  // x: Frostamt, y: Frostuseid, z: Frostblur, w: Frostbands
uniform vec4 uFrost1;  // x: Frostx0, y: Frosty0, z: Frostx1, w: Frosty1
layout(location = 0) out vec4 oColor;

float luma(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
float hash11(float p) { return fract(sin(p * 127.1) * 43758.5453); }

void main() {
    vec2 uv0 = vUV.st;
    ivec2 tsz = textureSize(sTD2DInputs[0], 0);
    vec2 texel = 1.0 / vec2(tsz);
    float aspect = float(tsz.x) / max(1.0, float(tsz.y));
    float t = uTime.x;
    float f = uTime.y;

    // ---- 1. Impact / door-slam camera impulse shake (computed on UV first) ----
    vec2 uv = uv0;
    float shakeAmp = 0.0;
    float shakeX = 0.0;
    float shakeY = 0.0;
    if (uImpact1.y > 0.001 && uImpact0.w >= 0.0) {
        float dt = (f - uImpact0.w) / 24.0;
        if (dt >= 0.0) {
            float s = exp(-dt * 10.0) * sin(dt * 48.0);
            shakeAmp += uImpact1.y * abs(s);
            shakeX += s * uImpact1.y * 0.012;
            shakeY += s * uImpact1.y * 0.007 * cos(dt * 31.0);
        }
    }
    if (uImpact1.w > 0.001 && uImpact1.z >= 0.0) {
        float dt2 = (f - uImpact1.z) / 24.0;
        if (dt2 >= 0.0) {
            float s2 = exp(-dt2 * 10.0) * sin(dt2 * 48.0);
            shakeAmp += uImpact1.w * abs(s2);
            shakeX -= s2 * uImpact1.w * 0.010;
            shakeY += s2 * uImpact1.w * 0.009 * sin(dt2 * 37.0);
        }
    }
    if (shakeAmp > 0.0005) {
        float zoom = clamp(1.0 - shakeAmp * 1.5, 0.85, 1.0);
        uv = (uv0 - 0.5) * zoom + 0.5 + vec2(shakeX, shakeY);
        uv = clamp(uv, vec2(0.0), vec2(1.0));
    }

    vec4 src = texture(sTD2DInputs[0], uv);
    vec3 col = max(src.rgb, vec3(0.0));
    float lum = luma(col);
    vec4 idSamp = texture(sTD2DInputs[1], uv);

    // ---- 2. Crash/smash impact glints (crisp anime starbursts + speed streaks + shard ticks) ----
    if (uImpact0.x > 0.001) {
        float env = 0.0;
        float dtg;
        if (uImpact0.w >= 0.0) {
            dtg = (f - uImpact0.w) / max(1.0, uImpact1.x);
            env = (dtg >= 0.0 && dtg <= 1.2) ? smoothstep(0.0, 0.12, dtg) * exp(-dtg * 2.8) : 0.0;
        } else {
            dtg = fract(t / 0.85) * 3.0;
            env = smoothstep(0.0, 0.12, dtg) * exp(-dtg * 2.8);
        }
        if (env > 0.003) {
            vec2 ip = vec2(uImpact0.y, uImpact0.z);
            vec2 asp = vec2(aspect, 1.0);
            float rot = dtg * 0.35;
            vec3 glintCol = vec3(0.0);
            // 3 clustered crisp anime starbursts
            for (int k = 0; k < 3; k++) {
                float fk = float(k);
                vec2 offk = vec2(hash11(fk * 3.7) - 0.5, hash11(fk * 9.1 + 2.0) - 0.5) * 0.16;
                vec2 lp = (uv - ip - offk) * asp;
                float r = length(lp);
                float a = atan(lp.y, lp.x) + rot + fk * 1.3;
                float points = k == 1 ? 6.0 : 4.0;
                float spikes = pow(abs(cos(a * points * 0.5)), 24.0);
                float rad = exp(-r * mix(26.0, 15.0, fract(fk * 0.37)));
                float core = exp(-r * r * 900.0) * 2.2;
                glintCol += vec3(1.0, 0.96, 0.82) * (spikes * rad * 1.5 + core) * mix(1.0, 0.55, fk / 2.0);
            }
            // radial comic speed-streaks
            vec2 lp2 = (uv - ip) * asp;
            float r2 = length(lp2);
            float a2 = atan(lp2.y, lp2.x) + rot * 0.5;
            float streaks = pow(abs(cos(a2 * 9.0)), 60.0) * smoothstep(0.30, 0.09, r2) * smoothstep(0.015, 0.06, r2);
            glintCol += vec3(1.0, 0.9, 0.66) * streaks * 0.8;
            // ceramic shard spark ticks
            float tick = pow(abs(cos(a2 * 5.0 + 1.7)), 90.0) * smoothstep(0.16, 0.05, r2);
            glintCol += vec3(1.0, 0.8, 0.5) * tick * 0.6;
            col += glintCol * env * uImpact0.x;
        }
    }

    // ---- 3. Floor-chase legibility & speed lines ----
    if (uChase.x > 0.001) {
        vec3 blur = vec3(0.0);
        blur += texture(sTD2DInputs[0], uv).rgb;
        blur += texture(sTD2DInputs[0], uv + vec2(texel.x * 2.0, 0.0)).rgb;
        blur += texture(sTD2DInputs[0], uv - vec2(texel.x * 2.0, 0.0)).rgb;
        blur += texture(sTD2DInputs[0], uv + vec2(0.0, texel.y * 2.0)).rgb;
        blur += texture(sTD2DInputs[0], uv - vec2(0.0, texel.y * 2.0)).rgb;
        blur /= 5.0;
        vec3 hi = col - blur;
        float mid = smoothstep(0.08, 0.22, lum) * (1.0 - smoothstep(0.72, 0.90, lum));
        float chaseW = 1.6;
        if (idSamp.a > 0.05) {
            // stronger micro-contrast on floor/props (idSamp.b), protect characters (idSamp.g)
            float floorMask = smoothstep(0.20, 0.65, idSamp.b);
            float chrProtect = 1.0 - smoothstep(0.20, 0.65, idSamp.g) * 0.75;
            chaseW = mix(1.6, 2.2, floorMask) * chrProtect;
        }
        col = min(col + hi * uChase.x * mid * chaseW, vec3(0.92) + col * 0.08);
    }
    if (uChase.y > 0.001) {
        vec2 sc = (uv - 0.5) * vec2(aspect, 1.0);
        float sr = length(sc);
        float border = smoothstep(0.52, 0.82, sr);
        float sa = atan(sc.y, sc.x);
        float streak = pow(abs(cos(sa * 14.0 + 0.6)), 40.0);
        float streak2 = pow(abs(cos(sa * 7.0 - 1.2)), 60.0);
        // dark-ink + warm-white accent streaks strictly in outer frame border
        col *= 1.0 - streak * border * uChase.y * 0.28;
        col += vec3(1.0, 0.94, 0.8) * streak2 * border * uChase.y * 0.10;
    }

    // ---- 4. Stylized frosted glass post-fx ----
    if (uFrost0.x > 0.001) {
        float m = 0.0;
        float frameEdge = 0.0;
        if (uFrost0.y > 0.5 && idSamp.a > 0.05) {
            // glass/door/window live in idSamp.r per exr_aov_unpacker bucket contract
            m = smoothstep(0.20, 0.70, idSamp.r);
            float rR = texture(sTD2DInputs[1], uv + vec2(texel.x * 2.0, 0.0)).r;
            float rL = texture(sTD2DInputs[1], uv - vec2(texel.x * 2.0, 0.0)).r;
            float rU = texture(sTD2DInputs[1], uv + vec2(0.0, texel.y * 2.0)).r;
            float rD = texture(sTD2DInputs[1], uv - vec2(0.0, texel.y * 2.0)).r;
            frameEdge = clamp(length(vec2(rR - rL, rU - rD)) * 2.5, 0.0, 1.0) * step(0.05, idSamp.a);
        } else {
            vec2 b0 = vec2(uFrost1.x, uFrost1.y);
            vec2 b1 = vec2(uFrost1.z, uFrost1.w);
            float bev = 0.012;
            float mx = smoothstep(b0.x, b0.x + bev, uv.x) * (1.0 - smoothstep(b1.x - bev, b1.x, uv.x));
            float my = smoothstep(b0.y, b0.y + bev, uv.y) * (1.0 - smoothstep(b1.y - bev, b1.y, uv.y));
            m = mx * my;
            // crisp 2px dark toon frame border
            float bx = abs(uv.x - (b0.x + b1.x) * 0.5) / max(0.001, (b1.x - b0.x) * 0.5);
            float by = abs(uv.y - (b0.y + b1.y) * 0.5) / max(0.001, (b1.y - b0.y) * 0.5);
            float rectD = max(bx, by);
            float px2 = max(texel.x, texel.y) * 2.0 / max(0.001, min(b1.x - b0.x, b1.y - b0.y) * 0.5);
            frameEdge = smoothstep(1.0 - px2 * 2.2, 1.0 - px2 * 0.8, rectD) * step(rectD, 1.0 + px2);
        }
        if (m > 0.001 || frameEdge > 0.001) {
            // 16-tap anisotropic frosted diffusion blur
            float rad = uFrost0.z * 12.0;
            vec3 acc = vec3(0.0);
            for (int i = 0; i < 16; i++) {
                float fi = float(i);
                float ang = fi * 2.39996; // golden angle poisson distribution
                float rr = sqrt((fi + 0.5) / 16.0);
                vec2 off = vec2(cos(ang), sin(ang) * 1.9) * rr * rad * texel; // vertical-weighted diffusion
                acc += texture(sTD2DInputs[0], clamp(uv + off, vec2(0.0), vec2(1.0))).rgb;
            }
            vec3 frostBlur = acc / 16.0;
            // cool-milky frosted glass veil -- shapes behind read as diffused silhouettes
            vec3 veil = vec3(0.84, 0.89, 0.93);
            vec3 frosted = mix(frostBlur, veil, 0.30);
            // crisp toon-stepped diagonal frost etch bands at 35 deg
            float a35 = radians(35.0);
            vec2 dirv = vec2(cos(a35), sin(a35));
            float coord = dot(gl_FragCoord.xy, dirv) / 26.0;
            float bands = fract(coord);
            float stepBand = floor(bands * 3.0) / 3.0;
            float sheen = mix(0.06, 0.22, stepBand) * uFrost0.w;
            float etchLine = 1.0 - smoothstep(0.0, 0.05, abs(bands - 0.5) - 0.028);
            frosted += vec3(1.0) * sheen * 0.5;
            frosted *= 1.0 - etchLine * uFrost0.w * 0.10;
            col = mix(col, frosted, m * uFrost0.x);
            // crisp dark door-pane frame contour matching Arnold contour ink weight
            col = mix(col, vec3(0.045, 0.045, 0.055), clamp(frameEdge, 0.0, 1.0) * uFrost0.x * 0.9);
        }
    }

    oColor = vec4(clamp(col, 0.0, 4.0), 1.0);
}
"""
