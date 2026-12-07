"use strict";
const $ = (s, r = document) => r.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const fmt = (x, d = 2) => (x === null || x === undefined || x === "") ? "—" : (typeof x === "number" ? x.toFixed(d).replace(/\.?0+$/, m => m.startsWith(".") ? "" : m) : x);
const BR = {front: "جلو", rear: "عقب", combined: "همزمان", unknown: "نامشخص"};

let S = {bike: null, data: null, tab: "stops", file: null, bikes: []};

async function api(path, body) {
  const opt = body === undefined ? {} : {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)};
  const r = await fetch(path, opt);
  const j = await r.json().catch(() => ({error: "پاسخ نامعتبر از سرور"}));
  if (!r.ok || j.error) throw new Error(j.error || r.statusText);
  return j;
}
function toast(msg, err) {
  const t = $("#toast"); t.textContent = msg; t.className = "toast" + (err ? " err" : "");
  t.style.display = "block"; clearTimeout(toast._t); toast._t = setTimeout(() => t.style.display = "none", err ? 6000 : 2200);
}

// ---------------------------------------------------------------- فهرست موتورسیکلت‌ها
async function loadBikes() {
  const j = await api("/api/bikes");
  S.bikes = j.bikes;
  $("#ver").textContent = "نسخه " + j.version;
  $("#tdir").textContent = j.settings.tests_dir;
  $("#bikeNames").innerHTML = j.bikes.map(b => `<option value="${esc(b.name)}">`).join("");
  $("#bikes").innerHTML = j.bikes.map(b => `
    <button class="bike ${b.name === S.bike ? "on" : ""}" data-bike="${esc(b.name)}">
      <div class="n"><bdi dir="ltr">${esc(b.name)}</bdi></div>
      <div class="m">${b.runs} فایل RUN ${b.approved ? '<span class="chip ok">تأیید شده</span>' : (b.updated ? '<span class="chip mute">پیش‌نویس</span>' : '<span class="chip mute">جدید</span>')}</div>
    </button>`).join("") || '<div class="hint">پوشه‌ای در TESTs نیست.</div>';
}
$("#bikes").addEventListener("click", e => {
  const b = e.target.closest("[data-bike]"); if (!b) return;
  openBike(b.dataset.bike);
});

async function openBike(bike) {
  S.bike = bike; S.file = null;
  $("#main").innerHTML = '<div class="empty">در حال خواندن فایل‌های RUN و تحلیل توقف‌ها…</div>';
  document.querySelectorAll(".bike").forEach(x => x.classList.toggle("on", x.dataset.bike === bike));
  try { S.data = await api("/api/case?bike=" + encodeURIComponent(bike)); render(); }
  catch (e) { $("#main").innerHTML = `<div class="empty">${esc(e.message)}</div>`; }
}
async function post(path, body) {
  try { S.data = await api(path, Object.assign({bike: S.bike}, body)); render(); loadBikes(); }
  catch (e) { toast(e.message, true); }
}

// ---------------------------------------------------------------- رندر اصلی
function render() {
  const d = S.data, r = d.result, c = r.counts;
  const errs = r.issues.filter(i => i.level === "error"), warns = r.issues.filter(i => i.level === "warning");
  const status = r.approval_valid ? '<span class="chip ok">تأییدشده توسط مدیر فنی</span>'
    : r.ready ? '<span class="chip warn">آماده تأیید</span>' : '<span class="chip err">نیازمند تکمیل</span>';
  const nfiles = Object.keys(d.files).length;
  $("#main").innerHTML = `
  <div class="card casehead">
    <h2><bdi dir="ltr">${esc(d.bike)}</bdi></h2> ${status}
    <div class="stats">
      <div class="stat">فایل<b class="num">${nfiles}</b></div>
      <div class="stat">فیلد پرشده<b class="num">${c.filled}/${c.fields}</b></div>
      <div class="stat">خطا<b class="num" style="color:var(--err)">${c.errors}</b></div>
      <div class="stat">هشدار<b class="num" style="color:var(--warn)">${c.warnings}</b></div>
    </div>
    <div style="flex:1"></div>
    <button class="btn" onclick="exp('xlsx')">اکسل</button>
    <button class="btn" onclick="exp('json')">JSON</button>
    <button class="btn" onclick="exp('html')">نسخه چاپی</button>
    <button class="btn primary" onclick="copyPortal()">کپی برای پرتال</button>
  </div>
  <div class="tabs">
    ${tabBtn("stops", "۱. فایل‌ها و توقف‌ها")}
    ${tabBtn("map", "۲. نگاشت توقف‌ها به فرم")}
    ${tabBtn("form", "۳. فرم پرتال و ورودی دستی", c.missing ? `<span class="chip err cnt">${c.missing}</span>` : "")}
    ${tabBtn("check", "۴. کنترل و تأیید", errs.length ? `<span class="chip err cnt">${errs.length}</span>` : (warns.length ? `<span class="chip warn cnt">${warns.length}</span>` : ""))}
  </div>
  <div id="tabBody"></div>`;
  document.querySelectorAll(".tab").forEach(b => b.onclick = () => { S.tab = b.dataset.tab; render(); });
  ({stops: renderStops, map: renderMap, form: renderForm, check: renderCheck})[S.tab]();
}
const tabBtn = (k, t, extra = "") => `<button class="tab ${S.tab === k ? "on" : ""}" data-tab="${k}">${t}${extra}</button>`;
window.exp = fmt_ => {
  if (fmt_ === "html") window.open(`/api/export?fmt=html&bike=${encodeURIComponent(S.bike)}`, "_blank");
  else location.href = `/api/export?fmt=${fmt_}&bike=${encodeURIComponent(S.bike)}`;
};

