# Recover iPhone Photos with Claude Code

> 📚 **NextWork learning project.** This is a practice project I built while working through NextWork's [Recover iPhone Photos with Claude Code](https://nextwork.ai/projects/970ea045-830e-4311-8f7b-af23ff830fd9) guide. It is part of my **Learning** portfolio and is fully separate from my production projects.

**Category:** Learning › Creative & Real-World AI Builds  
**Status:** 🟡 Partial

## Overview

A local iPhone backup hides photos behind hashed file names. `Manifest.db` is the index that maps each hash back to a path like `Media/DCIM/100APPLE/IMG_0001.JPG`. This tool reads a **copy** of that index, never writes to the backup, and turns the camera roll back into dated folders you can browse.

## Summary

The full recovery tool is built and tested: it previews camera-roll paths from a copy of Manifest.db, recovers media into year folders with date-based names, writes a CSV audit of every outcome, and builds a local gallery plus a one-year gallery from the audit without copying media again (secret mission). It ran against a synthetic backup with the real on-disk layout, not a real iPhone backup.

The checks behind this are in [`docs/verification.txt`](docs/verification.txt).

## Skills & tools

Python, SQLite, iOS backup format, EXIF, Read-only forensics, Static HTML gallery

## What I built

- `make_sample_backup.py`: builds a synthetic backup with the real layout: `Manifest.db`, `<first-2-hex>/<sha1>` files, plists, generated JPEGs with EXIF dates, a PNG, MOV/MP4/HEIC stubs, one missing file, and non-camera rows that must be ignored.
- `recover.py preview`: copies Manifest.db to a temp folder and lists camera-roll media, marking missing files.
- `recover.py recover`: copies media to `recovery-output/<year>/<YYYY-MM-DD_HHMMSS>_<name>`, using EXIF date, then the Manifest date, then the file time. It writes `audit.csv` (recovered/missing, date source, SHA-256), builds `gallery.html`, and proves the backup is hash-identical afterwards.
- `recover.py gallery --year 2021`: the secret-mission one-year gallery, built from audit.csv with no media copied.
- `test_recover.py`: end-to-end tests, including refusing an encrypted backup.

## How to run

```bash
pip install pillow
python make_sample_backup.py sample-backup/DEMO        # or point at your own backup folder
python recover.py preview sample-backup/DEMO
python recover.py recover sample-backup/DEMO --out recovery-output
python recover.py gallery --year 2021 --out recovery-output
python -m http.server 8000 --bind 127.0.0.1 --directory recovery-output
```
On macOS, real backups live in `~/Library/Application Support/MobileSync/Backup/`.

## Verification

I ran the verification command on 2026-12-02. The full output is in [`docs/verification.txt`](docs/verification.txt).

```bash
rm -rf demo && /workspace/nextwork-portfolio/.venv/bin/python make_sample_backup.py demo/backup && /workspace/nextwork-portfolio/.venv/bin/python recover.py preview demo/backup && /workspace/nextwork-portfolio/.venv/bin/python recover.py recover demo/backup --out demo/recovery-output && /workspace/nextwork-portfolio/.venv/bin/python recover.py gallery --year 2021 --out demo/recovery-output && /workspace/nextwork-portfolio/.venv/bin/python -m pytest -q -p no:cacheprovider test_recover.py && rm -rf demo
```

## Notes

Browsers can't show HEIC or most MOV files, so the gallery shows a labelled placeholder for those and the audit notes it. The guide pins ExifTool and the `ios-backup-browser` package; I read EXIF with Pillow and the index with Python's sqlite3 instead.

## What isn't done, and why

Two things are missing. First, real hardware and data: I have no iPhone or real backup on my build machine, and a real backup is personal data I keep out of a public repo, so everything ran against a synthetic backup with the same structure. Second, the guide has Claude Code generate `recover.py` in a live session, and here I wrote it myself. To finish, run `recover.py` on your own unencrypted backup.

---

Original project: <https://nextwork.ai/projects/970ea045-830e-4311-8f7b-af23ff830fd9> · Part of my NextWork Learning portfolio ([hub](https://github.com/SFitz911/nextwork-portfolio)).
