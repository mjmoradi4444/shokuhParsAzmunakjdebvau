/* صفحه مدیر (نسخه ۴): وضعیت پرونده‌ها، انتخاب‌های دستی، کنترل اصالت، گزارش پرتال، بازکردن پرونده، تنظیمات */
let M = {cases: [], open: null};
const tok = sessionStorage.getItem("brake_v4_mgr"); if (tok) HEAD["X-Manager-Token"] = tok;

async function start() {
  const st = await api("/api/manager/status");
  $("#ver").textContent = "نسخه " + st.version;
  if (!st.logged_in) return showLogin(st.has_pin);
  $("#mgrMain").style.display = ""; loadCases();
}
function showLogin(hasPin) {
  $("#login").style.display = "";
  $("#loginTitle").textContent = hasPin ? "ورود مدیر" : "تعیین رمز مدیر (اولین بار)";
  $("#loginHint").textContent = hasPin ? "رمز مدیر را وارد کنید." : "رمزی حداقل ۴ کاراکتری انتخاب کنید. این رمز برای بازکردن پرونده‌های قفل‌شده و تغییر تنظیمات لازم است.";
  $("#pin").focus();
}
$("#loginBtn").onclick = async () => {
  try {
    const j = await api("/api/manager/login", {pin: $("#pin").value});
    HEAD["X-Manager-Token"] = j.token; try { sessionStorage.setItem("brake_v4_mgr", j.token); } catch (_) {}
    $("#login").style.display = "none"; $("#mgrMain").style.display = ""; loadCases();
  } catch (e) { toast(e.message, true); }
};
$("#pin").onkeydown = e => { if (e.key === "Enter") $("#loginBtn").click(); };

const stChip = c => c.new ? '<span class="chip mute">باز نشده</span>' : c.error ? '<span class="chip err">خطا</span>'
  : c.locked ? (c.lock_valid ? '<span class="chip ok">ثبت نهایی</span>' : '<span class="chip err">ثبت باطل‌شده</span>')
  : c.ready ? '<span class="chip warn">آماده ثبت</span>' : '<span class="chip mute">در حال تکمیل</span>';
