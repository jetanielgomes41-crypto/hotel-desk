"""End-to-end: the way the reception, a housekeeper's phone and the kiosk use the program."""
from datetime import date, timedelta

import pytest

import core
import hotel
import mrz

H = {"X-HD": "1"}
TODAY = date.today()
EXP = (TODAY + timedelta(days=1500)).strftime("%y%m%d")


def post(c, url, json=None, **kw):
    return c.post(url, json=json or {}, headers=H, **kw)


@pytest.fixture(scope="module")
def desk():
    hotel.app.config["TESTING"] = True
    c = hotel.app.test_client()
    r = post(c, "/api/setup", {"name": "Jett", "pin": "2468", "settings": {
        "hotel_name": "Casa Teste", "hotel_nif": "501234567", "hotel_postcode": "2040-123", "tourist_tax_on": True,
        "tourist_tax_cents": 200, "lang": "pt"}})
    assert r.status_code == 200, r.json
    assert post(c, "/api/login", {"pin": "2468"}).status_code == 200
    return c


def test_setup_only_once(desk):
    assert post(desk, "/api/setup", {"name": "X", "pin": "1111"}).status_code == 409


def test_post_without_header_refused(desk):
    assert desk.post("/api/logout", json={}).status_code == 400


def test_rooms_and_catalog(desk):
    cat = desk.get("/api/catalog").json["items"]
    water = next(i for i in cat if i["name_en"] == "Water 0.5 L")
    towel = next(i for i in cat if i["name_en"] == "Bath towel")
    r = post(desk, "/api/room_types", {"name": "Duplo", "capacity": 2, "rate": "80,00",
                                        "items": [{"catalog_id": water["id"], "qty": 2}, {"catalog_id": towel["id"], "qty": 2}]})
    assert r.status_code == 200
    tid = r.json["id"]
    for n in ("101", "102", "103"):
        assert post(desk, "/api/rooms", {"number": n, "type_id": tid, "floor": "1"}).status_code == 200
    assert post(desk, "/api/rooms", {"number": "101", "type_id": tid}).json["error"] == "room_number_exists"
    rooms = desk.get("/api/rooms").json["rooms"]
    assert len(rooms) == 3 and len(rooms[0]["items"]) == 2


def room_id(c, n):
    return next(r["id"] for r in c.get("/api/rooms").json["rooms"] if r["number"] == n)


def test_booking_overlap_and_dates(desk):
    rid = room_id(desk, "101")
    a, d = TODAY.isoformat(), (TODAY + timedelta(days=2)).isoformat()
    r = post(desk, "/api/stays", {"arrival": a, "departure": d, "room_id": rid, "adults": 2, "children": 1,
                                  "guest": {"first_name": "Anna", "last_name": "Eriksson"}})
    assert r.status_code == 200, r.json
    r2 = post(desk, "/api/stays", {"arrival": (TODAY + timedelta(days=1)).isoformat(), "departure": d, "room_id": rid})
    assert r2.json["error"] == "room_taken"
    assert post(desk, "/api/stays", {"arrival": d, "departure": a, "room_id": rid}).json["error"] == "dates_wrong"
    # back to back is fine
    r3 = post(desk, "/api/stays", {"arrival": d, "departure": (TODAY + timedelta(days=3)).isoformat(), "room_id": rid})
    assert r3.status_code == 200
    stays = desk.get("/api/stays?view=arrivals").json["stays"]
    assert any(s["id"] == r.json["id"] for s in stays)
    pytest.STAY = r.json["id"]


def test_guests_by_mrz_and_minor(desk):
    sid = pytest.STAY
    l1, l2 = mrz.build_td3("P", "SWE", "ERIKSSON", "ANNA", "AB1234567", "SWE", "800512", "F", EXP)
    r = post(desk, f"/api/stays/{sid}/guests", {"mrz": l1 + "\n" + l2, "guest": {"residence_country": "SWE"}})
    assert r.status_code == 200, r.json
    # same document again: no duplicate guest
    r_again = post(desk, f"/api/stays/{sid}/guests", {"mrz": l1 + "\n" + l2})
    assert r_again.json["guest_id"] == r.json["guest_id"]
    child_birth = (TODAY - timedelta(days=365 * 8)).strftime("%y%m%d")
    l1, l2 = mrz.build_td3("P", "SWE", "ERIKSSON", "LIV", "AB7654321", "SWE", child_birth, "F", EXP)
    assert post(desk, f"/api/stays/{sid}/guests", {"mrz": l1 + "\n" + l2, "guest": {"residence_country": "SWE", "residence_place": "Uppsala"}}).status_code == 200
    lines = mrz.build_td1("ID", "PRT", "123456780ZZ4", "900115", "M", EXP, "PRT", "SILVA", "JOAO")
    assert post(desk, f"/api/stays/{sid}/guests", {"mrz": "\n".join(lines)}).status_code == 200
    st = desk.get(f"/api/stays/{sid}").json["stay"]
    assert len(st["guests"]) == 3                      # the booked "Anna Eriksson" was completed by her passport
    liv = next(gu for gu in st["guests"] if gu["first_name"] == "Liv")
    assert liv["is_minor"] == 1
    anna = next(gu for gu in st["guests"] if gu["doc_number"] == "AB1234567")
    assert anna["first_name"] == "Anna" and anna["id"] == st["main_guest_id"]
    assert "residence_place" in anna["siba_missing"]
    assert all(gu["doc_number"] for gu in st["guests"])
    post(desk, f"/api/guests/{anna['id']}", {"residence_place": "Stockholm"})


def test_card_number_in_note_refused(desk):
    r = post(desk, f"/api/stays/{pytest.STAY}/payments", {"kind": "payment", "amount": "10", "note": "4111111111111111"})
    assert r.json["error"] == "card_number_not_allowed"


def test_doc_copy_needs_consent(desk):
    r = desk.post(f"/api/stays/{pytest.STAY}/file", headers=H,
                  data={"kind": "doc_front", "file": (__import__("io").BytesIO(b"jpgdata"), "cc.jpg")})
    assert r.json["error"] == "copy_needs_consent"


