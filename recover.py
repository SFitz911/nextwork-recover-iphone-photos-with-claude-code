"""Read-only iPhone camera-roll recovery from a local (unencrypted) backup.
  preview : copy Manifest.db to a temp folder and list camera-roll paths (the original backup is never opened for writing)
  recover : copy media into recovery-output/<year>/<YYYY-MM-DD_HHMMSS>_<name>, write audit.csv, build gallery.html
  gallery : (secret mission) build gallery-<year>.html for one year from audit.csv, without copying media again
Usage: python recover.py preview <backup>   |   python recover.py recover <backup> [--out recovery-output]   |   python recover.py gallery --year 2021 [--out recovery-output]"""
import argparse, csv, datetime, hashlib, html, os, plistlib, shutil, sqlite3, sys, tempfile
from PIL import Image
MEDIA_EXT = {".jpg", ".jpeg", ".png", ".heic", ".mov", ".mp4", ".gif"}
BROWSER_OK = {".jpg": "img", ".jpeg": "img", ".png": "img", ".gif": "img", ".mp4": "video"}

def manifest_rows(backup):
    if plistlib.load(open(os.path.join(backup, "Manifest.plist"), "rb")).get("IsEncrypted"):
        sys.exit("encrypted backup: not supported (would need the backup password); nothing was changed")
    tmp = tempfile.mkdtemp(prefix="manifest-copy-"); copy = os.path.join(tmp, "Manifest.db")
    shutil.copy2(os.path.join(backup, "Manifest.db"), copy)                  # work on a COPY of the index
    con = sqlite3.connect(f"file:{copy}?mode=ro", uri=True)
    rows = con.execute("SELECT fileID, relativePath, flags, file FROM Files WHERE domain='CameraRollDomain' "
                       "AND relativePath LIKE 'Media/DCIM/%' AND flags=1 ORDER BY relativePath").fetchall()
    con.close(); shutil.rmtree(tmp)
    return [r for r in rows if os.path.splitext(r[1])[1].lower() in MEDIA_EXT]

def taken_at(src, meta):
    try:
        ex = Image.open(src).getexif(); v = ex.get_ifd(0x8769).get(0x9003) or ex.get(0x0132)
        if v: return datetime.datetime.strptime(v, "%Y:%m:%d %H:%M:%S"), "exif"
    except Exception: pass
    try:
        objs = plistlib.loads(meta)["$objects"]; lm = next(o["LastModified"] for o in objs if isinstance(o, dict) and "LastModified" in o)
        return datetime.datetime.fromtimestamp(lm), "manifest"
    except Exception: pass
    return datetime.datetime.fromtimestamp(os.path.getmtime(src)), "file-mtime"

def sha256(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()

def gallery(rows, out, title, fname):
    cards = []
    for r in rows:
        ext = os.path.splitext(r["recovered_path"])[1].lower(); rel = os.path.relpath(r["recovered_path"], out); kind = BROWSER_OK.get(ext)
        media = (f'<img src="{html.escape(rel)}" loading="lazy">' if kind == "img" else f'<video src="{html.escape(rel)}" controls></video>' if kind == "video"
                 else f'<div class="na">{ext[1:].upper()}: not viewable in a browser<br><code>{html.escape(rel)}</code></div>')
        cards.append(f'<figure>{media}<figcaption>{html.escape(r["taken_at"])} · {html.escape(os.path.basename(r["source_path"]))}</figcaption></figure>')
    page = f"""<!doctype html><meta charset="utf-8"><title>{html.escape(title)}</title><style>body{{font-family:system-ui;margin:2rem}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:1rem}}img,video{{width:100%;border-radius:8px}}
.na{{background:#f3f4f6;padding:2rem 1rem;border-radius:8px;text-align:center;color:#555}}figcaption{{font-size:.8rem;color:#444}}</style>
<h1>{html.escape(title)}</h1><p>{len(rows)} recovered item(s). Served locally only.</p><div class="grid">{''.join(cards)}</div>"""
    open(os.path.join(out, fname), "w").write(page); return os.path.join(out, fname)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["preview", "recover", "gallery"]); ap.add_argument("backup", nargs="?")
    ap.add_argument("--out", default="recovery-output"); ap.add_argument("--year"); a = ap.parse_args()
    if a.cmd == "preview":
        rows = manifest_rows(a.backup)
        for fid, rel, _, _ in rows:
            print(f"{'present' if os.path.exists(os.path.join(a.backup, fid[:2], fid)) else 'MISSING':8} {rel}")
        print(f"{len(rows)} camera-roll media rows (index read from a temporary copy of Manifest.db)"); return
    if a.cmd == "gallery":
        rows = [r for r in csv.DictReader(open(os.path.join(a.out, "audit.csv"))) if r["status"] == "recovered" and r["taken_at"].startswith(a.year)]
        print("wrote", gallery(rows, a.out, f"iPhone recovery: {a.year} only", f"gallery-{a.year}.html"), f"({len(rows)} items, no media copied)"); return
    before = {os.path.relpath(os.path.join(dp, f), a.backup): sha256(os.path.join(dp, f)) for dp, _, fs in os.walk(a.backup) for f in fs}
    rows = manifest_rows(a.backup); os.makedirs(a.out, exist_ok=True); audit = []
    for fid, rel, _, meta in rows:
        src = os.path.join(a.backup, fid[:2], fid); rec = dict(source_path=rel, file_id=fid, status="", taken_at="", date_source="", recovered_path="", sha256="", note="")
        if not os.path.exists(src): rec.update(status="missing", note="listed in Manifest.db but not in the backup"); audit.append(rec); continue
        when, how = taken_at(src, meta); ext = os.path.splitext(rel)[1].lower()
        dst = os.path.join(a.out, str(when.year), f"{when:%Y-%m-%d_%H%M%S}_{os.path.splitext(os.path.basename(rel))[0]}{'.jpg' if ext == '.jpeg' else ext}")
        os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copy2(src, dst)
        h = sha256(dst); assert h == sha256(src)
        rec.update(status="recovered", taken_at=when.isoformat(sep=" "), date_source=how, recovered_path=dst, sha256=h,
                   note="" if ext in BROWSER_OK else f"{ext} kept as-is; not previewable in a browser")
        audit.append(rec)
    with open(os.path.join(a.out, "audit.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(audit[0])); w.writeheader(); w.writerows(audit)
    after = {os.path.relpath(os.path.join(dp, f), a.backup): sha256(os.path.join(dp, f)) for dp, _, fs in os.walk(a.backup) for f in fs}
    assert before == after, "backup changed!"
    g = gallery([r for r in audit if r["status"] == "recovered"], a.out, "iPhone recovery gallery", "gallery.html")
    n = {s: sum(r["status"] == s for r in audit) for s in ("recovered", "missing")}
    print(f"examined {len(audit)}: recovered {n['recovered']}, missing {n['missing']}; audit.csv + {g}; original backup unchanged ({len(before)} files hash-identical)")
    print(f"serve locally: python -m http.server 8000 --bind 127.0.0.1 --directory {a.out}")

if __name__ == "__main__": main()
