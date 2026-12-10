// Texts of the program. Staff screens: Portuguese and English (French and Spanish fall back to English for now).
// Guest screens (kiosk, guest display): Portuguese, English, French, Spanish.
const I18N = {
  pt: {
    today: "Hoje", rooms: "Quartos", stays: "Reservas e estadias", siba: "SIBA", requests: "Pedidos", catalog: "Preçário",
    reports: "Relatórios", settings: "Definições", logout: "Sair", login: "Entrar", pin: "PIN", who: "Quem é?",
    arrivals: "Chegadas", departures: "Partidas", inhouse: "No hotel", dirty: "Por limpar", open_requests: "Pedidos abertos",
    new_booking: "Nova reserva", search: "Procurar", guest: "Hóspede", guests: "Hóspedes", room: "Quarto", arrival: "Chegada",
    departure: "Partida", nights: "Noites", rate: "Preço/noite", adults: "Adultos", children: "Crianças", notes: "Notas",
    status: "Estado", save: "Guardar", cancel: "Cancelar", close: "Fechar", add: "Adicionar", remove: "Remover", edit: "Editar",
    checkin: "Check-in", checkout: "Check-out", balance: "Em dívida", charges: "Consumos", payments: "Pagamentos e garantias",
    keys: "Chaves e códigos", checklist: "Lista do quarto", scan_doc: "Ler documento", scan_hint: "Passe o documento no leitor, ou escreva/cole a zona MRZ, ou tire uma fotografia.",
    photo: "Fotografia", first_name: "Nome", last_name: "Apelido", nationality: "Nacionalidade", birth_date: "Data de nascimento",
    doc_type: "Documento", doc_number: "N.º documento", doc_country: "País emissor", doc_expiry: "Validade",
    residence_country: "País de residência", residence_place: "Cidade de residência", email: "Email", phone: "Telefone",
    nif: "NIF", consent_copy: "Autoriza guardar cópia do documento", consent_marketing: "Aceita comunicações",
    passport: "Passaporte", id_card: "Cartão de identidade", residence_permit: "Título de residência", other: "Outro", visa: "Visto",
    preauth: "Pré-autorização (garantia)", payment: "Pagamento", refund: "Reembolso", capture: "Cobrar da garantia", release: "Libertar garantia",
    amount: "Valor", method: "Meio", auth_code: "Código de autorização", card_brand: "Marca", card_last4: "Últimos 4 dígitos",
    card_rule: "O número do cartão nunca é escrito aqui. Faça a pré-autorização no terminal e registe só o código e os 4 últimos dígitos.",
    card_consent: "O hóspede autorizou cobranças após a saída (minibar, danos)",
    expected: "Previsto", counted: "Contado", state: "Estado", ok: "OK", missing: "Em falta", damaged: "Danificado", consumed: "Consumido",
    close_list: "Fechar lista e lançar diferenças", inspection: "Inspeção após a saída",
    void: "Anular", reason: "Motivo", print_folio: "Imprimir conta", export_csv: "Exportar para faturação", invoice_no: "N.º da fatura (programa certificado)",
    legal_hold: "Retenção legal (litígio)", show_guest: "Mostrar ao hóspede", new_key: "Nova chave", room_move: "Mudar de quarto",
    no_show: "Não compareceu", cancel_booking: "Cancelar reserva", reopen: "Reabrir",
    warnings: "Avisos", accept: "Aceitar e continuar", blocked: "Não é possível",
    pending: "Por enviar", sent: "Enviado", error: "Erro", deadline: "Prazo", download_xml: "Ficheiro XML para o portal", send_ws: "Enviar por webservice", mark_sent: "Marcar como enviado",
    done: "Feito", new_request: "Novo pedido", qty: "Qtd", item: "Artigo", price: "Preço", vat: "IVA", category: "Categoria",
    minibar: "Minibar", amenity: "Equipamento do quarto", service: "Serviço", food: "Comida", damage: "Danos", fee: "Taxa",
    clean: "Limpo", inspected: "Verificado", out_of_order: "Fora de serviço", hk: "Limpeza",
    devices: "Aparelhos", pair_new: "Ligar aparelho", users: "Utilizadores", data: "Dados e privacidade", hotel: "Hotel", program: "Programa",
    locks: "Fechaduras", payments_set: "Pagamentos", hardware: "Leitores e ecrãs", audit: "Registo", retention_now: "Limpar agora",
    reception: "Receção", staff_phone: "Telemóvel do staff", kiosk: "Quiosque", display: "Ecrã do hóspede",
    admin: "Administrador", housekeeping: "Limpeza", role: "Função",
    setup_title: "Primeira configuração", setup_go: "Começar",
    room_types: "Tipos de quarto", standard_items: "Equipamento e minibar de cada quarto",
    nav_today: "Hoje", nav_rooms: "Quartos", nav_stays: "Estadias", nav_requests: "Pedidos", more: "Mais", install_update: "Instalar atualização", bulk_rooms: "Vários quartos", all_expected: "Tudo como previsto",
    backup_now: "Cópia agora", open_display: "Abrir ecrã do hóspede",
    fill_rest_q: "{n} linhas sem contagem. Contar como previsto (tudo no quarto)?", next: "Seguinte", occupancy: "Ocupação", nights_sold: "Noites vendidas", top_minibar: "Minibar mais consumido",
  },
  en: {
    today: "Today", rooms: "Rooms", stays: "Bookings and stays", siba: "SIBA", requests: "Requests", catalog: "Price list",
    reports: "Reports", settings: "Settings", logout: "Log out", login: "Log in", pin: "PIN", who: "Who are you?",
    arrivals: "Arrivals", departures: "Departures", inhouse: "In house", dirty: "To clean", open_requests: "Open requests",
    new_booking: "New booking", search: "Search", guest: "Guest", guests: "Guests", room: "Room", arrival: "Arrival",
    departure: "Departure", nights: "Nights", rate: "Rate/night", adults: "Adults", children: "Children", notes: "Notes",
    status: "Status", save: "Save", cancel: "Cancel", close: "Close", add: "Add", remove: "Remove", edit: "Edit",
    checkin: "Check-in", checkout: "Check-out", balance: "Balance due", charges: "Charges", payments: "Payments and guarantees",
    keys: "Keys and codes", checklist: "Room list", scan_doc: "Read document", scan_hint: "Swipe the document in the reader, or type/paste the MRZ, or take a photo.",
    photo: "Photo", first_name: "First name", last_name: "Last name", nationality: "Nationality", birth_date: "Date of birth",
    doc_type: "Document", doc_number: "Document no.", doc_country: "Issuing country", doc_expiry: "Expiry",
    residence_country: "Country of residence", residence_place: "City of residence", email: "Email", phone: "Phone",
    nif: "Tax no.", consent_copy: "Allows keeping a copy of the document", consent_marketing: "Accepts newsletters",
    passport: "Passport", id_card: "Identity card", residence_permit: "Residence permit", other: "Other", visa: "Visa",
    preauth: "Pre-authorisation (guarantee)", payment: "Payment", refund: "Refund", capture: "Charge the guarantee", release: "Release guarantee",
    amount: "Amount", method: "Method", auth_code: "Authorisation code", card_brand: "Brand", card_last4: "Last 4 digits",
    card_rule: "The card number is never typed here. Do the pre-authorisation on the terminal and record only its code and the last 4 digits.",
    card_consent: "Guest agreed to charges after departure (minibar, damage)",
    expected: "Expected", counted: "Counted", state: "State", ok: "OK", missing: "Missing", damaged: "Damaged", consumed: "Consumed",
    close_list: "Close list and post differences", inspection: "Inspection after departure",
    void: "Void", reason: "Reason", print_folio: "Print folio", export_csv: "Export for invoicing", invoice_no: "Invoice no. (certified program)",
    legal_hold: "Legal hold (dispute)", show_guest: "Show to guest", new_key: "New key", room_move: "Move room",
    no_show: "No-show", cancel_booking: "Cancel booking", reopen: "Reopen",
    warnings: "Warnings", accept: "Accept and continue", blocked: "Not possible",
    pending: "Pending", sent: "Sent", error: "Error", deadline: "Deadline", download_xml: "XML file for the portal", send_ws: "Send by webservice", mark_sent: "Mark as sent",
    done: "Done", new_request: "New request", qty: "Qty", item: "Item", price: "Price", vat: "VAT", category: "Category",
    minibar: "Minibar", amenity: "Room equipment", service: "Service", food: "Food", damage: "Damage", fee: "Fee",
    clean: "Clean", inspected: "Inspected", out_of_order: "Out of order", hk: "Housekeeping",
    devices: "Devices", pair_new: "Connect a device", users: "Users", data: "Data and privacy", hotel: "Hotel", program: "Program",
    locks: "Door locks", payments_set: "Payments", hardware: "Readers and screens", audit: "Log", retention_now: "Clean up now",
    reception: "Reception", staff_phone: "Staff phone", kiosk: "Kiosk", display: "Guest display",
    admin: "Administrator", housekeeping: "Housekeeping", role: "Role",
    setup_title: "First setup", setup_go: "Start",
    room_types: "Room types", standard_items: "Equipment and minibar in each room",
    nav_today: "Today", nav_rooms: "Rooms", nav_stays: "Stays", nav_requests: "Requests", more: "More", install_update: "Install an update", bulk_rooms: "Several rooms", all_expected: "All as expected",
    backup_now: "Backup now", open_display: "Open guest screen",
    fill_rest_q: "{n} lines not counted. Count them as expected (all in the room)?", next: "Next", occupancy: "Occupancy", nights_sold: "Nights sold", top_minibar: "Top minibar items",
  },
};

