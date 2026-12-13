"""Configurable editor shortcuts and their small settings dialog."""
import json
import os
import tkinter as tk
from tkinter import ttk, messagebox

from app_paths import user_config_path
from input_modifiers import ALT_MASK
from lasso_modes import is_lasso_tool
from localization import tr


DEFAULT_BINDINGS = {
    "open": "Ctrl+O", "close_tab": "Ctrl+W", "undo": "Ctrl+Z", "redo": "Ctrl+Y",
    "copy": "Ctrl+C", "cut": "Ctrl+X", "paste_new": "Ctrl+V", "paste_here": "Ctrl+Shift+V",
    "duplicate": "Ctrl+J", "transform": "Ctrl+T", "merge_down": "Ctrl+E",
    "merge_visible": "Ctrl+Shift+E", "rename": "F2", "invert_selection": "Ctrl+I",
    "deselect": "Ctrl+D", "select_all": "Ctrl+A", "delete": "Delete",
    "next_document": "Ctrl+Tab", "previous_document": "Ctrl+Shift+Tab",
    "command_palette": "Ctrl+Shift+P", "swap_colors": "X", "puppet_mesh": "H",
}

ACTION_LABELS = {
    "open": "Apri file…", "close_tab": "Chiudi scheda", "undo": "Annulla",
    "redo": "Ripristina", "copy": "Copia", "cut": "Taglia",
    "paste_new": "Incolla nuovo livello", "paste_here": "Incolla qui",
    "duplicate": "Duplica livello", "transform": "Trasformazione libera",
    "merge_down": "Unisci sotto", "merge_visible": "Unisci visibili",
    "rename": "Rinomina livello", "invert_selection": "Inverti selezione",
    "deselect": "Deseleziona", "select_all": "Seleziona tutto / opzione calamita laccio",
    "delete": "Azione contestuale", "next_document": "Documento successivo",
    "previous_document": "Documento precedente", "command_palette": "Cerca comandi",
    "swap_colors": "Scambia colori primo piano/sfondo", "puppet_mesh": "Mostra/nascondi mesh Marionetta",
}

REFERENCE_ACTIONS = {
    "Apri file…": "open", "Chiudi scheda": "close_tab", "Annulla": "undo",
    "Ripristina": "redo", "Copia": "copy", "Taglia": "cut",
    "Incolla in nuovo livello": "paste_new", "Incolla qui": "paste_here",
    "Duplica livello": "duplicate", "Trasformazione libera": "transform",
    "Unisci sotto": "merge_down", "Unisci visibili": "merge_visible",
    "Rinomina livello": "rename", "Inverti selezione": "invert_selection",
    "Deseleziona": "deselect", "Seleziona tutto / opzione calamita laccio": "select_all",
    "Azione contestuale": "delete", "Documento successivo": "next_document",
    "Documento precedente": "previous_document", "Cerca comandi": "command_palette",
    "Scambia colori primo piano/sfondo": "swap_colors",
}

MENU_SHORTCUT_ACTIONS = {
    "Apri file…": "open", "Chiudi scheda": "close_tab", "Annulla": "undo",
    "Ripristina": "redo", "Copia": "copy", "Taglia": "cut",
    "Incolla nuovo livello": "paste_new", "Incolla qui": "paste_here",
    "Duplica livello": "duplicate", "Trasformazione libera": "transform",
    "Rinomina…": "rename", "Unisci sotto": "merge_down", "Unisci visibili": "merge_visible",
    "Inverti": "invert_selection", "Deseleziona": "deselect", "Seleziona tutto": "select_all",
    "Cerca comandi…": "command_palette",
}


def load_bindings():
    bindings = dict(DEFAULT_BINDINGS)
    try:
        saved = json.loads(user_config_path("shortcuts.json").read_text(encoding="utf-8"))
        used = set()
        for action, sequence in saved.items():
            if action not in DEFAULT_BINDINGS or not isinstance(sequence, str):
                continue
            normalized = _normalize_sequence(sequence)
            if normalized is not None and (not normalized or normalized not in used):
                bindings[action] = normalized
                if normalized:
                    used.add(normalized)
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return bindings


