/* صفحه مدیر (نسخه ۴): وضعیت پرونده‌ها، انتخاب‌های دستی، کنترل اصالت، گزارش پرتال، بازکردن پرونده، تنظیمات */
let M = {cases: [], open: null};
const NA_FA = {comb: "ترمزگیری همزمان", wet: "همه آزمون‌های ترمز خیس", fade: "همه آزمون‌های اتلاف حرارت",
  wet_u_f: "ترمز خیس بدون بار جلو", wet_u_r: "ترمز خیس بدون بار عقب", wet_l_f: "ترمز خیس تحت بار جلو", wet_l_r: "ترمز خیس تحت بار عقب",
  fade_f: "اتلاف حرارت جلو", fade_r: "اتلاف حرارت عقب"};
$("#navCases").innerHTML = ICON.list + "پرونده‌ها"; $("#navPhone").innerHTML = ICON.phone + "دسترسی گوشی کارشناسان";
$("#navSettings").innerHTML = ICON.settings + "تنظیمات و کالیبراسیون"; $("#navPin").innerHTML = ICON.key + "تغییر رمز مدیر";
$("#navExpert").innerHTML = ICON.edit + "صفحه کارشناس"; $("#refresh").innerHTML = ICON.refresh;
$("#bottomnav").innerHTML = `<button class="on" onclick="scrollTo(0,0)">${ICON.list}پرونده‌ها</button><button id="bnPhone">${ICON.phone}گوشی‌ها</button>
  <button id="bnSet">${ICON.settings}تنظیمات</button><button onclick="location.href='/'">${ICON.edit}کارشناس</button>`;
$("#navCases").onclick = () => scrollTo(0, 0);
document.addEventListener("click", e => { const m = e.target.closest(".modal"); if (m && (e.target === m || e.target.closest("[data-close]"))) m.classList.remove("on"); });
const tok = sessionStorage.getItem("brake_v4_mgr"); if (tok) HEAD["X-Manager-Token"] = tok;

