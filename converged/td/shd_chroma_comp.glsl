// Toggleable greenscreen / RGBA foreground layer compositor.
uniform vec4 uChroma0; // x enable, y rgba-layer mode, z hue min, w hue max
uniform vec4 uChroma1; // x sat min, y val min, z softness, w despill
uniform vec4 uChroma2; // x linear EXR tone map, y EV, z foreground valid, w Arnold contour-alpha CHR mode
layout(location = 0) out vec4 oColor;

vec3 rgb2hsv(vec3 c) {
    vec4 K = vec4(0.0, -1.0 / 3.0, 2.0 / 3.0, -1.0);
    vec4 p = mix(vec4(c.bg, K.wz), vec4(c.gb, K.xy), step(c.b, c.g));
    vec4 q = mix(vec4(p.xyw, c.r), vec4(c.r, p.yzx), step(p.x, c.r));
    float d = q.x - min(q.w, q.y);
    float e = 1.0e-10;
    return vec3(abs(q.z + (q.w - q.y) / (6.0 * d + e)), d / (q.x + e), q.x);
}

void main() {
    vec2 uv = vUV.st;
    vec4 bg = texture(sTD2DInputs[0], uv);
    if (uChroma0.x < 0.5 || uChroma2.z < 0.5) {
        oColor = bg;
        return;
    }
    vec4 fg = texture(sTD2DInputs[1], uv);
    float fgAlpha = clamp(fg.a, 0.0, 1.0);
    vec3 fc = max(fg.rgb, vec3(0.0)) * pow(2.0, uChroma2.y);
    if (uChroma0.y >= 0.5) {
        // RGBA layer-over mode
        float rawA = clamp(fg.a, 0.0, 1.0);
        float fgMax = max(fg.r, max(fg.g, fg.b));
        if (uChroma2.w > 0.5) {
            // Arnold contour_filter CHR_Beauty: RGB>0 is solid character on black; A is contour ink edge opacity only
            float bodyMask = smoothstep(0.00008, 0.00075, fgMax);
            fgAlpha = clamp(max(rawA, bodyMask), 0.0, 1.0);
            fc = max(fg.rgb, vec3(0.0)) * pow(2.0, uChroma2.y);
            if (uChroma2.x > 0.5) {
                fc = (fc * (2.51 * fc + 0.03)) / (fc * (2.43 * fc + 0.59) + 0.14);
                fc = pow(clamp(fc, 0.0, 1.0), vec3(1.0 / 2.2));
            }
            // crisp Arnold contour outline ink
            fc *= (1.0 - 0.90 * rawA);
        } else {
            // standard premultiplied RGBA layer (solid alpha)
            fgAlpha = rawA;
            vec3 straightFg = (rawA > 0.0005) ? (max(fg.rgb, vec3(0.0)) / rawA) : vec3(0.0);
            fc = straightFg * pow(2.0, uChroma2.y);
            if (uChroma2.x > 0.5) {
                fc = (fc * (2.51 * fc + 0.03)) / (fc * (2.43 * fc + 0.59) + 0.14);
                fc = pow(clamp(fc, 0.0, 1.0), vec3(1.0 / 2.2));
            }
        }
    } else {
        if (uChroma2.x > 0.5) {
            fc = (fc * (2.51 * fc + 0.03)) / (fc * (2.43 * fc + 0.59) + 0.14);
            fc = pow(clamp(fc, 0.0, 1.0), vec3(1.0 / 2.2));
        }
    }
    fg.rgb = clamp(fc, 0.0, 4.0);
    if (uChroma0.y < 0.5) {
        vec3 hsv = rgb2hsv(clamp(fg.rgb, 0.0, 1.0));
        float soft = max(uChroma1.z, 0.0001);
        float hueMask = smoothstep(uChroma0.z - soft, uChroma0.z + soft, hsv.x) * (1.0 - smoothstep(uChroma0.w - soft, uChroma0.w + soft, hsv.x));
        float satMask = smoothstep(uChroma1.x - soft, uChroma1.x + soft, hsv.y);
        float valMask = smoothstep(uChroma1.y - soft, uChroma1.y + soft, hsv.z);
        float greenMask = clamp(hueMask * satMask * valMask, 0.0, 1.0);
        float rbMax = max(fg.r, fg.b);
        float spill = max(fg.g - rbMax, 0.0);
        fg.g -= spill * uChroma1.w;
        fgAlpha = 1.0 - greenMask;
    }
    oColor = vec4(mix(bg.rgb, fg.rgb, clamp(fgAlpha, 0.0, 1.0)), 1.0);
}
