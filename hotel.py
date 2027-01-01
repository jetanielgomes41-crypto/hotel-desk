"""Hotel Desk by Eiger Visuals: the server every screen talks to.

One computer at the reception runs this program. Its own window is the reception desk. Phones, tablets and the
self check-in kiosk on the hotel's network open it in their browser after being paired once with a code.
"""
import io
import json
import os
import re
import secrets
import socket
import string
import sys
import threading
import time
import webbrowser
from datetime import date, datetime, timedelta
from functools import wraps

from flask import (Flask, Response, abort, g, jsonify, redirect, render_template, request,
                   send_file, session)

import core
import types
import hardware
import locks
import mrz
import payments
import siba
import emrtd

APP_VERSION = "0.3.0"

app = Flask(__name__, template_folder=os.path.join(core.RES_DIR, "templates"), static_folder=None)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Strict", MAX_CONTENT_LENGTH=40 * 1024 * 1024,
                  PERMANENT_SESSION_LIFETIME=timedelta(hours=14))

UPDATE_DIR = os.environ.get("HOTEL_DESK_UPDATE_DIR") or ""
if UPDATE_DIR and os.path.isdir(os.path.join(UPDATE_DIR, "templates")):
    from jinja2 import ChoiceLoader, FileSystemLoader
    app.jinja_loader = ChoiceLoader([FileSystemLoader(os.path.join(UPDATE_DIR, "templates")), app.jinja_loader])


@app.route("/static/<path:name>")
def static_files(name):
    """Files of an installed update come first, then the program's own."""
    from flask import send_from_directory
    for base in ([os.path.join(UPDATE_DIR, "static")] if UPDATE_DIR else []) + [os.path.join(core.RES_DIR, "static")]:
        if os.path.isfile(os.path.join(base, name)):
            return send_from_directory(base, name, max_age=0)
    abort(404)


ROLES = {"admin": 3, "reception": 2, "housekeeping": 1}
DEVICE_KINDS = ("reception", "staff_phone", "kiosk", "display")
CODE_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
DISPLAY = {}                                # display device id (or 'local') -> what the guest screen shows
DISPLAY_LOCK = threading.Lock()


def err(key, code=400, **extra):
    return jsonify(dict(error=key, **extra)), code


class Problem(Exception):
    def __init__(self, key, code=400, **extra):
        super().__init__(key)
        self.key, self.code, self.extra = key, code, extra


@app.errorhandler(Problem)
def _problem(e):
    return err(e.key, e.code, **e.extra)


@app.errorhandler(payments.PaymentError)
def _pay_problem(e):
    return err(str(e), 400)


def body():
    return request.get_json(silent=True) or {}


# ------------------------------------------------------------------ who is asking

def is_local():
    return (request.remote_addr or "") in ("127.0.0.1", "::1")


def current_device():
    """The reception window on this computer, or a paired device on the network. None for strangers."""
    if is_local() and not request.cookies.get("hd_dev"):
        return {"id": 0, "name": "This computer", "kind": "reception"}
    tok = request.cookies.get("hd_dev")
    if not tok:
        return None
    with core.db() as con:
        d = core.one(con.execute("SELECT * FROM devices WHERE token_hash=? AND active=1", (core.token_hash(tok),)))
    if d:
        if not d.get("last_seen") or d["last_seen"] < (datetime.now() - timedelta(minutes=2)).isoformat():
            with core.db(True) as con:
                con.execute("UPDATE devices SET last_seen=?, last_ip=? WHERE id=?", (core.now(), request.remote_addr, d["id"]))
    return d


def current_user():
    uid = session.get("uid")
    if not uid:
        return None
    s = core.get_settings()
    last = session.get("seen", 0)
    lock_min = int(s.get("staff_lock_minutes") or 0)
    if lock_min and time.time() - last > lock_min * 60:
        session.pop("uid", None)
        return None
    with core.db() as con:
        u = core.one(con.execute("SELECT id, name, role FROM users WHERE id=? AND active=1", (uid,)))
    if u:
        session["seen"] = time.time()
    return u


@app.before_request
def gate():
    if not app.secret_key:
        app.secret_key = core.secret_key()
    g.device = None
    g.user = None
    p = request.path
    if p.startswith("/static/") or p in ("/pair", "/api/pair", "/favicon.ico", "/api/ping"):
        return None
    if request.method in ("POST", "PUT", "DELETE", "PATCH") and request.headers.get("X-HD") != "1":
        return err("bad_request", 400)           # blocks forms posted from other web pages
    g.device = current_device()
    if not g.device:
        if p.startswith("/api/"):
            return err("device_not_paired", 401)
        return redirect("/pair")
    if not is_local() and not core.get_settings().get("lan_enabled", True):
        return err("lan_off", 403)
    g.user = current_user()
    m = _STAY_ACTION.match(p)
    if m and request.method in ("POST", "DELETE") and m.group(2) not in ("delete", "restore", "purge"):
        with core.db() as con:
            row = con.execute("SELECT status FROM stays WHERE id=?", (int(m.group(1)),)).fetchone()
        if row and row[0] == "deleted":
            return err("stay_deleted", 409)        # a booking in the bin is read only: restore it first
    return None


_STAY_ACTION = re.compile(r"^/api/stays/(\d+)/([a-z_]+)")


def staff(min_role="reception"):
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **k):
            if g.device["kind"] not in ("reception", "staff_phone"):
                return err("not_for_this_device", 403)
            if not g.user:
                return err("login", 401)
            if ROLES.get(g.user["role"], 0) < ROLES[min_role]:
                return err("not_allowed", 403)
            return fn(*a, **k)
        return wrapper
    return deco


def kiosk_only(fn):
    @wraps(fn)
    def wrapper(*a, **k):
        if g.device["kind"] not in ("kiosk", "reception"):
            return err("not_for_this_device", 403)
        return fn(*a, **k)
    return wrapper


def who():
    if g.user:
        return g.user["name"]
    return "guest@" + (g.device or {}).get("name", "?")


def log(con, action, entity="", entity_id=None, detail=""):
    core.audit(con, who(), action, entity, entity_id, detail, device=(g.device or {}).get("name", ""))


mailer = types.SimpleNamespace(MailError=core.MailError, configured=core.mail_configured, send=core.mail_send,
                               send_later=core.mail_send_later)


# ------------------------------------------------------------------ pages

@app.route("/")
def page_main():
    kind = g.device["kind"]
    if kind == "kiosk":
        return redirect("/kiosk")
    if kind == "display":
        return redirect("/display")
    return render_template("index.html", version=APP_VERSION, mode="desk")


@app.route("/m")
def page_mobile():
    if g.device["kind"] not in ("reception", "staff_phone"):
        return redirect("/")
    return render_template("index.html", version=APP_VERSION, mode="phone")


@app.route("/kiosk")
def page_kiosk():
    if g.device["kind"] not in ("kiosk", "reception"):
        return redirect("/")
    return render_template("kiosk.html", version=APP_VERSION)


@app.route("/display")
def page_display():
    return render_template("display.html", version=APP_VERSION)


@app.route("/pair")
def page_pair():
    return render_template("pair.html", version=APP_VERSION)


@app.route("/api/ping")
def ping():
    return jsonify(ok=True, version=APP_VERSION)


@app.after_request
def headers(resp):
    resp.headers["X-Frame-Options"] = "SAMEORIGIN"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "no-referrer"
    if request.path.startswith("/api/") or request.path in ("/", "/m", "/kiosk", "/display"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


# ------------------------------------------------------------------ pairing devices

@app.route("/api/pair", methods=["POST"])
def pair():
    if request.headers.get("X-HD") != "1":
        return err("bad_request")
    code = re.sub(r"\D", "", str(body().get("code", "")))
    screen = str(body().get("screen", ""))[:40]
    with core.db(True) as con:
        con.execute("DELETE FROM pairing WHERE expires < ?", (time.time(),))
        p = core.one(con.execute("SELECT * FROM pairing WHERE code=?", (code,)))
        if not p:
            time.sleep(1.0)                    # slows down guessing
            return err("pair_code_wrong", 403)
        con.execute("DELETE FROM pairing WHERE code=?", (code,))
        tok = secrets.token_urlsafe(32)
        cur = con.execute("INSERT INTO devices(name, kind, token_hash, created, last_seen, last_ip, screen) VALUES(?,?,?,?,?,?,?)",
                          (p["name"], p["kind"], core.token_hash(tok), core.now(), core.now(), request.remote_addr, screen))
        core.audit(con, "pairing", "device_paired", "device", cur.lastrowid, f"{p['kind']} {p['name']}",
                   device=request.remote_addr)
    resp = jsonify(ok=True, kind=p["kind"])
    resp.set_cookie("hd_dev", tok, max_age=10 * 365 * 86400, httponly=True, samesite="Strict")
    return resp


@app.route("/api/devices", methods=["GET", "POST"])
@staff("admin")
def devices():
    if request.method == "POST":
        kind = body().get("kind")
        if kind not in DEVICE_KINDS:
            raise Problem("bad_kind")
        name = (str(body().get("name") or "").strip() or kind)[:40]
        code = "".join(secrets.choice(string.digits) for _ in range(6))
        with core.db(True) as con:
            con.execute("INSERT OR REPLACE INTO pairing(code, kind, name, expires) VALUES(?,?,?,?)",
                        (code, kind, name, time.time() + 600))
            log(con, "pair_code_made", "device", None, f"{kind} {name}")
        return jsonify(code=code, url=f"http://{lan_ip()}:{port()}/pair", expires_in=600)
    with core.db() as con:
        ds = core.rows(con.execute("SELECT id, name, kind, created, last_seen, last_ip, screen, active FROM devices ORDER BY id DESC"))
    return jsonify(devices=ds, url=f"http://{lan_ip()}:{port()}/pair", lan=core.get_settings().get("lan_enabled"))


@app.route("/api/devices/<int:did>", methods=["DELETE"])
@staff("admin")
def device_remove(did):
    with core.db(True) as con:
        con.execute("UPDATE devices SET active=0 WHERE id=?", (did,))
        log(con, "device_removed", "device", did)
    return jsonify(ok=True)


def lan_ip():
    try:
        sck = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sck.connect(("10.255.255.255", 1))     # no packet is sent; this only picks the network card
        ip = sck.getsockname()[0]
        sck.close()
        return ip
    except OSError:
        return "127.0.0.1"


def port():
    return int(os.environ.get("HOTEL_DESK_PORT") or core.get_settings().get("port") or 8750)


# ------------------------------------------------------------------ setup, login, users

@app.route("/api/session")
def session_info():
    s = core.get_settings()
    with core.db() as con:
        has_users = con.execute("SELECT COUNT(*) FROM users WHERE active=1").fetchone()[0] > 0
    return jsonify(device=g.device and {k: g.device.get(k) for k in ("id", "name", "kind")}, user=g.user,
                   setup_done=bool(s.get("setup_done")) and has_users, has_users=has_users,
                   settings=core.public_settings(s) if g.user else {
                       k: s.get(k) for k in ("hotel_name", "lang", "kiosk_langs", "kiosk_idle_seconds", "currency",
                                             "date_format", "checkin_time", "checkout_time", "terms_text_pt",
                                             "terms_text_en", "staff_lock_minutes", "logo_set")},
                   version=APP_VERSION)


@app.route("/api/setup", methods=["POST"])
def first_setup():
    b = body()
    with core.db(True) as con:
        if con.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
            raise Problem("already_set_up", 409)
        if not is_local():
            raise Problem("setup_on_main_computer", 403)
        name, pin = str(b.get("name") or "").strip()[:40], str(b.get("pin") or "")
        if not name or not re.fullmatch(r"\d{4,8}", pin):
            raise Problem("pin_rules")
        con.execute("INSERT INTO users(name, role, pin_hash, created) VALUES(?,?,?,?)",
                    (name, "admin", core.hash_pin(pin), core.now()))
        core.save_settings(con, {k: v for k, v in (b.get("settings") or {}).items()})
        core.save_settings(con, {"setup_done": True})
        seed_catalog(con, b.get("settings", {}).get("lang") or "pt")
        log(con, "setup", "settings")
    return jsonify(ok=True)


@app.route("/api/login", methods=["POST"])
def login():
    if g.device["kind"] not in ("reception", "staff_phone"):
        return err("not_for_this_device", 403)
    pin = str(body().get("pin") or "")
    uid = body().get("user_id")
    key = f"fail_{request.remote_addr}"
    fails = LOGIN_FAILS.get(key, [])
    fails = [t for t in fails if time.time() - t < 300]
    if len(fails) >= 6:
        return err("too_many_tries", 429)
    with core.db() as con:
        users = core.rows(con.execute("SELECT * FROM users WHERE active=1" + (" AND id=?" if uid else ""),
                                      (uid,) if uid else ()))
    for u in users:
        if core.check_pin(pin, u["pin_hash"]):
            session.clear()
            session.permanent = True
            session["uid"], session["seen"] = u["id"], time.time()
            LOGIN_FAILS.pop(key, None)
            with core.db(True) as con:
                core.audit(con, u["name"], "login", device=g.device["name"])
            return jsonify(ok=True, user={"id": u["id"], "name": u["name"], "role": u["role"]})
    fails.append(time.time())
    LOGIN_FAILS[key] = fails
    time.sleep(0.6)
    return err("pin_wrong", 403)


LOGIN_FAILS = {}


@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify(ok=True)


@app.route("/api/users", methods=["GET", "POST"])
@staff("admin")
def users():
    if request.method == "POST":
        b = body()
        name, role, pin = str(b.get("name") or "").strip()[:40], b.get("role"), str(b.get("pin") or "")
        if role not in ROLES or not name:
            raise Problem("missing_fields")
        with core.db(True) as con:
            if b.get("id"):
                if pin and not re.fullmatch(r"\d{4,8}", pin):
                    raise Problem("pin_rules")
                if role != "admin" and _last_admin(con, b["id"]):
                    raise Problem("last_admin")
                con.execute("UPDATE users SET name=?, role=?, active=? WHERE id=?",
                            (name, role, 1 if b.get("active", True) else 0, b["id"]))
                if not b.get("active", True) and _last_admin(con, b["id"]):
                    raise Problem("last_admin")
                if pin:
                    if _pin_taken(con, pin, b["id"]):
                        raise Problem("pin_taken")
                    con.execute("UPDATE users SET pin_hash=? WHERE id=?", (core.hash_pin(pin), b["id"]))
                log(con, "user_changed", "user", b["id"], name)
            else:
                if not re.fullmatch(r"\d{4,8}", pin):
                    raise Problem("pin_rules")
                if _pin_taken(con, pin):
                    raise Problem("pin_taken")
                cur = con.execute("INSERT INTO users(name, role, pin_hash, created) VALUES(?,?,?,?)",
                                  (name, role, core.hash_pin(pin), core.now()))
                log(con, "user_added", "user", cur.lastrowid, name)
        return jsonify(ok=True)
    with core.db() as con:
        return jsonify(users=core.rows(con.execute("""SELECT id, name, role, active, created, badge_hash IS NOT NULL AS has_badge
                                                      FROM users ORDER BY name""")))


def _pin_taken(con, pin, uid=0):
    for u in con.execute("SELECT id, pin_hash FROM users WHERE active=1 AND id != ?", (uid or 0,)):
        if core.check_pin(pin, u["pin_hash"]):
            return True
    return False


def _last_admin(con, uid):
    others = con.execute("SELECT COUNT(*) FROM users WHERE role='admin' AND active=1 AND id != ?", (uid,)).fetchone()[0]
    return others == 0


@app.route("/api/users/list")
def users_for_login():
    """Names only, for the login screen of staff devices."""
    if g.device["kind"] not in ("reception", "staff_phone"):
        return err("not_for_this_device", 403)
    with core.db() as con:
        return jsonify(users=core.rows(con.execute("SELECT id, name FROM users WHERE active=1 ORDER BY name")))


# ------------------------------------------------------------------ settings

@app.route("/api/settings", methods=["GET", "POST"])
@staff("admin")
def settings_api():
    if request.method == "POST":
        b = dict(body())
        if b.get("ttlock_password"):
            b["ttlock_password_md5"] = locks.md5(b.pop("ttlock_password"))
        b.pop("ttlock_password", None)
        for k in ("port", "staff_lock_minutes", "kiosk_idle_seconds", "keep_doc_scans_days", "keep_siba_days",
                  "keep_guest_years", "keep_audit_years", "keep_signatures_years", "lock_code_length",
                  "tourist_tax_max_nights", "tourist_tax_min_age", "backup_keep", "smtp_port", "lock_low_battery"):
            if k in b:
                try:
                    b[k] = int(b[k])
                except (TypeError, ValueError):
                    raise Problem("number_needed", field=k)
        for k in ("tourist_tax_cents", "preauth_default_cents", "preauth_per_night_cents"):
            if k in b and not isinstance(b[k], int):
                b[k] = core.cents(b[k])
        if isinstance(b.get("ota_channels"), str):
            b["ota_channels"] = [x.strip().lower() for x in re.split(r"[,;]", b["ota_channels"]) if x.strip()][:10]
        if "booking_commission_pct" in b:
            try:
                b["booking_commission_pct"] = float(str(b["booking_commission_pct"]).replace(",", "."))
            except ValueError:
                raise Problem("number_needed", field="booking_commission_pct")
        for k in ("reception_open", "reception_close"):
            if k in b and not re.fullmatch(r"\d{2}:\d{2}", str(b[k] or "")):
                raise Problem("number_needed", field=k)
        if "keep_doc_scans_days" in b and b["keep_doc_scans_days"] < 0:
            raise Problem("number_needed", field="keep_doc_scans_days")
        if "lock_code_length" in b and not 4 <= b["lock_code_length"] <= 10:
            raise Problem("code_length")
        with core.db(True) as con:
            core.save_settings(con, b)
            log(con, "settings_saved", "settings", None, ",".join(sorted(k for k in b if k not in core.SECRET_KEYS)))
    return jsonify(settings=core.public_settings(core.get_settings()))


# ------------------------------------------------------------------ catalogue (price list)

CATEGORIES = ("minibar", "amenity", "service", "food", "damage", "fee")


def seed_catalog(con, lang):
    if con.execute("SELECT COUNT(*) FROM catalog").fetchone()[0]:
        return
    items = [
        ("minibar", "Água 0,5 L", "Water 0.5 L", "Eau 0,5 L", "Agua 0,5 L", 250, 13),
        ("minibar", "Refrigerante lata", "Soft drink can", "Soda canette", "Refresco lata", 300, 23),
        ("minibar", "Cerveja", "Beer", "Bière", "Cerveza", 350, 23),
        ("minibar", "Vinho (garrafa pequena)", "Wine (small bottle)", "Vin (petite bouteille)", "Vino (botella pequeña)", 900, 13),
        ("minibar", "Chocolate", "Chocolate", "Chocolat", "Chocolate", 250, 23),
        ("minibar", "Amendoins", "Peanuts", "Cacahuètes", "Cacahuetes", 300, 23),
        ("amenity", "Toalha de banho", "Bath towel", "Serviette de bain", "Toalla de baño", 2500, 23),
        ("amenity", "Toalha de rosto", "Hand towel", "Serviette", "Toalla de manos", 1200, 23),
        ("amenity", "Roupão", "Bathrobe", "Peignoir", "Albornoz", 6000, 23),
        ("amenity", "Secador de cabelo", "Hair dryer", "Sèche-cheveux", "Secador", 4000, 23),
        ("amenity", "Comando TV", "TV remote", "Télécommande TV", "Mando TV", 3000, 23),
        ("amenity", "Almofada extra", "Extra pillow", "Oreiller supplémentaire", "Almohada extra", 2500, 23),
        ("food", "Pequeno-almoço", "Breakfast", "Petit-déjeuner", "Desayuno", 1200, 13),
        ("service", "Lavandaria (peça)", "Laundry (item)", "Blanchisserie (pièce)", "Lavandería (prenda)", 500, 23),
        ("service", "Late check-out", "Late check-out", "Départ tardif", "Salida tardía", 2500, 6),
        ("service", "Cama extra", "Extra bed", "Lit supplémentaire", "Cama extra", 2500, 6),
        ("damage", "Limpeza extraordinária", "Extra cleaning", "Nettoyage extraordinaire", "Limpieza extraordinaria", 15000, 23),
        ("damage", "Fumar no quarto", "Smoking in the room", "Fumer dans la chambre", "Fumar en la habitación", 15000, 23),
        ("fee", "Cartão / chave perdida", "Lost key card", "Carte / clé perdue", "Tarjeta / llave perdida", 1000, 23),
    ]
    for i, (cat, pt, en, fr, es, price, vat) in enumerate(items, 1):
        con.execute("""INSERT INTO catalog(code, category, name_pt, name_en, name_fr, name_es, price_cents, vat_rate, unit)
                       VALUES(?,?,?,?,?,?,?,?,?)""", (f"{cat[:3].upper()}{i:03d}", cat, pt, en, fr, es, price, vat, "un"))


@app.route("/api/catalog", methods=["GET", "POST"])
def catalog():
    if request.method == "POST":
        return _catalog_save()
    with core.db() as con:
        items = core.rows(con.execute("SELECT * FROM catalog ORDER BY category, name_pt"))
    if not (g.user or g.device["kind"] in ("kiosk", "display")):
        return err("login", 401)
    if not g.user:
        items = [i for i in items if i["active"] and i["guest_visible"]]
    return jsonify(items=items, categories=CATEGORIES)


@staff("admin")
def _catalog_save():
    b = body()
    if b.get("category") not in CATEGORIES:
        raise Problem("bad_category")
    if not (b.get("name_pt") or b.get("name_en")):
        raise Problem("missing_fields")
    vals = (b.get("code") or "", b["category"], b.get("name_pt") or b.get("name_en"), b.get("name_en") or b.get("name_pt"),
            b.get("name_fr") or "", b.get("name_es") or "", core.cents(b.get("price")) if "price" in b else int(b.get("price_cents") or 0),
            float(b.get("vat_rate") if b.get("vat_rate") not in (None, "") else 23), b.get("unit") or "un",
            1 if b.get("guest_visible", True) else 0, 1 if b.get("active", True) else 0)
    with core.db(True) as con:
        if b.get("id"):
            con.execute("""UPDATE catalog SET code=?, category=?, name_pt=?, name_en=?, name_fr=?, name_es=?, price_cents=?,
                           vat_rate=?, unit=?, guest_visible=?, active=? WHERE id=?""", vals + (b["id"],))
            log(con, "catalog_changed", "catalog", b["id"], vals[2])
        else:
            cur = con.execute("""INSERT INTO catalog(code, category, name_pt, name_en, name_fr, name_es, price_cents,
                                 vat_rate, unit, guest_visible, active) VALUES(?,?,?,?,?,?,?,?,?,?,?)""", vals)
            log(con, "catalog_added", "catalog", cur.lastrowid, vals[2])
    return jsonify(ok=True)


@app.route("/api/catalog/export")
@staff("reception")
def catalog_export():
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Catalogo"
    cols = ["id", "code", "category", "name_pt", "name_en", "name_fr", "name_es", "price", "vat_rate", "unit",
            "guest_visible", "active"]
    ws.append(cols)
    with core.db() as con:
        for r in con.execute("SELECT * FROM catalog ORDER BY category, id"):
            r = dict(r)
            r["price"] = r["price_cents"] / 100
            ws.append([r.get(c) for c in cols])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name="HotelDesk_catalogo.xlsx")


