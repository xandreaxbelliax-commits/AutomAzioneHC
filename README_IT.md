# AutomAzioneHC

[Italiano](README_IT.md) · [English](README.md)

AutomAzioneHC nasce per rendere facile lo scontorno delle immagini e raggiungere un’accuratezza elevata con automazioni configurabili: il riconoscimento del soggetto è seguito da passaggi di selezione e rifinitura, che puoi controllare e correggere manualmente.

Accanto allo scontorno, include strumenti per lavorare sulle immagini come laccio poligonale, bacchetta magica, pennelli e gomma, oltre alla gestione di livelli e frame video e all’animazione. L’IA locale può anche ingrandire immagini; le funzioni generative e di modifica sono opzionali.

**Versione:** 0.1.18 · **Sistema:** Windows 10/11, 64 bit · **Licenza:** GPL-3.0-or-later.

Le modifiche di questa versione sono elencate in [CHANGELOG.md](CHANGELOG.md). La versione inglese è in [CHANGELOG_EN.md](CHANGELOG_EN.md).

## AutomAzioneHC Next — anteprima sperimentale

L'edizione separata Rust/Python si trova in [AutomAzioneHC-Next](AutomAzioneHC-Next/README.md). Scarica il [programma di installazione Next 0.1.0-next.3](https://github.com/xandreaxbelliax-commits/AutomAzioneHC/releases/tag/v0.1.0-next.3) dalla prerelease. Si installa accanto alla versione stabile. La release include il checksum SHA-256.

## Installazione

Scarica l’installer Windows x64 dalla pagina [**Releases**](https://github.com/xandreaxbelliax-commits/AutomAzioneHC/releases). L’installazione consente di scegliere la cartella, creare un collegamento sul Desktop e avviare subito il programma.

Durante l’installazione puoi scegliere una delle 11 lingue; in seguito puoi cambiarla dal menu **Lingua**. La preferenza resta salvata per il tuo utente.

I nuovi progetti usano l’estensione `.aahc`; i progetti `.scontorno` esistenti restano apribili. L’installazione registra il formato per l’utente corrente e non imposta silenziosamente AutomAzioneHC come app predefinita.

## IA e componenti opzionali

I componenti esterni si installano esplicitamente dal menu **Componenti esterni → Gestisci componenti esterni…**. Puoi visualizzare fonte e licenza, installarli o rimuoverli. Modelli e motori non sono inclusi nell’installer e non vengono scaricati all’avvio.

Le IA generative non sono ancora state testate a fondo e potrebbero avere dei problemi. L’app mostra questo avviso anche nelle finestre di generazione e modifica strutturale. I termini dei modelli sono distinti dalla licenza dell’app e possono limitare alcuni usi: consulta [inventario e attribuzioni](THIRD_PARTY_COMPONENTS.md) prima di installarli.

## Guida e comandi rapidi

Apri **Guida → Istruzioni strumenti** o **Guida → Comandi rapidi**. La palette comandi si apre con **Ctrl+Maiusc+P**. I dettagli sono anche in [GUIDA.md](GUIDA.md).

La mappa delle fonti di traduzione e la checklist per aggiungere altre lingue sono in [LOCALIZATION.md](LOCALIZATION.md).

## Sostieni il progetto

Il pulsante viola **☕ Dona** nella barra delle azioni apre una finestra ampia con QR e link PayPal cliccabile. I contributi sono facoltativi e non sbloccano funzioni. Puoi anche donare direttamente qui: [paypal.me/6Sh6in6](https://paypal.me/6Sh6in6). Il messaggio completo è in [SOSTIENI.md](SOSTIENI.md). Per sostenere gli autori di modelli e librerie, usa i collegamenti ufficiali nell’inventario delle terze parti.

## Note sul progetto e documentazione tecnica

Consulta la [descrizione della variante release](VARIANTE.md), la [ricerca sui modelli locali di scontorno](RICERCA.md) oppure la [sintesi inglese del registro prestazioni](PERF_EN.md). Il registro cronologico dettagliato resta in italiano in [PERF.md](PERF.md).

## Avvio per sviluppatori

Per creare un ambiente locale, usa Python 3.12 a 64 bit con Tcl/Tk 8.6 e lancia:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\packaging\prepare-environment.ps1
```

Poi avvia `AutomAzioneHC.cmd`. Le istruzioni per la build Windows e lo stato delle verifiche sono in [INSTALLER-REQUIREMENTS.md](INSTALLER-REQUIREMENTS.md).

## Licenza

Il codice e la documentazione originali di AutomAzioneHC sono distribuiti secondo la **GNU GPL 3.0 o successiva** (`GPL-3.0-or-later`); il testo è in [LICENSE](LICENSE). Dipendenze, modelli e altri contenuti esterni mantengono le proprie condizioni, elencate in [THIRD_PARTY_COMPONENTS.md](THIRD_PARTY_COMPONENTS.md) e [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Le immagini e i progetti creati dagli utenti non diventano GPL per il solo fatto di essere elaborati con il programma.