def test_checkin(desk):
    sid = pytest.STAY
    pre = desk.get(f"/api/stays/{sid}/checkin").json
    assert not pre["block"] and "no_guarantee" in pre["warn"] and "no_signature" in pre["warn"]
    r = post(desk, f"/api/stays/{sid}/checkin", {})
    assert r.json["error"] == "warnings_to_accept"
    assert post(desk, f"/api/stays/{sid}/payments", {"kind": "preauth", "method": "card", "amount": "200",
                                                     "card_brand": "Visa", "card_last4": "4242", "auth_code": "A1B2C3",
                                                     "card_on_file_consent": True}).status_code == 200
    warn = desk.get(f"/api/stays/{sid}/checkin").json["warn"]
    r = post(desk, f"/api/stays/{sid}/checkin", {"accept_warnings": [w.split(":")[0] for w in warn], "terms_accepted": True})
    assert r.status_code == 200, r.json
    key = r.json["key"]
    assert key["status"] == "active" and len(key["code"]) == 6
    st = desk.get(f"/api/stays/{sid}").json["stay"]
    rooms = [c for c in st["charges"] if c["kind"] == "room"]
    assert len(rooms) == 2 and rooms[0]["unit_cents"] == 8000 and rooms[0]["vat_rate"] == 6
    tax = [c for c in st["charges"] if c["kind"] == "tax"]
    assert len(tax) == 2                     # Anna and João; Liv (8) is under the minimum age
    assert len(st["siba"]) == 2              # Anna and Liv (minors are reported too); João is Portuguese
    assert st["checklists"][0]["phase"] == "checkin" and len(st["checklists"][0]["lines"]) == 2
    pytest.KEY = key["code"]


def test_siba_minor_included_once_data_complete(desk):
    st = desk.get(f"/api/stays/{pytest.STAY}").json["stay"]
    liv = next(gu for gu in st["guests"] if gu["first_name"] == "Liv")
    assert liv["siba_missing"] == []
    # Liv was added before check-in and has full data: she must be on the list too
    assert liv["id"] in {s["guest_id"] for s in st["siba"]}


def test_requests_loan_and_service(desk):
    sid = pytest.STAY
    cat = desk.get("/api/catalog").json["items"]
    towel = next(i for i in cat if i["name_en"] == "Bath towel")
    breakfast = next(i for i in cat if i["name_en"] == "Breakfast")
    r1 = post(desk, "/api/requests", {"stay_id": sid, "catalog_id": towel["id"], "qty": 2, "note": "extra"})
    r2 = post(desk, "/api/requests", {"stay_id": sid, "catalog_id": breakfast["id"], "qty": 2})
    for r in (r1, r2):
        assert post(desk, "/api/requests", {"id": r.json["id"], "status": "done"}).status_code == 200
    st = desk.get(f"/api/stays/{sid}").json["stay"]
    assert any(c["description"].startswith("Pequeno-almoço") and c["qty"] == 2 for c in st["charges"])
    assert not any("Toalha" in c["description"] for c in st["charges"])     # a loan is not charged


def test_checkout_checklist_charges_differences(desk):
    sid = pytest.STAY
    cl = desk.get(f"/api/stays/{sid}/checklist/checkout").json["checklist"]
    by = {ln["name"].split(" / ")[1]: ln for ln in cl["lines"]}
    assert by["Bath towel"]["expected"] == 4 and by["Water 0.5 L"]["expected"] == 2
    lines = [{"id": by["Bath towel"]["id"], "counted": 3}, {"id": by["Water 0.5 L"]["id"], "counted": 0}]
    r = post(desk, f"/api/stays/{sid}/checklist/checkout", {"lines": lines, "close": True})
    assert r.status_code == 200, r.json
    made = {m["description"]: m for m in r.json["charges"]}
    assert any("Water" in k and m["qty"] == 2 for k, m in made.items())
    assert any("Bath towel" in k and m["qty"] == 1 for k, m in made.items())
    # closing again does not double charge
    r = post(desk, f"/api/stays/{sid}/checklist/checkout", {"close": True})
    st = desk.get(f"/api/stays/{sid}").json["stay"]
    assert len([c for c in st["charges"] if "Water" in c["description"]]) == 1


def test_void_needs_reason_and_folio(desk):
    sid = pytest.STAY
    st = desk.get(f"/api/stays/{sid}").json["stay"]
    towel = next(c for c in st["charges"] if "Bath towel" in c["description"])
    assert post(desk, f"/api/charges/{towel['id']}/void", {"reason": ""}).json["error"] == "reason_needed"
    assert post(desk, f"/api/charges/{towel['id']}/void", {"reason": "found in laundry"}).status_code == 200
    html = desk.get(f"/print/folio/{sid}").data.decode()
    assert "não serve de fatura" in html.lower()
    csv = desk.get(f"/api/stays/{sid}/export").data.decode("utf-8-sig")
    assert "Bath towel" not in csv and "Alojamento" in csv


def test_checkout(desk):
    sid = pytest.STAY
    chk = desk.get(f"/api/stays/{sid}/checkout").json
    assert "balance_due" in chk["warn"] and "preauth_still_held" in chk["warn"]
    st = desk.get(f"/api/stays/{sid}").json["stay"]
    due = st["balance"]["due"]
    pa = next(p for p in st["payments"] if p["kind"] == "preauth")
    assert post(desk, f"/api/stays/{sid}/payments", {"kind": "capture", "preauth_id": pa["id"], "amount": "999"}).json["error"] == "capture_over_hold"
    assert post(desk, f"/api/stays/{sid}/payments", {"kind": "capture", "preauth_id": pa["id"],
                                                     "amount": f"{due / 100:.2f}"}).status_code == 200
    chk = desk.get(f"/api/stays/{sid}/checkout").json
    assert chk["warn"] == [] and chk["balance"]["due"] == 0, chk
    r = post(desk, f"/api/stays/{sid}/checkout", {})
    assert r.status_code == 200, r.json
    st = desk.get(f"/api/stays/{sid}").json["stay"]
    assert st["status"] == "out" and all(k["status"] == "revoked" for k in st["keys"])
    assert st["room"]["hk_status"] == "dirty"


def test_after_departure_inspection(desk):
    sid = pytest.STAY
    cl = desk.get(f"/api/stays/{sid}/checklist/inspection").json["checklist"]
    robe = cl["lines"][0]
    r = post(desk, f"/api/stays/{sid}/checklist/inspection",
             {"lines": [{"id": robe["id"], "counted": robe["expected"], "state": "damaged", "note": "burn mark"}],
              "close": True, "fill_rest": True})
    assert r.status_code == 200 and r.json["charges"]
    st = desk.get(f"/api/stays/{sid}").json["stay"]
    late = [c for c in st["charges"] if c["after_departure"]]
    assert late and st["balance"]["due"] > 0


