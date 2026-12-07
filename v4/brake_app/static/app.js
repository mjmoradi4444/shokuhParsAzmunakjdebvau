/* سامانه ساده (نسخه ۴) — صفحه کارشناس: ۱) نتایج  ۲) اطلاعات روز آزمون  ۳) ثبت نهایی */
let S = {bike: null, data: null, bikes: []};
const who = () => $("#who").value.trim();
$("#who").value = lsGet("brake_v4_user");
$("#who").onchange = () => { lsSet("brake_v4_user", who()); $("#who").classList.toggle("need", !who()); };
function needWho() {
  if (who()) return false;
  $("#who").classList.add("need"); $("#who").focus();
  toast("اول نام خودتان را در بالای صفحه (کادر «کارشناس») بنویسید", true); return true;
}

async function loadBikes() {
  const j = await api("/api/bikes");
  S.bikes = j.bikes;
  $("#ver").textContent = "نسخه " + j.version;
  $("#bikeNames").innerHTML = j.bikes.map(b => `<option value="${esc(b.name)}">`).join("");
  $("#bikes").innerHTML = j.bikes.map(b => `
    <button class="bike ${b.name === S.bike ? "on" : ""}" data-bike="${esc(b.name)}">
      <div class="n"><bdi dir="ltr">${esc(b.name)}</bdi></div>
      <div class="m">${b.runs} فایل RUN ${b.locked ? '<span class="chip ok">ثبت نهایی</span>' : (b.updated ? '<span class="chip warn">در حال تکمیل</span>' : '<span class="chip mute">جدید</span>')}</div>
    </button>`).join("") || '<div class="hint">پوشه‌ای در TESTs نیست.</div>';
}
$("#bikes").addEventListener("click", e => { const b = e.target.closest("[data-bike]"); if (b) openBike(b.dataset.bike); });

async function openBike(bike) {
  S.bike = bike;
  $("#main").innerHTML = '<div class="empty">در حال خواندن فایل‌های RUN و محاسبه…</div>';
  document.querySelectorAll(".bike").forEach(x => x.classList.toggle("on", x.dataset.bike === bike));
  try { S.data = await api("/api/case?bike=" + encodeURIComponent(bike)); render(); }
  catch (e) { $("#main").innerHTML = `<div class="empty">${esc(e.message)}</div>`; }
}
async function post(path, body) {
  try { S.data = await api(path, Object.assign({bike: S.bike, user: who()}, body)); render(); loadBikes().catch(() => {}); return true; }
  catch (e) { toast(e.message, true); return false; }
}

// ---------------------------------------------------------------- صفحه پرونده
function render() {
  const d = S.data, r = d.result, lk = r.locked;
  const errs = r.issues.filter(i => i.level === "error");
  const status = r.lock_valid ? '<span class="chip ok">ثبت نهایی شده</span>'
    : lk ? '<span class="chip err">ثبت نهایی باطل شده</span>'
    : r.ready ? '<span class="chip warn">آماده ثبت نهایی</span>' : '<span class="chip err">نیازمند تکمیل</span>';
  $("#main").innerHTML = `
  <div class="card casehead">
    <h2><bdi dir="ltr">${esc(d.bike)}</bdi></h2> ${status}
    <div style="flex:1"></div>
    <button class="btn" onclick="exp('html')">نسخه چاپی</button>
    <button class="btn" onclick="exp('xlsx')">اکسل</button>
  </div>
  ${stepResults()}
  ${stepManual()}
  ${stepLock(errs)}`;
  bind();
}
const F = key => (S.data.result.fields.find(f => f.key === key) || {});
const V = key => F(key).value;
const verdict = v => v === "تایید" ? '<span class="chip ok">قبول</span>' : v === "مردود" ? '<span class="chip err">مردود</span>' : '<span class="chip mute">—</span>';
const naKey = g => g === "type0" ? "comb" : g;

