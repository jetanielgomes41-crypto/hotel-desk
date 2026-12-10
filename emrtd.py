"""Reading the chip of passports and residence permits (eMRTD, ICAO 9303) with any PC/SC NFC reader.

The chip is locked with a key made from the MRZ (document number, birth date, expiry): Basic Access Control (BAC).
So the document is first read through its MRZ (scanner, photo or typed), then placed on the NFC reader.
What it gives: the MRZ stored in the chip (compared with the printed one: a mismatch means a forged or altered
document) and the photo of the holder.

Not yet: PACE (needed by the new Portuguese Cartão de Cidadão and some newer passports that refuse BAC) and the
signature check of the chip data (Passive Authentication, needs the countries' certificate lists).
Crypto follows ICAO 9303 part 11; the test file checks it against the standard's own worked example.
"""
import hashlib
import io
import os

try:
    from Crypto.Cipher import DES, DES3
except ImportError:                      # pycryptodome missing: chip reading is off, the rest of the program works
    DES = DES3 = None

AID_MRTD = bytes.fromhex("A0000002471001")


class ChipError(Exception):
    pass


# ------------------------------------------------------------------ key derivation and crypto

def mrz_information(doc_number, birth_yymmdd, expiry_yymmdd):
    from mrz import check_digit
    n = (doc_number + "<" * 9)[:9] if len(doc_number) <= 9 else doc_number
    return f"{n}{check_digit(n)}{birth_yymmdd}{check_digit(birth_yymmdd)}{expiry_yymmdd}{check_digit(expiry_yymmdd)}"


def _parity(key):
    out = bytearray()
    for b in key:
        b &= 0xFE
        out.append(b | (bin(b).count("1") % 2 == 0))
    return bytes(out)


def kdf(seed, counter):
    h = hashlib.sha1(seed + counter.to_bytes(4, "big")).digest()
    return _parity(h[:16])


def seed_from_mrz(info):
    return hashlib.sha1(info.encode()).digest()[:16]


def pad(data):
    data = data + b"\x80"
    return data + b"\x00" * ((8 - len(data) % 8) % 8)


def unpad(data):
    i = data.rstrip(b"\x00")
    if not i.endswith(b"\x80"):
        raise ChipError("bad_padding")
    return i[:-1]


def enc3(key, data):
    return DES3.new(key, DES3.MODE_CBC, iv=b"\x00" * 8).encrypt(data)


def dec3(key, data):
    return DES3.new(key, DES3.MODE_CBC, iv=b"\x00" * 8).decrypt(data)


def retail_mac(key, data):
    """ISO 9797-1 MAC algorithm 3 with DES; data must already be padded."""
    ka, kb = key[:8], key[8:16]
    y = DES.new(ka, DES.MODE_CBC, iv=b"\x00" * 8).encrypt(data)[-8:]
    y = DES.new(kb, DES.MODE_ECB).decrypt(y)
    return DES.new(ka, DES.MODE_ECB).encrypt(y)


def _inc(ssc):
    return (int.from_bytes(ssc, "big") + 1).to_bytes(8, "big")


def _len(n):
    if n < 0x80:
        return bytes([n])
    if n < 0x100:
        return bytes([0x81, n])
    return bytes([0x82]) + n.to_bytes(2, "big")


def _tlv(data, i=0):
    """Returns (tag bytes, value, next index)."""
    t = data[i:i + 1]
    i += 1
    if t[0] & 0x1F == 0x1F:
        while data[i] & 0x80:
            t += data[i:i + 1]
            i += 1
        t += data[i:i + 1]
        i += 1
    ln = data[i]
    i += 1
    if ln & 0x80:
        nb = ln & 0x7F
        ln = int.from_bytes(data[i:i + nb], "big")
        i += nb
    return t, data[i:i + ln], i + ln


# ------------------------------------------------------------------ BAC and secure messaging

