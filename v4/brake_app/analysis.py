"""
تشخیص توقف‌ها (رویدادهای ترمزگیری) و محاسبه پارامترهای هر توقف.

قاعده‌ها:
  شروع ترمزگیری  : لحظه‌ای که نیروی لودسل از خط پایه بالا می‌رود (کنترل ترمز فعال می‌شود)
                   — اگر لودسل سیگنال ندارد: لحظه شروع کاهش پیوسته سرعت (با برچسب هشدار)
  V              : سرعت در لحظه شروع ترمزگیری
  پایان          : سرعت به STOP_KMH برسد (توقف کامل)
  L              : مسافت از «شروع ترمزگیری مؤثر» تا توقف کامل (انتگرال سرعت)
                   شروع ترمزگیری مؤثر = دیرترین از دو لحظه: (۱) شروع نیروی لودسل، (۲) لحظه‌ای که شتاب
                   منفی از DECEL_START بیشتر می‌شود. دلیل: راکب گاهی پا/دست را بی‌اثر روی پدال/اهرم
                   می‌گذارد؛ این فاصله ترمزگیری نیست. راستی‌آزمایی با گزارش رسمی هوندا CBR250 (000008):
                   خطای L از ۱۲٫۱ به ۳٫۶ متر (RMSE) کاهش یافت. با تنظیم l_start="force" رفتار قبلی برمی‌گردد.
                   l_start="force" (پیش‌فرض از نسخه ۴٫۲، طبق «دستورالعمل جامع آزمون ترمز» آزمایشگاه، بند تعاریف:
                   «مسافت توقف = از نقطه‌ای که راکب شروع به فعال‌کردن کنترل ترمز می‌کند تا توقف کامل؛ اگر دو کنترل
                   لازم است، از نقطه فعال‌شدن اولین کنترل»؛ V1 = سرعت در همان لحظه).
                   l_start="vp" (روال قبلی آزمایشگاه): اگر سرعت لحظه ترمز بیشتر از Vp
                   باشد، L و V از لحظه‌ای که سرعت به Vp (۶۰) می‌رسد شمرده می‌شوند؛ وگرنه همان شروع ترمزگیری مؤثر.
  amfdd          : (vb² − ve²) / (25.92 (se − sb))  با vb = 0.8V و ve = 0.1V
  amax           : بیشینه شتاب منفی (از مشتق سرعت هموارشده)
  نیروی کنترل    : میانگین نیروی لودسل در فاز فعال ترمزگیری
  نوع ترمز       : از اینکه کدام لودسل فعال بوده (جلو / عقب / هر دو = همزمان)
"""
import math

from .calib import cert_correct_n

STOP_KMH = 0.5
MIN_START_KMH = 25.0
MIN_TEST_FRAC = 0.70      # توقف‌های با V کمتر از ۷۰٪ Vp جزو آزمون نیستند
RELEASE_S = 1.0
DECEL_START = 0.3        # m/s² — آستانه شروع ترمزگیری مؤثر برای مسافت L
SMOOTH_S = 0.20


def _median(xs):
    s = sorted(xs)
    n = len(s)
    if not n:
        return 0.0
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2.0


def _pct(xs, q):
    s = sorted(xs)
    if not s:
        return 0.0
    i = min(len(s) - 1, max(0, int(round(q * (len(s) - 1)))))
    return s[i]


