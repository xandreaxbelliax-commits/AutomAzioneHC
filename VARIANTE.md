# AutomAzioneHC

Questa cartella è la variante isolata AutomAzioneHC-Release, destinata alla preparazione del rilascio. La baseline di lavoro più recente trovata è `../ScontornoStudio-Photoshop`; la copia storica `../ScontornoStudio` resta intatta. Le differenze note sono in `VARIANT_COMPARISON.md`. Le modifiche di questo checkout non si trasferiscono da sole alle altre cartelle.

I nuovi progetti vengono salvati in `.aahc`, estensione identificativa del formato progetto AutomAzioneHC. I file `.scontorno` già esistenti restano apribili e mantengono la struttura compatibile.

## Avvio

- `AutomAzioneHC.cmd` avvia il programma con il nome corrente; `Avvia.cmd` resta disponibile come alias compatibile.
- `Esempio.cmd` apre l'esempio incluso.
- Configurazioni, preset, sessioni, modelli e cache vengono scritti nell'area dati dell'utente (`%LOCALAPPDATA%/AutomAzioneHC` su Windows). Le variabili `AUTOMAZIONEHC_DATA_DIR` e `AUTOMAZIONEHC_MODELS_DIR` consentono di cambiare i percorsi.
- Il menu **Immagine → Gestisci componenti IA…** installa su richiesta InSPyReNet, BiRefNet dinamico e tre pesi verificati per l'ingrandimento; non scarica modelli all'avvio o quando scegli uno strumento. Generazione, modifica guidata, altri pesi e motori attendono ancora il proprio audit e catalogo. Vedi `THIRD_PARTY_COMPONENTS.md`.

La copia corrente non contiene un ambiente Python autonomo e il lock delle dipendenze è incompleto. Lo script `Prepara GPU NVIDIA.cmd` è uno strumento di sviluppo e non va usato automaticamente dall’app o dall’installer. Il setup riproducibile e indipendente è ancora da realizzare.

## Pannelli dock

Le schede IA/Proprietà/Selezione/Automazioni/Cartella e Livelli/Video si possono spostare fra i due gruppi dal menu contestuale della scheda. L'operazione sposta la pagina esistente, così controlli e stato non vengono ricreati. Il gruppo assegnato, l'ordine, la visibilità e le finestre staccate vengono salvati in `ui_preferences.json`; i layout precedenti senza un campo gruppo mantengono la disposizione originale. Da **Visualizza → Aree di lavoro** è possibile salvare, richiamare o eliminare layout nominati e ripristinare quello predefinito.

## Regola di rilascio

Le modifiche di questa variante non vengono trasferite all'originale automaticamente. Ogni funzione nuova deve poter essere annullata, mantenere i documenti `.scontorno` compatibili e superare i controlli di regressione prima di proporre un eventuale trasferimento.

## Liquify · sette modalità

La variante include una deformazione locale in una finestra separata: **Spingi**, **Ricostruisci**, **Leviga**, **Ruota oraria/antioraria**, **Sgonfia (Pucker)** e **Gonfia (Bloat)**. Il controllo Velocità regola l'intensità progressiva di Ricostruisci, Leviga e delle trasformazioni radiali/rotazionali; Spingi mantiene la risposta storica. La griglia di anteprima usa un tetto di 350.000 nodi, mentre Applica ricostruisce il campo completo in un worker e usa il rendering finale. Il livello resta intatto durante la lavorazione; annullamento/ripetizione dei tratti, reset e selezioni morbide sono supportati. Non salva una deformazione non applicata e agisce solo sul livello attivo.

PhotoCraft implementa questi strumenti sul campo inverso, componendo la nuova trasformazione con quella esistente; questa variante segue lo stesso modello locale per le sette modalità esposte, mantenendo una griglia limitata ([codice Liquify PhotoCraft](https://github.com/storytold/photocraft/blob/main/crates/algo/src/liquify.rs)). Il rendering usa `cv2.remap`: le coordinate di mappa descrivono da quale punto sorgente leggere ogni pixel, come documentato dal [tutorial OpenCV 4.x](https://docs.opencv.org/4.x/d1/da0/tutorial_remap.html). L'anteprima usa interpolazione lineare su proxy e una griglia più grossolana; il risultato finale ricostruisce la griglia più fitta in background e usa interpolazione cubica a piena risoluzione. I canali colore sono premoltiplicati per alpha durante il rimappamento per limitare gli aloni sui pixel trasparenti. Restano fuori maschera Freeze/Thaw/Lasso e Push Left.

## Punte pennello, flusso e spaziatura

Pennello, Gomma e Timbro clone ricordano ora controlli separati e supportano punte rotonde, quadrate e a diamante. La spaziatura a 0 conserva il disegno precedente; valori maggiori collocano impronte lungo la traiettoria con un residuo di distanza condiviso fra gli eventi, così la densità di input del mouse non cambia la posizione dei tocchi. Il flusso si accumula per impronta, mentre l'opacità controlla il livello complessivo del tratto. I preset nominati includono entrambi i parametri e, caricati, modificano solo lo strumento attivo.

PhotoCraft offre controlli di spaziatura e flusso e registra esplicitamente un problema di costo senza limite sui tratti molto lunghi e di impronte rasterizzate fuori canvas ([issue #11136](https://github.com/storytold/photocraft/issues/11136), [architettura paint](https://github.com/storytold/photocraft/blob/main/docs/architecture.md)). Qui il tracciato è ritagliato ai pixel del livello; se una singola chiamata richiederebbe oltre 256 impronte o circa 8 milioni di pixel di lavoro, il renderer usa il tratto continuo già esistente per quel segmento. Questo compromesso mantiene interattivo il caso patologico e non cambia il default.
