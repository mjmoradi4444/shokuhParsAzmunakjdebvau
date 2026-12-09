"""
پرونده‌ها، تنظیمات، حافظه نتایج تحلیل، ردپای تغییرات (audit trail) و تأیید مدیر فنی.
همه‌چیز فایل JSON ساده روی همین رایانه است؛ هیچ داده‌ای به بیرون فرستاده نمی‌شود.
"""
import datetime as _dt
import hashlib
import json
import re
import os
import threading
from pathlib import Path

from . import VERSION
from .analysis import detect_stops, chart_series
from .rt_csv import read_csv_export
from .rt_run import read_run
from .slots import parse_name, auto_assign
from . import portal

APP_DIR = Path(__file__).resolve().parent
ROOT = APP_DIR.parent
SETTINGS_FILE = APP_DIR / "settings.json"
CASES_DIR = Path(os.environ["BRAKE_CASES_DIR"]) if os.environ.get("BRAKE_CASES_DIR") else ROOT / "پرونده‌ها"

DEFAULT_SETTINGS = {
    "tests_dir": "TESTs",
    "vp": 60,
    "category": "motorcycle_2w",
    "combined_mode": "loaded_alt",
    "front_channel": 6,
    "rear_channel": 8,
    "cal_front_gain": None,     # نیوتن بر ولت
    "cal_front_offset": 0,
    "cal_rear_gain": None,
    "cal_rear_offset": 0,
    "v_warn": 3,
    "v_block": 8,
    "l_start": "force",        # از نسخه ۴٫۲ طبق دستورالعمل آزمایشگاه: مسافت توقف از لحظه فعال‌شدن کنترل ترمز           # شروع مسافت L: vp = از رسیدن سرعت به Vp (روال آزمایشگاه) · decel = شروع کاهش سرعت · force = اولین نیرو
    "cal_front_cert": "LTD_R",  # گواهی لودسل کانال جلو
    "cal_rear_cert": "LTP",     # گواهی لودسل کانال عقب (LTP پایی؛ LTD_L برای ترمز عقب دستی اسکوتر)
    "u_decel": 0.0186,         # عدم قطعیت شتاب منفی (m/s²) — هر سال پس از کالیبراسیون دستگاه به‌روز می‌شود (۱۴۰۵: 0.0186)
    "u_distance": 0.036,       # عدم قطعیت مسافت (m)
    "u_speed": 0.411,          # عدم قطعیت سرعت (km/h)
    "force_zero": "lab",        # lab = مثل نرم‌افزار RT آزمایشگاه (بدون صفرکردن + نیروی سکون) · file = صفر از حالت بی‌باری هر فایل
    "rest_front_N": 1.09,       # نیروی سکون لودسل دست در خروجی RT
    "rest_rear_N": 7.78,        # نیروی سکون لودسل پا در خروجی RT
    "operator": "",
    # نسخه ۴ — کنترل اصالت فایل
    "track_lat": 34.7884,       # مرکز پیست (شکوهیه قم) — از GPS فایل‌های RUN واقعی
    "track_lon": 50.8003,
    "track_radius_m": 1500,     # فایل RUN بیرون از این شعاع: خطا، مگر کارشناس «محل آزمون» دیگری ثبت کرده باشد (هشدار)
    "manager_pin_hash": "",     # رمز مدیر (فقط هش ذخیره می‌شود)
    # دسترسی گوشی کارشناسان از شبکه محلی (وای‌فای آزمایشگاه)
    "lan_access": False,
    "lan_code_hash": "",        # کد ورود گوشی‌ها (فقط هش)
    "public_url": "",
    "standard_profile": "lab",  # روش محاسبه: lab = روش فعلی آزمایشگاه ؛ inso1403 = استاندارد ملی ۱۳۲۶۳:۱۴۰۳ (R78)           # آدرس ثابت اینترنتی (ngrok) برای گوشی کنار پیست، مثل https://xxx.ngrok-free.app
}
PRIVATE_SETTINGS = ("manager_pin_hash", "lan_code_hash")

_lock = threading.RLock()
_cache = {}


def _write_atomic(path, text):
    """نوشتن امن: اول در فایل موقت، بعد جایگزینی — خواندن هم‌زمان هیچ‌وقت فایل نیمه‌کاره نمی‌بیند."""
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def now():
    return _dt.datetime.now().isoformat(timespec="seconds")


def load_settings():
    s = dict(DEFAULT_SETTINGS)
    if SETTINGS_FILE.exists():
        try:
            s.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
        except Exception:
            pass
    return s


def public_settings(s=None):
    s = dict(s or load_settings())
    for k in PRIVATE_SETTINGS:
        s.pop(k, None)
    return s


def save_settings(new, allow_private=False):
    s = load_settings()
    for k in DEFAULT_SETTINGS:
        if k in PRIVATE_SETTINGS and not allow_private:
            continue
        if k in new:
            s[k] = new[k]
    for k in ("front_channel", "rear_channel"):
        try:
            ch = int(s[k])
        except (TypeError, ValueError):
            ch = 0
        if not 1 <= ch <= 32:
            raise ValueError(f"شماره ورودی آنالوگ لودسل باید بین ۱ و ۳۲ باشد (مقدار فعلی: {s[k]})")
        s[k] = ch
    for k in ("track_lat", "track_lon", "track_radius_m"):
        try:
            s[k] = float(s[k])
        except (TypeError, ValueError):
            raise ValueError("مختصات و شعاع پیست باید عدد باشد")
    if not 100 <= s["track_radius_m"] <= 50000:
        raise ValueError("شعاع پیست باید بین ۱۰۰ و ۵۰۰۰۰ متر باشد")
    s["lan_access"] = s.get("lan_access") in (True, "true", "1", 1, "on")
    pu = str(s.get("public_url") or "").strip().rstrip("/")
    if pu and not re.match(r"^https://[a-z0-9.-]+(:\d+)?$", pu, re.I):
        raise ValueError("آدرس اینترنتی باید به شکل https://نام.ngrok-free.app باشد")
    s["public_url"] = pu
    from .standard import PROFILES
    if s.get("standard_profile") not in PROFILES:
        raise ValueError("روش محاسبه نامعتبر است")
    if not 30 <= float(s.get("vp") or 0) <= 130:
        raise ValueError("سرعت توصیه‌شده آزمون Vp باید بین ۳۰ و ۱۳۰ km/h باشد")
    _write_atomic(SETTINGS_FILE, json.dumps(s, ensure_ascii=False, indent=2))
    with _lock:
        _cache.clear()
    return s


