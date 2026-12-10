# Hotel Desk versions

Each version says how to install it. The UPDATE zip works on a computer that already has the program; the Setup
file installs or updates.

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
