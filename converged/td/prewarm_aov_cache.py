"""Pre-warm TD AOV caches for all team1080 shots, parallel, outside TD."""
import csv, os, subprocess, sys, json
from concurrent.futures import ThreadPoolExecutor

BASE = 'X:/Farm_Staging/converged/images_backup/team1080'
UNPACKER = 'X:/Farm_Staging/converged/td/exr_aov_unpacker.py'
CACHE = 'X:/Farm_Staging/converged/td/cache/aov_unpacked'

jobs = []
with open(os.path.join(BASE, 'exr_manifest.csv'), newline='') as fh:
    for row in csv.DictReader(fh):
        sid = row['shot_id']
        start, end, step = int(row['start_frame']), int(row['end_frame']), int(row['step'])
        n = start
        while n <= end:
            fp = os.path.join(BASE, sid, '{}.{:04d}.exr'.format(sid, n)).replace(os.sep, '/')
            if os.path.isfile(fp):
                cache_dir = CACHE + '/{}_{:04d}'.format(sid, n)
                manifest = os.path.join(cache_dir, '{}.{:04d}_unpack_manifest.json'.format(sid, n))
                jobs.append((sid, n, fp, cache_dir, manifest))
            n += step

def needs_work(j):
    sid, n, fp, cache_dir, manifest = j
    if not os.path.isfile(manifest):
        return True
    try:
        cached = json.load(open(manifest, encoding='utf-8'))
        stat = os.stat(fp)
        return not (cached.get('source') == fp and cached.get('source_mtime') == stat.st_mtime)
    except Exception:
        return True

todo = [j for j in jobs if needs_work(j)]
print('total frames: {}, already cached: {}, to unpack: {}'.format(len(jobs), len(jobs) - len(todo), len(todo)), flush=True)

def work(j):
    sid, n, fp, cache_dir, manifest = j
    try:
        proc = subprocess.run(['python', UNPACKER, 'unpack', fp, '--cache', cache_dir],
                              capture_output=True, text=True, timeout=600)
        return (sid, n, proc.returncode == 0 and os.path.isfile(manifest), (proc.stderr or '')[-120:])
    except Exception as e:
        return (sid, n, False, str(e)[:120])

done = ok = 0
with ThreadPoolExecutor(max_workers=4) as ex:
    for res in ex.map(work, todo):
        done += 1
        ok += 1 if res[2] else 0
        if done % 10 == 0 or not res[2]:
            print('progress {}/{} ok={} last={} f{} {}'.format(done, len(todo), ok, res[0], res[1], res[3] if not res[2] else ''), flush=True)
print('PREWARM DONE ok={}/{}'.format(ok, len(todo)), flush=True)