// ---------------------------------------------------------------- ۱. فایل‌ها
function renderStops() {
  const files = S.data.files, names = Object.keys(files);
  if (!S.file || !files[S.file]) S.file = names[0];
  $("#tabBody").innerHTML = `
  <div class="files">
    <div class="flist">${names.map(n => {
      const f = files[n], ok = f.stops.filter(s => s.valid).length;
      return `<button data-f="${esc(n)}" class="${n === S.file ? "on" : ""}">
        <div class="fn">${esc(n)}</div>
        <div class="fl">${esc(f.tags.label)}</div>
        <div class="fl">${f.error ? `<span class="chip err">خطا</span>` : `${ok} توقف معتبر از ${f.stops.length}`}
          ${f.anomalies.length ? `<span class="chip warn">${f.anomalies.length} ناپیوستگی</span>` : ""}</div>
      </button>`; }).join("") || '<div class="hint">فایلی نیست. از «افزودن فایل آزمون» استفاده کنید.</div>'}</div>
    <div id="fileView"></div>
  </div>`;
  document.querySelectorAll(".flist [data-f]").forEach(b => b.onclick = () => { S.file = b.dataset.f; renderStops(); });
  if (S.file) renderFile(S.file);
}

async function renderFile(name) {
  const f = S.data.files[name], v = $("#fileView");
  const used = {};
  for (const [slot, a] of Object.entries(S.data.case.assign)) if (a && a.file === name) (used[a.stop] ||= []).push(slot);
  const slotLabel = k => (S.data.slots.find(s => s.key === k) || {}).label || k;
  const unit = (f.meta.source_type === "CSV") ? "N" : "V";
  v.innerHTML = `
  <div class="card">
    <div class="toolbar"><b class="ltr">${esc(name)}</b><span class="muted">${esc(f.tags.label)}</span><div class="sp"></div>
      <span class="hint">${f.meta.samples ? `${f.meta.samples.toLocaleString()} نمونه · ${fmt(f.meta.duration_s, 1)} ثانیه · ${f.meta.latitude ? `GPS ${f.meta.latitude}, ${f.meta.longitude}` : ""}` : ""}</span></div>
    ${f.error ? `<ul class="issues"><li class="error">${esc(f.error)}</li></ul>` : `
    <canvas id="chart"></canvas>
    <div class="legend"><span><i style="background:var(--speed)"></i>سرعت (km/h)</span>
      <span><i style="background:var(--front)"></i>لودسل جلو / دست (${unit})</span>
      <span><i style="background:var(--rear)"></i>لودسل عقب / پا (${unit})</span>
      <span><i style="background:#1e7d4f;height:10px;opacity:.25"></i>توقف معتبر</span>
      <span><i style="background:#b42318;height:10px;opacity:.25"></i>توقف نامعتبر</span></div>`}
  </div>
  <div class="card" style="padding:0">
    <table><thead><tr><th>#</th><th>ترمز</th><th>شروع (s)</th><th>V (km/h)</th><th>L (m)</th><th>Lc (m)</th>
      <th>amfdd</th><th>amax</th><th>نیرو (N)</th><th>وضعیت</th><th>استفاده در فرم</th></tr></thead>
    <tbody>${f.stops.map(s => `<tr class="${s.valid ? "" : "bad"}">
      <td class="num">${s.id}</td><td>${BR[s.brake]}</td><td class="num">${fmt(s.t_start, 1)}</td>
      <td class="num">${fmt(s.V)}</td><td class="num">${fmt(s.L)}</td><td class="num">${fmt(s.Lc)}</td>
      <td class="num">${fmt(s.amfdd)}</td><td class="num">${fmt(s.amax)}</td>
      <td class="num">${forceTxt(s)}</td>
      <td>${s.valid ? '<span class="chip ok">معتبر</span>' : '<span class="chip err">نامعتبر</span>'}
        ${(s.issues.concat(s.warnings)).map(t => `<div class="why">${esc(t)}</div>`).join("")}</td>
      <td>${(used[s.id] || []).map(k => `<div class="why">${esc(slotLabel(k))}</div>`).join("")}</td></tr>`).join("")
      || `<tr><td colspan="11" class="muted">توقف آزمونی در این فایل پیدا نشد${f.ignored ? ` (${f.ignored} ترمزگیری کوتاه/کم‌سرعت کنار گذاشته شد)` : ""}.</td></tr>`}
    </tbody></table>
    ${f.stops.some(s => s.force_front_N == null && s.force_rear_N == null && (s.force_front_raw != null || s.force_rear_raw != null))
      ? '<div class="hint" style="padding:8px 10px">* ولتاژ خام لودسل — ضریب کالیبراسیون در «تنظیمات» وارد نشده است.</div>' : ""}
  </div>
  ${f.anomalies.length ? `<div class="card"><b>ناپیوستگی‌های داده در این فایل</b><ul class="issues" style="margin-top:8px">${f.anomalies.map(a => `<li class="warning">${esc(a.text)}</li>`).join("")}</ul></div>` : ""}`;
  if (!f.error) {
    try {
      const c = await api(`/api/chart?bike=${encodeURIComponent(S.bike)}&file=${encodeURIComponent(name)}`);
      drawChart($("#chart"), c.chart, c.stops);
    } catch (e) { toast(e.message, true); }
  }
}
function forceTxt(s) {
  const p = [];
  if (s.force_front_N != null) p.push("جلو " + fmt(s.force_front_N, 1));
  else if (s.force_front_raw != null) p.push(`جلو ${fmt(s.force_front_raw, 4)} V*`);
  if (s.force_rear_N != null) p.push("عقب " + fmt(s.force_rear_N, 1));
  else if (s.force_rear_raw != null) p.push(`عقب ${fmt(s.force_rear_raw, 4)} V*`);
  return p.join("<br>") || "—";
}