let needCode = false;
async function start() {
  let st;
  try { st = await api("/api/manager/status"); }
  catch (e) { if (e.access) return showCode(); throw e; }
  needCode = false;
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
function showCode() {
  // صفحه مدیر از راه وای‌فای (نه روی خود رایانه سامانه): اول کد ورود گوشی، بعد رمز مدیر
  needCode = true;
  $("#login").style.display = "";
  $("#loginTitle").textContent = "کد ورود گوشی";
  $("#loginHint").textContent = "این صفحه از راه شبکه باز شده است. اول کد ورود گوشی را بزنید، بعد رمز مدیر را. روی خود رایانه سامانه (آدرس 127.0.0.1) کد لازم نیست.";
  $("#pin").value = ""; $("#pin").focus();
}
$("#loginBtn").onclick = async () => {
  if (needCode) {
    try {
      const c = $("#pin").value.trim();
      await api("/api/access", {code: c});
      lsSet("brake_lan_code", c); HEAD["X-Access-Code"] = c;
      $("#login").style.display = "none"; $("#pin").value = ""; start();
    } catch (e) { toast(e.message, true); }
    return;
  }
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
  const st = (l, v, col) => `<div class="stat ${v ? "hot" : "zero"}"><div class="l">${l}${v && col ? '<span class="dot" style="background:' + col + '"></span>' : ""}</div><div class="v num">${v}</div></div>`;
  $("#kpi").innerHTML = st("پرونده", c.length) + st("ثبت نهایی", c.filter(x => x.locked && x.lock_valid).length)
    + st("انتخاب دستی توقف", c.reduce((n, x) => n + (x.overrides || []).length, 0), "var(--warn)")
    + st("خطای اصالت فایل", c.reduce((n, x) => n + (x.integrity_errors || []).length, 0), "var(--err)")
    + st("مغایرت با پرتال", c.reduce((n, x) => n + ((x.last_report || {}).discrepancies || []).length, 0), "var(--err)");
  $("#cases").innerHTML = M.cases.map(x => `<tr data-b="${esc(x.bike)}" class="${M.open === x.bike ? "sel" : ""}" style="cursor:pointer">
    <td><bdi dir="ltr"><b>${esc(x.bike)}</b></bdi></td><td>${stChip(x)}</td>
    <td>${x.locked ? `${esc(x.locked.by)}<div class="hint num">${esc(x.locked.at.replace("T", " · ").slice(0, 18))}</div>` : "—"}</td>
    <td>${x.integrity ? (x.integrity.every(k => k.ok) ? '<span class="chip ok">سالم</span>' : `<span class="chip err">${x.integrity.filter(k => !k.ok).length} مورد</span>`) : "—"}</td>
    <td class="num">${(x.overrides || []).length ? `<span class="chip warn">${x.overrides.length}</span>` : "—"}</td>
    <td>${x.entries ? `<span class="hint">گوشی ${x.entries.mobile || 0} · رایانه ${x.entries.desktop || 0}</span>` : "—"}</td>
    <td>${x.last_report ? `${x.last_report.discrepancies.length ? `<span class="chip err">${x.last_report.discrepancies.length} مغایرت</span>` : '<span class="chip ok">منطبق</span>'}<div class="hint">سفارش ${esc(x.last_report.order || "؟")}</div>` : '<span class="muted">ارسال نشده</span>'}</td>
    <td class="num hint">${esc((x.updated || "").replace("T", " · ").slice(0, 18))}</td></tr>`).join("");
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
    <div class="card-h"><h2><bdi dir="ltr">${esc(bike)}</bdi></h2>${stChip(d)}<div class="sp"></div>
      <a class="btn" target="_blank" href="/api/export?fmt=html&bike=${encodeURIComponent(bike)}">نسخه چاپی</a>
      <a class="btn" href="/api/export?fmt=xlsx&bike=${encodeURIComponent(bike)}">اکسل کامل</a></div>
    <div class="checks">${d.integrity.map(c => `<div class="check ${c.ok ? "ok" : "no"}"><b>${c.ok ? "✔" : "✘"} ${esc(c.name)}</b>${esc(c.text)}</div>`).join("")}</div>
    ${d.integrity_errors.length ? `<div class="msec">خطاهای اصالت فایل</div><ul class="issues">${d.integrity_errors.map(i => li("error", esc(i.text))).join("")}</ul>` : ""}
    <div class="msec">انتخاب دستی توقف (برخلاف قاعده سامانه)</div>
    ${d.overrides.length ? `<ul class="issues">${d.overrides.map(o => li("warning", `<b>${esc(o.label)}</b>: ${esc(o.file)} #${o.stop}
      ${o.system ? ` (سامانه: ${esc(o.system.file)} #${o.system.stop})` : ""} — دلیل: «${esc(o.reason)}» — ${esc(o.by)} · <span class="num">${esc(o.at)}</span>`)).join("")}</ul>` : '<p class="hint">ندارد — همه توقف‌ها با قاعده ثابت سامانه انتخاب شده‌اند.</p>'}
    <div class="msec">ورود اطلاعات روز آزمون</div>
    <p class="hint">${d.entries.mobile || 0} مورد با گوشی کنار پیست${d.entries.offline ? ` (${d.entries.offline} مورد بدون اینترنت ثبت و بعداً ارسال شده)` : ""} · ${d.entries.desktop || 0} مورد پشت رایانه · ${d.entries.today || 0} مورد از «شرایط محیطی امروز»
      ${d.entries.first ? ` · از <span class="num">${esc(d.entries.first.replace("T", " "))}</span> تا <span class="num">${esc(d.entries.last.replace("T", " "))}</span>` : ""}</p>
    ${d.na.length ? `<div class="msec">آزمون‌های «انجام نشده»</div><p class="hint">${d.na.map(k => esc(NA_FA[k] || k)).join("، ")}</p>` : ""}
    <div class="msec">گزارش‌های پرتال</div>
    ${d.portal_reports.length ? d.portal_reports.slice().reverse().map(p => `<div class="group" style="padding:12px 16px">
      ${(p.not_in_form || []).length > (p.total || 0) * 0.1 ? `<div class="alert warn" style="margin-bottom:8px">${p.not_in_form.length} فیلد در فرم پرتال پیدا نشد — شاید فرم پرتال تغییر کرده است.</div>` : ""}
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
$("#navSettings").onclick = $("#bnSet").onclick = () => openSettings().catch(e => toast(e.message, true));
$("#navPhone").onclick = $("#bnPhone").onclick = () => phoneAccess().catch(e => toast(e.message, true));
async function phoneAccess() {
  const [s, info] = await Promise.all([api("/api/manager/settings"), api("/api/lan_info")]);
  const on = !!s.settings.lan_access, pub = s.settings.public_url || "", url = pub ? pub + "/m" : (info.urls || [])[0];
  let qr = ""; if (url && window.qrcode) { const q = qrcode(0, "M"); q.addData(url); q.make(); qr = q.createSvgTag({cellSize: 5, margin: 2}); }
  $("#phoneBox").innerHTML = `<h3>دسترسی گوشی کارشناسان</h3>
    <p class="hint">با روشن‌کردن، کارشناس‌ها می‌توانند با گوشی (روی همان وای‌فای این رایانه) کنار پیست اطلاعات روز آزمون را وارد کنند.
      هر گوشی یک بار کد ورود را می‌خواهد. پرکردن پرتال و تنظیمات فقط روی همین رایانه است.</p>
    <div class="alert ${on ? "ok" : "warn"}" style="margin:10px 0">${on ? "روشن است" : "خاموش است"}<div class="sp"></div>
      <button class="btn small ${on ? "danger" : "primary"}" id="lanToggle">${on ? "خاموش کن" : "روشن کن"}</button></div>
    <label class="hint">کد ورود گوشی‌ها ${info.has_code ? '<span class="chip ok">تعیین شده</span>' : '<span class="chip err">تعیین نشده</span>'}</label>
    <div style="display:flex;gap:8px;margin:6px 0 14px"><input class="f num" id="lanCode" inputmode="numeric" placeholder="کد جدید (حداقل ۴ رقم)"><button class="btn" id="lanCodeSave">ذخیره کد</button></div>
    <label class="hint">آدرس اینترنتی ثابت (ngrok) — برای گوشی کنار پیست که وای‌فای ندارد ${pub ? '<span class="chip ok">ثبت شده</span>' : ""}</label>
    <div style="display:flex;gap:8px;margin:6px 0 14px"><input class="f num" id="pubUrl" dir="ltr" placeholder="https://xxxx.ngrok-free.app" value="${esc(pub)}"><button class="btn" id="pubSave">ذخیره</button></div>
    ${on && url ? `<div class="qr"><div class="code">${qr}</div><div><b>آدرس گوشی</b><p class="num" style="font-size:17px;font-weight:800;margin:4px 0">${esc(url)}</p>
      <p class="hint">اگر ویندوز درباره دسترسی پایتون به شبکه پرسید، «Allow» را بزنید (فقط شبکه خصوصی).</p></div></div>` : ""}
    <div style="margin-top:14px"><button class="btn" data-close>بستن</button></div>`;
  $("#lanToggle").onclick = async () => { try { await api("/api/manager/settings", {lan_access: !on}); phoneAccess(); } catch (e) { toast(e.message, true); } };
  $("#pubSave").onclick = async () => { try { await api("/api/manager/settings", {public_url: $("#pubUrl").value.trim()}); toast("آدرس اینترنتی ذخیره شد"); phoneAccess(); } catch (e) { toast(e.message, true); } };
  $("#lanCodeSave").onclick = async () => { try { await api("/api/manager/lan_code", {code: $("#lanCode").value.trim()}); toast("کد ذخیره شد"); phoneAccess(); } catch (e) { toast(e.message, true); } };
  $("#mPhone").classList.add("on");
}
$("#navPin").onclick = async () => {
  const p = prompt("رمز جدید مدیر (حداقل ۴ کاراکتر):"); if (!p) return;
  try { await api("/api/manager/pin", {pin: p}); toast("رمز مدیر عوض شد"); } catch (e) { toast(e.message, true); }
};

const SET_FIELDS = [
  ["standard_profile", "روش محاسبه (استاندارد)", "std"],
  ["tests_dir", "پوشه فایل‌های آزمون", "text"],
  ["vp", "سقف سرعت آزمون Vp (km/h) — Vp هر موتور از حداکثر سرعتش حساب می‌شود", "number"],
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
  ["u_decel", "عدم قطعیت شتاب منفی (m/s²) — هر سال پس از کالیبراسیون (۱۴۰۵: 0.0186)", "number"],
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
    if (t === "std") inp = `<select data-k="${k}">
      <option value="lab" ${(s[k] || "lab") === "lab" ? "selected" : ""}>روش فعلی آزمایشگاه (استاندارد ۱۳۸۹ و فرم فعلی پرتال)</option>
      <option value="inso1403" ${s[k] === "inso1403" ? "selected" : ""}>استاندارد ملی ۱۳۲۶۳:۱۴۰۳ (UNECE R78)</option></select>
      <div class="hint" style="grid-column:1/-1;margin:-4px 0 8px">فقط وقتی آزمایشگاه رسماً به استاندارد ۱۴۰۳ رفت عوض شود. پرونده‌های ثبت‌نهایی‌شده دست نمی‌خورند؛
      پرونده‌های باز با روش جدید دوباره حساب می‌شوند. تفاوت‌ها در «راهنمای سامانه» آمده است.</div>`;
    else if (t === "cat") inp = `<select data-k="${k}">${Object.entries(j.categories).map(([ck, cl]) => `<option value="${ck}" ${s[k] === ck ? "selected" : ""}>${esc(cl)}</option>`).join("")}</select>`;
    else if (t === "comb") inp = `<select data-k="${k}"><option value="loaded_alt" ${s[k] === "loaded_alt" ? "selected" : ""}>۵٫۸ m/s² و ۲۹٫۹۵ m (یادآوری ۲ — روال فعلی آزمایشگاه)</option><option value="table" ${s[k] === "table" ? "selected" : ""}>جدول الف-۳ (۵٫۱ m/s²، k=132)</option></select>`;
    else if (t === "lstart") inp = `<select data-k="${k}">
      <option value="force" ${(s[k] || "force") === "force" ? "selected" : ""}>از لحظه فعال‌شدن کنترل ترمز — طبق دستورالعمل آزمایشگاه (پیش‌فرض)</option>
      <option value="vp" ${s[k] === "vp" ? "selected" : ""}>از رسیدن سرعت به Vp (۶۰) — روال قبلی</option>
      <option value="decel" ${s[k] === "decel" ? "selected" : ""}>از شروع کاهش سرعت</option></select>`;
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
    <div class="group" style="margin-top:12px;padding:14px">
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
