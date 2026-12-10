"""Machine Readable Zone (ICAO 9303) reader.

Works for every document that has an MRZ: passports (TD3, 2 lines of 44), Portuguese Cartão de Cidadão and other
EU identity cards, EU residence permits / títulos de residência (TD1, 3 lines of 30), older ID and visa formats
(TD2, 2 lines of 36). Text comes from an MRZ scanner that types like a keyboard, from OCR of a photo, or typed.

Every check digit is verified. A field whose check digit fails is reported, so a misread is never taken as true.
The MRZ is also the key that opens the chip of passports (BAC) and the CAN-less documents; see hardware.py.
"""
import re
from datetime import date

WEIGHTS = (7, 3, 1)

# MRZ country codes that are not the ISO 3166 alpha-3 code
SPECIAL_COUNTRIES = {"D": "DEU", "GBD": "GBR", "GBN": "GBR", "GBO": "GBR", "GBP": "GBR", "GBS": "GBR",
                     "UNA": "UNO", "UNK": "UNK", "UNO": "UNO", "XXA": "XXA", "XXB": "XXB", "XXC": "XXC", "XXX": "XXX",
                     "EUE": "EUE", "RKS": "RKS"}

ISO3_TO_2 = {
    "AFG": "AF", "ALB": "AL", "DZA": "DZ", "AND": "AD", "AGO": "AO", "ARG": "AR", "ARM": "AM", "AUS": "AU", "AUT": "AT",
    "AZE": "AZ", "BEL": "BE", "BGR": "BG", "BIH": "BA", "BLR": "BY", "BRA": "BR", "CAN": "CA", "CHE": "CH", "CHL": "CL",
    "CHN": "CN", "COL": "CO", "CPV": "CV", "CYP": "CY", "CZE": "CZ", "DEU": "DE", "DNK": "DK", "EGY": "EG", "ESP": "ES",
    "EST": "EE", "FIN": "FI", "FRA": "FR", "GBR": "GB", "GEO": "GE", "GNB": "GW", "GRC": "GR", "HRV": "HR", "HUN": "HU",
    "IND": "IN", "IRL": "IE", "ISL": "IS", "ISR": "IL", "ITA": "IT", "JPN": "JP", "KOR": "KR", "LIE": "LI", "LTU": "LT",
    "LUX": "LU", "LVA": "LV", "MAR": "MA", "MCO": "MC", "MDA": "MD", "MEX": "MX", "MKD": "MK", "MLT": "MT", "MNE": "ME",
    "MOZ": "MZ", "NLD": "NL", "NOR": "NO", "NZL": "NZ", "POL": "PL", "PRT": "PT", "ROU": "RO", "RUS": "RU", "SMR": "SM",
    "SRB": "RS", "STP": "ST", "SVK": "SK", "SVN": "SI", "SWE": "SE", "TLS": "TL", "TUN": "TN", "TUR": "TR", "UKR": "UA",
    "USA": "US", "VAT": "VA", "VEN": "VE", "ZAF": "ZA", "NPL": "NP", "PAK": "PK", "BGD": "BD", "PHL": "PH", "VNM": "VN",
    "THA": "TH", "IDN": "ID", "SAU": "SA", "ARE": "AE", "QAT": "QA", "PER": "PE", "URY": "UY", "PRY": "PY", "BOL": "BO",
    "ECU": "EC", "CUB": "CU", "DOM": "DO", "SEN": "SN", "NGA": "NG", "GHA": "GH", "KEN": "KE", "ETH": "ET", "CMR": "CM",
    "CIV": "CI", "MLI": "ML", "TWN": "TW", "HKG": "HK", "SGP": "SG", "MYS": "MY", "KAZ": "KZ", "UZB": "UZ", "IRN": "IR",
    "IRQ": "IQ", "JOR": "JO", "LBN": "LB", "SYR": "SY", "LBY": "LY", "RKS": "XK",
}

try:
    from countries_iso import ISO3 as _ALL3, ISO2_TO_3 as _ALL2
except ImportError:
    _ALL3, _ALL2 = set(ISO3_TO_2), {}
