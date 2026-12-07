"use strict";
const $ = (s, r = document) => r.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const fmt = (x, d = 2) => (x === null || x === undefined || x === "") ? "—" : (typeof x === "number" ? x.toFixed(d).replace(/(\.\d*?)0+$/, "$1").replace(/\.$/, "") : x);
const BR = {front: "جلو", rear: "عقب", combined: "همزمان", unknown: "نامشخص"};
const HEAD = {};
async function api(path, body) {
  const opt = body === undefined ? {headers: HEAD} : {method: "POST", headers: Object.assign({"Content-Type": "application/json"}, HEAD), body: JSON.stringify(body)};
  const r = await fetch(path, opt);
  const j = await r.json().catch(() => ({error: "پاسخ نامعتبر از سرور"}));
  if (!r.ok || j.error) { const e = new Error(j.error || r.statusText); e.status = r.status; e.login = j.login; throw e; }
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

function compatible(slot, tags) {
  const r = tags.role, c = slot.cond;
  if (c === "base") return slot.brake === "combined" ? r === "combined" : (r === "type0" || r === "fade_base");
  if (c === "fade_init") return r === "fade_base" || r === "type0" || r === "fade_heat";
  if (c === "fade_final") return r === "fade_heat";
  if (r !== "wet_test") return false;
  if ((c.startsWith("wet")) !== !!tags.wet) return false;
  return c.endsWith("_l") ? tags.loaded : (tags.unloaded || !tags.loaded);
}

