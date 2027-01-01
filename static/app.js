// Hotel Desk staff app: reception desk (big screen) and staff phones/tablets (same code, other layout).
"use strict";
const $ = id => document.getElementById(id);
const ST = { session: null, user: null, s: {}, view: "today", catalog: [], rooms: [], types: [] };

// The layout follows the screen: a small touch screen gets the phone layout whatever device it is.
function pickLayout() {
  const small = Math.min(window.innerWidth, window.innerHeight) < 600 || window.innerWidth < 760;
  const touch = matchMedia("(pointer: coarse)").matches;
  document.body.classList.toggle("phone", window.HD_MODE === "phone" || (small && touch) || window.innerWidth < 640);
}
window.addEventListener("resize", pickLayout);

function modal(html, wide) {
  const bg = document.createElement("div");
  bg.className = "modal-bg";
  bg.innerHTML = `<div class="modal ${wide ? "wide" : ""}">${html}</div>`;
  bg.addEventListener("pointerdown", e => { if (e.target === bg) bg.remove(); });
  document.body.appendChild(bg);
  bg.querySelectorAll("[data-close]").forEach(b => b.onclick = () => bg.remove());
  return bg;
}
// ------------------------------------------------------------------ menus (the Production Studio way)
// items: [label, fn] · [label, fn, false] (greyed) · [label, fn, true, "danger"] · [label, [sub items]] · "-" · {head: "title"}
// A button with a menu: menuAt(btn, items). Right click or press and hold on anything: menuXY(x, y, items).
function menuClose() { document.querySelectorAll(".hdmenu").forEach(m => m.remove()); }
function menuXY(x, y, items, owner) {
  menuClose();
  const c = document.createElement("div"); c.className = "hdmenu"; c._owner = owner || null;
  const fill = (host, list) => list.filter(Boolean).forEach(it => {
    if (it === "-") { if (host.lastChild && host.lastChild.tagName !== "HR") host.appendChild(document.createElement("hr")); return; }
    if (it.head) { const h = document.createElement("div"); h.className = "mh"; h.textContent = it.head; host.appendChild(h); return; }
    const d = document.createElement("div"); d.className = "mi";
    if (Array.isArray(it[1])) {
      const box = document.createElement("div"); box.className = "subbox hide"; fill(box, it[1]);
      d.classList.add("sub"); d.innerHTML = `<span>${esc(it[0])}</span><span>▸</span>`;
      d.onclick = e => { e.stopPropagation(); box.classList.toggle("hide"); d.lastChild.textContent = box.classList.contains("hide") ? "▸" : "▾"; place(); };
      host.append(d, box); return;
    }
    d.textContent = it[0];
    if (it[3]) d.classList.add(it[3]);
    if (it[2] === false) d.classList.add("dis");
    else d.onclick = e => { e.stopPropagation(); menuClose(); it[1](); };
    host.appendChild(d);
  });
  fill(c, items);
  while (c.lastChild && c.lastChild.tagName === "HR") c.lastChild.remove();
  if (!c.children.length) return;
  document.body.appendChild(c);
  const place = () => { const w = c.offsetWidth, h = Math.min(c.scrollHeight, innerHeight - 16); c.style.maxHeight = (innerHeight - 16) + "px";
    c.style.left = Math.max(8, Math.min(x, innerWidth - w - 8)) + "px"; c.style.top = Math.max(8, Math.min(y, innerHeight - h - 8)) + "px"; };
  place();
  return c;
}
function menuAt(btn, items) {
  const open = document.querySelector(".hdmenu");
  if (open && open._owner === btn) return menuClose();           // a second click closes it
  const r = btn.getBoundingClientRect();
  const m = menuXY(r.left, r.bottom + 4, typeof items === "function" ? items() : items, btn);
  if (m && r.left + m.offsetWidth > innerWidth - 8) m.style.left = Math.max(8, r.right - m.offsetWidth) + "px";
}
document.addEventListener("pointerdown", e => { if (!e.target.closest(".hdmenu") && !e.target.closest("[data-menubtn]")) menuClose(); }, true);
window.addEventListener("resize", menuClose);
document.addEventListener("scroll", e => { if (!(e.target.closest && e.target.closest(".hdmenu"))) menuClose(); }, true);
// Escape closes the open menu, or else the top window
document.addEventListener("keydown", e => {
  if (e.key !== "Escape") return;
  if (document.querySelector(".hdmenu")) return menuClose();
  const all = document.querySelectorAll(".modal-bg"); if (all.length) all[all.length - 1].remove();
});
// Right click on a list row: its own buttons as a menu (and Open when the row opens something), so the menu always matches the row
document.addEventListener("contextmenu", e => {
  if (e.defaultPrevented || e.target.closest("input,textarea,select,.hdmenu")) return;
  const row = e.target.closest("tr, .taskrow"); if (!row || row.closest("thead")) return;
  const items = [];
  if (row.classList.contains("click")) items.push([T("open"), () => row.click()]);
  row.querySelectorAll("button, a[data-s]").forEach(b => { const t = (b.title || b.textContent || "").trim();
    if (!t || b.disabled || b.offsetParent === null || !/[A-Za-zÀ-ɏ]/.test(t)) return; items.push([t, () => b.click(), true, b.classList.contains("danger") ? "danger" : ""]); });
  if (!items.length) return; e.preventDefault(); menuXY(e.clientX, e.clientY, items);
});
// Touch: press and hold (half a second, finger still) works as a right click
(function () {
  let tm = null, sx = 0, sy = 0, fired = false;
  const clear = () => { if (tm) { clearTimeout(tm); tm = null; } };
  document.addEventListener("touchstart", e => {
    clear(); fired = false; if (e.touches.length !== 1) return;
    const t = e.touches[0]; sx = t.clientX; sy = t.clientY; const el = e.target;
    if (!el.closest || el.closest("input,textarea,select,canvas")) return;
    tm = setTimeout(() => { tm = null;
      if (!el.dispatchEvent(new MouseEvent("contextmenu", { bubbles: true, cancelable: true, clientX: sx, clientY: sy, button: 2 }))) {
        fired = true; try { navigator.vibrate && navigator.vibrate(12); } catch (_) { /* no vibration */ } } }, 520);
  }, { passive: true });
  document.addEventListener("touchmove", e => { const t = e.touches[0]; if (t && (Math.abs(t.clientX - sx) > 10 || Math.abs(t.clientY - sy) > 10)) clear(); }, { passive: true });
  document.addEventListener("touchend", e => { clear(); if (fired) { fired = false; if (e.cancelable) e.preventDefault(); } }, { passive: false });
  document.addEventListener("touchcancel", clear, { passive: true });
})();
// A left menu for pages with many sections. groups: [[groupTitle, [[key, label, badge?], ...]], ...]
function sideNav(groups, current) {
  const n = groups.reduce((a, g) => a + g[1].length, 0);
  // on a phone a long menu becomes one drop-down list, so the page itself stays in view
  const sel = n > 8 ? `<select class="sideselect" data-sidesel>${groups.map(([g, list]) => `<optgroup label="${esc(g || "")}">${list.map(([k, l]) =>
    `<option value="${k}" ${k === current ? "selected" : ""}>${esc(l)}</option>`).join("")}</optgroup>`).join("")}</select>` : "";
  return `<nav class="sidenav ${sel ? "long" : ""}">${sel}${groups.map(([g, list]) => (g ? `<div class="sg">${esc(g)}</div>` : "") +
    list.map(([k, l, b]) => `<button data-side="${k}" class="${k === current ? "on" : ""}">${esc(l)}${b ? `<span class="pill red">${b}</span>` : ""}</button>`).join("")).join("")}</nav>`;
}
function wireSideNav(onPick) { document.querySelectorAll("[data-side]").forEach(b => b.onclick = () => onPick(b.dataset.side));
  document.querySelectorAll("[data-sidesel]").forEach(x => x.onchange = () => onPick(x.value)); }
// After a change in a booking window, the screen behind it is drawn again when the window closes
function refreshView() { if (!ST.user || !$("main")) return; ({ today: viewToday, planning: viewPlanning, rooms: viewRooms, stays: viewStays, requests: viewRequests,
  siba: viewSiba, doors: viewDoors })[ST.view]?.(); }

function fail(e) {
  let m = TE(e.message);
  if (e.data && e.data.other) m += " (" + e.data.other + ")";
  if (e.data && e.data.field) {            // name the field as the screen shows it, and take the cursor there
    const f = document.querySelector(`[data-k="${e.data.field}"]`);
    const lab = f && (f.closest("label.inline") || f.parentElement.querySelector("label"));
    m += " (" + (lab ? lab.textContent.replace("✓", "").trim() : e.data.field) + ")";
    if (f) { f.focus(); f.style.borderColor = "var(--red)"; }
  }
  if (e.message === "login") return showLogin();
  toast(m, true);
}
const can = role => ({ admin: 3, reception: 2, housekeeping: 1 }[ST.user && ST.user.role] || 0) >= ({ admin: 3, reception: 2, housekeeping: 1 }[role]);
const nm = it => it ? (it["name_" + LANG] || it.name_en || it.name_pt) : "";
// Countries by name (in the screen's language), the most common ones first; the value saved is the ISO code.
const TOP_COUNTRIES = ["PRT", "ESP", "FRA", "GBR", "DEU", "CHE", "BRA", "ITA", "NLD", "BEL", "USA", "IRL"];
function countryName(code) { const c = COUNTRIES.find(x => x[0] === code); if (!c) return code || ""; return c[{ pt: 2, en: 3, fr: 4, es: 5 }[LANG] || 3]; }
function countryOptions(sel) {
  const col = { pt: 2, en: 3, fr: 4, es: 5 }[LANG] || 3;
  const top = TOP_COUNTRIES.map(c => COUNTRIES.find(x => x[0] === c)).filter(Boolean);
  const rest = COUNTRIES.filter(x => !TOP_COUNTRIES.includes(x[0])).sort((a, b) => a[col].localeCompare(b[col]));
  const opt = x => `<option value="${x[0]}" ${x[0] === sel ? "selected" : ""}>${esc(x[col])}</option>`;
  return `<option value="">—</option>` + top.map(opt).join("") + `<option disabled>──────────</option>` + rest.map(opt).join("");
}
const statusPill = s => `<span class="pill ${{ in: "solid", booked: "", out: "ok", cancelled: "", noshow: "warn", deleted: "red" }[s] || ""}">${esc({ in: T("inhouse"), booked: T("arrival"), out: T("checkout"), cancelled: T("cancel_booking"), noshow: T("no_show"), deleted: T("deleted") }[s] || s)}</span>`;

// ------------------------------------------------------------------ start, setup, login
async function start() {
  pickLayout();
  try { ST.session = await api("/api/session"); } catch (e) { $("app").innerHTML = `<div class="empty">${TE(e.message)}</div>`; return; }
  ST.s = ST.session.settings || {};
  LANG = (ST.s.lang === "en" ? "en" : "pt");
  if (!ST.session.setup_done) return setup();
  ST.user = ST.session.user;
  if (!ST.user) return showLogin();
  boot();
}

function setup() {
  $("app").innerHTML = `<div class="kwrap" style="max-width:720px"><h1>Hotel Desk</h1><h2>${T("setup_title")}</h2>
    <div class="grid g2">
      <div><label>${T("hotel")}</label><input id="su_hotel"></div><div><label>NIF</label><input id="su_nif"></div>
      <div><label>Morada / Address</label><input id="su_addr"></div><div><label>Código postal (2040-123)</label><input id="su_pc"></div>
      <div><label>Localidade</label><input id="su_loc"></div><div><label>Email</label><input id="su_email"></div>
      <div><label>Idioma / Language</label><select id="su_lang"><option value="pt">Português</option><option value="en">English</option></select></div>
      <div><label>Formato de data / Date format</label><select id="su_df"><option>DD/MM/YYYY</option><option>MM/DD/YYYY</option></select></div>
    </div>
    <h3>Administrador</h3><div class="grid g2"><div><label>Nome / Name</label><input id="su_name"></div>
      <div><label>PIN (4-8)</label><input id="su_pin" type="password" inputmode="numeric"></div></div>
    <div class="row end" style="margin-top:14px"><button class="primary" id="su_go">${T("setup_go")}</button></div></div>`;
  $("su_go").onclick = async () => {
    try {
      await api("/api/setup", { body: { name: $("su_name").value, pin: $("su_pin").value, settings: {
        hotel_name: $("su_hotel").value, hotel_nif: $("su_nif").value, hotel_address: $("su_addr").value, hotel_postcode: $("su_pc").value,
        hotel_locality: $("su_loc").value, hotel_email: $("su_email").value, lang: $("su_lang").value, date_format: $("su_df").value,
        siba_unit: $("su_nif").value } } });
      await api("/api/login", { body: { pin: $("su_pin").value } });
      start();
    } catch (e) { fail(e); }
  };
}

async function showLogin() {
  let users = [];
  try { users = (await api("/api/users/list")).users; } catch (e) { $("app").innerHTML = `<div class="empty">${TE(e.message)}</div>`; return; }
  let pick = users.length === 1 ? users[0].id : null, pin = "";
  const draw = () => {
    $("app").innerHTML = `<div class="kwrap" style="max-width:520px;align-items:center"><h1>${esc(ST.s.hotel_name || "Hotel Desk")}</h1>
      <p class="muted">${T("who")}</p><div class="row" style="justify-content:center">${users.map(u => `<button data-u="${u.id}" class="${u.id === pick ? "primary" : ""}">${esc(u.name)}</button>`).join("")}</div>
      <input id="pin" type="password" inputmode="numeric" autocomplete="off" placeholder="${T("pin")}" style="font-size:28px;text-align:center;max-width:260px" value="${esc(pin)}">
      <div class="keypad">${[1, 2, 3, 4, 5, 6, 7, 8, 9, "⌫", 0, "→"].map(k => `<button data-k="${k}" class="${k === "→" ? "primary" : ""}">${k}</button>`).join("")}</div></div>`;
    document.querySelectorAll("[data-u]").forEach(b => b.onclick = () => { pick = Number(b.dataset.u); pin = $("pin").value; draw(); });
    document.querySelectorAll("[data-k]").forEach(b => b.onclick = () => {
      const k = b.dataset.k; pin = $("pin").value;
      if (k === "⌫") pin = pin.slice(0, -1); else if (k === "→") return go(); else pin += k;
      $("pin").value = pin; });
    $("pin").addEventListener("keydown", e => { if (e.key === "Enter") go(); });
    $("pin").focus();
  };
  const go = async () => {
    try { const r = await api("/api/login", { body: { pin: $("pin").value, user_id: pick } }); ST.user = r.user;
      ST.session = await api("/api/session"); ST.s = ST.session.settings || {}; boot(); }
    catch (e) { pin = ""; draw(); toast(TE(e.message), true); }
  };
  draw();
}

// Staff screens lock after the time set in Settings without use.
let lockT = null;
function armLock() {
  clearTimeout(lockT);
  const m = Number(ST.s.staff_lock_minutes || 0);
  if (m) lockT = setTimeout(async () => { await api("/api/logout", { body: {} }).catch(() => {}); ST.user = null; showLogin(); }, m * 60000);
}
["pointerdown", "keydown"].forEach(ev => window.addEventListener(ev, () => ST.user && armLock(), true));

// ------------------------------------------------------------------ shell
const VIEWS = [
  ["today", "today", "reception"], ["planning", "planning", "reception"], ["rooms", "rooms", "housekeeping"], ["stays", "stays", "reception"],
  ["requests", "requests", "housekeeping"], ["siba", "siba", "reception"], ["doors", "doors", "reception"], ["catalog", "catalog", "reception"],
  ["reports", "reports", "admin"], ["settings", "settings", "admin"]];

async function boot() {
  armLock();
  const [cat, rooms] = await Promise.all([api("/api/catalog"), api("/api/rooms")]).catch(e => { fail(e); return [{ items: [] }, { rooms: [], types: [] }]; });
  ST.catalog = cat.items; ST.rooms = rooms.rooms; ST.types = rooms.types;
  if (!can("reception") && !["rooms", "requests"].includes(ST.view)) ST.view = "rooms";
  shell();
  scannerListener(onGlobalScan);
}

function shell() {
  $("app").innerHTML = `<div class="app"><nav class="side"><div class="brand">Hotel Desk<small>${esc(ST.s.hotel_name || "")} · V${window.HD_VERSION}</small></div>
    ${VIEWS.filter(v => can(v[2])).map((v, i) => `<button data-v="${v[0]}" class="${ST.view === v[0] ? "on" : ""} ${i >= 4 ? "more-only" : ""}"><span class="lbl">${T(v[1])}</span><span class="lbl-s">${T("nav_" + v[0])}</span><span id="badge_${v[0]}" class="pill hide"></span></button>`).join("")}
    ${VIEWS.filter(v => can(v[2])).length > 4 ? `<button class="morebtn" id="morebtn"><span class="lbl">${T("more")}</span><span class="lbl-s">${T("more")}</span></button>` : ""}
    <div class="foot">${esc(ST.user.name)} · ${T(ST.user.role)}<br><a href="#" id="lo">${T("logout")}</a></div></nav>
    <main class="main" id="main"></main></div>`;
  document.querySelectorAll("[data-v]").forEach(b => b.onclick = () => { ST.view = b.dataset.v; shell(); });
  if ($("morebtn")) $("morebtn").onclick = () => {
    const old = document.querySelector(".moresheet"); if (old) return old.remove();
    const sh = document.createElement("div"); sh.className = "moresheet";
    sh.innerHTML = VIEWS.filter(v => can(v[2])).slice(4).map(v => `<button data-mv="${v[0]}" class="${ST.view === v[0] ? "primary" : ""}">${T(v[1])}</button>`).join("")
      + `<button id="mv_lo" class="ghost">${T("logout")}</button>`;
    document.body.appendChild(sh);
    sh.querySelectorAll("[data-mv]").forEach(b => b.onclick = () => { sh.remove(); ST.view = b.dataset.mv; shell(); });
    $("mv_lo").onclick = async () => { sh.remove(); await api("/api/logout", { body: {} }); ST.user = null; showLogin(); };
  };
  // on a phone, a screen opened from "More" lights up the More button
  if (VIEWS.filter(v => can(v[2])).findIndex(v => v[0] === ST.view) >= 4 && $("morebtn")) $("morebtn").classList.add("on");
  $("lo").onclick = async e => { e.preventDefault(); await api("/api/logout", { body: {} }); ST.user = null; showLogin(); };
  ({ today: viewToday, planning: viewPlanning, rooms: viewRooms, stays: viewStays, requests: viewRequests, siba: viewSiba, doors: viewDoors, catalog: viewCatalog,
     reports: viewReports, settings: viewSettings }[ST.view] || viewToday)();
}

// A scan anywhere on the desk: a document opens the guest's stay (or offers a booking), a booking code opens the stay.
async function onGlobalScan(text) {
  const targets = document.querySelectorAll("[data-scantarget]");
  if (targets.length) { const tgt = targets[targets.length - 1]; tgt.value = text; tgt.dispatchEvent(new Event("scanned")); return; }
  if (!can("reception")) return;
  const flat = text.replace(/\s/g, "");
  if (flat.length >= 60 && flat.includes("<")) {
    const d = await api("/api/id/mrz", { body: { text } }).catch(() => null);
    if (!d || !d.ok) return toast(TE("mrz_unreadable"), true);
    const r = await api("/api/stays?q=" + encodeURIComponent(d.last_name.split(" ")[0])).catch(() => ({ stays: [] }));
    const open = r.stays.filter(s => ["booked", "in"].includes(s.status));
    if (open.length === 1) return openStay(open[0].id);
    toast(`${d.first_name} ${d.last_name}: ${open.length} ${T("stays").toLowerCase()}`);
    ST.view = "stays"; shell(); setTimeout(() => { if ($("q")) { $("q").value = d.last_name.split(" ")[0]; $("q").dispatchEvent(new Event("input")); } }, 50);
    return;
  }
  const code = flat.toUpperCase();
  if (/^[A-Z0-9]{6}$/.test(code)) {
    const r = await api("/api/stays?q=" + code).catch(() => ({ stays: [] }));
    const s = r.stays.find(x => x.code === code);
    if (s) openStay(s.id);
  }
}

