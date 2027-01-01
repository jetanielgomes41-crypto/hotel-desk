"""Layout check: opens every screen of Hotel Desk at several display sizes and fails when something is not neat.

What counts as not neat:
- the page is wider than the screen (sideways scrolling of the whole window)
- a button, tab, pill or label wraps onto two lines, or its text is cut
- two boxes, buttons or fields overlap each other
- something sticks out of the right edge of the window or of its box
Runs in the build (Linux) before Windows is built; a problem stops the build.
Usage: python tools/layout_check.py [--shots folder]
"""
import asyncio
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import date, timedelta

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import mrz  # noqa: E402

SIZES_ALL = {  # name: (width, height, kind)
    "laptop-1280x720": (1280, 720, "desk"),
    "laptop-1366x768": (1366, 768, "desk"),
    "fullhd-1920x1080": (1920, 1080, "desk"),
    "qhd-2560x1440": (2560, 1440, "desk"),
    "small-1024x640": (1024, 640, "desk"),
    "tablet-landscape-1180x820": (1180, 820, "touch"),
    "tablet-portrait-820x1180": (820, 1180, "touch"),
    "phone-390x844": (390, 844, "phone"),
    "phone-small-360x640": (360, 640, "phone"),
    "kiosk-portrait-1080x1920": (1080, 1920, "touch"),
}
DELETED = 0
SIZES = {k: v for k, v in SIZES_ALL.items() if not os.environ.get("HD_SIZES") or k in os.environ["HD_SIZES"].split(",")}

CHECK_JS = r"""
() => {
  const out = [];
  const W = window.innerWidth;
  const vis = el => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== "hidden" && s.display !== "none" && !el.closest(".hide") && !el.closest("#toasts"); };
  const name = el => (el.id ? "#" + el.id : el.tagName.toLowerCase() + (el.className && typeof el.className === "string" ? "." + el.className.trim().split(/\s+/).join(".") : "")) +
    ` "${(el.innerText || el.value || el.placeholder || "").trim().slice(0, 30)}"`;
  // 1. whole page wider than the window
  if (document.documentElement.scrollWidth > W + 1) out.push(`page wider than window: ${document.documentElement.scrollWidth} > ${W}`);
  // 2. one-line things that wrap or are cut
  const oneLine = [...document.querySelectorAll("button, .btn, .pill, .tabs button, label.btn, th, .side button, .hdmenu .mi")].filter(vis);
  for (const el of oneLine) {
    if (el.closest(".kbig")) continue;                 // the two big kiosk buttons may take two lines by design
    // count the lines of each piece of text (only text, not the inner boxes)
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let wrapped = false;
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      if (!n.textContent.trim() || !vis(n.parentElement)) continue;
      const rng = document.createRange(); rng.selectNodeContents(n);
      const rects = [...rng.getClientRects()].filter(r => r.width > 1);
      const lh = parseFloat(getComputedStyle(n.parentElement).lineHeight) || parseFloat(getComputedStyle(n.parentElement).fontSize) * 1.3;
      const tops = new Set(rects.map(r => Math.round(r.top)));
      if (tops.size > 1 && Math.max(...rects.map(r => r.top)) - Math.min(...rects.map(r => r.top)) > lh * 0.6) wrapped = true;
    }
    if (wrapped && el.tagName !== "TH") out.push(`wraps: ${name(el)}`);
    if (el.scrollWidth > el.clientWidth + 2 && getComputedStyle(el).overflow !== "visible") out.push(`text cut: ${name(el)}`);
  }
  // 2b. squeezed text: a cell or box so narrow that a single word is split across lines
  for (const el of document.querySelectorAll("td, .room, .card div, .lbl, .lbl-s, .stat, .code")) {
    if (!vis(el)) continue;
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      if (n.parentElement !== el && el.tagName !== "TD") continue;
      for (const m of n.textContent.matchAll(/[^\s\-]{2,}/g)) {
        const r = document.createRange(); r.setStart(n, m.index); r.setEnd(n, m.index + m[0].length);
        const tops = new Set([...r.getClientRects()].filter(x => x.width > 0).map(x => Math.round(x.top)));
        if (tops.size > 1) { out.push(`word split: "${m[0].slice(0, 20)}" in ${name(el)}`); break; }
      }
    }
    if ((el.classList.contains("lbl") || el.classList.contains("lbl-s")) && el.scrollWidth > el.clientWidth + 1) out.push(`label cut: ${name(el)}`);
  }
  // 2c. untranslated text: a raw key such as "nav_planning" shown instead of words
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = tw.nextNode(); n; n = tw.nextNode()) {
    const t = n.textContent.trim();
    if (/^[a-z]+(_[a-z0-9]+)+$/.test(t) && vis(n.parentElement) && !n.parentElement.closest("textarea, pre, code")) out.push(`untranslated: "${t}"`);
  }
  // 3. sticks out of the window on the right (fixed side menus excluded)
  for (const el of document.querySelectorAll(".card, .room, button, input, select, textarea, table, .modal, h1, h2, .row, .grid, .hdmenu")) {
    if (!vis(el)) continue;
    const r = el.getBoundingClientRect();
    const sc = el.closest(".modal, .main, .tablewrap");
    if (r.right > W + 1 && !(sc && sc.scrollWidth > sc.clientWidth)) out.push(`outside window: ${name(el)} right=${Math.round(r.right)} > ${W}`);
  }
  // 4. sticks out of its own box
  for (const box of document.querySelectorAll(".card, .room, .modal, .side, .hdmenu")) {
    if (!vis(box)) continue;
    const b = box.getBoundingClientRect();
    for (const el of box.querySelectorAll("button, input, select, textarea, .pill, .stat, .code")) {
      if (!vis(el) || el.closest(".tablewrap")) continue;
      const r = el.getBoundingClientRect();
      if (r.right > b.right + 1 || r.left < b.left - 1) out.push(`outside its box: ${name(el)} in ${name(box)}`);
    }
  }
  // 5. overlaps between neighbours (same parent): boxes, buttons, fields
  const sel = ".card, .room, button, .btn, input, select, textarea, .pill, label, h1, h2, h3, .stat, .scanbar, table";
  const parents = new Set([...document.querySelectorAll(sel)].filter(vis).map(e => e.parentElement));
  for (const p of parents) {
    const kids = [...p.children].filter(e => e.matches(sel) && vis(e) && getComputedStyle(e).position !== "fixed");
    for (let i = 0; i < kids.length; i++) for (let j = i + 1; j < kids.length; j++) {
      const a = kids[i].getBoundingClientRect(), b = kids[j].getBoundingClientRect();
      const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left), oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (ox > 2 && oy > 2) out.push(`overlap: ${name(kids[i])} / ${name(kids[j])}`);
    }
  }
  return [...new Set(out)];
}
"""


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def post(base, path, body, cookies):
    req = urllib.request.Request(base + path, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "X-HD": "1", "Cookie": cookies})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read() or b"{}"), r.headers.get("Set-Cookie", "")


