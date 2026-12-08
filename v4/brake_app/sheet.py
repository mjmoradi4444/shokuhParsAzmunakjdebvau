"""
برگه چاپی کنار پیست — هر چیزی که دیتالاگر ثبت نمی‌کند و کارشناس باید کنار پیست بنویسد.
همان فیلدهای «اطلاعات روز آزمون» سامانه، به همان ترتیب، تا وارد کردنش در دفتر یک‌به‌یک باشد.
اگر پرونده موتور وجود داشته باشد، مقادیر ثبت‌شده (مثل حداکثر سرعت) از پیش چاپ می‌شوند.
"""
import datetime as _dt
from html import escape

CATS = [("moped_2w", "L1 گازی دوچرخ"), ("moped_3w", "L2 گازی سه‌چرخ"), ("motorcycle_2w", "L3 موتورسیکلت دوچرخ"),
        ("sidecar", "L4 با سایدکار"), ("motorcycle_3w", "L5 سه‌چرخ")]
SIDE = {"f": "جلو", "r": "عقب"}


def _jalali(d):
    gy, gm, gd = d.year, d.month, d.day
    g_d_m = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy + 1 if gm > 2 else gy
    days = 355666 + (365 * gy) + ((gy2 + 3) // 4) - ((gy2 + 99) // 100) + ((gy2 + 399) // 400) + gd + g_d_m[gm - 1]
    jy = -1595 + (33 * (days // 12053))
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    jm = 1 + days // 31 if days < 186 else 7 + (days - 186) // 30
    jd = 1 + (days % 31 if days < 186 else (days - 186) % 30)
    return f"{jy}/{jm:02d}/{jd:02d}"


def sheet_html(bike="", manual=None):
    m = manual or {}

    def v(k):
        x = m.get(k)
        return "" if x in (None, "") else escape(str(x))

    def box(k, label, unit="", wide=False, hint=""):
        return (f'<div class="fld{" w" if wide else ""}"><label>{label}</label>'
                f'<div class="box"><span class="val">{v(k)}</span><span class="u">{unit}</span></div>'
                + (f'<div class="h">{hint}</div>' if hint else "") + "</div>")

    def chk(k, opts, label, wide=False):
        cur = m.get(k)
        items = "".join(f'<span class="ck{" on" if cur == o else ""}"><i></i>{t}</span>' for o, t in opts)
        return f'<div class="fld{" w" if wide else ""}"><label>{label}</label><div class="cks">{items}</div></div>'

    def gear(k):
        cur = m.get(k) or ""
        num = cur if cur not in ("", "CVT", "-") else ""
        return (f'<div class="fld"><label>دنده</label><div class="cks">'
                f'<span class="ck{" on" if cur == "CVT" else ""}"><i></i>CVT</span>'
                f'<span class="ck{" on" if cur == "-" else ""}"><i></i>برقی</span>'
                f'<span class="ck num">دنده <b class="blank">{escape(num)}</b></span></div>'
                f'<div class="h">دنده‌ای: سبک‌ترین (آخرین) دنده</div></div>')

    drum = {s: m.get(f"brake_{n}_type") == "کاسه‌ای" for s, n in (("f", "front"), ("r", "rear"))}

    wet = ""
    for load, lfa in (("u", "بدون بار"), ("l", "تحت بار")):
        for s in ("f", "r"):
            g = f"wet_{load}_{s}"
            head = f"ترمز خیس · {lfa} · ترمز {SIDE[s]}"
            if drum[s]:
                wet += f'<section class="sec na"><h3>{head}</h3><p>ترمز {SIDE[s]} کاسه‌ای است — آزمون خیس ندارد.</p></section>'
                continue
            wet += (f'<section class="sec"><h3>{head}<span class="skip"><i></i>انجام نشد / کاسه‌ای</span></h3><div class="grid">'
                    + box(f"{g}_dry_temp", "دمای ترمز پیش از آزمون خشک", "°C")
                    + box(f"{g}_wet_temp", "دمای ترمز پیش از آزمون خیس", "°C")
                    + box(f"{g}_km", "کیلومترشمار", "km")
                    + gear(f"{g}_gear") + "</div>"
                    + f'<div class="files">نام فایل‌ها: <bdi dir="ltr" class="fn">khoshk {"babar" if load == "l" else "bibar"} '
                      f'{"glo" if s == "f" else "aghab"}</bdi> و <bdi dir="ltr" class="fn">khis {"babar" if load == "l" else "bibar"} '
                      f'{"glo" if s == "f" else "aghab"}</bdi> (جلو و عقب در یک فایل هم درست است: '
                      f'<bdi dir="ltr" class="fn">khoshk {"babar" if load == "l" else "bibar"} glo aghab</bdi>)</div></section>')

    fade = ""
    for s in ("f", "r"):
        g = f"fade_{s}"
        cyc = "".join(f'<span class="cyc"><i></i>{n}</span>' for n in range(1, 11))
        fade += (f'<section class="sec"><h3>اتلاف حرارت · ترمز {SIDE[s]}<span class="skip"><i></i>انجام نشد</span></h3><div class="grid">'
                 + box(f"{g}_init_temp", "دمای ترمز — آزمون پایه اولیه", "°C")
                 + box(f"{g}_final_temp", "دمای ترمز — آزمون داغ (نهایی)", "°C")
                 + box(f"{g}_km", "کیلومترشمار", "km")
                 + box(f"{g}_init_note", "ملاحظات آزمون پایه اولیه", "")
                 + box(f"{g}_final_note", "ملاحظات آزمون داغ", "", wide=True) + "</div>"
                 + f'<div class="cycles"><span>چرخه‌های گرم‌کردن (هر کدام انجام شد تیک بزنید):</span>{cyc}'
                   f'<span class="cyc fin"><i></i>۱۱ داغ</span></div>'
                 + f'<div class="files">نام فایل: <bdi dir="ltr" class="fn">etlaf aghab glo</bdi> (یا <bdi dir="ltr" class="fn">etlaf {"glo" if s == "f" else "aghab"}</bdi>)'
                   f' · پایه اولیه جدا: <bdi dir="ltr" class="fn">paye etlaf</bdi></div></section>')

    title = f'<bdi dir="ltr">{escape(bike)}</bdi>' if bike else '<span class="blank wide"></span>'
    return f"""<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>برگه کنار پیست{(" — " + escape(bike)) if bike else ""}</title>
<style>
@font-face{{font-family:Vazirmatn;src:url(/static/fonts/Vazirmatn-Regular.woff2) format("woff2");font-weight:400}}
@font-face{{font-family:Vazirmatn;src:url(/static/fonts/Vazirmatn-Bold.woff2) format("woff2");font-weight:700}}
@page{{size:A4;margin:10mm}}
*{{box-sizing:border-box}}
body{{font-family:Vazirmatn,Tahoma,sans-serif;color:#111827;margin:0;background:#eef2f7;font-size:11.5px;line-height:1.5}}
.page{{width:210mm;min-height:297mm;margin:12px auto;background:#fff;padding:10mm;box-shadow:0 2px 12px #0002}}
.bar{{display:flex;gap:8px;justify-content:center;padding:12px;position:sticky;top:0;background:#eef2f7;z-index:2}}
.bar button{{font:inherit;font-weight:700;font-size:14px;border:0;border-radius:10px;padding:10px 22px;background:#2563eb;color:#fff;cursor:pointer}}
.bar button.g{{background:#fff;color:#111827;border:1px solid #d5deea}}
header{{display:flex;align-items:flex-start;gap:12px;border-bottom:2px solid #111827;padding-bottom:6px;margin-bottom:8px}}
header h1{{font-size:17px;margin:0}} header .sub{{color:#4b5563;font-size:11px}}
header .meta{{margin-inline-start:auto;display:grid;grid-template-columns:auto auto;gap:2px 8px;font-size:11.5px}}
.blank{{display:inline-block;min-width:34mm;border-bottom:1px solid #6b7280;height:1.3em;vertical-align:bottom;text-align:center}}
.blank.wide{{min-width:70mm}}
.sec{{border:1px solid #cfd8e3;border-radius:6px;margin:0 0 6px;padding:5px 8px 6px;break-inside:avoid}}
.sec h3{{font-size:12.5px;margin:0 0 4px;display:flex;align-items:center;gap:8px}}
.sec h3 .no{{display:inline-grid;place-items:center;width:18px;height:18px;border-radius:5px;background:#111827;color:#fff;font-size:11px}}
.sec.na{{background:#f3f4f6;color:#6b7280}} .sec.na p{{margin:0}}
.skip{{margin-inline-start:auto;font-weight:400;font-size:10.5px;color:#4b5563;display:inline-flex;align-items:center;gap:4px}}
.grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:4px 8px}}
.fld label{{display:block;font-size:10.5px;color:#374151;font-weight:700;margin-bottom:1px}}
.fld.w{{grid-column:span 2}} .fld.full{{grid-column:1/-1}}
.box{{border:1px solid #9ca3af;border-radius:4px;height:8.5mm;display:flex;align-items:center;padding:0 6px}}
.box .val{{font-weight:700;font-size:13px}} .box .u{{margin-inline-start:auto;color:#6b7280;font-size:10px;direction:ltr}}
.h{{font-size:9.5px;color:#6b7280;margin-top:1px}}
.cks{{display:flex;flex-wrap:wrap;gap:3px 10px;min-height:8.5mm;align-items:center}}
.ck,.skip,.cyc{{display:inline-flex;align-items:center;gap:4px;white-space:nowrap}}
i{{display:inline-block;width:11px;height:11px;border:1.3px solid #374151;border-radius:2px;flex:none}}
.ck.on i{{background:#111827;box-shadow:inset 0 0 0 2px #fff}}
.ck .blank{{min-width:9mm}} .cks{{column-gap:7px}}
.files{{font-size:10px;color:#4b5563;margin-top:3px}} .files .fn{{font-family:Consolas,monospace;color:#111827;font-weight:700}}
.cycles{{display:flex;flex-wrap:wrap;gap:4px 9px;align-items:center;font-size:10.5px;margin-top:4px}}
.cyc.fin{{font-weight:700}}
.legend{{font-size:10px;color:#374151;border-top:1px dashed #9ca3af;padding-top:5px;margin-top:6px}}
.legend b{{font-family:Consolas,monospace}}
.sign{{display:flex;gap:20px;margin-top:10px;font-size:11px}}
.sign div{{flex:1;border-top:1px solid #6b7280;padding-top:3px;text-align:center;color:#4b5563}}
.pb{{break-before:page}}
@media print{{body{{background:#fff}} .bar{{display:none}} .page{{margin:0;box-shadow:none;width:auto;min-height:0;padding:0}}}}
@media screen and (max-width:820px){{.page{{width:auto;margin:0;padding:12px;min-height:0}} .grid{{grid-template-columns:1fr 1fr}} header{{flex-wrap:wrap}}}}
</style></head><body>
<div class="bar"><button onclick="print()">چاپ برگه</button><button class="g" onclick="history.length>1?history.back():close()">بازگشت</button></div>
<div class="page">
<header><div><h1>برگه ثبت کنار پیست — آزمون ترمز</h1>
  <div class="sub">شکوه پارس آزمون · ISIRI 13263 · فقط <b>یک عدد</b> در هر خانه بنویسید، نه بازه · ساعت هر ترمزگیری را کنار آن بنویسید</div></div>
  <div class="meta"><span>موتورسیکلت:</span><b>{title}</b>
  <span>تاریخ:</span><span class="blank"></span>
  <span>کارشناس:</span><span class="blank"></span>
  <span>محل آزمون:</span><span>{('<b>' + v("remote_site") + '</b>') if v("remote_site") else '<span class="ck"><i></i>پیست شکوهیه</span> &nbsp; <span class="ck"><i></i>دیگر:</span> <span class="blank"></span>'}</span></div></header>

<section class="sec"><h3><span class="no">۱</span>مشخصات موتورسیکلت (یک‌بار برای هر موتور)</h3><div class="grid">
  {box("vmax", "حداکثر سرعت موتور", "km/h")}
  {chk("brake_front_type", [("دیسکی", "دیسکی"), ("کاسه‌ای", "کاسه‌ای")], "نوع ترمز جلو")}
  {chk("brake_rear_type", [("دیسکی", "دیسکی"), ("کاسه‌ای", "کاسه‌ای")], "نوع ترمز عقب")}
  <div class="fld"><label>سرعت آزمون Vp</label><div class="box"><span class="val"></span><span class="u">km/h</span></div>
    <div class="h">حداکثر زیر ۴۵: نود درصد آن · بقیه: هشتاد درصد، نهایتاً ۶۰</div></div>
  {chk("category", CATS, "دسته موتور", wide=True).replace('class="fld w"', 'class="fld full"')}
</div></section>

<section class="sec"><h3><span class="no">۲</span>شرایط محیطی امروز<span class="skip">مجاز: دما ۴ تا ۴۵ °C · باد حداکثر ۵ m/s</span></h3><div class="grid">
  {box("ambient_temp", "دمای محیط", "°C")}{box("humidity", "رطوبت", "%")}
  {box("pressure_kpa", "فشار محیط", "Pa", hint="به پاسکال، مثلاً 84600")}{box("wind", "سرعت باد", "m/s")}
</div></section>

<section class="sec"><h3><span class="no">۳</span>آزمون نوع 0 — ترمز سرد، تحت بار<span class="skip">دمای اولیه حداکثر ۵۵ °C</span></h3><div class="grid">
  {box("t0_temp_front", "دمای ترمز جلو", "°C")}{box("t0_temp_rear", "دمای ترمز عقب", "°C")}
  <div class="fld w"><label>ترمزگیری همزمان</label><div class="cks"><span class="ck"><i></i>انجام شد</span><span class="ck"><i></i>انجام نشد</span></div></div>
</div><div class="files">نام فایل: <bdi dir="ltr" class="fn">babar aghab glo</bdi> (یا جدا: <bdi dir="ltr" class="fn">babar glo</bdi> و <bdi dir="ltr" class="fn">babar aghab</bdi>) · همزمان: <bdi dir="ltr" class="fn">tarkibi</bdi></div></section>

<section class="sec"><h3><span class="no">۴</span>ترمز خیس — آب در کاسه ترمز</h3><div class="grid">
  {chk("water_front", [("بله", "بله"), ("خیر", "خیر"), ("-", "-")], "آب در کاسه ترمز جلو؟", wide=True)}
  {chk("water_rear", [("بله", "بله"), ("خیر", "خیر"), ("-", "-")], "آب در کاسه ترمز عقب؟", wide=True)}
</div></section>
{wet}
{fade}
<div class="legend">واژه‌های نام فایل RUN: <b>khoshk</b> خشک · <b>khis</b> خیس · <b>babar</b> تحت بار · <b>bibar</b> بدون بار ·
  <b>glo</b> جلو · <b>aghab</b> عقب · <b>tarkibi</b> همزمان · <b>paye</b> پایه · <b>etlaf</b> اتلاف حرارت.
  سامانه نوع هر آزمون را از نام فایل تشخیص می‌دهد؛ اگر آزمونی تکرار شد، در ملاحظات بنویسید.</div>
<div class="sign"><div>امضای کارشناس آزمون</div><div>ثبت در سامانه توسط / تاریخ</div></div>
</div></body></html>"""
