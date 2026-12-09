/* حالت بدون اینترنت گوشی کنار پیست
   ─ در دفتر (روی وای‌فای): «آماده‌سازی برای پیست» اطلاعات پرونده‌های باز را در همین گوشی نگه می‌دارد.
   ─ کنار پیست (بدون هیچ شبکه‌ای): ورودی‌ها در صف همین گوشی ذخیره می‌شوند، با نام کارشناس و ساعت واقعی ثبت.
   ─ برگشت به دفتر: صف خودکار به سامانه فرستاده می‌شود؛ سامانه ساعت ثبت کنار پیست را هم نگه می‌دارد.
   اگر بعد از ثبت گوشی کسی پشت رایانه مقدار دیگری ثبت کرده باشد، مقدار گوشی جایگزین نمی‌شود و در فهرست «ارسال نشد» می‌ماند.
   صفحه را کنار پیست نبندید و تازه (رفرش) نکنید: صفحه وب بدون شبکه دوباره باز نمی‌شود، ولی صف ذخیره‌شده هرگز پاک نمی‌شود. */
"use strict";
const OFF = {
  online: true,
  queue: (() => { try { return JSON.parse(localStorage.getItem("brake_off_queue") || "[]"); } catch (_) { return []; } })(),
  cache: (() => { try { return JSON.parse(localStorage.getItem("brake_off_cache") || "{}"); } catch (_) { return {}; } })(),
  syncing: false,
};
const offPersist = () => {
  try { localStorage.setItem("brake_off_queue", JSON.stringify(OFF.queue)); } catch (_) { toast("حافظه گوشی پر است؛ ورودی ذخیره نشد", true); }
};
const offPersistCache = () => {
  try { localStorage.setItem("brake_off_cache", JSON.stringify(OFF.cache)); }
  catch (_) { OFF.cache = {}; try { localStorage.removeItem("brake_off_cache"); } catch (__) {} }
};
// خطای شبکه (نه خطای سامانه): fetch اصلاً به سرور نرسیده
const isNetErr = e => e instanceof TypeError || e.status === 0 || e.name === "AbortError";
const nowLocal = () => { const d = new Date(), p = n => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`; };

/* فقط آنچه برای ورود اطلاعات لازم است در گوشی نگه داشته می‌شود (حجم کم) */
function offStore(d) {
  if (!d || !d.bike || !d.result) return;
  const keep = f => f.source === "ورود دستی" || f.key === "vp";
  OFF.cache[d.bike] = {
    bike: d.bike, version: d.version, settings: {standard_profile: (d.settings || {}).standard_profile},
    case: {bike: d.bike, manual: (d.case || {}).manual || {}, na: (d.case || {}).na || {}, locked: (d.case || {}).locked || null},
    result: {fields: d.result.fields.filter(keep), locked: d.result.locked || null, issues: [], integrity: [], counts: {}, ready: false},
    files: {}, slots: [], groups: d.groups || {}, cached_at: nowLocal(),
  };
  offPersistCache();
}
function offCaseData(bike) {
  const c = OFF.cache[bike];
  if (!c) return null;
  const d = JSON.parse(JSON.stringify(c));
  d.offline = true;
  for (const q of OFF.queue.filter(x => x.bike === bike)) offApplyLocal(d, q.key, q.value);
  return d;
}
function offApplyLocal(d, key, value) {
  d.case.manual[key] = value;
  const f = d.result.fields.find(x => x.key === key);
  if (f) { f.value = value; f.status = value === "" ? (f.status === "empty" ? "empty" : "missing") : "ok"; }
}

/* بررسی ساده پیش از ذخیره (بررسی کامل هنگام ارسال در سامانه انجام می‌شود) */
const FA_DIG = s => String(s).replace(/[۰-۹]/g, d => "۰۱۲۳۴۵۶۷۸۹".indexOf(d)).replace(/[٠-٩]/g, d => "٠١٢٣٤٥٦٧٨٩".indexOf(d)).replace(/[٫،]/g, ".");
function offCheck(key, value) {
  const v = FA_DIG(value).trim();
  if (v === "") return v;
  const text = /_gear$|^water_|^brake_|^category$|_note$|^remote_site$/.test(key);
  if (text) return /_gear$/.test(key) && v.toUpperCase() === "CVT" ? "CVT" : v;
  if (!/^-?\d+(\.\d+)?$/.test(v)) throw new Error("فقط یک عدد بنویسید (بازه یا متن پذیرفته نیست)");
  if (key === "pressure_kpa") { const x = +v;   // واحد: هکتوپاسکال؛ پاسکال/کیلوپاسکال خودکار تبدیل
    if (x >= 10000 && x <= 200000) return String(Math.round(x) / 100); if (x > 0 && x < 200) return String(Math.round(x * 100) / 10);
    if (x < 600 || x > 1100) throw new Error("فشار محیط را به هکتوپاسکال بنویسید (همان عدد دستگاه، مثلاً 846)"); }
  return v;
}

function offQueue(bike, key, value, user) {
  const v = offCheck(key, value);
  OFF.queue = OFF.queue.filter(x => !(x.bike === bike && x.key === key));
  OFF.queue.push({bike, key, value: v, user, at: nowLocal(), error: ""});
  offPersist();
  return v;
}

/* ارسال صف — هر ۱۵ ثانیه و هر بار که شبکه برگردد */
async function offSync() {
  if (OFF.syncing || !OFF.queue.some(x => !x.error)) return 0;
  OFF.syncing = true;
  let sent = 0;
  try {
    for (const q of OFF.queue.filter(x => !x.error)) {
      try {
        await api("/api/manual", {bike: q.bike, user: q.user, values: {[q.key]: q.value}, offline: true, client_at: q.at});
        OFF.queue = OFF.queue.filter(x => x !== q); sent++;
      } catch (e) {
        if (isNetErr(e)) { OFF.online = false; break; }
        q.error = e.message;                // خطای سامانه (مقدار نامعتبر / پرونده قفل / مقدار جدیدتر) — برای بررسی کارشناس می‌ماند
      }
      offPersist();
    }
    if (sent) OFF.online = true;
  } finally { OFF.syncing = false; }
  return sent;
}
function offDrop(i) { OFF.queue.splice(i, 1); offPersist(); }
function offRetry(i) { OFF.queue[i].error = ""; offPersist(); }

window.addEventListener("beforeunload", e => {
  // بدون شبکه، صفحه بعد از رفرش باز نمی‌شود — یک بار هشدار مرورگر
  if (!OFF.online || OFF.queue.some(x => !x.error)) { e.preventDefault(); e.returnValue = ""; }
});