function drawChart(cv, ch, stops) {
  const dpr = window.devicePixelRatio || 1, W = cv.clientWidth, H = cv.clientHeight;
  cv.width = W * dpr; cv.height = H * dpr;
  const g = cv.getContext("2d"); g.scale(dpr, dpr);
  const pad = {l: 44, r: 50, t: 10, b: 24};
  const t0 = ch.t[0], t1 = ch.t[ch.t.length - 1];
  const vmax = Math.max(70, ...ch.v);
  const fmax = Math.max(1e-6, ...ch.front, ...ch.rear) * 1.1;
  const X = t => pad.l + (t - t0) / (t1 - t0 || 1) * (W - pad.l - pad.r);
  const Yv = v => H - pad.b - v / vmax * (H - pad.t - pad.b);
  const Yf = f => H - pad.b - f / fmax * (H - pad.t - pad.b);
  g.font = "11px Tahoma"; g.direction = "ltr"; g.textAlign = "left"; g.fillStyle = "#5d6b7c"; g.strokeStyle = "#eef1f4";
  for (let v = 0; v <= vmax; v += 20) { g.beginPath(); g.moveTo(pad.l, Yv(v)); g.lineTo(W - pad.r, Yv(v)); g.stroke(); g.fillText(v, 8, Yv(v) + 4); }
  const step = Math.pow(10, Math.floor(Math.log10((t1 - t0) / 6)));
  for (let t = Math.ceil(t0 / step) * step; t <= t1; t += step * (((t1 - t0) / step) > 12 ? 5 : 1)) g.fillText(Math.round(t), X(t) - 6, H - 6);
  for (const s of stops) {
    g.fillStyle = s.valid ? "rgba(30,125,79,.13)" : "rgba(180,35,24,.12)";
    g.fillRect(X(s.t_start), pad.t, Math.max(2, X(s.t_end) - X(s.t_start)), H - pad.t - pad.b);
    g.fillStyle = s.valid ? "#1e7d4f" : "#b42318"; g.fillText("#" + s.id, X(s.t_start) + 2, pad.t + 12);
  }
  const line = (arr, Y, col, w) => { g.beginPath(); g.strokeStyle = col; g.lineWidth = w;
    arr.forEach((y, i) => { const x = X(ch.t[i]); i ? g.lineTo(x, Y(y)) : g.moveTo(x, Y(y)); }); g.stroke(); };
  line(ch.front, Yf, "#2c6aa0", 1.2); line(ch.rear, Yf, "#c2410c", 1.2); line(ch.v, Yv, "#1b2430", 1.6);
  g.fillStyle = "#5d6b7c"; g.fillText(ch.unit === "N" ? "N" : "V", W - pad.r + 8, pad.t + 10);
  g.fillText(fmt(fmax, ch.unit === "N" ? 0 : 3), W - pad.r + 6, Yf(fmax) + 22);
}