def seed(base):
    """A small hotel with real-looking content, long names included, so the screens are full."""
    post(base, "/api/setup", {"name": "Jett", "pin": "2468", "settings": {
        "hotel_name": "Casa do Rio Maior Boutique Hotel", "hotel_nif": "501234567", "hotel_postcode": "2040-123",
        "tourist_tax_on": True, "lang": "pt"}}, "")
    _, ck = post(base, "/api/login", {"pin": "2468"}, "")
    ck = ck.split(";")[0]
    get = lambda p: json.loads(urllib.request.urlopen(urllib.request.Request(base + p, headers={"Cookie": ck})).read())
    cat = {i["name_en"]: i["id"] for i in get("/api/catalog")["items"]}
    t = post(base, "/api/room_types", {"name": "Duplo Superior com Varanda", "capacity": 2, "rate": "95", "items": [
        {"catalog_id": cat[k], "qty": 2} for k in ("Water 0.5 L", "Beer", "Bath towel", "Hand towel", "Bathrobe")]}, ck)[0]
    for n in ["101", "102", "103", "104", "105", "201", "202", "203", "204", "301"]:
        post(base, "/api/rooms", {"number": n, "type_id": t["id"], "floor": n[0]}, ck)
    rooms = {r["number"]: r["id"] for r in get("/api/rooms")["rooms"]}
    exp = (date.today() + timedelta(days=1500)).strftime("%y%m%d")
    today, d3 = date.today().isoformat(), (date.today() + timedelta(days=3)).isoformat()
    s1 = post(base, "/api/stays", {"arrival": today, "departure": d3, "room_id": rooms["101"], "adults": 2, "children": 1,
                                   "guest": {"first_name": "Anna Maria Kristina", "last_name": "Eriksson-Lindqvist"}}, ck)[0]["id"]
    l1, l2 = mrz.build_td3("P", "SWE", "ERIKSSON LINDQVIST", "ANNA MARIA KRISTINA", "AB1234567", "SWE", "800512", "F", exp)
    post(base, f"/api/stays/{s1}/guests", {"mrz": l1 + "\n" + l2, "guest": {"residence_country": "SWE", "residence_place": "Stockholm"}}, ck)
    post(base, f"/api/stays/{s1}/payments", {"kind": "preauth", "amount": "300", "card_brand": "Visa", "card_last4": "4242",
                                             "auth_code": "A1B2C3", "card_on_file_consent": True}, ck)
    w = get(f"/api/stays/{s1}/checkin")["warn"]
    post(base, f"/api/stays/{s1}/checkin", {"accept_warnings": [x.split(":")[0] for x in w], "terms_accepted": True}, ck)
    for i, n in enumerate(["102", "103", "201"]):
        post(base, "/api/stays", {"arrival": today, "departure": d3, "room_id": rooms[n],
                                  "guest": {"first_name": ["Marie", "João Pedro", "Wolfgang"][i],
                                            "last_name": ["Dupré", "Gonçalves Sá", "Müller-Schönberger"][i]}}, ck)
    post(base, "/api/requests", {"stay_id": s1, "catalog_id": cat["Bath towel"], "qty": 2, "note": "Extra towels for the children, please"}, ck)
    post(base, "/api/stays", {"arrival": (date.today() + timedelta(days=20)).isoformat(), "departure": (date.today() + timedelta(days=24)).isoformat(),
                              "room_id": rooms["301"], "source": "phone", "guest": {"first_name": "Teresa", "last_name": "Albuquerque"}}, ck)
    post(base, "/api/stays", {"arrival": (date.today() + timedelta(days=5)).isoformat(), "departure": (date.today() + timedelta(days=8)).isoformat(),
                              "room_id": rooms["202"], "source": "booking.com", "ext_ref": "4012345678", "commission_pct": "15",
                              "guest": {"first_name": "Kenji", "last_name": "Watanabe"}}, ck)
    post(base, "/api/doors/access", {"kind": "cleaning", "label": "Limpeza manhã (empresa externa)", "all_rooms": True,
                                     "valid_to": (date.today() + timedelta(days=30)).isoformat() + "T18:00"}, ck)
    post(base, "/api/doors/access", {"kind": "staff", "label": "Rui Manutenção", "rooms": [rooms["101"], rooms["102"]]}, ck)
    dl = post(base, "/api/stays", {"arrival": (date.today() + timedelta(days=40)).isoformat(), "departure": (date.today() + timedelta(days=42)).isoformat(),
                                   "room_id": rooms["203"], "guest": {"first_name": "Teste", "last_name": "Formação Receção"}}, ck)[0]["id"]
    post(base, f"/api/stays/{dl}/delete", {"reason_kind": "other", "reason": "Reserva de teste feita na formação da equipa"}, ck)
    global DELETED
    DELETED = dl
    return s1


