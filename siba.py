"""Boletins de alojamento (SIBA): foreign guests must be reported within 3 working days of arrival.

The portal is siba.ssi.gov.pt (Sistema de Segurança Interna; formerly SEF, then AIMA). Three ways to send:
portal form, file upload, or webservice. This module makes the XML for the file upload (always available) and can
send it by webservice when the hotel has its unit number, establishment and access key and turns sending on.
Structure follows the SIBA webservice (MovimentoBAL, namespace http://sef.pt/BAws), as used by the open source
node-siba library (MIT, Rafael Pinto). Portuguese citizens are not reported; minors are.
"""
import base64
import html
import urllib.error
import urllib.request
from xml.sax.saxutils import escape

import core
import mrz


def x(tag, value):
    return f"<{tag}>{escape(str(value or ''))}</{tag}>"


def is_reportable(guest):
    nat = (guest.get("nationality") or "").upper()
    return bool(nat) and nat not in ("PRT", "PT")


def iso_dt(d):
    return f"{d}T00:00:00" if d and len(d) == 10 else (d or "")


def guest_problems(g, stay):
    """What is missing before this guest's bulletin can be sent."""
    need = []
    for f in ("last_name", "nationality", "birth_date", "doc_number", "doc_country", "doc_type", "residence_country"):
        if not g.get(f):
            need.append(f)
    if not (g.get("residence_place") or "").strip():
        need.append("residence_place")
    return need


def bulletin_xml(s, entries, file_number, movement_date):
    """entries: list of (guest, stay). Returns the inner XML (MovimentoBAL)."""
    unit = ("<Unidade_Hoteleira>"
            + x("Codigo_Unidade_Hoteleira", s.get("siba_unit") or s.get("hotel_nif"))
            + x("Estabelecimento", s.get("siba_establishment") or "00")
            + x("Nome", s.get("hotel_name")) + x("Abreviatura", s.get("hotel_short") or (s.get("hotel_name") or "")[:15])
            + x("Morada", s.get("hotel_address")) + x("Localidade", s.get("hotel_locality"))
            + x("Codigo_Postal", postcode(s)[0]) + x("Zona_Postal", postcode(s)[1])
            + x("Telefone", s.get("hotel_phone")) + x("Nome_Contacto", s.get("hotel_contact"))
            + x("Email_Contacto", s.get("hotel_email")) + "</Unidade_Hoteleira>")
    items = []
    for g, st in entries:
        last = (g.get("last_name") or "").strip()
        first = (g.get("first_name") or "").strip()
        if not last:                       # one single name: it goes in Apelido and Nome is a space
            last, first = first, ""
        items.append("<Boletim_Alojamento>"
                     + x("Apelido", last) + x("Nome", first or " ")
                     + x("Nacionalidade", g.get("nationality"))
                     + x("Data_Nascimento", iso_dt(g.get("birth_date")))
                     + (x("Local_Nascimento", g.get("birth_place")) if g.get("birth_place") else "")
                     + x("Documento_Identificacao", g.get("doc_number"))
                     + x("Pais_Emissor_Documento", g.get("doc_country"))
                     + x("Tipo_Documento", siba_doc_type(g.get("doc_type")))
                     + x("Data_Entrada", iso_dt((st.get("checked_in_at") or st.get("arrival"))[:10]))
                     + (x("Data_Saida", iso_dt(st.get("departure"))) if st.get("departure") else "")
                     + x("Pais_Residencia_Origem", g.get("residence_country"))
                     + x("Local_Residencia_Origem", g.get("residence_place"))
                     + "</Boletim_Alojamento>")
    return ('<?xml version="1.0" encoding="utf-8"?><MovimentoBAL xmlns="http://sef.pt/BAws">' + unit + "".join(items)
            + "<Envio>" + x("Numero_Ficheiro", file_number) + x("Data_Movimento", iso_dt(movement_date)) + "</Envio>"
            + "</MovimentoBAL>")


def postcode(s):
    """'2040-123' -> ('2040', '123'). Without a dash, the zone comes from Settings."""
    pc = (s.get("hotel_postcode") or "").strip()
    if "-" in pc:
        a, b = pc.split("-", 1)
        return a.strip(), b.strip()
    return pc, (s.get("hotel_postal_zone") or "").strip()


