"""
ساخت فهرست فیلدهای فرم پرتال (parsazmoon.com/admin/orders/item/edit/…) از روی:
  توقف‌های انتخاب‌شده برای هر جایگاه + اطلاعات دستی پرونده + تنظیمات
و اجرای کنترل‌های منطقی. هیچ عددی حدس زده یا پیش‌فرض ساختگی نمی‌گیرد:
هر فیلدی که منبع ندارد «خالی» می‌ماند و به‌عنوان کمبود گزارش می‌شود.
"""
from . import standard as S
from .slots import SLOT_BY_KEY, GROUPS

SIDE_FA = {"front": "جلو", "rear": "عقب"}


def _fmt(x, nd=2):
    if x is None:
        return None
    return round(float(x), nd)


class Builder:
    def __init__(self, case, files, settings):
        self.case = case
        self.files = files            # {fname: {"tags", "stops", "meta"}}
        self.st = settings
        self.m = case.get("manual", {})
        self.fields = []
        self.issues = []
        self.vp = float(settings.get("vp", 60))
        if self.vp.is_integer():
            self.vp = int(self.vp)
        self.cat = self.m.get("category") or settings.get("category", "motorcycle_2w")
        if self.cat not in S.CATEGORIES:
            self.cat = "motorcycle_2w"
        self.vp_src = (f"از حداکثر سرعت {self.m.get('vmax')} km/h" if self.m.get("vmax") not in (None, "")
                       else "تنظیمات (حداکثر سرعت ثبت نشده)")
        self.u = {k: float(settings.get(f"u_{k}") or S.UNCERTAINTY[k]) for k in S.UNCERTAINTY}
        # روش محاسبه: روش فعلی آزمایشگاه یا استاندارد ۱۳۲۶۳:۱۴۰۳ (تنظیمات مدیر)
        self.prof = S.profile(settings)
        self.r78 = self.prof is S.PROFILES["inso1403"]
        vmax = self.m.get("vmax")
        self.vp_comb = (S.combined_test_speed(float(vmax)) if (self.prof["combined"] == "r78" and vmax not in (None, ""))
                        else self.vp)
        self.moped = self.cat in S.MOPED_CATEGORIES

    # ---------------------------------------------------------------- کمکی‌ها
    def add(self, section, key, label, value, unit="", source="", required=True, kind="num", note=""):
        status = "ok"
        if value is None or value == "":
            status = "missing" if required else "empty"
        self.fields.append({"section": section, "key": key, "label": label, "value": value,
                            "unit": unit, "source": source, "status": status, "kind": kind, "note": note})

    def issue(self, level, where, text):
        self.issues.append({"level": level, "where": where, "text": text})

    def lc(self, L, V, slot=None):
        vp = self.vp_comb if slot == "t0_comb" else self.vp
        return S.corrected_distance(L, V, vp, self.prof["correction"])

    def slot_vp(self, slot):
        return self.vp_comb if slot == "t0_comb" else self.vp

    def drum(self, side):
        return self.man(f"brake_{side}_type") == "کاسه‌ای"

    def na(self, group):
        return bool(self.case.get("na", {}).get(group))

    def stop(self, slot):
        a = self.case.get("assign", {}).get(slot)
        if not a:
            return None, None
        f = self.files.get(a["file"])
        if not f:
            self.issue("error", SLOT_BY_KEY[slot][2], f"فایل «{a['file']}» دیگر در پوشه نیست")
            return None, None
        for s in f["stops"]:
            if s["id"] == a["stop"]:
                return s, a["file"]
        self.issue("error", SLOT_BY_KEY[slot][2], f"توقف شماره {a['stop']} در فایل «{a['file']}» پیدا نشد")
        return None, None

    def src(self, slot):
        a = self.case.get("assign", {}).get(slot)
        return f"{a['file']} · توقف {a['stop']}" if a else ""

    def force(self, slot, s, side):
        """نیروی قسمت کنترل (N): فقط از لودسل کالیبره‌شده. نسخه ۴: ورود دستی نیرو وجود ندارد."""
        if s is None:
            return None, ""
        val = s.get(f"force_{side}_N")
        if val is not None:
            return val, "لودسل (کالیبره)"
        return None, ""

    def check_stop(self, slot, s, fname):
        where = SLOT_BY_KEY[slot][2]
        if s is None:
            return
        if not s["valid"]:
            for t in s["issues"]:
                self.issue("error", where, f"توقف انتخاب‌شده ({fname} #{s['id']}): {t}")
        for t in s["warnings"]:
            # شمردن V و L از لحظه رسیدن به Vp روال عادی آزمایشگاه است — فقط «اطلاع»، نه هشدار
            lvl = "info" if "طبق روال آزمایشگاه" in t else "warning"
            self.issue(lvl, where, f"{fname} #{s['id']}: {t}")
        vp = self.slot_vp(slot)
        dv = abs(s["V"] - vp)
        vblock = self.prof["v_block"] if self.r78 else float(self.st.get("v_block", 8))
        if dv > vblock:
            self.issue("error", where, f"سرعت آزمون {s['V']} km/h با Vp={vp:g} فاصله زیادی دارد (حد ±{vblock:g} km/h)")
        elif dv > float(self.st.get("v_warn", 3)):
            self.issue("warning", where, f"سرعت آزمون {s['V']} km/h بیش از {self.st.get('v_warn', 3)} km/h با Vp فاصله دارد")
        want = SLOT_BY_KEY[slot][3]
        self.check_force_max(slot, s, fname, where, want)
        if s["brake"] != want:
            self.issue("warning", where, f"نوع ترمز تشخیص‌داده‌شده «{s['brake']}» با این جایگاه («{want}») یکی نیست")
        tags = self.files[fname]["tags"]
        if want in ("front", "rear") and (tags["front"] or tags["rear"]) and not tags[want]:
            self.issue("warning", where, f"نام فایل «{fname}» نشان نمی‌دهد که شامل ترمز {SIDE_FA[want]} است")

    def man(self, key):
        v = self.m.get(key)
        return None if v in (None, "") else v

    # ---------------------------------------------------------------- بخش‌ها
    def build(self):
        self.sec_general()
        self.sec_limits()
        self.sec_type0()
        self.sec_wet()
        self.sec_ratios()
        self.sec_fade()
        self.cross_checks()
        return self

    def sec_general(self):
        vsec = "مشخصات موتورسیکلت (یک‌بار برای هر موتور)"
        self.add(vsec, "vmax", "حداکثر سرعت موتور (km/h) — اندازه‌گیری‌شده در اولین مراجعه", self.man("vmax"), "km/h", "ورود دستی")
        self.add(vsec, "category", "دسته موتور (طبق استاندارد)", self.man("category"), source="ورود دستی", kind="text")
        self.add(vsec, "brake_front_type", "نوع ترمز جلو", self.man("brake_front_type"), source="ورود دستی", kind="text")
        self.add(vsec, "brake_rear_type", "نوع ترمز عقب", self.man("brake_rear_type"), source="ورود دستی", kind="text")
        if self.r78:
            self.add(vsec, "brake_cbs", "ترمز ترکیبی (CBS) دارد؟", self.man("brake_cbs"), source="ورود دستی", kind="text")
        sec = "اطلاعات کلی و مشخصات (یک‌بار برای هر پرونده)"
        for key, label, req in GENERAL_FIELDS:
            self.add(sec, key, label, self.man(key), source="ورود دستی", required=req, kind="text")
        self.add(sec, "remote_site", "محل آزمون (فقط اگر غیر از پیست شکوهیه)", self.man("remote_site"),
                 source="ورود دستی", required=False, kind="text")
        if self.man("vmax") is None:
            self.issue("warning", vsec, f"حداکثر سرعت موتور ثبت نشده — سرعت آزمون Vp فعلاً {self.vp:g} km/h فرض شده است")

    def sec_limits(self):
        sec = "بند ۱-۲ و ۲-۱ — حدود پذیرش (محاسبه از استاندارد)"
        a_f, s_f = S.limits(self.cat, "front", self.vp)
        a_r, s_r = S.limits(self.cat, "rear", self.vp)
        a_c, s_c = S.limits(self.cat, "combined", self.vp, self.st.get("combined_mode", "loaded_alt"))
        if self.prof["combined"] == "r78":
            # پ-۴-۳: فقط شرط مسافت S ≤ 0.0060 V² در سرعت ۱۰۰ km/h یا 0.9Vmax
            a_c, s_c = None, 0.0060 * self.vp_comb ** 2
        self.lim = {"front": (a_f, s_f), "rear": (a_r, s_r), "combined": (a_c, s_c)}
        src = f"ISIRI 13263 — {S.CATEGORIES[self.cat]['label']}"
        self.add(sec, "vp", "سرعت توصیه شده آزمون (Vp (km/h))", self.vp, "km/h", self.vp_src)
        self.add(sec, "t0_temp_front", "دمای ترمز جلو (درجه سانتی‌گراد)", self.man("t0_temp_front"), "°C", "ورود دستی")
        self.add(sec, "t0_temp_rear", "دمای ترمز عقب (درجه سانتی‌گراد)", self.man("t0_temp_rear"), "°C", "ورود دستی")
        self.add(sec, "min_front", "حداقل شتاب منفی توسعه یافته چرخ جلو (متر بر مجذور ثانیه)", a_f, "m/s²", src)
        self.add(sec, "min_rear", "حداقل شتاب منفی توسعه یافته چرخ عقب (متر بر مجذور ثانیه)", a_r, "m/s²", src)
        self.add(sec, "min_comb", "حداقل شتاب منفی توسعه یافته همزمان (متر بر مجذور ثانیه)", a_c, "m/s²", src,
                 required=not self.na("comb") and a_c is not None)
        if self.vp_comb != self.vp:
            self.add(sec, "vp_comb", "سرعت آزمون همزمان (km/h)", self.vp_comb, "km/h", "۱۰۰ یا 0.9Vmax (بند پ-۴-۲)")
        self.add(sec, "max_front", "حداکثر مسافت توقف توصیه شده چرخ جلو (متر)", _fmt(s_f), "m", src + " · 0.1V+V²/k")
        self.add(sec, "max_rear", "حداکثر مسافت توقف توصیه شده چرخ عقب (متر)", _fmt(s_r), "m", src + " · 0.1V+V²/k")
        self.add(sec, "max_comb", "حداکثر مسافت توقف توصیه شده همزمان (متر)", _fmt(s_c), "m",
                 "0.0060 V² (بند پ-۴-۳)" if self.prof["combined"] == "r78" else src + " · 0.1V+V²/k",
                 required=not self.na("comb"))
        self.add(sec, "u_decel", "عدم قطعیت شتاب منفی (m/s2)", self.u["decel"], "m/s²", "گزارش آزمایشگاه")
        self.add(sec, "u_dist", "عدم قطعیت مسافت (m)", self.u["distance"], "m", "گزارش آزمایشگاه")
        self.add(sec, "u_speed", "عدم قطعیت سرعت (Km/h)", self.u["speed"], "km/h", "گزارش آزمایشگاه")

    def sec_type0(self):
        sec = GROUPS["type0"]
        for slot, brake, fa in (("t0_front", "front", "ترمز جلو"), ("t0_rear", "rear", "ترمز عقب"),
                                ("t0_comb", "combined", "ترمزگیری همزمان")):
            if brake == "combined" and self.na("comb"):
                self.add(sec, f"{slot}_na", f"{fa}", "کاربرد ندارد", source="تصمیم کارشناس", kind="text")
                continue
            s, fname = self.stop(slot)
            if s is None:
                self.issue("error", sec, f"برای «{fa}» هیچ توقفی انتخاب نشده است")
            self.check_stop(slot, s, fname)
            a_min, s_max = self.lim[brake]
            src = self.src(slot)
            V = s["V"] if s else None
            L = s["L"] if s else None
            m = s["amfdd"] if s else None
            Lc = self.lc(L, V, slot)
            self.add(sec, f"{slot}_V", f"سرعت آزمون {fa} (V (km/h))", V, "km/h", src)
            if brake == "combined":
                fh, sh = self.force(slot, s, "front")
                ff, sf = self.force(slot, s, "rear")
                txt = f"{_fmt(fh, 1)}/{_fmt(ff, 1)}" if fh is not None and ff is not None else None
                self.add(sec, f"{slot}_N", f"نیروی قسمت کنترل {fa} — دست/پا (N)", txt, "N", sh or sf, kind="text")
            else:
                fN, fsrc = self.force(slot, s, brake)
                self.add(sec, f"{slot}_N", f"نیروی قسمت کنترل {fa} (N)", _fmt(fN, 1), "N", fsrc)
            self.add(sec, f"{slot}_amfdd", f"عملکرد اندازه‌گیری شده {fa} (αmfdd (m/s2))", m, "m/s²", src)
            self.add(sec, f"{slot}_L", f"مسافت توقف {fa} (L(m))", L, "m", src)
            ok_a = None if m is None or a_min is None else m >= a_min
            self.add(sec, f"{slot}_minv", f"حداقل شتاب منفی {fa}", S.verdict(ok_a), "",
                     f"IF(αmfdd ≥ {a_min})", kind="verdict")
            self.add(sec, f"{slot}_Lc", f"مسافت تصحیح شده {fa} (Lc (m))", _fmt(Lc), "m", self.lc_src())
            ok_s = None if Lc is None or s_max is None else Lc <= s_max
            self.add(sec, f"{slot}_maxv", f"حداکثر مسافت توقف {fa}", S.verdict(ok_s), "",
                     f"IF(Lc ≤ {_fmt(s_max)})", kind="verdict")
            if a_min is None:
                res, rule = ok_s, "شرط مسافت"
            elif self.prof["pass_rule"] == "or":
                res = None if ok_a is None and ok_s is None else bool(ok_a or ok_s)
                rule = "مسافت «یا» شتاب (بند پ-۳-۳)"
            else:
                res, rule = (None if ok_a is None or ok_s is None else (ok_a and ok_s)), "هر دو شرط"
            self.add(sec, f"{slot}_res", f"نتیجه {fa}", S.verdict(res), "", rule, kind="verdict")
            if res is False and brake != "combined":
                self.low_force_hint(sec, fa, brake, fN)
            crit = [(Lc, s_max, self.u["distance"], "max")]
            if a_min is not None:
                crit.insert(0, (m, a_min, self.u["decel"], "min"))
            self.prob(sec, slot, crit)

    def lc_src(self):
        return ("Ss = 0.1Vs + (Sa − 0.1Va)·Vs²/Va² (بند ۶-۳-۲)" if self.prof["correction"] == "r78"
                else "Lc = L × (Vp/V)²")

    def wet_r78(self, sec, grp, fa, side, res):
        """استاندارد ۱۴۰۳ بند پ-۶: پایه = میانگین توقف‌های خشک معتبر همان ترمز در فایل خشک (استاندارد: ۳ توقف)؛
        قبولی: شتاب ۰٫۵–۱ ثانیه خیس ≥ ۶۰٪ پایه  و  حداکثر شتاب خیس (بدون ۰٫۵ ثانیه پایانی) ≤ ۱۲۰٪ پایه."""
        d = res["dry"]
        base = []
        if d.get("file") and d.get("s"):
            base = [x for x in self.files[d["file"]]["stops"] if x["valid"] and x["brake"] == side
                    and x.get("dec_05_10") is not None and x.get("amax_ex") is not None]
        if base and len(base) != 3:
            self.issue("warning", sec, f"آزمون پایه ترمز خیس {fa}: {len(base)} توقف خشک معتبر پیدا شد؛ استاندارد ۳ توقف می‌خواهد")
        bd = sum(x["dec_05_10"] for x in base) / len(base) if base else None
        bm = sum(x["amax_ex"] for x in base) / len(base) if base else None
        wd, wm = res["wet"]["dec"], res["wet"]["amax_ex"]
        self.add(sec, f"{grp}_base_dec", f"میانگین شتاب ۰٫۵–۱ ثانیه آزمون پایه {fa} (m/s2)", _fmt(bd), "m/s²",
                 f"میانگین {len(base)} توقف خشک", required=False)
        self.add(sec, f"{grp}_wet_dec", f"شتاب ۰٫۵–۱ ثانیه توقف خیس {fa} (m/s2)", wd, "m/s²", "توقف خیس", required=False)
        self.add(sec, f"{grp}_base_amax", f"میانگین حداکثر شتاب آزمون پایه {fa} (m/s2)", _fmt(bm), "m/s²",
                 "بدون ۰٫۵ ثانیه پایانی", required=False)
        self.add(sec, f"{grp}_wet_amax", f"حداکثر شتاب توقف خیس {fa} (m/s2)", wm, "m/s²", "بدون ۰٫۵ ثانیه پایانی",
                 required=False)
        ok1 = None if bd is None or wd is None else wd >= 0.6 * bd
        ok2 = None if bm is None or wm is None else wm <= 1.2 * bm
        ok = None if ok1 is None or ok2 is None else (ok1 and ok2)
        self.add(sec, f"{grp}_res", f"نتیجه {fa}", S.verdict(ok), "", "شتاب ≥ ۶۰٪ پایه و حداکثر ≤ ۱۲۰٪ پایه (بند پ-۶-۵)",
                 kind="verdict")
        return ok

    def control_kind(self, side):
        cert = str(self.st.get(f"cal_{side}_cert") or "")
        return "hand" if (side == "front" or cert.startswith("LTD")) else "foot"

    def check_force_max(self, slot, s, fname, where, want):
        """نیروی قسمت کنترل بیش از حد مجاز استاندارد (دستی ۲۰۰ N ، پایی ۳۵۰ N) → این توقف معتبر نیست."""
        for side in (("front", "rear") if want == "combined" else (want,)):
            f = s.get(f"force_{side}_N")
            if f is None:
                continue
            kind = self.control_kind(side)
            lim = S.CONTROL_FORCE_MAX[kind]
            if f > lim:
                fa = "دستی" if kind == "hand" else "پایی"
                self.issue("warning", where, f"{fname} #{s['id']}: نیروی کنترل {fa} {f:.1f} N بیشتر از حد مجاز استاندارد "
                                             f"({lim:.0f} N) است — اگر اختلاف بیش از خطای لودسل است، آزمون با نیروی مجاز تکرار شود")

    def low_force_hint(self, sec, fa, side, force):
        """مردود با نیروی کم: راهنمایی برای تکرار آزمون — عدد ثبت‌شده هرگز عوض نمی‌شود."""
        if force is None:
            return
        lim = S.CONTROL_FORCE_MAX[self.control_kind(side)]
        if force < 0.75 * lim:
            self.issue("warning", sec,
                       f"{fa} مردود شد و نیروی قسمت کنترل فقط {force:.0f} N بوده (حد مجاز {lim:.0f} N). "
                       "اگر راکب ترمز را کامل نگرفته، آزمون باید دوباره انجام و فایل جدید ثبت شود؛ "
                       "عدد این آزمون قابل تغییر نیست.")

    def prob(self, sec, slot, crit):
        ps = [S.probability_of_compliance(v, lim, u, k) for v, lim, u, k in crit]
        if any(p is None for p in ps) or not ps:
            p = None
        else:
            p = min(ps)
        note = "فرمول JCGM 106 — پیش از استفاده رسمی توسط مدیر کیفیت تأیید شود"
        self.add(sec, f"{slot}_pc", "احتمال انطباق", None if p is None else f"{p * 100:.0f}%", "",
                 "JCGM 106", required=False, kind="text", note=note)
        self.add(sec, f"{slot}_pfa", "احتمال رد با پذیرش اشتباه (PFA & PFR)",
                 None if p is None else f"{min(p, 1 - p) * 100:.1f}%", "", "JCGM 106", required=False, kind="text", note=note)
        # پذیرش (p ≥ ۵۰٪) → احتمال پذیرش اشتباه = 1 − p ؛ رد (p < ۵۰٪) → احتمال رد اشتباه = p ؛ هر دو = min(p, 1−p)

    def sec_wet(self):
        wsec = "بند ۱-۲-۴ — نتایج آزمون ترمز خیس"
        self.add(wsec, "water_front", "آیا آب درون کاسه ترمز جلو وجود دارد؟", self.man("water_front"),
                 source="ورود دستی", kind="text")
        self.add(wsec, "water_rear", "آیا آب درون کاسه ترمز عقب وجود دارد؟", self.man("water_rear"),
                 source="ورود دستی", kind="text")
        self.wet = {}
        for grp, side, loaded in (("wet_u_f", "front", False), ("wet_u_r", "rear", False),
                                  ("wet_l_f", "front", True), ("wet_l_r", "rear", True)):
            sec = GROUPS[grp]
            fa = f"ترمز {SIDE_FA[side]}" + (" (تحت بار)" if loaded else "")
            if self.drum(side):
                self.add(sec, f"{grp}_na", fa, "کاربرد ندارد", source="ترمز کاسه‌ای — آزمون خیس ندارد", kind="text")
                continue
            if self.na("wet") or self.na(grp):
                self.add(sec, f"{grp}_na", fa, "کاربرد ندارد", source="تصمیم کارشناس", kind="text")
                continue
            if not loaded and self.prof["wet_unladen"] == "cbs_only" and self.man("brake_cbs") != "بله":
                self.add(sec, f"{grp}_na", fa, "کاربرد ندارد",
                         source="استاندارد ۱۴۰۳ بند پ-۶-۲-۲: بارگیری کم فقط برای ترمز ترکیبی (CBS)", kind="text")
                continue
            self.add(sec, f"{grp}_km", f"کیلومتر شمار {fa}", self.man(f"{grp}_km"), "km", "ورود دستی")
            self.add(sec, f"{grp}_vp", f"سرعت آزمون توصیه شده {fa} (Vp km/h)", self.vp, "km/h", self.vp_src)
            self.add(sec, f"{grp}_gear", f"دنده انتخاب شده {fa}", self.man(f"{grp}_gear"), "", "ورود دستی", kind="text")
            res = {}
            for cond, cfa in (("dry", "خشک"), ("wet", "خیس")):
                slot = f"{grp}_{cond}"
                s, fname = self.stop(slot)
                if s is None:
                    self.issue("error", sec, f"برای «ترمز {cfa}» هیچ توقفی انتخاب نشده است")
                self.check_stop(slot, s, fname)
                src = self.src(slot)
                V = s["V"] if s else None
                L = s["L"] if s else None
                m = s["amfdd"] if s else None
                amax = s["amax"] if s else None
                Lc = self.lc(L, V)
                fN, fsrc = self.force(slot, s, side)
                res[cond] = {"V": V, "L": L, "Lc": Lc, "m": m, "amax": amax, "N": fN,
                             "dec": s.get("dec_05_10") if s else None, "amax_ex": s.get("amax_ex") if s else None,
                             "s": s, "file": fname}
                if cond == "dry":
                    req = S.wet_min_decel(m)
                    self.add(sec, f"{grp}_minwet", f"حداقل شتاب منفی توصیه شده برای ترمز خیس {fa} (m/s2)",
                             _fmt(req), "m/s²", "= 0.6 × αmfdd خشک")
                self.add(sec, f"{slot}_V", f"سرعت آزمون ترمز {cfa} {fa} V(km/h)", V, "km/h", src)
                self.add(sec, f"{slot}_amfdd", f"عملکرد اندازه‌گیری شده ترمز {cfa} {fa} αmfdd (m/s2)", m, "m/s²", src)
                self.add(sec, f"{slot}_L", f"عملکرد اندازه‌گیری شده ترمز {cfa} {fa} L(m)", L, "m", src)
                self.add(sec, f"{slot}_Lc", f"مسافت توقف تصحیح شده ترمز {cfa} {fa} Lc (m)", _fmt(Lc), "m", self.lc_src())
                self.add(sec, f"{slot}_amax", f"حداکثر شتاب منفی ترمز {cfa} {fa} αmax(m/s2)", amax, "m/s²", src)
                self.add(sec, f"{slot}_N", f"نیروی قسمت کنترل ترمز {cfa} {fa} (N)", _fmt(fN, 1), "N", fsrc)
                self.add(sec, f"{slot}_temp", f"دمای ترمز {cfa} {fa} (°C)", self.man(f"{slot}_temp"), "°C", "ورود دستی")
            req = S.wet_min_decel(res["dry"]["m"])
            if self.prof["wet"] == "r78":
                ok = self.wet_r78(sec, grp, fa, side, res)
            else:
                ok = None if req is None or res["wet"]["m"] is None else res["wet"]["m"] >= round(req, 2)
                self.add(sec, f"{grp}_res", f"نتیجه {fa}", S.verdict(ok), "", "IF(αmfdd خیس ≥ 0.6×αmfdd خشک)", kind="verdict")
            if ok is False:
                self.low_force_hint(sec, fa, side, res["wet"]["N"])
            if req is not None and res["wet"]["m"] is not None and not self.r78:
                p = S.probability_of_compliance(res["wet"]["m"], req, self.u["decel"], "min")
                self.add(sec, f"{grp}_pc", "احتمال انطباق", f"{p * 100:.0f}%", "", "JCGM 106", required=False,
                         kind="text", note="پیش از استفاده رسمی توسط مدیر کیفیت تأیید شود")
                self.add(sec, f"{grp}_pfa", "احتمال رد یا پذیرش اشتباه", f"{min(p, 1 - p) * 100:.1f}%", "", "JCGM 106",
                         required=False, kind="text", note="پیش از استفاده رسمی توسط مدیر کیفیت تأیید شود")
            self.wet[grp] = res

    def sec_ratios(self):
        sec = "درصد عملکرد ترمز خیس و نسبت حداکثر شتاب منفی (صرفاً جهت اطلاع)"
        names = {"wet_u_f": "جلو بدون بار", "wet_u_r": "عقب بدون بار", "wet_l_f": "جلو تحت بار", "wet_l_r": "عقب تحت بار"}
        for grp, nm in names.items():
            r = self.wet.get(grp)
            if not r:
                continue
            q = S.ratio_pct(r["wet"]["Lc"], r["dry"]["Lc"])
            self.add(sec, f"{grp}_rL", f"نسبت عملکرد اندازه‌گیری شده ترمز خیس به ترمز خشک {nm} (Lwet/Ldry)",
                     None if q is None else f"{q:.0f}%", "", "Lc خیس / Lc خشک", kind="text")
            if q is not None and not (70 <= q <= 200):
                self.issue("warning", sec, f"نسبت Lwet/Ldry {nm} = {q:.0f}% غیرعادی است — انتخاب توقف‌ها را بررسی کنید")
        for grp, nm in names.items():
            r = self.wet.get(grp)
            if not r:
                continue
            q = S.ratio_pct(r["wet"]["amax"], r["dry"]["amax"])
            self.add(sec, f"{grp}_rA", f"نسبت حداکثر شتاب منفی ترمز خیس به ترمز خشک {nm} αmax(wet)/αmax(dry)",
                     None if q is None else f"{q:.0f}%", "", "αmax خیس / αmax خشک", kind="text")

    def sec_fade(self):
        for grp, side in (("fade_f", "front"), ("fade_r", "rear")):
            sec = GROUPS[grp]
            fa = f"ترمز {SIDE_FA[side]}"
            if self.na("fade") or self.na(grp):
                self.add(sec, f"{grp}_na", fa, "کاربرد ندارد", source="تصمیم کارشناس", kind="text")
                continue
            if self.moped and not self.prof["fade_mopeds"]:
                self.add(sec, f"{grp}_na", fa, "کاربرد ندارد",
                         source="استاندارد ۱۴۰۳ بند پ-۷-۱ (ب): فقط L3 ، L4 ، L5 ، L7", kind="text")
                continue
            si, fi = self.stop(f"{grp}_init")
            sf, ff = self.stop(f"{grp}_final")
            for s, fn, slot, nm in ((si, fi, f"{grp}_init", "پایه اولیه"), (sf, ff, f"{grp}_final", "پایه نهایی")):
                if s is None:
                    self.issue("error", sec, f"برای «آزمون {nm}» هیچ توقفی انتخاب نشده است")
                self.check_stop(slot, s, fn)
            Lci = self.lc(si["L"], si["V"]) if si else None
            smax = S.fade_max_distance(Lci, si["V"] if si else None)
            self.add(sec, f"{grp}_km", f"کیلومتر شمار {fa}", self.man(f"{grp}_km"), "km", "ورود دستی")
            self.add(sec, f"{grp}_smax", f"حداکثر مسافت توصیه شده {fa} (متر)", _fmt(smax), "m",
                     "= 1.67 × Lc اولیه − 0.67 × 0.1 × V اولیه")
            forces = {}
            for s, slot, nm in ((si, f"{grp}_init", "اولیه"), (sf, f"{grp}_final", "نهایی")):
                src = self.src(slot)
                V = s["V"] if s else None
                L = s["L"] if s else None
                Lc = self.lc(L, V)
                fN, fsrc = self.force(slot, s, side)
                forces[nm] = fN
                self.add(sec, f"{slot}_V", f"سرعت آزمون پایه {nm} {fa} V(km/h)", V, "km/h", src)
                self.add(sec, f"{slot}_amfdd", f"عملکرد اندازه گیری شده آزمون پایه {nm} {fa} αmfdd(m/s2)",
                         s["amfdd"] if s else None, "m/s²", src)
                self.add(sec, f"{slot}_L", f"عملکرد اندازه گیری شده آزمون پایه {nm} {fa} L(m)", L, "m", src)
                self.add(sec, f"{slot}_Lc", f"عملکرد اندازه گیری شده آزمون پایه {nm} {fa} Lc (m)", _fmt(Lc), "m",
                         self.lc_src())
                self.add(sec, f"{slot}_N", f"نیروی قسمت کنترل آزمون پایه {nm} {fa} (N)", _fmt(fN, 1), "N", fsrc)
                self.add(sec, f"{slot}_temp", f"دمای ترمز آزمون پایه {nm} {fa} (°C)", self.man(f"{slot}_temp"), "°C", "ورود دستی")
                self.add(sec, f"{slot}_note", f"ملاحظات آزمون پایه {nm} {fa}", self.man(f"{slot}_note") or "-", "",
                         "ورود دستی", required=False, kind="text")
            Lcf = self.lc(sf["L"], sf["V"]) if sf else None
            ok = None if Lcf is None or smax is None else Lcf <= smax
            rule = "IF(Lc نهایی ≤ حداکثر مسافت)"
            if self.prof["fade"] == "distance_or_mfdd":
                mi, mf = (si or {}).get("amfdd"), (sf or {}).get("amfdd")
                ok_m = None if mi is None or mf is None else mf >= 0.6 * mi
                if mi is not None:
                    self.add(sec, f"{grp}_minmfdd", f"حداقل MFDD آزمون داغ {fa} (۶۰٪ پایه)", _fmt(0.6 * mi), "m/s²",
                             "بند پ-۷-۵ (ب)", required=False)
                ok = None if ok is None and ok_m is None else bool(ok or ok_m)
                rule = "مسافت «یا» MFDD داغ ≥ ۶۰٪ پایه (بند پ-۷-۵)"
            self.add(sec, f"{grp}_res", f"نتیجه {fa}", S.verdict(ok), "", rule, kind="verdict")
            if Lcf is not None and smax is not None:
                p = S.probability_of_compliance(Lcf, smax, self.u["distance"], "max")
                self.add(sec, f"{grp}_pc", "احتمال انطباق", f"{p * 100:.0f}%", "", "JCGM 106", required=False,
                         kind="text", note="پیش از استفاده رسمی توسط مدیر کیفیت تأیید شود")
                self.add(sec, f"{grp}_pfa", "احتمال رد یا پذیرش اشتباه", f"{min(p, 1 - p) * 100:.1f}%", "", "JCGM 106",
                         required=False, kind="text", note="پیش از استفاده رسمی توسط مدیر کیفیت تأیید شود")
            # کنترل‌های ویژه آزمون نوع I
            if forces.get("نهایی") is not None and forces.get("اولیه") is not None \
                    and forces["نهایی"] > forces["اولیه"] * 1.02:
                self.issue("warning", sec, "طبق بند الف-۱-۴-۱-۲-۳ میانگین نیروی کنترل در آزمون داغ نباید از آزمون پایه بیشتر باشد "
                                           f"({forces['نهایی']:.1f} > {forces['اولیه']:.1f} N)")
            if sf and ff:
                prev = [x for x in self.files[ff]["stops"] if x["t_end"] < sf["t_start"]]
                if prev:
                    gap = sf["t_start"] - max(x["t_end"] for x in prev)
                    if gap > 60:
                        self.issue("warning", sec, f"آزمون داغ {gap:.0f} ثانیه پس از توقف قبلی انجام شده؛ "
                                                   "استاندارد: حداکثر یک دقیقه پس از چرخه گرم‌کردن")
                later = [x for x in self.files[ff]["stops"] if x["t_start"] > sf["t_start"] and x["valid"]
                         and x["brake"] == side]
                if later:
                    self.issue("warning", sec, f"توقف انتخاب‌شده برای آزمون داغ، آخرین توقف {fa} در فایل نیست "
                                               f"({len(later)} توقف معتبر بعد از آن وجود دارد)")

    def cross_checks(self):
        used = {}
        for slot, a in (self.case.get("assign") or {}).items():
            if not a:
                continue
            grp = SLOT_BY_KEY[slot][1] if slot in SLOT_BY_KEY else ""
            if self.na(grp) or (slot == "t0_comb" and self.na("comb")):
                continue                     # آزمون «انجام نشده» — تکراری بودن توقفش مهم نیست
            k = (a["file"], a["stop"])
            used.setdefault(k, []).append(slot)
        for (fn, sid), slots in used.items():
            real = [s for s in slots if not s.endswith("_init")]
            inits = [s for s in slots if s.endswith("_init")]
            if len(real) > 1:
                self.issue("warning", "نگاشت توقف‌ها",
                           f"توقف {fn} #{sid} در چند جایگاه استفاده شده: " + "، ".join(SLOT_BY_KEY[s][2] for s in real))
            if inits and real and not all(r.startswith("t0_") for r in real):
                self.issue("warning", "نگاشت توقف‌ها", f"توقف {fn} #{sid} هم برای پایه اتلاف و هم جای دیگر استفاده شده")
        from .calib import cert_status
        for side, fa in (("front", "جلو"), ("rear", "عقب")):
            if self.st.get(f"cal_{side}_gain"):
                cs = cert_status(self.st.get(f"cal_{side}_cert"))
                if cs is None:
                    self.issue("warning", "کالیبراسیون لودسل", f"برای لودسل {fa} گواهی کالیبراسیون انتخاب نشده (تنظیمات)")
                elif cs["expired"]:
                    self.issue("error", "کالیبراسیون لودسل",
                               f"گواهی لودسل {fa} ({cs['cert_no']}) از {cs['expires']} منقضی شده است")
                elif cs["days_left"] < 30:
                    self.issue("warning", "کالیبراسیون لودسل",
                               f"گواهی لودسل {fa} ({cs['cert_no']}) {cs['days_left']} روز دیگر منقضی می‌شود")
        missing = [f for f in self.fields if f["status"] == "missing"]
        if missing:
            self.issue("error", "فیلدهای پرتال", f"{len(missing)} فیلد اجباری هنوز مقدار ندارد")
        nforce = [f for f in self.fields if f["key"].endswith("_N") and f["status"] == "missing"]
        if nforce:
            if not (self.st.get("cal_front_gain") and self.st.get("cal_rear_gain")):
                self.issue("error", "نیروی قسمت کنترل",
                           "لودسل‌ها کالیبره نشده‌اند — مدیر باید در «تنظیمات» ضریب کالیبراسیون را ثبت کند "
                           "(نیرو دستی وارد نمی‌شود)")
            else:
                self.issue("error", "نیروی قسمت کنترل",
                           f"نیروی {len(nforce)} بخش خالی است (توقفی انتخاب نشده یا لودسل آن ترمز نیرویی ثبت نکرده): "
                           + "، ".join(f["label"] for f in nforce[:4]))


GENERAL_FIELDS = [
    # نسخه ۴: مشخصات موتورسیکلت و درخواست در خود پرتال ثبت است؛ فقط شرایط محیطی روز آزمون پرسیده می‌شود
    ("ambient_temp", "دمای محیط (درجه سانتی‌گراد)", True),
    ("humidity", "درصد رطوبت", True),
    ("pressure_kpa", "فشار محیط (هکتوپاسکال)", True),
    ("wind", "سرعت باد (متر بر ثانیه)", True),
]


def build(case, files, settings):
    b = Builder(case, files, settings).build()
    errors = [i for i in b.issues if i["level"] == "error"]
    return {"fields": b.fields, "issues": b.issues, "ready": not errors,
            "counts": {"fields": len(b.fields),
                       "filled": sum(1 for f in b.fields if f["status"] == "ok"),
                       "missing": sum(1 for f in b.fields if f["status"] == "missing"),
                       "errors": len(errors),
                       "warnings": sum(1 for i in b.issues if i["level"] == "warning")}}
