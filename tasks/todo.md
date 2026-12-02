# Avanzamento variante Photoshop

- [x] Creare una copia sorgente separata dalla versione originale.
- [x] Dare alla variante un titolo finestra riconoscibile e un launcher dedicato.
- [x] Isolare configurazioni e cache; evitare che il launcher GPU aggiorni l'ambiente comune.
- [x] Aggiungere i percorsi dei modelli condivisi senza copiare i 3,5 GB di pesi.
- [x] Inventariare le funzioni attuali, individuare gap UI/PhotoCraft e fissare la baseline della suite.
- [x] Registrare una baseline end-to-end per zoom, selezione e pennello su un documento di riferimento.
- [x] Organizzare menu, barra opzioni e pannelli mantenendo i binding correnti; aggiungere aree di lavoro nominabili, caricabili e cancellabili.
- [x] Aggiungere una ricerca rapida per i comandi dei menu senza alterarne i callback.
- [x] Spostare la X di chiusura dalla barra laterale dentro la scheda documento, conservando conferma salvataggio e chiusura col tasto centrale.
- [x] Creare un selettore colori integrato con tabella cromatica, primo piano/sfondo, RGB/HEX e contagocce su tela.
- [x] Pannelli staccabili/riagganciabili, riordinabili e spostabili tra i due gruppi dock; visibilità, gruppo, ordine e geometrie persistono.
- [x] Esporre il laccio personalizzato con due modalità marcate `1` (selezione condivisa) e `∞` (selezioni indipendenti per livello/frame), preservando tutte le interazioni esistenti.
- [x] Aggiungere due bacchette distinguibili `1`/`∞`, correggere il campionamento quando il punto è trasparente nel livello attivo ma bianco nella composizione visibile, e provarle su livelli spostati del progetto dell'utente.
- [x] Rendere realmente trascinabili le icone degli strumenti e persisterne l'ordine; verificare clic e drag/drop nella finestra reale.
- [ ] Correggere la chiusura tramite X nella scheda (il `ttk.Notebook.bbox()` di Windows può restituire larghezza zero): clic e chiusura di un documento pulito verificati; manca la prova con modifiche pendenti.
- [x] Salvare il file di prova in una copia `.scontorno`, chiudere e riaprire quella copia; controllare immagini, offset, attivazione dei livelli e selezione senza sovrascrivere l'originale.
- [x] Pennello, gomma e clone supportano punte rotonde/quadrate/diamante, preset nominati, controlli indipendenti per strumento, flusso e spaziatura. Timbro clone mantiene sorgente, allineamento, campionamento e modalità già presenti.
- [x] Implementare Liquify Spingi, Ricostruisci, Leviga, Ruota oraria/antioraria, Sgonfia e Gonfia: anteprima a griglia ridotta, undo/redo, rispetto della selezione e rendering finale a piena qualità in background. Restano da valutare i pennelli Freeze/Thaw/Lasso e Push Left e il confronto qualità su immagini utente.
- [x] Selezionare e aggiungere le opzioni a maggior valore: flusso/spaziatura e punte per clone/pennello, più sette modalità Liquify con anteprima ridotta e applicazione completa asincrona.
- [x] Ottimizzare i colli di bottiglia misurati e registrare confronti prima/dopo nei casi in cui il profilo mostrava lavoro evitabile.
- [x] Eseguire controlli di regressione finali e confermare che l'originale resta invariato.

## Incremento richiesto: dock, Storia e clone

- [x] Aggiungere maniglie drag e sgancio/riaggancio persistente per barra comandi e barra strumenti.
- [x] Trascinare le schede pannello per riordinarle, spostarle tra i gruppi o renderle flottanti.
- [x] Aggiungere Storia dockata per default, con stati selezionabili e snapshot nominabili/ripristinabili per documento.
- [x] Rendere le icone degli strumenti più riconoscibili mantenendo lo stile cyberpunk minimale.
- [x] Aggiungere flip orizzontale/verticale e rotazione del campione al Timbro clone; includere i parametri in impostazioni e preset.
- [ ] Controllare nell'interfaccia il trascinamento/dock delle barre e dei pannelli e provare snapshot e trasformazioni del clone su un'immagine di prova.

