"""
سرور محلی سامانه (فقط روی 127.0.0.1). اجرا:  python -m brake_app
"""
import json
import mimetypes
import re
import sys
import threading
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import VERSION, store, export, portal, calib, portal_map
from .rt_run import read_run
from .slots import SLOTS, GROUPS, BRAKE_FA
from .standard import CATEGORIES

STATIC = Path(__file__).resolve().parent / "static"
PORT = 8765
PORTAL_ORIGINS = ("https://parsazmoon.com", "https://www.parsazmoon.com")
_write_lock = threading.Lock()


def _clean(o):
    """NaN/inf در JSON مجاز نیست — تبدیل به null."""
    if isinstance(o, float) and (o != o or o in (float("inf"), float("-inf"))):
        return None
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    return o


def case_payload(bike):
    case, files, s, res = store.evaluate(bike)
    slots = []
    for key, grp, label, brake, cond in SLOTS:
        slots.append({"key": key, "group": grp, "label": label, "brake": brake, "cond": cond,
                      "assign": case["assign"].get(key)})
    return {"version": VERSION, "bike": bike, "case": case, "settings": s,
            "files": files, "result": res, "slots": slots, "groups": GROUPS,
            "brake_fa": BRAKE_FA, "general_fields": portal.GENERAL_FIELDS,
            "categories": {k: v["label"] for k, v in CATEGORIES.items()},
            "audit": store.read_audit(bike)[-60:]}


