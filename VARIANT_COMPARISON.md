# Rilascio AutomAzioneHC 0.1.12

Questa repository è dedicata alla variante AutomAzioneHC. Aggiornamenti e file di progetto di altre applicazioni restano separati.

## Funzioni incluse

- I progetti `.aahc` mantengono le selezioni anche quando superano i bordi della tela; lo strumento **Sposta pixel selezionati** sposta i pixel selezionati senza tagliarli al bordo. Queste funzioni sono state introdotte nella 0.1.11 e sono incluse nella 0.1.12.
- La 0.1.12 aggiunge ai generatori di immagini e alla modifica strutturale l’avviso: «Le IA generative non sono ancora state testate a fondo e potrebbero avere dei problemi».
- Il menu dedicato ai componenti esterni consente di gestire installazione e rimozione di modelli e motori opzionali.

## Verifiche note

- Installer Windows 0.1.12 creato con NSIS 3.13: 313.456.536 byte, SHA-256 `CAA78E692A31AF8C47926BAE388CD1D391D0A72E7E01F97197164B9ADD2EB029`.
- Controllo statico della sintassi dei moduli modificati completato. La suite automatica non è stata eseguita per questa build.
- L’installer 0.1.12 non è stato installato di nuovo su un profilo pulito in questa verifica. Le funzioni generative e l’installazione/inferenza di ogni componente non sono state collaudate end-to-end.
- I modelli AI non sono inclusi nel setup; il programma ne avvisa l’utente e li scarica solo su richiesta.

Per le istruzioni d’uso consultare `GUIDA.md`; per le condizioni e le fonti dei componenti consultare `THIRD_PARTY_COMPONENTS.md`.
