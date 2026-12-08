"""
تعریف «جایگاه‌های آزمون» (هر جایگاه = یک توقف که در یک بخش فرم پرتال ثبت می‌شود)
و نگاشت خودکار فایل‌ها/توقف‌ها به جایگاه‌ها از روی نام فایل.

واژه‌های نام فایل (قرارداد فعلی پیست):
  khoshk = خشک      khis = خیس       babar / babbar = تحت بار     bibar = بدون بار
  glo / jelo = جلو   aghab = عقب      tarkibi = همزمان/ترکیبی
  paye = آزمون پایه (نوع 0)          etlaf = اتلاف حرارت (آزمون نوع I)
"""
import re

SLOTS = [
    # key, گروه, عنوان, ترمز, شرایط
    ("t0_front", "type0", "آزمون نوع 0 (تحت بار) — ترمز جلو", "front", "base"),
    ("t0_rear", "type0", "آزمون نوع 0 (تحت بار) — ترمز عقب", "rear", "base"),
    ("t0_comb", "type0", "آزمون نوع 0 (تحت بار) — ترمزگیری همزمان", "combined", "base"),
    ("wet_u_f_dry", "wet_u_f", "ترمز خیس بدون بار — جلو — ترمز خشک", "front", "dry_u"),
    ("wet_u_f_wet", "wet_u_f", "ترمز خیس بدون بار — جلو — ترمز خیس", "front", "wet_u"),
    ("wet_u_r_dry", "wet_u_r", "ترمز خیس بدون بار — عقب — ترمز خشک", "rear", "dry_u"),
    ("wet_u_r_wet", "wet_u_r", "ترمز خیس بدون بار — عقب — ترمز خیس", "rear", "wet_u"),
    ("wet_l_f_dry", "wet_l_f", "ترمز خیس تحت بار — جلو — ترمز خشک", "front", "dry_l"),
    ("wet_l_f_wet", "wet_l_f", "ترمز خیس تحت بار — جلو — ترمز خیس", "front", "wet_l"),
    ("wet_l_r_dry", "wet_l_r", "ترمز خیس تحت بار — عقب — ترمز خشک", "rear", "dry_l"),
    ("wet_l_r_wet", "wet_l_r", "ترمز خیس تحت بار — عقب — ترمز خیس", "rear", "wet_l"),
    ("fade_f_init", "fade_f", "اتلاف حرارت — جلو — آزمون پایه اولیه", "front", "fade_init"),
    ("fade_f_final", "fade_f", "اتلاف حرارت — جلو — آزمون پایه نهایی (داغ)", "front", "fade_final"),
    ("fade_r_init", "fade_r", "اتلاف حرارت — عقب — آزمون پایه اولیه", "rear", "fade_init"),
    ("fade_r_final", "fade_r", "اتلاف حرارت — عقب — آزمون پایه نهایی (داغ)", "rear", "fade_final"),
]
SLOT_BY_KEY = {s[0]: s for s in SLOTS}

GROUPS = {
    "type0": "بند الف ۲-۱ — آزمون نوع 0 (ترمزهای سرد، تحت بار)",
    "wet_u_f": "بند ۱-۲-۴ — ترمز خیس، بدون بار، ترمز جلو",
    "wet_u_r": "بند ۱-۲-۴ — ترمز خیس، بدون بار، ترمز عقب",
    "wet_l_f": "بند ۱-۲-۴ — ترمز خیس، تحت بار، ترمز جلو",
    "wet_l_r": "بند ۱-۲-۴ — ترمز خیس، تحت بار، ترمز عقب",
    "fade_f": "بند الف ۱-۴ — آزمون نوع I (اتلاف حرارت)، ترمز جلو",
    "fade_r": "بند الف ۱-۴ — آزمون نوع I (اتلاف حرارت)، ترمز عقب",
}

BRAKE_FA = {"front": "جلو", "rear": "عقب", "combined": "همزمان", "unknown": "نامشخص"}


def parse_name(filename):
    """برچسب‌های آزمون از نام فایل."""
    stem = re.sub(r"\.(run|csv)$", "", filename, flags=re.I).lower()
    tok = set(re.findall(r"[a-z]+", stem))
    tags = {
        "dry": "khoshk" in tok,
        "wet": "khis" in tok,
        "loaded": bool(tok & {"babar", "babbar"}),
        "unloaded": "bibar" in tok,
        "front": bool(tok & {"glo", "jelo", "aghabglo"}),
        "rear": bool(tok & {"aghab", "aghabglo"}),
        "combined": "tarkibi" in tok,
        "base": "paye" in tok,
        "fade": "etlaf" in tok,
    }
    if tags["fade"] and tags["base"]:
        role = "fade_base"
    elif tags["fade"]:
        role = "fade_heat"
    elif tags["combined"]:
        role = "combined"
    elif tags["dry"] or tags["wet"]:
        role = "wet_test"
    elif tags["base"] or tags["loaded"] or tags["front"] or tags["rear"]:
        role = "type0"
    else:
        role = "unknown"
    tags["role"] = role
    parts = []
    if role == "fade_heat":
        parts.append("اتلاف حرارت (چرخه گرم‌کردن)")
    elif role == "fade_base":
        parts.append("پایه اتلاف حرارت")
    elif role == "combined":
        parts.append("ترمزگیری همزمان")
    elif role == "wet_test":
        parts.append("خیس" if tags["wet"] else "خشک")
    elif role == "type0":
        parts.append("آزمون پایه نوع 0")
    if tags["loaded"]:
        parts.append("تحت بار")
    if tags["unloaded"]:
        parts.append("بدون بار")
    br = [n for k, n in (("front", "جلو"), ("rear", "عقب")) if tags[k]]
    if br:
        parts.append(" و ".join(br))
    tags["label"] = " · ".join(parts) or "نامشخص — نام فایل را بررسی کنید"
    return tags


