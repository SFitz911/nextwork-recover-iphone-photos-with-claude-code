import csv, os, subprocess, sys
def run(*a): return subprocess.run([sys.executable, *a], capture_output=True, text=True, check=True).stdout
def test_end_to_end(tmp_path):
    b = tmp_path / "backup"; out = tmp_path / "out"
    run("make_sample_backup.py", str(b))
    pv = run("recover.py", "preview", str(b)); assert "8 camera-roll media rows" in pv and "MISSING" in pv and "sms.db" not in pv
    rc = run("recover.py", "recover", str(b), "--out", str(out)); assert "recovered 7, missing 1" in rc and "unchanged" in rc
    rows = list(csv.DictReader(open(out / "audit.csv")))
    assert {r["status"] for r in rows} == {"recovered", "missing"}
    jul = [r for r in rows if r["source_path"].endswith("IMG_0001.JPG")][0]
    assert jul["date_source"] == "exif" and "/2021/2021-07-04_183005_IMG_0001.jpg" in jul["recovered_path"]
    assert (out / "gallery.html").read_text().count("<figure>") == 7
    g = run("recover.py", "gallery", "--year", "2021", "--out", str(out)); assert "(2 items, no media copied)" in g
    assert (out / "gallery-2021.html").read_text().count("<figure>") == 2
def test_encrypted_refused(tmp_path):
    import plistlib
    b = tmp_path / "b"; run("make_sample_backup.py", str(b))
    plistlib.dump({"IsEncrypted": True}, open(b / "Manifest.plist", "wb"))
    r = subprocess.run([sys.executable, "recover.py", "preview", str(b)], capture_output=True, text=True); assert r.returncode != 0 and "encrypted" in r.stderr