// Messages from the server (error keys)
const ERR = {
  pt: {
    login: "Entre com o seu PIN.", pin_wrong: "PIN errado.", too_many_tries: "Demasiadas tentativas. Espere alguns minutos.",
    device_not_paired: "Este aparelho não está ligado ao hotel.", not_allowed: "A sua função não permite isto.",
    room_taken: "O quarto está ocupado nessas datas", dates_wrong: "A partida tem de ser depois da chegada.",
    room_number_exists: "Já existe um quarto com esse número.", card_number_not_allowed: "Não escreva números de cartão no programa.",
    only_last_4: "Só os 4 últimos dígitos.", copy_needs_consent: "Para guardar cópia do documento é preciso a autorização do hóspede (Lei 7/2007, art. 5.º).",
    mrz_unreadable: "Não foi possível ler o documento. Tente de novo ou escreva os dados.", reason_needed: "Escreva o motivo.",
    capture_over_hold: "O valor é maior do que a garantia.", preauth_not_held: "Essa garantia já não está ativa.",
    warnings_to_accept: "Há avisos para aceitar.", cannot_checkin: "Não é possível fazer o check-in.", cannot_checkout: "Não é possível fazer o check-out.",
    lines_not_counted: "Há linhas por contar.", no_card_consent: "O hóspede não autorizou cobranças após a saída. Confirme para lançar na mesma.",
    siba_data_missing: "Faltam dados de hóspedes para o SIBA.", siba_not_configured: "Preencha os dados SIBA nas Definições.",
    stay_closed: "Esta estadia está fechada.", already_invoiced: "Já tem fatura: anule com nota de crédito no programa certificado.",
    last_admin: "Tem de existir pelo menos um administrador.", pin_rules: "O PIN tem 4 a 8 algarismos.",
    room_has_stays: "O quarto tem reservas.", use_room_move: "Use Mudar de quarto.", missing_fields: "Faltam campos.",
    guest_held: "Este hóspede tem estadias ativas ou em retenção legal.", no_terminal: "Não há terminal de pagamento ligado.",
    no_backup_folder: "Escolha a pasta das cópias de segurança.", only_this_computer: "Só no computador da receção.",
    pin_taken: "Esse PIN já é de outra pessoa.", country_code: "País: use o código de 3 letras (PRT, ESP, FRA...)",
    upd_not_update: "Este ficheiro não é um zip UPDATE do Hotel Desk.", upd_older: "Esta atualização não é mais recente do que o programa.",
    restart_by_hand: "Feche e abra o programa.", birth_in_future: "A data de nascimento está no futuro.", arrival_fixed_after_checkin: "A chegada não muda depois do check-in.",
  },
  en: {
    login: "Log in with your PIN.", pin_wrong: "Wrong PIN.", too_many_tries: "Too many tries. Wait a few minutes.",
    device_not_paired: "This device is not connected to the hotel.", not_allowed: "Your role does not allow this.",
    room_taken: "The room is taken on those dates", dates_wrong: "Departure must be after arrival.",
    room_number_exists: "A room with that number exists.", card_number_not_allowed: "Do not type card numbers into the program.",
    only_last_4: "Only the last 4 digits.", copy_needs_consent: "Keeping a copy of the document needs the guest's consent (Portuguese law 7/2007, art. 5).",
    mrz_unreadable: "The document could not be read. Try again or type the data.", reason_needed: "Write the reason.",
    capture_over_hold: "The amount is more than the guarantee.", preauth_not_held: "That guarantee is no longer active.",
    warnings_to_accept: "There are warnings to accept.", cannot_checkin: "Check-in is not possible.", cannot_checkout: "Check-out is not possible.",
    lines_not_counted: "Some lines are not counted.", no_card_consent: "The guest did not agree to charges after departure. Confirm to post it anyway.",
    siba_data_missing: "Guest data for SIBA are missing.", siba_not_configured: "Fill in the SIBA data in Settings.",
    stay_closed: "This stay is closed.", already_invoiced: "Already invoiced: issue a credit note in the certified program.",
    last_admin: "There must be at least one administrator.", pin_rules: "The PIN has 4 to 8 digits.",
    room_has_stays: "The room has bookings.", use_room_move: "Use Move room.", missing_fields: "Fields are missing.",
    guest_held: "This guest has active stays or a legal hold.", no_terminal: "No payment terminal connected.",
    no_backup_folder: "Choose the backup folder.", only_this_computer: "Only on the reception computer.",
    pin_taken: "That PIN belongs to someone else.", country_code: "Country: use the 3-letter code (PRT, ESP, FRA...)",
    upd_not_update: "This file is not a Hotel Desk UPDATE zip.", upd_older: "This update is not newer than the program.",
    restart_by_hand: "Close and open the program.", birth_in_future: "Date of birth is in the future.", arrival_fixed_after_checkin: "Arrival cannot change after check-in.",
  },
};