@app.route("/api/catalog/import", methods=["POST"])
@staff("admin")
def catalog_import():
    from openpyxl import load_workbook
    f = request.files.get("file")
    if not f:
        raise Problem("no_file")
    try:
        ws = load_workbook(io.BytesIO(f.read()), data_only=True).active
    except Exception:
        raise Problem("not_excel")
    it = ws.iter_rows(values_only=True)
    head = [str(c or "").strip().lower() for c in next(it, [])]
    if "category" not in head or "price" not in head:
        raise Problem("excel_columns")
    added = changed = skipped = 0
    with core.db(True) as con:
        for row in it:
            r = dict(zip(head, row))
            if not any(row) or r.get("category") not in CATEGORIES or not (r.get("name_pt") or r.get("name_en")):
                skipped += 1
                continue
            vals = (str(r.get("code") or ""), r["category"], str(r.get("name_pt") or r.get("name_en")),
                    str(r.get("name_en") or r.get("name_pt")), str(r.get("name_fr") or ""), str(r.get("name_es") or ""),
                    core.cents(r.get("price")), float(r.get("vat_rate") or 23), str(r.get("unit") or "un"),
                    0 if str(r.get("guest_visible")) in ("0", "False", "no") else 1,
                    0 if str(r.get("active")) in ("0", "False", "no") else 1)
            rid = r.get("id")
            if rid and con.execute("SELECT 1 FROM catalog WHERE id=?", (rid,)).fetchone():
                con.execute("""UPDATE catalog SET code=?, category=?, name_pt=?, name_en=?, name_fr=?, name_es=?,
                               price_cents=?, vat_rate=?, unit=?, guest_visible=?, active=? WHERE id=?""", vals + (rid,))
                changed += 1
            else:
                con.execute("""INSERT INTO catalog(code, category, name_pt, name_en, name_fr, name_es, price_cents, vat_rate,
                               unit, guest_visible, active) VALUES(?,?,?,?,?,?,?,?,?,?,?)""", vals)
                added += 1
        log(con, "catalog_import", "catalog", None, f"+{added} ~{changed} skip {skipped}")
    return jsonify(added=added, changed=changed, skipped=skipped)


# ------------------------------------------------------------------ rooms

@app.route("/api/rooms", methods=["GET", "POST"])
def rooms():
    if request.method == "POST":
        return _room_save()
    if not g.user:
        return err("login", 401)
    with core.db() as con:
        rs = core.rows(con.execute("""SELECT r.*, t.name AS type_name, t.capacity, t.rate_cents AS type_rate
                                      FROM rooms r LEFT JOIN room_types t ON t.id=r.type_id
                                      WHERE r.active=1 ORDER BY r.floor, r.number"""))
        types = core.rows(con.execute("SELECT * FROM room_types WHERE active=1 ORDER BY name"))
        today = core.today()
        for r in rs:
            r["stay"] = core.one(con.execute("""SELECT s.id, s.code, s.status, s.arrival, s.departure,
                    (SELECT first_name || ' ' || last_name FROM guests WHERE id=s.main_guest_id) AS guest
                    FROM stays s WHERE s.room_id=? AND s.status='in' ORDER BY s.arrival LIMIT 1""", (r["id"],)))
            r["next"] = core.one(con.execute("""SELECT s.id, s.code, s.arrival, s.departure FROM stays s
                    WHERE s.room_id=? AND s.status='booked' AND s.departure > ? ORDER BY s.arrival LIMIT 1""", (r["id"], today)))
            r["items"] = room_standard_items(con, r)
            r["own_items"] = bool(con.execute("SELECT 1 FROM room_items WHERE room_id=? LIMIT 1", (r["id"],)).fetchone())
            r["open_requests"] = con.execute("SELECT COUNT(*) FROM requests WHERE room_id=? AND status='open'",
                                             (r["id"],)).fetchone()[0]
    return jsonify(rooms=rs, types=types)


@staff("admin")
def _room_save():
    b = body()
    number = str(b.get("number") or "").strip()[:12]
    if not number:
        raise Problem("missing_fields")
    with core.db(True) as con:
        dup = con.execute("SELECT id FROM rooms WHERE number=? AND id != ?", (number, b.get("id") or 0)).fetchone()
        if dup:
            raise Problem("room_number_exists")
        lp = b.get("lock_provider") or None
        if lp and lp not in locks.PROVIDERS:
            raise Problem("bad_kind")
        vals = (number, b.get("type_id") or None, str(b.get("floor") or "")[:8], str(b.get("lock_ref") or "")[:60],
                str(b.get("notes") or "")[:400], 1 if b.get("out_of_order") else 0, lp)
        if b.get("id"):
            con.execute("UPDATE rooms SET number=?, type_id=?, floor=?, lock_ref=?, notes=?, out_of_order=?, lock_provider=? WHERE id=?",
                        vals + (b["id"],))
            rid = b["id"]
        else:
            rid = con.execute("INSERT INTO rooms(number, type_id, floor, lock_ref, notes, out_of_order, lock_provider) VALUES(?,?,?,?,?,?,?)",
                              vals).lastrowid
        if isinstance(b.get("items"), list):            # this room's own equipment list (overrides its type)
            con.execute("DELETE FROM room_items WHERE room_id=?", (rid,))
            for it in b["items"]:
                if int(it.get("qty") or 0) > 0:
                    con.execute("INSERT INTO room_items(room_id, catalog_id, qty) VALUES(?,?,?)",
                                (rid, int(it["catalog_id"]), int(it["qty"])))
        log(con, "room_saved", "room", rid, number)
    return jsonify(ok=True, id=rid)


@app.route("/api/rooms/<int:rid>", methods=["DELETE"])
@staff("admin")
def room_remove(rid):
    with core.db(True) as con:
        if con.execute("SELECT 1 FROM stays WHERE room_id=? AND status IN ('booked','in')", (rid,)).fetchone():
            raise Problem("room_has_stays")
        con.execute("UPDATE rooms SET active=0 WHERE id=?", (rid,))
        log(con, "room_removed", "room", rid)
    return jsonify(ok=True)


@app.route("/api/rooms/<int:rid>/hk", methods=["POST"])
@staff("housekeeping")
def room_hk(rid):
    st = body().get("status")
    if st not in ("clean", "dirty", "inspected"):
        raise Problem("bad_status")
    with core.db(True) as con:
        con.execute("UPDATE rooms SET hk_status=? WHERE id=?", (st, rid))
        log(con, "room_hk", "room", rid, st)
    return jsonify(ok=True)


@app.route("/api/room_types", methods=["POST"])
@staff("admin")
def room_type_save():
    b = body()
    name = str(b.get("name") or "").strip()[:40]
    if not name:
        raise Problem("missing_fields")
    vals = (name, int(b.get("capacity") or 2), core.cents(b.get("rate")) if "rate" in b else int(b.get("rate_cents") or 0))
    with core.db(True) as con:
        if b.get("id"):
            con.execute("UPDATE room_types SET name=?, capacity=?, rate_cents=? WHERE id=?", vals + (b["id"],))
            tid = b["id"]
        else:
            tid = con.execute("INSERT INTO room_types(name, capacity, rate_cents) VALUES(?,?,?)", vals).lastrowid
        if isinstance(b.get("items"), list):
            con.execute("DELETE FROM room_items WHERE type_id=?", (tid,))
            for it in b["items"]:
                if int(it.get("qty") or 0) > 0:
                    con.execute("INSERT INTO room_items(type_id, catalog_id, qty) VALUES(?,?,?)",
                                (tid, int(it["catalog_id"]), int(it["qty"])))
        log(con, "room_type_saved", "room_type", tid, name)
    return jsonify(ok=True, id=tid)


def room_standard_items(con, room):
    """The room's own list when it has one, otherwise its type's list."""
    own = core.rows(con.execute("""SELECT ri.catalog_id, ri.qty, c.* FROM room_items ri JOIN catalog c ON c.id=ri.catalog_id
                                   WHERE ri.room_id=?""", (room["id"],)))
    if own:
        return own
    return core.rows(con.execute("""SELECT ri.catalog_id, ri.qty, c.* FROM room_items ri JOIN catalog c ON c.id=ri.catalog_id
                                    WHERE ri.type_id=?""", (room.get("type_id") or -1,)))


@app.route("/api/room_types/<int:tid>/items")
@staff("reception")
def room_type_items(tid):
    with core.db() as con:
        return jsonify(items=core.rows(con.execute(
            "SELECT catalog_id, qty FROM room_items WHERE type_id=?", (tid,))))


# ------------------------------------------------------------------ guests

GUEST_FIELDS = ("first_name", "last_name", "nationality", "birth_date", "birth_place", "sex", "residence_country",
                "residence_place", "address", "email", "phone", "nif", "lang", "doc_type", "doc_number", "doc_country",
                "doc_expiry", "doc_source", "consent_copy", "consent_marketing")


def clean_guest(b):
    out = {}
    for f in GUEST_FIELDS:
        if f not in b:
            continue
        v = b[f]
        if f in ("consent_copy", "consent_marketing"):
            out[f] = 1 if v else 0
        elif f in ("birth_date", "doc_expiry"):
            out[f] = core.parse_date(v) or None
        elif f in ("nationality", "residence_country", "doc_country"):
            c = mrz.normalize_country(str(v or ""))
            if v and not c:
                raise Problem("country_code", field=f)
            out[f] = c or None
        else:
            out[f] = str(v or "").strip()[:200] or None
    payments.refuse_card_numbers(*[v for v in out.values() if isinstance(v, str)])
    if out.get("birth_date") and out["birth_date"] > core.today():
        raise Problem("birth_in_future")
    return out


def save_guest(con, b, gid=None):
    data = clean_guest(b)
    if gid:
        if data:
            con.execute(f"UPDATE guests SET {', '.join(k + '=?' for k in data)}, updated=? WHERE id=?",
                        list(data.values()) + [core.now(), gid])
        return gid
    # same document already on file: reuse that guest instead of making a duplicate
    if data.get("doc_number") and data.get("doc_country"):
        r = con.execute("SELECT id FROM guests WHERE doc_number=? AND doc_country=? AND anonymized IS NULL",
                        (data["doc_number"], data["doc_country"])).fetchone()
        if r:
            if data:
                con.execute(f"UPDATE guests SET {', '.join(k + '=?' for k in data)}, updated=? WHERE id=?",
                            list(data.values()) + [core.now(), r[0]])
            return r[0]
    cols = list(data) + ["created", "updated"]
    cur = con.execute(f"INSERT INTO guests({', '.join(cols)}) VALUES({', '.join('?' * len(cols))})",
                      list(data.values()) + [core.now(), core.now()])
    return cur.lastrowid


@app.route("/api/guests")
@staff("reception")
def guests_search():
    q = f"%{(request.args.get('q') or '').strip()}%"
    with core.db() as con:
        gs = core.rows(con.execute("""SELECT id, first_name, last_name, nationality, birth_date, doc_type, doc_number,
                    email, phone FROM guests WHERE anonymized IS NULL AND (first_name || ' ' || last_name LIKE ?
                    OR doc_number LIKE ? OR email LIKE ? OR phone LIKE ?) ORDER BY updated DESC LIMIT 50""", (q, q, q, q)))
    return jsonify(guests=gs)


@app.route("/api/guests/<int:gid>", methods=["GET", "POST"])
@staff("reception")
def guest_one(gid):
    with core.db(request.method == "POST") as con:
        if request.method == "POST":
            save_guest(con, body(), gid)
            log(con, "guest_saved", "guest", gid)
        gst = core.one(con.execute("SELECT * FROM guests WHERE id=?", (gid,)))
        if not gst:
            raise Problem("not_found", 404)
        gst["files"] = core.rows(con.execute("SELECT id, kind, created, purged, stay_id FROM guest_files WHERE guest_id=? ORDER BY id DESC", (gid,)))
        gst["stays"] = core.rows(con.execute("""SELECT s.id, s.code, s.arrival, s.departure, s.status FROM stays s
                JOIN stay_guests sg ON sg.stay_id=s.id WHERE sg.guest_id=? ORDER BY s.arrival DESC""", (gid,)))
    return jsonify(guest=gst)


@app.route("/api/guests/<int:gid>/export")
@staff("admin")
def guest_export(gid):
    """Everything kept about one guest (RGPD right of access)."""
    with core.db() as con:
        gst = core.one(con.execute("SELECT * FROM guests WHERE id=?", (gid,)))
        if not gst:
            abort(404)
        stays = core.rows(con.execute("SELECT s.* FROM stays s JOIN stay_guests sg ON sg.stay_id=s.id WHERE sg.guest_id=? AND s.status != 'deleted'", (gid,)))
        for s in stays:
            s["charges"] = core.rows(con.execute("SELECT * FROM charges WHERE stay_id=?", (s["id"],)))
            s["payments"] = core.rows(con.execute("SELECT * FROM payments WHERE stay_id=?", (s["id"],)))
        files = core.rows(con.execute("SELECT kind, created, purged FROM guest_files WHERE guest_id=?", (gid,)))
    with core.db(True) as con:
        log(con, "guest_exported", "guest", gid)
    data = json.dumps({"guest": gst, "stays": stays, "files": files}, ensure_ascii=False, indent=2)
    return Response(data, mimetype="application/json",
                    headers={"Content-Disposition": f"attachment; filename=guest_{gid}.json"})


@app.route("/api/guests/<int:gid>/erase", methods=["POST"])
@staff("admin")
def guest_erase(gid):
    with core.db(True) as con:
        held = con.execute("""SELECT 1 FROM stays s JOIN stay_guests sg ON sg.stay_id=s.id WHERE sg.guest_id=?
                              AND (s.legal_hold=1 OR s.status IN ('booked','in'))""", (gid,)).fetchone()
        if held and not body().get("force"):
            raise Problem("guest_held")
        core.anonymize_guest(con, gid)
        log(con, "guest_erased", "guest", gid, body().get("reason", ""))
    return jsonify(ok=True)


@app.route("/api/files/<int:fid>")
@staff("reception")
def file_get(fid):
    with core.db() as con:
        f = core.one(con.execute("SELECT * FROM guest_files WHERE id=?", (fid,)))
    if not f or f["purged"]:
        abort(404)
    with core.db(True) as con:
        log(con, "file_viewed", "file", fid, f["kind"])
    return send_file(core.file_abs(f["path"]))


# ------------------------------------------------------------------ ID documents

@app.route("/api/id/mrz", methods=["POST"])
def id_mrz():
    if not (g.user or g.device["kind"] == "kiosk"):
        return err("login", 401)
    d = mrz.parse(body().get("text", ""))
    if d.get("ok"):
        d["chip"] = hardware.chip_plan(d)
    return jsonify(d)


@app.route("/api/id/photo", methods=["POST"])
def id_photo():
    if not (g.user or g.device["kind"] == "kiosk"):
        return err("login", 401)
    f = request.files.get("file")
    if not f:
        raise Problem("no_file")
    d = hardware.mrz_from_image(f.read())
    if d.get("ok"):
        d["chip"] = hardware.chip_plan(d)
    return jsonify(d)


def guest_from_mrz(d):
    return {"first_name": d.get("first_name", "").title(), "last_name": d.get("last_name", "").title(),
            "nationality": d.get("nationality"), "birth_date": d.get("birth_date"), "sex": d.get("sex"),
            "doc_type": d.get("doc_type"), "doc_number": d.get("doc_number"), "doc_country": d.get("issuer"),
            "doc_expiry": d.get("expiry"), "doc_source": "mrz" if d.get("valid_checksums") else "mrz_unchecked"}


@app.route("/api/hardware")
@staff("reception")
def hardware_api():
    return jsonify(hardware.summary())


# ------------------------------------------------------------------ stays (reservations and stays in the hotel)

def new_stay_code(con):
    """6 characters, at least one letter (so it can never be taken for a door code), no 0/O/1/I."""
    while True:
        c = "".join(secrets.choice(CODE_CHARS) for _ in range(6))
        if c.isdigit():
            continue
        if not con.execute("SELECT 1 FROM stays WHERE code=?", (c,)).fetchone():
            return c


def room_free(con, room_id, arrival, departure, ignore_stay=0):
    r = con.execute("""SELECT code FROM stays WHERE room_id=? AND id != ? AND status IN ('booked','in')
                       AND arrival < ? AND departure > ?""", (room_id, ignore_stay, departure, arrival)).fetchone()
    return None if not r else r[0]


def get_stay(con, sid):
    st = core.one(con.execute("SELECT * FROM stays WHERE id=?", (sid,)))
    if not st:
        raise Problem("not_found", 404)
    return st


@app.route("/api/stays", methods=["GET", "POST"])
@staff("reception")
def stays():
    if request.method == "POST":
        return _stay_save()
    a = request.args
    q = (a.get("q") or "").strip()
    status = a.get("status")
    day = a.get("day") or core.today()
    sql = """SELECT s.*, r.number AS room, g.first_name || ' ' || COALESCE(g.last_name,'') AS guest
             FROM stays s LEFT JOIN rooms r ON r.id=s.room_id LEFT JOIN guests g ON g.id=s.main_guest_id WHERE 1=1"""
    args = []
    if status == "deleted" and g.user["role"] != "admin":
        return err("not_allowed", 403)
    if status:
        sql += " AND s.status=?"
        args.append(status)
    else:
        sql += " AND s.status != 'deleted'"
    if q:
        sql += " AND (s.code LIKE ? OR g.first_name || ' ' || COALESCE(g.last_name,'') LIKE ? OR r.number=?)"
        args += [f"%{q}%", f"%{q}%", q]
    if a.get("view") == "arrivals":
        sql += " AND s.arrival=? AND s.status='booked'"
        args.append(day)
    elif a.get("view") == "departures":
        sql += " AND s.departure=? AND s.status='in'"
        args.append(day)
    elif a.get("view") == "inhouse":
        sql += " AND s.status='in'"
    sql += " ORDER BY s.arrival DESC, s.id DESC LIMIT 300"
    with core.db() as con:
        out = core.rows(con.execute(sql, args))
        for s in out:
            s["balance"] = payments.balance(con, s["id"])
    return jsonify(stays=out)


