"""Tk interface for explicitly installing verified external models and tools."""

from __future__ import annotations

import queue
import threading
import traceback
import webbrowser
import tkinter as tk
from tkinter import messagebox, ttk

from external_components import COMPONENTS, DownloadCancelled, component_status, install_component, remove_component


BG = "#252a31"
PANEL = "#303740"
FG = "#edf2f7"
MUTED = "#c2cad4"
ACCENT = "#00d6ee"


class ComponentManagerDialog:
    def __init__(self, master):
        self.window = tk.Toplevel(master)
        self.window.title("Modelli e componenti esterni · AutomAzioneHC")
        self.window.geometry("760x620")
        self.window.minsize(620, 480)
        self.window.configure(bg=BG)
        self.window.transient(master)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.messages = queue.Queue()
        self.cancel_event = None
        self.active_component = None
        self.scan_complete = False
        self.closing = False
        self.after_id = None
        self.status_vars = {}
        self.install_buttons = {}
        self.remove_buttons = {}
        self.clarification_buttons = {}
        self.component_states = {}
        self.scanned_components = set()
        self.card_widgets = {}
        self.focused_component_id = None

        tk.Label(self.window, text="GESTIONE COMPONENTI ESTERNI", bg=BG, fg=ACCENT,
                 font=("Segoe UI", 14, "bold")).pack(anchor="w", padx=18, pady=(16, 5))
        tk.Label(
            self.window,
            text=(
                "Modelli AI e strumenti esterni non sono inclusi nell’app. Vengono scaricati solo quando premi Installa, "
                "salvati nell’area dati utente e verificati prima dell’uso. Da qui puoi anche disinstallare i componenti."
            ),
            bg=BG, fg=MUTED, wraplength=700, justify="left",
        ).pack(anchor="w", padx=18, pady=(0, 12))

        body = tk.Frame(self.window, bg=BG)
        body.pack(fill="both", expand=True, padx=14)
        canvas = tk.Canvas(body, bg=BG, highlightthickness=0)
        self.canvas = canvas
        scrollbar = ttk.Scrollbar(body, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        cards = tk.Frame(canvas, bg=BG)
        self.cards = cards
        cards_window = canvas.create_window((0, 0), window=cards, anchor="nw")
        cards.bind("<Configure>", lambda _event: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(cards_window, width=event.width))
        canvas.bind(
            "<MouseWheel>",
            lambda event: canvas.yview_scroll(-1 * (event.delta // 120), "units"),
        )
        current_category = None
        for component_id, spec in COMPONENTS.items():
            if spec.category != current_category:
                current_category = spec.category
                tk.Label(cards, text=current_category.upper(), bg=BG, fg=ACCENT,
                         font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=4, pady=(8, 3))
            card = tk.Frame(cards, bg=PANEL, highlightbackground="#46515e", highlightthickness=1)
            card.pack(fill="x", padx=3, pady=5)
            self.card_widgets[component_id] = card
            tk.Label(card, text=spec.name, bg=PANEL, fg=FG,
                     font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=12, pady=(9, 2))
            tk.Label(card, text=spec.description, bg=PANEL, fg=MUTED, wraplength=690,
                     justify="left").pack(anchor="w", padx=12, pady=(0, 5))
            tk.Label(card, text=f"Autore: {spec.author}  ·  Licenza: {spec.license_name}  ·  Download: {spec.size_label}",
                     bg=PANEL, fg=FG, wraplength=690, justify="left").pack(anchor="w", padx=12, pady=(0, 3))
            tk.Label(card, text=f"Attribuzione: {spec.attribution}", bg=PANEL, fg=MUTED,
                     wraplength=690, justify="left").pack(anchor="w", padx=12, pady=(0, 3))
            tk.Label(card, text=spec.use_note, bg=PANEL, fg=MUTED, wraplength=690,
                     justify="left").pack(anchor="w", padx=12, pady=(0, 7))

            row = tk.Frame(card, bg=PANEL)
            row.pack(fill="x", padx=10, pady=(0, 9))
            status = tk.StringVar(value="Verifica file installato…")
            self.status_vars[component_id] = status
            tk.Label(row, textvariable=status, bg=PANEL, fg=ACCENT, anchor="w").pack(side="left", fill="x", expand=True)
            install = self._button(row, "Installa", lambda key=component_id: self.install(key))
            install.pack(side="left", padx=(6, 3))
            self.install_buttons[component_id] = install
            remove = self._button(row, "Disinstalla", lambda key=component_id: self.remove(key))
            remove.pack(side="left", padx=3)
            self.remove_buttons[component_id] = remove
            links = tk.Frame(card, bg=PANEL)
            links.pack(fill="x", padx=10, pady=(0, 8))
            self._button(links, "Fonte", lambda url=spec.source_url: self.open_link(url)).pack(side="left", padx=(0, 3))
            self._button(links, "Licenza", lambda url=spec.license_url: self.open_link(url)).pack(side="left", padx=3)
            if spec.clarification_url:
                contact = self._button(
                    links, "Contatta autore", lambda url=spec.clarification_url: self.open_link(url)
                )
                contact.pack(side="left", padx=3)
                self.clarification_buttons[component_id] = contact
            if spec.donation_url:
                self._button(links, "Sostieni autore", lambda url=spec.donation_url: self.open_link(url)).pack(side="left", padx=3)

        bottom = tk.Frame(self.window, bg=BG)
        bottom.pack(fill="x", padx=18, pady=(9, 15))
        self.transfer_status = tk.StringVar(value="Pronto")
        tk.Label(bottom, textvariable=self.transfer_status, bg=BG, fg=MUTED,
                 anchor="w").pack(fill="x", pady=(0, 5))
        self.progress = ttk.Progressbar(bottom, mode="determinate", maximum=100)
        self.progress.pack(fill="x", pady=(0, 8))
        self.cancel_button = self._button(bottom, "Annulla download", self.cancel_download)
        self.cancel_button.pack(side="left")
        self.cancel_button.configure(state="disabled")
        self._button(bottom, "Chiudi", self.close).pack(side="right")

        threading.Thread(target=self._scan_components, name="component-scan", daemon=True).start()
        self.after_id = self.window.after(100, self._poll)

    def _button(self, parent, text, command):
        return tk.Button(parent, text=text, command=command, bg="#3c4652", fg=FG,
                         activebackground="#536273", activeforeground="white",
                         relief="flat", padx=9, pady=4, cursor="hand2")

    def _scan_components(self):
        for component_id in COMPONENTS:
            self.messages.put(("status", component_id, component_status(component_id)))
        self.messages.put(("scan_done",))

    def _refresh_install_buttons(self):
        for component_id, button in self.install_buttons.items():
            if self.active_component is not None or component_id not in self.scanned_components:
                button.configure(state="disabled")
                self.remove_buttons[component_id].configure(state="disabled")
                continue
            state = self.component_states.get(component_id, "unknown")
            button.configure(state="disabled" if state == "installed" else "normal")
            self.remove_buttons[component_id].configure(
                state="normal" if state in ("installed", "corrupt") else "disabled"
            )

    def focus_component(self, component_id):
        if component_id not in self.card_widgets:
            return
        self.focused_component_id = component_id

        def reveal():
            card = self.card_widgets.get(component_id)
            if card is None or not self.window.winfo_exists():
                return
            self.window.deiconify()
            self.window.lift()
            self.window.focus_force()
            self.window.update_idletasks()
            content_height = max(1, self.cards.winfo_height())
            self.canvas.yview_moveto(max(0.0, card.winfo_y() / content_height))
            for key, widget in self.card_widgets.items():
                widget.configure(
                    highlightbackground=ACCENT if key == component_id else "#46515e",
                    highlightthickness=3 if key == component_id else 1,
                )
            button = self.install_buttons.get(component_id)
            if button is not None:
                button.focus_set()

        self.window.after_idle(reveal)

    def _confirm(self, component_id):
        spec = COMPONENTS[component_id]
        details = (
            f"Componente: {spec.name}\nAutore: {spec.author}\nLicenza dichiarata: {spec.license_name}\n"
            f"Dimensione: {spec.size_label}\nFonte del download: {spec.source_url}\n"
            f"Attribuzione: {spec.attribution}\n\n{spec.use_note}\n\n"
            "Vuoi scaricare e installare questo componente? Non è incluso nel repository o nell'installer dell'app."
        )
        return messagebox.askyesno("Installa componente esterno", details, parent=self.window)

    def _confirm_remove(self, component_id):
        spec = COMPONENTS[component_id]
        details = (
            f"Vuoi disinstallare {spec.name}?\n\n"
            "Verranno rimossi solo i file registrati per questo componente. "
            "Documenti, progetti e gli altri modelli resteranno intatti."
        )
        return messagebox.askyesno("Disinstalla componente esterno", details, parent=self.window)

    def install(self, component_id):
        if self.active_component is not None or not self._confirm(component_id):
            return
        self.active_component = component_id
        self.cancel_event = threading.Event()
        self.status_vars[component_id].set("Download in corso…")
        self.transfer_status.set(f"Download di {COMPONENTS[component_id].name}…")
        self.progress.stop()
        self.progress.configure(mode="indeterminate", maximum=100, value=0)
        self.progress.start(12)
        self.cancel_button.configure(state="normal")
        self._refresh_install_buttons()

        def progress(downloaded, total):
            self.messages.put(("progress", downloaded, total))

        def worker():
            try:
                destination = install_component(component_id, progress=progress, cancel_event=self.cancel_event)
                self.messages.put(("installed", component_id, str(destination)))
            except DownloadCancelled:
                self.messages.put(("cancelled", component_id))
            except Exception as error:
                self.messages.put(("error", component_id, "".join(traceback.format_exception(error))))

        threading.Thread(target=worker, name=f"install-{component_id}", daemon=True).start()

    def remove(self, component_id):
        if self.active_component is not None or not self._confirm_remove(component_id):
            return
        self.active_component = component_id
        self.cancel_event = None
        self.status_vars[component_id].set("Rimozione in corso…")
        self.transfer_status.set(f"Disinstallazione di {COMPONENTS[component_id].name}…")
        self.progress.stop()
        self.progress.configure(mode="indeterminate", maximum=100, value=0)
        self.progress.start(12)
        self.cancel_button.configure(state="disabled")
        self._refresh_install_buttons()

        def worker():
            try:
                destination = remove_component(component_id)
                self.messages.put(("removed", component_id, str(destination)))
            except Exception as error:
                self.messages.put(("remove_error", component_id, "".join(traceback.format_exception(error))))

        threading.Thread(target=worker, name=f"remove-{component_id}", daemon=True).start()

    def cancel_download(self):
        if self.cancel_event is not None:
            self.cancel_event.set()
            self.cancel_button.configure(state="disabled")
            self.transfer_status.set("Annullamento in corso…")

    def open_link(self, url):
        try:
            if not webbrowser.open(url):
                raise RuntimeError("Windows non ha trovato un browser disponibile.")
        except Exception as error:
            messagebox.showerror("Apertura collegamento", str(error), parent=self.window)

    def _poll(self):
        self.after_id = None
        while True:
            try:
                event = self.messages.get_nowait()
            except queue.Empty:
                break
            kind = event[0]
            if kind == "status":
                _, component_id, status = event
                translated = {
                    "installed": "Installato · verificato",
                    "missing": "Non installato",
                    "corrupt": "File presente ma non valido · reinstalla",
                }.get(status, "Stato sconosciuto")
                self.status_vars[component_id].set(translated)
                self.component_states[component_id] = status
                self.scanned_components.add(component_id)
                self._refresh_install_buttons()
            elif kind == "scan_done":
                self.scan_complete = True
                self._refresh_install_buttons()
            elif kind == "progress":
                _, downloaded, total = event
                if total > 0:
                    self.progress.stop()
                    self.progress.configure(mode="determinate", maximum=total, value=downloaded)
                    self.transfer_status.set(f"Scaricati {downloaded // (1024 * 1024)} / {total // (1024 * 1024)} MiB")
                else:
                    self.progress.configure(mode="indeterminate")
                    self.progress.start(12)
                    self.transfer_status.set(f"Scaricati {downloaded // (1024 * 1024)} MiB")
            elif kind in ("installed", "cancelled", "error", "removed", "remove_error"):
                _, component_id, *details = event
                self.active_component = None
                self.cancel_event = None
                self.progress.stop()
                self.progress.configure(mode="determinate", maximum=100, value=100 if kind in ("installed", "removed") else 0)
                self.cancel_button.configure(state="disabled")
                if kind == "installed":
                    self.component_states[component_id] = "installed"
                    self.status_vars[component_id].set("Installato · verificato")
                    self.transfer_status.set(f"Installazione completata: {details[0]}")
                elif kind == "removed":
                    self.component_states[component_id] = "missing"
                    self.status_vars[component_id].set("Non installato")
                    self.transfer_status.set(f"Componente disinstallato: {details[0]}")
                elif kind == "cancelled":
                    self.status_vars[component_id].set("Download annullato")
                    self.transfer_status.set("Download annullato. Puoi riprovare.")
                elif kind == "remove_error":
                    self.status_vars[component_id].set({
                        "installed": "Installato · verificato",
                        "corrupt": "File presente ma non valido · reinstalla",
                        "missing": "Non installato",
                    }.get(self.component_states.get(component_id), "Stato sconosciuto"))
                    self.transfer_status.set("Disinstallazione non riuscita")
                    self.focus_component(component_id)
                    messagebox.showerror("Disinstallazione componente", details[0], parent=self.window)
                else:
                    self.status_vars[component_id].set("Installazione non riuscita")
                    self.transfer_status.set("Installazione non riuscita · puoi riprovare")
                    self.focus_component(component_id)
                    messagebox.showerror("Installazione componente", details[0], parent=self.window)
                self._refresh_install_buttons()
                if self.closing:
                    self._destroy()
                    return
        try:
            if self.window.winfo_exists():
                self.after_id = self.window.after(100, self._poll)
        except tk.TclError:
            self.after_id = None

    def close(self):
        if self.active_component is not None:
            self.closing = True
            self.cancel_download()
            return
        self._destroy()

    def _destroy(self):
        if self.after_id is not None:
            try:
                self.window.after_cancel(self.after_id)
            except tk.TclError:
                pass
            self.after_id = None
        try:
            self.window.destroy()
        except tk.TclError:
            pass
