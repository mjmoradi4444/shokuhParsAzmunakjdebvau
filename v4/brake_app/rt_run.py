"""
خواندن مستقیم فایل‌های باینری .RUN دیتالاگر Race Technology (DL1 / DL2)
—— بدون نیاز به نرم‌افزار Run Processor یا Analysis.

قالب داده (مستند رسمی Race Technology — Serial Data Format):
  هر پیام:  [شماره کانال][داده ...][checksum]
  checksum = مجموع همه بایت‌های پیام (با شماره کانال) به پیمانه ۲۵۶
  طول پیام‌ها ثابت است، به‌جز کانال‌های 3, 19, 102 که بایت دوم طول داده است.

کانال‌هایی که استفاده می‌شوند:
  9   Time Stamp          : (D1<<16 | D2<<8 | D3) × 0.01 s
  64  Processed Speed     : عدد ۲۴ بیتی علامت‌دار × 0.001379060159 km/h   (۱۰۰ هرتز)
  20..51 Analogue 1..32   : (D1<<8 | D2) × 5/65536 V   — لودسل‌ها روی این کانال‌ها هستند
  8   Accelerations       : شتاب طولی/عرضی (g)
  10  GPS Position        : طول/عرض جغرافیایی × 1e-7
  7   GPS Time            : میلی‌ثانیه از ابتدای هفته GPS

زمان هر نمونه سرعت = شماره نمونه × ۰٫۰۱ ثانیه (کانال سرعت ۱۰۰ هرتز ثابت است).
ناپیوستگی مُهرهای زمانی (افتادگی داده) کشف و در «ناهنجاری‌ها» ثبت می‌شود؛ توقفی که روی
چنین نقطه‌ای بیفتد قابل ثبت خودکار نیست.
"""
import hashlib
from pathlib import Path

SPEED_SCALE = 0.001379060159
ANALOG_SCALE = 5.0 / 65536.0
TICK = 0.01

_LEN = {1: 9, 2: 11, 4: 7, 5: 21, 6: 6, 7: 6, 8: 6, 9: 5, 10: 14, 11: 10, 12: 3,
        14: 5, 15: 5, 16: 5, 17: 5, 18: 5, 52: 67, 53: 11, 54: 6, 55: 10, 56: 10,
        57: 10, 58: 11, 59: 11, 60: 11, 61: 11, 62: 11, 63: 3, 64: 5, 65: 30, 66: 11,
        67: 4, 68: 4, 69: 42, 70: 42, 71: 3, 72: 5, 73: 5, 74: 5, 75: 6, 76: 24, 77: 3,
        78: 6, 79: 4, 80: 4, 81: 5, 82: 5, 83: 5, 84: 5, 85: 10, 86: 5, 87: 5, 88: 5,
        89: 5, 90: 6, 91: 5, 92: 4, 93: 5, 94: 6, 95: 5, 96: 10, 97: 8, 101: 19, 103: 17,
        104: 9, 105: 11}
for _a in range(20, 52):
    _LEN[_a] = 4
_VARLEN = (3, 19, 102)


def iter_messages(data):
    """پیمایش پیام‌های معتبر (با checksum درست). بایت‌های نامعتبر یکی‌یکی رد می‌شوند."""
    p, n, skipped = 0, len(data), 0
    while p < n - 1:
        t = data[p]
        ln = data[p + 1] + 3 if t in _VARLEN else _LEN.get(t)
        if ln and p + ln <= n and (sum(data[p:p + ln - 1]) & 0xFF) == data[p + ln - 1]:
            yield t, data[p + 1:p + ln - 1]
            p += ln
        else:
            p += 1
            skipped += 1
    iter_messages.skipped = skipped


