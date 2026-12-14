"""Hotel Desk engine: where data lives, the database, settings, money, audit and the retention clean-up.

All money is kept in cents (integers). Dates are ISO strings (YYYY-MM-DD), times are ISO with seconds, local time.
No card number (PAN), expiry date or security code is ever stored: there is no column for them.
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import sqlite3
import sys
import threading
import time
from contextlib import contextmanager
from datetime import date, datetime, timedelta


def _windows_home():
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    return os.path.join(base, "Programs", "HotelDesk")


if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(sys.executable)
    if sys.platform == "darwin":
        APP_DIR = os.path.expanduser("~/Library/Application Support/HotelDesk")
    elif os.name == "nt":
        APP_DIR = _windows_home()
    RES_DIR = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
else:
    APP_DIR = RES_DIR = os.path.dirname(os.path.abspath(__file__))

APP_DIR = os.environ.get("HOTEL_DESK_HOME") or APP_DIR          # tests and a second install use their own folder
DATA = os.path.join(APP_DIR, "data")
FILES = os.path.join(DATA, "files")          # guest folders: scans, signatures, damage photos
DB_PATH = os.path.join(DATA, "hotel.db")
EXPORTS = os.path.join(DATA, "exports")

WRITE_LOCK = threading.RLock()


def ensure_dirs():
    for d in (DATA, FILES, EXPORTS):
        os.makedirs(d, exist_ok=True)


# ------------------------------------------------------------------ database

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'reception',
  pin_hash TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, created TEXT);
CREATE TABLE IF NOT EXISTS devices (
  id INTEGER PRIMARY KEY, name TEXT, kind TEXT NOT NULL, token_hash TEXT NOT NULL UNIQUE,
  created TEXT, last_seen TEXT, last_ip TEXT, screen TEXT, active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS pairing (code TEXT PRIMARY KEY, kind TEXT, name TEXT, expires REAL);
CREATE TABLE IF NOT EXISTS room_types (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, capacity INTEGER NOT NULL DEFAULT 2,
  rate_cents INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS rooms (
  id INTEGER PRIMARY KEY, number TEXT NOT NULL UNIQUE, type_id INTEGER, floor TEXT,
  hk_status TEXT NOT NULL DEFAULT 'clean', out_of_order INTEGER NOT NULL DEFAULT 0,
  lock_ref TEXT, notes TEXT, active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS catalog (
  id INTEGER PRIMARY KEY, code TEXT, category TEXT NOT NULL,
  name_pt TEXT, name_en TEXT, name_fr TEXT, name_es TEXT,
  price_cents INTEGER NOT NULL DEFAULT 0, vat_rate REAL NOT NULL DEFAULT 23,
  unit TEXT, guest_visible INTEGER NOT NULL DEFAULT 1, active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS room_items (
  id INTEGER PRIMARY KEY, room_id INTEGER, type_id INTEGER, catalog_id INTEGER NOT NULL,
  qty INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS guests (
  id INTEGER PRIMARY KEY, first_name TEXT, last_name TEXT, nationality TEXT, birth_date TEXT,
  birth_place TEXT, sex TEXT, residence_country TEXT, residence_place TEXT, address TEXT,
  email TEXT, phone TEXT, nif TEXT, lang TEXT,
  doc_type TEXT, doc_number TEXT, doc_country TEXT, doc_expiry TEXT, doc_source TEXT,
  consent_copy INTEGER NOT NULL DEFAULT 0, consent_marketing INTEGER NOT NULL DEFAULT 0,
  created TEXT, updated TEXT, anonymized TEXT);
CREATE INDEX IF NOT EXISTS guests_doc ON guests(doc_number);
CREATE TABLE IF NOT EXISTS stays (
  id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, room_id INTEGER, status TEXT NOT NULL DEFAULT 'booked',
  arrival TEXT NOT NULL, departure TEXT NOT NULL, checked_in_at TEXT, checked_out_at TEXT,
  adults INTEGER NOT NULL DEFAULT 1, children INTEGER NOT NULL DEFAULT 0,
  rate_cents INTEGER NOT NULL DEFAULT 0, source TEXT, notes TEXT, main_guest_id INTEGER,
  signature_file TEXT, terms_accepted TEXT, card_on_file_consent TEXT,
  legal_hold INTEGER NOT NULL DEFAULT 0, external_invoice TEXT, created TEXT, updated TEXT);
CREATE INDEX IF NOT EXISTS stays_dates ON stays(arrival, departure);
CREATE TABLE IF NOT EXISTS stay_guests (stay_id INTEGER NOT NULL, guest_id INTEGER NOT NULL,
  is_minor INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (stay_id, guest_id));
CREATE TABLE IF NOT EXISTS guest_files (
  id INTEGER PRIMARY KEY, guest_id INTEGER, stay_id INTEGER, kind TEXT, path TEXT, created TEXT, purged TEXT);
CREATE TABLE IF NOT EXISTS keys (
  id INTEGER PRIMARY KEY, stay_id INTEGER, room_id INTEGER, provider TEXT, method TEXT, code TEXT,
  provider_ref TEXT, valid_from TEXT, valid_to TEXT, status TEXT NOT NULL DEFAULT 'active',
  error TEXT, created TEXT, revoked TEXT);
CREATE TABLE IF NOT EXISTS checklists (
  id INTEGER PRIMARY KEY, stay_id INTEGER, room_id INTEGER, phase TEXT NOT NULL,
  by_user TEXT, by_guest INTEGER NOT NULL DEFAULT 0, created TEXT, closed TEXT);
CREATE TABLE IF NOT EXISTS checklist_lines (
  id INTEGER PRIMARY KEY, checklist_id INTEGER NOT NULL, catalog_id INTEGER, name TEXT, category TEXT,
  expected INTEGER NOT NULL DEFAULT 0, counted INTEGER, state TEXT, note TEXT, photo TEXT,
  unit_cents INTEGER NOT NULL DEFAULT 0, vat_rate REAL NOT NULL DEFAULT 23);
CREATE TABLE IF NOT EXISTS charges (
  id INTEGER PRIMARY KEY, stay_id INTEGER NOT NULL, day TEXT, catalog_id INTEGER, description TEXT,
  qty REAL NOT NULL DEFAULT 1, unit_cents INTEGER NOT NULL DEFAULT 0, vat_rate REAL NOT NULL DEFAULT 23,
  kind TEXT NOT NULL DEFAULT 'extra', source TEXT, by_user TEXT, after_departure INTEGER NOT NULL DEFAULT 0,
  voided TEXT, void_reason TEXT, created TEXT);
CREATE TABLE IF NOT EXISTS payments (
  id INTEGER PRIMARY KEY, stay_id INTEGER NOT NULL, kind TEXT NOT NULL, method TEXT,
  amount_cents INTEGER NOT NULL DEFAULT 0, card_brand TEXT, card_last4 TEXT, provider TEXT,
  provider_ref TEXT, auth_code TEXT, status TEXT, expires TEXT, by_user TEXT, created TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS requests (
  id INTEGER PRIMARY KEY, stay_id INTEGER, room_id INTEGER, catalog_id INTEGER, qty INTEGER NOT NULL DEFAULT 1,
  note TEXT, status TEXT NOT NULL DEFAULT 'open', created TEXT, done_at TEXT, done_by TEXT, charge_id INTEGER);
CREATE TABLE IF NOT EXISTS siba (
  id INTEGER PRIMARY KEY, stay_id INTEGER NOT NULL, guest_id INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
  deadline TEXT, file_number INTEGER, sent_at TEXT, response TEXT, UNIQUE(stay_id, guest_id));
CREATE TABLE IF NOT EXISTS audit (
  id INTEGER PRIMARY KEY, ts TEXT, who TEXT, device TEXT, action TEXT, entity TEXT, entity_id INTEGER, detail TEXT);
CREATE TABLE IF NOT EXISTS counters (name TEXT PRIMARY KEY, value INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS tasks (
  id INTEGER PRIMARY KEY, kind TEXT NOT NULL, stay_id INTEGER, room_id INTEGER, amount_cents INTEGER,
  text TEXT, ref TEXT, data TEXT, due TEXT, created TEXT, done_at TEXT, done_by TEXT);
CREATE INDEX IF NOT EXISTS tasks_open ON tasks(done_at, kind);
"""