def test_siba_file(desk):
    items = desk.get("/api/siba").json["items"]
    assert items
    r = post(desk, "/api/siba/file", {"ids": [i["id"] for i in items]})
    assert r.status_code == 200, r.json
    assert b"MovimentoBAL" in r.data and b"ERIKSSON" not in r.data.upper() or b"Eriksson" in r.data


def test_unpaired_device_and_pairing_and_kiosk(desk):
    remote = hotel.app.test_client()
    env = {"REMOTE_ADDR": "192.168.1.60"}
    assert remote.get("/api/session", environ_base=env).status_code == 401
    code = post(desk, "/api/devices", {"kind": "kiosk", "name": "Lobby"}).json["code"]
    assert remote.post("/api/pair", json={"code": "000000"}, headers=H, environ_base=env).status_code == 403
    r = remote.post("/api/pair", json={"code": code}, headers=H, environ_base=env)
    assert r.status_code == 200
    # the kiosk cannot use staff functions, even after trying a PIN
    assert remote.get("/api/stays", environ_base=env).status_code == 403
    assert remote.post("/api/login", json={"pin": "2468"}, headers=H, environ_base=env).status_code == 403
    # self check-in of a booking for today
    rid = room_id(desk, "102")
    sid = post(desk, "/api/stays", {"arrival": TODAY.isoformat(), "departure": (TODAY + timedelta(days=1)).isoformat(),
                                    "room_id": rid, "guest": {"first_name": "Marie", "last_name": "Dupré"}}).json["id"]
    code6 = desk.get(f"/api/stays/{sid}").json["stay"]["code"]
    assert remote.post("/api/kiosk/find", json={"code": code6}, headers=H, environ_base=env).status_code == 404
    f = remote.post("/api/kiosk/find", json={"code": code6.lower(), "last_name": "dupre"}, headers=H, environ_base=env)
    assert f.status_code == 200, f.json
    l1, l2 = mrz.build_td3("P", "FRA", "DUPRE", "MARIE", "19FR12345", "FRA", "850304", "F", EXP)
    g = remote.post(f"/api/kiosk/{sid}/guest", json={"mrz": l1 + "\n" + l2, "residence_country": "FRA",
                                                     "residence_place": "Lyon"}, headers=H, environ_base=env)
    assert g.status_code == 200, g.json
    c = remote.post(f"/api/kiosk/{sid}/checkin", json={"terms_accepted": True, "card_consent": True}, headers=H, environ_base=env)
    assert c.json["ok"] is False and "no_guarantee" in c.json["reasons"]        # no card guarantee: go to the desk
    post(desk, f"/api/stays/{sid}/payments", {"kind": "preauth", "amount": "100", "card_last4": "1111", "card_brand": "MC"})
    c = remote.post(f"/api/kiosk/{sid}/checkin", json={"terms_accepted": True, "card_consent": True,
                                                       "signature": "data:image/png;base64,iVBORw0KGgo="}, headers=H, environ_base=env)
    assert c.json["ok"] is True and c.json["room"] == "102", c.json
    door = c.json["code"]
    # check-out with the door code and the last name, declaring 1 water
    f = remote.post("/api/kiosk/find", json={"code": door, "last_name": "Dupré"}, headers=H, environ_base=env)
    assert f.json["stay"]["id"] == sid
    co = remote.get(f"/api/kiosk/{sid}/checkout", environ_base=env).json
    water = next(m for m in co["minibar"] if m["name_en"] == "Water 0.5 L")
    assert co["pay"] == {"qr": False, "reader": False} and co["desk_open"] is True
    # declaring twice replaces the first declaration
    remote.post(f"/api/kiosk/{sid}/checkout", json={"action": "declare", "minibar": {str(water["catalog_id"]): 3}}, headers=H, environ_base=env)
    d = remote.post(f"/api/kiosk/{sid}/checkout", json={"action": "declare", "minibar": {str(water["catalog_id"]): 1}}, headers=H, environ_base=env)
    assert len([x for x in d.json["charges"] if "declarado" in x["description"]]) == 1
    # someone at the desk: a guest who owes is sent there
    r = remote.post(f"/api/kiosk/{sid}/checkout", json={"action": "finish"}, headers=H, environ_base=env)
    assert r.json["ok"] is False and r.json["go_to_desk"] is True, r.json
    # nobody at the desk: the guarantee covers it, a task tells staff to charge it on the bank terminal
    assert post(desk, "/api/reception", {"away": True}).json["open"] is False
    r = remote.post(f"/api/kiosk/{sid}/checkout", json={"action": "finish"}, headers=H, environ_base=env)
    assert r.json["ok"] is True and r.json["guarantee"] == r.json["owed"] > 0, r.json
    st = desk.get(f"/api/stays/{sid}").json["stay"]
    assert st["status"] == "out" and any("declarado" in c["description"] for c in st["charges"])
    tasks = desk.get("/api/tasks").json["tasks"]
    t = next(x for x in tasks if x["kind"] == "capture_guarantee" and x["stay_id"] == sid)
    assert t["amount_cents"] == r.json["owed"] and "terminal" in t["text"]
    assert post(desk, f"/api/tasks/{t['id']}/done").status_code == 200
    assert desk.get(f"/api/stays/{sid}").json["stay"]["balance"]["due"] == 0       # recorded as captured
    post(desk, "/api/reception", {"away": False})


def test_staff_phone_needs_login_and_role(desk):
    post(desk, "/api/users", {"name": "Rosa", "role": "housekeeping", "pin": "1357"})
    phone = hotel.app.test_client()
    env = {"REMOTE_ADDR": "192.168.1.70"}
    code = post(desk, "/api/devices", {"kind": "staff_phone", "name": "Rosa phone"}).json["code"]
    phone.post("/api/pair", json={"code": code}, headers=H, environ_base=env)
    assert phone.get("/api/rooms", environ_base=env).status_code == 401
    assert phone.post("/api/login", json={"pin": "1357"}, headers=H, environ_base=env).status_code == 200
    assert phone.get("/api/rooms", environ_base=env).status_code == 200
    assert phone.get("/api/stays", environ_base=env).status_code == 403          # housekeeping: no guest data
    rid = room_id(desk, "101")
    assert phone.post(f"/api/rooms/{rid}/hk", json={"status": "clean"}, headers=H, environ_base=env).status_code == 200


