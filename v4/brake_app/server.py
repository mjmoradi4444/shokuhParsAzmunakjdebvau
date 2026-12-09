"""
سرور سامانه. روی همین رایانه همیشه باز است؛ گوشی‌های شبکه محلی فقط اگر مدیر «دسترسی گوشی» را روشن کند و کد درست بدهند.
اجرا:  python -m brake_app
"""
import json
import mimetypes
import os
import re
import secrets
import socket
import sys
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import VERSION, store, export, portal, calib, portal_map
from .rt_run import read_run
from .slots import SLOTS, SLOT_BY_KEY, GROUPS, BRAKE_FA
from .standard import CATEGORIES

mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("text/javascript", ".js")
STATIC = Path(__file__).resolve().parent / "static"
PORT = 8765
PORTAL_ORIGINS = ("https://parsazmoon.com", "https://www.parsazmoon.com")
# فقط برای آزمایش/فیلم آموزشی با فرم نمونه: BRAKE_EXTRA_ORIGINS="http://127.0.0.1:9000"
PORTAL_ORIGINS += tuple(x for x in os.environ.get("BRAKE_EXTRA_ORIGINS", "").split() if x)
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
    return {"version": VERSION, "bike": bike, "case": case, "settings": store.public_settings(s),
            "files": files, "result": res, "slots": slots, "groups": GROUPS,
            "brake_fa": BRAKE_FA, "general_fields": portal.GENERAL_FIELDS,
            "categories": {k: v["label"] for k, v in CATEGORIES.items()},
            "audit": store.read_audit(bike)[-80:]}


def manual_keys(bike):
    case, files, s, res = store.evaluate(bike)
    return {f["key"] for f in res["fields"] if f["source"] == "ورود دستی"}


def entry_stats(case):
    """ورودی‌های دستی: چندتا کنار پیست با گوشی، چندتا پشت رایانه، چندتا از «شرایط امروز»."""
    meta = case.get("manual_meta") or {}
    out = {"mobile": 0, "desktop": 0, "today": 0, "offline": 0, "first": None, "last": None}
    for m in meta.values():
        if m.get("src") == "today":
            out["today"] += 1
        elif m.get("via") == "offline":       # ثبت کنار پیست بدون اینترنت، ارسال بعدی
            out["mobile"] += 1
            out["offline"] += 1
        else:
            out[m.get("via", "desktop")] = out.get(m.get("via", "desktop"), 0) + 1
        at = m.get("at")
        if at:
            out["first"] = min(out["first"] or at, at)
            out["last"] = max(out["last"] or at, at)
    return out


def manager_case_summary(bike):
    case, files, s, res = store.evaluate(bike)
    reports = case.get("portal_reports") or []
    last = reports[-1] if reports else None
    return {"bike": bike, "updated": case.get("updated"), "locked": case.get("locked"),
            "lock_valid": res["lock_valid"], "ready": res["ready"], "counts": res["counts"],
            "integrity": res["integrity"],
            "integrity_errors": [i for i in res["issues"] if i["level"] == "error" and i["where"] == "اصالت فایل‌ها"],
            "overrides": [{"slot": k, "label": SLOT_BY_KEY[k][2], **a} for k, a in case["assign"].items()
                          if a and not a.get("auto")],
            "na": [k for k, v in (case.get("na") or {}).items() if v],
            "unlocks": case.get("unlocks") or [],
            "portal_reports": reports, "last_report": last,
            "entries": entry_stats(case),
            "files": len(files)}


_tokens = set()
_CODE_MTIME = {p: p.stat().st_mtime for p in Path(__file__).resolve().parent.glob("*.py")}


def code_changed():
    """پس از نصب نسخه جدید، تا پنجره سامانه بسته و باز نشود کد قدیمی اجرا می‌شود — به کاربر خبر بده."""
    for p, m in _CODE_MTIME.items():
        try:
            if p.stat().st_mtime != m:
                return True
        except OSError:
            return True
    return any(p not in _CODE_MTIME for p in Path(__file__).resolve().parent.glob("*.py"))
