"""Door access: one place that makes, sends and cancels a guest's key, whatever lock the hotel uses.

Providers:
- manual   Codes made here; staff set them on the lock (keypad lock, key box) or give a physical key / card.
           Works with any lock and with no internet. Default.
- ttlock   TTLock / TTHotel cloud (Sciener). Passcodes with start and end time, phone eKeys in the TTLock app.
           Needs a TTLock gateway near the locks for codes to arrive instantly. API: open.ttlock.com.
- nuki     Nuki Web API. Keypad codes with start and end time.
Later (same interface): Salto KS / Space, ASSA ABLOY Vostio, dormakaba, RFID card encoders, Apple/Google wallet keys.
Every provider returns the same dict, so the rest of the program never changes when the hotel changes locks.

The TTLock and Nuki parts follow the providers' published APIs but have not been run against real locks yet.
"""
import hashlib
import json
import random
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

import core


class LockError(Exception):
    pass


def _ms(iso):
    return int(datetime.fromisoformat(iso).timestamp() * 1000)


def code_is_weak(code):
    if len(set(code)) == 1:
        return True
    digits = [int(c) for c in code]
    steps = {b - a for a, b in zip(digits, digits[1:])}
    if steps in ({1}, {-1}):
        return True
    if code[:len(code) // 2] == code[len(code) // 2:]:
        return True
    return False


def make_code(length, taken=(), rng=None):
    """A guest code: digits 1-9 (some keypads have no 0 or reserve it), not starting with 12 (Nuki rule),
    not weak (111111, 123456, 654321, 123123), and not equal to a code still active on the same doors."""
    rng = rng or random.SystemRandom()
    length = max(4, min(10, int(length or 6)))
    taken = set(taken)
    for _ in range(5000):
        code = "".join(rng.choice("123456789") for _ in range(length))
        if code.startswith("12") or code_is_weak(code) or code in taken:
            continue
        return code
    raise LockError("no_free_code")


def _http(method, url, data=None, headers=None, form=False, timeout=15):
    body = None
    h = dict(headers or {})
    if data is not None:
        if form:
            body = urllib.parse.urlencode(data).encode()
            h["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            body = json.dumps(data).encode()
            h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw.strip() else {})
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {}
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise LockError("offline: " + str(e)[:120])


# ------------------------------------------------------------------ providers

class Manual:
    name = "manual"

    def __init__(self, s):
        self.s = s

    def issue(self, room, stay, code, valid_from, valid_to, guest):
        return {"method": "code", "code": code, "provider_ref": "", "instructions": "set_on_lock"}

    def revoke(self, key, room):
        return True


class TTLock:
    name = "ttlock"
    _token = {"value": "", "until": 0}

    def __init__(self, s):
        self.s = s
        self.api = (s.get("ttlock_api") or "https://euapi.ttlock.com").rstrip("/")
        if not (s.get("ttlock_client_id") and s.get("ttlock_client_secret") and s.get("ttlock_user")):
            raise LockError("ttlock_not_configured")

    def token(self):
        if self._token["value"] and self._token["until"] > time.time() + 60:
            return self._token["value"]
        pw = self.s.get("ttlock_password_md5") or ""
        st, r = _http("POST", self.api + "/oauth2/token", {
            "clientId": self.s["ttlock_client_id"], "clientSecret": self.s["ttlock_client_secret"],
            "username": self.s["ttlock_user"], "password": pw}, form=True)
        if not r.get("access_token"):
            raise LockError("ttlock_login: " + str(r.get("errmsg") or r.get("description") or st))
        TTLock._token = {"value": r["access_token"], "until": time.time() + int(r.get("expires_in") or 3600)}
        return r["access_token"]

    def _call(self, path, params):
        p = {"clientId": self.s["ttlock_client_id"], "accessToken": self.token(), "date": int(time.time() * 1000)}
        p.update(params)
        st, r = _http("POST", self.api + path, p, form=True)
        if r.get("errcode") not in (None, 0):
            raise LockError(f"ttlock {r.get('errcode')}: {r.get('errmsg', '')}")
        return r

    def issue(self, room, stay, code, valid_from, valid_to, guest):
        lock_id = (room.get("lock_ref") or "").strip()
        if not lock_id:
            raise LockError("room_without_lock_id")
        r = self._call("/v3/keyboardPwd/add", {
            "lockId": lock_id, "keyboardPwd": code, "keyboardPwdName": f"{stay['code']} {guest or ''}"[:30],
            "startDate": _ms(valid_from), "endDate": _ms(valid_to), "addType": 2})
        return {"method": "code", "code": code, "provider_ref": f"{lock_id}:{r.get('keyboardPwdId', '')}",
                "instructions": "active"}

    def send_ekey(self, room, stay, receiver, valid_from, valid_to):
        """Phone key in the TTLock app for a guest who has (or creates) a TTLock account with that email/phone."""
        lock_id = (room.get("lock_ref") or "").strip()
        r = self._call("/v3/key/send", {"lockId": lock_id, "receiverUsername": receiver,
                                         "keyName": stay["code"], "startDate": _ms(valid_from),
                                         "endDate": _ms(valid_to)})
        return {"method": "phone", "code": "", "provider_ref": f"{lock_id}:ekey:{r.get('keyId', '')}",
                "instructions": "ttlock_app"}

    def revoke(self, key, room):
        ref = key.get("provider_ref") or ""
        lock_id, _, kid = ref.partition(":")
        if not kid:
            return True
        if kid.startswith("ekey:"):
            self._call("/v3/key/delete", {"keyId": kid[5:]})
        else:
            self._call("/v3/keyboardPwd/delete", {"lockId": lock_id, "keyboardPwdId": kid, "deleteType": 2})
        return True


class Nuki:
    name = "nuki"
    API = "https://api.nuki.io"

    def __init__(self, s):
        self.s = s
        if not s.get("nuki_token"):
            raise LockError("nuki_not_configured")
        self.h = {"Authorization": "Bearer " + s["nuki_token"], "Accept": "application/json"}

    def issue(self, room, stay, code, valid_from, valid_to, guest):
        lock_id = (room.get("lock_ref") or "").strip()
        if not lock_id:
            raise LockError("room_without_lock_id")
        if len(code) != 6:
            raise LockError("nuki_needs_6_digits")
        name = f"{stay['code']}"[:20]
        st, r = _http("PUT", f"{self.API}/smartlock/{lock_id}/auth", {
            "name": name, "type": 13, "code": int(code),
            "allowedFromDate": datetime.fromisoformat(valid_from).astimezone().isoformat(),
            "allowedUntilDate": datetime.fromisoformat(valid_to).astimezone().isoformat(),
            "allowedWeekDays": 127, "allowedFromTime": 0, "allowedUntilTime": 0}, headers=self.h)
        if st >= 300:
            raise LockError(f"nuki {st}: {r}")
        return {"method": "code", "code": code, "provider_ref": f"{lock_id}:{name}", "instructions": "active"}

    def revoke(self, key, room):
        lock_id, _, name = (key.get("provider_ref") or "").partition(":")
        if not name:
            return True
        st, auths = _http("GET", f"{self.API}/smartlock/{lock_id}/auth", headers=self.h)
        for a in auths if isinstance(auths, list) else []:
            if a.get("name") == name and a.get("type") == 13:
                _http("DELETE", f"{self.API}/smartlock/{lock_id}/auth/{a.get('id')}", headers=self.h)
        return True


PROVIDERS = {"manual": Manual, "ttlock": TTLock, "nuki": Nuki}


def provider(s):
    return PROVIDERS.get(s.get("lock_provider") or "manual", Manual)(s)


# ------------------------------------------------------------------ the one function the program calls

def active_codes(con, room_id):
    """Codes still valid on this room's door and on the shared doors (entrance, garage)."""
    return {r["code"] for r in con.execute(
        "SELECT code FROM keys WHERE status='active' AND code IS NOT NULL AND code != '' AND (room_id=? OR room_id IS NULL)",
        (room_id,))}


def issue_key(con, s, stay, room, guest_name="", method="code", receiver=""):
    """Makes the guest's access for the stay: valid from check-in time on arrival day to check-out time on departure day
    (or now, when the guest arrives early and the room is ready). Saves it; on a provider error the key is saved as
    'failed' with the error, and the code can still be set by hand."""
    valid_from = min(f"{stay['arrival']}T{s.get('checkin_time', '15:00')}:00", core.now())
    valid_to = f"{stay['departure']}T{s.get('checkout_time', '11:00')}:00"
    code = make_code(s.get("lock_code_length", 6), active_codes(con, room["id"]))
    prov_name = s.get("lock_provider") or "manual"
    try:
        p = provider(s)
        if method == "phone" and hasattr(p, "send_ekey"):
            res = p.send_ekey(room, stay, receiver, valid_from, valid_to)
        else:
            res = p.issue(room, stay, code, valid_from, valid_to, guest_name)
        status, error = "active", ""
    except LockError as e:
        res = {"method": "code", "code": code, "provider_ref": "", "instructions": "set_on_lock"}
        status, error = "failed", str(e)
    cur = con.execute("""INSERT INTO keys(stay_id, room_id, provider, method, code, provider_ref, valid_from, valid_to,
                         status, error, created) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                      (stay["id"], room["id"], prov_name, res["method"], res.get("code", ""), res.get("provider_ref", ""),
                       valid_from, valid_to, status, error, core.now()))
    return core.one(con.execute("SELECT * FROM keys WHERE id=?", (cur.lastrowid,)))


def revoke_stay_keys(con, s, stay_id):
    """Cancels every key of the stay. A provider error is recorded but never blocks the check-out."""
    out = []
    for k in core.rows(con.execute("SELECT * FROM keys WHERE stay_id=? AND status IN ('active','failed')", (stay_id,))):
        room = core.one(con.execute("SELECT * FROM rooms WHERE id=?", (k["room_id"],))) or {}
        err = ""
        if k["status"] == "active":
            try:
                PROVIDERS.get(k["provider"] or "manual", Manual)(s).revoke(k, room)
            except LockError as e:
                err = str(e)
        con.execute("UPDATE keys SET status='revoked', revoked=?, error=COALESCE(NULLIF(?, ''), error) WHERE id=?",
                    (core.now(), err, k["id"]))
        out.append({"id": k["id"], "error": err})
    return out


def md5(text):
    """TTLock wants the account password as an MD5 hash; the program keeps only the hash."""
    return hashlib.md5((text or "").encode()).hexdigest()
