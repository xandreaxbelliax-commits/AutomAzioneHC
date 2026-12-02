# Piano: Scontorno Studio, variante ispirata a Photoshop

## Obiettivo

Sviluppare in `ScontornoStudio-Photoshop` un'evoluzione separata dell'editor con interfaccia ordinata, riconoscibile e modulare, ispirata ai flussi di Photoshop e PhotoCraft senza sostituire le interazioni personalizzate già presenti. La fase corrente unifica il docking di barre, gruppi e pannelli, aggiunge guide trascinabili dai righelli con calamita evidente, e rifinisce icone e selettore colore. Conservare funzioni, progetti e preferenze esistenti; la cartella originale `ScontornoStudio` resta intatta e non riceve modifiche automatiche.

## Contratto di progetto

- Riutilizzare i documenti e i formati già supportati; nessun cambiamento incompatibile al formato `.scontorno`.
- Evolvere il programma per aggiunta: le opzioni e gli strumenti nuovi si affiancano a quelli esistenti. Non rimuovere o sostituire i flussi personalizzati già usati dall'utente; i cambi di comportamento restano espliciti e compatibili con preferenze e progetti esistenti.
- Il laccio attuale è un flusso personalizzato da conservare, con magnetismo, combinazione della selezione, modifica dei punti e annullamento. Non aggiungere altri lacci solo per imitare Photoshop.
- Presentare il laccio esistente in due modalità selezionabili: selezione condivisa, marcata con `1`, e selezioni indipendenti per livello/frame, marcata con `∞`. La modalità deve impostare lo stesso ambito della selezione già gestito dall'opzione corrente e non cambiare le altre interazioni del laccio.
- Presentare anche la bacchetta magica in due strumenti: `1` con selezione condivisa e `∞` con selezione indipendente per livello/frame. Campionare il colore effettivamente visibile quando il punto cliccato è trasparente nel livello attivo ma opaco nella composizione; la selezione risultante resta associata al livello previsto dalla modalità.
- Tutte le icone della barra strumenti si possono trascinare per riordinarle; l'ordine sopravvive al riavvio senza perdere o duplicare strumenti. Il clic semplice continua a selezionare lo strumento.
- Prima di considerare stabile un cambiamento a progetti/livelli, salvare una copia `.scontorno`, chiuderla e riaprirla. Verificare immagini, dimensioni, offset dei livelli, visibilità, livello attivo e selezioni; il test usa una copia esplicita e non sovrascrive l'originale fornito dall'utente.
- La X interna alla scheda deve essere effettivamente cliccabile su Windows/Tk anche quando `ttk.Notebook.bbox()` non restituisce dimensioni utili; verificare la chiusura sia con documento pulito sia con modifiche pendenti.
- Ogni nuovo strumento lavora in anteprima e dispone di Applica/Annulla, con un singolo passo di cronologia quando viene applicato.
- Lavorare per incrementi: ogni funzione resta dietro un comando esplicito e si verifica prima di passare alla successiva.
- Misurare la reattività su zoom, pennello, selezione, livelli e frame prima e dopo interventi prestazionali; mantenere gli aggiornamenti approssimati durante i gesti e il dettaglio completo a gesto concluso.
- Confrontare i flussi e le interazioni con le fonti PhotoCraft, senza copiare la sua grafica, il codice o i difetti segnalati.

## Mappa delle capacità e ordine

