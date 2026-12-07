"""خروجی‌ها: اکسل (برای بایگانی/ممیزی)، JSON (برای اتصال بعدی به پرتال)، HTML قابل چاپ."""
import html
import io
import json

from . import VERSION
from .slots import SLOT_BY_KEY, BRAKE_FA


def payload(case, files, settings, res):
    return {
        "software": f"brake_app {VERSION}",
        "standard": "ISIRI 13263 (93/14/EEC)",
        "bike": case["bike"],
        "approved": case.get("locked"),
        "approval_valid": res.get("approval_valid"),
        "fingerprint": res.get("fingerprint"),
        "portal_fields": [{k: f[k] for k in ("section", "key", "label", "value", "unit", "source")}
                          for f in res["fields"]],
        "issues": res["issues"],
        "assignments": case.get("assign"),
        "sources": {n: {"sha256": f["meta"].get("sha256"), "samples": f["meta"].get("samples"),
                        "type": f["meta"].get("source_type")} for n, f in files.items()},
        "settings": {k: settings.get(k) for k in ("vp", "category", "combined_mode", "front_channel",
                                                  "rear_channel", "cal_front_gain", "cal_front_offset",
                                                  "cal_rear_gain", "cal_rear_offset",
                                                  "cal_front_cert", "cal_rear_cert", "l_start",
                                                  "force_zero", "rest_front_N", "rest_rear_N")},
    }


def to_json(case, files, settings, res):
    return json.dumps(payload(case, files, settings, res), ensure_ascii=False, indent=2).encode("utf-8")


def to_xlsx(case, files, settings, res, audit_rows):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment

    wb = Workbook()
    head = Font(bold=True, color="FFFFFF")
    fill = PatternFill("solid", fgColor="1F4E78")
    bad = PatternFill("solid", fgColor="F8D7DA")

    def sheet(title, cols, rows, first=False):
        ws = wb.active if first else wb.create_sheet()
        ws.title = title
        ws.sheet_view.rightToLeft = True
        ws.append(cols)
        for c in ws[1]:
            c.font, c.fill = head, fill
        for r in rows:
            ws.append(r)
        for col in ws.columns:
            w = max(len(str(c.value)) if c.value is not None else 0 for c in col)
            ws.column_dimensions[col[0].column_letter].width = min(max(w + 2, 10), 70)
        ws.freeze_panes = "A2"
        return ws

    ws = sheet("فرم پرتال", ["بخش", "عنوان فیلد در پرتال", "مقدار", "واحد", "منبع / فرمول", "وضعیت"],
               [[f["section"], f["label"], f["value"], f["unit"], f["source"],
                 {"ok": "", "missing": "خالی — اجباری", "empty": "خالی"}[f["status"]]] for f in res["fields"]],
               first=True)
    for row in ws.iter_rows(min_row=2):
        if row[5].value == "خالی — اجباری":
            for c in row:
                c.fill = bad

    rows = []
    for fn, f in files.items():
        for s in f["stops"]:
            rows.append([fn, f["tags"]["label"], s["id"], BRAKE_FA.get(s["brake"], s["brake"]), s["t_start"],
                         s["V"], s["L"], s["Lc"], s["amfdd"], s["amax"], s["force_front_N"], s["force_rear_N"],
                         "معتبر" if s["valid"] else "نامعتبر", "؛ ".join(s["issues"] + s["warnings"])])
    sheet("توقف‌های کشف‌شده", ["فایل", "نوع آزمون (از نام فایل)", "شماره", "ترمز", "زمان شروع (s)", "V", "L", "Lc",
                               "amfdd", "amax", "نیروی جلو (N)", "نیروی عقب (N)", "وضعیت", "توضیح"], rows)

    rows = [[k, SLOT_BY_KEY[k][2], (v or {}).get("file"), (v or {}).get("stop"),
             "خودکار (قاعده ثابت)" if (v or {}).get("auto") else (f"دستی — دلیل: {(v or {}).get('reason') or '—'}" if v else "—")] for k, v in case.get("assign", {}).items()]
    sheet("نگاشت توقف‌ها", ["کلید", "جایگاه", "فایل", "توقف", "انتخاب"], rows)
    sheet("کنترل‌ها", ["سطح", "محل", "شرح"],
          [[{"error": "خطا", "warning": "هشدار"}.get(i["level"], "اطلاع"), i["where"], i["text"]] for i in res["issues"]])
    appr = case.get("locked") or {}
    rows = [["نرم‌افزار", f"brake_app {VERSION}"], ["اثرانگشت داده", res.get("fingerprint")],
            ["ثبت نهایی توسط", appr.get("by")], ["زمان ثبت نهایی", appr.get("at")],
            ["ثبت نهایی معتبر است؟", "بله" if res.get("approval_valid") else "خیر"]]
    rows += [[f"گزارش پرتال · {r.get('at')}", f"{r.get('order') or r.get('url') or ''} — پرشده {r.get('filled')} · مغایرت {len(r.get('discrepancies') or [])}"] for r in case.get("portal_reports", [])]
    rows += [[f"SHA-256 · {n}", f["meta"].get("sha256")] for n, f in files.items()]
    rows += [[f"تنظیم · {k}", str(v)] for k, v in payload(case, files, settings, res)["settings"].items()]
    rows += [[a["at"], f"{a.get('user') or ''} — {a['action']}"] for a in audit_rows]
    sheet("ردپای داده", ["مورد", "مقدار"], rows)
    for w in wb.worksheets:
        for row in w.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(horizontal="right", vertical="top", wrap_text=False)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def to_html(case, files, settings, res):
    e = html.escape
    out = [f"""<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8">
<title>نتایج آزمون ترمز — {e(case['bike'])}</title>
<style>body{{font-family:Tahoma,Vazirmatn,sans-serif;margin:24px;color:#111}}h1{{font-size:18px}}
h2{{font-size:14px;background:#1f4e78;color:#fff;padding:6px 10px;margin:18px 0 0}}
table{{border-collapse:collapse;width:100%;font-size:12px}}td{{border:1px solid #bbb;padding:4px 8px}}
td.v{{font-weight:bold;direction:ltr;text-align:left;width:120px}}td.s{{color:#666;font-size:11px}}
.miss td{{background:#fde2e2}}.meta{{font-size:11px;color:#444}}</style></head><body>
<h1>فیلدهای فرم پرتال — آزمون ترمز ISIRI 13263 — {e(case['bike'])}</h1>
<div class="meta">ثبت نهایی: {e(str((case.get('locked') or {}).get('by') or '—'))} ·
{e(str((case.get('locked') or {}).get('at') or ''))} · اثرانگشت: {e(res.get('fingerprint', '')[:16])}…</div>"""]
    cur = None
    for f in res["fields"]:
        if f["section"] != cur:
            if cur is not None:
                out.append("</table>")
            cur = f["section"]
            out.append(f"<h2>{e(cur)}</h2><table>")
        cls = ' class="miss"' if f["status"] == "missing" else ""
        val = "" if f["value"] is None else f"{f['value']} {f['unit']}".strip()
        out.append(f"<tr{cls}><td>{e(f['label'])}</td><td class='v'>{e(val)}</td><td class='s'>{e(f['source'] or '')}</td></tr>")
    out.append("</table></body></html>")
    return "".join(out).encode("utf-8")
