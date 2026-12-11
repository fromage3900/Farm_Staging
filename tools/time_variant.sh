#!/usr/bin/env bash
# usage: time_variant.sh <label> <width> <height>   (env F304_* toggles pass through) -- Breakroom C_Scene35 frame 1, ink pass, GPU
cd /x/Farm_Staging
export MAYA_APP_DIR="X:/Farm_Staging/render_profile" MAYA_SCRIPT_PATH="X:/Farm_Staging/converged/pipeline/prerender" ARNOLD_DEFAULT_DENOISER=0
out="smoke_test/gpu_proof/var_$1"; log="logs/gpu_proof/var_$1.log"; rm -rf "$out"
for try in 1 2 3; do
  T0=$(date +%s)
  "/c/Program Files/Autodesk/Maya2027/bin/Render.exe" -r arnold -proj "X:/Farm_Staging/converged" -rd "X:/Farm_Staging/$out" -s 1 -e 1 -b 1 -x $2 -y $3 -cam "|Scene35_CAM_PMB|Scene35_CAM_PMB" -rl defaultRenderLayer -preRender f304_pass_ink -ai:device 1 -ai:lve 2 -ai:alf 1 -ai:aerr 1 "X:/Farm_Staging/converged/scenes/lighting/C_Scene35_PMB_002.ma" > "$log" 2>&1
  rc=$?; wall=$(( $(date +%s) - T0 )); rg -q "abort_on_license_fail" "$log" && { sleep 15; continue; }; break
done
echo "VARIANT $1 ${2}x$3 | exit=$rc wall=${wall}s | $(rg -o 'render done in [0-9:.]+' "$log" | head -1) | frame $(rg -o 'frame time +[0-9:.]+' "$log" | head -1) | close $(rg -o 'driver init/close +[0-9:.]+' "$log" | head -1) | crash=$(rg -c 'access violation' "$log") | exr=$(find "$out" -name '*.exr' | wc -l) | $(rg -o 'F304_ENV.*' "$log" | head -1)"