def test_last_admin_protected(desk):
    me = desk.get("/api/session").json["user"]
    r = post(desk, "/api/users", {"id": me["id"], "name": me["name"], "role": "reception"})
    assert r.json["error"] == "last_admin"


def test_retention(desk):
    with core.db(True) as con:
        sid = pytest.STAY
        gid = con.execute("SELECT main_guest_id FROM stays WHERE id=?", (sid,)).fetchone()[0]
        con.execute("UPDATE guests SET consent_copy=1 WHERE id=?", (gid,))
    import io
    r = desk.post(f"/api/stays/{pytest.STAY}/file", headers=H, data={"kind": "doc_front", "file": (io.BytesIO(b"x"), "p.jpg")})
    assert r.status_code == 200, r.json
    later = (TODAY + timedelta(days=40)).isoformat()
    with core.db(True) as con:
        res = core.retention_run(con, today_iso=later)
    assert res["scans"] == 1
    # legal hold stops the 3-year clean-up
    post(desk, f"/api/stays/{pytest.STAY}/hold", {"on": True, "reason": "guest disputes damage"})
    much_later = (TODAY + timedelta(days=365 * 4)).isoformat()
    with core.db(True) as con:
        core.retention_run(con, today_iso=much_later)
        anna = con.execute("SELECT first_name FROM guests WHERE doc_number='AB1234567'").fetchone()
    assert anna and anna[0] == "Anna"
    post(desk, f"/api/stays/{pytest.STAY}/hold", {"on": False})
    with core.db(True) as con:
        core.retention_run(con, today_iso=much_later)
        anna = con.execute("SELECT first_name FROM guests WHERE doc_number='AB1234567'").fetchone()
    assert anna is None


def test_housekeeping_sees_no_guest_data(desk):
    phone = hotel.app.test_client()
    env = {"REMOTE_ADDR": "192.168.1.71"}
    code = post(desk, "/api/devices", {"kind": "staff_phone", "name": "HK 2"}).json["code"]
    phone.post("/api/pair", json={"code": code}, headers=H, environ_base=env)
    phone.post("/api/login", json={"pin": "1357"}, headers=H, environ_base=env)
    d = phone.get("/api/dashboard", environ_base=env).json
    assert d["siba_due"] == [] and d["key_errors"] == [] and "arrivals" in d
    assert phone.get("/api/guests?q=a", environ_base=env).status_code == 403
    assert phone.get("/api/siba", environ_base=env).status_code == 403
    import io
    with core.db() as con:
        sid = con.execute("SELECT s.id FROM stays s JOIN guests g ON g.id = s.main_guest_id ORDER BY s.id DESC").fetchone()[0]
    ok = phone.post(f"/api/stays/{sid}/file", headers=H, environ_base=env, data={"kind": "damage", "file": (io.BytesIO(b"img"), "d.jpg")})
    assert ok.status_code == 200, ok.json                                        # damage photo from the room: allowed
    no = phone.post(f"/api/stays/{sid}/file", headers=H, environ_base=env, data={"kind": "doc_front", "file": (io.BytesIO(b"img"), "p.jpg")})
    assert no.status_code == 403                                                  # documents: reception only


def test_update_zip(desk):
    import io, zipfile, os
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("HotelDesk-update-V0.1.1/hotel.py", 'APP_VERSION = "0.1.1"\n')
        z.writestr("HotelDesk-update-V0.1.1/BUILD.txt", "20991231-235959\n")
        z.writestr("HotelDesk-update-V0.1.1/templates/kiosk.html", "x")
        z.writestr("HotelDesk-update-V0.1.1/../evil.py", "x")
    buf.seek(0)
    r = desk.post("/api/update/install", headers=H, data={"file": (buf, "u.zip")})
    assert r.status_code == 200 and r.json["version"] == "0.1.1", r.json
    dst = os.path.join(core.APP_DIR, "update")
    assert sorted(os.listdir(dst)) == ["BUILD.txt", "hotel.py", "templates"]
    bad = io.BytesIO()
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("readme.txt", "x")
    bad.seek(0)
    assert desk.post("/api/update/install", headers=H, data={"file": (bad, "b.zip")}).json["error"] == "upd_not_update"


def test_pin_unique_and_country_check(desk):
    assert post(desk, "/api/users", {"name": "Dup", "role": "reception", "pin": "2468"}).json["error"] == "pin_taken"
    st = desk.get("/api/stays?status=out").json["stays"][0]
    gid = desk.get(f"/api/stays/{st['id']}").json["stay"]["guests"][0]["id"]
    assert post(desk, f"/api/guests/{gid}", {"residence_country": "Portgual"}).json["error"] == "country_code"
    assert post(desk, f"/api/guests/{gid}", {"residence_country": "fr"}).status_code == 200