// ------------------------------------------------------------------ today
async function viewToday() {
  const m = $("main");
  const d = await api("/api/dashboard").catch(fail);
  if (!d) return;
  const alerts = [];
  d.siba_due.forEach(x => alerts.push(`<span class="pill ${x.deadline <= new Date().toISOString().slice(0, 10) ? "red" : "warn"}">SIBA</span> ${esc(x.first_name)} ${esc(x.last_name || "")} · ${esc(x.code)} · ${T("deadline")} ${fmtDate(x.deadline)}`));
  d.preauth_expiring.forEach(x => alerts.push(`<span class="pill warn">${T("preauth")}</span> ${esc(x.code)} · ${fmtDate(x.expires)}`));
  d.overdue_departures.forEach(x => alerts.push(`<span class="pill red">${T("departure")}</span> <a href="#" data-s="${x.id}">${esc(x.code)}</a> · ${fmtDate(x.departure)}`));
  d.no_show_candidates.forEach(x => alerts.push(`<span class="pill warn">${T("no_show")}?</span> <a href="#" data-s="${x.id}">${esc(x.code)}</a> · ${fmtDate(x.arrival)}`));
  d.after_departure_inspections.forEach(x => alerts.push(`<span class="pill">${T("inspection")}</span> ${T("room")} ${esc(x.room)} · <a href="#" data-s="${x.id}">${esc(x.code)}</a>`));
  (d.locks || []).forEach(x => alerts.push(`<span class="pill ${x.error || x.online === false ? "red" : "warn"}">${T("lock")}</span> ${T("room")} ${esc(x.room)} · ${x.error ? esc(TE(x.error.split(":")[0])) : x.online === false ? T("lock_offline") : T("low_battery") + " " + x.battery + "%"}`));
  (d.departed_with_balance || []).forEach(x => alerts.push(`<span class="pill red">${T("balance")}</span> <a href="#" data-s="${x.id}">${esc(x.code)}</a>`));
  const rc = d.reception || {};
  m.innerHTML = `<div class="row between"><h1>${T("today")}</h1><div class="row">${can("reception") ? `<button id="away" class="${rc.away ? "danger" : "ghost"}">${rc.away ? T("reception_back") : T("reception_away")}</button>
      <button class="primary" id="nb">${T("new_booking")}</button>` : ""}</div></div>
    ${rc.away ? `<div class="card warnbox" style="margin-top:10px">${T("away_on")}</div>` : !rc.open && can("reception") ? `<div class="card" style="margin-top:10px">${T("desk_closed_now")}</div>` : ""}
    <div class="grid g4" style="margin:14px 0">
      ${[["arrivals", d.arrivals], ["departures", d.departures], ["inhouse", `${d.inhouse}/${d.rooms}`], ["dirty", d.dirty]].map(([k, v]) => `<div class="card"><div class="muted">${T(k)}</div><div class="stat">${v}</div></div>`).join("")}
    </div>
    ${(d.tasks || []).length ? `<div class="card" style="margin-bottom:12px"><h3 style="margin-top:0">${T("tasks")}</h3>${d.tasks.map(t => `<div class="taskrow">
      <span class="pill ${["lock_code", "lock_revoke", "collect_debt"].includes(t.kind) ? "red" : t.kind === "capture_guarantee" ? "warn" : ""}">${T("task_" + t.kind)}</span>
      <span class="w">${esc(t.text)}${t.code ? ` · <a href="#" data-s="${t.stay_id}">${esc(t.code)}</a>` : ""}</span>
      <button class="small" data-td="${t.id}" data-tk="${t.kind}" data-ta="${t.amount_cents || 0}">${T("task_done")}</button></div>`).join("")}</div>` : ""}
    ${alerts.length ? `<div class="card"><h3 style="margin-top:0">${T("warnings")}</h3>${alerts.map(a => `<div style="padding:4px 0">${a}</div>`).join("")}</div>` : ""}
    ${can("reception") ? `<div class="grid g2" style="margin-top:12px"><div class="card"><h3 style="margin-top:0">${T("arrivals")}</h3><div id="arr"></div></div>
      <div class="card"><h3 style="margin-top:0">${T("departures")}</h3><div id="dep"></div></div></div>` : ""}`;
  m.querySelectorAll("[data-s]").forEach(a => a.onclick = e => { e.preventDefault(); openStay(Number(a.dataset.s)); });
  if ($("nb")) $("nb").onclick = () => bookingForm();
  if ($("away")) $("away").onclick = async () => { try { await api("/api/reception", { body: { away: !rc.away } }); viewToday(); } catch (e) { fail(e); } };
  m.querySelectorAll("[data-td]").forEach(b => b.onclick = async () => {
    const q = b.dataset.tk === "capture_guarantee" ? T("task_capture_q").replace("{a}", eur(Number(b.dataset.ta))) : T("task_done_q");
    if (!confirm(q)) return;
    try { await api(`/api/tasks/${b.dataset.td}/done`, { body: {} }); viewToday(); } catch (e) { fail(e); } });
  if (can("reception")) {
    const [a, dp] = await Promise.all([api("/api/stays?view=arrivals"), api("/api/stays?view=departures")]).catch(() => [{ stays: [] }, { stays: [] }]);
    if (!$("arr") || !$("dep")) return;                 // another screen was opened meanwhile
    $("arr").innerHTML = stayTable(a.stays); $("dep").innerHTML = stayTable(dp.stays);
    m.querySelectorAll("tr[data-sid]").forEach(tr => tr.onclick = () => openStay(Number(tr.dataset.sid)));
  }
  setBadges(d);
}
function setBadges(d) {
  const b = (id, n) => { const el = $("badge_" + id); if (el) { el.textContent = n; el.classList.toggle("hide", !n); el.classList.add("red"); } };
  b("requests", d.requests); b("siba", d.siba_due.length);
  b("today", (d.tasks || []).length); b("doors", (d.locks || []).length + (d.tasks || []).filter(t => t.kind.startsWith("lock")).length);
}
function stayTable(list) {
  if (!list.length) return `<div class="empty">—</div>`;
  return `<table class="staytbl">${list.map(s => `<tr class="click" data-sid="${s.id}"><td><b>${esc(s.room || "—")}</b></td><td class="w">${esc(s.guest || "")}<div class="muted">${esc(s.code)}<span class="ph-only"> · ${fmtDate(s.arrival)} → ${fmtDate(s.departure)}</span></div></td>
    <td class="dt">${fmtDate(s.arrival)} → ${fmtDate(s.departure)}</td><td>${statusPill(s.status)}</td><td class="n">${s.balance && s.balance.due ? eur(s.balance.due) : ""}</td></tr>`).join("")}</table>`;
}

// ------------------------------------------------------------------ rooms
let ROOMS_FILTER = "";
async function viewRooms() {
  const r = await api("/api/rooms").catch(fail); if (!r) return;
  ST.rooms = r.rooms; ST.types = r.types;
  const n = f => r.rooms.filter(f).length;
  const F = { "": () => true, dirty: x => x.hk_status === "dirty" && !x.out_of_order, free: x => !x.stay && !x.out_of_order, busy: x => !!x.stay, ooo: x => !!x.out_of_order };
  $("main").innerHTML = `<div class="pagehead"><h1>${T("rooms")}</h1></div>
    <div class="filterbar"><span class="seg">${[["", T("all"), r.rooms.length], ["dirty", T("dirty"), n(F.dirty)], ["free", T("free"), n(F.free)], ["busy", T("inhouse"), n(F.busy)], ["ooo", T("out_of_order"), n(F.ooo)]]
      .map(([k, l, c]) => `<button data-rf="${k}" class="${ROOMS_FILTER === k ? "on" : ""}">${l} <span class="faint">${c}</span></button>`).join("")}</span>
      <span class="muted">${T("rooms_menu_help")}</span></div>
    <div class="rooms">
    ${r.rooms.filter(F[ROOMS_FILTER] || F[""]).map(x => `<div class="room ${x.stay ? "in" : ""} ${x.hk_status} ${x.out_of_order ? "ooo" : ""}" data-r="${x.id}">
      <div class="num">${esc(x.number)}</div><div class="muted">${esc(x.type_name || "")}</div>
      <div>${x.stay ? esc(x.stay.guest || x.stay.code) : x.next ? `<span class="muted">→ ${fmtDate(x.next.arrival)}</span>` : ""}</div>
      <div class="row" style="margin-top:4px"><span class="pill ${x.hk_status === "dirty" ? "warn" : "ok"}">${T(x.hk_status)}</span>
        ${x.open_requests ? `<span class="pill red">${x.open_requests}</span>` : ""}${x.out_of_order ? `<span class="pill red">${T("out_of_order")}</span>` : ""}</div></div>`).join("") || `<div class="empty">${r.rooms.length ? "—" : T("settings") + " → " + T("rooms")}</div>`}</div>`;
  document.querySelectorAll("[data-rf]").forEach(b => b.onclick = () => { ROOMS_FILTER = b.dataset.rf; viewRooms(); });
  document.querySelectorAll("[data-r]").forEach(el => {
    const room = r.rooms.find(x => x.id === Number(el.dataset.r));
    el.onclick = () => roomPanel(room);
    el.oncontextmenu = e => { e.preventDefault(); menuXY(e.clientX, e.clientY, roomMenu(room)); };
  });
}
// the same actions as the room window, in a menu (right click or press and hold on a room)
function roomMenu(room) {
  const hk = st => async () => { try { await api(`/api/rooms/${room.id}/hk`, { body: { status: st } }); if (ST.view === "rooms") viewRooms(); } catch (e) { fail(e); } };
  const sid = room.stay && room.stay.id;
  return [{ head: T("room") + " " + room.number },
    [T("hk"), ["dirty", "clean", "inspected"].map(x => [(room.hk_status === x ? "✓ " : "") + T(x), hk(x), room.hk_status !== x])],
    sid ? "-" : null,
    sid && can("reception") ? [T("open_stay"), () => openStay(sid)] : null,
    sid ? [T("checklist") + " (" + T("checkout") + ")", () => checklistForm(sid, "checkout")] : null,
    sid ? [T("new_request"), () => requestForm(sid, room.number)] : null,
    !sid && can("reception") && !room.out_of_order ? "-" : null,
    !sid && can("reception") && !room.out_of_order ? [T("new_booking_here"), () => bookingForm(null, { room_id: room.id })] : null,
    room.next && can("reception") ? [T("next_arrival") + " " + fmtDate(room.next.arrival), () => openStay(room.next.id)] : null];
}

function roomPanel(room) {
  const stayId = room.stay ? room.stay.id : null;
  const bg = modal(`<div class="row between"><h2>${T("room")} ${esc(room.number)}</h2><button class="ghost" data-close>✕</button></div>
    <div class="muted">${esc(room.type_name || "")} ${room.notes ? "· " + esc(room.notes) : ""}</div>
    <h3>${T("hk")}</h3><div class="row">${["dirty", "clean", "inspected"].map(s => `<button data-hk="${s}" class="${room.hk_status === s ? "primary" : ""}">${T(s)}</button>`).join("")}</div>
    ${room.stay ? `<h3>${T("inhouse")}</h3><div>${esc(room.stay.guest || "")} · ${esc(room.stay.code)} · ${fmtDate(room.stay.arrival)} → ${fmtDate(room.stay.departure)}</div>
      <div class="row" style="margin-top:8px"><button id="rp_cl">${T("checklist")} (${T("checkout")})</button>
      ${can("reception") ? `<button id="rp_open">${T("stays")}</button>` : ""}<button id="rp_req">${T("new_request")}</button></div>` : ""}
    <div id="rp_last"></div>`);
  bg.querySelectorAll("[data-hk]").forEach(b => b.onclick = async () => {
    try { await api(`/api/rooms/${room.id}/hk`, { body: { status: b.dataset.hk } }); bg.remove(); viewRooms(); } catch (e) { fail(e); } });
  if (stayId) {
    $("rp_cl").onclick = () => { bg.remove(); checklistForm(stayId, "checkout"); };
    if ($("rp_open")) $("rp_open").onclick = () => { bg.remove(); openStay(stayId); };
    $("rp_req").onclick = () => { bg.remove(); requestForm(stayId, room.number); };
  }
}

// ------------------------------------------------------------------ stays
let STAYS_VIEW = "";
async function viewStays() {
  $("main").innerHTML = `<div class="pagehead"><h1>${T("stays")}</h1><button class="primary" id="nb">${T("new_booking")}</button></div>
    <div class="filterbar"><span class="seg">${[["", T("all")], ["arrivals", T("arrivals_today")], ["inhouse", T("inhouse")], ["departures", T("departures_today")]].map(([k, l]) => `<button data-sv="${k}" class="${STAYS_VIEW === k ? "on" : ""}">${l}</button>`).join("")}</span>
      <input id="q" placeholder="${T("search")}: ${T("stays_search_ph")}" style="max-width:340px">
      <select id="qs" style="max-width:220px"><option value="">${T("any_status")}</option><option value="booked">${T("arrival")}</option><option value="in">${T("inhouse")}</option>
      <option value="out">${T("checkout")}</option><option value="cancelled">${T("cancel_booking")}</option><option value="noshow">${T("no_show")}</option>${can("admin") ? `<option value="deleted">${T("deleted_bin")}</option>` : ""}</select></div><div id="list"></div>`;
  $("nb").onclick = () => bookingForm();
  let t = null;
  const load = async () => { const r = await api(`/api/stays?q=${encodeURIComponent($("q").value)}&status=${$("qs").value}&view=${STAYS_VIEW}`).catch(fail);
    if (!r || !$("list")) return; $("list").innerHTML = ($("qs").value === "deleted" ? `<p class="muted">${T("bin_help")}</p>` : "") + stayTable(r.stays);
    document.querySelectorAll("tr[data-sid]").forEach(tr => tr.onclick = () => openStay(Number(tr.dataset.sid))); };
  document.querySelectorAll("[data-sv]").forEach(b => b.onclick = () => { STAYS_VIEW = b.dataset.sv; document.querySelectorAll("[data-sv]").forEach(x => x.classList.toggle("on", x === b)); load(); });
  $("q").addEventListener("input", () => { clearTimeout(t); t = setTimeout(load, 250); });
  $("q").addEventListener("scanned", load);
  $("qs").onchange = load;
  load();
}

function roomOptions(sel) {
  return `<option value="">—</option>` + ST.rooms.map(r => `<option value="${r.id}" ${r.id === sel ? "selected" : ""}>${esc(r.number)} · ${esc(r.type_name || "")}</option>`).join("");
}

function bookingForm(st, pre) {
  pre = pre || {};
  const today = pre.arrival || new Date().toISOString().slice(0, 10);
  const tomorrow = (() => { const d = new Date(today + "T12:00:00"); d.setDate(d.getDate() + 1); return d.toISOString().slice(0, 10); })();
  const bg = modal(`<div class="row between"><h2>${st ? T("edit") + " " + esc(st.code) : T("new_booking")}</h2><button class="ghost" data-close>✕</button></div>
    <div class="grid g2">
      ${st ? "" : `<div><label>${T("first_name")}</label><input id="b_fn"></div><div><label>${T("last_name")}</label><input id="b_ln"></div>
      <div><label>${T("email")}</label><input id="b_em"></div><div><label>${T("phone")}</label><input id="b_ph"></div>
      <div><label>${T("nationality")}</label><select id="b_nat">${countryOptions("")}</select></div>`}
      <div><label>${T("arrival")}</label><input type="date" id="b_a" value="${st ? st.arrival : today}"></div>
      <div><label>${T("departure")}</label><input type="date" id="b_d" value="${st ? st.departure : tomorrow}"></div>
      <div><label>${T("room")}</label><select id="b_r">${roomOptions(st ? st.room_id : pre.room_id)}</select></div>
      <div><label>${T("rate")}</label><input id="b_rate" placeholder="auto" value="${st ? (st.rate_cents / 100).toFixed(2).replace(".", ",") : ""}"></div>
      <div><label>${T("adults")}</label><input type="number" id="b_ad" min="1" value="${st ? st.adults : 2}"></div>
      <div><label>${T("children")}</label><input type="number" id="b_ch" min="0" value="${st ? st.children : 0}"></div>
      <div><label>${T("source")}</label><select id="b_src">${["direct", "phone", "email", "website", "booking.com", "airbnb", "expedia", "walk-in", "other"].map(o => `<option value="${o}" ${st && st.source === o ? "selected" : ""}>${esc(T("src_" + o))}</option>`).join("")}</select></div>
    </div>
    <div class="grid g3" id="b_ota">
      <div><label>${T("ext_ref")}</label><input id="b_ref" value="${esc(st ? st.ext_ref || "" : "")}"></div>
      <div><label>${T("commission")} %</label><input id="b_com" inputmode="decimal" placeholder="${esc(String(ST.s.booking_commission_pct ?? ""))}" value="${st && st.commission_pct != null ? st.commission_pct : ""}"></div>
      <div><label>&nbsp;</label><label class="inline"><input type="checkbox" id="b_pre" ${st && st.ota_prepaid ? "checked" : ""}> ${T("ota_prepaid")}</label></div>
    </div><label>${T("notes")}</label><textarea id="b_no" rows="2">${esc(st ? st.notes || "" : "")}</textarea>
    <div class="row end" style="margin-top:12px"><button data-close class="ghost">${T("cancel")}</button><button class="primary" id="b_go">${T("save")}</button></div>`);
  const otaSync = () => $("b_ota").classList.toggle("hide", !["booking.com", "airbnb", "expedia"].includes($("b_src").value));
  $("b_src").onchange = otaSync; otaSync();
  $("b_go").onclick = async () => {
    const isOta = ["booking.com", "airbnb", "expedia"].includes($("b_src").value);
    const body = { id: st && st.id, arrival: $("b_a").value, departure: $("b_d").value, room_id: $("b_r").value || null, rate: $("b_rate").value,
      adults: $("b_ad").value, children: $("b_ch").value, source: $("b_src").value, notes: $("b_no").value,
      ext_ref: isOta ? $("b_ref").value : "", commission_pct: isOta ? $("b_com").value : "", ota_prepaid: isOta && $("b_pre").checked };
    if (!st) body.guest = { first_name: $("b_fn").value, last_name: $("b_ln").value, email: $("b_em").value, phone: $("b_ph").value, nationality: $("b_nat").value };
    try { const r = await api("/api/stays", { body }); bg.remove(); if (["stays", "planning", "today"].includes(ST.view)) shell(); openStay(r.id); } catch (e) { fail(e); }
  };
}

