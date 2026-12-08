/* اپ کنار پیست (APK): ثبت اطلاعات روز آزمون بدون نیاز به اینترنت، با همان ظاهر و همان فیلدهای سامانه.
   داده‌ها در خود گوشی می‌ماند؛ هر وقت به سامانه دسترسی بود (وای‌فای دفتر، ngrok یا بعدها هاست) با «ارسال به سامانه»
   از همان راه رسمی سامانه (/api/manual با زمان واقعی ثبت) فرستاده می‌شود. کلید فیلدها دقیقاً همان کلیدهای سامانه است. */
"use strict";
const APP_VER = "1.0";
const STORE_KEY = "trk_v1";
const STRUCT = ["vmax", "category", "brake_front_type", "brake_rear_type", "brake_cbs"];

// ---------------------------------------------------------------- داده‌ها
function load() {
  let d = null;
  try { d = JSON.parse(localStorage.getItem(STORE_KEY) || "null"); } catch (_) {}
  d = d || {};
  d.bikes = d.bikes || {}; d.server = d.server || ""; d.code = d.code || ""; d.user = d.user || "";
  return d;
}
let D = load();
function save() { try { localStorage.setItem(STORE_KEY, JSON.stringify(D)); } catch (e) { toast("ذخیره در گوشی ممکن نشد: " + e.message, true); } }
const nowLocal = () => { const d = new Date(), p = n => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`; };
const faNum = s => String(s).replace(/\d/g, d => "۰۱۲۳۴۵۶۷۸۹"[d]);
const val = (b, k) => ((b.values || {})[k] || {}).v ?? "";

// ---------------------------------------------------------------- فیلدها (همان برگه کنار پیست سامانه)
const GEAR_OPTS = ["CVT", "-", "1", "2", "3", "4", "5", "6"];
const BRAKE_OPTS = ["دیسکی", "کاسه‌ای"];
const CAT_OPTS = [["motorcycle_2w", "موتورسیکلت دوچرخ (L3)"], ["moped_2w", "موتور گازی دوچرخ (L1)"], ["moped_3w", "موتور گازی سه‌چرخ (L2)"],
                  ["sidecar", "موتورسیکلت با سایدکار (L4)"], ["motorcycle_3w", "موتورسیکلت سه‌چرخ (L5)"]];
const WATER_OPTS = ["بله", "خیر", "-"];
const SIDE = {f: "جلو", r: "عقب"};
function fieldMeta(k) {
  const M = {ambient_temp: ["دمای محیط", "°C"], humidity: ["رطوبت", "%"], pressure_kpa: ["فشار محیط", "Pa"], wind: ["سرعت باد", "m/s"],
             t0_temp_front: ["دمای ترمز جلو", "°C"], t0_temp_rear: ["دمای ترمز عقب", "°C"],
             water_front: ["آب در کاسه ترمز جلو؟", ""], water_rear: ["آب در کاسه ترمز عقب؟", ""],
             vmax: ["حداکثر سرعت موتور", "km/h"], category: ["دسته موتور", ""], brake_front_type: ["نوع ترمز جلو", ""],
             brake_rear_type: ["نوع ترمز عقب", ""], brake_cbs: ["ترمز ترکیبی (CBS) دارد؟", ""]};
  if (k === "remote_site") return {label: "محل آزمون (فقط اگر غیر از پیست شکوهیه)", unit: "", opt: true};
  if (k === "brake_cbs") return {label: M[k][0], unit: "", opt: true};
  if (M[k]) return {label: M[k][0], unit: M[k][1], opt: false};
  if (/_dry_temp$/.test(k)) return {label: "دمای ترمز پیش از آزمون خشک", unit: "°C", opt: false};
  if (/_wet_temp$/.test(k)) return {label: "دمای ترمز پیش از آزمون خیس", unit: "°C", opt: false};
  if (/_init_temp$/.test(k)) return {label: "دمای ترمز — آزمون پایه اولیه", unit: "°C", opt: false};
  if (/_final_temp$/.test(k)) return {label: "دمای ترمز — آزمون داغ (نهایی)", unit: "°C", opt: false};
  if (/_gear$/.test(k)) return {label: "دنده", unit: "", opt: false};
  if (/_km$/.test(k)) return {label: "کیلومترشمار", unit: "km", opt: false};
  if (/_init_note$/.test(k)) return {label: "ملاحظات آزمون پایه اولیه", unit: "", opt: true};
  if (/_final_note$/.test(k)) return {label: "ملاحظات آزمون داغ", unit: "", opt: true};
  return {label: k, unit: "", opt: false};
}
function sections(b) {
  const drum = {f: val(b, "brake_front_type") === "کاسه‌ای", r: val(b, "brake_rear_type") === "کاسه‌ای"};
  const out = [
    ["مشخصات موتورسیکلت — یک‌بار برای هر موتور", ["vmax", "brake_front_type", "brake_rear_type", "category", "brake_cbs"]],
    ["شرایط محیطی امروز", ["ambient_temp", "humidity", "pressure_kpa", "wind", "remote_site"]],
    ["آزمون نوع صفر (ترمز سرد) — دمای ترمزها", ["t0_temp_front", "t0_temp_rear"]],
    ["ترمز خیس — آب در کاسه ترمز", ["water_front", "water_rear"]],
  ];
  for (const [l, lfa] of [["u", "بدون بار"], ["l", "تحت بار"]])
    for (const s of ["f", "r"]) {
      const g = `wet_${l}_${s}`;
      out.push([`ترمز خیس · ${lfa} · ترمز ${SIDE[s]}`, drum[s] ? [] : [`${g}_dry_temp`, `${g}_wet_temp`, `${g}_gear`, `${g}_km`],
                drum[s] ? `ترمز ${SIDE[s]} کاسه‌ای است — آزمون خیس ندارد.` : ""]);
    }
  for (const s of ["f", "r"]) {
    const g = `fade_${s}`;
    out.push([`اتلاف حرارت · ترمز ${SIDE[s]}`, [`${g}_init_temp`, `${g}_final_temp`, `${g}_km`, `${g}_init_note`, `${g}_final_note`]]);
  }
  return out;
}
const allKeys = b => sections(b).flatMap(s => s[1]);
const needKeys = b => allKeys(b).filter(k => !fieldMeta(k).opt);
const missing = b => needKeys(b).filter(k => val(b, k) === "");

// ---------------------------------------------------------------- بررسی ورودی (همان قواعد سامانه)
const FA_DIG = s => String(s).replace(/[۰-۹]/g, d => "۰۱۲۳۴۵۶۷۸۹".indexOf(d)).replace(/[٠-٩]/g, d => "٠١٢٣٤٥٦٧٨٩".indexOf(d)).replace(/٫/g, ".");
const RANGES = {ambient_temp: [-20, 60, "دمای محیط"], humidity: [0, 100, "رطوبت"], pressure_kpa: [60000, 110000, "فشار محیط (پاسکال)"],
                wind: [0, 40, "سرعت باد"], vmax: [15, 350, "حداکثر سرعت موتور"]};
function normalize(k, v) {
  v = FA_DIG(String(v ?? "").trim());
  if (v === "") return "";
  if (/_gear$/.test(k)) { if (v.toUpperCase() === "CVT") v = "CVT"; if (!["-", "CVT", "1", "2", "3", "4", "5", "6", "7"].includes(v)) throw new Error("دنده: عدد ۱ تا ۷، «CVT» یا «-»"); return v; }
  if (/_note$/.test(k) || k === "remote_site" || /^(category|brake_|water_)/.test(k)) return v.slice(0, 300);
  const r = RANGES[k] || (/_temp/.test(k) ? [-20, 500, "دمای ترمز"] : /_km$/.test(k) ? [0, 999999, "کیلومترشمار"] : null);
  if (!r) return v.slice(0, 300);
  if (!/^-?\d+(\.\d+)?$/.test(v)) throw new Error(`${r[2]}: فقط یک عدد بنویسید (بازه یا متن مثل «۲۹-۳۰» پذیرفته نیست)`);
  const x = parseFloat(v);
  if (k === "pressure_kpa" && x >= 60 && x <= 110) throw new Error(`فشار محیط را به پاسکال بنویسید، نه کیلوپاسکال (مثلاً ${x * 1000} به‌جای ${v})`);
  if (x < r[0] || x > r[1]) throw new Error(`${r[2]}: عدد ${v} خارج از محدوده معقول (${r[0]} تا ${r[1]}) است`);
  return String(x);
}
function setVal(b, k, v) {
  b.values = b.values || {};
  if (v === "") { if (b.values[k]) { b.values[k] = {v: "", at: nowLocal(), by: D.user}; } }
  else b.values[k] = {v, at: nowLocal(), by: D.user};
  b.updated = nowLocal(); save();
}

// ---------------------------------------------------------------- ظاهر
let R = {page: "home", bike: null};
function modal(html) { $("#mbox").innerHTML = html; $("#modal").classList.add("on"); }
function closeModal() { $("#modal").classList.remove("on"); }
document.addEventListener("click", e => { const m = e.target.closest(".modal"); if (m && e.target === m) m.classList.remove("on"); });
function go(page, bike) { R = {page, bike: bike || null}; history.pushState(R, ""); render(); scrollTo(0, 0); }
window.onpopstate = e => { R = e.state || {page: "home"}; render(); };
window.trkBack = () => { if (R.page !== "home") { history.back(); return true; } return false; };   // دکمه برگشت اندروید

function chrome(title, back) {
  $("#title").innerHTML = title;
  $("#back").innerHTML = ICON.back; $("#back").style.visibility = back ? "visible" : "hidden"; $("#back").onclick = () => history.back();
  $("#tools").innerHTML = `<button class="btn iconbtn" title="نام کارشناس" onclick="askUser()">${ICON.user}</button>`;
  const tab = (p, ic, t) => `<button class="${R.page === p || (p === "home" && R.page === "bike") ? "on" : ""}" onclick="go('${p}')">${ICON[ic]}${t}</button>`;
  $("#bottomnav").innerHTML = tab("home", "list", "موتورها") + tab("sync", "upload", "ارسال به سامانه") + tab("settings", "settings", "تنظیمات");
}
function render() {
  if (!D.user && R.page !== "settings") return askUser(true);
  if (R.page === "bike" && D.bikes[R.bike]) return pageBike(D.bikes[R.bike]);
  if (R.page === "sync") return pageSync();
  if (R.page === "settings") return pageSettings();
  return pageHome();
}
function askUser(first) {
  modal(`<h3>${first ? "خوش آمدید" : "نام کارشناس"}</h3>
    <p class="hint">هر عدد با نام شما و زمان ثبت در گوشی ذخیره می‌شود و با همین نام به سامانه می‌رود.</p>
    <input class="f" id="uName" value="${esc(D.user)}" placeholder="نام و نام خانوادگی">
    <div style="display:flex;gap:8px;margin-top:14px"><button class="btn primary" id="uOk">ذخیره</button>${first ? "" : '<button class="btn" data-close>بستن</button>'}</div>`);
  $("#uOk").onclick = () => { const n = $("#uName").value.trim(); if (n.length < 3) return toast("نام کامل را بنویسید", true); D.user = n; save(); closeModal(); render(); };
}

// ---------- صفحه ۱: فهرست موتورها
function pageHome() {
  chrome("کنار پیست", false);
  const list = Object.values(D.bikes).sort((a, b) => (b.updated || "").localeCompare(a.updated || ""));
  const pend = list.reduce((n, b) => n + pendingKeys(b).length, 0);
  $("#view").innerHTML = `
    <div class="card"><div class="card-h"><h3>ثبت اطلاعات روز آزمون</h3><div class="sp"></div><span class="badge-off">${ICON.phone}بدون نیاز به اینترنت</span></div>
      <p class="hint" style="margin:8px 0 0">همان فیلدهای «اطلاعات روز آزمون» سامانه. همه‌چیز در همین گوشی ذخیره می‌شود؛
        بعد با «ارسال به سامانه» به پرونده همان موتور در سامانه می‌رود. فقط <b>یک عدد</b> در هر خانه، نه بازه.</p>
      <div style="display:flex;gap:8px;margin-top:12px;flex-wrap:wrap"><button class="btn primary" onclick="newBike()">+ موتور جدید</button>
      ${pend ? `<button class="btn" onclick="go('sync')">${ICON.upload}${faNum(pend)} مورد منتظر ارسال</button>` : ""}</div></div>
    <div class="card" style="padding:0">${list.length ? list.map(b => {
      const m = missing(b).length, p = pendingKeys(b).length;
      return `<div class="bike-row" onclick="go('bike','${esc(b.id)}')"><div><b><bdi dir="ltr">${esc(b.name)}</bdi></b>
        <div class="hint">${esc((b.updated || "").replace("T", " ").slice(0, 16))}</div></div><div class="sp"></div>
        ${p ? `<span class="chip warn">${faNum(p)} ارسال‌نشده</span>` : (Object.keys(b.values || {}).length ? '<span class="chip ok">ارسال شد</span>' : "")}
        <span class="chip ${m ? "mute" : "ok"}">${m ? faNum(m) + " خالی" : "کامل"}</span></div>`;
    }).join("") : '<div class="empty" style="padding:28px;text-align:center" class="hint">هنوز موتوری ثبت نشده است.</div>'}</div>`;
}
function newBike() {
  modal(`<h3>موتور جدید</h3>
    <p class="hint">همان نامی که پوشه فایل‌های RUN این موتور در سامانه دارد؛ مثلاً «002210 honda 150».</p>
    <input class="f" id="bName" dir="ltr" placeholder="002210 honda 150" autocapitalize="off">
    <label class="hint" style="display:flex;gap:8px;align-items:center;margin-top:10px"><input type="checkbox" id="bCopy" ${Object.keys(D.bikes).length ? "checked" : "disabled"}>
      شرایط محیطی امروز را از آخرین موتور بردار</label>
    <div style="display:flex;gap:8px;margin-top:14px"><button class="btn primary" id="bOk">ساخت</button><button class="btn" data-close>انصراف</button></div>`);
  $("#bOk").onclick = () => {
    const name = $("#bName").value.trim().replace(/\s+/g, " ");
    if (name.length < 3) return toast("نام موتور را بنویسید", true);
    if (Object.values(D.bikes).some(b => b.name === name)) return toast("این موتور قبلاً ساخته شده است", true);
    const id = "b" + Date.now();
    const b = {id, name, target: "", created: nowLocal(), updated: nowLocal(), values: {}, sent: {}, skip: {}};
    if ($("#bCopy").checked) {
      const last = Object.values(D.bikes).sort((a, c) => (c.updated || "").localeCompare(a.updated || ""))[0];
      for (const k of ["ambient_temp", "humidity", "pressure_kpa", "wind", "remote_site"]) if (last && val(last, k) !== "") b.values[k] = {v: val(last, k), at: nowLocal(), by: D.user};
    }
    D.bikes[id] = b; save(); closeModal(); go("bike", id);
  };
  setTimeout(() => $("#bName").focus(), 50);
}

// ---------- صفحه ۲: ورود اطلاعات یک موتور
function fieldHtml(b, k) {
  const cur = val(b, k), m = fieldMeta(k), miss = cur === "" && !m.opt;
  const opts = (list, cls = "") => `<div class="opts ${cls}">${list.map(o => { const [v, t] = Array.isArray(o) ? o : [o, o];
    return `<button data-opt="${k}" data-v="${esc(v)}" class="${v === cur ? "on" : ""}">${esc(t)}</button>`; }).join("")}</div>`;
  let inp;
  if (k === "category") inp = opts(CAT_OPTS, "cat");
  else if (k === "brake_cbs") inp = opts(["بله", "خیر"]);
  else if (/^brake_(front|rear)_type$/.test(k)) inp = opts(BRAKE_OPTS);
  else if (/^water_/.test(k)) inp = opts(WATER_OPTS);
  else if (/_gear$/.test(k)) inp = opts(GEAR_OPTS) + '<div class="hint" style="margin-top:4px">دنده‌ای: سبک‌ترین (آخرین) دنده · اسکوتر بدون دنده: CVT · برقی: «-»</div>';
  else if (k === "remote_site") inp = `<input class="f" data-man="${k}" value="${esc(cur)}" placeholder="مثلاً: پیست شهرستان … — خالی یعنی پیست شکوهیه">`;
  else if (/_note$/.test(k)) inp = `<input class="f" data-man="${k}" value="${esc(cur)}" placeholder="اختیاری">`;
  else inp = `<div class="inp"><input class="f num" data-man="${k}" value="${esc(cur)}" inputmode="decimal" enterkeyhint="next" placeholder="—">${m.unit ? `<span class="u">${esc(m.unit)}</span>` : ""}</div>`;
  const wide = /_gear$|_note$|^category$|^remote_site$/.test(k) ? " wide" : "";
  return `<div class="fld${wide} ${miss ? "missing" : ""} ${m.opt ? "opt" : ""}" data-fld="${k}"><label>${esc(m.label)}${miss ? ' <i class="req">لازم</i>' : ""}</label>${inp}</div>`;
}
function pageBike(b) {
  chrome(`<bdi dir="ltr">${esc(b.name)}</bdi>`, true);
  const secs = sections(b), need = needKeys(b).length, miss = missing(b).length, filled = need - miss;
  $("#view").innerHTML = `
    <div class="card"><div class="card-h"><h3>اطلاعات روز آزمون</h3><div class="sp"></div><span class="chip ${miss ? "warn" : "ok"}">${miss ? faNum(miss) + " مورد خالی" : "کامل"}</span></div>
      <div class="progress"><i style="width:${need ? Math.round(filled / need * 100) : 100}%"></i></div>
      <p class="hint" style="margin:10px 0 0">پیش از هر ترمزگیری وارد کنید. هر عدد با نام شما و زمان ثبت ذخیره می‌شود. فقط <b>یک عدد</b> بنویسید، نه بازه.</p></div>
    ${secs.map(([t, keys, note], i) => {
      const m = keys.filter(k => val(b, k) === "" && !fieldMeta(k).opt).length;
      const main = keys.filter(k => !fieldMeta(k).opt), opt = keys.filter(k => fieldMeta(k).opt);
      return `<div class="entry"><div class="entry-h"><b><span class="secno">${faNum(i + 1)}</span>${esc(t)}</b><div class="sp"></div>
          ${note ? '<span class="chip mute">ندارد</span>' : m ? `<span class="chip warn">${faNum(m)}</span>` : '<span class="chip ok">✓</span>'}</div>
        ${note ? `<div class="entry-b"><p class="hint" style="margin:0">${esc(note)}</p></div>` : `<div class="entry-b">${main.map(k => fieldHtml(b, k)).join("")}</div>`}
        ${opt.length ? `<div class="entry-b opt-row">${opt.map(k => fieldHtml(b, k)).join("")}</div>` : ""}</div>`;
    }).join("")}
    <div style="text-align:center;margin:18px 0 6px;display:flex;gap:8px;justify-content:center;flex-wrap:wrap">
      <button class="btn primary big" onclick="go('sync')">${ICON.upload}ارسال به سامانه</button>
      <button class="btn" onclick="shareBike('${esc(b.id)}')">${ICON.clip}خلاصه متنی</button></div>
    <div style="text-align:center;margin:0 0 18px"><button class="btn small" style="color:#b42318" onclick="delBike('${esc(b.id)}')">حذف این موتور از گوشی</button></div>`;
  const commit = (k, raw, el) => {
    try {
      const v = normalize(k, raw);
      if (v === val(b, k)) return;
      setVal(b, k, v);
      if (el) el.value = v;
      const box = document.querySelector(`[data-fld="${k}"]`);
      if (box) {
        const miss = v === "" && !fieldMeta(k).opt, lab = box.querySelector("label"), req = box.querySelector(".req");
        box.classList.toggle("missing", miss); box.classList.add("saved");
        if (!miss && req) req.remove(); else if (miss && !req) lab.insertAdjacentHTML("beforeend", ' <i class="req">لازم</i>');
      }
      refreshHead(b);
      if (STRUCT.includes(k)) { const y = scrollY; pageBike(b); scrollTo(0, y); }
      if (k === "vmax") toast(`سرعت آزمون این موتور: Vp = ${vpOf(b)} km/h`); else toast("در گوشی ذخیره شد");
    } catch (e) { toast(e.message, true); if (el) { el.value = val(b, k); el.focus(); } }
  };
  document.querySelectorAll("[data-man]").forEach(el => {
    el.onchange = () => commit(el.dataset.man, el.value, el);
    el.onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); const all = [...document.querySelectorAll("[data-man]")]; const n = all[all.indexOf(el) + 1]; el.blur(); if (n) n.focus(); } };
  });
  document.querySelectorAll("[data-opt]").forEach(btn => btn.onclick = () => {
    const k = btn.dataset.opt, v = btn.dataset.v;
    commit(k, val(b, k) === v && fieldMeta(k).opt ? "" : v, null);
    if (!STRUCT.includes(k)) btn.parentElement.querySelectorAll("button").forEach(x => x.classList.toggle("on", x === btn && val(b, k) === v));
  });
}
function refreshHead(b) {
  const need = needKeys(b).length, miss = missing(b).length, chip = document.querySelector(".card .card-h .chip"), bar = document.querySelector(".progress i");
  if (chip) { chip.className = "chip " + (miss ? "warn" : "ok"); chip.textContent = miss ? faNum(miss) + " مورد خالی" : "کامل"; }
  if (bar) bar.style.width = (need ? Math.round((need - miss) / need * 100) : 100) + "%";
}
function vpOf(b) {
  const v = parseFloat(val(b, "vmax")); if (!v) return "—";
  const moped = /^moped_/.test(val(b, "category")) || (!val(b, "category") && v < 45);
  return Math.round(Math.min(0.9 * v, moped ? 40 : 60) * 10) / 10;
}
function delBike(id) {
  const b = D.bikes[id], p = pendingKeys(b).length;
  modal(`<h3>حذف <bdi dir="ltr">${esc(b.name)}</bdi> از گوشی؟</h3>
    <p class="hint">${p ? `<b style="color:#b42318">${faNum(p)} مورد هنوز به سامانه ارسال نشده و از بین می‌رود.</b>` : "همه موارد به سامانه رفته‌اند؛ پرونده در سامانه دست نمی‌خورد."}</p>
    <div style="display:flex;gap:8px;margin-top:14px"><button class="btn" style="background:#b42318;color:#fff" id="dOk">حذف</button><button class="btn" data-close>انصراف</button></div>`);
  $("#dOk").onclick = () => { delete D.bikes[id]; save(); closeModal(); go("home"); };
}
function summary(b) {
  const lines = [`موتورسیکلت: ${b.name}`, `کارشناس: ${D.user}`, ""];
  for (const [t, keys, note] of sections(b)) {
    lines.push("■ " + t);
    if (note) { lines.push("  " + note); continue; }
    for (const k of keys) { const v = val(b, k), m = fieldMeta(k); if (v !== "" || !m.opt) lines.push(`  ${m.label}: ${v === "" ? "—" : (k === "category" ? (CAT_OPTS.find(c => c[0] === v) || [v, v])[1] : v) + (m.unit ? " " + m.unit : "")}`); }
  }
  return lines.join("\n");
}
function shareBike(id) {
  const txt = summary(D.bikes[id]);
  modal(`<h3>خلاصه متنی</h3><p class="hint">اگر ارسال به سامانه ممکن نشد، این متن را بفرستید یا از رویش در سامانه وارد کنید.</p>
    <pre class="sum">${esc(txt)}</pre>
    <div style="display:flex;gap:8px;margin-top:12px"><button class="btn primary" id="shOk">${ICON.upload}اشتراک‌گذاری</button><button class="btn" data-close>بستن</button></div>`);
  $("#shOk").onclick = () => {
    if (window.AndroidBridge && AndroidBridge.share) AndroidBridge.share(txt);
    else if (navigator.share) navigator.share({text: txt}).catch(() => {});
    else { navigator.clipboard && navigator.clipboard.writeText(txt); toast("کپی شد"); }
  };
}

// ---------- صفحه ۳: ارسال به سامانه
function pendingKeys(b) {
  return Object.entries(b.values || {}).filter(([k, x]) => !(b.skip || {})[k] && (b.sent || {})[k] !== x.at && !(x.v === "" && !(b.sent || {})[k])).map(([k]) => k);
}
function base() { return (D.server || "").trim().replace(/\/+$/, "").replace(/\/m$/, ""); }
async function call(path, body) {
  const h = {"ngrok-skip-browser-warning": "1"}; if (D.code) h["X-Access-Code"] = D.code;
  const opt = body === undefined ? {headers: h} : {method: "POST", headers: Object.assign({"Content-Type": "application/json"}, h), body: JSON.stringify(body)};
  const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), 20000); opt.signal = ctl.signal;
  let r;
  try { r = await fetch(base() + path, opt); }
  catch (_) { const e = new Error("به سامانه نرسید (اینترنت یا آدرس سامانه را بررسی کنید)"); e.net = true; throw e; }
  finally { clearTimeout(t); }
  const j = await r.json().catch(() => null);
  if (j === null) { const e = new Error("پاسخ نامعتبر از سامانه (آدرس درست است؟)"); e.net = true; throw e; }
  if (!r.ok || j.error) { const e = new Error(j.error || r.statusText); e.status = r.status; e.conflict = j.conflict; throw e; }
  return j;
}
let SYNC = {log: {}, running: false, names: null};
function pageSync() {
  chrome("ارسال به سامانه", false);
  const list = Object.values(D.bikes);
  const names = SYNC.names || [];
  $("#view").innerHTML = `
    <div class="card"><div class="card-h"><h3>ارسال به سامانه</h3></div>
      <p class="hint" style="margin:8px 0 0">وقتی گوشی به سامانه دسترسی دارد (وای‌فای دفتر، آدرس ngrok، یا بعدها آدرس هاست) این دکمه را بزنید.
        هر عدد با <b>زمان واقعی ثبت کنار پیست</b> به پرونده همان موتور می‌رود؛ اگر کسی بعد از آن در سامانه عدد دیگری ثبت کرده باشد، جایگزین نمی‌شود.</p>
      <p class="hint" style="margin:8px 0 0">آدرس سامانه: <b dir="ltr">${esc(base() || "تعیین نشده")}</b> · <a href="#" onclick="go('settings');return false">تغییر</a></p>
      <div style="margin-top:12px"><button class="btn primary big" id="syncBtn" ${SYNC.running ? "disabled" : ""}>${ICON.upload}${SYNC.running ? "در حال ارسال…" : "ارسال همه"}</button></div></div>
    ${list.map(b => {
      const p = pendingKeys(b).length, lg = SYNC.log[b.id] || [];
      const tgt = b.target || b.name, known = names.length ? names.includes(tgt) : null;
      return `<div class="card"><div class="card-h"><h3><bdi dir="ltr">${esc(b.name)}</bdi></h3><div class="sp"></div>
          <span class="chip ${p ? "warn" : "ok"}">${p ? faNum(p) + " منتظر ارسال" : "همه ارسال شد"}</span></div>
        ${known === false ? `<div class="alert warn" style="margin-top:10px"><div>پرونده‌ای با این نام در سامانه نیست. اگر فایل‌های RUN هنوز بارگذاری نشده، اول آن‌ها را در سامانه بگذارید.
            اگر نام فرق دارد، پرونده درست را انتخاب کنید:</div></div>
            <select class="f" data-target="${esc(b.id)}" style="margin-top:8px"><option value="">— انتخاب پرونده در سامانه —</option>
            ${names.map(n => `<option ${n === b.target ? "selected" : ""}>${esc(n)}</option>`).join("")}</select>` : ""}
        ${lg.length ? `<div style="margin-top:8px">${lg.map(x => `<div class="sync-row"><span class="chip ${x.ok ? "ok" : x.skip ? "mute" : "err"}">${x.ok ? "✓" : x.skip ? "—" : "!"}</span>
          <div class="msg">${esc(x.text)}</div></div>`).join("")}</div>` : ""}</div>`;
    }).join("") || '<div class="card hint">هنوز موتوری در گوشی ثبت نشده است.</div>'}`;
  $("#syncBtn").onclick = syncAll;
  document.querySelectorAll("[data-target]").forEach(s => s.onchange = () => { D.bikes[s.dataset.target].target = s.value; save(); pageSync(); });
}
async function syncAll() {
  if (!base()) { toast("اول آدرس سامانه را در «تنظیمات» بنویسید", true); return go("settings"); }
  SYNC.running = true; SYNC.log = {}; pageSync();
  try {
    try { await call("/api/access", {code: D.code}); }
    catch (e) { if (e.net) throw e; if (e.status !== 403 || D.code) throw new Error("کد ورود گوشی: " + e.message); }
    const j = await call("/api/bikes");
    SYNC.names = (j.bikes || []).map(x => x.name);
    for (const b of Object.values(D.bikes)) {
      const keys = pendingKeys(b);
      if (!keys.length) continue;
      const tgt = b.target || b.name, log = SYNC.log[b.id] = [];
      if (!SYNC.names.includes(tgt)) { log.push({ok: false, text: "پرونده این موتور در سامانه پیدا نشد؛ ارسال نشد."}); continue; }
      keys.sort((a, c) => (STRUCT.includes(c) ? 1 : 0) - (STRUCT.includes(a) ? 1 : 0));
      let ok = 0;
      for (const k of keys) {
        const x = b.values[k];
        try {
          await call("/api/manual", {bike: tgt, user: x.by || D.user, values: {[k]: x.v}, offline: true, client_at: x.at});
          b.sent = b.sent || {}; b.sent[k] = x.at; ok++; save();
        } catch (e) {
          if (e.net) throw e;
          if (/ورودی دستی نیست/.test(e.message)) { b.skip = b.skip || {}; b.skip[k] = true; save();
            log.push({skip: true, text: `«${fieldMeta(k).label}» برای این موتور در سامانه لازم نیست؛ فرستاده نشد.`}); continue; }
          if (e.status === 423) { log.push({ok: false, text: e.message}); break; }
          log.push({ok: false, text: `«${fieldMeta(k).label}»: ${e.message}`});
        }
      }
      if (ok) log.unshift({ok: true, text: `${faNum(ok)} مورد به پرونده «\u2068${tgt}\u2069» رفت.`});
    }
    toast("ارسال تمام شد");
  } catch (e) { toast(e.message, true); }
  SYNC.running = false; pageSync();
}

// ---------- صفحه ۴: تنظیمات
function pageSettings() {
  chrome("تنظیمات", false);
  $("#view").innerHTML = `
    <div class="card stack"><div class="card-h"><h3>اتصال به سامانه</h3></div>
      <div><label class="hint">آدرس سامانه</label>
        <input class="f" id="sUrl" dir="ltr" value="${esc(D.server)}" placeholder="http://10.6.7.1:8765  یا  https://xxxx.ngrok-free.app">
        <div class="hint" style="margin-top:4px">همان آدرسی که صفحه مدیر زیر QR نشان می‌دهد (بدون /m). بعد از بردن سامانه روی هاست، آدرس هاست.</div></div>
      <div><label class="hint">کد ورود گوشی</label><input class="f num" id="sCode" inputmode="numeric" value="${esc(D.code)}" placeholder="از مدیر بگیرید"></div>
      <div><label class="hint">نام کارشناس</label><input class="f" id="sUser" value="${esc(D.user)}"></div>
      <div style="display:flex;gap:8px"><button class="btn primary" id="sSave">ذخیره</button><button class="btn" id="sTest">آزمایش اتصال</button></div>
      <div id="sOut" class="hint"></div></div>
    <div class="card hint">اپ کنار پیست · نسخه ${APP_VER} · شکوه پارس آزمون<br>داده‌ها فقط در همین گوشی ذخیره می‌شوند تا به سامانه ارسال شوند.</div>`;
  const keep = () => { D.server = $("#sUrl").value.trim(); D.code = $("#sCode").value.trim(); if ($("#sUser").value.trim()) D.user = $("#sUser").value.trim(); save(); };
  $("#sSave").onclick = () => { keep(); toast("ذخیره شد"); };
  $("#sTest").onclick = async () => {
    keep(); $("#sOut").textContent = "در حال آزمایش…";
    try { const h = await call("/api/hello"); await call("/api/access", {code: D.code}).catch(e => { if (!(e.status === 403 && !D.code && h.local)) throw e; });
      const j = await call("/api/bikes"); $("#sOut").innerHTML = `<span class="chip ok">وصل شد</span> سامانه نسخه ${esc(h.version)} · ${faNum((j.bikes || []).length)} پرونده`; }
    catch (e) { $("#sOut").innerHTML = `<span class="chip err">وصل نشد</span> ${esc(e.message)}`; }
  };
}

history.replaceState(R, "");
render();
