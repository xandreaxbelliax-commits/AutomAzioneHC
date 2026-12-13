"""In-app tool instructions and searchable shortcut reference."""
import tkinter as tk
from tkinter import ttk

from command_palette import filter_commands
import localization
from lasso_modes import LASSO_SHARED_TOOL, LASSO_INDEPENDENT_TOOL
from wand_modes import WAND_SHARED_TOOL, WAND_INDEPENDENT_TOOL
from tool_icons import COLOR_INTENSITY_TOOL, TOOLS
from shortcuts import REFERENCE_ACTIONS


# Keep this registry aligned with tool_icons.TOOLS and the controls in app.py.
TOOL_GUIDE = {
    "Naviga": (
        "Panoramica e scelta del livello sotto al puntatore.",
        "La mano muove la visuale: con «Seleziona livello / frame con clic sulla tela» attivo, clicca un elemento visibile per attivarlo e trascinalo; se l'opzione è disattiva, il trascinamento sposta la vista. Il tasto centrale sposta sempre la vista; la rotella ingrandisce o riduce.",
        "Opzioni: selezione automatica livello/frame nella scheda Selezione.",
        "Nessun modello AI richiesto.",
    ),
    "Sposta livello": (
        "Sposta i livelli o i frame selezionati sulla tela.",
        "Le quattro frecce indicano che si spostano i pixel dei livelli/frame selezionati, non il bordo della selezione. Trascina l'immagine. Se è attiva la selezione automatica, il clic seleziona prima il livello/frame visibile sotto al puntatore; Ctrl-clic aggiunge alla selezione multipla.",
        "L'aggancio a guide e righelli si regola dal pulsante Calamita vicino ai righelli. Il tasto centrale trascina la vista.",
        "Nessun modello AI richiesto.",
    ),
    "Sposta selezione": (
        "Sposta il bordo della selezione mantenendo fermi i pixel dell’immagine.",
        "Dopo aver creato una selezione, scegli questo strumento e trascina sulla tela. Il bordo può uscire dalla tela: la parte nascosta viene conservata e puoi riportarla dentro con un altro trascinamento. I pixel del livello/frame restano fermi. Ctrl+Z annulla lo spostamento.",
        "È distinto da Naviga (sposta la visuale) e Sposta livello (sposta i contenuti dei livelli/frame).",
        "Nessun modello AI richiesto.",
    ),
    "Sposta pixel selezionati": (
        "Taglia e sposta i pixel coperti dalla selezione sul livello attivo.",
        "Trascina per spostare i pixel: la selezione segue il contenuto e resta intatta anche oltre i bordi della tela. Ctrl+Z annulla lo spostamento. L'azione riguarda il livello attivo.",
        "Usa «Sposta selezione» per spostare soltanto il bordo senza toccare i pixel. I pixel portati fuori dalla tela restano nel livello e si possono recuperare spostandoli di nuovo verso l'interno.",
        "Nessun modello AI richiesto.",
    ),
    "Trasforma": (
        "Ridimensiona, ruota o deforma il contenuto selezionato con i controlli sulla tela.",
        "Trascina le maniglie. Invio applica e Esc annulla. Ctrl+T avvia la trasformazione libera anche dagli altri strumenti.",
        "Ctrl-trascina un angolo per distorcerlo; Ctrl+Alt+Shift su un angolo muove simmetricamente quello opposto. Shift vincola l'asse; senza Ctrl, Shift inverte il vincolo delle proporzioni.",
        "Nessun modello AI richiesto.",
    ),
    "Seleziona livelli con riquadro": (
        "Seleziona sulla tela più livelli o frame che intersecano il riquadro.",
        "Trascina per disegnare il rettangolo. Sono inclusi gli elementi con pixel visibili all'interno dell'area. Ctrl aggiunge gli elementi trovati a quelli già selezionati.",
        "Le opzioni di selezione e l'attivazione del livello al clic sono nella scheda Selezione.",
        "Nessun modello AI richiesto.",
    ),
    LASSO_SHARED_TOOL: (
        "Disegna una selezione poligonale condivisa tra i livelli.",
        "Clicca per aggiungere i vertici; Invio o doppio clic chiude il tracciato. Clic destro annulla il laccio aperto. Ctrl+Z rimuove i punti recenti uno alla volta.",
        "Alt o + aggiunge alla selezione, Ctrl sottrae. Shift attiva temporaneamente la calamita: senza premere il mouse mostra solo l'aggancio, un clic aggiunge un punto e trascinare col sinistro ne aggiunge lungo il percorso. Ctrl+Shift inverte la modalità del tracciato aperto. Alt-clic sulla linea inserisce un vertice, Alt-trascina lo sposta; Ctrl-clic su un vertice lo rimuove. Spazio vincola gli angoli secondo il passo scelto. Antialias assegna copertura parziale ai pixel sul bordo per ridurre i gradini; la sfumatura ammorbidisce una fascia più ampia. In Proprietà → Selezione trovi entrambe le opzioni e puoi applicare la sfumatura automaticamente al laccio.",
        "Nessun modello AI richiesto.",
    ),
    LASSO_INDEPENDENT_TOOL: (
        "Come Laccio 1, ma memorizza una selezione distinta per ogni livello o frame.",
        "Clicca per aggiungere i vertici; Invio o doppio clic chiude il tracciato. Clic destro annulla il laccio aperto. Ctrl+Z rimuove i punti recenti uno alla volta.",
        "Alt o + aggiunge, Ctrl sottrae e Shift attiva temporaneamente la calamita: clic singoli o trascinamento col sinistro aggiungono punti, mentre il semplice movimento mostra l'aggancio. Ctrl+Shift inverte la modalità del tracciato aperto. Alt-clic sulla linea inserisce un vertice, Alt-trascina lo sposta; Ctrl-clic su un vertice lo rimuove. Spazio vincola gli angoli. Antialias assegna copertura parziale ai pixel sul bordo; la sfumatura ammorbidisce una fascia più ampia. Proprietà → Selezione contiene entrambe le opzioni e l’applicazione automatica della sfumatura. L'ambito ∞ segue il livello/frame attivo.",
        "Nessun modello AI richiesto.",
    ),
    WAND_SHARED_TOOL: (
        "Seleziona aree in base alla somiglianza del colore, condividendo la maschera tra i livelli.",
        "Clicca o trascina sulle aree da selezionare. La tolleranza 0–255 regola la differenza di colore ammessa; «Solo aree contigue» limita il risultato alla regione collegata al punto cliccato.",
        "Alt o + aggiunge, Ctrl sottrae. Shift scambia una volta la modalità +/−. Puoi scegliere Nuova selezione, Aggiungi o Sottrai in Proprietà → Bacchetta / Riempi; in Selezione attiva la sfumatura automatica della bacchetta. Laccio/Bacchetta 1 usa la selezione condivisa.",
        "Nessun modello AI richiesto.",
    ),
    WAND_INDEPENDENT_TOOL: (
        "Come Bacchetta 1, ma conserva una selezione distinta per ogni livello o frame.",
        "Clicca o trascina sulle aree da selezionare. La tolleranza 0–255 regola la differenza di colore; «Solo aree contigue» limita il risultato all'area collegata.",
        "Alt o + aggiunge, Ctrl sottrae e Shift scambia la modalità +/−. Le opzioni sono in Proprietà → Bacchetta / Riempi; in Selezione attiva la sfumatura automatica. L'ambito ∞ segue il livello/frame attivo.",
        "Nessun modello AI richiesto.",
    ),
    COLOR_INTENSITY_TOOL: (
        "Crea una selezione proporzionale alla presenza del colore campionato nei pixel.",
        "Clicca un pixel: il campione vale 100% e le componenti più deboli diventano selezioni parziali. Ctrl sottrae; Alt o + aggiunge.",
        "Per visualizzare i pesi e attivare/disattivare le fasce colorate, usa la scheda Selezione. Il campionamento avviene dal livello attivo.",
        "Nessun modello AI richiesto.",
    ),
    "Pennello": (
        "Dipinge sul livello attivo usando il colore di primo piano.",
        "Trascina sulla tela. Alt temporaneo campiona un colore sotto il puntatore. Una selezione limita la pennellata alla sua area; Ctrl+Z annulla un intero tratto.",
        "Il pannello Opzioni strumento si apre quando selezioni l’icona Pennello. In Strumento → Pennello e gomma, scheda Impostazioni pennello, trovi il tipo rapido (morbido, duro, Matita, Aerografo, Pennino calligrafico, Quadrato netto), punta, dimensione, opacità, bordo, durezza, flusso, spaziatura e stabilizzazione del tratto (0–100). La scheda Pennelli mostra anteprime dei tipi e i preset personalizzati.",
        "Nessun modello AI richiesto.",
    ),
    "Gomma": (
        "Riduce o rimuove la trasparenza dei pixel sul livello attivo.",
        "Trascina per cancellare. La selezione limita i pixel modificati; Ctrl+Z annulla un tratto.",
        "Pennello e gomma usano lo stesso pannello. Nella scheda Impostazioni pennello trovi forma, dimensione, opacità, bordo, durezza, flusso, spaziatura e stabilizzazione del tratto (0–100); la scheda Pennelli contiene i tipi rapidi con anteprima e i preset personalizzati.",
        "Nessun modello AI richiesto.",
    ),
    "Riempi": (
        "Riempie un'area con il colore di primo piano oppure ricostruisce il contenuto di una selezione.",
        "Clicca per riempire l'area di colore; una selezione attiva limita l'operazione. Per la ricostruzione scegli «Riempi in base al contenuto della selezione» nelle Proprietà.",
        "Proprietà → Colore e pennello: colore, opacità, tolleranza e contiguità. Il riempimento contestuale offre area sorgente, motore, metodo, dettaglio, margine e fusione bordo. Alt temporaneo campiona un colore.",
        "Il riempimento standard è locale. Il riempimento contestuale usa i motori installati indicati nel controllo Motore; non richiede un modello generativo AI.",
    ),
    "Ritaglia": (
        "Ritaglia la tela o ne estende i bordi.",
        "Trascina per creare il rettangolo e trascina i bordi per correggerlo. Invio o «Applica ritaglio» conferma; Esc o «Annulla riquadro ritaglio» annulla. L'estensione crea aree trasparenti.",
        "Proprietà → Ritaglia: aggancio ai pixel visibili, distanza di aggancio e adattamento al contenuto. Nella sovrapposizione video l'applicazione interessa i frame attivi.",
        "Nessun modello AI richiesto.",
    ),
    "Contagocce": (
        "Campiona il colore del pixel sotto il puntatore.",
        "Clicca un pixel per impostarlo come colore di primo piano. Alt svolge temporaneamente la stessa funzione mentre usi Pennello o Riempi.",
        "Clicca i campioni colore per scegliere primo piano/sfondo. Il pannello Colore permette anche di invertire i due colori.",
        "Nessun modello AI richiesto.",
    ),
    "Timbro clone": (
        "Copia pixel da una sorgente a un'altra zona del livello.",
        "Alt-clic imposta il punto sorgente, poi trascina sulla destinazione. Ctrl+Z annulla il tratto.",
        "Proprietà → Clone e marionetta: sorgente di campionamento, allineamento e modalità; Colore e pennello: raggio, opacità, durezza, flusso, spaziatura e forma. Sono disponibili flip orizzontale/verticale e rotazione della sorgente.",
        "Nessun modello AI richiesto.",
    ),
    "Marionetta": (
        "Deforma un livello tramite perni e una mesh adattata al soggetto.",
        "Clicca per aggiungere perni e trascinali per deformare. Alt vicino a un perno attiva la rotazione. Usa Applica per confermare o Annulla modifica per scartare.",
        "Proprietà → Clone e marionetta: dimensione dei poligoni Grandi/Normali/Piccoli e mostra mesh (H). Alt vicino al perno ruota dal controllo circolare; Delete elimina il perno attivo.",
        "Nessun modello AI richiesto.",
    ),
    "Liquify": (
        "Deforma localmente il livello con un pennello e una preview separata.",
        "Scegli una modalità e trascina sull'immagine. Applica conferma; Annulla chiude senza modificare il documento. Ogni tratto può essere annullato o ripetuto nella finestra.",
        "La finestra Liquify contiene Spingi, Ricostruisci, Leviga, Ruota oraria/antioraria, Sgonfia e Gonfia, oltre a raggio, intensità e velocità. La selezione limita la deformazione.",
        "Usa librerie locali di elaborazione; nessun modello AI esterno richiesto.",
    ),
    "Riconosci soggetto (IA)": (
        "Analizza il livello attivo e crea una maschera/selezione del soggetto.",
        "Scegli modello e parametri nella scheda IA, poi premi Riconosci soggetto. Cancella sfondo IA applica la maschera ai pixel; l'anteprima IA resta reversibile finché non scegli un'azione.",
        "La scheda IA include modello, risoluzione di analisi (InSPyReNet è fissa a 1024), soglie, bordo, sfumatura, fascia trasparenza e correzione aloni.",
        "Richiede il runtime e il modello scelto disponibili nel percorso Modelli. Se il modello non è installato o la memoria è insufficiente, scegli un modello più leggero o una modalità supportata.",
    ),
    "Cancella sfondo IA": (
        "Applica ai pixel la maschera generata dal riconoscimento del soggetto.",
        "Prima usa Riconosci soggetto. Controlla l'anteprima, poi premi Cancella sfondo IA; in alternativa mantieni la selezione o annulla l'anteprima. Le modifiche applicate sono annullabili con Ctrl+Z.",
        "Usa i parametri e il modello scelti nella scheda IA. La correzione aloni e la fascia di trasparenza influenzano il bordo del soggetto.",
        "Richiede una maschera IA già calcolata per il livello attivo; il modello e il runtime richiesti sono gli stessi di Riconosci soggetto.",
    ),
    "Ingrandisci IA": (
        "Aumenta la risoluzione di tutti i livelli del progetto immagine mantenendo alpha e posizioni.",
        "Apri Ingrandisci IA, scegli modello e fattore ×2/×3/×4, calcola l'anteprima e premi Applica al progetto.",
        "La finestra mostra se il modello è installato e permette di scegliere calcolo, dispositivo e dimensione delle porzioni.",
        "Richiede i pesi del modello scelto e le librerie/runtime indicati nella finestra. Per ora non elabora direttamente i progetti video.",
    ),
    "Genera o trasforma immagine (IA locale)": (
        "Crea un’immagine da testo oppure varia una foto di partenza con un modello locale.",
        "Apri Immagine → Genera o trasforma immagine, scegli il modo Da testo o Trasforma immagine, poi profilo e prompt. Usa la cronologia per recuperare i risultati.",
        "Le opzioni dipendono dal profilo: prompt, immagine iniziale, trasformazione e parametri del motore.",
        "È opzionale e richiede il runtime e i modelli del profilo configurati nel catalogo locale; i pesi non sono inclusi automaticamente nel progetto.",
    ),
    "Modifica immagine mantenendo la struttura (ControlNet)": (
        "Cambia contenuto o stile partendo da un’immagine e seguendone forme e contorni.",
        "Apri Immagine → Modifica immagine mantenendo la struttura, scegli un’immagine o la composizione aperta, imposta prompt e forza della struttura, poi calcola e conferma il risultato.",
        "Le opzioni esposte dipendono dal backend strutturale installato.",
        "Funzione opzionale: richiede backend, modelli ControlNet/LCM e relative dipendenze disponibili localmente.",
    ),
}


