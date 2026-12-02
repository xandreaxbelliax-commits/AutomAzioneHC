# Confronto della variante AutomAzioneHC-Release

## Baseline verificata

Il confronto usa outputs/ScontornoStudio-Photoshop come sorgente di lavoro più recente disponibile: i file principali risultano aggiornati al 29 novembre 2026; la copia storica outputs/ScontornoStudio risulta invece aggiornata principalmente al 10 ottobre 2026. Questa scelta è basata sulle date locali dei file e va confermata con l’autore prima di un merge o di una pubblicazione. Nessuna delle due cartelle ha un repository Git o un remote: non è possibile dedurre da esse quale revisione sia stata pubblicata su GitHub.

Confronto ricalcolato il 2 dicembre 2026 sui file applicativi, documenti, script e test. Sono stati esclusi virtualenv, modelli, cache, configurazioni personali, cartelle Tcl/Tk, anteprime shell binarie e progetti utente.

| Evidenza | ScontornoStudio-Photoshop | AutomAzioneHC-Release |
|---|---:|---:|
| File del perimetro di confronto prima dell’audit | 124 | 123 |
| File comuni con lo stesso nome | 122 | 122 |
| File applicativi/documentali comuni con contenuto diverso | 4 | 4 |
| File applicativo presente solo nella variante | 1 | — |
| Immagini diagnostiche presenti solo nella sorgente | 2 | — |

Il documento THIRD_PARTY_COMPONENTS.md, aggiunto durante l’audit release, non è incluso nel conteggio di base sopra.

## Differenze rilevate

- **help_center.py** è presente solo in AutomAzioneHC-Release. Aggiunge una guida ricercabile agli strumenti e alle scorciatoie.
- **app.py** nella variante integra il menu **Guida**, apre le istruzioni e la tabella delle scorciatoie e associa scorciatoie e percorsi menu alle azioni della palette. Ctrl+Maiusc+P apre la palette. La variante aggiunge anche **Selezione → Seleziona tutto**.
- **command_palette.py** nella variante cerca anche scorciatoie e percorsi dei menu e mostra la scorciatoia accanto al risultato.
- **GUIDA.md** nella variante descrive la nuova guida integrata e aggiorna le istruzioni per laccio, bacchetta e menu Guida.
- **.gitignore** differisce per l’esclusione di dati locali e per l’audit di rilascio; è configurazione del repository, non una funzione applicativa.
- content_fill_comparison.png e content_fill_patchmatch.png sono presenti nella sorgente ScontornoStudio-Photoshop ma non nella variante. Sembrano immagini diagnostiche, non codice; i diritti di pubblicazione non sono verificati e vanno lasciate fuori dal repository pubblico fino alla verifica.

Gli altri 122 file comuni considerati hanno lo stesso contenuto SHA-256 nel momento della comparazione. La variante contiene quindi soprattutto una copia delle funzioni della sorgente, con la guida in-app come aggiunta più visibile; non è una fork che ha ricevuto automaticamente gli aggiornamenti futuri della sorgente.

## Mappa delle funzioni AI nella variante

| Funzione | Punto di accesso visibile | Implementazione da verificare per la distribuzione |
|---|---|---|
| Riconoscimento/scontorno | Pulsante **Riconosci soggetto** e pannello **IA**; InSPyReNet è la prima scelta configurata | app.py, engine.py, external_components.py; InSPyReNet e BiRefNet dinamico sono installabili da fonti fissate e verificati. Il download reale su Windows pulito resta da provare. |
| Ingrandimento immagine | Pulsante **Ingrandisci IA** | upscale_ui.py, upscale.py, external_components.py; il gestore installa tre pesi CC BY 4.0 fissati, in formato safetensors. Gli altri modelli e i motori Vulkan restano da verificare. |
| Generazione di immagini e modifica di un’immagine | Menu **Immagine → Generatore locale (opzionale)…** | generation.py; profili presenti e percorsi configurabili nell’area utente, ma motori e modelli non sono ancora nel catalogo installabile. |
| Modifica guidata / ControlNet | Menu **Immagine → Modifica guidata (ControlNet)…** | structural_edit_ui.py, structural_edit_backend.py; motore e checkpoint non sono ancora nel catalogo installabile e vanno verificati singolarmente. |
| Guida e comandi rapidi | Menu **Guida → Istruzioni strumenti / Comandi rapidi**; palette con **Ctrl+Maiusc+P** | help_center.py, command_palette.py, shortcuts.py, app.py; la tabella va confrontata con tutti i binding reali prima del rilascio. |

La presenza di un comando nella UI non dimostra che la funzione sia installabile o pronta in una distribuzione pulita. Nel pacchetto di rilascio ogni funzione opzionale dovrà mostrare in modo chiaro se il motore e il modello sono installati, con una procedura esplicita per recuperarli.

## Cosa manca rispetto all’obiettivo release

1. Verificare su un profilo Windows pulito la migrazione verso i percorsi per utente; rimuovere le dipendenze residue da ambienti Python condivisi e creare il runtime autonomo.
2. Completare il lock e verificare una build Windows pulita.
3. Estendere il catalogo in-app ai componenti restanti che superano l’audit; il gestore esistente copre ora scontorno e tre pesi d’ingrandimento.
4. Completare avvisi/licenze e verificare i file binari e i pesi reali, non soltanto il repository upstream.
5. Rendere l’installer riproducibile, installare le associazioni e anteprime .aahc in modo reversibile e verificare aggiornamento/disinstallazione.
6. Pubblicare istruzioni, release e link di donazione dopo una revisione finale. Nessuna pubblicazione GitHub è stata eseguita.
