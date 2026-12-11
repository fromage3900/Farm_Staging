#!/bin/bash
# The first rendered frame of a shot used to render before the set's constraints had settled (floor, counter,
# table and key area light out of place). f304_repath.run() now jogs the time first. This re-renders that one frame.
cd /x/Farm_Staging
T=converged/images_backup/team1080
mkdir -p $T/_rejected/first_frames_unsettled_set
for shot in "$@"; do
  f=$(ls $T/$shot/*.exr 2>/dev/null | head -1)
  [ -z "$f" ] && { echo "REDO $shot: no frames"; continue; }
  mv "$f" $T/_rejected/first_frames_unsettled_set/
  python converged/pipeline/backup_fast_render.py --shots $shot --preset team1080 --execute 2>&1 | rg "PASS|DONE|FAILED" | cut -c1-140
  echo "REDO $shot $(basename $f): now $(ls $T/$shot/*.exr | wc -l) frames"
done
echo REDODONE