// Warnings at check-in / check-out
const WARN = {
  pt: { room_dirty: "O quarto não está limpo", no_document: "Sem documento", document_expired: "Documento caducado",
    siba_data_missing: "Faltam dados para o SIBA", fewer_guests_than_booked: "Menos hóspedes registados do que na reserva",
    no_guarantee: "Sem garantia de cartão nem pagamento", no_signature: "Sem assinatura nem aceitação das condições",
    room_not_checked: "O quarto não foi verificado (minibar, equipamento)", balance_due: "Há valor em dívida",
    credit_to_refund: "O hóspede tem crédito a devolver", open_requests: "Há pedidos abertos", preauth_still_held: "A garantia ainda está ativa (cobrar ou libertar)",
    not_booked: "A estadia não está reservada", room_needed: "Escolha o quarto", room_out_of_order: "Quarto fora de serviço",
    room_occupied: "O quarto está ocupado", arrival_in_future: "A chegada é noutro dia", guest_needed: "Registe o hóspede",
    adult_needed: "É preciso pelo menos um adulto", not_in_house: "A estadia não está no hotel" },
  en: { room_dirty: "Room is not clean", no_document: "No document", document_expired: "Document expired",
    siba_data_missing: "SIBA data missing", fewer_guests_than_booked: "Fewer guests registered than booked",
    no_guarantee: "No card guarantee or payment", no_signature: "No signature or terms accepted",
    room_not_checked: "Room not checked (minibar, equipment)", balance_due: "Balance due",
    credit_to_refund: "Guest has credit to refund", open_requests: "Open requests", preauth_still_held: "Guarantee still held (charge or release)",
    not_booked: "Stay is not a booking", room_needed: "Choose the room", room_out_of_order: "Room out of order",
    room_occupied: "Room is occupied", arrival_in_future: "Arrival is another day", guest_needed: "Register the guest",
    adult_needed: "At least one adult is needed", not_in_house: "Stay is not in house" },
};

