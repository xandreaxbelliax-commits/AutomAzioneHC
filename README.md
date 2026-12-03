# AutomAzioneHC

Editor desktop per scontornare e modificare immagini, gestire livelli e frame video, usare strumenti di selezione e animare immagini. Le funzioni opzionali di IA locale possono riconoscere soggetti, ingrandire, generare o modificare immagini.

**Versione:** 0.1.12 · **Sistema:** Windows 10/11, 64 bit · **Licenza:** GPL-3.0-or-later.

Le modifiche di questa versione sono elencate in [CHANGELOG.md](CHANGELOG.md).

## Installazione

Scarica `AutomAzioneHC-Setup-0.1.12.exe` dalla pagina **Releases** e avvia l’installer. Puoi scegliere la cartella, decidere se creare un collegamento sul Desktop e se avviare subito il programma. L’installer può chiedere l’autorizzazione di Windows per installare il runtime Microsoft Visual C++ se manca o è obsoleto.

I nuovi progetti usano l’estensione `.aahc`; i progetti `.scontorno` esistenti restano apribili. L’installazione registra il formato per l’utente corrente e non imposta silenziosamente AutomAzioneHC come app predefinita.

## IA e componenti opzionali

I componenti esterni si installano esplicitamente dal menu **Componenti esterni → Gestisci componenti esterni…**. Puoi visualizzare fonte e licenza, installarli o rimuoverli. Modelli e motori non sono inclusi nell’installer e non vengono scaricati all’avvio.

Le IA generative non sono ancora state testate a fondo e potrebbero avere dei problemi. L’app mostra questo avviso anche nelle finestre di generazione e modifica strutturale. I termini dei modelli sono distinti dalla licenza dell’app e possono limitare alcuni usi: consulta [inventario e attribuzioni](THIRD_PARTY_COMPONENTS.md) prima di installarli.

## Guida e comandi rapidi

Apri **Guida → Istruzioni strumenti** o **Guida → Comandi rapidi**. La palette comandi si apre con **Ctrl+Maiusc+P**. I dettagli sono anche in [GUIDA.md](GUIDA.md).

## Sostieni il progetto

I contributi sono facoltativi e non sbloccano funzioni. Il messaggio punk e il link PayPal sono in [SOSTIENI.md](SOSTIENI.md). Per sostenere gli autori di modelli e librerie, usa i collegamenti ufficiali nell’inventario delle terze parti.

## Avvio per sviluppatori

Per creare un ambiente locale, usa Python 3.12 a 64 bit con Tcl/Tk 8.6 e lancia:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\packaging\prepare-environment.ps1
```

Poi avvia `AutomAzioneHC.cmd`. Le istruzioni per la build Windows e lo stato delle verifiche sono in [INSTALLER-REQUIREMENTS.md](INSTALLER-REQUIREMENTS.md).

## Licenza

Il codice e la documentazione originali di AutomAzioneHC sono distribuiti secondo la **GNU GPL 3.0 o successiva** (`GPL-3.0-or-later`); il testo è in [LICENSE](LICENSE). Dipendenze, modelli e altri contenuti esterni mantengono le proprie condizioni, elencate in [THIRD_PARTY_COMPONENTS.md](THIRD_PARTY_COMPONENTS.md) e [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Le immagini e i progetti creati dagli utenti non diventano GPL per il solo fatto di essere elaborati con il programma.