def _stay_save():
    b = body()
    arrival, departure = core.parse_date(b.get("arrival")), core.parse_date(b.get("departure"))
    if not arrival or not departure or departure <= arrival:
        raise Problem("dates_wrong")
    room_id = int(b["room_id"]) if b.get("room_id") else None
    payments.refuse_card_numbers(b.get("notes"))
    with core.db(True) as con:
        st = get_stay(con, b["id"]) if b.get("id") else None
        if st and st["status"] in ("out", "cancelled", "noshow", "deleted"):
            raise Problem("stay_closed")
        if st and st["status"] == "in" and st["arrival"] != arrival:
            raise Problem("arrival_fixed_after_checkin")
        if room_id:
            room = core.one(con.execute("SELECT * FROM rooms WHERE id=? AND active=1", (room_id,)))
            if not room:
                raise Problem("room_unknown")
            clash = room_free(con, room_id, arrival, departure, st["id"] if st else 0)
            if clash:
                raise Problem("room_taken", other=clash)
        rate = core.cents(b.get("rate")) if b.get("rate") not in (None, "") else None
        if rate is None and room_id:
            r = con.execute("SELECT t.rate_cents FROM rooms r LEFT JOIN room_types t ON t.id=r.type_id WHERE r.id=?",
                            (room_id,)).fetchone()
            rate = (r[0] or 0) if r else 0
        adults, children = max(1, int(b.get("adults") or 1)), max(0, int(b.get("children") or 0))
        ext_ref = str(b.get("ext_ref") or "").strip()[:40] or None
        payments.refuse_card_numbers(ext_ref)
        try:
            commission = float(str(b.get("commission_pct")).replace(",", ".")) if b.get("commission_pct") not in (None, "") else None
        except ValueError:
            raise Problem("missing_fields", field="commission_pct")
        if commission is not None and not 0 <= commission <= 50:
            raise Problem("missing_fields", field="commission_pct")
        ota_prepaid = 1 if b.get("ota_prepaid") else 0
        if st:
            if st["status"] == "in" and room_id != st["room_id"]:
                raise Problem("use_room_move")
            con.execute("""UPDATE stays SET room_id=?, arrival=?, departure=?, adults=?, children=?, rate_cents=?, source=?,
                           notes=?, ext_ref=?, commission_pct=?, ota_prepaid=?, updated=? WHERE id=?""",
                        (room_id, arrival, departure, adults, children, rate if rate is not None else st["rate_cents"],
                         b.get("source") or st["source"], b.get("notes"), ext_ref, commission, ota_prepaid, core.now(), st["id"]))
            sid = st["id"]
            if st["status"] == "in":
                sync_auto_charges(con, get_stay(con, sid))
                for k in core.rows(con.execute("SELECT * FROM keys WHERE stay_id=? AND status='active'", (sid,))):
                    con.execute("UPDATE keys SET error=? WHERE id=?", ("dates_changed_reissue", k["id"]))
            log(con, "stay_changed", "stay", sid, f"{arrival}..{departure} room {room_id}")
        else:
            gid = None
            if b.get("guest"):
                gid = save_guest(con, b["guest"])
            elif b.get("guest_id"):
                gid = int(b["guest_id"])
            code = new_stay_code(con)
            sid = con.execute("""INSERT INTO stays(code, room_id, status, arrival, departure, adults, children, rate_cents,
                                 source, notes, main_guest_id, ext_ref, commission_pct, ota_prepaid, created, updated)
                                 VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                              (code, room_id, "booked", arrival, departure, adults, children, rate or 0,
                               b.get("source") or "direct", b.get("notes"), gid, ext_ref, commission, ota_prepaid,
                               core.now(), core.now())).lastrowid
            if gid:
                con.execute("INSERT OR IGNORE INTO stay_guests(stay_id, guest_id) VALUES(?,?)", (sid, gid))
                siba.ensure_rows(con, get_stay(con, sid))
            log(con, "stay_created", "stay", sid, code)
        ota_sync(con, core.get_settings(con), get_stay(con, sid))
    return jsonify(ok=True, id=sid)


@app.route("/api/stays/<int:sid>")
@staff("reception")
def stay_detail(sid):
    with core.db() as con:
        return jsonify(stay=stay_full(con, sid))


def stay_full(con, sid):
    st = get_stay(con, sid)
    st["room"] = core.one(con.execute("SELECT r.*, t.name AS type_name FROM rooms r LEFT JOIN room_types t ON t.id=r.type_id WHERE r.id=?",
                                      (st["room_id"],))) if st["room_id"] else None
    st["guests"] = core.rows(con.execute("""SELECT g.*, sg.is_minor FROM guests g JOIN stay_guests sg ON sg.guest_id=g.id
                                            WHERE sg.stay_id=? ORDER BY (g.id = ?) DESC, g.id""", (sid, st["main_guest_id"] or 0)))
    for gu in st["guests"]:
        gu["foreign"] = siba.is_reportable(gu)
        gu["siba_missing"] = siba.guest_problems(gu, st) if gu["foreign"] else []
        gu["files"] = core.rows(con.execute("SELECT id, kind, created, purged FROM guest_files WHERE guest_id=? AND stay_id=?",
                                            (gu["id"], sid)))
    st["keys"] = core.rows(con.execute("SELECT * FROM keys WHERE stay_id=? ORDER BY id DESC", (sid,)))
    st["charges"] = core.rows(con.execute("SELECT * FROM charges WHERE stay_id=? ORDER BY day, id", (sid,)))
    st["payments"] = core.rows(con.execute("SELECT * FROM payments WHERE stay_id=? ORDER BY id", (sid,)))
    st["checklists"] = core.rows(con.execute("SELECT * FROM checklists WHERE stay_id=? ORDER BY id", (sid,)))
    for c in st["checklists"]:
        c["lines"] = core.rows(con.execute("SELECT * FROM checklist_lines WHERE checklist_id=? ORDER BY category, name", (c["id"],)))
    st["requests"] = core.rows(con.execute("""SELECT q.*, c.name_pt, c.name_en FROM requests q LEFT JOIN catalog c ON c.id=q.catalog_id
                                              WHERE q.stay_id=? ORDER BY q.id DESC""", (sid,)))
    st["siba"] = core.rows(con.execute("SELECT * FROM siba WHERE stay_id=?", (sid,)))
    st["balance"] = payments.balance(con, sid)
    st["nights"] = core.nights(st["arrival"], st["departure"])
    st["files"] = core.rows(con.execute("SELECT id, kind, created, purged FROM guest_files WHERE stay_id=? AND kind IN ('signature','damage')", (sid,)))
    return st


def booked_placeholder(con, sid, data):
    """The guest typed at booking time (name only, no document) that this scan belongs to: same last name once
    accents and hyphens are ignored, and the first name matches or there is only one such guest."""
    if not data.get("last_name"):
        return None, data
    cands = [dict(r) for r in con.execute("""SELECT g.* FROM guests g JOIN stay_guests sg ON sg.guest_id=g.id
                                             WHERE sg.stay_id=? AND (g.doc_number IS NULL OR g.doc_number='')""", (sid,))]
    same = [c for c in cands if norm_name(c["last_name"]) == norm_name(data["last_name"])]
    first = [c for c in same if norm_name(c["first_name"]).split(" ")[:1] == norm_name(data.get("first_name")).split(" ")[:1]]
    pick = first[0] if len(first) == 1 else (same[0] if len(same) == 1 else None)
    if not pick:
        return None, data
    data = dict(data)
    if norm_name(pick["last_name"]) == norm_name(data.get("last_name")):
        data.pop("last_name", None)          # keep the name as typed, with its accents
    if norm_name(pick["first_name"]) == norm_name(data.get("first_name")):
        data.pop("first_name", None)
    return pick["id"], data


@app.route("/api/stays/<int:sid>/guests", methods=["POST"])
@staff("reception")
def stay_add_guest(sid):
    """Adds or updates a guest on the stay. With 'mrz', the document data come from the scanner."""
    b = body()
    data = dict(b.get("guest") or {})
    if b.get("mrz"):
        d = mrz.parse(b["mrz"])
        if not d.get("ok"):
            raise Problem("mrz_unreadable")
        data = {**guest_from_mrz(d), **{k: v for k, v in data.items() if v}}
    with core.db(True) as con:
        st = get_stay(con, sid)
        if st["status"] in ("out", "cancelled", "noshow"):
            raise Problem("stay_closed")
        target = int(b["guest_id"]) if b.get("guest_id") else None
        if not target and b.get("mrz"):
            target, data = booked_placeholder(con, sid, data)
        if target and data.get("doc_number"):
            other = con.execute("SELECT id FROM guests WHERE doc_number=? AND doc_country=? AND id != ? AND anonymized IS NULL",
                                (data["doc_number"], data.get("doc_country"), target)).fetchone()
            if other:                          # this document already belongs to a known guest: use that record
                con.execute("DELETE FROM stay_guests WHERE stay_id=? AND guest_id=?", (sid, target))
                if st["main_guest_id"] == target:
                    con.execute("UPDATE stays SET main_guest_id=? WHERE id=?", (other[0], sid))
                    st = get_stay(con, sid)
                target = other[0]
        gid = save_guest(con, data, target)
        gst = core.one(con.execute("SELECT * FROM guests WHERE id=?", (gid,)))
        minor = 0
        age = core.age_on(gst.get("birth_date"), st["arrival"])
        if age is not None and age < 18:
            minor = 1
        con.execute("INSERT INTO stay_guests(stay_id, guest_id, is_minor) VALUES(?,?,?) ON CONFLICT(stay_id, guest_id) DO UPDATE SET is_minor=excluded.is_minor",
                    (sid, gid, minor))
        if not st["main_guest_id"] and not minor:
            con.execute("UPDATE stays SET main_guest_id=? WHERE id=?", (gid, sid))
        if b.get("main") and not minor:
            con.execute("UPDATE stays SET main_guest_id=? WHERE id=?", (gid, sid))
        siba.ensure_rows(con, get_stay(con, sid))
        if st["status"] == "in":
            sync_auto_charges(con, get_stay(con, sid))
        log(con, "guest_on_stay", "stay", sid, f"guest {gid}")
    return jsonify(ok=True, guest_id=gid)


@app.route("/api/stays/<int:sid>/guests/<int:gid>", methods=["DELETE"])
@staff("reception")
def stay_remove_guest(sid, gid):
    with core.db(True) as con:
        st = get_stay(con, sid)
        con.execute("DELETE FROM stay_guests WHERE stay_id=? AND guest_id=?", (sid, gid))
        con.execute("DELETE FROM siba WHERE stay_id=? AND guest_id=? AND status IN ('expected','pending')", (sid, gid))
        if st["main_guest_id"] == gid:
            r = con.execute("SELECT guest_id FROM stay_guests WHERE stay_id=? AND is_minor=0 LIMIT 1", (sid,)).fetchone()
            con.execute("UPDATE stays SET main_guest_id=? WHERE id=?", (r[0] if r else None, sid))
        if st["status"] == "in":
            sync_auto_charges(con, get_stay(con, sid))
        log(con, "guest_off_stay", "stay", sid, f"guest {gid}")
    return jsonify(ok=True)


@app.route("/api/stays/<int:sid>/file", methods=["POST"])
@staff("housekeeping")
def stay_file(sid):
    """Scan or photo of an ID (only with the guest's consent), a damage photo, a signature.
    Housekeeping may add damage photos only (taken in the room during the room check)."""
    kind = request.form.get("kind", "")
    if kind not in ("doc_front", "doc_back", "damage", "signature", "other"):
        raise Problem("bad_kind")
    if kind != "damage" and ROLES.get(g.user["role"], 0) < ROLES["reception"]:
        return err("not_allowed", 403)
    f = request.files.get("file")
    if not f:
        raise Problem("no_file")
    raw = f.read()
    ext = os.path.splitext(f.filename or "")[1].lstrip(".") or "jpg"
    gid = int(request.form.get("guest_id") or 0)
    with core.db(True) as con:
        st = get_stay(con, sid)
        gid = gid or st["main_guest_id"]
        gst = core.one(con.execute("SELECT * FROM guests WHERE id=?", (gid,))) if gid else None
        if not gst:
            raise Problem("guest_needed")
        if kind.startswith("doc_") and not gst["consent_copy"]:
            raise Problem("copy_needs_consent")
        fid, rel = core.store_file(con, gst, sid, kind, raw, ext)
        if kind == "signature":
            con.execute("UPDATE stays SET signature_file=? WHERE id=?", (rel, sid))
        log(con, "file_added", "stay", sid, kind)
    return jsonify(ok=True, id=fid)


# ------------------------------------------------------------------ charges and room nights

def sync_auto_charges(con, st):
    """Room nights and tourist tax follow the stay's dates, rate and guests. Lines voided by hand stay voided."""
    s = core.get_settings(con)
    voided_days = {r["day"] for r in con.execute(
        "SELECT day FROM charges WHERE stay_id=? AND source='auto' AND kind='room' AND voided IS NOT NULL", (st["id"],))}
    voided_tax = {r["description"] for r in con.execute(
        "SELECT description FROM charges WHERE stay_id=? AND source='auto' AND kind='tax' AND voided IS NOT NULL", (st["id"],))}
    con.execute("DELETE FROM charges WHERE stay_id=? AND source='auto' AND voided IS NULL", (st["id"],))
    d = date.fromisoformat(st["arrival"])
    end = date.fromisoformat(st["departure"])
    room_no = ""
    if st.get("room_id"):
        r = con.execute("SELECT number FROM rooms WHERE id=?", (st["room_id"],)).fetchone()
        room_no = r[0] if r else ""
    while d < end:
        if d.isoformat() not in voided_days:
            con.execute("""INSERT INTO charges(stay_id, day, description, qty, unit_cents, vat_rate, kind, source, created)
                           VALUES(?,?,?,?,?,?,?,?,?)""",
                        (st["id"], d.isoformat(), f"Alojamento / Room {room_no} {d.strftime('%d/%m')}", 1, st["rate_cents"],
                         float(s.get("room_vat", 6)), "room", "auto", core.now()))
        d += timedelta(days=1)
    if s.get("tourist_tax_on"):
        n = min(core.nights(st["arrival"], st["departure"]), int(s.get("tourist_tax_max_nights") or 7))
        for gu in core.rows(con.execute("SELECT g.* FROM guests g JOIN stay_guests sg ON sg.guest_id=g.id WHERE sg.stay_id=?", (st["id"],))):
            age = core.age_on(gu.get("birth_date"), st["arrival"])
            if age is not None and age < int(s.get("tourist_tax_min_age") or 0):
                continue
            desc = f"Taxa turística / Tourist tax: {gu.get('first_name') or ''} {gu.get('last_name') or ''}".strip()
            if n and desc not in voided_tax:
                con.execute("""INSERT INTO charges(stay_id, day, description, qty, unit_cents, vat_rate, kind, source, created)
                               VALUES(?,?,?,?,?,?,?,?,?)""",
                            (st["id"], st["arrival"], desc, n, int(s.get("tourist_tax_cents") or 0),
                             float(s.get("tourist_tax_vat") or 0), "tax", "auto", core.now()))


@app.route("/api/stays/<int:sid>/charges", methods=["POST"])
@staff("reception")
def charge_add(sid):
    b = body()
    payments.refuse_card_numbers(b.get("description"))
    with core.db(True) as con:
        st = get_stay(con, sid)
        if st["status"] in ("cancelled",):
            raise Problem("stay_closed")
        item = core.one(con.execute("SELECT * FROM catalog WHERE id=?", (b["catalog_id"],))) if b.get("catalog_id") else None
        qty = float(b.get("qty") or 1)
        if qty <= 0 or qty > 999:
            raise Problem("qty_wrong")
        unit = core.cents(b["price"]) if b.get("price") not in (None, "") else (item["price_cents"] if item else 0)
        desc = (b.get("description") or (item and (item["name_pt"] + (" / " + item["name_en"] if item["name_en"] != item["name_pt"] else ""))) or "").strip()
        if not desc:
            raise Problem("missing_fields")
        after = 1 if st["status"] == "out" else 0
        if after and not st["card_on_file_consent"] and not b.get("confirm_no_consent"):
            raise Problem("no_card_consent")
        kind = b.get("kind") or (item["category"] if item and item["category"] in ("minibar", "damage") else "extra")
        cid = con.execute("""INSERT INTO charges(stay_id, day, catalog_id, description, qty, unit_cents, vat_rate, kind,
                             source, by_user, after_departure, created) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                          (sid, core.today(), item and item["id"], desc[:200], qty, unit,
                           float(b["vat_rate"]) if b.get("vat_rate") not in (None, "") else (item["vat_rate"] if item else 23),
                           kind, b.get("source") or "staff", who(), after, core.now())).lastrowid
        log(con, "charge_added", "stay", sid, f"{desc} x{qty} {unit}")
    return jsonify(ok=True, id=cid)


@app.route("/api/charges/<int:cid>/void", methods=["POST"])
@staff("reception")
def charge_void(cid):
    reason = str(body().get("reason") or "").strip()
    if len(reason) < 3:
        raise Problem("reason_needed")
    with core.db(True) as con:
        c = core.one(con.execute("SELECT * FROM charges WHERE id=?", (cid,)))
        if not c or c["voided"]:
            raise Problem("not_found", 404)
        st = get_stay(con, c["stay_id"])
        if st["external_invoice"]:
            raise Problem("already_invoiced")
        con.execute("UPDATE charges SET voided=?, void_reason=? WHERE id=?", (core.now(), reason[:200], cid))
        log(con, "charge_voided", "stay", c["stay_id"], f"{c['description']}: {reason}")
    return jsonify(ok=True)


# ------------------------------------------------------------------ payments and guarantees

@app.route("/api/stays/<int:sid>/payments", methods=["POST"])
@staff("reception")
def payment_add(sid):
    """kind: preauth (guarantee), payment, refund, capture (of a preauth), release (of a preauth)."""
    b = body()
    kind = b.get("kind")
    if kind not in ("preauth", "payment", "refund", "capture", "release"):
        raise Problem("bad_kind")
    payments.refuse_card_numbers(b.get("note"), b.get("auth_code"), b.get("provider_ref"))
    amount = core.cents(b.get("amount"))
    l4 = payments.last4(b.get("card_last4"))
    with core.db(True) as con:
        get_stay(con, sid)
        if kind in ("capture", "release"):
            pa = core.one(con.execute("SELECT * FROM payments WHERE id=? AND stay_id=? AND kind='preauth'", (b.get("preauth_id"), sid)))
            if not pa or pa["status"] != "held":
                raise Problem("preauth_not_held")
            if kind == "capture":
                if amount <= 0 or amount > pa["amount_cents"]:
                    raise Problem("capture_over_hold")
                con.execute("UPDATE payments SET status='captured' WHERE id=?", (pa["id"],))
                con.execute("""INSERT INTO payments(stay_id, kind, method, amount_cents, card_brand, card_last4, provider,
                               provider_ref, auth_code, status, by_user, created, note) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                            (sid, "capture", "card", amount, pa["card_brand"], pa["card_last4"], pa["provider"],
                             pa["provider_ref"], pa["auth_code"], "done", who(), core.now(), b.get("note")))
            else:
                con.execute("UPDATE payments SET status='released' WHERE id=?", (pa["id"],))
            log(con, f"preauth_{kind}", "stay", sid, f"{amount}")
            return jsonify(ok=True)
        if amount <= 0:
            raise Problem("amount_needed")
        method = b.get("method") or "card"
        if method not in ("card", "cash", "mbway", "transfer", "multibanco", "other"):
            raise Problem("bad_method")
        expires = core.parse_date(b.get("expires")) or None
        if kind == "preauth" and not expires:
            expires = (date.today() + timedelta(days=7)).isoformat()   # typical hold life; check with the bank
        status = "held" if kind == "preauth" else "done"
        con.execute("""INSERT INTO payments(stay_id, kind, method, amount_cents, card_brand, card_last4, provider, provider_ref,
                       auth_code, status, expires, by_user, created, note) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (sid, kind, method, amount, (b.get("card_brand") or "")[:20], l4, b.get("provider") or "manual",
                     (b.get("provider_ref") or "")[:80], (b.get("auth_code") or "")[:30], status, expires, who(), core.now(),
                     (b.get("note") or "")[:200]))
        if b.get("card_on_file_consent"):
            con.execute("UPDATE stays SET card_on_file_consent=? WHERE id=?", (core.now(), sid))
        log(con, f"payment_{kind}", "stay", sid, f"{method} {amount}")
    return jsonify(ok=True)


@app.route("/api/stays/<int:sid>/terminal", methods=["POST"])
@staff("reception")
def terminal(sid):
    """Stripe Terminal: start a guarantee on the reader, check it, capture, or cancel."""
    s = core.get_settings()
    p = payments.provider(s)
    if not p:
        raise Problem("no_terminal")
    action = body().get("action")
    with core.db(True) as con:
        st = get_stay(con, sid)
        if action == "preauth":
            amount = core.cents(body().get("amount")) or int(s.get("preauth_default_cents") or 0)
            r = p.preauth(amount, st["code"])
            con.execute("""INSERT INTO payments(stay_id, kind, method, amount_cents, provider, provider_ref, status, by_user, created)
                           VALUES(?,?,?,?,?,?,?,?,?)""", (sid, "preauth", "card", amount, "stripe", r["provider_ref"],
                                                          "waiting", who(), core.now()))
            if body().get("card_on_file_consent"):
                con.execute("UPDATE stays SET card_on_file_consent=? WHERE id=?", (core.now(), sid))
            log(con, "terminal_preauth", "stay", sid, r["provider_ref"])
            return jsonify(r)
        pa = core.one(con.execute("SELECT * FROM payments WHERE id=? AND stay_id=? AND provider='stripe'", (body().get("payment_id"), sid)))
        if not pa:
            raise Problem("not_found", 404)
        if action == "check":
            r = p.status(pa["provider_ref"])
            if r["status"] == "requires_capture":
                exp = datetime.fromtimestamp(r["capture_before"]).date().isoformat() if r.get("capture_before") else None
                con.execute("UPDATE payments SET status='held', card_brand=?, card_last4=?, expires=?, amount_cents=? WHERE id=?",
                            (r["brand"], r["last4"], exp, r.get("amount") or pa["amount_cents"], pa["id"]))
            elif r["status"] == "canceled":
                con.execute("UPDATE payments SET status='released' WHERE id=?", (pa["id"],))
            return jsonify(r)
        if action == "capture":
            amount = core.cents(body().get("amount"))
            p.capture(pa["provider_ref"], amount)
            con.execute("UPDATE payments SET status='captured' WHERE id=?", (pa["id"],))
            con.execute("""INSERT INTO payments(stay_id, kind, method, amount_cents, card_brand, card_last4, provider, provider_ref,
                           status, by_user, created) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                        (sid, "capture", "card", amount, pa["card_brand"], pa["card_last4"], "stripe", pa["provider_ref"],
                         "done", who(), core.now()))
            log(con, "terminal_capture", "stay", sid, str(amount))
            return jsonify(ok=True)
        if action == "cancel":
            p.cancel(pa["provider_ref"])
            con.execute("UPDATE payments SET status='released' WHERE id=?", (pa["id"],))
            log(con, "terminal_cancel", "stay", sid, pa["provider_ref"])
            return jsonify(ok=True)
    raise Problem("bad_action")


@app.route("/api/stays/<int:sid>/paylink", methods=["POST"])
@staff("reception")
def paylink(sid):
    """Payment link (MB WAY, Multibanco, card) shown as a QR code: create it, or check whether it was paid."""
    s = core.get_settings()
    p = payments.StripeLink(s)
    b = body()
    with core.db(True) as con:
        st = get_stay(con, sid)
        if b.get("action") == "check":
            row = core.one(con.execute("SELECT * FROM payments WHERE id=? AND stay_id=? AND provider='stripe_link'", (b.get("payment_id"), sid)))
            if not row:
                raise Problem("not_found", 404)
            r = p.status(row["provider_ref"])
            if r["paid"] and row["status"] != "done":
                con.execute("UPDATE payments SET status='done', amount_cents=? WHERE id=?", (r["amount"] or row["amount_cents"], row["id"]))
                log(con, "paylink_paid", "stay", sid, row["provider_ref"])
            elif r["status"] == "expired" and row["status"] == "waiting":
                con.execute("UPDATE payments SET status='expired' WHERE id=?", (row["id"],))
            return jsonify(r)
        amount = core.cents(b.get("amount"))
        if amount <= 0:
            raise Problem("amount_needed")
        main = core.one(con.execute("SELECT * FROM guests WHERE id=?", (st["main_guest_id"],))) or {}
        r = p.create(amount, st["code"], f"{s.get('hotel_name') or 'Hotel'} · {st['code']}", main.get("email") or "")
        con.execute("""INSERT INTO payments(stay_id, kind, method, amount_cents, provider, provider_ref, status, by_user, created, note)
                       VALUES(?,?,?,?,?,?,?,?,?,?)""", (sid, "payment", "link", amount, "stripe_link", r["provider_ref"], "waiting",
                                                       who(), core.now(), r["url"]))
        log(con, "paylink_created", "stay", sid, str(amount))
    if b.get("send_email"):
        if not main.get("email"):
            raise Problem("guest_without_email")
        if not mailer.configured(s):
            raise Problem("email_not_configured")
        hotel = s.get("hotel_name") or "Hotel"
        mailer.send_later(s, main["email"], f"{hotel} · {st['code']}: {core.money(amount)}",
                          f"{hotel}\n\nPagamento de {core.money(amount)} (estadia {st['code']}), por MB WAY, Multibanco ou cartão:\n"
                          f"{r['url']}\n\nPayment of {core.money(amount)} (stay {st['code']}) by MB WAY, Multibanco or card:\n{r['url']}",
                          stay_id=sid, what="payment_link")
        r["emailed"] = main["email"]
    return jsonify(r)


@app.route("/api/qr.svg")
def qr_svg():
    """QR code of a text (payment link, booking code), drawn here so nothing leaves the hotel."""
    try:
        import segno
    except ImportError:                      # an UPDATE zip over a program built before V0.2.0: the Setup brings segno
        raise Problem("needs_setup", 501)
    t = (request.args.get("t") or "")[:600]
    if not t:
        abort(400)
    buf = io.BytesIO()
    segno.make(t, error="m").save(buf, kind="svg", scale=8, border=2, dark="#000000", light="#ffffff")
    return Response(buf.getvalue(), mimetype="image/svg+xml")


@app.route("/api/id/chip", methods=["POST"])
def id_chip():
    """Reads the chip of the passport / residence permit on the NFC reader of this computer.
    Key: the MRZ just scanned, or the document data already saved for a guest (guest_id).
    The photo is only shown, to compare with the guest's face; it is not stored."""
    if not (g.user or g.device["kind"] == "kiosk"):
        return err("login", 401)
    if not is_local():
        raise Problem("reader_on_main_computer", 403)
    import base64
    b = body()
    gst = None
    try:
        if b.get("guest_id"):
            with core.db() as con:
                gst = core.one(con.execute("SELECT * FROM guests WHERE id=?", (int(b["guest_id"]),)))
            if not gst or not (gst.get("doc_number") and gst.get("birth_date") and gst.get("doc_expiry")):
                return jsonify(ok=False, error="doc_data_needed")
            r = emrtd.read_chip(emrtd.bac_key_from_fields(gst["doc_number"], gst["birth_date"], gst["doc_expiry"]),
                                int(b.get("reader") or 0))
            c = r["chip"]
            r["ok"] = True
            r["matches"] = bool(c.get("ok")) and c.get("doc_number") == gst["doc_number"] and c.get("birth_date") == gst["birth_date"]
        else:
            r = emrtd.read_document(b.get("mrz") or "", int(b.get("reader") or 0))
    except emrtd.ChipError as e:
        return jsonify(ok=False, error=str(e))
    if r.get("photo"):
        r["photo"] = "data:image/jpeg;base64," + base64.b64encode(r["photo"]).decode()
    chip = r.pop("chip", None) or {}
    r["chip_data"] = {k: chip.get(k) for k in ("first_name", "last_name", "doc_number", "nationality", "birth_date", "expiry")}
    with core.db(True) as con:
        if gst and r["matches"]:
            con.execute("UPDATE guests SET doc_source='chip', updated=? WHERE id=?", (core.now(), gst["id"]))
        log(con, "chip_read", "guest" if gst else "id", gst["id"] if gst else None, "match" if r["matches"] else "MISMATCH")
    return jsonify(r)


# ------------------------------------------------------------------ planning (rooms x days)

@app.route("/api/planning")
@staff("reception")
def planning():
    start = core.parse_date(request.args.get("from")) or core.today()
    days = max(7, min(62, int(request.args.get("days") or 14)))
    end = (date.fromisoformat(start) + timedelta(days=days)).isoformat()
    with core.db() as con:
        rooms_ = core.rows(con.execute("""SELECT r.id, r.number, r.floor, r.hk_status, r.out_of_order, t.name AS type_name
                                          FROM rooms r LEFT JOIN room_types t ON t.id=r.type_id WHERE r.active=1 ORDER BY r.floor, r.number"""))
        st = core.rows(con.execute("""SELECT s.id, s.code, s.room_id, s.arrival, s.departure, s.status, s.adults, s.children,
                    g.first_name || ' ' || COALESCE(g.last_name,'') AS guest FROM stays s LEFT JOIN guests g ON g.id=s.main_guest_id
                    WHERE s.status IN ('booked','in','out') AND s.arrival < ? AND s.departure > ?""", (end, start)))
        unassigned = core.rows(con.execute("""SELECT s.id, s.code, s.arrival, s.departure, g.first_name || ' ' || COALESCE(g.last_name,'') AS guest
                    FROM stays s LEFT JOIN guests g ON g.id=s.main_guest_id WHERE s.status='booked' AND s.room_id IS NULL
                    AND s.departure > ? ORDER BY s.arrival""", (start,)))
    return jsonify({"from": start, "days": days, "rooms": rooms_, "stays": st, "unassigned": unassigned, "today": core.today()})


# ------------------------------------------------------------------ room checklists (equipment and minibar)

def open_checklist(con, st, phase, by_guest=False):
    """Check-in: the room's standard list (what must be there). Check-out and inspection: what should be there now,
    i.e. the check-in count plus what was brought during the stay (extra towels...), minus what was charged."""
    existing = core.one(con.execute("SELECT * FROM checklists WHERE stay_id=? AND phase=? AND closed IS NULL", (st["id"], phase)))
    if existing:
        return existing["id"]
    room = core.one(con.execute("SELECT * FROM rooms WHERE id=?", (st["room_id"],)))
    cid = con.execute("INSERT INTO checklists(stay_id, room_id, phase, by_user, by_guest, created) VALUES(?,?,?,?,?,?)",
                      (st["id"], st["room_id"], phase, who(), 1 if by_guest else 0, core.now())).lastrowid
    expected = {}
    if phase == "checkin":
        for it in room_standard_items(con, room):
            expected[it["catalog_id"]] = it["qty"]
    else:
        base = core.one(con.execute("SELECT * FROM checklists WHERE stay_id=? AND phase='checkin' ORDER BY id DESC LIMIT 1", (st["id"],)))
        if base:
            for ln in con.execute("SELECT catalog_id, COALESCE(counted, expected) AS n FROM checklist_lines WHERE checklist_id=?", (base["id"],)):
                if ln["catalog_id"]:
                    expected[ln["catalog_id"]] = ln["n"]
        else:
            for it in room_standard_items(con, room):
                expected[it["catalog_id"]] = it["qty"]
        for rq in con.execute("""SELECT q.catalog_id, q.qty FROM requests q JOIN catalog c ON c.id=q.catalog_id
                                 WHERE q.stay_id=? AND q.status='done' AND c.category IN ('amenity','minibar')""", (st["id"],)):
            expected[rq["catalog_id"]] = expected.get(rq["catalog_id"], 0) + rq["qty"]
        if phase == "inspection":
            prev = core.one(con.execute("SELECT * FROM checklists WHERE stay_id=? AND phase='checkout' AND closed IS NOT NULL ORDER BY id DESC LIMIT 1", (st["id"],)))
            if prev:
                expected = {ln["catalog_id"]: (ln["counted"] if ln["counted"] is not None else ln["expected"])
                            for ln in con.execute("SELECT * FROM checklist_lines WHERE checklist_id=?", (prev["id"],)) if ln["catalog_id"]}
    for cat_id, n in expected.items():
        c = core.one(con.execute("SELECT * FROM catalog WHERE id=?", (cat_id,)))
        if not c:
            continue
        con.execute("""INSERT INTO checklist_lines(checklist_id, catalog_id, name, category, expected, unit_cents, vat_rate)
                       VALUES(?,?,?,?,?,?,?)""", (cid, cat_id, c["name_pt"] + (" / " + c["name_en"] if c["name_en"] != c["name_pt"] else ""),
                                                  c["category"], n, c["price_cents"], c["vat_rate"]))
    return cid


@app.route("/api/stays/<int:sid>/checklist/<phase>", methods=["GET", "POST"])
@staff("housekeeping")
def checklist(sid, phase):
    if phase not in ("checkin", "checkout", "inspection"):
        raise Problem("bad_phase")
    with core.db(True) as con:
        st = get_stay(con, sid)
        if not st["room_id"]:
            raise Problem("room_needed")
        cid = open_checklist(con, st, phase)
        if request.method == "POST":
            for ln in body().get("lines", []):
                counted = ln.get("counted")
                counted = None if counted in (None, "") else max(0, int(counted))
                state = ln.get("state") if ln.get("state") in ("ok", "missing", "damaged", "consumed", None) else None
                payments.refuse_card_numbers(ln.get("note"))
                con.execute("UPDATE checklist_lines SET counted=?, state=?, note=? WHERE id=? AND checklist_id=?",
                            (counted, state, (ln.get("note") or "")[:200], ln["id"], cid))
            if body().get("close"):
                missing = con.execute("SELECT COUNT(*) FROM checklist_lines WHERE checklist_id=? AND counted IS NULL", (cid,)).fetchone()[0]
                if missing and not body().get("fill_rest"):
                    raise Problem("lines_not_counted", count=missing)
                con.execute("UPDATE checklist_lines SET counted=expected WHERE checklist_id=? AND counted IS NULL", (cid,))
                con.execute("UPDATE checklists SET closed=?, by_user=? WHERE id=?", (core.now(), who(), cid))
                made = []
                if phase in ("checkout", "inspection"):
                    made = differences_to_charges(con, st, cid)
                log(con, f"checklist_{phase}_closed", "stay", sid, f"{len(made)} charges")
                return jsonify(ok=True, charges=made, checklist=checklist_view(con, cid))
        return jsonify(checklist=checklist_view(con, cid))


def checklist_view(con, cid):
    c = core.one(con.execute("SELECT * FROM checklists WHERE id=?", (cid,)))
    c["lines"] = core.rows(con.execute("SELECT * FROM checklist_lines WHERE checklist_id=? ORDER BY category, name", (cid,)))
    return c


def differences_to_charges(con, st, cid):
    """What is missing from the minibar is charged at its price. Equipment missing or damaged is charged at its
    replacement price. Each line says where it came from, so a guest who disputes it can be shown the count."""
    made = []
    after = 1 if st["status"] == "out" else 0
    phase = con.execute("SELECT phase FROM checklists WHERE id=?", (cid,)).fetchone()[0]
    for ln in core.rows(con.execute("SELECT * FROM checklist_lines WHERE checklist_id=?", (cid,))):
        short = max(0, ln["expected"] - (ln["counted"] if ln["counted"] is not None else ln["expected"]))
        damaged = ln["state"] == "damaged"
        if not short and not damaged:
            continue
        n = short or 1
        kind = "minibar" if ln["category"] == "minibar" else "damage"
        what = {"minibar": "Consumo", "damage": "Em falta" if short else "Danificado"}[kind]
        desc = f"{ln['name']} ({what}, {phase})"
        if con.execute("SELECT 1 FROM charges WHERE stay_id=? AND description=? AND voided IS NULL", (st["id"], desc)).fetchone():
            continue
        con.execute("""INSERT INTO charges(stay_id, day, catalog_id, description, qty, unit_cents, vat_rate, kind, source, by_user,
                       after_departure, created) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (st["id"], core.today(), ln["catalog_id"], desc, n, ln["unit_cents"], ln["vat_rate"], kind,
                     f"checklist:{cid}", who(), after, core.now()))
        made.append({"description": desc, "qty": n, "unit_cents": ln["unit_cents"]})
    return made


# ------------------------------------------------------------------ requests during the stay

@app.route("/api/requests", methods=["GET", "POST"])
def requests_api():
    if not g.user:
        return err("login", 401)
    if request.method == "POST":
        b = body()
        payments.refuse_card_numbers(b.get("note"))
        with core.db(True) as con:
            if b.get("id"):
                q = core.one(con.execute("SELECT * FROM requests WHERE id=?", (b["id"],)))
                if not q:
                    raise Problem("not_found", 404)
                if b.get("status") == "done" and q["status"] == "open":
                    charge_id = None
                    item = core.one(con.execute("SELECT * FROM catalog WHERE id=?", (q["catalog_id"],))) if q["catalog_id"] else None
                    # services and food are charged when delivered; loaned equipment is counted back at check-out
                    if item and item["category"] in ("service", "food", "fee") and item["price_cents"] and b.get("charge", True):
                        charge_id = con.execute("""INSERT INTO charges(stay_id, day, catalog_id, description, qty, unit_cents,
                                       vat_rate, kind, source, by_user, created) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                                                (q["stay_id"], core.today(), item["id"], item["name_pt"], q["qty"],
                                                 item["price_cents"], item["vat_rate"], "extra", f"request:{q['id']}", who(),
                                                 core.now())).lastrowid
                    con.execute("UPDATE requests SET status='done', done_at=?, done_by=?, charge_id=? WHERE id=?",
                                (core.now(), who(), charge_id, q["id"]))
                elif b.get("status") == "cancelled":
                    con.execute("UPDATE requests SET status='cancelled', done_at=?, done_by=? WHERE id=?", (core.now(), who(), q["id"]))
                log(con, "request_" + str(b.get("status")), "stay", q["stay_id"], str(q["id"]))
                return jsonify(ok=True)
            st = get_stay(con, int(b["stay_id"]))
            if st["status"] != "in":
                raise Problem("stay_not_in_house")
            qty = int(b.get("qty") or 1)
            if not 1 <= qty <= 50:
                raise Problem("qty_wrong")
            rid = con.execute("INSERT INTO requests(stay_id, room_id, catalog_id, qty, note, created) VALUES(?,?,?,?,?,?)",
                              (st["id"], st["room_id"], b.get("catalog_id"), qty, (b.get("note") or "")[:200], core.now())).lastrowid
            log(con, "request_added", "stay", st["id"], str(rid))
        return jsonify(ok=True, id=rid)
    with core.db() as con:
        rq = core.rows(con.execute("""SELECT q.*, r.number AS room, c.name_pt, c.name_en, c.category FROM requests q
                    LEFT JOIN rooms r ON r.id=q.room_id LEFT JOIN catalog c ON c.id=q.catalog_id
                    WHERE q.status='open' OR q.done_at > ? ORDER BY q.status, q.created""",
                                   ((datetime.now() - timedelta(hours=24)).isoformat(),)))
    return jsonify(requests=rq)


# ------------------------------------------------------------------ check-in and check-out

def checkin_problems(con, st, s):
    """What stops a check-in (blocking) and what only needs attention (warnings)."""
    block, warn = [], []
    if st["status"] != "booked":
        block.append("not_booked")
    if not st["room_id"]:
        block.append("room_needed")
    else:
        room = core.one(con.execute("SELECT * FROM rooms WHERE id=?", (st["room_id"],)))
        if room["out_of_order"]:
            block.append("room_out_of_order")
        if room["hk_status"] == "dirty":
            warn.append("room_dirty")
        occupied = con.execute("SELECT code FROM stays WHERE room_id=? AND status='in' AND id != ?", (st["room_id"], st["id"])).fetchone()
        if occupied:
            block.append("room_occupied")
    if st["arrival"] > core.today():
        block.append("arrival_in_future")
    guests = core.rows(con.execute("SELECT g.*, sg.is_minor FROM guests g JOIN stay_guests sg ON sg.guest_id=g.id WHERE sg.stay_id=?", (st["id"],)))
    if not guests:
        block.append("guest_needed")
    adults = [x for x in guests if not x["is_minor"]]
    if guests and not adults:
        block.append("adult_needed")
    for gu in guests:
        if not gu.get("doc_number") and not gu["is_minor"]:
            warn.append(f"no_document:{gu['first_name']}")
        if gu.get("doc_expiry") and gu["doc_expiry"] < core.today():
            warn.append(f"document_expired:{gu['first_name']}")
        if s.get("siba_on") and siba.is_reportable(gu) and siba.guest_problems(gu, st):
            warn.append(f"siba_data_missing:{gu['first_name']}")
    if len(guests) < st["adults"] + st["children"]:
        warn.append("fewer_guests_than_booked")
    held = con.execute("SELECT 1 FROM payments WHERE stay_id=? AND ((kind='preauth' AND status='held') OR (kind='payment' AND status='done'))",
                       (st["id"],)).fetchone()
    if not held:
        warn.append("no_guarantee")
    if not st["signature_file"] and not st["terms_accepted"]:
        warn.append("no_signature")
    return block, warn


@app.route("/api/stays/<int:sid>/checkin", methods=["GET", "POST"])
@staff("reception")
def checkin(sid):
    s = core.get_settings()
    with core.db(request.method == "POST") as con:
        st = get_stay(con, sid)
        block, warn = checkin_problems(con, st, s)
        if request.method == "GET":
            return jsonify(block=block, warn=warn)
        if block:
            raise Problem("cannot_checkin", block=block, warn=warn)
        accepted = set(body().get("accept_warnings") or [])
        open_warn = [w for w in warn if w.split(":")[0] not in accepted]
        if open_warn:
            raise Problem("warnings_to_accept", warn=open_warn)
        con.execute("UPDATE stays SET status='in', checked_in_at=?, terms_accepted=COALESCE(terms_accepted, ?), updated=? WHERE id=?",
                    (core.now(), core.now() if body().get("terms_accepted") else None, core.now(), sid))
        st = get_stay(con, sid)
        sync_auto_charges(con, st)
        open_checklist(con, st, "checkin")
        room = core.one(con.execute("SELECT * FROM rooms WHERE id=?", (st["room_id"],)))
        main = core.one(con.execute("SELECT * FROM guests WHERE id=?", (st["main_guest_id"],))) or {}
        key = None
        if body().get("key", True):
            key = locks.issue_key(con, s, st, room, f"{main.get('first_name', '')} {main.get('last_name', '')}".strip(),
                                  method=body().get("key_method") or "code", receiver=body().get("key_receiver") or "")
        siba.ensure_rows(con, st)
        log(con, "checkin", "stay", sid, f"room {room['number']}; accepted {sorted(accepted)}")
    return jsonify(ok=True, key=key)


@app.route("/api/stays/<int:sid>/room_move", methods=["POST"])
@staff("reception")
def room_move(sid):
    new_room = int(body().get("room_id") or 0)
    s = core.get_settings()
    with core.db(True) as con:
        st = get_stay(con, sid)
        if st["status"] != "in":
            raise Problem("stay_not_in_house")
        room = core.one(con.execute("SELECT * FROM rooms WHERE id=? AND active=1", (new_room,)))
        if not room or room["out_of_order"]:
            raise Problem("room_unknown")
        clash = room_free(con, new_room, core.today(), st["departure"], sid)
        if clash or con.execute("SELECT 1 FROM stays WHERE room_id=? AND status='in' AND id != ?", (new_room, sid)).fetchone():
            raise Problem("room_taken", other=clash or "")
        old = st["room_id"]
        locks.revoke_stay_keys(con, s, sid)
        con.execute("UPDATE checklists SET closed=COALESCE(closed, ?) WHERE stay_id=?", (core.now(), sid))
        con.execute("UPDATE stays SET room_id=?, updated=? WHERE id=?", (new_room, core.now(), sid))
        con.execute("UPDATE rooms SET hk_status='dirty' WHERE id=?", (old,))
        st = get_stay(con, sid)
        open_checklist(con, st, "checkin")
        key = locks.issue_key(con, s, st, room)
        sync_auto_charges(con, st)
        ota_sync(con, s, st)
        log(con, "room_move", "stay", sid, f"{old} -> {new_room}")
    return jsonify(ok=True, key=key)


@app.route("/api/stays/<int:sid>/key", methods=["POST"])
@staff("reception")
def key_again(sid):
    """New key (lost card, code to change, dates changed). The old keys of the stay are cancelled first."""
    s = core.get_settings()
    with core.db(True) as con:
        st = get_stay(con, sid)
        if st["status"] != "in":
            raise Problem("stay_not_in_house")
        locks.revoke_stay_keys(con, s, sid)
        room = core.one(con.execute("SELECT * FROM rooms WHERE id=?", (st["room_id"],)))
        key = locks.issue_key(con, s, st, room, method=body().get("method") or "code", receiver=body().get("receiver") or "")
        log(con, "key_reissued", "stay", sid)
    return jsonify(ok=True, key=key)


def checkout_problems(con, st):
    block, warn = [], []
    if st["status"] != "in":
        block.append("not_in_house")
    co = core.one(con.execute("SELECT * FROM checklists WHERE stay_id=? AND phase='checkout' ORDER BY id DESC LIMIT 1", (st["id"],)))
    if not co or not co["closed"]:
        warn.append("room_not_checked")
    bal = payments.balance(con, st["id"])
    if bal["due"] > 0:
        warn.append("balance_due")
    if bal["due"] < 0:
        warn.append("credit_to_refund")
    if con.execute("SELECT 1 FROM requests WHERE stay_id=? AND status='open'", (st["id"],)).fetchone():
        warn.append("open_requests")
    if con.execute("SELECT 1 FROM payments WHERE stay_id=? AND kind='preauth' AND status='held'", (st["id"],)).fetchone():
        warn.append("preauth_still_held")
    return block, warn, bal


@app.route("/api/stays/<int:sid>/checkout", methods=["GET", "POST"])
@staff("reception")
def checkout(sid):
    s = core.get_settings()
    with core.db(request.method == "POST") as con:
        st = get_stay(con, sid)
        block, warn, bal = checkout_problems(con, st)
        if request.method == "GET":
            return jsonify(block=block, warn=warn, balance=bal)
        if block:
            raise Problem("cannot_checkout", block=block)
        accepted = set(body().get("accept_warnings") or [])
        open_warn = [w for w in warn if w not in accepted]
        if open_warn:
            raise Problem("warnings_to_accept", warn=open_warn)
        revoked, mail = do_checkout(con, s, st)
        log(con, "checkout", "stay", sid, f"accepted {sorted(accepted)}; balance {bal['due']}")
    if mail and body().get("send_receipt", True):
        mailer.send_later(s, *mail, stay_id=sid, what="receipt")
    return jsonify(ok=True, keys=revoked, receipt=bool(mail))


@app.route("/api/stays/<int:sid>/early_departure", methods=["POST"])
@staff("reception")
def early_departure(sid):
    """The guest leaves before the booked date: the departure becomes today (at least one night is kept),
    the nights not used are removed from the bill, or charged when the hotel's conditions say so. Then the normal
    check-out runs (room list, payment, keys)."""
    b = body()
    reason = str(b.get("reason") or "").strip()
    if len(reason) < 3:
        raise Problem("reason_needed")
    with core.db(True) as con:
        st = get_stay(con, sid)
        if st["status"] != "in":
            raise Problem("stay_not_in_house")
        new_dep = max(core.today(), (date.fromisoformat(st["arrival"]) + timedelta(days=1)).isoformat())
        if new_dep >= st["departure"]:
            raise Problem("not_earlier")
        lost = core.nights(new_dep, st["departure"])
        old_dep = st["departure"]
        con.execute("UPDATE stays SET departure=?, updated=?, notes=COALESCE(notes,'') || ? WHERE id=?",
                    (new_dep, core.now(), f"\n[{core.today()}] Saída antecipada ({old_dep} → {new_dep}): {reason}", sid))
        st = get_stay(con, sid)
        sync_auto_charges(con, st)
        if b.get("charge_remaining") and lost:
            con.execute("""INSERT INTO charges(stay_id, day, description, qty, unit_cents, vat_rate, kind, source, by_user, created)
                           VALUES(?,?,?,?,?,?,?,?,?,?)""",
                        (sid, core.today(), f"Noites não utilizadas / Unused nights ({reason[:60]})", lost, st["rate_cents"],
                         float(core.get_settings(con).get("room_vat", 6)), "room", "early_departure", who(), core.now()))
        siba.ensure_rows(con, st)
        ota_sync(con, core.get_settings(con), st)
        log(con, "early_departure", "stay", sid, f"{old_dep} -> {new_dep}, {lost} nights {'charged' if b.get('charge_remaining') else 'removed'}: {reason}")
    return jsonify(ok=True, departure=new_dep, nights_removed=lost)


@app.route("/api/logo", methods=["GET", "POST", "DELETE"])
def logo():
    """The hotel's logo for printed documents, the kiosk and the guest screen."""
    path = os.path.join(core.DATA, "logo.png")
    if request.method == "GET":
        if not os.path.exists(path):
            abort(404)
        return send_file(path, max_age=0)
    if not g.user or g.user["role"] != "admin":
        return err("not_allowed", 403)
    if request.method == "DELETE":
        if os.path.exists(path):
            os.remove(path)
        return jsonify(ok=True)
    f = request.files.get("file")
    if not f:
        raise Problem("no_file")
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(f.read()))
        im = im.convert("RGBA")
        im.thumbnail((900, 360))
        core.ensure_dirs()
        im.save(path, "PNG")
    except Exception:
        raise Problem("not_image")
    with core.db(True) as con:
        core.save_settings(con, {"logo_set": core.now()})
        log(con, "logo_changed", "settings")
    return jsonify(ok=True)


@app.route("/api/stays/<int:sid>/status", methods=["POST"])
@staff("reception")
def stay_status(sid):
    to = body().get("status")
    with core.db(True) as con:
        st = get_stay(con, sid)
        if to in ("cancelled", "noshow"):
            if st["status"] != "booked":
                raise Problem("only_bookings")
        elif to == "booked":                      # undo a cancellation
            if st["status"] not in ("cancelled", "noshow"):
                raise Problem("bad_status")
            if st["room_id"] and room_free(con, st["room_id"], st["arrival"], st["departure"], sid):
                raise Problem("room_taken")
        else:
            raise Problem("bad_status")
        con.execute("UPDATE stays SET status=?, updated=? WHERE id=?", (to, core.now(), sid))
        siba.ensure_rows(con, get_stay(con, sid))
        ota_sync(con, core.get_settings(con), get_stay(con, sid))
        log(con, "stay_" + to, "stay", sid)
    return jsonify(ok=True)


# ------------------------------------------------------------------ deleting a booking (tests, mistakes)
# Never silent: a reason is required, a manager approves (logged in as administrator, or by typing his PIN or tapping
# his card on the reception reader), and the booking first goes to a bin where it can be restored. Only an
# administrator removes it for good, and the audit log keeps a line (code, dates, amounts, who, why) without guest data.

DELETE_REASONS = ("test", "mistake", "duplicate", "other")


class ApprovalFailed(Exception):
    pass
_APPROVAL_FAILS = {}            # user id -> [times of wrong manager PINs]


def _manager_approval(con, b):
    """The administrator who approves: the one logged in, or one whose PIN or card is given now. Wrong PINs are
    logged and, after 5 in 10 minutes, refused for 10 minutes."""
    if g.user["role"] == "admin":
        return g.user["name"]
    ap = b.get("approval") or {}
    uid = g.user["id"]
    fails = [t for t in _APPROVAL_FAILS.get(uid, []) if t > time.time() - 600]
    _APPROVAL_FAILS[uid] = fails
    if len(fails) >= 5:
        raise Problem("approval_blocked", 429)
    if ap.get("badge"):
        try:
            h = hardware.badge_hash(hardware.read_card_uid(timeout=15))
        except RuntimeError as e:
            raise Problem("badge_" + str(e))
        m = core.one(con.execute("SELECT name FROM users WHERE badge_hash=? AND role='admin' AND active=1", (h,)))
        if m:
            return m["name"] + " (cartão)"
        how = "badge"
    else:
        pin = str(ap.get("pin") or "")
        for m in core.rows(con.execute("SELECT name, pin_hash FROM users WHERE role='admin' AND active=1")):
            if pin and core.check_pin(pin, m["pin_hash"]):
                return m["name"] + " (PIN)"
        how = "pin"
    _APPROVAL_FAILS[uid].append(time.time())
    raise ApprovalFailed(how)


def _stay_money(con, sid):
    paid = con.execute("""SELECT COALESCE(SUM(CASE WHEN kind='refund' THEN -amount_cents ELSE amount_cents END),0) FROM payments
                          WHERE stay_id=? AND status='done' AND kind IN ('payment','capture','refund')""", (sid,)).fetchone()[0]
    held = con.execute("SELECT COALESCE(SUM(amount_cents),0) FROM payments WHERE stay_id=? AND kind='preauth' AND status='held'",
                       (sid,)).fetchone()[0]
    charges = con.execute("SELECT COALESCE(SUM(CAST(ROUND(qty * unit_cents) AS INTEGER)),0) FROM charges WHERE stay_id=? AND voided IS NULL",
                          (sid,)).fetchone()[0]
    return {"paid": paid, "held": held, "charges": charges}


@app.route("/api/stays/<int:sid>/delete", methods=["GET", "POST"])
@staff("reception")
def stay_delete(sid):
    """GET: what deleting this booking would touch (shown in the warning). POST: moves it to the bin."""
    b = body() if request.method == "POST" else {}
    s = core.get_settings()
    try:
        return _stay_delete(sid, b, s)
    except ApprovalFailed as e:
        with core.db(True) as con:             # outside the refused change, so the attempt stays on record
            log(con, "delete_approval_failed", "stay", sid, f"by {who()} ({e})")
        return err("approval_wrong", 403)


def _stay_delete(sid, b, s):
    with core.db(request.method == "POST") as con:
        st = get_stay(con, sid)
        info = {"money": _stay_money(con, sid), "status": st["status"],
                "siba_sent": con.execute("SELECT COUNT(*) FROM siba WHERE stay_id=? AND status='sent'", (sid,)).fetchone()[0],
                "invoice": st.get("external_invoice") or "", "needs_approval": g.user["role"] != "admin",
                "hold": bool(st.get("legal_hold"))}
        if request.method == "GET":
            return jsonify(info)
        if st["status"] == "deleted":
            raise Problem("bad_status")
        if st.get("legal_hold"):
            raise Problem("on_legal_hold")
        kind = b.get("reason_kind")
        text = str(b.get("reason") or "").strip()[:300]
        if kind not in DELETE_REASONS or (kind == "other" and len(text) < 5):
            raise Problem("reason_needed")
        approver = _manager_approval(con, b)
        locks.revoke_stay_keys(con, s, sid)
        con.execute("""UPDATE stays SET deleted_prev=status, status='deleted', deleted_at=?, deleted_by=?, deleted_approved_by=?,
                       deleted_reason=?, updated=? WHERE id=?""", (core.now(), who(), approver, f"{kind}: {text}".strip(": "),
                                                                   core.now(), sid))
        con.execute("UPDATE tasks SET done_at=?, done_by='obsolete' WHERE stay_id=? AND done_at IS NULL AND kind NOT IN ('ota_close','ota_reopen')",
                    (core.now(), sid))
        st = get_stay(con, sid)
        siba.ensure_rows(con, st)
        ota_sync(con, s, st)
        if st["room_id"] and info["status"] == "in":
            con.execute("UPDATE rooms SET hk_status='dirty' WHERE id=?", (st["room_id"],))
        m = info["money"]
        log(con, "stay_deleted", "stay", sid, f"{st['code']} {st['arrival']}→{st['departure']} by {who()} approved {approver}; "
            f"reason {kind}: {text}; charges {m['charges']} paid {m['paid']} held {m['held']}")
    return jsonify(ok=True, approved_by=approver)


@app.route("/api/stays/<int:sid>/restore", methods=["POST"])
@staff("admin")
def stay_restore(sid):
    with core.db(True) as con:
        st = get_stay(con, sid)
        if st["status"] != "deleted":
            raise Problem("bad_status")
        prev = st.get("deleted_prev") or "booked"
        if prev in ("booked", "in") and st["room_id"] and room_free(con, st["room_id"], st["arrival"], st["departure"], sid):
            raise Problem("room_taken")
        con.execute("""UPDATE stays SET status=?, deleted_prev=NULL, deleted_at=NULL, deleted_by=NULL, deleted_approved_by=NULL,
                       deleted_reason=NULL, updated=? WHERE id=?""", (prev, core.now(), sid))
        st = get_stay(con, sid)
        siba.ensure_rows(con, st)
        ota_sync(con, core.get_settings(con), st)
        log(con, "stay_restored", "stay", sid, st["code"])
    return jsonify(ok=True, status=prev)


@app.route("/api/stays/<int:sid>/purge", methods=["POST"])
@staff("admin")
def stay_purge(sid):
    """Removes a deleted booking for good: charges, payments, keys, checklists, requests, tasks, files, SIBA lines, and
    guests who have no other stay. The audit log keeps one line without personal data."""
    if str(body().get("confirm") or "").strip().upper() != "APAGAR":
        raise Problem("confirm_needed")
    with core.db(True) as con:
        st = get_stay(con, sid)
        if st["status"] != "deleted":
            raise Problem("delete_first")
        if st.get("legal_hold"):
            raise Problem("on_legal_hold")
        m = _stay_money(con, sid)
        guests = [r[0] for r in con.execute("SELECT guest_id FROM stay_guests WHERE stay_id=?", (sid,))]
        files = core.rows(con.execute("SELECT * FROM guest_files WHERE stay_id=?", (sid,)))
        for cl in con.execute("SELECT id FROM checklists WHERE stay_id=?", (sid,)).fetchall():
            con.execute("DELETE FROM checklist_lines WHERE checklist_id=?", (cl[0],))
        for t in ("checklists", "charges", "payments", "keys", "requests", "tasks", "siba", "stay_guests", "guest_files"):
            con.execute(f"DELETE FROM {t} WHERE stay_id=?", (sid,))
        con.execute("DELETE FROM stays WHERE id=?", (sid,))
        for gid in guests:
            if not con.execute("SELECT 1 FROM stay_guests WHERE guest_id=?", (gid,)).fetchone():
                files += core.rows(con.execute("SELECT * FROM guest_files WHERE guest_id=?", (gid,)))
                con.execute("DELETE FROM guest_files WHERE guest_id=?", (gid,))
                con.execute("DELETE FROM siba WHERE guest_id=?", (gid,))
                con.execute("DELETE FROM guests WHERE id=?", (gid,))
        log(con, "stay_purged", "stay", sid, f"{st['code']} {st['arrival']}→{st['departure']}; deleted by {st.get('deleted_by')} "
            f"approved {st.get('deleted_approved_by')}; reason {st.get('deleted_reason')}; charges {m['charges']} paid {m['paid']}")
    for f in files:
        try:
            os.remove(core.file_abs(f["path"]))
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return jsonify(ok=True)


@app.route("/api/users/<int:uid>/badge", methods=["POST", "DELETE"])
@staff("admin")
def user_badge(uid):
    """Links a manager's card or badge (any contactless card with a fixed UID) to his user: tap it on the reception reader."""
    with core.db(True) as con:
        u = core.one(con.execute("SELECT * FROM users WHERE id=?", (uid,)))
        if not u:
            raise Problem("not_found", 404)
        if request.method == "DELETE":
            con.execute("UPDATE users SET badge_hash=NULL WHERE id=?", (uid,))
            log(con, "badge_removed", "user", uid, u["name"])
            return jsonify(ok=True)
        try:
            h = hardware.badge_hash(hardware.read_card_uid(timeout=20))
        except RuntimeError as e:
            raise Problem("badge_" + str(e))
        other = con.execute("SELECT name FROM users WHERE badge_hash=? AND id != ?", (h, uid)).fetchone()
        if other:
            raise Problem("badge_taken")
        con.execute("UPDATE users SET badge_hash=? WHERE id=?", (h, uid))
        log(con, "badge_linked", "user", uid, u["name"])
    return jsonify(ok=True)


@app.route("/api/stays/<int:sid>/hold", methods=["POST"])
@staff("admin")
def stay_hold(sid):
    """Legal hold: a dispute or claim. Nothing of this stay is deleted by the clean-up while it is on."""
    on = 1 if body().get("on") else 0
    reason = str(body().get("reason") or "")
    if on and len(reason) < 3:
        raise Problem("reason_needed")
    with core.db(True) as con:
        get_stay(con, sid)
        con.execute("UPDATE stays SET legal_hold=? WHERE id=?", (on, sid))
        log(con, "legal_hold_" + ("on" if on else "off"), "stay", sid, reason)
    return jsonify(ok=True)


@app.route("/api/stays/<int:sid>/invoice", methods=["POST"])
@staff("reception")
def stay_invoice(sid):
    """Number of the invoice issued in the certified program (AT), linked to the stay."""
    num = str(body().get("number") or "").strip()[:60]
    with core.db(True) as con:
        get_stay(con, sid)
        con.execute("UPDATE stays SET external_invoice=? WHERE id=?", (num or None, sid))
        log(con, "invoice_linked", "stay", sid, num)
    return jsonify(ok=True)


@app.route("/api/stays/<int:sid>/export")
@staff("reception")
def stay_export(sid):
    """The folio in a form the certified invoicing program can take in (CSV, one line per item, with VAT)."""
    import csv
    with core.db() as con:
        st = stay_full(con, sid)
    main = next((x for x in st["guests"] if x["id"] == st["main_guest_id"]), {})
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["stay", "guest", "nif", "country", "date", "description", "qty", "unit_price", "vat_rate", "total"])
    for c in st["charges"]:
        if c["voided"]:
            continue
        w.writerow([st["code"], f"{main.get('first_name', '')} {main.get('last_name', '')}".strip(), main.get("nif") or "",
                    main.get("residence_country") or "", c["day"], c["description"], f"{c['qty']:g}".replace(".", ","),
                    f"{c['unit_cents'] / 100:.2f}".replace(".", ","), f"{c['vat_rate']:g}",
                    f"{core.line_total(c['qty'], c['unit_cents']) / 100:.2f}".replace(".", ",")])
    return Response("﻿" + buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=folio_{st['code']}.csv"})


@app.route("/print/folio/<int:sid>")
@staff("reception")
def print_folio(sid):
    with core.db() as con:
        st = stay_full(con, sid)
    s = core.get_settings()
    vat = {}
    for c in st["charges"]:
        if not c["voided"]:
            t = core.line_total(c["qty"], c["unit_cents"])
            vat.setdefault(c["vat_rate"], 0)
            vat[c["vat_rate"]] += t
    vat_lines = [{"rate": r, "gross": t, "tax": int(round(t - t / (1 + r / 100)))} for r, t in sorted(vat.items())]
    def dmy(iso):
        iso = (iso or "")[:10]
        if len(iso) != 10:
            return iso
        y, m, d = iso.split("-")
        return f"{m}/{d}/{y}" if s.get("date_format") == "MM/DD/YYYY" else f"{d}/{m}/{y}"
    has_logo = os.path.exists(os.path.join(core.DATA, "logo.png"))
    return render_template("folio.html", st=st, s=s, money=core.money, vat_lines=vat_lines, line_total=core.line_total, dmy=dmy,
                           has_logo=has_logo, logo_v=s.get("logo_set") or "", now_iso=core.today())


# ------------------------------------------------------------------ dashboard

@app.route("/api/dashboard")
@staff("housekeeping")
def dashboard():
    t = core.today()
    with core.db() as con:
        def count(sql, *a):
            return con.execute(sql, a).fetchone()[0]
        d = {
            "arrivals": count("SELECT COUNT(*) FROM stays WHERE arrival=? AND status='booked'", t),
            "departures": count("SELECT COUNT(*) FROM stays WHERE departure<=? AND status='in'", t),
            "inhouse": count("SELECT COUNT(*) FROM stays WHERE status='in'"),
            "rooms": count("SELECT COUNT(*) FROM rooms WHERE active=1"),
            "dirty": count("SELECT COUNT(*) FROM rooms WHERE active=1 AND hk_status='dirty'"),
            "requests": count("SELECT COUNT(*) FROM requests WHERE status='open'"),
            "siba_due": core.rows(con.execute("""SELECT si.*, g.first_name, g.last_name, s.code FROM siba si
                    JOIN guests g ON g.id=si.guest_id JOIN stays s ON s.id=si.stay_id WHERE si.status='pending' ORDER BY si.deadline""")),
            "preauth_expiring": core.rows(con.execute("""SELECT p.*, s.code FROM payments p JOIN stays s ON s.id=p.stay_id
                    WHERE p.kind='preauth' AND p.status='held' AND s.status='in' AND p.expires <= ?""",
                                                      ((date.today() + timedelta(days=1)).isoformat(),))),
            "overdue_departures": core.rows(con.execute("SELECT id, code, departure FROM stays WHERE status='in' AND departure < ?", (t,))),
            "no_show_candidates": core.rows(con.execute("SELECT id, code, arrival FROM stays WHERE status='booked' AND arrival < ?", (t,))),
            "after_departure_inspections": core.rows(con.execute("""SELECT s.id, s.code, r.number AS room FROM stays s
                    JOIN rooms r ON r.id=s.room_id WHERE s.status='out' AND substr(s.checked_out_at,1,10)=?
                    AND NOT EXISTS (SELECT 1 FROM checklists c WHERE c.stay_id=s.id AND c.phase='inspection' AND c.closed IS NOT NULL)""", (t,))),
            "departed_with_balance": [x for x in core.rows(con.execute(
                "SELECT id, code, checked_out_at FROM stays WHERE status='out' AND checked_out_at > ?",
                ((date.today() - timedelta(days=30)).isoformat(),))) if payments.balance(con, x["id"])["due"] > 0],
            "key_errors": core.rows(con.execute("""SELECT k.*, s.code FROM keys k JOIN stays s ON s.id=k.stay_id
                    WHERE k.status IN ('failed') OR (k.status='active' AND k.error IS NOT NULL AND k.error != '')""")),
            "tasks": core.rows(con.execute("""SELECT t.*, s.code, r.number AS room FROM tasks t LEFT JOIN stays s ON s.id=t.stay_id
                    LEFT JOIN rooms r ON r.id=t.room_id WHERE t.done_at IS NULL ORDER BY t.created""")),
            "locks": [],
        }
        s = core.get_settings(con)
        low = int(s.get("lock_low_battery") or 25)
        for r in core.rows(con.execute("SELECT id, number, lock_state, lock_checked FROM rooms WHERE active=1 AND lock_state IS NOT NULL")):
            try:
                ls = json.loads(r["lock_state"] or "{}")
            except ValueError:
                continue
            bat = ls.get("battery")
            if ls.get("error") or ls.get("online") is False or (isinstance(bat, (int, float)) and bat <= low):
                d["locks"].append({"room": r["number"], "battery": bat, "online": ls.get("online"), "error": ls.get("error", "")})
        d["tasks"].sort(key=lambda x: (TASK_ORDER.get(x["kind"], 9), x["due"] or "9999", x["created"]))
        d["reception"] = {"open": desk_open(s), "away": bool(s.get("reception_away"))}
    if g.user["role"] == "housekeeping":         # no guest names, payments or SIBA on housekeeping phones
        d = {k: d[k] for k in ("arrivals", "departures", "inhouse", "rooms", "dirty", "requests", "after_departure_inspections",
                               "locks")}
        d["after_departure_inspections"] = [{"room": x["room"], "id": x["id"], "code": ""} for x in d["after_departure_inspections"]]
        for k in ("siba_due", "preauth_expiring", "overdue_departures", "no_show_candidates", "key_errors", "departed_with_balance",
                  "tasks"):
            d[k] = []
    return jsonify(d)


# ------------------------------------------------------------------ SIBA

@app.route("/api/siba")
@staff("reception")
def siba_list():
    with core.db() as con:
        items = core.rows(con.execute("""SELECT si.*, g.first_name, g.last_name, g.nationality, s.code, s.arrival, s.departure
                    FROM siba si JOIN guests g ON g.id=si.guest_id JOIN stays s ON s.id=si.stay_id
                    WHERE s.status NOT IN ('cancelled', 'noshow', 'deleted')
                    ORDER BY CASE si.status WHEN 'pending' THEN 0 WHEN 'error' THEN 1 WHEN 'expected' THEN 2 ELSE 3 END,
                    si.deadline LIMIT 500"""))
        for it in items:
            gu = core.one(con.execute("SELECT * FROM guests WHERE id=?", (it["guest_id"],)))
            st = core.one(con.execute("SELECT * FROM stays WHERE id=?", (it["stay_id"],)))
            it["missing"] = siba.guest_problems(gu, st)
    return jsonify(items=items, today=core.today())


def _siba_batch(con, ids):
    entries, bad = [], []
    if not ids:              # nothing ticked: every bulletin still to send
        ids = [r[0] for r in con.execute("""SELECT si.id FROM siba si JOIN stays s ON s.id=si.stay_id
                                             WHERE si.status IN ('pending', 'error') AND s.status NOT IN ('cancelled', 'noshow', 'deleted')""")]
    for sid_ in ids:
        row = core.one(con.execute("SELECT * FROM siba WHERE id=?", (sid_,)))
        if not row:
            continue
        if row["status"] == "expected":
            bad.append({"id": sid_, "missing": ["not_checked_in"]})
            continue
        gu = core.one(con.execute("SELECT * FROM guests WHERE id=?", (row["guest_id"],)))
        st = core.one(con.execute("SELECT * FROM stays WHERE id=?", (row["stay_id"],)))
        miss = siba.guest_problems(gu, st)
        if miss:
            bad.append({"id": sid_, "missing": miss})
        else:
            entries.append((gu, st, row))
    return entries, bad


@app.route("/api/siba/file", methods=["POST"])
@staff("reception")
def siba_file():
    s = core.get_settings()
    ids = [int(i) for i in body().get("ids", [])]
    with core.db(True) as con:
        entries, bad = _siba_batch(con, ids)
        if bad:
            raise Problem("siba_data_missing", items=bad)
        if not entries:
            raise Problem("nothing_selected")
        num = core.next_counter(con, "siba_file")
        xml = siba.bulletin_xml(s, [(e[0], e[1]) for e in entries], num, core.today())
        for _, _, row in entries:
            con.execute("UPDATE siba SET file_number=? WHERE id=?", (num, row["id"]))
        log(con, "siba_file", "siba", num, f"{len(entries)} guests")
    return Response(xml, mimetype="application/xml",
                    headers={"Content-Disposition": f"attachment; filename=SIBA_{num:05d}.xml"})


@app.route("/api/siba/send", methods=["POST"])
@staff("reception")
def siba_send():
    s = core.get_settings()
    if not (s.get("siba_unit") and s.get("siba_key")):
        raise Problem("siba_not_configured")
    ids = [int(i) for i in body().get("ids", [])]
    with core.db(True) as con:
        entries, bad = _siba_batch(con, ids)
        if bad:
            raise Problem("siba_data_missing", items=bad)
        if not entries:
            raise Problem("nothing_selected")
        num = core.next_counter(con, "siba_file")
        xml = siba.bulletin_xml(s, [(e[0], e[1]) for e in entries], num, core.today())
    res = siba.send(s, xml)                    # outside the database lock: the network can be slow
    with core.db(True) as con:
        for _, _, row in entries:
            con.execute("UPDATE siba SET status=?, file_number=?, sent_at=?, response=? WHERE id=?",
                        ("sent" if res["ok"] else "error", num, core.now() if res["ok"] else None,
                         json.dumps(res, ensure_ascii=False), row["id"]))
        log(con, "siba_sent" if res["ok"] else "siba_error", "siba", num, res.get("message", ""))
    return jsonify(res)


@app.route("/api/siba/mark", methods=["POST"])
@staff("reception")
def siba_mark():
    """Marks bulletins as sent when they were sent on the portal by hand."""
    ids = [int(i) for i in body().get("ids", [])]
    with core.db(True) as con:
        for i in ids:
            con.execute("UPDATE siba SET status='sent', sent_at=?, response=? WHERE id=? AND status != 'sent'",
                        (core.now(), json.dumps({"ok": True, "manual": True}), i))
        log(con, "siba_marked", "siba", None, ",".join(map(str, ids)))
    return jsonify(ok=True)


# ------------------------------------------------------------------ reports, audit, data

@app.route("/api/reports")
@staff("admin")
def reports():
    """The figures a small hotel looks at: occupancy, average price, revenue per room, what was sold, how it was paid,
    who comes, from where, what is still owed, and the duties (tourist tax, SIBA on time)."""
    frm = core.parse_date(request.args.get("from")) or date.today().replace(day=1).isoformat()
    to = core.parse_date(request.args.get("to")) or core.today()
    if to < frm:
        frm, to = to, frm
    days = (date.fromisoformat(to) - date.fromisoformat(frm)).days + 1
    with core.db() as con:
        q = lambda sql, *a: core.rows(con.execute(sql, a))
        one_ = lambda sql, *a: con.execute(sql, a).fetchone()[0] or 0
        rooms_n = one_("SELECT COUNT(*) FROM rooms WHERE active=1 AND out_of_order=0")
        room_nights = q("""SELECT c.day, COUNT(*) AS n, SUM(c.unit_cents) AS rev FROM charges c JOIN stays s ON s.id=c.stay_id
                           WHERE c.kind='room' AND c.voided IS NULL AND s.status != 'deleted' AND c.day BETWEEN ? AND ? GROUP BY c.day""", frm, to)
        nights_sold = sum(r["n"] for r in room_nights)
        room_rev = sum(r["rev"] or 0 for r in room_nights)
        per_day = {r["day"]: r["n"] for r in room_nights}
        occupancy_days = []
        d = date.fromisoformat(frm)
        while d.isoformat() <= to:
            occupancy_days.append({"day": d.isoformat(), "pct": round(100 * per_day.get(d.isoformat(), 0) / max(1, rooms_n), 1)})
            d += timedelta(days=1)
        by_kind = q("""SELECT kind, SUM(CAST(ROUND(qty * unit_cents) AS INTEGER)) AS total FROM charges
                       WHERE voided IS NULL AND day BETWEEN ? AND ? AND stay_id NOT IN (SELECT id FROM stays WHERE status='deleted') GROUP BY kind ORDER BY total DESC""", frm, to)
        total = sum(k["total"] or 0 for k in by_kind)
        tax_total = sum(k["total"] or 0 for k in by_kind if k["kind"] == "tax")
        pay_by_method = q("""SELECT COALESCE(NULLIF(card_brand,''), method) AS method, kind,
                             SUM(CASE WHEN kind='refund' THEN -amount_cents ELSE amount_cents END) AS total, COUNT(*) AS n
                             FROM payments WHERE status='done' AND kind IN ('payment','capture','refund')
                             AND substr(created,1,10) BETWEEN ? AND ? AND stay_id NOT IN (SELECT id FROM stays WHERE status='deleted') GROUP BY 1 ORDER BY total DESC""", frm, to)
        cash_days = q("""SELECT substr(created,1,10) AS day, method, SUM(CASE WHEN kind='refund' THEN -amount_cents ELSE amount_cents END) AS total
                         FROM payments WHERE status='done' AND kind IN ('payment','capture','refund') AND substr(created,1,10) BETWEEN ? AND ?
                         AND stay_id NOT IN (SELECT id FROM stays WHERE status='deleted') GROUP BY 1, 2 ORDER BY 1 DESC""", frm, to)
        stays_ = q("""SELECT s.*, r.number AS room FROM stays s LEFT JOIN rooms r ON r.id=s.room_id
                      WHERE s.arrival BETWEEN ? AND ? AND s.status != 'deleted'""", frm, to)
        arrived = [x for x in stays_ if x["status"] in ("in", "out")]
        cancelled = len([x for x in stays_ if x["status"] == "cancelled"])
        noshow = len([x for x in stays_ if x["status"] == "noshow"])
        avg_len = round(sum(core.nights(x["arrival"], x["departure"]) for x in arrived) / max(1, len(arrived)), 1)
        avg_guests = round(sum(x["adults"] + x["children"] for x in arrived) / max(1, len(arrived)), 1)
        lead = [(date.fromisoformat(x["arrival"]) - date.fromisoformat(x["created"][:10])).days for x in arrived if x.get("created")]
        sources = {}
        for x in arrived:
            sources[x["source"] or "direct"] = sources.get(x["source"] or "direct", 0) + 1
        by_room = q("""SELECT r.number AS room, COUNT(*) AS nights, SUM(c.unit_cents) AS rev FROM charges c JOIN stays s ON s.id=c.stay_id
                       JOIN rooms r ON r.id=s.room_id WHERE c.kind='room' AND c.voided IS NULL AND s.status != 'deleted' AND c.day BETWEEN ? AND ?
                       GROUP BY r.id ORDER BY r.number""", frm, to)
        minibar = q("""SELECT description, SUM(qty) AS qty, SUM(CAST(ROUND(qty * unit_cents) AS INTEGER)) AS total
                       FROM charges WHERE voided IS NULL AND kind='minibar' AND day BETWEEN ? AND ? AND stay_id NOT IN (SELECT id FROM stays WHERE status='deleted')
                       GROUP BY catalog_id ORDER BY qty DESC LIMIT 15""", frm, to)
        damages = q("""SELECT c.*, s.code FROM charges c JOIN stays s ON s.id=c.stay_id
                       WHERE c.kind='damage' AND s.status != 'deleted' AND c.day BETWEEN ? AND ? ORDER BY c.day DESC""", frm, to)
        nationalities = q("""SELECT g.nationality, COUNT(*) AS n FROM stay_guests sg JOIN guests g ON g.id=sg.guest_id
                             JOIN stays s ON s.id=sg.stay_id WHERE s.arrival BETWEEN ? AND ? AND s.status IN ('in','out')
                             GROUP BY g.nationality ORDER BY n DESC""", frm, to)
        siba_rows = q("""SELECT si.status, si.deadline, si.sent_at FROM siba si JOIN stays s ON s.id=si.stay_id
                         WHERE s.arrival BETWEEN ? AND ? AND si.status != 'expected'""", frm, to)
        siba_late = len([x for x in siba_rows if (x["sent_at"] and x["sent_at"][:10] > x["deadline"]) or
                         (not x["sent_at"] and x["deadline"] < core.today())])
        default_pct = float(core.get_settings(con).get("booking_commission_pct") or 0)
        ota = [c.lower() for c in (core.get_settings(con).get("ota_channels") or [])]
        commission = 0
        for x in q("""SELECT s.source, s.commission_pct, c.unit_cents, c.qty FROM charges c JOIN stays s ON s.id=c.stay_id
                      WHERE c.kind='room' AND c.voided IS NULL AND s.status != 'deleted' AND c.day BETWEEN ? AND ?""", frm, to):
            pct = x["commission_pct"] if x["commission_pct"] is not None else (default_pct if (x["source"] or "").lower() in ota else 0)
            commission += int(round(core.line_total(x["qty"], x["unit_cents"]) * pct / 100))
        deleted = q("""SELECT s.id, s.code, s.arrival, s.departure, s.deleted_at, s.deleted_by, s.deleted_approved_by, s.deleted_reason,
                       s.deleted_prev, (SELECT COALESCE(SUM(CASE WHEN p.kind='refund' THEN -p.amount_cents ELSE p.amount_cents END),0)
                       FROM payments p WHERE p.stay_id=s.id AND p.status='done' AND p.kind IN ('payment','capture','refund')) AS paid
                       FROM stays s WHERE s.status='deleted' AND substr(s.deleted_at,1,10) BETWEEN ? AND ? ORDER BY s.deleted_at DESC""",
                    frm, to)
        purged = q("""SELECT ts, who, detail FROM audit WHERE action='stay_purged' AND substr(ts,1,10) BETWEEN ? AND ? ORDER BY ts DESC""",
                   frm, to)
        owed = []
        for x in q("SELECT s.id, s.code, s.status, s.departure FROM stays s WHERE s.status IN ('in','out') AND s.departure >= ?",
                   (date.fromisoformat(frm) - timedelta(days=60)).isoformat()):
            bal = payments.balance(con, x["id"])
            if bal["due"] > 0:
                owed.append({**x, "due": bal["due"]})
    available = max(1, rooms_n * days)
    return jsonify({"from": frm, "to": to, "days": days, "rooms": rooms_n,
                    "occupancy": round(100 * nights_sold / available, 1), "nights_sold": nights_sold,
                    "adr": int(room_rev / nights_sold) if nights_sold else 0, "revpar": int(room_rev / available),
                    "room_revenue": room_rev, "total_revenue": total, "tourist_tax": tax_total,
                    "commission": commission, "net_room_revenue": room_rev - commission,
                    "occupancy_days": occupancy_days, "by_kind": by_kind, "pay_by_method": pay_by_method, "cash_days": cash_days,
                    "stays": len(arrived), "cancelled": cancelled, "noshow": noshow, "avg_length": avg_len,
                    "avg_guests": avg_guests, "avg_lead_days": round(sum(lead) / len(lead), 1) if lead else 0,
                    "sources": sorted(([k, v] for k, v in sources.items()), key=lambda kv: -kv[1]), "by_room": by_room,
                    "minibar": minibar, "damages": damages, "nationalities": nationalities,
                    "siba_total": len(siba_rows), "siba_late": siba_late, "owed": owed, "deleted": deleted, "purged": purged})


@app.route("/api/reports/excel")
@staff("admin")
def reports_excel():
    from openpyxl import Workbook
    r = reports().get_json()
    wb = Workbook()
    ws = wb.active
    ws.title = "Resumo"
    for k, label in (("from", "De"), ("to", "Até"), ("occupancy", "Ocupação %"), ("nights_sold", "Noites vendidas"),
                     ("adr", "Preço médio por noite (€)"), ("revpar", "Receita por quarto disponível (€)"),
                     ("room_revenue", "Receita alojamento (€)"), ("commission", "Comissões das plataformas (€)"),
                     ("net_room_revenue", "Alojamento sem comissões (€)"), ("total_revenue", "Receita total (€)"), ("tourist_tax", "Taxa turística (€)"),
                     ("stays", "Estadias"), ("cancelled", "Canceladas"), ("noshow", "Não compareceram"), ("avg_length", "Duração média (noites)"),
                     ("avg_lead_days", "Antecedência média da reserva (dias)"), ("siba_late", "Boletins SIBA fora de prazo")):
        v = r[k]
        if k in ("adr", "revpar", "room_revenue", "total_revenue", "tourist_tax", "commission", "net_room_revenue"):
            v = round(v / 100, 2)
        ws.append([label, v])
    for title, rows_, cols in (("Ocupação por dia", r["occupancy_days"], ("day", "pct")),
                               ("Pagamentos", r["pay_by_method"], ("method", "n", "total")),
                               ("Caixa por dia", r["cash_days"], ("day", "method", "total")),
                               ("Por quarto", r["by_room"], ("room", "nights", "rev")),
                               ("Nacionalidades", r["nationalities"], ("nationality", "n")),
                               ("Em dívida", r["owed"], ("code", "status", "departure", "due"))):
        w = wb.create_sheet(title[:31])
        w.append(list(cols))
        for x in rows_:
            w.append([round(x[c] / 100, 2) if c in ("total", "rev", "due") else x.get(c) for c in cols])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name=f"HotelDesk_relatorio_{r['from']}_{r['to']}.xlsx")