async function loadCases() {
  $("#cases").innerHTML = '<tr><td colspan="8" class="muted">در حال محاسبه…</td></tr>';
  try { M.cases = (await api("/api/manager/cases")).cases; }
  catch (e) { if (e.login) return location.reload(); return toast(e.message, true); }
  const c = M.cases.filter(x => !x.new);
  $("#kpi").innerHTML = `
    <div class="stat">پرونده<b class="num">${c.length}</b></div>
    <div class="stat">ثبت نهایی<b class="num">${c.filter(x => x.locked && x.lock_valid).length}</b></div>
    <div class="stat">انتخاب دستی توقف<b class="num" style="color:var(--warn)">${c.reduce((n, x) => n + (x.overrides || []).length, 0)}</b></div>
    <div class="stat">خطای اصالت فایل<b class="num" style="color:var(--err)">${c.reduce((n, x) => n + (x.integrity_errors || []).length, 0)}</b></div>
    <div class="stat">مغایرت با پرتال<b class="num" style="color:var(--err)">${c.reduce((n, x) => n + ((x.last_report || {}).discrepancies || []).length, 0)}</b></div>`;
  $("#cases").innerHTML = M.cases.map(x => `<tr data-b="${esc(x.bike)}" class="${M.open === x.bike ? "sel" : ""}" style="cursor:pointer">
    <td><bdi dir="ltr"><b>${esc(x.bike)}</b></bdi></td><td>${stChip(x)}</td>
    <td>${x.locked ? `${esc(x.locked.by)}<div class="hint num">${esc(x.locked.at)}</div>` : "—"}</td>
    <td>${(x.integrity || []).map(k => `<span title="${esc(k.name + ": " + k.text)}">${k.ok ? "✔" : "✘"}</span>`).join(" ") || "—"}</td>
    <td class="num">${(x.overrides || []).length || "—"}</td>
    <td class="num">${x.counts ? x.counts.errors : "—"}</td>
    <td>${x.last_report ? `${x.last_report.discrepancies.length ? `<span class="chip err">${x.last_report.discrepancies.length} مغایرت</span>` : '<span class="chip ok">منطبق</span>'}<div class="hint">سفارش ${esc(x.last_report.order || "؟")}</div>` : '<span class="muted">ارسال نشده</span>'}</td>
    <td class="num hint">${esc(x.updated || "")}</td></tr>`).join("");
  document.querySelectorAll("#cases [data-b]").forEach(tr => tr.onclick = () => openCase(tr.dataset.b));
  if (M.open) openCase(M.open);
}
async function openCase(bike) {
  M.open = bike;
  document.querySelectorAll("#cases [data-b]").forEach(tr => tr.classList.toggle("sel", tr.dataset.b === bike));
  const x = M.cases.find(c => c.bike === bike) || {};
  if (x.new) { $("#detail").innerHTML = `<div class="card"><b>${esc(bike)}</b> — کارشناس هنوز این پرونده را باز نکرده است (${x.files} فایل).</div>`; return; }
  let d; try { d = await api("/api/manager/case?bike=" + encodeURIComponent(bike)); } catch (e) { return toast(e.message, true); }
  const li = (lvl, t) => `<li class="${lvl}">${t}</li>`;
  $("#detail").innerHTML = `<div class="card">
    <div class="toolbar"><h3 style="margin:0"><bdi dir="ltr">${esc(bike)}</bdi></h3>${stChip(d)}<div class="sp"></div>
      <a class="btn" target="_blank" href="/api/export?fmt=html&bike=${encodeURIComponent(bike)}">نسخه چاپی</a>
      <a class="btn" href="/api/export?fmt=xlsx&bike=${encodeURIComponent(bike)}">اکسل کامل</a></div>
    <div class="checks">${d.integrity.map(c => `<div class="check ${c.ok ? "ok" : "no"}"><b>${c.ok ? "✔" : "✘"} ${esc(c.name)}</b>${esc(c.text)}</div>`).join("")}</div>
    ${d.integrity_errors.length ? `<div class="msec">خطاهای اصالت فایل</div><ul class="issues">${d.integrity_errors.map(i => li("error", esc(i.text))).join("")}</ul>` : ""}
    <div class="msec">انتخاب دستی توقف (برخلاف قاعده سامانه)</div>
    ${d.overrides.length ? `<ul class="issues">${d.overrides.map(o => li("warning", `<b>${esc(o.label)}</b>: ${esc(o.file)} #${o.stop}
      ${o.system ? ` (سامانه: ${esc(o.system.file)} #${o.system.stop})` : ""} — دلیل: «${esc(o.reason)}» — ${esc(o.by)} · <span class="num">${esc(o.at)}</span>`)).join("")}</ul>` : '<p class="hint">ندارد — همه توقف‌ها با قاعده ثابت سامانه انتخاب شده‌اند.</p>'}
    ${d.na.length ? `<div class="msec">آزمون‌های «انجام نشده»</div><p class="hint">${d.na.map(esc).join("، ")}</p>` : ""}
    <div class="msec">گزارش‌های پرتال</div>
    ${d.portal_reports.length ? d.portal_reports.slice().reverse().map(p => `<div class="card" style="padding:8px 12px;margin-bottom:8px">
      <span class="num">${esc(p.at)}</span> · سفارش <b>${esc(p.order || "؟")}</b> · پر شد ${p.filled} · از قبل همین ${p.same} ·
      ${p.discrepancies.length ? `<b style="color:var(--err)">${p.discrepancies.length} مغایرت</b>` : '<span style="color:var(--ok)">بدون مغایرت</span>'}
      ${p.discrepancies.length ? `<table class="rt" style="margin-top:6px"><thead><tr><th>فیلد</th><th>عدد قبلی پرتال</th><th>عدد سامانه</th></tr></thead><tbody>
        ${p.discrepancies.map(q => `<tr><td>${esc(q.label || q.name)}</td><td class="num" style="color:var(--err)">${esc(q.portal)}</td><td class="num">${esc(q.system)}</td></tr>`).join("")}</tbody></table>` : ""}</div>`).join("")
      : '<p class="hint">هنوز از پرتال گزارشی نرسیده است.</p>'}
    ${d.unlocks.length ? `<div class="msec">سابقه بازکردن پرونده</div><ul class="issues">${d.unlocks.map(u => li("info", `${esc(u.by)} · <span class="num">${esc(u.at)}</span> — ${esc(u.reason)}`)).join("")}</ul>` : ""}
    ${d.locked ? `<div class="msec">بازکردن پرونده قفل‌شده</div>
      <div class="form"><label>نام مدیر</label><input id="unName"><label>دلیل</label><input id="unReason" placeholder="مثلاً: فایل آزمون خیس اشتباه بود؛ آزمون تکرار شد"></div>
      <button class="btn" id="unlock" style="margin-top:8px">بازکردن پرونده</button>` : ""}
    <details><summary>ردپای کامل پرونده (${d.audit.length})</summary><div class="audit">${d.audit.slice().reverse().map(a =>
      `<div><span class="num muted">${esc(a.at)}</span> — ${esc(a.user || "")} ${esc(a.action)}</div>`).join("")}</div></details>
  </div>`;
  const ub = $("#unlock"); if (ub) ub.onclick = async () => {
    try { await api("/api/manager/unlock", {bike, name: $("#unName").value, reason: $("#unReason").value}); toast("پرونده باز شد"); loadCases(); }
    catch (e) { toast(e.message, true); }
  };
}
$("#refresh").onclick = loadCases;
$("#btnSettings").onclick = () => openSettings().catch(e => toast(e.message, true));
$("#btnPin").onclick = async () => {
  const p = prompt("رمز جدید مدیر (حداقل ۴ کاراکتر):"); if (!p) return;
  try { await api("/api/manager/pin", {pin: p}); toast("رمز مدیر عوض شد"); } catch (e) { toast(e.message, true); }
};

const SET_FIELDS = [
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
  ["track_lat", "عرض جغرافیایی مرکز پیست", "number"],
  ["track_lon", "طول جغرافیایی مرکز پیست", "number"],
  ["track_radius_m", "شعاع مجاز محل ضبط فایل (متر)", "number"],
];
async function openSettings() {
  const j = await api("/api/manager/settings"), s = j.settings;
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
      const r = (await api("/api/manager/calibrate", calBody(false))).calibration;
      $("#calOut").innerHTML = `ضریب <b class="num">${fmt(r.gain, 1)}</b> N/V · آفست <b class="num">${fmt(r.offset, 2)}</b> N<br>` +
        r.points.map(p => `ثانیه ${p.t} (${p.dur} s): ${fmt(p.volt, 5)} V ← ${p.display_kgf} ${p.unit === "N" ? "N" : "kgf"} · خطای برازش ${fmt(p.resid_pct)}٪ · نوسان ${p.spread_pct}٪${p.unsteady ? ' <span class="chip warn">فشار ثابت نبوده</span>' : ""}`).join("<br>");
      $("#calSave").disabled = false;
    } catch (e) { $("#calOut").textContent = e.message; $("#calSave").disabled = true; }
  };
  $("#calSave").onclick = async () => {
    try { await api("/api/manager/calibrate", calBody(true)); toast("ضریب ثبت شد"); openSettings(); }
    catch (e) { toast(e.message, true); }
  };
  /* چرخ ماوس روی کادر عددی، عدد را عوض نکند (این اشتباه یک بار شماره کانال لودسل را خراب کرده بود) */
  document.querySelectorAll('#settingsForm input[type=number]').forEach(el => el.addEventListener("wheel", e => el.blur(), {passive: true}));
  $("#mSettings").classList.add("on");
}
$("#saveSettings").onclick = async () => {
  const body = {};
  document.querySelectorAll("#settingsForm [data-k]").forEach(el => {
    const v = el.value.trim();
    body[el.dataset.k] = el.type === "number" ? (v === "" ? null : Number(v)) : v;
  });
  try { await api("/api/manager/settings", body); $("#mSettings").classList.remove("on"); toast("تنظیمات ذخیره شد"); loadCases(); }
  catch (e) { toast(e.message, true); }
};

start().catch(e => toast(e.message, true));