ISO2_TO_3 = dict(_ALL2) or {v: k for k, v in ISO3_TO_2.items() if k != "RKS"}
ISO3_TO_2.update({v: k for k, v in ISO2_TO_3.items()})
ALL_ISO3 = set(_ALL3) | set(ISO3_TO_2) | set(SPECIAL_COUNTRIES.values())
COUNTRY_NAMES = {"PORTUGAL": "PRT", "ESPANHA": "ESP", "SPAIN": "ESP", "FRANCA": "FRA", "FRANÇA": "FRA", "FRANCE": "FRA",
                 "ALEMANHA": "DEU", "GERMANY": "DEU", "BRASIL": "BRA", "BRAZIL": "BRA", "SUICA": "CHE", "SUÍÇA": "CHE",
                 "SWITZERLAND": "CHE", "SUISSE": "CHE", "REINO UNIDO": "GBR", "UNITED KINGDOM": "GBR", "UK": "GBR",
                 "ITALIA": "ITA", "ITÁLIA": "ITA", "ITALY": "ITA", "HOLANDA": "NLD", "NETHERLANDS": "NLD",
                 "ESTADOS UNIDOS": "USA", "USA": "USA", "UNITED STATES": "USA", "BELGICA": "BEL", "BÉLGICA": "BEL", "BELGIUM": "BEL"}


def normalize_country(value):
    """'PT', 'prt', 'Portugal' -> 'PRT'. Returns '' when it is not a country code the program knows how to read.
    Three-letter codes must exist in the ISO 3166 list."""
    v = (value or "").strip().upper()
    if not v:
        return ""
    if v in COUNTRY_NAMES:
        return COUNTRY_NAMES[v]
    if len(v) == 2 and v in ISO2_TO_3:
        return ISO2_TO_3[v]
    if len(v) == 3 and v.isalpha():
        v = SPECIAL_COUNTRIES.get(v, v)
        return v if v in ALL_ISO3 else ""
    if v == "D":
        return "DEU"
    return ""


EU_EEA_CH = {"AUT", "BEL", "BGR", "HRV", "CYP", "CZE", "DNK", "EST", "FIN", "FRA", "DEU", "GRC", "HUN", "IRL", "ITA",
             "LVA", "LTU", "LUX", "MLT", "NLD", "POL", "PRT", "ROU", "SVK", "SVN", "ESP", "SWE", "ISL", "LIE", "NOR", "CHE"}


def char_value(c):
    if c.isdigit():
        return int(c)
    if "A" <= c <= "Z":
        return ord(c) - 55
    return 0                                 # '<'


def check_digit(text):
    return str(sum(char_value(c) * WEIGHTS[i % 3] for i, c in enumerate(text)) % 10)


def country(code):
    c = code.translate(OCR_FIX_ALPHA).replace("<", "").strip()
    return SPECIAL_COUNTRIES.get(c, c)


def _date(yymmdd, kind):
    """kind 'birth': never in the future; 'expiry': up to 50 years ahead (passports are 10, some IDs say 'permanent')."""
    if not re.fullmatch(r"\d{6}", yymmdd or ""):
        return ""
    yy, mm, dd = int(yymmdd[:2]), int(yymmdd[2:4]), int(yymmdd[4:])
    this = date.today().year % 100
    if kind == "birth":
        century = 2000 if yy <= this else 1900
    else:
        century = 2000 if yy <= this + 50 else 1900
    try:
        return date(century + yy, mm, dd).isoformat()
    except ValueError:
        return ""


OCR_FIX_DIGIT = str.maketrans({"O": "0", "Q": "0", "D": "0", "I": "1", "L": "1", "Z": "2", "S": "5", "B": "8", "G": "6"})
OCR_FIX_ALPHA = str.maketrans({"0": "O", "1": "I", "2": "Z", "5": "S", "8": "B"})


def clean_lines(text):
    """Takes anything (scanner output with CR/LF or none, OCR lines with spaces, lowercase) and returns MRZ lines."""
    t = (text or "").upper().replace("«", "<").replace("‹", "<").replace("〈", "<")
    raw = [re.sub(r"[^A-Z0-9<]", "", ln.replace(" ", "")) for ln in re.split(r"[\r\n]+", t)]
    raw = [ln for ln in raw if len(ln) >= 20 or ("<<" in ln and len(ln) >= 4)]
    joined = "".join(raw)
    if len(raw) in (2, 3) and len({len(x) for x in raw}) == 1 and len(raw[0]) in (30, 36, 44):
        return raw
    # one long string from a scanner without line breaks, or OCR that split lines oddly
    for size, count in ((44, 2), (30, 3), (36, 2)):
        if len(joined) == size * count:
            return [joined[i * size:(i + 1) * size] for i in range(count)]
    # OCR often drops trailing fillers (mostly on the name line): pad to the format of the longest line
    if len(raw) == 3 and 26 <= max(map(len, raw)) <= 30 and min(map(len, raw)) >= 4:
        return [x.ljust(30, "<") for x in raw]
    if len(raw) == 2 and 38 <= max(map(len, raw)) <= 44 and min(map(len, raw)) >= 15:
        return [x.ljust(44, "<") for x in raw]
    if len(raw) == 2 and 32 <= max(map(len, raw)) <= 37 and min(map(len, raw)) >= 15:
        return [x.ljust(36, "<") for x in raw]
    # take the last 2 or 3 lines that look like MRZ (a photo may include other text above)
    mrzish = [ln for ln in raw if "<" in ln]
    if len(mrzish) >= 3 and all(len(x) == 30 for x in mrzish[-3:]):
        return mrzish[-3:]
    if len(mrzish) >= 2 and all(len(x) == 44 for x in mrzish[-2:]):
        return mrzish[-2:]
    return raw