@app.route("/api/audit")
@staff("admin")
def audit_list():
    q = f"%{request.args.get('q', '')}%"
    with core.db() as con:
        return jsonify(items=core.rows(con.execute(
            "SELECT * FROM audit WHERE action LIKE ? OR detail LIKE ? OR who LIKE ? ORDER BY id DESC LIMIT 400", (q, q, q))))


@app.route("/api/retention", methods=["POST"])
@staff("admin")
def retention_now():
    with core.db(True) as con:
        res = core.retention_run(con)
        log(con, "retention_run", "data", None, res)
    return jsonify(res)


def retention_loop():
    while True:
        try:
            with core.db(True) as con:
                res = core.retention_run(con)
                if any(res.values()):
                    core.audit(con, "system", "retention_run", "data", None, res)
        except Exception as e:
            print("retention failed:", repr(e), flush=True)
        try:
            s = core.get_settings()
            if s.get("backup_dir") and (s.get("backup_last") or "")[:10] != core.today():
                print("backup:", backup_now(s), flush=True)
        except Exception as e:
            print("backup failed:", repr(e), flush=True)
        time.sleep(6 * 3600)


# ------------------------------------------------------------------ reception open / away

def desk_open(s, at=None):
    """Is someone at the reception? 'Away' always wins; reception hours apply only when switched on."""
    if s.get("reception_away"):
        return False
    if not s.get("reception_hours_on"):
        return True
    t = (at or datetime.now()).strftime("%H:%M")
    a, b = s.get("reception_open") or "00:00", s.get("reception_close") or "23:59"
    return a <= t < b if a <= b else (t >= a or t < b)      # hours past midnight (e.g. 22:00 to 02:00)


