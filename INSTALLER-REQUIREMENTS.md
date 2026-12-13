# Installer Windows e stato delle verifiche

[Italiano](INSTALLER-REQUIREMENTS.md) · [English](INSTALLER-REQUIREMENTS_EN.md)

## Candidata 0.1.18

- File candidato: `AutomAzioneHC-Setup-0.1.18.exe` (build locale; non ancora pubblicata come release).
- Dimensione: 315.943.457 byte. SHA-256: `0FEE62C65E26C08F0B37BD847FBF4DB6CE4CB98F4D8E193598EB91F2F1B8517A`.
- Il sorgente 0.1.18 è stato caricato sul branch GitHub `feature/localizzazione-multilingua`; la release pubblica resta in attesa della prova manuale dell’installer.
- Il pacchetto include l’app e gli avvisi di licenza, ma non include modelli IA o motori opzionali. Questi si scaricano dal programma solo dopo una scelta esplicita.

## Installazione per l’utente

- Sistema previsto: Windows 10 o 11 a 64 bit.
- L’installer propone tutte le 11 lingue. Anche le schermate principali di installazione e disinstallazione sono tradotte in bengalese e urdu; alcuni messaggi NSIS meno comuni e dettagli di errore possono restare in inglese.
- L’installer propone una cartella, permette di sceglierne un’altra e chiede se creare il collegamento sul Desktop e se avviare il programma alla fine.
- Prima dell’installazione mostra la pagina facoltativa per il contributo e la licenza GPL-3.0-or-later.
- Se il runtime Microsoft Visual C++ richiesto non è presente o è obsoleto, Windows può chiedere autorizzazione per installarlo. Il componente condiviso non viene rimosso quando si disinstalla AutomAzioneHC.
- L’associazione dei file `.aahc` è per l’utente corrente; l’installer non cambia silenziosamente l’app predefinita di Windows. I file `.scontorno` restano apribili.
- Progetti e dati personali non sono contenuti nell’installer. La disinstallazione rimuove i file elencati per l’app e preserva i progetti dell’utente.

## Requisiti di build

- Windows x64, CPython 3.12 x64 con Tcl/Tk 8.6.
- Le dipendenze runtime e di build sono fissate nei file `requirements-lock.txt`, `requirements-torch-cpu-lock.txt` e nella configurazione di `packaging/`.
- NSIS 3.13 è richiesto solo per compilare il setup; non serve sul PC dell’utente.
- Preparare l’ambiente con `packaging/prepare-environment.ps1` e avviare la pipeline con `packaging/build-release.ps1`.
- **Promemoria Codex su Windows:** avviare `build-release.ps1` fuori sandbox. Nella sandbox `makensis.exe` può fermarsi con «Rilocazione della DLL del sistema non valida» anche se NSIS è stato verificato; fuori sandbox `makensis /VERSION` parte regolarmente. Non serve riscaricare NSIS.
- La build controlla che non vengano inclusi modelli AI, dati utente o il plug-in FFmpeg LGPL non utilizzato di OpenCV.

## Verifiche e limiti

- Controllo statico della sintassi dei moduli modificati completato.
- Suite automatica completata: 525 test passati. Build PyInstaller e installer NSIS 3.13 completati.
- Il candidato 0.1.18 non è stato installato di nuovo su un profilo Windows pulito durante la preparazione; apertura, aggiornamento e disinstallazione vanno provati dall’utente prima della release pubblica.
- Le funzioni di generazione e modifica strutturale con IA non sono state testate a fondo; il programma mostra un avviso nelle rispettive finestre.
- Il download e l’inferenza end-to-end di ogni componente opzionale non sono stati verificati con questo installer. Prima di usarli, consultare le fonti e le licenze nel file `THIRD_PARTY_COMPONENTS.md`.
