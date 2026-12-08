#!/usr/bin/env python3
"""OCR tier for Herology Creative Discovery hooks (used when there are too many sheets to read by eye).

For each hook sheet (cd-hook-sheets output) crop every frame, OCR it with tesseract (sparse text, conf >= 70),
and write {"<id>": {"h", "o", "k", "f", "src": "ocr"}} for every id sharing the sheet.
h = text in the 0.0s to 3.0s frames, o = all distinct text across frames, f = rule-based hook format.
Usage: PART=1 PARTS=8 python3 discovery/tools/hook_ocr.py <dir with hk_*.jpg and index_p*.json> <out.json>
"""
import json, os, re, sys, glob, subprocess, concurrent.futures as cf
from PIL import Image, ImageOps, ImageFilter

SRC, OUT = sys.argv[1], sys.argv[2]
FW, COLS, CAP, PAD = 400, 4, 34, 6
WORD = re.compile(r"[A-Za-z]{2,}")


def ocr(img):
    import numpy as np
    big = img.resize((img.width * 3, img.height * 3), Image.LANCZOS)
    a = np.asarray(big).astype(int)
    white = (a[..., 0] > 225) & (a[..., 1] > 225) & (a[..., 2] > 225)
    dark = (a[..., 0] < 45) & (a[..., 1] < 45) & (a[..., 2] < 45)
    variants = [Image.fromarray(np.where(white, 0, 255).astype("uint8")).filter(ImageFilter.MedianFilter(3)),
                Image.fromarray(np.where(dark, 0, 255).astype("uint8")).filter(ImageFilter.MedianFilter(3)),
                ImageOps.grayscale(big)]
    toks = {}
    for v in variants:
        try:
            r = subprocess.run(["tesseract", "stdin", "stdout", "--psm", "11", "-l", "eng", "tsv"], input=_jpeg(v),
                               capture_output=True, timeout=90, env=dict(os.environ, OMP_THREAD_LIMIT="1"))
        except subprocess.TimeoutExpired:
            continue
        for ln in r.stdout.decode("utf-8", "ignore").splitlines()[1:]:
            p = ln.split("\t")
            if len(p) < 12:
                continue
            try:
                conf = float(p[10])
            except ValueError:
                continue
            t = p[11].strip()
            if conf < 80 or not t:
                continue
            k = re.sub(r"[^a-z0-9]", "", t.lower())
            if len(k) < 2 or not re.search(r"[a-z]{2,}|[0-9]", k) or k in toks:
                continue
            toks[k] = (int(p[7]), int(p[6]), t)
    items = sorted(toks.values())
    lines, cur, last = [], [], None
    for top, left, t in items:
        if last is not None and top - last > 60:
            lines.append(cur)
            cur = []
        cur.append((left, t))
        last = top
    if cur:
        lines.append(cur)
    out = [" ".join(t for _, t in sorted(l)) for l in lines]
    return [s for s in out if re.search(r"[A-Za-z]{3,}", s)]


def _jpeg(im):
    import io
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def frames(path, n):
    im = Image.open(path).convert("RGB")
    rows = (n + COLS - 1) // COLS
    fh = (im.height - PAD) // rows - CAP - PAD
    out = []
    for k in range(n):
        r, c = divmod(k, COLS)
        x = PAD + c * (FW + PAD)
        y = PAD + r * (fh + CAP + PAD) + CAP
        out.append(im.crop((x, y, x + FW, y + fh)))
    return out


def norm(s):
    return re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()


def dedup(lines):
    seen, out = set(), []
    for s in lines:
        keep = [w for w in s.split() if norm(w) and norm(w) not in seen]
        if not any(re.search(r"[A-Za-z]{3,}", w) for w in keep):
            continue
        for w in keep:
            seen.add(norm(w))
        out.append(" ".join(keep))
    return out


RULES = [
    ("Offer / Price first", r"\b(\d+ ?% off|sale|save|discount|free shipping|bogo|bundle|black friday|cyber monday|code)\b"),
    ("Urgency", r"\b(last chance|ends tonight|ends soon|today only|limited time|hurry|selling out)\b"),
    ("POV / Relatable", r"^(pov\b|me when|when you|me after|that feeling)"),
    ("Question", r"\?"),
    ("List / Tips", r"^(\d+ (signs|reasons|ways|tips|things|steps|foods|mistakes)|how to|why you|what (to|happens))"),
    ("Myth buster / Mistake", r"\b(stop|don'?t|wrong|myth|mistake|never take|truth about)\b"),
    ("Expert intro", r"\b(dr\.?|doctor|gp|pharmacist|nutritionist|dietitian|midwife|obgyn|naturopath|as a (doctor|nurse|nutritionist))\b"),
    ("Social proof / Numbers", r"\b(\d[\d,.]*\+? ?(k|m|million|thousand)?\s*(women|customers|reviews|sold|people|bottles|users)|best ?seller|#1|rated)\b"),
    ("Results / Before and after", r"\b(before|after|results|day \d+|week \d+|\d+ days)\b"),
    ("Testimonial quote", r"^[\"“']"),
    ("Personal story", r"^(i |i'm|i've|my |after my|when i)"),
    ("Symptom callout", r"\b(pms|period|perimenopause|menopause|bloat|bloating|hot flush|hot flash|pcos|fertility|ttc|pregnan|postpartum|anxiety|sleep|insomnia|fatigue|tired|exhausted|brain fog|hormon|mood|cramps|hair loss|night sweats|stress)\b"),
    ("Ingredient focus", r"\b(magnesium|creatine|collagen|inositol|ashwagandha|vitamin|folate|omega|iron|zinc|probiotic|glycinate)\b"),
    ("Bold claim", r"\b(only|best|game ?changer|life ?changing|must have|you need|secret|works)\b"),
]


def fmt(h):
    if not h:
        return "Visual only"
    t = h.lower()
    for name, pat in RULES:
        if re.search(pat, t):
            return name
    return "Other"


def do(item):
    name, meta = item
    path = os.path.join(SRC, name)
    labs = meta["frames"]
    try:
        fr = frames(path, len(labs))
    except Exception:
        return name, None, None, None
    hook_lines, all_lines = [], []
    for lab, im in zip(labs, fr):
        ls = ocr(im)
        all_lines += ls
        try:
            t = float(lab.rstrip("s"))
        except ValueError:
            t = 0.0  # poster
        if t <= 3.0:
            hook_lines += ls
    h = " ".join(dedup(hook_lines)) or None
    o = " | ".join(dedup(all_lines)) or None
    return name, meta, h, o


items = []
for p in glob.glob(os.path.join(SRC, "index_p*.json")):
    items += list(json.load(open(p))["sheets"].items())
res = json.load(open(OUT)) if os.path.exists(OUT) else {}
items.sort()
PART, PARTS = int(os.environ.get("PART") or 1), int(os.environ.get("PARTS") or 1)
items = items[PART - 1::PARTS]
todo = [it for it in items if not all(i in res for i in it[1]["ids"])]
print("sheets", len(items), "todo", len(todo), flush=True)
with cf.ThreadPoolExecutor(os.cpu_count() or 4) as ex:
    for n, (name, meta, h, o) in enumerate(ex.map(do, todo), 1):
        if meta is None:
            continue
        v = {"h": h[:300] if h else None, "o": o[:600] if o else None, "k": "text" if h else "visual", "f": fmt(h), "src": "ocr"}
        for i in meta["ids"]:
            res[i] = v
        if n % 100 == 0:
            json.dump(res, open(OUT, "w"))
            print(n, flush=True)
json.dump(res, open(OUT, "w"))
print("done", len(res))