@app.route("/api/reception", methods=["GET", "POST"])
@staff("reception")
def reception_state():
    s = core.get_settings()
    if request.method == "POST":
        away = bool(body().get("away"))
        with core.db(True) as con:
            core.save_settings(con, {"reception_away": away, "reception_away_since": core.now() if away else ""})
            log(con, "reception_away" if away else "reception_back", "settings")
        s = core.get_settings()
    return jsonify(open=desk_open(s), away=bool(s.get("reception_away")), since=s.get("reception_away_since") or "",
                   hours_on=bool(s.get("reception_hours_on")), hours=[s.get("reception_open"), s.get("reception_close")])


# ------------------------------------------------------------------ tasks

TASK_ORDER = {"lock_code": 0, "lock_revoke": 1, "capture_guarantee": 2, "collect_debt": 3, "ota_close": 4, "ota_reopen": 5}


@app.route("/api/tasks")
@staff("reception")
def tasks_list():
    with core.db() as con:
        items = core.rows(con.execute("""SELECT t.*, s.code, r.number AS room FROM tasks t LEFT JOIN stays s ON s.id=t.stay_id
                                         LEFT JOIN rooms r ON r.id=t.room_id WHERE t.done_at IS NULL ORDER BY t.created""", ()))
    items.sort(key=lambda x: (TASK_ORDER.get(x["kind"], 9), x["due"] or "9999", x["created"]))
    return jsonify(tasks=items)


