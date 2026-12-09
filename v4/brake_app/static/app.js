/* سامانه آزمون ترمز — نسخه ۴ · صفحه کارشناس (رایانه و گوشی؛ حالت بدون اینترنت در offline.js)
   سه کار کارشناس: ۱) دیدن نتایج  ۲) ثبت اطلاعات روز آزمون (کنار پیست با گوشی)  ۳) ثبت نهایی */
const S = {bikes: [], bike: null, data: null, tab: "results", filter: "all", q: "", today: null,
           track: location.pathname === "/m", local: true};
const TABS = [["info", "اطلاعات روز آزمون", "edit"], ["results", "نتایج", "gauge"], ["lock", "ثبت نهایی", "lock"]];
const isMobile = () => matchMedia("(max-width:860px)").matches;

// ---------------------------------------------------------------- نام کارشناس
// نام کارشناس در حافظه همین مرورگر نگه داشته می‌شود (برای localhost و 127.0.0.1 جدا).
let USER = lsGet("brake_v4_user").trim();
const who = () => USER;
function setWho(v) { USER = (v || "").trim(); lsSet("brake_v4_user", USER); }
function needWho() {
  if (who()) return false;
  askName(); return true;
}
function askName() {
  modal(`<h3>نام کارشناس</h3><p class="hint" style="margin-top:0">هر عدد و هر تغییری که ثبت می‌کنید با همین نام در پرونده می‌ماند.</p>
    <form id="nmForm"><input class="f" id="nm" placeholder="نام و نام خانوادگی" value="${esc(who())}" autocomplete="name" style="margin:8px 0 14px">
    <div style="display:flex;gap:8px"><button class="btn primary big" style="flex:1" type="submit">ذخیره نام</button>
    ${who() ? '<button class="btn big" type="button" data-close>انصراف</button>' : ""}</div></form>`);
  setTimeout(() => { const i = $("#nm"); if (i) { i.focus(); i.select(); } }, 60);
  $("#nmForm").onsubmit = e => {
    e.preventDefault();
    const v = $("#nm").value.trim();
    if (v.length < 3) { toast("نام و نام خانوادگی را کامل بنویسید", true); return; }
    setWho(v); closeModal(); render(); toast("نام ذخیره شد: " + v);
  };
}
window.askName = askName;

// ---------------------------------------------------------------- پنجره
function modal(html, wide) { $("#mbox").className = "box" + (wide ? " wide" : ""); $("#mbox").innerHTML = html; $("#modal").classList.add("on"); }
function closeModal() { $("#modal").classList.remove("on"); }
$("#modal").addEventListener("click", e => { if (e.target.id === "modal" || e.target.closest("[data-close]")) closeModal(); });

// ---------------------------------------------------------------- مسیرها
function go(bike, tab) {
  location.hash = bike ? "case=" + encodeURIComponent(bike) + "&tab=" + (tab || "info") : "";
}
function readHash() {
  const h = new URLSearchParams(location.hash.slice(1));
  S.bike = h.get("case"); S.tab = h.get("tab") || "info";
}
window.addEventListener("hashchange", () => { readHash(); route(); });

async function route() {
  if (S.bike) {
    if (!S.data || S.data.bike !== S.bike) {
      chrome(); $("#view").innerHTML = '<div class="empty">در حال خواندن فایل‌های دستگاه و محاسبه…</div>';
      try { S.data = await api("/api/case?bike=" + encodeURIComponent(S.bike)); offStore(S.data); OFF.online = true; }
      catch (e) {
        if (!isNetErr(e)) return fail(e);
        OFF.online = false;
        S.data = offCaseData(S.bike);
        if (!S.data) return fail(new Error("اتصال به سامانه نیست و این پرونده پیش از رفتن به پیست در گوشی آماده نشده است."));
        if (S.tab !== "info") { S.tab = "info"; }
      }
    }
  } else {
    S.data = null;
    try { await loadBikes(); OFF.online = true; }
    catch (e) {
      if (!isNetErr(e)) return fail(e);
      OFF.online = false;
      try { S.bikes = JSON.parse(lsGet("brake_off_bikes") || "[]"); } catch (_) { S.bikes = []; }
    }
  }
  render();
}
function fail(e) {
  if (e.access) return accessScreen();
  $("#view").innerHTML = `<div class="card"><div class="alert err">${esc(e.message)}</div></div>`;
}

// ---------------------------------------------------------------- قاب: منو، نوار بالا، نوار پایین گوشی
function chrome() {
  const inCase = !!S.bike;
  $("#nav").innerHTML = `
    <a href="#" class="${!inCase ? "on" : ""}">${ICON.list}پرونده‌ها</a>
    ${inCase ? TABS.map(([k, t, ic]) => `<a href="#case=${encodeURIComponent(S.bike)}&tab=${k}" class="${S.tab === k ? "on" : ""}" style="padding-right:30px">${ICON[ic]}${t}</a>`).join("") : ""}
    <div style="height:10px"></div>
    <button id="navPortal">${ICON.portal}پرکردن فرم پرتال</button>
    <button id="navPhone">${ICON.phone}گوشی کارشناس</button>
    <button id="navUpload">${ICON.upload}افزودن فایل آزمون</button>
    <a href="/manager" target="_blank">${ICON.shield}صفحه مدیر</a>`;
  $("#navPortal").onclick = portalHelp; $("#navPhone").onclick = phonePanel; $("#navUpload").onclick = uploadPanel;
  $("#title").innerHTML = inCase ? `<bdi dir="ltr">${esc(S.bike)}</bdi>` : (S.track ? "کنار پیست" : "پرونده‌ها");
  $("#back").innerHTML = ICON.back; $("#back").onclick = () => go(null);
  $("#back").style.visibility = inCase ? "visible" : "hidden";
  $("#tools").innerHTML = inCase
    ? `<button class="btn hide-m" onclick="sheet(S.bike)">${ICON.clip}برگه کنار پیست</button>
       <button class="btn hide-m" onclick="exp('html')">${ICON.print}نسخه چاپی</button>
       <button class="btn hide-m" onclick="exp('xlsx')">${ICON.sheet}اکسل</button>
       <button class="btn iconbtn" title="بروزرسانی" onclick="reload()">${ICON.refresh}</button>${userBtnM()}`
    : `<button class="btn hide-m" onclick="sheet('')">${ICON.clip}برگه خالی کنار پیست</button>
       <button class="btn" onclick="uploadPanel()">${ICON.upload}افزودن فایل</button>
       <button class="btn iconbtn" title="بروزرسانی" onclick="reload()">${ICON.refresh}</button>${userBtnM()}`;
  $("#bottomnav").innerHTML = inCase
    ? `<button onclick="go(null)">${ICON.list}پرونده‌ها</button>` +
      TABS.map(([k, t, ic]) => `<button class="${S.tab === k ? "on" : ""}" onclick="go(S.bike,'${k}')">${ICON[ic]}${t === "اطلاعات روز آزمون" ? "ورود اطلاعات" : t}</button>`).join("")
    : `<button class="on">${ICON.list}پرونده‌ها</button><button onclick="askName()">${ICON.user}${esc(who() || "نام من")}</button>`;
  $("#userbox").className = "userbox" + (who() ? "" : " need");
  $("#userbox").innerHTML = `<span class="ub-ic">${ICON.user}</span><span class="ub-t"><small>کارشناس</small><b>${esc(who() || "نام خود را وارد کنید")}</b></span><span class="ub-e">${ICON.edit}</span>`;
  $("#userbox").onclick = askName;
}
window.sheet = bike => window.open("/sheet" + (bike ? "?bike=" + encodeURIComponent(bike) : ""), "_blank");
window.reload = async () => { if (S.bike) S.data = null; await route(); toast("بروزرسانی شد"); };
window.exp = f => {
  if (f === "html") window.open(`/api/export?fmt=html&bike=${encodeURIComponent(S.bike)}`, "_blank");
  else location.href = `/api/export?fmt=${f}&bike=${encodeURIComponent(S.bike)}`;
};
function userBtnM() {
  return `<button class="btn iconbtn show-m${who() ? "" : " need"}" id="userM" title="${esc(who() || "نام کارشناس")}" onclick="askName()">${ICON.user}</button>`;
}
function render() { chrome(); if (S.bike && S.data) renderCase(); else renderList(); window.scrollTo(0, 0); }

