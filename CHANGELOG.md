# Hotel Desk versions

Each version says how to install it. The UPDATE zip works on a computer that already has the program; the Setup
file installs or updates.



## V0.3.0 – Menus and tidy pages, as in Production Studio

Install: UPDATE zip over V0.2.0 to V0.2.3, or the Setup file.

Menus
- One menu system everywhere: a "Mais" button, a right click, or press and hold on a touch screen. Submenus open in place. Escape closes the menu, or else the top window.
- Booking window: the main action stays visible (Check-in or Check-out, Editar, Nova chave). Room move, early departure, show to guest, print, export, cancel, no-show and delete are in "Mais". A right click on the booking's header opens the same menu.
- Every list row: a right click shows that row's own buttons (Open, Done, Revoke, Remove...).
- Rooms: right click a room for housekeeping status, the stay, the room list, a new request or a new booking in that room. Filters: all, to clean, free, occupied, out of order.
- Planning: right click a booking for open, check-in or check-out, edit, room move, print; right click an empty day for a new booking there.
- Price list, SIBA: secondary actions (Excel export and import, XML file, mark as sent, SIBA portal) moved into "Mais".

Pages
- Settings: a left menu in four groups, one section at a time (a drop-down list on a phone). "Reception and email" is split into Reception hours, Email and Booking platforms. Kiosk options have their own section (they were spread over Hotel and Payments). VAT and tourist tax, and the hotel terms, have their own sections.
- Reports: a left menu (Overview, Revenue, Sources and guests, Money and debts, Duties, Damage, Deleted bookings) instead of one long page. Dates only show for a custom period and load by themselves.
- Doors: "Verificar fechaduras" moved into the Fechaduras tab, where the results are.
- Bookings: quick views (all, arriving today, in house, leaving today) and the no-show status in the filter.
- Price list: search and "show inactive".
- Action log: readable action names, search and a filter by person.
- The screen behind a booking window is drawn again when the window closes after a change.

Fixes
- A booking in Deleted could still take charges, payments, keys and status changes. It is now read only until restored.
- SIBA: "XML file" with nothing ticked made an empty file. It now takes every pending bulletin.
- A room with its own equipment list showed the box unticked, and there was no way back to the room type's list.
- About 30 error messages showed a code instead of words. A wrong number in Settings now names the field as the screen shows it and puts the cursor there.
- Phone: the "Mais" button at the bottom had no text; the Today figures are two by two; booking dates fit the screen.

## V0.2.3 – Delete bookings with manager approval

Install: UPDATE zip over V0.2.0, V0.2.1 or V0.2.2, or the Setup file.

- Reservas e estadias: "Apagar reserva" for tests and bookings made by mistake. A reason is required (Teste, Criada por
  engano, Duplicada, Outro with detail). Reception needs a manager: his PIN typed in the dialog or his card tapped on
  the reception reader. Housekeeping cannot. Administrators delete directly.
- The dialog warns about money, a SIBA bulletin already sent, an external invoice, and a guest in the hotel.
- Deleted bookings go to "Apagadas" (administrators only): restore (the room must be free) or remove for good by
  typing APAGAR. Removing for good also removes guests with no other stay, charges, payments, codes and copies.
- Deleting cancels the door codes, closes the open tasks, drops unsent SIBA lines and reopens the nights on the
  platforms (tasks).
- Every deletion, approval, wrong manager PIN or card, restore and removal is in the log. Five wrong approvals in
  10 minutes block approvals for 10 minutes. Reports show "Reservas apagadas" with who, approver, reason and money.
- Deleted bookings are out of the lists, planning, SIBA, guest history and every report figure.
- Settings > Utilizadores: an administrator can link a card or NFC key fob (only a hash of its number is kept).

## V0.2.2
Main: door codes for every lock brand, kiosk payment, check-out with nobody at the desk
Install with the UPDATE zip over V0.2.0, or with the Setup. Over V0.1.x use the Setup.
(V0.2.1 on GitHub is the same version, but its UPDATE zip could not install over V0.2.0. Use V0.2.2.)
- New Doors screen: every active code on every door (guests, staff, cleaning, master), the locks' battery and connection, and the history of who made or cancelled each code
- Staff, cleaning and master codes: one code on the doors chosen, with start and end time (cleaning) or no end (staff, master). Master codes only by an administrator
- Lock brands: TTLock / TTHotel, Nuki, igloohome (codes work with the lock offline), Tuya / Smart Life, and Seam (Salto KS, Yale, Tedee, dormakaba Oracode and others). Each room can use its own brand. None tested on real locks yet
- A code that does not reach the lock, or cannot be cancelled on it, becomes a task on the Today screen with what to do by hand
- Kiosk check-out: the guest pays the bill on the phone (QR code: MB WAY, Multibanco, card) or on a Stripe card reader next to the kiosk
- Reception hours and a "Reception away" button. With nobody at the desk, a guest who owes can leave: the card guarantee pays what it covers (Stripe charges it at once; on the bank terminal it becomes a task with the deadline), and the rest goes by payment link to the guest's email and onto the list of amounts owed
- Email from the hotel's mailbox: the bill at check-out, payment links. Settings > Reception and email, with a test button
- Booking.com and other platforms run by hand: booking number, commission and "paid to the platform" on the booking; every booking, change or cancellation made here becomes a task to close or reopen those nights on the platform; reports show commissions and room revenue net of them
- Today screen: tasks with a Done button (a guarantee charged on the terminal is recorded as paid when ticked)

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