let STAY_TAB = "guests";
async function openStay(id, tab) {
  if (tab) STAY_TAB = tab;
  let st;
  try { st = (await api(`/api/stays/${id}`)).stay; } catch (e) { return fail(e); }
  if (!document.querySelector(".modal-bg.stay")) window.HD_CHANGED = false;
  document.querySelectorAll(".modal-bg.stay").forEach(x => x.remove());
  const b = st.balance;
  const bg = modal(`<div class="row between"><div><h2 style="margin:0">${esc(st.code)} ${statusPill(st.status)} ${st.legal_hold ? `<span class="pill red">${T("legal_hold")}</span>` : ""}</h2>
      <div class="muted">${T("room")} <b>${esc(st.room ? st.room.number : "—")}</b> · ${fmtDate(st.arrival)} → ${fmtDate(st.departure)} · ${st.nights} ${T("nights").toLowerCase()} · ${st.adults}+${st.children}
        ${st.source ? ` · ${esc(T("src_" + st.source))}${st.ext_ref ? " " + esc(st.ext_ref) : ""}` : ""}${st.ota_prepaid ? ` <span class="pill ok">${T("ota_prepaid")}</span>` : ""}</div></div>
      <div style="text-align:right"><div class="stat" style="font-size:22px">${eur(b.due)}</div><div class="muted">${T("balance")}${b.held ? ` · ${T("preauth")}: ${eur(b.held)}` : ""}</div></div></div>
    <div class="row" style="margin:10px 0" id="s_bar">
      ${st.status === "booked" ? `<button class="primary" id="s_ci">${T("checkin")}</button>` : ""}
      ${st.status === "in" ? `<button class="primary" id="s_co">${T("checkout")}</button>` : ""}
      ${["booked", "in"].includes(st.status) ? `<button id="s_ed">${T("edit")}</button>` : ""}
      ${st.status === "in" ? `<button id="s_key">${T("new_key")}</button>` : ""}
      ${["cancelled", "noshow"].includes(st.status) ? `<button id="s_re">${T("reopen")}</button>` : ""}
      ${st.status === "deleted" && can("admin") ? `<button class="primary" id="s_rst">${T("restore_booking")}</button>` : ""}
      ${["out", "cancelled", "noshow", "deleted"].includes(st.status) ? `<button id="s_pr">${T("print_folio")}</button>` : ""}
      <button class="more" id="s_more" data-menubtn>${T("more")}</button>
    </div>
    ${st.status === "deleted" ? `<div class="warnbox">${T("deleted_info").replace("{w}", esc(st.deleted_by || "")).replace("{a}", esc(st.deleted_approved_by || "")).replace("{d}", esc((st.deleted_at || "").replace("T", " ").slice(0, 16))).replace("{r}", esc(T("delr_" + (st.deleted_reason || "").split(":")[0]) + ((st.deleted_reason || "").includes(":") ? " · " + st.deleted_reason.split(":").slice(1).join(":").trim() : "")))}</div>` : ""}
    <div class="tabs">${["guests", "charges", "payments", "checklist", "keys", "data"].map(t => `<button data-t="${t}" class="${STAY_TAB === t ? "on" : ""}">${T(t === "data" ? "data" : t)}</button>`).join("")}</div>
    <div id="s_body"></div>`, true);
  bg.classList.add("stay");
  bg.querySelectorAll("[data-t]").forEach(x => x.onclick = () => { STAY_TAB = x.dataset.t; openStay(st.id); });
  const reload = () => openStay(st.id);
  const on = (idd, fn) => { if ($(idd)) $(idd).onclick = fn; };
  on("s_ci", () => checkinFlow(st));
  on("s_co", () => checkoutFlow(st));
  on("s_ed", () => { bg.remove(); bookingForm(st); });
  const printFolio = () => printUrl(`/print/folio/${st.id}`);
  const exportCsv = () => getFile(`/api/stays/${st.id}/export`, `folio_${st.code}.csv`).catch(fail);
  on("s_pr", printFolio);
  const earlyDeparture = () => {
    const left = Math.max(0, Math.round((new Date(st.departure) - new Date(new Date().toISOString().slice(0, 10))) / 86400000));
    const bg = modal(`<h2>${T("early_departure")}</h2><p>${T("early_help").replace("{d}", fmtDate(st.departure)).replace("{n}", left)}</p>
      <label>${T("reason")}</label><input id="ed_r" placeholder="${T("early_reason_ph")}">
      <label class="inline" style="margin-top:8px"><input type="radio" name="ed_c" value="0" checked> ${T("early_remove")}</label>
      <label class="inline"><input type="radio" name="ed_c" value="1"> ${T("early_charge")}</label>
      <div class="row end" style="margin-top:12px"><button data-close class="ghost">${T("cancel")}</button><button class="primary" id="ed_go">${T("continue_checkout")}</button></div>`);
    $("ed_go").onclick = async () => {
      try { await api(`/api/stays/${st.id}/early_departure`, { body: { reason: $("ed_r").value, charge_remaining: bg.querySelector("[name=ed_c]:checked").value === "1" } });
        bg.remove(); const fresh = (await api(`/api/stays/${st.id}`)).stay; await openStay(st.id); checkoutFlow(fresh); } catch (e) { fail(e); } };
  };
  const restore = async () => { try { await api(`/api/stays/${st.id}/restore`, { body: {} }); toast("✓"); reload(); } catch (e) { fail(e); } };
  on("s_rst", restore);
  const setStatus = s => async () => { if (!confirm(T(s === "cancelled" ? "cancel_booking" : s === "noshow" ? "no_show" : "reopen") + "?")) return;
    try { await api(`/api/stays/${st.id}/status`, { body: { status: s } }); reload(); } catch (e) { fail(e); } };
  on("s_re", setStatus("booked"));
  const newKey = async () => { try { const r = await api(`/api/stays/${st.id}/key`, { body: {} }); await reload(); keyShow(r.key); } catch (e) { fail(e); } };
  on("s_key", newKey);
  // everything else of this booking is in one menu (the button, or a right click on the booking's header)
  const live = ["booked", "in"].includes(st.status);
  const menu = () => [
    live ? { head: T("stay") } : null,
    st.status === "in" ? [T("room_move"), () => roomMove(st)] : null,
    st.status === "in" ? [T("early_departure"), earlyDeparture] : null,
    live ? [T("show_guest"), () => showToGuest(st)] : null,
    live ? [T("tab_payments_go"), () => { STAY_TAB = "payments"; reload(); }] : null,
    "-", { head: T("print_export") },
    [T("print_folio"), printFolio], [T("export_csv"), exportCsv],
    st.status === "booked" ? "-" : null,
    st.status === "booked" ? [T("cancel_booking"), setStatus("cancelled")] : null,
    st.status === "booked" ? [T("no_show"), setStatus("noshow")] : null,
    "-",
    st.status !== "deleted" && can("reception") ? [T("delete_booking") + "…", () => deleteBooking(st, bg), true, "danger"] : null,
    st.status === "deleted" && can("admin") ? [T("purge") + "…", () => purgeBooking(st, bg), true, "danger"] : null];
  $("s_more").onclick = () => menuAt($("s_more"), menu);
  bg.querySelector(".modal > .row.between").addEventListener("contextmenu", e => { e.preventDefault(); menuXY(e.clientX, e.clientY, menu()); });
  // the screen behind is drawn again when this window closes after a change
  const rm = bg.remove.bind(bg);
  bg.remove = () => { rm(); setTimeout(() => { if (window.HD_CHANGED && !document.querySelector(".modal-bg.stay")) { window.HD_CHANGED = false; refreshView(); } }, 60); };
  ({ guests: tabGuests, charges: tabCharges, payments: tabPayments, checklist: tabChecklist, keys: tabKeys, data: tabData }[STAY_TAB] || tabGuests)(st, reload);
}

async function deleteBooking(st, stayBg) {
  let info;
  try { info = await api(`/api/stays/${st.id}/delete`); } catch (e) { return fail(e); }
  const m = info.money;
  const money = [m.charges ? `${T("charges")}: ${eur(m.charges)}` : "", m.paid ? `${T("payments")}: ${eur(m.paid)}` : "", m.held ? `${T("preauth")}: ${eur(m.held)}` : ""].filter(Boolean);
  const bg = modal(`<div class="row between"><h2>${T("delete_booking")} ${esc(st.code)}</h2><button class="ghost" data-close>✕</button></div>
    <div class="warnbox">${T("delete_warning")}</div>
    ${money.length ? `<p class="red">${T("delete_money")}: ${money.join(" · ")}</p>` : ""}
    ${info.siba_sent ? `<p class="red">${T("delete_siba_sent")}</p>` : ""}
    ${info.invoice ? `<p class="red">${T("delete_invoice").replace("{n}", esc(info.invoice))}</p>` : ""}
    ${info.status === "in" ? `<p class="red">${T("delete_inhouse")}</p>` : ""}
    <label>${T("reason")}</label><select id="dl_k">${["test", "mistake", "duplicate", "other"].map(k => `<option value="${k}">${T("delr_" + k)}</option>`).join("")}</select>
    <label>${T("delete_detail")}</label><input id="dl_t" maxlength="300">
    ${info.needs_approval ? `<h3>${T("manager_approval")}</h3><p class="muted">${T("manager_approval_help")}</p>
      <div class="row"><input id="dl_pin" type="password" inputmode="numeric" autocomplete="off" placeholder="${T("manager_pin")}" style="max-width:220px">
      <button id="dl_card">${T("manager_card")}</button></div><div id="dl_msg" class="muted"></div>` : ""}
    <div class="row end" style="margin-top:12px"><button data-close class="ghost">${T("cancel")}</button><button class="danger" id="dl_go">${T("delete_booking")}</button></div>`);
  const send = async approval => {
    try { await api(`/api/stays/${st.id}/delete`, { body: { reason_kind: $("dl_k").value, reason: $("dl_t").value, approval } });
      bg.remove(); stayBg.remove(); toast(T("deleted_ok")); if (["stays", "planning", "today"].includes(ST.view)) shell(); } catch (e) { fail(e); }
  };
  $("dl_go").onclick = () => send(info.needs_approval ? { pin: $("dl_pin").value } : {});
  if ($("dl_card")) $("dl_card").onclick = () => { $("dl_msg").textContent = T("tap_card_now"); send({ badge: true }).finally(() => { if ($("dl_msg")) $("dl_msg").textContent = ""; }); };
}

function purgeBooking(st, stayBg) {
  const bg = modal(`<h2>${T("purge")} ${esc(st.code)}</h2><div class="warnbox">${T("purge_warning")}</div>
    <label>${T("purge_type")}</label><input id="pg_c" autocomplete="off">
    <div class="row end" style="margin-top:12px"><button data-close class="ghost">${T("cancel")}</button><button class="danger" id="pg_go">${T("purge")}</button></div>`);
  $("pg_go").onclick = async () => { try { await api(`/api/stays/${st.id}/purge`, { body: { confirm: $("pg_c").value } }); bg.remove(); stayBg.remove(); toast("✓"); if (ST.view === "stays") shell(); } catch (e) { fail(e); } };
}

function tabGuests(st, reload) {
  const open = ["booked", "in"].includes(st.status);
  $("s_body").innerHTML = `${open ? `<div class="scanbar live" id="g_scan">${T("scan_doc")}: ${T("scan_hint")}</div>
      <div class="row" style="margin:8px 0"><button id="g_add">${T("add")} ${T("guest").toLowerCase()}</button>
      <label class="btn" style="margin:0">${T("photo")}<input type="file" accept="image/*" capture="environment" id="g_photo" class="hide"></label>
      <button id="g_mrz" class="ghost">MRZ</button></div>` : ""}
    <table><tr><th>${T("guest")}</th><th>${T("doc_type")}</th><th>${T("nationality")}</th><th>${T("birth_date")}</th><th></th></tr>
    ${st.guests.map(g => `<tr class="click" data-g="${g.id}"><td class="w"><b>${esc(g.first_name || "")} ${esc(g.last_name || "")}</b> ${g.id === st.main_guest_id ? `<span class="pill">★</span>` : ""}${g.is_minor ? ` <span class="pill">&lt;18</span>` : ""} ${g.nationality ? (g.foreign ? `<span class="pill warn">SIBA</span>` : `<span class="pill ok">PT</span>`) : ""}
      ${g.siba_missing && g.siba_missing.length ? `<div class="warnc" style="font-size:12px">SIBA: ${g.siba_missing.map(T).join(", ")}</div>` : ""}</td>
      <td>${g.doc_type ? T(g.doc_type) : `<span class="red">—</span>`} ${esc(g.doc_number || "")} ${g.doc_source === "chip" ? `<span class="pill ok">Chip ✓</span>` : g.doc_source === "mrz" ? `<span class="pill ok">MRZ ✓</span>` : g.doc_source === "mrz_unchecked" ? `<span class="pill warn">MRZ ?</span>` : ""}
        ${g.doc_expiry && g.doc_expiry < new Date().toISOString().slice(0, 10) ? `<span class="pill red">${T("doc_expiry")}</span>` : ""}</td>
      <td>${esc(countryName(g.nationality))}</td><td>${fmtDate(g.birth_date)}</td>
      <td class="n">${open ? `<button class="small ghost" data-rm="${g.id}">${T("remove")}</button>` : ""}</td></tr>`).join("")}</table>`;
  document.querySelectorAll("[data-g]").forEach(tr => tr.onclick = e => { if (e.target.dataset.rm) return; guestForm(st, st.guests.find(g => g.id === Number(tr.dataset.g)), reload); });
  document.querySelectorAll("[data-rm]").forEach(b => b.onclick = async () => { if (!confirm(T("remove") + "?")) return;
    try { await api(`/api/stays/${st.id}/guests/${b.dataset.rm}`, { method: "DELETE" }); reload(); } catch (e) { fail(e); } });
  if (!open) return;
  $("g_add").onclick = () => guestForm(st, null, reload);
  $("g_mrz").onclick = () => { const bg = modal(`<h2>MRZ</h2><textarea id="mz" rows="3" style="font-family:monospace" data-scantarget data-scan="keep"></textarea>
      <div class="row end"><button data-close class="ghost">${T("cancel")}</button><button class="primary" id="mzgo">${T("add")}</button></div>`);
    const go = () => { const v = $("mz").value; bg.remove(); addByMrz(st, v, reload); };
    $("mzgo").onclick = go; $("mz").addEventListener("scanned", go); $("mz").focus(); };
  $("g_photo").onchange = async e => {
    const f = e.target.files[0]; if (!f) return;
    const fd = new FormData(); fd.append("file", f);
    toast("…");
    try { const d = await api("/api/id/photo", { form: fd });
      if (!d.ok) return toast(d.error === "no_ocr" ? "OCR não instalado / not installed" : TE("mrz_unreadable"), true);
      addByMrz(st, d.mrz, reload);
    } catch (err) { fail(err); }
  };
  // a scan while this tab is open adds the guest directly
  const area = document.createElement("input"); area.className = "hide"; area.dataset.scantarget = "1"; $("s_body").appendChild(area);
  area.addEventListener("scanned", () => addByMrz(st, area.value, reload));
}

async function addByMrz(st, text, reload) {
  try {
    const d = await api("/api/id/mrz", { body: { text } });
    if (!d.ok) return toast(TE("mrz_unreadable"), true);
    if (!d.valid_checksums) toast("MRZ: " + Object.entries(d.checks).filter(([, v]) => !v).map(([k]) => k).join(", ") + " ?", true);
    if (d.expired) toast(T("doc_expiry") + " " + fmtDate(d.expiry), true);
    // the guest typed at booking time (no document yet, same last name) is completed instead of added twice
    const same = st.guests.find(g => !g.doc_number && (g.last_name || "").toUpperCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/-/g, " ") === d.last_name);
    const r = await api(`/api/stays/${st.id}/guests`, { body: { mrz: text, guest_id: same ? same.id : null } });
    toast(`${d.first_name} ${d.last_name} ✓`);
    reload();
    return r;
  } catch (e) { fail(e); }
}

function guestForm(st, g, reload) {
  g = g || {};
  const f = (k, type = "text", extra = "") => `<div><label>${T(k)}</label><input id="gf_${k}" type="${type}" value="${esc(g[k] || "")}" ${extra}></div>`;
  const bg = modal(`<div class="row between"><h2>${g.id ? esc((g.first_name || "") + " " + (g.last_name || "")) : T("add")}</h2><button class="ghost" data-close>✕</button></div>
    <div class="grid g2">${f("first_name")}${f("last_name")}
      <div><label>${T("doc_type")}</label><select id="gf_doc_type">${["", "passport", "id_card", "residence_permit", "visa", "other"].map(o => `<option value="${o}" ${g.doc_type === o ? "selected" : ""}>${o ? T(o) : "—"}</option>`).join("")}</select></div>
      ${f("doc_number")}<div><label>${T("doc_country")}</label><select id="gf_doc_country">${countryOptions(g.doc_country)}</select></div>
      ${f("doc_expiry", "date")}<div><label>${T("nationality")}</label><select id="gf_nationality">${countryOptions(g.nationality)}</select></div>${f("birth_date", "date")}
      <div><label>${T("residence_country")}</label><select id="gf_residence_country">${countryOptions(g.residence_country)}</select></div>${f("residence_place")}${f("email", "email")}${f("phone", "tel")}${f("nif")}
      <div><label>Idioma</label><select id="gf_lang">${["pt", "en", "fr", "es", "de", "it"].map(l => `<option ${g.lang === l ? "selected" : ""}>${l}</option>`).join("")}</select></div></div>
    <label class="inline" style="margin-top:10px"><input type="checkbox" id="gf_consent_copy" ${g.consent_copy ? "checked" : ""}> ${T("consent_copy")}</label>
    <label class="inline"><input type="checkbox" id="gf_consent_marketing" ${g.consent_marketing ? "checked" : ""}> ${T("consent_marketing")}</label>
    ${g.id ? `<label class="inline"><input type="checkbox" id="gf_main" ${g.id === st.main_guest_id ? "checked" : ""}> ★ ${T("main_guest")}</label>` : ""}
    <div class="muted" style="margin-top:6px" id="gf_siba">${T("siba_rule")}</div>
    ${g.id && ["passport", "residence_permit", "id_card"].includes(g.doc_type) ? `<div class="row" style="margin-top:8px"><button id="gf_chip">${T("read_chip")}</button><span class="muted">${T("read_chip_hint")}</span></div><div id="gf_chipres"></div>` : ""}
    ${g.id ? `<div class="row" style="margin-top:8px"><label class="btn" style="margin:0">Cópia frente / front<input type="file" accept="image/*,application/pdf" capture="environment" data-kind="doc_front" class="hide"></label>
      <label class="btn" style="margin:0">Verso / back<input type="file" accept="image/*,application/pdf" capture="environment" data-kind="doc_back" class="hide"></label>
      ${(g.files || []).filter(x => !x.purged).map(x => `<a class="btn" target="_blank" href="/api/files/${x.id}">${esc(x.kind)}</a>`).join("")}</div>
      <p class="muted" style="font-size:12px">Cópia só com autorização do hóspede; apagada ${ST.s.keep_doc_scans_days || 30} dias após a saída.</p>` : ""}
    ${g.id && can("admin") ? `<div class="row" style="margin-top:8px"><button class="small ghost" id="gf_exp">${T("gdpr_export")}</button><button class="small ghost" id="gf_del">${T("gdpr_erase")}</button></div>` : ""}
    <div class="row end" style="margin-top:12px"><button data-close class="ghost">${T("cancel")}</button><button class="primary" id="gf_go">${T("save")}</button></div>`);
  if ($("gf_exp")) $("gf_exp").onclick = () => getFile(`/api/guests/${g.id}/export`, `guest_${g.id}.json`).catch(fail);
  if ($("gf_del")) $("gf_del").onclick = async () => {
    const reason = prompt(T("gdpr_erase_q")); if (reason === null) return;
    try { await api(`/api/guests/${g.id}/erase`, { body: { reason } }); bg.remove(); toast("✓"); reload(); } catch (e) { fail(e); }
  };
  bg.querySelectorAll("input[data-kind]").forEach(inp => inp.onchange = async () => {
    const file = inp.files[0]; if (!file) return;
    const fd = new FormData(); fd.append("file", file); fd.append("kind", inp.dataset.kind); fd.append("guest_id", g.id);
    try { await api(`/api/stays/${st.id}/file`, { form: fd }); toast("✓"); } catch (e) { fail(e); } });
  const sibaHint = () => { const n = $("gf_nationality").value; $("gf_siba").innerHTML = !n ? T("siba_rule") : n === "PRT" ? `<span class="pill ok">PT</span> ${T("siba_not_needed")}` : `<span class="pill warn">SIBA</span> ${T("siba_needed")}`; };
  $("gf_nationality").onchange = sibaHint; sibaHint();
  if ($("gf_chip")) $("gf_chip").onclick = () => readChip({ guest_id: g.id }, $("gf_chipres"), reload);
  $("gf_go").onclick = async () => {
    const data = {};
    ["first_name", "last_name", "doc_type", "doc_number", "doc_country", "doc_expiry", "nationality", "birth_date", "residence_country",
     "residence_place", "email", "phone", "nif", "lang"].forEach(k => data[k] = $("gf_" + k).value);
    data.consent_copy = $("gf_consent_copy").checked; data.consent_marketing = $("gf_consent_marketing").checked;
    if (!g.id || (g.doc_number || "") !== data.doc_number) data.doc_source = "typed";
    try { await api(`/api/stays/${st.id}/guests`, { body: { guest: data, guest_id: g.id || null, main: $("gf_main") ? $("gf_main").checked : false } });
      bg.remove(); reload(); } catch (e) { fail(e); }
  };
}

async function readChip(body, box, after) {
  box.innerHTML = `<div class="scanbar live">${T("chip_place")}</div>`;
  try {
    const r = await api("/api/id/chip", { body });
    if (!r.ok) { box.innerHTML = `<p class="red">${esc(TE("chip_" + r.error))}</p>`; return; }
    const c = r.chip_data || {};
    box.innerHTML = `<div class="card row" style="align-items:flex-start;gap:14px">${r.photo ? `<img src="${r.photo}" alt="" style="width:120px;border-radius:8px">` : ""}
      <div><div class="${r.matches ? "okc" : "red"}" style="font-weight:700">${r.matches ? T("chip_ok") : T("chip_mismatch")}</div>
      <div>${esc(c.first_name || "")} ${esc(c.last_name || "")}</div><div class="muted">${esc(c.doc_number || "")} · ${fmtDate(c.birth_date)} · ${esc(countryName(c.nationality))}</div>
      <div class="muted" style="font-size:.8rem">${T("chip_photo_note")}</div></div></div>`;
    if (after && r.matches) setTimeout(after, 4000);
  } catch (e) { box.innerHTML = `<p class="red">${esc(TE(e.message))}</p>`; }
}