// ---------------------------------------------------------------- فهرست پرونده‌ها
async function loadBikes() {
  const j = await api("/api/bikes");
  S.bikes = j.bikes; $("#ver").textContent = "نسخه " + j.version;
  lsSet("brake_off_bikes", JSON.stringify(S.bikes.map(b => ({name: b.name, locked: b.locked, updated: b.updated, runs: b.runs, files: b.files, status: b.status}))));
}
const bState = b => b.locked ? (b.status && b.status.lock_valid === false ? "bad" : "locked")
  : !b.updated ? "new" : (b.status && b.status.ready ? "ready" : "progress");
const STATE_FA = {new: ["جدید", "mute"], progress: ["در حال تکمیل", "warn"], ready: ["آماده ثبت نهایی", "info"],
                  locked: ["ثبت نهایی", "ok"], bad: ["ثبت باطل‌شده", "err"]};
function caseSteps(b) {
  const st = b.status || {}, s = bState(b);
  const info = st.manual_total ? (st.missing_manual ? "" : "done") : "";
  const steps = [
    ["اطلاعات روز آزمون", s === "locked" ? "done" : info, st.manual_total ? `${st.manual_total - st.missing_manual} از ${st.manual_total}` : "—"],
    ["فایل‌های دستگاه", b.runs ? "done" : "", `${b.runs} فایل`],
    ["ثبت نهایی", s === "locked" ? "done" : s === "bad" ? "bad" : "", s === "locked" ? "قفل" : "—"],
    ["فرم پرتال", b.portal ? "done" : "", b.portal ? "ارسال شد" : "—"]];
  const cur = steps.findIndex(x => x[1] !== "done");
  return `<div class="steps">${steps.map((x, i) => `<div class="step ${x[1]} ${i === cur && !x[1] ? "cur" : ""}">
    <div class="c">${x[1] === "done" ? ICON.check.replace('width="20" height="20"', 'width="16" height="16"') : i + 1}</div>
    <div class="t">${x[0]}</div><div class="s">${esc(x[2])}</div></div>`).join("")}</div>`;
}
function renderList() {
  const bikes = S.bikes, cnt = k => bikes.filter(b => bState(b) === k).length;
  const stat = (l, v, dot) => `<div class="stat ${v ? "hot" : "zero"}"><div class="l">${l}${dot && v ? '<span class="dot"></span>' : ""}</div><div class="v num">${v}</div></div>`;
  const shown = bikes.filter(b => (S.filter === "all" || bState(b) === S.filter) && (!S.q || b.name.toLowerCase().includes(S.q.toLowerCase())));
  $("#view").innerHTML = `
    ${offBanner()}
    ${offPrepCard()}
    ${!who() ? `<div class="alert warn">${ICON.user}<div>نام خودتان را بنویسید تا ورودی‌ها به نام شما ثبت شود.</div><div class="sp"></div>
      <button class="btn small primary" onclick="askName()">نوشتن نام</button></div>` : ""}
    <div class="card">
      <div class="card-h"><h2>وضعیت پرونده‌ها</h2><div class="sp"></div><span class="hint">${bikes.length} موتورسیکلت در پوشه TESTs</span></div>
      <div class="stats">${stat("جدید", cnt("new"))}${stat("در حال تکمیل", cnt("progress"), 1)}${stat("آماده ثبت نهایی", cnt("ready"), 1)}${stat("ثبت نهایی", cnt("locked"))}</div>
    </div>
    <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:6px 0 14px">
      <div class="pills">${[["all", "همه"], ["progress", "در حال تکمیل"], ["ready", "آماده ثبت"], ["new", "جدید"], ["locked", "ثبت نهایی"]]
        .map(([k, t]) => `<button class="pill ${S.filter === k ? "on" : ""}" data-f="${k}">${t}</button>`).join("")}</div>
      <div style="flex:1"></div>
      <input class="search" id="q" placeholder="جستجوی موتورسیکلت…" value="${esc(S.q)}">
    </div>
    <div class="cases">${shown.map(b => {
      const [t, c] = STATE_FA[bState(b)];
      return `<div class="case" data-bike="${esc(b.name)}">
        <div class="row1"><span class="name"><bdi dir="ltr">${esc(b.name)}</bdi></span><span class="chip ${c}">${t}</span>
          ${b.overrides ? `<span class="chip warn">${b.overrides} انتخاب دستی</span>` : ""}
          <div style="flex:1"></div><span class="meta num">${esc((b.updated || "").replace("T", " · ").slice(0, 18))}</span></div>
        ${caseSteps(b)}</div>`;
    }).join("") || '<div class="empty">موردی پیدا نشد.</div>'}</div>`;
  document.querySelectorAll("[data-f]").forEach(x => x.onclick = () => { S.filter = x.dataset.f; renderList(); });
  $("#q").oninput = e => { S.q = e.target.value; const p = e.target.selectionStart; renderList(); $("#q").focus(); $("#q").setSelectionRange(p, p); };
  document.querySelectorAll("[data-bike]").forEach(x => x.onclick = () => go(x.dataset.bike, S.track ? "info" : null));
}

// ---------------------------------------------------------------- پرونده
const F = key => (S.data.result.fields.find(f => f.key === key) || {});
const V = key => F(key).value;
const verdict = v => v === "تایید" ? '<span class="chip ok">قبول</span>' : v === "مردود" ? '<span class="chip err">مردود</span>' : v === "کاربرد ندارد" ? '<span class="chip mute">انجام نشده</span>' : "";
const naKey = g => g === "type0" ? "comb" : g;
const manualFields = () => S.data.result.fields.filter(f => f.source === "ورود دستی");

function caseHeader() {
  const r = S.data.result, lk = r.locked;
  const miss = manualFields().filter(f => f.status === "missing").length;
  const [t, c] = r.lock_valid ? ["ثبت نهایی شده", "ok"] : lk ? ["ثبت نهایی باطل شده", "err"] : r.ready ? ["آماده ثبت نهایی", "info"] : ["نیازمند تکمیل", "warn"];
  const ok1 = r.integrity.every(x => x.ok), off = !!S.data.offline;
  const nf = Object.keys(S.data.files || {}).length;
  const steps = [["info", "اطلاعات روز آزمون", miss ? "" : "done", miss ? `${miss} مورد خالی` : "کامل"],
                 ["results", "فایل‌ها و نتایج", off ? "" : !nf ? "" : ok1 ? "done" : "bad", off ? "نیاز به اتصال" : !nf ? "فایل RUN نیامده" : ok1 ? "کنترل‌ها سالم" : "نیازمند بررسی"],
                 ["lock", "ثبت نهایی", r.lock_valid ? "done" : lk ? "bad" : "", r.lock_valid ? "قفل شد" : r.ready ? "آماده" : "—"],
                 ["lock", "فرم پرتال", (S.data.case.portal_reports || []).length ? "done" : "", (S.data.case.portal_reports || []).length ? "ارسال شد" : "—"]];
  return `<div class="card">
    <div class="card-h" style="margin-bottom:4px"><h2 class="casehead-name">وضعیت پرونده</h2><span class="chip ${c}">${t}</span><div class="sp"></div>
      <span class="hint">${off ? "ذخیره‌شده در گوشی · " + esc((S.data.cached_at || "").replace("T", " ").slice(0, 16)) : Object.keys(S.data.files).length + " فایل دستگاه"}</span></div>
    <div class="steps">${steps.map(([k, tt, st, sub], i) => `<div class="step ${st} ${S.tab === k && i < 3 && st !== "done" && st !== "bad" ? "cur" : ""}" data-go="${k}">
      <div class="c">${st === "done" ? ICON.check.replace('width="20" height="20"', 'width="16" height="16"') : i + 1}</div><div class="t">${tt}</div><div class="s">${sub}</div></div>`).join("")}</div>
  </div>`;
}
function renderCase() {
  const body = S.data.offline && S.tab !== "info"
    ? `<div class="card empty">${ICON.phone}<br><b>این بخش به اتصال به سامانه نیاز دارد.</b><br>کنار پیست فقط «اطلاعات روز آزمون» در دسترس است؛
       بعد از برگشت به وای‌فای دفتر همه‌چیز خودکار به‌روز می‌شود.<br><button class="btn primary" style="margin-top:12px" data-tab="info">رفتن به اطلاعات روز آزمون</button></div>`
    : S.tab === "info" ? tabInfo() : S.tab === "lock" ? tabLock() : tabResults();
  $("#view").innerHTML = offBanner() + caseHeader() + `<div class="pills hide-m-tabs" style="margin:0 0 14px">${TABS.map(([k, t]) =>
    `<button class="pill ${S.tab === k ? "on" : ""}" data-tab="${k}">${t}</button>`).join("")}</div>` + body;
  document.querySelectorAll("[data-tab],[data-go]").forEach(x => x.onclick = () => go(S.bike, x.dataset.tab || x.dataset.go));
  bindCase();
}
async function post(path, body) {
  if (S.data && S.data.offline) { toast("این کار به اتصال به سامانه نیاز دارد", true); return false; }
  try { S.data = await api(path, Object.assign({bike: S.bike, user: who()}, body)); render(); return true; }
  catch (e) { toast(e.message, true); return false; }
}

