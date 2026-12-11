#!/usr/bin/env bash
# usage: gpu_aov_bisect.sh <test_proc> ...   (office full frame, 1080p, GPU)
cd /x/Farm_Staging
export MAYA_APP_DIR="X:/Farm_Staging/render_profile" MAYA_SCRIPT_PATH="X:/Farm_Staging/tools/f304_prerender" ARNOLD_DEFAULT_DENOISER=0
OI="/c/Program Files/Autodesk/Arnold/Maya2027/bin/oiiotool.exe"
for t in "$@"; do
  out="smoke_test/gpu_proof/$t"; log="logs/gpu_proof/$t.log"; rm -rf "$out"
  for try in 1 2 3; do
    T0=$(date +%s)
    "/c/Program Files/Autodesk/Maya2027/bin/Render.exe" -r arnold -proj "X:/Farm_Staging/converged" -rd "X:/Farm_Staging/$out" -s 1 -e 1 -b 1 -x 1920 -y 1080 -cam "|C_Scene2_JCF|C_Scene2_JCFShape" -preRender "$t" -ai:device 1 -ai:lve 2 -ai:alf 1 -ai:aerr 1 "X:/Farm_Staging/smoke_test/aov_contract_test/S_Scene1_JCF_aovtest.ma" > "$log" 2>&1
    rc=$?; wall=$(( $(date +%s) - T0 ))
    rg -q "abort_on_license_fail" "$log" && { sleep 15; continue; }
    break
  done
  exr=$(find "$out" -name "*.exr" 2>/dev/null | head -1)
  nch=""; readable="no"
  if [ -n "$exr" ]; then nch=$("$OI" --info "$exr" 2>/dev/null | rg -o "[0-9]+ channel" | head -1); "$OI" "$exr" --ch R,G,B --stats >/dev/null 2>"$log.read" && ! rg -q "rror" "$log.read" && readable="yes"; fi
  echo "RESULT $t | exit=$rc | wall=${wall}s | render=$(rg -o 'render done in [0-9:.]+' "$log" | head -1) | crash=$(rg -c 'access violation' "$log" || echo 0) | exr=${nch:-none} readable=$readable | aovs: $(rg -o 'F304_AOV .*' "$log" | sort -u | tr '\n' ';')"
done