function tabCharges(st, reload) {
  const live = st.charges.filter(c => !c.voided);
  $("s_body").innerHTML = `${!["cancelled", "deleted"].includes(st.status) ? `<div class="row" style="margin-bottom:8px">
      <select id="c_item" style="max-width:320px"><option value="">${T("item")}…</option>${ST.catalog.filter(i => i.active).map(i => `<option value="${i.id}">${esc(nm(i))} · ${eur(i.price_cents)}</option>`).join("")}</select>
      <input id="c_qty" type="number" value="1" min="1" style="max-width:80px"><input id="c_desc" placeholder="${T("item")} (livre / free)" style="max-width:220px">
      <input id="c_price" placeholder="${T("price")}" style="max-width:110px"><button id="c_add">${T("add")}</button></div>` : ""}
    <table><tr><th>Data</th><th>${T("item")}</th><th class="n">${T("qty")}</th><th class="n">${T("price")}</th><th class="n">${T("vat")}</th><th class="n">Total</th><th></th></tr>
    ${st.charges.map(c => `<tr class="${c.voided ? "void" : ""}"><td>${fmtDate(c.day)}</td><td class="w">${esc(c.description)}${c.after_departure ? ` <span class="pill warn">após saída</span>` : ""}
      ${c.void_reason ? `<div class="muted" style="text-decoration:none">${esc(c.void_reason)}</div>` : ""}<div class="faint" style="font-size:11px">${esc(c.source || "")} ${esc(c.by_user || "")}</div></td>
      <td class="n">${c.qty}</td><td class="n">${eur(c.unit_cents)}</td><td class="n">${c.vat_rate}%</td><td class="n">${eur(Math.round(c.qty * c.unit_cents))}</td>
      <td class="n">${c.voided ? "" : `<button class="small ghost" data-void="${c.id}">${T("void")}</button>`}</td></tr>`).join("")}
    <tr><td></td><td><b>Total</b></td><td></td><td></td><td></td><td class="n"><b>${eur(st.balance.charges)}</b></td><td></td></tr></table>
    ${st.status === "deleted" ? "" : `<div class="row" style="margin-top:12px"><label style="margin:0">${T("invoice_no")}</label><input id="c_inv" value="${esc(st.external_invoice || "")}" style="max-width:240px"><button id="c_invgo" class="small">${T("save")}</button></div>`}`;
  if ($("c_add")) $("c_add").onclick = async () => {
    const body = { catalog_id: $("c_item").value || null, qty: $("c_qty").value, description: $("c_desc").value, price: $("c_price").value };
    try { await api(`/api/stays/${st.id}/charges`, { body }); reload(); }
    catch (e) { if (e.message === "no_card_consent" && confirm(TE("no_card_consent"))) { body.confirm_no_consent = true; await api(`/api/stays/${st.id}/charges`, { body }).catch(fail); reload(); } else fail(e); }
  };
  document.querySelectorAll("[data-void]").forEach(b => b.onclick = async () => {
    const reason = prompt(T("reason")); if (!reason) return;
    try { await api(`/api/charges/${b.dataset.void}/void`, { body: { reason } }); reload(); } catch (e) { fail(e); } });
  if ($("c_invgo")) $("c_invgo").onclick = async () => { try { await api(`/api/stays/${st.id}/invoice`, { body: { number: $("c_inv").value } }); toast("✓"); } catch (e) { fail(e); } };
}

function tabPayments(st, reload) {
  const stripe = !!ST.s.stripe_secret_set;
  const terminal = ST.s.payment_provider === "stripe";
  const due = Math.max(st.balance.due, 0);
  const kindTxt = p => p.provider === "stripe_link" ? T("paylink") : T(p.kind);
  $("s_body").innerHTML = `<div class="grid g3">
      <div class="card"><div class="muted">${T("balance")}</div><div class="stat">${eur(st.balance.due)}</div></div>
      <div class="card"><div class="muted">${T("paid")}</div><div class="stat">${eur(st.balance.paid)}</div></div>
      <div class="card"><div class="muted">${T("held")}</div><div class="stat">${eur(st.balance.held)}</div></div></div>
    <div class="row ${st.status === "deleted" ? "hide" : ""}" style="margin:14px 0">
      <button class="primary" id="pp_pay">${T("receive_payment")}</button>
      <button id="pp_hold">${T("take_guarantee")}</button>
      <button id="pp_link" ${stripe ? "" : "disabled"}>${T("paylink")}</button>
      <button class="ghost" id="pp_refund">${T("refund")}</button></div>
    ${stripe ? "" : `<p class="muted" style="font-size:.85rem">${T("paylink_off")}</p>`}
    <table><tr><th>Data</th><th></th><th>${T("method")}</th><th class="n">${T("amount")}</th><th>${T("status")}</th><th></th></tr>
    ${st.payments.map(p => `<tr><td>${fmtDate(p.created)}</td><td>${kindTxt(p)}</td><td>${esc(T("m_" + (p.method || "card")))} ${esc(p.card_brand || "")} ${p.card_last4 ? "•••• " + esc(p.card_last4) : ""} ${p.auth_code ? `<span class="muted">${esc(p.auth_code)}</span>` : ""}</td>
      <td class="n">${eur(p.kind === "refund" ? -p.amount_cents : p.amount_cents)}</td><td>${esc(T("ps_" + p.status))}${p.expires && p.status === "held" ? ` · ${fmtDate(p.expires)}` : ""}</td>
      <td class="n">${p.kind === "preauth" && p.status === "held" ? `<button class="small" data-cap="${p.id}">${T("capture")}</button> <button class="small ghost" data-rel="${p.id}">${T("release")}</button>` : ""}
        ${p.status === "waiting" ? `<button class="small" data-chk="${p.id}" data-link="${p.provider === "stripe_link" ? 1 : ""}">${T("check_status")}</button>` : ""}
        ${p.provider === "stripe_link" && p.status === "waiting" ? `<button class="small ghost" data-qr="${esc(p.note || "")}">QR</button>` : ""}</td></tr>`).join("") || `<tr><td colspan="6" class="empty">—</td></tr>`}</table>`;

  const methods = ["card", "cash", "mbway", "multibanco", "transfer", "other"];
  $("pp_pay").onclick = () => {
    let method = "card";
    const bg = modal(`<h2>${T("receive_payment")}</h2>
      <label>${T("method")}</label><div class="row" id="pm">${methods.map(m => `<button data-m="${m}" class="${m === method ? "primary" : ""}">${T("m_" + m)}</button>`).join("")}</div>
      <div class="grid g2" style="margin-top:8px"><div><label>${T("amount")} (€)</label><input id="pm_amount" inputmode="decimal" value="${(due / 100).toFixed(2).replace(".", ",")}"></div>
        <div id="pm_cardf"><label>${T("auth_code")}</label><input id="pm_auth" maxlength="30"></div>
        <div id="pm_cardb"><label>${T("card_last4")}</label><input id="pm_l4" maxlength="4" inputmode="numeric"></div>
        <div><label>${T("notes")}</label><input id="pm_note"></div></div>
      <div class="card" id="pm_help" style="margin-top:10px"></div>
      <div class="row end" style="margin-top:12px"><button data-close class="ghost">${T("cancel")}</button><button class="primary" id="pm_go">${T("save")}</button></div>`);
    const draw = () => { bg.querySelectorAll("[data-m]").forEach(b => b.classList.toggle("primary", b.dataset.m === method));
      $("pm_cardf").classList.toggle("hide", method !== "card"); $("pm_cardb").classList.toggle("hide", method !== "card");
      $("pm_help").innerHTML = T("help_m_" + method); };
    bg.querySelectorAll("[data-m]").forEach(b => b.onclick = () => { method = b.dataset.m; draw(); }); draw();
    $("pm_go").onclick = async () => { try { await api(`/api/stays/${st.id}/payments`, { body: { kind: "payment", method, amount: $("pm_amount").value,
      auth_code: $("pm_auth").value, card_last4: $("pm_l4").value, note: $("pm_note").value } }); bg.remove(); reload(); } catch (e) { fail(e); } };
  };
  $("pp_refund").onclick = () => {
    const bg = modal(`<h2>${T("refund")}</h2><div class="grid g2"><div><label>${T("amount")} (€)</label><input id="rf_a" inputmode="decimal"></div>
      <div><label>${T("method")}</label><select id="rf_m">${methods.map(m => `<option value="${m}">${T("m_" + m)}</option>`).join("")}</select></div></div>
      <label>${T("reason")}</label><input id="rf_n"><div class="row end" style="margin-top:12px"><button data-close class="ghost">${T("cancel")}</button><button class="primary" id="rf_go">${T("save")}</button></div>`);
    $("rf_go").onclick = async () => { try { await api(`/api/stays/${st.id}/payments`, { body: { kind: "refund", method: $("rf_m").value, amount: $("rf_a").value, note: $("rf_n").value } }); bg.remove(); reload(); } catch (e) { fail(e); } };
  };
  $("pp_hold").onclick = () => {
    const suggested = (ST.s.preauth_default_cents || 10000) / 100;
    const exp = new Date(Date.now() + 7 * 86400000).toISOString().slice(0, 10);
    const bg = modal(`<h2>${T("take_guarantee")}</h2>
      ${terminal ? `<p>${T("help_hold_stripe")}</p>` : `<ol class="steps"><li>${T("hold_step1").replace("{v}", eur(suggested * 100))}</li><li>${T("hold_step2")}</li><li>${T("hold_step3")}</li></ol>`}
      <div class="grid g2"><div><label>${T("amount")} (€)</label><input id="ph_a" inputmode="decimal" value="${suggested.toFixed(2).replace(".", ",")}"></div>
        ${terminal ? "" : `<div><label>${T("auth_code")}</label><input id="ph_auth" maxlength="30"></div>
        <div><label>${T("card_brand")}</label><select id="ph_b">${["Visa", "Mastercard", "Maestro", "Amex", "Outro"].map(m => `<option>${m}</option>`).join("")}</select></div>
        <div><label>${T("card_last4")}</label><input id="ph_l4" maxlength="4" inputmode="numeric"></div>
        <div><label>${T("hold_until")}</label><input id="ph_exp" type="date" value="${exp}"></div>`}</div>
      <label class="inline" style="margin-top:8px"><input type="checkbox" id="ph_c" ${st.card_on_file_consent ? "checked" : ""}> ${T("card_consent")}</label>
      <p class="muted" style="font-size:.85rem">${T("card_rule")}</p>
      <div class="row end"><button data-close class="ghost">${T("cancel")}</button><button class="primary" id="ph_go">${terminal ? T("send_to_terminal") : T("save")}</button></div>`);
    $("ph_go").onclick = async () => {
      try {
        if (terminal) await api(`/api/stays/${st.id}/terminal`, { body: { action: "preauth", amount: $("ph_a").value, card_on_file_consent: $("ph_c").checked } });
        else await api(`/api/stays/${st.id}/payments`, { body: { kind: "preauth", method: "card", amount: $("ph_a").value, auth_code: $("ph_auth").value,
          card_brand: $("ph_b").value, card_last4: $("ph_l4").value, expires: $("ph_exp").value, card_on_file_consent: $("ph_c").checked } });
        bg.remove(); reload();
      } catch (e) { fail(e); }
    };
  };
  const showQr = url => { const bg = modal(`<h2>${T("paylink")}</h2><p>${T("paylink_scan")}</p>
      <div style="text-align:center"><img src="/api/qr.svg?t=${encodeURIComponent(url)}" alt="" style="width:min(320px,80vw);background:#fff;border-radius:10px"></div>
      <div class="row" style="margin-top:10px"><input value="${esc(url)}" readonly id="ql_u"><button id="ql_c">${T("copy")}</button></div>
      <div class="row end" style="margin-top:12px"><button data-close class="primary">OK</button></div>`);
    $("ql_c").onclick = () => { $("ql_u").select(); try { navigator.clipboard.writeText(url); } catch (e) { document.execCommand("copy"); } toast("✓"); }; };
  if (stripe) $("pp_link").onclick = () => {
    const bg = modal(`<h2>${T("paylink")}</h2><p class="muted">${T("paylink_what")}</p><label>${T("amount")} (€)</label>
      <input id="pl_a" inputmode="decimal" value="${(due / 100).toFixed(2).replace(".", ",")}">
      ${(() => { const m = st.guests.find(g => g.id === st.main_guest_id) || {}; return m.email ? `<label class="inline" style="margin-top:8px"><input type="checkbox" id="pl_em" ${ST.s.smtp_host ? "" : "disabled"}> ${T("send_by_email")} ${esc(m.email)}</label>` : ""; })()}
      <div class="row end" style="margin-top:12px"><button data-close class="ghost">${T("cancel")}</button><button class="primary" id="pl_go">${T("create_link")}</button></div>`);
    $("pl_go").onclick = async () => { try { const r = await api(`/api/stays/${st.id}/paylink`, { body: { amount: $("pl_a").value, send_email: $("pl_em") && $("pl_em").checked } });
      bg.remove(); await reload(); if (r.emailed) toast(T("link_emailed")); showQr(r.url); } catch (e) { fail(e); } };
  };
  document.querySelectorAll("[data-qr]").forEach(b => b.onclick = () => showQr(b.dataset.qr));
  document.querySelectorAll("[data-cap]").forEach(b => b.onclick = async () => {
    const pa = st.payments.find(p => p.id === Number(b.dataset.cap));
    const v = prompt(T("capture_q"), (Math.min(due, pa.amount_cents) / 100).toFixed(2).replace(".", ",")); if (!v) return;
    try { if (pa.provider === "stripe") await api(`/api/stays/${st.id}/terminal`, { body: { action: "capture", payment_id: pa.id, amount: v } });
      else await api(`/api/stays/${st.id}/payments`, { body: { kind: "capture", preauth_id: pa.id, amount: v } }); reload(); } catch (e) { fail(e); } });
  document.querySelectorAll("[data-rel]").forEach(b => b.onclick = async () => {
    const pa = st.payments.find(p => p.id === Number(b.dataset.rel)); if (!confirm(T("release_q"))) return;
    try { if (pa.provider === "stripe") await api(`/api/stays/${st.id}/terminal`, { body: { action: "cancel", payment_id: pa.id } });
      else await api(`/api/stays/${st.id}/payments`, { body: { kind: "release", preauth_id: pa.id } }); reload(); } catch (e) { fail(e); } });
  document.querySelectorAll("[data-chk]").forEach(b => b.onclick = async () => {
    try { if (b.dataset.link) { const r = await api(`/api/stays/${st.id}/paylink`, { body: { action: "check", payment_id: Number(b.dataset.chk) } }); toast(r.paid ? "✓ " + T("paid") : T("not_paid_yet")); }
      else await api(`/api/stays/${st.id}/terminal`, { body: { action: "check", payment_id: Number(b.dataset.chk) } }); reload(); } catch (e) { fail(e); } });
}

function tabChecklist(st, reload) {
  const phases = st.status === "in" ? ["checkout"] : st.status === "out" ? ["inspection"] : [];
  $("s_body").innerHTML = `${st.checklists.map(c => `<div class="card" style="margin-bottom:10px"><div class="row between"><b>${T(c.phase === "inspection" ? "inspection" : c.phase)}</b>
      <span class="muted">${fmtDate(c.created)} · ${esc(c.by_user || "")} ${c.closed ? "✓" : ""}</span></div>
      <table>${c.lines.map(l => `<tr><td>${esc(l.name)}</td><td class="n">${l.expected}</td><td class="n">${l.counted == null ? "—" : l.counted}</td><td>${l.state ? T(l.state) : ""} ${esc(l.note || "")}</td></tr>`).join("")}</table></div>`).join("") || `<div class="empty">—</div>`}
    ${(st.files || []).filter(f => f.kind === "damage" && !f.purged).length ? `<div class="card" style="margin-bottom:10px"><b>${T("damage_photos")}</b><div class="row" style="margin-top:8px">${st.files.filter(f => f.kind === "damage" && !f.purged).map(f => `<a href="/api/files/${f.id}" target="_blank"><img src="/api/files/${f.id}" alt="" style="height:90px;border-radius:6px"></a>`).join("")}</div></div>` : ""}
    <div class="row">${phases.map(p => `<button class="primary" data-ph="${p}">${T(p === "inspection" ? "inspection" : "checklist")}</button>`).join("")}</div>`;
  document.querySelectorAll("[data-ph]").forEach(b => b.onclick = () => checklistForm(st.id, b.dataset.ph));
}

async function checklistForm(sid, phase) {
  let c;
  try { c = (await api(`/api/stays/${sid}/checklist/${phase}`)).checklist; } catch (e) { return fail(e); }
  const bg = modal(`<div class="row between"><h2>${T(phase === "inspection" ? "inspection" : "checklist")}</h2><button class="ghost" data-close>✕</button></div>
    <p class="muted">${T("expected")} = o que deve estar no quarto (lista do check-in + o que foi levado durante a estadia).</p>
    <table class="cl"><tr class="clh"><th>${T("item")}</th><th class="n">${T("expected")}</th><th>${T("counted")}</th><th>${T("state")}</th><th>${T("notes")}</th></tr>
    ${c.lines.map(l => `<tr data-l="${l.id}"><td class="w">${esc(l.name)}<div class="faint">${T(l.category)} · ${eur(l.unit_cents)}</div></td><td class="n ex">${l.expected}</td>
      <td><div class="row" style="flex-wrap:nowrap"><button class="small" data-dn>−</button><input class="cnt" type="number" min="0" style="width:64px" value="${l.counted == null ? "" : l.counted}" placeholder="${l.expected}"><button class="small" data-up>+</button></div></td>
      <td><select class="stt"><option value="">—</option>${["ok", "missing", "damaged", "consumed"].map(s => `<option value="${s}" ${l.state === s ? "selected" : ""}>${T(s)}</option>`).join("")}</select></td>
      <td><input class="nt" placeholder="${T("notes")}" value="${esc(l.note || "")}"></td></tr>`).join("")}</table>
    <div class="row" style="margin-top:12px"><label class="btn" style="margin:0">${T("damage_photo")}<input type="file" accept="image/*" capture="environment" id="cl_ph" class="hide" multiple></label>
      <span class="muted" id="cl_phn"></span></div>
    <div class="row end" style="margin-top:12px"><button id="cl_all" class="ghost">${T("all_expected")}</button><button id="cl_save">${T("save")}</button><button id="cl_close" class="primary">${T("close_list")}</button></div>`, true);
  let nph = 0;
  $("cl_ph").onchange = async e => {
    for (const f of e.target.files) {
      const fd = new FormData(); fd.append("kind", "damage"); fd.append("file", f);
      try { await api(`/api/stays/${sid}/file`, { form: fd }); nph++; $("cl_phn").textContent = `✓ ${nph}`; } catch (err) { fail(err); }
    }
    e.target.value = "";
  };
  bg.querySelectorAll("tr[data-l]").forEach(tr => {
    const inp = tr.querySelector(".cnt"), exp = Number(tr.querySelector(".ex").textContent);
    tr.querySelector("[data-dn]").onclick = () => inp.value = Math.max(0, (inp.value === "" ? exp : Number(inp.value)) - 1);
    tr.querySelector("[data-up]").onclick = () => inp.value = (inp.value === "" ? exp : Number(inp.value)) + 1;
  });
  const lines = () => [...bg.querySelectorAll("tr[data-l]")].map(tr => ({ id: Number(tr.dataset.l), counted: tr.querySelector(".cnt").value,
    state: tr.querySelector(".stt").value || null, note: tr.querySelector(".nt").value }));
  $("cl_all").onclick = () => bg.querySelectorAll("tr[data-l]").forEach(tr => { if (tr.querySelector(".cnt").value === "") tr.querySelector(".cnt").value = tr.querySelector(".ex").textContent; });
  $("cl_save").onclick = async () => { try { await api(`/api/stays/${sid}/checklist/${phase}`, { body: { lines: lines() } }); toast("✓"); } catch (e) { fail(e); } };
  $("cl_close").onclick = async () => {
    try {
      const r = await api(`/api/stays/${sid}/checklist/${phase}`, { body: { lines: lines(), close: true } }).catch(async e => {
        if (e.message === "lines_not_counted" && confirm(T("fill_rest_q").replace("{n}", e.data.count))) return api(`/api/stays/${sid}/checklist/${phase}`, { body: { lines: lines(), close: true, fill_rest: true } });
        throw e; });
      if (!r) return;
      bg.remove();
      toast(r.charges.length ? r.charges.map(c => `${c.description} × ${c.qty}`).join(" · ") : "✓");
      if (can("reception")) openStay(sid, "charges"); else if (ST.view === "rooms") viewRooms();
    } catch (e) { fail(e); }
  };
}