@app.route("/api/tasks/<int:tid>/done", methods=["POST"])
@staff("reception")
def task_done(tid):
    """Staff did the task outside the program. For a guarantee to charge, the amount is recorded as captured."""
    with core.db(True) as con:
        t = core.one(con.execute("SELECT * FROM tasks WHERE id=? AND done_at IS NULL", (tid,)))
        if not t:
            raise Problem("not_found", 404)
        if t["kind"] == "capture_guarantee" and t["stay_id"]:
            data = json.loads(t["data"] or "{}")
            pa = core.one(con.execute("SELECT * FROM payments WHERE id=? AND status='held'", (data.get("preauth_id"),)))
            if pa:
                amount = min(int(t["amount_cents"] or 0), pa["amount_cents"])
                con.execute("UPDATE payments SET status='captured' WHERE id=?", (pa["id"],))
                con.execute("""INSERT INTO payments(stay_id, kind, method, amount_cents, card_brand, card_last4, provider,
                               provider_ref, auth_code, status, by_user, created, note) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                            (t["stay_id"], "capture", "card", amount, pa["card_brand"], pa["card_last4"], pa["provider"],
                             pa["provider_ref"], pa["auth_code"], "done", who(), core.now(), "kiosk check-out"))
        con.execute("UPDATE tasks SET done_at=?, done_by=? WHERE id=?", (core.now(), who(), tid))
        log(con, "task_done", "stay", t["stay_id"], f"{t['kind']}: {t['text'][:120]}")
    return jsonify(ok=True)


# ------------------------------------------------------------------ booking platforms run by hand (Booking.com...)
# The program keeps, per stay and platform, which nights staff have closed there. Any change (new booking, new dates,
# room change, cancellation, early departure) becomes a task: close these nights / reopen those nights.

def _night_list(arrival, departure):
    d, end, out = date.fromisoformat(arrival), date.fromisoformat(departure), []
    while d < end:
        out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def _ranges(nights):
    """['2026-03-12','2026-03-13','2026-03-15'] -> [('2026-03-12','2026-03-14'), ('2026-03-15','2026-03-16')] (departure dates)."""
    out = []
    for n in sorted(nights):
        d = date.fromisoformat(n)
        if out and out[-1][1] == d:
            out[-1][1] = d + timedelta(days=1)
        else:
            out.append([d, d + timedelta(days=1)])
    return [(a.isoformat(), b.isoformat()) for a, b in out]


def _fmt_ranges(nights_by_room, rooms):
    parts = []
    for rid, nights in sorted(nights_by_room.items()):
        for a, b in _ranges(nights):
            parts.append(f"quarto {rooms.get(rid, '?')}, {a[8:10]}/{a[5:7]} a {b[8:10]}/{b[5:7]} "
                         f"({core.nights(a, b)} {'noite' if core.nights(a, b) == 1 else 'noites'})")
    return "; ".join(parts)


def ota_sync(con, s, st):
    if not s.get("ota_close_tasks"):
        return
    channels = [c for c in (s.get("ota_channels") or []) if c and c.lower() != (st.get("source") or "").lower()]
    today = core.today()
    rooms = {r["id"]: r["number"] for r in con.execute("SELECT id, number FROM rooms")}
    want = set()
    if st["status"] in ("booked", "in") and st["room_id"]:
        want = {(st["room_id"], n) for n in _night_list(st["arrival"], st["departure"]) if n >= today}
    for ch in channels:
        closed = set()
        for t in core.rows(con.execute("""SELECT * FROM tasks WHERE stay_id=? AND kind IN ('ota_close','ota_reopen')
                                          AND ref=? AND done_at IS NOT NULL AND done_by != 'obsolete' ORDER BY done_at, id""",
                                       (st["id"], ch))):
            pairs = {(p[0], p[1]) for p in json.loads(t["data"] or "[]")}
            closed = closed | pairs if t["kind"] == "ota_close" else closed - pairs
        closed = {p for p in closed if p[1] >= today}
        con.execute("""UPDATE tasks SET done_at=?, done_by='obsolete' WHERE stay_id=? AND kind IN ('ota_close','ota_reopen')
                       AND ref=? AND done_at IS NULL""", (core.now(), st["id"], ch))
        for kind, pairs, verb in (("ota_close", want - closed, "Fechar"), ("ota_reopen", closed - want, "Reabrir")):
            if not pairs:
                continue
            by_room = {}
            for rid, n in pairs:
                by_room.setdefault(rid, []).append(n)
            text = f"{verb} no {ch}: {_fmt_ranges(by_room, rooms)}"
            con.execute("""INSERT INTO tasks(kind, stay_id, room_id, text, ref, data, due, created)
                           VALUES(?,?,?,?,?,?,?,?)""", (kind, st["id"], st["room_id"], text, ch,
                                                        json.dumps(sorted([list(p) for p in pairs])), min(n for _, n in pairs),
                                                        core.now()))


# ------------------------------------------------------------------ receipt by email

def receipt_mail(con, s, st):
    """Text and HTML of the bill for the guest's email. Not an invoice: the certified invoice is sent apart."""
    main = core.one(con.execute("SELECT * FROM guests WHERE id=?", (st["main_guest_id"],))) if st["main_guest_id"] else None
    if not main or not main.get("email") or not mailer.configured(s) or not s.get("email_receipts", True):
        return None
    lines = core.rows(con.execute("SELECT * FROM charges WHERE stay_id=? AND voided IS NULL ORDER BY day, id", (st["id"],)))
    bal = payments.balance(con, st["id"])
    hotel = s.get("hotel_name") or "Hotel"
    txt = [f"{hotel}", f"{st['code']} · {st['arrival']} → {st['departure']}", ""]
    rows_h = []
    for c in lines:
        tot = core.line_total(c["qty"], c["unit_cents"])
        q = f"{c['qty']:g} x " if c["qty"] != 1 else ""
        txt.append(f"{q}{c['description']}: {core.money(tot)}")
        rows_h.append(f"<tr><td>{esc_html(q + c['description'])}</td><td style='text-align:right'>{core.money(tot)}</td></tr>")
    txt += ["", f"Total: {core.money(bal['charges'])}", f"Pago / Paid: {core.money(bal['paid'])}",
            f"Em dívida / Due: {core.money(bal['due'])}", "",
            "Este documento não serve de fatura. A fatura é emitida à parte.",
            "This is not an invoice. The invoice is issued separately.", "", hotel,
            " · ".join(x for x in (s.get("hotel_address"), s.get("hotel_phone"), s.get("hotel_email")) if x)]
    html = f"""<div style="font-family:Arial,sans-serif;max-width:560px"><h2 style="margin:0">{esc_html(hotel)}</h2>
      <p style="color:#555">{st['code']} · {st['arrival']} → {st['departure']}</p>
      <table style="width:100%;border-collapse:collapse">{''.join(rows_h)}
      <tr><td style="border-top:1px solid #999"><b>Total</b></td><td style="text-align:right;border-top:1px solid #999"><b>{core.money(bal['charges'])}</b></td></tr>
      <tr><td>Pago / Paid</td><td style="text-align:right">{core.money(bal['paid'])}</td></tr>
      <tr><td>Em dívida / Due</td><td style="text-align:right">{core.money(bal['due'])}</td></tr></table>
      <p style="color:#777;font-size:12px">Este documento não serve de fatura. A fatura é emitida à parte.<br>
      This is not an invoice. The invoice is issued separately.</p></div>"""
    return main["email"], f"{hotel} · {st['code']}", "\n".join(txt), html


def esc_html(t):
    return (str(t or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def do_checkout(con, s, st):
    """What every check-out does, at the desk or at the kiosk. Returns the key results and the mail to send
    (sent by the caller after the database is saved)."""
    revoked = locks.revoke_stay_keys(con, s, st["id"])
    con.execute("UPDATE stays SET status='out', checked_out_at=?, updated=? WHERE id=?", (core.now(), core.now(), st["id"]))
    con.execute("UPDATE rooms SET hk_status='dirty' WHERE id=?", (st["room_id"],))
    con.execute("UPDATE checklists SET closed=COALESCE(closed, ?) WHERE stay_id=? AND phase='checkin'", (core.now(), st["id"]))
    st = get_stay(con, st["id"])
    ota_sync(con, s, st)
    return revoked, receipt_mail(con, s, st)


@app.route("/api/email/test", methods=["POST"])
@staff("admin")
def email_test():
    s = core.get_settings()
    to = str(body().get("to") or s.get("hotel_email") or "")
    try:
        mailer.send(s, to, f"{s.get('hotel_name') or 'Hotel Desk'}: teste / test",
                    "Email de teste do Hotel Desk. Se recebeu esta mensagem, o envio está a funcionar.\n\n"
                    "Hotel Desk test email. If you received it, sending works.")
    except mailer.MailError as e:
        raise Problem(str(e).split(":")[0], other=str(e))
    return jsonify(ok=True)


# ------------------------------------------------------------------ door codes (all doors, all codes)

def _can_see_code(k):
    return k["kind"] != "master" or g.user["role"] == "admin"


@app.route("/api/doors")
@staff("reception")
def doors():
    s = core.get_settings()
    with core.db() as con:
        rooms = core.rows(con.execute("""SELECT r.*, t.name AS type_name FROM rooms r LEFT JOIN room_types t ON t.id=r.type_id
                                         WHERE r.active=1 ORDER BY r.number"""))
        keys = core.rows(con.execute("""SELECT k.*, s.code AS stay_code, r.number AS room FROM keys k
                                        LEFT JOIN stays s ON s.id=k.stay_id LEFT JOIN rooms r ON r.id=k.room_id
                                        WHERE k.status IN ('active','failed') ORDER BY r.number, k.kind, k.id"""))
        history = core.rows(con.execute("""SELECT k.*, s.code AS stay_code, r.number AS room FROM keys k
                                           LEFT JOIN stays s ON s.id=k.stay_id LEFT JOIN rooms r ON r.id=k.room_id
                                           ORDER BY k.id DESC LIMIT 300"""))
        users = core.rows(con.execute("SELECT id, name, role FROM users WHERE active=1 ORDER BY name"))
    low = int(s.get("lock_low_battery") or 25)
    for r in rooms:
        r["provider"] = locks.room_provider_name(s, r)
        try:
            r["state"] = json.loads(r["lock_state"] or "{}")
        except ValueError:
            r["state"] = {}
        bat = r["state"].get("battery")
        r["low_battery"] = isinstance(bat, (int, float)) and bat <= low
        r["codes"] = len([k for k in keys if k["room_id"] == r["id"]])
    for lst in (keys, history):
        for k in lst:
            if not _can_see_code(k):
                k["code"] = "••••••"
    return jsonify(rooms=rooms, keys=keys, history=history, users=users, providers=locks.PROVIDER_NAMES,
                   default_provider=s.get("lock_provider") or "manual")


@app.route("/api/doors/access", methods=["POST"])
@staff("reception")
def doors_access():
    """New staff, cleaning or master code. Master codes (all doors, no end) only by an administrator."""
    b = body()
    kind = b.get("kind")
    if kind == "master" and g.user["role"] != "admin":
        return err("not_allowed", 403)
    label = str(b.get("label") or "").strip()
    if len(label) < 2:
        raise Problem("missing_fields", field="label")
    s = core.get_settings()
    with core.db(True) as con:
        room_ids = b.get("rooms") or []
        if b.get("all_rooms") or kind == "master":
            room_ids = [r[0] for r in con.execute("SELECT id FROM rooms WHERE active=1")]
        vf = (b.get("valid_from") or core.now())[:16]
        vf = vf + ":00" if len(vf) == 16 else vf
        vt = (b.get("valid_to") or "")[:16]
        vt = (vt + ":00") if len(vt) == 16 else None
        if kind == "master":
            vt = None
        if vt and vt <= vf:
            raise Problem("dates_wrong")
        try:
            made = locks.issue_access(con, s, kind, label, room_ids, vf, vt, by=who(), user_id=b.get("user_id"),
                                      code=b.get("code") or None)
        except locks.LockError as e:
            raise Problem(str(e))
        log(con, "door_code_" + kind, "keys", made[0]["id"], f"{label}: {len(made)} doors")
    return jsonify(ok=True, keys=made, code=made[0]["code"] if made else "")


@app.route("/api/doors/revoke", methods=["POST"])
@staff("reception")
def doors_revoke():
    b = body()
    s = core.get_settings()
    with core.db(True) as con:
        if b.get("grp"):
            ks = core.rows(con.execute("SELECT * FROM keys WHERE grp=? AND status IN ('active','failed')", (b["grp"],)))
        else:
            ks = core.rows(con.execute("SELECT * FROM keys WHERE id=? AND status IN ('active','failed')", (b.get("key_id"),)))
        if not ks:
            raise Problem("not_found", 404)
        if any(k["kind"] == "master" for k in ks) and g.user["role"] != "admin":
            return err("not_allowed", 403)
        if any(k["kind"] == "guest" for k in ks) and b.get("grp"):
            raise Problem("bad_action")
        out = [locks.revoke_key(con, s, k, who()) for k in ks]
        log(con, "door_code_revoked", "keys", ks[0]["id"], f"{ks[0]['label'] or ''}: {len(ks)}")
    return jsonify(ok=True, results=out)


@app.route("/api/doors/check", methods=["POST"])
@staff("reception")
def doors_check():
    s = core.get_settings()
    out = {}
    with core.db(True) as con:
        locks.expire_old(con)
        for r in core.rows(con.execute("SELECT * FROM rooms WHERE active=1")):
            st = locks.check_room(con, s, r)
            if st is not None:
                out[r["number"]] = st
    return jsonify(ok=True, rooms=out)


def lock_loop():
    """Every 30 minutes: expired codes are marked, and each lock's battery and connection are read."""
    while True:
        time.sleep(30 * 60)
        try:
            s = core.get_settings()
            with core.db(True) as con:
                locks.expire_old(con)
                for r in core.rows(con.execute("SELECT * FROM rooms WHERE active=1")):
                    locks.check_room(con, s, r)
        except Exception as e:
            print("lock check failed:", repr(e), flush=True)


# ------------------------------------------------------------------ kiosk (guest self-service)

def kiosk_stay_view(con, st):
    room = core.one(con.execute("SELECT number FROM rooms WHERE id=?", (st["room_id"],))) if st["room_id"] else None
    main = core.one(con.execute("SELECT first_name, last_name FROM guests WHERE id=?", (st["main_guest_id"],))) if st["main_guest_id"] else {}
    guests = core.rows(con.execute("""SELECT g.id, g.first_name, g.last_name, g.doc_number IS NOT NULL AS has_doc, sg.is_minor
                                      FROM guests g JOIN stay_guests sg ON sg.guest_id=g.id WHERE sg.stay_id=?""", (st["id"],)))
    return {"id": st["id"], "code": st["code"], "status": st["status"], "arrival": st["arrival"], "departure": st["departure"],
            "adults": st["adults"], "children": st["children"], "nights": core.nights(st["arrival"], st["departure"]),
            "room": room["number"] if room and st["status"] == "in" else None,
            "name": f"{(main or {}).get('first_name') or ''} {(main or {}).get('last_name') or ''}".strip(),
            "guests": [{"id": x["id"], "name": f"{x['first_name'] or ''} {(x['last_name'] or '')[:1]}.", "has_doc": bool(x["has_doc"]),
                        "minor": bool(x["is_minor"])} for x in guests]}


KIOSK_FAILS = {}


def norm_name(t):
    """'Gonçalves-Sá' and 'GONCALVES SA' compare equal (MRZ has no accents, hyphens become spaces)."""
    import unicodedata
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]+", " ", t).strip()


@app.route("/api/kiosk/find", methods=["POST"])
@kiosk_only
def kiosk_find():
    """A guest identifies with the booking code (typed or QR), the door code, or the document (MRZ) plus the last name."""
    b = body()
    key = request.remote_addr
    fails = [t for t in KIOSK_FAILS.get(key, []) if time.time() - t < 600]
    if len(fails) >= 10:
        return err("too_many_tries", 429)
    code = re.sub(r"[^A-Z0-9]", "", str(b.get("code") or "").upper())
    last = norm_name(b.get("last_name"))
    st = None
    with core.db() as con:
        if b.get("mrz"):
            d = mrz.parse(b["mrz"])
            if d.get("ok") and d["valid_checksums"]:
                r = con.execute("""SELECT s.* FROM stays s JOIN stay_guests sg ON sg.stay_id=s.id JOIN guests g ON g.id=sg.guest_id
                                   WHERE g.doc_number=? AND s.status IN ('booked','in') AND s.arrival <= ? AND s.departure >= ?
                                   ORDER BY s.arrival LIMIT 1""", (d["doc_number"], core.today(), core.today())).fetchone()
                st = dict(r) if r else None
                if not st:                        # no document on file yet: match the booking by name and date
                    cands = [dict(x) for x in con.execute("""SELECT s.*, g.last_name AS gl FROM stays s JOIN guests g
                             ON g.id=s.main_guest_id WHERE s.status='booked' AND s.arrival=?""", (core.today(),))]
                    cands = [x for x in cands if norm_name(x["gl"]) == norm_name(d["last_name"])]
                    st = cands[0] if len(cands) == 1 else None
        elif code.isdigit() and 4 <= len(code) <= 10:
            r = con.execute("""SELECT s.* FROM keys k JOIN stays s ON s.id=k.stay_id WHERE k.code=? AND k.status='active'
                               AND s.status='in'""", (code,)).fetchone()
            st = dict(r) if r else None
        elif code:
            r = con.execute("SELECT * FROM stays WHERE code=? AND status IN ('booked','in')", (code,)).fetchone()
            st = dict(r) if r else None
        if st and not b.get("mrz") and not last:
            st = None                          # a code alone is never enough: the last name must match too
        if st and last and not b.get("mrz"):
            main = core.one(con.execute("SELECT last_name FROM guests WHERE id=?", (st["main_guest_id"],))) or {}
            if norm_name(main.get("last_name")) != last:
                st = None
        if not st:
            fails.append(time.time())
            KIOSK_FAILS[key] = fails
            time.sleep(0.5)
            return err("kiosk_not_found", 404)
        return jsonify(stay=kiosk_stay_view(con, st))


@app.route("/api/kiosk/<int:sid>/guest", methods=["POST"])
@kiosk_only
def kiosk_guest(sid):
    """The guest scans each document (MRZ) and adds what the scanner cannot read (residence, email)."""
    b = body()
    d = mrz.parse(b.get("mrz") or "")
    if not d.get("ok") or not d["valid_checksums"]:
        raise Problem("mrz_unreadable")
    if d["expired"]:
        raise Problem("document_expired")
    extra = {k: b.get(k) for k in ("residence_country", "residence_place", "email", "phone", "lang") if b.get(k)}
    extra["consent_copy"] = 0                  # the kiosk never stores a copy of the document
    with core.db(True) as con:
        st = get_stay(con, sid)
        if st["status"] != "booked" or st["arrival"] != core.today():
            raise Problem("kiosk_not_today")
        data = {**guest_from_mrz(d), **extra}
        target, data = booked_placeholder(con, sid, data)
        if target:
            other = con.execute("SELECT id FROM guests WHERE doc_number=? AND doc_country=? AND id != ? AND anonymized IS NULL",
                                (data["doc_number"], data.get("doc_country"), target)).fetchone()
            if other:
                con.execute("DELETE FROM stay_guests WHERE stay_id=? AND guest_id=?", (sid, target))
                if st["main_guest_id"] == target:
                    con.execute("UPDATE stays SET main_guest_id=? WHERE id=?", (other[0], sid))
                    st = get_stay(con, sid)
                target = other[0]
        gid = save_guest(con, data, target)
        age = core.age_on(d.get("birth_date"), st["arrival"])
        con.execute("INSERT INTO stay_guests(stay_id, guest_id, is_minor) VALUES(?,?,?) ON CONFLICT(stay_id, guest_id) DO NOTHING",
                    (sid, gid, 1 if age is not None and age < 18 else 0))
        if not st["main_guest_id"] and not (age is not None and age < 18):
            con.execute("UPDATE stays SET main_guest_id=? WHERE id=?", (gid, sid))
        siba.ensure_rows(con, get_stay(con, sid))
        log(con, "kiosk_guest", "stay", sid, f"guest {gid}")
        return jsonify(ok=True, stay=kiosk_stay_view(con, get_stay(con, sid)))


@app.route("/api/kiosk/<int:sid>/checkin", methods=["POST"])
@kiosk_only
def kiosk_checkin(sid):
    """Self check-in: everything the desk would check, with no warnings accepted on the guest's behalf.
    Anything open sends the guest to the reception, with the reason on the screen."""
    s = core.get_settings()
    b = body()
    with core.db(True) as con:
        st = get_stay(con, sid)
        if st["arrival"] != core.today():
            raise Problem("kiosk_not_today")
        if not b.get("terms_accepted"):
            raise Problem("terms_needed")
        if b.get("signature"):
            import base64
            m = re.match(r"data:image/png;base64,(.+)", b["signature"])
            if m and st["main_guest_id"]:
                gst = core.one(con.execute("SELECT * FROM guests WHERE id=?", (st["main_guest_id"],)))
                _, rel = core.store_file(con, gst, sid, "signature", base64.b64decode(m.group(1)), "png")
                con.execute("UPDATE stays SET signature_file=? WHERE id=?", (rel, sid))
        con.execute("UPDATE stays SET terms_accepted=?, card_on_file_consent=COALESCE(card_on_file_consent, ?) WHERE id=?",
                    (core.now(), core.now() if b.get("card_consent") else None, sid))
        st = get_stay(con, sid)
        block, warn = checkin_problems(con, st, s)
        soft = {"no_signature", "fewer_guests_than_booked"} if b.get("signature") else {"fewer_guests_than_booked"}
        if not s.get("kiosk_guarantee_required", True):
            soft.add("no_guarantee")
        stop = block + [w for w in warn if w.split(":")[0] not in soft]
        if stop:
            log(con, "kiosk_checkin_stopped", "stay", sid, ",".join(stop))
            return jsonify(ok=False, go_to_desk=True, reasons=stop)
        con.execute("UPDATE stays SET status='in', checked_in_at=?, updated=? WHERE id=?", (core.now(), core.now(), sid))
        st = get_stay(con, sid)
        sync_auto_charges(con, st)
        open_checklist(con, st, "checkin", by_guest=True)
        room = core.one(con.execute("SELECT * FROM rooms WHERE id=?", (st["room_id"],)))
        key = locks.issue_key(con, s, st, room)
        siba.ensure_rows(con, st)
        log(con, "kiosk_checkin", "stay", sid, room["number"])
        shown = key["code"] if key and key["status"] == "active" else None
        return jsonify(ok=True, room=room["number"], code=shown, key_status=key["status"] if key else "",
                       valid_to=key["valid_to"] if key else "")


@app.route("/api/kiosk/<int:sid>/checkout", methods=["GET", "POST"])
@kiosk_only
def kiosk_checkout(sid):
    """Self check-out. The guest declares the minibar and sees the bill. Anything owed can be paid here (QR code for
    MB WAY / Multibanco / card on the phone, or the card reader next to the kiosk). If it is not paid:
    - someone at the reception: the guest is sent there;
    - nobody at the reception (outside reception hours, or 'away'): the guest may leave. What the card guarantee
      covers is charged to it (automatically with Stripe, or a task for staff on the bank terminal); the rest goes by
      payment link to the guest's email and stays on the list of amounts owed. The kiosk never promises a charge
      it cannot make."""
    s = core.get_settings()
    b = body() if request.method == "POST" else {}
    action = b.get("action") or ("finish" if request.method == "POST" else "")
    with core.db(request.method == "POST") as con:
        st = get_stay(con, sid)
        if st["status"] != "in":
            raise Problem("stay_not_in_house")
        if request.method == "GET":
            minibar = []
            base = core.one(con.execute("SELECT * FROM checklists WHERE stay_id=? AND phase='checkin' ORDER BY id DESC LIMIT 1", (sid,)))
            if base:
                minibar = core.rows(con.execute("""SELECT cl.catalog_id, c.name_pt, c.name_en, c.name_fr, c.name_es, c.price_cents,
                        COALESCE(cl.counted, cl.expected) AS qty FROM checklist_lines cl JOIN catalog c ON c.id=cl.catalog_id
                        WHERE cl.checklist_id=? AND cl.category='minibar'""", (base["id"],)))
            return jsonify(minibar=minibar, charges=_kiosk_lines(con, sid), balance=payments.balance(con, sid),
                           card_on_file=bool(st["card_on_file_consent"]), pay=_kiosk_pay_options(s), desk_open=desk_open(s))
        if action in ("declare", "finish") and "minibar" in b:
            # a second declaration replaces the first (the guest went back and changed it)
            con.execute("UPDATE charges SET voided=?, void_reason='kiosk: declaração substituída' WHERE stay_id=? AND source='guest' "
                        "AND kind='minibar' AND voided IS NULL", (core.now(), sid))
            for cat_id, n in (b.get("minibar") or {}).items():
                n = int(n or 0)
                if n <= 0:
                    continue
                item = core.one(con.execute("SELECT * FROM catalog WHERE id=? AND category='minibar'", (int(cat_id),)))
                if not item or n > 50:
                    continue
                con.execute("""INSERT INTO charges(stay_id, day, catalog_id, description, qty, unit_cents, vat_rate, kind, source,
                               by_user, created) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                            (sid, core.today(), item["id"], f"{item['name_pt']} (declarado pelo hóspede)", n, item["price_cents"],
                             item["vat_rate"], "minibar", "guest", who(), core.now()))
        bal = payments.balance(con, sid)
        if action == "declare":
            return jsonify(ok=True, charges=_kiosk_lines(con, sid), balance=bal, pay=_kiosk_pay_options(s), desk_open=desk_open(s))
        if action == "pay_qr":
            if not _kiosk_pay_options(s)["qr"] or bal["due"] <= 0:
                raise Problem("bad_action")
            main = core.one(con.execute("SELECT * FROM guests WHERE id=?", (st["main_guest_id"],))) or {}
            r = payments.StripeLink(s).create(bal["due"], st["code"], f"{s.get('hotel_name') or 'Hotel'} · {st['code']}",
                                              main.get("email") or "")
            pid = con.execute("""INSERT INTO payments(stay_id, kind, method, amount_cents, provider, provider_ref, status, by_user,
                                 created, note) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                              (sid, "payment", "link", bal["due"], "stripe_link", r["provider_ref"], "waiting", who(), core.now(),
                               r["url"])).lastrowid
            log(con, "kiosk_paylink", "stay", sid, str(bal["due"]))
            return jsonify(ok=True, url=r["url"], payment_id=pid, amount=bal["due"])
        if action == "pay_reader":
            p = payments.kiosk_reader(s)
            if not p or bal["due"] <= 0:
                raise Problem("bad_action")
            r = p.sale(bal["due"], st["code"])
            pid = con.execute("""INSERT INTO payments(stay_id, kind, method, amount_cents, provider, provider_ref, status, by_user,
                                 created) VALUES(?,?,?,?,?,?,?,?,?)""",
                              (sid, "payment", "card", bal["due"], "stripe", r["provider_ref"], "waiting", who(), core.now())).lastrowid
            log(con, "kiosk_reader", "stay", sid, str(bal["due"]))
            return jsonify(ok=True, payment_id=pid, amount=bal["due"])
        if action == "pay_check":
            row = core.one(con.execute("SELECT * FROM payments WHERE id=? AND stay_id=? AND status='waiting'", (b.get("payment_id"), sid)))
            if not row:
                return jsonify(paid=False, balance=bal)
            paid = False
            if row["provider"] == "stripe_link":
                r = payments.StripeLink(s).status(row["provider_ref"])
                paid = r["paid"]
                amount = r.get("amount") or row["amount_cents"]
                card = {}
            else:
                r = payments.Stripe(s, reader=s.get("stripe_kiosk_reader") or s.get("stripe_reader")).status(row["provider_ref"])
                paid = r["status"] == "succeeded"
                amount = r.get("amount") or row["amount_cents"]
                card = {"brand": r.get("brand", ""), "last4": r.get("last4", "")}
            if paid:
                con.execute("UPDATE payments SET status='done', amount_cents=?, card_brand=COALESCE(NULLIF(?, ''), card_brand), "
                            "card_last4=COALESCE(NULLIF(?, ''), card_last4) WHERE id=?",
                            (amount, card.get("brand", ""), card.get("last4", ""), row["id"]))
                log(con, "kiosk_paid", "stay", sid, f"{row['provider']} {amount}")
            return jsonify(paid=paid, balance=payments.balance(con, sid))
        if action == "pay_cancel":
            row = core.one(con.execute("SELECT * FROM payments WHERE id=? AND stay_id=? AND status='waiting'", (b.get("payment_id"), sid)))
            if row:
                con.execute("UPDATE payments SET status='cancelled' WHERE id=?", (row["id"],))
                if row["provider"] == "stripe":
                    p = payments.kiosk_reader(s)
                    if p:
                        p.cancel_reader()
            return jsonify(ok=True)
        if action != "finish":
            raise Problem("bad_action")
        # ---- finish
        owed, cover, link_sent = bal["due"], 0, False
        if owed > 0:
            if desk_open(s):
                log(con, "kiosk_checkout_stopped", "stay", sid, f"due {owed}, desk open")
                return jsonify(ok=False, go_to_desk=True, reasons=["balance_due"], balance=bal)
            cover, rest = _kiosk_fallback(con, s, st, owed)
            if rest > 0:
                link_sent = _kiosk_debt(con, s, st, rest, cover)
        revoked, mail = do_checkout(con, s, st)
        log(con, "kiosk_checkout", "stay", sid, f"due {owed}; guarantee {cover}; link {link_sent}")
        res = {"ok": True, "balance": bal, "owed": owed, "guarantee": cover, "link_sent": link_sent, "receipt": bool(mail)}
    if mail:
        mailer.send_later(s, *mail, stay_id=sid, what="receipt")
    return jsonify(res)


def _kiosk_lines(con, sid):
    return [{"description": c["description"], "total": core.line_total(c["qty"], c["unit_cents"])}
            for c in core.rows(con.execute("SELECT * FROM charges WHERE stay_id=? AND voided IS NULL ORDER BY day, id", (sid,)))]


def _kiosk_pay_options(s):
    return {"qr": bool(s.get("kiosk_pay_qr") and s.get("stripe_secret")), "reader": bool(payments.kiosk_reader(s))}


def _kiosk_fallback(con, s, st, owed):
    """Charges the card guarantee for what it covers. Stripe guarantees are captured now; bank-terminal guarantees
    become a task for staff, due before the hold expires. Returns (covered, still owed)."""
    if not st["card_on_file_consent"]:
        return 0, owed
    cover = 0
    for pa in core.rows(con.execute("""SELECT * FROM payments WHERE stay_id=? AND kind='preauth' AND status='held'
                                       ORDER BY amount_cents DESC""", (st["id"],))):
        part = min(owed - cover, pa["amount_cents"])
        if part <= 0:
            break
        done = False
        if pa["provider"] == "stripe" and s.get("stripe_secret"):
            try:
                payments.Stripe(s).capture(pa["provider_ref"], part)
                con.execute("UPDATE payments SET status='captured' WHERE id=?", (pa["id"],))
                con.execute("""INSERT INTO payments(stay_id, kind, method, amount_cents, card_brand, card_last4, provider,
                               provider_ref, status, by_user, created, note) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                            (st["id"], "capture", "card", part, pa["card_brand"], pa["card_last4"], "stripe", pa["provider_ref"],
                             "done", who(), core.now(), "kiosk check-out"))
                done = True
            except payments.PaymentError as e:
                core.audit(con, who(), "kiosk_capture_failed", "stay", st["id"], str(e))
        if not done:
            room = core.one(con.execute("SELECT number FROM rooms WHERE id=?", (st["room_id"],))) or {}
            core.add_task(con, "capture_guarantee",
                          f"Cobrar {core.money(part)} da garantia (cartão {pa['card_brand'] or ''} ****{pa['card_last4'] or ''}, "
                          f"autorização {pa['auth_code'] or '—'}) no terminal do banco. Quarto {room.get('number', '')}, "
                          f"check-out no quiosque. Fazer antes de {(pa['expires'] or '')[:10]}.",
                          stay_id=st["id"], room_id=st["room_id"], amount_cents=part, ref=f"pa{pa['id']}", due=pa["expires"],
                          data={"preauth_id": pa["id"]})
        cover += part
    return cover, owed - cover


def _kiosk_debt(con, s, st, rest, cover):
    """What the guarantee does not cover: a payment link by email when possible, and always a task for staff."""
    main = core.one(con.execute("SELECT * FROM guests WHERE id=?", (st["main_guest_id"],))) or {}
    email = main.get("email") or ""
    sent = False
    if email and s.get("stripe_secret") and mailer.configured(s):
        try:
            r = payments.StripeLink(s).create(rest, st["code"], f"{s.get('hotel_name') or 'Hotel'} · {st['code']}", email)
            con.execute("""INSERT INTO payments(stay_id, kind, method, amount_cents, provider, provider_ref, status, by_user,
                           created, note) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                        (st["id"], "payment", "link", rest, "stripe_link", r["provider_ref"], "waiting", who(), core.now(), r["url"]))
            hotel = s.get("hotel_name") or "Hotel"
            mailer.send_later(s, email, f"{hotel} · {st['code']}: {core.money(rest)}",
                              f"{hotel}\n\nFicou por pagar {core.money(rest)} da sua estadia {st['code']}. Pode pagar aqui "
                              f"(MB WAY, Multibanco ou cartão):\n{r['url']}\n\n"
                              f"{core.money(rest)} of your stay {st['code']} is still unpaid. You can pay here "
                              f"(MB WAY, Multibanco or card):\n{r['url']}\n\nObrigado / Thank you.",
                              stay_id=st["id"], what="payment_link")
            sent = True
        except payments.PaymentError as e:
            core.audit(con, who(), "kiosk_paylink_failed", "stay", st["id"], str(e))
    room = core.one(con.execute("SELECT number FROM rooms WHERE id=?", (st["room_id"],))) or {}
    how = (f"link de pagamento enviado para {email}" if sent else
           f"sem link enviado: contactar {email or main.get('phone') or 'o hóspede'}")
    core.add_task(con, "collect_debt", f"Saiu no quiosque a dever {core.money(rest)} (quarto {room.get('number', '')}"
                  f"{', garantia cobriu ' + core.money(cover) if cover else ', sem garantia'}): {how}.",
                  stay_id=st["id"], room_id=st["room_id"], amount_cents=rest, ref="debt")
    return sent


# ------------------------------------------------------------------ guest display (second screen at the desk)

def display_key():
    return "local" if g.device["id"] == 0 else str(g.device["id"])


@app.route("/api/display/show", methods=["POST"])
@staff("reception")
def display_show():
    """Reception sends the stay to the guest screen: the guest checks the data, ticks the consents and signs."""
    b = body()
    target = str(b.get("display") or "local")
    with core.db() as con:
        st = stay_full(con, int(b["stay_id"]))
    main = next((x for x in st["guests"] if x["id"] == st["main_guest_id"]), {})
    view = {"stay_id": st["id"], "code": st["code"], "arrival": st["arrival"], "departure": st["departure"],
            "nights": st["nights"], "room": (st["room"] or {}).get("number"), "lang": main.get("lang") or b.get("lang") or "en",
            "guests": [{"name": f"{x['first_name'] or ''} {x['last_name'] or ''}", "doc": (x.get("doc_number") or "")[-4:],
                        "nationality": x.get("nationality")} for x in st["guests"]],
            "total": st["balance"]["charges"], "ask": b.get("ask") or ["terms", "card", "copy", "sign"], "ts": time.time()}
    with DISPLAY_LOCK:
        DISPLAY[target] = {"view": view, "answer": None}
    return jsonify(ok=True)


@app.route("/api/display/state")
def display_state():
    if g.device["kind"] not in ("display", "reception"):
        return err("not_for_this_device", 403)
    k = display_key() if g.device["kind"] == "display" else str(request.args.get("display") or "local")
    with DISPLAY_LOCK:
        d = DISPLAY.get(k) or {}
    return jsonify(view=d.get("view"), answer=d.get("answer"))


@app.route("/api/display/answer", methods=["POST"])
def display_answer():
    if g.device["kind"] not in ("display", "reception"):
        return err("not_for_this_device", 403)
    k = display_key() if g.device["kind"] == "display" else "local"
    b = body()
    with DISPLAY_LOCK:
        d = DISPLAY.get(k)
        if not d or not d.get("view") or d["view"]["stay_id"] != b.get("stay_id"):
            return err("nothing_shown", 409)
    sid = int(b["stay_id"])
    import base64
    with core.db(True) as con:
        st = get_stay(con, sid)
        if b.get("signature"):
            m = re.match(r"data:image/png;base64,(.+)", b["signature"])
            if m and st["main_guest_id"]:
                gst = core.one(con.execute("SELECT * FROM guests WHERE id=?", (st["main_guest_id"],)))
                _, rel = core.store_file(con, gst, sid, "signature", base64.b64decode(m.group(1)), "png")
                con.execute("UPDATE stays SET signature_file=? WHERE id=?", (rel, sid))
        if b.get("terms"):
            con.execute("UPDATE stays SET terms_accepted=? WHERE id=?", (core.now(), sid))
        if b.get("card"):
            con.execute("UPDATE stays SET card_on_file_consent=? WHERE id=?", (core.now(), sid))
        if "copy" in b and st["main_guest_id"]:
            con.execute("UPDATE guests SET consent_copy=? WHERE id=?", (1 if b.get("copy") else 0, st["main_guest_id"]))
        core.audit(con, "guest", "guest_signed", "stay", sid, {k: bool(b.get(k)) for k in ("terms", "card", "copy")},
                   device=g.device["name"])
    with DISPLAY_LOCK:
        DISPLAY[k] = {"view": None, "answer": {k2: bool(b.get(k2)) for k2 in ("terms", "card", "copy", "signature")} | {"stay_id": sid}}
    return jsonify(ok=True)


# ------------------------------------------------------------------ program updates (UPDATE zip, like the other programs)

UPDATE_FILES = ("core.py", "countries_iso.py", "mrz.py", "hardware.py", "locks.py", "payments.py", "siba.py", "emrtd.py", "hotel.py", "BUILD.txt")


def current_build():
    try:
        from build_info import BUILD
    except ImportError:
        BUILD = "0"
    st = json.loads(os.environ.get("HOTEL_DESK_STATUS") or "{}")
    return st.get("update") if st.get("active") else (st.get("build") or BUILD)


@app.route("/api/update/install", methods=["POST"])
@staff("admin")
def update_install():
    """Checks the UPDATE zip and puts its files in the update folder. Nothing changes when anything is wrong.
    The launcher (app.py) uses them at the next start, only when they are newer than the program itself."""
    import shutil
    import zipfile
    f = request.files.get("file")
    if not f:
        raise Problem("no_file")
    try:
        zf = zipfile.ZipFile(io.BytesIO(f.read()))
    except zipfile.BadZipFile:
        raise Problem("upd_not_update")
    names = [n for n in zf.namelist() if not n.endswith("/") and ".." not in n and not n.startswith("/")]
    prefix = ""
    if "hotel.py" not in names:                  # zipped with its folder: HotelDesk-update-V0.1.1/hotel.py
        tops = {n.split("/", 1)[0] for n in names if "/" in n}
        if len(tops) == 1 and f"{next(iter(tops))}/hotel.py" in names:
            prefix = next(iter(tops)) + "/"
    files = {}
    for n in names:
        rel = n[len(prefix):] if prefix and n.startswith(prefix) else n
        if rel in UPDATE_FILES or rel.startswith(("templates/", "static/")):
            files[rel] = zf.read(n)
    if not {"BUILD.txt", "hotel.py"} <= set(files):
        raise Problem("upd_not_update")
    build = files["BUILD.txt"].decode("utf-8", "replace").strip()
    if not re.fullmatch(r"\d{8}-\d{6}", build):
        raise Problem("upd_not_update")
    if build <= current_build():
        raise Problem("upd_older")
    m = re.search(r'^APP_VERSION = "([^"]+)"', files["hotel.py"].decode("utf-8", "replace"), re.M)
    dst = os.path.join(core.APP_DIR, "update")
    os.makedirs(dst, exist_ok=True)
    for name in os.listdir(dst):
        pth = os.path.join(dst, name)
        shutil.rmtree(pth, ignore_errors=True) if os.path.isdir(pth) else os.remove(pth)
    for rel in sorted(files, key=lambda r: r == "BUILD.txt"):          # BUILD.txt last: a half copy is never used
        out = os.path.join(dst, *rel.split("/"))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "wb") as o:
            o.write(files[rel])
    with core.db(True) as con:
        log(con, "update_installed", "program", None, (m.group(1) if m else "") + " " + build)
    return jsonify(ok=True, version=m.group(1) if m else "", build=build)


@app.route("/api/update/status")
@staff("admin")
def update_status():
    return jsonify(version=APP_VERSION, build=current_build(), status=json.loads(os.environ.get("HOTEL_DESK_STATUS") or "{}"),
                   data=core.DATA)


@app.route("/api/restart", methods=["POST"])
@staff("admin")
def restart():
    """Starts a new copy of the program and closes this one (to use an update just installed)."""
    import subprocess
    if not getattr(sys, "frozen", False):
        raise Problem("restart_by_hand")
    exe = sys.executable
    def go():
        time.sleep(0.8)
        subprocess.Popen([exe], cwd=os.path.dirname(exe), close_fds=True)
        os._exit(0)
    threading.Thread(target=go, daemon=True).start()
    return jsonify(ok=True)


# ------------------------------------------------------------------ files out of the desk window

@app.route("/api/save_local", methods=["POST"])
@staff("reception")
def save_local():
    """In the program's own window a browser download does not work: the file is saved in the exports folder
    of this computer and shown in Explorer / Finder."""
    if not is_local():
        raise Problem("only_this_computer", 403)
    f = request.files.get("file")
    if not f:
        raise Problem("no_file")
    name = re.sub(r"[^\w.\- ]+", "_", os.path.basename(f.filename or "file"))[:80] or "file"
    core.ensure_dirs()
    path = os.path.join(core.EXPORTS, f"{datetime.now().strftime('%Y%m%d-%H%M%S')}_{name}")
    f.save(path)
    reveal(path)
    return jsonify(ok=True, path=path)


def reveal(path):
    import subprocess
    try:
        if os.name == "nt":
            subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", path])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(path)])
    except OSError:
        pass


# ------------------------------------------------------------------ backups

def backup_now(s=None):
    """A copy of the database (consistent even while in use) and of the guest files, in the folder set in Settings.
    Keeps the last N copies. The copy holds personal data: the folder must be on an encrypted drive."""
    import zipfile
    s = s or core.get_settings()
    folder = (s.get("backup_dir") or "").strip()
    if not folder:
        return {"ok": False, "error": "no_backup_folder"}
    os.makedirs(folder, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    tmp_db = os.path.join(core.DATA, f"backup_{stamp}.db")
    src = core.connect()
    dst = __import__("sqlite3").connect(tmp_db)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    out = os.path.join(folder, f"HotelDesk_backup_{stamp}.zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(tmp_db, "hotel.db")
        for base, _, names in os.walk(core.FILES):
            for n in names:
                p = os.path.join(base, n)
                z.write(p, os.path.join("files", os.path.relpath(p, core.FILES)))
    os.remove(tmp_db)
    old = sorted(f for f in os.listdir(folder) if f.startswith("HotelDesk_backup_") and f.endswith(".zip"))
    for f in old[:-max(1, int(s.get("backup_keep") or 14))]:
        try:
            os.remove(os.path.join(folder, f))
        except OSError:
            pass
    with core.db(True) as con:
        core.save_settings(con, {"backup_last": core.now()})
    return {"ok": True, "path": out}


@app.route("/api/backup", methods=["POST"])
@staff("admin")
def backup_api():
    r = backup_now()
    with core.db(True) as con:
        log(con, "backup", "data", None, r.get("path") or r.get("error"))
    if not r["ok"]:
        raise Problem(r["error"])
    return jsonify(r)


@app.route("/api/restore", methods=["POST"])
@staff("admin")
def restore_api():
    """Prepares a backup zip to replace the current data at the next start. Checks it is a real Hotel Desk backup."""
    import shutil
    import sqlite3
    import zipfile
    f = request.files.get("file")
    if not f:
        raise Problem("no_file")
    tmp = os.path.join(core.DATA, "restore_upload.zip")
    f.save(tmp)
    shutil.rmtree(core.RESTORE_DIR, ignore_errors=True)
    try:
        try:
            z = zipfile.ZipFile(tmp)
        except zipfile.BadZipFile:
            raise Problem("not_a_backup")
        with z:
            names = z.namelist()
            if "hotel.db" not in names:
                raise Problem("not_a_backup")
            os.makedirs(core.RESTORE_DIR, exist_ok=True)
            root = os.path.realpath(core.RESTORE_DIR)
            for n in names:
                if n.endswith("/") or not (n == "hotel.db" or n.startswith("files/")):
                    continue
                dest = os.path.realpath(os.path.join(root, n))
                if not dest.startswith(root + os.sep):          # a path that tries to leave the folder
                    continue
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with z.open(n) as src, open(dest, "wb") as out:
                    shutil.copyfileobj(src, out)
        con = sqlite3.connect(os.path.join(core.RESTORE_DIR, "hotel.db"))
        try:
            ok = con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            n_stays = con.execute("SELECT COUNT(*) FROM stays").fetchone()[0] if "stays" in tables else 0
            last = con.execute("SELECT MAX(ts) FROM audit").fetchone()[0] if "audit" in tables else ""
        except sqlite3.DatabaseError:
            ok, tables = False, set()
        finally:
            con.close()
        if not ok or not {"stays", "guests", "settings"} <= tables:
            shutil.rmtree(core.RESTORE_DIR, ignore_errors=True)
            raise Problem("not_a_backup")
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
    with core.db(True) as con:
        log(con, "restore_prepared", "data", None, f"{n_stays} stays, last action {last}")
    return jsonify(ok=True, stays=n_stays, last=last or "", frozen=bool(getattr(sys, "frozen", False)))


# ------------------------------------------------------------------ start

def serve(host, prt):
    from werkzeug.serving import make_server
    srv = make_server(host, prt, app, threaded=True)
    srv.serve_forever()


def main():
    core.ensure_dirs()
    restored = None
    try:
        restored = core.apply_pending_restore()
    except OSError as e:
        print("restore failed:", e, flush=True)
    core.init_db()
    if getattr(sys, "frozen", False) or sys.stdout is None:
        sys.stdout = sys.stderr = open(os.path.join(core.DATA, "hotel.log"), "a", encoding="utf-8", buffering=1)
    print("--- start", APP_VERSION, time.strftime("%Y-%m-%d %H:%M:%S"), flush=True)
    if restored:
        print("backup restored; previous data kept in", restored, flush=True)
    app.secret_key = core.secret_key()
    s = core.get_settings()
    prt = port()
    host = "0.0.0.0" if s.get("lan_enabled", True) else "127.0.0.1"
    try:
        t = threading.Thread(target=serve, args=(host, prt), daemon=True)
        t.start()
    except OSError as e:
        print("server failed:", e, flush=True)
        raise
    threading.Thread(target=retention_loop, daemon=True).start()
    threading.Thread(target=lock_loop, daemon=True).start()
    url = f"http://127.0.0.1:{prt}/"
    for _ in range(50):
        try:
            socket.create_connection(("127.0.0.1", prt), timeout=0.2).close()
            break
        except OSError:
            time.sleep(0.1)
    class DeskApi:
        def screens(self):
            return hardware.screens()

        def open_display(self, index=1):
            """Guest display, full screen, on the screen chosen (HDMI / USB-C / DisplayPort: all are 'screens')."""
            import webview
            scr = webview.screens
            target = scr[index] if 0 <= index < len(scr) else (scr[-1] if scr else None)
            kw = {"fullscreen": True, "background_color": "#000000"}
            if target is not None:
                kw["screen"] = target
            try:
                webview.create_window("Hotel Desk · guest", url + "display", **kw)
            except TypeError:                # older pywebview without screen=
                kw.pop("screen", None)
                webview.create_window("Hotel Desk · guest", url + "display", **kw)
            return True

    try:
        import webview
        # Always maximized on the screen it opens on, whatever its size. The smallest size it can be dragged to is
        # taken from that screen, so the window never ends up bigger than a small display.
        sw, sh = 1366, 768
        try:
            scr = webview.screens[0]
            sw, sh = int(scr.width), int(scr.height)
        except Exception:
            pass
        win = webview.create_window(f"Hotel Desk V{APP_VERSION} by Eiger Visuals", url, width=min(1366, sw), height=min(860, sh),
                                    maximized=True, min_size=(min(900, sw - 40), min(600, sh - 80)),
                                    background_color="#000000", js_api=DeskApi())

        def _maximize():
            try:
                win.maximize()
            except Exception:
                pass
        win.events.shown += _maximize
        webview.start(gui="edgechromium" if os.name == "nt" else None)
    except Exception as e:
        print("own window not available:", repr(e), flush=True)
        webbrowser.open(url)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
    os._exit(0)


if __name__ == "__main__":
    main()
