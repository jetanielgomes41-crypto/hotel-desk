// Texts of the program. Staff screens: Portuguese and English (French and Spanish fall back to English for now).
// Guest screens (kiosk, guest display): Portuguese, English, French, Spanish.
const I18N = {
  pt: {
    "planning": "Planeamento", "main_guest": "Hóspede principal", "siba_rule": "Estrangeiros vão automaticamente para o SIBA. Escolha a nacionalidade.", "siba_not_needed": "Português: não vai para o SIBA.", "siba_needed": "Estrangeiro: vai para o SIBA automaticamente.", "read_chip": "Ler o chip (NFC)", "read_chip_hint": "Pouse o passaporte ou título de residência no leitor NFC.", "chip_place": "A ler o chip… mantenha o documento pousado no leitor.", "chip_ok": "Chip lido: os dados batem certo com o documento.", "chip_mismatch": "ATENÇÃO: os dados do chip NÃO batem certo com o documento.", "chip_photo_note": "Compare a fotografia com a pessoa. A fotografia não é guardada.", "paylink": "Link MB WAY / Multibanco", "paid": "Pago", "held": "Garantia retida", "receive_payment": "Receber pagamento", "take_guarantee": "Garantia de cartão", "paylink_off": "Para MB WAY e Multibanco por QR, ligue uma conta Stripe em Definições > Pagamentos.", "m_card": "Cartão", "m_cash": "Numerário", "m_mbway": "MB WAY", "m_multibanco": "Multibanco", "m_transfer": "Transferência", "m_other": "Outro", "m_link": "Link (MB WAY / Multibanco / cartão)", "ps_done": "Concluído", "ps_held": "Retida", "ps_waiting": "À espera", "ps_released": "Libertada", "ps_captured": "Cobrada", "ps_expired": "Expirou", "check_status": "Verificar", "help_m_card": "<b>Terminal do banco:</b> faça a venda no terminal como sempre. Depois escreva aqui o valor e, se quiser, o código de autorização e os 4 últimos dígitos do talão. O terminal não está ligado ao programa, por isso o registo é feito à mão.", "help_m_cash": "Conte o dinheiro, escreva o valor recebido. O troco não se regista.", "help_m_mbway": "MB WAY do hotel: o hóspede envia para o número do hotel (ou o hotel pede na app). Quando o dinheiro chegar, registe aqui. Para o hóspede pagar com um QR no telemóvel use \"Link MB WAY / Multibanco\".", "help_m_multibanco": "Pagamento por referência Multibanco: registe quando o banco confirmar a entrada.", "help_m_transfer": "Transferência bancária: registe quando o dinheiro estiver na conta do hotel.", "help_m_other": "Outro meio (voucher, agência). Escreva uma nota a explicar.", "help_hold_stripe": "O valor vai aparecer no leitor de cartões Stripe. O hóspede encosta ou insere o cartão. Depois carregue em Verificar na linha da garantia.", "hold_step1": "No terminal do banco escolha <b>Pré-autorização</b> e insira <b>{v}</b>.", "hold_step2": "O hóspede insere o cartão e o código.", "hold_step3": "No talão está o <b>código de autorização</b>: escreva-o aqui com os 4 últimos dígitos do cartão.", "hold_until": "Garantia válida até", "send_to_terminal": "Enviar para o leitor", "paylink_scan": "O hóspede aponta a câmara do telemóvel para o código e paga com MB WAY, Multibanco ou cartão.", "copy": "Copiar", "paylink_what": "Cria um pedido de pagamento. Pode mostrar o QR ao hóspede ou enviar o link por email ou WhatsApp.", "create_link": "Criar link", "capture_q": "Valor a cobrar da garantia (€)", "release_q": "Libertar a garantia? O valor deixa de estar retido no cartão do hóspede.", "not_paid_yet": "Ainda não foi pago.", "requests_help": "Pedidos dos hóspedes durante a estadia: toalhas, almofadas, pequeno-almoço, lavandaria. Marque Feito quando entregar.", "no_requests": "Sem pedidos.", "no_guests_in_house": "Não há hóspedes no hotel neste momento. Os pedidos são feitos para quartos ocupados (depois do check-in).", "what_asked": "O que pediram", "request_note_ph": "Ex.: entregar às 20h", "request_rule": "Equipamento (toalhas, almofadas) é emprestado e contado no check-out. Comida e serviços são cobrados quando marcar Feito.", "loan": "empréstimo", "pick_room": "Escolha o quarto.", "pick_item": "Escolha o que foi pedido ou escreva uma nota.", "planning_help": "Cada linha é um quarto, cada coluna um dia. Clique numa reserva para a abrir, ou num espaço vazio para criar uma reserva.", "no_room_yet": "Reservas sem quarto", "booked_l": "Reservado", "this_month": "Este mês", "last_month": "Mês passado", "this_year": "Este ano", "custom": "Escolher datas", "adr": "Preço médio por noite", "revpar": "Receita por quarto disponível", "total_revenue": "Receita total", "stays_n": "Estadias", "avg_length": "Duração média (noites)", "avg_lead": "Antecedência média", "days": "dias", "h_occupancy": "Quartos ocupados ÷ quartos disponíveis", "h_adr": "Receita de alojamento ÷ noites vendidas", "h_revpar": "Receita de alojamento ÷ (quartos × dias)", "h_total": "Tudo o que foi lançado nas contas", "h_nights": "Quartos ocupados, noite a noite", "h_stays": "Hóspedes que chegaram", "h_length": "Quantas noites fica cada reserva", "h_lead": "Quantos dias antes da chegada reservaram", "h_cash": "O que entrou em cada dia, por meio de pagamento: para conferir com a caixa e o terminal ao fim do dia.", "occupancy_per_day": "Ocupação por dia", "revenue_by_kind": "Receita por tipo", "payments_by_method": "Pagamentos por meio", "by_room": "Receita por quarto", "sources": "Origem das reservas", "duties": "Obrigações", "tourist_tax": "Taxa turística cobrada", "siba_sent": "Boletins SIBA", "siba_late": "Boletins SIBA fora de prazo", "cancelled_n": "Canceladas", "owed": "Valores em dívida", "cash_days": "Caixa do dia", "k_room": "Alojamento", "k_tax": "Taxa turística", "k_extra": "Extras", "k_minibar": "Minibar", "k_damage": "Danos", "k_fee": "Taxas", "siba_help": "Hóspedes estrangeiros (também menores) são comunicados ao SIBA até 3 dias úteis depois da entrada. Aparecem aqui sozinhos: \"Previsto\" antes do check-in, \"Por enviar\" depois. Portal: siba.ssi.gov.pt", "hw_intro": "Teste aqui os aparelhos ligados a este computador. Cada caixa diz o que fazer e se está a funcionar.", "hw_scanner": "Leitor de documentos e de códigos QR", "hw_scanner_help": "Passe um passaporte, Cartão de Cidadão ou título de residência no leitor (ou um código QR). O resultado aparece aqui.", "hw_scan_here": "Os dados lidos aparecem aqui", "hw_readers": "Leitores de cartões com chip e NFC", "hw_readers_help": "Leitores ligados por USB. Pouse um cartão ou passaporte e carregue em Atualizar.", "hw_chip": "Chip do passaporte (NFC)", "hw_chip_help": "Primeiro leia o documento na caixa 1. Depois pouse-o no leitor NFC e carregue no botão.", "hw_photo": "Fotografia do documento", "hw_photo_help": "Num telemóvel ou tablet, a fotografia da página do documento é lida sozinha.", "hw_screens": "Ecrãs", "hw_screens_help": "O segundo ecrã (HDMI ou USB-C) mostra ao hóspede os dados para confirmar e assinar.", "hw_cards": "Cartões bancários", "hw_cards_help": "Os cartões bancários são lidos só no terminal do banco ou no leitor Stripe. O programa nunca lê nem guarda números de cartão.", "refresh": "Atualizar", "ready": "pronto", "not_installed": "não instalado", "screen": "Ecrã", "pcsc_off": "O serviço de cartões do Windows não está a responder. Ligue o leitor e reinicie o programa.", "card_contactless": "cartão sem contacto", "card_contact": "cartão com chip", "no_card": "sem cartão", "no_reader": "Nenhum leitor ligado.", "doc_read_ok": "Documento lido corretamente", "doc_read_bad": "Leitura com erros: passe outra vez", "code_read": "Código lido", "print_preview": "Pré-visualização", "print": "Imprimir", "early_departure": "Saída antecipada", "early_help": "A reserva acaba a {d}. Se o hóspede sai hoje, ficam {n} noites por usar.", "early_reason_ph": "Ex.: assunto familiar", "early_remove": "Tirar da conta as noites não usadas", "early_charge": "Cobrar as noites não usadas (condições da reserva)", "continue_checkout": "Continuar para o check-out", "logo": "Logótipo", "no_logo": "Sem logótipo", "choose_logo": "Escolher imagem", "logo_help": "Aparece à esquerda em todos os documentos impressos, com os dados do hotel à direita, e no quiosque. PNG com fundo transparente fica melhor.", "not_checked_in": "ainda sem check-in",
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
    devices: "Aparelhos", pair_new: "Ligar aparelho", gdpr_export: "Exportar dados do hóspede (RGPD)", gdpr_erase: "Apagar dados do hóspede (RGPD)", gdpr_erase_q: "O nome, o documento e os contactos deste hóspede vão ser apagados de todas as estadias. Os valores e as estatísticas ficam. Escreva o motivo (ex.: pedido do hóspede por email de 12/12):", restore: "Repor uma cópia", restore_help: "Repor uma cópia substitui os dados atuais pelos da cópia escolhida. Os dados atuais não se apagam: ficam guardados à parte, na pasta do programa.", restore_q: "Os dados atuais vão ser substituídos pelos desta cópia (os atuais ficam guardados à parte). Continuar?", restore_ready: "Cópia verificada: {n} estadias, última operação em {d}. Fica ativa quando o programa voltar a abrir.", restart_now_q: "Reiniciar o programa agora?", restore_close: "Feche o programa e abra-o de novo.", damage_photo: "Fotografia de danos", damage_photos: "Fotografias de danos", pair_qr_help: "Aponte a câmara do telemóvel ou tablet para o quadrado e toque no endereço que aparece. O código entra sozinho.", pair_type_help: "Sem câmara? No navegador do aparelho escreva", pair_valid: "Válido 10 minutos.", users: "Utilizadores", data: "Dados e privacidade", hotel: "Hotel", program: "Programa",
    locks: "Fechaduras", payments_set: "Pagamentos", hardware: "Leitores e ecrãs", audit: "Registo", retention_now: "Limpar agora",
    reception: "Receção", staff_phone: "Telemóvel do staff", kiosk: "Quiosque", display: "Ecrã do hóspede",
    admin: "Administrador", housekeeping: "Limpeza", role: "Função",
    setup_title: "Primeira configuração", setup_go: "Começar",
    room_types: "Tipos de quarto", standard_items: "Equipamento e minibar de cada quarto",
    nav_today: "Hoje", nav_planning: "Plano", nav_rooms: "Quartos", nav_stays: "Estadias", nav_requests: "Pedidos", more: "Mais", install_update: "Instalar atualização", bulk_rooms: "Vários quartos", all_expected: "Tudo como previsto",
    backup_now: "Cópia agora", open_display: "Abrir ecrã do hóspede",
    fill_rest_q: "{n} linhas sem contagem. Contar como previsto (tudo no quarto)?", next: "Seguinte", occupancy: "Ocupação", nights_sold: "Noites vendidas", top_minibar: "Minibar mais consumido",
  },
  en: {
    "planning": "Planning", "main_guest": "Main guest", "siba_rule": "Foreign guests go to SIBA automatically. Choose the nationality.", "siba_not_needed": "Portuguese: not reported to SIBA.", "siba_needed": "Foreign: goes to SIBA automatically.", "read_chip": "Read the chip (NFC)", "read_chip_hint": "Lay the passport or residence permit on the NFC reader.", "chip_place": "Reading the chip… keep the document on the reader.", "chip_ok": "Chip read: its data match the document.", "chip_mismatch": "WARNING: the chip data do NOT match the document.", "chip_photo_note": "Compare the photo with the person. The photo is not stored.", "paylink": "MB WAY / Multibanco link", "paid": "Paid", "held": "Guarantee held", "receive_payment": "Receive payment", "take_guarantee": "Card guarantee", "paylink_off": "For MB WAY and Multibanco by QR code, connect a Stripe account in Settings > Payments.", "m_card": "Card", "m_cash": "Cash", "m_mbway": "MB WAY", "m_multibanco": "Multibanco", "m_transfer": "Bank transfer", "m_other": "Other", "m_link": "Link (MB WAY / Multibanco / card)", "ps_done": "Done", "ps_held": "Held", "ps_waiting": "Waiting", "ps_released": "Released", "ps_captured": "Charged", "ps_expired": "Expired", "check_status": "Check", "help_m_card": "<b>Bank terminal:</b> make the sale on the terminal as usual, then type the amount here and, if you like, the authorisation code and the last 4 digits from the receipt. The terminal is not connected to the program, so this is recorded by hand.", "help_m_cash": "Count the money and type the amount received. Change is not recorded.", "help_m_mbway": "Hotel MB WAY: the guest sends to the hotel's number. Record it when the money arrives. For the guest to pay with a QR on his phone use \"MB WAY / Multibanco link\".", "help_m_multibanco": "Payment by Multibanco reference: record it when the bank confirms it.", "help_m_transfer": "Bank transfer: record it when the money is in the hotel's account.", "help_m_other": "Other (voucher, agency). Write a note.", "help_hold_stripe": "The amount appears on the Stripe card reader. The guest taps or inserts the card. Then press Check on the guarantee line.", "hold_step1": "On the bank terminal choose <b>Pre-authorisation</b> and enter <b>{v}</b>.", "hold_step2": "The guest inserts the card and the PIN.", "hold_step3": "The receipt shows the <b>authorisation code</b>: type it here with the last 4 digits of the card.", "hold_until": "Guarantee valid until", "send_to_terminal": "Send to the reader", "paylink_scan": "The guest points his phone camera at the code and pays with MB WAY, Multibanco or card.", "copy": "Copy", "paylink_what": "Creates a payment request. Show the QR to the guest or send the link by email or WhatsApp.", "create_link": "Create link", "capture_q": "Amount to charge from the guarantee (€)", "release_q": "Release the guarantee? The amount is no longer held on the guest's card.", "not_paid_yet": "Not paid yet.", "requests_help": "Guest requests during the stay: towels, pillows, breakfast, laundry. Mark Done when delivered.", "no_requests": "No requests.", "no_guests_in_house": "No guests in the hotel right now. Requests are for occupied rooms (after check-in).", "what_asked": "What they asked for", "request_note_ph": "E.g. deliver at 8 pm", "request_rule": "Equipment (towels, pillows) is lent and counted at check-out. Food and services are charged when you mark Done.", "loan": "loan", "pick_room": "Choose the room.", "pick_item": "Choose what was asked for or write a note.", "planning_help": "Each line is a room, each column a day. Click a booking to open it, or an empty space to make a booking.", "no_room_yet": "Bookings without a room", "booked_l": "Booked", "this_month": "This month", "last_month": "Last month", "this_year": "This year", "custom": "Choose dates", "adr": "Average price per night", "revpar": "Revenue per available room", "total_revenue": "Total revenue", "stays_n": "Stays", "avg_length": "Average stay (nights)", "avg_lead": "Average booking lead", "days": "days", "h_occupancy": "Occupied rooms ÷ available rooms", "h_adr": "Room revenue ÷ nights sold", "h_revpar": "Room revenue ÷ (rooms × days)", "h_total": "Everything posted on the bills", "h_nights": "Occupied rooms, night by night", "h_stays": "Guests who arrived", "h_length": "Nights per booking", "h_lead": "Days between booking and arrival", "h_cash": "What came in each day, by payment method: to check against the till and the terminal at the end of the day.", "occupancy_per_day": "Occupancy per day", "revenue_by_kind": "Revenue by type", "payments_by_method": "Payments by method", "by_room": "Revenue per room", "sources": "Booking sources", "duties": "Duties", "tourist_tax": "Tourist tax collected", "siba_sent": "SIBA bulletins", "siba_late": "SIBA bulletins late", "cancelled_n": "Cancelled", "owed": "Amounts owed", "cash_days": "Daily takings", "k_room": "Accommodation", "k_tax": "Tourist tax", "k_extra": "Extras", "k_minibar": "Minibar", "k_damage": "Damage", "k_fee": "Fees", "siba_help": "Foreign guests (minors too) are reported to SIBA within 3 working days of arrival. They appear here by themselves: \"Expected\" before check-in, \"Pending\" after. Portal: siba.ssi.gov.pt", "hw_intro": "Test the devices connected to this computer here. Each box says what to do and whether it works.", "hw_scanner": "Document and QR code reader", "hw_scanner_help": "Swipe a passport, ID card or residence permit through the reader (or a QR code). The result appears here.", "hw_scan_here": "The data read appear here", "hw_readers": "Chip and NFC card readers", "hw_readers_help": "Readers connected by USB. Lay a card or passport on it and press Refresh.", "hw_chip": "Passport chip (NFC)", "hw_chip_help": "First read the document in box 1. Then lay it on the NFC reader and press the button.", "hw_photo": "Photo of the document", "hw_photo_help": "On a phone or tablet, a photo of the document page is read by itself.", "hw_screens": "Screens", "hw_screens_help": "The second screen (HDMI or USB-C) shows the guest the data to confirm and sign.", "hw_cards": "Bank cards", "hw_cards_help": "Bank cards are read only by the bank terminal or the Stripe reader. The program never reads or stores card numbers.", "refresh": "Refresh", "ready": "ready", "not_installed": "not installed", "screen": "Screen", "pcsc_off": "The Windows card service is not answering. Connect the reader and restart the program.", "card_contactless": "contactless card", "card_contact": "chip card", "no_card": "no card", "no_reader": "No reader connected.", "doc_read_ok": "Document read correctly", "doc_read_bad": "Read with errors: swipe again", "code_read": "Code read", "print_preview": "Preview", "print": "Print", "early_departure": "Early departure", "early_help": "The booking ends on {d}. If the guest leaves today, {n} nights are not used.", "early_reason_ph": "E.g. family matter", "early_remove": "Remove the unused nights from the bill", "early_charge": "Charge the unused nights (booking conditions)", "continue_checkout": "Continue to check-out", "logo": "Logo", "no_logo": "No logo", "choose_logo": "Choose image", "logo_help": "Shown on the left of every printed document, with the hotel's details on the right, and on the kiosk. A PNG with a transparent background looks best.", "not_checked_in": "not checked in yet",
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
    devices: "Devices", pair_new: "Connect a device", gdpr_export: "Export guest data (GDPR)", gdpr_erase: "Erase guest data (GDPR)", gdpr_erase_q: "This guest's name, document and contacts will be erased from all stays. Amounts and statistics stay. Write the reason (e.g. guest request by email of 12/12):", restore: "Restore a backup", restore_help: "Restoring replaces the current data with the chosen backup. The current data is not deleted: it is kept aside in the program folder.", restore_q: "The current data will be replaced by this backup (the current data is kept aside). Continue?", restore_ready: "Backup checked: {n} stays, last action on {d}. It becomes active when the program opens again.", restart_now_q: "Restart the program now?", restore_close: "Close the program and open it again.", damage_photo: "Damage photo", damage_photos: "Damage photos", pair_qr_help: "Point the phone or tablet camera at the square and tap the address that appears. The code fills in by itself.", pair_type_help: "No camera? In the device browser type", pair_valid: "Valid for 10 minutes.", users: "Users", data: "Data and privacy", hotel: "Hotel", program: "Program",
    locks: "Door locks", payments_set: "Payments", hardware: "Readers and screens", audit: "Log", retention_now: "Clean up now",
    reception: "Reception", staff_phone: "Staff phone", kiosk: "Kiosk", display: "Guest display",
    admin: "Administrator", housekeeping: "Housekeeping", role: "Role",
    setup_title: "First setup", setup_go: "Start",
    room_types: "Room types", standard_items: "Equipment and minibar in each room",
    nav_today: "Today", nav_planning: "Planning", nav_rooms: "Rooms", nav_stays: "Stays", nav_requests: "Requests", more: "More", install_update: "Install an update", bulk_rooms: "Several rooms", all_expected: "All as expected",
    backup_now: "Backup now", open_display: "Open guest screen",
    fill_rest_q: "{n} lines not counted. Count them as expected (all in the room)?", next: "Next", occupancy: "Occupancy", nights_sold: "Nights sold", top_minibar: "Top minibar items",
  },
};

