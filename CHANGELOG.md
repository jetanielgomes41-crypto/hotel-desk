# Hotel Desk versions

Each version says how to install it. The UPDATE zip works on a computer that already has the program; the Setup
file installs or updates.

## V0.2.0
Main: planning, payments made clear, passport chip, full reports
Connecting a phone or tablet: a QR code on the reception screen opens the page with the code already filled in.
The Setup offers to open the program by itself when Windows starts.
Room check: damage photos can be taken from the phone in the room; they show in the stay.
Backups can be restored from Settings > Data and privacy; the current data is kept aside, never deleted.
Guest form (administrator): export or erase a guest's data on request (GDPR).
Install with the Setup (new libraries for the chip reader and QR codes); the UPDATE zip works but leaves those two off.
- Requests fixed: one form with a searchable list of occupied rooms and of items, quantity buttons and a note; a clear message when no guest is in the hotel
- SIBA from the booking on: a foreign guest appears as "Previsto" as soon as he is on a booking and becomes "Por enviar" at check-in, with the deadline; Portuguese guests never appear; cancelled bookings drop out. Nationality, document country and residence are picked from a list of all countries by name
- Payments tab rebuilt: Receive payment (card on the bank terminal, cash, MB WAY, Multibanco, transfer, each with short instructions), Card guarantee with the 3 terminal steps, Refund, and an MB WAY / Multibanco / card payment link shown as a QR code (Stripe)
- Passport and residence permit chip read on any PC/SC NFC reader (BAC, ICAO 9303): photo shown for the comparison, chip data checked against the document; not stored
- New Planning screen: rooms by days, click a booking to open it or an empty day to book
- Reports: occupancy per day, average price per night, revenue per available room, revenue by type and by room, payments by method, daily takings, booking sources, stay length, booking lead, nationalities, tourist tax, SIBA late, amounts owed; Excel export
- Early departure: departure moved to today, unused nights removed or charged, then the normal check-out
- Hotel logo (Settings > Hotel): on the left of every printed document with the hotel's details on the right, and on the kiosk
- Printing opens a preview with its own Print button (the bill printed blank from the program's window)
- Settings > Readers and screens: a test box for each device (document/QR reader, chip and NFC readers, chip reading, photo reading, screens)
- Layout check now also catches untranslated texts

## V0.1.1
Main: neat layout on every screen size
- Text and controls follow the size of the display: 14 px on a 1280 laptop, about 16 px on Full HD, 18 px on QHD; the kiosk and guest screen scale with the touch screen
- Buttons, tabs and labels stay on one line; tables scroll inside their own box on narrow screens instead of squeezing the text
- Phones get a bottom bar with 4 screens and "More" for the rest
- Kiosk header, language buttons and checkboxes sized for touch screens of any size
- The window always opens maximized and never larger than the screen it is on
- Every build now opens all screens at 10 display sizes (laptop to QHD, tablet, phone, portrait kiosk) and stops if anything wraps, overlaps, is cut or leaves its box

## V0.1.0
Main: first build
- One program on the reception computer; phones, tablets, the kiosk and the guest screen open it over the hotel network after pairing with a 6-digit code
- Rooms, room types, standard equipment and minibar per type or per room, price list with Excel export and import
- Bookings, check-in, check-out, room move, cancel and no-show, with blocking problems and warnings that staff must accept one by one
- Documents read from the MRZ: passports, Cartão de Cidadão, EU identity cards, residence permits. MRZ scanners in keyboard mode, typed or pasted MRZ, or a photo (OCR). Every check digit is verified
- Door access: codes made by the program (manual), TTLock and Nuki adapters (not yet tested on real locks)
- Card guarantees without card numbers: pre-authorisation reference, last 4 digits, consent for charges after departure. Manual bank terminal or Stripe Terminal (not yet tested on a real account)
- Room checklist at check-in, check-out and after departure: differences become charges with their source
- Requests during the stay: loaned items are counted back at check-out, services and food are charged when delivered
- Folio printed with "Este documento não serve de fatura" and CSV export for the certified invoicing program, with a field for the invoice number
- SIBA: deadline of 3 working days, XML file for the portal, webservice sending when the hotel has its access key
- Data: automatic clean-up of document copies, signatures and old guest records, legal hold per stay, guest data export and erasure, daily backup
- Self check-in and check-out kiosk (PT, EN, FR, ES), guest display with signature for a second screen
