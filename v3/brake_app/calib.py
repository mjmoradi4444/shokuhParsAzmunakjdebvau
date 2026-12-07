"""
گواهی‌های کالیبراسیون لودسل‌ها و ساخت ضریب تبدیل ولت ← نیوتن.

دو مرحله جدا هستند:
  ۱) ولت دیتالاگر ← نیروی نمایشگر لودسل : ضریب gain (N بر V) و offset. این در گواهی نیست؛
     با «کالیبراسیون از فایل RUN» ساخته می‌شود (چند بار فشار ثابت + خواندن عدد نمایشگر).
  ۲) نیروی نمایشگر ← نیروی واقعی : از گواهی کالیبراسیون (معادله رگرسیون نمایشگر بر حسب مرجع).

گواهی‌ها: آزمایشگاه کالیبراسیون پارس صحت آزمون (PSA، NACI/LAB/223)، صدور ۱۴۰۴/۱۰/۲۰، اعتبار ۱۲ ماه.
"""
import datetime as _dt

G0 = 9.80665

CERTS = {
    "LTD_R": {
        "label": "LTD-001-D راست — لودسل ترمز دستی (RIGHT)",
        "cert_no": "M041016/212-7", "issued": "1404/10/20", "expires_g": "2027-01-10",
        "range_kgf": 90.0, "slope": 1.0015, "intercept": -0.0174,
        "u_pct": {5: 0.36, 10: 0.35, 20: 0.33, 30: 0.31, 40: 0.31, 50: 0.31, 60: 0.30, 70: 0.30, 80: 0.30, 90: 0.301},
    },
    "LTD_L": {
        "label": "LTD-001-D چپ — لودسل ترمز دستی (LEFT، ترمز عقب اسکوتر)",
        "cert_no": "M041016/212-8", "issued": "1404/10/20", "expires_g": "2027-01-10",
        "range_kgf": 90.0, "slope": 1.0015, "intercept": -0.0197,
        "u_pct": {5: 0.42, 10: 0.34, 20: 0.33, 30: 0.31, 40: 0.30, 50: 0.31, 60: 0.30, 70: 0.30, 80: 0.30, 90: 0.30},
    },
    "LTP": {
        "label": "LTP-001-D — لودسل ترمز پایی (سریال 459471)",
        "cert_no": "M041016/212-9", "issued": "1404/10/20", "expires_g": "2027-01-10",
        "range_kgf": 75.0, "slope": 1.0011, "intercept": -0.1009,
        "u_pct": {5: 1.22, 10: 0.66, 20: 0.72, 30: 0.37, 40: 0.34, 50: 0.33, 60: 0.33, 70: 0.31, 75: 0.34},
    },
}


def cert_correct_n(n_display, cert_key):
    """نیروی نمایشگر (N) ← نیروی واقعی (N) با معادله گواهی: display = slope·ref + intercept (kgf)."""
    c = CERTS.get(cert_key or "")
    if n_display is None or not c:
        return n_display
    kgf = n_display / G0
    return (kgf - c["intercept"]) / c["slope"] * G0


def cert_uncertainty_pct(n, cert_key):
    """عدم قطعیت گسترش‌یافته گواهی (k=2، ٪) در نیروی n — درون‌یابی خطی جدول گواهی."""
    c = CERTS.get(cert_key or "")
    if not c or n is None:
        return None
    kgf = abs(n) / G0
    pts = sorted(c["u_pct"].items())
    if kgf <= pts[0][0]:
        return pts[0][1]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if kgf <= x1:
            return y0 + (y1 - y0) * (kgf - x0) / (x1 - x0)
    return pts[-1][1]


def cert_status(cert_key, today=None):
    c = CERTS.get(cert_key or "")
    if not c:
        return None
    today = today or _dt.date.today()
    exp = _dt.date.fromisoformat(c["expires_g"])
    return {"key": cert_key, "label": c["label"], "cert_no": c["cert_no"], "issued": c["issued"],
            "expires": "1405/10/20", "expired": today > exp, "days_left": (exp - today).days,
            "range_kgf": c["range_kgf"]}