class Session:
    def __init__(self, transmit):
        """transmit(apdu bytes) -> (response data bytes, sw1, sw2)."""
        self.tx = transmit
        self.ks_enc = self.ks_mac = self.ssc = None

    def plain(self, apdu):
        data, sw1, sw2 = self.tx(apdu)
        return bytes(data), sw1, sw2

    def bac(self, info, rnd_ifd=None, k_ifd=None):
        if DES3 is None:
            raise ChipError("no_crypto")
        seed = seed_from_mrz(info)
        k_enc, k_mac = kdf(seed, 1), kdf(seed, 2)
        rnd_ic, sw1, sw2 = self.plain(bytes.fromhex("0084000008"))
        if (sw1, sw2) != (0x90, 0x00) or len(rnd_ic) != 8:
            raise ChipError("no_challenge")
        rnd_ifd = rnd_ifd or os.urandom(8)
        k_ifd = k_ifd or os.urandom(16)
        e_ifd = enc3(k_enc, rnd_ifd + rnd_ic + k_ifd)
        m_ifd = retail_mac(k_mac, pad(e_ifd))
        resp, sw1, sw2 = self.plain(bytes.fromhex("0082000028") + e_ifd + m_ifd + b"\x28")
        if (sw1, sw2) != (0x90, 0x00) or len(resp) != 40:
            raise ChipError("bac_refused")             # wrong MRZ key, or the chip needs PACE
        if retail_mac(k_mac, pad(resp[:32])) != resp[32:]:
            raise ChipError("bac_mac")
        r = dec3(k_enc, resp[:32])
        if r[8:16] != rnd_ifd:
            raise ChipError("bac_mismatch")
        k_ic = r[16:32]
        s_seed = bytes(a ^ b for a, b in zip(k_ifd, k_ic))
        self.ks_enc, self.ks_mac = kdf(s_seed, 1), kdf(s_seed, 2)
        self.ssc = rnd_ic[4:] + rnd_ifd[4:]
        return True

    def protect(self, cla, ins, p1, p2, data=b"", le=None):
        header = bytes([cla | 0x0C, ins, p1, p2])
        do87 = b""
        if data:
            enc = enc3(self.ks_enc, pad(data))
            do87 = b"\x87" + _len(len(enc) + 1) + b"\x01" + enc
        do97 = b"\x97\x01" + bytes([le]) if le is not None else b""
        self.ssc = _inc(self.ssc)
        mac = retail_mac(self.ks_mac, pad(self.ssc + pad(header) + do87 + do97))
        body = do87 + do97 + b"\x8e\x08" + mac
        return header + bytes([len(body)]) + body + b"\x00"

    def unprotect(self, resp, sw1, sw2):
        self.ssc = _inc(self.ssc)
        i, do87, do99, mac = 0, b"", b"", b""
        raw87 = raw99 = b""
        while i < len(resp):
            start = i
            t, v, i = _tlv(resp, i)
            if t == b"\x87":
                do87, raw87 = v, resp[start:i]
            elif t == b"\x99":
                do99, raw99 = v, resp[start:i]
            elif t == b"\x8e":
                mac = v
        if mac and retail_mac(self.ks_mac, pad(self.ssc + raw87 + raw99)) != mac:
            raise ChipError("sm_mac")
        sw = do99 or bytes([sw1, sw2])
        data = unpad(dec3(self.ks_enc, do87[1:])) if do87 else b""
        return data, sw[0], sw[1]

    def cmd(self, cla, ins, p1, p2, data=b"", le=None):
        r, sw1, sw2 = self.plain(self.protect(cla, ins, p1, p2, data, le))
        if (sw1, sw2) not in ((0x90, 0x00), (0x62, 0x82)) and not r:
            raise ChipError(f"sw_{sw1:02x}{sw2:02x}")
        return self.unprotect(r, sw1, sw2)

    def read_file(self, fid):
        d, sw1, sw2 = self.cmd(0x00, 0xA4, 0x02, 0x0C, fid)
        if (sw1, sw2) != (0x90, 0x00):
            raise ChipError("no_file")
        head, _, _ = self.cmd(0x00, 0xB0, 0, 0, le=4)
        if len(head) < 2:
            raise ChipError("empty_file")
        ln = head[1]                         # total = tag + length bytes + value
        if ln & 0x80:
            nb = ln & 0x7F
            total = 2 + nb + int.from_bytes(head[2:2 + nb], "big")
        else:
            total = 2 + ln
        data = b""
        while len(data) < total:
            n = min(0xE0, total - len(data))
            off = len(data)
            chunk, sw1, sw2 = self.cmd(0x00, 0xB0, off >> 8, off & 0xFF, le=n)
            if not chunk:
                break
            data += chunk
        return data