def tests_dir(settings=None):
    s = settings or load_settings()
    p = Path(s["tests_dir"])
    if p.is_absolute():
        return p
    # کنار برنامه، یا یک پوشه بالاتر (وقتی برنامه در پوشه «سامانه جدید» است و TESTs کنار آن)
    for base in (ROOT, ROOT.parent):
        if (base / p).is_dir():
            return base / p
    return ROOT / p


def list_bikes():
    td = tests_dir()
    out = []
    if not td.exists():
        return out
    for d in sorted(x for x in td.iterdir() if x.is_dir()):
        files = sorted(f.name for f in d.iterdir() if f.suffix.lower() in (".run", ".csv"))
        runs = [f for f in files if f.lower().endswith(".run")]
        case = load_case(d.name, create=False)
        out.append({"name": d.name, "runs": len(runs), "files": len(files),
                    "locked": bool(case and case.get("locked")),
                    "approved": bool(case and case.get("locked")),
                    "overrides": sum(1 for a in (case or {}).get("assign", {}).values() if a and not a.get("auto")),
                    "portal": len((case or {}).get("portal_reports") or []),
                    "status": STATUS_CACHE.get(d.name),
                    "updated": case.get("updated") if case else None})
    return out


def _force_cal(settings):
    cal = {}
    if settings.get("cal_front_gain"):
        cal["front"] = (float(settings["cal_front_gain"]), float(settings.get("cal_front_offset") or 0),
                        settings.get("cal_front_cert") or None, settings.get("force_zero") or "lab",
                        float(settings.get("rest_front_N") or 0))
    if settings.get("cal_rear_gain"):
        cal["rear"] = (float(settings["cal_rear_gain"]), float(settings.get("cal_rear_offset") or 0),
                       settings.get("cal_rear_cert") or None, settings.get("force_zero") or "lab",
                       float(settings.get("rest_rear_N") or 0))
    return cal


def analyse_file(path, settings, with_chart=False):
    st = path.stat()
    key = (str(path), st.st_mtime, st.st_size,
           json.dumps({k: settings[k] for k in ("vp", "front_channel", "rear_channel", "cal_front_gain",
                                                "cal_front_offset", "cal_rear_gain", "cal_rear_offset", "l_start",
                                                "cal_front_cert", "cal_rear_cert", "force_zero",
                                                "rest_front_N", "rest_rear_N")}))
    with _lock:
        hit = _cache.get(key)
    if hit is None:
        tags = parse_name(path.name)
        try:
            if path.suffix.lower() == ".run":
                rec = read_run(path, settings["front_channel"], settings["rear_channel"])
            else:
                rec = read_csv_export(path)
            stops, levels = detect_stops(rec, float(settings["vp"]), _force_cal(settings),
                                         settings.get("l_start") or "vp")
            hit = {"name": path.name, "tags": tags, "stops": stops, "meta": rec.meta,
                   "anomalies": [{"t": a, "text": b} for a, b in rec.anomalies],
                   "ignored": levels.get("ignored", 0), "error": None,
                   "levels": {"front": levels["front"]["base"], "rear": levels["rear"]["base"],
                              "front_live": levels["front"]["live"], "rear_live": levels["rear"]["live"]},
                   "chart": chart_series(rec)}
        except Exception as e:                          # فایل خراب / CSV خالی
            hit = {"name": path.name, "tags": tags, "stops": [], "meta": {}, "anomalies": [],
                   "ignored": 0, "error": str(e), "chart": None, "levels": {}}
        with _lock:
            _cache[key] = hit
    if with_chart:
        return hit
    return {k: v for k, v in hit.items() if k != "chart"}


def analyse_bike(bike, settings=None, with_chart=False):
    s = settings or load_settings()
    d = tests_dir(s) / bike
    if not d.is_dir():
        raise FileNotFoundError(bike)
    files = {}
    for f in sorted(d.iterdir()):
        if f.suffix.lower() == ".run" or (f.suffix.lower() == ".csv" and f.stat().st_size > 5000):
            files[f.name] = analyse_file(f, s, with_chart)
    return files


# ---------------------------------------------------------------- پرونده
def _case_path(bike):
    return CASES_DIR / f"{bike}.json"


def _log_path(bike):
    return CASES_DIR / f"{bike}.log.jsonl"