// ---------- ۱) نتایج
function tabResults() {
  const d = S.data, r = d.result, na = d.case.na || {}, locked = !!r.locked;
  if (!Object.keys(d.files).length) return `<div class="card empty">
    <div style="width:56px;height:56px;border-radius:18px;background:var(--brand-50);color:var(--brand);display:flex;align-items:center;justify-content:center;margin:0 auto 10px">${ICON.upload}</div>
    <b>هنوز هیچ فایل دستگاهی برای این موتورسیکلت نیست.</b><br>فایل‌های RUN آزمون را اضافه کنید تا نتایج حساب شود.<br>
    <button class="btn primary" style="margin-top:12px" onclick="uploadPanel()">${ICON.upload}افزودن فایل آزمون</button></div>`;
  const errs = r.issues.filter(i => i.level === "error");
  const groups = {};
  for (const s of d.slots) (groups[s.group] ||= []).push(s);
  const fx = (x, d) => typeof x === "number" ? x.toFixed(d) : (x === null || x === undefined || x === "" ? "—" : esc(x));
  const td = (l, v) => `<td class="n num" data-l="${l}">${v}</td>`;
  const COLS = `<colgroup><col class="c-name"><col class="c-src"><col class="c-n"><col class="c-n"><col class="c-n"><col class="c-n"><col class="c-n"><col class="c-res"><col class="c-act"></colgroup>`;
  const THEAD = `<thead><tr><th>آزمون</th><th>فایل و شماره توقف</th><th class="n">V<small>km/h</small></th><th class="n">L<small>m</small></th>
    <th class="n">Lc<small>m</small></th><th class="n">αmfdd<small>m/s²</small></th><th class="n">نیرو<small>N</small></th><th class="n">نتیجه</th><th></th></tr></thead>`;
  const rows = Object.entries(groups).map(([g, slots]) => {
    const man = d.case.manual || {};
    const drum = /^wet_/.test(g) && man[`brake_${/_f$/.test(g) ? "front" : "rear"}_type`] === "کاسه‌ای";
    const skip = g !== "type0" && (na[g] || drum);
    const head = `<div class="group-h"><b>${esc(d.groups[g])}</b>${g !== "type0" ? (drum ? '<span class="chip mute">ترمز کاسه‌ای — آزمون خیس ندارد</span>' : skip ? '<span class="chip mute">انجام نشده</span>' : verdict(V(g + "_res"))) : ""}
      <div class="sp"></div>${locked || drum ? "" : `<label class="na-toggle"><input type="checkbox" data-na="${naKey(g)}" ${na[naKey(g)] ? "checked" : ""}>
      ${g === "type0" ? "ترمزگیری همزمان انجام نشده" : "این آزمون انجام نشده"}</label>`}</div>`;
    if (skip) return `<div class="group">${head}</div>`;
    const body = slots.map(s => {
      const name = esc(s.label.split("— ").slice(1).join("— ") || s.label);
      if (s.brake === "combined" && na.comb) return `<tr class="dim"><td class="name">${name}</td><td colspan="8" class="muted">انجام نشده</td></tr>`;
      const a = s.assign, k = s.key;
      if (!a) return `<tr class="miss"><td class="name">${name}</td><td colspan="7" class="msg"><span class="chip err">توقف معتبری در فایل‌ها نیست</span>
        <span class="hint">فایل این آزمون را اضافه کنید، یا اگر انجام نشده تیک «انجام نشده» را بزنید.</span></td>
        <td class="act">${locked ? "" : `<button class="linkbtn" data-ov="${k}">انتخاب</button>`}</td></tr>`;
      return `<tr class="${a.auto ? "" : "ov"}"><td class="name">${name}${a.auto ? "" : '<div><span class="chip warn">انتخاب دستی</span></div>'}</td>
        <td class="src"><span class="stopno">توقف ${a.stop}</span><bdi dir="ltr" title="${esc(a.file)}">${esc(a.file.replace(/\.run$/i, ""))}</bdi></td>
        ${td("V (km/h)", fx(V(k + "_V"), 2))}${td("L (m)", fx(V(k + "_L"), 2))}${td("Lc (m)", fx(V(k + "_Lc"), 2))}
        ${td("αmfdd", fx(V(k + "_amfdd"), 2))}${td("نیرو (N)", fx(V(k + "_N"), 1))}
        <td class="n res" data-l="نتیجه">${g === "type0" ? verdict(V(k + "_res")) : ""}</td>
        <td class="act">${locked ? "" : `<button class="linkbtn" data-ov="${k}">${a.auto ? "تغییر" : "ویرایش"}</button>`}</td></tr>`;
    }).join("");
    return `<div class="group">${head}<table class="rt">${COLS}${THEAD}<tbody>${body}</tbody></table></div>`;
  }).join("");
  return `
    ${errs.length && !locked ? `<div class="alert err"><div><b>${errs.length} مورد باید رفع شود</b> — فهرست کامل در «ثبت نهایی».</div><div class="sp"></div>
      <button class="btn small" data-tab="lock">دیدن موارد</button></div>` : ""}
    <div class="checks">${r.integrity.map(c => `<div class="check ${c.ok ? "ok" : "no"}"><b>${c.ok ? "✓" : "✕"} ${esc(c.name)}</b>${esc(c.text)}</div>`).join("")}</div>
    <div class="card">
      <div class="card-h"><h3>نتایج محاسبه‌شده از فایل‌های دستگاه</h3><div class="sp"></div><span class="chip ${(S.data.settings || {}).standard_profile === "inso1403" ? "info" : "mute"}" title="روش محاسبه — در تنظیمات مدیر">${(S.data.settings || {}).standard_profile === "inso1403" ? "استاندارد ۱۳۲۶۳:۱۴۰۳" : "روش فعلی آزمایشگاه"}</span></div>
      <p class="hint" style="margin-top:-8px">همه عددها مستقیم از فایل‌های RUN حساب شده‌اند و قابل تایپ نیستند. توقف هر آزمون با قاعده ثابت انتخاب می‌شود:
        معتبر و نزدیک‌ترین سرعت به Vp؛ برای آزمون داغ اتلاف حرارت، آخرین توقف چرخه گرم‌کردن.</p>
      ${rows}
    </div>`;
}

// ---------- ۲) اطلاعات روز آزمون
const GEAR_OPTS = ["CVT", "-", "1", "2", "3", "4", "5", "6"];
const BRAKE_OPTS = ["دیسکی", "کاسه‌ای"];
const CAT_OPTS = [["motorcycle_2w", "موتورسیکلت دوچرخ (L3)"], ["moped_2w", "موتور گازی دوچرخ (L1)"], ["moped_3w", "موتور گازی سه‌چرخ (L2)"],
                  ["sidecar", "موتورسیکلت با سایدکار (L4)"], ["motorcycle_3w", "موتورسیکلت سه‌چرخ (L5)"]];
