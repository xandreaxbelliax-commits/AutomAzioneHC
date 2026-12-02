# AutomAzioneHC

Editor locale per scontorno, livelli, laccio magnetico, elaborazione di immagini e video e ingrandimento IA. L’icona cyberpunk e il marchio AutomAzioneHC sono inclusi in `assets/`.

> **Stato:** questa cartella è una variante isolata in preparazione alla distribuzione. Al momento non è un pacchetto pronto per utenti: mancano un ambiente autonomo, un lock completo, l’installazione guidata delle dipendenze e l’installer riproducibile.

I nuovi progetti si salvano con estensione `.aahc`. I vecchi progetti `.scontorno` restano apribili; il contenuto e la compatibilità non cambiano.

## Generatore immagini opzionale

Apri **Immagine → Generatore locale (opzionale)…** per generare da testo o trasformare
una foto. L'editor continua a funzionare senza motore e senza modelli: nessun file
viene scaricato automaticamente e nessuna dipendenza viene aggiunta all'avvio.
Le istruzioni sono nella sezione «Generatore locale opzionale» di `GUIDA.md`.

I modelli di scontorno InSPyReNet e BiRefNet, insieme a tre pesi verificati per
l’ingrandimento, si installano su richiesta da **Immagine → Gestisci componenti IA…**.
Il gestore mostra fonte, licenza e attribuzione, verifica gli hash e non scarica
file all'apertura dell'app.

La variante viene mantenuta separata dalle cartelle di lavoro ScontornoStudio. Vedi [confronto delle versioni](VARIANT_COMPARISON.md) e [inventario terze parti](THIRD_PARTY_COMPONENTS.md).

## Avvio locale provvisorio (sviluppatori)

Le istruzioni seguenti servono solo per l’avvio di sviluppo; non sostituiscono l’installer previsto dal progetto.

1. Installa Python 3.12 a 64 bit con Tcl/Tk.
2. Apri un terminale in questa cartella ed esegui:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

3. Apri `AutomAzioneHC.cmd` (oppure il launcher compatibile `Avvia.cmd`).

Per mostrare in Esplora file l'anteprima composita e il logo sui progetti `.aahc`,
esegui `shell_preview/Install-AAHC-Preview.ps1` da PowerShell a 64 bit. Richiede il
provider ArcThumb già registrato per le anteprime `.scontorno`; la registrazione è
per il solo utente e non imposta l'app predefinita. Per rimuoverla, usa
`shell_preview/Uninstall-AAHC-Preview.ps1`. La checklist per il futuro installer è
in [INSTALLER-REQUIREMENTS.md](INSTALLER-REQUIREMENTS.md).

I modelli IA e gli strumenti aggiuntivi non sono inclusi. I percorsi di alcuni modelli puntano ancora a cartelle esterne: la procedura autonoma di installazione è un lavoro aperto. Consulta [GUIDA.md](GUIDA.md) per le funzioni documentate, [RICERCA.md](RICERCA.md) per l’analisi dei modelli, [THIRD_PARTY_COMPONENTS.md](THIRD_PARTY_COMPONENTS.md) per l’audit e [INSTALLER-REQUIREMENTS.md](INSTALLER-REQUIREMENTS.md) per la configurazione Windows.

Il codice originale usa la licenza MIT in [LICENSE](LICENSE). Le dipendenze e i modelli mantengono le rispettive licenze.
