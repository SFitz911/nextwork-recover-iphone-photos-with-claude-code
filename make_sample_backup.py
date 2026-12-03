"""Build a SYNTHETIC local iPhone backup with the real on-disk layout (Manifest.db index + hashed file storage),
so the recovery tool can be developed and tested without anyone's real backup. All photos are generated images.
Layout: <backup>/Info.plist, Manifest.plist, Status.plist, Manifest.db, <fileID[:2]>/<fileID>, fileID = sha1(domain + '-' + relativePath).
Usage: python make_sample_backup.py <backup-dir>"""
import hashlib, os, plistlib, sqlite3, sys, datetime
from PIL import Image, ImageDraw
B = sys.argv[1] if len(sys.argv) > 1 else "sample-backup/00008110-FAKE0000DEMO"
os.makedirs(B, exist_ok=True)
def fid(domain, rel): return hashlib.sha1(f"{domain}-{rel}".encode()).hexdigest()
def jpeg(path, label, when, color):
    im = Image.new("RGB", (320, 240), color); d = ImageDraw.Draw(im); d.text((12, 12), label, fill="white"); d.text((12, 40), when.isoformat(), fill="white")
    exif = Image.Exif(); exif[0x0132] = when.strftime("%Y:%m:%d %H:%M:%S")             # DateTime
    exif.get_ifd(0x8769)[0x9003] = when.strftime("%Y:%m:%d %H:%M:%S")                    # DateTimeOriginal
    im.save(path, "JPEG", exif=exif.tobytes(), quality=80)
media = [  # (relativePath, kind, date or None, color)
 ("Media/DCIM/100APPLE/IMG_0001.JPG", "jpg", datetime.datetime(2021, 7, 4, 18, 30, 5), (200, 80, 40)),
 ("Media/DCIM/100APPLE/IMG_0002.JPG", "jpg", datetime.datetime(2021, 12, 25, 9, 12, 0), (40, 120, 200)),
 ("Media/DCIM/100APPLE/IMG_0003.JPG", "jpg", datetime.datetime(2023, 5, 1, 14, 0, 30), (60, 160, 90)),
 ("Media/DCIM/101APPLE/IMG_0104.PNG", "png", None, (120, 60, 160)),                         # screenshot: no EXIF date
 ("Media/DCIM/101APPLE/IMG_0105.MOV", "mov", None, None),                                   # video (browser can't always play .mov)
 ("Media/DCIM/101APPLE/IMG_0106.HEIC", "heic", None, None),                                 # HEIC: not displayable in most browsers
 ("Media/DCIM/101APPLE/IMG_0107.JPG", "missing", None, None),                               # listed in Manifest.db, file absent
 ("Media/DCIM/102APPLE/IMG_0201.MP4", "mp4", None, None),
]
db = sqlite3.connect(os.path.join(B, "Manifest.db"))
db.executescript("DROP TABLE IF EXISTS Files; CREATE TABLE Files (fileID TEXT PRIMARY KEY, domain TEXT, relativePath TEXT, flags INTEGER, file BLOB);")
base_mtime = datetime.datetime(2024, 3, 9, 10, 0, 0)
for i, (rel, kind, when, color) in enumerate(media):
    f = fid("CameraRollDomain", rel); d = os.path.join(B, f[:2]); os.makedirs(d, exist_ok=True); p = os.path.join(d, f)
    mtime = (when or base_mtime + datetime.timedelta(days=i * 40)).timestamp()
    meta = plistlib.dumps({"$objects": [None, {"LastModified": int(mtime), "Size": 0}], "$top": {"root": 1}}, fmt=plistlib.FMT_BINARY)
    db.execute("INSERT INTO Files VALUES (?,?,?,?,?)", (f, "CameraRollDomain", rel, 1, meta))
    if kind == "jpg": jpeg(p, os.path.basename(rel), when, color)
    elif kind == "png": Image.new("RGB", (240, 400), color).save(p, "PNG")
    elif kind == "mov": open(p, "wb").write(b"\x00\x00\x00\x14ftypqt  \x00\x00\x00\x00qt  " + b"\x00" * 64)
    elif kind == "mp4": open(p, "wb").write(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 64)
    elif kind == "heic": open(p, "wb").write(b"\x00\x00\x00\x18ftypheic\x00\x00\x00\x00mif1heic" + b"\x00" * 64)
    if kind != "missing": os.utime(p, (mtime, mtime))
# non-camera rows that must be ignored
for rel in ["Library/SMS/sms.db", "Library/AddressBook/AddressBook.sqlitedb"]:
    db.execute("INSERT INTO Files VALUES (?,?,?,?,?)", (fid("HomeDomain", rel), "HomeDomain", rel, 1, None))
db.execute("INSERT INTO Files VALUES (?,?,?,?,?)", (fid("CameraRollDomain", "Media/DCIM/100APPLE"), "CameraRollDomain", "Media/DCIM/100APPLE", 2, None))  # a directory row
db.commit(); db.close()
plistlib.dump({"Device Name": "Demo iPhone (synthetic)", "Product Type": "iPhone14,2", "Product Version": "17.4", "Last Backup Date": base_mtime}, open(os.path.join(B, "Info.plist"), "wb"))
plistlib.dump({"IsEncrypted": False, "Version": "10.0"}, open(os.path.join(B, "Manifest.plist"), "wb"))
plistlib.dump({"IsFullBackup": False, "SnapshotState": "finished"}, open(os.path.join(B, "Status.plist"), "wb"))
print(f"synthetic backup at {B}: {len(media)} camera-roll rows (1 missing file), 2 non-camera rows, 1 directory row")
