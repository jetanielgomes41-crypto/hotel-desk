"""What is connected to this computer, and reading documents from it.

How each kind of device reaches the program:
- MRZ / passport scanners in keyboard mode (most of them, also the ones built into kiosks): they type the MRZ.
  The browser page catches the fast typing and sends it to /api/id/mrz. Nothing to install.
- Barcode / QR scanners in keyboard mode: same, used for reservation codes on a guest's phone.
- Smart card and NFC readers (PC/SC, e.g. ACS ACR1252U, ACR1552U, Identiv uTrust, readers built into kiosks):
  listed here with pyscard. They see the chip of the Cartão de Cidadão (contact or contactless), of passports and
  of residence permits. Reading the chip's data needs the access key: the MRZ (BAC) or the CAN printed on the card
  (PACE). The Cartão de Cidadão's address needs the citizen's PIN. See chip_plan().
- Cameras: a phone or tablet takes a photo of the document page; the MRZ is read from the photo here (OCR).
- Screens: the window can open a guest display on a second screen (HDMI, USB-C, DisplayPort: the operating system
  shows them all the same way, as screens with a size; the cable type cannot be read and does not matter).
"""
import io
import os
import re
import sys

import mrz

# PC/SC readers report contactless cards with a made-up ATR that starts 3B 8x 80 01. That is enough to tell a
# contactless card (passport, new CC, NFC key card, bank card) from a contact chip; it never identifies the document.


def pcsc_readers():
    """List of {'name', 'card': bool, 'atr', 'hint'}; [] with a note when pyscard or the PC/SC service is missing."""
    try:
        from smartcard.System import readers
    except Exception:
        return {"available": False, "note": "pyscard_missing", "readers": []}
    out = []
    try:
        rs = readers()
    except Exception as e:
        return {"available": False, "note": "pcsc_service: " + type(e).__name__, "readers": []}
    for r in rs:
        item = {"name": str(r), "card": False, "atr": "", "hint": ""}
        try:
            con = r.createConnection()
            con.connect()
            atr = "".join(f"{b:02X}" for b in con.getATR())
            item.update(card=True, atr=atr, hint=atr_hint(atr))
            con.disconnect()
        except Exception:
            pass
        out.append(item)
    return {"available": True, "note": "", "readers": out}


def read_card_uid(timeout=15):
    """Waits for a card on any contactless reader and returns its UID as hex (staff badge, MIFARE card, hotel key
    card). Passports and new ID cards give a random UID on every read, so they can never be used as a badge."""
    import time as _t
    try:
        from smartcard.System import readers
    except Exception:
        raise RuntimeError("pyscard_missing")
    end = _t.time() + timeout
    while _t.time() < end:
        try:
            rs = readers()
        except Exception:
            raise RuntimeError("pcsc_service")
        if not rs:
            raise RuntimeError("no_reader")
        for r in rs:
            try:
                c = r.createConnection()
                c.connect()
                data, sw1, sw2 = c.transmit([0xFF, 0xCA, 0x00, 0x00, 0x00])     # PC/SC "get data": card UID
                c.disconnect()
                if sw1 == 0x90 and data:
                    return "".join(f"{b:02X}" for b in data)
            except Exception:
                continue
        _t.sleep(0.4)
    raise RuntimeError("no_card")


def badge_hash(uid):
    """Only a hash of the badge is stored, never the UID itself."""
    import hashlib
    return hashlib.sha256(("hotel-desk-badge:" + (uid or "").upper()).encode()).hexdigest()


def atr_hint(atr):
    a = (atr or "").upper()
    if re.match(r"3B8[0-9A-F]8001", a):
        return "contactless"
    if a.startswith("3B") or a.startswith("3F"):
        return "contact"
    return ""


def chip_plan(doc):
    """What the chip of this document needs, so the screen can say it plainly."""
    t, nat = doc.get("doc_type"), doc.get("issuer")
    if t == "passport":
        return {"key": "MRZ", "protocol": "BAC or PACE", "reads": "name, dates, nationality, photo",
                "note": "Any PC/SC NFC reader works. The program needs the eMRTD module (next version)."}
    if t == "id_card" and nat == "PRT":
        return {"key": "CAN (6 digits on the front) or contact chip", "protocol": "PACE (contactless) / IAS (contact)",
                "reads": "identity without PIN, address only with the citizen's address PIN",
                "note": "Read through the official Autenticação.gov middleware (installed on the reception computer)."}
    if t in ("id_card", "residence_permit"):
        return {"key": "CAN printed on the card", "protocol": "PACE", "reads": "name, dates, nationality, photo",
                "note": "EU cards issued since August 2021 carry the same chip as passports."}
    return {"key": "", "protocol": "", "reads": "", "note": "No chip expected for this document."}


def ocr_available():
    try:
        import rapidocr_onnxruntime  # noqa: F401
        return True
    except Exception:
        return False


_OCR = {"engine": None}


def mrz_from_image(raw):
    """Reads the MRZ from a photo or scan. Tries the bottom of the picture first (where the MRZ is),
    then the whole picture, then rotated. Returns the parsed MRZ or {'ok': False, 'error': ...}."""
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return {"ok": False, "error": "no_pillow"}
    if not ocr_available():
        return {"ok": False, "error": "no_ocr"}
    try:
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("L")
    except Exception:
        return {"ok": False, "error": "not_image"}
    if max(im.size) > 2200:
        im.thumbnail((2200, 2200))
    if _OCR["engine"] is None:
        from rapidocr_onnxruntime import RapidOCR
        _OCR["engine"] = RapidOCR()
    best = None
    for angle in (0, 180, 90, 270):
        img = im.rotate(angle, expand=True) if angle else im
        w, h = img.size
        for crop in ((0, int(h * 0.55), w, h), (0, 0, w, h)):
            part = img.crop(crop)
            buf = io.BytesIO()
            part.save(buf, "PNG")
            try:
                res, _ = _OCR["engine"](buf.getvalue())
            except Exception:
                res = None
            if not res:
                continue
            lines = [r[1] for r in sorted(res, key=lambda r: (r[0][0][1], r[0][0][0]))]
            cand = [ln for ln in lines if "<" in ln or len(re.sub(r"\s", "", ln)) >= 28]
            text = "\n".join(cand)
            d = mrz.parse(text)
            if d.get("ok"):
                if d["valid_checksums"]:
                    return d
                best = best or d
    return best or {"ok": False, "error": "mrz_not_found"}


def screens():
    """Screens attached to this computer (the reception window can put a guest display on another one)."""
    try:
        import webview
        return [{"index": i, "width": s.width, "height": s.height, "x": getattr(s, "x", 0), "y": getattr(s, "y", 0)}
                for i, s in enumerate(webview.screens)]
    except Exception:
        return []


def summary():
    return {"pcsc": pcsc_readers(), "ocr": ocr_available(), "screens": screens(), "platform": sys.platform}
