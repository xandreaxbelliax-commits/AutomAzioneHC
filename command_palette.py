"""Searchable command launcher for the Photoshop-style workspace."""
import unicodedata
import tkinter as tk
from tkinter import ttk
import localization


def _search_text(value):
    normalized = unicodedata.normalize("NFKD", str(value)).casefold()
    return "".join(char for char in normalized if not unicodedata.combining(char))


def filter_commands(commands, query):
    """Match every query term against labels, shortcuts, menu paths and keywords."""
    terms = _search_text(query).split()
    if not terms:
        return list(commands)
    matches = []
    for command in commands:
        searchable = _search_text(" ".join((
            command.get("label", ""),
            command.get("category", ""),
            command.get("shortcut", ""),
            command.get("menu_path", ""),
            command.get("keywords", ""),
        )))
        if all(term in searchable for term in terms):
            matches.append(command)
    return matches


def localize_commands(commands):
    localized = []
    for source in commands:
        command = dict(source)
        source_label = source.get("label", "")
        source_category = source.get("category", "")
        source_path = source.get("menu_path", "")
        label = localization.tr(source_label)
        category = localization.tr(source_category)
        path = " → ".join(localization.tr(part.strip()) for part in source_path.split("→"))
        command["label"] = label
        command["category"] = category
        command["menu_path"] = path
        command["keywords"] = " ".join((
            source.get("keywords", ""), source_label, source_category, source_path,
            label, category, path, localization.tr(source.get("keywords", "")),
        ))
        localized.append(command)
    return localized


class CommandPalette:
    def __init__(self, root, commands_provider):
        self.root = root
        self.commands_provider = commands_provider
        self.window = None
        self._refresh_callback = None

    def show(self):
        if self.window is not None and self.window.winfo_exists():
            self.window.deiconify()
            self.window.lift()
            self.window.focus_force()
            self.search.focus_force()
            self.search.selection_range(0, "end")
            return

        window = tk.Toplevel(self.root)
        self.window = window
        window.title("Cerca comandi")
        window.transient(self.root)
        window.resizable(False, False)
        window.configure(bg="#292929")

        width, height = 570, 430
        x = self.root.winfo_rootx() + max(0, (self.root.winfo_width() - width) // 2)
        y = self.root.winfo_rooty() + max(0, (self.root.winfo_height() - height) // 3)
        window.geometry(f"{width}x{height}+{x}+{y}")

        frame = ttk.Frame(window, padding=12)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="CERCA UN COMANDO", font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.query = tk.StringVar()
        self.search = ttk.Entry(frame, textvariable=self.query, font=("Segoe UI", 12))
        self.search.pack(fill="x", pady=(6, 10))
        self.results = tk.Listbox(
            frame, height=14, activestyle="none", exportselection=False,
            bg="#242424", fg="#eeeeee", selectbackground="#435e74",
            selectforeground="white", highlightthickness=1,
            highlightbackground="#555555", relief="flat",
            font=("Segoe UI", 10),
        )
        self.results.pack(fill="both", expand=True)
        self.result_commands = []
        self.hint = ttk.Label(frame, text="Invio: esegui · Esc: chiudi · Ctrl+Maiusc+P: apri", foreground="#bbbbbb")
        self.hint.pack(anchor="w", pady=(8, 0))

        def refresh(*_):
            self.result_commands = filter_commands(
                localize_commands(self.commands_provider()), self.query.get()
            )
            self.results.delete(0, "end")
            for command in self.result_commands:
                shortcut = command.get("shortcut", "")
                suffix = f"    {shortcut}" if shortcut else ""
                self.results.insert("end", f"{command['category']}    {command['label']}{suffix}")
            if self.result_commands:
                self.hint.configure(text=localization.tr("Invio: esegui · Esc: chiudi · Ctrl+Maiusc+P: apri"))
                self.results.selection_set(0)
                self.results.activate(0)
            else:
                self.hint.configure(text=localization.tr("Nessun comando corrispondente · Esc: chiudi"))

        def close(_event=None):
            if self.window is not None and self.window.winfo_exists():
                self.window.destroy()
            self.window = None
            return "break"

        def execute(_event=None):
            selected = self.results.curselection()
            index = selected[0] if selected else (0 if self.result_commands else None)
            if index is None or index >= len(self.result_commands):
                return "break"
            callback = self.result_commands[index]["action"]
            close()
            self.root.after_idle(callback)
            return "break"

        def move_to_results(_event=None):
            if self.result_commands:
                self.results.focus_set()
                self.results.selection_clear(0, "end")
                self.results.selection_set(0)
                self.results.activate(0)
            return "break"

        self.query.trace_add("write", refresh)
        self._refresh_callback = refresh
        self.search.bind("<Return>", execute)
        self.search.bind("<Down>", move_to_results)
        self.results.bind("<Return>", execute)
        self.results.bind("<Double-Button-1>", execute)
        window.bind("<Escape>", close)
        window.protocol("WM_DELETE_WINDOW", close)
        refresh()
        window.grab_set()
        window.after_idle(self.search.focus_force)

    def refresh_language(self):
        if self.window is not None and self.window.winfo_exists() and self._refresh_callback:
            self._refresh_callback()

