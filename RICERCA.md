# Ricerca: scontorno open source e modelli recenti

Verifica delle fonti ufficiali: **2 dicembre 2026**. Obiettivo: immagini statiche, soggetto riconosciuto automaticamente, selezione visibile e composizione su bianco. Le valutazioni pratiche qui sotto sono una scelta progettuale: non costituiscono una classifica misurata su tutte le immagini e tutti i modelli.

> **Stato nella variante release:** dal 2 dicembre 2026 l'app non usa più rembg per creare sessioni o scaricare pesi al primo uso. Sono selezionabili InSPyReNet e BiRefNet adattivo; entrambi si installano esplicitamente da **Immagine → Gestisci componenti IA…**, con revisione/hash fissati. Le note successive che descrivono download al primo uso o altri modelli rembg sono storico della versione precedente. Licenze e pacchettizzazione correnti sono nel [registro componenti](THIRD_PARTY_COMPONENTS.md).

## La distinzione che cambia il risultato

La segmentazione individua i pixel del soggetto. Il matting stima anche quanta parte del soggetto è presente nei pixel misti del bordo: capelli, peli, velo, motion blur. Una selezione binaria può essere corretta come sagoma e comunque apparire ritagliata male. Inoltre i colori del vecchio sfondo possono restare mescolati nei pixel parzialmente trasparenti. Serve eventualmente una stima del colore del primo piano, oltre alla maschera.