function tabKeys(st) {
  $("s_body").innerHTML = `<table><tr><th></th><th>Código</th><th>${T("arrival")}</th><th>${T("departure")}</th><th>${T("status")}</th></tr>
    ${st.keys.map(k => `<tr><td>${esc(k.provider)} · ${esc(k.method)}</td><td class="code" style="font-size:20px">${esc(k.code || "")}</td><td>${esc((k.valid_from || "").replace("T", " ").slice(0, 16))}</td>
      <td>${esc((k.valid_to || "").replace("T", " ").slice(0, 16))}</td><td><span class="pill ${k.status === "active" ? "ok" : k.status === "failed" ? "red" : ""}">${esc(k.status)}</span> <span class="red">${esc(k.error || "")}</span></td></tr>`).join("") || `<tr><td class="empty" colspan="5">—</td></tr>`}</table>`;
}

function tabData(st, reload) {
  $("s_body").innerHTML = `<h3>SIBA</h3><table>${st.siba.map(x => { const g = st.guests.find(y => y.id === x.guest_id) || {};
      return `<tr><td>${esc(g.first_name || "")} ${esc(g.last_name || "")}</td><td>${T(x.status)}</td><td>${T("deadline")} ${fmtDate(x.deadline)}</td><td>${x.file_number || ""}</td></tr>`; }).join("") || `<tr><td class="muted">—</td></tr>`}</table>
    <h3>Assinatura e aceitação</h3><div>${st.terms_accepted ? "✓ " + esc(st.terms_accepted.replace("T", " ")) : "—"} ${st.card_on_file_consent ? "· " + T("card_consent") : ""}
      ${(st.files || []).filter(f => !f.purged).map(f => `<a class="btn small" target="_blank" href="/api/files/${f.id}">${esc(f.kind)}</a>`).join(" ")}</div>
    ${can("admin") ? `<h3>${T("legal_hold")}</h3><p class="muted">Enquanto ativa, nada desta estadia é apagado pela limpeza automática.</p>
      <button id="d_hold">${st.legal_hold ? "Desligar / off" : "Ligar / on"}</button>` : ""}`;
  if ($("d_hold")) $("d_hold").onclick = async () => {
    const on = !st.legal_hold; const reason = on ? prompt(T("reason")) : "";
    if (on && !reason) return;
    try { await api(`/api/stays/${st.id}/hold`, { body: { on, reason } }); reload(); } catch (e) { fail(e); } };
}

async function checkinFlow(st) {
  let chk;
  try { chk = await api(`/api/stays/${st.id}/checkin`); } catch (e) { return fail(e); }
  if (chk.block.length) return modal(`<h2>${T("blocked")}</h2>${chk.block.map(w => `<div class="red">• ${esc(TW(w))}</div>`).join("")}<div class="row end"><button data-close>${T("close")}</button></div>`);
  const providerPhone = ST.s.lock_provider === "ttlock";
  const bg = modal(`<h2>${T("checkin")} · ${T("room")} ${esc(st.room ? st.room.number : "")}</h2>
    ${chk.warn.length ? `<h3>${T("warnings")}</h3>${chk.warn.map(w => `<label class="inline"><input type="checkbox" class="aw" value="${esc(w.split(":")[0])}"> ${esc(TW(w))}</label>`).join("")}` : `<p class="okc">✓</p>`}
    <label class="inline" style="margin-top:10px"><input type="checkbox" id="ci_terms" ${st.terms_accepted ? "checked" : ""}> Condições aceites (assinatura em papel ou no ecrã)</label>
    <label class="inline"><input type="checkbox" id="ci_key" checked> ${T("keys")}</label>
    ${providerPhone ? `<label class="inline"><input type="checkbox" id="ci_phone"> Chave no telemóvel (app TTLock): <input id="ci_rcv" placeholder="email / telefone" style="max-width:240px"></label>` : ""}
    <div class="row end" style="margin-top:12px"><button data-close class="ghost">${T("cancel")}</button><button class="primary" id="ci_go">${chk.warn.length ? T("accept") : T("checkin")}</button></div>`);
  $("ci_go").onclick = async () => {
    const acc = [...bg.querySelectorAll(".aw")].filter(x => x.checked).map(x => x.value);
    const needed = [...new Set(chk.warn.map(w => w.split(":")[0]))];
    if (needed.some(n => !acc.includes(n))) return toast(TE("warnings_to_accept"), true);
    try {
      const r = await api(`/api/stays/${st.id}/checkin`, { body: { accept_warnings: acc, terms_accepted: $("ci_terms").checked, key: $("ci_key").checked,
        key_method: $("ci_phone") && $("ci_phone").checked ? "phone" : "code", key_receiver: $("ci_rcv") ? $("ci_rcv").value : "" } });
      bg.remove(); await openStay(st.id); if (r.key) keyShow(r.key);
    } catch (e) { fail(e); }
  };
}

function keyShow(k) {
  modal(`<h2>${T("keys")}</h2>${k.code ? `<div class="code" style="font-size:54px">${esc(k.code)}</div>` : ""}
    <p>${k.status === "active" ? (k.provider === "manual" ? "Programe este código na fechadura ou entregue a chave/cartão do quarto." : "Código ativo na fechadura.") :
      `<span class="red">Erro: ${esc(k.error)}. Programe o código à mão.</span>`}</p>
    <p class="muted">${esc((k.valid_from || "").replace("T", " "))} → ${esc((k.valid_to || "").replace("T", " "))}</p><div class="row end"><button data-close class="primary">OK</button></div>`);
}

async function checkoutFlow(st) {
  let chk;
  try { chk = await api(`/api/stays/${st.id}/checkout`); } catch (e) { return fail(e); }
  const bg = modal(`<h2>${T("checkout")}</h2><div class="stat">${eur(chk.balance.due)}</div><div class="muted">${T("balance")}</div>
    ${chk.warn.length ? `<h3>${T("warnings")}</h3>${chk.warn.map(w => `<label class="inline"><input type="checkbox" class="aw" value="${esc(w)}"> ${esc(TW(w))}</label>`).join("")}` : ""}
    <div class="row" style="margin-top:10px">${chk.warn.includes("room_not_checked") ? `<button id="co_cl">${T("checklist")}</button>` : ""}
      ${chk.warn.includes("balance_due") || chk.warn.includes("preauth_still_held") ? `<button id="co_pay">${T("payments")}</button>` : ""}</div>
    <div class="row end" style="margin-top:12px"><button data-close class="ghost">${T("cancel")}</button><button class="primary" id="co_go">${T("checkout")}</button></div>`);
  if ($("co_cl")) $("co_cl").onclick = () => { bg.remove(); checklistForm(st.id, "checkout"); };
  if ($("co_pay")) $("co_pay").onclick = () => { bg.remove(); openStay(st.id, "payments"); };
  $("co_go").onclick = async () => {
    const acc = [...bg.querySelectorAll(".aw")].filter(x => x.checked).map(x => x.value);
    if (chk.warn.some(w => !acc.includes(w))) return toast(TE("warnings_to_accept"), true);
    try { const r = await api(`/api/stays/${st.id}/checkout`, { body: { accept_warnings: acc } }); bg.remove();
      const errs = (r.keys || []).filter(k => k.error); if (errs.length) toast(T("revoke_by_hand"), true); else if (r.receipt) toast(T("receipt_sent"));
      openStay(st.id); } catch (e) { fail(e); }
  };
}

function roomMove(st) {
  const bg = modal(`<h2>${T("room_move")}</h2><select id="mv_r">${roomOptions(null)}</select>
    <p class="muted">A chave atual é cancelada e é feita uma nova para o quarto novo.</p>
    <div class="row end"><button data-close class="ghost">${T("cancel")}</button><button class="primary" id="mv_go">${T("save")}</button></div>`);
  $("mv_go").onclick = async () => { try { const r = await api(`/api/stays/${st.id}/room_move`, { body: { room_id: $("mv_r").value } }); bg.remove(); await openStay(st.id); keyShow(r.key); } catch (e) { fail(e); } };
}

async function showToGuest(st) {
  let displays = [{ id: "local", name: "Este computador (2.º ecrã) / this computer" }];
  if (can("admin")) { const d = await api("/api/devices").catch(() => ({ devices: [] })); displays = displays.concat(d.devices.filter(x => x.kind === "display" && x.active).map(x => ({ id: x.id, name: x.name }))); }
  const bg = modal(`<h2>${T("show_guest")}</h2><select id="sg_d">${displays.map(d => `<option value="${d.id}">${esc(d.name)}</option>`).join("")}</select>
    <p class="muted">No 2.º ecrã (HDMI, USB-C) abra <b>/display</b>; num tablet ligado como "${T("display")}" abre sozinho.</p>
    <div class="row end"><button class="ghost" id="sg_open">${T("open_display")}</button><button data-close class="ghost">${T("cancel")}</button><button class="primary" id="sg_go">${T("show_guest")}</button></div><div id="sg_state" class="muted"></div>`);
  $("sg_open").onclick = async () => {
    if (window.pywebview && pywebview.api && pywebview.api.open_display) {
      const scr = await pywebview.api.screens(); await pywebview.api.open_display(scr.length > 1 ? 1 : 0);
    } else window.open("/display", "hd_display", "popup,width=1024,height=768");
  };
  $("sg_go").onclick = async () => {
    try { await api("/api/display/show", { body: { stay_id: st.id, display: $("sg_d").value } }); $("sg_state").textContent = "…";
      const t0 = Date.now();
      const poll = async () => { if (!document.body.contains(bg) || Date.now() - t0 > 600000) return;
        const s = await api("/api/display/state?display=" + $("sg_d").value).catch(() => null);
        if (s && s.answer && s.answer.stay_id === st.id) { bg.remove(); toast("✓ " + T("guest")); openStay(st.id); return; }
        setTimeout(poll, 1500); };
      poll();
    } catch (e) { fail(e); }
  };
}

// ------------------------------------------------------------------ requests
async function viewRequests() {
  const r = await api("/api/requests").catch(fail); if (!r) return;
  $("main").innerHTML = `<div class="row between"><h1>${T("requests")}</h1><button class="primary" id="nr">${T("new_request")}</button></div>
    <p class="muted">${T("requests_help")}</p>
    <table style="margin-top:10px"><tr><th>${T("room")}</th><th>${T("item")}</th><th class="n">${T("qty")}</th><th>${T("notes")}</th><th></th></tr>
    ${r.requests.map(q => `<tr><td><b>${esc(q.room || "")}</b></td><td class="w">${esc(nm(q) || "")} <span class="faint">${q.category ? T(q.category) : ""}</span></td><td class="n">${q.qty}</td>
      <td class="w">${esc(q.note || "")}<div class="faint">${fmtDate(q.created)} ${esc((q.created || "").slice(11, 16))}</div></td>
      <td class="n">${q.status === "open" ? `<button class="primary small" data-done="${q.id}">${T("done")}</button> <button class="ghost small" data-cx="${q.id}" title="${T("cancel")}">✕</button>` : `<span class="pill ${q.status === "done" ? "ok" : ""}">${esc(q.status === "done" ? q.done_by || T("done") : T("cancel"))}</span>`}</td></tr>`).join("") || `<tr><td colspan="5" class="empty">${T("no_requests")}</td></tr>`}</table>`;
  $("nr").onclick = () => requestForm();
  document.querySelectorAll("[data-done]").forEach(b => b.onclick = async () => { try { await api("/api/requests", { body: { id: Number(b.dataset.done), status: "done" } }); viewRequests(); } catch (e) { fail(e); } });
  document.querySelectorAll("[data-cx]").forEach(b => b.onclick = async () => { try { await api("/api/requests", { body: { id: Number(b.dataset.cx), status: "cancelled" } }); viewRequests(); } catch (e) { fail(e); } });
}

// New request: pick the room (only rooms with guests), pick what they asked for (search), how many, a note.
async function requestForm(sid, roomNo) {
  const rooms = (await api("/api/rooms").catch(() => ({ rooms: [] }))).rooms.filter(x => x.stay);
  if (!rooms.length) { modal(`<h2>${T("new_request")}</h2><p>${T("no_guests_in_house")}</p><div class="row end"><button data-close class="primary">OK</button></div>`); return; }
  let stayId = sid || (rooms.length === 1 ? rooms[0].stay.id : null), itemId = null;
  const items = ST.catalog.filter(i => i.active && ["amenity", "service", "food", "minibar", "fee"].includes(i.category));
  const bg = modal(`<div class="row between"><h2>${T("new_request")}</h2><button class="ghost" data-close>✕</button></div>
    <h3>1. ${T("room")}</h3><input id="rq_rs" placeholder="${T("search")}: ${T("room").toLowerCase()} / ${T("guest").toLowerCase()}" autocomplete="off">
    <div class="pickgrid" id="rq_rooms"></div>
    <h3>2. ${T("what_asked")}</h3><input id="rq_is" placeholder="${T("search")}: toalha, pequeno-almoço…" autocomplete="off">
    <div class="picklist" id="rq_items"></div>
    <h3>3. ${T("qty")}</h3><div class="row"><button id="rq_m">−</button><input id="rq_q" type="number" min="1" max="50" value="1" style="width:90px;text-align:center"><button id="rq_p">+</button></div>
    <label>${T("notes")}</label><input id="rq_n" placeholder="${T("request_note_ph")}">
    <p class="muted" style="font-size:.85rem">${T("request_rule")}</p>
    <div class="row end"><button data-close class="ghost">${T("cancel")}</button><button class="primary" id="rq_go">${T("save")}</button></div>`);
  const drawRooms = () => { const q = $("rq_rs").value.trim().toLowerCase();
    $("rq_rooms").innerHTML = rooms.filter(x => !q || x.number.toLowerCase().includes(q) || (x.stay.guest || "").toLowerCase().includes(q))
      .map(x => `<button data-s="${x.stay.id}" class="${x.stay.id === stayId ? "primary" : ""}"><b>${esc(x.number)}</b> <span class="lbl-g">${esc((x.stay.guest || "").split(" ")[0])}</span></button>`).join("") || `<span class="muted">—</span>`;
    bg.querySelectorAll("[data-s]").forEach(b => b.onclick = () => { stayId = Number(b.dataset.s); drawRooms(); }); };
  const drawItems = () => { const q = $("rq_is").value.trim().toLowerCase();
    $("rq_items").innerHTML = items.filter(i => !q || [i.name_pt, i.name_en, i.name_fr, i.name_es].join(" ").toLowerCase().includes(q))
      .map(i => `<button data-i="${i.id}" class="${i.id === itemId ? "primary" : ""}"><span>${esc(nm(i))}</span><span class="faint">${i.category === "amenity" ? T("loan") : eur(i.price_cents)}</span></button>`).join("") || `<span class="muted">—</span>`;
    bg.querySelectorAll("[data-i]").forEach(b => b.onclick = () => { itemId = Number(b.dataset.i); drawItems(); }); };
  $("rq_rs").oninput = drawRooms; $("rq_is").oninput = drawItems; drawRooms(); drawItems();
  $("rq_m").onclick = () => $("rq_q").value = Math.max(1, Number($("rq_q").value || 1) - 1);
  $("rq_p").onclick = () => $("rq_q").value = Math.min(50, Number($("rq_q").value || 1) + 1);
  $("rq_go").onclick = async () => {
    if (!stayId) return toast(T("pick_room"), true);
    if (!itemId && !$("rq_n").value.trim()) return toast(T("pick_item"), true);
    try { await api("/api/requests", { body: { stay_id: stayId, catalog_id: itemId, qty: $("rq_q").value, note: $("rq_n").value } });
      bg.remove(); toast("✓"); if (ST.view === "requests") viewRequests(); } catch (e) { fail(e); }
  };
}

// ------------------------------------------------------------------ planning
let PLAN_FROM = null;
async function viewPlanning() {
  const days = document.body.classList.contains("phone") ? 7 : (window.innerWidth > 1700 ? 21 : 14);
  if (!PLAN_FROM) { const d = new Date(); d.setDate(d.getDate() - 1); PLAN_FROM = d.toISOString().slice(0, 10); }
  const r = await api(`/api/planning?from=${PLAN_FROM}&days=${days}`).catch(fail); if (!r) return;
  const dates = [...Array(r.days)].map((_, i) => { const d = new Date(r.from + "T12:00:00"); d.setDate(d.getDate() + i); return d.toISOString().slice(0, 10); });
  const wd = LANG === "pt" ? ["dom", "seg", "ter", "qua", "qui", "sex", "sáb"] : ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  const idx = iso => dates.indexOf(iso);
  $("main").innerHTML = `<div class="row between"><h1>${T("planning")}</h1><div class="row">
      <button id="pl_prev">◀</button><button id="pl_today">${T("today")}</button><button id="pl_next">▶</button><button class="primary" id="nb">${T("new_booking")}</button></div></div>
    <p class="muted">${T("planning_help")}</p>
    ${r.unassigned.length ? `<div class="card" style="margin-bottom:10px"><b>${T("no_room_yet")}:</b> ${r.unassigned.map(x => `<a href="#" data-s="${x.id}">${esc(x.guest || x.code)} (${fmtDate(x.arrival)})</a>`).join(" · ")}</div>` : ""}
    <div class="tablewrap"><div class="plan" style="grid-template-columns: 7rem repeat(${r.days}, minmax(3.2rem, 1fr))">
      <div class="ph"></div>${dates.map(d => `<div class="ph ${d === r.today ? "today" : ""} ${[0, 6].includes(new Date(d + "T12:00:00").getDay()) ? "we" : ""}">${wd[new Date(d + "T12:00:00").getDay()]}<br><b>${d.slice(8)}</b></div>`).join("")}
      ${r.rooms.map((room, ri) => `<div class="pr" style="grid-row:${ri + 2}"><b>${esc(room.number)}</b><span class="faint">${esc(room.type_name || "")}</span></div>
        ${dates.map((d, di) => `<div class="pc ${d === r.today ? "today" : ""}" style="grid-row:${ri + 2};grid-column:${di + 2}" data-room="${room.id}" data-day="${d}"></div>`).join("")}`).join("")}
      ${r.stays.map(x => { const ri = r.rooms.findIndex(rm => rm.id === x.room_id); if (ri < 0) return "";
        const a = Math.max(0, idx(x.arrival) < 0 ? (x.arrival < dates[0] ? 0 : r.days) : idx(x.arrival));
        const e = idx(x.departure) < 0 ? (x.departure > dates[dates.length - 1] ? r.days : 0) : idx(x.departure);
        if (e <= a) return "";
        return `<div class="pb ${x.status}" style="grid-row:${ri + 2};grid-column:${a + 2} / ${e + 2}" data-s="${x.id}" title="${esc(x.guest || "")} ${fmtDate(x.arrival)} → ${fmtDate(x.departure)}">${esc(x.guest || x.code)}</div>`; }).join("")}
    </div></div>
    <div class="row" style="margin-top:8px"><span class="pill solid">${T("inhouse")}</span><span class="pill" style="border-color:#6aa0ff;color:#6aa0ff">${T("booked_l")}</span><span class="pill ok">${T("checkout")}</span></div>`;
  const shift = n => { const d = new Date(PLAN_FROM + "T12:00:00"); d.setDate(d.getDate() + n); PLAN_FROM = d.toISOString().slice(0, 10); viewPlanning(); };
  $("pl_prev").onclick = () => shift(-7); $("pl_next").onclick = () => shift(7); $("pl_today").onclick = () => { PLAN_FROM = null; viewPlanning(); };
  $("nb").onclick = () => bookingForm();
  document.querySelectorAll("#main [data-s]").forEach(el => el.onclick = e => { e.preventDefault(); openStay(Number(el.dataset.s)); });
  document.querySelectorAll(".pc").forEach(c => {
    const pre = { room_id: Number(c.dataset.room), arrival: c.dataset.day };
    c.onclick = () => bookingForm(null, pre);
    c.oncontextmenu = e => { e.preventDefault(); menuXY(e.clientX, e.clientY, [{ head: fmtDate(c.dataset.day) }, [T("new_booking_here"), () => bookingForm(null, pre)]]); }; });
  // a booking bar: the booking's main actions straight from the board
  document.querySelectorAll(".pb[data-s]").forEach(el => el.oncontextmenu = async e => {
    e.preventDefault(); const x = r.stays.find(y => y.id === Number(el.dataset.s)); if (!x) return;
    const full = async () => (await api(`/api/stays/${x.id}`)).stay;
    menuXY(e.clientX, e.clientY, [{ head: (x.guest || x.code) }, [T("open"), () => openStay(x.id)],
      x.status === "booked" ? [T("checkin"), async () => { await openStay(x.id); checkinFlow(await full()); }] : null,
      x.status === "in" ? [T("checkout"), async () => { await openStay(x.id); checkoutFlow(await full()); }] : null,
      ["booked", "in"].includes(x.status) ? [T("edit"), async () => bookingForm(await full())] : null,
      x.status === "in" ? [T("room_move"), async () => { await openStay(x.id); roomMove(await full()); }] : null,
      "-", [T("print_folio"), () => printUrl(`/print/folio/${x.id}`)]]); });
}

