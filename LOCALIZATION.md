# Manutenzione delle traduzioni / Localization maintenance

## Italiano

AutomAzioneHC usa l’italiano come testo sorgente e supporta italiano, inglese, cinese semplificato, hindi, spagnolo, arabo, francese, bengalese, portoghese brasiliano, indonesiano e urdu.

### Dove modificare i testi

- `localization.py`: traduzioni curate per l’interfaccia, override della release, etichette dinamiche, nomi colore, componenti esterni e utilità Tk che aggiornano menu, schede, finestre e dialoghi al cambio lingua.
- `localization_catalog.py`: catalogo generato e incluso nella release. Non correggere una traduzione solo in questo file: aggiungere o aggiornare la corrispondente voce mantenuta in `localization.py` o nella fonte specifica descritta sotto.
- `external_components.py`: nomi e descrizioni sorgente dei componenti scaricabili. Le note d’uso tradotte sono associate agli ID dei componenti in `localization.py`.
- `app.py`, `advanced_editing.py`, `generation_history_ui.py` e gli altri moduli UI: testo italiano sorgente. Per stringhe composte con valori variabili usare un template con `{0}`, `{1}` in `localization.py`, poi passare l’intera stringa a `localization.tr()`.
- `packaging/installer-localization.nsh`: testi dell’installer NSIS, separati dal catalogo dell’app.
- `LOCALIZATION.md`: questa mappa e checklist da tenere aggiornata quando cambiano le fonti.

### Checklist per ogni nuova interfaccia

1. Cercare anche f-string, messaggi composti, tooltip, menu contestuali, `Treeview`, titoli di finestre e tab flottanti: i test basati solo sulle etichette statiche non li trovano tutti.
2. Registrare template dinamici senza tradurre dati variabili come nomi di file, livelli o modelli. Il brand `AutomAzioneHC`, gli URL e i nomi propri dei modelli devono rimanere invariati.
3. Verificare che un cambio lingua aggiorni anche i widget già aperti e che una nuova finestra parta nella lingua attiva.
4. Verificare il menu Tk effettivo, non solo il valore restituito dal catalogo; controllare titoli completi delle schede, tooltip e comandi in entrambe le barre principali.
5. Lasciare invariati i modificatori e i tasti standard nelle scorciatoie: `Ctrl+C`, `Ctrl+V`, `Ctrl+Z` e combinazioni equivalenti non vanno tradotti nei testi UI. Verificare la leggibilità delle etichette nelle scritture non latine. La configurabilità dei keybindings è un’estensione separata, fuori da questa release.
6. Eseguire `python -m unittest tests.test_localization -v` e i test mirati della finestra interessata. La suite deve coprire tutte le 11 lingue; eventuali test Tk che richiedono un display vanno eseguiti in un ambiente grafico.

## English

AutomAzioneHC uses Italian as its source language and supports Italian, English, Simplified Chinese, Hindi, Spanish, Arabic, French, Bengali, Brazilian Portuguese, Indonesian, and Urdu.

### Where translations live

- `localization.py`: maintained UI translations, release overrides, dynamic labels, color names, external-component text, and Tk helpers that refresh menus, tabs, windows, and dialogs when the language changes.
- `localization_catalog.py`: generated catalog shipped with the release. Do not fix a translation only in this file; update the maintained entry in `localization.py` or the source module listed below.
- `external_components.py`: source names and descriptions for downloadable components. Localized use notes are keyed by component ID in `localization.py`.
- `app.py`, `advanced_editing.py`, `generation_history_ui.py`, and other UI modules: Italian source text. For strings with variable values, add a `{0}`/`{1}` template to `localization.py` and pass the complete string to `localization.tr()`.
- `packaging/installer-localization.nsh`: NSIS installer text, separate from the app catalog.
- `LOCALIZATION.md`: this map and checklist; update it when translation sources change.

### Checklist for each UI change

1. Check f-strings, composed messages, tooltips, context menus, `Treeview` rows, window titles, and detached tabs; tests that inspect only static labels will miss some of these.
2. Register dynamic templates without translating variable data such as filenames, layer names, or model names. Keep the `AutomAzioneHC` brand, URLs, and proper model names unchanged.
3. Verify that changing the language refreshes already-open widgets and that new windows use the current language.
4. Inspect the actual Tk menu, not only catalog return values; check full tab titles, tooltips, and both main toolbar layouts.
5. Keep standard shortcut modifiers and keys unchanged: `Ctrl+C`, `Ctrl+V`, `Ctrl+Z`, and equivalent combinations must not be translated in UI text. Check readability in non-Latin scripts. Configurable keybindings are a separate feature, outside this release.
6. Run `python -m unittest tests.test_localization -v` plus focused tests for the changed window. The suite should cover all 11 languages; Tk tests requiring a display must run in a graphical environment.
