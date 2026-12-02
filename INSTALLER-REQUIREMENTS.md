# Checklist installer AutomAzioneHC

Questa lista raccoglie i passaggi che non si ottengono copiando soltanto i file. Va
aggiornata insieme alle modifiche d'installazione e verificata prima di creare il
pacchetto finale.

## Stato nel checkout attuale

- [x] Entrambi i formati includono una miniatura composita PNG nel progetto.
- [x] L'helper di aggiornamento cache accetta `.aahc` e `.scontorno`.
- [x] Script per utente `.aahc` con backup/ripristino, icona AutomAzioneHC e senza
  modifiche all'app predefinita.
- [x] Registrazione `.aahc` eseguita sul profilo Windows corrente; richiesta Shell
  reale sull'helper completata con exit code 0.
- [x] Verificare in Esplora file del profilo corrente la miniatura composita
  completa e il badge AutomAzioneHC nell'angolo del file `.aahc`.

## Configurazioni del PC da automatizzare

Queste sono le operazioni che oggi richiedono interventi sul profilo Windows e
che l'installer dovrà gestire. La configurazione corrente è per utente: non
richiede privilegi amministrativi e non deve cambiare l'app predefinita senza
una scelta esplicita.

- [ ] Installare i file in una cartella stabile e registrare percorsi assoluti
  dell'installazione; nessuna chiave del Registro o comando di apertura deve
  puntare al checkout di sviluppo o a `%TEMP%`.
- [ ] Preparare il provider miniature nativo ArcThumb per Windows a 64 bit:
  controllare architettura e SHA-256, registrare il CLSID e `InprocServer32` in
  HKCU con `ThreadingModel=Apartment`, quindi collegare l'handler miniature
  `{e357fccd-a995-4576-b01f-234630154e96}` alle estensioni supportate.
- [ ] Automatizzare questa registrazione senza dipendere dall'installer legacy
  `Install-Preview.ps1`: oggi quel file richiede `Scontorno Studio.exe` e registra
  `.scontorno`. La versione AutomAzioneHC deve poter installare il provider da
  sola, associare `.aahc` e mantenere `.scontorno` solo come compatibilità.
- [ ] Registrare il badge del tipo `.aahc` usando `assets/automazionehc.ico` e
  notificare Explorer dopo l'installazione e dopo ogni salvataggio atomico,
  aggiornando le miniature cache alle taglie 96, 256 e 1024.
- [ ] Registrare il ProgID/`OpenWithProgids` e il launcher stabile per aprire
  `.aahc`; preservare spazi e caratteri accentati nel percorso del progetto.
  Proporre l'app predefinita solo tramite una scelta esplicita di Windows/utente.
- [ ] Creare backup del Registro per utente in `%LOCALAPPDATA%` durante
  l'installazione. Il disinstaller deve ripristinare solo i valori ancora uguali
  a quelli installati e lasciare intatti valori modificati da altre app.
- [ ] Includere licenze e avvisi del provider nativo. `registry-backup.json` è
  una fotografia del PC di sviluppo: non va distribuito né usato come backup
  iniziale sui PC degli utenti; il backup deve essere creato per ciascun profilo.
- [ ] L'installer non deve richiedere PowerShell a 64 bit o .NET Framework 4 al
  momento dell'uso: le registrazioni vanno integrate nell'installer e gli helper
  compilati vanno distribuiti già pronti. PowerShell/.NET Framework 4 restano
  requisiti della procedura di build, non del PC dell'utente.

Ordine previsto: copiare i file nella cartella definitiva → verificare helper,
DLL e icona → registrare provider e formati HKCU → notificare Explorer → provare
apertura/miniatura → salvare e riaprire un `.aahc` → disinstallare e verificare
il ripristino. Una collisione di registro o un hash inatteso deve fermare la
registrazione senza sovrascrivere la configurazione già presente.

## Miniature e logo di Esplora file