class Recording:
    """سری زمانی یکسان‌شده یک فایل آزمون (خروجی مشترک RUN و CSV)."""

    def __init__(self):
        self.t = []          # s
        self.v = []          # km/h
        self.dist = []       # m  (انتگرال سرعت)
        self.front = []      # لودسل ترمز دستی (ولت برای RUN، نیوتن برای CSV)
        self.rear = []       # لودسل ترمز پایی
        self.force_unit = "V"
        self.meta = {}
        self.anomalies = []  # [(t, توضیح)]
        self.gaps = []       # [(t_start, t_end)] بازه‌هایی که داده ندارند

    def finish(self):
        d = [0.0]
        for i in range(1, len(self.t)):
            dt = self.t[i] - self.t[i - 1]
            if dt <= 0 or dt > 3.0:          # گسست بزرگ — مسافت قابل برآورد نیست
                d.append(d[-1])
                continue
            d.append(d[-1] + (self.v[i] + self.v[i - 1]) / 2.0 / 3.6 * dt)
        self.dist = d
        return self


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_run(path, front_channel=6, rear_channel=8):
    """خواندن فایل .RUN و ساخت Recording. front/rear_channel شماره ورودی آنالوگ (۱..۳۲) است."""
    data = Path(path).read_bytes()
    rec = Recording()
    rec.force_unit = "V"
    an_front_id = 19 + int(front_channel)
    an_rear_id = 19 + int(rear_channel)

    # کانال سرعت (۶۴) با نرخ ثابت ۱۰۰ هرتز ثبت می‌شود؛ پیام‌ها در دیتالاگر به‌صورت
    # دسته‌ای (burst) نوشته می‌شوند، پس زمان هر نمونه = شماره نمونه × ۰٫۰۱ ثانیه.
    # مُهرهای زمانی (کانال ۹) فقط برای کشف افتادگی/جابه‌جایی داده استفاده می‌شوند.
    ts_prev = None
    idx_prev = 0
    cur_front = 0.0
    cur_rear = 0.0
    seen_front = seen_rear = False
    analog_counts = {}
    lat = lon = None
    ts_marks = []            # (اندیس نمونه، مُهر زمانی)

    for t, b in iter_messages(data):
        if t == 9:
            ts = (b[0] << 16) | (b[1] << 8) | b[2]
            ts_marks.append((len(rec.v), ts))
        elif t == 64:
            raw = (b[0] << 16) | (b[1] << 8) | b[2]
            if raw & 0x800000:
                raw -= 1 << 24
            rec.v.append(max(raw * SPEED_SCALE, 0.0))
            rec.front.append(cur_front)
            rec.rear.append(cur_rear)
        elif 20 <= t <= 51:
            val = ((b[0] << 8) | b[1]) * ANALOG_SCALE
            analog_counts[t - 19] = analog_counts.get(t - 19, 0) + 1
            if t == an_front_id:
                cur_front, seen_front = val, True
            if t == an_rear_id:
                cur_rear, seen_rear = val, True
        elif t == 10 and lat is None:
            lo = int.from_bytes(b[0:4], "big", signed=True) * 1e-7
            la = int.from_bytes(b[4:8], "big", signed=True) * 1e-7
            if 10 < abs(la) < 80 and 0 < abs(lo) < 180:
                lat, lon = la, lo

    # کشف افتادگی داده: پیشروی مُهر زمانی بیشتر از پیشروی شمار نمونه‌ها.
    # تک‌مُهرهای خراب (که بلافاصله برمی‌گردند) نادیده گرفته می‌شوند و جابه‌جایی‌های رفت‌وبرگشتی
    # نزدیک به هم با هم جمع می‌شوند تا فقط «کسری خالص» نمونه‌ها باقی بماند.
    raw_events = []
    for q in range(1, len(ts_marks) - 1):
        (i0, s0), (i1, s1), (i2, s2) = ts_marks[q - 1], ts_marks[q], ts_marks[q + 1]
        e01 = (s1 - s0) - (i1 - i0)
        e12 = (s2 - s1) - (i2 - i1)
        if abs(e01) > 12 and abs(e12) > 12 and abs((s2 - s0) - (i2 - i0)) <= 12:
            continue                                   # یک مُهر خراب منفرد
        if abs(e01) > 12:
            raw_events.append([i1, e01])
    clusters = []
    for i1, e in raw_events:
        if clusters and i1 - clusters[-1][2] <= 300:   # کمتر از ۳ ثانیه فاصله ← یک رخداد
            clusters[-1][1] += e
            clusters[-1][2] = i1
        else:
            clusters.append([i1, e, i1])
    insert_at = {}
    for i_start, net, i_end in clusters:
        if net > 5:                                    # بیش از ۰٫۰۵ ثانیه داده افتاده
            insert_at[i_start] = net * TICK
            rec.gaps.append((i_start * TICK, net * TICK))
        elif net < -5:
            rec.anomalies.append((i_start * TICK, f"جابه‌جایی زمان ثبت ({net * TICK:+.2f} s) در نمونه {i_start}"))

    # محور زمان: نمونه‌ها با گام ۰٫۰۱ ثانیه + درج فاصله در محل افتادگی داده
    offset = 0.0
    rec.t = []
    gap_times = []
    for i in range(len(rec.v)):
        if i in insert_at:
            gap_times.append((i * TICK + offset, insert_at[i]))
            offset += insert_at[i]
        rec.t.append(i * TICK + offset)
    rec.gaps = [(t0, t0 + g) for t0, g in gap_times]
    for t0, g in gap_times:
        rec.anomalies.append((t0, f"افتادگی {g:.2f} ثانیه داده در ثانیه {t0:.1f} (سرعت در این فاصله درون‌یابی شد)"))

    if len(rec.t) < 50:
        raise ValueError("فایل RUN داده سرعت کافی ندارد (کمتر از ۵۰ نمونه). فایل ناقص یا خراب است.")

    rec.meta = {
        "source_type": "RUN",
        "file": Path(path).name,
        "sha256": file_sha256(path),
        "bytes": len(data),
        "skipped_bytes": getattr(iter_messages, "skipped", 0),
        "samples": len(rec.t),
        "duration_s": round(rec.t[-1] - rec.t[0], 2),
        "latitude": round(lat, 6) if lat is not None else None,
        "longitude": round(lon, 6) if lon is not None else None,
        "analog_channels": {str(k): v for k, v in sorted(analog_counts.items())},
        "front_channel": int(front_channel),
        "rear_channel": int(rear_channel),
        "front_present": seen_front,
        "rear_present": seen_rear,
    }
    return rec.finish()
