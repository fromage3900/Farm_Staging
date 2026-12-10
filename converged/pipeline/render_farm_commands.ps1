param(
    [string]$ShotFilter = "*",
    [ValidateSet("cpu", "gpu")]
    [string]$Device = "cpu",
    [int]$Threads = 16,
    [switch]$DryRun
)

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$StageRoot = Split-Path -Parent $ProjectRoot
$RenderExe = if ($env:MAYA_BIN) { Join-Path $env:MAYA_BIN "Render.exe" } else { "C:\Program Files\Autodesk\Maya2027\bin\Render.exe" }
$SummaryPath = Join-Path $PSScriptRoot "stamped_shots_summary.json"
$OutRoot = Join-Path $ProjectRoot "images"
$env:MAYA_APP_DIR = Join-Path $StageRoot "render_profile"

if (-not (Test-Path -LiteralPath $SummaryPath)) {
    Write-Error "Missing stamped_shots_summary.json at $SummaryPath"
    exit 1
}
if (-not $DryRun -and -not (Test-Path -LiteralPath $RenderExe)) {
    Write-Error "Render.exe not found at $RenderExe"
    exit 1
}

$env:ARNOLD_DEFAULT_DENOISER = "0"
$devFlag = if ($Device -eq "gpu") { "1" } else { "0" }
$data = Get-Content -LiteralPath $SummaryPath -Raw | ConvertFrom-Json
$shots = $data.shots | Where-Object { $_.shot_id -like $ShotFilter }

Write-Output ("FILM 304 HYBRID FARM QUEUE | root={0} | shots={1} | device={2} | threads={3} | dry_run={4}" -f $ProjectRoot, $shots.Count, $Device, $Threads, $DryRun.IsPresent)

foreach ($s in $shots) {
    $sceneAbs = Join-Path $ProjectRoot ($s.lighting_file -replace '/', '\')
    $cam = $s.camera
    if (-not $cam -or $cam -eq "NONE") {
        Write-Warning "Skipping $($s.shot_id): no renderable camera."
        continue
    }

    $startF = [int]$s.start_frame
    $endF = [int]$s.end_frame
    $stepF = [int]$s.step

    if ($s.is_locked_cam) {
        # Branch A (Locked Cam): BG_Set 1 frame w/ AOVs + CHR_Beauty on 2s RGBA+Alpha+ShadowMatte
        $bgArgs = @(
            "-r", "arnold", "-proj", $ProjectRoot, "-rd", $OutRoot,
            "-s", "$startF", "-e", "$startF", "-b", "1", "-cam", $cam, "-rl", "BG_Set",
            "-ai:device", $devFlag, "-ai:threads", "$Threads", "-ai:lve", "2", "-ai:alf", "1", "-ai:aerr", "1", $sceneAbs
        )
        $chrArgs = @(
            "-r", "arnold", "-proj", $ProjectRoot, "-rd", $OutRoot,
            "-s", "$startF", "-e", "$endF", "-b", "$stepF", "-cam", $cam, "-rl", "CHR_Beauty",
            "-ai:device", $devFlag, "-ai:threads", "$Threads", "-ai:lve", "2", "-ai:alf", "1", "-ai:aerr", "1", $sceneAbs
        )
        if ($DryRun) {
            Write-Output ("`n[{0}] mode=hybrid_split (LOCKED) cam={1} range={2}..{3} b{4}" -f $s.shot_id, $cam, $startF, $endF, $stepF)
            Write-Output ("  BG_Set (1f AOVs)   : `"{0}`" {1}" -f $RenderExe, ($bgArgs -join " "))
            Write-Output ("  CHR_Beauty (2s)    : `"{0}`" {1}" -f $RenderExe, ($chrArgs -join " "))
        } else {
            Write-Output ("=== RENDERING {0} [BG_Set 1f @ {1}] ===" -f $s.shot_id, $startF)
            & $RenderExe @bgArgs
            if ($LASTEXITCODE -ne 0) { Write-Error "BG_Set failed for $($s.shot_id)"; exit $LASTEXITCODE }
            Write-Output ("=== RENDERING {0} [CHR_Beauty {1}..{2} b{3}] ===" -f $s.shot_id, $startF, $endF, $stepF)
            & $RenderExe @chrArgs
            if ($LASTEXITCODE -ne 0) { Write-Error "CHR_Beauty failed for $($s.shot_id)"; exit $LASTEXITCODE }
        }
    } else {
        # Branch B (Moving Cam): Single combined multichannel pass on 2s
        $sgArgs = @(
            "-r", "arnold", "-proj", $ProjectRoot, "-rd", $OutRoot,
            "-s", "$startF", "-e", "$endF", "-b", "$stepF", "-cam", $cam,
            "-ai:device", $devFlag, "-ai:threads", "$Threads", "-ai:lve", "2", "-ai:alf", "1", "-ai:aerr", "1", $sceneAbs
        )
        if ($DryRun) {
            Write-Output ("`n[{0}] mode=single_pass (MOVING) cam={1} range={2}..{3} b{4}" -f $s.shot_id, $cam, $startF, $endF, $stepF)
            Write-Output ("  SINGLE_PASS (2s AOVs) : `"{0}`" {1}" -f $RenderExe, ($sgArgs -join " "))
        } else {
            Write-Output ("=== RENDERING {0} [SINGLE_PASS {1}..{2} b{3}] ===" -f $s.shot_id, $startF, $endF, $stepF)
            & $RenderExe @sgArgs
            if ($LASTEXITCODE -ne 0) { Write-Error "Single-pass failed for $($s.shot_id)"; exit $LASTEXITCODE }
        }
    }
}
