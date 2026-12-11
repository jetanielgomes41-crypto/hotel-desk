"""Door access: one place that makes, sends and cancels door codes, whatever lock each room has.

Providers (chosen for the hotel in Settings, and per room when the hotel mixes brands):
- manual   Codes made here; staff set them on the lock (keypad lock, key box) or give a physical key / card.
           Works with any lock and with no internet. Default, and the fallback when a lock cloud does not answer.
- ttlock   TTLock / TTHotel cloud (Sciener). Very common in Portugal, also sold under other brand names.
           Passcodes with start and end time; phone eKeys in the TTLock app. Needs a TTLock gateway near the locks.
- nuki     Nuki Web API. Keypad codes with start and end time. Needs a Nuki Keypad and a Bridge or a Wi-Fi Nuki.
- igloo    igloohome (iglooaccess API). algoPIN codes are calculated by igloohome and work with the lock offline,
           so the lock needs no Wi-Fi. igloohome makes the code (the program cannot choose it). Without an igloohome
           Bridge a code cannot be cancelled before its end time.
- tuya     Tuya / Smart Life Wi-Fi locks (many cheap brands). Tuya cloud API, temporary passwords. Support depends
           on the lock model.
- seam     Seam: one API for many brands (Salto KS, Yale, Tedee, dormakaba Oracode, Schlage, Lockly and others).
           Paid service. Use it for a brand that has no provider of its own here.
Every provider returns the same dict, so the rest of the program never changes when the hotel changes locks.

None of the cloud providers has been run against real locks yet. They follow each brand's published API.
"""
import base64
import hashlib
import hmac
import json
import uuid
import random
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

import core


class LockError(Exception):
    pass


def _ms(iso):
    return int(datetime.fromisoformat(iso).timestamp() * 1000)


def _aware(iso):
    """Local time of the hotel as an ISO time with its offset (what the lock clouds expect)."""
    return datetime.fromisoformat(iso).astimezone().isoformat(timespec="seconds")


