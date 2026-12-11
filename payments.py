"""Card guarantees and payments without ever keeping a card number in this program.

The rule: the card number, expiry date and security code never touch Hotel Desk. They stay in the payment terminal
and with the payment provider, who are certified for it (PCI DSS). What the hotel keeps is what it needs to charge
later and to prove it was allowed to: the pre-authorisation reference, amount, brand, last 4 digits, the guest's
signed consent for charges after departure, and the dates.

Providers:
- manual   The hotel's bank terminal (TPA) is not connected. Staff make the pre-authorisation on the terminal and
           type its authorisation code and amount here. At check-out, the capture or release is done on the
           terminal and recorded here. Works today with any bank.
- stripe   Stripe Terminal (available in Portugal and Switzerland): the program sends the amount to the card reader,
           the guest taps or inserts the card, and the program gets back a reference it can capture, increase
           (incremental authorisation, if the card network allows) or cancel. Not yet run against a real account.
Others with the same shape: Adyen, Viva.com, SIBS (needs a contract), Revolut Terminal.
"""
import json
import re
import urllib.error
import urllib.parse
import urllib.request

import core


class PaymentError(Exception):
    pass


CARD_LIKE = re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)")


def luhn_ok(digits):
    total = 0
    for i, c in enumerate(reversed(digits)):
        n = int(c)
        if i % 2:
            n *= 2
            n -= 9 if n > 9 else 0
        total += n
    return total % 10 == 0


def refuse_card_numbers(*texts):
    """Any free text that holds a full card number (13 to 19 digits passing the card check digit) is refused,
    so nobody can paste one into a note. Phone numbers and NIFs are not caught."""
    for t in texts:
        for m in CARD_LIKE.finditer(str(t or "")):
            d = re.sub(r"\D", "", m.group(0))
            if 13 <= len(d) <= 19 and luhn_ok(d):
                raise PaymentError("card_number_not_allowed")


def last4(v):
    d = re.sub(r"\D", "", str(v or ""))
    if len(d) > 4:
        raise PaymentError("only_last_4")
    return d


def balance(con, stay_id):
    """Folio: charges minus payments. Pre-authorisations are guarantees, not payments, and are listed apart."""
    charges = sum(core.line_total(r["qty"], r["unit_cents"]) for r in con.execute(
        "SELECT qty, unit_cents FROM charges WHERE stay_id=? AND voided IS NULL", (stay_id,)))
    paid = 0
    for r in con.execute("SELECT kind, amount_cents FROM payments WHERE stay_id=? AND status='done'", (stay_id,)):
        if r["kind"] in ("payment", "capture"):
            paid += r["amount_cents"]
        elif r["kind"] == "refund":
            paid -= r["amount_cents"]
    held = sum(r["amount_cents"] for r in con.execute(
        "SELECT amount_cents FROM payments WHERE stay_id=? AND kind='preauth' AND status='held'", (stay_id,)))
    return {"charges": charges, "paid": paid, "due": charges - paid, "held": held}


# ------------------------------------------------------------------ Stripe Terminal