def audit(bike, action, detail=None, user=""):
    CASES_DIR.mkdir(exist_ok=True)
    rec = {"at": now(), "user": user, "action": action, "detail": detail, "version": VERSION}
    with open(_log_path(bike), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    from . import watch               # گزارش مستقل نظارتی (اگر تنظیم شده باشد)
    watch.on_audit(bike, action, detail, user)


def read_audit(bike):
    p = _log_path(bike)
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def load_case(bike, create=True):
    p = _case_path(bike)
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    if not create:
        return None
    return {"bike": bike, "manual": {}, "assign": {}, "na": {}, "locked": None,
            "unlocks": [], "portal_reports": [], "created": now(), "updated": now()}


def save_case(case):
    CASES_DIR.mkdir(exist_ok=True)
    case["updated"] = now()
    _write_atomic(_case_path(case["bike"]), json.dumps(case, ensure_ascii=False, indent=2))


# ---------------------------------------------------------------- اصالت فایل‌ها (نسخه ۴)
REGISTRY = CASES_DIR / "_ثبت_فایل‌ها.json"


def _registry():
    if REGISTRY.exists():
        try:
            return json.loads(REGISTRY.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def registry_owner(sha):
    return _registry().get(sha)


def register_files(bike, files):
    """هر فایل RUN (با اثرانگشت SHA-256) فقط به یک موتورسیکلت تعلق دارد. اولین پرونده‌ای که آن را باز کند صاحبش است."""
    with _lock:
        reg = _registry()
        changed = False
        for name, f in files.items():
            sha = f["meta"].get("sha256")
            if sha and sha not in reg:
                reg[sha] = {"bike": bike, "file": name, "at": now()}
                changed = True
        if changed:
            CASES_DIR.mkdir(exist_ok=True)
            _write_atomic(REGISTRY, json.dumps(reg, ensure_ascii=False, indent=1))
        return reg


def _dist_m(lat1, lon1, lat2, lon2):
    import math
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def integrity(bike, case, files, s):
    """کنترل‌های اصالت: فایل خراب، فایل تکراری، فایل پرونده دیگر، محل ضبط (GPS)، انتخاب دستی توقف."""
    checks, issues = [], []
    W = "اصالت فایل‌ها"
    runs = {n: f for n, f in files.items() if f["meta"].get("source_type") == "RUN" or n.lower().endswith(".run")}
    if not runs:
        issues.append({"level": "error", "where": W, "text": "هیچ فایل RUN دیتالاگر در پوشه این موتورسیکلت نیست"})
    bad = [n for n, f in files.items() if f.get("error")]
    for n in bad:
        issues.append({"level": "error", "where": W, "text": f"فایل «{n}» خوانده نشد: {files[n]['error']}"})
    checks.append({"name": "خوانده‌شدن همه فایل‌ها", "ok": not bad and bool(runs),
                   "text": f"{len(files) - len(bad)} از {len(files)} فایل سالم"})
    # تکرار درون پرونده
    seen, dups = {}, []
    for n, f in files.items():
        sha = f["meta"].get("sha256")
        if sha:
            if sha in seen:
                dups.append((seen[sha], n))
            else:
                seen[sha] = n
    for a, b in dups:
        issues.append({"level": "error", "where": W, "text": f"فایل «{b}» دقیقاً همان فایل «{a}» است (کپی با نام دیگر)"})
    # استفاده در پرونده دیگر
    reg = register_files(bike, files)
    foreign = []
    for n, f in files.items():
        sha = f["meta"].get("sha256") or ""
        o = reg.get(sha)
        if o and o["bike"] != bike and not (tests_dir(s) / o["bike"] / o["file"]).exists():
            # فایل از پوشه قبلی برداشته شده (مثلاً اشتباه در پوشه دیگری گذاشته شده بود) — مالکیت منتقل می‌شود
            with _lock:
                reg = _registry()
                reg[sha] = {"bike": bike, "file": n, "at": now(), "moved_from": o}
                _write_atomic(REGISTRY, json.dumps(reg, ensure_ascii=False, indent=1))
            audit(bike, "انتقال مالکیت فایل از پرونده دیگر", {"file": n, "from": o})
            o = reg[sha]
        if o and o["bike"] != bike:
            foreign.append(n)
            issues.append({"level": "error", "where": W,
                           "text": f"فایل «{n}» قبلاً با نام «{o['file']}» برای موتورسیکلت «{o['bike']}» ثبت شده است — "
                                   "نتیجه آزمون یک موتورسیکلت را نمی‌توان برای موتورسیکلت دیگر استفاده کرد"})
    checks.append({"name": "یکتا بودن فایل‌ها", "ok": not dups and not foreign,
                   "text": "هیچ فایل تکراری یا متعلق به پرونده دیگر نیست" if not dups and not foreign
                   else f"{len(dups) + len(foreign)} فایل مشکوک"})
    # محل ضبط
    far, nogps = [], []
    try:
        lat0, lon0, rad = float(s["track_lat"]), float(s["track_lon"]), float(s["track_radius_m"])
    except (TypeError, ValueError, KeyError):
        lat0 = None
    site = str(((case or {}).get("manual") or {}).get("remote_site") or "").strip()
    for n, f in runs.items():
        la, lo = f["meta"].get("latitude"), f["meta"].get("longitude")
        if la is None or lo is None:
            nogps.append(n)
            continue
        if lat0 is not None:
            dm = _dist_m(la, lo, lat0, lon0)
            if dm > rad:
                far.append(n)
                if site:
                    issues.append({"level": "warning", "where": W,
                                   "text": f"فایل «{n}» در {dm / 1000:.1f} کیلومتری پیست شکوهیه ضبط شده (GPS {la}, {lo}) — "
                                           f"کارشناس محل آزمون را «{site}» ثبت کرده است"})
                else:
                    issues.append({"level": "error", "where": W,
                                   "text": f"فایل «{n}» در {dm / 1000:.1f} کیلومتری پیست شکوهیه ضبط شده (GPS {la}, {lo}) — "
                                           f"اگر آزمون در جای دیگری (مثلاً شهرستان) انجام شده، «محل آزمون» را در اطلاعات روز آزمون بنویسید"})
    for n in nogps:
        issues.append({"level": "warning", "where": W, "text": f"فایل «{n}» موقعیت GPS ندارد؛ محل ضبط قابل کنترل نیست"})
    checks.append({"name": "ضبط در پیست (GPS)", "ok": not far and not nogps,
                   "text": "همه فایل‌ها در محدوده پیست ضبط شده‌اند" if not far and not nogps
                   else (f"آزمون در «{site}» — " if site and far else "") +
                        f"{len(far)} فایل بیرون از پیست شکوهیه · {len(nogps)} فایل بدون GPS"})
    # آمادگی دستگاه (ساعت دیتالاگر، کانال‌های نیرو، صفر لودسل)
    dates = (case or {}).get("file_dates") or {}
    dev_bad = []
    for n, f in runs.items():
        ld = None
        if dates.get(n):
            try:
                ld = _dt.datetime.fromisoformat(dates[n])
            except ValueError:
                ld = None
        if ld is None:          # فایلی که در ویندوز کپی شده: تاریخ خود فایل از حافظه دستگاه حفظ می‌شود
            try:
                ld = _dt.datetime.fromtimestamp((tests_dir(s) / bike / n).stat().st_mtime)
            except OSError:
                ld = None
        for d in device_checks(f, s, None, ld):
            dev_bad.append(n)
            issues.append({"level": "warning", "where": "آمادگی دستگاه", "text": f"«{n}»: {d['text']}"})
    checks.append({"name": "آمادگی دستگاه", "ok": not dev_bad,
                   "text": "ساعت دستگاه، کانال‌های نیرو و صفر لودسل‌ها مشکلی نشان نمی‌دهند" if not dev_bad
                   else f"{len(set(dev_bad))} فایل با هشدار آمادگی دستگاه"})
    # انتخاب دستی توقف
    ov = [(k, a) for k, a in (case.get("assign") or {}).items() if a and not a.get("auto")]
    from .slots import SLOT_BY_KEY
    for k, a in ov:
        issues.append({"level": "warning", "where": "انتخاب دستی توقف",
                       "text": f"{SLOT_BY_KEY[k][2]}: کارشناس به‌جای انتخاب سامانه، توقف {a['file']} #{a['stop']} را برگزید — "
                               f"دلیل: «{a.get('reason') or '—'}» ({a.get('by') or ''})"})
    checks.append({"name": "انتخاب توقف‌ها", "ok": not ov,
                   "text": "همه توقف‌ها با قاعده ثابت سامانه انتخاب شده‌اند" if not ov
                   else f"{len(ov)} توقف دستی تغییر داده شده (در گزارش مدیر دیده می‌شود)"})
    return checks, issues


# ---------------------------------------------------------------- نوع آزمون هنگام بارگذاری و آمادگی دستگاه
# دیتالاگر فایل‌ها را RUN___01، RUN___02 … نام می‌گذارد؛ کارشناس کنار پیست نوع آزمون را انتخاب می‌کند
# و همان واژه‌های قرارداد پیست جلوی نام فایل می‌آید تا تشخیص خودکار جایگاه‌ها مثل قبل کار کند.
TEST_TYPES = [
    ("t0_f", "آزمون پایه (نوع ۰) با بار — ترمز جلو", "paye babar glo", ["front"]),
    ("t0_r", "آزمون پایه (نوع ۰) با بار — ترمز عقب", "paye babar aghab", ["rear"]),
    ("t0_fr", "آزمون پایه (نوع ۰) با بار — جلو و عقب در یک فایل", "paye babar aghab glo", ["front", "rear"]),
    ("comb", "ترمزگیری همزمان (ترکیبی)", "tarkibi", ["front", "rear"]),
    ("dry_u_f", "ترمز خیس بدون بار — جلو — مرحله خشک", "khoshk bibar glo", ["front"]),
    ("wet_u_f", "ترمز خیس بدون بار — جلو — مرحله خیس", "khis bibar glo", ["front"]),
    ("dry_u_r", "ترمز خیس بدون بار — عقب — مرحله خشک", "khoshk bibar aghab", ["rear"]),
    ("wet_u_r", "ترمز خیس بدون بار — عقب — مرحله خیس", "khis bibar aghab", ["rear"]),
    ("dry_l_f", "ترمز خیس با بار — جلو — مرحله خشک", "khoshk babar glo", ["front"]),
    ("wet_l_f", "ترمز خیس با بار — جلو — مرحله خیس", "khis babar glo", ["front"]),
    ("dry_l_r", "ترمز خیس با بار — عقب — مرحله خشک", "khoshk babar aghab", ["rear"]),
    ("wet_l_r", "ترمز خیس با بار — عقب — مرحله خیس", "khis babar aghab", ["rear"]),
    ("fade_base", "اتلاف حرارت — آزمون پایه اولیه (جلو و عقب)", "paye etlaf", ["front", "rear"]),
    ("fade_heat", "اتلاف حرارت — ۱۰ ترمز گرم‌کردن و پایه داغ", "etlaf aghab glo", ["front", "rear"]),
]
TEST_TYPE_BY_KEY = {t[0]: t for t in TEST_TYPES}
TEST_GROUPS = {   # نتیجه‌هایی که هر نوع آزمون روی آن‌ها اثر دارد
    "t0_f": ["t0_front_res"], "t0_r": ["t0_rear_res"], "t0_fr": ["t0_front_res", "t0_rear_res"], "comb": ["t0_comb_res"],
    "dry_u_f": ["wet_u_f_res"], "wet_u_f": ["wet_u_f_res"], "dry_u_r": ["wet_u_r_res"], "wet_u_r": ["wet_u_r_res"],
    "dry_l_f": ["wet_l_f_res"], "wet_l_f": ["wet_l_f_res"], "dry_l_r": ["wet_l_r_res"], "wet_l_r": ["wet_l_r_res"],
    "fade_base": ["fade_f_res", "fade_r_res"], "fade_heat": ["fade_f_res", "fade_r_res"],
}
PASS_WORDS = ("تایید", "تأیید", "قبول", "قبولی")
FAIL_WORDS = ("رد", "مردود")
LOGGER_MIN_YEAR = 2020


def tagged_name(test, name):
    """نام فایل ذخیره‌شده: واژه‌های نوع آزمون + نام اصلی دستگاه (مثلاً «paye babar glo RUN___44.RUN»)."""
    t = TEST_TYPE_BY_KEY.get(test or "")
    if not t:
        return name
    return f"{t[2]} {name}"


def note_file_date(bike, name, ms):
    """تاریخ خود فایل روی حافظه دیتالاگر (از مرورگر) — برای کنترل ساعت دستگاه و مقایسه زمان‌ها."""
    try:
        d = _dt.datetime.fromtimestamp(int(ms) / 1000)
    except (TypeError, ValueError, OSError, OverflowError):
        return None
    case = load_case(bike)
    case.setdefault("file_dates", {})[name] = d.isoformat(timespec="seconds")
    save_case(case)
    return d


def device_checks(f, s, expect=None, logger_date=None):
    """آمادگی دستگاه از روی یک فایل: کانال نیروی ترمز، صفر بودن لودسل، ساعت دیتالاگر."""
    out = []
    if f.get("error"):
        return [{"level": "error", "text": f"فایل خوانده نشد: {f['error']}"}]
    m, lv = f.get("meta") or {}, f.get("levels") or {}
    fa = {"front": "جلو (دستی)", "rear": "عقب (پایی)"}
    for side in ("front", "rear"):
        present = m.get(f"{side}_present")
        live = lv.get(f"{side}_live")
        if expect and side in expect and present is False:
            out.append({"level": "error", "text": f"کانال نیروی ترمز {fa[side]} اصلاً در این فایل ضبط نشده — "
                                                   "سنسور وصل نبوده یا کانال در دیتالاگر خاموش است. پیش از تکرار، اتصال را درست کنید"})
        elif expect and side in expect and present and not live:
            out.append({"level": "warning", "text": f"در کانال نیروی ترمز {fa[side]} هیچ ترمزگیری دیده نشد — سنسور را بررسی کنید"})
        base = lv.get(side)
        gain = float(s.get(f"cal_{side}_gain") or 0)
        if base and gain and base * gain > 40 and present is not False:
            out.append({"level": "warning", "text": f"لودسل ترمز {fa[side]} صفر نیست: بدون ترمزگیری حدود {base * gain:.0f} نیوتن نشان می‌دهد — "
                                                     "پیش از آزمون صفر/تنظیم شود؛ نیروی ثبت‌شده به همین اندازه خطا دارد"})
    if logger_date is not None and logger_date.year < LOGGER_MIN_YEAR:
        out.append({"level": "warning", "text": f"ساعت دیتالاگر تنظیم نیست (تاریخ فایل {logger_date:%Y-%m-%d}) — "
                                                 "زمان آزمون قابل کنترل نیست؛ ساعت دستگاه را تنظیم کنید"})
    return out


def quick_check(bike, name, user="", test=None, logger_date=None):
    """بررسی فوری یک فایل تازه کنار پیست: توقف‌ها، جایگاه‌هایی که پر کرد، نتیجه قبول/رد با دلیل."""
    from .slots import SLOT_BY_KEY, GROUPS, BRAKE_FA
    case, files, s = open_case(bike, user)
    *_, r = evaluate(bike)
    f = files.get(name) or {}
    t = TEST_TYPE_BY_KEY.get(test or "")
    vp, vb = float(s["vp"]), float(s.get("v_block", 8))
    stops = [{"id": x["id"], "brake": BRAKE_FA.get(x["brake"], x["brake"]), "V": x["V"], "L": x["L"],
              "mfdd": x["amfdd"], "valid": x["valid"], "issues": x["issues"],
              "speed_ok": x["V"] is not None and abs(x["V"] - vp) <= vb} for x in f.get("stops", [])]
    fed = [k for k, a in (case.get("assign") or {}).items() if a and a.get("file") == name]
    fields = {x["key"]: x for x in r["fields"]}
    rows, verdict = [], "pending"
    want = TEST_GROUPS.get(test or "")
    groups = []
    for k in fed:
        g = SLOT_BY_KEY[k][1]
        rk = f"{k}_res" if g == "type0" else f"{g}_res"
        if want is not None and rk not in want:
            continue                      # این فایل برای آزمون دیگری هم کاندید بوده؛ فقط آزمون انتخاب‌شده گزارش می‌شود
        if rk not in groups:
            groups.append(rk)
    bad = False
    for rk in groups:
        x = fields.get(rk)
        if not x or not x.get("value"):
            continue
        val = x.get("value")
        rows.append({"label": x["section"].split("—")[-1].strip() + " · " + x["label"], "value": val, "note": x.get("note", "")})
        if val in FAIL_WORDS:
            bad = True
    if want is not None:
        fed = [k for k in fed if (f"{k}_res" if SLOT_BY_KEY[k][1] == "type0" else f"{SLOT_BY_KEY[k][1]}_res") in want]
    reasons = []
    if not f:
        verdict = "repeat"; reasons.append("فایل در پوشه این موتور پیدا نشد")
    elif f.get("error"):
        verdict = "repeat"; reasons.append(f"فایل خوانده نشد: {f['error']}")
    elif not stops:
        verdict = "repeat"; reasons.append("هیچ ترمزگیری کاملی در این فایل پیدا نشد")
    elif not fed:
        verdict = "repeat"
        for x in stops:
            why = list(x["issues"])
            if not x["speed_ok"] and x["V"] is not None:
                why.append(f"سرعت شروع ترمز {x['V']:.1f} km/h است؛ باید بین {vp - vb:g} و {vp + vb:g} باشد (Vp = {vp:g})")
            if x["brake"] == "نامشخص":
                why.append("معلوم نیست با کدام ترمز گرفته شده (نیروی ترمز در فایل دیده نشد)")
            if why:
                reasons.append(f"توقف {x['id']}: " + "؛ ".join(why))
        if not reasons:
            reasons.append("هیچ توقف این فایل به آزمونی نخورد — نوع آزمون انتخاب‌شده یا نام فایل را بررسی کنید")
    elif bad:
        verdict = "fail"
        for rk in groups:
            pre = rk[:-4]
            if (fields.get(rk) or {}).get("value") not in FAIL_WORDS:
                continue
            side = pre.split("_")[-1]
            val = lambda k: (fields.get(k) or {}).get("value")
            if val(pre + "_minv") in FAIL_WORDS and val(pre + "_amfdd") is not None:
                reasons.append(f"شتاب منفی (MFDD) {val(pre + '_amfdd')} m/s² کمتر از حداقل استاندارد {val('min_' + side) or '—'} m/s² است")
            if val(pre + "_maxv") in FAIL_WORDS and val(pre + "_Lc") is not None:
                reasons.append(f"مسافت توقف (تصحیح‌شده) {val(pre + '_Lc')} m بیشتر از حداکثر استاندارد {val('max_' + side) or '—'} m است")
            for k, x in fields.items():
                if k.startswith(pre + "_") and k not in (rk, pre + "_minv", pre + "_maxv") and x.get("value") in FAIL_WORDS:
                    reasons.append(f"{x['label']}: {x['value']}" + (f" — {x['note']}" if x.get("note") else ""))
        reasons.append("اگر ترمزگیری کامل نبوده، همین حالا تکرار کنید؛ اگر کامل بوده، ترمز موتورسیکلت مردود است")
    elif rows and all(x["value"] in PASS_WORDS for x in rows):
        verdict = "pass"
    else:
        verdict = "pending"
    for i in r["issues"]:
        if i["level"] == "error" and name in i.get("text", ""):
            reasons.append(i["text"])
    dev = device_checks(f, s, (t[3] if t else None), logger_date)
    out = {"file": name, "test": t[1] if t else (f.get("tags") or {}).get("label", ""), "vp": vp, "stops": stops,
           "slots": [SLOT_BY_KEY[k][2] for k in fed], "results": rows, "verdict": verdict, "reasons": reasons, "device": dev}
    audit(bike, "بررسی فوری فایل کنار پیست", {"file": name, "verdict": verdict, "reasons": reasons,
                                               "device": [d["text"] for d in dev]}, user)
    return out


def _hpa(v):
    """فشار محیط به هکتوپاسکال (واحد نمایشگر دستگاه پیست، مثل 846).
    عدد پاسکالی (مثل 84600، نسخه ۴٫۳ تا ۴٫۵) یا کیلوپاسکالی (مثل 84.6، پیش از ۴٫۳) خودکار تبدیل می‌شود؛
    این سه بازه هیچ هم‌پوشانی ندارند، پس تبدیل بی‌ابهام است."""
    try:
        x = float(v)
    except (TypeError, ValueError):
        return v
    if 10000 <= x <= 200000:
        return f"{round(x / 100, 2):g}"
    if 0 < x < 200:
        return f"{round(x * 10, 2):g}"
    return v


_pa = _hpa   # نام قدیمی، برای سازگاری


def _migrate_pressure(case, bike, user=""):
    """پرونده باز (قفل‌نشده) با فشار پاسکالی یا کیلوپاسکالی → هکتوپاسکال. پرونده قفل‌شده دست نمی‌خورد."""
    m = case.get("manual") or {}
    old = m.get("pressure_kpa")
    if case.get("locked") or old in (None, "") or _hpa(old) == old:
        return
    m["pressure_kpa"] = _hpa(old)
    audit(bike, "تبدیل واحد فشار محیط به هکتوپاسکال", {"from": old, "to": m["pressure_kpa"]}, user)
    save_case(case)


def case_vp(case, s):
    """سرعت آزمون همین موتور: از حداکثر سرعت ثبت‌شده؛ اگر هنوز ثبت نشده، عدد تنظیمات (۶۰)."""
    from .standard import test_speed
    try:
        vmax = float(((case or {}).get("manual") or {}).get("vmax"))
    except (TypeError, ValueError):
        return s["vp"]
    return test_speed(vmax, float(s.get("vp") or 60), ((case or {}).get("manual") or {}).get("category"))


def settings_for(case, s=None):
    s = dict(s or load_settings())
    s["vp_default"] = s["vp"]
    s["vp"] = case_vp(case, s)
    from .standard import profile, combined_test_speed
    try:
        vmax = float(((case or {}).get("manual") or {}).get("vmax"))
    except (TypeError, ValueError):
        vmax = None
    s["vp_comb"] = combined_test_speed(vmax) if (profile(s)["combined"] == "r78" and vmax) else s["vp"]
    return s


def open_case(bike, user=""):
    """پرونده را باز می‌کند. نسخه ۴: توقف‌ها همیشه با قاعده ثابت سامانه انتخاب می‌شوند؛
    فقط جایگاه‌هایی که کارشناس با ذکر دلیل عوض کرده دست نمی‌خورند. پرونده قفل‌شده تغییر نمی‌کند."""
    case = load_case(bike)
    _migrate_pressure(case, bike, user)
    s = settings_for(case)
    files = analyse_bike(bike, s)
    fresh = not _case_path(bike).exists()
    if case.get("locked"):
        return case, files, s
    from .standard import profile
    prof = profile(s)
    v_tol = prof["v_block"] if s.get("standard_profile") == "inso1403" else float(s.get("v_block", 8))
    sugg = auto_assign(files, float(s["vp"]), v_tol, float(s.get("v_warn", 3)),
                       {"t0_comb": float(s.get("vp_comb") or s["vp"])})
    changed = False
    for slot, pick in sugg.items():
        cur = case["assign"].get(slot)
        if cur and not cur.get("auto"):
            continue
        if cur != pick:
            case["assign"][slot] = pick
            changed = True
    if fresh:
        audit(bike, "ایجاد پرونده و انتخاب خودکار توقف‌ها با قاعده ثابت", {"assign": case["assign"]}, user)
    if changed or fresh:
        save_case(case)
    return case, files, s


def fingerprint(case, files, result):
    """اثرانگشت داده‌های ثبت‌شده: هش فایل‌های منبع + انتخاب توقف‌ها + ورودی‌ها + خروجی پرتال."""
    payload = {
        "sources": {n: f["meta"].get("sha256") for n, f in files.items()},
        "assign": case.get("assign"), "manual": case.get("manual"), "na": case.get("na"),
        "fields": [(f["key"], f["value"]) for f in result["fields"]],
    }
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


STATUS_CACHE = {}


def evaluate(bike):
    case, files, s = open_case(bike)
    res = portal.build(case, files, s)
    checks, iss = integrity(bike, case, files, s)
    res["issues"] = [i for i in iss if i["level"] == "error"] + res["issues"] + [i for i in iss if i["level"] != "error"]
    fp = fingerprint(case, files, res)
    lk = case.get("locked")
    res["integrity"] = checks
    res["locked"] = lk
    res["lock_valid"] = bool(lk and lk.get("fingerprint") == fp)
    if lk and not res["lock_valid"]:
        res["issues"].insert(0, {"level": "error", "where": "ثبت نهایی",
                                 "text": "فایل‌ها یا داده‌ها پس از ثبت نهایی تغییر کرده‌اند — نتیجه ثبت‌شده دیگر معتبر نیست؛ "
                                         "مدیر باید پرونده را بررسی و باز کند"})
    errors = [i for i in res["issues"] if i["level"] == "error"]
    res["ready"] = not errors
    res["counts"]["errors"] = len(errors)
    res["counts"]["warnings"] = sum(1 for i in res["issues"] if i["level"] == "warning")
    res["approved"] = lk
    res["approval_valid"] = res["lock_valid"]
    # شرایط محیطی مجاز (دستورالعمل آزمون ترمز شکوه پارس آزمون، بند ۲-۴): دمای محیط ۴ تا ۴۵ °C ، باد ≤ ۵ m/s
    man = case.get("manual") or {}
    try:
        tamb = float(man.get("ambient_temp")) if man.get("ambient_temp") not in (None, "") else None
    except ValueError:
        tamb = None
    try:
        wind = float(man.get("wind")) if man.get("wind") not in (None, "") else None
    except ValueError:
        wind = None
    if tamb is not None and not 4 <= tamb <= 45:
        res["issues"].append({"level": "warning", "where": "شرایط محیطی",
                              "text": f"دمای محیط {tamb:g} °C خارج از بازه مجاز آزمون (۴ تا ۴۵ °C) است"})
    if wind is not None and wind > 5:
        res["issues"].append({"level": "warning", "where": "شرایط محیطی",
                              "text": f"سرعت باد {wind:g} m/s بیشتر از حد مجاز آزمون (۵ m/s) است"})
    from .standard import T0_MIN_TEMP, T0_MAX_TEMP
    for k, fa in (("t0_temp_front", "جلو"), ("t0_temp_rear", "عقب")):
        try:
            t = float(man.get(k)) if man.get(k) not in (None, "") else None
        except ValueError:
            t = None
        if t is not None and not T0_MIN_TEMP <= t <= T0_MAX_TEMP:
            res["issues"].append({"level": "warning", "where": "آزمون نوع 0",
                                  "text": f"دمای اولیه ترمز {fa} {t:g} °C خارج از بازه استاندارد ۱۳۲۶۳:۱۴۰۳ "
                                          f"({T0_MIN_TEMP:g} تا {T0_MAX_TEMP:g} °C) است"})
    res["counts"]["warnings"] = sum(1 for i in res["issues"] if i["level"] == "warning")
    res["fingerprint"] = fp
    STATUS_CACHE[bike] = {"ready": res["ready"], "errors": res["counts"]["errors"],
                          "missing_manual": sum(1 for f in res["fields"] if f["source"] == "ورود دستی" and f["status"] == "missing"),
                          "manual_total": sum(1 for f in res["fields"] if f["source"] == "ورود دستی"),
                          "lock_valid": res["lock_valid"]}
    return case, files, s, res


def check_pin(pin):
    h = load_settings().get("manager_pin_hash") or ""
    return bool(h) and hashlib.sha256(("brake-v4:" + str(pin)).encode("utf-8")).hexdigest() == h


def set_pin(pin):
    pin = str(pin or "").strip()
    if len(pin) < 4:
        raise ValueError("رمز مدیر باید حداقل ۴ کاراکتر باشد")
    save_settings({"manager_pin_hash": hashlib.sha256(("brake-v4:" + pin).encode("utf-8")).hexdigest()},
                  allow_private=True)


# ---------------------------------------------------------------- ورودی‌های دستی
_FA_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٫،", "01234567890123456789..")
NUM_RANGES = {            # کلید (یا پسوند) → (حداقل، حداکثر، عنوان)
    "ambient_temp": (-20, 60, "دمای محیط"),
    "humidity": (0, 100, "رطوبت"),
    "pressure_kpa": (600, 1100, "فشار محیط (هکتوپاسکال)"),   # نام کلید قدیمی مانده؛ واحد از نسخه ۴٫۶ هکتوپاسکال (hPa) است
    "wind": (0, 40, "سرعت باد"),
    "_temp": (-20, 500, "دمای ترمز"),
    "_km": (0, 999999, "کیلومترشمار"),
    "vmax": (15, 350, "حداکثر سرعت موتور"),
}
GEAR_VALUES = ("-", "CVT", "1", "2", "3", "4", "5", "6", "7")
BRAKE_TYPES = ("دیسکی", "کاسه‌ای")
CATEGORY_KEYS = ("motorcycle_2w", "moped_2w", "moped_3w", "sidecar", "motorcycle_3w")
WATER_VALUES = ("بله", "خیر", "-")
WEATHER_KEYS = ("ambient_temp", "humidity", "pressure_kpa", "wind")


def _range_for(key):
    if key in NUM_RANGES:
        return NUM_RANGES[key]
    if "_temp" in key:
        return NUM_RANGES["_temp"]
    if key.endswith("_km"):
        return NUM_RANGES["_km"]
    return None


def normalize_manual(key, value):
    """یک مقدار دستی را بررسی و یکدست می‌کند. فقط «یک عدد» پذیرفته است؛ بازه مثل ۲۹-۳۰ خطاست."""
    v = str(value if value is not None else "").strip().translate(_FA_DIGITS)
    if v == "":
        return ""
    if key.endswith("_gear"):
        if v.upper() == "CVT":
            v = "CVT"
        if v not in GEAR_VALUES:
            raise ValueError("دنده: عدد ۱ تا ۷ (سبک‌ترین دنده)، «CVT» برای اسکوتر بدون دنده، یا «-» برای موتور برقی")
        return v
    if key in ("brake_front_type", "brake_rear_type"):
        v = v.replace("ي", "ی").replace("ك", "ک").replace("کاسه ای", "کاسه‌ای")
        if v not in BRAKE_TYPES:
            raise ValueError("نوع ترمز: «دیسکی» یا «کاسه‌ای»")
        return v
    if key == "brake_cbs":
        if v not in ("بله", "خیر"):
            raise ValueError("ترمز ترکیبی: «بله» یا «خیر»")
        return v
    if key == "category":
        if v not in CATEGORY_KEYS:
            raise ValueError("دسته موتور نامعتبر است")
        return v
    if key.startswith("water_"):
        if v not in WATER_VALUES:
            raise ValueError("آب در کاسه ترمز: «بله»، «خیر» یا «-»")
        return v
    rng = _range_for(key)
    if rng is None:
        return v[:300]
    lo, hi, name = rng
    try:
        x = float(v)
    except ValueError:
        raise ValueError(f"{name}: فقط یک عدد بنویسید (بازه یا متن مثل «۲۹-۳۰» پذیرفته نیست)")
    if key == "pressure_kpa":
        x = float(_hpa(f"{x:g}"))   # پاسکال یا کیلوپاسکال → هکتوپاسکال (مثلاً گوشی یا اپی که هنوز نسخه قبل است)
    if not lo <= x <= hi:
        raise ValueError(f"{name}: عدد {v} خارج از محدوده معقول ({lo} تا {hi}) است")
    return f"{x:g}"


TODAY_FILE = CASES_DIR / "_شرایط_محیطی_روز.json"


def today_key():
    return _dt.date.today().isoformat()


def get_today_weather():
    try:
        d = json.loads(TODAY_FILE.read_text(encoding="utf-8")) if TODAY_FILE.exists() else {}
    except Exception:
        d = {}
    cur = d.get(today_key())
    if cur and cur.get("values", {}).get("pressure_kpa") not in (None, ""):
        cur["values"]["pressure_kpa"] = _hpa(cur["values"]["pressure_kpa"])
    return cur


def save_today_weather(values, user, bike):
    with _lock:
        try:
            d = json.loads(TODAY_FILE.read_text(encoding="utf-8")) if TODAY_FILE.exists() else {}
        except Exception:
            d = {}
        cur = d.get(today_key()) or {"values": {}}
        cur["values"].update({k: v for k, v in values.items() if k in WEATHER_KEYS and v != ""})
        cur.update({"at": now(), "by": user, "bike": bike})
        d[today_key()] = cur
        CASES_DIR.mkdir(exist_ok=True)
        _write_atomic(TODAY_FILE, json.dumps(d, ensure_ascii=False, indent=1))
        return cur


def check_lan_code(code):
    h = load_settings().get("lan_code_hash") or ""
    return bool(h) and hashlib.sha256(("brake-lan:" + str(code)).encode("utf-8")).hexdigest() == h


def set_lan_code(code):
    code = str(code or "").strip()
    if len(code) < 4:
        raise ValueError("کد گوشی‌ها باید حداقل ۴ کاراکتر باشد")
    save_settings({"lan_code_hash": hashlib.sha256(("brake-lan:" + code).encode("utf-8")).hexdigest()},
                  allow_private=True)
