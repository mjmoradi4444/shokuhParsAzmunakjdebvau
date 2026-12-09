"""
گزارش مستقل نظارتی — برای مقام ناظر بیرون از آزمایشگاه (نه مسئول آزمون).

هر رویداد حساس سامانه (بازکردن پرونده قفل‌شده، تغییر تنظیمات و کالیبراسیون، تغییر دستی توقف،
«آزمون انجام نشده»، الگوهای مشکوک در ثبت اعداد هنگام ثبت نهایی و …) همان لحظه از دو راه فرستاده می‌شود:
ایمیل و تلگرام. یک نسخه هم در دفتر رویدادهای زنجیره‌ای (هش هر رکورد به رکورد قبل وابسته است) می‌ماند؛
پاک‌کردن یا دست‌بردن در این دفتر با «verify» و مقایسه با پیام‌های رسیده به ناظر معلوم می‌شود.

تنظیم فقط از خط فرمان (نه از صفحه مدیر):
    python -m brake_app.watch setup      گیرنده‌ها و حساب ارسال
    python -m brake_app.watch test       پیام آزمایشی
    python -m brake_app.watch verify     بررسی سالم‌بودن دفتر رویدادها
    python -m brake_app.watch digest     ارسال گزارش روزانه همین حالا

محدودیت: تا وقتی سامانه روی رایانه دفتر است، هر کس به آن رایانه دسترسی دارد می‌تواند ارسال را قطع کند.
برای همین هر روز یک «گزارش روزانه» و هنگام هر بار روشن‌شدن سامانه یک پیام فرستاده می‌شود:
نرسیدن این پیام‌ها خودش نشانه است. حفاظت کامل با بردن سامانه روی سرور (هاست) به دست می‌آید.
"""
import datetime as _dt
import hashlib
import json
import queue
import smtplib
import ssl
import sys
import threading
import time
import urllib.request
from email.message import EmailMessage
from pathlib import Path

CONF = Path(__file__).with_name("watch.json")        # در گیت نیست؛ رمزها فقط روی همین رایانه
_lock = threading.Lock()
_q = queue.Queue()
_started = False

INSTANT = {   # رویدادهایی که همان لحظه گزارش می‌شوند (عنوان کوتاه پیام)
    "بازکردن پرونده ثبت‌نهایی‌شده توسط مدیر": "پرونده قفل‌شده باز شد",
    "تغییر تنظیمات توسط مدیر": "تنظیمات سامانه تغییر کرد",
    "ثبت ضریب کالیبراسیون لودسل از فایل RUN": "کالیبراسیون لودسل تغییر کرد",
    "تغییر دستی توقف (برخلاف انتخاب سامانه)": "توقف آزمون دستی عوض شد",
    "آزمون انجام نشده (کاربرد ندارد)": "آزمونی «انجام نشده» اعلام شد",
    "انتقال مالکیت فایل از پرونده دیگر": "فایل آزمون از پرونده دیگری منتقل شد",
    "تعیین کد ورود گوشی‌ها": "کد ورود گوشی‌ها عوض شد",
}
DIGEST_ONLY = {"بررسی فوری فایل کنار پیست", "ویرایش اطلاعات روز آزمون", "افزودن فایل آزمون",
               "ارسال اطلاعات ثبت‌شده در حالت بدون اینترنت گوشی", "برگرداندن توقف به انتخاب سامانه", "لغو «کاربرد ندارد»"}


def _store():
    from . import store
    return store


