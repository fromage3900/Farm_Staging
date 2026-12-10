import csv
import json
import os
import re

STAGE_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
CONV_REPORT = os.path.join(STAGE_ROOT, "logs", "convergence_report.json")
SC_PROBE = os.path.join(STAGE_ROOT, "overnight_readiness", "logs", "sc012_sc026_probe.json")
OUT_CSV = os.path.join(STAGE_ROOT, "overnight_readiness", "shot_frame_audit.csv")
OUT_SUMMARY = os.path.join(STAGE_ROOT, "overnight_readiness", "shot_frame_audit_summary.json")

VFX_BEATS = {
    12: "HERO Spider reveal (eye throb + rim 0.85 + buzz-lamp)",
    13: "HERO Coffee pour (steam + lamp flicker)",
    17: "HERO Coffee pour (steam + lamp flicker)",
    21: "VFX Spider-eye flicker / chase",
    26: "VFX Crash/smash impact glints",
    35: "VFX Floor chase / spider path",
    38: "HERO Spider macro (gloss+hatch+eyes 2.0)",
    41: "VFX Frosted glass (transparency + contour)",
    43: "VFX Frosted glass (transparency + contour)",
    47: "VFX Frosted glass (transparency + contour)",
    48: "VFX Floor chase",
    54: "VFX Ceiling stalk halo risk",
    55: "VFX Floor chase",
    68: "STORYBOARD Long/multi-char beat check",
}

DUP_GROUPS = {
    "B_Scene24_KS.mb": "shot_24",
    "S_Scene24_YJJ.mb": "shot_24",
    "C_Scene38_PMB_003.mb": "shot_38",
    "S_Scene38_JCF.mb": "shot_38",
    "C_Scene39_PMB_002.mb": "shot_39",
    "S_Scene39_JCF.mb": "shot_39",
    "S_Scene39_YJJ.mb": "shot_39",
    "S_Scene56_KS.mb": "shot_56",
    "S_Scene56_YJJ.mb": "shot_56",
    "S_Scene57_KS.mb": "shot_57",
    "S_Scene57_YJJ.mb": "shot_57",
    "S_Scene60_YJJ(First).mb": "shot_60",
    "S_Scene60_YJJ(Second).mb": "shot_60",
    "B_Scene62_AC.mb": "shot_62",
    "S_Scene62_AC.mb": "shot_62",
    "S_Scene63_CRP.mb.mb": "shot_63",
    "S_Scene63_CRP_Revised.mb": "shot_63",
}

# Preferred deduplicated pick inside each duplicate group
SUPERSEDED = {
    "B_Scene24_KS.mb",
    "C_Scene38_PMB_003.mb",
    "C_Scene39_PMB_002.mb",
    "S_Scene39_YJJ.mb",
    "S_Scene56_KS.mb",
    "S_Scene57_KS.mb",
    "S_Scene60_YJJ(First).mb",
    "B_Scene62_AC.mb",
    "S_Scene63_CRP.mb.mb",
}


def guess_set(refs_list):
    joined = " ".join(refs_list).lower()
    has_off = "office" in joined
    has_br = "breakroom" in joined
    if has_off and has_br:
        return "Office+Breakroom"
    if has_off:
        return "Office"
    if has_br:
        return "Breakroom"
    return "Unknown/Local"


def calc_stats(item_list, baseline_marginal_min=8.87, opt_marginal_min=None):
    total_1s = sum(r["frames_1s"] for r in item_list)
    total_2s = sum(r["frames_2s"] for r in item_list)
    n = len(item_list)
    res = {
        "shot_count": n,
        "total_frames_1s": total_1s,
        "total_frames_2s": total_2s,
        "avg_frames_1s": round(total_1s / n, 2) if n else 0,
        "avg_frames_2s": round(total_2s / n, 2) if n else 0,
        "baseline_8_87m": {
            "hours_1s_1machine": round(total_1s * baseline_marginal_min / 60.0, 1),
            "hours_2s_1machine": round(total_2s * baseline_marginal_min / 60.0, 1),
            "hours_1s_4machines": round(total_1s * baseline_marginal_min / 60.0 / 4.0, 1),
            "hours_2s_4machines": round(total_2s * baseline_marginal_min / 60.0 / 4.0, 1),
            "hours_2s_6machines": round(total_2s * baseline_marginal_min / 60.0 / 6.0, 1),
            "hours_2s_8machines": round(total_2s * baseline_marginal_min / 60.0 / 8.0, 1),
        },
    }
    if opt_marginal_min is not None:
        res["measured_opt_min"] = opt_marginal_min
        res["optimized"] = {
            "hours_1s_1machine": round(total_1s * opt_marginal_min / 60.0, 1),
            "hours_2s_1machine": round(total_2s * opt_marginal_min / 60.0, 1),
            "hours_1s_4machines": round(total_1s * opt_marginal_min / 60.0 / 4.0, 1),
            "hours_2s_4machines": round(total_2s * opt_marginal_min / 60.0 / 4.0, 1),
            "hours_2s_6machines": round(total_2s * opt_marginal_min / 60.0 / 6.0, 1),
            "hours_2s_8machines": round(total_2s * opt_marginal_min / 60.0 / 8.0, 1),
        }
    return res