// ---------------------------------------------------------------- ۲. نگاشت
function renderMap() {
  const d = S.data, files = d.files, na = d.case.na || {};
  const groups = {};
  for (const s of d.slots) (groups[s.group] ||= []).push(s);
  const naKey = g => g === "type0" ? "comb" : g;
  const allStops = [];
  for (const [fn, f] of Object.entries(files)) for (const s of f.stops) allStops.push([fn, f, s]);
  const opt = (slot) => {
    const a = slot.assign;
    const compat = allStops.filter(([fn, f, s]) => compatible(slot, f.tags) && (s.brake === slot.brake || s.brake === "unknown"));
    const other = allStops.filter(x => !compat.includes(x));
    const o = ([fn, f, s]) => `<option value="${esc(fn)}|${s.id}" ${a && a.file === fn && a.stop === s.id ? "selected" : ""}>
      ${esc(fn)} · #${s.id} · ${BR[s.brake]} · V=${fmt(s.V)} · Lc=${fmt(s.Lc)} · amfdd=${fmt(s.amfdd)}${s.valid ? "" : " ✗ نامعتبر"}</option>`;
    return `<option value="">— انتخاب نشده —</option>
      <optgroup label="توقف‌های سازگار با این جایگاه">${compat.map(o).join("")}</optgroup>
      <optgroup label="سایر توقف‌ها (با احتیاط)">${other.map(o).join("")}</optgroup>`;
  };
  const vals = slot => {
    const a = slot.assign; if (!a) return '<span class="chip err">انتخاب نشده</span>';
    const f = files[a.file]; const s = f && f.stops.find(x => x.id === a.stop);
    if (!s) return '<span class="chip err">توقف پیدا نشد</span>';
    return `<span class="vals">V <b class="num">${fmt(s.V)}</b> · L <b class="num">${fmt(s.L)}</b> · Lc <b class="num">${fmt(s.Lc)}</b> · amfdd <b class="num">${fmt(s.amfdd)}</b> · amax <b class="num">${fmt(s.amax)}</b></span>
      ${a.auto ? `<span class="chip err">پیشنهاد خودکار — تأیید نشده</span> <button class="btn" data-confirm="${slot.key}" data-file="${esc(a.file)}" data-stop="${a.stop}">تأیید همین توقف</button>`
               : '<span class="chip ok">تأیید کارشناس</span>'}
      ${s.pre_brake_s > 0.5 ? `<span class="chip warn" title="کنترل ترمز پیش از شروع کاهش سرعت لمس شده">L از اولین نیرو: ${fmt(s.L_from_force)}</span>` : ""}
      ${s.valid ? "" : '<span class="chip err">نامعتبر</span>'}`;
  };
  $("#tabBody").innerHTML = `
  <div class="toolbar"><span class="hint">هر جایگاه یک توقف است که در یک بخش فرم پرتال ثبت می‌شود. سامانه فقط <b>پیشنهاد</b> می‌دهد
    (از روی نام فایل و لودسل فعال)؛ تا کارشناس هر جایگاه را انتخاب یا «تأیید» نکند، پرونده قابل تأیید نهایی نیست.
    برای آزمون داغ اتلاف حرارت، طبق استاندارد آخرین توقف چرخه گرم‌کردن پیشنهاد می‌شود.</span>
    <div class="sp"></div><button class="btn" id="resetAuto">بازنشانی همه به پیشنهاد خودکار</button></div>
  ${Object.entries(groups).map(([g, slots]) => `
  <div class="card group">
    <div class="ghead"><h4>${esc(d.groups[g])}</h4>
      ${g === "type0" ? `<label class="hint"><input type="checkbox" data-na="comb" ${na.comb ? "checked" : ""}> ترمزگیری همزمان کاربرد ندارد</label>`
        : `<label class="hint"><input type="checkbox" data-na="${g}" ${na[g] ? "checked" : ""}> کاربرد ندارد</label>`}
    </div>
    ${slots.map(s => (g === "type0" && s.brake === "combined" && na.comb) || (g !== "type0" && na[g]) ? "" : `
    <div class="slot"><div>${esc(s.label)}</div>
      <select data-slot="${s.key}">${opt(s)}</select>
      <div>${vals(s)}</div></div>`).join("")}
  </div>`).join("")}`;
  document.querySelectorAll("[data-slot]").forEach(el => el.onchange = () => {
    const [file, stop] = el.value ? el.value.split("|") : [null, null];
    post("/api/assign", {slot: el.dataset.slot, file, stop});
  });
  document.querySelectorAll("[data-na]").forEach(el => el.onchange = () => post("/api/na", {group: el.dataset.na, value: el.checked}));
  document.querySelectorAll("[data-confirm]").forEach(el => el.onclick = () =>
    post("/api/assign", {slot: el.dataset.confirm, file: el.dataset.file, stop: el.dataset.stop}));
  $("#resetAuto").onclick = () => { if (confirm("همه انتخاب‌های دستی به پیشنهاد خودکار برگردد؟")) post("/api/reset_auto", {}); };
}
function compatible(slot, tags) {
  const r = tags.role, c = slot.cond;
  if (c === "base") return slot.brake === "combined" ? r === "combined" : (r === "type0" || r === "fade_base");
  if (c === "fade_init") return r === "fade_base" || r === "type0" || r === "fade_heat";
  if (c === "fade_final") return r === "fade_heat";
  if (r !== "wet_test") return false;
  if ((c.startsWith("wet")) !== !!tags.wet) return false;
  return c.endsWith("_l") ? tags.loaded : (tags.unloaded || !tags.loaded);
}

