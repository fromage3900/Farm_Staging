"""Per-Shot Lineage SHA-256 Lock & Launcher Generator (Anti-Dec-2 Contamination Gate).

Computes SHA-256 digests for a shot scene + all referenced .ma/.mb files, writes
<shot>_LINEAGE_SHA256.json and a script-relative (%~dp0) launcher .bat that aborts
immediately on any hash mismatch before Maya/Render.exe runs.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def discover_refs_with_mayapy(scene_path, project_root, mayapy_exe):
    code = (
        "import json, os, maya.standalone; maya.standalone.initialize('python'); "
        "import maya.cmds as cmds; "
        f"cmds.workspace({project_root.replace(chr(92), '/')!r}, openWorkspace=True); "
        f"cmds.file({scene_path.replace(chr(92), '/')!r}, open=True, force=True, ignoreVersion=True, loadReferenceDepth='none'); "
        "refs=[]; "
        "\nfor r in cmds.ls(references=True) or []:\n"
        "  if r.endswith('sharedReferenceNode') or '_UNKNOWN_REF_NODE_' in r: continue\n"
        "  try: refs.append(cmds.referenceQuery(r, filename=True, withoutCopyNumber=True))\n"
        "  except Exception: pass\n"
        "print('REFS_JSON:' + json.dumps(refs)); os._exit(0)"
    )
    env = os.environ.copy()
    env["ARNOLD_DEFAULT_DENOISER"] = "0"
    proc = subprocess.run([mayapy_exe, "-c", code], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    for ln in (proc.stdout or "").splitlines():
        if ln.startswith("REFS_JSON:"):
            return json.loads(ln[len("REFS_JSON:"):])
    return []


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--scene", required=True)
    p.add_argument("--project", required=True)
    p.add_argument("--out-dir", required=True)
    p.add_argument("--cam", default="")
    p.add_argument("--layer", default="Film304_Beauty")
    p.add_argument("--start", type=int, default=1)
    p.add_argument("--end", type=int, default=1)
    p.add_argument("--step", type=int, default=2)
    p.add_argument("--refs", nargs="*", default=[])
    p.add_argument("--mayapy", default=r"C:\Program Files\Autodesk\Maya2027\bin\mayapy.exe")
    p.add_argument("--skip-mayapy", action="store_true")
    args = p.parse_args()

    scene = os.path.abspath(args.scene)
    project = os.path.abspath(args.project)
    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)

    stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", os.path.splitext(os.path.basename(scene))[0])
    refs = list(args.refs)
    if not args.skip_mayapy and os.path.isfile(args.mayapy):
        refs.extend(discover_refs_with_mayapy(scene, project, args.mayapy))

    # Deduplicate tracked files (scene + existing refs)
    tracked = []
    seen = set()
    for fp in [scene] + refs:
        if not fp:
            continue
        ab = os.path.abspath(fp if os.path.isabs(fp) else os.path.join(project, fp))
        norm_ab = os.path.normcase(ab)
        if norm_ab in seen or not os.path.isfile(ab):
            continue
        seen.add(norm_ab)
        rel_to_out = os.path.relpath(ab, out_dir)
        tracked.append({
            "role": "shot_scene" if norm_ab == os.path.normcase(scene) else "reference",
            "rel_from_launcher": rel_to_out,
            "size_bytes": os.path.getsize(ab),
            "sha256": sha256_file(ab),
        })

    proj_rel = os.path.relpath(project, out_dir)
    scene_rel = os.path.relpath(scene, out_dir)

    manifest_path = os.path.join(out_dir, f"{stem}_LINEAGE_SHA256.json")
    manifest = {
        "shot_stem": stem,
        "project_rel_from_launcher": proj_rel,
        "scene_rel_from_launcher": scene_rel,
        "camera": args.cam,
        "layer": args.layer,
        "start": args.start,
        "end": args.end,
        "step": args.step,
        "tracked_files": tracked,
    }
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    bat_path = os.path.join(out_dir, f"OPEN_AND_RENDER_{stem}.bat")
    checks_block = []
    for idx, t in enumerate(tracked):
        checks_block.append(
            f'call :check_hash "%LAUNCHER_DIR%{t["rel_from_launcher"]}" "{t["sha256"]}" "{t["role"]}"\r\n'
            f'if errorlevel 1 goto fail\r\n'
        )
    cam_flag = f"-cam {args.cam} " if args.cam else ""
    layer_flag = f"-rl {args.layer} " if args.layer else ""

    bat_lines = [
        "@echo off",
        "setlocal EnableExtensions",
        f"title FILM 304 LINEAGE GATE - {stem}",
        "",
        'set "LAUNCHER_DIR=%~dp0"',
        'if not "%MAYA_BIN%"=="" goto have_maya',
        'set "MAYA_BIN=C:\\Program Files\\Autodesk\\Maya2027\\bin"',
        ":have_maya",
        'set "RENDER_EXE=%MAYA_BIN%\\Render.exe"',
        f'set "PROJECT_ROOT=%LAUNCHER_DIR%{proj_rel}"',
        f'set "SCENE_PATH=%LAUNCHER_DIR%{scene_rel}"',
        'set "ARNOLD_DEFAULT_DENOISER=0"',
        "",
        "echo ============================================================",
        f"echo FILM 304 SHOT LINEAGE VERIFIER : {stem}",
        "echo ============================================================",
        'if not exist "%PROJECT_ROOT%\\workspace.mel" (',
        '  echo ERROR: workspace.mel missing under %PROJECT_ROOT%',
        "  goto fail",
        ")",
        "",
        *checks_block,
        "echo LINEAGE HASH OK - all scene and reference SHA-256 digests match.",
        'if "%FILM304_TEST_NO_LAUNCH%"=="1" (',
        "  echo TEST MODE: lineage verification passed; skipping Render.exe.",
        "  exit /b 0",
        ")",
        "",
        'if not exist "%RENDER_EXE%" (',
        '  echo ERROR: Render.exe not found at %RENDER_EXE%',
        "  goto fail",
        ")",
        'if exist "%LAUNCHER_DIR%render_node_preflight.bat" (',
        '  call "%LAUNCHER_DIR%render_node_preflight.bat"',
        "  if errorlevel 1 goto fail",
        ")",
        "",
        'set "OUT_DIR=%PROJECT_ROOT%\\images"',
        'if not exist "%OUT_DIR%" mkdir "%OUT_DIR%"',
        f'"%RENDER_EXE%" -r arnold -proj "%PROJECT_ROOT%" -rd "%OUT_DIR%" -im "{stem}" -s {args.start} -e {args.end} -b {args.step} {cam_flag}{layer_flag}-ai:device 0 -ai:threads 16 -ai:alf 1 "%SCENE_PATH%"',
        "exit /b %ERRORLEVEL%",
        "",
        ":check_hash",
        'set "TARGET=%~1"',
        'set "EXPECTED=%~2"',
        'set "ROLE=%~3"',
        'if not exist "%TARGET%" (',
        '  echo ERROR: [%ROLE%] file missing: %TARGET%',
        "  exit /b 1",
        ")",
        'set "ACTUAL="',
        'for /f "delims=" %%H in (\'powershell -NoProfile -ExecutionPolicy Bypass -Command "(Get-FileHash -Algorithm SHA256 -LiteralPath \'%TARGET%\').Hash.ToLowerInvariant()"\') do set "ACTUAL=%%H"',
        'if /i not "%ACTUAL%"=="%EXPECTED%" (',
        '  echo CONTAMINATION ALERT: [%ROLE%] hash mismatch on %TARGET%',
        '  echo   Expected: %EXPECTED%',
        '  echo   Actual  : %ACTUAL%',
        "  exit /b 1",
        ")",
        'echo [OK] %ROLE%: %TARGET% (%ACTUAL%)',
        "exit /b 0",
        "",
        ":fail",
        "echo LAUNCH ABORTED BY LINEAGE GATE.",
        "exit /b 1",
    ]
    with open(bat_path, "w", encoding="ascii", errors="replace", newline="\r\n") as f:
        f.write("\r\n".join(bat_lines) + "\r\n")

    print("LINEAGE_LAUNCHER_BUILT", json.dumps({"manifest": manifest_path, "launcher": bat_path, "tracked_count": len(tracked)}), flush=True)


if __name__ == "__main__":
    main()
