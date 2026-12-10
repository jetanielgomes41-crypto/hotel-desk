import random
from datetime import date, timedelta

import pytest

import core
import locks
import mrz
import payments
import siba


# ---------- MRZ
ICAO_TD3 = "P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<\nL898902C36UTO7408122F1204159ZE184226B<<<<<10"
ICAO_TD1 = "I<UTOD231458907<<<<<<<<<<<<<<<\n7408122F1204159UTO<<<<<<<<<<<6\nERIKSSON<<ANNA<MARIA<<<<<<<<<<"


def test_icao_passport_specimen():
    d = mrz.parse(ICAO_TD3)
    assert d["ok"] and d["valid_checksums"], d["checks"]
    assert d["last_name"] == "ERIKSSON" and d["first_name"] == "ANNA MARIA"
    assert d["doc_number"] == "L898902C3" and d["birth_date"] == "1974-08-12" and d["sex"] == "F"
    assert d["expiry"] == "2012-04-15" and d["expired"]
    assert d["doc_type"] == "passport" and d["siba_type"] == "P"


def test_icao_td1_specimen():
    d = mrz.parse(ICAO_TD1)
    assert d["ok"] and d["valid_checksums"], d["checks"]
    assert d["doc_number"] == "D23145890" and d["doc_type"] == "id_card" and d["siba_type"] == "B"


def test_scanner_without_line_breaks_and_lowercase():
    d = mrz.parse(ICAO_TD3.replace("\n", "").lower())
    assert d["ok"] and d["valid_checksums"]


def test_ocr_spaces_and_missing_fillers():
    l1, l2 = ICAO_TD3.split("\n")
    d = mrz.parse(l1.rstrip("<").replace("<<", "< <") + "\n" + l2)
    assert d["ok"] and d["last_name"] == "ERIKSSON"


def test_misread_digit_is_caught():
    bad = ICAO_TD3.replace("7408122", "7408123")
    d = mrz.parse(bad)
    assert d["ok"] and not d["valid_checksums"] and d["checks"]["birth"] is False


def test_portuguese_cc_long_number():
    exp = (date.today() + timedelta(days=900)).strftime("%y%m%d")
    lines = mrz.build_td1("ID", "PRT", "123456780ZZ4", "900115", "M", exp, "PRT", "SILVA SANTOS", "JOAO PEDRO")
    d = mrz.parse("\n".join(lines))
    assert d["ok"] and d["valid_checksums"], d["checks"]
    assert d["doc_number"] == "123456780ZZ4" and d["nationality"] == "PRT"
    assert d["last_name"] == "SILVA SANTOS" and d["first_name"] == "JOAO PEDRO"
    assert not d["expired"] and d["eu"]


def test_residence_permit_and_german_d():
    exp = (date.today() + timedelta(days=400)).strftime("%y%m%d")
    lines = mrz.build_td1("IR", "PRT", "Y12345678", "880301", "F", exp, "BRA", "COSTA", "MARIA")
    d = mrz.parse("\n".join(lines))
    assert d["doc_type"] == "residence_permit" and d["siba_type"] == "O" and d["nationality"] == "BRA"
    l1, l2 = mrz.build_td3("P", "D", "MUSTERMANN", "ERIKA", "C01X00T47", "D", "640812", "F", exp)
    d = mrz.parse(l1 + "\n" + l2)
    assert d["valid_checksums"] and d["issuer"] == "DEU" and d["nationality"] == "DEU"


def test_garbage_is_not_mrz():
    assert mrz.parse("hello world")["ok"] is False
    assert mrz.parse("")["ok"] is False


# ---------- money
@pytest.mark.parametrize("raw,c", [("12,50", 1250), ("12.5", 1250), (12.5, 1250), ("1.234,56", 123456),
                                   ("1,234.56", 123456), ("", 0), ("abc", 0), ("-3,10", -310), ("0,005", 1), (7, 700), ("200", 20000), ("80,0", 8000)])
def test_cents(raw, c):
    assert core.cents(raw) == c