// ------------------------------------------------------------------ SIBA
async function viewSiba() {
  const r = await api("/api/siba").catch(fail); if (!r) return;
  const ws = !!(ST.s.siba_unit && ST.s.siba_key_set);
  $("main").innerHTML = `<div class="pagehead"><h1>SIBA</h1><div class="row">${ws ? `<button id="sb_ws" class="primary">${T("send_ws")}</button>` : `<button id="sb_xml" class="primary">${T("download_xml")}</button>`}
      <button class="more" id="sb_more" data-menubtn>${T("more")}</button></div></div><p class="muted">${T("siba_help")} ${T("siba_select_help")}</p>
    <table><tr><th><input type="checkbox" id="sb_all"></th><th>${T("guest")}</th><th>${T("nationality")}</th><th>Estadia</th><th>${T("deadline")}</th><th>${T("status")}</th></tr>
    ${r.items.map(x => `<tr class="${x.status === "expected" ? "faintrow" : ""}"><td>${["pending", "error"].includes(x.status) ? `<input type="checkbox" class="sb" value="${x.id}">` : ""}</td><td>${esc(x.first_name || "")} ${esc(x.last_name || "")}
      ${x.missing.length ? `<div class="warnc" style="font-size:12px">${x.missing.map(T).join(", ")}</div>` : ""}</td><td>${esc(countryName(x.nationality))}</td>
      <td><a href="#" data-s="${x.stay_id}">${esc(x.code)}</a> ${fmtDate(x.arrival)}</td>
      <td class="${x.status === "pending" && x.deadline <= r.today ? "red" : ""}">${fmtDate(x.deadline)}</td><td>${T(x.status)} ${x.file_number ? "#" + x.file_number : ""}
        ${x.status === "error" && x.response ? `<div class="red" style="font-size:12px">${esc((JSON.parse(x.response) || {}).message || "")}</div>` : ""}</td></tr>`).join("") || `<tr><td colspan="6" class="empty">—</td></tr>`}</table>`;
  document.querySelectorAll("[data-s]").forEach(a => a.onclick = e => { e.preventDefault(); openStay(Number(a.dataset.s), "guests"); });
  $("sb_all").onchange = e => document.querySelectorAll(".sb").forEach(c => c.checked = e.target.checked);
  const ids = () => [...document.querySelectorAll(".sb")].filter(c => c.checked).map(c => Number(c.value));
  const xml = async () => {
    try { const blob = await api("/api/siba/file", { body: { ids: ids() } }); await getFile(null, "SIBA.xml", blob); viewSiba(); }
    catch (e) { if (e.data && e.data.items) toast(TE("siba_data_missing") + " (" + e.data.items.length + ")", true); else fail(e); } };
  if ($("sb_xml")) $("sb_xml").onclick = xml;
  if ($("sb_ws")) $("sb_ws").onclick = async () => { try { const r = await api("/api/siba/send", { body: { ids: ids() } }); toast(r.ok ? "✓ SIBA" : "SIBA: " + (r.message || r.code), !r.ok); viewSiba(); } catch (e) { fail(e); } };
  const mark = async () => { if (!ids().length) return toast(TE("nothing_selected"), true); if (!confirm(T("mark_sent") + "?")) return; try { await api("/api/siba/mark", { body: { ids: ids() } }); viewSiba(); } catch (e) { fail(e); } };
  $("sb_more").onclick = () => menuAt($("sb_more"), [ws ? [T("download_xml"), xml] : null, [T("mark_sent") + "…", mark], "-", [T("siba_portal"), () => window.open("https://siba.ssi.gov.pt", "_blank")]]);
}

// ------------------------------------------------------------------ price list
// ------------------------------------------------------------------ doors: every code on every door
let DOOR_TAB = "codes";
async function viewDoors() {
  const d = await api("/api/doors").catch(fail); if (!d) return;
  const dt = v => esc((v || "").replace("T", " ").slice(0, 16));
  const kindPill = k => `<span class="pill ${k === "master" ? "red" : k === "guest" ? "" : "ok"}">${T("code_" + k)}</span>`;
  const groups = []; const seen = {};
  d.keys.forEach(k => { const id = k.grp || "k" + k.id; if (!seen[id]) { seen[id] = { ...k, rooms: [], ids: [] }; groups.push(seen[id]); }
    seen[id].rooms.push(k.room); seen[id].ids.push(k.id); if (k.status === "failed") seen[id].status = "failed"; });
  $("main").innerHTML = `<div class="pagehead"><h1>${T("doors")}</h1><button class="primary" id="dc_new">${T("new_code")}</button></div>
    <div class="tabs" style="margin-top:10px">${["codes", "locks", "history"].map(t => `<button data-dt="${t}" class="${DOOR_TAB === t ? "on" : ""}">${T("doors_" + t)}</button>`).join("")}</div>
    <div id="db"></div>`;
  document.querySelectorAll("[data-dt]").forEach(b => b.onclick = () => { DOOR_TAB = b.dataset.dt; viewDoors(); });
  $("dc_new").onclick = () => codeForm(d);
  if (DOOR_TAB === "codes") {
    $("db").innerHTML = groups.length ? `<table><tr><th>${T("type")}</th><th>${T("name")}</th><th>${T("doors")}</th><th>${T("code")}</th><th>${T("valid_from")}</th><th>${T("valid_to")}</th><th>${T("status")}</th><th></th></tr>
      ${groups.map(x => `<tr><td>${kindPill(x.kind)}</td><td class="w">${x.kind === "guest" ? `${esc((x.label || "").replace(x.stay_code || "", "").trim())} <a href="#" data-s="${x.stay_id}">${esc(x.stay_code || "")}</a>` : esc(x.label || "")}</td>
        <td class="w">${x.rooms.length > 6 ? x.rooms.length + " " + T("doors").toLowerCase() : x.rooms.map(esc).join(", ")}</td><td class="code" style="font-size:18px">${esc(x.code || "")}</td>
        <td>${dt(x.valid_from)}</td><td>${x.valid_to && x.valid_to.startsWith("2099") ? T("no_end") : dt(x.valid_to)}</td>
        <td><span class="pill ${x.status === "failed" ? "red" : "ok"}">${T(x.status === "failed" ? "code_failed" : "code_active")}</span></td>
        <td>${x.kind !== "guest" && (x.kind !== "master" || can("admin")) ? `<button class="small ghost" data-rv="${x.grp || ""}" data-rk="${x.ids[0]}">${T("revoke")}</button>` : ""}</td></tr>`).join("")}</table>`
      : `<div class="empty">${T("no_codes")}</div>`;
    document.querySelectorAll("[data-s]").forEach(a => a.onclick = e => { e.preventDefault(); openStay(Number(a.dataset.s), "keys"); });
    document.querySelectorAll("[data-rv]").forEach(b => b.onclick = async () => {
      if (!confirm(T("revoke") + "?")) return;
      try { const r = await api("/api/doors/revoke", { body: b.dataset.rv ? { grp: b.dataset.rv } : { key_id: Number(b.dataset.rk) } });
        const errs = r.results.filter(x => x.error); if (errs.length) toast(T("revoke_by_hand"), true); viewDoors(); } catch (e) { fail(e); } });
  } else if (DOOR_TAB === "locks") {
    $("db").innerHTML = `<div class="row between"><p class="muted" style="margin:0">${T("locks_help")}</p><button id="dc_chk">${T("check_locks")}</button></div><table style="margin-top:8px"><tr><th>${T("room")}</th><th>${T("lock_system")}</th><th>ID</th><th>${T("battery")}</th><th>${T("connection")}</th><th>${T("checked")}</th><th>${T("codes")}</th></tr>
      ${d.rooms.map(r => { const st = r.state || {}; return `<tr><td><b>${esc(r.number)}</b></td><td>${esc(d.providers[r.provider] || r.provider)}${r.lock_provider ? "" : ` <span class="faint">(${T("hotel_default")})</span>`}</td>
        <td class="muted">${esc(r.lock_ref || "—")}</td>
        <td>${st.battery == null ? "—" : `<span class="pill ${r.low_battery ? "red" : "ok"}">${Math.round(st.battery)}%</span>`}</td>
        <td>${st.error ? `<span class="red">${esc(TE(st.error.split(":")[0]))}</span>` : st.online === true ? `<span class="pill ok">${T("online")}</span>` : st.online === false ? `<span class="pill red">${T("lock_offline")}</span>` : "—"}</td>
        <td class="muted">${dt(r.lock_checked) || "—"}</td><td>${r.codes}</td></tr>`; }).join("")}</table>`;
    $("dc_chk").onclick = async () => { $("dc_chk").disabled = true; try { await api("/api/doors/check", { body: {} }); toast("✓"); viewDoors(); } catch (e) { fail(e); if ($("dc_chk")) $("dc_chk").disabled = false; } };
  } else {
    $("db").innerHTML = `<table><tr><th>${T("date")}</th><th>${T("room")}</th><th>${T("type")}</th><th>${T("name")}</th><th>${T("code")}</th><th>${T("valid_to")}</th><th>${T("status")}</th><th>${T("by")}</th></tr>
      ${d.history.map(k => `<tr><td>${dt(k.created)}</td><td>${esc(k.room || "")}</td><td>${kindPill(k.kind)}</td><td class="w">${esc(k.label || k.stay_code || "")}</td>
        <td class="code">${esc(k.code || "")}</td><td>${k.valid_to && k.valid_to.startsWith("2099") ? T("no_end") : dt(k.valid_to)}</td>
        <td>${T("code_" + k.status)}${k.revoked ? " " + dt(k.revoked) : ""}${k.error ? ` <span class="red">${esc(k.error.slice(0, 60))}</span>` : ""}</td><td class="muted">${esc(k.by_user || "")}</td></tr>`).join("")}</table>`;
  }
}

function codeForm(d) {
  const now = new Date(); const pad2 = n => String(n).padStart(2, "0");
  const local = x => `${x.getFullYear()}-${pad2(x.getMonth() + 1)}-${pad2(x.getDate())}T${pad2(x.getHours())}:${pad2(x.getMinutes())}`;
  const kinds = ["staff", "cleaning"].concat(can("admin") ? ["master"] : []);
  const bg = modal(`<div class="row between"><h2>${T("new_code")}</h2><button class="ghost" data-close>✕</button></div>
    <div class="grid g2"><div><label>${T("type")}</label><select id="cf_k">${kinds.map(k => `<option value="${k}">${T("code_" + k)}</option>`).join("")}</select></div>
      <div><label>${T("staff_member")}</label><select id="cf_u"><option value="">—</option>${d.users.map(u => `<option value="${u.id}">${esc(u.name)}</option>`).join("")}</select></div>
      <div><label>${T("name")}</label><input id="cf_l" placeholder="${T("code_label_ph")}"></div>
      <div><label>${T("code")}</label><input id="cf_c" inputmode="numeric" placeholder="${T("automatic")}"></div>
      <div id="cf_from"><label>${T("valid_from")}</label><input type="datetime-local" id="cf_vf" value="${local(now)}"></div>
      <div id="cf_to"><label>${T("valid_to")}</label><input type="datetime-local" id="cf_vt"><div class="muted" style="font-size:.8rem">${T("empty_no_end")}</div></div></div>
    <div id="cf_rooms"><label>${T("doors")}</label><label class="inline"><input type="checkbox" id="cf_all"> ${T("all_doors")}</label>
      <div class="pickgrid">${d.rooms.map(r => `<label class="inline"><input type="checkbox" class="cf_r" value="${r.id}"> ${esc(r.number)}</label>`).join("")}</div></div>
    <p class="muted" id="cf_help">${T("code_help_staff")}</p>
    <div class="row end" style="margin-top:12px"><button data-close class="ghost">${T("cancel")}</button><button class="primary" id="cf_go">${T("save")}</button></div>`, true);
  const sync = () => { const k = $("cf_k").value; $("cf_rooms").classList.toggle("hide", k === "master"); $("cf_to").classList.toggle("hide", k === "master");
    $("cf_help").textContent = T("code_help_" + k);
    if (k === "cleaning" && !$("cf_vt").value) { const e = new Date(now); e.setHours(18, 0, 0, 0); $("cf_vt").value = local(e); } };
  $("cf_k").onchange = sync; sync();
  $("cf_u").onchange = () => { if (!$("cf_l").value) $("cf_l").value = $("cf_u").selectedOptions[0].textContent; };
  $("cf_all").onchange = e => bg.querySelectorAll(".cf_r").forEach(x => x.checked = e.target.checked);
  $("cf_go").onclick = async () => {
    const rooms = [...bg.querySelectorAll(".cf_r")].filter(x => x.checked).map(x => Number(x.value));
    try {
      const r = await api("/api/doors/access", { body: { kind: $("cf_k").value, label: $("cf_l").value, user_id: $("cf_u").value || null, code: $("cf_c").value,
        rooms, all_rooms: $("cf_all").checked, valid_from: $("cf_vf").value, valid_to: $("cf_vt").value } });
      bg.remove();
      const failed = r.keys.filter(k => k.status === "failed");
      modal(`<h2>${T("new_code")}</h2><div class="code" style="font-size:54px">${esc(r.code)}</div>
        ${new Set(r.keys.map(k => k.code)).size > 1 ? `<p>${r.keys.map(k => `${esc((d.rooms.find(x => x.id === k.room_id) || {}).number || "")}: ${esc(k.code)}`).join(" · ")}</p>` : ""}
        <p>${failed.length ? `<span class="red">${T("code_failed_rooms")}: ${failed.length}</span>` : T("code_sent")}</p>
        <div class="row end"><button class="primary" data-close>OK</button></div>`);
      viewDoors();
    } catch (e) { fail(e); }
  };
}

async function viewCatalog() {
  const r = await api("/api/catalog").catch(fail); if (!r) return;
  ST.catalog = r.items;
  $("main").innerHTML = `<div class="pagehead"><h1>${T("catalog")}</h1><div class="row">
      ${can("admin") ? `<button class="primary" id="ct_new">${T("add")}</button><input type="file" id="ct_imp" accept=".xlsx" class="hide">` : ""}<button class="more" id="ct_more" data-menubtn>${T("more")}</button></div></div>
    <div class="filterbar"><input id="ct_q" placeholder="${T("search")}" style="max-width:320px"><label class="inline" style="margin:0"><input type="checkbox" id="ct_off"> ${T("show_inactive")}</label></div>
    ${r.categories.map(cat => `<div class="catblock"><h3>${T(cat)}</h3><table><tr><th>${T("item")}</th><th>EN</th><th class="n">${T("price")}</th><th class="n">${T("vat")}</th><th></th></tr>
      ${r.items.filter(i => i.category === cat).map(i => `<tr class="click ${i.active ? "" : "void"}" data-i="${i.id}"><td class="w">${esc(i.name_pt)}</td><td class="muted w">${esc(i.name_en)}</td>
        <td class="n">${eur(i.price_cents)}</td><td class="n">${i.vat_rate}%</td><td class="n">${i.guest_visible ? "" : `<span class="pill">${T("internal")}</span>`}${i.active ? "" : ` <span class="pill">${T("inactive")}</span>`}</td></tr>`).join("")}</table></div>`).join("")}`;
  const exportX = () => getFile("/api/catalog/export", "HotelDesk_catalogo.xlsx").catch(fail);
  $("ct_more").onclick = () => menuAt($("ct_more"), [[T("excel_export"), exportX], can("admin") ? [T("excel_import") + "…", () => $("ct_imp").click()] : null]);
  // type to narrow the list; inactive items only when asked
  const filt = () => { const q = $("ct_q").value.trim().toLowerCase(), off = $("ct_off").checked;
    document.querySelectorAll("#main tr[data-i]").forEach(tr => { const i = r.items.find(x => x.id === Number(tr.dataset.i));
      tr.classList.toggle("hide", (!off && !i.active) || (q && ![i.name_pt, i.name_en, i.name_fr, i.name_es, i.code].join(" ").toLowerCase().includes(q))); });
    document.querySelectorAll("#main .catblock").forEach(b => b.classList.toggle("hide", !b.querySelector("tr[data-i]:not(.hide)"))); };
  $("ct_q").oninput = filt; $("ct_off").onchange = filt; filt();
  if (can("admin")) {
    $("ct_new").onclick = () => itemForm({});
    document.querySelectorAll("[data-i]").forEach(tr => tr.onclick = () => itemForm(r.items.find(i => i.id === Number(tr.dataset.i))));
    $("ct_imp").onchange = async e => { const fd = new FormData(); fd.append("file", e.target.files[0]);
      try { const x = await api("/api/catalog/import", { form: fd }); toast(`+${x.added} ~${x.changed} (${x.skipped})`); viewCatalog(); } catch (err) { fail(err); } };
  }
}
function itemForm(i) {
  const bg = modal(`<h2>${i.id ? T("edit") : T("add")}</h2><div class="grid g2">
    <div><label>${T("category")}</label><select id="it_c">${["minibar", "amenity", "service", "food", "damage", "fee"].map(c => `<option value="${c}" ${i.category === c ? "selected" : ""}>${T(c)}</option>`).join("")}</select></div>
    <div><label>Código</label><input id="it_code" value="${esc(i.code || "")}"></div>
    ${["pt", "en", "fr", "es"].map(l => `<div><label>Nome ${l.toUpperCase()}</label><input id="it_${l}" value="${esc(i["name_" + l] || "")}"></div>`).join("")}
    <div><label>${T("price")} (€)</label><input id="it_p" value="${i.id ? (i.price_cents / 100).toFixed(2).replace(".", ",") : ""}"></div>
    <div><label>${T("vat")} %</label><select id="it_v">${[23, 13, 6, 0, 22, 16, 12, 5, 4].map(v => `<option ${Number(i.vat_rate ?? 23) === v ? "selected" : ""}>${v}</option>`).join("")}</select></div></div>
    <label class="inline"><input type="checkbox" id="it_gv" ${i.guest_visible !== 0 ? "checked" : ""}> Visível para o hóspede (quiosque)</label>
    <label class="inline"><input type="checkbox" id="it_a" ${i.active !== 0 ? "checked" : ""}> Ativo</label>
    <p class="muted" style="font-size:12px">IVA: continente 23/13/6 · Madeira 22/12/5 · Açores 16/9/4. Confirme a taxa de cada artigo com o contabilista.</p>
    <div class="row end"><button data-close class="ghost">${T("cancel")}</button><button class="primary" id="it_go">${T("save")}</button></div>`);
  $("it_go").onclick = async () => { try { await api("/api/catalog", { body: { id: i.id, category: $("it_c").value, code: $("it_code").value, name_pt: $("it_pt").value,
    name_en: $("it_en").value, name_fr: $("it_fr").value, name_es: $("it_es").value, price: $("it_p").value, vat_rate: $("it_v").value,
    guest_visible: $("it_gv").checked, active: $("it_a").checked } }); bg.remove(); viewCatalog(); } catch (e) { fail(e); } };
}