## Layout, righelli e calamita

- [x] Correggere il trascinamento della barra strumenti: mantenere la cattura del mouse per tutto il gesto e applicare il docking solo al rilascio, con anteprima del target.
- [x] Aggiungere `Visualizza > Finestre e barre` per nascondere/riaprire ogni pannello o barra; salvare anche la visibilità nei layout.
- [x] Aggiungere un comando per ripristinare pannelli, barre e righelli alla disposizione predefinita.
- [x] Aggiungere righelli in pixel sincronizzati con zoom e pan, più calamita nell’angolo che aggancia il gruppo di livelli selezionato alle tacche principali al rilascio.
- [ ] Verifica manuale nella finestra reale: trascinare la barra strumenti, provare dock/float, nascondere/riaprire finestre, ripristinare il layout e verificare coordinate e calamita con un documento aperto.

## Nuovo obiettivo: workspace modulare e guide

- [x] Mappare i contenitori correnti e progettare zone di docking comuni per barre, dock intero e singoli pannelli, con target di rilascio visibili.
- [x] Consentire a barra comandi e barra strumenti il docking anche accanto/nei gruppi dei pannelli; rendere trascinabile l'intera struttura `Livelli`/`Video` e il dock inferiore.
- [x] Riparare il ciclo stacca/riaggancia dei pannelli in tutte le zone valide e mostrare anteprima coerente prima del rilascio.
- [x] Permettere di impilare barre e pannelli come schede; aggiungere X che nasconde la scheda e comando Visualizza per riaprirla senza perdere lo stato.
- [x] Persistenza di gruppi, finestre, visibilità, geometrie, ordine tab e ordine strumenti; reset predefinito senza eliminare i layout nominati.
- [x] Rendere le icone immediatamente riconoscibili mantenendo stile cyberpunk; migliorare gerarchia, spaziatura, feedback e inversione nel selettore colori.
- [x] Aggiungere guide trascinabili dai righelli; distinguere chiaramente calamita attiva/disattiva e agganciare ai guide i livelli selezionati conservando gli offset del gruppo.
- [x] Verifica manuale nella finestra reale: dock pannelli a sinistra/destra, distacco e riaggancio flottante, chiusura/riapertura schede, reset, righelli, guide e calamita; regressione automatizzata completa. La versione originale è rimasta intatta.
- [x] Verificare che Barra comandi e Strumenti siano intercambiabili sui quattro lati della finestra e del dock Video/Livelli, mantenendo il gruppo a schede disponibile; copertura con test Tk reale e verifiche delle destinazioni.

## Obiettivo corrente: AutomAzioneHC — layout affidabile e flussi fluidi

Perimetro: solo la variante `outputs/ScontornoStudio-Photoshop`; la versione originale `outputs/ScontornoStudio` resta separata e invariata.