def test_money_format():
    assert core.money(123456) == "1 234,56 €"
    assert core.money(-5) == "-0,05 €"


# ---------- dates
def test_siba_deadline_skips_weekend_and_holidays():
    assert core.add_working_days("2026-12-04", 3) == "2026-12-10"          # Fri -> skips 8 Dec holiday
    assert core.add_working_days("2026-04-01", 3) == "2026-04-07"          # Good Friday 3 Apr 2026


# ---------- codes and cards
def test_codes_are_never_weak_or_duplicate():
    rng = random.Random(4)
    taken = set()
    for _ in range(500):
        c = locks.make_code(6, taken, rng)
        assert len(c) == 6 and "0" not in c and not c.startswith("12") and not locks.code_is_weak(c)
        assert c not in taken
        taken.add(c)
    assert locks.code_is_weak("123456") and locks.code_is_weak("777777") and locks.code_is_weak("456456")


def test_card_numbers_refused_but_phones_allowed():
    with pytest.raises(payments.PaymentError):
        payments.refuse_card_numbers("visa 4111 1111 1111 1111 exp 12/28")
    payments.refuse_card_numbers("+351 928 281 738", "NIF 123456789", "ref 20261210123")
    with pytest.raises(payments.PaymentError):
        payments.last4("411111")
    assert payments.last4("1234") == "1234"


# ---------- SIBA
def test_siba_xml_and_response():
    s = dict(core.DEFAULTS, hotel_name="Hotel Teste", hotel_postcode="2040-123", siba_unit="501234567")
    g = {"first_name": "Anna Maria", "last_name": "Eriksson", "nationality": "SWE", "birth_date": "1974-08-12",
         "doc_number": "L898902C3", "doc_country": "SWE", "doc_type": "passport", "residence_country": "SWE",
         "residence_place": "Stockholm & <Co>"}
    st = {"arrival": "2026-12-10", "departure": "2026-12-12", "checked_in_at": "2026-12-10T15:00:00"}
    xml = siba.bulletin_xml(s, [(g, st)], 7, "2026-12-10")
    assert "<Codigo_Postal>2040</Codigo_Postal><Zona_Postal>123</Zona_Postal>" in xml
    assert "<Tipo_Documento>P</Tipo_Documento>" in xml and "Stockholm &amp; &lt;Co&gt;" in xml
    assert "<Numero_Ficheiro>7</Numero_Ficheiro>" in xml
    from xml.dom import minidom
    minidom.parseString(xml.encode())
    env = siba.soap_envelope(s, xml)
    assert "<ChaveAcesso>" in env
    ok = siba.parse_response("<s:Envelope><s:Body><EntregaBoletinsAlojamentoResponse><EntregaBoletinsAlojamentoResult>0</EntregaBoletinsAlojamentoResult></EntregaBoletinsAlojamentoResponse></s:Body></s:Envelope>")
    assert ok["ok"]
    bad = siba.parse_response("<EntregaBoletinsAlojamentoResult>&lt;ErrosBA&gt;&lt;RetornoBA&gt;&lt;Linha&gt;1&lt;/Linha&gt;&lt;Codigo_Retorno&gt;12&lt;/Codigo_Retorno&gt;&lt;Descricao&gt;Data invalida&lt;/Descricao&gt;&lt;/RetornoBA&gt;&lt;/ErrosBA&gt;</EntregaBoletinsAlojamentoResult>")
    assert not bad["ok"] and bad["code"] == "12" and bad["message"] == "Data invalida"


def test_portuguese_not_reported():
    assert not siba.is_reportable({"nationality": "PRT"})
    assert siba.is_reportable({"nationality": "ESP"})


def test_country_normalisation():
    assert mrz.normalize_country("pt") == "PRT" and mrz.normalize_country("Portugal") == "PRT"
    assert mrz.normalize_country("D") == "DEU" and mrz.normalize_country("che") == "CHE"
    assert mrz.normalize_country("Portgual") == ""