def _names(field):
    parts = field.translate(OCR_FIX_ALPHA).split("<<", 1)
    last = parts[0].replace("<", " ").strip()
    first = parts[1].replace("<", " ").strip() if len(parts) > 1 else ""
    first = re.sub(r"\s+", " ", first)
    return last, first


def _field(value, cd, label, checks, fix_digits=True):
    v = value
    ok = check_digit(v) == cd
    if not ok and fix_digits:
        v2 = v.translate(OCR_FIX_DIGIT) if label != "number" else v
        cd2 = cd.translate(OCR_FIX_DIGIT)
        if check_digit(v2) == cd2:
            v, ok = v2, True
    checks[label] = ok
    return v


def parse(text):
    """Returns a dict with the document data and the result of every check, or {'ok': False, 'error': ...}."""
    lines = clean_lines(text)
    if len(lines) == 3 and all(len(x) == 30 for x in lines):
        return _td1(lines)
    if len(lines) == 2 and all(len(x) == 44 for x in lines):
        return _td3(lines)
    if len(lines) == 2 and all(len(x) == 36 for x in lines):
        return _td2(lines)
    return {"ok": False, "error": "not_mrz", "lines": lines}


def _doc_type(code, fmt):
    c = code[0]
    if c == "P":
        return "passport"
    if c == "V":
        return "visa"
    if c in "IAC":
        # residence permits use I or A with a second letter such as R (IR, AR) on EU cards
        if len(code) > 1 and code[1] == "R":
            return "residence_permit"
        return "id_card"
    return "other"


def _finish(d, checks, composite_ok):
    d["checks"] = checks
    d["checks"]["composite"] = composite_ok
    d["valid_checksums"] = all(checks.values())
    d["nationality2"] = ISO3_TO_2.get(d["nationality"], "")
    d["issuer2"] = ISO3_TO_2.get(d["issuer"], "")
    d["eu"] = d["nationality"] in EU_EEA_CH
    d["expired"] = bool(d["expiry"]) and d["expiry"] < date.today().isoformat()
    d["ok"] = True
    # SIBA document type: P passport, B identity card, O other (residence permits, visas)
    d["siba_type"] = {"passport": "P", "id_card": "B"}.get(d["doc_type"], "O")
    return d


def _td3(l1l2):
    l1, l2 = l1l2
    checks = {}
    last, first = _names(l1[5:44])
    number = _field(l2[0:9], l2[9], "number", checks)
    birth = _field(l2[13:19], l2[19], "birth", checks)
    expiry = _field(l2[21:27], l2[27], "expiry", checks)
    optional = l2[28:42]
    if l2[42] in "<0" and optional.replace("<", "") == "":
        checks["optional"] = True
    else:
        checks["optional"] = check_digit(optional) == l2[42]
    comp = l2[0:10] + l2[13:20] + l2[21:43]
    d = {"format": "TD3", "doc_code": l1[0:2].replace("<", ""), "issuer": country(l1[2:5]),
         "last_name": last, "first_name": first, "doc_number": number.replace("<", ""),
         "nationality": country(l2[10:13]), "birth_date": _date(birth, "birth"),
         "sex": {"M": "M", "F": "F"}.get(l2[20], "X"), "expiry": _date(expiry, "expiry"),
         "personal_number": optional.replace("<", ""), "mrz": "\n".join(l1l2)}
    d["doc_type"] = _doc_type(d["doc_code"] or "P", "TD3")
    return _finish(d, checks, check_digit(comp) == l2[43])


