# AutomAzioneHC — editor con livelli

[Italiano](GUIDA.md) · [English](GUIDE_EN.md)

I nuovi progetti si salvano in `.aahc`. Puoi continuare ad aprire i progetti `.scontorno` creati con Scontorno Studio.

## Guida consultabile nel programma

Apri **Guida → Istruzioni strumenti** per cercare un attrezzo e leggere uso, modificatori, opzioni e requisiti locali. **Guida → Comandi rapidi** contiene una tabella ricercabile con tasto, comando e percorso nei menu. **Guida → Cerca comandi…** oppure **Ctrl+Maiusc+P** apre la palette esistente, che cerca e lancia le azioni dei menu.

La guida in-app prende i nomi degli strumenti da `tool_icons.py`; quando cambia un attrezzo aggiorna anche `TOOL_GUIDE` in `help_center.py`. Se cambia un tasto o il percorso di un comando, aggiorna `QUICK_SHORTCUTS` in `help_center.py` insieme al binding in `app.py` o `shortcuts.py`.

## Spostare selezioni e pixel

Nella barra degli strumenti **Sposta selezione** muove soltanto il bordo: se esce
dalla tela, la parte fuori campo resta conservata e puoi riportarla dentro con un
altro trascinamento. **Sposta pixel selezionati**, accanto, taglia i pixel coperti
dalla selezione sul livello attivo e li sposta insieme al bordo. Anche i pixel che
finiscono fuori tela restano nel livello e nel progetto `.aahc`; **Ctrl+Z** annulla.

## Contagocce, clone, distorsione, marionetta e riempimenti

- **Colore…** apre un selettore senza bloccare la tela: clicca sull'immagine per
  prelevare un colore, regola RGB o inserisci un codice esadecimale, poi Conferma.
  Annulla ripristina il colore precedente. È disponibile anche lo strumento
  **Contagocce** nella barra sinistra.
- **Timbro clone**: Alt+clic imposta la sorgente; trascina per copiare. In
  **Proprietà → Clone e marionetta** scegli Allineato, campionamento dal livello
  attivo/attivo e inferiori/tutti i visibili e modo Normale/Scurisci/Schiarisci.
  In **Colore e pennello** e **Dimensione** trovi forma della punta (rotonda, quadrata o a diamante), opacità, flusso, spaziatura, raggio e durezza. Le impostazioni restano indipendenti per Pennello, Gomma e Timbro clone; lo zero della spaziatura conserva il comportamento precedente. I preset si applicano allo strumento attivo.
  La selezione limita dove dipingere; Ctrl+Z annulla il tratto.
- **Trasforma (Ctrl+T)**: Ctrl+trascina un angolo per distorcerlo, oppure attiva
  **Distorsione libera**. Ctrl su un lato sposta i due vertici del lato. Shift
  vincola l'asse; Ctrl+Alt+Shift su un angolo muove simmetricamente quello opposto.
  Senza Ctrl, Shift continua a invertire il vincolo delle proporzioni. Invio applica.
- **Marionetta**: clicca per inserire perni, trascina quelli mobili e lascia fermi
  gli altri per ancorare le parti. Alt vicino a un perno mostra il controllo
  di rotazione. Canc elimina il perno selezionato. L'anteprima è automatica.
  Per confermare usa **Applica** nel pannello Strumento oppure premi **Invio**
  con la tela attiva. **Esc** annulla. Dopo la conferma puoi usare **Ctrl+Z**.
  Fino a 64 perni. È una deformazione locale a perni con contorno ancorato e
  dimensioni del livello conservate: non include mesh ARAP, profondità dei perni
  o gestione degli incroci della marionetta Adobe. Fuori dalla selezione i pixel
  restano invariati. Le parti spostate fuori dal livello vengono tagliate.
- **Liquify**: apri **Proprietà → Clone e marionetta**. Sono disponibili **Spingi**,
  **Ricostruisci**, **Leviga**, **Ruota oraria/antioraria**, **Sgonfia (Pucker)** e
  **Gonfia (Bloat)**. Le modalità ferme funzionano anche con un clic singolo;
  Spingi trascina i pixel seguendo il gesto. Regola raggio, intensità e velocità.
  **Annulla tratto**, **Ripeti tratto** e **Ripristina tutto** agiscono nella finestra.
  La selezione limita l'area modificata, comprese le coperture parziali. Durante il
  disegno la griglia è ridotta; **Applica** ricostruisce la deformazione a risoluzione
  piena in background e crea una sola operazione annullabile nel documento.
  **Annulla** o la X chiudono senza cambiare il livello attivo.
- **Riempi → Proprietà → Riempimento in base al contenuto** contiene i metodi
  **Texture e dettagli**, **Superfici uniformi (Telea)** e **Navier–Stokes · linee
  e sfumature**, più il motore **PatchMatch**. Imposta dettaglio, area sorgente e
  **Fusione bordo (px)**. Per ricostruire usa il pulsante dedicato dopo aver creato
  una selezione; il clic con il secchiello esegue invece il riempimento a colore.
  PatchMatch sceglie le texture con il proprio algoritmo e non usa il metodo
  Standard selezionato sotto. Nessuno di questi è un riempimento IA generativo.

## Automazioni e anteprime di Esplora file

I cinque pulsanti di esecuzione/ripresa/ripristino/salvataggio sono in cima alla
scheda Automazioni. Il preset scelto viene ricordato in **ui_preferences.json**
anche dopo la riapertura del programma e durante il cambio di documento. Per
cambiarlo scegli un altro preset; per aggiornare i suoi valori usa Salva preset.

I progetti **.aahc** e i vecchi file **.scontorno** includono una miniatura composta dei livelli visibili.
Con l'installer AutomAzioneHC, Esplora file mostra l'anteprima `.aahc` e il badge
del programma. L'installer registra per l'utente corrente il provider ArcThumb,
l'estensione `.aahc` e il comando **Apri**; non imposta AutomAzioneHC come app
predefinita. Aggiunge anche AutomAzioneHC a **Apri con** per `.scontorno`, mentre
l'anteprima `.scontorno` resta legata all'eventuale integrazione legacy ScontornoStudio.
Non eseguire gli script manuali `Install-Preview.ps1` o `Install-AAHC-Preview.ps1`
per completare una normale installazione release. I progetti vecchi senza miniatura
possono mostrare un'immagine interna: risalvali per aggiornarla. Dopo ogni salvataggio
`.aahc` riuscito, il programma aggiorna la miniatura in background; usa la vista
Icone grandi se vuoi controllare l'anteprima.

## Ingrandimenti IA di immagini grandi

Il limite finale è **320 megapixel** e viene controllata anche la risoluzione
interna del modello. Prima di partire, il programma stima la RAM necessaria
per livelli, selezioni e anteprima: se non basta, mostra la stima e la memoria
disponibile. La dimensione delle porzioni riduce soprattutto l'uso della GPU;
non elimina la RAM necessaria a conservare il risultato finale.
Un'immagine di 4096 × 4096 pixel a ×2 arriva a 8192 × 8192, circa 67 megapixel;
a ×4 arriva a circa 268 megapixel. Per risparmiare memoria a ×2 scegli un modello
nativo ×2, ad esempio **SPAN HFA2k**, oppure **Real-ESRGAN anime veloce** a ×2.

## Espansioni e cancellazioni aggiuntive nell'automazione

Le due voci **Cancellazione** predefinite eseguono rispettivamente **3 Canc** e
**1 Canc**; ogni voce ha il proprio numero, da 1 a 100. Puoi aggiungere altre
**Cancellazioni** senza limite, scegliere subito la posizione d'inserimento e poi
spostare, attivare/disattivare o rimuovere ciascun passaggio. I passaggi già presenti
si spostano in basso quando inserisci una voce prima di loro. Il riconoscimento
InSPyReNet resta fissato in cima e l'unico **Controllo** resta subito dopo: se
attivo, si ferma lì in attesa di **Continua dalle selezioni**.

Dal menu **Aggiungi** puoi inserire anche **Inverti selezione**, **Seleziona pixel
del livello**, **Espandi selezione**, **Contrai selezione**, **Applica sfumatura** e
**Ripeti espansione + cancellazione**. Espansione, contrazione e sfumatura hanno
un valore in pixel configurabile per ogni passaggio, a incrementi di 0,1. La
sfumatura agisce sulla selezione attuale prima che parta il passaggio successivo;
espansione e contrazione condividono l'impostazione per appiattire le percentuali.

**Ripeti espansione + cancellazione** offre **Espansione/ciclo**, **Cicli** (da 1
a 100) e **Appiattisci selezione in questi cicli**. Ogni ciclo espande la selezione
corrente e cancella una volta; le espansioni sono cumulative e non ripetono il
riconoscimento. Questa opzione resta indipendente dall'appiattimento delle altre
espansioni e viene salvata nei preset e nel progetto.

La fase è inizialmente disattivata e precede ritaglio ed esportazione. Si applica
alle automazioni di immagini, cartelle e frame e si salva nei preset e nei
progetti. Il numero di ripetizioni è intero; la distanza accetta decimali sia
con la virgola sia con il punto. I vecchi preset mantengono la fase disattivata.

**9. Ritaglia immagine / frame al contenuto** funziona anche su un'immagine
singola e quando è l'unico passaggio attivo. Dopo le cancellazioni elimina i
margini completamente trasparenti e aggiorna tela, livelli e maschere prima
dell'esportazione. **Ctrl+Z** annulla l'intera automazione, ritaglio incluso.
La barra di stato indica le dimensioni prima e dopo. Se il contenuto arriva già
ai bordi o non rimangono pixel visibili, le dimensioni vengono conservate e la
barra di stato ne indica il motivo.

## Livelli in nuove schede o finestre

Seleziona uno o più livelli nella scheda **Livelli**, poi fai clic destro e scegli
**Apri in una nuova scheda** oppure **Apri in una nuova finestra**. Tutti i livelli
selezionati vengono copiati insieme nello stesso nuovo documento, conservando
ordine, nomi, trasparenza, opacità e posizioni relative. Il clic destro su uno dei
livelli già selezionati mantiene la selezione multipla; su un altro livello
seleziona solo quello. Gli originali restano nel documento di partenza.

Puoi anche trascinare i livelli selezionati dall'elenco fino alla **barra delle
schede dei file aperti** e rilasciarli lì: viene creata una nuova scheda per tutto
il gruppo. Il puntatore **+** segnala il punto di rilascio. Se rilasci fuori dalla
barra e fuori dall'elenco non viene spostato nulla. Nell'elenco, il trascinamento
continua a riordinare i livelli.

La tela del nuovo documento comprende i livelli scelti senza mantenere lo spazio
vuoto esterno della vecchia tela. Un livello singolo si apre alle sue dimensioni.
La nuova scheda o finestra è un documento da salvare con **Salva**, nel percorso
che scegli.

## Bacchetta continua e selezioni con percentuali

Con la **Bacchetta magica**, tieni premuto il clic e trascina sulle altre aree da
selezionare. **Alt/+** aggiunge, **Ctrl** sottrae e **Shift** scambia aggiunta e
sottrazione. In modalità Nuova selezione il primo punto crea la selezione e il
resto del trascinamento aggiunge altre aree. **Ctrl+Z** annulla tutto il gesto e
**Ctrl+Y** lo ripristina. Ripassare sulla stessa area non accumula modifiche.

**Espandi / Riduci** mantengono ora tutti i pesi della selezione. Ogni fascia si
espande o si restringe della distanza indicata, anche le selezioni molto deboli.
Con **1,2 px** il risultato è il passaggio di 1 pixel più il 20% del passaggio al
pixel successivo, per tutte le intensità. I pixel interni mantengono i propri pesi;
la frazione modifica la copertura del bordo. Non si aggiungono 20 punti percentuali
all'intera selezione.

La casella **Appiattisci percentuali quando espandi/riduci**, inizialmente spenta,
riattiva il comportamento precedente basato su una selezione uniforme. Il controllo
è condiviso tra Selezione e Automazioni ed è conservato nei preset e nei progetti.
La cancellazione lavora sulla parte interessata del livello, conservando il
comportamento delle selezioni parziali e l'annullamento.

## Cartelle come livelli e avvio manuale

Nella scheda **Cartella**, **Carica cartella immagini…** crea un unico documento
con tutte le immagini come livelli, visibili nella scheda **Livelli**, senza eseguire
l'automazione. Ogni livello mantiene nome, dimensioni e trasparenza. Inizialmente
**Mostra solo selezionati** è attivo per vedere un'immagine alla volta; disattivalo
per vedere i livelli sovrapposti. L'elenco nella scheda Cartella e **◀ / ▶**
selezionano i livelli dello stesso documento. **Includi sottocartelle**
si può attivare o disattivare prima di avviare il lavoro.

Scegli il preset o i passaggi nella scheda **Automazioni**. Il primo passaggio
opzionale per le cartelle è **0. Aumenta risoluzione con IA**, disattivato inizialmente:
ingrandimento predefinito **×4**, modificabile a ×2/×3, modello, dispositivo e
dimensione delle porzioni configurabili. Il modello scelto deve essere installato.
Questi parametri e la scelta delle sottocartelle vengono salvati nei preset.

