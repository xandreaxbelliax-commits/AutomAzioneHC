# AutomAzioneHC 0.1.17 candidata

[Italiano](VARIANT_COMPARISON.md) · [English](VARIANT_COMPARISON_EN.md)

Questa repository è dedicata alla variante AutomAzioneHC. Aggiornamenti e file di progetto di altre applicazioni restano separati.

## Funzioni incluse

- Aggiunta l’interfaccia in 11 lingue, con selezione in installazione e dal menu **Lingua**, preferenza per utente, guida e comandi rapidi tradotti; arabo e urdu usano allineamento RTL per i testi.
- README, guida, installazione, changelog, inventario componenti e supporto al progetto ora hanno una versione italiana e una inglese.

- I progetti `.aahc` mantengono le selezioni anche quando superano i bordi della tela; lo strumento **Sposta pixel selezionati** sposta i pixel selezionati senza tagliarli al bordo. Queste funzioni sono state introdotte nella 0.1.11 e sono incluse nella 0.1.12.
- La 0.1.12 aggiunge ai generatori di immagini e alla modifica strutturale l’avviso: «Le IA generative non sono ancora state testate a fondo e potrebbero avere dei problemi».
- La 0.1.13 mette un pulsante viola **☕ Dona** nella barra delle azioni; apre un riquadro ampio con QR PayPal, link cliccabile e pulsante per aprire il pagamento.
- Il menu dedicato ai componenti esterni consente di gestire installazione e rimozione di modelli e motori opzionali.

## Verifiche note

- Installer Windows candidato 0.1.17 compilato con NSIS 3.13; la suite automatica ha superato 369 test.
- La candidata non è stata installata su un profilo Windows pulito in questa verifica. Le funzioni generative e l’installazione/inferenza di ogni componente non sono state collaudate end-to-end; resta da provarla prima della pubblicazione.
- La candidata 0.1.17 resta non pubblicata finché non termina la prova manuale.
- I modelli AI non sono inclusi nel setup; il programma ne avvisa l’utente e li scarica solo su richiesta.

Per le istruzioni d’uso consultare `GUIDA.md`; per le condizioni e le fonti dei componenti consultare `THIRD_PARTY_COMPONENTS.md`.
