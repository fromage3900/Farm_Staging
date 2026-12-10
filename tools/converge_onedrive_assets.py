"""Converge the 2026-12-10 OneDrive download (+ canon OneDrive mirror rigs/props) into X:/Farm_Staging/converged.

Additive only, except one newer-wins replacement (the old copy is archived first, never deleted).
Driven by logs/onedrive_convergence.json (output of tools/verify_onedrive_convergence.py).
Writes logs/onedrive_convergence_ledger.json describing the disposition of every OneDrive file that is
not byte-identical in place.

Usage: python tools/converge_onedrive_assets.py [--dry-run]
"""
import json
import os
import shutil
import sys
import time
import zipfile
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace("\\", "/")
CONVERGED = ROOT + "/converged"
SUPERSEDED = ROOT + "/_superseded"
ONEDRIVE = ROOT + "/_onedrive_20261210/VFX & Postproduction"
ROOT_ZIP = ONEDRIVE + "/Render_Farm_Proyect.zip"
REPORT = ROOT + "/logs/onedrive_convergence.json"
LEDGER = ROOT + "/logs/onedrive_convergence_ledger.json"
CANON = "F:/film-304-canon-onedrive"
TAKEHOME = "F:/Render_Farm_Proyect_TakeHome_20261209/Render_Farm_Proyect"
DRY = "--dry-run" in sys.argv

# Root-zip scene files that differ from converged: explicit disposition (decided from zip mtimes + content probes).
SCENE_DISPOSITION = {
    "scenes/Refrences/C_SpiderWalk_SuperSlow_PMB_003.mb": (
        "replace_newer",
        "OneDrive root zip copy is newer (2026-12-09 19:36 vs 08:05); old converged copy archived to _superseded."),
    "scenes/Refrences/S_Breakroom_AiToonShaded_v002_20261203.mb": (
        "archive_variant",
        "Geometry/lights/cameras/texture set identical to converged master (269 meshes, 232 textures, probed). Root-zip copy "
        "only adds 5 render-setup lighting-look layers and drops 9 static O_Counter_KS keys. Converged keeps the repathed, "
        "AOV-cleaned, render-proven master; the variant is archived under scenes/Refrences/_onedrive_variants."),
    "scenes/Refrences/C_Guy.mb": (
        "keep_converged_newer", "Converged copy is newer (2026-12-09 10:04 vs zip 08:05)."),
    "scenes/Refrences/S_OfficeScene01_AiToonShaded.mb": (
        "keep_converged_newer", "Converged copy derives from the newer 2026-12-09 09:23 master (zip copy is 08:41), repathed + AOV-cleaned."),
    "scenes/Spline animation/S_Scene1_JCF.mb": (
        "keep_converged_newer", "Converged copy is newer (2026-12-09 10:23 vs zip 08:03)."),
}

# Rigs / props referenced by shots but absent from every Render_Farm_Proyect.zip; taken from the team's canon OneDrive mirror.
CANON_COPIES = [
    (CANON + "/Rigs/Co-Workers/David_Rig_v1.51/David_Rig_v1.51.mb", "scenes/Refrences/David_Rig_v1.51.mb",
     "Character rig referenced by S_Sceen46/47/49/50_OSC; not toon-shaded (0 aiToon nodes) - flagged for owner."),
    (CANON + "/Rigs/Co-Workers/David_Rig_v1.51/Textures/DavidShoes_Texture.png", "sourceimages/TexturesDavid/DavidShoes_Texture.png", "David rig texture."),
    (TAKEHOME + "/scenes/Refrences/canonical/P_RigMop_KMP.ma", "scenes/Refrences/P_RigMop_KMP.ma",
     "Mop rig referenced by S_Scene64-69 (same bytes as canon OneDrive Rigs/R_Mop_KMP)."),
    (CANON + "/3D Models/Maya Files/P_Laptop_KS.ma", "scenes/Refrences/P_Laptop_KS.ma", "Prop referenced by S_Scene19/21/22/24."),
    (CANON + "/3D Models/Maya Files/O_CoffeeMugLarge_ZMJ.ma", "scenes/Refrences/O_CoffeeMugLarge_ZMJ.ma", "Prop referenced by S_Scene18_EF."),
    (CANON + "/3D Models/FBX Files/P_Swatter_KS.fbx", "scenes/Refrences/P_Swatter_KS.fbx", "Prop referenced by S_Scene20/33/43/58/59/60."),
    (CANON + "/3D Models/FBX Files/P_BugSpray_KS.fbx", "scenes/Refrences/P_BugSpray_KS.fbx", "Prop referenced by S_Scene63_CRP_Revised."),
    (CANON + "/3D Models/FBX Files/P_ Lighter_KMP.fbx", "scenes/Refrences/P_ Lighter_KMP.fbx", "Prop referenced by S_Scene63_CRP_Revised."),
]
CANON_DIR_COPIES = [
    (CANON + "/Rigs/Co-Workers/David_Rig_v1.51/Textures/David_Skin_Texture", "sourceimages/TexturesDavid/David_Skin_Texture", "David rig skin textures."),
]


