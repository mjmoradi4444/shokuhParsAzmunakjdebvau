/* پرکردن فرم نتایج آزمون ترمز در پرتال parsazmoon.com از روی سامانه محلی.
   به‌صورت «بوک‌مارک» اجرا می‌شود. هیچ‌وقت دکمه «ذخیره» را نمی‌زند.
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
    if (!c.cases.length) { alert("در سامانه آزمون ترمز هنوز پرونده‌ای باز نشده است."); return; }
    const list = c.cases.map((x, i) => `${i + 1}) ${x.name}${x.approved ? "  ✓ تأییدشده" : "  (پیش‌نویس)"}`).join("\n");
    const pick = prompt("داده کدام پرونده در این فرم نوشته شود؟ شماره را بنویسید:\n\n" + list, "1");
    if (!pick) return;
    const cs = c.cases[parseInt(pick, 10) - 1];
    if (!cs) { alert("شماره نامعتبر است."); return; }
    data = await (await fetch(APP + "/api/portal_fill?bike=" + encodeURIComponent(cs.name))).json();
  } catch (e) {
    const t = prompt("سامانه آزمون ترمز روی این رایانه در دسترس نیست.\nاگر در سامانه دکمه «کپی برای پرتال» را زده‌اید، متن را اینجا بچسبانید (Ctrl+V):");
    if (!t) return;
    try { data = JSON.parse(t); } catch (_) { alert("متن چسبانده‌شده معتبر نیست."); return; }
  }
  if (!data || data.error || !data.values) { alert((data && data.error) || "داده‌ای دریافت نشد."); return; }
  if (!data.approval_valid && !confirm(`پرونده «${data.bike}» هنوز توسط مدیر فنی تأیید نشده` +
      (data.errors ? ` و ${data.errors} خطا دارد` : "") + ".\nبا این حال فرم پر شود؟")) return;

  const vals = data.values, names = Object.keys(vals);
  /* مقدار فعلی فیلد؛ منوی کشویی‌ای که در فرم هیچ گزینه انتخاب‌شده‌ای ندارد «خالی» حساب می‌شود */
  const curVal = el => el.tagName === "SELECT"
    ? ([...el.options].some(o => o.defaultSelected) || el.dataset.brakeFilled ? el.value : "")
    : (el.value || "").trim();
  const els = n => form.querySelectorAll(`[name="${CSS.escape(n)}"]:not([type=hidden]):not([type=file])`);
  const notInForm = [], conflicts = new Set();
  for (const n of names) {
    const list = els(n);
    if (!list.length) { notInForm.push(n); continue; }
    list.forEach(el => { const cur = curVal(el); if (cur && cur !== String(vals[n])) conflicts.add(n); });
  }
  let overwrite = false;
  if (conflicts.size) overwrite = confirm(`${conflicts.size} فیلد از قبل مقدار دیگری دارد.\n\n` +
      "OK = مقدار سامانه جایگزین شود\nCancel = فقط فیلدهای خالی پر شوند");
  let filled = 0, same = 0; const kept = [], badOpt = [];
  for (const n of names) {
    const v = String(vals[n]);
    els(n).forEach(el => {
      const cur = curVal(el);
      if (cur === v) { same++; return; }
      if (cur && !overwrite) { kept.push(n); el.style.outline = "2px solid #e67e22"; return; }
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
  const old = document.getElementById("brakeFillPanel"); if (old) old.remove();
  const p = document.createElement("div");
  p.id = "brakeFillPanel";
  p.style.cssText = "position:fixed;left:16px;bottom:16px;z-index:99999;background:#fff;border:2px solid #2c6aa0;" +
    "border-radius:8px;padding:12px 14px;max-width:380px;font:13px Tahoma;direction:rtl;box-shadow:0 4px 18px rgba(0,0,0,.25)";
  p.innerHTML = `<b>پرونده ${data.bike}</b>${data.approval_valid ? " ✓ تأییدشده" : " — پیش‌نویس"}<br>
    پر شد: <b>${filled}</b> فیلد (زرد) · از قبل همین مقدار: ${same}<br>` +
    (kept.length ? `مقدار قبلی نگه داشته شد: ${kept.length} (کادر نارنجی)<br>` : "") +
    (badOpt.length ? `گزینه در فرم نبود: ${badOpt.join("، ")}<br>` : "") +
    (notInForm.length ? `در این فرم نیست: ${notInForm.length} فیلد<br>` : "") +
    `<div style="margin-top:6px;color:#b42318"><b>فرم ذخیره نشده است.</b> مقادیر را بررسی کنید، عکس‌ها را اضافه کنید و سپس دکمه «ذخیره» را خودتان بزنید.</div>
    <button style="margin-top:8px" onclick="this.parentNode.remove()">بستن</button>`;
  document.body.appendChild(p);
})();