def parse_dg1(data):
    _, v, _ = _tlv(data)
    i = 0
    while i < len(v):
        t, val, i = _tlv(v, i)
        if t == b"\x5f\x1f":
            text = val.decode("ascii", "replace")
            if len(text) == 88:
                return text[:44] + "\n" + text[44:]
            if len(text) == 90:
                return "\n".join(text[k:k + 30] for k in (0, 30, 60))
            if len(text) == 72:
                return text[:36] + "\n" + text[36:]
            return text
    raise ChipError("dg1_without_mrz")


def photo_from_dg2(data):
    """The face image inside DG2 (JPEG or JPEG 2000), returned as JPEG bytes for the screen."""
    for magic in (b"\x00\x00\x00\x0cjP  ", b"\xff\x4f\xff\x51", b"\xff\xd8\xff"):
        k = data.find(magic)
        if k >= 0:
            raw = data[k:]
            if magic == b"\xff\xd8\xff":
                return raw
            try:
                from PIL import Image
                im = Image.open(io.BytesIO(raw)).convert("RGB")
                out = io.BytesIO()
                im.save(out, "JPEG", quality=85)
                return out.getvalue()
            except Exception:
                return None
    return None


# ------------------------------------------------------------------ the reader

def bac_key_from_fields(doc_number, birth_iso, expiry_iso):
    """BAC key from the data already saved for a guest (document number, birth date, expiry)."""
    b = birth_iso[2:4] + birth_iso[5:7] + birth_iso[8:10]
    e = expiry_iso[2:4] + expiry_iso[5:7] + expiry_iso[8:10]
    return mrz_information(doc_number, b, e)


def bac_key_from_mrz(mrz_text):
    import mrz as mrzmod
    d = mrzmod.parse(mrz_text)
    if not d.get("ok") or not d.get("valid_checksums"):
        raise ChipError("mrz_needed")
    lines = d["mrz"].split("\n")
    if d["format"] == "TD1":
        birth, exp = lines[1][0:6], lines[1][8:14]
    else:
        birth, exp = lines[1][13:19], lines[1][21:27]
    return mrz_information(d["doc_number"], birth, exp), d


def read_chip(info, reader_index=0, want_photo=True):
    """Reads the chip of the document lying on the NFC reader. Returns {'chip_mrz', 'chip', 'photo'}."""
    try:
        from smartcard.System import readers
    except ImportError:
        raise ChipError("pyscard_missing")
    try:
        rs = readers()
    except Exception:
        raise ChipError("no_reader")
    if not rs:
        raise ChipError("no_reader")
    con = rs[min(reader_index, len(rs) - 1)].createConnection()
    try:
        con.connect()
    except Exception:
        raise ChipError("no_card_on_reader")

    def tx(apdu):
        data, sw1, sw2 = con.transmit(list(apdu))
        return bytes(data), sw1, sw2

    try:
        s = Session(tx)
        _, sw1, sw2 = s.plain(bytes.fromhex("00A4040C07") + AID_MRTD)
        if (sw1, sw2) != (0x90, 0x00):
            raise ChipError("not_a_travel_document")
        s.bac(info)
        chip_mrz = parse_dg1(s.read_file(b"\x01\x01"))
        photo = None
        if want_photo:
            try:
                photo = photo_from_dg2(s.read_file(b"\x01\x02"))
            except ChipError:
                photo = None
    finally:
        try:
            con.disconnect()
        except Exception:
            pass
    import mrz as mrzmod
    return {"chip_mrz": chip_mrz, "chip": mrzmod.parse(chip_mrz), "photo": photo}


def read_document(mrz_text, reader_index=0, want_photo=True):
    """Chip read with the printed MRZ as key; says whether the chip agrees with the printed page."""
    info, printed = bac_key_from_mrz(mrz_text)
    r = read_chip(info, reader_index, want_photo)
    r["ok"] = True
    r["matches"] = r["chip_mrz"].replace("\n", "") == printed["mrz"].replace("\n", "")
    return r
