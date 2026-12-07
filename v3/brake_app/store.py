"""
پرونده‌ها، تنظیمات، حافظه نتایج تحلیل، ردپای تغییرات (audit trail) و تأیید مدیر فنی.
همه‌چیز فایل JSON ساده روی همین رایانه است؛ هیچ داده‌ای به بیرون فرستاده نمی‌شود.
"""
import datetime as _dt
import hashlib
import json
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
    "l_start": "vp",           # شروع مسافت L: vp = از رسیدن سرعت به Vp (روال آزمایشگاه) · decel = شروع کاهش سرعت · force = اولین نیرو
    "cal_front_cert": "LTD_R",  # گواهی لودسل کانال جلو
    "cal_rear_cert": "LTP",     # گواهی لودسل کانال عقب (LTP پایی؛ LTD_L برای ترمز عقب دستی اسکوتر)
    "u_decel": 0.0471,         # عدم قطعیت شتاب منفی (m/s²) — همان عدد فرم پرتال
    "u_distance": 0.036,       # عدم قطعیت مسافت (m)
    "u_speed": 0.411,          # عدم قطعیت سرعت (km/h)
    "force_zero": "lab",        # lab = مثل نرم‌افزار RT آزمایشگاه (بدون صفرکردن + نیروی سکون) · file = صفر از حالت بی‌باری هر فایل
    "rest_front_N": 1.09,       # نیروی سکون لودسل دست در خروجی RT
    "rest_rear_N": 7.78,        # نیروی سکون لودسل پا در خروجی RT
    "operator": "",
}

_lock = threading.RLock()
_cache = {}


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


def save_settings(new):
    s = load_settings()
    for k in DEFAULT_SETTINGS:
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
    if not 30 <= float(s.get("vp") or 0) <= 130:
        raise ValueError("سرعت توصیه‌شده آزمون Vp باید بین ۳۰ و ۱۳۰ km/h باشد")
    SETTINGS_FILE.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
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
                    "approved": bool(case and case.get("approved")),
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
    return {"bike": bike, "manual": {}, "assign": {}, "na": {}, "force_manual": {},
            "approved": None, "created": now(), "updated": now()}


def save_case(case):
    CASES_DIR.mkdir(exist_ok=True)
    case["updated"] = now()
    _case_path(case["bike"]).write_text(json.dumps(case, ensure_ascii=False, indent=2), encoding="utf-8")


def open_case(bike, user=""):
    """پرونده را باز می‌کند؛ جایگاه‌هایی که هنوز تعیین نشده‌اند خودکار پیشنهاد می‌شوند."""
    s = load_settings()
    files = analyse_bike(bike, s)
    case = load_case(bike)
    fresh = not _case_path(bike).exists()
    sugg = auto_assign(files, float(s["vp"]), float(s.get("v_block", 8)))
    changed = False
    for slot, pick in sugg.items():
        if slot not in case["assign"]:
            case["assign"][slot] = pick
            changed = True
    if fresh:
        audit(bike, "ایجاد پرونده و نگاشت خودکار توقف‌ها", {"assign": case["assign"]}, user)
    if changed:
        save_case(case)
    return case, files, s


def fingerprint(case, files, result):
    """اثرانگشت داده‌های تأییدشده: هش فایل‌های منبع + نگاشت + ورودی‌ها + خروجی پرتال."""
    payload = {
        "sources": {n: f["meta"].get("sha256") for n, f in files.items()},
        "assign": case.get("assign"), "manual": case.get("manual"), "na": case.get("na"),
        "force_manual": case.get("force_manual"),
        "fields": [(f["key"], f["value"]) for f in result["fields"]],
    }
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def evaluate(bike):
    case, files, s = open_case(bike)
    res = portal.build(case, files, s)
    fp = fingerprint(case, files, res)
    appr = case.get("approved")
    res["approved"] = appr
    res["approval_valid"] = bool(appr and appr.get("fingerprint") == fp)
    if appr and not res["approval_valid"]:
        res["issues"].insert(0, {"level": "warning", "where": "تأیید",
                                 "text": "داده‌ها پس از تأیید تغییر کرده‌اند — تأیید قبلی باطل است و باید دوباره تأیید شود"})
    res["fingerprint"] = fp
    return case, files, s, res