function stepResults() {
  const d = S.data, r = d.result, na = d.case.na || {}, locked = !!r.locked;
  const groups = {};
  for (const s of d.slots) (groups[s.group] ||= []).push(s);
  const integ = r.integrity.map(c => `<div class="check ${c.ok ? "ok" : "no"}"><b>${c.ok ? "✔" : "✘"} ${esc(c.name)}</b>${esc(c.text)}</div>`).join("");
  const grpRes = g => g === "type0" ? "" : verdict(V(g + "_res"));
  const rows = Object.entries(groups).map(([g, slots]) => {
    const skip = g !== "type0" && na[g];
    const head = `<tr class="g"><td colspan="9">${esc(d.groups[g])} ${skip ? '<span class="chip mute">انجام نشده</span>' : grpRes(g)}
      ${locked ? "" : `<label class="hint" style="float:left;font-weight:400"><input type="checkbox" data-na="${naKey(g)}" ${na[naKey(g)] ? "checked" : ""}>
      ${g === "type0" ? "ترمزگیری همزمان انجام نشده" : "این آزمون انجام نشده"}</label>`}</td></tr>`;
    if (skip) return head;
    return head + slots.map(s => {
      if (s.brake === "combined" && na.comb) return `<tr class="na"><td>${esc(s.label.split("— ").pop())}</td><td colspan="8">انجام نشده</td></tr>`;
      const a = s.assign, k = s.key;
      const name = esc(s.label.split("— ").slice(1).join("— ") || s.label);
      if (!a) return `<tr><td>${name}</td><td colspan="7"><span class="chip err">توقف معتبری در فایل‌ها پیدا نشد</span>
        <span class="hint">فایل این آزمون را اضافه کنید یا اگر انجام نشده، تیک «انجام نشده» را بزنید.</span></td>
        <td>${locked ? "" : `<button class="linkbtn" data-ov="${k}">انتخاب دستی</button>`}</td></tr>`;
      return `<tr class="${a.auto ? "" : "ov"}"><td>${name}${a.auto ? "" : '<div><span class="chip warn">انتخاب دستی کارشناس</span></div>'}</td>
        <td class="src">${esc(a.file)} · #${a.stop}</td>
        <td class="num">${fmt(V(k + "_V"))}</td><td class="num">${fmt(V(k + "_L"))}</td><td class="num">${fmt(V(k + "_Lc"))}</td>
        <td class="num">${fmt(V(k + "_amfdd"))}</td><td class="num">${fmt(V(k + "_N"))}</td>
        <td>${g === "type0" ? verdict(V(k + "_res")) : ""}</td>
        <td>${locked ? "" : `<button class="linkbtn" data-ov="${k}">${a.auto ? "تغییر" : "ویرایش"}</button>`}</td></tr>`;
    }).join("");
  }).join("");
  const ok = r.integrity.every(c => c.ok);
  return `<div class="card step ${ok ? "done" : "bad"}">
    <h3><span class="n">۱</span> نتایج محاسبه‌شده از فایل‌های دستگاه</h3>
    <div class="hint">همه اعداد مستقیم از فایل‌های RUN محاسبه شده‌اند و قابل تایپ نیستند. توقف هر آزمون با یک قاعده ثابت انتخاب می‌شود
      (معتبر، نزدیک‌ترین سرعت به Vp؛ برای آزمون داغ اتلاف حرارت، آخرین توقف چرخه گرم‌کردن).</div>
    <div class="checks">${integ}</div>
    <table class="rt"><thead><tr><th>آزمون</th><th>فایل · توقف</th><th>V (km/h)</th><th>L (m)</th><th>Lc (m)</th><th>αmfdd (m/s²)</th><th>نیرو (N)</th><th>نتیجه</th><th></th></tr></thead>
    <tbody>${rows}</tbody></table>
  </div>`;
}

const SELECTS = {water_front: ["", "خیر", "بله", "-"], water_rear: ["", "خیر", "بله", "-"]};
function stepManual() {
  const r = S.data.result, man = S.data.case.manual || {}, locked = !!r.locked;
  const fs = r.fields.filter(f => f.source === "ورود دستی");
  const miss = fs.filter(f => f.status === "missing").length;
  const secs = {};
  for (const f of fs) (secs[f.section] ||= []).push(f);
  const inp = f => {
    const cur = man[f.key] ?? "";
    if (locked) return `<div class="val"><b>${esc(cur || "—")}</b></div>`;
    if (SELECTS[f.key]) return `<select data-man="${f.key}">${SELECTS[f.key].map(o => `<option ${o === cur ? "selected" : ""}>${o}</option>`).join("")}</select>`;
    return `<input data-man="${f.key}" value="${esc(cur)}" class="${f.kind === "text" ? "" : "ltr"}" placeholder="${f.status === "missing" ? "لازم است" : "اختیاری"}">`;
  };
  return `<div class="card step ${miss ? "" : "done"}">
    <h3><span class="n">۲</span> اطلاعات روز آزمون ${miss ? `<span class="chip err">${miss} مورد خالی</span>` : '<span class="chip ok">کامل</span>'}</h3>
    <div class="hint">فقط چیزهایی که دستگاه ثبت نمی‌کند: شرایط محیطی، دمای ترمزها، دنده، وجود آب در کاسه ترمز. هر تغییر خودکار ذخیره می‌شود.</div>
    ${Object.entries(secs).map(([sec, list]) => `<div class="msec">${esc(sec)}</div><div class="mgrid">${list.map(f =>
      `<div class="mf ${f.status === "missing" ? "missing" : ""}"><label>${esc(f.label)} ${f.unit && !/\(/.test(f.label) ? `<span class="ltr">(${esc(f.unit)})</span>` : ""}</label>${inp(f)}</div>`).join("")}</div>`).join("")}
  </div>`;
}

