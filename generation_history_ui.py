"""Small, optional Tk gallery for locally generated images."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageTk


class HistoryDialog:
    THUMBNAIL_SIZE = (128, 96)
    THUMBNAIL_LIMIT = 18

    def __init__(self, studio, generator=None):
        self.studio = studio
        self.generator = generator
        self.images = {}
        self.thumb_images = {}
        self.selected = None
        self.entries = self._read_entries()
        self.parent_grab = None
        try:
            self.parent_grab = studio.root.grab_current()
        except tk.TclError:
            pass
        owner = generator.window if generator is not None else studio.root
        self.window = tk.Toplevel(owner)
        self.window.title('Cronologia generazioni')
        self.window.transient(owner)
        self.window.geometry('1000x650')
        self.window.minsize(760, 480)
        self.window.protocol('WM_DELETE_WINDOW', self.close)
        self._build()
        try:
            self.window.grab_set()
        except tk.TclError:
            pass
        if self.entries:
            self.select(0)
        self._update_actions()

    @staticmethod
    def _read_entries():
        try:
            import generation_history
            entries = generation_history.list_entries()
        except Exception:
            return []
        valid = []
        for entry in entries if isinstance(entries, list) else []:
            if isinstance(entry, dict) and entry.get('result_path'):
                valid.append(entry)
        return valid

    def _build(self):
        outer = ttk.Frame(self.window, padding=10)
        outer.pack(fill='both', expand=True)
        left = ttk.Frame(outer, width=300)
        left.pack(side='left', fill='y')
        left.pack_propagate(False)
        ttk.Label(left, text='Immagini recenti').pack(anchor='w')
        self.canvas = tk.Canvas(left, highlightthickness=0, width=285)
        scrollbar = ttk.Scrollbar(left, orient='vertical', command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right', fill='y')
        self.canvas.pack(side='left', fill='both', expand=True)
        self.thumb_frame = ttk.Frame(self.canvas)
        self.thumb_window = self.canvas.create_window((0, 0), window=self.thumb_frame, anchor='nw')
        self.thumb_frame.bind('<Configure>', self._update_scrollregion)
        self.canvas.bind('<Configure>', self._fit_thumb_width)
        self.canvas.bind('<MouseWheel>', self._wheel)
        self.canvas.bind('<Button-4>', lambda _e: self.canvas.yview_scroll(-1, 'units'))
        self.canvas.bind('<Button-5>', lambda _e: self.canvas.yview_scroll(1, 'units'))
        self.canvas.bind('<Expose>', lambda _e: self.window.after_idle(self._load_visible_thumbs))
        for index, entry in enumerate(self.entries):
            row = ttk.Frame(self.thumb_frame, padding=4)
            row.pack(fill='x')
            label = ttk.Label(row, text='Caricamento anteprima…', width=28, anchor='w')
            label.pack(side='left', fill='x', expand=True)
            label.bind('<Button-1>', lambda _e, i=index: self.select(i))
            row.bind('<Button-1>', lambda _e, i=index: self.select(i))
            row._history_label = label
            row._history_index = index
        right = ttk.Frame(outer, padding=(12, 0, 0, 0))
        right.pack(side='left', fill='both', expand=True)
        self.heading = ttk.Label(right, text='Seleziona un’immagine', font=('Segoe UI', 11, 'bold'))
        self.heading.pack(anchor='w')
        preview = ttk.Frame(right)
        preview.pack(fill='x', pady=8)
        result_frame = ttk.LabelFrame(preview, text='Risultato generato', padding=4)
        result_frame.pack(side='left', fill='both', expand=True, padx=(0, 6))
        reference_frame = ttk.LabelFrame(preview, text='Immagine di riferimento', padding=4)
        reference_frame.pack(side='left', fill='both', expand=True, padx=(6, 0))
        self.result_preview = ttk.Label(result_frame, text='Risultato', anchor='center')
        self.result_preview.pack(fill='both', expand=True)
        self.reference_preview = ttk.Label(reference_frame, text='Riferimento', anchor='center')
        self.reference_preview.pack(fill='both', expand=True)
        self.settings_text = tk.StringVar(value='')
        ttk.Label(right, textvariable=self.settings_text, justify='left', wraplength=630).pack(anchor='w', pady=4)
        ttk.Label(right, text='Prompt').pack(anchor='w')
        prompt_frame = ttk.Frame(right)
        prompt_frame.pack(fill='both', expand=True)
        self.prompt = tk.Text(prompt_frame, height=8, wrap='word', state='disabled')
        prompt_scroll = ttk.Scrollbar(prompt_frame, orient='vertical', command=self.prompt.yview)
        self.prompt.configure(yscrollcommand=prompt_scroll.set)
        self.prompt.pack(side='left', fill='both', expand=True)
        prompt_scroll.pack(side='right', fill='y')
        buttons = ttk.Frame(right)
        buttons.pack(fill='x', pady=(8, 0))
        self.reuse_button = ttk.Button(buttons, text='Riusa prompt e riferimento', command=self.reuse)
        self.reuse_button.pack(side='left')
        self.reference_button = ttk.Button(buttons, text='Usa risultato come riferimento', command=self.use_result)
        self.reference_button.pack(side='left', padx=6)
        ttk.Button(buttons, text='Chiudi', command=self.close).pack(side='right')
        if not self.entries:
            ttk.Label(self.thumb_frame, text='Nessuna generazione trovata. I file PNG e i relativi dati restano in cache/generated.').pack(anchor='w', padx=6, pady=12)

    def _update_scrollregion(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox('all'))
        self.window.after_idle(self._load_visible_thumbs)

    def _fit_thumb_width(self, event):
        self.canvas.itemconfigure(self.thumb_window, width=event.width)
        self.window.after_idle(self._load_visible_thumbs)

    def _wheel(self, event):
        self.canvas.yview_scroll(int(-event.delta / 120), 'units')
        self.window.after_idle(self._load_visible_thumbs)
        return 'break'

    def _load_visible_thumbs(self):
        if not self.window.winfo_exists():
            return
        top, bottom = self.canvas.canvasy(0), self.canvas.canvasy(self.canvas.winfo_height())
        visible = set()
        for row in self.thumb_frame.winfo_children():
            if not hasattr(row, '_history_index'):
                continue
            y1, y2 = row.winfo_y(), row.winfo_y() + row.winfo_height()
            index = row._history_index
            if y2 >= top and y1 <= bottom:
                visible.add(index)
                if index not in self.thumb_images:
                    image = self._thumbnail(self.entries[index]['result_path'])
                    if image is not None:
                        self.thumb_images[index] = image
                        row._history_label.configure(image=image, text='')
                    else:
                        row._history_label.configure(text='Anteprima non disponibile')
        for index in list(self.thumb_images):
            if index not in visible:
                row = self.thumb_frame.winfo_children()[index]
                row._history_label.configure(image='', text='Scorri per anteprima')
                del self.thumb_images[index]
        while len(self.thumb_images) > self.THUMBNAIL_LIMIT:
            index = next(iter(self.thumb_images))
            self.thumb_frame.winfo_children()[index]._history_label.configure(image='', text='Scorri per anteprima')
            del self.thumb_images[index]

    @classmethod
    def _thumbnail(cls, path):
        try:
            with Image.open(path) as image:
                image.thumbnail(cls.THUMBNAIL_SIZE)
                return ImageTk.PhotoImage(image.copy())
        except Exception:
            return None

    @staticmethod
    def _preview(path, size=(300, 220)):
        try:
            with Image.open(path) as image:
                image.thumbnail(size)
                return ImageTk.PhotoImage(image.copy())
        except Exception:
            return None

    def select(self, index):
        if index < 0 or index >= len(self.entries):
            return
        self.selected = self.entries[index]
        entry = self.selected
        result_path = Path(entry.get('result_path', ''))
        self.heading.configure(text=f"{result_path.name}  ·  {entry.get('created_at', 'data non disponibile')}")
        self.result_image = self._preview(result_path)
        self.result_preview.configure(image=self.result_image, text='' if self.result_image else 'Risultato non disponibile')
        reference_path = entry.get('reference_path')
        self.reference_image = self._preview(reference_path) if reference_path else None
        self.reference_preview.configure(image=self.reference_image, text='' if self.reference_image else 'Nessun riferimento')
        settings = entry.get('settings') if isinstance(entry.get('settings'), dict) else {}
        fields = []
        model = settings.get('profile') or settings.get('model') or 'Modello sconosciuto'
        fields.append(f'Modello: {model}')
        fields.append(f"Dimensioni: {settings.get('width', '?')} × {settings.get('height', '?')}")
        fields.extend(f'{label}: {settings[key]}' for key, label in
                      [('steps', 'Passaggi'), ('seed', 'Seed'), ('cfg', 'CFG')]
                      if key in settings)
        if settings.get('profile', 'SD 1.5') == 'SD 1.5' and 'strength' in settings:
            try:
                fields.append(f"Trasformazione: {float(settings['strength']) * 100:g}%")
            except (ValueError, TypeError):
                pass
        if settings.get('low_vram'):
            fields.append('Memoria ridotta')
        if entry.get('legacy'):
            fields.append('Voce legacy; alcuni dati potrebbero mancare.')
        self.settings_text.set('   ·   '.join(fields))
        prompt = str(settings.get('prompt', ''))
        self.prompt.configure(state='normal')
        self.prompt.delete('1.0', 'end')
        self.prompt.insert('1.0', prompt or '(Prompt non disponibile)')
        self.prompt.configure(state='disabled')
        self._update_actions()

    def _update_actions(self):
        available = self.selected is not None and self.generator is None or (
            self.selected is not None and self.generator is not None and not self.generator.running)
        state = 'normal' if available else 'disabled'
        self.reuse_button.configure(state=state)
        self.reference_button.configure(state=state)

    def _apply(self, use_result):
        if not self.selected or (self.generator is not None and self.generator.running):
            self._update_actions()
            return
        entry = self.selected
        generator = self.generator
        self.close()
        if generator is None:
            try:
                from generation import GenerationDialog
                generator = GenerationDialog(self.studio)
            except Exception:
                return
        generator.apply_history(entry, use_result=use_result)

    def reuse(self):
        self._apply(False)

    def use_result(self):
        self._apply(True)

    def close(self):
        try:
            self.window.grab_release()
        except tk.TclError:
            pass
        self.thumb_images.clear()
        self.result_image = None
        self.reference_image = None
        self.images.clear()
        try:
            self.window.destroy()
        except tk.TclError:
            return
        if self.parent_grab is not None:
            try:
                if self.parent_grab.winfo_exists():
                    self.parent_grab.grab_set()
                    self.parent_grab.focus_set()
            except tk.TclError:
                pass
