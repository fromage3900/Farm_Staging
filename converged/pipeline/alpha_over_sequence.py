"""Composite a foreground RGBA sequence over a reusable background plate.

Designed for emergency Film 304 backup composites. Arnold contour writes useful RGB
where alpha can be zero, so the matte is max(alpha, RGB visibility threshold).

Example:
  python converged/pipeline/alpha_over_sequence.py \
    --bg smoke_test/motion_proof/images/S_Scene1_JCF/BG_Set/S_Scene1_JCF_BG_Set.0045.exr \
    --fg-glob "smoke_test/motion_proof/images/S_Scene1_JCF/CHR_Beauty/*.exr" \
    --out logs/_devin_tmp/alpha_comp_test --mp4
"""
import argparse, glob, os, shutil, subprocess, sys, tempfile

ARNOLD_BIN = os.environ.get("ARNOLD_BIN", r"C:\Program Files\Autodesk\Arnold\Maya2027\bin")
OIIO = os.path.join(ARNOLD_BIN, "oiiotool.exe")

def to_png(src, dst, unpremult=True):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    cmd = [OIIO, src]
    if unpremult:
        cmd.append("--unpremult")
    cmd += ["--powc", "0.4545", "-d", "uint8", "-o", dst]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode and unpremult:
        return to_png(src, dst, False)
    if p.returncode:
        raise RuntimeError("oiiotool failed for %s: %s" % (src, (p.stdout+p.stderr)[-300:]))
    return dst

def load_rgba(path):
    import cv2
    im = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if im is None: raise RuntimeError("could not read " + path)
    im = im.astype("float32") / 255.0
    if im.ndim == 2: im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGRA)
    if im.shape[2] == 3: im = cv2.cvtColor(im, cv2.COLOR_BGR2BGRA)
    return im

def comp_one(fg_png, bg_png, out_png, threshold):
    import cv2
    fg, bg = load_rgba(fg_png), load_rgba(bg_png)
    if bg.shape[:2] != fg.shape[:2]: bg = cv2.resize(bg, (fg.shape[1], fg.shape[0]))
    rgbmask = fg[:,:,:3].max(axis=2) > threshold
    a = fg[:,:,3:4].copy()
    a[rgbmask[:,:,None] & (a < 0.25)] = 0.25 + 0.75*a[rgbmask[:,:,None] & (a < 0.25)]
    out = fg[:,:,:3]*a + bg[:,:,:3]*(1.0-a)
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    cv2.imwrite(out_png, out*255.0)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--bg",required=True,help="background image/EXR, reused for every frame")
    ap.add_argument("--fg-glob",required=True,help="foreground RGBA sequence glob")
    ap.add_argument("--out",required=True)
    ap.add_argument("--threshold",type=float,default=0.015)
    ap.add_argument("--mp4",action="store_true")
    a=ap.parse_args()
    fs=sorted(glob.glob(a.fg_glob))
    if not fs: raise SystemExit("no foreground files match "+a.fg_glob)
    tmp=tempfile.mkdtemp(prefix="f304_comp_")
    try:
        bgp=to_png(a.bg,os.path.join(tmp,"bg.png"))
        outs=[]
        for i,f in enumerate(fs):
            fp=to_png(f,os.path.join(tmp,"fg.%04d.png"%i))
            op=os.path.join(a.out,"comp.%04d.png"%i)
            comp_one(fp,bgp,op,a.threshold); outs.append(op)
        print("COMP_DONE frames=%d out=%s"%(len(outs),a.out))
        if a.mp4:
            ff=shutil.which("ffmpeg")
            if ff:
                dst=os.path.join(a.out,"composite_preview.mp4")
                subprocess.check_call([ff,"-y","-loglevel","error","-framerate","24","-i",os.path.join(a.out,"comp.%04d.png"),"-c:v","libx264","-pix_fmt","yuv420p","-crf","16",dst])
                print("MP4 "+dst)
    finally:
        shutil.rmtree(tmp,ignore_errors=True)
if __name__=="__main__": main()