def test_many_devices_at_once(desk):
    """Reception, phones and the kiosk write at the same time: no 'database is locked', no lost lines."""
    import threading
    rid = room_id(desk, "103")
    sid = post(desk, "/api/stays", {"arrival": TODAY.isoformat(), "departure": (TODAY + timedelta(days=1)).isoformat(),
                                    "room_id": rid, "guest": {"first_name": "Load", "last_name": "Test"}}).json["id"]
    errors = []

    def worker(n):
        c = hotel.app.test_client()
        with c.session_transaction() as s:
            s["uid"], s["seen"] = 1, __import__("time").time()
        for i in range(15):
            r = c.post(f"/api/stays/{sid}/charges", json={"description": f"t{n}-{i}", "price": "1"}, headers=H)
            if r.status_code != 200:
                errors.append(r.json)
    ts = [threading.Thread(target=worker, args=(n,)) for n in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert not errors, errors[:3]
    st = desk.get(f"/api/stays/{sid}").json["stay"]
    assert len([c for c in st["charges"] if c["description"].startswith("t")]) == 120


def test_backup(desk, tmp_path):
    assert post(desk, "/api/backup").json["error"] == "no_backup_folder"
    post(desk, "/api/settings", {"backup_dir": str(tmp_path), "backup_keep": 2})
    import zipfile, time
    for _ in range(3):
        r = post(desk, "/api/backup")
        assert r.status_code == 200, r.json
        time.sleep(1.05)
    files = sorted(p.name for p in tmp_path.iterdir())
    assert len(files) == 2
    with zipfile.ZipFile(tmp_path / files[-1]) as z:
        assert "hotel.db" in z.namelist()


def test_siba_from_booking_and_cancel(desk):
    rid = room_id(desk, "104") if any(r["number"] == "104" for r in desk.get("/api/rooms").json["rooms"]) else None
    if not rid:
        tid = desk.get("/api/rooms").json["types"][0]["id"]
        rid = post(desk, "/api/rooms", {"number": "104", "type_id": tid}).json["id"]
    a, d = (TODAY + timedelta(days=10)).isoformat(), (TODAY + timedelta(days=12)).isoformat()
    sid = post(desk, "/api/stays", {"arrival": a, "departure": d, "room_id": rid,
                                    "guest": {"first_name": "Hans", "last_name": "Weber", "nationality": "Germanyy"}}).json
    assert sid.get("error") == "country_code"          # a country name the program does not know as typed
    sid = post(desk, "/api/stays", {"arrival": a, "departure": d, "room_id": rid,
                                    "guest": {"first_name": "Hans", "last_name": "Weber", "nationality": "DEU"}}).json["id"]
    items = [x for x in desk.get("/api/siba").json["items"] if x["stay_id"] == sid]
    assert len(items) == 1 and items[0]["status"] == "expected"
    assert post(desk, "/api/siba/file", {"ids": [items[0]["id"]]}).json["error"] == "siba_data_missing"
    st = desk.get(f"/api/stays/{sid}").json["stay"]
    assert st["guests"][0]["foreign"] is True
    post(desk, f"/api/stays/{sid}/status", {"status": "cancelled"})
    assert not [x for x in desk.get("/api/siba").json["items"] if x["stay_id"] == sid]


def test_early_departure(desk):
    tid = desk.get("/api/rooms").json["types"][0]["id"]
    rid = post(desk, "/api/rooms", {"number": "501", "type_id": tid}).json["id"]
    sid = post(desk, "/api/stays", {"arrival": (TODAY - timedelta(days=1)).isoformat(), "departure": (TODAY + timedelta(days=3)).isoformat(),
                                    "room_id": rid, "rate": "100", "guest": {"first_name": "Rui", "last_name": "Costa", "nationality": "PRT",
                                                                              "doc_number": "12345678", "doc_type": "id_card"}}).json["id"]
    post(desk, f"/api/stays/{sid}/payments", {"kind": "payment", "method": "cash", "amount": "50"})
    with core.db(True) as con:                       # arrived yesterday
        con.execute("UPDATE stays SET arrival=? WHERE id=?", ((TODAY - timedelta(days=1)).isoformat(), sid))
    w = desk.get(f"/api/stays/{sid}/checkin").json
    assert "arrival_in_future" not in w["block"], w
    assert post(desk, f"/api/stays/{sid}/checkin", {"accept_warnings": [x.split(":")[0] for x in w["warn"]]}).status_code == 200
    rooms_before = len([c for c in desk.get(f"/api/stays/{sid}").json["stay"]["charges"] if c["kind"] == "room" and not c["voided"]])
    assert rooms_before == 4
    assert post(desk, f"/api/stays/{sid}/early_departure", {"reason": ""}).json["error"] == "reason_needed"
    r = post(desk, f"/api/stays/{sid}/early_departure", {"reason": "family matter"})
    assert r.status_code == 200 and r.json["nights_removed"] == 3 and r.json["departure"] == TODAY.isoformat()
    st = desk.get(f"/api/stays/{sid}").json["stay"]
    assert len([c for c in st["charges"] if c["kind"] == "room" and not c["voided"]]) == 1
    assert post(desk, f"/api/stays/{sid}/early_departure", {"reason": "again"}).json["error"] == "not_earlier"


def test_planning_reports_logo_chip(desk):
    p = desk.get(f"/api/planning?from={(TODAY - timedelta(days=2)).isoformat()}&days=14").json
    assert p["days"] == 14 and p["rooms"] and any(s["status"] == "in" for s in p["stays"])
    r = desk.get(f"/api/reports?from={(TODAY - timedelta(days=5)).isoformat()}&to={(TODAY + timedelta(days=5)).isoformat()}").json
    for k in ("occupancy", "adr", "revpar", "occupancy_days", "pay_by_method", "cash_days", "owed", "siba_late", "sources"):
        assert k in r
    assert len(r["occupancy_days"]) == 11
    x = desk.get(f"/api/reports/excel?from={TODAY.isoformat()}&to={TODAY.isoformat()}")
    assert x.status_code == 200 and x.data[:2] == b"PK"
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (400, 120), "red").save(buf, "PNG")
    buf.seek(0)
    assert desk.post("/api/logo", headers=H, data={"file": (buf, "logo.png")}).status_code == 200
    assert desk.get("/api/logo").status_code == 200
    sid = desk.get("/api/stays?status=out").json["stays"][0]["id"]
    assert "/api/logo" in desk.get(f"/print/folio/{sid}").data.decode()
    c = post(desk, "/api/id/chip", {"mrz": "nonsense"}).json
    assert c["ok"] is False and c["error"] in ("mrz_needed", "pyscard_missing", "no_reader")
    assert desk.get("/api/qr.svg?t=https://example.com/pay").data.startswith(b"<?xml") or b"<svg" in desk.get("/api/qr.svg?t=x").data


def test_paylink_with_fake_stripe(desk, monkeypatch):
    import payments
    calls = []

    def fake(self, method, path, data=None):
        calls.append((method, path, data))
        if path == "/checkout/sessions":
            return {"id": "cs_test_1", "url": "https://checkout.stripe.com/c/pay/cs_test_1"}
        return {"payment_status": "paid", "status": "complete", "amount_total": 5000}
    monkeypatch.setattr(payments.Stripe, "_call", fake)
    post(desk, "/api/settings", {"stripe_secret": "sk_test_x"})
    sid = desk.get("/api/stays?status=in").json["stays"][0]["id"]
    r = post(desk, f"/api/stays/{sid}/paylink", {"amount": "50"})
    assert r.status_code == 200 and r.json["url"].startswith("https://checkout.stripe.com"), r.json
    assert calls[0][2]["payment_method_types[1]"] == "mb_way" and calls[0][2]["payment_method_types[2]"] == "multibanco"
    pid = [p for p in desk.get(f"/api/stays/{sid}").json["stay"]["payments"] if p["provider"] == "stripe_link"][0]["id"]
    assert post(desk, f"/api/stays/{sid}/paylink", {"action": "check", "payment_id": pid}).json["paid"] is True
    p = [p for p in desk.get(f"/api/stays/{sid}").json["stay"]["payments"] if p["id"] == pid][0]
    assert p["status"] == "done" and p["amount_cents"] == 5000


