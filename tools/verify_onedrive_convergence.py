"""Verify every file inside the OneDrive 'VFX & Postproduction' download is present in the converged farm project.

Read-only. Compares each entry of the three nested Render_Farm_Proyect.zip archives (and the loose
docs) against X:/Farm_Staging/converged and X:/Farm_Staging/baseline by CRC32 + size.

Usage: python tools/verify_onedrive_convergence.py --onedrive-dir <extracted 'VFX & Postproduction'> --out logs/onedrive_convergence.json
"""
import argparse
import collections
import json
import os
import zipfile
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONVERGED = os.path.join(ROOT, "converged")
BASELINE = os.path.join(ROOT, "baseline")
INNER_ZIPS = [
    ("root_newest", "Render_Farm_Proyect.zip"),
    ("render_Farm", os.path.join("render_Farm", "Render_Farm_Proyect.zip")),
    ("render_Farm_old", os.path.join("render_Farm", "old", "Render_Farm_Proyect.zip")),
]
IGNORE_BASENAMES = {"thumbs.db", "desktop.ini", ".ds_store"}


def crc_of(path, _cache={}):
    key = os.path.normcase(path)
    if key not in _cache:
        c = 0
        with open(path, "rb") as f:
            while True:
                b = f.read(1 << 20)
                if not b:
                    break
                c = zlib.crc32(b, c)
        _cache[key] = c & 0xFFFFFFFF
    return _cache[key]


def index_tree(root):
    """size -> [abs paths], relpath(lower) -> abs path"""
    by_size = collections.defaultdict(list)
    by_rel = {}
    for r, ds, fs in os.walk(root):
        for fn in fs:
            p = os.path.join(r, fn)
            try:
                sz = os.path.getsize(p)
            except OSError:
                continue
            by_size[sz].append(p)
            by_rel[os.path.relpath(p, root).replace("\\", "/").lower()] = p
    return by_size, by_rel


def strip_prefix(name):
    parts = name.split("/")
    while parts and parts[0] == "Render_Farm_Proyect":
        parts = parts[1:]
    return "/".join(parts)


def find_identical(size, crc, by_size):
    for p in by_size.get(size, ()):
        if crc_of(p) == crc:
            return p
    return None


def classify(rel, size, crc, tree_root, by_size, by_rel):
    p = by_rel.get(rel.lower())
    if p is not None:
        if os.path.getsize(p) == size and crc_of(p) == crc:
            return "identical_in_place", p
        other = find_identical(size, crc, by_size)
        if other:
            return "path_differs_but_identical_copy_elsewhere", other
        return "same_path_different_content", p
    other = find_identical(size, crc, by_size)
    if other:
        return "identical_elsewhere", other
    return "absent", None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--onedrive-dir", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    conv_size, conv_rel = index_tree(CONVERGED)
    base_size, base_rel = index_tree(BASELINE)

    report = {"onedrive_dir": args.onedrive_dir.replace("\\", "/"), "zips": {}, "loose_files": []}
    for tag, relzip in INNER_ZIPS:
        zp = os.path.join(args.onedrive_dir, relzip)
        zf = zipfile.ZipFile(zp)
        counts = collections.Counter()
        rows = []
        for info in zf.infolist():
            if info.is_dir():
                continue
            rel = strip_prefix(info.filename)
            if not rel or os.path.basename(rel).lower() in IGNORE_BASENAMES:
                counts["ignored_os_junk"] += 1
                continue
            c_status, c_path = classify(rel, info.file_size, info.CRC, CONVERGED, conv_size, conv_rel)
            b_status, b_path = classify(rel, info.file_size, info.CRC, BASELINE, base_size, base_rel)
            counts["converged:" + c_status] += 1
            counts["baseline:" + b_status] += 1
            if c_status not in ("identical_in_place",):
                rows.append({
                    "rel": rel, "size": info.file_size, "crc": "%08x" % info.CRC,
                    "zip_mtime": "%04d-%02d-%02d %02d:%02d:%02d" % info.date_time,
                    "converged": c_status,
                    "converged_path": (c_path or "").replace("\\", "/"),
                    "converged_size": os.path.getsize(c_path) if c_path else None,
                    "baseline": b_status,
                })
        report["zips"][tag] = {
            "zip": relzip.replace("\\", "/"),
            "file_count": sum(1 for i in zf.infolist() if not i.is_dir()),
            "counts": dict(sorted(counts.items())),
            "not_identical_in_place": rows,
        }
        print(tag, json.dumps(dict(sorted(counts.items()))), flush=True)

    for r, ds, fs in os.walk(args.onedrive_dir):
        for fn in fs:
            if fn.lower().endswith(".zip"):
                continue
            p = os.path.join(r, fn)
            rel = os.path.relpath(p, args.onedrive_dir).replace("\\", "/")
            sz = os.path.getsize(p)
            crc = crc_of(p)
            hit = find_identical(sz, crc, conv_size)
            report["loose_files"].append({"rel": rel, "size": sz, "converged_copy": (hit or "").replace("\\", "/")})
            print("loose", rel, "->", hit or "ABSENT", flush=True)

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print("WROTE", args.out)


if __name__ == "__main__":
    main()