def _normalize_sequence(sequence):
    if not sequence:
        return ""
    parts = sequence.split("+")
    if not parts or any(not part.strip() for part in parts):
        return None
    key = parts[-1].strip()
    if key.casefold() in ("control", "ctrl", "shift", "alt"):
        return None
    modifiers = {part.strip().casefold() for part in parts[:-1]}
    if not modifiers.issubset({"control", "ctrl", "shift", "alt"}) or len(modifiers) != len(parts) - 1:
        return None
    key_aliases = {"return": "Enter", "escape": "Esc", "space": "Space",
                   "backspace": "BackSpace", "plus": "Plus", "kp_add": "Plus"}
    key = key_aliases.get(key.casefold(), key.upper() if len(key) == 1 else key)
    result = []
    if modifiers & {"control", "ctrl"}:
        result.append("Ctrl")
    if "shift" in modifiers:
        result.append("Shift")
    if "alt" in modifiers:
        result.append("Alt")
    result.append(key)
    return "+".join(result)


def _event_sequence(event):
    key = getattr(event, "keysym", "")
    if not key or key in {"Control_L", "Control_R", "Shift_L", "Shift_R", "Alt_L", "Alt_R", "Meta_L", "Meta_R"}:
        return None
    aliases = {"Return": "Enter", "Escape": "Esc", "space": "Space",
               "BackSpace": "BackSpace", "plus": "Plus", "KP_Add": "Plus"}
    key = aliases.get(key, key.upper() if len(key) == 1 else key)
    state = int(getattr(event, "state", 0))
    parts = []
    if state & 0x4:
        parts.append("Ctrl")
    if state & 0x1:
        parts.append("Shift")
    if state & ALT_MASK:
        parts.append("Alt")
    parts.append(key)
    return "+".join(parts)


def save_bindings(bindings):
    used = set()
    normalized = {}
    for action in DEFAULT_BINDINGS:
        sequence = _normalize_sequence(bindings.get(action, DEFAULT_BINDINGS[action]))
        if sequence is None:
            raise ValueError("Combinazione di tasti non valida.")
        if sequence and sequence in used:
            raise ValueError(tr("Combinazione già assegnata a un altro comando."))
        if sequence:
            used.add(sequence)
        normalized[action] = sequence
    path = user_config_path("shortcuts.json")
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(normalized, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporary, path)
    return normalized


def install(studio):
    root = studio.root
    tag = "StudioEditorShortcuts" + str(id(studio))
    if not hasattr(studio, "shortcut_bindings"):
        studio.shortcut_bindings = load_bindings()

    actions = {
        "open": studio.open, "close_tab": studio.close_document, "undo": studio.undo,
        "redo": studio.redo, "copy": studio.copy, "cut": studio.cut,
        "paste_new": studio.paste_new, "paste_here": studio.paste_here,
        "duplicate": studio.duplicate_layer, "transform": studio.begin_free_transform,
        "merge_down": studio.merge_down, "merge_visible": studio.merge_visible,
        "rename": studio.rename_layer, "invert_selection": studio.invert_selection,
        "deselect": studio.deselect, "select_all": studio.lasso_magnet_toggle_shortcut,
        "delete": studio.delete_key, "command_palette": studio.open_command_palette,
        "swap_colors": studio.swap_color_shortcut,
    }

    def cycle(direction):
        if getattr(studio, "document_tabs", None) is not None:
            studio.document_tabs.cycle(direction)
        return "break"

    actions["next_document"] = lambda: cycle(1)
    actions["previous_document"] = lambda: cycle(-1)
    actions["puppet_mesh"] = lambda event: studio.route_puppet_hotkey(event)

    def dispatch(event):
        # Enter must reach the active Puppet Warp session before widget class
        # bindings (Spinbox, Button, etc.) can consume it. The global binding
        # below is too late for widgets whose Tk class handler returns "break".
        key = str(getattr(event, "keysym", "")).lower()
        if (getattr(studio, "puppet", None) is not None and
                key in ("return", "kp_enter") and root.grab_current() is None):
            return studio.route_puppet_hotkey(event)

        focus = root.focus_get()
        if (isinstance(focus, (tk.Entry, tk.Text, ttk.Entry, ttk.Spinbox, ttk.Combobox))
                or root.grab_current() is not None):
            return
        sequence = _event_sequence(event)
        if sequence is None:
            return
        for action, assigned in studio.shortcut_bindings.items():
            if not assigned or assigned != sequence:
                continue
            command = actions.get(action)
            if command is None:
                return
            if action not in ("open", "command_palette", "swap_colors") and studio.doc is None:
                return
            if action == "puppet_mesh":
                command(event)
            elif action == "swap_colors":
                command(event)
            else:
                studio.route_puppet_hotkey(event, command)
            return "break"

    root.bind_class(tag, "<KeyPress>", dispatch)

    def space(event, pressed):
        if (isinstance(root.focus_get(), (tk.Entry, tk.Text, ttk.Entry, ttk.Spinbox, ttk.Combobox))
                or root.grab_current() is not None or not is_lasso_tool(studio.tool.get())):
            return
        if pressed:
            studio.lasso_key_press(event)
        else:
            studio.lasso_key_release(event)
        return "break"

    root.bind_class(tag, "<KeyPress-space>", lambda event: space(event, True))
    root.bind_class(tag, "<KeyRelease-space>", lambda event: space(event, False))

    def attach(widget):
        if not hasattr(widget, "bindtags"):
            return
        tags = widget.bindtags()
        if tag not in tags:
            widget.bindtags((tag,) + tags)
        for child in widget.winfo_children():
            attach(child)

    attach(root)
    root.bind_all("<Map>", lambda event: attach(event.widget), add="+")