def crc_file(p):
    c = 0
    with open(p, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            c = zlib.crc32(b, c)
    return "%08x" % (c & 0xFFFFFFFF)


def copy_file(src, dst, ledger, action, reason):
    entry = {"action": action, "src": src.replace("\\", "/"), "dst": dst.replace("\\", "/"), "reason": reason}
    if not os.path.isfile(src):
        entry["status"] = "SOURCE_MISSING"
        ledger.append(entry)
        return
    entry["size"] = os.path.getsize(src)
    if os.path.isfile(dst) and os.path.getsize(dst) == entry["size"] and crc_file(dst) == crc_file(src):
        entry["status"] = "already_present_identical"
    elif os.path.exists(dst):
        entry["status"] = "DEST_EXISTS_DIFFERENT_NOT_OVERWRITTEN"
    else:
        if not DRY:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            entry["crc"] = crc_file(dst)
        entry["status"] = "copied" if not DRY else "would_copy"
    ledger.append(entry)


def main():
    rep = json.load(open(REPORT, encoding="utf-8"))
    rows = rep["zips"]["root_newest"]["not_identical_in_place"]
    zf = zipfile.ZipFile(ROOT_ZIP)
    by_rel = {}
    for info in zf.infolist():
        if info.is_dir():
            continue
        parts = info.filename.split("/")
        while parts and parts[0] == "Render_Farm_Proyect":
            parts = parts[1:]
        by_rel["/".join(parts)] = info
    ledger = []

    for r in rows:
        rel = r["rel"]
        info = by_rel[rel]
        dst = CONVERGED + "/" + rel
        low = rel.lower()
        if r["converged"] == "absent":
            entry = {"action": "add_from_onedrive_root_zip", "rel": rel, "size": info.file_size, "dst": dst,
                     "reason": "Present only in the newest OneDrive Render_Farm_Proyect.zip."}
            if os.path.exists(dst):
                entry["status"] = "DEST_EXISTS_NOT_OVERWRITTEN"
            else:
                if not DRY:
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with zf.open(info) as s, open(dst, "wb") as d:
                        shutil.copyfileobj(s, d)
                    mt = time.mktime(info.date_time + (0, 0, -1))
                    os.utime(dst, (mt, mt))
                    entry["crc_ok"] = (crc_file(dst) == "%08x" % info.CRC)
                entry["status"] = "copied" if not DRY else "would_copy"
            ledger.append(entry)
        elif low.endswith((".tx", ".swatch")):
            ledger.append({"action": "keep_converged_derived_cache", "rel": rel, "status": "no_change",
                           "reason": "Auto-generated .tx / swatch cache; every source texture in the zip is byte-identical in converged."})
        elif rel in SCENE_DISPOSITION:
            action, reason = SCENE_DISPOSITION[rel]
            entry = {"action": action, "rel": rel, "reason": reason, "zip_size": info.file_size, "zip_mtime": r["zip_mtime"]}
            if action == "replace_newer":
                arch = SUPERSEDED + "/" + os.path.dirname(rel) + "/" + os.path.splitext(os.path.basename(rel))[0] + "__pre_onedrive_20261210" + os.path.splitext(rel)[1]
                entry["archived_old_to"] = arch
                if not DRY:
                    os.makedirs(os.path.dirname(arch), exist_ok=True)
                    if not os.path.exists(arch):
                        shutil.copy2(dst, arch)
                    if crc_file(arch) != crc_file(dst) and os.path.getsize(dst) != info.file_size:
                        raise RuntimeError("archive verification failed for " + rel)
                    with zf.open(info) as s, open(dst + ".tmp_onedrive", "wb") as d:
                        shutil.copyfileobj(s, d)
                    if crc_file(dst + ".tmp_onedrive") != "%08x" % info.CRC:
                        raise RuntimeError("crc mismatch extracting " + rel)
                    os.replace(dst + ".tmp_onedrive", dst)
                entry["status"] = "replaced" if not DRY else "would_replace"
            elif action == "archive_variant":
                var = (CONVERGED + "/" + os.path.dirname(rel) + "/_onedrive_variants/" + os.path.splitext(os.path.basename(rel))[0]
                       + "__onedrive_root_20261209_1602_lighting_looks" + os.path.splitext(rel)[1])
                entry["variant_path"] = var
                if os.path.exists(var):
                    entry["status"] = "variant_already_present"
                else:
                    if not DRY:
                        os.makedirs(os.path.dirname(var), exist_ok=True)
                        with zf.open(info) as s, open(var, "wb") as d:
                            shutil.copyfileobj(s, d)
                        entry["crc_ok"] = (crc_file(var) == "%08x" % info.CRC)
                    entry["status"] = "variant_archived" if not DRY else "would_archive"
            else:
                entry["status"] = "no_change"
            ledger.append(entry)
        else:
            ledger.append({"action": "UNDECIDED", "rel": rel, "status": "NEEDS_REVIEW", "converged": r["converged"]})

    docs_dst = CONVERGED + "/docs/onedrive_vfx_postproduction"
    for r, ds, fs in os.walk(ONEDRIVE):
        for fn in fs:
            if fn.lower().endswith((".zip", ".url")):
                continue
            src = os.path.join(r, fn)
            rel = os.path.relpath(src, ONEDRIVE).replace("\\", "/")
            copy_file(src, docs_dst + "/" + rel, ledger, "add_onedrive_doc", "Team render-layer README / toon shader guide / Nuke base comp / render-layer template.")

    for src, rel, reason in CANON_COPIES:
        copy_file(src, CONVERGED + "/" + rel, ledger, "add_from_canon_onedrive_mirror", reason)
    for src_dir, rel_dir, reason in CANON_DIR_COPIES:
        for r, ds, fs in os.walk(src_dir):
            if ".mayaswatches" in r.lower():
                continue
            for fn in fs:
                src = os.path.join(r, fn)
                rel = rel_dir + "/" + os.path.relpath(src, src_dir).replace("\\", "/")
                copy_file(src, CONVERGED + "/" + rel, ledger, "add_from_canon_onedrive_mirror", reason)

    counts = {}
    for e in ledger:
        k = e["action"] + ":" + e["status"]
        counts[k] = counts.get(k, 0) + 1
    out = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "dry_run": DRY, "counts": counts, "entries": ledger}
    if not DRY:
        with open(LEDGER, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2)
    print(json.dumps(counts, indent=1))
    bad = [e for e in ledger if e["status"] in ("SOURCE_MISSING", "NEEDS_REVIEW", "DEST_EXISTS_DIFFERENT_NOT_OVERWRITTEN", "DEST_EXISTS_NOT_OVERWRITTEN") or e.get("crc_ok") is False]
    for e in bad:
        print("ATTENTION", json.dumps(e)[:300])
    print("LEDGER", LEDGER if not DRY else "(dry run)")


if __name__ == "__main__":
    main()