1. **Inventario e baseline** — mappare ciò che è già presente e ciò che manca; fotografare l'interfaccia e fissare operazioni e documenti di controllo.
2. **Struttura dell'interfaccia** — grafica e gerarchia visiva più vicine a Photoshop, senza copiare le interazioni personalizzate; strumenti riconoscibili, opzioni contestuali, pannelli aggiungibili/spostabili e layout salvabili. Integrare una finestra di scelta colore con tabella cromatica, valori RGB/HEX e contagocce. Mettere la X di chiusura dentro ogni scheda documento, invece del pulsante separato accanto alla barra. Conservare la ricerca rapida dei comandi.
3. **Pennelli e clonazione** — aggiungere tipi di punta (tonda morbida/dura, quadrata e, se sostenibile, punte texture), preset salvabili e controlli per durezza, spaziatura e flusso, con valori indipendenti per Pennello, Gomma e Clone. Ampliare e rendere più chiare le opzioni del Timbro clone: sorgente visibile e riposizionabile, allineamento, campionamento dei livelli e comportamento del tratto. Conservare i default attuali e il risultato dei documenti già esistenti.
4. **Liquify** — workspace modale con anteprima, spinta/deformazione a pennello, dimensione/durezza/pressione, ripristino locale, Applica/Annulla e aggiornamento finale ad alta qualità. Iniziare con un set limitato di gesti, poi estendere solo dopo il controllo del risultato.
5. **Opzioni mancanti** — selezionare le funzioni ad alto valore dopo l'inventario, dando precedenza a strumenti e regolazioni usati spesso; ciascuna funzione ha uno scope autonomo.
6. **Prestazioni** — agire su profili reali e sui colli di bottiglia; aggiornare solo le zone danneggiate, usare preview ridotte durante i gesti e rimandare i calcoli completi a quando il gesto si ferma.
7. **Verifica** — test mirati dei moduli toccati, confronto manuale con i file campione, undo/redo, salvataggio/riapertura e prova della versione originale separata.

## Criteri di accettazione

- La versione originale continua ad avviarsi e i suoi file sorgente non cambiano durante il lavoro sulla variante.
- La variante si avvia dalla propria cartella, usa cache e preferenze indipendenti e può aprire i progetti esistenti.
- Menu e pannelli permettono di raggiungere le operazioni frequenti senza dover ricordare dove si trovano; layout e preferenze sopravvivono al riavvio.
- La grafica usa una gerarchia coerente ispirata a Photoshop. I pannelli possono essere mostrati, nascosti, spostati e aggiunti al layout; la finestra di scelta colore offre una tabella integrata, RGB/HEX e contagocce.
- La X per chiudere un documento appare nella relativa scheda, è cliccabile nell'area visibile del simbolo e mantiene conferma di salvataggio e scorciatoia da tasto centrale.
- Il laccio personalizzato mantiene magnetismo, aggiunta/sottrazione, punti editabili e annullamento. Le modalità `1` e `∞` cambiano solo l'ambito della selezione, e sono raggiungibili senza perdere le preferenze o i progetti già esistenti.
- Le due bacchette `1` e `∞` sono distinguibili sia per icona sia per tooltip, cambiano solo l'ambito di selezione e campionano correttamente il bianco visibile sopra pixel trasparenti del livello attivo senza includere il soggetto scuro.
- Gli strumenti si riordinano con trascinamento mouse; clic, riordino salvato e ripartenza dell'app sono verificati in una sessione UI reale.
- Il file campione viene salvato in una copia `.scontorno`, chiuso e riaperto; la composizione e i valori di ogni livello (nome, offset, visibilità, dimensioni, attivo) restano corretti. Le prove di selezione e cancellazione partono dalla copia; nessuna modifica viene applicata all'immagine sorgente.
- I tipi e i preset del pennello cambiano punta e tratto in modo visibile; durezza, spaziatura e flusso incidono correttamente su bordo, continuità e opacità. Pennello, Gomma e Clone non si sovrascrivono le impostazioni. Il clone rende evidente sorgente, offset/allineamento e livelli campionati, con anteprima coerente durante il tratto.
- Liquify non applica pixel prima di Applica; Annulla lascia identici pixel e cronologia. Il risultato ad alta risoluzione non mostra la pixelatura della preview.
- Le ottimizzazioni non cambiano il risultato finale né i modificatori e le scorciatoie esistenti.

## Riferimenti PhotoCraft