class Stripe:
    API = "https://api.stripe.com/v1"

    def __init__(self, s, reader=None):
        self.key, self.reader = s.get("stripe_secret"), reader or s.get("stripe_reader")
        self.cur = (s.get("currency") or "EUR").lower()
        if not self.key or not self.reader:
            raise PaymentError("stripe_not_configured")

    def _call(self, method, path, data=None):
        body = urllib.parse.urlencode(data or {}, doseq=True).encode() if data is not None else None
        req = urllib.request.Request(self.API + path, data=body, method=method,
                                     headers={"Authorization": "Bearer " + self.key})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read()).get("error", {}).get("message", "")
            except ValueError:
                msg = ""
            raise PaymentError(f"stripe {e.code}: {msg}")
        except (urllib.error.URLError, OSError) as e:
            raise PaymentError("offline: " + str(e)[:100])

    def preauth(self, amount_cents, stay_code):
        pi = self._call("POST", "/payment_intents", {
            "amount": amount_cents, "currency": self.cur, "payment_method_types[]": "card_present",
            "capture_method": "manual", "description": f"Guarantee {stay_code}",
            "payment_method_options[card_present][request_incremental_authorization_support]": "true",
            "payment_method_options[card_present][request_extended_authorization]": "true",
            "metadata[stay]": stay_code})
        self._call("POST", f"/terminal/readers/{self.reader}/process_payment_intent", {"payment_intent": pi["id"]})
        return {"provider_ref": pi["id"], "status": "waiting_card"}

    def sale(self, amount_cents, stay_code):
        """A normal payment on the reader (the kiosk's reader at self check-out): charged at once, nothing held."""
        pi = self._call("POST", "/payment_intents", {
            "amount": amount_cents, "currency": self.cur, "payment_method_types[]": "card_present",
            "capture_method": "automatic", "description": f"Check-out {stay_code}", "metadata[stay]": stay_code})
        self._call("POST", f"/terminal/readers/{self.reader}/process_payment_intent", {"payment_intent": pi["id"]})
        return {"provider_ref": pi["id"], "status": "waiting_card"}

    def cancel_reader(self):
        try:
            self._call("POST", f"/terminal/readers/{self.reader}/cancel_action")
        except PaymentError:
            pass

    def status(self, ref):
        pi = self._call("GET", f"/payment_intents/{ref}")
        card = {}
        try:
            card = pi["latest_charge"] and self._call("GET", f"/charges/{pi['latest_charge']}")["payment_method_details"]["card_present"]
        except (PaymentError, KeyError, TypeError):
            card = {}
        return {"status": pi["status"], "amount": pi.get("amount_capturable") or pi.get("amount"),
                "brand": (card or {}).get("brand", ""), "last4": (card or {}).get("last4", ""),
                "capture_before": (card or {}).get("capture_before")}

    def increment(self, ref, new_total_cents):
        self._call("POST", f"/payment_intents/{ref}/increment_authorization", {"amount": new_total_cents})

    def capture(self, ref, amount_cents):
        return self._call("POST", f"/payment_intents/{ref}/capture", {"amount_to_capture": amount_cents})

    def cancel(self, ref):
        return self._call("POST", f"/payment_intents/{ref}/cancel")


class StripeLink:
    """Payment link for MB WAY, Multibanco and card (Stripe Checkout). The guest opens it on his phone (QR code on
    the screen, or sent by email/WhatsApp) and pays there. No card machine needed. Not for guarantees: MB WAY and
    Multibanco cannot be held and charged later."""
    API = "https://api.stripe.com/v1"

    def __init__(self, s):
        self.key = s.get("stripe_secret")
        if not self.key:
            raise PaymentError("stripe_not_configured")

    def _call(self, method, path, data=None):
        return Stripe._call(self, method, path, data)

    def create(self, amount_cents, stay_code, description, email=""):
        data = {"mode": "payment", "success_url": "https://checkout.stripe.com/success", "cancel_url": "https://checkout.stripe.com/cancel",
                "line_items[0][price_data][currency]": "eur", "line_items[0][price_data][unit_amount]": amount_cents,
                "line_items[0][price_data][product_data][name]": description[:120], "line_items[0][quantity]": 1,
                "payment_method_types[0]": "card", "payment_method_types[1]": "mb_way",
                "payment_method_types[2]": "multibanco", "metadata[stay]": stay_code, "client_reference_id": stay_code}
        if email:
            data["customer_email"] = email
        r = self._call("POST", "/checkout/sessions", data)
        return {"provider_ref": r["id"], "url": r["url"]}

    def status(self, ref):
        r = self._call("GET", f"/checkout/sessions/{ref}")
        return {"paid": r.get("payment_status") == "paid", "status": r.get("status"), "payment_status": r.get("payment_status"),
                "amount": r.get("amount_total")}


def provider(s):
    if (s.get("payment_provider") or "manual") == "stripe":
        return Stripe(s)
    return None


def kiosk_reader(s):
    """The card reader next to the kiosk (Stripe), if the hotel has one and switched it on."""
    if not s.get("kiosk_pay_reader"):
        return None
    reader = s.get("stripe_kiosk_reader") or s.get("stripe_reader")
    if not (s.get("stripe_secret") and reader):
        return None
    return Stripe(s, reader=reader)