Per questo l’app conserva una maschera morbida, espone controlli moderati e offre la correzione dei colori durante l’esportazione. Non sostituisce automaticamente ogni pixel chiaro: questa strategia eliminerebbe anche parti bianche del soggetto. La documentazione di [rembg](https://github.com/danielgatis/rembg) descrive maschere, matting e decontaminazione dei colori.

## Confronto dei candidati

| Progetto | Cosa offre | Vincoli e scelta per questa app |
|---|---|---|
| [BiRefNet](https://github.com/ZhengPeng7/BiRefNet) | Segmentazione ad alta risoluzione; checkpoint generalisti, leggeri e per ritratti. Il progetto originale è del 2024 e documenta aggiornamenti nel 2025. | Repository MIT. Scelto come motore principale tramite ONNX: buona base per soggetti generici, senza richiedere un account o CUDA. Non è presentato come il modello più recente del 2026. |
| [InSPyReNet](https://github.com/plemeri/InSPyReNet) | Modello di saliency detection ad alta risoluzione, utilizzabile per estrarre il soggetto; variante base SwinB convertita in ONNX per l’esecuzione locale. | MIT per progetto e pesi base. Aggiunto come seconda scelta; input fisso 1024 × 1024, pesi circa 395 MB e memoria CPU più alta. Non è un benchmark comparativo eseguito qui. |
| [rembg](https://github.com/danielgatis/rembg) | Libreria e strumenti per rimozione dello sfondo, molteplici modelli, CPU/GPU, alpha matting e correzione colori. | Codice MIT; le licenze dei singoli modelli sono separate. Rimane in questa ricerca come confronto storico, ma la variante release non la dichiara più tra le dipendenze né la usa per il riconoscimento IA. |
| [BEN2](https://github.com/PramaLLC/BEN2) | Background Erase Network con approccio Confidence Guided Matting; modello base disponibile e pesi ONNX documentati. | Repository MIT. Gli autori distinguono il modello base aperto dal modello completo commerciale: i risultati del servizio non vanno attribuiti automaticamente alla versione locale. Alternativa interessante da confrontare su foto reali. |
| [SAM3 / SAM 3.1](https://github.com/facebookresearch/sam3) | Segmentazione guidata da testo e prompt visivi. Il README annuncia SAM 3.1 Object Multiplex il 27 marzo 2026, concentrato sul tracciamento di più oggetti. | Il percorso ufficiale richiede Python ≥3.12, PyTorch ≥2.7, GPU CUDA e accesso autorizzato ai checkpoint. Licenza Meta distinta. Utile per scegliere quale oggetto estrarre; non risolve da solo tutti i bordi di matting. Non installato nell’app CPU. |
| [SAM2Matting](https://github.com/FudanCVL/SAM2Matting) | Framework ECCV 2026: immagini e video, tracking separato dal matting, varianti SAM2/SAM3 e prompt punto, box o testo secondo la variante. | CC BY-NC-SA 4.0 per ricerca non commerciale. È una novità realmente pertinente del 2026, ma la licenza e l’integrazione più complessa lo rendono meno adatto alla versione locale generica consegnata. |
| [ZIM](https://github.com/naver-ai/ZIM) | Matting interattivo zero-shot, compatibile concettualmente con i prompt di SAM; ICCV 2025 Highlight. | CC BY-NC 4.0. Interessante quando occorre selezionare un oggetto particolare. Non un’opzione liberamente commerciale e non integrata in questa app. |
| [SDMatte / LiteSDMatte](https://github.com/vivoCameraResearch/SDMatte) | Matting interattivo con punti, rettangoli e maschere; pesi rilasciati ad agosto 2025. | Installazione ufficiale con dipendenze di ricerca, incluso Detectron2. Interessante per dettagli complessi; integrazione Windows più impegnativa. Licenza del codice e dei checkpoint da verificare per il proprio impiego. |
| [nobg / FeyNobg](https://github.com/feyninc/nobg) | Libreria del 2026 con API unificata, BiRefNet, SAM3, foreground refinement e un checkpoint FeyNobg. | Libreria Apache-2.0, ma SAM conserva la propria licenza e l’accesso gated. Richiede PyTorch/torchvision scelti per l’hardware. Le affermazioni di superiorità nel README sono degli autori, non un benchmark indipendente eseguito qui. |
| [Lucida](https://github.com/egeorcun/lucida) | Fine-tuning di BiRefNet per vetro, soggetti mimetizzati, testo, glow e illustrazioni; codice e pesi dichiarati MIT. | Novità pertinente nella ricerca corrente. Il README riporta confronti su 203 immagini, vantaggi su varie categorie e limiti su capelli/strutture sottili. È un benchmark degli autori, con categorie anche sintetiche. Documenta inoltre il ritorno ai pesi v7 dopo regressioni del successivo modello su collage reali: per un impiego pratico occorre fissare il checkpoint e verificarlo sul proprio materiale. |
| [withoutBG Open Weights](https://github.com/withoutbg/withoutbg-python) | SDK locale CPU ONNX, ramo matting e ramo BiRefNet selezionati da un router; separazione esplicita dal servizio cloud. | SDK Apache-2.0; modello composito con ulteriori condizioni DINOv3/Meta. Il README indica circa 1,5 GB al primo download. Merita confronto per capelli e trasparenze, senza confondere qualità locale e servizio cloud. |
| [ComfyUI-RMBG](https://github.com/1038lab/ComfyUI-RMBG) | Interfaccia a nodi che integra BiRefNet, BEN2, SDMatte, SAM/SAM2/SAM3 e altri modelli. | Comodo per chi usa già ComfyUI. È un integratore, non un modello nuovo; ogni componente conserva licenze e requisiti propri. Per questo uso ho preferito una finestra dedicata e semplice. |

## Perché non uso BRIA RMBG-2.0 come predefinito

[BRIA RMBG-2.0](https://github.com/Bria-AI/RMBG-2.0) è un candidato importante, basato su BiRefNet. Gli autori lo definiscono però **source-available per uso non commerciale**, con licenza CC BY-NC 4.0 e accordo commerciale separato. Non sarebbe corretto proporlo come open source senza restrizioni per fotografie di prodotti o e-commerce. La disponibilità del sorgente non implica da sola libertà d’uso commerciale.

La scheda ufficiale di [BRIA VRMBG-3.0](https://huggingface.co/briaai/VRMBG-3.0/blob/main/README.md) riguarda invece il video: per immagini statiche rimanda a RMBG-2.0. Non va considerata automaticamente una versione 3.0 del modello fotografico. Un’altra interfaccia locale disponibile è [LumaCut](https://github.com/ihateSAS/lumacut), con codice MIT e funzioni di maschera/esportazione: la novità dell’interfaccia va distinta dalla novità del modello sottostante.

## Scelta concreta

Scontorno Studio usa **BiRefNet Lite con esportazione ONNX dinamica e convoluzioni native** come predefinito. Le esportazioni standard General e Lite sono scaricate, ma hanno fallito per memoria insufficiente, rispettivamente al caricamento e durante l’inferenza. Una verifica del sistema in quel momento ha rilevato circa 6,94 GiB di RAM totali, 1,76 GiB disponibili e 1,25 GiB di memoria impegnabile residua: sono valori momentanei, non requisiti ufficiali dei modelli.

La soluzione concreta è l’esportazione di [senty-au](https://huggingface.co/senty-au/BiRefNet_lite-ONNX-dynamic), con pesi originali BiRefNet Lite, operatore ONNX DeformConv nativo e lato di analisi multiplo di 64. La scheda dell’autore riporta un’importante riduzione di memoria rispetto al grafo standard; i suoi tempi e confronti non sono misurazioni di questo computer. L’app parte da 512 pixel e può scendere a 384/256 se una richiesta di memoria fallisce. Il checkpoint e la sua impronta SHA-256 sono fissati nella guida. È un’esportazione della comunità, non un nuovo modello addestrato dagli autori di BiRefNet.

La variante release non espone Silueta, BiRefNet Portrait e IS-Net finché non vengono fissati il checkpoint e le condizioni del singolo modello. InSPyReNet usa l’ONNX pubblicato dal progetto di conversione, con pesi base dichiarati invariati; BiRefNet adattivo usa la revisione fissata dell’esportazione dinamica. Entrambi sono scaricati solo dopo **Installa** e verificati con SHA-256. Un solo modello resta caricato per contenere la memoria. La maschera viene riportata alle dimensioni originali. Salvare un’immagine grande non significa che il modello abbia analizzato tutti i dettagli a quella risoluzione.

La scelta privilegia funzionamento locale, disponibilità dei pesi e facilità di modifica. Non promette che BiRefNet vinca su ogni soggetto: trasparenze, oggetti mimetizzati, soggetti piccoli e più oggetti concorrenti possono richiedere un modello interattivo o una correzione manuale.

## Parametri: che cosa fanno davvero

La maschera va da 0 (sfondo) a 255 (soggetto). Con soglie `b` e `f`, la trasformazione è `alpha = clamp((maschera-b)/(f-b), 0, 1)`. La sfumatura e la dilatazione/erosione sono applicate alla maschera; il colore originale non viene ridisegnato.

| Preset | Soglia sfondo | Soglia soggetto | Bordo | Sfumatura | Correzione colori |
|---|---:|---:|---:|---:|---|
| Naturale / capelli | 0 | 255 | 0 px | 0 px | Disattivata, attivabile se serve |
| Prodotto opaco | 10 | 245 | 0 px | 0,3 px | Disattivata |
| Riduci alone | 5 | 250 | −1 px | 0,2 px | Attivata |

Questi sono punti di partenza conservativi e operativi, non parametri universalmente ottimali. Per capelli usare prima il preset naturale; restringere il bordo può cancellare ciocche sottili. Per un alone colorato provare prima la correzione colori e controllare l’export. Per un residuo solido di sfondo intervenire con il pennello o la soglia sfondo. Non aumentare indiscriminatamente la sfumatura: può creare un bordo slavato.

La correzione colori usa `estimate_foreground_ml` di PyMatting, con la maschera modificata dall’utente. Non è uno sbiancamento del soggetto. È opzionale perché può essere lenta e, su certi oggetti trasparenti, cambiare i colori in modo indesiderato. Nessun algoritmo può ricostruire esattamente da una sola fotografia il primo piano e lo sfondo che si sono mescolati.

## Verifica e limiti di questa consegna

Il collaudo è completato con **BiRefNet adattivo a 512 pixel** su tre fotografie pubbliche del repository rembg: animale, ritratto e automobile. I risultati sono in `esempio/confronto.jpg` e i dati in `esempio/verifica.json` / `esempio/verifica_completa.json`. La prima prova con caricamento e correzione colori ha richiesto 20,81 secondi; le successive, con modello già caricato, 3,52 e 3,59 secondi. Sono tempi su quelle immagini, non promesse generali. Sono stati controllati inferenza, alpha morbido, dimensioni originali, bianco puro dove alpha è zero e applicazione effettiva dei preset. La GUI ha superato apertura, cinque anteprime, pennello, annullamento e preset. Non è un benchmark di qualità su fotografie dell’utente. Il software permette la correzione manuale proprio perché il risultato automatico va controllato.

Il modello InSPyReNet viene scaricato, verificato con l’hash atteso e caricato correttamente; il tentativo di inferenza a 1024 px su questo computer termina però con `bad allocation`, anche limitando il calcolo a un thread. L’app mostra un messaggio e libera il modello dopo l’errore. Il risultato InSPyReNet non è quindi collaudato su questa macchina: per provarlo serve più memoria libera; BiRefNet adattivo resta il percorso verificato qui.

L’app elabora singole immagini. Non implementa descrizioni testuali del soggetto, video, elaborazione massiva o una selezione SAM3. I pennelli aggiungono/rimuovono regioni della maschera; non sono prompt per riaddestrare o rieseguire il modello. I parametri vengono applicati alla maschera originale anche nell’anteprima. Verifica salvataggio calcola inoltre la correzione colori alla risoluzione originale; Pixel reali consente il confronto al 100%. È stato verificato che questa anteprima coincide pixel per pixel con il PNG esportato.

## Uso commerciale delle immagini ottenute

Per i risultati prodotti con **BiRefNet adattivo** e **InSPyReNet base** l’uso commerciale è consentito dalle licenze MIT dichiarate per i pesi e i progetti. La licenza MIT riguarda il software e i pesi, non impone condizioni alle immagini elaborate; se ridistribuisci l’app o i pesi, conserva gli avvisi e il testo delle licenze. [BiRefNet](https://github.com/ZhengPeng7/BiRefNet) · [InSPyReNet](https://github.com/plemeri/InSPyReNet) · [conversione ONNX InSPyReNet e relativo avviso MIT](https://github.com/yashmishra12/inspyrenet-onnx).

**Non usare i pesi locali Bria RMBG-2.0 per creare immagini destinate a un’attività commerciale senza un accordo con Bria**: la licenza pubblicata è CC BY-NC 4.0. Scontorno Studio non lo include. Le opzioni basate su altri pesi (per esempio IS-Net o Silueta) vanno valutate secondo la licenza del checkpoint specifico, separata dalla licenza MIT di `rembg`. In ogni caso l’app non concede diritti sulla fotografia originale, sui marchi o sulle persone ritratte e non garantisce che l’immagine di partenza possa essere usata commercialmente.