# This list documents the actual bindings in app.py and shortcuts.py. Update it
# whenever those bindings or the menu paths change.
QUICK_SHORTCUTS = [
    ("Ctrl+O", "Apri file…", "File → Apri file…", "Apre immagini e progetti in una nuova scheda."),
    ("Ctrl+W", "Chiudi scheda", "File → Chiudi scheda", "Chiude il documento attivo."),
    ("Ctrl+Z", "Annulla", "Modifica → Annulla", "Annulla l'ultima modifica; durante un laccio aperto rimuove i punti recenti."),
    ("Ctrl+Y", "Ripristina", "Modifica → Ripristina", "Ripristina l'ultima modifica annullata."),
    ("Ctrl+C", "Copia", "Modifica → Copia", "Copia i pixel selezionati o i livelli/frame selezionati negli appunti interni."),
    ("Ctrl+X", "Taglia", "Modifica → Taglia", "Copia e cancella i pixel selezionati."),
    ("Ctrl+V", "Incolla in nuovo livello", "Modifica → Incolla nuovo livello", "Incolla gli appunti interni come nuovo livello o frame."),
    ("Ctrl+Shift+V", "Incolla qui", "Modifica → Incolla qui", "Incolla i pixel copiati nel livello attivo."),
    ("Ctrl+J", "Duplica livello", "Livelli → Duplica livello", "Duplica i livelli o frame selezionati."),
    ("Ctrl+T", "Trasformazione libera", "Livelli → Trasformazione libera", "Avvia la trasformazione del contenuto selezionato."),
    ("Ctrl+E", "Unisci sotto", "Livelli → Unisci sotto", "Unisce il livello attivo con quello sottostante."),
    ("Ctrl+Shift+E", "Unisci visibili", "Livelli → Unisci visibili", "Unisce i livelli visibili."),
    ("F2", "Rinomina livello", "Livelli → Rinomina…", "Rinomina il livello selezionato."),
    ("Ctrl+I", "Inverti selezione", "Selezione → Inverti", "Inverte la maschera di selezione."),
    ("Ctrl+D", "Deseleziona", "Selezione → Deseleziona", "Rimuove la selezione attiva."),
    ("Ctrl+A", "Seleziona tutto / opzione calamita laccio", "Selezione → Seleziona tutto; Proprietà → Selezione", "Normalmente seleziona tutta la tela; con il laccio attiva/disattiva i punti solo sui bordi agganciati."),
    ("Delete", "Azione contestuale", "Livelli, Video o selezione", "Nel pannello Livelli elimina i livelli selezionati; in Video elimina i frame selezionati; con Marionetta elimina il perno attivo; con un laccio aperto rimuove l'ultimo punto; sulla tela, con una selezione, cancella i pixel; con Naviga/Sposta livello senza selezione di pixel elimina i livelli selezionati."),
    ("Ctrl+Tab", "Documento successivo", "Schede documento", "Passa alla scheda documento successiva."),
    ("Ctrl+Shift+Tab", "Documento precedente", "Schede documento", "Passa alla scheda documento precedente."),
    ("Ctrl+Shift+P", "Cerca comandi", "Visualizza o Guida → Cerca comandi…", "Apre la palette di comandi ricercabile."),
    ("Enter", "Conferma strumento", "Contestuale alla trasformazione, ritaglio o laccio", "Applica trasformazione/ritaglio oppure chiude il laccio."),
    ("Esc", "Annulla strumento", "Contestuale alla trasformazione, ritaglio o laccio", "Annulla trasformazione/ritaglio oppure annulla il laccio aperto."),
    ("X", "Scambia colori primo piano/sfondo", "Pannello Colore → Scambia", "Inverte i due colori; non funziona mentre si scrive in un campo di testo."),
    ("Alt", "Modificatore contestuale", "Opzioni dello strumento attivo", "Aggiunge una selezione con laccio/bacchetta; campiona la sorgente del clone con Alt-clic; attiva il contagocce temporaneo con Pennello/Riempi; vicino a un perno Marionetta ruota."),
    ("+", "Aggiungi alla selezione", "Opzioni Laccio/Bacchetta", "Aggiunge al laccio o alla selezione della bacchetta."),
    ("Shift", "Calamita laccio / scambia modalità bacchetta", "Proprietà → Selezione o Bacchetta", "Con il laccio il semplice movimento mostra l'aggancio, un clic aggiunge un punto e trascinare col sinistro ne aggiunge lungo il percorso; con la bacchetta scambia la modalità +/−."),
    ("Ctrl+Shift", "Inverti modalità laccio aperto", "Proprietà → Selezione", "Inverte aggiunta/sottrazione del tracciato laccio attivo a ogni pressione della combinazione."),
    ("Spazio", "Vincolo angolare laccio", "Proprietà → Selezione → Angoli con Spazio", "Mentre si disegna il laccio vincola la direzione al passo angolare scelto."),
    ("Alt+clic / Alt+trascina", "Modifica vertici laccio", "Proprietà → Selezione", "Alt-clic sulla linea inserisce un vertice; Alt-trascina un vertice lo sposta. Ctrl-clic elimina un vertice."),
    ("H", "Mostra/nascondi mesh Marionetta", "Proprietà → Marionetta attiva", "Quando Marionetta è attiva, mostra o nasconde la mesh."),
    ("Rotella", "Zoom sulla posizione del puntatore", "Sopra la tela", "Ingrandisce o riduce la vista attorno al puntatore."),
    ("Tasto centrale + trascina", "Sposta la vista", "Sopra la tela", "Trascina per spostare la vista senza cambiare strumento."),
    ("Ctrl+rotella", "Sposta la vista in orizzontale", "Sopra la tela", "Scorre la vista verso destra o sinistra."),
    ("Shift+rotella", "Sposta la vista in verticale", "Sopra la tela", "Scorre la vista verso l'alto o il basso."),
]