function stepLock(errs) {
  const r = S.data.result, lk = r.locked;
  const warns = r.issues.filter(i => i.level === "warning"), infos = r.issues.filter(i => i.level === "info");
  const li = list => list.map(i => `<li class="${i.level}"><span class="w">${esc(i.where)}:</span>${esc(i.text)}</li>`).join("");
  const reps = (S.data.case.portal_reports || []).slice().reverse();
  let body;
  if (lk) {
    body = `<div class="locked">${r.lock_valid ? "✔ این پرونده ثبت نهایی و قفل شده است." : "✘ داده‌ها پس از ثبت نهایی تغییر کرده‌اند؛ مدیر باید پرونده را بررسی کند."}<br>
      ثبت توسط <b>${esc(lk.by)}</b> در <span class="num">${esc(lk.at)}</span> · اثرانگشت <span class="ltr">${esc(lk.fingerprint.slice(0, 16))}…</span><br>
      حالا در پرتال صفحه نتایج این موتورسیکلت را باز کنید و بوک‌مارک «پرکردن فرم ترمز (نسخه ۴)» را بزنید. برای تغییر، فقط مدیر می‌تواند پرونده را باز کند.</div>
      ${reps.length ? `<div class="msec">گزارش‌های پرتال</div><ul class="issues">${reps.map(p => `<li class="${p.discrepancies.length ? "warning" : "info"}">
        <span class="num">${esc(p.at)}</span> — سفارش ${esc(p.order || "؟")} · پر شد ${p.filled} · ${p.discrepancies.length ? `<b>${p.discrepancies.length} مغایرت</b> با عدد قبلی پرتال` : "بدون مغایرت"}</li>`).join("")}</ul>` : ""}`;
  } else {
    body = `${errs.length ? `<p class="hint">تا وقتی این موارد قرمز رفع نشوند، ثبت نهایی ممکن نیست:</p><ul class="issues">${li(errs)}</ul>`
        : '<p class="hint">همه‌چیز کامل است. با ثبت نهایی، پرونده قفل می‌شود و فقط همین اعداد به پرتال می‌رود.</p>'}
      ${warns.length ? `<details ${errs.length ? "" : "open"}><summary>${warns.length} هشدار (مانع ثبت نیست؛ در گزارش مدیر دیده می‌شود)</summary><ul class="issues">${li(warns)}</ul></details>` : ""}
      ${infos.length ? `<details><summary>${infos.length} توضیح محاسبه</summary><ul class="issues">${li(infos)}</ul></details>` : ""}
      <div style="display:flex;gap:10px;align-items:center;margin-top:12px">
        <button class="btn primary big" id="lock" ${r.ready ? "" : "disabled"}>ثبت نهایی و قفل پرونده</button>
        <span class="hint">به نام: <b>${esc(who() || "— (نام را در بالای صفحه بنویسید)")}</b></span></div>`;
  }
  return `<div class="card step ${lk && r.lock_valid ? "done" : (errs.length ? "bad" : "")}">
    <h3><span class="n">۳</span> ثبت نهایی</h3>${body}</div>`;
}

function bind() {
  document.querySelectorAll("[data-man]").forEach(el => el.onchange = () => {
    if (needWho()) return; post("/api/manual", {values: {[el.dataset.man]: el.value.trim()}});
  });
  document.querySelectorAll("[data-na]").forEach(el => el.onchange = () => {
    if (needWho()) { el.checked = !el.checked; return; }
    post("/api/na", {group: el.dataset.na, value: el.checked});
  });
  document.querySelectorAll("[data-ov]").forEach(el => el.onclick = () => openOverride(el.dataset.ov));
  const lb = $("#lock"); if (lb) lb.onclick = () => {
    if (needWho()) return;
    if (confirm(`پرونده «${S.bike}» به نام «${who()}» ثبت نهایی و قفل شود؟\nبعد از این، فقط مدیر می‌تواند آن را باز کند.`))
      post("/api/lock", {name: who()}).then(ok => ok && toast("ثبت نهایی شد"));
  };
}
window.exp = f => {
  if (f === "html") window.open(`/api/export?fmt=html&bike=${encodeURIComponent(S.bike)}`, "_blank");
  else location.href = `/api/export?fmt=${f}&bike=${encodeURIComponent(S.bike)}`;
};