// Guest screens
const KIOSK = {
  pt: { welcome: "Bem-vindo", checkin: "Fazer check-in", checkout: "Fazer check-out", code: "Código da reserva ou código da porta",
    last_name: "Apelido", find: "Continuar", scan: "Coloque o documento de identificação ou passaporte no leitor",
    scan_each: "Cada hóspede maior de idade lê o seu documento.", scanned: "Lido", next: "Seguinte", back: "Voltar", done: "Concluído",
    residence_country: "País de residência", residence_place: "Cidade", email: "Email (para a conta)",
    terms: "Li e aceito as condições do hotel", card: "Autorizo cobranças no cartão de garantia após a saída (minibar, danos)",
    sign: "Assine aqui", clear: "Limpar", room: "Quarto", your_code: "O seu código da porta", valid_until: "Válido até",
    minibar: "Consumiu algo do minibar?", total: "Total", go_desk: "Por favor, dirija-se à receção.", bye: "Obrigado e boa viagem!",
    not_found: "Não encontrámos a reserva. Confirme o código e o apelido.", doc_expired: "O documento está caducado.", bad_doc: "Não foi possível ler o documento. Tente outra vez.",
    type_mrz: "Escrever o código do documento", copy: "Autorizo guardar cópia do meu documento", nothing_shown: "Aguarde: a receção vai mostrar os seus dados." },
  en: { welcome: "Welcome", checkin: "Check in", checkout: "Check out", code: "Booking code or door code",
    last_name: "Last name", find: "Continue", scan: "Place your ID card or passport on the reader",
    scan_each: "Each adult guest scans their own document.", scanned: "Read", next: "Next", back: "Back", done: "Done",
    residence_country: "Country of residence", residence_place: "City", email: "Email (for the bill)",
    terms: "I have read and accept the hotel's terms", card: "I allow charges on the guarantee card after departure (minibar, damage)",
    sign: "Sign here", clear: "Clear", room: "Room", your_code: "Your door code", valid_until: "Valid until",
    minibar: "Did you take anything from the minibar?", total: "Total", go_desk: "Please go to the reception desk.", bye: "Thank you, have a good trip!",
    not_found: "Booking not found. Check the code and last name.", doc_expired: "The document has expired.", bad_doc: "The document could not be read. Please try again.",
    type_mrz: "Type the document code", copy: "I allow keeping a copy of my document", nothing_shown: "Please wait: reception will show your details." },
  fr: { welcome: "Bienvenue", checkin: "Arrivée", checkout: "Départ", code: "Code de réservation ou code de porte",
    last_name: "Nom", find: "Continuer", scan: "Posez votre carte d'identité ou passeport sur le lecteur",
    scan_each: "Chaque adulte lit son propre document.", scanned: "Lu", next: "Suivant", back: "Retour", done: "Terminé",
    residence_country: "Pays de résidence", residence_place: "Ville", email: "Email (pour la facture)",
    terms: "J'ai lu et j'accepte les conditions de l'hôtel", card: "J'autorise des débits sur la carte de garantie après le départ (minibar, dégâts)",
    sign: "Signez ici", clear: "Effacer", room: "Chambre", your_code: "Votre code de porte", valid_until: "Valable jusqu'au",
    minibar: "Avez-vous pris quelque chose au minibar ?", total: "Total", go_desk: "Merci de vous adresser à la réception.", bye: "Merci et bon voyage !",
    not_found: "Réservation introuvable. Vérifiez le code et le nom.", doc_expired: "Le document est expiré.", bad_doc: "Le document n'a pas pu être lu. Réessayez.",
    type_mrz: "Saisir le code du document", copy: "J'autorise la conservation d'une copie de mon document", nothing_shown: "Patientez : la réception va afficher vos données." },
  es: { welcome: "Bienvenido", checkin: "Hacer check-in", checkout: "Hacer check-out", code: "Código de reserva o código de la puerta",
    last_name: "Apellido", find: "Continuar", scan: "Coloque su documento de identidad o pasaporte en el lector",
    scan_each: "Cada adulto lee su propio documento.", scanned: "Leído", next: "Siguiente", back: "Volver", done: "Hecho",
    residence_country: "País de residencia", residence_place: "Ciudad", email: "Email (para la cuenta)",
    terms: "He leído y acepto las condiciones del hotel", card: "Autorizo cargos en la tarjeta de garantía tras la salida (minibar, daños)",
    sign: "Firme aquí", clear: "Borrar", room: "Habitación", your_code: "Su código de la puerta", valid_until: "Válido hasta",
    minibar: "¿Ha tomado algo del minibar?", total: "Total", go_desk: "Por favor, diríjase a la recepción.", bye: "¡Gracias y buen viaje!",
    not_found: "No encontramos la reserva. Compruebe el código y el apellido.", doc_expired: "El documento está caducado.", bad_doc: "No se pudo leer el documento. Inténtelo de nuevo.",
    type_mrz: "Escribir el código del documento", copy: "Autorizo guardar una copia de mi documento", nothing_shown: "Espere: recepción mostrará sus datos." },
};