Torna in **Cartella** e premi **Avvia automazione cartella** quando sei pronto.
L'aumento di risoluzione, se attivo, precede il riconoscimento e tutti gli altri
passaggi. Disattivando gli altri passaggi puoi anche eseguire soltanto l'ingrandimento.
L'automazione usa i pixel attuali dei livelli, incluse le modifiche manuali, e
aggiorna i risultati nello stesso documento. Gli originali restano conservati.
In modalità Controllo, i livelli e le selezioni
mostrati sono già alla risoluzione ingrandita; **Continua cartella** riusa tali
immagini senza ingrandirle una seconda volta. I risultati sono PNG e ogni frame
si può riaprire dall'elenco.

## Trasformazione libera e peso delle selezioni

**Ctrl+T**, il nuovo strumento **Trasforma** oppure **Livelli → Trasformazione libera**
aprono un'anteprima sul livello attivo. Se esiste una selezione, viene trasformato
soltanto il contenuto selezionato; il resto del livello rimane fermo. Senza selezione
si trasforma il livello intero. Trascina il centro per spostare, le maniglie per
ridimensionare e il cerchio sopra il riquadro oppure appena fuori dal bordo per
ruotare. Nel pannello puoi inserire
posizione, larghezza, altezza e angolo. **Invio / Applica** conferma, **Esc / Annulla**
abbandona l'anteprima. **Ctrl+Z** annulla e **Ctrl+Y** ripristina la modifica applicata.

I quattro **lati** modificano larghezza o altezza; i quattro **angoli** mantengono
le proporzioni per impostazione predefinita. **Shift** inverte il vincolo durante
il trascinamento. Il lato o angolo opposto resta fermo; **Alt** ridimensiona invece
dal centro. Durante la rotazione, **Shift** vincola l'angolo a scatti di 15°.
Il riquadro e le maniglie seguono la rotazione dell'oggetto, anche quando lo
ridimensioni dopo averlo ruotato.

Avvicinando il puntatore a una linea, il bordo viene evidenziato in giallo e il
cursore mostra la direzione del ridimensionamento. L'aggancio funziona lungo
l'intero lato e non richiede di centrare il quadratino. **Aggancio al bordo (px)**
regola la distanza di cattura, inizialmente 12 pixel sullo schermo e costante a
qualsiasi zoom. Appena fuori da questa zona compare il cursore di rotazione.

Nella scheda **Selezione**, sotto le fasce colorate, trovi **Modifica il peso della
selezione**. Scegli una fascia (ad esempio **11–20% Verde**) oppure indica un
intervallo preciso. **Aumenta / Riduci** aggiungono o tolgono punti percentuali;
**Imposta al %** assegna un valore preciso. **Escludi · 0%** e **Completa · 100%**
sono i due estremi. Il comando modifica la maschera, lasciando invariati colori e
trasparenza dell'immagine. Ogni clic agisce sui pixel che rientrano attualmente
nell'intervallo: se escono dalla fascia, scegli la nuova fascia o annulla con Ctrl+Z.

## Generatore locale opzionale

Questa estensione non e necessaria per aprire AutomAzioneHC, modificare immagini,
scontornare o usare le funzioni precedenti. Non scarica modelli, non carica librerie
generative all'avvio e non richiede nuove dipendenze Python. Sul portatile puoi
lasciare il generatore non configurato: non occupera diversi GB.

**Avviso:** le IA generative non sono ancora state testate a fondo e potrebbero
avere dei problemi.

Apri **Immagine → Genera o trasforma immagine (IA locale)…**. Per usare la funzione su un
computer predisposto occorrono un eseguibile `sd-cli.exe` di
[stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp/releases)
e un modello in formato `.safetensors` o `.gguf`. Nel menu **Modello** puoi
scegliere **SD 1.5**, **FLUX.2 Klein 4B**, **FLUX.3 Image Klein** o
**Qwen-Image 2.1**. SD 1.5 usa un modello completo; gli altri profili richiedono
file separati per diffusione, encoder testo (`--llm`) e VAE. FLUX.3 Image Klein
e Qwen richiedono anche il proiettore visivo (`--llm_vision`) quando trasformi
un’immagine. Se l’encoder è in formato GGUF, seleziona il relativo mmproj.
Su Windows con GPU AMD scegli la distribuzione Vulkan del motore e conserva
insieme all'eseguibile le DLL contenute nel relativo archivio.
Verifica la licenza del modello scelto per l'uso previsto.

Per installare **FLUX.2 Klein 4B**, apri **Componenti esterni → Gestisci componenti
esterni…** e installa il motore **Windows Vulkan x64**, il checkpoint
**FLUX.2 Klein 4B**, l’encoder **Qwen3 4B** e il **VAE FLUX.2**. Il download
complessivo è circa 15 GiB. Il motore richiede una GPU e driver con Vulkan.
Quando i componenti sono presenti, riapri il generatore e seleziona FLUX.2 Klein
4B: i percorsi vengono compilati dal catalogo locale.

Per usare **SD 1.5** nel generatore o **Modifica immagine mantenendo la struttura (ControlNet)**, installa
dal medesimo gestore il motore **Windows Vulkan x64** e il checkpoint **Stable
Diffusion 1.5**. Per la modifica strutturale installa anche **ControlNet v1.1
Canny** e **LCM-LoRA SD 1.5**. Il pannello usa automaticamente i file gestiti;
puoi continuare a scegliere percorsi manuali già configurati. Ogni scheda mostra
fonte, autore, licenza e attribuzione e richiede conferma prima del download; i
file vengono verificati per dimensione e SHA-256, con avanzamento, annullamento
e possibilità di riprovare.

**FLUX.3 Image Klein** resta manuale e ha una licenza distinta da FLUX.2: gli
output commerciali sono consentiti solo agli utenti che rientrano nella
definizione di “Qualifying User” e rispettano tutti i termini. **Qwen-Image 2.1**
non è nel catalogo installabile: la licenza ufficiale consente l’uso non
commerciale e richiede un accordo separato per l’uso commerciale. Nel generatore
trovi una nota e il pulsante **Licenza profilo**.
I file vengono scaricati dalle fonti mostrate e salvati in
`%LOCALAPPDATA%/AutomAzioneHC/models`; non fanno parte dell’app né dell’installer.

Apri **Immagine → Cronologia generazioni…** per consultare anteprime, prompt,
riferimenti e parametri delle immagini già create. Dal generatore trovi lo stesso
pulsante **Cronologia…**. Seleziona una voce e scegli **Riusa prompt e
riferimento** oppure **Usa risultato come riferimento**: i valori vengono
ricaricati nel generatore, che non parte da solo. Le anteprime sono caricate
quando scorri la galleria; file mancanti o voci danneggiate vengono ignorati.
La cronologia legge anche i vecchi file di parametri senza riferimento immagine.

**Immagine → Modifica immagine mantenendo la struttura (ControlNet)…** apre un flusso separato per
modificare una foto mantenendone la struttura. Scegli un file o usa una copia
della composizione aperta, descrivi la modifica, regola la forza della
trasformazione e quella del vincolo strutturale, poi premi **Aggiorna anteprima**.
La modalità rapida LCM è attiva in partenza (6 passaggi, CFG 1); disattivandola
si usano 20 passaggi, CFG 7 e il campionatore Euler. Il seed iniziale è 97531.
La casella di trasparenza prova a mantenere l’alpha originale. ControlNet può
ritagliare le parti nuove che escono dalla sagoma iniziale. L’anteprima è al
massimo 512 px; **Aggiungi come nuovo livello** inserisce quella risoluzione,
senza ingrandirla automaticamente. Puoi poi usare l’ingrandimento esistente.
Il risultato dipende dal modello e dai parametri: l’anteprima rapida non
garantisce una qualità finale né una modifica perfetta. Non vengono scaricati
modelli mentre il pannello è inattivo o quando premi il pulsante di anteprima;
installa in anticipo il motore, SD 1.5, ControlNet Canny e LCM-LoRA dal gestore.

Motore e modelli possono stare su E:, su un altro disco o su un disco esterno.
Selezionali con **Sfoglia**: non vengono copiati nella cartella del progetto.
I percorsi sono salvati per profilo in
`%LOCALAPPDATA%/AutomAzioneHC/config/generation_config.json`, fuori dal
repository; il file può contenere percorsi diversi sui vari computer. Il
catalogo dei profili si configura con `AUTOMAZIONEHC_AI_CATALOG` (è ancora
accettata la variabile compatibile `SCONTORNO_AI_CATALOG`). In assenza di una
variabile, l'app usa `%LOCALAPPDATA%/AutomAzioneHC/config/profiles.json`. Il
menu legge i profili e i percorsi installati senza avviare download. Mostra se
i file sono incompleti o verificati ma non ancora provati sul motore.
I file del generatore e dei modelli non devono essere aggiunti al repository.
Una copia del programma su un altro computer resta utilizzabile anche se questi
percorsi non esistono; installa SD 1.5 o FLUX.2 dal gestore. FLUX.3 e Qwen-Image
restano configurazioni manuali con licenza specifica.

- **Da testo:** scrivi la descrizione desiderata, preferibilmente in inglese,
  scegli dimensioni e premi **Genera**.
- **Trasforma immagine:** scegli una foto o premi **Usa composizione aperta** e
  descrivi il risultato. Con SD 1.5 regola **Quanto cambiare**: valori bassi
  conservano maggiormente l'originale; alti lo reinterpretano. FLUX e Qwen
  ricevono l'immagine come riferimento e applicano l'istruzione scritta; Qwen
  conserva la trasparenza dell'immagine di partenza.
- I valori iniziali sono SD 1.5: 20 passaggi e CFG 7; FLUX.2 Klein: 4 passaggi
  e CFG 1; FLUX.3 Image Klein: 16 passaggi e CFG 1; Qwen-Image 2.1: 40 passaggi
  e CFG 6. Puoi cambiarli. FLUX e Qwen usano `euler` e `--offload-to-cpu`.
  Le dimensioni devono essere multipli di 32 per Qwen e 64 per gli altri, fra
  256 e 1024. La foto viene adattata alle dimensioni scelte.
- Qwen-Image 2.1 usa pesi Q4 e richiede più memoria di sistema degli altri profili.
  Con 16 GB di RAM il motore può esaurirla, anche con offload attivo; riduci la
  risoluzione e chiudi le altre applicazioni se il calcolo non parte.
  **Configurazione a memoria ridotta per Qwen** è attiva in partenza: limita la
  VRAM a 5 GB, assegna diffusione a Vulkan e encoder testo, encoder visivo e VAE
  alla CPU, disattiva CFG a batch, abilita VAE tiling e lascia Flash Attention su
  auto. La codifica di testo e immagini può richiedere oltre 20 minuti. Puoi
  togliere la spunta per usare i backend automatici e tenere gli encoder sulla
  GPU; il primo tentativo è terminato per memoria Vulkan insufficiente durante
  la codifica. Queste opzioni riducono l’uso di VRAM ma non garantiscono che ogni
  risoluzione sia eseguibile: Qwen richiede inoltre molta RAM e può superare i
  16 GB disponibili.
- Per FLUX.3 scrivi una didascalia completa che descriva soggetto, ambiente,
  composizione, luce, stile, colori e dettagli. Non viene scaricato un riscrittore
  automatico. Per Qwen, se vuoi un risultato trasparente, chiedi esplicitamente
  un’immagine RGBA con sfondo trasparente nel prompt.
- **Seed -1** usa una variazione casuale; un seed fisso consente di ripetere una
  prova con la stessa configurazione, nei limiti del motore e dell'hardware.
- La barra segnala che il calcolo e attivo, non una percentuale stimata.
  Durante il campionamento mostra i passaggi letti dal log del motore; caricamento,
  codifica e decodifica restano indicate come fasi senza percentuali inventate.
  **Interrompi** termina il motore e lascia invariato il documento.
- Dopo il calcolo controlla l'anteprima e premi **Aggiungi come nuovo livello**.
  Il risultato viene inserito all'origine della tela corrente senza modificarne
  le dimensioni: se e piu grande, parte del livello resta fuori dalla tela.
  L'originale resta su un livello separato. Ctrl+Z annulla l'inserimento.

Le immagini prodotte restano anche in `cache/generated`, insieme ai parametri e
al log del motore; questa cartella e esclusa da Git. Per conservarle sul portatile
esporta un PNG o salva un progetto `.aahc` in una cartella scelta da te.
La configurazione del pannello non installa il motore ne scarica il modello:
senza quei componenti mostra un messaggio e l'editor mantiene le funzioni normali.


Apri **Avvia.cmd** con un doppio clic. Dopo questo aggiornamento chiudi e riapri il programma. La copia GitHub contiene i sorgenti: segui la sezione di installazione prima del primo avvio. Ambienti Python, runtime Tcl/Tk, modelli, immagini di prova e preset personali non sono inclusi.

## Scontornare e cancellare realmente