// ------------------------------------------------------------------ reports
function bars(rows, label, value, fmt, max) {
  max = max || Math.max(1, ...rows.map(r => r[value] || 0));
  return `<div class="bars">${rows.map(r => `<div class="bar-row"><span class="bar-l">${esc(label(r))}</span>
    <span class="bar-t"><span class="bar-f" style="width:${Math.max(1, 100 * (r[value] || 0) / max)}%"></span></span><span class="bar-v">${esc(fmt(r[value] || 0))}</span></div>`).join("") || `<div class="empty">—</div>`}</div>`;
}
function columns(rows, value, max, label) {
  return `<div class="cols">${rows.map(r => `<div class="col" title="${esc(label(r))}: ${r[value]}%"><span style="height:${Math.max(1, 100 * (r[value] || 0) / (max || 100))}%"></span></div>`).join("")}</div>
    <div class="row between faint" style="font-size:.75rem"><span>${fmtDate(rows[0] && rows[0].day)}</span><span>${fmtDate(rows[rows.length - 1] && rows[rows.length - 1].day)}</span></div>`;
}
let REP_TAB = "overview";
async function viewReports() {
  const first = new Date(); first.setDate(1);
  const iso = d => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  $("main").innerHTML = `<div class="pagehead"><h1>${T("reports")}</h1><div class="row">
      <select id="rp_p" style="width:auto">${[["month", T("this_month")], ["last", T("last_month")], ["year", T("this_year")], ["custom", T("custom")]].map(o => `<option value="${o[0]}">${o[1]}</option>`).join("")}</select>
      <span id="rp_dates" class="row hide" style="flex-wrap:nowrap"><input type="date" id="rp_f" value="${iso(first)}" style="width:auto"><input type="date" id="rp_t" value="${iso(new Date())}" style="width:auto"></span>
      <button id="rp_x">Excel ↓</button></div></div><div class="sidegrid" id="rp_grid"><div id="rp_nav"></div><div id="rp"></div></div>`;
  const setP = () => { const p = $("rp_p").value, n = new Date(); let f, t = new Date();
    $("rp_dates").classList.toggle("hide", p !== "custom");
    if (p === "month") f = new Date(n.getFullYear(), n.getMonth(), 1);
    else if (p === "last") { f = new Date(n.getFullYear(), n.getMonth() - 1, 1); t = new Date(n.getFullYear(), n.getMonth(), 0); }
    else if (p === "year") f = new Date(n.getFullYear(), 0, 1); else return;
    $("rp_f").value = iso(f); $("rp_t").value = iso(t); load(); };
  const kpi = (k, v, help) => `<div class="card"><div class="muted">${T(k)}</div><div class="stat">${v}</div><div class="faint" style="font-size:.75rem">${T(help)}</div></div>`;
  const card = (title, body, extra) => `<div class="card"${extra || ""}><h3 style="margin-top:0">${title}</h3>${body}</div>`;
  let R = null;
  const draw = () => {
    const r = R; if (!r) return;
    const sec = {
      overview: `<div class="grid g4">
        ${kpi("occupancy", r.occupancy + "%", "h_occupancy")}${kpi("adr", eur(r.adr), "h_adr")}${kpi("revpar", eur(r.revpar), "h_revpar")}${kpi("total_revenue", eur(r.total_revenue), "h_total")}
        ${kpi("nights_sold", r.nights_sold, "h_nights")}${kpi("stays_n", r.stays, "h_stays")}${kpi("avg_length", r.avg_length, "h_length")}${kpi("avg_lead", r.avg_lead_days + " " + T("days"), "h_lead")}</div>
        <div style="margin-top:12px">${card(T("occupancy_per_day"), columns(r.occupancy_days, "pct", 100, x => fmtDate(x.day)))}</div>`,
      revenue: `<div class="grid g2">${card(T("revenue_by_kind"), bars(r.by_kind, x => T("k_" + x.kind), "total", eur))}
        ${card(T("payments_by_method"), bars(r.pay_by_method, x => T("m_" + x.method) === "m_" + x.method ? x.method : T("m_" + x.method), "total", eur))}
        ${card(T("by_room"), bars(r.by_room, x => x.room, "rev", eur))}
        ${card(T("top_minibar"), bars(r.minibar, x => x.description, "qty", v => v))}</div>`,
      guests: `<div class="grid g2">${card(T("sources"), bars(r.sources.map(x => ({ k: x[0], v: x[1] })), x => T("src_" + x.k), "v", v => v) +
          `<div class="row between" style="margin-top:10px"><span class="muted">${T("commission")}</span><b>${eur(r.commission)}</b></div>
           <div class="row between"><span class="muted">${T("net_room_revenue")}</span><b>${eur(r.net_room_revenue)}</b></div>`)}
        ${card(T("nationality"), bars(r.nationalities.slice(0, 12), x => countryName(x.nationality) || "?", "n", v => v))}</div>`,
      money: `<div class="grid g2">${card(T("owed"), r.owed.length ? `<table>${r.owed.map(o => `<tr class="click" data-s="${o.id}"><td>${esc(o.code)}</td><td>${fmtDate(o.departure)}</td><td class="n red">${eur(o.due)}</td></tr>`).join("")}</table>` : `<div class="empty">✓</div>`)}
        ${card(T("cash_days"), `<p class="faint" style="font-size:.8rem">${T("h_cash")}</p><table><tr><th>${T("date")}</th><th>${T("method")}</th><th class="n">Total</th></tr>${r.cash_days.map(c => `<tr><td>${fmtDate(c.day)}</td><td>${esc(T("m_" + c.method))}</td><td class="n">${eur(c.total)}</td></tr>`).join("") || `<tr><td colspan="3" class="empty">—</td></tr>`}</table>`)}</div>`,
      duties: card(T("duties"), `<table>
          <tr><td>${T("tourist_tax")}</td><td class="n">${eur(r.tourist_tax)}</td></tr>
          <tr><td>${T("siba_sent")}</td><td class="n">${r.siba_total}</td></tr>
          <tr><td>${T("siba_late")}</td><td class="n ${r.siba_late ? "red" : ""}">${r.siba_late}</td></tr>
          <tr><td>${T("cancelled_n")}</td><td class="n">${r.cancelled}</td></tr><tr><td>${T("no_show")}</td><td class="n">${r.noshow}</td></tr></table>`),
      damage: card(T("damage"), `<table>${r.damages.map(k => `<tr class="${k.voided ? "void" : ""}"><td>${fmtDate(k.day)}</td><td>${esc(k.code)}</td><td class="w">${esc(k.description)}</td><td class="n">${eur(Math.round(k.qty * k.unit_cents))}</td></tr>`).join("") || `<tr><td class="empty">—</td></tr>`}</table>`),
      deleted: card(T("rep_deleted"), ((r.deleted || []).length ? `<table><tr><th>${T("date")}</th><th></th><th>${T("deleted_by")}</th><th>${T("approved_by")}</th><th>${T("reason")}</th><th class="n">${T("payments")}</th></tr>
        ${r.deleted.map(x => `<tr class="click" data-s="${x.id}"><td>${esc((x.deleted_at || "").replace("T", " ").slice(0, 16))}</td><td>${esc(x.code)}</td><td>${esc(x.deleted_by || "")}</td><td>${esc(x.deleted_approved_by || "")}</td>
        <td class="w">${esc(T("delr_" + (x.deleted_reason || "").split(":")[0]))} ${esc((x.deleted_reason || "").split(":").slice(1).join(":"))}</td><td class="n ${x.paid ? "red" : ""}">${x.paid ? eur(x.paid) : ""}</td></tr>`).join("")}</table>` : `<div class="empty">—</div>`) +
        ((r.purged || []).length ? `<h3>${T("rep_purged")}</h3><table>${r.purged.map(x => `<tr><td>${esc((x.ts || "").replace("T", " ").slice(0, 16))}</td><td>${esc(x.who)}</td><td class="w muted">${esc(x.detail)}</td></tr>`).join("")}</table>` : ""))};
    const nd = (r.deleted || []).length, no = r.owed.length;
    $("rp_nav").innerHTML = sideNav([["", [["overview", T("rep_overview")], ["revenue", T("rep_revenue")], ["guests", T("rep_guests")], ["money", T("rep_money"), no],
      ["duties", T("duties")], ["damage", T("damage"), r.damages.length], ["deleted", T("rep_deleted"), nd]]]], REP_TAB);
    wireSideNav(k => { REP_TAB = k; draw(); });
    $("rp").innerHTML = sec[REP_TAB] || sec.overview;
    document.querySelectorAll("#rp [data-s]").forEach(tr => tr.onclick = () => openStay(Number(tr.dataset.s), REP_TAB === "deleted" ? "guests" : "payments"));
  };
  const load = async () => {
    const r = await api(`/api/reports?from=${$("rp_f").value}&to=${$("rp_t").value}`).catch(fail); if (!r || !$("rp")) return;
    R = r; draw();
  };
  $("rp_p").onchange = setP;
  $("rp_f").onchange = $("rp_t").onchange = () => { if ($("rp_f").value && $("rp_t").value && $("rp_f").value <= $("rp_t").value) load(); };
  $("rp_x").onclick = () => getFile(`/api/reports/excel?from=${$("rp_f").value}&to=${$("rp_t").value}`, `HotelDesk_relatorio_${$("rp_f").value}_${$("rp_t").value}.xlsx`).catch(fail);
  load();
}

// ------------------------------------------------------------------ settings
let SET_TAB = "hotel";
// Settings: a left menu in four groups, one section at a time (Production Studio layout)
const SET_GROUPS = [
  ["g_hotel", ["hotel", "taxes", "terms", "rooms"]],
  ["g_people", ["users", "devices", "kiosk"]],
  ["g_links", ["payments_set", "locks", "reception", "email", "platforms", "siba"]],
  ["g_system", ["hardware", "data", "audit", "program"]]];
async function viewSettings() {
  if (!SET_GROUPS.some(g => g[1].includes(SET_TAB))) SET_TAB = "hotel";
  $("main").innerHTML = `<h1>${T("settings")}</h1><div class="sidegrid">${sideNav(SET_GROUPS.map(([g, l]) => [T(g), l.map(k => [k, T("set_" + k)])]), SET_TAB)}
    <div><h2 id="set_title">${T("set_" + SET_TAB)}</h2><div id="sb"></div></div></div>`;
  wireSideNav(k => { SET_TAB = k; viewSettings(); });
  const s = (await api("/api/settings").catch(fail) || {}).settings; if (!s) return; ST.s = s;
  ({ hotel: setHotel, taxes: setTaxes, terms: setTerms, rooms: setRooms, users: setUsers, devices: setDevices, kiosk: setKiosk, locks: setLocks,
     payments_set: setPayments, reception: setReception, email: setEmail, platforms: setPlatforms, siba: setSiba,
     data: setData, hardware: setHardware, audit: setAudit, program: setProgram }[SET_TAB])(s);
}
function fields(s, list) {
  return `<div class="grid g2">${list.map(([k, label, type, opts]) => {
    if (type === "check") return `<label class="inline" style="grid-column:1/-1"><input type="checkbox" data-k="${k}" ${s[k] ? "checked" : ""}> ${esc(label)}</label>`;
    if (type === "select") return `<div><label>${esc(label)}</label><select data-k="${k}">${opts.map(o => `<option value="${o[0]}" ${String(s[k]) === String(o[0]) ? "selected" : ""}>${esc(o[1])}</option>`).join("")}</select></div>`;
    if (type === "area") return `<div style="grid-column:1/-1"><label>${esc(label)}</label><textarea data-k="${k}" rows="5">${esc(s[k] || "")}</textarea></div>`;
    if (type === "money") return `<div><label>${esc(label)}</label><input data-k="${k}" data-money value="${((s[k] || 0) / 100).toFixed(2).replace(".", ",")}"></div>`;
    if (type === "secret") return `<div><label>${esc(label)} ${s[k + "_set"] ? "✓" : ""}</label><input data-k="${k}" type="password" placeholder="${s[k + "_set"] ? "(guardado / saved)" : ""}"></div>`;
    return `<div><label>${esc(label)}</label><input data-k="${k}" type="${type || "text"}" value="${esc(s[k] ?? "")}"></div>`; }).join("")}</div>
    <div class="row end" style="margin-top:12px"><button class="primary" id="set_save">${T("save")}</button></div>`;
}
function wireSave() {
  $("set_save").onclick = async () => {
    const body = {};
    document.querySelectorAll("#sb [data-k]").forEach(el => { body[el.dataset.k] = el.type === "checkbox" ? el.checked : el.value; });
    try { const r = await api("/api/settings", { body }); ST.s = r.settings; toast("✓"); } catch (e) { fail(e); }
  };
}
function setHotel(s) {
  $("sb").innerHTML = fields(s, [["hotel_name", T("hotel")], ["hotel_short", "Abreviatura (SIBA)"], ["hotel_nif", "NIF"], ["rnet_rnal", "RNET / RNAL"],
    ["hotel_address", "Morada"], ["hotel_postcode", "Código postal"], ["hotel_locality", "Localidade"], ["hotel_phone", T("phone")],
    ["hotel_email", T("email")], ["hotel_contact", "Pessoa de contacto"], ["lang", "Idioma", "select", [["pt", "Português"], ["en", "English"]]],
    ["checkin_time", "Hora de check-in", "time"], ["checkout_time", "Hora de check-out", "time"], ["staff_lock_minutes", "Bloquear o ecrã após (min)", "number"]]);
  $("sb").insertAdjacentHTML("afterbegin", `<div class="card" style="margin-bottom:12px"><h3 style="margin-top:0">${T("logo")}</h3>
    <div class="row"><div class="logobox">${s.logo_set ? `<img src="/api/logo?v=${encodeURIComponent(s.logo_set)}" alt="">` : `<span class="faint">${T("no_logo")}</span>`}</div>
    <label class="btn">${T("choose_logo")}<input type="file" id="lg_f" accept="image/png,image/jpeg,image/svg+xml,image/webp" class="hide"></label>
    ${s.logo_set ? `<button class="ghost" id="lg_rm">${T("remove")}</button>` : ""}</div><p class="muted" style="font-size:.85rem">${T("logo_help")}</p></div>`);
  $("lg_f").onchange = async e => { const fd = new FormData(); fd.append("file", e.target.files[0]);
    try { await api("/api/logo", { form: fd }); toast("✓"); viewSettings(); } catch (err) { fail(err); } };
  if ($("lg_rm")) $("lg_rm").onclick = async () => { await api("/api/logo", { method: "DELETE" }).catch(fail); await api("/api/settings", { body: { logo_set: "" } }).catch(() => {}); viewSettings(); };
  wireSave();
}
async function setTaxes(s) {
  $("sb").innerHTML = fields(s, [["room_vat", "IVA do alojamento %", "number"], ["tourist_tax_on", "Taxa turística", "check"], ["tourist_tax_cents", "Taxa por pessoa/noite", "money"],
    ["tourist_tax_max_nights", "Máximo de noites", "number"], ["tourist_tax_min_age", "Isento abaixo de (idade)", "number"]]) + `<p class="muted">${T("taxes_help")}</p>`;
  wireSave();
}
function setTerms(s) {
  $("sb").innerHTML = `<p class="muted">${T("terms_help")}</p>` + fields(s, [["terms_text_pt", "Condições do hotel (PT)", "area"], ["terms_text_en", "Hotel terms (EN)", "area"]]);
  wireSave();
}
function setKiosk(s) {
  $("sb").innerHTML = `<p class="muted">${T("kiosk_set_help")}</p>` + fields(s, [["kiosk_guarantee_required", "Exigir garantia de cartão ou pagamento antes do check-in", "check"],
    ["kiosk_idle_seconds", "Voltar ao início após (s)", "number"], ["kiosk_pay_qr", T("kiosk_pay_qr"), "check"], ["kiosk_pay_reader", T("kiosk_pay_reader"), "check"],
    ["stripe_kiosk_reader", T("stripe_reader_kiosk")]]) + `<p class="muted">${T("kiosk_pay_help")}</p>`;
  wireSave();
}
async function setRooms() {
  const r = await api("/api/rooms"); ST.rooms = r.rooms; ST.types = r.types;
  $("sb").innerHTML = `<h3>${T("room_types")}</h3><table>${r.types.map(t => `<tr class="click" data-t="${t.id}"><td>${esc(t.name)}</td><td>${t.capacity}</td><td class="n">${eur(t.rate_cents)}</td></tr>`).join("")}</table>
    <button id="rt_new">${T("add")}</button>
    <h3>${T("rooms")}</h3><table><tr><th>N.º</th><th>Tipo</th><th>Piso</th><th>Fechadura (ID)</th><th></th></tr>${r.rooms.map(x => `<tr class="click" data-r="${x.id}"><td><b>${esc(x.number)}</b></td><td>${esc(x.type_name || "")}</td>
      <td>${esc(x.floor || "")}</td><td>${esc(x.lock_ref || "")}</td><td>${x.out_of_order ? `<span class="pill red">${T("out_of_order")}</span>` : ""}</td></tr>`).join("")}</table>
    <div class="row"><button id="rm_new">${T("add")}</button><button id="rm_bulk" class="ghost">${T("bulk_rooms")}</button></div>`;
  $("rt_new").onclick = () => typeForm({});
  document.querySelectorAll("[data-t]").forEach(tr => tr.onclick = () => typeForm(r.types.find(t => t.id === Number(tr.dataset.t))));
  $("rm_new").onclick = () => roomForm({});
  document.querySelectorAll("tr[data-r]").forEach(tr => tr.onclick = () => roomForm(r.rooms.find(x => x.id === Number(tr.dataset.r))));
  $("rm_bulk").onclick = async () => {
    const v = prompt("Números (ex.: 101-110, 201-205)"); if (!v) return;
    const t = r.types[0] ? r.types[0].id : null; let n = 0;
    for (const part of v.split(",")) { const [a, b] = part.trim().split("-").map(Number); for (let i = a; i <= (b || a); i++) {
      try { await api("/api/rooms", { body: { number: String(i), type_id: t, floor: String(i).slice(0, -2) } }); n++; } catch (e) {} } }
    toast(`+${n}`); setRooms();
  };
}
function itemsEditor(current) {
  const q = {}; (current || []).forEach(x => q[x.catalog_id] = x.qty);
  return `<h3>${T("standard_items")}</h3><table>${ST.catalog.filter(i => i.active && ["minibar", "amenity"].includes(i.category)).map(i => `<tr><td>${T(i.category)}</td><td>${esc(nm(i))}</td>
    <td><input type="number" min="0" class="iq" data-c="${i.id}" value="${q[i.id] || ""}" style="width:80px"></td></tr>`).join("")}</table>`;
}
const readItems = bg => [...bg.querySelectorAll(".iq")].filter(x => Number(x.value) > 0).map(x => ({ catalog_id: Number(x.dataset.c), qty: Number(x.value) }));
async function typeForm(t) {
  const items = t.id ? (await api(`/api/room_types/${t.id}/items`)).items : [];
  const bg = modal(`<h2>${T("room_types")}</h2><div class="grid g3"><div><label>Nome</label><input id="tf_n" value="${esc(t.name || "")}"></div>
    <div><label>Capacidade</label><input id="tf_c" type="number" value="${t.capacity || 2}"></div><div><label>${T("rate")}</label><input id="tf_r" value="${t.id ? (t.rate_cents / 100).toFixed(2).replace(".", ",") : ""}"></div></div>
    ${itemsEditor(items)}<div class="row end"><button data-close class="ghost">${T("cancel")}</button><button class="primary" id="tf_go">${T("save")}</button></div>`, true);
  $("tf_go").onclick = async () => { try { await api("/api/room_types", { body: { id: t.id, name: $("tf_n").value, capacity: $("tf_c").value, rate: $("tf_r").value, items: readItems(bg) } }); bg.remove(); setRooms(); } catch (e) { fail(e); } };
}
function roomForm(x) {
  const own = x.id ? (x.items || []) : [];
  const bg = modal(`<h2>${T("room")} ${esc(x.number || "")}</h2><div class="grid g2"><div><label>N.º</label><input id="rf_no" value="${esc(x.number || "")}"></div>
    <div><label>Tipo</label><select id="rf_t">${ST.types.map(t => `<option value="${t.id}" ${t.id === x.type_id ? "selected" : ""}>${esc(t.name)}</option>`).join("")}</select></div>
    <div><label>Piso</label><input id="rf_f" value="${esc(x.floor || "")}"></div>
    <div><label>${T("lock_system")}</label><select id="rf_lp"><option value="">${T("hotel_default")}</option>${LOCK_SYSTEMS.map(o => `<option value="${o[0]}" ${x.lock_provider === o[0] ? "selected" : ""}>${esc(o[1])}</option>`).join("")}</select></div>
    <div style="grid-column:1/-1"><label>${T("lock_id")}</label><input id="rf_l" value="${esc(x.lock_ref || "")}"></div></div>
    <label>${T("notes")}</label><input id="rf_nt" value="${esc(x.notes || "")}">
    <label class="inline"><input type="checkbox" id="rf_o" ${x.out_of_order ? "checked" : ""}> ${T("out_of_order")}</label>
    <label class="inline"><input type="checkbox" id="rf_own" ${x.own_items ? "checked" : ""}> Lista própria deste quarto (senão usa a do tipo)</label>
    <div id="rf_items" class="${x.own_items ? "" : "hide"}">${itemsEditor(own)}</div>
    <div class="row between"><span>${x.id ? `<button class="ghost" id="rf_del">${T("remove")}</button>` : ""}</span><span class="row"><button data-close class="ghost">${T("cancel")}</button><button class="primary" id="rf_go">${T("save")}</button></span></div>`, true);
  $("rf_own").onchange = e => $("rf_items").classList.toggle("hide", !e.target.checked);
  $("rf_go").onclick = async () => { try { await api("/api/rooms", { body: { id: x.id, number: $("rf_no").value, type_id: $("rf_t").value, floor: $("rf_f").value, lock_ref: $("rf_l").value,
    lock_provider: $("rf_lp").value,
    notes: $("rf_nt").value, out_of_order: $("rf_o").checked, items: $("rf_own").checked ? readItems(bg) : x.own_items ? [] : undefined } }); bg.remove(); setRooms(); } catch (e) { fail(e); } };
  if ($("rf_del")) $("rf_del").onclick = async () => { if (!confirm(T("remove") + "?")) return; try { await api(`/api/rooms/${x.id}`, { method: "DELETE" }); bg.remove(); setRooms(); } catch (e) { fail(e); } };
}
async function setUsers() {
  const r = await api("/api/users");
  $("sb").innerHTML = `<table><tr><th>Nome</th><th>${T("role")}</th><th></th></tr>${r.users.map(u => `<tr class="click ${u.active ? "" : "void"}" data-u="${u.id}"><td>${esc(u.name)}</td><td>${T(u.role)}</td><td>${u.has_badge ? `<span class="pill ok">${T("card_linked")}</span>` : ""}</td></tr>`).join("")}</table>
    <button id="u_new">${T("add")}</button>`;
  const form = u => { const bg = modal(`<h2>${T("users")}</h2><label>Nome</label><input id="uf_n" value="${esc(u.name || "")}">
      <label>${T("role")}</label><select id="uf_r">${["reception", "housekeeping", "admin"].map(x => `<option value="${x}" ${u.role === x ? "selected" : ""}>${T(x)}</option>`).join("")}</select>
      <label>PIN ${u.id ? "(vazio = manter)" : ""}</label><input id="uf_p" type="password" inputmode="numeric">
      ${u.id ? `<label class="inline"><input type="checkbox" id="uf_a" ${u.active ? "checked" : ""}> Ativo</label>` : ""}
      ${u.id && u.role === "admin" ? `<h3>${T("manager_card")}</h3><p class="muted">${T("card_link_help")}</p><div class="row"><button id="uf_card">${u.has_badge ? T("card_replace") : T("card_link")}</button>
        ${u.has_badge ? `<button class="ghost" id="uf_uncard">${T("remove")}</button>` : ""}<span class="muted" id="uf_cmsg"></span></div>` : ""}
      <div class="row end"><button data-close class="ghost">${T("cancel")}</button><button class="primary" id="uf_go">${T("save")}</button></div>`);
    $("uf_go").onclick = async () => { try { await api("/api/users", { body: { id: u.id, name: $("uf_n").value, role: $("uf_r").value, pin: $("uf_p").value, active: $("uf_a") ? $("uf_a").checked : true } }); bg.remove(); setUsers(); } catch (e) { fail(e); } };
    if ($("uf_card")) $("uf_card").onclick = async () => { $("uf_cmsg").textContent = T("tap_card_now");
      try { await api(`/api/users/${u.id}/badge`, { body: {} }); toast(T("card_linked")); bg.remove(); setUsers(); } catch (e) { $("uf_cmsg").textContent = ""; fail(e); } };
    if ($("uf_uncard")) $("uf_uncard").onclick = async () => { try { await api(`/api/users/${u.id}/badge`, { method: "DELETE" }); bg.remove(); setUsers(); } catch (e) { fail(e); } }; };
  $("u_new").onclick = () => form({});
  document.querySelectorAll("[data-u]").forEach(tr => tr.onclick = () => form(r.users.find(u => u.id === Number(tr.dataset.u))));
}
async function setDevices(s) {
  const r = await api("/api/devices");
  $("sb").innerHTML = `${!r.lan ? `<p class="red">Rede local desligada: os aparelhos não chegam a este computador.</p>` : ""}
    <p class="muted">Telemóveis, tablets, quiosque e ecrã do hóspede ligam-se pela rede do hotel (Wi-Fi do staff, não a rede dos hóspedes) em <b>${esc(r.url)}</b>.</p>
    <div class="row"><select id="dv_k" style="max-width:220px">${["staff_phone", "kiosk", "display", "reception"].map(k => `<option value="${k}">${T(k)}</option>`).join("")}</select>
      <input id="dv_n" placeholder="Nome (ex.: Tablet lobby)" style="max-width:240px"><button class="primary" id="dv_go">${T("pair_new")}</button></div><div id="dv_code"></div>
    <table style="margin-top:12px"><tr><th>Nome</th><th>Tipo</th><th>Ecrã</th><th>Visto</th><th></th></tr>${r.devices.map(d => `<tr class="${d.active ? "" : "void"}"><td>${esc(d.name)}</td><td>${T(d.kind)}</td><td class="muted">${esc(d.screen || "")}</td>
      <td>${esc((d.last_seen || "").replace("T", " ").slice(0, 16))} <span class="faint">${esc(d.last_ip || "")}</span></td><td>${d.active ? `<button class="small ghost" data-rm="${d.id}">${T("remove")}</button>` : ""}</td></tr>`).join("")}</table>
    <h3>Rede</h3>${fields(s, [["lan_enabled", "Aceitar aparelhos da rede local (reiniciar o programa)", "check"], ["port", "Porta", "number"]])}`;
  wireSave();
  $("dv_go").onclick = async () => { try { const x = await api("/api/devices", { body: { kind: $("dv_k").value, name: $("dv_n").value } });
    const full = `${x.url}?c=${x.code}`;
    $("dv_code").innerHTML = `<div class="card pairbox" style="margin-top:10px"><div><p>${T("pair_qr_help")}</p>
      <p class="muted">${T("pair_type_help")} <b>${esc(x.url)}</b></p><div class="code">${esc(x.code)}</div><span class="muted">${T("pair_valid")}</span></div>
      <img src="/api/qr.svg?t=${encodeURIComponent(full)}" alt="" onerror="this.remove()"></div>`; } catch (e) { fail(e); } };
  document.querySelectorAll("[data-rm]").forEach(b => b.onclick = async () => { if (!confirm(T("remove") + "?")) return; await api(`/api/devices/${b.dataset.rm}`, { method: "DELETE" }).catch(fail); setDevices(s); });
}
const LOCK_SYSTEMS = [["manual", "Manual (qualquer fechadura)"], ["ttlock", "TTLock / TTHotel"], ["nuki", "Nuki"], ["igloo", "igloohome"],
  ["tuya", "Tuya / Smart Life"], ["seam", "Seam (Salto KS, Yale, Tedee, dormakaba e outras)"]];
