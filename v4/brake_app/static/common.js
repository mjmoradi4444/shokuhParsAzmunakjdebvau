"use strict";
const $ = (s, r = document) => r.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const fmt = (x, d = 2) => (x === null || x === undefined || x === "") ? "—" : (typeof x === "number" ? x.toFixed(d).replace(/(\.\d*?)0+$/, "$1").replace(/\.$/, "") : x);
const BR = {front: "جلو", rear: "عقب", combined: "همزمان", unknown: "نامشخص"};
const HEAD = {"ngrok-skip-browser-warning": "1"};   // دسترسی از اینترنت (ngrok): بدون صفحه هشدار ngrok
const lsGet0 = k => { try { return localStorage.getItem(k) || ""; } catch (_) { return ""; } };
if (lsGet0("brake_lan_code")) HEAD["X-Access-Code"] = lsGet0("brake_lan_code");
const P = d => `<svg class="i" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">${d}</svg>`;
const ICON = {
  list: P('<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M7 9h10M7 13h10M7 17h6"/>'),
  gauge: P('<path d="M12 14l4-4"/><path d="M3.3 17a9 9 0 1 1 17.4 0"/><circle cx="12" cy="14" r="1.5"/>'),
  edit: P('<path d="M4 20h4L19 9l-4-4L4 16v4z"/><path d="M13.5 6.5l4 4"/>'),
  lock: P('<rect x="4" y="10" width="16" height="11" rx="3"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>'),
  portal: P('<path d="M14 3h7v7"/><path d="M10 14L21 3"/><path d="M21 14v5a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5"/>'),
  phone: P('<rect x="7" y="2" width="10" height="20" rx="3"/><path d="M11 18h2"/>'),
  chart: P('<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>'),
  upload: P('<path d="M12 16V4M7 9l5-5 5 5"/><path d="M4 16v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3"/>'),
  refresh: P('<path d="M20 11a8 8 0 0 0-14.6-4.5L4 8"/><path d="M4 4v4h4"/><path d="M4 13a8 8 0 0 0 14.6 4.5L20 16"/><path d="M20 20v-4h-4"/>'),
  back: P('<path d="M9 6l6 6-6 6"/>'),
  check: P('<path d="M5 12l5 5L20 7"/>'),
  shield: P('<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6l8-3z"/><path d="M9 12l2 2 4-4"/>'),
  settings: P('<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>'),
  key: P('<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M17 6l3 3"/>'),
  sun: P('<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>'),
  clip: P('<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V3h6v1M8.5 10h7M8.5 14h7M8.5 18h4"/>'),
  print: P('<path d="M6 9V3h12v6"/><rect x="3" y="9" width="18" height="8" rx="2"/><path d="M6 14h12v7H6z"/>'),
  sheet: P('<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M4 9h16M4 15h16M10 3v18"/>'),
  user: P('<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>'),
};
async function api(path, body) {
  const opt = body === undefined ? {headers: HEAD} : {method: "POST", headers: Object.assign({"Content-Type": "application/json"}, HEAD), body: JSON.stringify(body)};
  const r = await fetch(path, opt);
  const j = await r.json().catch(() => null);
  if (j === null) { const e = new Error("پاسخ نامعتبر از سرور (شاید اتصال قطع است)"); e.status = 0; throw e; }
  if (!r.ok || j.error) { const e = new Error(j.error || r.statusText); e.status = r.status; e.login = j.login; e.access = j.access; throw e; }
  return j;
}
function toast(msg, err) {
  const t = $("#toast"); t.textContent = msg; t.className = "toast" + (err ? " err" : "");
  t.style.display = "block"; clearTimeout(toast._t); toast._t = setTimeout(() => t.style.display = "none", err ? 6000 : 2400);
}
const lsGet = k => { try { return localStorage.getItem(k) || ""; } catch (_) { return ""; } };
const lsSet = (k, v) => { try { localStorage.setItem(k, v); } catch (_) {} };
document.addEventListener("click", e => { const b = e.target.closest("[data-close]"); if (b) b.closest(".modal").classList.remove("on"); });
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
  g.font = "11px Vazirmatn, Tahoma"; g.direction = "ltr"; g.textAlign = "left"; g.fillStyle = "#5d6b7c"; g.strokeStyle = "#eef1f4";
  for (let v = 0; v <= vmax; v += 20) { g.beginPath(); g.moveTo(pad.l, Yv(v)); g.lineTo(W - pad.r, Yv(v)); g.stroke(); g.fillText(v, 8, Yv(v) + 4); }
  const step = Math.pow(10, Math.floor(Math.log10((t1 - t0) / 6)));
  for (let t = Math.ceil(t0 / step) * step; t <= t1; t += step * (((t1 - t0) / step) > 12 ? 5 : 1)) g.fillText(Math.round(t), X(t) - 6, H - 6);
  for (const s of stops) {
    g.fillStyle = s.valid ? "rgba(22,163,74,.10)" : "rgba(220,38,38,.10)";
    g.fillRect(X(s.t_start), pad.t, Math.max(2, X(s.t_end) - X(s.t_start)), H - pad.t - pad.b);
    g.fillStyle = s.valid ? "#1e7d4f" : "#b42318"; g.fillText("#" + s.id, X(s.t_start) + 2, pad.t + 12);
  }
  const line = (arr, Y, col, w) => { g.beginPath(); g.strokeStyle = col; g.lineWidth = w;
    arr.forEach((y, i) => { const x = X(ch.t[i]); i ? g.lineTo(x, Y(y)) : g.moveTo(x, Y(y)); }); g.stroke(); };
  line(ch.front, Yf, "#2563eb", 1.3); line(ch.rear, Yf, "#f97316", 1.3); line(ch.v, Yv, "#0f172a", 1.8);
  g.fillStyle = "#5d6b7c"; g.fillText(ch.unit === "N" ? "N" : "V", W - pad.r + 8, pad.t + 10);
  g.fillText(fmt(fmax, ch.unit === "N" ? 0 : 3), W - pad.r + 6, Yf(fmax) + 22);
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


// نسخه جدید نصب شده ولی سامانه هنوز با کد قدیمی کار می‌کند → پیام «سامانه را دوباره اجرا کنید»
async function checkRestart() {
  try {
    const r = await fetch("/api/hello", {headers: HEAD}); const j = await r.json();
    let b = document.getElementById("restartBar");
    if (j.restart && j.local) {
      if (!b) {
        b = document.createElement("div"); b.id = "restartBar";
        b.style.cssText = "position:fixed;top:0;left:0;right:0;z-index:9999;background:#b45309;color:#fff;padding:10px 16px;text-align:center;font-weight:700";
        b.textContent = "نسخه جدید سامانه نصب شده است. پنجره سیاه سامانه را ببندید و «اجرای_سامانه_آزمون_ترمز» را دوباره باز کنید، بعد این صفحه را تازه کنید.";
        document.body.appendChild(b);
      }
    } else if (b) b.remove();
  } catch (e) { /* سرور در دسترس نیست — پیام‌های دیگر صفحه کافی است */ }
}
if (location.protocol !== "file:") { checkRestart(); setInterval(checkRestart, 60000); }   // اپ کنار پیست (APK) سرور محلی ندارد