def channel_levels(sig, unit="V"):
    """خط پایه، نویز و آستانه یک کانال نیرو (مقاوم در برابر داده پرت).
    کانالی که دامنه تغییراتش از حداقل مطلق کمتر باشد «بدون فعالیت» است (لودسل وصل نیست/استفاده نشده)."""
    step = max(1, len(sig) // 20000)
    sample = sig[::step]
    base = _median(sample)
    mad = _median([abs(x - base) for x in sample]) or 1e-9
    peak = _pct(sample, 0.995)
    span = peak - base
    min_span = 0.004 if unit == "V" else 25.0        # ≈ ۵۰ شمارش مبدل / ۲۵ نیوتن
    live = span > max(12 * mad, min_span)
    thr = base + max(6 * mad, 0.15 * span) if live else float("inf")
    onset = base + max(3 * mad, 0.04 * span) if live else float("inf")
    return {"base": base, "mad": mad, "peak": peak, "thr": thr, "onset": onset, "live": live}


def _interp_dist_at_speed(t_idx, v, d, target):
    """مسافت در اولین لحظه‌ای که سرعت (رو به پایین) به target می‌رسد — با درون‌یابی خطی."""
    for i in t_idx:
        if v[i] <= target:
            if i == t_idx[0]:
                return d[i]
            j = i - 1
            dv = v[j] - v[i]
            if dv <= 0:
                return d[i]
            f = (v[j] - target) / dv
            return d[j] + f * (d[i] - d[j])
    return None


def mfdd(v, d, a, b, v0):
    vb, ve = 0.8 * v0, 0.1 * v0
    idx = list(range(a, b + 1))
    sb = _interp_dist_at_speed(idx, v, d, vb)
    se = _interp_dist_at_speed(idx, v, d, ve)
    if sb is None or se is None or se <= sb:
        return None
    return (vb * vb - ve * ve) / (25.92 * (se - sb))


def _smoothed_decel(t, v, a, b, gaps=()):
    """
    شتاب منفی (m/s²) از مشتق سرعت: ابتدا فیلتر میانه ۷ نمونه‌ای (حذف جهش‌های تک‌نمونه‌ای
    سرعت GPS)، سپس میانگین متحرک SMOOTH_S، سپس مشتق مرکزی.
    """
    dt = (t[b] - t[a]) / max(1, b - a) or 0.01
    lo, hi = max(0, a - 20), min(len(v) - 1, b + 20)
    seg = v[lo:hi + 1]
    med = []
    for i in range(len(seg)):
        w = seg[max(0, i - 3):i + 4]
        med.append(sorted(w)[len(w) // 2])
    h = max(1, int(round(SMOOTH_S / dt / 2)))
    ma = []
    for i in range(len(med)):
        w = med[max(0, i - h):i + h + 1]
        ma.append(sum(w) / len(w))
    out = []
    for i in range(a - lo + 1, b - lo):
        if 0 < i < len(ma) - 1:
            ddt = t[lo + i + 1] - t[lo + i - 1]
            ti = t[lo + i]
            near_gap = any(g0 - 0.4 <= ti <= g1 + 0.4 for g0, g1 in gaps)
            if 0 < ddt <= 4 * dt and not near_gap:  # روی محل افتادگی داده مشتق گرفته نمی‌شود
                out.append(-(ma[i + 1] - ma[i - 1]) / 3.6 / ddt)
    return out


def detect_stops(rec, vp=60.0, force_cal=None, l_start="vp"):
    """
    force_cal: {"front": (gain, offset), "rear": (gain, offset)} برای تبدیل ولت به نیوتن.
               اگر None باشد و واحد ولت است، نیرو «کالیبره‌نشده» گزارش می‌شود.
    """
    t, v, d = rec.t, rec.v, rec.dist
    n = len(t)
    lf = channel_levels(rec.front, rec.force_unit)
    lr = channel_levels(rec.rear, rec.force_unit)
    act = [(rec.front[i] > lf["thr"]) or (rec.rear[i] > lr["thr"]) for i in range(n)]

    starts = []
    i = 0
    while i < n:
        if act[i] and v[i] >= MIN_START_KMH:
            # برگشت به عقب تا لحظه شروع اعمال نیرو
            a = i
            while a > 0 and (rec.front[a - 1] > lf["onset"] or rec.rear[a - 1] > lr["onset"]) \
                    and t[i] - t[a - 1] < 1.5:
                a -= 1
            starts.append((a, "force"))
            # رد شدن تا پایان این ترمزگیری
            j = i
            while j < n and v[j] > STOP_KMH and (act[j] or t[j] - t[i] < 0.3 or
                                                   _recent_active(act, t, j, RELEASE_S)):
                j += 1
            i = j + 1
        else:
            i += 1

    # توقف‌هایی که لودسل ثبت نکرده (مثلاً لودسل وصل نبوده) — از روی افت سرعت، تا هیچ توقفی
    # از چشم کارشناس پنهان نماند. شرط: از ≥۴۰ km/h تا توقف کامل با کاهش پیوسته سرعت.
    force_stops = []
    for a, _ in starts:
        j = a
        while j < n - 1 and v[j] > STOP_KMH and t[j] - t[a] < 30:
            j += 1
        force_stops.append((t[a], t[j]))
    i = 1
    while i < n:
        if v[i] <= STOP_KMH < v[i - 1]:                 # لحظه توقف
            j = i
            # عقب‌گرد تا شروع کاهش پیوسته سرعت (میانگین ۰٫۳ ثانیه قبل بیشتر از بعد)
            k = j
            w = 30
            while k - w > 0 and t[j] - t[k] < 25:
                before = sum(v[k - w:k]) / w
                after = sum(v[k:k + w]) / w
                if before <= after + 0.25:
                    break
                k -= 5
            v0 = v[k]
            dup = any(abs(te - t[j]) < 3.0 or ts_ <= t[k] <= te for ts_, te in force_stops)
            if v0 >= 40 and not dup:
                starts.append((k, "speed"))
            # تا وقتی موتور دوباره راه نیفتاده، توقف تکراری ثبت نشود
            while i < n and v[i] < 5:
                i += 1
        i += 1
    starts.sort()

    stops = []
    ignored = 0
    for a, how in starts:
        s_ = _measure(rec, a, how, lf, lr, vp, force_cal, 0, l_start)
        drop = s_["V"] - s_["V_end"]
        # ضربه‌های کوتاه ترمز و ترمزگیری‌های کم‌سرعت (خارج از آزمون) کنار گذاشته می‌شوند
        if s_["V"] < MIN_TEST_FRAC * vp or (not s_["complete"] and drop < 0.5 * s_["V"]):
            ignored += 1
            continue
        stops.append(s_)
    for k, s_ in enumerate(stops, 1):
        s_["id"] = k
    return stops, {"front": lf, "rear": lr, "ignored": ignored}


def _recent_active(act, t, j, window):
    q = j
    while q >= 0 and t[j] - t[q] <= window:
        if act[q]:
            return True
        q -= 1
    return False


def _effective_start(t, v, a, b, v0):
    """
    شروع ترمزگیری مؤثر: از لحظه‌ای که سرعت به ۰٫۹۵V رسیده به عقب می‌رویم تا جایی که شتاب منفی
    (میانگین ±۰٫۱ ثانیه) کمتر از DECEL_START شود؛ هرگز زودتر از شروع نیروی لودسل (a) نیست.
    """
    i95 = next((i for i in range(a, b + 1) if v[i] <= 0.95 * v0), None)
    if i95 is None:
        return a
    def dec(i, w=10):
        lo, hi = max(0, i - w), min(len(v) - 1, i + w)
        dt = t[hi] - t[lo]
        return (v[lo] - v[hi]) / 3.6 / dt if dt > 0 else 0.0
    k = i95
    while k > a and dec(k) > DECEL_START:
        k -= 1
    return k


def _measure(rec, a, how, lf, lr, vp, force_cal, k, l_start="vp"):
    t, v, d = rec.t, rec.v, rec.dist
    n = len(t)
    v0 = v[a]
    issues, warns = [], []

    # پایان: توقف کامل. اگر سرعت دوباره بالا رفت یا ترمز بالاتر از ۰٫۱V رها شد ← ناقص.
    # رهاسازی زیر ۰٫۱V (عادت رایج راکب در لحظات آخر) مجاز است؛ مسافت تا توقف کامل حساب می‌شود.
    b = a
    vmin = v0
    released = False
    extrapolate = False
    i_min = a
    release_v = None
    last_act = a
    while b + 1 < n and v[b] > STOP_KMH:
        b += 1
        if rec.front[b] > lf["thr"] or rec.rear[b] > lr["thr"]:
            last_act = b
        if v[b] < vmin:
            vmin, i_min = v[b], b
        if v[b] > vmin + 3.0:
            if vmin <= 0.1 * v0:
                # زیر ۰٫۱V رها و دوباره حرکت کرده — تا کمینه سرعت، سپس برون‌یابی تا صفر
                b = i_min
                extrapolate = True
            else:
                released = True
            break
        if how == "force" and t[b] - t[last_act] > RELEASE_S:
            if v[last_act] > 0.1 * v0:
                released = True
                break
            if release_v is None:
                release_v = v[last_act]
        if t[b] - t[a] > 25:
            released = True
            break
    complete = (v[b] <= STOP_KMH or extrapolate) and not released
    if not complete:
        issues.append(f"توقف کامل نشد (ترمز در سرعت {v[b]:.1f} km/h رها شد)")
    elif release_v is not None and not extrapolate:
        warns.append(f"ترمز در {release_v:.1f} km/h (زیر ۰٫۱V) رها شد؛ مسافت تا توقف کامل محاسبه شد")

    L_force = d[b] - d[a]
    a_L = _effective_start(t, v, a, b, v0) if (l_start in ("decel", "vp") and complete) else a
    v_onset = v0
    if l_start == "vp" and complete and v0 > vp:
        i_vp = next((i for i in range(a, b + 1) if v[i] <= vp), a_L)
        if i_vp > a_L:
            a_L = i_vp
            v0 = v[a_L]
            warns.append(f"سرعت لحظه ترمز {v_onset:.2f} km/h بود؛ طبق روال آزمایشگاه V و L از لحظه رسیدن سرعت به "
                         f"{vp:g} km/h شمرده شد")
    pre_brake = t[a_L] - t[a]
    L = d[b] - d[a_L]
    if pre_brake > 0.5:
        warns.append(f"کنترل ترمز {pre_brake:.1f} ثانیه پیش از نقطه شروع L لمس شده بود "
                     f"(اگر L از لحظه اولین نیرو حساب شود: {L_force:.1f} m)")
    m = mfdd(v, d, a_L if l_start == "vp" else a, b, v0) if complete else None
    if extrapolate and m:
        extra = (v[b] / 3.6) ** 2 / (2 * m)
        L += extra
        warns.append(f"ترمز در {v[b]:.1f} km/h (زیر ۰٫۱V) رها شد؛ {extra:.2f} m باقی‌مانده تا توقف با amfdd برون‌یابی شد")
    # Lc از مقادیر گردشده V و L (همان اعدادی که در پرتال وارد می‌شوند) تا با فرمول پرتال یکسان باشد
    Lc = round(L, 2) * (vp / round(v0, 2)) ** 2 if v0 > 0 else None
    if complete and m is None:
        issues.append("amfdd قابل محاسبه نیست")
    decs = _smoothed_decel(t, v, a, b, rec.gaps) if b - a > 4 else []
    amax = max(decs) if decs else None

    # برای آزمون ترمز خیس طبق استاندارد ۱۳۲۶۳:۱۴۰۳ (R78) بند پ-۶:
    #   dec_05_10 = میانگین شتاب منفی در بازه ۰٫۵ تا ۱٫۰ ثانیه پس از فعال‌شدن کنترل ترمز
    #   amax_ex   = حداکثر شتاب منفی در کل توقف به‌جز ۰٫۵ ثانیه پایانی
    def v_at(tt):
        for i in range(a, b + 1):
            if t[i] >= tt:
                if i == a:
                    return v[i]
                f = (tt - t[i - 1]) / (t[i] - t[i - 1]) if t[i] > t[i - 1] else 0
                return v[i - 1] + f * (v[i] - v[i - 1])
        return None
    v05, v10 = v_at(t[a] + 0.5), v_at(t[a] + 1.0)
    dec_05_10 = (v05 - v10) / 3.6 / 0.5 if (v05 is not None and v10 is not None) else None
    b_ex = b
    while b_ex > a and t[b] - t[b_ex] < 0.5:
        b_ex -= 1
    decs_ex = _smoothed_decel(t, v, a, b_ex, rec.gaps) if b_ex - a > 4 else []
    amax_ex = max(decs_ex) if decs_ex else None

    # نیروها
    def active_mean(sig, lv):
        vals = [sig[i] for i in range(a, b + 1) if sig[i] > lv["thr"]]
        return (sum(vals) / len(vals), len(vals)) if vals else (None, 0)

    fm, fcount = active_mean(rec.front, lf)
    rm, rcount = active_mean(rec.rear, lr)
    dur_n = max(1, b - a + 1)
    f_on = fcount / dur_n > 0.25
    r_on = rcount / dur_n > 0.25
    if f_on and r_on:
        brake = "combined"
    elif f_on:
        brake = "front"
    elif r_on:
        brake = "rear"
    else:
        brake = "unknown"
        warns.append("لودسل‌ها نیرویی ثبت نکرده‌اند — نوع ترمز را دستی مشخص کنید")
    if how == "speed":
        warns.append("شروع ترمزگیری از روی افت سرعت تشخیص داده شد، نه لودسل؛ لحظه فعال‌شدن کنترل ترمز معلوم نیست، "
                     "پس L ممکن است کمی کمتر از مقدار واقعی باشد")

    def to_n(val, ch):
        if val is None:
            return None
        if rec.force_unit == "N":
            return val
        cal = (force_cal or {}).get(ch)
        if not cal or not cal[0]:
            return None
        base = (lf if ch == "front" else lr)["base"]
        if len(cal) > 3 and cal[3] == "lab":
            # روش نرم‌افزار Race Technology آزمایشگاه: ولتاژ خام بدون کم‌کردن پایه فایل + نیروی سکون ثابت لودسل
            # (در خروجی RT در حالت بی‌باری: دست ≈ 1.09 N، پا ≈ 7.78 N). روی گزارش هوندا خطای میانگین ۰٫۷٪.
            n_disp = val * float(cal[0]) + float(cal[4] or 0.0)
        else:
            n_disp = (val - base) * float(cal[0]) + float(cal[1] or 0.0)
        # اصلاح نمایشگر ← نیروی واقعی با معادله گواهی کالیبراسیون (اگر گواهی انتخاب شده باشد)
        return cert_correct_n(n_disp, cal[2] if len(cal) > 2 else None)

    f_front = to_n(fm if f_on else None, "front")
    f_rear = to_n(rm if r_on else None, "rear")
    if f_front is not None and not (0 < f_front <= 250):
        warns.append(f"نیروی اهرم جلو {f_front:.0f} N غیرعادی است (حد استاندارد کنترل دستی ۲۰۰ N) — ضریب کالیبراسیون را بررسی کنید")
    if f_rear is not None and not (0 < f_rear <= 600):
        warns.append(f"نیروی کنترل عقب {f_rear:.0f} N غیرعادی است — ضریب کالیبراسیون را بررسی کنید")

    # ناهنجاری زمانی داخل بازه
    gap_total = sum(min(g1, t[b]) - max(g0, t[a]) for g0, g1 in rec.gaps if g0 <= t[b] and g1 >= t[a])
    if gap_total > 1.0:
        issues.append(f"{gap_total:.2f} ثانیه داده در حین ترمزگیری افتاده است — مسافت قابل اعتماد نیست؛ توقف دیگری انتخاب کنید")
    elif gap_total > 0:
        warns.append(f"{gap_total:.2f} ثانیه افتادگی داده در حین ترمزگیری با درون‌یابی سرعت ترمیم شد")

    if complete:
        if not (1.0 <= L <= 200):
            issues.append(f"مسافت توقف غیرعادی ({L:.1f} m)")
        if m is not None and not (0.5 <= m <= 12):
            issues.append(f"amfdd غیرعادی ({m:.2f})")
        if amax is not None and m is not None and amax < m * 0.95:
            warns.append("amax کمتر از amfdd است — داده سرعت را بررسی کنید")
        if amax is not None and m is not None and amax > 2.2 * m + 1:
            warns.append(f"amax ({amax:.2f}) نسبت به amfdd بسیار بزرگ است — احتمال جهش در سیگنال سرعت")

    return {
        "id": k,
        "t_start": round(t[a], 2),
        "t_end": round(t[b], 2),
        "i_start": a,
        "i_end": b,
        "detected_by": how,
        "brake": brake,
        "complete": complete,
        "V": round(v0, 2),
        "V_onset": round(v_onset, 2),
        "V_end": round(v[b], 2),
        "L": round(L, 2),
        "L_from_force": round(L_force + (L - (d[b] - d[a_L])), 2),
        "pre_brake_s": round(pre_brake, 2),
        "l_start": l_start,
        "Lc": round(Lc, 2) if Lc is not None else None,
        "amfdd": round(m, 2) if m is not None else None,
        "amax": round(amax, 2) if amax is not None else None,
        "dec_05_10": round(dec_05_10, 2) if dec_05_10 is not None else None,
        "amax_ex": round(amax_ex, 2) if amax_ex is not None else None,
        "duration": round(t[b] - t[a], 2),
        "force_front_raw": round(fm, 5) if (fm is not None and f_on) else None,
        "force_rear_raw": round(rm, 5) if (rm is not None and r_on) else None,
        "force_front_N": round(f_front, 1) if f_front is not None else None,
        "force_rear_N": round(f_rear, 1) if f_rear is not None else None,
        "force_unit_raw": rec.force_unit,
        "issues": issues,
        "warnings": warns,
        "valid": complete and not issues,
    }


def chart_series(rec, max_points=1500):
    step = max(1, len(rec.t) // max_points)
    return {
        "t": [round(x, 2) for x in rec.t[::step]],
        "v": [round(x, 2) for x in rec.v[::step]],
        "front": [round(x, 5) for x in rec.front[::step]],
        "rear": [round(x, 5) for x in rec.rear[::step]],
        "unit": rec.force_unit,
    }