function setLocks(s) {
  $("sb").innerHTML = `<p class="muted">${T("locks_settings_help")}</p>` +
    fields(s, [["lock_provider", T("lock_system_default"), "select", LOCK_SYSTEMS], ["lock_code_length", T("code_digits"), "number"],
      ["lock_low_battery", T("low_battery_at"), "number"]]) +
    `<details class="card" style="margin-top:12px" ${s.lock_provider === "ttlock" ? "open" : ""}><summary><b>TTLock / TTHotel</b></summary><p class="muted">${T("help_ttlock")}</p>${fields(s, [["ttlock_api", "TTLock API"], ["ttlock_client_id", "clientId"], ["ttlock_client_secret", "clientSecret", "secret"], ["ttlock_user", T("username")],
      ["ttlock_password", T("password_hash_only"), "secret"]])}</details>
    <details class="card" ${s.lock_provider === "nuki" ? "open" : ""}><summary><b>Nuki</b></summary><p class="muted">${T("help_nuki")}</p>${fields(s, [["nuki_token", "Nuki API token", "secret"]])}</details>
    <details class="card" ${s.lock_provider === "igloo" ? "open" : ""}><summary><b>igloohome</b></summary><p class="muted">${T("help_igloo")}</p>${fields(s, [["igloo_client_id", "Client ID"], ["igloo_client_secret", "Client secret", "secret"]])}</details>
    <details class="card" ${s.lock_provider === "tuya" ? "open" : ""}><summary><b>Tuya / Smart Life</b></summary><p class="muted">${T("help_tuya")}</p>${fields(s, [["tuya_client_id", "Access ID"], ["tuya_secret", "Access secret", "secret"],
      ["tuya_api", T("region"), "select", [["https://openapi.tuyaeu.com", "Europa (tuyaeu)"], ["https://openapi.tuyaus.com", "EUA (tuyaus)"], ["https://openapi.tuyacn.com", "China (tuyacn)"]]]])}</details>
    <details class="card" ${s.lock_provider === "seam" ? "open" : ""}><summary><b>Seam</b></summary><p class="muted">${T("help_seam")}</p>${fields(s, [["seam_api_key", "API key", "secret"]])}</details>`;
  // one save button for everything on this tab
  document.querySelectorAll("#sb #set_save").forEach((b, n) => { if (n) b.parentElement.remove(); });
  $("sb").appendChild($("set_save").parentElement);             // below every brand's block
  wireSave();
}
function setPayments(s) {
  $("sb").innerHTML = `<p class="muted">${T("card_rule")}</p>` + fields(s, [["payment_provider", T("terminal"), "select", [["manual", T("terminal_manual")], ["stripe", "Stripe Terminal"]]],
    ["preauth_default_cents", T("guarantee_default"), "money"], ["stripe_secret", "Stripe secret key", "secret"], ["stripe_reader", T("stripe_reader_desk")]]) +
    `<p class="muted">${T("kiosk_pay_where")}</p>`;
  wireSave();
}
function setReception(s) {
  $("sb").innerHTML = `<p class="muted">${T("reception_hours_help")}</p>` +
    fields(s, [["reception_hours_on", T("reception_hours_on"), "check"], ["reception_open", T("opens"), "time"], ["reception_close", T("closes"), "time"]]);
  wireSave();
}
function setEmail(s) {
  $("sb").innerHTML = fields(s, [["email_receipts", T("email_receipts"), "check"], ["smtp_host", T("smtp_host")], ["smtp_port", T("smtp_port"), "number"],
      ["smtp_security", T("smtp_security"), "select", [["starttls", "STARTTLS (587)"], ["ssl", "SSL (465)"], ["none", T("none")]]],
      ["smtp_user", T("username")], ["smtp_password", T("password"), "secret"], ["smtp_from", T("smtp_from")]]) +
    `<div class="row" style="margin-top:10px"><input id="em_to" placeholder="${T("email")}" value="${esc(s.hotel_email || "")}" style="max-width:280px"><button id="em_test">${T("email_test")}</button></div>
     <p class="muted">${T("smtp_help")}</p>`;
  wireSave();
  $("em_test").onclick = async () => { try { await api("/api/email/test", { body: { to: $("em_to").value } }); toast(T("email_test_ok")); } catch (e) { fail(e); } };
}
function setPlatforms(s) {
  $("sb").innerHTML = `<p class="muted">${T("platforms_help")}</p>` +
    fields(s, [["ota_channels", T("ota_channels")], ["booking_commission_pct", T("commission_default"), "number"], ["ota_close_tasks", T("ota_close_tasks"), "check"]]);
  // the platform list is shown as text: "booking.com, airbnb"
  const oc = document.querySelector('#sb [data-k="ota_channels"]'); if (oc) oc.value = (s.ota_channels || []).join(", ");
  wireSave();
}
function setSiba(s) {
  $("sb").innerHTML = fields(s, [["siba_on", "Comunicar hóspedes estrangeiros (SIBA)", "check"], ["siba_unit", "Unidade hoteleira (NIF)"], ["siba_establishment", "Estabelecimento"],
    ["siba_key", "Chave de acesso", "secret"], ["siba_url", "Webservice"]]) + `<p class="muted">Sem chave, use "Ficheiro XML" e carregue-o no portal siba.ssi.gov.pt. O envio por webservice tem de ser ativado pelo SIBA para a sua unidade.</p>`;
  wireSave();
}
function setData(s) {
  $("sb").innerHTML = `<p class="muted">Prazos propostos. Confirme com o seu advogado ou o encarregado de proteção de dados. Uma estadia em retenção legal nunca é apagada.</p>` +
    fields(s, [["keep_doc_scans_days", "Cópias de documentos: apagar após a saída (dias)", "number"], ["keep_siba_days", "Respostas SIBA (dias)", "number"],
      ["keep_signatures_years", "Assinaturas e fotos de danos (anos)", "number"], ["keep_guest_years", "Dados do hóspede: anonimizar após a última estadia (anos)", "number"],
      ["keep_audit_years", "Registo de ações (anos)", "number"], ["backup_dir", "Pasta das cópias de segurança (disco encriptado, NAS)"],
      ["backup_keep", "Cópias a manter", "number"]]) + `<p class="muted">Última cópia: ${esc((s.backup_last || "—").replace("T", " "))}. Uma cópia por dia, automática, quando a pasta está definida.</p>
      <div class="row" style="margin-top:10px"><button id="rt_now">${T("retention_now")}</button><button id="bk_now">${T("backup_now")}</button><label class="btn" style="margin:0">${T("restore")}<input type="file" accept=".zip" id="bk_rs" class="hide"></label></div>
      <p class="muted" style="font-size:.85rem">${T("restore_help")}</p>`;
  wireSave();
  $("bk_rs").onchange = async e => {
    const f = e.target.files[0]; e.target.value = ""; if (!f) return;
    if (!confirm(T("restore_q"))) return;
    const fd = new FormData(); fd.append("file", f);
    try {
      const r = await api("/api/restore", { form: fd });
      const msg = T("restore_ready").replace("{n}", r.stays).replace("{d}", (r.last || "").replace("T", " ").slice(0, 16));
      if (r.frozen && confirm(msg + "\n\n" + T("restart_now_q"))) { await api("/api/restart", { body: {} }); toast("…"); }
      else alert(msg + "\n\n" + T("restore_close"));
    } catch (err) { fail(err); }
  };
  $("bk_now").onclick = async () => { try { const r = await api("/api/backup", { body: {} }); toast("✓ " + r.path); } catch (e) { fail(e); } };
  $("rt_now").onclick = async () => { try { const r = await api("/api/retention", { body: {} }); toast(Object.entries(r).map(([k, v]) => `${k}: ${v}`).join(" · ")); } catch (e) { fail(e); } };
}
async function setHardware() {
  const h = await api("/api/hardware").catch(fail); if (!h) return;
  const local = !location.hostname || ["127.0.0.1", "localhost"].includes(location.hostname);
  $("sb").innerHTML = `<p class="muted">${T("hw_intro")}</p>
    <div class="grid g2">
      <div class="card"><h3 style="margin-top:0">1. ${T("hw_scanner")}</h3><p class="muted" style="font-size:.85rem">${T("hw_scanner_help")}</p>
        <textarea id="hw_t" rows="3" data-scantarget data-scan="keep" style="font-family:monospace" placeholder="${T("hw_scan_here")}"></textarea><div id="hw_out" style="margin-top:6px"></div></div>
      <div class="card"><h3 style="margin-top:0">2. ${T("hw_readers")}</h3><p class="muted" style="font-size:.85rem">${T("hw_readers_help")}</p>
        <div id="hw_r"></div><button id="hw_rr" class="small" style="margin-top:6px">↻ ${T("refresh")}</button></div>
      <div class="card"><h3 style="margin-top:0">3. ${T("hw_chip")}</h3><p class="muted" style="font-size:.85rem">${T("hw_chip_help")}</p>
        ${local ? `<button id="hw_chip" disabled>${T("read_chip")}</button><div id="hw_chipres" style="margin-top:6px"></div>` : `<p class="warnc">${TE("reader_on_main_computer")}</p>`}</div>
      <div class="card"><h3 style="margin-top:0">4. ${T("hw_photo")}</h3><p class="muted" style="font-size:.85rem">${T("hw_photo_help")}</p><p>${h.ocr ? "✓ " + T("ready") : "✗ " + T("not_installed")}</p></div>
      <div class="card"><h3 style="margin-top:0">5. ${T("hw_screens")}</h3><p class="muted" style="font-size:.85rem">${T("hw_screens_help")}</p>
        ${h.screens.length ? h.screens.map(x => `<div>${T("screen")} ${x.index + 1}: ${x.width} × ${x.height}</div>`).join("") : `<p class="muted">—</p>`}
        ${window.pywebview ? `<button id="hw_disp" class="small" style="margin-top:6px">${T("open_display")}</button>` : ""}</div>
      <div class="card"><h3 style="margin-top:0">6. ${T("hw_cards")}</h3><p class="muted" style="font-size:.85rem">${T("hw_cards_help")}</p></div>
    </div>`;
  const drawReaders = d => { const p = d.pcsc;
    $("hw_r").innerHTML = !p.available ? `<p class="warnc">${T("pcsc_off")}</p>` : p.readers.length ? p.readers.map(r => `<div class="row between"><span>${esc(r.name)}</span>
      <span class="pill ${r.card ? "ok" : ""}">${r.card ? T(r.hint === "contactless" ? "card_contactless" : "card_contact") : T("no_card")}</span></div>`).join("") : `<p class="muted">${T("no_reader")}</p>`; };
  drawReaders(h);
  $("hw_rr").onclick = async () => drawReaders(await api("/api/hardware"));
  let lastMrz = "";
  const t = $("hw_t");
  const run = async () => { const d = await api("/api/id/mrz", { body: { text: t.value } }).catch(() => null);
    if (!d) return;
    if (d.ok) { lastMrz = t.value; if ($("hw_chip")) $("hw_chip").disabled = !d.valid_checksums;
      $("hw_out").innerHTML = `<div class="${d.valid_checksums ? "okc" : "red"}">${d.valid_checksums ? "✓ " + T("doc_read_ok") : "✗ " + T("doc_read_bad")}</div>
        <div>${esc(d.first_name)} ${esc(d.last_name)} · ${T(d.doc_type)} ${esc(d.doc_number)} · ${esc(countryName(d.nationality))} ${d.nationality === "PRT" ? "" : `<span class="pill warn">SIBA</span>`}</div>`; }
    else $("hw_out").innerHTML = `<div class="muted">${T("code_read")}: <b>${esc(t.value.trim())}</b></div>`; };
  t.addEventListener("scanned", run); t.addEventListener("input", () => { if (t.value.replace(/\s/g, "").length > 59) run(); });
  if ($("hw_chip")) $("hw_chip").onclick = () => readChip({ mrz: lastMrz }, $("hw_chipres"));
  if ($("hw_disp")) $("hw_disp").onclick = async () => { const scr = await pywebview.api.screens(); await pywebview.api.open_display(scr.length > 1 ? 1 : 0); };
}
async function installUpdate(file) {
  const fd = new FormData(); fd.append("file", file);
  try { const r = await api("/api/update/install", { form: fd });
    if (confirm(`V${r.version} ✓. Reiniciar agora? / Restart now?`)) await api("/api/restart", { body: {} }).then(() => toast("…")).catch(fail);
  } catch (e) { fail(e); }
}
async function setProgram() {
  const u = await api("/api/update/status").catch(fail); if (!u) return;
  $("sb").innerHTML = `<p>Hotel Desk V${esc(u.version)} · build ${esc(u.build)}</p><p class="muted">Dados / data: ${esc(u.data)}</p>
    <label class="btn">${T("install_update")}<input type="file" accept=".zip" id="up_f" class="hide"></label>
    <p class="muted">Também pode arrastar o zip para a janela. / You can also drop the zip on the window.</p>`;
  $("up_f").onchange = e => e.target.files[0] && installUpdate(e.target.files[0]);
}
window.addEventListener("dragover", e => e.preventDefault());
window.addEventListener("drop", e => { e.preventDefault(); const f = e.dataTransfer.files[0];
  if (f && /\.zip$/i.test(f.name) && ST.user && can("admin")) installUpdate(f); });
async function setAudit() {
  const r = await api("/api/audit");
  $("sb").innerHTML = `<div class="filterbar"><input id="au_q" placeholder="${T("search")}" style="max-width:320px"><select id="au_w" style="max-width:220px"><option value="">${T("all")}</option>
      ${[...new Set(r.items.map(a => a.who))].sort().map(w => `<option>${esc(w)}</option>`).join("")}</select></div>
    <table id="au_t">${r.items.map(a => `<tr data-w="${esc(a.who)}"><td class="muted">${esc(a.ts.replace("T", " ").slice(0, 16))}</td><td>${esc(a.who)}</td><td>${esc(TA(a.action))}</td><td>${esc(a.entity)} ${a.entity_id || ""}</td><td class="muted w">${esc(a.detail || "")}</td><td class="faint">${esc(a.device || "")}</td></tr>`).join("")}</table>`;
  const filt = () => { const q = $("au_q").value.trim().toLowerCase(), w = $("au_w").value;
    document.querySelectorAll("#au_t tr").forEach(tr => tr.classList.toggle("hide", (w && tr.dataset.w !== w) || (q && !tr.textContent.toLowerCase().includes(q)))); };
  $("au_q").oninput = filt; $("au_w").onchange = filt;
}

start();
