/* نسخه ۴ — پرکردن و کنترل فرم نتایج آزمون ترمز در پرتال parsazmoon.com از روی سامانه محلی.
   به‌صورت «بوک‌مارک» اجرا می‌شود. هیچ‌وقت دکمه «ذخیره» را نمی‌زند.
   فقط پرونده‌های ثبت‌نهایی‌شده. اگر فرم از قبل عددی متفاوت داشته باشد، مغایرت برای مدیر گزارش می‌شود.
   توجه: در این فایل از توضیح یک‌خطی (//) استفاده نکنید؛ در بوک‌مارک همه خطوط یکی می‌شوند. */
(async () => {
  const APP = "http://127.0.0.1:8765";
  const form = document.getElementById("resultForm");
  if (!form || !/order_items\/edit/.test(location.pathname)) {
    alert("این دکمه را در صفحه ویرایش نتایج آزمون ترمز پرتال (order_items/edit) بزنید.");
    return;
  }
  let data = null;
  try {
    const c = await (await fetch(APP + "/api/portal_cases")).json();
    if (!c.cases.length) { alert("در سامانه آزمون ترمز هنوز هیچ پرونده‌ای ثبت نهایی نشده است."); return; }
    const list = c.cases.map((x, i) => `${i + 1}) ${x.name}`).join("\n");
    const pick = prompt("نتایج کدام موتورسیکلت در این فرم نوشته شود؟ شماره را بنویسید:\n\n" + list, "1");
    if (!pick) return;
    const cs = c.cases[parseInt(pick, 10) - 1];
    if (!cs) { alert("شماره نامعتبر است."); return; }
    data = await (await fetch(APP + "/api/portal_fill?bike=" + encodeURIComponent(cs.name))).json();
  } catch (e) {
    alert("سامانه آزمون ترمز روی این رایانه روشن نیست یا مرورگر اجازه اتصال نداد. سامانه را اجرا کنید و دوباره بزنید.");
    return;
  }
  if (!data || data.error || !data.values) { alert((data && data.error) || "داده‌ای دریافت نشد."); return; }

  const vals = data.values, names = Object.keys(vals), labels = data.labels || {};
  const curVal = el => el.tagName === "SELECT"
    ? ([...el.options].some(o => o.defaultSelected) || el.dataset.brakeFilled ? el.value : "")
    : (el.value || "").trim();
  const same = (a, b) => a === b || (a !== "" && b !== "" && !isNaN(Number(a)) && !isNaN(Number(b)) && Number(a) === Number(b));
  const els = n => form.querySelectorAll(`[name="${CSS.escape(n)}"]:not([type=hidden]):not([type=file])`);
  const disc = [], notInForm = [];
  for (const n of names) {
    const list = els(n);
    if (!list.length) { notInForm.push(n); continue; }
    const cur = curVal(list[0]);
    if (cur && !same(cur, String(vals[n]))) disc.push({name: n, label: labels[n] || n, portal: cur, system: String(vals[n])});
  }
  let mode = "fill";
  if (disc.length) {
    const sample = disc.slice(0, 8).map(d => `• ${d.label}: پرتال ${d.portal} ← سامانه ${d.system}`).join("\n");
    mode = confirm(`در این فرم ${disc.length} فیلد از قبل عددی متفاوت با نتیجه ثبت‌شده سامانه دارد:\n\n${sample}` +
      (disc.length > 8 ? "\n…" : "") + "\n\nاین مغایرت‌ها برای مدیر ثبت می‌شود.\nOK = اعداد سامانه جایگزین شود\nCancel = فقط مقایسه (چیزی تغییر نکند)")
      ? "fill" : "compare";
  }
  let filled = 0, okSame = 0; const badOpt = [];
  for (const n of names) {
    const v = String(vals[n]);
    els(n).forEach(el => {
      const cur = curVal(el);
      if (same(cur, v)) { okSame++; el.style.background = "#e3f4ea"; return; }
      if (mode === "compare") { if (cur) el.style.outline = "2px solid #b42318"; return; }
      if (el.tagName === "SELECT" && ![...el.options].some(o => o.value === v)) { badOpt.push(`${n}=${v}`); return; }
      el.value = v;
      el.dispatchEvent(new Event("input", {bubbles: true}));
      el.dispatchEvent(new Event("change", {bubbles: true}));
      el.dataset.brakeFilled = "1";
      el.style.background = "#fff3a8";
      el.title = "پرشده توسط سامانه آزمون ترمز — پرونده " + data.bike;
      filled++;
    });
  }
  const m = location.pathname.match(/edit\/(\d+)/);
  let sent = false;
  try {
    const r = await fetch(APP + "/api/portal_report", {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({bike: data.bike, url: location.href, order: m ? m[1] : "", mode: mode, filled: filled, same: okSame, discrepancies: disc, total: names.length, not_in_form: notInForm})});
    sent = r.ok;
  } catch (e) { sent = false; }
  const old = document.getElementById("brakeFillPanel"); if (old) old.remove();
  const p = document.createElement("div");
  p.id = "brakeFillPanel";
  p.style.cssText = "position:fixed;left:16px;bottom:16px;z-index:99999;background:#fff;border:2px solid #2c6aa0;" +
    "border-radius:8px;padding:12px 14px;max-width:400px;font:13px Tahoma;direction:rtl;box-shadow:0 4px 18px rgba(0,0,0,.25)";
  p.innerHTML = `<b>پرونده ${data.bike}</b> ✓ ثبت نهایی (${data.locked ? data.locked.by : ""})<br>` +
    (mode === "fill" ? `پر شد: <b>${filled}</b> فیلد (زرد)` : "<b>فقط مقایسه — چیزی تغییر نکرد</b>") +
    ` · از قبل درست: ${okSame} (سبز)<br>` +
    (disc.length ? `<span style="color:#b42318">مغایرت با عدد قبلی پرتال: <b>${disc.length}</b></span><br>` : "") +
    (badOpt.length ? `گزینه در فرم نبود: ${badOpt.join("، ")}<br>` : "") +
    (notInForm.length > names.length * 0.1
      ? `<div style="background:#fef3c7;padding:6px;border-radius:6px;margin:4px 0"><b>${notInForm.length} فیلد در این فرم پیدا نشد.</b> شاید فرم پرتال تغییر کرده است؛ به مدیر خبر دهید.</div>`
      : (notInForm.length ? `در این فرم نیست: ${notInForm.length} فیلد<br>` : "")) +
    (sent ? "گزارش برای مدیر ثبت شد.<br>" : "<span style=\"color:#b42318\">گزارش برای مدیر ثبت نشد.</span><br>") +
    `<div style="margin-top:6px;color:#b42318"><b>فرم ذخیره نشده است.</b> عکس‌ها را اضافه کنید و سپس دکمه «ذخیره» را خودتان بزنید.</div>
    <button style="margin-top:8px" onclick="this.parentNode.remove()">بستن</button>`;
  document.body.appendChild(p);
})();