- [ ] Distribuire `shell_preview/native/arcthumb.dll` con le licenze MIT e Apache-2.0
  e verificare l'hash previsto prima della registrazione COM.
- [ ] Distribuire `shell_preview/Refresh-Thumbnail.exe` e registrare il provider
  ArcThumb in HKCU a 64 bit, con `ThreadingModel=Apartment`.
- [ ] Registrare l'handler miniature `{e357fccd-a995-4576-b01f-234630154e96}` per
  `.aahc` sia in `HKCU\Software\Classes\.aahc\ShellEx` sia in
  `HKCU\Software\Classes\SystemFileAssociations\.aahc\ShellEx`.
- [ ] Associare `SystemFileAssociations\.aahc\TypeOverlay` a
  `assets/automazionehc.ico`; verificare in Esplora file sia la miniatura composita
  sia il badge del logo. Non impostare `UserChoice` o l'app predefinita senza
  consenso esplicito dell'utente.
- [ ] Dopo un salvataggio atomico `.aahc`, inviare le notifiche Shell, ricostruire le
  taglie cache 96/256/1024 e aggiornare Esplora file. L'helper deve accettare anche
  `.scontorno` per mantenere il flusso legacy.
- [ ] Fare in modo che l'installazione sia idempotente, acquisisca prima i valori
  preesistenti e non sovrascriva registrazioni incompatibili.
- [ ] In disinstallazione ripristinare soltanto i valori HKCU ancora uguali a quelli
  scritti dall'installer; non rimuovere handler o provider condivisi se usati dal
  formato `.scontorno`.
- [ ] Provare da un account Windows pulito: installazione, salvataggio `.aahc`,
  miniatura, badge nuovo, modifica/sostituzione del file, aggiornamento cache e
  disinstallazione. Confermare che `.scontorno` continua ad aprirsi e mostrare le
  proprie miniature.

## Apertura dei progetti da Esplora file

- [ ] Installare un launcher eseguibile stabile e registrare un ProgID AutomAzioneHC
  con `OpenWithProgids` per `.aahc`; passare il percorso del progetto come argomento
  senza perdere spazi o caratteri accentati.
- [ ] Rendere `.scontorno` selezionabile in **Apri con** per la compatibilità; non
  cambiare `UserChoice` né l'app predefinita in modo silenzioso. Se l'installer
  propone di impostare AutomAzioneHC come predefinito, lasciare all'utente la scelta.
- [ ] Associare l'icona del tipo file e il launcher a `assets/automazionehc.ico`,
  senza dipendere dai percorsi della cartella di sviluppo.
- [ ] Mantenere l'apertura in istanza singola: il launcher inoltra i percorsi alla
  finestra già avviata, che li apre in nuove schede. Il coordinamento usa lock e
  coda per utente in `%LOCALAPPDATA%\AutomAzioneHC`; non richiede altre chiavi
  di registro oltre alle associazioni `.aahc` e `.scontorno` già elencate.

## Perimetro del pacchetto

- [ ] Lavorare e creare il pacchetto da outputs/AutomAzioneHC-Release.
  La sorgente più recente trovata per il confronto è outputs/ScontornoStudio-Photoshop;
  la copia storica outputs/ScontornoStudio resta intatta. Non copiare runtime,
  modelli, cache o impostazioni personali nel pacchetto.
- [ ] Prima di ogni sincronizzazione, rivedere VARIANT_COMPARISON.md e
  trasferire solo le modifiche approvate alla variante di rilascio.
- [ ] Includere l'icona `assets/automazionehc.ico`, i moduli Python, launcher,
  dipendenze/runtime richiesti e gli strumenti shell elencati sopra.
- [ ] Mantenere l'apertura di `.scontorno` come formato compatibile e testare
  `.aahc` come formato predefinito.
- [ ] Conservare configurazioni, cache e backup di registrazione per utente; la
  rimozione deve poter ripristinare l'associazione precedente senza cancellare
  documenti o preferenze dell'utente.
