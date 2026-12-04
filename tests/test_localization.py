import json
import tempfile
import unittest
from pathlib import Path
import ast
import re

import localization
from command_palette import filter_commands, localize_commands
from help_center import HelpCenter, QUICK_SHORTCUTS, TOOL_GUIDE


class LocalizationTests(unittest.TestCase):
    def tearDown(self):
        localization.set_language("it")

    def test_all_eleven_languages_have_ui_catalog_entries(self):
        self.assertEqual(len(localization.LANGUAGES), 11)
        for code, _name in localization.LANGUAGES:
            localization.set_language(code)
            if code == "it":
                self.assertEqual(localization.tr("File"), "File")
            else:
                self.assertNotEqual(localization.tr("Sposta selezione"), "Sposta selezione", code)
                self.assertNotEqual(localization.tr("Lingua"), "Lingua", code)

    def test_release_brand_and_layer_actions_are_localized_safely(self):
        phrases = (
            "☕ Dona", "Copia livelli interi", "Rifletti orizzontale",
            "Rifletti verticale", "Ruota 90° orario", "Ruota 90° antiorario",
            "Unisci selezionati",
        )
        for code, _name in localization.LANGUAGES:
            if code == "it":
                continue
            localization.set_language(code)
            self.assertEqual(localization.tr("AutomAzioneHC"), "AutomAzioneHC", code)
            for phrase in phrases:
                self.assertNotEqual(localization.tr(phrase), phrase, (code, phrase))

    def test_installer_error_and_uninstall_texts_cover_all_languages(self):
        installer_text = (Path(__file__).parents[1] / "packaging" / "installer-localization.nsh").read_text(encoding="utf-8")
        localized = {}
        for key, language in re.findall(r"^LangString\s+(\w+)\s+\$\{(LANG_\w+)\}", installer_text, re.MULTILINE):
            localized.setdefault(key, set()).add(language)
        expected_languages = {
            "LANG_Italian", "LANG_English", "LANG_SimpChinese", "LANG_Hindi",
            "LANG_Spanish", "LANG_Arabic", "LANG_French", "LANG_PortugueseBR",
            "LANG_Indonesian", "LANG_Bengali", "LANG_Urdu",
        }
        for key in (
            "INSTALL_DUPLICATE_WARNING", "INVALID_INSTALL_PATH", "VC_RUNTIME_FAILURE",
            "REGISTRATION_FAILURE", "UNINSTALL_REGISTRATION_FAILURE",
            "UNINSTALL_REGISTRATION_WARNING", "UNINSTALL_SHORTCUT_LABEL",
        ):
            self.assertEqual(localized.get(key), expected_languages, key)

    def test_remaining_visible_ui_phrases_are_localized(self):
        phrases = (
            "Palette colori  ▸", "Calamita ON", "Pausa",
            "Risultato non disponibile", "Nessun riferimento",
            "Spingi sposta i pixel seguendo la direzione del tratto.",
            "Ricostruisci riduce gradualmente le deformazioni sotto il pennello.",
            "Leviga ammorbidisce le variazioni brusche della deformazione.",
            "Ruota oraria torce i pixel intorno al centro del pennello.",
            "Ruota antioraria torce i pixel nel verso opposto.",
            "Sgonfia comprime i pixel verso il centro del pennello.",
            "Gonfia espande i pixel dal centro del pennello.",
            "Finestra · in alto", "Finestra · in basso", "Finestra · a sinistra",
            "Finestra · a destra", "Dock Livelli/Video · sopra", "Dock Livelli/Video · sotto",
            "Dock Livelli/Video · lato sinistro", "Dock Livelli/Video · lato destro",
            "Scheda nel gruppo Video / Livelli", "Scheda nel gruppo strumenti",
            "AGGANCIA · ALTO", "AGGANCIA · BASSO", "AGGANCIA · SINISTRA", "AGGANCIA · DESTRA",
            "DOCK PANNELLI · SOPRA", "DOCK PANNELLI · SOTTO", "DOCK PANNELLI · SINISTRA",
            "DOCK PANNELLI · DESTRA", "AGGIUNGI COME SCHEDA · VIDEO / LIVELLI",
            "AGGIUNGI COME SCHEDA · PANNELLI", "DOCK INTERO · SINISTRA", "DOCK INTERO · DESTRA",
            "INSERISCI · VIDEO / LIVELLI", "INSERISCI · PANNELLI STRUMENTI",
            "Comandi", "Prop.", "Sel.", "Strum.", "Automazioni", "SF", "PP",
            "Installato",
            "Non installato. Apri Immagine → Gestisci componenti IA… per scaricarlo e verificarlo.",
            "Non installato. Questo modello non è ancora nel catalogo installabile della variante release.",
            "Tutti i livelli vengono ingranditi mantenendo trasparenza e posizioni.",
            "Auto usa NVIDIA se disponibile per i modelli PyTorch; Real-ESRGAN usa Vulkan. I modelli pesanti sono lenti sul processore.",
            "Medio", "Leggero", "Pesante",
            "Immagini generiche; dettagli più marcati.", "Disegni e illustrazioni.",
            "Illustrazioni e animazione; rapido, scale native 2×/3×/4×.",
            "Modello dedicato alle illustrazioni, nativo 2×.",
            "Restauro di illustrazioni con compressione e sfocatura.",
            "Addestrato su immagini generate con IA; ricostruisce texture.",
            "Più nitidezza e dettaglio ricostruito: consigliato per strutture e materiali.",
            "Restauro percettivo di fotografie, edifici e texture; può modificare dettagli.",
            "Real-ESRGAN — generale", "Real-ESRGAN — anime", "Real-ESRGAN — anime veloce",
            "SPAN HFA2k — illustrazioni", "RealPLKSR HFA2k — illustrazioni",
            "LexicaDAT2 — immagini IA", "Real-HAT Sharper — dettagli e strutture",
            "ATD RealWebPhoto — strutture e texture",
        )
        for code, _name in localization.LANGUAGES:
            if code == "it":
                continue
            catalog = localization._CORE.get(code, {})
            missing = [phrase for phrase in phrases if phrase not in catalog]
            self.assertFalse(missing, f"{code} is missing UI translations: {missing}")
        expected_windows = {
            "en": "WINDOW · TOOLBOX", "es": "VENTANA · TOOLBOX", "fr": "FENÊTRE · TOOLBOX",
            "pt-BR": "JANELA · TOOLBOX", "id": "JENDELA · TOOLBOX", "zh-CN": "窗口 · TOOLBOX",
            "hi": "विंडो · TOOLBOX", "ar": "نافذة · TOOLBOX", "bn": "উইন্ডো · TOOLBOX",
            "ur": "ونڈو · TOOLBOX",
        }
        for code, expected in expected_windows.items():
            localization.set_language(code)
            self.assertEqual(localization.tr("FINESTRA · TOOLBOX"), expected, code)

    def test_unknown_text_falls_back_without_changing_user_content(self):
        localization.set_language("es")
        self.assertEqual(localization.tr("Un nome di livello scelto dall’utente"),
                         "Un nome di livello scelto dall’utente")

    def test_history_file_dialog_and_folder_labels_are_translated(self):
        phrases = (
            "Documento aperto", "Modifica selezione", "Ritaglio / ridimensionamento",
            "Elimina / unisci livelli", "Modifica livello / pixel", "Modifica fotogrammi",
            "Cambia livello attivo", "Livello", "Controllo", "In attesa", "ERRORE",
            "Tutti i file", "Immagini e progetti", "Immagini", "Tutti",
            "Nessun aggancio",
        )
        for code, _name in localization.LANGUAGES:
            if code == "it":
                continue
            localization.set_language(code)
            for phrase in phrases:
                self.assertNotEqual(localization.tr(phrase), phrase, (code, phrase))
        localization.set_language("en")
        filters = localization._translated_filetypes((
            ("Tutti i file", "*.*"),
            ("Immagini e progetti", ("*.png", "*.aahc")),
        ))
        self.assertEqual(filters, (("All files", "*.*"),
                                   ("Images and projects", ("*.png", "*.aahc"))))

    def test_canvas_overlay_text_localizes_labels_and_keeps_symbols(self):
        try:
            import tkinter as tk
            root = tk.Tk()
        except Exception as error:
            self.skipTest(f"Tk is unavailable: {error}")
        root.withdraw()
        try:
            localization.install_tk("en")
            canvas = tk.Canvas(root)
            item = canvas.create_text(0, 0, text="Nessun aggancio")
            symbol = canvas.create_text(0, 0, text="⇄")
            self.assertEqual(len(localization._canvas_labels.get(canvas, {})), 1)
            self.assertEqual(canvas.itemcget(item, "text"), "No snap")
            abbreviation = canvas.create_text(0, 0, text="PP")
            self.assertEqual(canvas.itemcget(abbreviation, "text"), "FG")
            localization.set_language("fr", root)
            self.assertEqual(canvas.itemcget(item, "text"), "Aucun repère")
            self.assertEqual(canvas.itemcget(abbreviation, "text"), "AV")
            self.assertEqual(canvas.itemcget(symbol, "text"), "⇄")
        finally:
            root.destroy()

    def test_language_preference_is_persisted_and_validated(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "config" / "language.json"
            localization.save_language(path, "pt-BR")
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"language": "pt-BR"})
            self.assertEqual(localization.read_language(path), "pt-BR")
            localization.save_language(path, "not-a-language")
            self.assertEqual(localization.read_language(path), "it")

    def test_arabic_and_urdu_use_rtl_text_alignment(self):
        self.assertTrue(localization.is_rtl("ar"))
        self.assertTrue(localization.is_rtl("ur"))
        self.assertFalse(localization.is_rtl("en"))

    def test_lasso_tool_name_is_not_translated_as_lace(self):
        literal_translations = {
            "en": ("lace",), "es": ("cordón",), "fr": ("dentelle", "lace"),
            "pt-BR": ("renda",), "id": ("renda",),
            "zh-CN": ("蕾丝", "花边", "挂绳"), "hi": ("फीता",),
            "ar": ("الدانتيل", "رباط"), "bn": ("লেইস", "ফিতা"),
            "ur": ("لیس", "رباط"),
        }
        for code, bad_terms in literal_translations.items():
            localization.set_language(code)
            translated = localization.tr("Laccio: restano {0} punti.").format(3)
            self.assertTrue(translated, code)
            for bad_term in bad_terms:
                # Urdu “لیسو” starts with the letters in “لیس”; check the
                # standalone bad word, not a substring of the corrected term.
                bad_token = f"{bad_term}:" if code == "ur" else bad_term
                self.assertNotIn(bad_token, translated, (code, translated))

    def test_static_ui_phrases_are_present_in_every_catalog(self):
        root = Path(__file__).parents[1]
        phrases = set()
        for path in root.glob("*.py"):
            if path.name.startswith("translate_") or path.name in {"localization.py", "localization_catalog.py"}:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Assign) and node.value.__class__ is ast.Dict:
                    targets = {target.id for target in node.targets if isinstance(target, ast.Name)}
                    if targets.intersection({"commandbar_short_labels"}):
                        phrases.update(value.value.strip() for value in node.value.values
                                       if isinstance(value, ast.Constant) and isinstance(value.value, str)
                                       and value.value.strip())
                if (isinstance(node, ast.For) and isinstance(node.target, ast.Tuple)
                        and any(isinstance(target, ast.Name) and target.id == "commands"
                                for target in node.target.elts)
                        and isinstance(node.iter, ast.List)):
                    phrases.update(value.value.strip() for value in ast.walk(node.iter)
                                   if isinstance(value, ast.Constant) and isinstance(value.value, str)
                                   and value.value.strip())
                if isinstance(node, ast.Assign) and path.name == "help_center.py":
                    targets = {target.id for target in node.targets if isinstance(target, ast.Name)}
                    if targets.intersection({"TOOL_GUIDE", "QUICK_SHORTCUTS"}):
                        phrases.update(value.value.strip() for value in ast.walk(node.value)
                                       if isinstance(value, ast.Constant) and isinstance(value.value, str)
                                       and value.value.strip())
                if not isinstance(node, ast.Call):
                    continue
                if (isinstance(node.func, ast.Attribute) and node.func.attr == "button"
                        and len(node.args) >= 2 and isinstance(node.args[1], ast.Constant)
                        and isinstance(node.args[1].value, str) and node.args[1].value.strip()):
                    phrases.add(node.args[1].value.strip())
                if isinstance(node.func, ast.Attribute) and node.func.attr == "Combobox":
                    for keyword in node.keywords:
                        if keyword.arg == "values" and isinstance(keyword.value, (ast.List, ast.Tuple)):
                            phrases.update(
                                value.value.strip() for value in keyword.value.elts
                                if isinstance(value, ast.Constant) and isinstance(value.value, str)
                                and value.value.strip() and not value.value.strip().isdecimal()
                            )
                if (isinstance(node.func, ast.Attribute) and node.func.attr == "tr" and node.args
                        and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
                    phrase = node.args[0].value.strip()
                    if phrase:
                        phrases.add(phrase)
                if isinstance(node.func, ast.Attribute) and node.func.attr == "title" and node.args:
                    if isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                        if node.args[0].value.strip():
                            phrases.add(node.args[0].value.strip())
                if isinstance(node.func, ast.Attribute) and node.func.attr in {
                    "showinfo", "showwarning", "showerror", "askyesno", "askokcancel",
                    "askopenfilename", "askopenfilenames", "asksaveasfilename", "askdirectory",
                    "askstring", "askinteger", "askfloat",
                }:
                    phrases.update(arg.value.strip() for arg in node.args[:2]
                                   if isinstance(arg, ast.Constant) and isinstance(arg.value, str)
                                   and arg.value.strip())
                if (isinstance(node.func, ast.Attribute) and node.func.attr == "set" and node.args
                        and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)
                        and node.args[0].value.strip()):
                    phrases.add(node.args[0].value.strip())
                for keyword in node.keywords:
                    if keyword.arg in {"text", "label", "title", "prompt", "message"}:
                        value = keyword.value
                        if isinstance(value, ast.Constant) and isinstance(value.value, str):
                            if value.value.strip():
                                phrases.add(value.value.strip())
        for code, _name in localization.LANGUAGES:
            if code == "it":
                continue
            catalog = localization._CORE.get(code, {})
            missing = sorted(phrase for phrase in phrases if phrase not in catalog)
            self.assertFalse(missing, f"{code} is missing {len(missing)} UI phrases: {missing[:100]}")

    def test_dynamic_ui_phrases_keep_values_in_all_languages(self):
        templates = set(localization._DYNAMIC_CATALOG["en"])
        self.assertGreater(len(templates), 50)
        for code, _name in localization.LANGUAGES:
            if code == "it":
                continue
            localization.set_language(code)
            self.assertEqual(set(localization._DYNAMIC_CATALOG.get(code, {})), templates, code)
            translated = localization.tr("Errore rendering: EXAMPLE")
            self.assertIn("EXAMPLE", translated, code)
            self.assertNotIn("Errore rendering", translated, code)
            for template in localization._DYNAMIC_CATALOG.get(code, {}):
                self.assertTrue(localization._DYNAMIC_CATALOG[code][template], (code, template))

    def test_help_content_and_shortcuts_follow_selected_language(self):
        guide = HelpCenter.__new__(HelpCenter)
        guide.tool_records = [{
            "source_category": "Strumenti", "source_label": "Pennello",
            "source_summary": TOOL_GUIDE["Pennello"][0],
            "source_usage": TOOL_GUIDE["Pennello"][1],
            "source_options": TOOL_GUIDE["Pennello"][2],
            "source_requirements": TOOL_GUIDE["Pennello"][3],
        }]
        guide.shortcut_sources = QUICK_SHORTCUTS
        guide.shortcut_records = []
        localization.set_language("fr")
        guide._localize_tool_records()
        guide._localize_shortcut_records()
        self.assertEqual(guide.tool_records[0]["label"], "Pinceau")
        self.assertEqual(guide.tool_records[0]["category"], "Outils")
        self.assertIn("Pinceau", guide.tool_records[0]["keywords"])
        open_file = next(item for item in guide.shortcut_records if item["shortcut"] == "Ctrl+O")
        self.assertIn("Ouvrir", open_file["label"])
        self.assertIn("Fichier", open_file["menu_path"])

    def test_command_palette_translates_display_but_keeps_italian_search(self):
        localization.set_language("en")
        action = lambda: None
        command = {
            "category": "Guida", "label": "Comandi rapidi…",
            "menu_path": "Guida → Comandi rapidi…", "keywords": "scorciatoie tastiera",
            "action": action,
        }
        translated = localize_commands([command])[0]
        self.assertEqual(translated["category"], "Help")
        self.assertEqual(translated["label"], "Shortcuts…")
        self.assertIs(translated["action"], action)
        self.assertEqual(len(filter_commands([translated], "scorciatoie")), 1)
        self.assertEqual(len(filter_commands([translated], "Shortcuts")), 1)

    def test_tk_buttons_variables_menus_and_language_switch(self):
        try:
            import tkinter as tk
            from tkinter import ttk
            root = tk.Tk()
        except Exception as error:
            self.skipTest(f"Tk is unavailable: {error}")
        root.withdraw()
        try:
            localization.install_tk("en")
            label = ttk.Label(root, text="Proprietà")
            button = ttk.Button(root, text="Annulla")
            donate = ttk.Button(root, text="☕ Dona")
            brand = ttk.Label(root, text="AutomAzioneHC")
            check = ttk.Checkbutton(root, text="Attiva tutti")
            source = tk.StringVar(master=root, value="Lingua")
            variable_label = ttk.Label(root, textvariable=source)
            display_mode = tk.StringVar(master=root, value="Fondo scuro")
            mode_combo = ttk.Combobox(
                root, textvariable=display_mode,
                values=("Trasparenza", "Fondo scuro", "Bianco"), state="readonly",
            )
            model_name = tk.StringVar(master=root, value="Real-ESRGAN — generale")
            model_combo = ttk.Combobox(
                root, textvariable=model_name, values=("Real-ESRGAN — generale",), state="readonly",
            )
            entry = ttk.Entry(root)
            bar = tk.Menu(root)
            edit = tk.Menu(bar, tearoff=False)
            bar.add_cascade(label="Modifica", menu=edit)
            edit.add_command(label="Annulla")
            edit.add_command(label="Copia livelli interi")
            label.pack(); button.pack(); donate.pack(); brand.pack(); check.pack(); variable_label.pack(); mode_combo.pack(); model_combo.pack(); entry.pack()
            root.update_idletasks()
            self.assertEqual(label.cget("text"), "Properties")
            self.assertEqual(button.cget("text"), "Cancel")
            self.assertEqual(donate.cget("text"), "☕ Donate")
            self.assertEqual(brand.cget("text"), "AutomAzioneHC")
            self.assertEqual(check.cget("text"), "Enable All")
            self.assertEqual(variable_label.cget("text"), "Language")
            self.assertEqual(tuple(mode_combo.cget("values")), ("Transparency", "Dark background", "White"))
            self.assertEqual(tuple(model_combo.cget("values")), ("Real-ESRGAN — general",))
            self.assertEqual(model_combo.get(), "Real-ESRGAN — generale")
            self.assertEqual(mode_combo.get(), "Fondo scuro")
            mode_combo.set("White")
            self.assertEqual(display_mode.get(), "Bianco")
            for code, _name in localization.LANGUAGES:
                localization.set_language(code, root)
                self.assertEqual(edit.entrycget(1, "label"), localization.tr("Copia livelli interi"), code)
                expected_values = tuple(localization.tr(value) for value in ("Trasparenza", "Fondo scuro", "Bianco"))
                self.assertEqual(tuple(mode_combo.cget("values")), expected_values, code)
                self.assertEqual(tuple(model_combo.cget("values")), (localization.tr("Real-ESRGAN — generale"),), code)
                mode_combo.set(expected_values[2])
                self.assertEqual(display_mode.get(), "Bianco", code)
                display_mode.set("Fondo scuro")
                self.assertEqual(mode_combo.get(), "Fondo scuro", code)
            localization.set_language("en", root)
            mode_combo.set("White")
            self.assertEqual(edit.entrycget(0, "label"), "Undo")
            self.assertEqual(edit.entrycget(1, "label"), "Copy Full Layers")
            localization.set_language("es", root)
            self.assertEqual(label.cget("text"), "Propiedades")
            self.assertEqual(button.cget("text"), "Cancelar")
            self.assertEqual(donate.cget("text"), "☕ Donar")
            self.assertEqual(brand.cget("text"), "AutomAzioneHC")
            self.assertEqual(check.cget("text"), "Activar todo")
            self.assertEqual(variable_label.cget("text"), "Idioma")
            self.assertEqual(tuple(mode_combo.cget("values")), ("Transparencia", "Fondo oscuro", "Blanco"))
            self.assertEqual(mode_combo.get(), "Bianco")
            self.assertEqual(edit.entrycget(0, "label"), "Deshacer")
            custom_name = tk.StringVar(master=root, value="Layer copy A")
            custom_combo = ttk.Combobox(
                root, textvariable=custom_name,
                values=("Layer copy A", "Layer copy B"), state="readonly",
            )
            self.assertEqual(tuple(custom_combo.cget("values")), ("Layer copy A", "Layer copy B"))
            custom_combo.set("Layer copy B")
            self.assertEqual(custom_name.get(), "Layer copy B")
            localization.set_language("ar", root)
            self.assertEqual(str(label.cget("anchor")), "e")
            self.assertEqual(entry.cget("justify"), "right")
            localization.set_language("it", root)
            self.assertEqual(button.cget("text"), "Annulla")
            self.assertEqual(tuple(mode_combo.cget("values")), ("Trasparenza", "Fondo scuro", "Bianco"))
            self.assertEqual(entry.cget("justify"), "left")
        finally:
            root.destroy()

    def test_existing_toplevel_titles_follow_language_changes(self):
        try:
            import tkinter as tk
            root = tk.Tk()
        except Exception as error:
            self.skipTest(f"Tk is unavailable: {error}")
        root.withdraw()
        try:
            localization.install_tk("en")
            dialog = tk.Toplevel(root)
            dialog.title("Bilanciamento colore")
            self.assertEqual(dialog.title(), "Color balance")
            label = tk.Label(dialog, text="")
            source = "Tutti i livelli vengono ingranditi mantenendo trasparenza e posizioni."
            refresh = lambda target: target.configure(text=localization.tr(source))
            localization.register_localized_refresher(label, refresh)
            refresh(label)
            self.assertEqual(label.cget("text"), localization._CORE["en"][source])
            localization.set_language("fr", root)
            self.assertEqual(dialog.title(), "Balance des couleurs")
            self.assertEqual(label.cget("text"), localization._CORE["fr"][source])
            localization.set_language("en", root)
            self.assertEqual(dialog.title(), "Color balance")
            self.assertEqual(label.cget("text"), localization._CORE["en"][source])
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
