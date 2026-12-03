# Rilascio AutomAzioneHC 0.1.13

Questa repository è dedicata alla variante AutomAzioneHC. Aggiornamenti e file di progetto di altre applicazioni restano separati.

## Funzioni incluse

- I progetti `.aahc` mantengono le selezioni anche quando superano i bordi della tela; lo strumento **Sposta pixel selezionati** sposta i pixel selezionati senza tagliarli al bordo. Queste funzioni sono state introdotte nella 0.1.11 e sono incluse nella 0.1.12.
- La 0.1.12 aggiunge ai generatori di immagini e alla modifica strutturale l’avviso: «Le IA generative non sono ancora state testate a fondo e potrebbero avere dei problemi».
- La 0.1.13 mette un pulsante viola **☕ Dona** nella barra delle azioni; apre un riquadro ampio con QR PayPal, link cliccabile e pulsante per aprire il pagamento.
- Il menu dedicato ai componenti esterni consente di gestire installazione e rimozione di modelli e motori opzionali.

## Verifiche note

- Installer Windows 0.1.13 completato con NSIS 3.13; il pulsante Dona è incluso nella barra delle azioni.
- La suite automatica non è stata eseguita per questa build.
- L’installer 0.1.13 non è stato installato di nuovo su un profilo pulito in questa verifica. Le funzioni generative e l’installazione/inferenza di ogni componente non sono state collaudate end-to-end.
- I modelli AI non sono inclusi nel setup; il programma ne avvisa l’utente e li scarica solo su richiesta.

Per le istruzioni d’uso consultare `GUIDA.md`; per le condizioni e le fonti dei componenti consultare `THIRD_PARTY_COMPONENTS.md`.