FOREVER = "2099-12-31T23:59:00"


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

    def issue(self, room, name, code, valid_from, valid_to):
        return {"method": "code", "code": code, "provider_ref": "", "instructions": "set_on_lock"}

    def revoke(self, key, room):
        return True

    def status(self, room):
        return {}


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

    def issue(self, room, name, code, valid_from, valid_to):
        lock_id = (room.get("lock_ref") or "").strip()
        if not lock_id:
            raise LockError("room_without_lock_id")
        r = self._call("/v3/keyboardPwd/add", {
            "lockId": lock_id, "keyboardPwd": code, "keyboardPwdName": (name or "")[:30],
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

    def status(self, room):
        lock_id = (room.get("lock_ref") or "").strip()
        if not lock_id:
            return {}
        r = self._call("/v3/lock/detail", {"lockId": lock_id})
        return {"battery": r.get("electricQuantity"), "online": True, "name": r.get("lockAlias") or r.get("lockName")}


class Nuki:
    name = "nuki"
    API = "https://api.nuki.io"

    def __init__(self, s):
        self.s = s
        if not s.get("nuki_token"):
            raise LockError("nuki_not_configured")
        self.h = {"Authorization": "Bearer " + s["nuki_token"], "Accept": "application/json"}

    def issue(self, room, name, code, valid_from, valid_to):
        lock_id = (room.get("lock_ref") or "").strip()
        if not lock_id:
            raise LockError("room_without_lock_id")
        if len(code) != 6:
            raise LockError("nuki_needs_6_digits")
        name = (name or "")[:20]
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

    def status(self, room):
        lock_id = (room.get("lock_ref") or "").strip()
        if not lock_id:
            return {}
        st, r = _http("GET", f"{self.API}/smartlock/{lock_id}", headers=self.h)
        if st >= 300:
            raise LockError(f"nuki {st}")
        state = r.get("state") or {}
        bat = state.get("batteryCharge")
        if bat is None and state.get("batteryCritical") is not None:
            bat = 10 if state.get("batteryCritical") else None
        return {"battery": bat, "online": r.get("serverState", 0) == 0, "name": r.get("name")}


class Igloo:
    """igloohome through the iglooaccess API (individual account: client ID and secret).
    The lock calculates algoPIN codes itself, so it needs no internet. Codes up to 672 hours are 'hourly' algoPINs,
    longer ones 'daily' (up to 367 days), staff codes with no end are 'permanent'."""
    name = "igloo"
    AUTH = "https://auth.igloohome.co/oauth2/token"
    API = "https://api.igloohome.co/home"
    _token = {"value": "", "until": 0}

    def __init__(self, s):
        self.s = s
        if not (s.get("igloo_client_id") and s.get("igloo_client_secret")):
            raise LockError("igloo_not_configured")

    def token(self):
        if self._token["value"] and self._token["until"] > time.time() + 60:
            return self._token["value"]
        basic = base64.b64encode(f"{self.s['igloo_client_id']}:{self.s['igloo_client_secret']}".encode()).decode()
        st, r = _http("POST", self.AUTH, {"grant_type": "client_credentials"}, headers={"Authorization": "Basic " + basic}, form=True)
        if not r.get("access_token"):
            raise LockError(f"igloo_login {st}: {r.get('error') or ''}")
        Igloo._token = {"value": r["access_token"], "until": time.time() + int(r.get("expires_in") or 3600)}
        return r["access_token"]

    def _h(self):
        return {"Authorization": "Bearer " + self.token(), "Accept": "application/json"}

    def issue(self, room, name, code, valid_from, valid_to):
        lock_id = (room.get("lock_ref") or "").strip()
        if not lock_id:
            raise LockError("room_without_lock_id")
        start = datetime.fromisoformat(valid_from).replace(minute=0, second=0)      # algoPINs run on whole hours
        end = datetime.fromisoformat(valid_to)
        if end.minute or end.second:
            end = end.replace(minute=0, second=0) + timedelta(hours=1)
        hours = max(1, int((end - start).total_seconds() // 3600))
        data = {"variance": 1, "startDate": start.astimezone().isoformat(timespec="seconds"), "accessName": (name or "")[:30]}
        if valid_to >= FOREVER[:10]:
            kind = "permanent"
        elif hours <= 672:
            kind = "hourly"
            data["endDate"] = end.astimezone().isoformat(timespec="seconds")
        else:
            kind = "daily"
            days = min(367, max(29, -(-hours // 24)))
            data["endDate"] = (start + timedelta(days=days)).astimezone().isoformat(timespec="seconds")
        st, r = _http("POST", f"{self.API}/devices/{lock_id}/algopin/{kind}", data, headers=self._h())
        if st >= 300 or not r.get("pin"):
            raise LockError(f"igloo {st}: {r.get('message') or r.get('error') or ''}")
        return {"method": "code", "code": str(r["pin"]), "provider_ref": f"{lock_id}:{r.get('pinId', '')}",
                "instructions": "active"}

    def revoke(self, key, room):
        """algoPINs live in the lock's own calculation: without an igloohome Bridge they cannot be removed early.
        The caller warns staff when a code is cancelled before its end time."""
        raise LockError("igloo_code_stays_valid_until_end")

    def status(self, room):
        lock_id = (room.get("lock_ref") or "").strip()
        if not lock_id:
            return {}
        st, r = _http("GET", f"{self.API}/devices/{lock_id}", headers=self._h())
        if st >= 300:
            raise LockError(f"igloo {st}")
        r = r.get("payload", r) if isinstance(r, dict) else {}
        return {"battery": r.get("batteryLevel"), "online": None, "last_sync": r.get("lastSync"), "name": r.get("deviceName")}


class Tuya:
    """Tuya / Smart Life locks through the Tuya cloud (a free developer project linked to the hotel's Smart Life
    account). Temporary passwords are encrypted with a one-time ticket, as the Tuya API requires."""
    name = "tuya"
    _token = {"value": "", "until": 0}

    def __init__(self, s):
        self.s = s
        self.api = (s.get("tuya_api") or "https://openapi.tuyaeu.com").rstrip("/")
        self.cid, self.secret = s.get("tuya_client_id") or "", s.get("tuya_secret") or ""
        if not (self.cid and self.secret):
            raise LockError("tuya_not_configured")

    def _sign(self, method, path, body, token=""):
        t = str(int(time.time() * 1000))
        nonce = uuid.uuid4().hex
        sha = hashlib.sha256((body or "").encode()).hexdigest()
        string_to_sign = f"{method}\n{sha}\n\n{path}"
        sign = hmac.new(self.secret.encode(), (self.cid + token + t + nonce + string_to_sign).encode(),
                        hashlib.sha256).hexdigest().upper()
        h = {"client_id": self.cid, "sign": sign, "t": t, "nonce": nonce, "sign_method": "HMAC-SHA256"}
        if token:
            h["access_token"] = token
        return h

    def token(self):
        if self._token["value"] and self._token["until"] > time.time() + 60:
            return self._token["value"]
        path = "/v1.0/token?grant_type=1"
        st, r = _http("GET", self.api + path, headers=self._sign("GET", path, ""))
        if not r.get("success"):
            raise LockError(f"tuya_login: {r.get('msg') or st}")
        Tuya._token = {"value": r["result"]["access_token"], "until": time.time() + int(r["result"].get("expire_time") or 3600)}
        return Tuya._token["value"]

    def _call(self, method, path, data=None):
        raw = json.dumps(data) if data is not None else ""
        h = self._sign(method, path, raw, self.token())
        h["Content-Type"] = "application/json"
        req = urllib.request.Request(self.api + path, data=raw.encode() if data is not None else None, headers=h, method=method)
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                r = json.loads(resp.read() or b"{}")
        except (urllib.error.URLError, OSError) as e:
            raise LockError("offline: " + str(e)[:120])
        if not r.get("success"):
            raise LockError(f"tuya {r.get('code')}: {r.get('msg', '')}")
        return r.get("result")

    def _encrypt(self, ticket_key_hex, password):
        from Crypto.Cipher import AES
        from Crypto.Util.Padding import pad, unpad
        key = unpad(AES.new(self.secret.encode()[:32], AES.MODE_ECB).decrypt(bytes.fromhex(ticket_key_hex)), 16)
        return AES.new(key[:16], AES.MODE_ECB).encrypt(pad(password.encode(), 16)).hex().upper()

    def issue(self, room, name, code, valid_from, valid_to):
        dev = (room.get("lock_ref") or "").strip()
        if not dev:
            raise LockError("room_without_lock_id")
        ticket = self._call("POST", f"/v1.0/devices/{dev}/door-lock/password-ticket")
        r = self._call("POST", f"/v1.0/devices/{dev}/door-lock/temp-password", {
            "name": (name or "")[:20], "password": self._encrypt(ticket["ticket_key"], code), "password_type": "ticket",
            "ticket_id": ticket["ticket_id"], "effective_time": _ms(valid_from) // 1000, "invalid_time": _ms(valid_to) // 1000})
        return {"method": "code", "code": code, "provider_ref": f"{dev}:{(r or {}).get('id', '')}", "instructions": "active"}

    def revoke(self, key, room):
        dev, _, pid = (key.get("provider_ref") or "").partition(":")
        if pid:
            self._call("DELETE", f"/v1.0/devices/{dev}/door-lock/temp-passwords/{pid}")
        return True

    def status(self, room):
        dev = (room.get("lock_ref") or "").strip()
        if not dev:
            return {}
        r = self._call("GET", f"/v1.0/devices/{dev}") or {}
        bat = None
        for x in r.get("status") or []:
            if x.get("code") in ("residual_electricity", "battery_percentage", "battery_state"):
                v = x.get("value")
                bat = v if isinstance(v, (int, float)) else {"high": 90, "middle": 50, "low": 15, "poweroff": 0}.get(v)
        return {"battery": bat, "online": bool(r.get("online")), "name": r.get("name")}


class Seam:
    """Seam: one API in front of many lock brands. The hotel links its lock accounts in Seam; here only the Seam
    API key and, per room, the Seam device_id."""
    name = "seam"
    API = "https://connect.getseam.com"

    def __init__(self, s):
        if not s.get("seam_api_key"):
            raise LockError("seam_not_configured")
        self.h = {"Authorization": "Bearer " + s["seam_api_key"], "Accept": "application/json"}

    def _post(self, path, data):
        st, r = _http("POST", self.API + path, data, headers=self.h)
        if st >= 300:
            raise LockError(f"seam {st}: {(r.get('error') or {}).get('message', '') if isinstance(r, dict) else ''}")
        return r

    def issue(self, room, name, code, valid_from, valid_to):
        dev = (room.get("lock_ref") or "").strip()
        if not dev:
            raise LockError("room_without_lock_id")
        data = {"device_id": dev, "name": (name or "")[:30], "code": code}
        if valid_to < FOREVER[:10]:
            data.update(starts_at=_aware(valid_from), ends_at=_aware(valid_to))
        r = self._post("/access_codes/create", data)
        ac = r.get("access_code") or {}
        return {"method": "code", "code": ac.get("code") or code, "provider_ref": f"{dev}:{ac.get('access_code_id', '')}",
                "instructions": "active"}

    def revoke(self, key, room):
        _, _, acid = (key.get("provider_ref") or "").partition(":")
        if acid:
            self._post("/access_codes/delete", {"access_code_id": acid})
        return True

    def status(self, room):
        dev = (room.get("lock_ref") or "").strip()
        if not dev:
            return {}
        d = (self._post("/devices/get", {"device_id": dev}).get("device") or {}).get("properties") or {}
        bat = d.get("battery_level")
        return {"battery": round(bat * 100) if isinstance(bat, (int, float)) and bat <= 1 else bat,
                "online": d.get("online"), "name": d.get("name")}


PROVIDERS = {"manual": Manual, "ttlock": TTLock, "nuki": Nuki, "igloo": Igloo, "tuya": Tuya, "seam": Seam}
PROVIDER_NAMES = {"manual": "Manual", "ttlock": "TTLock / TTHotel", "nuki": "Nuki", "igloo": "igloohome",
                  "tuya": "Tuya / Smart Life", "seam": "Seam"}


def room_provider_name(s, room):
    return (room or {}).get("lock_provider") or s.get("lock_provider") or "manual"


def provider(s, room=None):
    return PROVIDERS.get(room_provider_name(s, room), Manual)(s)


# ------------------------------------------------------------------ what the program calls

def active_codes(con, room_ids):
    """Codes still valid on these doors and on the shared doors (entrance, garage)."""
    if isinstance(room_ids, int):
        room_ids = [room_ids]
    ids = list(room_ids) or [0]
    marks = ",".join("?" * len(ids))
    return {r["code"] for r in con.execute(
        f"SELECT code FROM keys WHERE status='active' AND code IS NOT NULL AND code != '' AND (room_id IN ({marks}) OR room_id IS NULL)",
        ids)}


def _save_key(con, s, room, res, status, error, valid_from, valid_to, stay=None, kind="guest", label="", grp="", by="",
              user_id=None):
    prov = room_provider_name(s, room)
    cur = con.execute("""INSERT INTO keys(stay_id, room_id, provider, method, code, provider_ref, valid_from, valid_to,
                         status, error, created, kind, label, grp, by_user, user_id) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                      (stay["id"] if stay else None, room["id"], prov, res["method"], res.get("code", ""),
                       res.get("provider_ref", ""), valid_from, valid_to, status, error, core.now(), kind, label[:60], grp,
                       by, user_id))
    key = core.one(con.execute("SELECT * FROM keys WHERE id=?", (cur.lastrowid,)))
    if status == "failed":
        who = label or (stay["code"] if stay else "")
        core.add_task(con, "lock_code", f"Quarto {room['number']}: código {key['code']} ({who}) não chegou à fechadura. "
                      f"Programe-o à mão. Erro: {error[:80]}", stay_id=stay["id"] if stay else None, room_id=room["id"],
                      ref=f"key{key['id']}")
    return key


def issue_key(con, s, stay, room, guest_name="", method="code", receiver=""):
    """Makes the guest's access for the stay: valid from check-in time on arrival day to check-out time on departure day
    (or now, when the guest arrives early and the room is ready). Saves it; on a provider error the key is saved as
    'failed' with the error, a task tells staff to set it by hand, and the code can still be used."""
    valid_from = min(f"{stay['arrival']}T{s.get('checkin_time', '15:00')}:00", core.now())
    valid_to = f"{stay['departure']}T{s.get('checkout_time', '11:00')}:00"
    code = make_code(s.get("lock_code_length", 6), active_codes(con, room["id"]))
    name = f"{stay['code']} {guest_name or ''}".strip()
    try:
        p = provider(s, room)
        if method == "phone" and hasattr(p, "send_ekey"):
            res = p.send_ekey(room, stay, receiver, valid_from, valid_to)
        else:
            res = p.issue(room, name, code, valid_from, valid_to)
        status, error = "active", ""
    except LockError as e:
        res = {"method": "code", "code": code, "provider_ref": "", "instructions": "set_on_lock"}
        status, error = "failed", str(e)
    return _save_key(con, s, room, res, status, error, valid_from, valid_to, stay=stay, kind="guest", label=name)


def issue_access(con, s, kind, label, room_ids, valid_from, valid_to, by="", user_id=None, code=None):
    """Staff, cleaning and master codes: the same code on every chosen door (where the lock lets the program choose
    it; igloohome makes its own code per lock). Returns the keys made, one per door."""
    if kind not in ("staff", "cleaning", "master"):
        raise LockError("bad_kind")
    rooms = [core.one(con.execute("SELECT * FROM rooms WHERE id=? AND active=1", (int(r),))) for r in room_ids]
    rooms = [r for r in rooms if r]
    if not rooms:
        raise LockError("no_rooms")
    valid_to = valid_to or FOREVER
    taken = active_codes(con, [r["id"] for r in rooms])
    if code:
        code = "".join(c for c in str(code) if c.isdigit())
        if not 4 <= len(code) <= 10 or code_is_weak(code):
            raise LockError("code_weak")
        if code in taken:
            raise LockError("code_in_use")
    else:
        code = make_code(s.get("lock_code_length", 6), taken)
    grp = uuid.uuid4().hex[:12]
    out = []
    for room in rooms:
        try:
            res = provider(s, room).issue(room, label, code, valid_from, valid_to)
            status, error = "active", ""
        except LockError as e:
            res = {"method": "code", "code": code, "provider_ref": "", "instructions": "set_on_lock"}
            status, error = "failed", str(e)
        out.append(_save_key(con, s, room, res, status, error, valid_from, valid_to, kind=kind, label=label, grp=grp,
                             by=by, user_id=user_id))
    return out


def revoke_key(con, s, k, by="system"):
    """Cancels one key. A provider error never blocks the program: the key is marked cancelled here and a task tells
    staff to remove the code on the lock by hand (or, for igloohome, that it stays valid until its end time)."""
    room = core.one(con.execute("SELECT * FROM rooms WHERE id=?", (k["room_id"],))) or {}
    err = ""
    if k["status"] == "active":
        try:
            PROVIDERS.get(k["provider"] or "manual", Manual)(s).revoke(k, room)
        except LockError as e:
            err = str(e)
    con.execute("UPDATE keys SET status='revoked', revoked=?, error=COALESCE(NULLIF(?, ''), error) WHERE id=?",
                (core.now(), err, k["id"]))
    if err and (k["valid_to"] or "") > core.now():
        if err.startswith("igloo_code_stays_valid"):
            text = (f"Quarto {room.get('number', '')}: o código igloohome {k['code']} continua a abrir a porta até "
                    f"{(k['valid_to'] or '').replace('T', ' ')[:16]}. Sem Bridge não pode ser anulado antes.")
        else:
            text = f"Quarto {room.get('number', '')}: apague à mão o código {k['code']} na fechadura. Erro: {err[:80]}"
        core.add_task(con, "lock_revoke", text, stay_id=k["stay_id"], room_id=k["room_id"], ref=f"key{k['id']}")
    return {"id": k["id"], "error": err}


def revoke_stay_keys(con, s, stay_id):
    """Cancels every key of the stay. A provider error is recorded but never blocks the check-out."""
    return [revoke_key(con, s, k) for k in core.rows(con.execute(
        "SELECT * FROM keys WHERE stay_id=? AND status IN ('active','failed')", (stay_id,)))]


def revoke_group(con, s, grp, by="system"):
    return [revoke_key(con, s, k, by) for k in core.rows(con.execute(
        "SELECT * FROM keys WHERE grp=? AND status IN ('active','failed')", (grp,)))]


def expire_old(con):
    """Codes whose end time has passed are marked expired (the lock refuses them by itself)."""
    return con.execute("UPDATE keys SET status='expired' WHERE status IN ('active','failed') AND valid_to < ?",
                       (core.now(),)).rowcount


def check_room(con, s, room):
    """Asks the lock's cloud for battery and connection; saves the answer on the room."""
    name = room_provider_name(s, room)
    if name == "manual" or not (room.get("lock_ref") or "").strip():
        return None
    try:
        st = provider(s, room).status(room) or {}
        st["error"] = ""
    except LockError as e:
        st = {"error": str(e)[:120], "online": False}
    st["provider"] = name
    con.execute("UPDATE rooms SET lock_state=?, lock_checked=? WHERE id=?", (json.dumps(st), core.now(), room["id"]))
    return st


def md5(text):
    """TTLock wants the account password as an MD5 hash; the program keeps only the hash."""
    return hashlib.md5((text or "").encode()).hexdigest()