const WATER_OPTS = ["بله", "خیر", "-"];
// برچسب کوتاه و ترتیب هر فیلد (عنوان گروه، آزمون و ترمز را از قبل می‌گوید)
function fieldMeta(k) {
  const M = {ambient_temp: ["دمای محیط", "°C"], humidity: ["رطوبت", "%"], pressure_kpa: ["فشار محیط", "hPa"], wind: ["سرعت باد", "m/s"],
             t0_temp_front: ["دمای ترمز جلو", "°C"], t0_temp_rear: ["دمای ترمز عقب", "°C"],
             water_front: ["آب در کاسه ترمز جلو؟", ""], water_rear: ["آب در کاسه ترمز عقب؟", ""],
             vmax: ["حداکثر سرعت موتور", "km/h"], category: ["دسته موتور", ""], brake_front_type: ["نوع ترمز جلو", ""], brake_rear_type: ["نوع ترمز عقب", ""], brake_cbs: ["ترمز ترکیبی (CBS) دارد؟", ""]};
  if (k === "remote_site") return {label: "محل آزمون (فقط اگر غیر از پیست شکوهیه)", unit: "", order: 9, opt: true};
  if (M[k]) return {label: M[k][0], unit: M[k][1], order: {brake_front_type: 1, brake_rear_type: 2, brake_cbs: 2.5, category: 3}[k] || 0, opt: false};
  if (/_dry_temp$/.test(k)) return {label: "دمای ترمز پیش از آزمون خشک", unit: "°C", order: 1, opt: false};
  if (/_wet_temp$/.test(k)) return {label: "دمای ترمز پیش از آزمون خیس", unit: "°C", order: 2, opt: false};
  if (/_init_temp$/.test(k)) return {label: "دمای ترمز — آزمون پایه اولیه", unit: "°C", order: 1, opt: false};
  if (/_final_temp$/.test(k)) return {label: "دمای ترمز — آزمون داغ (نهایی)", unit: "°C", order: 2, opt: false};
  if (/_gear$/.test(k)) return {label: "دنده", unit: "", order: 3, opt: false};
  if (/_km$/.test(k)) return {label: "کیلومترشمار", unit: "km", order: 4, opt: false};
  if (/_init_note$/.test(k)) return {label: "ملاحظات آزمون پایه اولیه", unit: "", order: 9, opt: true};
  if (/_final_note$/.test(k)) return {label: "ملاحظات آزمون داغ", unit: "", order: 9, opt: true};
  return {label: "", unit: "", order: 5, opt: false};
}
function fieldHtml(f, locked) {
  const cur = (S.data.case.manual || {})[f.key] ?? "";
  const miss = f.status === "missing";
  const m = fieldMeta(f.key);
  const label = esc(m.label || f.label);
  let inp;
  if (locked) inp = `<div class="val num">${esc(cur || "—")}${cur && m.unit ? ` <small>${esc(m.unit)}</small>` : ""}</div>`;
  else if (f.key === "category") inp = `<div class="opts cat">${CAT_OPTS.map(([o, t]) => `<button data-opt="${f.key}" data-v="${o}" class="${o === cur ? "on" : ""}">${t}</button>`).join("")}</div>`;
  else if (f.key === "brake_cbs") inp = `<div class="opts">${["بله", "خیر"].map(o => `<button data-opt="${f.key}" data-v="${o}" class="${o === cur ? "on" : ""}">${o}</button>`).join("")}</div>`;
  else if (/^brake_(front|rear)_type$/.test(f.key)) inp = `<div class="opts">${BRAKE_OPTS.map(o => `<button data-opt="${f.key}" data-v="${o}" class="${o === cur ? "on" : ""}">${o}</button>`).join("")}</div>`;
  else if (f.key === "remote_site") inp = `<input class="f" data-man="${f.key}" value="${esc(cur)}" placeholder="مثلاً: پیست شهرستان … — خالی یعنی پیست شکوهیه">`;
  else if (/^water_/.test(f.key)) inp = `<div class="opts">${WATER_OPTS.map(o => `<button data-opt="${f.key}" data-v="${o}" class="${o === cur ? "on" : ""}">${o}</button>`).join("")}</div>`;
  else if (/_gear$/.test(f.key)) inp = `<div class="opts">${GEAR_OPTS.map(o => `<button data-opt="${f.key}" data-v="${o}" class="${o === cur ? "on" : ""}" title="${o === "-" ? "موتور برقی" : o === "CVT" ? "اسکوتر بدون دنده" : "دنده " + o}">${o}</button>`).join("")}</div>
      <div class="hint" style="margin-top:4px">دنده‌ای: سبک‌ترین (آخرین) دنده · اسکوتر بدون دنده: CVT · برقی: «-»</div>`;
  else if (/_note$/.test(f.key)) inp = `<input class="f" data-man="${f.key}" value="${esc(cur)}" placeholder="اختیاری">`;
  else inp = `<div class="inp"><input class="f num" data-man="${f.key}" value="${esc(cur)}" inputmode="decimal" enterkeyhint="next" placeholder="${m.opt ? "اختیاری" : "—"}">${m.unit ? `<span class="u">${esc(m.unit)}</span>` : ""}</div>`;
  const wide = (/_gear$/.test(f.key) || /_note$/.test(f.key) || f.key === "category" || f.key === "remote_site") && !locked ? " wide" : "";
  return `<div class="fld${wide} ${miss && !locked ? "missing" : ""} ${m.opt ? "opt" : ""}" data-fld="${f.key}"><label>${label}${miss && !locked ? ' <i class="req">لازم</i>' : ""}</label>${inp}</div>`;
}
function secTitle(f) {
  const k = f.key;
  if (/^(vmax|category|brake_front_type|brake_rear_type|brake_cbs)$/.test(k)) return "مشخصات موتورسیکلت — یک‌بار برای هر موتور";
  if (/^(ambient_temp|humidity|pressure_kpa|wind|remote_site)$/.test(k)) return "شرایط محیطی امروز";
  if (/^t0_temp_/.test(k)) return "آزمون نوع صفر (ترمز سرد) — دمای ترمزها";
  if (/^water_/.test(k)) return "ترمز خیس — آب در کاسه ترمز";
  const w = k.match(/^wet_([ul])_([fr])_/);
  if (w) return `ترمز خیس · ${w[1] === "u" ? "بدون بار" : "تحت بار"} · ترمز ${w[2] === "f" ? "جلو" : "عقب"}`;
  const fd = k.match(/^fade_([fr])_/);
  if (fd) return `اتلاف حرارت · ترمز ${fd[1] === "f" ? "جلو" : "عقب"}`;
  return f.section;
}
function tabInfo() {
  const locked = !!S.data.result.locked, fs = manualFields();
  const miss = fs.filter(f => f.status === "missing").length, total = fs.length;
  const secs = {};
  for (const f of fs) (secs[secTitle(f)] ||= []).push(f);
  for (const k in secs) secs[k].sort((a, b) => fieldMeta(a.key).order - fieldMeta(b.key).order);
  const t = S.today, weatherKeys = ["ambient_temp", "humidity", "pressure_kpa", "wind"];
  const weatherEmpty = weatherKeys.some(k => !(S.data.case.manual || {})[k]);
  const filled = total - miss;
  return `
    <div class="card">
      <div class="card-h"><h3>اطلاعات روز آزمون</h3><div class="sp"></div><span class="chip ${miss ? "warn" : "ok"}" id="missChip">${miss ? `${miss} مورد خالی` : "کامل"}</span></div>
      <div class="progress"><i id="prog" style="width:${total ? Math.round(filled / total * 100) : 100}%"></i></div>
      <p class="hint" style="margin:10px 0 0">فقط چیزهایی که دستگاه ثبت نمی‌کند. بهتر است همان‌جا کنار پیست با گوشی و پیش از هر ترمزگیری وارد شود.
        هر عدد با نام شما و زمان ثبت ذخیره می‌شود. فقط <b>یک عدد</b> بنویسید، نه بازه.</p>
    </div>
    ${!locked && t && weatherEmpty ? `<div class="alert info weather-today">${ICON.sun}<div>شرایط محیطی امروز ساعت <b class="num">${esc((t.at || "").slice(11, 16))}</b> توسط ${esc(t.by)} ثبت شده:
      <span class="num">${esc(t.values.ambient_temp ?? "—")}°C · ${esc(t.values.humidity ?? "—")}% · ${esc(t.values.pressure_kpa ?? "—")} hPa · ${esc(t.values.wind ?? "—")} m/s</span></div>
      <div class="sp"></div><button class="btn small primary" id="useToday">استفاده برای این موتور</button></div>` : ""}
    ${Object.entries(secs).map(([sec, list], si) => {
      const m = list.filter(f => f.status === "missing").length;
      return `<div class="entry"><div class="entry-h"><b><span class="secno">${String(si + 1).replace(/\d/g, d => "۰۱۲۳۴۵۶۷۸۹"[d])}</span>${esc(sec)}</b><div class="sp"></div>${m ? `<span class="chip warn">${m}</span>` : '<span class="chip ok">✓</span>'}</div>
        <div class="entry-b">${list.filter(f => !fieldMeta(f.key).opt).map(f => fieldHtml(f, locked)).join("")}</div>
        ${list.some(f => fieldMeta(f.key).opt) ? `<div class="entry-b opt-row">${list.filter(f => fieldMeta(f.key).opt).map(f => fieldHtml(f, locked)).join("")}</div>` : ""}</div>`;
    }).join("")}
    ${!locked ? `<div class="savebar"><button class="btn primary big" onclick="saveAllManual()">${ICON.check}ذخیره</button></div>` : ""}
    ${!locked && !miss ? `<div style="text-align:center;margin:18px 0"><button class="btn big" data-tab="lock">ادامه: ثبت نهایی</button></div>` : ""}
    <div style="text-align:center;margin:6px 0 18px"><button class="btn" onclick="sheet(S.bike)">${ICON.clip}برگه چاپی کنار پیست</button></div>`;
}
async function saveAllManual() {
  // هر عدد با خروج از خانه خودش ذخیره می‌شود؛ این دکمه برای اطمینان همه خانه‌های تغییرکرده را یک‌جا ذخیره می‌کند
  if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
  const man = (S.data && S.data.case.manual) || {};
  const els = [...document.querySelectorAll("[data-man]")].filter(el => String(man[el.dataset.man] ?? "") !== el.value.trim());
  let ok = true;
  for (const el of els) { if (!document.contains(el)) continue; ok = (await saveManual(el.dataset.man, el.value, el)) && ok; }
  if (ok) toast(S.data.offline || !OFF.online ? "همه موارد در گوشی ذخیره شد — در وای‌فای/اینترنت خودکار ارسال می‌شود" : "همه موارد در سامانه ذخیره شد");
}
const STRUCT_KEYS = ["vmax", "category", "brake_front_type", "brake_rear_type", "brake_cbs"];
function refreshInfoProgress(key) {
  const f = F(key), box = document.querySelector(`[data-fld="${key}"]`);
  if (box && f) { box.classList.toggle("missing", f.status === "missing"); box.classList.add("saved"); }
  const fs = manualFields(), miss = fs.filter(x => x.status === "missing").length;
  if ($("#prog")) $("#prog").style.width = Math.round((fs.length - miss) / fs.length * 100) + "%";
  if ($("#missChip")) { $("#missChip").className = "chip " + (miss ? "warn" : "ok"); $("#missChip").textContent = miss ? `${miss} مورد خالی` : "کامل"; }
}
function saveOffline(key, value, el) {
  try {
    const v = offQueue(S.bike, key, value, who());
    offApplyLocal(S.data, key, v);
    if (el && el.value !== undefined) el.value = v;
    refreshInfoProgress(key);
    const ob = $("#offBar"); if (ob) ob.outerHTML = offBanner();
    toast("در همین گوشی ذخیره شد — در وای‌فای دفتر خودکار ارسال می‌شود");
    return true;
  } catch (e) {
    toast(e.message, true);
    if (el) { el.value = (S.data.case.manual || {})[key] ?? ""; el.focus(); }
    return false;
  }
}
async function saveManual(key, value, el) {
  // وقتی صفحه دوباره ساخته می‌شود، مرورگر برای خانه‌ای که فوکوس داشت «change» می‌فرستد — نادیده بگیر
  if (!S.data || !S.bike || !document.contains(el || document.body)) return false;
  if (String((S.data.case.manual || {})[key] ?? "") === String(value ?? "").trim()) return true;
  if (needWho()) return false;
  if (S.data.offline || !OFF.online) return saveOffline(key, value, el);
  try {
    S.data = await api("/api/manual", {bike: S.bike, user: who(), values: {[key]: value}});
    offStore(S.data);
    refreshInfoProgress(key);
    const miss = manualFields().filter(x => x.status === "missing").length;
    if (!miss || STRUCT_KEYS.includes(key)) { const y = window.scrollY; render(); window.scrollTo(0, y); }
    if (key === "vmax") toast(`سرعت آزمون این موتور: Vp = ${V("vp")} km/h`);
    return true;
  } catch (e) {
    if (isNetErr(e)) { OFF.online = false; S.data = offCaseData(S.bike) || S.data; S.data.offline = true; return saveOffline(key, value, el); }
    toast(e.message, true);
    if (el) { el.value = (S.data.case.manual || {})[key] ?? ""; el.focus(); }
    return false;
  }
}