_fails = {}                      # ip → زمان تلاش‌های ناموفق کد ورود (جلوگیری از حدس‌زدن کد از اینترنت)
FAIL_MAX, FAIL_WINDOW = 8, 15 * 60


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
        self.send_header("Access-Control-Allow-Methods", "GET, POST")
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

    # ------------------------------------------------------------ دسترسی
    def proxied(self):
        """درخواست از راه تونل اینترنتی (ngrok و مانند آن) آمده است؟ تونل روی همین رایانه اجرا می‌شود،
        پس آدرسش 127.0.0.1 است؛ ولی همیشه X-Forwarded-For می‌فرستد."""
        h = self.headers
        return bool(h.get("X-Forwarded-For") or h.get("Forwarded") or h.get("X-Forwarded-Host")
                    or h.get("Ngrok-Trace-Id") or "ngrok" in (h.get("Host") or "").lower())

    def is_local(self):
        return self.client_address[0] in ("127.0.0.1", "::1", "::ffff:127.0.0.1") and not self.proxied()

    def client_ip(self):
        if self.proxied():
            return (self.headers.get("X-Forwarded-For") or "?").split(",")[-1].strip()   # آخرین = افزوده تونل (جعل‌ناپذیر)
        return self.client_address[0]

    def too_many_fails(self):
        now = time.time()
        lst = [t for t in _fails.get(self.client_ip(), []) if now - t < FAIL_WINDOW]
        _fails[self.client_ip()] = lst
        return len(lst) >= FAIL_MAX

    def add_fail(self):
        _fails.setdefault(self.client_ip(), []).append(time.time())

    def gate(self, path):
        """True اگر درخواست مجاز است؛ وگرنه پاسخ خطا را خودش می‌فرستد."""
        if self.is_local():
            return True
        if self.proxied() and (path in ("/manager", "/manager.html") or path.startswith("/api/manager/")):
            self.send_json({"error": "صفحه مدیر از راه اینترنت باز نمی‌شود؛ فقط روی رایانه سامانه یا وای‌فای دفتر"}, 403)
            return False
        if self.too_many_fails():
            self.send_json({"error": "کد ورود چند بار اشتباه وارد شد؛ ۱۵ دقیقه دیگر دوباره امتحان کنید"}, 429)
            return False
        if path in ("/", "/index.html", "/m", "/sheet", "/manager", "/manager.html") or path.startswith("/static/") \
                or path in ("/api/access", "/api/hello"):
            if store.load_settings().get("lan_access"):
                return True
        if not store.load_settings().get("lan_access"):
            self.send_json({"error": "دسترسی از گوشی و شبکه خاموش است. مدیر باید در تنظیمات «دسترسی گوشی» را روشن کند."}, 403)
            return False
        if path in ("/api/portal_cases", "/api/portal_fill", "/api/portal_report"):
            self.send_json({"error": "این بخش فقط روی رایانه سامانه در دسترس است"}, 403)
            return False
        if path.startswith("/api/manager/") and path != "/api/manager/status":
            return True            # توکن مدیر جداگانه بررسی می‌شود
        code = self.headers.get("X-Access-Code") or ""
        if store.check_lan_code(code):
            return True
        if code:
            self.add_fail()
        self.send_json({"error": "کد ورود گوشی لازم است", "access": True}, 401)
        return False

    def via(self):
        ua = (self.headers.get("User-Agent") or "").lower()
        return "mobile" if (not self.is_local() or "mobile" in ua or "android" in ua or "iphone" in ua) else "desktop"

    # ------------------------------------------------------------ GET
    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        if not self.gate(u.path):
            return
        try:
            if u.path == "/api/hello":
                return self.send_json({"local": self.is_local(), "version": VERSION, "restart": code_changed(),
                                       "lan_access": bool(store.load_settings().get("lan_access")),
                                       "has_code": bool(store.load_settings().get("lan_code_hash"))})
            if u.path == "/api/test_types":
                return self.send_json({"types": [{"key": t[0], "label": t[1]} for t in store.TEST_TYPES]})
            if u.path == "/api/lan_info":
                pub = (store.load_settings().get("public_url") or "").rstrip("/")
                return self.send_json({"enabled": bool(store.load_settings().get("lan_access")),
                                       "has_code": bool(store.load_settings().get("lan_code_hash")),
                                       "public": pub + "/m" if pub else "", "via_internet": self.proxied(),
                                       "urls": [f"http://{ip}:{self.server.server_address[1]}/m" for ip in lan_ips()]})
            if u.path == "/api/today_weather":
                return self.send_json({"today": store.get_today_weather()})
            if u.path == "/sheet":
                from .sheet import sheet_html
                bike = q.get("bike") or ""
                man = {}
                if bike and self.is_local():          # فقط روی رایانه سامانه، مقادیر ثبت‌شده هم چاپ می‌شود
                    c = store.load_case(bike, create=False)
                    man = (c or {}).get("manual") or {}
                return self.send_bytes(sheet_html(bike, man).encode("utf-8"), "text/html; charset=utf-8")
            if u.path in ("/", "/index.html", "/m"):
                return self.send_bytes((STATIC / "index.html").read_bytes(), "text/html; charset=utf-8")
            if u.path.startswith("/static/"):
                p = (STATIC / u.path[len("/static/"):]).resolve()
                if STATIC in p.parents and p.is_file():
                    ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
                    if ctype.startswith("text/") or p.suffix == ".js":
                        ctype += "; charset=utf-8"
                    return self.send_bytes(p.read_bytes(), ctype)
                return self.send_error(404)
            if u.path in ("/manager", "/manager.html"):
                return self.send_bytes((STATIC / "manager.html").read_bytes(), "text/html; charset=utf-8")
            if u.path.startswith("/api/manager/"):
                return self.manager_get(u.path, q)
            if u.path == "/api/bikes":
                bikes = store.list_bikes()
                for b in bikes:
                    if b.get("updated") and not b.get("status"):
                        try:
                            store.evaluate(b["name"])
                            b["status"] = store.STATUS_CACHE.get(b["name"])
                        except Exception:
                            pass
                return self.send_json({"bikes": bikes, "settings": store.public_settings(),
                                       "tests_dir": str(store.tests_dir()), "version": VERSION})
            if u.path == "/api/portal_cases":
                out = []
                for b in store.list_bikes():
                    if b.get("locked"):
                        out.append({"name": b["name"], "approved": True, "updated": b["updated"]})
                out.sort(key=lambda x: x["updated"] or "", reverse=True)
                return self.send_json({"cases": out, "version": VERSION})
            if u.path == "/api/portal_fill":
                case, files, s, res = store.evaluate(q["bike"])
                if not res["lock_valid"]:
                    return self.send_json({"error": f"پرونده «{q['bike']}» ثبت نهایی نشده یا پس از ثبت تغییر کرده است. "
                                                    "فقط نتیجه ثبت‌نهایی‌شده به پرتال فرستاده می‌شود."}, 409)
                values, unmapped = portal_map.portal_values(res["fields"])
                labels = {}
                by_key = {f["key"]: f["label"] for f in res["fields"]}
                for name in values:
                    for k, names in portal_map.DIRECT.items():
                        if name in names and k in by_key:
                            labels[name] = by_key[k]
                store.audit(q["bike"], "دریافت داده ثبت‌نهایی برای پرکردن فرم پرتال",
                            {"fields": len(values)}, (case.get("locked") or {}).get("by", ""))
                return self.send_json({"bike": q["bike"], "approval_valid": True, "locked": case.get("locked"),
                                       "fingerprint": res["fingerprint"], "errors": 0,
                                       "values": values, "labels": labels, "unmapped": unmapped, "version": VERSION})
            if u.path == "/api/case":
                return self.send_json(case_payload(q["bike"]))
            if u.path == "/api/chart":
                s = store.settings_for(store.load_case(q["bike"], create=True))
                p = store.tests_dir(s) / q["bike"] / q["file"]
                f = store.analyse_file(p, s, with_chart=True)
                return self.send_json({"chart": f["chart"], "stops": f["stops"], "anomalies": f["anomalies"],
                                       "meta": f["meta"], "error": f["error"]})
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

    # ------------------------------------------------------------ مدیر
    def _manager_ok(self):
        return (self.headers.get("X-Manager-Token") or "") in _tokens

    def manager_get(self, path, q):
        if path == "/api/manager/status":
            return self.send_json({"has_pin": bool(store.load_settings().get("manager_pin_hash")),
                                   "logged_in": self._manager_ok(), "version": VERSION})
        if not self._manager_ok():
            return self.send_json({"error": "ورود مدیر لازم است", "login": True}, 401)
        if path == "/api/manager/cases":
            out = []
            for b in store.list_bikes():
                if not b.get("updated"):
                    out.append({"bike": b["name"], "new": True, "files": b["files"]})
                    continue
                try:
                    out.append(manager_case_summary(b["name"]))
                except Exception as e:
                    out.append({"bike": b["name"], "error": str(e)})
            return self.send_json({"cases": out, "version": VERSION})
        if path == "/api/manager/case":
            d = manager_case_summary(q["bike"])
            d["audit"] = store.read_audit(q["bike"])
            return self.send_json(d)
        if path == "/api/manager/settings":
            s = store.load_settings()
            runs = []
            for b in store.list_bikes():
                d = store.tests_dir(s) / b["name"]
                runs += [f"{b['name']}/{f.name}" for f in sorted(d.iterdir()) if f.suffix.lower() == ".run"]
            return self.send_json({"settings": store.public_settings(s),
                                   "categories": {k: v["label"] for k, v in CATEGORIES.items()},
                                   "certs": {k: calib.cert_status(k) for k in calib.CERTS},
                                   "run_files": runs})
        return self.send_error(404)

    def manager_post(self, path, data):
        if path == "/api/manager/login":
            if not store.load_settings().get("manager_pin_hash"):
                store.set_pin(data.get("pin"))
            elif not store.check_pin(data.get("pin")):
                if not self.is_local():
                    self.add_fail()          # حدس رمز مدیر از راه شبکه هم مثل کد گوشی قفل می‌شود
                return self.send_json({"error": "رمز مدیر درست نیست"}, 403)
            tok = secrets.token_hex(16)
            _tokens.add(tok)
            return self.send_json({"token": tok})
        if not self._manager_ok():
            return self.send_json({"error": "ورود مدیر لازم است", "login": True}, 401)
        if path == "/api/manager/lan_code":
            store.set_lan_code(data.get("code"))
            store.audit("_تنظیمات", "تعیین کد ورود گوشی‌ها")
            return self.send_json({"ok": True})
        if path == "/api/manager/pin":
            store.set_pin(data.get("pin"))
            return self.send_json({"ok": True})
        if path == "/api/manager/unlock":
            bike = data["bike"]
            reason = (data.get("reason") or "").strip()
            name = (data.get("name") or "").strip()
            if len(reason) < 5 or not name:
                return self.send_json({"error": "نام مدیر و دلیل بازکردن پرونده را بنویسید"}, 400)
            case = store.load_case(bike)
            if not case.get("locked"):
                return self.send_json({"error": "این پرونده قفل نیست"}, 400)
            case.setdefault("unlocks", []).append({"by": name, "at": store.now(), "reason": reason,
                                                   "previous": case["locked"]})
            case["locked"] = None
            store.save_case(case)
            store.audit(bike, "بازکردن پرونده ثبت‌نهایی‌شده توسط مدیر", {"reason": reason}, name)
            return self.send_json(manager_case_summary(bike))
        if path == "/api/manager/settings":
            s = store.save_settings(data)
            store.audit("_تنظیمات", "تغییر تنظیمات توسط مدیر", {k: data[k] for k in data if k in s})
            return self.send_json({"settings": store.public_settings(s)})
        if path == "/api/manager/calibrate":
            s = store.load_settings()
            bike, fname = data["run"].split("/", 1)
            side = data["side"]
            rec = read_run(store.tests_dir(s) / bike / fname, s["front_channel"], s["rear_channel"])
            readings = [float(x) for x in data.get("readings", [])]
            if not readings:
                raise ValueError("اعداد نیرو را وارد کنید")
            res = calib.calibrate_from_run(rec, side, readings, data.get("unit") or "kgf")
            if data.get("save"):
                store.save_settings({f"cal_{side}_gain": res["gain"], f"cal_{side}_offset": res["offset"]})
                store.audit("_تنظیمات", "ثبت ضریب کالیبراسیون لودسل از فایل RUN", {"side": side, "file": f"{bike}/{fname}", **res})
            return self.send_json({"calibration": res, "saved": bool(data.get("save"))})
        return self.send_error(404)

    # ------------------------------------------------------------ POST
    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        if not self.gate(u.path):
            return
        try:
            if u.path == "/api/access":
                code = (self.body_json().get("code") or "")
                if not store.check_lan_code(code):
                    self.add_fail()
                    return self.send_json({"error": "کد ورود درست نیست"}, 403)
                return self.send_json({"ok": True})
            if u.path == "/api/upload":
                return self.upload(q)
            data = self.body_json()
            with _write_lock:
                if u.path.startswith("/api/manager/"):
                    return self.manager_post(u.path, data)
                bike = data["bike"]
                if u.path == "/api/portal_report":
                    return self.portal_report(bike, data)
                case = store.load_case(bike)
                user = (data.get("user") or "").strip()
                if case.get("locked"):
                    return self.send_json({"error": "این پرونده ثبت نهایی شده و قفل است. فقط مدیر می‌تواند آن را باز کند."}, 423)
                if u.path == "/api/assign":
                    slot = data["slot"]
                    if slot not in SLOT_BY_KEY:
                        raise KeyError(slot)
                    old = case["assign"].get(slot)
                    if data.get("auto"):
                        case["assign"].pop(slot, None)       # برگشت به انتخاب سامانه
                        store.save_case(case)
                        store.audit(bike, "برگرداندن توقف به انتخاب سامانه", {"slot": slot, "from": old}, user)
                    else:
                        reason = (data.get("reason") or "").strip()
                        if len(reason) < 5 or not user:
                            return self.send_json({"error": "برای تغییر انتخاب سامانه، نام کارشناس و دلیل روشن لازم است"}, 400)
                        val = {"file": data["file"], "stop": int(data["stop"]), "auto": False,
                               "reason": reason, "by": user, "at": store.now(), "system": old if (old or {}).get("auto") else (old or {}).get("system")}
                        case["assign"][slot] = val
                        store.save_case(case)
                        store.audit(bike, "تغییر دستی توقف (برخلاف انتخاب سامانه)", {"slot": slot, "from": old, "to": val}, user)
                elif u.path == "/api/manual":
                    if not user:
                        return self.send_json({"error": "نام کارشناس را بنویسید"}, 400)
                    changes = dict(data.get("values", {}))
                    if data.get("use_today"):
                        t = store.get_today_weather()
                        if not t:
                            return self.send_json({"error": "امروز هنوز شرایط محیطی ثبت نشده است"}, 400)
                        changes.update(t["values"])
                    allowed = manual_keys(bike)
                    bad = [k for k in changes if k not in allowed]
                    if bad:
                        return self.send_json({"error": f"این فیلد ورودی دستی نیست: {bad[0]}"}, 400)
                    clean = {k: store.normalize_manual(k, v) for k, v in changes.items()}
                    meta = case.setdefault("manual_meta", {})
                    # ورودی که در حالت بدون اینترنت روی گوشی ثبت شده و حالا ارسال می‌شود: زمان واقعی ثبت کنار پیست
                    client_at = str(data.get("client_at") or "")[:19] if data.get("offline") else ""
                    if client_at and not re.match(r"^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d)?$", client_at):
                        client_at = ""
                    if client_at:
                        newer = [k for k in clean if (meta.get(k) or {}).get("at", "") > client_at
                                 and str(case["manual"].get(k, "")) != str(clean[k])]
                        if newer:
                            m0 = meta[newer[0]]
                            return self.send_json({"error": f"برای «{newer[0]}» بعد از ثبت گوشی ({client_at.replace('T', ' ')}) "
                                                            f"مقدار «{case['manual'].get(newer[0])}» توسط {m0.get('by', '')} "
                                                            f"در {m0.get('at', '').replace('T', ' ')} ثبت شده؛ "
                                                            "مقدار گوشی جایگزین نشد", "conflict": True}, 409)
                    for k, v in clean.items():
                        case["manual"][k] = v
                        meta[k] = {"at": store.now(), "by": user, "via": "offline" if client_at else self.via(),
                                   "src": "today" if data.get("use_today") else "typed"}
                        if client_at:
                            meta[k]["entered_at"] = client_at
                    store.save_case(case)
                    store.audit(bike, "ثبت شرایط محیطی امروز در پرونده" if data.get("use_today")
                                else ("ارسال اطلاعات ثبت‌شده در حالت بدون اینترنت گوشی" if client_at
                                      else "ویرایش اطلاعات روز آزمون"),
                                {**clean, "via": "offline" if client_at else self.via(),
                                 **({"entered_at": client_at} if client_at else {})}, user)
                    if any(k in store.WEATHER_KEYS for k in clean) and not data.get("use_today"):
                        store.save_today_weather(clean, user, bike)
                elif u.path == "/api/na":
                    case.setdefault("na", {})[data["group"]] = bool(data["value"])
                    store.save_case(case)
                    store.audit(bike, "آزمون انجام نشده (کاربرد ندارد)" if data["value"] else "لغو «کاربرد ندارد»", data["group"], user)
                elif u.path == "/api/lock":
                    name = (data.get("name") or user).strip()
                    if not name:
                        return self.send_json({"error": "نام کارشناس را وارد کنید"}, 400)
                    _, files, s, res = store.evaluate(bike)
                    if not res["ready"]:
                        return self.send_json({"error": "تا وقتی خطای باز وجود دارد ثبت نهایی ممکن نیست"}, 400)
                    case = store.load_case(bike)
                    case["locked"] = {"by": name, "at": store.now(), "fingerprint": res["fingerprint"], "version": VERSION}
                    store.save_case(case)
                    store.audit(bike, "ثبت نهایی و قفل پرونده", {"fingerprint": res["fingerprint"]}, name)
                else:
                    return self.send_error(404)
            return self.send_json(case_payload(bike))
        except KeyError as e:
            return self.send_json({"error": f"پارامتر لازم ارسال نشده: {e}"}, 400)
        except ValueError as e:
            return self.send_json({"error": str(e)}, 400)
        except Exception as e:
            return self.send_json({"error": f"{type(e).__name__}: {e}"}, 500)

    def portal_report(self, bike, data):
        """گزارش بوک‌مارک پرتال: چه فیلدهایی پر شد و کجا عدد پرتال با عدد سامانه فرق داشت."""
        case = store.load_case(bike, create=False)
        if not case:
            return self.send_json({"error": "پرونده پیدا نشد"}, 404)
        disc = data.get("discrepancies") or []
        rep = {"at": store.now(), "url": str(data.get("url") or "")[:300], "order": str(data.get("order") or "")[:40],
               "mode": data.get("mode"), "filled": int(data.get("filled") or 0), "same": int(data.get("same") or 0),
               "total": int(data.get("total") or 0),
               "not_in_form": [str(x)[:80] for x in (data.get("not_in_form") or [])[:200]],
               "discrepancies": [{"name": str(d.get("name"))[:80], "label": str(d.get("label") or "")[:160],
                                  "portal": str(d.get("portal"))[:60], "system": str(d.get("system"))[:60]}
                                 for d in disc[:400]],
               "fingerprint": (case.get("locked") or {}).get("fingerprint")}
        case.setdefault("portal_reports", []).append(rep)
        store.save_case(case)
        store.audit(bike, "گزارش پرتال", {"order": rep["order"], "filled": rep["filled"],
                                          "discrepancies": len(rep["discrepancies"]), "mode": rep["mode"]})
        return self.send_json({"ok": True, "discrepancies": len(rep["discrepancies"])})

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
        test = q.get("test", "").strip()
        if test and test not in store.TEST_TYPE_BY_KEY:
            return self.send_json({"error": "نوع آزمون نامعتبر است"}, 400)
        name = store.tagged_name(test, name)
        d = store.tests_dir() / bike
        target = d / name
        if target.exists() and test:
            stem, ext = target.stem, target.suffix
            i = 2
            while (d / f"{stem} ({i}){ext}").exists():
                i += 1
            name = f"{stem} ({i}){ext}"; target = d / name
        if target.exists():
            return self.send_json({"error": f"فایلی با نام «{name}» در این پوشه هست؛ نام را عوض کنید"}, 409)
        case = store.load_case(bike, create=False)
        if case and case.get("locked"):
            return self.send_json({"error": "این پرونده ثبت نهایی شده و قفل است؛ فایل جدید پذیرفته نمی‌شود"}, 423)
        blob = self.rfile.read(n)
        import hashlib
        o = store.registry_owner(hashlib.sha256(blob).hexdigest())
        if o and o["bike"] != bike and (store.tests_dir() / o["bike"] / o["file"]).exists():
            return self.send_json({"error": f"این فایل قبلاً با نام «{o['file']}» برای موتورسیکلت «{o['bike']}» ثبت شده است"}, 409)
        d.mkdir(parents=True, exist_ok=True)
        target.write_bytes(blob)
        store.audit(bike, "افزودن فایل آزمون", {"file": name, "bytes": n, "sha256": hashlib.sha256(blob).hexdigest(),
                                                 "original": Path(q.get("name", "")).name, "test": test or None,
                                                 "logger_mtime": q.get("mtime") or None}, q.get("user", ""))
        ld = store.note_file_date(bike, name, q.get("mtime")) if q.get("mtime") else None
        try:
            quick = store.quick_check(bike, name, q.get("user", ""), test or None, ld)
        except Exception as e:                       # بارگذاری انجام شده؛ فقط بررسی فوری ممکن نشد
            quick = {"verdict": "pending", "reasons": [f"بررسی فوری انجام نشد: {e}"], "stops": [], "results": [], "device": []}
        return self.send_json({"ok": True, "bike": bike, "file": name, "quick": quick})