// ---------------------------------------------------------------- ۳. فرم پرتال
const SELECTS = {
  water_front: ["", "خیر", "بله", "-"], water_rear: ["", "خیر", "بله", "-"],
};
function renderForm() {
  const r = S.data.result, man = S.data.case.manual || {}, fm = S.data.case.force_manual || {};
  const secs = {};
  for (const f of r.fields) (secs[f.section] ||= []).push(f);
  const onlyMissing = S.onlyMissing;
  $("#tabBody").innerHTML = `
  <div class="toolbar">
    <label class="hint"><input type="checkbox" id="onlyMissing" ${onlyMissing ? "checked" : ""}> فقط فیلدهای خالی</label>
    <span class="hint">فیلدهای زرد ورودی دستی‌اند و خودکار ذخیره می‌شوند. بقیه از فایل دستگاه یا فرمول‌های پرتال محاسبه شده‌اند و قابل تایپ نیستند.</span>
    <div class="sp"></div><button class="btn" id="copyAll">کپی همه فیلدها (جدول)</button>
  </div>
  ${Object.entries(secs).map(([sec, fs]) => {
    const rows = fs.filter(f => !onlyMissing || f.status === "missing");
    if (!rows.length) return "";
    return `<div class="card sec"><h4>${esc(sec)}</h4>${rows.map(f => fieldRow(f, man, fm)).join("")}</div>`;
  }).join("")}`;
  $("#onlyMissing").onchange = e => { S.onlyMissing = e.target.checked; renderForm(); };
  $("#copyAll").onclick = () => {
    const txt = r.fields.map(f => `${f.label}\t${f.value ?? ""}`).join("\n");
    navigator.clipboard.writeText(txt).then(() => toast("همه فیلدها کپی شد"));
  };
  document.querySelectorAll("[data-man]").forEach(el => el.onchange = () => post("/api/manual", {values: {[el.dataset.man]: el.value.trim()}}));
  document.querySelectorAll("[data-force]").forEach(el => el.onchange = () => {
    const [slot, side] = el.dataset.force.split("|");
    post("/api/force", {slot, side, value: el.value.trim() === "" ? null : Number(el.value)});
  });
  document.querySelectorAll("[data-copy]").forEach(el => el.onclick = () =>
    navigator.clipboard.writeText(el.dataset.copy).then(() => toast("کپی شد: " + el.dataset.copy)));
}
function isManual(f) { return f.source === "ورود دستی"; }
function fieldRow(f, man, fm) {
  let val;
  if (isManual(f)) {
    const cur = man[f.key] ?? "";
    if (SELECTS[f.key]) val = `<select data-man="${f.key}">${SELECTS[f.key].map(o => `<option ${o === cur ? "selected" : ""}>${o}</option>`).join("")}</select>`;
    else val = `<input data-man="${f.key}" value="${esc(cur)}" class="${f.kind === "text" ? "rtl" : ""}" placeholder="${f.status === "missing" ? "لازم است" : ""}">`;
  } else if (f.key.endsWith("_N") && !f.key.startsWith("t0_comb")) {
    const slot = f.key.slice(0, -2);
    const side = slot.includes("_r_") || slot === "t0_rear" ? "rear" : "front";
    const cur = (fm[slot] || {})[side];
    if (f.value !== null && (cur === undefined || cur === null)) val = `<div class="val">${esc(f.value)}</div>`;
    else val = `<input data-force="${slot}|${side}" value="${cur ?? ""}" placeholder="نیوتن — از RT Analysis">`;
  } else if (f.key === "t0_comb_N") {
    const fmm = fm["t0_comb"] || {};
    val = f.value !== null && fmm.front == null ? `<div class="val">${esc(f.value)}</div>` :
      `<div style="display:flex;gap:4px"><input data-force="t0_comb|front" value="${fmm.front ?? ""}" placeholder="دست"><input data-force="t0_comb|rear" value="${fmm.rear ?? ""}" placeholder="پا"></div>`;
  } else {
    const cls = f.kind === "verdict" ? (f.value === "تایید" ? "verdict-ok" : f.value === "مردود" ? "verdict-bad" : "") : "";
    val = `<div class="val ${cls}">${f.value === null ? '<span class="muted">—</span>' : esc(f.value)}</div>`;
  }
  const copy = f.value !== null && f.value !== "" ? `<button class="copy" title="کپی" data-copy="${esc(f.value)}">⧉</button>` : "<span></span>";
  return `<div class="frow ${f.status === "missing" ? "missing" : ""}" title="${esc(f.note || "")}">
    <div class="lab">${esc(f.label)}${f.note ? ' <span class="chip warn">!</span>' : ""}</div>${val}
    <div class="unit">${esc(f.unit)}</div><div class="src" title="${esc(f.source)}">${esc(f.source)}</div>${copy}</div>`;
}