def _slot_accepts(slot_key, tags):
    _, _, _, brake, cond = SLOT_BY_KEY[slot_key]
    r = tags["role"]
    if cond == "base":
        return r in ("type0", "fade_base") if brake != "combined" else r == "combined"
    if cond in ("dry_u", "wet_u", "dry_l", "wet_l"):
        want_wet = cond.startswith("wet")
        want_loaded = cond.endswith("_l")
        if r != "wet_test" or tags["wet"] != want_wet:
            return False
        if want_loaded:
            return tags["loaded"]
        return tags["unloaded"] or not tags["loaded"]
    if cond == "fade_init":
        return r in ("fade_base", "type0", "fade_heat")
    if cond == "fade_final":
        return r == "fade_heat"
    return False


def candidates(slot_key, files):
    """همه توقف‌های معتبر سازگار با جایگاه. files: {name: {"tags":..., "stops":[...]}}"""
    brake = SLOT_BY_KEY[slot_key][3]
    out = []
    for fname, f in files.items():
        if not _slot_accepts(slot_key, f["tags"]):
            continue
        for s in f["stops"]:
            if s["brake"] == brake or (s["brake"] == "unknown"):
                out.append((fname, s))
    return out


def _pref_score(slot_key, tags):
    cond = SLOT_BY_KEY[slot_key][4]
    r = tags["role"]
    if cond == "base":
        # نوع 0: فایل پایه بدون «paye» (مثل babar aghab glo) ارجح است
        if r == "type0":
            return 3 if not tags["base"] else 2
        return 1
    if cond == "fade_init":
        # پایه اولیه اتلاف: paye etlaf ← paye ← سایر فایل‌های نوع 0
        if r == "fade_base":
            return 4
        if r == "fade_heat":
            return 3          # اولین ترمزگیری خود آزمون اتلاف، اگر فایل پایه جدا نباشد
        return 2 if tags["base"] else 1
    return 1


def _name_score(slot_key, tags):
    brake = SLOT_BY_KEY[slot_key][3]
    if brake in ("front", "rear") and (tags["front"] or tags["rear"]):
        return 1 if tags[brake] else 0
    return 1


def auto_assign(files, vp=60.0, v_tol=8.0, v_pref=3.0, vp_by_slot=None):
    """
    نسخه ۴ — قاعده ثابت و قطعی انتخاب توقف (همیشه یک جواب، بدون سلیقه کارشناس):
      ۱. فقط توقف‌های «معتبر» با ترمز درست، از فایلی که نامش با این جایگاه می‌خواند
      ۲. فایل: ترجیح نام فایل (مثلاً paye etlaf برای پایه اولیه اتلاف حرارت)
      ۳. توقف: نزدیک‌ترین سرعت آزمون به Vp (اختلاف ≤ v_pref ارجح)؛ در تساوی، توقف آخرتر
         استثنا: پایه نهایی اتلاف حرارت = آخرین توقف چرخه گرم‌کردن (بند الف-۱-۴)
                 پایه اولیه از خود فایل اتلاف = اولین توقف آن فایل
    خروجی: {slot: {"file", "stop", "auto": True, "rule": توضیح}} ؛ جایگاه بی‌کاندید → None
    """
    out = {}
    base_vp = vp
    for key, *_ in SLOTS:
        vp = (vp_by_slot or {}).get(key, base_vp)
        cond = SLOT_BY_KEY[key][4]
        cands = [(fn, s) for fn, s in candidates(key, files)
                 if s["valid"] and s["brake"] != "unknown" and abs(s["V"] - vp) <= v_tol]
        if not cands:
            out[key] = None
            continue
        best = max(cands, key=lambda c: (_name_score(key, files[c[0]]["tags"]),
                                         _pref_score(key, files[c[0]]["tags"])))
        fname = best[0]
        same = [c for c in cands if c[0] == fname]
        role = files[fname]["tags"]["role"]
        if cond == "fade_final":
            pick = max(same, key=lambda c: c[1]["t_start"])
            rule = "آخرین توقف معتبر چرخه گرم‌کردن (بند الف-۱-۴)"
        elif cond == "fade_init" and role == "fade_heat":
            pick = min(same, key=lambda c: c[1]["t_start"])
            rule = "اولین توقف معتبر فایل اتلاف حرارت"
        else:
            pick = min(same, key=lambda c: (0 if abs(c[1]["V"] - vp) <= v_pref else 1,
                                            abs(c[1]["V"] - vp), -c[1]["t_start"]))
            rule = f"نزدیک‌ترین سرعت به Vp={vp:g} در میان توقف‌های معتبر فایل"
        out[key] = {"file": pick[0], "stop": pick[1]["id"], "auto": True, "rule": rule}
    return out