# Columns added after V0.2.0. Each is added once, on an existing database, when the program starts.
MIGRATIONS = [
    ("keys", "kind", "TEXT NOT NULL DEFAULT 'guest'"), ("keys", "label", "TEXT"), ("keys", "grp", "TEXT"),
    ("keys", "by_user", "TEXT"), ("keys", "user_id", "INTEGER"),
    ("rooms", "lock_provider", "TEXT"), ("rooms", "lock_state", "TEXT"), ("rooms", "lock_checked", "TEXT"),
    ("stays", "deleted_prev", "TEXT"), ("stays", "deleted_at", "TEXT"), ("stays", "deleted_by", "TEXT"),
    ("stays", "deleted_approved_by", "TEXT"), ("stays", "deleted_reason", "TEXT"), ("users", "badge_hash", "TEXT"),
    ("stays", "ext_ref", "TEXT"), ("stays", "commission_pct", "REAL"), ("stays", "ota_prepaid", "INTEGER NOT NULL DEFAULT 0"),
]


def migrate(con):
    for table, col, decl in MIGRATIONS:
        cols = {r[1] for r in con.execute(f"PRAGMA table_info({table})")}
        if col not in cols:
            con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")


def connect():
    ensure_dirs()
    con = sqlite3.connect(DB_PATH, timeout=15, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA busy_timeout=15000")
    return con


_INIT_DONE = {"path": None}
RESTORE_DIR = os.path.join(DATA, "restore_pending")


def apply_pending_restore():
    """Called at start, before the database is opened: a backup chosen in Settings replaces the current data.
    The current data is moved aside to data/before_restore_<time>, never deleted."""
    import shutil
    new_db = os.path.join(RESTORE_DIR, "hotel.db")
    if not os.path.exists(new_db):
        return None
    aside = os.path.join(DATA, "before_restore_" + datetime.now().strftime("%Y%m%d-%H%M%S"))
    os.makedirs(aside, exist_ok=True)
    for n in ("hotel.db", "hotel.db-wal", "hotel.db-shm", "files"):
        p = os.path.join(DATA, n)
        if os.path.exists(p):
            shutil.move(p, os.path.join(aside, n))
    shutil.move(new_db, DB_PATH)
    if os.path.isdir(os.path.join(RESTORE_DIR, "files")):
        shutil.move(os.path.join(RESTORE_DIR, "files"), FILES)
    shutil.rmtree(RESTORE_DIR, ignore_errors=True)
    os.makedirs(FILES, exist_ok=True)
    _INIT_DONE["path"] = None
    return aside


def init_db():
    if _INIT_DONE["path"] == DB_PATH and os.path.exists(DB_PATH):
        return
    with WRITE_LOCK:
        con = connect()
        try:
            con.executescript(SCHEMA)
            migrate(con)
        finally:
            con.close()
    _INIT_DONE["path"] = DB_PATH


@contextmanager
def db(write=False):
    """One connection per use. Writes are serialised and run in one transaction: all or nothing."""
    init_db()
    con = connect()
    try:
        if write:
            with WRITE_LOCK:
                con.execute("BEGIN IMMEDIATE")
                try:
                    yield con
                    con.execute("COMMIT")
                except BaseException:
                    con.execute("ROLLBACK")
                    raise
        else:
            yield con
    finally:
        con.close()


def rows(cur):
    return [dict(r) for r in cur.fetchall()]


def one(cur):
    r = cur.fetchone()
    return dict(r) if r else None


def now():
    return datetime.now().replace(microsecond=0).isoformat()


def today():
    return date.today().isoformat()


def next_counter(con, name, start=1):
    r = con.execute("SELECT value FROM counters WHERE name=?", (name,)).fetchone()
    v = (r[0] + 1) if r else start
    con.execute("INSERT INTO counters(name, value) VALUES(?, ?) ON CONFLICT(name) DO UPDATE SET value=excluded.value",
                (name, v))
    return v


# ------------------------------------------------------------------ settings

DEFAULTS = {
    "setup_done": False,
    "hotel_name": "", "hotel_short": "", "hotel_nif": "", "hotel_address": "", "hotel_postcode": "",
    "hotel_locality": "", "hotel_postal_zone": "", "hotel_phone": "", "hotel_email": "", "hotel_contact": "",
    "rnet_rnal": "",
    "country": "PT", "currency": "EUR", "lang": "pt", "date_format": "DD/MM/YYYY",
    "checkin_time": "15:00", "checkout_time": "11:00",
    "lan_enabled": True, "port": 8750, "staff_lock_minutes": 10,
    "kiosk_idle_seconds": 90, "kiosk_guarantee_required": True, "kiosk_langs": ["pt", "en", "fr", "es"],
    # tourist tax (taxa turística): off by default, set per municipality
    "tourist_tax_on": False, "tourist_tax_cents": 200, "tourist_tax_max_nights": 7, "tourist_tax_min_age": 13,
    "tourist_tax_vat": 0,
    "room_vat": 6,                         # accommodation VAT in mainland Portugal (reduced rate); check per region
    # SIBA (boletins de alojamento for foreign guests)
    "siba_on": True, "siba_unit": "", "siba_establishment": "00", "siba_key": "",
    "siba_url": "https://siba.ssi.gov.pt/baws/boletinsalojamento.asmx", "siba_auto_send": False,
    # data retention (days / years). Legal hold on a stay stops every clean-up for it.
    "keep_doc_scans_days": 30, "keep_siba_days": 365, "keep_guest_years": 3, "keep_audit_years": 3,
    "keep_signatures_years": 3, "backup_dir": "", "backup_keep": 14, "backup_last": "",
    # door locks and payments
    "lock_provider": "manual", "lock_code_length": 6, "lock_common_doors": [],
    "ttlock_client_id": "", "ttlock_client_secret": "", "ttlock_user": "", "ttlock_password_md5": "",
    "ttlock_api": "https://euapi.ttlock.com",
    "nuki_token": "",
    "igloo_client_id": "", "igloo_client_secret": "",
    "tuya_client_id": "", "tuya_secret": "", "tuya_api": "https://openapi.tuyaeu.com",
    "seam_api_key": "",
    "lock_low_battery": 25,               # % below which the Today screen warns
    # reception hours: outside them, or when "away" is on, the kiosk lets guests leave on the card guarantee
    "reception_hours_on": False, "reception_open": "08:00", "reception_close": "20:00", "reception_away": False,
    "reception_away_since": "",
    "kiosk_pay_qr": True, "kiosk_pay_reader": False, "stripe_kiosk_reader": "",
    # email (receipts, payment links)
    "smtp_host": "", "smtp_port": 587, "smtp_security": "starttls", "smtp_user": "", "smtp_password": "",
    "smtp_from": "", "email_receipts": True,
    # booking platforms handled by hand: a task reminds staff to close / reopen the dates there
    "ota_channels": ["booking.com"], "ota_close_tasks": True, "booking_commission_pct": 15,
    "payment_provider": "manual", "preauth_default_cents": 10000, "preauth_per_night_cents": 0,
    "stripe_secret": "", "stripe_reader": "",
    "terms_text_pt": "", "terms_text_en": "", "logo_set": "",
}


def get_settings(con=None):
    own = con is None
    if own:
        ctx = db()
        con = ctx.__enter__()
    try:
        s = dict(DEFAULTS)
        for r in con.execute("SELECT key, value FROM settings"):
            try:
                s[r["key"]] = json.loads(r["value"])
            except ValueError:
                s[r["key"]] = r["value"]
        return s
    finally:
        if own:
            ctx.__exit__(None, None, None)


SECRET_KEYS = {"siba_key", "ttlock_client_secret", "ttlock_password_md5", "nuki_token", "stripe_secret",
               "igloo_client_secret", "tuya_secret", "seam_api_key", "smtp_password"}


def public_settings(s):
    """Settings as the browser sees them: secrets are replaced by a flag saying whether they are set."""
    out = {}
    for k, v in s.items():
        if k in SECRET_KEYS:
            out[k] = ""
            out[k + "_set"] = bool(v)
        else:
            out[k] = v
    return out


def save_settings(con, changes):
    for k, v in changes.items():
        if k not in DEFAULTS:
            continue
        if k in SECRET_KEYS and (v is None or v == ""):
            continue                       # an empty secret field means "keep the one saved"
        con.execute("INSERT INTO settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (k, json.dumps(v)))


# ------------------------------------------------------------------ PINs, tokens

def hash_pin(pin, salt=None):
    salt = salt or secrets.token_hex(8)
    h = hashlib.pbkdf2_hmac("sha256", str(pin).encode(), salt.encode(), 120000).hex()
    return f"{salt}${h}"


def check_pin(pin, stored):
    try:
        salt, h = stored.split("$", 1)
    except (ValueError, AttributeError):
        return False
    return hmac.compare_digest(hash_pin(pin, salt).split("$", 1)[1], h)


def token_hash(token):
    return hashlib.sha256(str(token).encode()).hexdigest()


def secret_key():
    """Signing key for staff sessions; made once and kept in the data folder."""
    ensure_dirs()
    p = os.path.join(DATA, "secret.key")
    try:
        with open(p, encoding="utf-8") as f:
            k = f.read().strip()
            if len(k) >= 32:
                return k
    except OSError:
        pass
    k = secrets.token_hex(32)
    with open(p, "w", encoding="utf-8") as f:
        f.write(k)
    return k


# ------------------------------------------------------------------ money

def cents(value):
    """'12,50' / '12.5' / 12.5 / '1.234,56' -> 1250 / 1250 / 1250 / 123456. Empty or nonsense -> 0."""
    if value is None or value == "":
        return 0
    if isinstance(value, int):
        return value * 100
    if isinstance(value, float):
        return int(round(value * 100))
    t = str(value).strip().replace("€", "").replace("CHF", "").replace(" ", "")
    neg = t.startswith("-")
    t = t.lstrip("-+")
    if "," in t and "." in t:
        if t.rfind(",") > t.rfind("."):
            t = t.replace(".", "").replace(",", ".")      # 1.234,56
        else:
            t = t.replace(",", "")                        # 1,234.56
    else:
        t = t.replace(",", ".")
    if not re.fullmatch(r"\d+(\.\d+)?", t):
        return 0
    whole, _, frac = t.partition(".")
    frac = (frac + "000")[:3]
    v = int(whole) * 100 + int(frac[:2]) + (1 if int(frac[2]) >= 5 else 0)
    return -v if neg else v


def money(c, cur="EUR"):
    c = int(c or 0)
    sign = "-" if c < 0 else ""
    c = abs(c)
    whole = f"{c // 100:,}".replace(",", " ")
    return f"{sign}{whole},{c % 100:02d} {'€' if cur == 'EUR' else cur}"


def line_total(qty, unit_cents):
    return int(round(float(qty) * int(unit_cents)))


# ------------------------------------------------------------------ dates

def parse_date(v):
    """Accepts YYYY-MM-DD, DD/MM/YYYY, DD-MM-YYYY, DD.MM.YYYY. Returns ISO string or ''."""
    if not v:
        return ""
    t = str(v).strip()[:10]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(t, fmt).date().isoformat()
        except ValueError:
            pass
    return ""


def nights(arrival, departure):
    try:
        return max(0, (date.fromisoformat(departure) - date.fromisoformat(arrival)).days)
    except (TypeError, ValueError):
        return 0


def age_on(birth, on):
    try:
        b, d = date.fromisoformat(birth), date.fromisoformat(on)
    except (TypeError, ValueError):
        return None
    return d.year - b.year - ((d.month, d.day) < (b.month, b.day))


PT_HOLIDAYS_FIXED = {(1, 1), (4, 25), (5, 1), (6, 10), (8, 15), (10, 5), (11, 1), (12, 1), (12, 8), (12, 25)}


def _easter(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    month = (h + l_ - 7 * m + 114) // 31
    day = ((h + l_ - 7 * m + 114) % 31) + 1
    return date(y, month, day)


def is_pt_holiday(d):
    if (d.month, d.day) in PT_HOLIDAYS_FIXED:
        return True
    e = _easter(d.year)
    return d in (e - timedelta(days=2), e + timedelta(days=60))     # Good Friday, Corpus Christi


def add_working_days(start_iso, n):
    """SIBA deadline: n working days after the guest's entry (weekends and national holidays skipped)."""
    d = date.fromisoformat(start_iso)
    added = 0
    while added < n:
        d += timedelta(days=1)
        if d.weekday() < 5 and not is_pt_holiday(d):
            added += 1
    return d.isoformat()


# ------------------------------------------------------------------ audit

def audit(con, who, action, entity="", entity_id=None, detail="", device=""):
    con.execute("INSERT INTO audit(ts, who, device, action, entity, entity_id, detail) VALUES(?,?,?,?,?,?,?)",
                (now(), who or "", device or "", action, entity, entity_id,
                 detail if isinstance(detail, str) else json.dumps(detail, ensure_ascii=False)))


# ------------------------------------------------------------------ tasks (things staff must do outside the program)
# kinds: capture_guarantee (charge the guarantee on the bank terminal), collect_debt (guest left owing, no guarantee),
#        ota_close / ota_reopen (close or reopen dates on Booking.com and other platforms run by hand),
#        lock_code (a code did not reach the lock: set it by hand), lock_revoke (a code could not be cancelled on the lock)

def add_task(con, kind, text, stay_id=None, room_id=None, amount_cents=None, ref="", due=None, data=None):
    """One open task per kind, stay and ref: a repeat updates the text instead of adding a second line."""
    raw = json.dumps(data) if data is not None else None
    old = con.execute("SELECT id FROM tasks WHERE kind=? AND COALESCE(stay_id,0)=? AND COALESCE(ref,'')=? AND done_at IS NULL",
                      (kind, stay_id or 0, ref or "")).fetchone()
    if old:
        con.execute("UPDATE tasks SET text=?, amount_cents=?, room_id=?, due=?, data=? WHERE id=?",
                    (text, amount_cents, room_id, due, raw, old[0]))
        return old[0]
    return con.execute("""INSERT INTO tasks(kind, stay_id, room_id, amount_cents, text, ref, data, due, created)
                          VALUES(?,?,?,?,?,?,?,?,?)""", (kind, stay_id, room_id, amount_cents, text, ref or "", raw, due,
                                                         now())).lastrowid


def close_tasks(con, kind, stay_id, by="system", ref=None):
    sql, args = "UPDATE tasks SET done_at=?, done_by=? WHERE kind=? AND stay_id=? AND done_at IS NULL", [now(), by, kind, stay_id]
    if ref is not None:
        sql += " AND COALESCE(ref,'')=?"
        args.append(ref)
    return con.execute(sql, args).rowcount


# ------------------------------------------------------------------ guest files

def safe_name(text, limit=60):
    t = re.sub(r"[^\w\- ]+", "", str(text or ""), flags=re.UNICODE).strip().replace(" ", "_")
    return t[:limit] or "x"


def guest_dir(guest):
    d = os.path.join(FILES, f"guest_{guest['id']:06d}")
    os.makedirs(d, exist_ok=True)
    return d


def store_file(con, guest, stay_id, kind, raw, ext):
    ext = re.sub(r"[^a-z0-9]", "", (ext or "bin").lower())[:5] or "bin"
    name = f"{kind}_{datetime.now().strftime('%Y%m%d-%H%M%S')}_{secrets.token_hex(3)}.{ext}"
    path = os.path.join(guest_dir(guest), name)
    with open(path, "wb") as f:
        f.write(raw)
    rel = os.path.relpath(path, FILES)
    cur = con.execute("INSERT INTO guest_files(guest_id, stay_id, kind, path, created) VALUES(?,?,?,?,?)",
                      (guest["id"], stay_id, kind, rel, now()))
    return cur.lastrowid, rel


def file_abs(rel):
    p = os.path.normpath(os.path.join(FILES, rel or ""))
    if not p.startswith(os.path.normpath(FILES) + os.sep):
        raise ValueError("outside the files folder")
    return p


# ------------------------------------------------------------------ retention

def retention_run(con, s=None, today_iso=None):
    """Deletes what the hotel no longer needs, following Settings > Data. Stays with a legal hold are skipped.
    Returns counts so the run can be shown and logged. Safe to run many times."""
    s = s or get_settings(con)
    t = date.fromisoformat(today_iso or today())
    out = {"scans": 0, "siba": 0, "guests": 0, "audit": 0, "signatures": 0, "pairing": 0}

    def departed_before(days):
        return (t - timedelta(days=int(days))).isoformat()

    # 1) ID scans and document photos: N days after the stay ended
    cutoff = departed_before(s.get("keep_doc_scans_days", 30))
    for f in rows(con.execute(
            """SELECT gf.* FROM guest_files gf JOIN stays st ON st.id = gf.stay_id
               WHERE gf.purged IS NULL AND gf.kind IN ('doc_front','doc_back','doc_photo','doc_chip')
               AND st.legal_hold = 0 AND st.status IN ('out','cancelled','noshow')
               AND COALESCE(substr(st.checked_out_at,1,10), st.departure) < ?""", (cutoff,))):
        _remove_file(f["path"])
        con.execute("UPDATE guest_files SET purged=? WHERE id=?", (now(), f["id"]))
        out["scans"] += 1

    # 2) signatures and damage photos follow the guest record period
    cutoff_y = departed_before(int(s.get("keep_signatures_years", 3)) * 365)
    for f in rows(con.execute(
            """SELECT gf.* FROM guest_files gf JOIN stays st ON st.id = gf.stay_id
               WHERE gf.purged IS NULL AND gf.kind NOT IN ('doc_front','doc_back','doc_photo','doc_chip')
               AND st.legal_hold = 0 AND st.status IN ('out','cancelled','noshow')
               AND COALESCE(substr(st.checked_out_at,1,10), st.departure) < ?""", (cutoff_y,))):
        _remove_file(f["path"])
        con.execute("UPDATE guest_files SET purged=? WHERE id=?", (now(), f["id"]))
        out["signatures"] += 1

    # 3) SIBA copies: the hotel's own copy of the bulletin answer
    cutoff = departed_before(s.get("keep_siba_days", 365))
    cur = con.execute("""UPDATE siba SET response=NULL WHERE response IS NOT NULL AND stay_id IN
                         (SELECT id FROM stays WHERE legal_hold=0 AND departure < ?)""", (cutoff,))
    out["siba"] = cur.rowcount

    # 4) guests: anonymised when their last stay ended more than N years ago and nothing holds them
    cutoff = departed_before(int(s.get("keep_guest_years", 3)) * 365)
    old = rows(con.execute(
        """SELECT g.id FROM guests g WHERE g.anonymized IS NULL AND NOT EXISTS (
             SELECT 1 FROM stay_guests sg JOIN stays st ON st.id = sg.stay_id
             WHERE sg.guest_id = g.id AND (st.legal_hold = 1 OR st.status IN ('booked','in')
                   OR COALESCE(substr(st.checked_out_at,1,10), st.departure) >= ?))
           AND (EXISTS (SELECT 1 FROM stay_guests sg WHERE sg.guest_id = g.id) OR g.created < ?)""",
        (cutoff, cutoff)))
    for g in old:
        anonymize_guest(con, g["id"])
        out["guests"] += 1

    # 5) audit log
    cutoff = (t - timedelta(days=int(s.get("keep_audit_years", 3)) * 365)).isoformat()
    out["audit"] = con.execute("DELETE FROM audit WHERE ts < ?", (cutoff,)).rowcount
    out["pairing"] = con.execute("DELETE FROM pairing WHERE expires < ?", (time.time(),)).rowcount
    return out


def anonymize_guest(con, guest_id):
    for f in rows(con.execute("SELECT * FROM guest_files WHERE guest_id=? AND purged IS NULL", (guest_id,))):
        _remove_file(f["path"])
    con.execute("UPDATE guest_files SET purged=? WHERE guest_id=? AND purged IS NULL", (now(), guest_id))
    con.execute("""UPDATE guests SET first_name='(removed)', last_name='', birth_date=NULL, birth_place=NULL,
                   sex=NULL, residence_place=NULL, address=NULL, email=NULL, phone=NULL, nif=NULL,
                   doc_number=NULL, doc_expiry=NULL, doc_source=NULL, anonymized=? WHERE id=?""", (now(), guest_id))
    d = os.path.join(FILES, f"guest_{guest_id:06d}")
    shutil.rmtree(d, ignore_errors=True)


def _remove_file(rel):
    try:
        os.remove(file_abs(rel))
    except (OSError, ValueError):
        pass


# ------------------------------------------------------------------ email (receipts, payment links)
# Kept in core so an UPDATE zip reaches every version: older programs only take the files they already know.
# Any provider with SMTP works: the hotel's domain, Gmail (app password), Outlook, Sapo, Hostinger. Sending runs in
# the background so the kiosk never waits for the mail server; the result goes to the audit log.

class MailError(Exception):
    pass


def mail_configured(s):
    return bool(s.get("smtp_host") and s.get("smtp_from"))


def mail_send(s, to, subject, text, html=None):
    try:                                   # loaded here: a program installed before V0.2.1 may not carry them
        import smtplib
        import ssl
        from email.message import EmailMessage
        from email.utils import formataddr, make_msgid
    except ImportError:
        raise MailError("needs_setup")
    if not mail_configured(s):
        raise MailError("email_not_configured")
    to = (to or "").strip()
    if "@" not in to or len(to) > 200 or "\n" in to:
        raise MailError("email_wrong")
    msg = EmailMessage()
    msg["Subject"] = subject[:200]
    msg["From"] = formataddr((s.get("hotel_name") or "", s["smtp_from"]))
    msg["To"] = to
    msg["Message-ID"] = make_msgid(domain=s["smtp_from"].split("@")[-1] or None)
    msg.set_content(text)
    if html:
        msg.add_alternative(html, subtype="html")
    host, port = s["smtp_host"], int(s.get("smtp_port") or 587)
    sec = s.get("smtp_security") or "starttls"
    ctx = ssl.create_default_context()
    try:
        if sec == "ssl":
            server = smtplib.SMTP_SSL(host, port, timeout=20, context=ctx)
        else:
            server = smtplib.SMTP(host, port, timeout=20)
            server.ehlo()
            if sec == "starttls":
                server.starttls(context=ctx)
                server.ehlo()
        with server:
            if s.get("smtp_user"):
                server.login(s["smtp_user"], s.get("smtp_password") or "")
            server.send_message(msg)
    except smtplib.SMTPAuthenticationError:
        raise MailError("email_login_failed")
    except (smtplib.SMTPException, OSError) as e:
        raise MailError("email_failed: " + str(e)[:120])


def mail_send_later(s, to, subject, text, html=None, stay_id=None, what="email"):
    """Sends in a background thread and records the outcome on the stay."""
    def go():
        try:
            mail_send(s, to, subject, text, html)
            res = "sent"
        except MailError as e:
            res = str(e)
        try:
            with db(True) as con:
                audit(con, "system", f"{what}_{'sent' if res == 'sent' else 'failed'}", "stay", stay_id, f"{to}: {res}")
        except Exception:
            pass
    threading.Thread(target=go, daemon=True).start()