def conf():
    try:
        return json.loads(CONF.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _paths():
    d = _store().CASES_DIR
    return d / "_ناظر.log.jsonl", d / "_ناظر_ارسال‌نشده.jsonl"


# ---------------------------------------------------------------- دفتر رویدادهای زنجیره‌ای
def _last_hash(log):
    if not log.exists():
        return "0" * 64
    last = ""
    with open(log, "rb") as fh:
        for line in fh:
            if line.strip():
                last = line
    try:
        return json.loads(last)["hash"]
    except Exception:
        return "0" * 64


def record(kind, bike, title, text, level="high"):
    """ثبت رویداد در دفتر زنجیره‌ای و گذاشتن آن در صف ارسال."""
    log, _ = _paths()
    with _lock:
        log.parent.mkdir(parents=True, exist_ok=True)
        rec = {"at": _dt.datetime.now().isoformat(timespec="seconds"), "kind": kind, "level": level,
               "bike": bike, "title": title, "text": text, "prev": _last_hash(log)}
        rec["hash"] = hashlib.sha256((rec["prev"] + json.dumps({k: rec[k] for k in rec if k != "prev"},
                                                                 ensure_ascii=False, sort_keys=True)).encode()).hexdigest()
        with open(log, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    if level == "high":
        _q.put(rec)
        start()
    return rec


def verify():
    log, _ = _paths()
    if not log.exists():
        return True, "دفتر رویدادها هنوز خالی است"
    prev = "0" * 64
    n = 0
    for i, line in enumerate(log.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        rec = json.loads(line)
        body = {k: rec[k] for k in rec if k not in ("prev", "hash")}
        h = hashlib.sha256((rec["prev"] + json.dumps(body, ensure_ascii=False, sort_keys=True)).encode()).hexdigest()
        if rec["prev"] != prev or h != rec["hash"]:
            return False, f"دفتر رویدادها در سطر {i} دست‌کاری شده یا سطری از آن حذف شده است"
        prev = rec["hash"]
        n += 1
    return True, f"{n} رویداد، زنجیره سالم است (آخرین: {prev[:12]})"


# ---------------------------------------------------------------- ارسال
def _message(rec):
    lab = conf().get("lab_name") or "آزمایشگاه شکوه پارس آزمون — آزمون ترمز موتورسیکلت"
    icon = "ℹ️" if rec.get("kind") == "start" else "⚠️"
    return (f"{icon} {rec['title']}\n{lab}\n"
            + (f"پرونده: {rec['bike']}\n" if rec.get("bike") and not rec["bike"].startswith("_") else "")
            + f"زمان: {rec['at'].replace('T', ' ')}\n\n{rec['text']}\n\n"
            + f"شناسه رویداد: {rec['hash'][:12]} (قبلی {rec['prev'][:12]})")


def _send_telegram(c, text):
    tg = c.get("telegram") or {}
    if not tg.get("token") or not tg.get("chat_id"):
        return None
    url = f"https://api.telegram.org/bot{tg['token']}/sendMessage"
    data = json.dumps({"chat_id": tg["chat_id"], "text": text[:4000]}).encode()
    handlers = [urllib.request.ProxyHandler({"https": tg["proxy"], "http": tg["proxy"]})] if tg.get("proxy") else []
    opener = urllib.request.build_opener(*handlers)
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with opener.open(req, timeout=25) as r:
        ok = json.loads(r.read().decode()).get("ok")
    if not ok:
        raise RuntimeError("تلگرام پیام را نپذیرفت")
    return True


def _send_email(c, subject, text):
    em = c.get("email") or {}
    if not em.get("host") or not em.get("to"):
        return None
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = em.get("from") or em.get("user")
    msg["To"] = ", ".join(em["to"]) if isinstance(em["to"], list) else em["to"]
    msg.set_content(text)
    port = int(em.get("port") or 465)
    ctx = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(em["host"], port, context=ctx, timeout=30) as s:
            if em.get("user"):
                s.login(em["user"], em.get("password", ""))
            s.send_message(msg)
    else:
        with smtplib.SMTP(em["host"], port, timeout=30) as s:
            s.starttls(context=ctx)
            if em.get("user"):
                s.login(em["user"], em.get("password", ""))
            s.send_message(msg)
    return True


def send_now(subject, text):
    """هر دو راه؛ اگر یکی برسد کافی است. خطاها برگردانده می‌شود."""
    c = conf()
    errs, sent = [], 0
    for name, fn in (("تلگرام", lambda: _send_telegram(c, text)), ("ایمیل", lambda: _send_email(c, subject, text))):
        try:
            if fn():
                sent += 1
        except Exception as e:
            errs.append(f"{name}: {e}")
    return sent, errs


def _outbox_add(rec):
    _, ob = _paths()
    with _lock:
        with open(ob, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _outbox_flush():
    _, ob = _paths()
    if not ob.exists():
        return
    with _lock:
        lines = [x for x in ob.read_text(encoding="utf-8").splitlines() if x.strip()]
        ob.unlink()
    for line in lines:
        _q.put(json.loads(line))


def _worker():
    last_digest = None
    while True:
        try:
            rec = _q.get(timeout=60)
        except queue.Empty:
            rec = None
        if rec is not None:
            sent, errs = send_now(f"سامانه آزمون ترمز — {rec['title']}", _message(rec))
            if not sent:
                _outbox_add(rec)          # بعداً دوباره
        now = _dt.datetime.now()
        hh = int(conf().get("digest_hour", 20))
        if now.hour >= hh and last_digest != now.date():
            last_digest = now.date()
            try:
                send_now(f"سامانه آزمون ترمز — گزارش روزانه {now:%Y-%m-%d}", digest(now.date()))
            except Exception:
                pass
        if rec is None or _q.empty():
            if int(time.time()) % 600 < 60:      # هر ده دقیقه موارد ارسال‌نشده دوباره امتحان می‌شود
                _outbox_flush()


def start():
    """یک بار با روشن شدن سامانه: پیام «سامانه روشن شد» و رشته ارسال."""
    global _started
    with _lock:
        if _started:
            return
        _started = True
    threading.Thread(target=_worker, daemon=True).start()


def startup(version):
    if not conf():
        return
    start()
    ok, chain = verify()
    record("start", "_سامانه", "سامانه روشن شد",
           f"نسخه {version}. وضعیت دفتر رویدادها: {chain}." + ("" if ok else " ⛔ دفتر رویدادها سالم نیست!"))
    _outbox_flush()


# ---------------------------------------------------------------- قواعد
def on_audit(bike, action, detail, user):
    """از store.audit صدا زده می‌شود. خطای این بخش هرگز کار اصلی سامانه را متوقف نمی‌کند."""
    try:
        if not conf():
            return
        who = f"کاربر: {user or 'نامشخص'}"
        d = json.dumps(detail, ensure_ascii=False)[:1500] if detail else ""
        if action in INSTANT:
            record("audit", bike, INSTANT[action], f"{who}\n{action}\n{d}")
        elif action == "ثبت نهایی و قفل پرونده":
            flags = analyse_case(bike)
            record("lock", bike, "ثبت نهایی پرونده" + (f" — {len(flags)} مورد مشکوک" if flags else ""),
                   f"{who}\n" + ("\n".join(f"• {x}" for x in flags) if flags else "موردی مشکوک دیده نشد."),
                   "high")
        elif action in DIGEST_ONLY:
            lvl = "low"
            if action == "بررسی فوری فایل کنار پیست" and (detail or {}).get("verdict") in ("fail", "repeat"):
                lvl = "low"
            record("audit", bike, action, f"{who}\n{d}", lvl)
    except Exception:
        pass


def analyse_case(bike):
    """الگوهای مشکوک یک پرونده (هنگام ثبت نهایی)."""
    st = _store()
    case = st.load_case(bike)
    man, meta = case.get("manual") or {}, case.get("manual_meta") or {}
    flags = []
    # ۱. ثبت یک‌جای اعداد
    times = sorted(_dt.datetime.fromisoformat(m.get("entered_at") or m["at"]) for m in meta.values() if m.get("at"))
    win = _dt.timedelta(minutes=5)
    j = 0
    best = 0
    for i in range(len(times)):
        while times[i] - times[j] > win:
            j += 1
        best = max(best, i - j + 1)
    if len(times) >= 12 and best >= 0.7 * len(times):
        flags.append(f"{best} عدد از {len(times)} عدد اطلاعات روز آزمون در کمتر از ۵ دقیقه وارد شده — "
                     "اعداد کنار پیست باید در طول آزمون (حدود ۱٫۵ ساعت) و پیش از هر ترمزگیری ثبت شوند")
    # ۲. دمای ترمز از رایانه دفتر
    temp_keys = [k for k in man if "_temp" in k and k != "ambient_temp"]
    office = [k for k in temp_keys if (meta.get(k) or {}).get("via") == "local"]
    if temp_keys and len(office) == len(temp_keys):
        flags.append("همه دماهای ترمز از رایانه دفتر وارد شده‌اند، نه از گوشی کنار پیست")
    # ۳. دماهای ناسازگار
    for side in ("front", "rear"):
        v = _num(man.get(f"t0_temp_{side}"))
        if v is not None and not 55 <= v <= 100:
            flags.append(f"دمای ترمز {('جلو' if side == 'front' else 'عقب')} پیش از آزمون نوع ۰ = {v:g}°C؛ استاندارد ۵۵ تا ۱۰۰ درجه می‌خواهد")
        a, b = _num(man.get(f"fade_{side[0]}_init_temp")), _num(man.get(f"fade_{side[0]}_final_temp"))
        if a is not None and b is not None and b <= a + 20:
            flags.append(f"اتلاف حرارت {('جلو' if side == 'front' else 'عقب')}: دمای داغ ({b:g}) تقریباً با دمای اولیه ({a:g}) برابر است — "
                         "بعد از ۱۰ ترمز گرم‌کردن دما باید بسیار بالاتر باشد")
    temps = [_num(man[k]) for k in temp_keys if _num(man.get(k)) is not None]
    if len(temps) >= 6 and all(t % 5 == 0 for t in temps):
        flags.append("همه دماهای ترمز عدد رُند (مضرب ۵) هستند")
    # ۴. اعداد تکراری با پرونده دیگر
    try:
        mine = {k: man[k] for k in temp_keys if man.get(k) not in (None, "")}
        for p in st.CASES_DIR.glob("*.json"):
            if p.stem == bike or p.stem.startswith("_"):
                continue
            o = json.loads(p.read_text(encoding="utf-8")).get("manual") or {}
            same = [k for k in mine if str(o.get(k)) == str(mine[k])]
            if len(mine) >= 6 and len(same) >= 0.8 * len(mine):
                flags.append(f"{len(same)} دمای ترمز این پرونده عیناً همان اعداد پرونده «{p.stem}» است")
    except Exception:
        pass
    # ۵. ورود دما بعد از بارگذاری فایل همان آزمون
    try:
        log = st.read_audit(bike)
        first_upload = min((x["at"] for x in log if x["action"] == "افزودن فایل آزمون"), default=None)
        if first_upload:
            late = [k for k in temp_keys if ((meta.get(k) or {}).get("entered_at") or (meta.get(k) or {}).get("at", "")) > first_upload
                    and (meta.get(k) or {}).get("via") == "local"]
            if temp_keys and len(late) >= 0.5 * len(temp_keys):
                flags.append(f"{len(late)} دمای ترمز بعد از بارگذاری فایل‌های آزمون و از رایانه دفتر وارد شده‌اند")
        fails = [x for x in log if x["action"] == "بررسی فوری فایل کنار پیست" and (x.get("detail") or {}).get("verdict") in ("fail", "repeat")]
        if fails:
            flags.append(f"{len(fails)} بار در بررسی فوری کنار پیست نتیجه «رد/تکرار» ثبت شده (برای آگاهی)")
        ov = [x for x in log if x["action"] == "تغییر دستی توقف (برخلاف انتخاب سامانه)"]
        if ov:
            flags.append(f"{len(ov)} توقف برخلاف انتخاب سامانه دستی عوض شده است")
        na = [g for g, v in (case.get("na") or {}).items() if v]
        if na:
            flags.append("آزمون‌های «انجام نشده» اعلام‌شده: " + "، ".join(na))
    except Exception:
        pass
    # ۶. هشدارهای آمادگی دستگاه و اصالت فایل
    try:
        *_, r = st.evaluate(bike)
        for i in r["issues"]:
            if i.get("where") in ("آمادگی دستگاه", "اصالت فایل‌ها"):
                flags.append(i["text"])
    except Exception:
        pass
    return flags


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def digest(day):
    log, _ = _paths()
    recs = []
    if log.exists():
        for line in log.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r["at"][:10] == day.isoformat():
                recs.append(r)
    ok, chain = verify()
    lines = [f"گزارش روزانه {day.isoformat()} — {len(recs)} رویداد", f"دفتر رویدادها: {chain}" + ("" if ok else " ⛔"), ""]
    for r in recs:
        if r["kind"] == "start":
            continue
        lines.append(f"{r['at'][11:16]} · {r['bike'] if not r['bike'].startswith('_') else ''} · {r['title']}")
    if len(lines) == 3:
        lines.append("امروز رویداد ثبت‌شده‌ای نبود (سامانه روشن و در حال کار است).")
    return "\n".join(lines)


# ---------------------------------------------------------------- خط فرمان
def _setup():
    c = conf()
    print("تنظیم گزارش نظارتی — برای رد کردن هر مورد Enter بزنید (مقدار قبلی می‌ماند).")
    ask = lambda q, d="": (input(f"{q} [{d}]: ").strip() or d)
    em = c.get("email") or {}
    em["to"] = ask("ایمیل گیرنده (ناظر)", em.get("to", ""))
    em["host"] = ask("سرور SMTP فرستنده", em.get("host", "smtp.gmail.com"))
    em["port"] = int(ask("پورت SMTP", str(em.get("port", 465))))
    em["user"] = ask("حساب ایمیل فرستنده", em.get("user", ""))
    pw = input("رمز برنامه (App Password) حساب فرستنده (نمایش داده نمی‌شود؛ Enter = بدون تغییر): ").strip()
    if pw:
        em["password"] = pw
    tg = c.get("telegram") or {}
    t = input("توکن ربات تلگرام (از BotFather؛ Enter = بدون تغییر): ").strip()
    if t:
        tg["token"] = t
    tg["chat_id"] = ask("شناسه چت ناظر در تلگرام (chat_id)", str(tg.get("chat_id", "")))
    tg["proxy"] = ask("پروکسی برای دسترسی به تلگرام (اختیاری، مثل http://127.0.0.1:10809)", tg.get("proxy", ""))
    c.update({"email": em, "telegram": tg, "digest_hour": int(ask("ساعت ارسال گزارش روزانه", str(c.get("digest_hour", 20))))})
    CONF.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
    print("ذخیره شد:", CONF)


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ""
    if cmd == "setup":
        _setup()
    elif cmd == "test":
        sent, errs = send_now("سامانه آزمون ترمز — پیام آزمایشی", "این یک پیام آزمایشی از سامانه آزمون ترمز است.")
        print(f"{sent} راه موفق", *errs, sep="\n")
    elif cmd == "verify":
        print(verify()[1])
    elif cmd == "digest":
        print(send_now("سامانه آزمون ترمز — گزارش روزانه", digest(_dt.date.today())))
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv)
