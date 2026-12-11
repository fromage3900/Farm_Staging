"""Apply relocation to live TD: module re-upload, path rewires, syncfile clears."""
import json
import sys

sys.path.insert(0, 'F:/MelodiaTouchDesigner_Film304_Readiness_20261209/tools/ecosystem')
import td_client

def td(code, timeout=60):
    r = td_client.call_tool('execute_python', {'code': code}, timeout=timeout, retries=1)
    return r

log = open('X:/Farm_Staging/converged/td/_apply_relocate.log', 'w')
def note(*a):
    s = ' '.join(str(x) for x in a)
    print(s); log.write(s + '\n'); log.flush()

# claim scope
try:
    r = td_client.call_tool('claim_scope', {'scope': 'film304'}, timeout=10, retries=1)
    note('claim:', str(r)[:150])
except Exception as e:
    note('claim err', e)

control_src = open('X:/Farm_Staging/converged/td/film304_control.py').read()
shader_src = open('X:/Farm_Staging/converged/td/shotfx_shaders.py').read()

# 1. re-upload film304_control DAT text + patch spider/graphic shader GLSL DATs
payload = {
    'control': control_src,
    'shaders': shader_src,
}
open('X:/Farm_Staging/converged/td/_payload.json', 'w').write(json.dumps(payload))

step1 = r'''
import json
payload = json.load(open('X:/Farm_Staging/converged/td/_payload.json'))
out = {}
mc = op('/project1/film304_suite/film304_control')
mc.text = payload['control']
out['control_len'] = len(mc.text)
out['control_syncfile'] = str(mc.par.syncfile.eval()) if hasattr(mc.par, 'syncfile') else 'n/a'
result = json.dumps(out)
'''
r = td(step1)
note('step1 control upload:', str(r)[:300])

# 2. shader upload: spider FX glsl dat + graphic fx glsl dat
step2 = r'''
import json
shaders = json.load(open('X:/Farm_Staging/converged/td/_payload.json'))['shaders']
# the shaders module is a python dict of glsl sources; exec it to extract
ns = {}
exec(compile(shaders, 'shotfx_shaders.py', 'exec'), ns)
out = {'keys': sorted([k for k in ns if k.startswith('SHD_')])}
fx = op('/project1/film304_shot_fx')
updated = []
for dat in fx.ops('*'):
    if dat.type != 'text':
        continue
    for key in ('SHD_SPIDER_FX', 'SHD_GRAPHIC_FX', 'SHD_ATMOSPHERE_FX'):
        if key.lower() in dat.name.lower() and key in ns:
            dat.text = ns[key]
            updated.append(dat.path + '<-' + key)
out['updated'] = updated
result = json.dumps(out)
'''
r = td(step2)
note('step2 shader upload:', str(r)[:400])

# 3. path rewires: preset_manager presets dir + delivery_exporter export root + clear syncfiles
step3 = r'''
import json
out = {}
pm = op('/project1/portfolio_delivery/preset_manager')
src = pm.text
import re
# point presets dir to X: converged td presets
src2 = re.sub(r"PRESETS_DIR\s*=\s*[^\n]+", "PRESETS_DIR = TD_ROOT + '/presets' if 'TD_ROOT' in dir() else 'X:/Farm_Staging/converged/td/presets'", src, count=1)
if src2 == src:
    src2 = re.sub(r"(presets_dir\s*=\s*)[^\n]+", r"\1'X:/Farm_Staging/converged/td/presets'", src, count=1)
pm.text = src2
out['pm_changed'] = (src2 != src)
out['pm_first'] = pm.text[:200]
result = json.dumps(out)
'''
r = td(step3)
note('step3 preset_manager:', str(r)[:400])

# first check what preset_manager actually contains for paths
probe = r'''
out = {}
pm = op('/project1/portfolio_delivery/preset_manager')
lines = [l for l in pm.text.splitlines() if 'presets' in l.lower() or 'PRESET' in l][:8]
out['pm_lines'] = lines
de = op('/project1/portfolio_delivery/delivery_exporter')
lines2 = [l for l in de.text.splitlines() if 'export' in l.lower() and '/' in l or 'ROOT' in l][:10]
out['de_lines'] = lines2
result = json.dumps(out)
'''
r = td(probe)
note('probe pm/de paths:', str(r)[:800])
log.close()
print('APPLY RELOCATE PASS1 DONE')
