"""Copy pdf.js, Tesseract.js and its English language file into app/vendor, so the page loads them from our own site,
never from another host. git ignores app/vendor; the versions are pinned in
tools/tesseract/package.json and package-lock.json.

    cd tools/tesseract && npm ci     # once, in a fresh copy of the repo
    python tools/vendor_web.py       # -> app/vendor (about 15 MB), and prints each file's size

Licences: pdf.js Apache 2.0; Tesseract.js and tesseract.js-core Apache 2.0; the language file (tessdata, best_int)
Apache 2.0, packed by @tesseract.js-data (MIT). Each licence file goes along with its program.
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NM = ROOT / "tools" / "tesseract" / "node_modules"
OUT = ROOT / "app" / "vendor"

FILES = [  # (from, under app/vendor)
    ("pdfjs-dist/build/pdf.min.mjs", "pdfjs/pdf.min.mjs"),
    ("pdfjs-dist/build/pdf.worker.min.mjs", "pdfjs/pdf.worker.min.mjs"),
    ("pdfjs-dist/LICENSE", "pdfjs/LICENSE"),
    ("pdfjs-dist/cmaps", "pdfjs/cmaps"),
    ("pdfjs-dist/standard_fonts", "pdfjs/standard_fonts"),
    ("pdfjs-dist/iccs", "pdfjs/iccs"),
    *[(f"pdfjs-dist/wasm/{n}", f"pdfjs/wasm/{n}") for n in
      ("jbig2.wasm", "jbig2_nowasm_fallback.js", "openjpeg.wasm", "openjpeg_nowasm_fallback.js", "qcms_bg.wasm",
       "LICENSE_JBIG2", "LICENSE_OPENJPEG", "LICENSE_QCMS", "LICENSE_PDFJS_JBIG2", "LICENSE_PDFJS_OPENJPEG",
       "LICENSE_PDFJS_QCMS")],
    ("tesseract.js/dist/tesseract.min.js", "tesseract/tesseract.min.js"),
    ("tesseract.js/dist/worker.min.js", "tesseract/worker.min.js"),
    ("tesseract.js/LICENSE.md", "tesseract/LICENSE.md"),
    *[(f"tesseract.js-core/tesseract-core-{v}-lstm.wasm.js".replace("-plain", ""), f"tesseract/core/tesseract-core-{v}-lstm.wasm.js".replace("-plain", ""))
      for v in ("relaxedsimd", "simd", "plain")],
    ("tesseract.js-core/LICENSE", "tesseract/core/LICENSE"),
    ("@tesseract.js-data/eng/4.0.0_best_int/eng.traineddata.gz", "tesseract/lang/eng.traineddata.gz"),
]


def size(p):
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) if p.is_dir() else p.stat().st_size


def main():
    if not NM.is_dir():
        sys.exit("run `npm ci` in tools/tesseract first")
    if OUT.exists():
        shutil.rmtree(OUT)
    sizes = {}
    for src, dst in FILES:
        s, d = NM / src, OUT / dst
        d.parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if s.is_dir() else shutil.copy2)(s, d)
        sizes[dst] = size(d)
    total = size(OUT)
    versions = {n: json.loads((NM / n / "package.json").read_text(encoding="utf-8"))["version"]
                for n in ("pdfjs-dist", "tesseract.js", "tesseract.js-core", "@tesseract.js-data/eng")}
    (OUT / "versions.json").write_text(json.dumps(versions, indent=1), encoding="utf-8")
    for k, v in sizes.items():
        print(f"{v / 1e6:7.2f} MB  {k}")
    print(f"{total / 1e6:7.2f} MB  app/vendor in all", versions)


if __name__ == "__main__":
    main()
