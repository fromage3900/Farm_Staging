"""Name the object under a pixel from a merged 23-channel EXR (exact Cryptomatte id lookup).
  python tools/crypto_probe.py <file.exr> 960,540 [x,y ...]"""
import json, os, re, struct, subprocess, sys, tempfile
OIIO = os.path.join(os.environ.get("ARNOLD_BIN", r"C:\Program Files\Autodesk\Arnold\Maya2027\bin"), "oiiotool.exe")


def probe(path, pts):
    info = subprocess.run([OIIO, "--info", "-v", path], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    man = json.loads(re.search(r'cryptomatte/[0-9a-f]+/manifest: "(\{.*\})"', info).group(1).replace('\\"', '"'))
    byhash = {v: k for k, v in man.items()}
    tmp = os.path.join(tempfile.gettempdir(), "f304_px.pfm")
    out = []
    for x, y in pts:
        ranks = []
        for layer in ("crypto_object00", "crypto_object01"):
            for a, b in (("R", "G"), ("B", "A")):
                subprocess.run([OIIO, path, "--ch", "%s.%s,%s.%s,Z" % (layer, a, layer, b), "--cut", "1x1+%d+%d" % (x, y), "-d", "float", "-o", tmp], check=True)
                raw = open(tmp, "rb").read()[-12:]
                idf, cov, z = struct.unpack("<fff", raw)
                h = "%08x" % struct.unpack("<I", raw[:4])[0]
                if cov > 0.004:
                    ranks.append((round(cov, 3), byhash.get(h, "id " + h)))
        out.append(((x, y), round(z, 2), ranks))
    return out


if __name__ == "__main__":
    for (x, y), z, ranks in probe(sys.argv[1], [tuple(int(v) for v in a.split(",")) for a in sys.argv[2:]]):
        print("(%d,%d) Z %.2f: %s" % (x, y, z, "; ".join("%s %.2f" % (n, c) for c, n in ranks) or "nothing"))
