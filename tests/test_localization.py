import json
import tempfile
import unittest
from pathlib import Path
import ast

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

    def test_canvas_overlay_text_tracks_language_without_translating_symbols(self):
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
            localization.set_language("fr", root)
            self.assertEqual(canvas.itemcget(item, "text"), "Aucun repère")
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
                if isinstance(node, ast.Assign) and path.name == "help_center.py":
                    targets = {target.id for target in node.targets if isinstance(target, ast.Name)}
                    if targets.intersection({"TOOL_GUIDE", "QUICK_SHORTCUTS"}):
                        phrases.update(value.value.strip() for value in ast.walk(node.value)
                                       if isinstance(value, ast.Constant) and isinstance(value.value, str)
                                       and value.value.strip())
                if not isinstance(node, ast.Call):
                    continue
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
            self.assertFalse(missing, f"{code} is missing {len(missing)} UI phrases: {missing[:5]}")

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
            check = ttk.Checkbutton(root, text="Attiva tutti")
            source = tk.StringVar(master=root, value="Lingua")
            variable_label = ttk.Label(root, textvariable=source)
            display_mode = tk.StringVar(master=root, value="Fondo scuro")
            mode_combo = ttk.Combobox(
                root, textvariable=display_mode,
                values=("Trasparenza", "Fondo scuro", "Bianco"), state="readonly",
            )
            entry = ttk.Entry(root)
            bar = tk.Menu(root)
            edit = tk.Menu(bar, tearoff=False)
            bar.add_cascade(label="Modifica", menu=edit)
            edit.add_command(label="Annulla")
            label.pack(); button.pack(); check.pack(); variable_label.pack(); mode_combo.pack(); entry.pack()
            root.update_idletasks()
            self.assertEqual(label.cget("text"), "Properties")
            self.assertEqual(button.cget("text"), "Cancel")
            self.assertEqual(check.cget("text"), "Enable All")
            self.assertEqual(variable_label.cget("text"), "Language")
            self.assertEqual(tuple(mode_combo.cget("values")), ("Transparency", "Dark background", "White"))
            self.assertEqual(mode_combo.get(), "Fondo scuro")
            mode_combo.set("White")
            self.assertEqual(display_mode.get(), "Bianco")
            for code, _name in localization.LANGUAGES:
                localization.set_language(code, root)
                expected_values = tuple(localization.tr(value) for value in ("Trasparenza", "Fondo scuro", "Bianco"))
                self.assertEqual(tuple(mode_combo.cget("values")), expected_values, code)
                mode_combo.set(expected_values[2])
                self.assertEqual(display_mode.get(), "Bianco", code)
                display_mode.set("Fondo scuro")
                self.assertEqual(mode_combo.get(), "Fondo scuro", code)
            localization.set_language("en", root)
            mode_combo.set("White")
            self.assertEqual(edit.entrycget(0, "label"), "Undo")
            localization.set_language("es", root)
            self.assertEqual(label.cget("text"), "Propiedades")
            self.assertEqual(button.cget("text"), "Cancelar")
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


if __name__ == "__main__":
    unittest.main()