def test_ota_close_and_reopen_tasks(desk):
    """A booking made outside Booking.com asks staff to close those nights there; a change asks to reopen the freed ones."""
    rid = room_id(desk, "103")
    a, d = (TODAY + timedelta(days=30)).isoformat(), (TODAY + timedelta(days=33)).isoformat()
    sid = post(desk, "/api/stays", {"arrival": a, "departure": d, "room_id": rid, "source": "phone",
                                    "guest": {"first_name": "Ana", "last_name": "Costa"}}).json["id"]
    tasks = [t for t in desk.get("/api/tasks").json["tasks"] if t["stay_id"] == sid]
    assert len(tasks) == 1 and tasks[0]["kind"] == "ota_close" and "booking.com" in tasks[0]["text"] and "3 noites" in tasks[0]["text"]
    assert post(desk, f"/api/tasks/{tasks[0]['id']}/done").status_code == 200
    # one night shorter: reopen only the freed night
    st = desk.get(f"/api/stays/{sid}").json["stay"]
    post(desk, "/api/stays", {"id": sid, "arrival": a, "departure": (TODAY + timedelta(days=32)).isoformat(), "room_id": rid,
                              "rate": "80", "adults": 2, "source": "phone"})
    tasks = [t for t in desk.get("/api/tasks").json["tasks"] if t["stay_id"] == sid]
    assert [t["kind"] for t in tasks] == ["ota_reopen"] and "1 noite" in tasks[0]["text"], tasks
    post(desk, f"/api/tasks/{tasks[0]['id']}/done")
    # cancelled: reopen the rest
    post(desk, f"/api/stays/{sid}/status", {"status": "cancelled"})
    tasks = [t for t in desk.get("/api/tasks").json["tasks"] if t["stay_id"] == sid]
    assert [t["kind"] for t in tasks] == ["ota_reopen"] and "2 noites" in tasks[0]["text"]
    # a Booking.com booking itself needs no task, and keeps its reference and commission
    sid2 = post(desk, "/api/stays", {"arrival": a, "departure": d, "room_id": rid, "source": "booking.com", "ext_ref": "4123456789",
                                     "commission_pct": "15", "ota_prepaid": True, "guest": {"first_name": "Bo", "last_name": "Li"}}).json["id"]
    assert not [t for t in desk.get("/api/tasks").json["tasks"] if t["stay_id"] == sid2]
    st2 = desk.get(f"/api/stays/{sid2}").json["stay"]
    assert st2["ext_ref"] == "4123456789" and st2["commission_pct"] == 15 and st2["ota_prepaid"] == 1


def test_door_codes_staff_cleaning_master(desk):
    rooms = [room_id(desk, n) for n in ("101", "102")]
    r = post(desk, "/api/doors/access", {"kind": "cleaning", "label": "Limpeza manhã", "rooms": rooms,
                                        "valid_from": core.now()[:16], "valid_to": (TODAY + timedelta(days=7)).isoformat() + "T12:00"})
    assert r.status_code == 200, r.json
    code = r.json["code"]
    assert len(r.json["keys"]) == 2 and {k["code"] for k in r.json["keys"]} == {code}
    d = desk.get("/api/doors").json
    grp = r.json["keys"][0]["grp"]
    assert len([k for k in d["keys"] if k["grp"] == grp]) == 2
    # the same code cannot be given again on those doors
    again = post(desk, "/api/doors/access", {"kind": "staff", "label": "Rui", "rooms": rooms[:1], "code": code})
    assert again.json["error"] == "code_in_use"
    assert post(desk, "/api/doors/access", {"kind": "staff", "label": "Rui", "rooms": rooms[:1], "code": "123456"}).json["error"] == "code_weak"
    m = post(desk, "/api/doors/access", {"kind": "master", "label": "Dono", "all_rooms": True})
    assert m.status_code == 200 and all(k["valid_to"].startswith("2099") for k in m.json["keys"])
    assert post(desk, "/api/doors/revoke", {"grp": grp}).status_code == 200
    d = desk.get("/api/doors").json
    assert not [k for k in d["keys"] if k["grp"] == grp]
    assert any(h["grp"] == grp and h["status"] == "revoked" for h in d["history"])


def test_reception_hours():
    s = {"reception_hours_on": True, "reception_open": "08:00", "reception_close": "20:00", "reception_away": False}
    from datetime import datetime as dt
    assert hotel.desk_open(s, dt(2026, 1, 1, 9, 0)) and not hotel.desk_open(s, dt(2026, 1, 1, 21, 0))
    assert not hotel.desk_open({**s, "reception_away": True}, dt(2026, 1, 1, 9, 0))
    night = {**s, "reception_open": "22:00", "reception_close": "02:00"}
    assert hotel.desk_open(night, dt(2026, 1, 1, 23, 30)) and hotel.desk_open(night, dt(2026, 1, 1, 1, 0))
    assert not hotel.desk_open(night, dt(2026, 1, 1, 12, 0))
    assert hotel.desk_open({"reception_hours_on": False})