def show_settings(studio):
    dialog = tk.Toplevel(studio.root)
    dialog.title("Comandi rapidi")
    dialog.transient(studio.root)
    dialog.geometry("560x560")
    dialog.minsize(460, 360)
    dialog.grab_set()
    frame = ttk.Frame(dialog, padding=10)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text="Premi la combinazione di tasti da assegnare. Esc annulla, Backspace rimuove."
              ).pack(anchor="w", pady=(0, 8))
    tree = ttk.Treeview(frame, columns=("command", "shortcut"), show="headings", selectmode="browse")
    tree.heading("command", text=tr("Comando"))
    tree.heading("shortcut", text=tr("Scorciatoia"))
    tree.column("command", width=350, anchor="w")
    tree.column("shortcut", width=160, anchor="center")
    tree.pack(fill="both", expand=True)
    bindings = dict(studio.shortcut_bindings)

    def refresh(selected=None):
        tree.delete(*tree.get_children())
        for action, label in ACTION_LABELS.items():
            tree.insert("", "end", iid=action, values=(tr(label), bindings.get(action, "") or "—"))
        target = selected if selected in ACTION_LABELS else next(iter(ACTION_LABELS))
        tree.selection_set(target)
        tree.focus(target)

    def selected_action():
        items = tree.selection()
        return items[0] if items else None

    def capture_shortcut():
        action = selected_action()
        if action is None:
            return
        capture = tk.Toplevel(dialog)
        capture.title("Comandi rapidi")
        capture.transient(dialog)
        capture.grab_set()
        capture_label=ttk.Label(capture, text="Premi la combinazione di tasti da assegnare. Esc annulla, Backspace rimuove.",
                                padding=18, wraplength=360, takefocus=True)
        capture_label.pack(fill="both", expand=True)

        def finish(event):
            sequence = _event_sequence(event)
            if sequence == "Esc":
                capture.destroy()
                return "break"
            if sequence is None or sequence in ("Ctrl", "Shift", "Alt"):
                return "break"
            if sequence == "BackSpace":
                sequence = ""
            conflict = next((name for name, assigned in bindings.items()
                             if name != action and assigned and assigned == sequence), None)
            if conflict:
                messagebox.showwarning("Comandi rapidi",
                                       "Combinazione già assegnata a un altro comando.", parent=capture)
                return "break"
            bindings[action] = sequence
            capture.destroy()
            refresh(action)
            return "break"

        capture_label.bind("<KeyPress>", finish)
        capture_label.focus_force()

    def restore_defaults():
        bindings.clear()
        bindings.update(DEFAULT_BINDINGS)
        refresh(selected_action())

    def save():
        try:
            studio.shortcut_bindings = save_bindings(bindings)
        except (OSError, ValueError, TypeError) as error:
            messagebox.showerror("Comandi rapidi", str(error), parent=dialog)
            return
        studio.refresh_menu_shortcut_labels()
        if getattr(studio, "help_center", None) is not None:
            studio.help_center.refresh_language()
        studio.status.set("Scorciatoie salvate.")
        dialog.destroy()

    controls = ttk.Frame(frame)
    controls.pack(fill="x", pady=(8, 0))
    ttk.Button(controls, text="Modifica", command=capture_shortcut).pack(side="left")
    ttk.Button(controls, text="Ripristina tutto predefinito", command=restore_defaults).pack(side="left", padx=5)
    ttk.Button(controls, text="Salva", command=save).pack(side="right")
    ttk.Button(controls, text="Annulla", command=dialog.destroy).pack(side="right", padx=5)
    refresh()