1. Premi **Apri**, scegli una foto, poi **Riconosci soggetto**. Il riconoscimento crea una selezione verde senza modificare la foto.
2. Regola i parametri della maschera e la trasparenza della fascia contorno, quindi premi **Cancella sfondo IA**. Il ritaglio viene applicato ai pixel del livello, conservando i bordi semitrasparenti. Per rifarlo con parametri diversi, prima usa **Annulla**.
3. In alternativa, **Seleziona soggetto IA**, **Inverti selezione**, **Cancella pixel** elimina completamente i pixel dello sfondo selezionati. Questa cancellazione netta non conserva le trasparenze morbide della maschera IA.
4. Esporta come **PNG trasparente**: il file contiene la composizione attuale dei livelli visibili, senza ricalcolare la maschera. **PNG su bianco** e **JPEG su bianco** aggiungono volutamente un fondo bianco.

**Canc** azzera realmente colore e trasparenza dei pixel selezionati sul livello attivo. **Deseleziona** elimina soltanto la selezione. **Gomma** cancella direttamente i pixel. Per recuperarli usa **Annulla**, che conserva fino a 12 modifiche. Non c’è più la ricolorazione sperimentale del contorno.

## Laccio, espansione e riduzione

La barra strumenti offre due lacci: **Laccio 1** applica una selezione condivisa tra i livelli; **Laccio ∞** conserva una selezione indipendente per ogni livello o frame. Clicca i vertici, poi premi **Invio** o fai doppio clic per chiudere. **Alt** o **+** aggiunge alla selezione e **Ctrl** sottrae. Tieni **Shift** per attivare temporaneamente la calamita: i punti entrano solo quando clicchi. **Ctrl+Shift** inverte la modalità del tracciato aperto. **Esc** o clic destro annulla il laccio; **Canc/Del** rimuove l’ultimo vertice. Ctrl+Z rimuove i punti uno alla volta.

## Pannelli

Fai clic destro su una scheda per staccarla in una finestra, nasconderla, riordinarla o spostarla nell'altro gruppo dock. Il pulsante **Riaggancia** o la X della finestra la riporta al gruppo assegnato. **Visualizza → Pannelli** riapre quelle nascoste. Il programma ricorda gruppo, visibilità, ordine e posizione delle finestre staccate.

Da **Visualizza → Aree di lavoro** puoi salvare il layout corrente con un nome, caricarne uno salvato, eliminarlo o tornare al layout predefinito. Un’area di lavoro memorizza gruppi e ordine dei pannelli, quelli nascosti e le finestre staccate con la loro posizione.

Imposta il numero di pixel nel controllo della selezione, poi premi **Espandi selezione** o **Riduci selezione**. La misura è in pixel della foto originale, indipendentemente dallo zoom. Si modifica soltanto la selezione; successivamente usa Canc, Taglia o Copia. La riduzione può eliminare una selezione più sottile del valore impostato. **Annulla** ripristina la dimensione precedente.

## Taglia, copia, incolla e livelli

- **Ctrl+C** copia i pixel selezionati del livello attivo negli appunti interni del programma.
- **Ctrl+X** li copia e li cancella realmente dal livello.
- **Ctrl+V** li incolla in un nuovo livello, nella posizione originale.
- **Ctrl+Shift+V** li incolla nel livello attivo. Puoi prima selezionare un altro livello nell’elenco.
- Usa **Sposta livello** e trascina per cambiare la posizione del livello attivo.

Gli appunti sono interni ad AutomAzioneHC: non permettono l’incolla diretto da o verso altri programmi. I livelli in alto nell’elenco coprono quelli sotto; puoi crearli, rinominarli, spostarli nell’ordine, nasconderli o eliminarli. Se cancelli da un livello superiore, può apparire il contenuto di un livello inferiore: per ottenere trasparenza, nascondi o cancella anche quel contenuto.

**Salva progetto** crea un file `.aahc` con pixel modificati, livelli, posizioni, visibilità e selezione. Riaprilo con **Apri** per continuare. I progetti `.scontorno` precedenti restano apribili. È il formato nativo del programma. I formati di immagine esportati uniscono i livelli visibili; per esportarne uno solo, nascondi gli altri. Cronologia e appunti non vengono salvati nel progetto.

## Navigazione e controllo

Rotella per lo zoom; **tasto centrale premuto e trascinamento** per spostare la vista con qualsiasi strumento. **Adatta** ricentra la foto. Con **Anteprima parametri IA** attiva, le viste Bianco, Fondo scuro e Trasparenza mostrano il ritaglio proposto con i parametri attuali, senza modificare il documento. Premi **Cancella sfondo IA** per applicarlo prima di esportare. La casella si disattiva dopo l’applicazione: le viste tornano a mostrare i pixel reali. Puoi disattivarla manualmente per confrontare il risultato con il documento. **Maschera** mostra la trasparenza reale; **Maschera IA** mostra invece la proposta IA, che può essere diversa dopo le modifiche manuali.

**Ctrl+I** inverte la selezione, **Ctrl+D** deseleziona, **Ctrl+A** seleziona tutta la tela, **Ctrl+Z** annulla. La barra laterale è scorrevole. Una selezione riguarda le coordinate della tela; Copia, Taglia e Canc agiscono sul livello attivo.

## Download e prestazioni

**BiRefNet adattivo** è un’alternativa più compatta, circa 181 MB: usa l’esportazione ONNX dinamica di senty-au, con convoluzioni native e pesi BiRefNet Lite. **Automatica** prova 512 pixel di analisi e, soltanto in caso di memoria insufficiente, riprova a 384 e 256. Puoi impostare una risoluzione manuale fra quelle proposte: per renderla effettiva premi di nuovo Riconosci soggetto. Una risoluzione maggiore può recuperare dettagli ma consuma più memoria; non aumenta le dimensioni finali del file, che sono sempre quelle originali.

**InSPyReNet** è il modello inizialmente selezionato. Prima di usarlo, apri **Componenti esterni → Gestisci componenti esterni…** e premi **Installa**; il download è circa 377 MiB. Anche BiRefNet adattivo si installa da quella finestra. L'app mostra autore, licenza, attribuzione e fonte, verifica hash e dimensione e permette di annullare o riprovare. Non scarica modelli all'avvio o quando scegli un modello. Dopo l'installazione i modelli funzionano offline. InSPyReNet analizza a 1024 × 1024 e richiede più memoria; il controllo di risoluzione sopra viene ignorato. Sul PC attuale può servire chiudere altri programmi; se la memoria non basta, puoi tornare a BiRefNet adattivo.

La variante release espone al momento solo InSPyReNet e BiRefNet adattivo, perché i pesi delle altre opzioni rembg non hanno ancora una provenienza, revisione e licenza fissate per la procedura di installazione. La copia di lavoro originale non è stata modificata. Le immagini vengono elaborate localmente. Un solo modello resta caricato, con impostazioni che limitano le copie e la memoria trattenuta. Il ritaglio e l’esportazione possono essere più lenti per foto grandi. Il limite di apertura è 60 megapixel. La selezione automatica conserva il soggetto dominante, che può includere più oggetti.

## Reinstallazione su un altro computer

### Installazione della variante release

Usa l'installer Windows x64, che include l'app, Python, Tcl/Tk e le librerie
bloccate. L'installer configura le miniature e l'apertura dei file `.aahc` per
l'utente corrente; non richiede privilegi amministrativi e non cambia l'app
predefinita. I modelli AI e i motori video non sono inclusi: si installano su
richiesta da **Componenti esterni → Gestisci componenti esterni…**.