// ---------------------------------------------------------------- ۴. کنترل و تأیید
function renderCheck() {
  const d = S.data, r = d.result, a = d.case.approved;
  const errs = r.issues.filter(i => i.level === "error"), warns = r.issues.filter(i => i.level === "warning");
  $("#tabBody").innerHTML = `
  <div class="approve">
    <div class="card">
      <h4 style="margin-top:0">کنترل‌های منطقی</h4>
      ${errs.length ? `<p class="hint">تا وقتی خطا باز است، سامانه اجازه تأیید و ثبت نمی‌دهد. عدد اشتباه از عدد ثبت‌نشده خطرناک‌تر است.</p>` : `<p class="hint">هیچ خطای بازی نیست. هشدارها را بخوانید و در صورت قبول، تأیید کنید.</p>`}
      <ul class="issues">${errs.concat(warns).map(i => `<li class="${i.level}"><span class="w">${esc(i.where)}:</span>${esc(i.text)}</li>`).join("") || '<li class="hint">—</li>'}</ul>
    </div>
    <div>
      <div class="card">
        <h4 style="margin-top:0">تأیید نهایی مدیر فنی</h4>
        ${a ? `<p>تأیید شده توسط <b>${esc(a.by)}</b> در <span class="num">${esc(a.at)}</span>
          ${r.approval_valid ? '<span class="chip ok">معتبر</span>' : '<span class="chip err">باطل — داده‌ها بعد از تأیید تغییر کرده‌اند</span>'}</p>
          <button class="btn" id="unapprove">لغو تأیید</button>` : `
          <p class="hint">با تأیید، اثرانگشت داده‌ها (هش فایل‌های RUN + نگاشت + ورودی‌ها + خروجی) ثبت می‌شود.
            هر تغییری بعد از آن، تأیید را باطل می‌کند.</p>
          <div style="display:flex;gap:8px"><input id="apName" placeholder="نام و نام خانوادگی مدیر فنی" style="flex:1;padding:6px 8px;border:1px solid var(--line);border-radius:6px">
          <button class="btn primary" id="approve" ${r.ready ? "" : "disabled"}>تأیید نتایج</button></div>`}
        <p class="hint" style="margin-top:12px">اثرانگشت فعلی: <span class="ltr">${esc(r.fingerprint.slice(0, 24))}…</span></p>
      </div>
      <div class="card">
        <h4 style="margin-top:0">خروجی</h4>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button class="btn primary" onclick="exp('xlsx')">اکسل کامل (فرم + توقف‌ها + ردپا)</button>
          <button class="btn" onclick="exp('json')">JSON برای اتصال به پرتال</button>
          <button class="btn" onclick="exp('html')">نسخه چاپی</button></div>
        <p class="hint">خروجی قبل از تأیید با برچسب «پیش‌نویس» ذخیره می‌شود.</p>
      </div>
      <div class="card"><h4 style="margin-top:0">ردپای تغییرات پرونده</h4>
        <div class="audit">${d.audit.slice().reverse().map(x => `<div><span class="num muted">${esc(x.at)}</span> — ${esc(x.user || "")} ${esc(x.action)}</div>`).join("") || "—"}</div></div>
    </div>
  </div>`;
  const ap = $("#approve"); if (ap) ap.onclick = () => post("/api/approve", {name: $("#apName").value});
  const un = $("#unapprove"); if (un) un.onclick = () => { if (confirm("تأیید لغو شود؟")) post("/api/unapprove", {}); };
}