def siba_doc_type(t):
    return {"passport": "P", "id_card": "B"}.get(t or "", "O")


def soap_envelope(s, inner_xml):
    b64 = base64.b64encode(inner_xml.encode("utf-8")).decode()
    return ('<?xml version="1.0" encoding="utf-8"?><Envelope xmlns="http://www.w3.org/2003/05/soap-envelope">'
            "<Header/><Body><EntregaBoletinsAlojamento xmlns=\"http://sef.pt/\">"
            + x("UnidadeHoteleira", s.get("siba_unit") or s.get("hotel_nif"))
            + x("Estabelecimento", s.get("siba_establishment") or "00")
            + x("ChaveAcesso", s.get("siba_key")) + x("Boletins", b64)
            + "</EntregaBoletinsAlojamento></Body></Envelope>")


def parse_response(text):
    import re
    m = re.search(r"<(?:\w+:)?EntregaBoletinsAlojamentoResult>(.*?)</(?:\w+:)?EntregaBoletinsAlojamentoResult>",
                  text or "", re.S)
    if not m:
        return {"ok": False, "code": "", "message": "unexpected_answer"}
    val = html.unescape(m.group(1)).strip()
    if val == "0":
        return {"ok": True, "code": "0", "message": ""}

    def grab(tag):
        mm = re.search(rf"<{tag}>(.*?)</{tag}>", val, re.S)
        return mm.group(1).strip() if mm else ""
    return {"ok": False, "code": grab("Codigo_Retorno"), "line": grab("Linha"), "message": grab("Descricao") or val[:300]}


def send(s, inner_xml):
    env = soap_envelope(s, inner_xml).encode("utf-8")
    req = urllib.request.Request(s.get("siba_url"), data=env, method="POST", headers={
        "Content-Type": 'application/soap+xml; charset=utf-8; action="http://sef.pt/EntregaBoletinsAlojamento"'})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return parse_response(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        return {"ok": False, "code": str(e.code), "message": e.read().decode("utf-8", "replace")[:300]}
    except (urllib.error.URLError, OSError) as e:
        return {"ok": False, "code": "offline", "message": str(e)[:200]}


def ensure_rows(con, stay):
    """Every foreign guest of a stay gets a bulletin line as soon as he is on the booking:
    'expected' before check-in (nothing to send yet), 'pending' from check-in, with the legal deadline of
    3 working days after the real entry. Portuguese guests never get one; cancelled stays lose theirs."""
    if stay.get("status") in ("cancelled", "noshow", "deleted"):
        con.execute("DELETE FROM siba WHERE stay_id=? AND status IN ('expected','pending')", (stay["id"],))
        return
    entered = (stay.get("checked_in_at") or "")[:10]
    status = "pending" if entered else "expected"
    deadline = core.add_working_days(entered or stay["arrival"], 3)
    for g in core.rows(con.execute(
            "SELECT g.* FROM guests g JOIN stay_guests sg ON sg.guest_id=g.id WHERE sg.stay_id=?", (stay["id"],))):
        if is_reportable(g):
            con.execute("""INSERT INTO siba(stay_id, guest_id, status, deadline) VALUES(?,?,?,?)
                           ON CONFLICT(stay_id, guest_id) DO UPDATE SET deadline=excluded.deadline,
                           status=CASE WHEN siba.status IN ('expected','pending') THEN excluded.status ELSE siba.status END""",
                        (stay["id"], g["id"], status, deadline))
        else:
            con.execute("DELETE FROM siba WHERE stay_id=? AND guest_id=? AND status IN ('expected','pending')",
                        (stay["id"], g["id"]))
    ids = [g["guest_id"] for g in con.execute("SELECT guest_id FROM stay_guests WHERE stay_id=?", (stay["id"],))]
    con.execute(f"DELETE FROM siba WHERE stay_id=? AND status IN ('expected','pending') AND guest_id NOT IN ({','.join('?' * len(ids)) or 'NULL'})",
                [stay["id"]] + ids)


def country_from_mrz(code):
    return mrz.country(code or "")