let LANG = "pt";
function T(k) { return (I18N[LANG] && I18N[LANG][k]) || I18N.en[k] || k; }
function TE(k) { return (ERR[LANG] && ERR[LANG][k]) || ERR.en[k] || k; }
function TW(w) { const [k, who] = String(w).split(":"); const t = (WARN[LANG] && WARN[LANG][k]) || WARN.en[k] || k; return who ? `${t}: ${who}` : t; }

// API helper used by every screen
async function api(url, opts = {}) {
  const o = { method: opts.method || (opts.body !== undefined || opts.form ? "POST" : "GET"), headers: { "X-HD": "1" }, credentials: "same-origin" };
  if (opts.form) o.body = opts.form;
  else if (opts.body !== undefined) { o.headers["Content-Type"] = "application/json"; o.body = JSON.stringify(opts.body); }
  const r = await fetch(url, o);
  const ct = r.headers.get("content-type") || "";
  const data = ct.includes("json") ? await r.json() : await r.blob();
  if (!r.ok) { const e = new Error((data && data.error) || ("http_" + r.status)); e.data = data; e.status = r.status; throw e; }
  return data;
}

function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
function eur(c, cur) { c = Math.round(c || 0); const neg = c < 0; c = Math.abs(c);
  const s = Math.floor(c / 100).toString().replace(/\B(?=(\d{3})+(?!\d))/g, " ") + "," + String(c % 100).padStart(2, "0");
  return (neg ? "-" : "") + s + " " + (cur && cur !== "EUR" ? cur : "€"); }