def lan_ips():
    ips = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sk:
            sk.connect(("10.255.255.255", 1))      # بسته‌ای فرستاده نمی‌شود؛ فقط کارت شبکه اصلی معلوم می‌شود
            ips.append(sk.getsockname()[0])
    except OSError:
        pass
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            if not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
    except OSError:
        pass
    return ips


def main(open_browser=True):
    port = PORT
    for arg in sys.argv[1:]:
        if arg.isdigit():
            port = int(arg)
        if arg == "--no-browser":
            open_browser = False
    # روی همه کارت‌های شبکه گوش می‌دهد تا گوشی کارشناس (وای‌فای آزمایشگاه) هم وصل شود؛
    # ولی تا مدیر «دسترسی گوشی» را روشن نکند، هر درخواستی غیر از همین رایانه رد می‌شود (gate).
    try:
        httpd = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    except OSError:
        httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}"
    print("=" * 64)
    print(f"  سامانه ثبت خودکار نتایج آزمون ترمز — نسخه {VERSION}")
    print(f"  آدرس: {url}")
    if store.load_settings().get("lan_access"):
        for ip in lan_ips():
            print(f"  آدرس گوشی (همان وای‌فای): http://{ip}:{port}/m")
    from . import watch
    watch.startup(VERSION)
    if watch.conf():
        print("  گزارش نظارتی: فعال")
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