// ---------------------------------------------------------------- تنظیمات
const SET_FIELDS = [
  ["operator", "نام کارشناس (برای ردپا)", "text"],
  ["tests_dir", "پوشه فایل‌های آزمون", "text"],
  ["vp", "سرعت توصیه‌شده آزمون Vp (km/h)", "number"],
  ["category", "دسته وسیله نقلیه", "cat"],
  ["combined_mode", "حد ترمزگیری همزمان", "comb"],
  ["front_channel", "شماره ورودی آنالوگ لودسل جلو (دست)", "number"],
  ["rear_channel", "شماره ورودی آنالوگ لودسل عقب (پا)", "number"],
  ["cal_front_cert", "گواهی کالیبراسیون لودسل جلو", "cert"],
  ["cal_front_gain", "ضریب کالیبراسیون لودسل جلو (N بر V)", "number"],
  ["cal_front_offset", "آفست لودسل جلو (N)", "number"],
  ["cal_rear_cert", "گواهی کالیبراسیون لودسل عقب", "cert"],
  ["cal_rear_gain", "ضریب کالیبراسیون لودسل عقب (N بر V)", "number"],
  ["cal_rear_offset", "آفست لودسل عقب (N)", "number"],
  ["v_warn", "هشدار انحراف سرعت از Vp (km/h)", "number"],
  ["v_block", "توقف ثبت در انحراف سرعت (km/h)", "number"],
  ["l_start", "نقطه شروع مسافت توقف L", "lstart"],
  ["force_zero", "روش صفر نیروی لودسل", "fzero"],
  ["u_decel", "عدم قطعیت شتاب منفی (m/s²)", "number"],
  ["u_distance", "عدم قطعیت مسافت (m)", "number"],
  ["u_speed", "عدم قطعیت سرعت (km/h)", "number"],
  ["rest_front_N", "نیروی سکون لودسل دست در RT (N)", "number"],
  ["rest_rear_N", "نیروی سکون لودسل پا در RT (N)", "number"],
];
async function openSettings() {
  const j = await api("/api/settings"), s = j.settings;
  $("#settingsForm").innerHTML = SET_FIELDS.map(([k, lab, t]) => {
    let inp;
    if (t === "cat") inp = `<select data-k="${k}">${Object.entries(j.categories).map(([ck, cl]) => `<option value="${ck}" ${s[k] === ck ? "selected" : ""}>${esc(cl)}</option>`).join("")}</select>`;
    else if (t === "comb") inp = `<select data-k="${k}"><option value="loaded_alt" ${s[k] === "loaded_alt" ? "selected" : ""}>۵٫۸ m/s² و ۲۹٫۹۵ m (یادآوری ۲ — روال فعلی آزمایشگاه)</option><option value="table" ${s[k] === "table" ? "selected" : ""}>جدول الف-۳ (۵٫۱ m/s²، k=132)</option></select>`;
    else if (t === "lstart") inp = `<select data-k="${k}">
      <option value="vp" ${(s[k] || "vp") === "vp" ? "selected" : ""}>از رسیدن سرعت به Vp (۶۰) — روال آزمایشگاه</option>
      <option value="decel" ${s[k] === "decel" ? "selected" : ""}>از شروع کاهش سرعت (نسخه ۲٫۱)</option>
      <option value="force" ${s[k] === "force" ? "selected" : ""}>از اولین نیروی لودسل (نسخه ۲٫۰)</option></select>`;
    else if (t === "fzero") inp = `<select data-k="${k}">
      <option value="lab" ${(s[k] || "lab") === "lab" ? "selected" : ""}>مثل نرم‌افزار Race Technology آزمایشگاه (منطبق با گزارش‌ها)</option>
      <option value="file" ${s[k] === "file" ? "selected" : ""}>صفر از حالت بی‌باری هر فایل (نیروی خالص)</option></select>`;
    else if (t === "cert") inp = `<select data-k="${k}"><option value="">— بدون اصلاح گواهی —</option>${Object.values(j.certs).map(c =>
      `<option value="${c.key}" ${s[k] === c.key ? "selected" : ""}>${esc(c.label)} · ${esc(c.cert_no)}${c.expired ? " ⚠ منقضی" : ""}</option>`).join("")}</select>`;
    else inp = `<input data-k="${k}" type="${t}" step="any" value="${s[k] ?? ""}" class="${t === "number" ? "ltr" : ""}">`;
    return `<label>${lab}</label>${inp}`;
  }).join("");
  const cs = Object.values(j.certs);
  $("#calHint").innerHTML = `<b>گواهی‌ها</b> (پارس صحت آزمون، صدور ۱۴۰۴/۱۰/۲۰، اعتبار تا ۱۴۰۵/۱۰/۲۰):
    ${cs.map(c => `${esc(c.cert_no)} ${c.expired ? '<span class="chip err">منقضی</span>' : `<span class="chip ok">${c.days_left} روز اعتبار</span>`}`).join(" · ")}
    <br>گواهی خطای «نمایشگر» لودسل را نسبت به وزنه مرجع اصلاح می‌کند (حدود ۰٫۱٪). <b>ضریب تبدیل ولتاژ دیتالاگر به نیرو در گواهی نیست</b>
    و باید یک بار با ابزار زیر ساخته شود. تا ضریب وارد نشود، نیرو خالی می‌ماند یا باید دستی نوشته شود — سامانه عدد حدسی نمی‌سازد.
    <div class="card" style="margin-top:10px;padding:10px">
      <b>ساخت ضریب از یک فایل RUN</b>
      <ol class="hint" style="margin:6px 0">
        <li>دیتالاگر را روشن کنید و ضبط را شروع کنید (موتور ساکن).</li>
        <li>اهرم/پدال را ۳ بار، هر بار با نیروی متفاوت (مثلاً ۲۰، ۵۰ و ۷۰ نیوتن)، حداقل ۳ ثانیه ثابت نگه دارید و عدد نیرو را یادداشت کنید.</li>
        <li>فایل را در پوشه موتورسیکلت بگذارید، اینجا انتخاب کنید و اعداد نمایشگر را به همان ترتیب بنویسید.</li>
      </ol>
      <div class="form">
        <label>فایل RUN</label><select id="calRun">${j.run_files.map(r => `<option>${esc(r)}</option>`).join("")}</select>
        <label>لودسل</label><select id="calSide"><option value="front">جلو (دست)</option><option value="rear">عقب</option></select>
        <label>واحد نیروها</label><select id="calUnit"><option value="N">نیوتن (N)</option><option value="kgf">کیلوگرم‌نیرو (kgf)</option></select>
        <label>نیروها به ترتیب فشارها (با کاما)</label><input id="calReadings" class="ltr" placeholder="20, 50, 70">
      </div>
      <div style="display:flex;gap:8px;margin-top:8px"><button class="btn" id="calTry">محاسبه</button><button class="btn primary" id="calSave" disabled>ثبت این ضریب</button></div>
      <div id="calOut" class="hint"></div>
    </div>`;
  const calBody = save => ({run: $("#calRun").value, side: $("#calSide").value, unit: $("#calUnit").value, save,
    readings: $("#calReadings").value.split(/[,،\s]+/).filter(Boolean).map(Number)});
  $("#calTry").onclick = async () => {
    try {
      const r = (await api("/api/calibrate", calBody(false))).calibration;
      $("#calOut").innerHTML = `ضریب <b class="num">${fmt(r.gain, 1)}</b> N/V · آفست <b class="num">${fmt(r.offset, 2)}</b> N<br>` +
        r.points.map(p => `ثانیه ${p.t} (${p.dur} s): ${fmt(p.volt, 5)} V ← ${p.display_kgf} ${p.unit === "N" ? "N" : "kgf"} · خطای برازش ${fmt(p.resid_pct)}٪ · نوسان ${p.spread_pct}٪${p.unsteady ? ' <span class="chip warn">فشار ثابت نبوده</span>' : ""}`).join("<br>");
      $("#calSave").disabled = false;
    } catch (e) { $("#calOut").textContent = e.message; $("#calSave").disabled = true; }
  };
  $("#calSave").onclick = async () => {
    try { await api("/api/calibrate", calBody(true)); toast("ضریب ثبت شد"); openSettings(); }
    catch (e) { toast(e.message, true); }
  };
  /* چرخ ماوس روی کادر عددی، عدد را عوض نکند (این اشتباه یک بار شماره کانال لودسل را خراب کرده بود) */
  document.querySelectorAll('#settingsForm input[type=number]').forEach(el => el.addEventListener("wheel", e => el.blur(), {passive: true}));
  $("#mSettings").classList.add("on");
}
$("#btnSettings").onclick = () => openSettings().catch(e => toast(e.message, true));
$("#btnPortal").onclick = async () => {
  try {
    const src = await (await fetch("/static/portal_fill.js")).text();
    const code = src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/\n\s*/g, " ");
    $("#bmLink").href = "javascript:" + encodeURIComponent(code);
    $("#bmLink").onclick = e => { e.preventDefault(); toast("این دکمه را روی نوار بوک‌مارک بکشید، اینجا کلیک نکنید", true); };
    $("#mPortal").classList.add("on");
  } catch (e) { toast(e.message, true); }
};
window.copyPortal = async () => {
  try {
    const j = await api("/api/portal_fill?bike=" + encodeURIComponent(S.bike));
    await navigator.clipboard.writeText(JSON.stringify(j));
    toast(`${Object.keys(j.values).length} فیلد کپی شد${j.approval_valid ? "" : " (پیش‌نویس — تأیید نشده)"}`);
  } catch (e) { toast(e.message, true); }
};
$("#saveSettings").onclick = async () => {
  const body = {};
  document.querySelectorAll("#settingsForm [data-k]").forEach(el => {
    const v = el.value.trim();
    body[el.dataset.k] = el.type === "number" ? (v === "" ? null : Number(v)) : v;
  });
  try { await api("/api/settings", body); $("#mSettings").classList.remove("on"); toast("تنظیمات ذخیره شد"); await loadBikes(); if (S.bike) openBike(S.bike); }
  catch (e) { toast(e.message, true); }
};
document.querySelectorAll("[data-close]").forEach(b => b.onclick = () => b.closest(".modal").classList.remove("on"));