def find_plateaus(t, sig, min_s=0.5):
    """
    بازه‌های نیروی ثابت (فشار یا وزنه نگه‌داشته‌شده) روی یک کانال لودسل، به ترتیب زمان.
    خط پایه = صدک ۵ سیگنال (حالت بدون نیرو)، تا اگر بیشتر زمان ضبط زیر بار بوده هم درست بماند.
    مقدار هر بازه = میانه آرام‌ترین بخش آن (پنجره ۱ ثانیه‌ای با کمترین نوسان)، تا لحظه‌های بالا/پایین رفتن نیرو اثر نگذارند.
    """
    n = len(sig)
    if n < 10:
        return [], 0.0
    s = sorted(sig[::max(1, n // 20000)])
    base = s[int(0.05 * (len(s) - 1))]
    peak = s[int(0.999 * (len(s) - 1))]
    span = peak - base
    if span <= 0:
        return [], base
    thr = base + 0.15 * span
    dt = (t[-1] - t[0]) / max(1, n - 1) or 0.01
    w = max(5, int(round(1.0 / dt)))
    out, i = [], 0
    while i < n:
        if sig[i] > thr:
            j = i
            while j < n and sig[j] > thr:
                j += 1
            if t[j - 1] - t[i] >= min_s:
                seg = sig[i:j]
                best = None
                for k in range(0, max(1, len(seg) - w + 1), max(1, w // 5)):
                    win = seg[k:k + w]
                    rng = max(win) - min(win)
                    if best is None or rng < best[0]:
                        best = (rng, sorted(win)[len(win) // 2])
                ref = best[1]
                steady = sorted(x for x in seg if abs(x - ref) <= max(0.03 * (ref - base), 2 * 5.0 / 65536))
                med = steady[len(steady) // 2] if steady else ref
                spread = best[0] / max(1e-9, med - base)
                out.append({"t": round(t[i], 2), "dur": round(t[j - 1] - t[i], 2), "steady_s": round(len(steady) * dt, 1),
                            "volt": round(med - base, 6), "spread_pct": round(100 * spread, 1)})
            i = j
        else:
            i += 1
    return out, base


def fit_gain(volts, newtons):
    """N = gain·V + offset (کمترین مربعات). با یک نقطه، offset صفر است."""
    if len(volts) == 1:
        return newtons[0] / volts[0], 0.0
    n = len(volts)
    mx, my = sum(volts) / n, sum(newtons) / n
    sxx = sum((x - mx) ** 2 for x in volts)
    if sxx <= 0:
        raise ValueError("ولتاژ بازه‌ها یکسان است؛ با چند نیروی متفاوت فشار دهید")
    g = sum((x - mx) * (y - my) for x, y in zip(volts, newtons)) / sxx
    return g, my - g * mx


def calibrate_from_run(rec, side, readings_kgf, unit="kgf"):
    """
    side: "front" یا "rear". readings_kgf: اعداد خوانده‌شده از نمایشگر لودسل، به ترتیب فشارها.
    خروجی: ضریب N/V و آفست برای «نیروی نمایشگر» (اصلاح گواهی جداگانه اعمال می‌شود).
    """
    sig = rec.front if side == "front" else rec.rear
    found = find_plateaus(rec.t, sig)
    plateaus, base = found if found else ([], 0.0)
    if len(plateaus) < len(readings_kgf):
        raise ValueError(f"در فایل فقط {len(plateaus)} بازه فشار ثابت (حداقل ۰٫۵ ثانیه) پیدا شد، "
                         f"ولی {len(readings_kgf)} عدد وارد شده است")
    if len(plateaus) > len(readings_kgf):
        raise ValueError(f"در فایل {len(plateaus)} بازه فشار ثابت پیدا شد؛ برای هرکدام به ترتیب یک عدد نمایشگر وارد کنید "
                         f"(زمان‌ها: {', '.join(str(p['t']) for p in plateaus)} ثانیه)")
    volts = [p["volt"] for p in plateaus]
    newt = [float(r) * (G0 if unit == "kgf" else 1.0) for r in readings_kgf]
    if len(newt) > 1 and (max(newt) - min(newt)) < 0.3 * max(newt):
        raise ValueError("نیروها خیلی به هم نزدیک‌اند؛ برای ضریب مطمئن، فشارها را با اختلاف زیاد بدهید "
                         "(مثلاً حدود ۱۰، ۲۰ و ۳۰ kgf)")
    gain, off = fit_gain(volts, newt)
    if gain <= 0:
        raise ValueError("ضریب منفی شد — احتمالاً ترتیب اعداد با ترتیب فشارها یکی نیست یا کانال لودسل اشتباه است")
    rows = []
    for p, r, y in zip(plateaus, readings_kgf, newt):
        pred = gain * p["volt"] + off
        rows.append({**p, "display_kgf": float(r), "unit": unit, "N": round(y, 2), "fit_N": round(pred, 2),
                     "resid_pct": round(100 * (pred - y) / y, 2) if y else None,
                     "unsteady": p["spread_pct"] > 10})
    return {"gain": round(gain, 3), "offset": round(off, 3), "base_volt": round(base, 6), "points": rows}