function toast(msg, bad) {
  let box = document.getElementById("toasts");
  if (!box) { box = document.createElement("div"); box.id = "toasts"; document.body.appendChild(box); }
  const t = document.createElement("div"); t.className = "toast" + (bad ? " bad" : ""); t.textContent = msg;
  box.appendChild(t); setTimeout(() => t.remove(), bad ? 6000 : 3000); }
function fmtDate(iso) { if (!iso) return ""; const [y, m, d] = iso.slice(0, 10).split("-"); return `${d}/${m}/${y}`; }

// Fast typing that ends with Enter is a scanner (MRZ reader, barcode/QR reader) in keyboard mode.
// Scanners type a character every 2-30 ms; people need 80 ms or more, so a person typing is never taken for a scan.
function scannerListener(onScan) {
  let buf = "", first = 0, last = 0, lines = [], timer = null;
  const arm = target => { clearTimeout(timer); timer = setTimeout(() => { const text = lines.join("\n"); lines = []; onScan(text, target); }, 300); };
  window.addEventListener("keydown", e => {
    const now = performance.now();
    if (now - last > 80) { buf = ""; first = now; }
    last = now;
    if (e.key === "Enter") {
      const speed = buf.length > 1 ? (now - first) / buf.length : 999;
      if (buf.length >= 6 && speed < 40) {
        const t = e.target;
        if (t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA") && t.dataset.scan !== "keep" && t.value.endsWith(buf)) {
          t.value = t.value.slice(0, -buf.length);        // the scan typed into a field: take it out again
        }
        lines.push(buf); buf = ""; first = now;
        e.preventDefault(); e.stopPropagation();
        arm(e.target);
      }
      return;
    }
    if (e.key.length === 1) {
      buf += e.key;
      if (lines.length) arm(e.target);          // more lines coming (a passport has 2, an ID card 3): wait for them
      if (lines.length && e.target && e.target.tagName === "INPUT") e.preventDefault();   // MRZ lines 2 and 3 must not land in a field
    }
  }, true);
}