// ---------- ۳) ثبت نهایی
function tabLock() {
  const r = S.data.result, lk = r.locked;
  const errs = r.issues.filter(i => i.level === "error"), warns = r.issues.filter(i => i.level === "warning"), infos = r.issues.filter(i => i.level === "info");
  const li = list => list.map(i => `<li class="${i.level}"><span class="w">${esc(i.where)}:</span>${esc(i.text)}</li>`).join("");
  const reps = (S.data.case.portal_reports || []).slice().reverse();
  if (lk) return `
    <div class="card">${r.lock_valid
      ? `<div class="lock-ok"><div class="ic">${ICON.lock}</div><div><h3>ثبت نهایی و قفل شده</h3>
         <div class="hint">توسط <b>${esc(lk.by)}</b> · <span class="num">${esc(lk.at.replace("T", " "))}</span> · اثرانگشت <span class="num">${esc(lk.fingerprint.slice(0, 12))}…</span></div>
         <p style="margin:8px 0 0">حالا در پرتال صفحه نتایج همین موتورسیکلت را باز کنید و دکمه «پرکردن فرم ترمز» را بزنید. برای هر تغییری، فقط مدیر می‌تواند پرونده را باز کند.</p></div></div>`
      : `<div class="alert err">داده‌ها پس از ثبت نهایی تغییر کرده‌اند؛ مدیر باید پرونده را بررسی کند.</div>`}
      <div style="display:flex;gap:8px;margin-top:14px;flex-wrap:wrap"><button class="btn" onclick="portalHelp()">${ICON.portal}راهنمای پرکردن پرتال</button>
        <button class="btn" onclick="exp('html')">${ICON.print}نسخه چاپی</button><button class="btn" onclick="exp('xlsx')">${ICON.sheet}اکسل</button></div>
    </div>
    <div class="card"><div class="card-h"><h3>گزارش‌های پرتال</h3></div>
      ${reps.length ? `<ul class="issues">${reps.map(p => `<li class="${p.discrepancies.length ? "warning" : "info"}">
        <span class="num">${esc(p.at.replace("T", " "))}</span> — سفارش ${esc(p.order || "؟")} · پر شد ${p.filled} ·
        ${p.discrepancies.length ? `<b>${p.discrepancies.length} مغایرت</b> با عدد قبلی پرتال` : "بدون مغایرت"}</li>`).join("")}</ul>`
        : '<p class="hint">هنوز فرم پرتال با این پرونده پر نشده است.</p>'}</div>`;
  return `
    <div class="card">
      <div class="card-h"><h3>ثبت نهایی</h3></div>
      ${errs.length ? `<div class="alert err" style="margin-bottom:10px">تا وقتی این ${errs.length} مورد رفع نشود، ثبت نهایی ممکن نیست.</div><ul class="issues">${li(errs)}</ul>`
        : `<div class="alert ok">همه‌چیز کامل است. با ثبت نهایی، پرونده قفل می‌شود و فقط همین اعداد به پرتال می‌رود.</div>`}
      ${warns.length ? `<details ${errs.length ? "" : "open"}><summary>${warns.length} هشدار — مانع ثبت نیست، در گزارش مدیر دیده می‌شود</summary><ul class="issues">${li(warns)}</ul></details>` : ""}
      ${infos.length ? `<details><summary>${infos.length} توضیح محاسبه</summary><ul class="issues">${li(infos)}</ul></details>` : ""}
      <div style="display:flex;gap:12px;align-items:center;margin-top:16px;flex-wrap:wrap">
        <button class="btn primary big" id="lock" ${r.ready ? "" : "disabled"}>${ICON.lock}ثبت نهایی و قفل پرونده</button>
        <span class="hint">به نام: <b>${esc(who() || "— نام خود را بنویسید")}</b></span></div>
    </div>`;
}