async def run(shots):
    from playwright.async_api import async_playwright
    home = tempfile.mkdtemp(prefix="hd_layout_")
    port = free_port()
    env = dict(os.environ, HOTEL_DESK_HOME=home, HOTEL_DESK_PORT=str(port))
    srv = subprocess.Popen([sys.executable, os.path.join(HERE, "tools", "dev_server.py")], env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    problems = {}
    try:
        for _ in range(100):
            try:
                urllib.request.urlopen(base + "/api/ping", timeout=1)
                break
            except Exception:
                time.sleep(0.1)
        sid = seed(base)
        async with async_playwright() as p:
            exe = os.environ.get("CHROME_PATH")
            br = await p.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else await p.chromium.launch()
            for size, (w, h, kind) in SIZES.items():
                ctx = await br.new_context(viewport={"width": w, "height": h}, has_touch=kind != "desk",
                                           is_mobile=kind == "phone", locale="pt-PT")
                pg = await ctx.new_page()
                errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.on("dialog", lambda d: asyncio.ensure_future(d.dismiss()))

                async def check(label):
                    await pg.wait_for_timeout(250)
                    found = await pg.evaluate(CHECK_JS)
                    found += [f"script error: {e}" for e in errs]
                    errs.clear()
                    if found:
                        problems[f"{size} · {label}"] = found
                    if shots:
                        await pg.screenshot(path=os.path.join(shots, f"{size}__{label}.png".replace(" ", "_").replace("/", "-")))

                await pg.goto(base + "/")
                await pg.wait_for_selector("#pin")
                await check("login")
                await pg.fill("#pin", "2468")
                await pg.keyboard.press("Enter")
                await pg.wait_for_selector(".side")
                for v in ["today", "planning", "rooms", "stays", "requests", "siba", "doors", "catalog", "reports"]:
                    await pg.evaluate(f"ST.view = '{v}'; shell()")
                    await pg.wait_for_timeout(350)
                    await check(v)
                for t in ["locks", "history"]:
                    await pg.evaluate(f"ST.view = 'doors'; DOOR_TAB = '{t}'; shell()")
                    await pg.wait_for_timeout(350)
                    await check(f"doors-{t}")
                await pg.evaluate("DOOR_TAB = 'codes'; api('/api/doors').then(d => codeForm(d))")
                await pg.wait_for_timeout(400)
                await check("code-form")
                await pg.evaluate("document.querySelectorAll('.modal-bg').forEach(m => m.remove())")
                for tab in ["hotel", "taxes", "terms", "rooms", "users", "devices", "kiosk", "payments_set", "locks", "reception", "email", "platforms", "siba",
                            "hardware", "data", "audit", "program"]:
                    await pg.evaluate(f"ST.view = 'settings'; SET_TAB = '{tab}'; shell()")
                    await pg.wait_for_timeout(350)
                    await check(f"settings-{tab}")
                await pg.evaluate("ST.view = 'settings'; SET_TAB = 'devices'; shell()")
                await pg.wait_for_selector("#dv_go")
                await pg.click("#dv_go")
                await pg.wait_for_selector(".pairbox img")
                await check("settings-devices-code")
                for tab in ["guests", "charges", "payments", "checklist", "keys", "data"]:
                    await pg.evaluate(f"document.querySelectorAll('.modal-bg').forEach(m => m.remove()); openStay({sid}, '{tab}')")
                    await pg.wait_for_selector("#s_body")
                    await check(f"stay-{tab}")
                # deleting a booking: the dialog as reception sees it (manager approval), the bin, a deleted booking, removal
                await pg.evaluate(f"""document.querySelectorAll('.modal-bg').forEach(m => m.remove());
                    window._api = api; api = async (u, x) => {{ const r = await window._api(u, x);
                      if (u.endsWith('/delete') && !x) Object.assign(r, {{needs_approval: true, money: {{charges: 28500, paid: 9500, held: 30000}}, siba_sent: 1, invoice: 'FT 2026/148', status: 'in'}});
                      return r; }};
                    openStay({sid}, 'guests').then(() => {{ document.getElementById('s_more').click(); document.querySelector('.hdmenu .mi.danger').click(); }})""")
                await pg.wait_for_selector("#dl_go")
                await pg.evaluate("() => { api = window._api; }")
                await check("delete-booking")
                await pg.evaluate("document.querySelectorAll('.modal-bg').forEach(m => m.remove()); ST.view = 'stays'; shell()")
                await pg.wait_for_selector("#qs")
                await pg.select_option("#qs", "deleted")
                await pg.wait_for_timeout(400)
                await check("stays-deleted")
                await pg.evaluate(f"openStay({DELETED}, 'guests')")
                await pg.wait_for_selector("#s_rst")
                await check("stay-deleted")
                await pg.click("#s_more")
                await pg.click(".hdmenu .mi.danger")
                await check("purge-booking")
                await pg.evaluate("document.querySelectorAll('.modal-bg').forEach(m => m.remove()); ST.view = 'settings'; SET_TAB = 'users'; shell()")
                await pg.wait_for_selector("[data-u]")
                await pg.click("[data-u]")
                await pg.wait_for_selector("#uf_go")
                await check("user-form-card")
                await pg.evaluate(f"document.querySelectorAll('.modal-bg').forEach(m => m.remove()); checklistForm({sid}, 'checkout')")
                await check("checklist-form")
                await pg.evaluate("document.querySelectorAll('.modal-bg').forEach(m => m.remove()); bookingForm()")
                await check("booking-form")
                await pg.evaluate(f"document.querySelectorAll('.modal-bg').forEach(m => m.remove()); api('/api/stays/{sid}').then(r => guestForm(r.stay, r.stay.guests[0], () => {{}}))")
                await check("guest-form")
                await pg.evaluate("document.querySelectorAll('.modal-bg').forEach(m => m.remove()); requestForm()")
                await pg.wait_for_timeout(400)
                await check("request-form")
                await pg.evaluate(f"document.querySelectorAll('.modal-bg').forEach(m => m.remove()); openStay({sid}, 'payments')")
                await pg.wait_for_selector("#pp_pay")
                await pg.click("#pp_pay")
                await check("payment-form")
                await pg.evaluate("document.querySelectorAll('.modal-bg').forEach(m => m.remove())")
                await pg.evaluate(f"openStay({sid}, 'payments')")
                await pg.wait_for_selector("#pp_hold")
                await pg.click("#pp_hold")
                await check("guarantee-form")
                await pg.evaluate(f"document.querySelectorAll('.modal-bg').forEach(m => m.remove()); openStay({sid}, 'guests')")
                await pg.wait_for_selector("#s_more")
                await pg.click("#s_more")
                await check("stay-menu")
                await pg.evaluate("[...document.querySelectorAll('.hdmenu .mi')].find(m => m.textContent === T('early_departure')).click()")
                await check("early-departure")
                # right click menus: a room, a booking bar on the planning board, the price list and SIBA More buttons, report sections
                await pg.evaluate("document.querySelectorAll('.modal-bg').forEach(m => m.remove()); ST.view = 'rooms'; shell()")
                await pg.wait_for_selector(".room.in")
                await pg.click(".room.in", button="right")
                await pg.evaluate("document.querySelector('.hdmenu .mi.sub').click()")
                await check("rooms-menu")
                await pg.evaluate("menuClose(); ST.view = 'planning'; shell()")
                await pg.wait_for_selector(".pb[data-s]")
                await pg.click(".pb[data-s]", button="right")
                await check("planning-menu")
                for v, b in (("catalog", "#ct_more"), ("siba", "#sb_more")):
                    await pg.evaluate(f"menuClose(); ST.view = '{v}'; shell()")
                    await pg.wait_for_selector(b)
                    await pg.click(b)
                    await check(f"{v}-menu")
                await pg.evaluate("menuClose(); ST.view = 'stays'; STAYS_VIEW = 'inhouse'; shell()")
                await pg.wait_for_timeout(400)
                await check("stays-inhouse")
                await pg.evaluate("STAYS_VIEW = ''")
                for t in ["revenue", "guests", "money", "duties", "damage", "deleted"]:
                    await pg.evaluate(f"ST.view = 'reports'; REP_TAB = '{t}'; shell()")
                    await pg.wait_for_timeout(500)
                    await check(f"reports-{t}")
                await pg.evaluate("REP_TAB = 'overview'")
                await pg.evaluate(f"document.querySelectorAll('.modal-bg').forEach(m => m.remove()); printUrl('/print/folio/{sid}')")
                await pg.wait_for_timeout(600)
                await check("print-preview")
                await pg.evaluate("document.querySelectorAll('.modal-bg').forEach(m => m.remove()); keyShow({code: '583947', status: 'active', provider: 'manual', valid_from: '2026-12-10T15:00:00', valid_to: '2026-12-13T11:00:00'})")
                await check("key")
                # guest-facing screens (the reception computer may open them too)
                await pg.goto(base + "/kiosk")
                await pg.wait_for_selector("#ci")
                await check("kiosk-home")
                await pg.click("#ci")
                await check("kiosk-find")
                await pg.evaluate("stay = {id: 0, adults: 2, guests: [{name: 'Anna Maria Kristina E.', has_doc: true}, {name: 'Liv E.', has_doc: false, minor: true}]}; guestsStep()")
                await check("kiosk-scan")
                await pg.evaluate("termsStep()")
                await check("kiosk-terms")
                await pg.evaluate("desk(['no_guarantee', 'siba_data_missing:Anna'])")
                await check("kiosk-desk")
                await pg.evaluate("stay = {id: 0, room: '101'}; billStep({charges: [{description: 'Alojamento / Accommodation 12/12', total: 9500}, {description: 'Água 0,5 L (declarado pelo hóspede)', total: 250}], balance: {due: 9750, held: 30000}, pay: {qr: true, reader: true}, desk_open: false}, {card_on_file: true})")
                await check("kiosk-bill")
                await pg.evaluate("bye(['9,75 € será cobrado no cartão que deixou como garantia.', 'Enviámos um link de pagamento para o seu email.'])")
                await check("kiosk-bye")
                await pg.goto(base + "/display")
                await pg.wait_for_timeout(500)
                await check("display")
                await pg.goto(base + "/pair")
                await check("pair")
                await ctx.close()
            await br.close()
    finally:
        srv.terminate()
        shutil.rmtree(home, ignore_errors=True)
    return problems


def main():
    shots = None
    if "--shots" in sys.argv:
        shots = sys.argv[sys.argv.index("--shots") + 1]
        os.makedirs(shots, exist_ok=True)
    problems = asyncio.run(run(shots))
    if problems:
        for where, items in problems.items():
            print(f"\n{where}")
            for it in items:
                print("   ", it)
        print(f"\nLayout check: {sum(map(len, problems.values()))} problems on {len(problems)} screens")
        sys.exit(1)
    print(f"Layout check: all screens neat at {len(SIZES)} display sizes")


if __name__ == "__main__":
    main()