def _scrollable_text(parent):
    frame = ttk.Frame(parent)
    text = tk.Text(frame, wrap="word", padx=12, pady=10, relief="flat",
                   bg="#20252b", fg="#e7edf3", insertbackground="white",
                   font=("Segoe UI", 10), state="disabled")
    scroll = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
    text.configure(yscrollcommand=scroll.set)
    text.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")
    return frame, text


class HelpCenter:
    def __init__(self, root, open_palette, edit_shortcuts=None, shortcut_values=None):
        self.root = root
        self.open_palette = open_palette
        self.edit_shortcuts = edit_shortcuts
        self.shortcut_values = shortcut_values or (lambda: {})
        self.window = None
        self.tool_records = []
        self.shortcut_records = []

    def show(self, section="tools"):
        if self.window is not None and self.window.winfo_exists():
            self.window.deiconify()
            self.window.lift()
            self._select_section(section)
            return
        window = tk.Toplevel(self.root)
        self.window = window
        window.title("Guida — strumenti e comandi rapidi")
        window.transient(self.root)
        window.geometry("1020x700")
        window.minsize(780, 520)
        outer = ttk.Frame(window, padding=10)
        outer.pack(fill="both", expand=True)
        self.notebook = ttk.Notebook(outer)
        self.notebook.pack(fill="both", expand=True)
        self.tool_tab = ttk.Frame(self.notebook, padding=8)
        self.shortcut_tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(self.tool_tab, text="Istruzioni strumenti")
        self.notebook.add(self.shortcut_tab, text="Comandi rapidi")
        self._build_tools()
        self._build_shortcuts()
        footer = ttk.Frame(outer)
        footer.pack(fill="x", pady=(8, 0))
        ttk.Button(footer, text="Cerca comandi…", command=self.open_palette).pack(side="left")
        ttk.Label(footer, text="La palette lancia i comandi; questa guida ne descrive uso e scorciatoie.").pack(side="left", padx=10)
        ttk.Button(footer, text="Chiudi", command=window.destroy).pack(side="right")
        window.bind("<Escape>", lambda _event: (window.destroy(), "break")[1])
        self._select_section(section)

    def _select_section(self, section):
        if not hasattr(self, "notebook"):
            return
        self.notebook.select(self.shortcut_tab if section == "shortcuts" else self.tool_tab)

    def _build_tools(self):
        tab = self.tool_tab
        ttk.Label(tab, text=localization.tr("Cerca uno strumento o un'operazione IA")).pack(anchor="w")
        query = tk.StringVar(master=tab)
        self.tool_query = query
        search = ttk.Entry(tab, textvariable=query)
        search.pack(fill="x", pady=(4, 8))
        content = ttk.Frame(tab)
        content.pack(fill="both", expand=True)
        content.columnconfigure(1, weight=1)
        content.rowconfigure(0, weight=1)
        left = ttk.Frame(content)
        left.grid(row=0, column=0, sticky="nsew")
        left.rowconfigure(0, weight=1)
        left.columnconfigure(0, weight=1)
        self.tool_list = tk.Listbox(left, width=34, exportselection=False,
                                    activestyle="none", bg="#252a30", fg="#e8edf2",
                                    selectbackground="#285d80", selectforeground="white")
        self.tool_list.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(left, orient="vertical", command=self.tool_list.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.tool_list.configure(yscrollcommand=scroll.set)
        self.tool_detail_frame, self.tool_detail = _scrollable_text(content)
        self.tool_detail_frame.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self.tool_records = []
        seen = set()
        for name in [*TOOLS, "Riconosci soggetto (IA)", "Cancella sfondo IA", "Ingrandisci IA",
                     "Genera o trasforma immagine (IA locale)", "Modifica immagine mantenendo la struttura (ControlNet)"]:
            if name in seen:
                continue
            seen.add(name)
            info = TOOL_GUIDE.get(name)
            if info:
                summary, usage, options, requirements = info
                self.tool_records.append({"source_category": "Strumenti", "source_label": name,
                    "source_summary": summary, "source_usage": usage, "source_options": options,
                    "source_requirements": requirements})
        self._localize_tool_records()
        self._refresh_list(query, self.tool_list, self.tool_records,
                           lambda item: self._show_tool(item))
        self.tool_list.focus_set()
        search.focus_set()

    def _build_shortcuts(self):
        tab = self.shortcut_tab
        header=ttk.Frame(tab);header.pack(fill="x")
        ttk.Label(header, text=localization.tr("Cerca tasto, comando o percorso nel menu")).pack(side="left",anchor="w")
        if self.edit_shortcuts is not None:
            ttk.Button(header,text="Modifica i comandi rapidi…",
                       command=self.edit_shortcuts).pack(side="right",padx=(8,0))
        query = tk.StringVar(master=tab)
        self.shortcut_query = query
        search = ttk.Entry(tab, textvariable=query)
        search.pack(fill="x", pady=(4, 8))
        content = ttk.Frame(tab)
        content.pack(fill="both", expand=True)
        content.columnconfigure(1, weight=1)
        content.rowconfigure(0, weight=1)
        left = ttk.Frame(content)
        left.grid(row=0, column=0, sticky="nsew")
        left.rowconfigure(0, weight=1)
        left.columnconfigure(0, weight=1)
        self.shortcut_list = tk.Listbox(left, width=42, exportselection=False,
                                         activestyle="none", bg="#252a30", fg="#e8edf2",
                                         selectbackground="#285d80", selectforeground="white")
        self.shortcut_list.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(left, orient="vertical", command=self.shortcut_list.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.shortcut_list.configure(yscrollcommand=scroll.set)
        self.shortcut_detail_frame, self.shortcut_detail = _scrollable_text(content)
        self.shortcut_detail_frame.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self.shortcut_sources = QUICK_SHORTCUTS
        self._localize_shortcut_records()
        self._refresh_list(query, self.shortcut_list, self.shortcut_records,
                           lambda item: self._show_shortcut(item))

    def _localize_tool_records(self):
        for item in self.tool_records:
            item["category"] = localization.tr(item["source_category"])
            item["label"] = localization.tr(item["source_label"])
            for field in ("summary", "usage", "options", "requirements"):
                item[field] = localization.tr(item[f"source_{field}"])
            source_text = " ".join(item[f"source_{field}"] for field in
                                   ("label", "summary", "usage", "options", "requirements"))
            display_text = " ".join(item[field] for field in
                                    ("label", "summary", "usage", "options", "requirements"))
            item["keywords"] = f"{source_text} {display_text}"

    def _localize_shortcut_records(self):
        localized = []
        for key, label, path, detail in self.shortcut_sources:
            action=REFERENCE_ACTIONS.get(label)
            shortcut_values=getattr(self,'shortcut_values',None)
            if action and callable(shortcut_values):
                key=shortcut_values().get(action,key)
            translated_path = " → ".join(localization.tr(part.strip()) for part in path.split("→"))
            localized.append({
                "category": localization.tr("Tasti"), "shortcut": key,
                "label": localization.tr(label), "menu_path": translated_path,
                "keywords": f"{key} {label} {path} {detail} {translated_path} "
                            f"{localization.tr(detail)} {localization.tr(label)}",
                "detail": localization.tr(detail),
            })
        self.shortcut_records[:] = localized

    def refresh_language(self):
        """Refresh custom list and text widgets after the app language changes."""
        if self.window is None or not self.window.winfo_exists():
            return
        self._localize_tool_records()
        self._localize_shortcut_records()
        if hasattr(self, "tool_refresh"):
            self.tool_refresh()
        if hasattr(self, "shortcut_refresh"):
            self.shortcut_refresh()

    def _refresh_list(self, query, listbox, records, show_item):
        visible = []

        def refresh(*_):
            visible[:] = filter_commands(records, query.get())
            listbox.delete(0, "end")
            for item in visible:
                prefix = f"{item['shortcut']}    " if item.get("shortcut") else ""
                listbox.insert("end", prefix + item["label"])
            if visible:
                listbox.selection_set(0)
                listbox.activate(0)
                show_item(visible[0])
            else:
                show_item(None)

        def selected(_event=None):
            indices = listbox.curselection()
            if indices and indices[0] < len(visible):
                show_item(visible[indices[0]])

        query.trace_add("write", refresh)
        listbox.bind("<<ListboxSelect>>", selected)
        if listbox is getattr(self, "tool_list", None):
            self.tool_refresh = refresh
        elif listbox is getattr(self, "shortcut_list", None):
            self.shortcut_refresh = refresh
        refresh()

    @staticmethod
    def _set_text(widget, content):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", content)
        widget.tag_configure("locale_rtl", justify="right")
        widget.tag_remove("locale_rtl", "1.0", "end")
        if localization.is_rtl():
            widget.tag_add("locale_rtl", "1.0", "end")
        widget.configure(state="disabled")

    def _show_tool(self, item):
        if item is None:
            self._set_text(self.tool_detail, localization.tr("Nessun risultato. Modifica la ricerca."))
            return
        content = (f"{item['label']}\n\n{item['summary']}\n\n{localization.tr('COME SI USA')}\n{item['usage']}\n\n"
                   f"{localization.tr('MODIFICATORI E OPZIONI')}\n{item['options']}\n\n"
                   f"{localization.tr('REQUISITI')}\n{item['requirements']}")
        self._set_text(self.tool_detail, content)

    def _show_shortcut(self, item):
        if item is None:
            self._set_text(self.shortcut_detail, localization.tr("Nessun risultato. Modifica la ricerca."))
            return
        content = (f"{item['shortcut']}\n\n{localization.tr('COMANDO')}\n{item['label']}\n\n"
                   f"{localization.tr('PERCORSO')}\n{item['menu_path']}\n\n"
                   f"{localization.tr('DETTAGLI')}\n{item['detail']}")
        self._set_text(self.shortcut_detail, content)