def test_lock_providers_requests(monkeypatch):
    """The cloud providers send what each brand's API expects (checked against a fake cloud, not real locks)."""
    import json as _json
    import locks
    sent = []

    def fake_http(method, url, data=None, headers=None, form=False, timeout=15):
        sent.append((method, url, data, headers))
        if "oauth2/token" in url:
            return 200, {"access_token": "tok", "expires_in": 3600}
        if "/algopin/" in url:
            return 200, {"pin": "4642226", "pinId": "CC00"}
        if "access_codes/create" in url:
            return 200, {"access_code": {"access_code_id": "ac1", "code": data["code"]}}
        if "devices/get" in url:
            return 200, {"device": {"properties": {"online": True, "battery_level": 0.18}}}
        return 200, {}
    monkeypatch.setattr(locks, "_http", fake_http)
    room = {"id": 1, "number": "101", "lock_ref": "IGL1"}
    ig = locks.Igloo({"igloo_client_id": "a", "igloo_client_secret": "b"})
    r = ig.issue(room, "F74NP3", "", "2026-03-12T15:20:00", "2026-03-14T11:00:00")
    m, url, data, _ = sent[-1]
    assert url.endswith("/devices/IGL1/algopin/hourly") and r["code"] == "4642226"
    assert data["startDate"].startswith("2026-03-12T15:00:00") and data["endDate"].startswith("2026-03-14T11:00:00")
    r = ig.issue(room, "Staff", "", "2026-03-12T15:00:00", "2026-05-12T15:00:00")
    assert sent[-1][1].endswith("/algopin/daily")
    r = ig.issue(room, "Dono", "", "2026-03-12T15:00:00", locks.FOREVER)
    assert sent[-1][1].endswith("/algopin/permanent") and "endDate" not in sent[-1][2]
    with pytest.raises(locks.LockError):
        ig.revoke({"provider_ref": "IGL1:CC00"}, room)
    se = locks.Seam({"seam_api_key": "k"})
    r = se.issue({"lock_ref": "dev9"}, "F74NP3", "385917", "2026-03-12T15:00:00", "2026-03-14T11:00:00")
    assert r["provider_ref"] == "dev9:ac1" and sent[-1][2]["starts_at"] and sent[-1][2]["code"] == "385917"
    assert se.status({"lock_ref": "dev9"})["battery"] == 18


def test_tuya_password_encryption():
    """Tuya: the ticket key is decrypted with the access secret, then encrypts the password (AES-ECB, hex)."""
    from Crypto.Cipher import AES
    from Crypto.Util.Padding import pad, unpad
    import locks
    secret = "abcdefghijklmnopqrstuvwxyz123456"
    inner = "0123456789abcdef"
    ticket_key = AES.new(secret.encode(), AES.MODE_ECB).encrypt(pad(inner.encode(), 16)).hex()
    t = locks.Tuya({"tuya_client_id": "cid", "tuya_secret": secret})
    enc = t._encrypt(ticket_key, "385917")
    assert unpad(AES.new(inner.encode(), AES.MODE_ECB).decrypt(bytes.fromhex(enc)), 16) == b"385917"
    h = t._sign("GET", "/v1.0/token?grant_type=1", "")
    assert h["client_id"] == "cid" and len(h["sign"]) == 64 and h["sign"].isupper()


def test_failed_lock_makes_a_task(desk):
    """A lock cloud that does not answer: the code is still given, and a task tells staff to set it by hand."""
    post(desk, "/api/settings", {"lock_provider": "seam"})                 # no Seam key: the provider refuses
    rid = room_id(desk, "101")
    sid = post(desk, "/api/stays", {"arrival": TODAY.isoformat(), "departure": (TODAY + timedelta(days=1)).isoformat(),
                                    "room_id": rid, "source": "booking.com", "guest": {"first_name": "Zé", "last_name": "Lock"}}).json["id"]
    with core.db(True) as con:
        s = core.get_settings(con)
        st = hotel.get_stay(con, sid)
        room = core.one(con.execute("SELECT * FROM rooms WHERE id=?", (rid,)))
        k = locks_issue(con, s, st, room)
    assert k["status"] == "failed" and k["code"]
    t = [x for x in desk.get("/api/tasks").json["tasks"] if x["kind"] == "lock_code" and x["stay_id"] == sid]
    assert t and k["code"] in t[0]["text"]
    post(desk, "/api/settings", {"lock_provider": "manual"})


def locks_issue(con, s, st, room):
    import locks
    return locks.issue_key(con, s, st, room)


def test_delete_booking_needs_manager(desk, monkeypatch):
    """Reception can delete a booking only with a manager's PIN or card; it goes to a bin, the admin restores or purges."""
    post(desk, "/api/users", {"name": "Rui", "role": "reception", "pin": "8642"})
    staff = hotel.app.test_client()
    env = {"REMOTE_ADDR": "192.168.1.72"}
    code = post(desk, "/api/devices", {"kind": "staff_phone", "name": "Rui phone"}).json["code"]
    staff.post("/api/pair", json={"code": code}, headers=H, environ_base=env)
    staff.post("/api/login", json={"pin": "8642"}, headers=H, environ_base=env)
    sp = lambda url, b=None: staff.post(url, json=b or {}, headers=H, environ_base=env)
    a, d = (TODAY + timedelta(days=60)).isoformat(), (TODAY + timedelta(days=62)).isoformat()
    sid = post(desk, "/api/stays", {"arrival": a, "departure": d, "room_id": room_id(desk, "103"), "source": "booking.com",
                                    "guest": {"first_name": "Teste", "last_name": "Apagar", "email": "t@x.pt"}}).json["id"]
    info = staff.get(f"/api/stays/{sid}/delete", environ_base=env).json
    assert info["needs_approval"] is True and info["money"]["paid"] == 0
    assert sp(f"/api/stays/{sid}/delete", {"reason_kind": "other", "reason": ""}).json["error"] == "reason_needed"
    r = sp(f"/api/stays/{sid}/delete", {"reason_kind": "test"})
    assert r.status_code == 403 and r.json["error"] == "approval_wrong"
    assert sp(f"/api/stays/{sid}/delete", {"reason_kind": "test", "approval": {"pin": "8642"}}).status_code == 403   # own PIN is not a manager's
    r = sp(f"/api/stays/{sid}/delete", {"reason_kind": "test", "approval": {"pin": "2468"}})
    assert r.status_code == 200 and r.json["approved_by"].startswith("Jett"), r.json
    assert sid not in [x["id"] for x in desk.get("/api/stays").json["stays"]]
    assert staff.get("/api/stays?status=deleted", environ_base=env).status_code == 403
    binned = desk.get("/api/stays?status=deleted").json["stays"]
    assert any(x["id"] == sid and x["deleted_by"] == "Rui" for x in binned)
    with core.db() as con:
        assert con.execute("SELECT 1 FROM audit WHERE action='delete_approval_failed'").fetchone()
        assert con.execute("SELECT 1 FROM audit WHERE action='stay_deleted' AND entity_id=?", (sid,)).fetchone()
    # admin restores, then deletes and purges for good
    assert post(desk, f"/api/stays/{sid}/restore").json["status"] == "booked"
    assert post(desk, f"/api/stays/{sid}/delete", {"reason_kind": "mistake"}).status_code == 200      # admin: no approval needed
    assert post(desk, f"/api/stays/{sid}/purge", {"confirm": "x"}).json["error"] == "confirm_needed"
    assert sp(f"/api/stays/{sid}/purge", {"confirm": "APAGAR"}).status_code == 403
    assert post(desk, f"/api/stays/{sid}/purge", {"confirm": "APAGAR"}).status_code == 200
    with core.db() as con:
        assert not con.execute("SELECT 1 FROM stays WHERE id=?", (sid,)).fetchone()
        assert not con.execute("SELECT 1 FROM guests WHERE last_name='Apagar'").fetchone()
        assert con.execute("SELECT 1 FROM audit WHERE action='stay_purged'").fetchone()
    # manager card: the UID read on the reader must match the admin's linked card
    import hardware
    monkeypatch.setattr(hardware, "read_card_uid", lambda timeout=15: "04A1B2C3D4")
    me = desk.get("/api/session").json["user"]
    assert post(desk, f"/api/users/{me['id']}/badge").status_code == 200
    sid2 = post(desk, "/api/stays", {"arrival": a, "departure": d, "room_id": room_id(desk, "102"),
                                     "guest": {"first_name": "Teste", "last_name": "Cartao"}}).json["id"]
    r = sp(f"/api/stays/{sid2}/delete", {"reason_kind": "duplicate", "approval": {"badge": True}})
    assert r.status_code == 200 and "cartão" in r.json["approved_by"]
    monkeypatch.setattr(hardware, "read_card_uid", lambda timeout=15: "0499999999")
    sid3 = post(desk, "/api/stays", {"arrival": a, "departure": d, "guest": {"first_name": "X", "last_name": "Y"}}).json["id"]
    assert sp(f"/api/stays/{sid3}/delete", {"reason_kind": "test", "approval": {"badge": True}}).status_code == 403
    # five wrong approvals in 10 minutes: blocked
    hotel._APPROVAL_FAILS.clear()
    for _ in range(5):
        sp(f"/api/stays/{sid3}/delete", {"reason_kind": "test", "approval": {"pin": "0000"}})
    assert sp(f"/api/stays/{sid3}/delete", {"reason_kind": "test", "approval": {"pin": "2468"}}).status_code == 429
    hotel._APPROVAL_FAILS.clear()