- [x] Barra comandi in basso resta sopra il footer e l’anteprima coincide con la posizione reale dopo il rilascio; i dock laterali di Strumenti/Barra comandi sono pane fratelli di Video/Livelli, all’esterno del gruppo; lo svuotamento dello slot non lascia pane vuoti.
- [x] Entrambe le barre offrono le stesse destinazioni e sono intercambiabili: lati della finestra, lati del gruppo Video/Livelli e gruppi a schede.
- [x] Verificare con Tk reale il trascinamento (pressione, movimento, rilascio), Barra comandi sui lati della finestra e su ciascun bordo di Video/Livelli, e Strumenti sopra/sotto o ai lati di Video/Livelli; barre mappate e slot visibili durante i passaggi.
- [x] Aggiungere test Tk reali per geometria, visibilità, priorità dei target, slot svuotati e ripristino; test d'integrazione con `Studio` completo per barra/footer inferiori, Strumenti esterno al dock Video/Livelli e slot rimosso al reset; regressione completa aggiornata (**229 test passati**).
- [x] Posizionare l'anteprima inferiore della Barra comandi usando il bordo reale del corpo editor e l'altezza richiesta della barra; verificare la posizione della finestra fantasma Tk e confrontarla con la barra dockata.
- [x] Rendere esterni al gruppo Video/Livelli i dock laterali e spostare le anteprime a sinistra/destra fuori dal gruppo; verificare che i pane siano fratelli e che non si sovrappongano a schede e contenuti.
- [x] Verificare con trascinamento reale Tk entrambe le barre su tutti i lati della finestra e del dock Video/Livelli; ridurre la priorità del bordo esterno che intercettava il bordo superiore del dock vicino.
- [x] Verificare il comando di ripristino layout: rimette barra comandi e Strumenti nelle posizioni iniziali e rilascia lo slot dock precedente; test del comando e verifica Tk reale.
- [x] Velocizzare la bozza di Trasforma mantenendo riquadro e dimensione di destinazione; il risultato al rilascio resta a qualità completa.
- [x] Velocizzare lo spostamento multilivello ad alto zoom riusando il composito del gruppo durante il gesto (**22,95 → 8,83 ms** nel compositore viewport).
- [x] Ridurre i ritorni lenti tra viewport recenti di una selezione densa (**44,06 → 2,95 ms** con cache delle ultime quattro viste bitmap).
- [x] Evitare la ricreazione della PhotoImage e dell'item Canvas per ogni frame del player (**14,78 → 11,51 ms** nel test Tk).
- [x] Durante il playback usare ridimensionamento rapido dei frame con Lanczos preciso in pausa; sulla sequenza PNG **51,29 → 26,03 ms/frame**, Lanczos fermo pixel-identico e fallback se OpenCV non carica.
- [x] Ridurre il tempo di estrazione video con PNG lossless livello 3: MP4 sintetico 60×720p **13,94 → 7,78 s**, pixel identici e cache **+7,3%**.
- [x] Saltare il prefetch di un frame superato durante uno spostamento timeline: richiesta corrente **51,23 → 25,59 ms** nel test controllato con 25 ms di carico per frame; regressione verifica ordine dei caricamenti.
- [x] Usare PNG lossless livello 3 anche per output RGBA e checkpoint maschera: nei salvataggi atomici campionati **−2,8%** (RGBA) e **−5,8%** (maschere), pixel identici e crescita dimensione **+3,6%/+6,5%**.
- [x] Rendere leggera la preview di Trasforma al rilascio e applicare il risultato bicubico completo nel worker; confrontare la preview ferma e quella durante il drag.
- [x] Applicare il proxy direttamente alla Distorsione libera: sorgente premoltiplicata in cache e warp del solo output visibile; **308,2 → 52,6 ms** mediani nel confronto intercalato (**5,86×**) e nessun cambio alla warp finale.
- [x] Misurare il primo render di una selezione densa su un viewport mai visto; bitmap Tk **~44–53 ms**. Provata un'alternativa PhotoImage RGBA, non terminata entro 40 s; nessuna sostituzione più rapida e sicura mantenuta.
- [x] Misurare aggiornamenti lista Video fino a 5.000 righe; il toggle singolo resta a 2,26 ms e il bulk da 1.000 righe a 10,24 ms, senza indicazione di un collo di bottiglia ricorrente.
- [x] Profilare la preparazione dei frame prima/dopo su sequenza sintetica e isolare il costo del filtro di ridimensionamento.
- [x] Profilare estrazione reale tramite ffmpeg con MP4 temporaneo da 60 frame; livello PNG 3 velocizza l'importazione **1,79×** a pixel invariati.
- [x] Confrontare PNG livello 6/3 su una clip ffmpeg esistente 120×720p: **13,74 → 9,40 s**, frame identici, cache **+9,6%**; clip di soli 5 secondi, quindi il video lungo resta da misurare.
- [x] Limitare la ricerca delle toppe contestuali ai donatori e alla regione ancora da riempire: **1,246 → 0,062 s** sul campione localizzato, output identico (**20,1×**); l'aggiornamento locale del supporto da solo dà **1,51×**.
- [x] Evitare che un pixel isolato forzi l'intero contorno semplice sulle bitmap Tk: sul campione `girl-1`, il disegno passa da **14,41 a 4,69 ms** mediani (**3,07×**), mantenendo visibile il frammento e invariata la maschera; la regressione completa aggiornata passa (**229 test**).
- [x] Evitare che un frammento isolato 2×2 px forzi una selezione reale sul percorso bitmap: `girl-1` passa da **28,74 a 10,07 ms** (**2,85×**) sul render Tk completo, senza cambiare la maschera; confronto A/B del fallback raster documentato in `PERF.md`.
- [x] Spezzare il primo disegno bitmap dei contorni densi in callback Tk per tile: il blocco massimo mediano passa da **54,77 a 6,82 ms** e i pixel del bordo restano identici. Il completamento totale passa però da **54,77 a 87,42 ms**; documentato il compromesso tra reattività e tempo totale.
- [x] Misurare l'importazione completa di un video reale 720p di 154 s: **400,44 → 188,05 s**, frame identici, cache di circa **3,41 GiB**.
- [x] Misurare il cambio frame dalla timeline Tk su video reale 720p: caricamento sincrono **75,19 ms** contro **51,57 ms** con frame vicino già in cache (**31%** meno latenza mediana); **44/44** cache hit e pixel identici.
- [x] Misurare il playback Tk su una sequenza reale estratta a 1280×720: il prefetch attuale mantiene circa **27–32 fps** sul target 30 fps; senza prefetch scende a **21–22 fps**. Tenere il prefetch del frame vicino.
- [x] Verificare un ridimensionamento lineare più veloce nel player: il costo isolato scende **3,44 → 1,15 ms**, ma il playback resta circa **29,4 fps** in entrambi i casi; nessuna modifica perché il guadagno non arriva all'utente.
- [x] Riprodurre l'intera clip reale disponibile: tutti i **240 frame 1280×720** sono apparsi almeno una volta in **9,6 s**, il ciclo si è ripetuto e il player è rimasto attivo; **27,3 fps** medi, p95 **51,9 ms** tra aggiornamenti.
- [ ] Verificare il playback prolungato sulla sorgente da **154 s** nell'app completa. Il probe già fatto ha attraversato tutti i **4.625 frame** usando `AnimationPreview` della variante corretta, ma un harness Tk separato ha letto i frame direttamente da OpenCV: non ha attraversato il loader, la cache e la finestra principale dell'app.
- [x] Dal canvas, `Canc` rimuove i livelli/frame selezionati con Sposta quando non c'è una selezione di pixel; con una selezione attiva cancella ancora i pixel. Cancellazione durante drag e regressioni di routing verificate.
- [x] Regressione aggiornata dopo docking, contorno a tile, `Canc`, Trasforma in background e miniature `.aahc`: **248 test** passano, con `py_compile` senza errori.
- [x] Aggiornare `PERF.md` e `tasks/feature_inventory.md` con i confronti A/B, i riferimenti PhotoCraft e l'esito della regressione di questo incremento.
- [x] Sistemare le miniature `.aahc`: supporto dell'helper Shell aggiornato, immagine composita più logo AutomAzioneHC visibili in Esplora file, registrazione HKCU ripristinabile; verificata richiesta reale all'helper e vista Explorer.
- [x] Annotare in `INSTALLER-REQUIREMENTS.md` tutti i componenti, le chiavi per utente, i passaggi di aggiornamento cache e il rollback richiesti dal futuro installer.
- [x] Accelerare il render finale della Marionetta parallelizzando le righe del renderer TPS, mantenendo i pixel finali identici; quattro thread riducono il render su 1600×1000 da **985 a 562 ms** e la regressione completa passa (**249 test**).
