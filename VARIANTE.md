# AutomAzioneHC

[Italiano](VARIANTE.md) · [English](VARIANT_EN.md)

Questa repository contiene la variante distribuibile AutomAzioneHC. Il codice di questa applicazione e i suoi progetti sono gestiti qui separatamente da eventuali altri prodotti dell’autore.

I nuovi progetti vengono salvati in `.aahc`; i file `.scontorno` esistenti restano apribili. Impostazioni, preset, modelli e cache vengono conservati nell’area dati dell’utente (`%LOCALAPPDATA%/AutomAzioneHC` su Windows). Le variabili `AUTOMAZIONEHC_DATA_DIR` e `AUTOMAZIONEHC_MODELS_DIR` consentono di cambiare i percorsi.

Il gestore **Componenti esterni → Gestisci componenti esterni…** installa e rimuove su richiesta i modelli AI, gli strumenti per i video e gli altri componenti opzionali. Modelli e motori non sono inclusi nell’app o nell’installer. Le relative licenze e attribuzioni sono in `THIRD_PARTY_COMPONENTS.md` e `THIRD_PARTY_NOTICES.md`.

Per creare l’ambiente di sviluppo usa `packaging/prepare-environment.ps1`; per compilare il setup Windows, segui `packaging/build-release.ps1`. La build usa Python 3.12 x64 con Tcl/Tk 8.6. Lo stato della release pubblica 0.1.18 e i limiti di verifica sono in `INSTALLER-REQUIREMENTS.md` e `CHANGELOG.md`.
