"""
خواندن خروجی CSV نرم‌افزار Race Technology (Export all data) — مسیر جایگزین برای وقتی
که به‌جای فایل RUN، فایل CSV کامل در دست است. در این حالت نیروی لودسل‌ها به نیوتن است.
"""
import csv
import io
from pathlib import Path

from .rt_run import Recording, file_sha256

COLS = {
    "t": ("time [s]",),
    "v": ("speed [kph]", "speed [km/h]"),
    "front": ("front load cell hand brake [n]",),
    "rear": ("rear load cell foot brake [n]",),
}


def _decode(raw):
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def read_csv_export(path):
    text = _decode(Path(path).read_bytes())
    lines = text.splitlines()
    hdr = None
    meta = {}
    for i, ln in enumerate(lines[:200]):
        if "time [s]" in ln.lower():
            hdr = i
            break
        if ":" in ln:
            k, _, v = ln.partition(":")
            meta[k.strip()] = v.strip().strip(",")
    if hdr is None:
        raise ValueError("این فایل CSV داده زمانی ندارد (ستون time [s] پیدا نشد). "
                         "احتمالاً فقط خلاصه/سرصفحه است — فایل RUN همان آزمون را بدهید.")
    reader = csv.reader(io.StringIO("\n".join(lines[hdr:])))
    names = [c.strip().lower() for c in next(reader)]

    def idx(key):
        for cand in COLS[key]:
            if cand in names:
                return names.index(cand)
        return None

    it, iv, jf, jr = idx("t"), idx("v"), idx("front"), idx("rear")
    if it is None or iv is None:
        raise ValueError("ستون‌های زمان یا سرعت در CSV نیست.")
    rec = Recording()
    rec.force_unit = "N"
    for row in reader:
        try:
            t = float(row[it]); v = float(row[iv])
        except (ValueError, IndexError):
            continue
        rec.t.append(t)
        rec.v.append(max(v, 0.0))
        rec.front.append(float(row[jf]) if jf is not None and row[jf].strip() else 0.0)
        rec.rear.append(float(row[jr]) if jr is not None and row[jr].strip() else 0.0)
    if len(rec.t) < 50:
        raise ValueError("CSV داده کافی ندارد.")
    rec.meta = {
        "source_type": "CSV",
        "file": Path(path).name,
        "sha256": file_sha256(path),
        "samples": len(rec.t),
        "duration_s": round(rec.t[-1] - rec.t[0], 2),
        "latitude": meta.get("Latitude"),
        "longitude": meta.get("Longitude"),
        "front_present": jf is not None,
        "rear_present": jr is not None,
    }
    return rec.finish()