function bindCase() {
  document.querySelectorAll("[data-man]").forEach(el => {
    el.onchange = () => saveManual(el.dataset.man, el.value.trim(), el);
    el.onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); const all = [...document.querySelectorAll("[data-man]")]; const n = all[all.indexOf(el) + 1]; el.blur(); if (n) n.focus(); } };
  });
  document.querySelectorAll("[data-opt]").forEach(b => b.onclick = async () => {
    if (await saveManual(b.dataset.opt, b.dataset.v))
      b.parentNode.querySelectorAll("button").forEach(x => x.classList.toggle("on", x === b));
  });
  document.querySelectorAll("[data-na]").forEach(el => el.onchange = () => {
    if (needWho()) { el.checked = !el.checked; return; }
    post("/api/na", {group: el.dataset.na, value: el.checked});
  });
  document.querySelectorAll("[data-ov]").forEach(el => el.onclick = () => openOverride(el.dataset.ov));
  const ut = $("#useToday"); if (ut) ut.onclick = () => { if (!needWho()) post("/api/manual", {values: {}, use_today: true}).then(ok => ok && toast("شرایط محیطی امروز ثبت شد")); };
  const lb = $("#lock"); if (lb) lb.onclick = () => {
    if (needWho()) return;
    modal(`<h3>ثبت نهایی پرونده</h3><p>پرونده «<bdi dir="ltr">${esc(S.bike)}</bdi>» به نام <b>${esc(who())}</b> ثبت و قفل شود؟</p>
      <p class="hint">بعد از این، هیچ عددی قابل تغییر نیست و فقط مدیر می‌تواند پرونده را باز کند.</p>
      <div style="display:flex;gap:8px;margin-top:14px"><button class="btn primary" id="lockOk">${ICON.lock}بله، ثبت نهایی</button><button class="btn" data-close>انصراف</button></div>`);
    $("#lockOk").onclick = async () => { closeModal(); if (await post("/api/lock", {name: who()})) toast("ثبت نهایی شد"); };
  };
  if (S.tab === "info" && S.today === null) api("/api/today_weather").then(j => { S.today = j.today || false; if (j.today) renderCase(); }).catch(() => {});
}