def test_deleted_booking_is_read_only_and_siba_without_ticks(desk):
    a, d = (TODAY + timedelta(days=80)).isoformat(), (TODAY + timedelta(days=82)).isoformat()
    sid = post(desk, "/api/stays", {"arrival": a, "departure": d, "guest": {"first_name": "Só", "last_name": "Leitura"}}).json["id"]
    assert post(desk, f"/api/stays/{sid}/delete", {"reason_kind": "test"}).status_code == 200
    for url, b in ((f"/api/stays/{sid}/charges", {"description": "Água", "qty": 1, "price": "2"}),
                   (f"/api/stays/{sid}/payments", {"kind": "payment", "method": "cash", "amount": "10"}),
                   (f"/api/stays/{sid}/status", {"status": "cancelled"}), (f"/api/stays/{sid}/key", {})):
        r = post(desk, url, b)
        assert r.status_code == 409 and r.json["error"] == "stay_deleted", (url, r.json)
    r = post(desk, "/api/stays", {"id": sid, "arrival": a, "departure": d})
    assert r.json["error"] == "stay_closed"
    assert post(desk, f"/api/stays/{sid}/restore").status_code == 200
    assert post(desk, f"/api/stays/{sid}/charges", {"description": "Água", "qty": 1, "price": "2"}).status_code == 200
    # SIBA with nothing ticked takes every pending bulletin (or says there is nothing)
    r = post(desk, "/api/siba/file", {"ids": []})
    assert r.status_code in (200, 400) and (r.status_code == 200 or r.json["error"] in ("siba_data_missing", "nothing_selected"))


def test_room_own_list_flag_and_back_to_type_list(desk):
    rooms = desk.get("/api/rooms").json["rooms"]
    r0 = rooms[0]
    assert r0["own_items"] is False
    cat = desk.get("/api/catalog").json["items"][0]["id"]
    post(desk, "/api/rooms", {"id": r0["id"], "number": r0["number"], "type_id": r0["type_id"], "items": [{"catalog_id": cat, "qty": 3}]})
    assert next(x for x in desk.get("/api/rooms").json["rooms"] if x["id"] == r0["id"])["own_items"] is True
    post(desk, "/api/rooms", {"id": r0["id"], "number": r0["number"], "type_id": r0["type_id"], "items": []})
    assert next(x for x in desk.get("/api/rooms").json["rooms"] if x["id"] == r0["id"])["own_items"] is False


def test_restore_backup(desk, tmp_path):
    import io, os, zipfile
    post(desk, "/api/settings", {"backup_dir": str(tmp_path)})
    zpath = post(desk, "/api/backup").json["path"]
    binned = len(desk.get("/api/stays?status=deleted").json["stays"])
    before = len(desk.get("/api/stays").json["stays"])
    # not a backup: refused, nothing prepared
    bad = io.BytesIO()
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("hotel.db", b"not a database")
        z.writestr("../../evil.txt", b"x")
    bad.seek(0)
    r = desk.post("/api/restore", headers=H, data={"file": (bad, "b.zip")})
    assert r.status_code == 400 and r.json["error"] == "not_a_backup"
    assert not os.path.exists(core.RESTORE_DIR)
    # a real backup: checked, applied at the next start, old data kept aside
    with open(zpath, "rb") as f:
        r = desk.post("/api/restore", headers=H, data={"file": (io.BytesIO(f.read()), "b.zip")})
    assert r.status_code == 200 and r.json["stays"] == before + binned, r.json
    post(desk, "/api/stays", {"arrival": TODAY.isoformat(), "departure": (TODAY + timedelta(days=1)).isoformat(),
                              "guest": {"first_name": "After", "last_name": "Backup"}})
    assert len(desk.get("/api/stays").json["stays"]) == before + 1
    aside = core.apply_pending_restore()
    assert aside and os.path.exists(os.path.join(aside, "hotel.db"))
    assert len(desk.get("/api/stays").json["stays"]) == before