// Files: a normal download on phones and tablets; in the program's own window, saved by the program and shown.
async function getFile(url, name, blob) {
  if (!blob) { const r = await fetch(url, { credentials: "same-origin" }); if (!r.ok) throw new Error("http_" + r.status); blob = await r.blob(); }
  if (window.pywebview) {
    const fd = new FormData(); fd.append("file", blob, name);
    const r = await api("/api/save_local", { form: fd }); toast("✓ " + r.path); return;
  }
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click(); a.remove();
}
function printUrl(url) {
  let f = document.getElementById("printframe");
  if (!f) { f = document.createElement("iframe"); f.id = "printframe"; f.style.cssText = "position:fixed;right:0;bottom:0;width:0;height:0;border:0"; document.body.appendChild(f); }
  f.onload = () => { try { f.contentWindow.focus(); f.contentWindow.print(); } catch (e) { window.open(url, "_blank"); } };
  f.src = url;
}

// Every table sits in a box that scrolls sideways on narrow screens, so nothing pushes out of its card or window.
new MutationObserver(() => {
  document.querySelectorAll("table:not(.nowrap-table)").forEach(t => {
    if (!t.parentElement.classList.contains("tablewrap")) { const w = document.createElement("div"); w.className = "tablewrap"; t.replaceWith(w); w.appendChild(t); }
  });
}).observe(document.documentElement, { childList: true, subtree: true });

// Signature pad for touch screens and mouse
function signaturePad(canvas) {
  const ctx = canvas.getContext("2d"); let drawing = false, any = false;
  function size() { const r = canvas.getBoundingClientRect(); canvas.width = r.width * 2; canvas.height = r.height * 2; ctx.scale(2, 2);
    ctx.lineWidth = 2.4; ctx.lineCap = "round"; ctx.strokeStyle = "#000"; ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, r.width, r.height); any = false; }
  size();
  function pos(e) { const r = canvas.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }
  canvas.addEventListener("pointerdown", e => { drawing = true; any = true; canvas.setPointerCapture(e.pointerId); ctx.beginPath(); ctx.moveTo(...pos(e)); });
  canvas.addEventListener("pointermove", e => { if (drawing) { ctx.lineTo(...pos(e)); ctx.stroke(); } });
  ["pointerup", "pointercancel", "pointerleave"].forEach(ev => canvas.addEventListener(ev, () => drawing = false));
  return { clear: size, empty: () => !any, data: () => canvas.toDataURL("image/png") };
}
