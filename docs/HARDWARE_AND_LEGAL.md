# Hotel Desk: hardware and legal notes (December 2026)

Written for Jett and the hotel. Check the legal points with a lawyer or the data protection officer before go-live.

## Screens and devices

The program does not care whether a screen arrives by HDMI, USB-C or DisplayPort: the operating system shows them all
as screens with a size. What matters is the size and whether it is a touch screen.

- Reception computer: Windows, wired to the network. It is the server: if it is off, phones and the kiosk stop.
- Second screen at the desk (guest display): any monitor, ideally touch, for consents and the signature.
  Settings > Devices, or "Show to guest" > open window.
- Kiosk: a touch tablet or touch PC in a stand, paired as "Kiosk", browser in full screen (Windows Assigned Access
  or Edge kiosk mode).
- Staff phones: any phone with a browser, paired as "Staff phone". Housekeeping see rooms, lists and requests only.
- Browsers allow the live camera only on HTTPS. On the hotel network (HTTP) photos are taken with the phone's camera
  app through the upload button, which works everywhere.

## Reading documents

| What | Works with | Notes |
|---|---|---|
| MRZ (all passports, Cartão de Cidadão, EU ID cards, residence permits) | Any MRZ / passport scanner in keyboard mode, or a photo | Already built. Check digits verified. This covers 100% of the documents a hotel sees |
| Passport chip (eMRTD) | Any PC/SC NFC reader (e.g. ACS ACR1252U, ACR1552U, Identiv uTrust) | Needs the MRZ as key (BAC/PACE). Not built yet: next version, with a reader and passports to test |
| New Cartão de Cidadão (since June 2024), contactless | PC/SC NFC reader + the 6-digit CAN printed on the card | Address needs the citizen's PIN. Official middleware: Autenticação.gov |
| Older Cartão de Cidadão, contact chip | Smart card reader | Through the Autenticação.gov middleware |
| Hologram / UV checks | Dedicated document readers (Regula, Thales, Desko) with their own SDK | Only these devices check the physical security features. A normal scanner cannot |

A combined device such as ACS AIR60U reads the MRZ and the passport chip in one go (USB-C, PC/SC).

## Door locks

Each room can use its own system; the hotel default is set in Settings > Door locks. All codes (guest, staff,
cleaning, master) are listed on the Doors screen with battery and connection of each lock.

- Manual: the program makes a code valid for the stay; staff set it on the lock or hand a key/card.
- TTLock / TTHotel: passcodes with start/end time and phone eKeys in the TTLock app, through the TTLock cloud
  (open.ttlock.com) and a gateway near the locks. Many locks sold in Portugal under other names run on TTLock.
- Nuki: keypad codes through the Nuki Web API. Needs the Nuki Keypad and a Bridge or a Wi-Fi Nuki.
- igloohome: algoPIN codes through the iglooaccess API (client credentials). The lock needs no Wi-Fi. igloohome makes
  the code. Without an igloohome Bridge a code cannot be cancelled before its end time: early departure leaves it valid
  until the booked check-out, and the program says so in a task. igloohome charges a monthly API fee per device.
- Tuya / Smart Life: temporary passwords through the Tuya cloud (developer project linked to the hotel's Smart Life
  account). Support depends on the lock model.
- Seam: one paid API for Salto KS, Yale, Tedee, dormakaba Oracode, Schlage, Lockly and others.
- Hotel RFID card systems with card encoders (Salto Space, ASSA ABLOY Vostio, dormakaba Ambiance): only through Seam
  or the vendor's partner programme.

None of the cloud providers has been run on real locks yet; each follows the brand's published API. A code that does
not reach a lock is still shown and becomes a task to set it by hand.

## Cards

The program never stores a card number, expiry or security code. Holding raw card numbers puts the hotel's whole
network inside PCI DSS. Guarantees are pre-authorisations made on the terminal; the program keeps the reference,
last 4 digits, amount, expiry and the guest's consent to charges after departure. Charging later (minibar found at
inspection, damage) uses that pre-authorisation, or a provider token (Stripe, Adyen) with the consent on file.

## Legal (Portugal)

- SIBA: foreign guests (minors included) are reported within 3 working days of entry at siba.ssi.gov.pt (file upload,
  form, or webservice). Portuguese guests are not reported. SIBA keeps the data 1 year after departure.
- Copy of the Cartão de Cidadão: Lei 7/2007, art. 5: no copy or scan without the holder's consent. The program refuses
  to store a copy unless the consent box is ticked, and the kiosk never stores one.
- Folio: documents that are not invoices must say so ("Este documento não serve de fatura"). The invoice comes from
  the AT-certified program.
- Retention: proposed defaults, to be confirmed by the hotel's lawyer: document copies 30 days after departure,
  guest record 3 years after the last stay, signatures and damage photos 3 years, audit log 3 years. A stay under
  legal hold (dispute, claim) is never cleaned up.
- Tourist tax: set per municipality in Settings (off by default).