// Messages from the server (error keys)
const ERR = {
  pt: {
    "chip_no_reader": "Não há leitor NFC ligado a este computador.", "chip_pyscard_missing": "O suporte de leitores de cartões não está instalado.", "chip_no_card_on_reader": "Não há documento no leitor. Pouse-o e tente de novo.", "chip_not_a_travel_document": "Este cartão não é um passaporte nem um título de residência.", "chip_bac_refused": "O chip recusou a chave. Confirme os dados do documento; documentos muito recentes podem precisar de uma versão futura (PACE).", "chip_mrz_needed": "Leia primeiro o documento (zona MRZ).", "chip_doc_data_needed": "Faltam o número, a data de nascimento ou a validade do documento.", "chip_no_crypto": "Falta a biblioteca de cifra.", "reader_on_main_computer": "O leitor NFC só funciona no computador da receção.", "not_earlier": "A partida já é hoje ou antes.", "stay_not_in_house": "A estadia não está no hotel.", "amount_needed": "Escreva o valor.", "stripe_not_configured": "Ligue a conta Stripe em Definições > Pagamentos.", "not_image": "Esse ficheiro não é uma imagem.", "not_a_backup": "Este ficheiro não é uma cópia de segurança do Hotel Desk.", "needs_setup": "Esta função precisa da instalação completa (Setup) desta versão.",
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
    "chip_no_reader": "No NFC reader connected to this computer.", "chip_pyscard_missing": "Card reader support is not installed.", "chip_no_card_on_reader": "No document on the reader. Lay it down and try again.", "chip_not_a_travel_document": "This card is not a passport or residence permit.", "chip_bac_refused": "The chip refused the key. Check the document data; very new documents may need a future version (PACE).", "chip_mrz_needed": "First read the document (MRZ).", "chip_doc_data_needed": "The document number, birth date or expiry is missing.", "chip_no_crypto": "The cipher library is missing.", "reader_on_main_computer": "The NFC reader only works on the reception computer.", "not_earlier": "Departure is already today or earlier.", "stay_not_in_house": "The stay is not in house.", "amount_needed": "Type the amount.", "stripe_not_configured": "Connect the Stripe account in Settings > Payments.", "not_image": "That file is not an image.", "not_a_backup": "This file is not a Hotel Desk backup.", "needs_setup": "This needs the full install (Setup) of this version.",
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
// Printing: the document opens in a preview window (a real page, full size), with its own Print button.
// A hidden frame prints blank in the Windows window, so nothing is printed without being shown first.
function printUrl(url) {
  const bg = document.createElement("div");
  bg.className = "modal-bg";
  bg.innerHTML = `<div class="modal wide printbox"><div class="row between"><b>${typeof T === "function" ? T("print_preview") : "Print"}</b>
    <span class="row"><button class="primary" id="pv_print">🖨 ${typeof T === "function" ? T("print") : "Print"}</button><button class="ghost" id="pv_close">✕</button></span></div>
    <iframe id="pv_frame" src="${url}" style="width:100%;height:75vh;border:0;background:#fff;border-radius:6px;margin-top:8px"></iframe></div>`;
  document.body.appendChild(bg);
  bg.querySelector("#pv_close").onclick = () => bg.remove();
  bg.querySelector("#pv_print").onclick = () => { const f = bg.querySelector("#pv_frame"); try { f.contentWindow.focus(); f.contentWindow.print(); } catch (e) { window.open(url, "_blank"); } };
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
