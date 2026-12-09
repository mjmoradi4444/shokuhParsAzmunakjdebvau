"""آزمون قواعد نسخه ۴ (روی پوشه موقت؛ پرونده‌های واقعی دست نمی‌خورند). اجرا: python -m brake_app.tests.test_v4"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
TMP = tempfile.mkdtemp()
os.environ["BRAKE_CASES_DIR"] = TMP
from brake_app import store, slots  # noqa: E402

RES = []


def check(name, ok):
    RES.append(ok)
    print(("✔ " if ok else "✘ ") + name)


def stop(i, V, t, valid=True, brake="front"):
    return {"id": i, "V": V, "t_start": t, "t_end": t + 5, "valid": valid, "brake": brake}


tags = slots.parse_name("babar aghab glo.RUN")
files = {"babar aghab glo.RUN": {"tags": tags, "stops": [stop(1, 63.5, 10), stop(2, 60.4, 50), stop(3, 59.2, 90),
                                                         stop(4, 60.1, 130, valid=False)]}}
a = slots.auto_assign(files, 60, 8, 3)
check("نوع 0 جلو: نزدیک‌ترین سرعت معتبر به Vp (توقف ۲، نه ۴ نامعتبر)", a["t0_front"]["stop"] == 2)
check("انتخاب دوباره همان جواب را می‌دهد (قطعی)", slots.auto_assign(files, 60, 8, 3) == a)
heat = slots.parse_name("etlaf aghab glo.RUN")
files2 = {"etlaf aghab glo.RUN": {"tags": heat, "stops": [stop(i, 60 + (i % 3) * 0.5, i * 60) for i in range(1, 11)]}}
a2 = slots.auto_assign(files2, 60, 8, 3)
check("اتلاف حرارت: پایه نهایی = آخرین توقف", a2["fade_f_final"]["stop"] == 10)
check("اتلاف حرارت: پایه اولیه از فایل اتلاف = اولین توقف", a2["fade_f_init"]["stop"] == 1)

meta = lambda sha, la=34.7884, lo=50.8003: {"sha256": sha, "latitude": la, "longitude": lo, "source_type": "RUN"}
s = dict(store.load_settings())
c1, i1 = store.integrity("BIKE_A", {"assign": {}}, {"x.RUN": {"meta": meta("aaa"), "error": None}}, s)
check("فایل سالم در پیست: بدون خطا", not [i for i in i1 if i["level"] == "error"])
c2, i2 = store.integrity("BIKE_A", {"assign": {}}, {"x.RUN": {"meta": meta("bbb", 35.70, 51.40), "error": None}}, s)
check("فایل ضبط‌شده بیرون از پیست (تهران): خطا", any("کیلومتری پیست" in i["text"] for i in i2))
c3, i3 = store.integrity("BIKE_A", {"assign": {}}, {"x.RUN": {"meta": meta("ccc"), "error": None},
                                                    "copy.RUN": {"meta": meta("ccc"), "error": None}}, s)
check("کپی یک فایل با نام دیگر در همان پرونده: خطا", any("دقیقاً همان فایل" in i["text"] for i in i3))
store.tests_dir = lambda *_: Path(TMP)          # وانمود: فایل صاحب قبلی هنوز در پوشه‌اش هست
(Path(TMP) / "BIKE_A").mkdir(exist_ok=True)
(Path(TMP) / "BIKE_A" / "x.RUN").write_bytes(b"x")
c4, i4 = store.integrity("BIKE_B", {"assign": {}}, {"y.RUN": {"meta": meta("aaa"), "error": None}}, s)
check("فایل موتورسیکلت A در پرونده B: خطا", any("BIKE_A" in i["text"] for i in i4))
ov = {"assign": {"t0_front": {"file": "y.RUN", "stop": 1, "auto": False, "reason": "آزمایش", "by": "x"}}}
c5, i5 = store.integrity("BIKE_C", ov, {}, s)
check("انتخاب دستی توقف: هشدار برای مدیر", any(i["where"] == "انتخاب دستی توقف" for i in i5))
def rejects(k, v):
    try:
        store.normalize_manual(k, v)
        return False
    except ValueError:
        return True


check("ورودی بازه‌ای مثل ۲۹-۳۰ رد می‌شود", rejects("humidity", "29-30"))
check("رقم فارسی پذیرفته و یکدست می‌شود (فشار به هکتوپاسکال)", store.normalize_manual("pressure_kpa", "۸۴۶") == "846")
check("فشار پاسکالی/کیلوپاسکالی خودکار به هکتوپاسکال تبدیل می‌شود", store.normalize_manual("pressure_kpa", "84600") == "846" and store.normalize_manual("pressure_kpa", "84.6") == "846")
check("فشار بی‌معنی (۵۰۰۰) رد می‌شود", rejects("pressure_kpa", "5000"))
check("فشار قدیمی پرونده به هکتوپاسکال تبدیل می‌شود", store._hpa("84.6") == "846" and store._hpa("84600") == "846" and store._hpa("846") == "846")
check("دمای ترمز خارج از محدوده رد می‌شود", rejects("wet_u_f_dry_temp", "1000"))
check("دنده «-» برای موتور بدون دنده پذیرفته است", store.normalize_manual("wet_u_f_gear", "-") == "-")
check("دنده نامعتبر رد می‌شود", rejects("wet_u_f_gear", "N"))
# --- جلسه ۱۷ آذر ۱۴۰۵
from brake_app import standard as S2  # noqa: E402
check("Vp: موتور ۱۲۰ km/h → ۶۰", S2.test_speed(120) == 60)
check("Vp: موتورسیکلت ۶۰ km/h → ۰٫۹×۶۰ = ۵۴ (استاندارد ۱۴۰۳)", S2.test_speed(60, category="motorcycle_2w") == 54)
check("Vp: موتور گازی ۵۰ km/h → سقف ۴۰", S2.test_speed(50, category="moped_2w") == 40)
check("Vp: موتور گازی ۴۴ km/h → ۰٫۹×۴۴ = ۳۹٫۶", S2.test_speed(44) == 39.6)
check("Vp پرونده: بدون حداکثر سرعت = عدد تنظیمات", store.case_vp({"manual": {}}, {"vp": 60}) == 60)
check("دنده CVT برای اسکوتر پذیرفته است", store.normalize_manual("wet_u_f_gear", "cvt") == "CVT")
check("نوع ترمز «کاسه ای» یکدست می‌شود", store.normalize_manual("brake_rear_type", "کاسه ای") == "کاسه‌ای")
check("عدم قطعیت شتاب ۱۴۰۵ = 0.0186", S2.UNCERTAINTY["decel"] == 0.0186)
c6, i6 = store.integrity("BIKE_D", {"assign": {}, "manual": {"remote_site": "پیست شهرستان"}},
                         {"z.RUN": {"meta": meta("ddd", 35.70, 51.40), "error": None}}, s)
check("آزمون در شهرستان با ثبت محل: هشدار، نه خطا",
      not [i for i in i6 if i["level"] == "error"] and any("شهرستان" in i["text"] for i in i6))
from brake_app import portal as P2  # noqa: E402
b = P2.Builder({"manual": {"brake_rear_type": "کاسه‌ای", "vmax": "70"}, "assign": {}, "na": {}}, {}, dict(s, vp=60)).build()
fk = {f["key"]: f for f in b.fields}
check("ترمز عقب کاسه‌ای: آزمون خیس عقب «کاربرد ندارد»", fk.get("wet_u_r_na", {}).get("value") == "کاربرد ندارد"
      and "wet_u_r_dry_V" not in fk)
check("ترمز جلو دیسکی: آزمون خیس جلو لازم است و کیلومترشمار اجباری", fk["wet_u_f_km"]["status"] == "missing")
check("تصحیح مسافت R78: Ss = 0.1Vs + (Sa−0.1Va)Vs²/Va²",
      abs(S2.corrected_distance(36.23, 60.63, 60, "r78") - (6 + (36.23 - 6.063) * 3600 / 60.63 ** 2)) < 1e-9)
check("روش پیش‌فرض = روش فعلی آزمایشگاه", S2.profile({})["pass_rule"] == "and")
check("استاندارد ۱۴۰۳: سرعت آزمون همزمان = کمترِ ۱۰۰ و 0.9Vmax", S2.combined_test_speed(120) == 100 and S2.combined_test_speed(90) == 81)
b2 = P2.Builder({"manual": {"vmax": "120", "category": "moped_2w"}, "assign": {}, "na": {}}, {},
                dict(s, vp=40, standard_profile="inso1403")).build()
fk2 = {f["key"]: f for f in b2.fields}
check("استاندارد ۱۴۰۳: اتلاف حرارت برای موتور گازی «کاربرد ندارد» و خیس بدون بار فقط برای CBS",
      fk2.get("fade_f_na", {}).get("value") == "کاربرد ندارد" and fk2.get("wet_u_f_na", {}).get("value") == "کاربرد ندارد")
from brake_app.sheet import sheet_html  # noqa: E402
h = sheet_html("BIKE", {"brake_rear_type": "کاسه‌ای", "vmax": "118"})
check("برگه کنار پیست: ترمز عقب کاسه‌ای ← بدون بخش خیس عقب، حداکثر سرعت چاپ می‌شود",
      h.count("کاسه‌ای است — آزمون خیس ندارد") == 2 and ">118<" in h)
check("نوع آزمون کنار پیست: واژه‌های قرارداد جلوی نام فایل دستگاه می‌آید",
      store.tagged_name("t0_f", "RUN___44.RUN") == "paye babar glo RUN___44.RUN" and store.tagged_name("", "x.RUN") == "x.RUN")
from brake_app.slots import parse_name  # noqa: E402
check("فایل نام‌گذاری‌شده با نوع آزمون درست تشخیص داده می‌شود",
      parse_name(store.tagged_name("wet_l_r", "RUN___02.RUN"))["role"] == "wet_test" and
      parse_name(store.tagged_name("fade_heat", "RUN___02.RUN"))["role"] == "fade_heat")
import datetime as _d  # noqa: E402
dc = store.device_checks({"meta": {"front_present": True, "rear_present": False}, "levels": {"front": 0.035, "front_live": True}},
                         {"cal_front_gain": 2530.862}, ["front", "rear"], _d.datetime(2004, 1, 1))
check("کنترل آمادگی دستگاه: کانال عقب ضبط‌نشده، لودسل صفرنشده و ساعت دیتالاگر شناخته می‌شود",
      len(dc) == 3 and any(d["level"] == "error" for d in dc))
from brake_app import watch  # noqa: E402
_wc = watch.conf
watch.conf = lambda: {"x": 1}
watch._send_email = lambda *a: True
watch._send_telegram = lambda *a: True
watch.record("test", "B", "آزمون", "متن", "low"); watch.record("test", "B", "آزمون ۲", "متن", "low")
ok1 = watch.verify()[0]
_lg, _ = watch._paths(); _L = _lg.read_text(encoding="utf-8").splitlines()
_lg.write_text("\n".join([_L[0].replace("متن", "متن دیگر")] + _L[1:]) + "\n", encoding="utf-8")
check("دفتر رویدادهای نظارتی: سالم شناخته می‌شود و دست‌کاری یک سطر کشف می‌شود", ok1 and not watch.verify()[0])
_lg.unlink(); watch.conf = _wc
print(f"\n{sum(RES)} از {len(RES)} مورد درست")
sys.exit(0 if all(RES) else 1)
