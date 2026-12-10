import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np, cv2
from exr_aov_unpacker import _write_exr_via_tiff, _run

OIIO = os.environ.get('OIIOTOOL', 'C:/Program Files/Autodesk/Arnold/Maya2027/bin/oiiotool.exe')
tmp = os.path.dirname(os.path.abspath(__file__))
arr = np.zeros((8, 8, 4), dtype=np.float32)
arr[..., 0] = 0.11
arr[..., 1] = 0.33
arr[..., 2] = 0.55
arr[..., 3] = 0.77
out = os.path.join(tmp, 'ordertest.exr').replace(os.sep, '/')
_write_exr_via_tiff(arr, out, half=False)
for ch in 'RGBA':
    ex = os.path.join(tmp, 'ch_%s.tif' % ch)
    _run([OIIO, out, '--ch', ch, '-d', 'float', '-o', ex])
    img = cv2.imread(ex, cv2.IMREAD_UNCHANGED)
    print(ch, 'mean', round(float(img.mean()), 4))