// ---------------------------------------------------------------- تغییر دستی توقف (با دلیل)
async function openOverride(key) {
  const d = S.data, slot = d.slots.find(s => s.key === key), a = slot.assign;
  const list = [];
  for (const [fn, f] of Object.entries(d.files))
    if (compatible(slot, f.tags)) for (const s of f.stops) if (s.brake === slot.brake || s.brake === "unknown") list.push([fn, s]);
  const sys = a && a.auto ? a : (a && a.system) || null;
  modal(`<h3>تغییر توقف — ${esc(slot.label)}</h3>
    <p class="hint">انتخاب سامانه: ${sys ? `<b class="ltr">${esc(sys.file)} #${sys.stop}</b> (${esc(sys.rule || "قاعده ثابت")})` : "—"}.
      اگر توقف دیگری درست است، انتخابش کنید و <b>دلیل</b> را بنویسید. این تغییر با نام شما در گزارش مدیر ثبت می‌شود.</p>
    <canvas id="ovChart" class="chart"></canvas>
    <div class="hint" style="display:flex;gap:14px;margin-bottom:6px"><span>■ سرعت</span><span style="color:#2563eb">■ نیروی جلو</span><span style="color:#f97316">■ نیروی عقب</span></div>
    <table class="rt ov-t"><colgroup><col style="width:6%"><col style="width:30%"><col style="width:8%"><col style="width:11%"><col style="width:11%"><col style="width:11%"><col style="width:11%"><col style="width:12%"></colgroup>
    <thead><tr><th></th><th>فایل</th><th class="n">توقف</th><th class="n">V<small>km/h</small></th><th class="n">L<small>m</small></th><th class="n">Lc<small>m</small></th><th class="n">αmfdd<small>m/s²</small></th><th class="n">وضعیت</th></tr></thead><tbody>
    ${list.map(([fn, s]) => `<tr><td data-l=""><input type="radio" name="ovp" value="${esc(fn)}|${s.id}" ${a && a.file === fn && a.stop === s.id ? "checked" : ""} ${s.valid ? "" : "disabled"}></td>
      <td class="src"><bdi dir="ltr" title="${esc(fn)}">${esc(fn.replace(/\.run$/i, ""))}</bdi></td><td class="n num" data-l="توقف">${s.id}</td>
      <td class="n num" data-l="V">${s.V != null ? s.V.toFixed(2) : "—"}</td><td class="n num" data-l="L">${s.L != null ? s.L.toFixed(2) : "—"}</td>
      <td class="n num" data-l="Lc">${s.Lc != null ? s.Lc.toFixed(2) : "—"}</td><td class="n num" data-l="αmfdd">${s.amfdd != null ? s.amfdd.toFixed(2) : "—"}</td>
      <td class="n" data-l="وضعیت">${s.valid ? '<span class="chip ok">معتبر</span>' : `<span class="chip err">نامعتبر</span> <span class="hint">${esc(s.issues.join("؛ "))}</span>`}</td></tr>`).join("")
      || '<tr><td colspan="8" class="muted">هیچ توقفی در فایل‌های سازگار با این آزمون نیست.</td></tr>'}</tbody></table>
    <label class="hint" style="display:block;margin-top:12px">دلیل تغییر (اجباری)</label>
    <input class="f" id="ovReason" placeholder="مثلاً: راکب در این توقف دنده را عوض کرد">
    <div style="display:flex;gap:8px;margin-top:14px;flex-wrap:wrap">
      <button class="btn primary" id="ovSave">ثبت تغییر</button>
      ${a && !a.auto ? '<button class="btn" id="ovAuto">برگرداندن به انتخاب سامانه</button>' : ""}
      <button class="btn" data-close>انصراف</button></div>`, true);
  const showChart = async fn => {
    try { const c = await api(`/api/chart?bike=${encodeURIComponent(S.bike)}&file=${encodeURIComponent(fn)}`); if (c.chart) drawChart($("#ovChart"), c.chart, c.stops); } catch (e) {}
  };
  const first = (a && a.file) || (list[0] && list[0][0]); if (first) showChart(first);
  document.querySelectorAll("[name=ovp]").forEach(r => r.onchange = () => showChart(r.value.split("|")[0]));
  $("#ovSave").onclick = async () => {
    if (needWho()) return;
    const sel = document.querySelector("[name=ovp]:checked"); if (!sel) return toast("یک توقف انتخاب کنید", true);
    const reason = $("#ovReason").value.trim(); if (reason.length < 5) return toast("دلیل تغییر را روشن بنویسید", true);
    const [file, stop] = sel.value.split("|");
    if (await post("/api/assign", {slot: key, file, stop, reason})) closeModal();
  };
  const au = $("#ovAuto"); if (au) au.onclick = async () => { if (!needWho() && await post("/api/assign", {slot: key, auto: true})) closeModal(); };
}

// ---------------------------------------------------------------- پرتال، گوشی، بارگذاری
async function portalHelp() {
  let code = "";
  try { const src = await (await fetch("/static/portal_fill.js")).text(); code = src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/\n\s*/g, " "); } catch (e) {}
  modal(`<h3>پرکردن خودکار فرم پرتال</h3>
    <ol style="line-height:2.1;padding-right:18px;margin:6px 0">
      <li><b>یک بار:</b> نوار بوک‌مارک مرورگر را روشن کنید (Ctrl+Shift+B) و دکمه آبی زیر را روی آن بکشید.</li>
      <li>در پرتال، صفحه ویرایش نتایج آزمون ترمز همان موتورسیکلت را باز کنید.</li>
      <li>روی بوک‌مارک بزنید و پرونده را انتخاب کنید. فقط پرونده‌های <b>ثبت نهایی‌شده</b> فهرست می‌شوند.</li>
      <li>اگر در فرم از قبل عدد متفاوتی باشد، فهرست مغایرت‌ها نشان داده و برای مدیر ثبت می‌شود.</li>
      <li>فیلدهای پرشده زرد می‌شوند. عکس‌ها را اضافه کنید و <b>ذخیره را خودتان بزنید</b>.</li></ol>
    <p style="text-align:center;margin:16px 0"><a class="btn primary big" id="bm" href="javascript:${encodeURIComponent(code)}">پرکردن فرم ترمز</a></p>
    <p class="hint">این سامانه باید روی همین رایانه روشن باشد. اگر بوک‌مارک بگوید چند فیلد در فرم پیدا نشد، شاید فرم پرتال تغییر کرده؛ به مدیر خبر دهید.</p>
    <button class="btn" data-close>بستن</button>`);
  $("#bm").onclick = e => { e.preventDefault(); toast("این دکمه را روی نوار بوک‌مارک بکشید", true); };
}
async function phonePanel() {
  let j; try { j = await api("/api/lan_info"); } catch (e) { return toast(e.message, true); }
  const url = j.public || (j.urls || [])[0];
  let qr = "";
  if (url && window.qrcode) { const q = qrcode(0, "M"); q.addData(url); q.make(); qr = q.createSvgTag({cellSize: 5, margin: 2}); }
  modal(`<h3>ورود اطلاعات با گوشی کنار پیست</h3>
    ${!j.enabled || !j.has_code ? `<div class="alert warn">دسترسی گوشی هنوز روشن نیست. مدیر باید در «صفحه مدیر ← دسترسی گوشی» آن را روشن کند و یک کد ورود بگذارد.</div>` : ""}
    ${url ? `<div class="qr"><div class="code">${qr}</div><div><p style="margin:0 0 6px">${j.public
        ? "با <b>اینترنت گوشی</b> (هر جا، حتی کنار پیست) این کد را با دوربین گوشی بخوانید، یا آدرس را باز کنید:"
        : "گوشی را به <b>همان وای‌فای</b> این رایانه وصل کنید و این کد را با دوربین گوشی بخوانید، یا آدرس را باز کنید:"}</p>
      <p class="num" style="font-size:18px;font-weight:800;margin:4px 0">${esc(url)}</p>
      <p class="hint">بار اول کد ورود گوشی را می‌پرسد (از مدیر بگیرید). بعد صفحه را به صفحه اصلی گوشی اضافه کنید تا مثل یک برنامه باز شود.</p></div></div>`
      : `<div class="alert err">این رایانه به شبکه‌ای وصل نیست.</div>`}
    <p class="hint">اگر ویندوز پرسید که پایتون به شبکه دسترسی داشته باشد، «Allow» را بزنید (فقط شبکه خصوصی).</p>
    <button class="btn" data-close>بستن</button>`);
}
async function uploadPanel() {
  if (!S.testTypes) { try { S.testTypes = (await api("/api/test_types")).types; } catch (_) { S.testTypes = []; } }
  modal(`<h3>افزودن فایل‌های آزمون</h3>
    <p class="hint" style="margin-top:0">دو راه دارد، هر کدام راحت‌تر است:<br>
      <b>۱.</b> پوشه موتور را (مثلاً «002210 honda 150» با فایل‌های RUN داخلش) همین‌جا بکشید و رها کنید — نام پوشه همان نام پرونده می‌شود.<br>
      <b>۲.</b> نام موتور را بنویسید (یا از فهرست انتخاب کنید) و فقط فایل‌های RUN را رها کنید.<br>
      راه سوم بدون این صفحه: فایل‌ها را در ویندوز داخل پوشه <b>TESTs</b> و زیرپوشه همان موتور کپی کنید؛ سامانه خودش می‌خواند.</p>
    <label class="hint">نام پوشه موتورسیکلت (برای راه ۲)</label>
    <input class="f" id="upBike" list="bikeNames" placeholder="مثلاً: 002210 honda 150" value="${esc(S.bike || "")}">
    <datalist id="bikeNames">${S.bikes.map(b => `<option value="${esc(b.name)}">`).join("")}</datalist>
    <label class="hint" style="display:block;margin-top:10px">این فایل کدام آزمون است؟ <b>(کنار پیست، برای فایل‌های RUN___01 و مانند آن)</b></label>
    <select class="f" id="upTest"><option value="">نام فایل خودش نوع آزمون را دارد (khoshk ، babar ، glo ، …)</option>
      ${(S.testTypes || []).map(t => `<option value="${esc(t.key)}">${esc(t.label)}</option>`).join("")}</select>
    <div class="drop" id="drop" style="margin-top:10px">پوشه یا فایل‌ها را اینجا رها کنید یا <button class="btn small" id="pick">انتخاب فایل</button>
      <input type="file" id="fileInput" multiple accept=".RUN,.run" hidden></div>
    <p class="hint">کنار پیست: بعد از هر آزمون فایل را از رم‌ریدر بگذارید و نوعش را انتخاب کنید؛ سامانه همان لحظه می‌گوید قبول است یا باید تکرار شود و چرا.
      فایلی که قبلاً برای موتورسیکلت دیگری ثبت شده پذیرفته نمی‌شود.</p>
    <div id="upLog" class="hint"></div>
    <button class="btn" data-close>بستن</button>`);
  $("#pick").onclick = () => $("#fileInput").click();
  $("#fileInput").onchange = e => uploadFiles([...e.target.files]);
  const drop = $("#drop");
  drop.ondragover = e => { e.preventDefault(); drop.classList.add("on"); };
  drop.ondragleave = () => drop.classList.remove("on");
  drop.ondrop = async e => {
    e.preventDefault(); drop.classList.remove("on");
    const items = [...(e.dataTransfer.items || [])].map(i => i.webkitGetAsEntry && i.webkitGetAsEntry()).filter(Boolean);
    const dirs = items.filter(x => x.isDirectory);
    if (!dirs.length) return uploadFiles([...e.dataTransfer.files]);
    for (const dir of dirs) {
      const files = await new Promise(res => dir.createReader().readEntries(ents =>
        Promise.all(ents.filter(x => x.isFile && /\.run$/i.test(x.name)).map(x => new Promise(r => x.file(r)))).then(res)));
      if (!files.length) { $("#upLog").innerHTML += `<div>✕ پوشه «${esc(dir.name)}» فایل RUN ندارد</div>`; continue; }
      await uploadFiles(files, dir.name);
    }
  };
}
window.uploadPanel = uploadPanel; window.portalHelp = portalHelp;
async function uploadFiles(list, folder) {
  const bike = (folder || $("#upBike").value).trim();
  if (!bike) return toast("اول نام پوشه موتورسیکلت را بنویسید، یا خود پوشه را رها کنید", true);
  $("#upLog").innerHTML += `<div><b>${esc(bike)}</b></div>`;
  const test = folder ? "" : ($("#upTest") ? $("#upTest").value : "");
  let shown = false;
  for (const f of list) {
    $("#upLog").innerHTML += `<div class="hint" data-busy>در حال بارگذاری و بررسی ${esc(f.name)} …</div>`;
    const qs = `bike=${encodeURIComponent(bike)}&name=${encodeURIComponent(f.name)}&test=${encodeURIComponent(test)}` +
               `&mtime=${f.lastModified || ""}&user=${encodeURIComponent(who())}`;
    const r = await fetch(`/api/upload?${qs}`, {method: "POST", body: f, headers: HEAD});
    const j = await r.json().catch(() => ({}));
    document.querySelectorAll("[data-busy]").forEach(x => x.remove());
    $("#upLog").innerHTML += r.ok && j.quick ? quickCard(j) : `<div>${r.ok ? "✓" : "✕"} ${esc(f.name)} ${j.error ? "— " + esc(j.error) : ""}</div>`;
    shown = shown || !!j.quick;
  }
  S.data = null; await loadBikes();
  if (!shown || folder) go(bike);
  else $("#upLog").insertAdjacentHTML("beforeend", `<button class="btn" onclick="closeModal();go('${esc(bike).replace(/'/g, "\\'")}')">رفتن به پرونده</button>`);
}

