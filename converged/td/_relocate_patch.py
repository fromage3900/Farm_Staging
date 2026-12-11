"""Relocation patch: film304_control canonical copy under X:/Farm_Staging/converged/td/."""
import ast

src = open('F:/MelodiaTouchDesigner_Film304_Readiness_20261209/tools/ecosystem/film304_control_template.py', newline='').read()
src = src.replace('\r\n', '\n')

def rep(old, new, cnt=1):
    global src
    assert old in src, 'MISSING: ' + old[:70]
    src = src.replace(old, new, cnt)

# 1. root/path rewiring
rep("ROOT = project.folder.replace('\\\\', '/')\nDRIVE = os.path.splitdrive(ROOT)[0] or 'D:'",
    "ROOT = project.folder.replace('\\\\', '/')\n"
    "# Film304 compositor is self-contained under the farm converged td folder\n"
    "TD_ROOT = ROOT if 'Farm_Staging/converged/td' in ROOT else 'X:/Farm_Staging/converged/td'\n"
    "DRIVE = os.path.splitdrive(ROOT)[0] or 'D:'")

rep("AOV_CACHE = ROOT + '/cache/aov_unpacked'", "AOV_CACHE = TD_ROOT + '/cache/aov_unpacked'")

# 2. rewrite PLATES dict: find from 'PLATES = {' to closing of dict
start = src.index('PLATES = {')
# find matching close brace: scan depth
i = src.index('{', start)
depth = 0
j = i
while True:
    c = src[j]
    if c == '{':
        depth += 1
    elif c == '}':
        depth -= 1
        if depth == 0:
            break
    j += 1
end = j + 1

new_plates = '''PLATES = {
}'''
src = src[:start] + new_plates + src[end:]
print('plates rewritten')

# 3. LOCAL_SHOTS rewrite
start = src.index('LOCAL_SHOTS = {')
i = src.index('{', start)
depth = 0
j = i
while True:
    c = src[j]
    if c == '{':
        depth += 1
    elif c == '}':
        depth -= 1
        if depth == 0:
            break
    j += 1
end = j + 1

new_local = '''LOCAL_SHOTS = {
}'''
src = src[:start] + new_local + src[end:]
print('local shots rewritten')

# 4. menu key prefix xfs:
src = src.replace("names.append('local:' + key)", "names.append('xfs:' + key)")
src = src.replace("if sel.startswith('local:')", "if sel.startswith(('xfs:', 'local:'))")
src = src.replace("sel.startswith(('farm:', 'local:'))", "sel.startswith(('farm:', 'xfs:', 'local:'))")
src = src.replace("stem.replace('local:', '')", "stem.replace('local:', '').replace('xfs:', '')")

# 5. manifest default: current render_shot_gpu lanes only (see RENDER_HANDOFF.md)
rep("MANIFEST_CSV_DEFAULT = 'X:/Farm_Staging/smoke_test/motion_proof/exr_manifest.csv'\nMANIFEST_CSV_FALLBACK = 'X:/Farm_Staging/converged/pipeline/exr_manifest.csv'",
    "MANIFEST_CSV_DEFAULT = 'X:/Farm_Staging/converged/images/exr_manifest.csv'\nMANIFEST_CSV_FALLBACK = 'X:/Farm_Staging/converged/images_backup/emergency540/exr_manifest.csv'")

# contour alpha on xfs multichannel loads
src = src.replace("p1.par.Contouralpha.val = 0.9 if 'aitoon' in first else 0.0", "p1.par.Contouralpha.val = 0.9")

# exports: no F: exports path anywhere in control (delivery exporter handles out dir),
# but ensure any export helper under control uses TD_ROOT
src = src.replace("ROOT + '/exports/portfolio'", "TD_ROOT + '/exports'")

ast.parse(src)
open('X:/Farm_Staging/converged/td/film304_control.py', 'w', newline='\n').write(src)
print('written, lines:', src.count('\n'))
# audit for remaining F: references
import re
for n, line in enumerate(src.split('\n'), 1):
    if 'F:/' in line and 'farm' not in line.lower():
        print('FREF line', n, ':', line.strip()[:120])
