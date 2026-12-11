import json
import math
import os
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
VALIDATION = os.path.join(ROOT, "sprinkler_validation.json")
OUT = os.path.join(ROOT, "Film304_SC067_Sprinkler_contact_sheet.png")
PANEL_W = 560
PANEL_H = 470
TITLE_H = 54
MARGIN = 24
AA = 2
BG = (15, 19, 24)
PANEL_BG = (18, 24, 30)
TEXT = (220, 230, 238)
MUTED = (130, 148, 162)
FLOOR = (69, 84, 94)
HEAD = (238, 244, 248)
WATER = (139, 199, 245)
SPLASH = (198, 234, 255)
WET = (78, 197, 220)
AZ = math.radians(28.0)
COS = math.cos(AZ)
SIN = math.sin(AZ)


def project(p):
    x, y, z = p
    u = x * COS + z * SIN
    d = -x * SIN + z * COS
    v = y + 0.16 * d
    return u, v, d


def font(size, bold=False):
    candidates = [
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def main():
    with open(VALIDATION, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    frames = ["131", "151", "171"]
    all_uv = []
    for frame in frames:
        for stream in ("water", "splash", "wet"):
            for pt in data["samples"][frame][stream]["points"]:
                u, v, d = project(pt["p"])
                all_uv.append((u, v))
    all_uv.extend([project((0, 0, 0))[:2], project((0, 2.7, 0))[:2], project((2.5, 0, 2.0))[:2], project((-2.5, 0, -2.0))[:2]])
    minu = min(x[0] for x in all_uv) - 0.35
    maxu = max(x[0] for x in all_uv) + 0.35
    minv = min(x[1] for x in all_uv) - 0.20
    maxv = max(x[1] for x in all_uv) + 0.25
    scale = min((PANEL_W - 2 * MARGIN) / max(0.1, maxu - minu),
                (PANEL_H - 78) / max(0.1, maxv - minv))

    def xy(panel_x, p):
        u, v, d = project(p)
        return (panel_x + MARGIN + (u - minu) * scale,
                TITLE_H + 38 + (maxv - v) * scale)

    image = Image.new("RGB", (PANEL_W * 3, PANEL_H + TITLE_H), BG)
    draw = ImageDraw.Draw(image)
    title_font = font(20)
    label_font = font(16)
    small_font = font(12)
    draw.text((18, 15), "Film304 SC067 Sprinkler — local metric Y-up geometry motion sample", fill=TEXT, font=title_font)
    draw.text((PANEL_W * 3 - 255, 18), "frames 131 / 151 / 171 · no plate · no camera fit", fill=MUTED, font=small_font)

    for pi, frame in enumerate(frames):
        x0 = pi * PANEL_W
        overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
        od = ImageDraw.Draw(overlay)
        od.rectangle((x0 + 8, TITLE_H + 4, x0 + PANEL_W - 8, TITLE_H + PANEL_H - 6),
                     fill=PANEL_BG + (255,), outline=(45, 57, 68, 255))
        # floor depth edges and center line
        for z, alpha in ((-2.3, 130), (0.0, 170), (2.3, 130)):
            p0 = xy(x0, (-3.2, 0, z))
            p1 = xy(x0, (3.2, 0, z))
            od.line((p0, p1), fill=FLOOR + (alpha,), width=2)
        # head marker and vertical reference
        head2 = xy(x0, (0, 2.7, 0))
        floor2 = xy(x0, (0, 0, 0))
        od.line((head2, floor2), fill=(92, 108, 120, 95), width=1)
        od.ellipse((head2[0]-5, head2[1]-5, head2[0]+5, head2[1]+5), fill=HEAD + (230,))
        od.text((head2[0]+8, head2[1]-8), "head 2.7 m", fill=MUTED + (255,), font=small_font)

        def draw_curves(stream, color, width_scale, alpha_scale):
            sample = data["samples"][frame][stream]
            pts = sample["points"]
            for prim in sample["prims"]:
                for a, b in zip(prim[:-1], prim[1:]):
                    pa = pts[a]
                    pb = pts[b]
                    xa, ya = xy(x0, pa["p"])
                    xb, yb = xy(x0, pb["p"])
                    # Subdivide only for display so the authored endpoint taper reads as a tapered streak.
                    steps = 7
                    for step in range(steps):
                        ta = step / steps
                        tb = (step + 1) / steps
                        xa2 = xa + (xb - xa) * ta
                        ya2 = ya + (yb - ya) * ta
                        xb2 = xa + (xb - xa) * tb
                        yb2 = ya + (yb - ya) * tb
                        wa = (pa["width"] or 0.002)
                        wb = (pb["width"] or 0.002)
                        aa = (pa["Alpha"] or 0.0)
                        ab = (pb["Alpha"] or 0.0)
                        tm = (ta + tb) * 0.5
                        width = max(1, int(round((wa + (wb - wa) * tm) * width_scale)))
                        aval = aa + (ab - aa) * tm
                        alpha = max(45, min(235, int(255 * aval * alpha_scale)))
                        od.line((xa2, ya2, xb2, yb2), fill=color + (alpha,), width=width)

        draw_curves("water", WATER, 1450, 1.10)
        draw_curves("splash", SPLASH, 1550, 1.25)
        wet = data["samples"][frame]["wet"]
        for pt in wet["points"]:
            x, y = xy(x0, pt["p"])
            radius = max(2, int((pt["pscale"] or 0.04) * scale * 0.55))
            alpha = max(20, min(150, int(255 * (pt["Alpha"] or 0.0))))
            od.ellipse((x-radius, y-radius*0.35, x+radius, y+radius*0.35),
                       outline=WET + (alpha,), width=2)
            od.ellipse((x-1.5, y-1.5, x+1.5, y+1.5), fill=WET + (min(220, alpha+50),))
        image = Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")
        draw = ImageDraw.Draw(image)

        counts = []
        for stream in ("water", "splash", "wet"):
            sample = data["samples"][frame][stream]
            counts.append("%s %d" % (stream, len(sample["points"])))
        draw.text((x0 + 20, TITLE_H + 13), "frame " + frame, fill=TEXT, font=label_font)
        draw.text((x0 + 115, TITLE_H + 16), " · ".join(counts), fill=MUTED, font=small_font)
        if frame == "131":
            draw.text((x0 + 22, TITLE_H + PANEL_H - 38), "cut-in: solver time zero, no emitted geometry", fill=MUTED, font=small_font)
        else:
            draw.text((x0 + 22, TITLE_H + PANEL_H - 38), "pale streaks=water · bright arcs=splash · cyan rings=wet contacts", fill=MUTED, font=small_font)
    image.save(OUT)
    print("SC067_PREVIEW " + OUT.replace("\\", "/"))
    print("SC067_PREVIEW_SIZE %dx%d" % image.size)


if __name__ == "__main__":
    main()