// ---------------------------------------------------------------- تغییر دستی توقف (با دلیل)
async function openOverride(key) {
  const d = S.data, slot = d.slots.find(s => s.key === key), a = slot.assign;
  const list = [];
  for (const [fn, f] of Object.entries(d.files))
    if (compatible(slot, f.tags)) for (const s of f.stops) if (s.brake === slot.brake || s.brake === "unknown") list.push([fn, s]);
  const sysPick = a && a.auto ? a : (a && a.system) || null;
  $("#ovBox").innerHTML = `
    <h3 style="margin-top:0">تغییر توقف — ${esc(slot.label)}</h3>
    <p class="hint">انتخاب سامانه: ${sysPick ? `<b class="ltr">${esc(sysPick.file)} #${sysPick.stop}</b> (${esc(sysPick.rule || "قاعده ثابت")})` : "—"}.
      اگر توقف دیگری درست است، آن را انتخاب کنید و <b>دلیل</b> را بنویسید. این تغییر با نام شما در گزارش مدیر ثبت می‌شود.</p>
    <canvas id="ovChart" style="height:220px"></canvas>
    <table class="rt"><thead><tr><th></th><th>فایل</th><th>#</th><th>V</th><th>L</th><th>Lc</th><th>αmfdd</th><th>وضعیت</th></tr></thead><tbody>
    ${list.map(([fn, s]) => `<tr><td><input type="radio" name="ovp" value="${esc(fn)}|${s.id}" ${a && a.file === fn && a.stop === s.id ? "checked" : ""} ${s.valid ? "" : "disabled"}></td>
      <td class="src">${esc(fn)}</td><td class="num">${s.id}</td><td class="num">${fmt(s.V)}</td><td class="num">${fmt(s.L)}</td>
      <td class="num">${fmt(s.Lc)}</td><td class="num">${fmt(s.amfdd)}</td>
      <td>${s.valid ? '<span class="chip ok">معتبر</span>' : `<span class="chip err">نامعتبر</span> <span class="hint">${esc(s.issues.join("؛ "))}</span>`}</td></tr>`).join("")
      || '<tr><td colspan="8" class="muted">هیچ توقفی در فایل‌های سازگار با این آزمون نیست.</td></tr>'}</tbody></table>
    <div class="form" style="margin-top:12px"><label>دلیل تغییر (اجباری)</label><input id="ovReason" placeholder="مثلاً: راکب در این توقف دنده را عوض کرد"></div>
    <div style="display:flex;gap:8px;margin-top:12px">
      <button class="btn primary" id="ovSave">ثبت تغییر</button>
      ${a && !a.auto ? '<button class="btn" id="ovAuto">برگرداندن به انتخاب سامانه</button>' : ""}
      <button class="btn" data-close>انصراف</button></div>`;
  $("#mOverride").classList.add("on");
  const showChart = async fn => {
    try {
      const c = await api(`/api/chart?bike=${encodeURIComponent(S.bike)}&file=${encodeURIComponent(fn)}`);
      if (c.chart) drawChart($("#ovChart"), c.chart, c.stops);
    } catch (e) { /* نمودار اختیاری است */ }
  };
  const first = (a && a.file) || (list[0] && list[0][0]);
  if (first) showChart(first);
  document.querySelectorAll("[name=ovp]").forEach(r => r.onchange = () => showChart(r.value.split("|")[0]));
  $("#ovSave").onclick = async () => {
    if (needWho()) return;
    const sel = document.querySelector("[name=ovp]:checked");
    if (!sel) return toast("یک توقف انتخاب کنید", true);
    const reason = $("#ovReason").value.trim();
    if (reason.length < 5) return toast("دلیل تغییر را روشن بنویسید", true);
    const [file, stop] = sel.value.split("|");
    if (await post("/api/assign", {slot: key, file, stop, reason})) $("#mOverride").classList.remove("on");
  };
  const au = $("#ovAuto"); if (au) au.onclick = async () => {
    if (needWho()) return;
    if (await post("/api/assign", {slot: key, auto: true})) $("#mOverride").classList.remove("on");
  };
}

// ---------------------------------------------------------------- دکمه پرتال و بارگذاری
$("#btnPortal").onclick = async () => {
  try {
    const src = await (await fetch("/static/portal_fill.js")).text();
    const code = src.replace(/\/\*[\s\S]*?\*\//g, "").replace(/\n\s*/g, " ");
    $("#bmLink").href = "javascript:" + encodeURIComponent(code);
    $("#bmLink").onclick = e => { e.preventDefault(); toast("این دکمه را روی نوار بوک‌مارک بکشید، اینجا کلیک نکنید", true); };
    $("#mPortal").classList.add("on");
  } catch (e) { toast(e.message, true); }
};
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
if (!who()) $("#who").classList.add("need");
loadBikes().catch(e => toast(e.message, true));