L'helper di registrazione è compilato per .NET Framework 4. Windows 10 e Windows 11
supportano .NET Framework 4.x; non è necessario scaricare Python o installare un
runtime .NET separato sui sistemi supportati. [Microsoft: versioni .NET incluse in
Windows](https://learn.microsoft.com/en-us/dotnet/framework/install/on-windows-and-server).

### Avvio dai sorgenti

Per lo sviluppo installa Python 3.12 a 64 bit con Tcl/Tk dal sito ufficiale Python.
Da questa cartella esegui `powershell.exe -NoProfile -ExecutionPolicy Bypass -File
.\packaging\prepare-environment.ps1`: installa le dipendenze bloccate, ma non
scarica modelli o motori IA. Avvia con `Avvia.cmd`. Non copiare soltanto la `.venv`
su un altro computer: gli ambienti Python hanno percorsi locali.

## Licenze e sorgenti

Il file `LICENSE` specifica i file del codice a cui si applica; non estende la stessa licenza automaticamente a modelli, dipendenze o asset. L’ambito della licenza per l’intero repository è ancora in revisione. Il confronto con fonti e condizioni d’uso è in `RICERCA.md` e `THIRD_PARTY_COMPONENTS.md`. Le immagini di esempio del checkout di sviluppo provengono dai campioni pubblici di [rembg](https://github.com/danielgatis/rembg/tree/main/examples) e sono escluse dal repository release finché non ne sono verificati i diritti.

Modello adattivo: [senty-au/BiRefNet_lite-ONNX-dynamic](https://huggingface.co/senty-au/BiRefNet_lite-ONNX-dynamic), licenza MIT, revisione fissata `173d635935b93839608b9b9039da8d1d212471e9`. SHA-256 del file verificato: `1e0da42f0fde010e32e938bad388457ecefe35806fde9d923421997861ae9391`. L’app verifica questa impronta quando carica il modello. Non esegue codice remoto del repository.

InSPyReNet: progetto originale [plemeri/InSPyReNet](https://github.com/plemeri/InSPyReNet), MIT; conversione ONNX [yashmishra12/inspyrenet-onnx](https://github.com/yashmishra12/inspyrenet-onnx), basata sul checkpoint `ckpt_base.pth` della release `transparent-background` 1.2.12, con pesi dichiarati invariati. SHA-256 ONNX: `31b7b16a77407d0c4a0d00c6c0e2790a53dacf8c0baf0eaa8ab0cc094951d016`. Il file viene verificato durante il download e prima dell’uso. Per le condizioni commerciali delle immagini, consulta la sezione **Uso commerciale delle immagini ottenute** in `RICERCA.md`.

## Selezione del livello e bacchetta magica

**Seleziona pixel del livello** carica la trasparenza dei pixel del livello attivo come selezione, escludendo le zone completamente trasparenti e conservando i valori parziali. Non richiede il riconoscimento IA e rispetta la posizione del livello sulla tela.

La selezione verde è visibile anche su **Fondo scuro**, **Bianco** e **Trasparenza**. **Espandi selezione** e **Riduci selezione** mantengono la vista scelta e non vengono più sovrascritti dalla selezione IA. Attiva **Anteprima ritaglio selezione** per nascondere temporaneamente tutto ciò che è fuori dalla selezione; disattivala per vedere nuovamente il verde. È soltanto un’anteprima: per modificare i pixel usa Canc oppure Inverti e Canc; il salvataggio esporta il documento effettivo.

Con **Bacchetta 1** o **Bacchetta ∞**, clicca o trascina sulle aree da selezionare. La **tolleranza 0–255** determina quanto possono differire i colori; **Solo aree contigue** limita il risultato alla zona collegata al punto cliccato. **Alt** o **+** aggiunge, **Ctrl** sottrae; una pressione di **Shift** scambia la modalità +/−. Puoi scegliere anche **Nuova selezione**, **Aggiungi** o **Sottrai** nelle Proprietà. Il suffisso 1 indica selezione condivisa; ∞ memorizza una selezione per livello/frame. Il confronto usa i pixel del livello, non il colore dello sfondo di anteprima.

## Prendere colori da un altro livello

Seleziona il livello da correggere e i pixel da ricolorare. Premi **Prendi colori da altro livello…**, scegli il livello sorgente e la distanza massima in pixel originali, poi **Applica colori**. Il programma copia RGB dal pixel non completamente trasparente più vicino del livello sorgente, rispettando la posizione dei due livelli sulla tela. Un campione alla stessa posizione ha precedenza; con distanza zero vengono usati soltanto i campioni sovrapposti. I pixel senza un campione entro la distanza restano invariati. La trasparenza del livello attivo e il livello sorgente non cambiano. Il sorgente può essere nascosto. **Annulla** ripristina i colori precedenti. La selezione rimane disponibile; **Deseleziona** toglie il verde per vedere meglio il risultato. Per evitare di copiare un alone già presente nel sorgente, prepara quel livello eliminando prima i pixel indesiderati.

## Regolazioni, palette e gomma

Il pulsante **Luminosità / contrasto / colore…** nella barra laterale apre un pannello con Luminosità, Contrasto, Vividezza e tre bilanciamenti Ciano–Rosso, Magenta–Verde e Giallo–Blu. I valori partono da zero. **Anteprima** mostra le regolazioni senza modificare il documento; **Applica** le registra sul livello attivo, **Annulla** chiude senza applicare e **Azzera** riporta i controlli a zero. Dopo aver applicato puoi usare Ctrl+Z. La trasparenza rimane invariata. Se esiste una selezione, si corregge soltanto quella zona; altrimenti tutto il livello. Deseleziona per vedere i colori senza il verde. Il bilanciamento colore regola i canali sull'intero intervallo tonale; non replica tutti i controlli di Photoshop per ombre, mezzitoni e luci.

Nel pannello **Colore** a sinistra scegli il colore di primo piano oppure premi **Colore…**. Selezionando **Pennello** si apre il pannello **Strumento** accanto a **Livelli/Video**; il pulsante verticale delle opzioni, posto a sinistra di **Livelli/Video**, mostra l'icona dello strumento attivo e riporta ai suoi controlli. Puoi dipingere anche su un livello vuoto.

**Pennello**, **Gomma** e **Timbro clone** hanno impostazioni indipendenti. In **Strumento → Pennello e gomma → Impostazioni pennello** scegli tipo rapido (morbido, duro, Matita, Aerografo, Pennino calligrafico o Quadrato netto), punta, dimensione, opacità, bordo, durezza, flusso e spaziatura. **Pennelli** mostra le anteprime dei tipi rapidi e i preset personalizzati: seleziona un preset per applicarlo allo strumento attivo, scrivi un nome per salvarne uno nuovo. **Default** è protetto; gli altri preset si possono aggiornare o eliminare. Con **Netto** il bordo è secco; **Graduale** lo sfuma. Flusso e spaziatura controllano l'accumulo dei tratti; la Gomma riduce l'alpha. Se c'è una selezione gli strumenti agiscono solo al suo interno. Ogni trascinamento si annulla con un solo Ctrl+Z.

## Cursore del pennello e Intervallo colori

Con **Pennello** e **Gomma**, il cerchio sotto il cursore mostra la dimensione effettiva sulla foto, seguendo lo zoom e il controllo della dimensione. Con **Graduale**, il cerchio tratteggiato interno indica il nucleo più netto; il cerchio esterno indica il limite della sfumatura. Il controllo esistente misura il raggio in pixel originali: il diametro del cerchio è il doppio.

**Intervallo colori…**, accanto al pulsante per prendere colori da un livello, apre una finestra con foto e maschera. Clicca sulla foto per scegliere un colore; **Shift+clic** aggiunge un campione, **Ctrl+clic** esclude un campione. Puoi usare anche i tre pulsanti di modalità. **Tolleranza / sfumatura** allarga l’intervallo: zero seleziona il colore esatto, valori maggiori includono colori simili con una transizione graduale. Il bianco indica selezione piena, il grigio selezione parziale e il nero esclusione. I pixel completamente trasparenti sono sempre esclusi.

Puoi campionare il livello attivo oppure tutti i livelli visibili, invertire l'intervallo e sostituire, aggiungere o sottrarre dalla selezione precedente. **Applica selezione** modifica solo la selezione; **Annulla** chiude senza modificarla. Ctrl+Z annulla la selezione applicata. Le regolazioni colore, il pennello, Canc, Taglia e Copia rispettano i valori parziali della maschera. Questo strumento riproduce le funzioni principali di Intervallo colori, non l’algoritmo proprietario di Photoshop né i suoi preset per tonalità e incarnato.

### Scegliere il colore nell'intervallo

La finestra distingue **FOTO** e **MASCHERA**. Il nero della maschera significa “non selezionato”, non è il colore campionato. Ora anche un clic sulla maschera prende il colore dalla stessa posizione della foto. Il riquadro del campione mostra il colore effettivo, il codice esadecimale e RGB. **Scegli colore…** permette di scegliere direttamente qualsiasi colore senza campionarlo. Per impostazione iniziale vengono campionati tutti i livelli visibili; disattiva la casella per limitarti al livello attivo.

## Nuova disposizione, pixel e livelli

L'interfaccia usa un tema scuro con strumenti rapidi a sinistra, immagine al centro e schede **Livelli**, **IA** e **Proprietà** a destra. I menu File, Modifica, Immagine, Selezione, Livelli, Visualizza e Guida permettono di raggiungere i comandi. La scheda Proprietà contiene dimensioni, opacità, palette e regolazioni. Le schede sono scorrevoli.

Ingrandendo dal 100% in su, i pixel vengono mostrati senza interpolazione: diventano quadrati netti. Da **800%** puoi visualizzare la **Griglia pixel**, disattivabile con la casella sopra l'immagine. La percentuale effettiva compare nella nota del documento. **Pixel reali** porta al 100%, **Adatta** centra l'immagine. Lo zoom arriva al 6400%; per immagini grandi si renderizza solo la zona visibile. Il tasto centrale consente di spostarsi anche durante lo zoom.

**Rinomina** oppure doppio clic sul livello (o F2) cambia il nome. **Unisci sotto** (Ctrl+E) unisce il livello attivo con quello immediatamente sottostante; entrambi devono essere visibili. **Unisci visibili** (Ctrl+Shift+E) unisce i livelli visibili mantenendo quelli nascosti; i livelli visibili devono essere consecutivi nell'ordine, altrimenti riordina prima quelli nascosti. I comandi conservano il risultato e la trasparenza sulla tela, ma le parti fuori dalla tela vengono eliminate dall'unione. Ctrl+Z ripristina i livelli separati. Salva un progetto prima di unire se vuoi mantenere una copia modificabile.

## Bilanciamento colore per intervallo tonale

Usa **Immagine → Bilanciamento colore…** o il pulsante nella scheda Proprietà. Le tre schede **Ombre**, **Mezzitoni** e **Luci** hanno ciascuna i propri controlli Ciano–Rosso, Magenta–Verde e Giallo–Blu da −100 a +100. Le impostazioni delle tre schede si sommano nella stessa anteprima; cambiare scheda non cancella gli altri valori. **Conserva luminosità** limita il cambiamento di luminosità mentre sposta i colori; per colori fuori gamut riduce la saturazione per mantenere il valore luminoso. **Anteprima**, **Applica**, **Azzera tutti** e **Annulla** permettono confronto e conferma. La selezione viene rispettata e la trasparenza non viene modificata. L'algoritmo è originale, non una copia esatta di Photoshop. I controlli riprendono quelli documentati da [Adobe per Bilanciamento colore](https://helpx.adobe.com/photoshop/desktop/adjust-color/color-corrections/apply-color-balance-and-photo-filter-adjustments.html).

Il tasto centrale trascinato sposta sempre la vista, anche con il laccio aperto. Doppio clic o Invio chiudono il poligono (servono almeno tre vertici).

## Opacità livello e regolazioni del bilanciamento

Nella scheda **Proprietà** trovi **Opacità livello**: 100% mostra il livello pienamente, 0% lo rende completamente trasparente. La modifica riguarda il livello intero, non soltanto la selezione, e conserva i pixel originali. Cambiando livello il controllo mostra il valore di quel livello. Il PNG esportato rispetta l'opacità; il progetto `.aahc` conserva il valore modificabile. Ctrl+Z annulla. L'opacità della gomma rimane un controllo separato.

In **Bilanciamento colore**, ogni scheda Ombre, Mezzitoni e Luci ora contiene anche **Luminosità**, **Contrasto** e **Vividezza di questo intervallo**. Puoi regolare colore e questi tre valori nella stessa anteprima, con impostazioni indipendenti per le tre fasce tonali. La selezione, se presente, limita la zona di intervento. **Conserva luminosità** conserva la luminosità durante lo spostamento di colore; il controllo Luminosità aggiunto può comunque modificarla intenzionalmente. Applica conferma tutto insieme; Azzera tutti ripristina tutti i controlli delle tre schede. Questi controlli agiscono sulla fascia tonale, non su un singolo colore campionato: per isolare un colore specifico crea prima una selezione con Intervallo colori.

## Selezioni parziali e prestazioni

Con la rotella, sia l'ingrandimento sia la riduzione mantengono sotto il cursore lo stesso punto dell'immagine. L'anteprima IA e la maschera vengono riutilizzate finché documento e parametri non cambiano; spostare la vista, cambiare zoom o disegnare i vertici del laccio non ripete il ritaglio IA. Gli aggiornamenti ravvicinati dello zoom e delle pennellate vengono raggruppati; l'ingrandimento renderizza solo la zona visibile. Foto molto grandi e regolazioni effettive possono comunque richiedere elaborazione.

**Laccio antialias** mantiene i bordi selezionati parzialmente, anche quando il contorno passa fra i pixel. Per un bordo rigorosamente netto disattiva la casella prima di chiudere il laccio. **Sfuma selezione (px)** e **Applica sfumatura** aggiungono una transizione graduale alla selezione esistente; zero non aggiunge sfumatura. Il riconoscimento IA, Intervallo colori e la selezione del livello mantengono la copertura parziale.

Un pixel selezionato al 50% non è diviso fisicamente: la selezione assegna una copertura. **Canc** riduce la sua opacità di circa metà; selezione al 100% elimina il pixel e allo 0% lo lascia invariato. **Copia** e **Taglia** conservano questa copertura nel ritaglio. Ripetere Canc sulla stessa selezione parziale attenua ulteriormente il pixel. Taglia e incolla di bordi parziali può lasciare una combinazione semitrasparente: non equivale a ricostruire automaticamente l'immagine originale. Le trasparenze effettive vengono salvate nel PNG e nel progetto; Ctrl+Z ripristina i pixel precedenti.

Questa gestione segue il principio di antialias e sfumatura descritto da [Adobe per i bordi delle selezioni](https://helpx.adobe.com/photoshop/desktop/make-selections/refine-modify-selections/refine-and-soften-selection-edges.html) e i valori di selezione ricavati dalla trasparenza nella [documentazione Selection](https://developer.adobe.com/photoshop/uxp/ps_reference/classes/selection/). L'algoritmo dell'app resta originale. Espandi/Riduci usa la geometria della selezione e, per distanze frazionarie, interpola la copertura tra le due distanze intere adiacenti, creando pixel parzialmente selezionati. Puoi aggiungere ulteriore morbidezza con Applica sfumatura.

## Canc sul laccio e decimi di pixel

Con il laccio ancora aperto, **Canc/Del** rimuove l'ultimo punto; premendolo ripetutamente torni indietro punto per punto. Non cancella i pixel mentre sono presenti vertici aperti. Chiudi il laccio con doppio clic o Invio; a quel punto Canc elimina o attenua i pixel selezionati come prima.

Il controllo **Bordo selezione** accetta passi di **0,1 pixel**, inclusi 0,1–1,0 e valori superiori, come 1,5. Puoi scrivere sia `0,1` sia `0.1`. Espandi e Riduci cambiano la selezione, senza modificare l'immagine. Le frazioni sono rappresentate da copertura parziale dei pixel: espansione 0,1 aggiunge circa il 10% di selezione nella fascia adiacente; riduzione 0,1 riduce la copertura del bordo. La maschera ha 256 livelli, quindi il valore viene arrotondato a questa precisione. L'operazione è relativa alla selezione attuale; Ctrl+Z la annulla. Per provare diversi valori sulla stessa selezione, annulla prima il tentativo precedente.

## Zoom sul mouse, Riempi e laccio continuo

La rotella ingrandisce e riduce attorno al punto sotto il mouse, mantenendolo nella stessa posizione della vista. **Adatta** rimane il comando per ricentrare tutta l'immagine.

**Riempi** usa il colore della palette e l'opacità nelle Proprietà. Clicca con il sinistro nell'area: la tolleranza determina i colori simili da riempire; Solo aree contigue limita l'intervento alla zona connessa al clic. La selezione esistente limita ulteriormente il riempimento e ne mantiene la copertura parziale. Per riempire tutta la selezione, senza confrontare i colori, usa **Modifica → Riempi selezione**; senza selezione questo comando riempie tutto il livello. Il riempimento agisce sull'area della bitmap del livello attivo e si annulla con Ctrl+Z.

Per il laccio: **sinistro** aggiunge un vertice; tenendolo premuto e trascinando vengono aggiunti circa **sei punti al secondo**, più il punto finale al rilascio. **Destro** annulla il tracciato aperto, **centrale trascinato** sposta la vista; usa Invio o doppio clic per chiudere il contorno. **Canc/Del** rimuove l'ultimo vertice. **Ctrl+Z** annulla un punto aggiunto o ripristina un punto rimosso; dopo clic destro recupera il tracciato precedente, anche se non era chiuso. Subito dopo aver chiuso, Ctrl+Z riapre il tracciato per continuare a modificarlo. Un nuovo tracciato senza Shift/Ctrl sostituisce la selezione precedente; Shift aggiunge e Ctrl sottrae quando chiudi il nuovo contorno.

## Colori del laccio e aggiornamento durante le pennellate

Il tracciato aperto è **blu** in modalità aggiunta (Shift al primo punto), **rosso** in modalità sottrazione (Ctrl al primo punto), verde quando sostituisce la selezione. Linee e vertici usano lo stesso colore. Il trascinamento aggiunge circa sei punti al secondo, più il punto finale al rilascio.

L'aggiornamento non viene più rimandato da ogni movimento successivo: durante il disegno resta programmato a intervalli brevi. Pennello e gomma riutilizzano una bitmap per l'intera pennellata e aggiornano la composizione soltanto nella zona modificata. Ctrl+Z conserva comunque l'intero stato precedente al trascinamento. La velocità effettiva dipende ancora da dimensioni della foto, zoom e numero di livelli.

## Livelli con il mouse e unione dei selezionati

Nell'elenco **Livelli**, clicca un nome per selezionarlo; **Ctrl+clic** aggiunge o toglie livelli dalla selezione multipla. Trascina un livello selezionato nell'elenco per cambiare l'ordine: se ne hai selezionati più di uno si spostano insieme, mantenendo il loro ordine relativo. Con **Sposta livello** trascina invece sulla tela per spostare le immagini dei livelli selezionati insieme. Ctrl+Z annulla entrambi gli spostamenti.

Doppio clic sul nome, **Rinomina** oppure F2 apre un campo direttamente nella riga del livello: **Invio** conferma, **Esc** annulla; uscire dal campo conferma il nome. Non compare una finestra separata.

**Unisci selezionati** nella scheda Livelli o nel menu Livelli unisce soltanto quelli scelti con Ctrl; servono almeno due livelli, tutti visibili. Gli altri restano separati. L'unione mantiene opacità e trasparenza e viene inserita nella posizione del livello selezionato più alto. Se fra quelli scelti esistono altri livelli non selezionati, questa nuova posizione può cambiare le sovrapposizioni: Ctrl+Z ripristina sempre la struttura precedente. Le parti fuori dalla tela vengono eliminate dall'unione, come negli altri comandi di unione.

La selezione multipla agisce sul riordino, sullo spostamento con lo strumento Sposta livello e su Unisci selezionati. Pennello, cancellazione e regolazioni continuano ad agire sul livello attivo, cioè l'ultimo selezionato.

## Tasto centrale, scorrimento e Canc sui livelli

Il **tasto centrale** trascinato muove sempre la vista: non chiude più il laccio. Per chiuderlo usa **doppio clic sinistro** o Invio. I vertici del laccio restano aperti quando sposti la vista.

Sull'immagine, **Ctrl+rotella** scorre orizzontalmente a destra/sinistra; **Shift+rotella** scorre verticalmente in alto/basso. Senza modificatori la rotella mantiene lo zoom ancorato al mouse. Se premi entrambi i modificatori ha precedenza lo scorrimento orizzontale.

Nell'elenco Livelli, **Canc/Del** elimina i livelli selezionati, anche più di uno scelto con Ctrl. La selezione deve avere il focus nell'elenco (clicca un livello). Ctrl+Z li ripristina. Se elimini tutti i livelli rimane un livello vuoto trasparente. Quando il focus è sulla tela, Canc continua invece a rimuovere un punto dal laccio aperto oppure a cancellare i pixel selezionati. Durante la rinomina Canc agisce sul testo, senza eliminare il livello.

## Automazioni

La scheda **Automazioni** esegue questa sequenza sul livello attivo:

1. Riconosci soggetto sempre con **InSPyReNet**.
2. Inverti la selezione IA.
3. Cancella i pixel selezionati.
4. Seleziona i pixel dal livello risultante, mantenendo i valori di trasparenza parziale.
5. Inverti questa nuova selezione.
6. Espandi il bordo della selezione di **1,5 px** (valore regolabile a passi di 0,1).
7. Cancella di nuovo.

La seconda selezione deriva dai pixel rimasti dopo la prima cancellazione. Non viene riutilizzata la maschera IA iniziale per il secondo passaggio. Il risultato corrisponde alle stesse operazioni manuali del programma; le due cancellazioni conservano i valori di copertura parziale.

Il modello è fisso a InSPyReNet, indipendentemente da quello scelto nella scheda IA. I parametri della maschera nella scheda IA sono applicati alla prima selezione; con i valori iniziali mostrati nell'interfaccia la maschera resta naturale. La sola opzione **Controllo: pausa dopo tutte le selezioni** si trova subito dopo il riconoscimento: se attiva, l'automazione si ferma dopo aver creato le selezioni IA, così puoi verificarle e correggerle prima di premere **Continua dalle selezioni**. Non ci sono pause o spunte di controllo dopo le cancellazioni. Puoi aggiungere, riordinare, attivare, disattivare e rimuovere i passaggi. Le cancellazioni possono essere aggiunte più volte e ognuna conserva il proprio conteggio. Le distanze accettano valori fra 0 e 200 pixel, anche con la virgola decimale. Tutti i parametri della maschera sono regolabili direttamente in Automazioni e sono gli stessi della scheda IA: soglie, bordo, sfumatura, fascia e trasparenza, oltre alla correzione aloni. **Ripristina sequenza base** ripristina il flusso di selezione e pulizia con 3 Canc, selezione pixel del livello, seconda inversione, espansione 0,2 px e una cancellazione; la pausa di controllo resta attiva. **Salva configurazione** conserva passaggi, ordine, espansione, parametri IA e correzione aloni per i prossimi avvii.

Premi **Esegui automazione** per applicare tutti i passaggi. Un solo **Ctrl+Z** annulla l'intera sequenza. Gli altri livelli, la posizione e l'opacità del livello attivo restano invariati. Non viene esportato automaticamente: controlla il risultato e usa Esporta quando vuoi.

### Confronto fra automazione e operazioni manuali

Dopo Canc e Taglia manuali, **Anteprima parametri IA** ora si disattiva, come dopo l'automazione. Prima restava attiva e applicava una seconda maschera soltanto a video: bordi e ciuffi potevano sembrare più scuri o più trasparenti del PNG reale. Le due procedure mostrano ora i pixel effettivi, senza questa differenza di visualizzazione. Per confrontare riparti dallo stesso originale, usa gli stessi parametri e la stessa percentuale di zoom.

Con **Correggi aloni** disattivato, le cancellazioni modificano l'alpha e azzerano i pixel completamente cancellati; non schiariscono RGB dei pixel rimasti. Un residuo bianco presente nel colore originale può restare visibile se il pixel viene soltanto attenuato. Con la correzione aloni attiva, l'automazione corregge RGB durante la prima cancellazione dello sfondo invertito; questo è un intervento aggiuntivo rispetto a Canc manuale. Per riprodurre la sequenza manuale pura lascia la correzione disattivata, come nella schermata iniziale dell'utente.

## Cancellazioni ripetute e mantenimento della vista

Il preset iniziale dell'automazione è **InSPyReNet → inverti → Cancellazione (3 Canc) → seleziona pixel del livello → inverti → espandi 0,2 px → Cancellazione (1 Canc)**. Ogni cancellazione mantiene il proprio conteggio, da 1 a 100. I vecchi preset con “Prima cancellazione” e “Seconda cancellazione” vengono convertiti automaticamente in queste voci generiche, mantenendo ordine, conteggi e stati attivi.

Le cancellazioni successive utilizzano la stessa selezione della loro fase e attenuano ulteriormente i pixel parzialmente selezionati. La selezione del livello viene ricavata solo dopo aver concluso tutte le cancellazioni della prima fase. Un Ctrl+Z annulla comunque l'intera automazione.

Canc manuale, Taglia, Cancella sfondo IA e automazione mantengono la vista scelta: Fondo scuro, Bianco o Trasparenza non vengono sostituiti automaticamente dopo la cancellazione. Il PNG trasparente continua a salvare la trasparenza reale, indipendentemente dal fondo usato per vedere l'immagine.

## Video: frame, galleria e automazione

La scheda **Video** (oppure File → Apri video) apre video MP4, MOV, MKV, AVI, WebM e altri formati riconosciuti da FFmpeg. Nella variante Release, FFmpeg non è incluso nell'installer: installalo su richiesta da **Componenti esterni → Gestisci componenti esterni…** (sezione Video, download circa 170 MB), oppure usa un eseguibile FFmpeg configurato sul PC. La lettura estrae tutti i frame, numerati da **1**, in una cache locale e genera miniature. Il programma conserva in memoria soltanto il frame aperto e le miniature della pagina corrente: la cache su disco può occupare molto spazio per video lunghi o grandi.

L'elenco mostra tutti i numeri dei frame: selezionane uno per aprirlo sulla tela. **Galleria di tutti i frame** mostra le miniature, dodici per pagina, con Precedenti/Successivi; cliccando una miniatura apri quel frame. Puoi usare i normali strumenti sui singoli frame; passando a un altro frame le modifiche vengono conservate in progetti nella cache. Per conservare un lavoro fuori dalla cache, usa Salva progetto o Esporta.

Per l'elaborazione configura prima la scheda **Automazioni**, poi in Video scegli:

- **Primo frame** e **Ultimo frame**: intervallo compreso fra i due valori.
- **Ogni N frame**: 1 elabora tutti; 2 elabora uno sì e uno no; 3 elabora uno ogni tre. Con primo frame 1, N=3 elabora 1, 4, 7…; con primo frame 2 elabora 2, 5, 8…

Premi **Automazione sui frame…** e scegli una cartella. L'app crea una sottocartella nuova contenente i **PNG RGBA trasparenti** dei soli frame selezionati, mantenendo il numero originale nel nome. Il file `sequenza.json` registra frame elaborati, intervallo, passo, fps del video e parametri usati. L'automazione legge i frame originali del video e usa lo stesso motore delle immagini singole, con InSPyReNet e tutti i passaggi e le ripetizioni configurati. Le modifiche manuali fatte nell'editor non vengono aggiunte all'elaborazione batch.

**Mostra frame elaborati, se disponibili** consente di confrontare risultato e originale sulla tela. I frame saltati rimangono consultabili come originali. **Interrompi lettura / elaborazione** interrompe alla prima pausa disponibile fra frame; un riconoscimento IA già in corso deve terminare. I file già completati restano salvati e il riepilogo registra l'interruzione.

Questa versione esporta una sequenza di immagini, non un nuovo filmato: audio e montaggio non vengono esportati. Ogni frame viene riconosciuto indipendentemente; non viene applicata una stabilizzazione temporale dei bordi. La cache contiene i frame del video e i progetti delle modifiche: non eliminarla mentre il video è aperto. Il wrapper `imageio-ffmpeg` è una dipendenza Python; nella build Release il suo eseguibile GPL incluso nella wheel viene escluso e il programma usa il componente FFmpeg LGPL installato separatamente.

## Ritaglia con calamita e gestione dei frame

Scegli **Ritaglia** e trascina sulla tela; puoi poi spostare i bordi del riquadro. **Calamita** aggancia i bordi al contenuto vicino, con distanza regolabile in pixel dello schermo. **Adatta ritaglio al contenuto** include tutti i pixel con alpha maggiore di zero, anche **1 su 255**, quasi invisibili: soltanto i pixel completamente trasparenti sono esclusi. Invio o **Applica ritaglio** conferma; Esc annulla il riquadro. Ctrl+Z ripristina anche le dimensioni precedenti.

Nella scheda Video puoi selezionare più frame con Ctrl, attivarli/disattivarli individualmente, attivarli tutti o disattivarli tutti. Il doppio clic cambia l’attivazione. **Canc**, quando l’elenco dei frame ha il focus, rimuove i frame selezionati dal lavoro; **Ctrl+Z** ripristina la rimozione. Il video originale e i file originali restano conservati. I frame disattivati o rimossi vengono esclusi dall’automazione.

**Sovrapponi tutti i frame attivi** li mostra insieme come livelli. Le parti opache dei frame superiori possono coprire quelli sotto. **Attiva solo elaborati** aiuta a vedere insieme gli scontorni. In questa vista, Ritaglia applica lo stesso riquadro a tutti i frame attivi e conserva la trasparenza. Disattiva la sovrapposizione per lavorare su un solo frame.

**Esporta frame attivi…** salva in una nuova cartella i frame attivi nella versione mostrata (originale o elaborata), includendo le modifiche manuali conservate. L’automazione continua invece a partire dagli originali. La galleria permette di cambiare l’attivazione anche dalle miniature.

## Progetti video, salvataggio finale e riempimento del contenuto

**Salva progetto** include ora la sessione video nel file `.aahc`: frame originali estratti, risultati elaborati, modifiche dei singoli frame, frame attivi/rimossi, frame corrente, vista sovrapposta e intervallo dell’automazione. Puoi riaprirlo senza dipendere dal video originale o dalla vecchia cache. Il file può essere grande perché contiene le immagini dei frame. I vecchi progetti conservano solo il documento che contenevano già: per includere il video occorre salvarlo nuovamente dal lavoro aperto.

In **Automazioni**, il passaggio finale **8. Esporta il risultato dopo l’automazione** è facoltativo e parte disattivato. Senza questo passaggio l’elaborazione video mantiene i risultati nella cache del lavoro, non chiede una cartella di esportazione. Salva progetto per conservarli nel progetto, oppure usa **Esegui solo salvataggio / esportazione…** o **Esporta frame attivi…** più tardi. Attivando il passaggio finale, scegli la cartella prima dell’elaborazione video. Per un’immagine singola si apre l’esportazione a elaborazione completata. Salva configurazione conserva anche questa preferenza.

Il laccio viene disegnato con una linea sottile di un pixel dello schermo, mantenendo blu per aggiunta e rosso per sottrazione.

Seleziona la zona da ricostruire e premi **Riempi in base al contenuto della selezione** in Proprietà (anche nel menu Modifica). **Automatico** sceglie Navier–Stokes per superfici uniformi e PatchMatch per texture o dettagli; quando riconosce un tratto lungo e sottile usa la ricostruzione contestuale alla scala originale, se l’area di confronto resta contenuta. **Standard** lascia scegliere il metodo dal menu sottostante. L'area sorgente **Auto** cerca contesto simile vicino al bordo, **Personalizzata** usa le zone dipinte in verde e **Campiona tutti i livelli visibili** usa il composito ma applica i pixel ricostruiti solo al livello attivo. Ctrl+Z annulla. PhotoCraft usa una piramide EM/PatchMatch con voto sovrapposto; Scontorno continua a usare PyPatchMatch/OpenCV e non riproduce ancora l’intero solver di PhotoCraft.

## Visibilità dei frame come livelli

Il video si apre ora nella **Vista livelli: mostra insieme i frame attivi**. Attiva tutti, Disattiva tutti, Attiva/disattiva selezionati e le caselle della galleria aggiornano automaticamente questa composizione. Disattivando tutti i frame, la tela diventa vuota e mostra il fondo di visualizzazione scelto. Clicca sul pallino a sinistra del frame per mostrarlo/nasconderlo direttamente. Selezionare una riga nella vista livelli non nasconde gli altri frame.

I frame vengono composti in ordine crescente: quelli con numero più alto stanno sopra. Un frame opaco copre quelli sotto, proprio come un livello opaco; dopo lo scontorno, le zone trasparenti permettono di vedere gli altri soggetti. **Modifica solo il frame selezionato** apre il singolo frame per lavorarci. Quando cambi di nuovo la visibilità, torna la composizione dei frame attivi e conserva le modifiche del singolo frame. I frame restano separati nella sessione video, senza caricare tutti i livelli originali in memoria.

## Riempimento migliorato: texture e campionamento

In Proprietà, **Automatico** sceglie Navier–Stokes per superfici uniformi e PatchMatch per texture o strutture. L’area sorgente **Auto** usa una finestra dimensionata intorno alla selezione; **Auto simile al bordo** restringe i donatori a zone il cui colore e contrasto assomigliano al contesto immediato; **Rettangolare** usa il margine impostato. **Personalizzata** apre una vista dell’immagine: il verde indica le zone che possono fornire pixel e l’arancione la selezione da riempire. Dipingi con il sinistro per aggiungere sorgenti e con il destro per escluderle. **Ripristina Auto** torna alla sorgente iniziale; **Svuota** azzera la zona e permette di dipingerla da capo. Sono ammessi solo pixel opachi fuori dalla selezione; se non ne rimangono, il programma mostra un errore. Auto simile al bordo torna a tutti i donatori validi se ne trova troppo pochi.

Nel menu **Motore** è disponibile anche **Riempimento contestuale**. Usa i pixel visibili attorno al foro per confrontare le toppe, ma copia solo dall’area sorgente consentita. Per i tratti sottili, **Automatico** prova questo percorso senza ridurre la risoluzione quando il costo stimato è limitato. **Adattamento colore** applica a ogni toppa un guadagno e uno scostamento per canale stimati dal contesto noto; i livelli Nessuno/Predefinito/Alto/Molto alto seguono il principio documentato da PhotoCraft. Il motore contestuale resta più lento del PatchMatch e non usa ancora la sua piramide EM né il voto di tutte le toppe sovrapposte.

Dimensione dettaglio (3–31 px; predefinita 11) regola la dimensione delle porzioni. Sul campione sintetico a bande e righe descritto in `PERF.md`, 11×11 ha mantenuto meglio la continuità del pattern rispetto a 9×9; strutture diverse possono richiedere valori diversi. I pixel completamente esterni alla selezione restano identici e quelli trasparenti o quasi trasparenti non vengono usati come sorgente. Il metodo Standard riduce le aree di lavoro superiori a 640 px; il riempimento contestuale riduce quelle superiori a 768 px solo se la selezione non è lunga e sottile. I fori sottili mantengono la risoluzione anche se sono lunghi: questo può richiedere più tempo. Il riempimento resta annullabile.

**Auto simile al bordo** riprende l’idea documentata da PhotoCraft di descrivere il contorno con colore medio e contrasto locale e di restringere l’area sorgente, ma la maschera è una stima più leggera e non include il taglio sensibile ai bordi di PhotoCraft. Il motore PyPatchMatch usa già una piramide multirisoluzione e passaggi EM-like; PhotoCraft aggiunge altre opzioni di adattamento dei campioni, come colore, rotazione, scala e riflessione. I risultati vanno confrontati sul contenuto concreto: su texture e strutture la sorgente personalizzata può evitare di campionare elementi estranei, mentre per superfici uniformi Auto può essere più adatto.

## Scelta Standard / PatchMatch

In Proprietà → Riempimento in base al contenuto → **Motore**, scegli **Standard**, **PatchMatch** (PyPatchMatch 2.1.1, MIT) o **Riempimento contestuale**. Il nuovo motore usa il contesto anche quando non può copiare da quella zona; non è una replica del motore multiscala di PhotoCraft. PatchMatch resta una ricostruzione per texture, non un modello generativo capace di inventare oggetti semanticamente plausibili. Il metodo Texture/Superfici uniformi riguarda soltanto Standard. Dimensione dettaglio e Zona di campionamento valgono per tutti. I pixel trasparenti o quasi trasparenti non vengono usati come sorgente e il risultato modifica soltanto la selezione; i bordi parzialmente selezionati vengono miscelati. Ctrl+Z annulla. Il calcolo è locale e può richiedere più tempo su dettagli grandi e aree ampie.

Riferimenti: https://github.com/mauwii/PyPatchMatch e https://pypi.org/project/PyPatchMatch/ . Il confronto riguarda il principio del riempimento classico; non è una certificazione di equivalenza con Photoshop. Le licenze del motore e delle sue dipendenze sono incluse nell’ambiente del programma.

## Frame separati, posizione e selezione animata

La vista video insieme ora contiene un livello distinto per ciascun frame attivo. Dopo l’automazione sono attivi soltanto i frame effettivamente elaborati: i frame originali saltati non si mescolano automaticamente con quelli ritagliati. Il progetto conserva la composizione salvata, la posizione dei frame e le dimensioni dopo il ritaglio. La cache mantiene gli originali per confronto, ma non aggiunge una seconda copia nella composizione.

In Proprietà attiva **Seleziona livello / frame con clic sulla tela**. Con Naviga o Sposta livello, un clic seleziona il livello superiore con un pixel non trasparente sotto il mouse; trascina per spostarlo. Con la tela attiva, le frecce spostano i livelli selezionati di 1 pixel, Shift+freccia di 10 pixel. La selezione tramite elenco continua a funzionare anche con la casella disattivata. I frame sono elencati anche in Livelli nella vista insieme. Per limitare la memoria, questa vista supporta fino a 240 milioni di pixel complessivi dei frame attivi.

La selezione viene mostrata con un contorno bianco/nero tratteggiato animato, senza la tinta verde. L’animazione aggiorna il solo bordo, non ricalcola l’immagine. La maschera della selezione e la sua sfumatura restano invariate.

## Copia e incolla tra progetti

Seleziona uno o più livelli/frame nell’elenco, oppure con gli strumenti di selezione dei livelli sulla tela, e usa **Ctrl+C**. **Ctrl+V** crea copie separate nel progetto corrente, mantenendo pixel, posizione, visibilità e opacità. Puoi aprire un altro progetto o crearne uno nuovo prima di incollare: gli appunti interni del programma restano disponibili finché il programma rimane aperto. Nella vista video a livelli, le copie incollate diventano nuovi frame della sessione. Con una selezione di pixel e uno strumento di selezione/ritocco, Copia continua a copiare la porzione selezionata del livello attivo. Gli appunti sono interni ad AutomAzioneHC: questo comando non trasferisce automaticamente il contenuto ad altre applicazioni.

## Selezioni indipendenti e pausa Controllo

Le **Selezioni indipendenti per livello / frame** sono attive di default. Passando a un altro livello nella vista insieme viene mostrata la sua selezione; laccio, bacchetta, espansione e riduzione modificano quella del livello corrente. Il pulsante **Selezione indipendente (laccio)** in Proprietà attiva questa modalità e il laccio. Disattiva la casella per usare una selezione comune.

In Automazioni, attiva **Controllo: pausa dopo tutte le selezioni**. Per i video il programma prima riconosce il soggetto di tutti i frame attivi dell’intervallo (rispettando Ogni N), poi si ferma senza cancellare pixel. Seleziona i frame o livelli negli elenchi e correggi le selezioni. Premi **Continua automazione**: le cancellazioni, il ritaglio comune opzionale e l’esportazione opzionale usano le maschere corrette senza ripetere il riconoscimento. In un normale progetto di immagini il controllo riconosce tutti i livelli visibili e permette di correggerli separatamente. I parametri dei passaggi successivi sono quelli dell’avvio del controllo. La casella deve essere attiva insieme al passaggio di riconoscimento per creare la pausa.

Le maschere indipendenti associate ai livelli presenti nel documento vengono incluse nel progetto salvato. La pausa e il pulsante Continua appartengono alla sessione corrente: aprendo un altro progetto si annulla la continuazione pendente. Nei video, disattivare o eliminare un frame durante il controllo lo esclude dalla continuazione.

## Laccio frazionario e selezione debole

Il contorno normale bianco/nero indica le zone selezionate almeno al 50%; un secondo contorno rosso tratteggiato animato mostra le zone selezionate fra 1/255 e meno del 50%. Il laccio con **Laccio antialias** attivo calcola la copertura con 8×8 campioni al centro delle frazioni di pixel: un rettangolo che copre metà pixel produce selezione 128/255 e Canc ne attenua l’alpha, invece di cancellarlo interamente. Con antialias disattivato la selezione resta netta.

Laccio: tieni **+** (anche sul tastierino) oppure **Alt** per aggiungere; **Ctrl** sottrae. Shift non è più il modificatore di aggiunta del laccio. Il cursore è una croce con un cerchio centrale, e il simbolo +/− accanto indica il modificatore. Durante il trascinamento il laccio accetta fino a 60 punti al secondo, in base agli eventi del mouse; clic singoli, doppio clic di chiusura e destro di annullamento restano disponibili.


Il laccio aggiorna il solo tracciato durante il movimento, senza ricostruire l’anteprima. Alt o + aggiungono, Ctrl sottrae; il simbolo cambia alla pressione del tasto. L’area cancellazione viola usa dieci gradazioni: chiara quando Canc rimuove poco, scura quando rimuove molto. Lo 0% resta senza colore; il 100% è il viola più scuro. Le gradazioni indicano la copertura della selezione per una pressione di Canc.

Le gradazioni viola sono separate da contorni neri di un pixel sullo schermo. Il trascinamento fuori dalle liste di livelli e frame non avvia più lo scorrimento automatico involontario.

Intensità cancellazione a colori: 10% giallo, 20% verde, 30% rosso, 40% blu, 50% arancione, 60% viola, 70% bianco, 80% nero, 90% marrone, 100% grigio. Legenda visibile sopra l'immagine; zero senza colore. I contorni delle fasce alternano viola e nero e si muovono; il contorno principale resta bianco e nero. Le percentuali sono indicative, arrotondate a decine.

Aggiornamento: 70% rosa e 80% celeste sostituiscono bianco e nero. I contorni animati alternano il colore della rispettiva percentuale e nero. Colori opachi mostra le fasce senza trasparenza; disattivandolo tornano semitrasparenti. Il contorno rosso è stato rimosso.

Ogni colore ha una casella per nascondere o mostrare quella fascia senza modificare la selezione. Dettaglio fasce 1–10% imposta la distanza percentuale dei contorni interni; 1 distingue ogni punto percentuale. La lettura sotto il cursore mostra la copertura effettiva. Intensità laccio 1–100% determina la selezione creata: per esempio 25% seleziona parzialmente i pixel; l'antialias attenua ulteriormente i bordi.

Mostra solo selezionati, presente in Livelli e Video, isola nell'anteprima tutti gli elementi selezionati, anche se disattivati. La visibilità originale e i frame attivi non cambiano; togliendo la spunta torna la vista normale. La selezione multipla è supportata. I frame selezionati non ancora caricati vengono caricati al primo utilizzo.

Le frecce nell'elenco livelli aggiornano il livello/frame mostrato. Shift nel laccio inverte aggiunta e sottrazione e il colore blu/rosso del tracciato. Il laccio ha un sottile bordo bianco su sfondo scuro o nero su sfondo chiaro. La casella 0% Bianco è sempre visibile nella legenda accanto al Grigio ed è selezionata per impostazione iniziale. Il bianco sull’immagine compare solo quando Intensità cancellazione a colori è attiva. Il contorno rosso è stato rimosso. Corretta la transizione dell'automazione: i vecchi pixel non sovrascrivono i nuovi risultati e le coordinate dei PNG elaborati non ereditano vecchi spostamenti.

Continua dalle selezioni è utilizzabile anche senza pausa Controllo: usa le selezioni esistenti dei livelli/frame attivi, comprese quelle salvate nel progetto, e salta il riconoscimento IA. Per i frame usa i pixel attuali (anche ritagliati), senza ripartire dagli originali. Ogni elemento attivo da elaborare deve avere una maschera. Lo 0% Bianco è nella legenda accanto al Grigio. Shift nel laccio ora funziona a pressione singola: cambia aggiunta/sottrazione e rimane nella nuova modalità fino alla pressione successiva.

Ctrl+Z dà priorità al laccio aperto: annulla un punto per volta fino a svuotarlo, senza modificare prima la selezione precedente. Poi riprende la cronologia delle azioni; una selezione appena chiusa con il laccio viene riaperta e anche i suoi punti possono essere rimossi uno alla volta.

Livelli: Attiva tutti e Disattiva tutti cambiano la visibilità dell'intero elenco; Ctrl+Z annulla. Nella vista video gli stessi pulsanti controllano tutti i frame. Mostra solo i frame selezionati si trova sopra l'elenco nella scheda Video. Apri accetta direttamente anche MP4, MOV, MKV, AVI, WEBM, M4V e GIF e avvia il caricamento dei frame.


## Ingrandimento IA locale

Premi **Ingrandisci IA** nella barra superiore. Scegli il modello e il fattore **2×, 3× o 4×**, poi **Calcola anteprima**. La barra mostra la percentuale quando il motore la comunica; durante le fasi senza avanzamento misurabile resta animata. Con più livelli, la percentuale complessiva tiene conto delle loro dimensioni. Il confronto mostra inizialmente tutta l’immagine: a sinistra l’ingrandimento convenzionale, a destra quello IA. Usa la rotella per fare zoom sul punto del mouse e trascina con il tasto sinistro o centrale per spostarti; le due viste restano sincronizzate. «100%» mostra i pixel alla dimensione reale e «Mostra tutta» ripristina la vista completa. **Applica al progetto** ingrandisce tutti i livelli, inclusi quelli nascosti, e conserva nomi, visibilità, opacità, posizioni e selezioni. **Ctrl+Z** annulla l’ingrandimento. Dopo l’applicazione puoi salvare il progetto o esportare normalmente.

- **Real-ESRGAN generale**: prima scelta per immagini generiche; usa Vulkan sulla Radeon.
- **Real-ESRGAN anime**: da provare per personaggi illustrati e disegni.
- **Real-ESRGAN anime veloce**: rete più leggera, fattori nativi 2×/3×/4×.
I modelli installabili non sono inclusi nell’app o nell’installer: si scaricano su richiesta da **Componenti esterni → Gestisci componenti esterni…**. Sono disponibili i modelli elencati in «Modelli aggiuntivi» e l’archivio ufficiale **Real-ESRGAN NCNN Vulkan**, che comprende le varianti generale, anime e anime veloce. Attenzione: la licenza del codice e del motore non chiarisce i diritti commerciali dei pesi Real-ESRGAN. Prima di usare commercialmente i risultati, chiedi conferma agli autori dal pulsante **Contatta autore** nella scheda Real-ESRGAN; la [richiesta ufficiale #677](https://github.com/xinntao/Real-ESRGAN/issues/677) è ancora aperta. L’installazione non concede diritti commerciali. Il colore viene elaborato dall’IA e la trasparenza viene ingrandita separatamente; i colori dei pixel totalmente trasparenti sono estesi dai pixel vicini prima dell’elaborazione per evitare contaminazioni dei bordi. Gli aloni già presenti nei pixel visibili dell’originale possono comunque rimanere.

I modelli 4× producono prima il risultato nativo 4× e lo riducono se scegli 2×/3×. Il limite di lavoro è 60 megapixel, anche per il risultato intermedio. Il pulsante **Interrompi** ferma il calcolo; i modelli PyTorch terminano la porzione in corso.

Questa prima integrazione lavora sui progetti immagine con livelli. L’elaborazione diretta dell’intera sessione video non è ancora collegata: puoi copiare i frame in un nuovo progetto immagine.

Fonti: [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN), [chiarimento commerciale sui pesi #677](https://github.com/xinntao/Real-ESRGAN/issues/677), [HAT / Real-HAT Sharper](https://github.com/XPixelGroup/HAT), [SPAN HFA2k](https://github.com/Phhofm/models/releases/tag/2xHFA2kSPAN), [Spandrel](https://github.com/chaiNNer-org/spandrel).


## Modelli aggiuntivi: leggeri e pesanti

La lista **Ingrandisci IA** indica **Leggero**, **Medio** o **Pesante** accanto a ogni modello. È una classificazione del carico di elaborazione, non una classifica della qualità.

| Modello | Peso | Uso suggerito |
|---|---|---|
| SPAN HFA2k | Leggero | Illustrazioni, modello nativo 2×. |
| RealPLKSR HFA2k | Medio | Illustrazioni con sfocatura/compressione. |
| LexicaDAT2 | Pesante | Immagini generate con IA e texture. |
| Real-HAT Sharper | Pesante | Strutture e materiali con maggiore nitidezza e dettaglio ricostruito. |
| ATD RealWebPhoto | Pesante | Fotografie, edifici, strutture e texture con restauro percettivo. |

Per le strutture prova **Real-HAT Sharper** e **ATD RealWebPhoto**, poi **LexicaDAT2** se l’immagine proviene da un generatore IA. Questi modelli possono ricostruire o modificare texture e piccoli dettagli; confronta l’anteprima al 100%.

**Calcolo PyTorch**: Auto sceglie GPU NVIDIA quando PyTorch la rileva, altrimenti il processore. Puoi forzare Processore oppure GPU NVIDIA. Questa impostazione riguarda SPAN, RealPLKSR, DAT, Real-HAT e ATD; Real-ESRGAN usa il proprio motore Vulkan. I modelli pesanti funzionano anche sul processore, ma possono richiedere molto tempo.

Sul fisso Windows con NVIDIA, chiudi il programma ed esegui **Prepara GPU NVIDIA.cmd** nella cartella del programma. Il comando installa PyTorch CUDA dal repository ufficiale, poi mostra se la GPU è disponibile. Richiede una scheda e un driver compatibili con CUDA 12.8. Riavvia il programma e lascia Auto oppure seleziona GPU NVIDIA. La GPU del fisso non è stata testata da questa installazione sul portatile.

**Porzioni (px)**: 64 riduce la memoria usata; 128/256 possono velocizzare l’elaborazione sul fisso, ma richiedono più memoria. Il modello rimane in memoria per evitare di ricaricare i pesi per ogni livello; cambiando modello viene liberato quello precedente.

Nella variante Release, **SPAN HFA2k**, **RealPLKSR HFA2k**, **LexicaDAT2**, **Real-HAT Sharper** e **ATD RealWebPhoto** si scaricano come file singoli; l’archivio **Real-ESRGAN NCNN Vulkan** installa il motore e i suoi modelli. Tutto si gestisce da **Componenti esterni → Gestisci componenti esterni…**, nell’area dati utente `models/upscale`; i file non sono nel repository o nell’installer. SPAN HFA2k lavora a 2× e viene ridimensionato per 3×/4×; gli altri modelli PyTorch lavorano a 4×. La scheda Real-ESRGAN avverte che i diritti commerciali dei pesi non sono chiariti e offre il collegamento per chiedere agli autori. Per RealPLKSR la scheda mostra la discrepanza tra `CC BY 4.0` e `CC-BY-0.4`. La trasparenza resta elaborata separatamente.

Fonti dei pesi: [SPAN HFA2k](https://github.com/Phhofm/models/releases/tag/2xHFA2kSPAN), [RealPLKSR HFA2k](https://github.com/Phhofm/models/releases/tag/4xHFA2k_ludvae_realplksr_dysample), [LexicaDAT2](https://github.com/Phhofm/models/releases/tag/4xLexicaDAT2_otf), [Real-HAT](https://github.com/XPixelGroup/HAT), [ATD RealWebPhoto](https://github.com/Phhofm/models/releases/tag/4xRealWebPhoto_v3_atd).


### Avanzamento e vista dei selezionati
Durante lo scontornamento compaiono una percentuale per le fasi del riconoscimento corrente e un indicatore animato. L’analisi IA è una chiamata unica: la percentuale resta sulla fase di analisi finché il modello non restituisce la maschera. Nei video queste fasi si riferiscono al singolo riconoscimento, non alla percentuale totale dei frame.
La vista «Mostra solo i selezionati» elabora soltanto i livelli scelti, anche se nascosti. Il cambio fra frame già caricati non rilegge i file e non ricompone tutti gli altri livelli.


### Interfaccia a pannelli
Gli strumenti sono a sinistra e la tela occupa il centro. A destra, Livelli e Video sono nel pannello superiore; IA, Proprietà, Selezione e Automazioni sono nel pannello inferiore. Trascina i divisori per cambiare la larghezza della tela e l’altezza dei due pannelli. Le proprietà mostrano i controlli dello strumento attivo; intensità, colori e bordi della selezione sono nella scheda Selezione. Opacità del livello è nella scheda Livelli. Copia, taglia e incolla restano nel menu Modifica e disponibili con le scorciatoie.


### Riprendere dopo un errore durante l’automazione video
Premi «Continua dopo errore…» in Video o Automazioni. Il programma riprova il frame fallito usando gli stessi parametri, riutilizzando le selezioni già conservate e saltando i frame completati. Anche il pulsante «Continua dalle selezioni» riprende un errore video ancora in sospeso. Il lavoro resta nella stessa cartella: selezioni e avanzamento sono salvati su disco.
Dopo un riavvio, apri il video/progetto originale, premi «Continua dopo errore…» e scegli la cartella che contiene sequenza.json. Le vecchie sequenze senza riprendi.json possono essere recuperate quando il video originale è ancora disponibile: i frame salvati vengono mantenuti, mentre le vecchie maschere non salvate devono essere riconosciute nuovamente. Non cambiare video durante la ripresa. Se la memoria continua a essere insufficiente, libera RAM prima di riprovare.


### Chiusura rapida del laccio
Il laccio mantiene il campionamento antialias 8×8 e la stessa precisione dei pixel parziali, con un calcolo vettoriale che evita la scansione ripetuta di tutti i segmenti. Chiudere il laccio aggiorna la selezione senza ricomporre i livelli o ricalcolare l’anteprima IA. I calcoli dei colori percentuali vengono eseguiti solo quando la relativa visualizzazione è attiva.


### Riprodurre l’animazione dei frame
Nella scheda Video premi «Riproduci animazione…». La finestra mostra uno alla volta i frame attivi, nell’ordine del video, con le modifiche attualmente disponibili. Puoi usare Pausa/Riproduci, Ferma, Precedente/Successivo, la barra di scorrimento, gli FPS e Ripeti. Lo sfondo può essere trasparenza, bianco o scuro. La riproduzione è un’anteprima e non modifica il progetto né le selezioni. I frame vengono letti con un’elaborazione separata con una cache limitata.

### Automazione di una cartella di immagini
Apri la scheda Cartella e premi «Carica cartella immagini…». Puoi includere le sottocartelle. L’elenco carica i file senza tenere contemporaneamente tutti i pixel in memoria. Imposta i passaggi e i parametri nella scheda Automazioni, poi premi «Scontorna tutte le immagini». Questa automazione tratta ogni immagine separatamente e rispetta la casella Controllo. Se il ritaglio è attivo, si adatta al contenuto della singola immagine, compresi i pixel semitrasparenti.
«Salva i PNG nella cartella di destinazione» sceglie fra salvataggio nella destinazione indicata e conservazione temporanea nel lavoro; «Esporta risultati…» permette di salvarli in seguito. I risultati sono sempre PNG RGBA e vengono raccolti in una nuova sottocartella. I nomi duplicati ricevono un numero; gli originali restano intatti. Il doppio clic nell’elenco apre il risultato disponibile o l’originale.
Puoi interrompere l’elaborazione dopo l’immagine corrente e riprendere con «Continua cartella», anche dopo un errore di memoria. Le immagini già completate vengono saltate. I file illeggibili sono segnalati nell’elenco e gli altri vengono comunque elaborati.


### Controllo delle immagini di una cartella
Attiva «Controllo: pausa dopo tutte le selezioni» nella scheda Cartella o Automazioni: è la stessa opzione. Avvia lo scontorno della cartella. Prima vengono riconosciuti tutti i soggetti e salvate le relative selezioni; le cancellazioni e i PNG finali attendono la tua conferma. Si apre la prima immagine: correggi la selezione con il laccio, poi fai doppio clic sulle altre immagini nell’elenco per controllarle. Le correzioni vengono conservate separatamente per ciascun file. Premi «Continua cartella» o «Continua dalle selezioni» per applicare i passaggi successivi senza rifare il riconoscimento.

### Automazione su un singolo frame
Seleziona il frame e premi «Automazione sul solo frame selezionato» nella scheda Video, oppure «Esegui sul solo frame selezionato» in Automazioni. Funziona anche su un frame nascosto, senza elaborare gli altri frame o cambiare quali sono attivi. Usa i parametri correnti e, se Controllo è attivo, si ferma per la correzione della selezione di quel frame. Il ritaglio del singolo frame mantiene le dimensioni comuni del documento e allinea il risultato alla posizione del contenuto.


### Preset delle automazioni
In cima alla scheda Automazioni trovi PRESET AUTOMAZIONE. Scegli un nome nell’elenco per caricarlo; per salvare le impostazioni attuali scrivi un nome e premi «Salva preset». Per aggiornare un preset usa lo stesso nome e conferma la sostituzione. Per eliminarlo selezionalo e premi «Elimina preset»: le impostazioni attualmente applicate restano attive. I preset sono conservati nel file automation_presets.json e rimangono disponibili dopo la chiusura del programma.
Il preset «Default» contiene la sequenza standard (InSPyReNet, 3 Canc iniziali, espansione 0,2 px, 1 Canc finale, parametri IA neutri). È sempre disponibile: non può essere sovrascritto o eliminato. Se era già presente una configurazione salvata, viene conservata anche come «Configurazione precedente».
Ogni preset conserva tutti i passaggi, i parametri IA, le ripetizioni Canc, l’espansione, la pausa Controllo, le selezioni indipendenti, la correzione aloni, il ritaglio, l’esportazione, il formato, il salvataggio della cartella e l’intervallo «ogni N frame». I percorsi dei file e il primo/ultimo frame del video corrente non fanno parte dei preset. «Salva configurazione» continua a salvare le impostazioni da usare all’avvio.


### Bacchetta: aggiunta, sottrazione e cursore
Seleziona Bacchetta e usa «Modalità bacchetta» nelle Proprietà: Nuova selezione, Aggiungi + o Sottrai −. Come nel laccio, tieni Alt o + per aggiungere e Ctrl per sottrarre; una pressione di Shift scambia aggiunta e sottrazione. Il puntatore a cerchio e croce mostra il simbolo attivo e si adatta al chiaro/scuro dell’immagine.
La bacchetta usa la tolleranza corrente e «Solo aree contigue». Il rilevamento mantiene gli stessi risultati e tratta distintamente le aree totalmente trasparenti. I clic successivi riutilizzano i dati del livello quando possibile e aggiornano la selezione senza ricomporre tutti i livelli. Ctrl+Z annulla l’ultima modifica della selezione.


### Laccio magnetico temporaneo e Ctrl+Shift
Nel laccio, tieni Shift per agganciare il tracciato ai bordi vicini dell’immagine del livello attivo, sia di colore sia di trasparenza. Muovi il puntatore tenendo Shift per vedere il punto di aggancio, poi clicca per aggiungere un solo punto. Il movimento senza premere il pulsante mostra soltanto l’aggancio. Tenendo premuto il tasto sinistro e muovendo il mouse, vengono aggiunti punti magnetici in continuazione come nel laccio normale. Il rilascio del pulsante non aggiunge punti extra. Al rilascio di Shift torna il normale laccio a punti. La lettera M e il punto giallo indicano il magnete e la posizione di aggancio. Puoi regolare il raggio nelle opzioni Selezione, espresso in pixel sullo schermo. In una zona senza un bordo vicino il punto segue il mouse.
Lo scambio fra aggiunta e sottrazione del laccio in corso si fa con Ctrl+Shift, una volta per pressione; la combinazione funziona in entrambi gli ordini. Premila nuovamente per invertire ancora. Ogni nuovo laccio senza Alt o Ctrl parte come nuova selezione verde. Alt/+ avvia l’aggiunta, Ctrl avvia la sottrazione. La bacchetta mantiene il suo precedente scambio con Shift. Ctrl+Z annulla i punti magnetici uno alla volta.


### Tolleranza della calamita: colore e opacità
Nella scheda Selezione, sotto il raggio del magnete, trovi due caselle indipendenti: «Differenza colore (0–255)» e «Differenza opacità (%)». Attiva solo colore, solo opacità oppure entrambe. Con entrambe attive basta che il bordo superi una delle soglie. Disattivandole entrambe non c’è aggancio.
I numeri indicano la differenza minima fra pixel vicini: un valore basso intercetta bordi deboli, un valore alto richiede un contrasto maggiore. Il colore usa la massima differenza di un canale RGB; l’opacità è espressa in punti percentuali. Le differenze di trasparenza non vengono contate anche come differenze di colore e i colori nascosti dei pixel totalmente trasparenti vengono ignorati. Zero accetta qualsiasi differenza effettiva, ma non aggancia una zona perfettamente uniforme.


### Modificare i punti del laccio aperto
Con un tracciato ancora aperto, Alt+clic vicino a una linea inserisce un punto sulla linea. Alt+trascinamento vicino a un punto lo sposta, senza aggiungere altri punti. Puoi anche inserire un punto su una linea e trascinarlo subito. Il puntatore mostra + sulla linea e una freccia sul punto. La zona di aggancio resta facile da selezionare a ogni zoom. Ctrl+Z annulla inserimenti e spostamenti; Ctrl+Shift mantiene lo scambio fra aggiunta e sottrazione.


### Tasti aggiornati e preset del laccio
Alt+clic su una linea inserisce un punto; Alt+trascinamento su un punto lo sposta. Ctrl+clic su un punto esistente lo elimina. Ctrl+Z annulla anche la rimozione. Shift mantiene il magnete temporaneo e Ctrl+Shift scambia aggiunta/sottrazione.
Nella scheda Selezione trovi «PRESET LACCIO»: salva con nome, carica dall’elenco ed elimina i preset personalizzati. Default è sempre disponibile e protetto. I preset sono indipendenti da quelli delle automazioni, persistono nel file lasso_presets.json e includono antialias, sfumatura, intensità del laccio, raggio del magnete, soglie e caselle colore/trasparenza. Non memorizzano il tracciato o i punti.
La differenza di opacità è una differenza di alpha (trasparenza reale): un pixel bianco e uno nero entrambi opachi al 100% hanno la stessa opacità. Per il loro bordo attiva Colore. Il criterio Trasparenza trova invece passaggi fra pixel opachi, semitrasparenti o trasparenti, se la variazione fra pixel vicini supera la soglia. L’anteprima IA e i colori della selezione non modificano l’alpha del livello: prima di applicare il ritaglio il livello può essere ancora interamente opaco.


## Contenuto della copia GitHub

I modelli di scontorno e i componenti per l’ingrandimento si scaricano esplicitamente da **Componenti esterni → Gestisci componenti esterni…**. Il catalogo offre **SPAN HFA2k** per anime e illustrazioni (leggero, 2×), **RealPLKSR HFA2k** (medio, 4×), **LexicaDAT2** per immagini IA (pesante, 4×), **Real-HAT Sharper** per strutture (pesante, 4×), **ATD RealWebPhoto** per foto e strutture (pesante, 4×) e l’archivio **Real-ESRGAN NCNN Vulkan** per generale/anime. Per Real-ESRGAN i diritti commerciali dei pesi non sono chiariti; la scheda mostra l’avviso e il link agli autori. Per RealPLKSR il gestore avverte della discrepanza tra le dichiarazioni di licenza. I file sono salvati nell’area modelli dell’utente e non sono inclusi nell’installer. Il gestore mostra fonte, autore, licenza e attribuzione, verifica hash e dimensione, permette di annullare o riprovare e disinstallare i componenti. Le vecchie voci Real-CUGAN Pro, SPAN Nomos8k e HAT-S non compaiono nel menu perché file e condizioni dei relativi pesi non sono stati verificati per il download in-app; i dettagli restano nell’audit `THIRD_PARTY_COMPONENTS.md`.

## Comandi del laccio, storia e apertura trascinando

**Più documenti nella stessa finestra:** Apri / Ctrl+O permette di selezionare più immagini o progetti insieme (Ctrl/Shift nella finestra dei file). Puoi anche trascinare più file sulla tela: ciascuno si apre in una scheda sopra l’immagine. Clicca il nome di una scheda oppure usa Ctrl+Tab / Ctrl+Shift+Tab per cambiare documento. Ogni documento mantiene livelli, selezioni, laccio aperto, vista, zoom, anteprima IA, Annulla/Ripristina e Storia propri. Gli appunti restano condivisi per copiare e incollare tra documenti. Aprire di nuovo lo stesso file riporta alla sua scheda senza ricaricarlo. Durante un’elaborazione il cambio di scheda attende il completamento, così il risultato resta nel documento corretto.

L’asterisco accanto al nome indica modifiche non salvate. Chiudi la scheda attiva con ×, Ctrl+W o File → Chiudi scheda; puoi anche chiuderla con clic centrale sul nome. Se contiene modifiche, il programma chiede di salvarle, scartarle o annullare la chiusura. Un salvataggio annullato o fallito lascia il documento aperto. I documenti restano in memoria durante la sessione: salva i progetti prima di uscire.

**Linee dritte del laccio e anteprima:** dopo il primo punto, una linea tratteggiata mostra il segmento fino al prossimo punto prima del clic. Tieni premuta la barra spaziatrice per vincolarne l’angolo. Nella scheda Selezione scegli «Angoli con Spazio · passo (°)»: 15°, 30°, 45°, 60° o 90°; il valore iniziale è 45° e viene salvato anche nei preset del laccio. Con 90° ottieni linee orizzontali/verticali; con passi più piccoli ottieni anche le diagonali corrispondenti. Il cursore mostra il punto di arrivo e l’angolo. Puoi cliccare per fissarlo oppure trascinare: il trascinamento con Spazio crea un solo segmento dritto, annullabile con Ctrl+Z. Rilasciando Spazio torna il laccio libero. Il vincolo angolare ha priorità sulla calamita di Shift finché Spazio resta premuto. Nei campi di testo la barra spaziatrice mantiene la normale scrittura.

**Rifletti e ruota:** nel pannello Livelli, nel menu Livelli e nel menu del tasto destro → Trasforma livelli trovi Rifletti orizzontale, Rifletti verticale, Ruota 90° orario e Ruota 90° antiorario. Agiscono sui livelli selezionati per intero; più livelli vengono trasformati insieme attorno al centro del gruppo. Conservano i pixel RGBA senza ricampionamento, la trasparenza, l’opacità, la visibilità e l’ordine dei livelli. Le selezioni associate seguono la trasformazione. Ctrl+Z annulla l’operazione su tutti i livelli insieme, Ctrl+Y la ripristina; lo stato compare anche nella Storia. La tela mantiene le sue dimensioni. Se serve più spazio per una rotazione, estendila con Ritaglia prima di trasformare i livelli.

**Cancella la selezione:** seleziona uno o più livelli nell’elenco e premi Canc per cancellare i pixel selezionati su quei livelli. Funziona anche mentre l’elenco Livelli ha il fuoco. Un laccio aperto con almeno tre punti viene prima chiuso. Se sono attive le selezioni indipendenti, ogni livello usa la propria selezione salvata; un livello senza selezione propria usa quella del livello attivo. Disattiva l’opzione per applicare la stessa selezione a tutti. La cancellazione dei pixel di più livelli si annulla con un solo Ctrl+Z e si ripristina con Ctrl+Y. Per eliminare un livello intero usa il pulsante Elimina nel pannello Livelli.

**Copia e incolla una selezione:** seleziona i pixel nel livello attivo, premi Ctrl+C e poi Ctrl+V. Se il laccio è ancora aperto, Copia lo chiude prima. La selezione ha priorità anche con lo strumento Sposta o con l’elenco Livelli a fuoco. Ctrl+V crea un nuovo livello selezionato e lo posiziona esattamente sopra l’originale: usa Sposta livello per trascinare la copia. Ctrl+Shift+V incolla invece nei pixel del livello attivo. Trovi Copia e Incolla anche nella scheda Selezione, nel menu Modifica e nel menu del tasto destro.

**Duplica livello:** premi Ctrl+J oppure usa il pulsante Duplica livello nella scheda Livelli, il menu Livelli o il menu del tasto destro. Duplica i livelli selezionati per intero, anche se esiste una selezione di pixel; conserva posizione, trasparenza, opacità e visibilità. Non modifica gli appunti. Per copiare livelli interi tra documenti quando hai una selezione attiva, usa Livelli → Copia livelli interi, poi Ctrl+V nel documento di destinazione.

**Ritaglia può anche estendere la tela:** trascina un bordo o un angolo del riquadro oltre l’immagine, quindi premi Invio o Applica ritaglio. Le aree aggiunte sono completamente trasparenti; i pixel esistenti mantengono dimensione e qualità. Puoi estendere su tutti e quattro i lati, oppure ritagliare e ingrandire lati diversi nella stessa operazione. Ctrl+Z annulla, Ctrl+Y ripristina. Se il bordo si aggancia troppo vicino al contenuto, disattiva «Magnete sui pixel visibili» nelle opzioni Ritaglia.

- Nessun modificatore: un nuovo laccio crea una nuova selezione verde.
- Alt/+ al primo punto: aggiungi alla selezione. Ctrl al primo punto: sottrai.
- Ctrl+Shift: inverte aggiunta/sottrazione nel laccio aperto, una sola volta per pressione. Ripeti la combinazione per invertire ancora.
- Shift tenuto premuto: attiva la calamita. Senza Shift il laccio è normale.
- Spazio tenuto premuto: vincola l’angolo della linea al passo scelto fra 15° e 90°, con anteprima del punto e dell’angolo.
- Ctrl+A, con lo strumento laccio: attiva/disattiva «punti solo sui bordi agganciati». L’opzione agisce esclusivamente mentre Shift è premuto; senza Shift puoi inserire punti liberamente, anche fuori dall’immagine. Se l’opzione è disattivata, Shift continua ad agganciare ma permette punti liberi quando non trova un bordo.
- Ctrl+Z / Ctrl+Y: annulla / ripristina, anche i punti del laccio. Nei campi di testo i tasti restano dedicati alla scrittura.

Il pulsante **Storia** apre la cronologia delle modifiche del documento attivo. Clicca uno stato per ripristinarlo; gli stati successivi restano disponibili finché non fai una nuova modifica. Ogni documento conserva fino a 12 stati dei pixel e 150 passaggi di selezione/laccio, con immagini condivise in memoria. La cronologia resta disponibile cambiando scheda durante la sessione e non viene salvata nel progetto.

Trascina una o più immagini da Esplora file sulla tela o sulla finestra per aprirle in schede separate. Il componente necessario, `tkinterdnd2`, è incluso nei requisiti di installazione; in sua assenza il programma si apre comunque e resta disponibile il pulsante Apri.