def main():
    with open(CONV_REPORT, "r", encoding="utf-8") as f:
        rep = json.load(f)
    with open(SC_PROBE, "r", encoding="utf-8") as f:
        extra = json.load(f)

    rows = []
    for s in rep["scenes"]:
        rel = s["scene"]
        if not rel.startswith("scenes/Spline animation/"):
            continue
        bn = os.path.basename(rel)
        m = re.search(r"(?:Scene|Sceen)(\d+)", bn, re.I)
        num = int(m.group(1)) if m else 999
        meta = s["metadata"]
        pmin = meta.get("playback_min")
        pmax = meta.get("playback_max")
        rmin = meta.get("render_start")
        rmax = meta.get("render_end")
        pf = int(round(pmax - pmin)) + 1 if (pmin is not None and pmax is not None and pmax >= pmin) else 0
        f2 = (pf + 1) // 2 if pf > 0 else 0
        rf = int(round(rmax - rmin)) + 1 if (rmin is not None and rmax is not None and rmax >= rmin) else 0
        cat = "Blocking" if bn.startswith("B_") else ("Layout" if bn.startswith("L_") else "Spline/Clean")
        refs = [r.get("raw_path", "") for r in s.get("all_refs_sample", []) if r.get("node_type") == "reference"]
        local_cams = sum(1 for c in meta.get("non_default_cameras", []) if not c.get("referenced"))
        rows.append({
            "shot_num": num,
            "scene_file": bn,
            "source_location": "Render_Farm_Proyect.zip",
            "category": cat,
            "set_guess": guess_set(refs),
            "play_min": pmin,
            "play_max": pmax,
            "frames_1s": pf,
            "frames_2s": f2,
            "render_min": rmin,
            "render_max": rmax,
            "render_range_stale": (rf != pf),
            "local_cam_count": local_cams,
            "duplicate_group": DUP_GROUPS.get(bn, ""),
            "vfx_beat": VFX_BEATS.get(num, ""),
        })

    for ex in extra:
        if not ex.get("exists"):
            continue
        bn = os.path.basename(ex["scene"])
        num = 12 if ex["tag"] == "SC012" else 26
        pmin = ex.get("playback_min")
        pmax = ex.get("playback_max")
        rmin = ex.get("render_start")
        rmax = ex.get("render_end")
        pf = int(round(pmax - pmin)) + 1 if (pmin is not None and pmax is not None and pmax >= pmin) else 0
        f2 = (pf + 1) // 2 if pf > 0 else 0
        rf = int(round(rmax - rmin)) + 1 if (rmin is not None and rmax is not None and rmax >= rmin) else 0
        local_cams = sum(1 for c in ex.get("cameras", []) if not c.get("referenced"))
        rows.append({
            "shot_num": num,
            "scene_file": bn,
            "source_location": ex["scene"],
            "category": "Hero/External_NotInZip",
            "set_guess": guess_set(ex.get("refs", [])),
            "play_min": pmin,
            "play_max": pmax,
            "frames_1s": pf,
            "frames_2s": f2,
            "render_min": rmin,
            "render_max": rmax,
            "render_range_stale": (rf != pf),
            "local_cam_count": local_cams,
            "duplicate_group": "",
            "vfx_beat": VFX_BEATS.get(num, ""),
        })

    rows.sort(key=lambda r: (r["shot_num"], r["scene_file"]))

    fieldnames = [
        "shot_num", "scene_file", "source_location", "category", "set_guess",
        "play_min", "play_max", "frames_1s", "frames_2s",
        "render_min", "render_max", "render_range_stale",
        "local_cam_count", "duplicate_group", "vfx_beat",
    ]
    with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

    dedup = [r for r in rows if r["scene_file"] not in SUPERSEDED]
    clean_spline = [r for r in rows if r["category"] in ("Spline/Clean", "Hero/External_NotInZip") and r["scene_file"] not in SUPERSEDED]
    vfx14 = [r for r in dedup if r["shot_num"] in VFX_BEATS]
    extra6_nums = {1, 3, 8, 18, 50, 65}
    hero20 = [r for r in dedup if r["shot_num"] in VFX_BEATS or r["shot_num"] in extra6_nums][:20]

    outliers_120 = [r for r in rows if r["frames_1s"] > 120]
    summary = {
        "sc68_check": next((r for r in rows if r["shot_num"] == 68), None),
        "true_gt120_outliers": [{"scene": r["scene_file"], "shot_num": r["shot_num"], "frames_1s": r["frames_1s"], "frames_2s": r["frames_2s"], "vfx": r["vfx_beat"]} for r in outliers_120],
        "stale_render_range_count": sum(1 for r in rows if r["render_range_stale"]),
        "sets": {
            "all_76_files": calc_stats(rows),
            "dedup_with_missing_blocking_67": calc_stats(dedup),
            "dedup_clean_spline_62": calc_stats(clean_spline),
            "vfx_14_beats": calc_stats(vfx14),
            "hero_20_slice": calc_stats(hero20),
        },
        "vfx_14_rows": vfx14,
    }
    with open(OUT_SUMMARY, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print("FRAME_AUDIT_DONE", json.dumps({k: v["shot_count"] for k, v in summary["sets"].items()}), flush=True)


if __name__ == "__main__":
    main()