class Handler(BaseHTTPRequestHandler):
    server_version = "brake_app/" + VERSION

    def log_message(self, fmt, *args):
        pass

    # ------------------------------------------------------------ پاسخ‌ها
    def send_json(self, data, status=200):
        body = json.dumps(_clean(data), ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self._cors()
        self.end_headers()
        self.wfile.write(body)

    def _cors(self):
        # فقط صفحه پرتال اجازه دارد داده آماده ثبت را از این سامانه محلی بخواند (دکمه «پرکردن فرم پرتال»)
        origin = self.headers.get("Origin") or ""
        if origin in PORTAL_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Private-Network", "true")

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.send_header("Access-Control-Allow-Methods", "GET")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def send_bytes(self, data, ctype, filename=None):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        if filename:
            q = urllib.parse.quote(filename)
            self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{q}")
        self.end_headers()
        self.wfile.write(data)

    def body_json(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n).decode("utf-8") or "{}") if n else {}

    # ------------------------------------------------------------ GET
    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        try:
            if u.path in ("/", "/index.html"):
                return self.send_bytes((STATIC / "index.html").read_bytes(), "text/html; charset=utf-8")
            if u.path.startswith("/static/"):
                p = (STATIC / u.path[len("/static/"):]).resolve()
                if STATIC in p.parents and p.is_file():
                    ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
                    if ctype.startswith("text/") or p.suffix == ".js":
                        ctype += "; charset=utf-8"
                    return self.send_bytes(p.read_bytes(), ctype)
                return self.send_error(404)
            if u.path == "/api/bikes":
                return self.send_json({"bikes": store.list_bikes(), "settings": store.load_settings(),
                                       "tests_dir": str(store.tests_dir()), "version": VERSION})
            if u.path == "/api/portal_cases":
                out = []
                for b in store.list_bikes():
                    if b.get("updated"):
                        out.append({"name": b["name"], "approved": b["approved"], "updated": b["updated"]})
                out.sort(key=lambda x: x["updated"] or "", reverse=True)
                return self.send_json({"cases": out, "version": VERSION})
            if u.path == "/api/portal_fill":
                case, files, s, res = store.evaluate(q["bike"])
                values, unmapped = portal_map.portal_values(res["fields"])
                errors = [i for i in res["issues"] if i["level"] == "error"]
                store.audit(q["bike"], "دریافت داده برای پرکردن فرم پرتال",
                            {"fields": len(values), "approved": res.get("approval_valid")}, s.get("operator", ""))
                return self.send_json({"bike": q["bike"], "approval_valid": res.get("approval_valid"),
                                       "approved": res.get("approved"), "errors": len(errors),
                                       "values": values, "unmapped": unmapped, "version": VERSION})
            if u.path == "/api/case":
                return self.send_json(case_payload(q["bike"]))
            if u.path == "/api/chart":
                s = store.load_settings()
                p = store.tests_dir(s) / q["bike"] / q["file"]
                f = store.analyse_file(p, s, with_chart=True)
                return self.send_json({"chart": f["chart"], "stops": f["stops"], "anomalies": f["anomalies"],
                                       "meta": f["meta"], "error": f["error"]})
            if u.path == "/api/settings":
                s = store.load_settings()
                runs = []
                for b in store.list_bikes():
                    d = store.tests_dir(s) / b["name"]
                    runs += [f"{b['name']}/{f.name}" for f in sorted(d.iterdir()) if f.suffix.lower() == ".run"]
                return self.send_json({"settings": s,
                                       "categories": {k: v["label"] for k, v in CATEGORIES.items()},
                                       "certs": {k: calib.cert_status(k) for k in calib.CERTS},
                                       "run_files": runs})
            if u.path == "/api/export":
                bike, fmt = q["bike"], q.get("fmt", "xlsx")
                case, files, s, res = store.evaluate(bike)
                store.audit(bike, f"دریافت خروجی {fmt}", None, s.get("operator", ""))
                tag = "تأییدشده" if res.get("approval_valid") else "پیش‌نویس"
                if fmt == "json":
                    return self.send_bytes(export.to_json(case, files, s, res), "application/json; charset=utf-8",
                                           f"{bike} - فیلدهای پرتال ({tag}).json")
                if fmt == "html":
                    return self.send_bytes(export.to_html(case, files, s, res), "text/html; charset=utf-8")
                try:
                    data = export.to_xlsx(case, files, s, res, store.read_audit(bike))
                except ImportError:
                    return self.send_json({"error": "کتابخانه openpyxl نصب نیست: py -3 -m pip install openpyxl"}, 500)
                return self.send_bytes(data, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                       f"{bike} - نتایج آزمون ترمز ({tag}).xlsx")
            return self.send_error(404)
        except KeyError as e:
            return self.send_json({"error": f"پارامتر لازم ارسال نشده: {e}"}, 400)
        except FileNotFoundError as e:
            return self.send_json({"error": f"پیدا نشد: {e}"}, 404)
        except Exception as e:
            return self.send_json({"error": f"{type(e).__name__}: {e}"}, 500)

    # ------------------------------------------------------------ POST
    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        try:
            if u.path == "/api/upload":
                return self.upload(q)
            data = self.body_json()
            with _write_lock:
                if u.path == "/api/calibrate":
                    s = store.load_settings()
                    bike, fname = data["run"].split("/", 1)
                    side = data["side"]
                    rec = read_run(store.tests_dir(s) / bike / fname, s["front_channel"], s["rear_channel"])
                    readings = [float(x) for x in data.get("readings", [])]
                    if not readings:
                        raise ValueError("اعداد نیرو را وارد کنید")
                    res = calib.calibrate_from_run(rec, side, readings, data.get("unit") or "kgf")
                    if data.get("save"):
                        s = store.save_settings({f"cal_{side}_gain": res["gain"], f"cal_{side}_offset": res["offset"]})
                        store.audit(bike, "ثبت ضریب کالیبراسیون لودسل از فایل RUN",
                                    {"side": side, "file": fname, **res}, s.get("operator", ""))
                    return self.send_json({"calibration": res, "saved": bool(data.get("save"))})
                if u.path == "/api/settings":
                    s = store.save_settings(data)
                    return self.send_json({"settings": s})
                bike = data["bike"]
                user = store.load_settings().get("operator", "")
                case = store.load_case(bike)
                if u.path == "/api/assign":
                    slot = data["slot"]
                    val = {"file": data["file"], "stop": int(data["stop"]), "auto": False} if data.get("file") else None
                    old = case["assign"].get(slot)
                    case["assign"][slot] = val
                    store.save_case(case)
                    store.audit(bike, "تغییر نگاشت توقف", {"slot": slot, "from": old, "to": val}, user)
                elif u.path == "/api/manual":
                    changes = data.get("values", {})
                    for k, v in changes.items():
                        case["manual"][k] = v
                    store.save_case(case)
                    store.audit(bike, "ویرایش ورودی دستی", changes, user)
                elif u.path == "/api/force":
                    fm = case.setdefault("force_manual", {}).setdefault(data["slot"], {})
                    fm[data["side"]] = data.get("value")
                    store.save_case(case)
                    store.audit(bike, "ورود دستی نیروی کنترل", data, user)
                elif u.path == "/api/na":
                    case.setdefault("na", {})[data["group"]] = bool(data["value"])
                    store.save_case(case)
                    store.audit(bike, "کاربرد ندارد" if data["value"] else "لغو «کاربرد ندارد»", data["group"], user)
                elif u.path == "/api/reset_auto":
                    case["assign"] = {}
                    store.save_case(case)
                    store.audit(bike, "بازنشانی نگاشت به پیشنهاد خودکار", None, user)
                elif u.path == "/api/approve":
                    name = (data.get("name") or "").strip()
                    if not name:
                        return self.send_json({"error": "نام مدیر فنی را وارد کنید"}, 400)
                    _, files, s, res = store.evaluate(bike)
                    if not res["ready"]:
                        return self.send_json({"error": "تا وقتی خطای باز وجود دارد تأیید ممکن نیست"}, 400)
                    case = store.load_case(bike)
                    case["approved"] = {"by": name, "at": store.now(), "fingerprint": res["fingerprint"],
                                        "version": VERSION}
                    store.save_case(case)
                    store.audit(bike, "تأیید نهایی مدیر فنی", {"fingerprint": res["fingerprint"]}, name)
                elif u.path == "/api/unapprove":
                    case["approved"] = None
                    store.save_case(case)
                    store.audit(bike, "لغو تأیید", None, user)
                else:
                    return self.send_error(404)
            return self.send_json(case_payload(bike))
        except KeyError as e:
            return self.send_json({"error": f"پارامتر لازم ارسال نشده: {e}"}, 400)
        except Exception as e:
            return self.send_json({"error": f"{type(e).__name__}: {e}"}, 500)

    def upload(self, q):
        bike = q.get("bike", "").strip()
        name = Path(q.get("name", "")).name
        if not bike or re.search(r'[\\/:*?"<>|]', bike) or bike.startswith("."):
            return self.send_json({"error": "نام پوشه موتورسیکلت نامعتبر است"}, 400)
        if not name.lower().endswith((".run", ".csv")):
            return self.send_json({"error": "فقط فایل‌های .RUN یا .CSV دستگاه پذیرفته می‌شود"}, 400)
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > 200 * 1024 * 1024:
            return self.send_json({"error": "حجم فایل نامعتبر است"}, 400)
        d = store.tests_dir() / bike
        d.mkdir(parents=True, exist_ok=True)
        target = d / name
        if target.exists():
            return self.send_json({"error": f"فایلی با نام «{name}» در این پوشه هست؛ نام را عوض کنید"}, 409)
        target.write_bytes(self.rfile.read(n))
        store.audit(bike, "افزودن فایل آزمون", {"file": name, "bytes": n}, store.load_settings().get("operator", ""))
        return self.send_json({"ok": True, "bike": bike, "file": name})


def main(open_browser=True):
    port = PORT
    for arg in sys.argv[1:]:
        if arg.isdigit():
            port = int(arg)
        if arg == "--no-browser":
            open_browser = False
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}"
    print("=" * 64)
    print(f"  سامانه ثبت خودکار نتایج آزمون ترمز — نسخه {VERSION}")
    print(f"  آدرس: {url}")
    print("  برای بستن، این پنجره را ببندید (یا Ctrl+C)")
    print("=" * 64)
    if open_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