def _td2(l1l2):
    l1, l2 = l1l2
    checks = {}
    last, first = _names(l1[5:36])
    number = _field(l2[0:9], l2[9], "number", checks)
    birth = _field(l2[13:19], l2[19], "birth", checks)
    expiry = _field(l2[21:27], l2[27], "expiry", checks)
    comp = l2[0:10] + l2[13:20] + l2[21:35]
    d = {"format": "TD2", "doc_code": l1[0:2].replace("<", ""), "issuer": country(l1[2:5]),
         "last_name": last, "first_name": first, "doc_number": number.replace("<", ""),
         "nationality": country(l2[10:13]), "birth_date": _date(birth, "birth"),
         "sex": {"M": "M", "F": "F"}.get(l2[20], "X"), "expiry": _date(expiry, "expiry"),
         "personal_number": l2[28:35].replace("<", ""), "mrz": "\n".join(l1l2)}
    d["doc_type"] = _doc_type(d["doc_code"] or "I", "TD2")
    return _finish(d, checks, check_digit(comp) == l2[35])


def _td1(lines):
    l1, l2, l3 = lines
    checks = {}
    number_field, cd = l1[5:14], l1[14]
    optional1 = l1[15:30]
    if cd == "<" and optional1.replace("<", ""):
        # long document number (ICAO 9303 part 5, 4.2.4): continues in the optional field, check digit after it.
        # Used by the Portuguese Cartão de Cidadão (civil number + version letters + check digit).
        tail = optional1.split("<", 1)[0]
        full = number_field + tail[:-1]
        checks["number"] = check_digit(full) == tail[-1:]
        number = full
        optional1_rest = optional1[len(tail):]
    else:
        number = _field(number_field, cd, "number", checks)
        optional1_rest = optional1
    birth = _field(l2[0:6], l2[6], "birth", checks)
    expiry = _field(l2[8:14], l2[14], "expiry", checks)
    comp = l1[5:30] + l2[0:7] + l2[8:15] + l2[18:29]
    last, first = _names(l3)
    d = {"format": "TD1", "doc_code": l1[0:2].replace("<", ""), "issuer": country(l1[2:5]),
         "last_name": last, "first_name": first, "doc_number": number.replace("<", ""),
         "nationality": country(l2[15:18]), "birth_date": _date(birth, "birth"),
         "sex": {"M": "M", "F": "F"}.get(l2[7], "X"), "expiry": _date(expiry, "expiry"),
         "personal_number": (optional1_rest + l2[18:29]).replace("<", ""), "mrz": "\n".join(lines)}
    d["doc_type"] = _doc_type(d["doc_code"] or "I", "TD1")
    return _finish(d, checks, check_digit(comp) == l2[29])


def build_td3(doc_code, issuer, last, first, number, nationality, birth, sex, expiry, personal=""):
    """Makes a valid passport MRZ. Used by the tests and by the demo; never printed on anything."""
    def pad(s, n):
        return (s + "<" * n)[:n]
    name = pad(f"{last.replace(' ', '<')}<<{first.replace(' ', '<')}", 39)
    l1 = pad(doc_code, 2) + pad(issuer, 3) + name
    n = pad(number, 9)
    pers = pad(personal, 14)
    pcd = check_digit(pers) if personal else "<"
    l2 = n + check_digit(n) + pad(nationality, 3) + birth + check_digit(birth) + sex + expiry + check_digit(expiry) + pers + pcd
    comp = l2[0:10] + l2[13:20] + l2[21:43]
    return l1, l2 + check_digit(comp)


def build_td1(doc_code, issuer, number, birth, sex, expiry, nationality, last, first, opt1="", opt2=""):
    def pad(s, n):
        return (s + "<" * n)[:n]
    if len(number) > 9:
        head, tail = number[:9], number[9:]
        l1 = pad(doc_code, 2) + pad(issuer, 3) + head + "<" + pad(tail + check_digit(number) + opt1, 15)
    else:
        n = pad(number, 9)
        l1 = pad(doc_code, 2) + pad(issuer, 3) + n + check_digit(n) + pad(opt1, 15)
    l2 = birth + check_digit(birth) + sex + expiry + check_digit(expiry) + pad(nationality, 3) + pad(opt2, 11)
    comp = l1[5:30] + l2[0:7] + l2[8:15] + l2[18:29]
    l2 += check_digit(comp)
    l3 = pad(f"{last.replace(' ', '<')}<<{first.replace(' ', '<')}", 30)
    return l1, l2, l3