function quickCard(j) {
  // نتیجه بررسی فوری یک فایل کنار پیست
  const q = j.quick, V = {pass: ["ok", "قبول — ادامه دهید"], fail: ["err", "رد — آزمون را تکرار کنید"],
                         repeat: ["err", "نامعتبر — آزمون را تکرار کنید"], pending: ["warn", "ثبت شد — نتیجه بعد از فایل مرحله دیگر"]}[q.verdict] || ["warn", q.verdict];
  const stops = (q.stops || []).map(x => `<tr><td>${x.id}</td><td>${esc(x.brake)}</td><td class="num ${x.speed_ok ? "" : "bad"}">${x.V ?? "—"}</td>
      <td class="num">${x.L ?? "—"}</td><td class="num">${x.mfdd ?? "—"}</td><td>${x.valid && x.speed_ok ? "✓" : "✕"}</td></tr>`).join("");
  return `<div class="card quick ${V[0]}" style="margin:10px 0;padding:12px">
    <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap"><span class="chip ${V[0]}" style="font-size:15px">${V[1]}</span>
      <b dir="ltr">${esc(j.file)}</b><span class="hint">${esc(q.test || "")}</span></div>
    ${(q.reasons || []).length ? `<ul style="margin:8px 0 0;padding-inline-start:18px">${q.reasons.map(r => `<li>${esc(r)}</li>`).join("")}</ul>` : ""}
    ${(q.device || []).length ? `<div class="alert warn" style="margin-top:8px"><div><b>آمادگی دستگاه:</b><ul style="margin:4px 0 0;padding-inline-start:18px">${q.device.map(d => `<li>${esc(d.text)}</li>`).join("")}</ul></div></div>` : ""}
    ${(q.results || []).length ? `<div style="margin-top:8px">${q.results.map(r => `<div>${esc(r.label)}: <b>${esc(r.value)}</b> ${r.note ? `<span class="hint">${esc(r.note)}</span>` : ""}</div>`).join("")}</div>` : ""}
    ${stops ? `<table class="t" style="margin-top:8px;font-size:13px"><tr><th>توقف</th><th>ترمز</th><th>V (km/h)</th><th>L (m)</th><th>MFDD</th><th></th></tr>${stops}</table>
      <div class="hint">سرعت آزمون این موتور Vp = ${q.vp} km/h</div>` : ""}</div>`;
}

// ---------------------------------------------------------------- ورود گوشی با کد
function accessScreen() {
  chrome(); $("#bottomnav").innerHTML = ""; $("#tools").innerHTML = "";
  $("#view").innerHTML = `<div class="card" style="max-width:420px;margin:40px auto;text-align:center">
    <div style="width:56px;height:56px;border-radius:18px;background:var(--brand);color:#fff;display:flex;align-items:center;justify-content:center;margin:0 auto 12px">${ICON.key}</div>
    <h2 style="margin-bottom:6px">ورود گوشی کارشناس</h2><p class="hint">کد ورود را از مدیر بگیرید. فقط یک بار لازم است.</p>
    <input class="f num" id="acode" inputmode="numeric" placeholder="کد ورود" style="text-align:center;font-size:20px;margin:10px 0">
    <input class="f" id="aname" placeholder="نام و نام خانوادگی شما" value="${esc(who())}" style="margin-bottom:14px">
    <button class="btn primary big" style="width:100%" id="aok">ورود</button></div>`;
  $("#aok").onclick = async () => {
    try {
      await api("/api/access", {code: $("#acode").value.trim()});
      lsSet("brake_lan_code", $("#acode").value.trim()); HEAD["X-Access-Code"] = $("#acode").value.trim();
      if ($("#aname").value.trim()) setWho($("#aname").value.trim());
      route();
    } catch (e) { toast(e.message, true); }
  };
}

// ---------------------------------------------------------------- شروع
readHash();
route();

// ---------------------------------------------------------------- حالت بدون اینترنت (offline.js)
function offBanner() {
  const q = OFF.queue, bad = q.filter(x => x.error), wait = q.length - bad.length;
  if (OFF.online && !q.length) return '<div id="offBar"></div>';
  const rows = bad.map(x => `<li><b>${esc(x.bike)}</b> · ${esc(x.key)} = <span class="num">${esc(x.value)}</span> — ${esc(x.error)}
      <button class="linkbtn" onclick="offRetry(${q.indexOf(x)});offTick()">دوباره</button> <button class="linkbtn" onclick="offDrop(${q.indexOf(x)});render()">حذف</button></li>`).join("");
  return `<div id="offBar" class="alert ${OFF.online ? "info" : "warn"}" style="display:block">
    <b>${OFF.online ? "اتصال برقرار است" : "بدون اتصال به سامانه — اطلاعات در همین گوشی ذخیره می‌شود."}</b>
    ${!OFF.online ? "<br>این صفحه را نبندید و رفرش نکنید. وقتی به وای‌فای دفتر برگشتید، خودکار ارسال می‌شود." : ""}
    ${wait ? `<br><span class="num">${wait}</span> مورد در صف ارسال` : ""}${OFF.online && wait ? ' <button class="btn small" onclick="offTick()">ارسال الان</button>' : ""}
    ${bad.length ? `<br><b>${bad.length} مورد ارسال نشد:</b><ul style="margin:4px 0 0">${rows}</ul>` : ""}</div>`;
}
function offPrepCard() {
  if (!(S.track || isMobile()) || !OFF.online) return "";
  const open = S.bikes.filter(b => !b.locked), ready = open.filter(b => OFF.cache[b.name]).length;
  return `<div class="card"><div class="card-h"><h3>کار بدون اینترنت کنار پیست</h3><div class="sp"></div>
      <span class="chip ${ready === open.length && open.length ? "ok" : "warn"}">${ready} از ${open.length} پرونده آماده</span></div>
    <p class="hint" style="margin-top:-6px">پیش از رفتن به پیست، روی وای‌فای دفتر این دکمه را بزنید. کنار پیست بدون هیچ شبکه‌ای می‌توانید
      «اطلاعات روز آزمون» را وارد کنید؛ برگشتید، خودکار ارسال می‌شود. صفحه را کنار پیست نبندید.</p>
    <button class="btn primary" id="offPrep">${ICON.phone}آماده‌سازی برای پیست</button></div>`;
}
async function offPrepare() {
  const open = S.bikes.filter(b => !b.locked);
  let ok = 0;
  for (const b of open) {
    try { offStore(await api("/api/case?bike=" + encodeURIComponent(b.name))); ok++; }
    catch (e) { if (isNetErr(e)) { OFF.online = false; break; } }
  }
  toast(`${ok} پرونده برای کار بدون اینترنت در گوشی آماده شد`);
  render();
}
async function offTick() {
  const before = OFF.online;
  const n = await offSync();
  if (!OFF.queue.length || n) {
    // آزمون اتصال وقتی صف خالی است
    if (!n) { try { await api("/api/hello"); OFF.online = true; } catch (e) { if (isNetErr(e)) OFF.online = false; } }
  }
  if (n) {
    toast(`${n} مورد ثبت‌شده کنار پیست به سامانه ارسال شد`);
    if (S.bike) { S.data = null; await route(); return; }
  }
  if (before !== OFF.online || n) { if (S.data && OFF.online && S.data.offline) { S.data = null; await route(); } else render(); }
  else { const ob = $("#offBar"); if (ob) ob.outerHTML = offBanner(); }
}
window.offTick = offTick; window.offRetry = offRetry; window.offDrop = offDrop;
document.addEventListener("click", e => { if (e.target.closest("#offPrep")) offPrepare(); });
window.addEventListener("online", offTick);
window.addEventListener("offline", () => { OFF.online = false; const ob = $("#offBar"); if (ob) ob.outerHTML = offBanner(); });
setInterval(offTick, 15000);