// ---------------------------------------------------------------- بارگذاری فایل
$("#btnUpload").onclick = () => { $("#upBike").value = S.bike || ""; $("#upLog").innerHTML = ""; $("#mUpload").classList.add("on"); };
$("#pick").onclick = () => $("#fileInput").click();
$("#fileInput").onchange = e => uploadFiles(e.target.files);
const drop = $("#drop");
drop.ondragover = e => { e.preventDefault(); drop.classList.add("on"); };
drop.ondragleave = () => drop.classList.remove("on");
drop.ondrop = e => { e.preventDefault(); drop.classList.remove("on"); uploadFiles(e.dataTransfer.files); };
async function uploadFiles(list) {
  const bike = $("#upBike").value.trim();
  if (!bike) return toast("اول نام پوشه موتورسیکلت را بنویسید", true);
  for (const f of list) {
    const r = await fetch(`/api/upload?bike=${encodeURIComponent(bike)}&name=${encodeURIComponent(f.name)}`, {method: "POST", body: f});
    const j = await r.json().catch(() => ({}));
    $("#upLog").innerHTML += `<div>${r.ok ? "✔" : "✘"} ${esc(f.name)} ${j.error ? "— " + esc(j.error) : ""}</div>`;
  }
  await loadBikes(); openBike(bike);
}

loadBikes().catch(e => toast(e.message, true));