- `crates/ui-egui/src/canvas.rs`: separazione del disegno della tela e aggiornamento delle sole regioni danneggiate durante la pittura. Spunto per limitare il lavoro nei gesti, non per riscrivere il renderer Tk.
- `docs/ui-design.md`: widget condivisi, token visivi, barre menu e persistenza del layout; spunto per un piccolo sistema coerente invece di stili diversi per ogni finestra.
- `docs/ui-parity.md`: inventario delle interazioni con stato `done`/`partial`/`missing`, utile come confronto delle azioni e scorciatoie.
- `docs/brush-parity.md` e le sezioni sul Clone Stamp: riferimenti per preset, dinamiche, campionamento e comportamento del punto sorgente.
- `docs/control-protocol.md`: riferimento per i modi di campionamento del clone (livello corrente, corrente e inferiori, composito visibile) e per il suo comportamento allineato.
- `docs/color-picker.md`: il selettore PhotoCraft usa campo di colore, striscia delle componenti e valori HSB/RGB/Lab/CMYK/HEX; prendiamo la chiarezza del flusso, mantenendo campionamento dalla tela già disponibile.
- Issue [#1828](https://github.com/storytold/photocraft/issues/1828): il requisito di pannelli flottanti è ancora registrato come gap in PhotoCraft. Usiamo il comportamento documentato come riferimento e verifichiamo noi lo spostamento, il dock, la persistenza e la chiusura.
- Per i pannelli Tk, il distacco usa la gestione nativa `wm_manage`/`wm_forget` sui frame, documentata da [Tkinter](https://docs.python.org/3/library/tkinter.html#tkinter.Wm.wm_manage); il riaggancio conserva la stessa istanza dei controlli.
- Issue [#6217](https://github.com/storytold/photocraft/issues/6217): segnala pixelatura pesante nella Liquify di PhotoCraft ed è stata chiusa senza pianificare una correzione. Non useremo quella resa come riferimento di qualità.

## Rischi e contenimento

- La Liquify è facile da rendere fluida ma poco precisa: preview ridotta e risultato finale devono usare lo stesso campo di deformazione.
- Il rinnovamento dei menu può cambiare i binding: mantenere gli ID dei comandi e le scorciatoie correnti, coprendo le azioni esistenti prima di spostarle.
- L'ambiente Python e i modelli pesanti sono condivisi per risparmiare oltre 4 GB di duplicazione; non installare o aggiornare pacchetti nell'ambiente comune. Le cache e i dati utente della variante restano separati.

## Incremento corrente: layout mobile, Storia e trasformazioni clone

### Ambito

- Rendere spostabili con il mouse le due barre principali (comandi e strumenti), con maniglie visibili, sgancio in finestre e riaggancio alle rispettive zone; conservare e ripristinare le scelte nelle preferenze.
- Rendere intercambiabili le due barre: ciascuna deve poter stare sui quattro lati della finestra, sui quattro lati del dock Video/Livelli o come scheda, con anteprima coerente del punto di rilascio.
- Aggiungere da `Visualizza` l’attivazione/disattivazione di pannelli e barre, più un comando unico per ripristinare la disposizione predefinita.
- Aggiungere righelli orizzontale e verticale con coordinate in pixel che seguono zoom e spostamento; il pulsante calamita nell’angolo attiva l’aggancio dei livelli selezionati alle tacche principali.
- Consentire il trascinamento delle schede pannello per riordinarle, spostarle tra i gruppi esistenti o renderle flottanti. Lasciare disponibili i menu contestuali già esistenti.
- Aggiungere Storia come pannello dockato di default, con stati recenti e snapshot nominabili: uno snapshot fissato resta recuperabile anche dopo annullamenti o dopo aver creato un nuovo ramo di modifiche. Gli snapshot durano nella sessione del documento, come nella cronologia Photoshop.
- Rendere le icone più leggibili con una palette cyberpunk minimale e mantenere etichette/tooltip per la comprensione degli strumenti.
- Aggiungere al Timbro clone ribaltamento orizzontale/verticale e angolo di rotazione campione; mantenere gli attuali preset e le impostazioni precedenti caricabili.

### Criteri di accettazione dell'incremento

- Barre comandi e strumenti si possono staccare, spostare, riagganciare ai lati previsti e ritrovare nella stessa disposizione dopo il riavvio.
- Barra comandi e Strumenti offrono le stesse destinazioni; spostarle tra lati, dock e gruppi a schede non le nasconde né le trasforma in una scheda quando si sceglie un lato esterno.
- Da `Visualizza` ogni pannello e barra si può nascondere/riaprire; il ripristino predefinito riporta pannelli, barre e righelli al layout iniziale.
- I righelli indicano le coordinate del documento durante zoom/pan; con la calamita attiva, il rilascio di un livello sposta il gruppo selezionato alla tacca principale più vicina.
- Le schede dei pannelli si possono trascinare per riordinarle, portarle nell'altro gruppo o fuori dalle dock per farne finestre flottanti.
- Storia è raggiungibile come pannello dockato inizialmente; selezionare uno stato lo ripristina, fissarlo crea uno snapshot nominato e ripristinare lo snapshot non lo consuma.
- Clone a rotazione zero senza flip mantiene il campionamento corrente; flip e rotazione trasformano solo le coordinate campionate e sono controllabili nei preset.
- Le icone hanno contrasto e silhouette chiari al formato della barra strumenti.

### Dipendenze e verifica

1. Integrare Storia e snapshot nella sessione per documento.
2. Estendere il layout drag-and-dock a barre e schede senza cambiare la gestione corrente dei pannelli.
3. Estendere le impostazioni/preset clone e la trasformazione delle coordinate campione.
4. Eseguire i controlli richiesti dal progetto prima di segnare l'incremento completo; nessun file della versione originale viene modificato.

## Nuovo obiettivo: workspace modulare e guide

### Ambito

- Rendere trascinabili e agganciabili in ogni zona compatibile la barra comandi, la barra strumenti e il gruppo dock che contiene `Video`/`Livelli` e gli altri pannelli. Consentire di spostare anche il contenitore intero, non solo le singole schede.
- Riunificare i target di docking: includere lati della finestra, gruppi/tab e posizioni adiacenti alla struttura dei pannelli. Durante ogni trascinamento mostrare una preview del rettangolo e del gruppo di destinazione; al rilascio valido riagganciare davvero la stessa finestra/pannello.
- Consentire di impilare più elementi nella stessa zona come schede; le schede chiuse con la X restano riapribili da `Visualizza`/palette e non vengono eliminate. Anche barre e toolbox possono diventare schede quando la destinazione e le dimensioni rendono leggibile il contenuto.
- Mantenere stacco e riaggancio bidirezionali per tutti i pannelli; ricordare geometrie, ordine, gruppo e visibilità. Il reset ripristina l'assetto predefinito senza cancellare i layout nominati.
- Rendere più immediatamente riconoscibili le icone mantenendo la palette cyberpunk. Rifinire la coppia primo piano/sfondo e la finestra di scelta colore per chiarezza, spaziatura e feedback del contagocce.
- Completare i righelli con guide trascinabili dalla barra orizzontale/verticale alla tela. La calamita deve avere stato visivo netto e snap coerente alle guide, oltre alle tacche previste, quando si spostano livelli.
- Conservare laccio, bacchette, selezioni indipendenti, scorciatoie, pennelli e progetti esistenti; lavorare solo nella variante Photoshop.

### Criteri di accettazione

- Barre comandi e strumenti si possono staccare e agganciare anche alla struttura dock di destra/sinistra e in posizioni di scheda previste; il dock dei pannelli può essere spostato come un unico blocco.
- Ogni area di rilascio valida ha un'anteprima visibile e porta all'aggancio mostrato; finestre e pannelli flottanti si possono riagganciare in entrambe le direzioni.
- È possibile comporre gruppi di schede con più pannelli/barre; la X nasconde un elemento e i comandi di `Visualizza` lo riaprono nello stesso gruppo senza perdere le impostazioni.
- `Visualizza` riflette lo stato delle finestre, il reset ripristina layout, ordine strumenti e visibilità, e le preferenze persistono al riavvio.
- Trascinando da un righello si crea una guida visibile e modificabile. Calamita on/off è riconoscibile anche senza tooltip; con on, gli oggetti selezionati si allineano alle guide e gli altri livelli selezionati mantengono l'offset relativo.
- Le icone si distinguono a dimensione toolbar anche senza leggere il tooltip; il selettore colore rende chiari i colori attivi, l'inversione e il contagocce.
- Undo/redo, selezione strumenti, editing livelli e progetti salvati restano corretti; l'originale non viene modificato.

### Ordine di lavoro

1. Mappare il layout attuale e definire i target di docking comuni con preview e rilascio.
2. Unificare toolbar e contenitore pannelli nel modello di docking, poi riparare stacco/riaggancio e persistenza delle singole schede.
3. Aggiungere guide trascinabili e snap visibile alle guide, mantenendo lo snap a tacche compatibile.
4. Rifinire icone e selettore colore.
5. Verificare ogni target dock, floating, reset, guide, calamita, strumenti, colori, layout nominati e avvio della versione originale.

## Obiettivo corrente: layout affidabile e operazioni fluide

### Ambito

- Correggere e mantenere verificabile l'aggancio della barra comandi in basso, l'aggancio di Strumenti accanto al gruppo Video/Livelli e il rilascio degli slot durante ripristino/spostamento.
- Rendere le barre intercambiabili: barra comandi sui lati della finestra; Strumenti anche sopra/sotto e accanto a Video/Livelli. I lati del dock restano esterni al gruppo; il centro può aggiungere schede.
- Profilare i flussi di modifica prima di ottimizzarli, iniziando da Trasforma e poi dagli strumenti con meno evidenza di ottimizzazione. Confrontare l'architettura e gli aggiornamenti regionali con PhotoCraft a ogni intervento.
- Durante i gesti è consentito mostrare una preview approssimata; al rilascio il documento torna alla risoluzione e qualità complete. Non cambiare pixel finali, selezioni, ordine livelli o cronologia per ottenere un risultato più rapido.
- Usare confronti A/B brevi e ripetibili quando servono a distinguere un guadagno reale; evitare misure prolungate che non cambiano la scelta tecnica.

### Criteri di accettazione e stato

- Barre, dock e layout si comportano secondo le destinazioni dichiarate; i test Tk coprono i quattro lati, visibilità, gruppi, footer e ripristino senza slot residui. **Coperto da test automatici.**
- Trasforma produce una preview viewport e mantiene il calcolo finale completo; spostare livelli multipli ad alto zoom riusa una composizione stabile durante la traslazione. **Ottimizzato e confrontato in `PERF.md`.**
- Il contorno bitmap conserva quattro viewport semplici recenti, con uscita dei pixel invariata. **Ottimizzato e confrontato in `PERF.md`.**
- Il player riusa PhotoImage e l'item del Canvas quando la dimensione non cambia; la sostituzione della risorsa resta prevista per frame di dimensioni diverse. **Ottimizzato e confrontato in `PERF.md`.**
- Durante il playback i frame usano un ridimensionamento rapido, mentre pausa e ricerca tornano alla qualità Lanczos; il fallback resta attivo se OpenCV non si carica. Sul set PNG sintetico la preparazione passa da **51,29 a 26,03 ms/frame**, e il risultato fermo resta pixel-identico. **Implementato e verificato; resta da misurare su video lunghi reali.**
- L'estrazione video salva i frame grezzi con PNG lossless a compressione 3. Su un MP4 sintetico da 60 frame 720p l'importazione passa da **13,94 a 7,78 s**, con frame estratti identici e cache **+7,3%**. **Implementato e verificato; resta da misurare il rapporto con video reali.**
- Il player salta il prefetch del frame successivo quando il token della richiesta è già cambiato; il frame già in lettura finisce, poi il worker serve la richiesta nuova. Con un costo controllato di 25 ms/frame, la richiesta più recente passa da **51,23 a 25,59 ms**. PhotoCraft cancella i job video ai confini dei frame. **Implementato e verificato; la misura è sintetica.**
- La lista Video aggiorna una singola riga e liste fino a 5.000 elementi senza un costo ricorrente elevato; la baseline è documentata in `PERF.md`. **Profilato; nessun intervento ulteriore giustificato.**
- La suite completa passa dopo ogni modifica e le differenze prestazionali sono registrate senza presentare misure di una singola fase come latenza complessiva dell'app.
- Trasforma ha già un confronto end-to-end sul render Tk completo dopo la bozza viewport, registrato in `PERF.md`.
- Le verifiche residue prioritarie sono il playback con un video lungo reale e la percezione del suo uso, oltre al primo contorno denso dopo uno zoom mai visitato. Quest'ultimo è stato profilato a circa **44–53 ms** nella creazione delle bitmap Tk; la variante PhotoImage RGBA non ha completato la prova entro 40 s. Non cambiare il renderer su questa evidenza senza un'alternativa che dimostri un guadagno netto e pixel corretti.
