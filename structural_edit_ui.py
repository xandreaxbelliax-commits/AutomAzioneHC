"""Optional ControlNet/LCM structural edit dialog."""
from pathlib import Path
import queue
import re
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk


class StructuralEditDialog:
    def __init__(self, studio):
        self.studio = studio
        self.window = tk.Toplevel(studio.root)
        self.window.title('Modifica immagine mantenendo la struttura — ControlNet')
        self.window.transient(studio.root)
        self.window.geometry('1050x720')
        self.window.minsize(850, 610)
        self.window.protocol('WM_DELETE_WINDOW', self.close)
        self.stop = threading.Event()
        self.events = queue.Queue()
        self.running = False
        self.source = None
        self.source_path = None
        self.result_path = None
        self.source_photo = None
        self.result_photo = None
        try:
            from structural_edit_backend import default_settings
            self.defaults = default_settings()
        except Exception:
            self.defaults = {}
        self._build()
        self.window.grab_set()
        self.window.after(100, self.poll)

    def _build(self):
        outer = ttk.Frame(self.window, padding=10)
        outer.pack(fill='both', expand=True)
        ttk.Label(outer, text='Avviso: le IA generative non sono ancora state testate a fondo e potrebbero avere dei problemi.', wraplength=980).pack(fill='x', pady=(0, 6))
        source_row = ttk.Frame(outer)
        source_row.pack(fill='x')
        ttk.Button(source_row, text='Apri immagine…', command=self.choose_source).pack(side='left')
        ttk.Button(source_row, text='Usa composizione aperta', command=self.use_document).pack(side='left', padx=6)
        self.source_name = tk.StringVar(value='Nessuna immagine selezionata')
        ttk.Label(source_row, textvariable=self.source_name).pack(side='left', padx=10)

        previews = ttk.Frame(outer)
        previews.pack(fill='both', expand=True, pady=(8, 6))
        previews.columnconfigure(0, weight=1)
        previews.columnconfigure(1, weight=1)
        previews.rowconfigure(1, weight=1)
        ttk.Label(previews, text='Immagine di partenza').grid(row=0, column=0, sticky='w', padx=(0, 4))
        ttk.Label(previews, text='Risultato ControlNet').grid(row=0, column=1, sticky='w', padx=(4, 0))
        self.source_preview = ttk.Label(previews, text='Scegli un’immagine o usa la composizione aperta', anchor='center')
        self.source_preview.grid(row=1, column=0, sticky='nsew', padx=(0, 4))
        self.result_preview = ttk.Label(previews, text='L’anteprima comparirà qui', anchor='center')
        self.result_preview.grid(row=1, column=1, sticky='nsew', padx=(4, 0))

        controls = ttk.LabelFrame(outer, text='Descrizione e parametri', padding=8)
        controls.pack(fill='x')
        ttk.Label(controls, text='Descrivi la modifica desiderata (in inglese funziona meglio)').pack(anchor='w')
        self.prompt = tk.Text(controls, height=3, wrap='word')
        self.prompt.pack(fill='x', pady=(2, 6))
        row = ttk.Frame(controls)
        row.pack(fill='x')
        self.strength = tk.DoubleVar(value=.45)
        self.control_strength = tk.DoubleVar(value=.85)
        self.width = tk.StringVar(value='512')
        self.height = tk.StringVar(value='512')
        self.seed = tk.StringVar(value='97531')
        self.lcm = tk.BooleanVar(value=True)
        self.preserve_alpha = tk.BooleanVar(value=True)
        self._slider(row, 'Forza trasformazione', self.strength, 0, 1, 0)
        self._slider(row, 'Forza struttura', self.control_strength, 0, 2, 1)
        for label, variable in [('Larghezza anteprima', self.width), ('Altezza anteprima', self.height), ('Seed', self.seed)]:
            field = ttk.Frame(row)
            field.pack(side='left', padx=5)
            ttk.Label(field, text=label).pack(anchor='w')
            ttk.Entry(field, textvariable=variable, width=9).pack()
        row2 = ttk.Frame(controls)
        row2.pack(fill='x', pady=(6, 2))
        ttk.Checkbutton(row2, text='Anteprima veloce LCM (6 passaggi, CFG 1)', variable=self.lcm).pack(side='left')
        ttk.Checkbutton(row2, text='Mantieni trasparenza originale', variable=self.preserve_alpha).pack(side='left', padx=14)
        self.size_note = tk.StringVar(value='Le dimensioni indicate si riferiscono all’anteprima e al nuovo livello, non alla risoluzione originale.')
        ttk.Label(controls, textvariable=self.size_note, wraplength=980).pack(anchor='w', pady=2)
        ttk.Label(controls, text='ControlNet mantiene la struttura, ma le parti nuove fuori dalla sagoma originale possono essere ritagliate.',
                  wraplength=980).pack(anchor='w')

        actions = ttk.Frame(outer)
        actions.pack(fill='x', pady=(8, 2))
        self.preview_button = ttk.Button(actions, text='Aggiorna anteprima', command=self.start)
        self.preview_button.pack(side='left')
        self.cancel_button = ttk.Button(actions, text='Interrompi', command=self.cancel, state='disabled')
        self.cancel_button.pack(side='left', padx=6)
        self.apply_button = ttk.Button(actions, text='Aggiungi come nuovo livello', command=self.apply_result, state='disabled')
        self.apply_button.pack(side='left')
        ttk.Button(actions, text='Chiudi', command=self.close).pack(side='right')
        self.status = tk.StringVar(value='Nessun modello viene scaricato automaticamente. Seleziona un’immagine per iniziare.')
        ttk.Label(outer, textvariable=self.status, wraplength=1000).pack(fill='x', pady=3)
        self.progress = ttk.Progressbar(outer, mode='indeterminate')
        self.progress.pack(fill='x')

    @staticmethod
    def _slider(parent, label, variable, minimum, maximum, column):
        field = ttk.Frame(parent)
        field.pack(side='left', padx=5)
        ttk.Label(field, text=label).pack(anchor='w')
        ttk.Scale(field, variable=variable, from_=minimum, to=maximum, length=150).pack()

    def _set_dimensions(self):
        if self.source is None:
            return
        try:
            from structural_edit_backend import preview_size
            width, height = preview_size(self.source)
        except Exception:
            scale = min(1, 512 / max(self.source.size))
            width, height = max(1, round(self.source.width * scale)), max(1, round(self.source.height * scale))
        self.width.set(str(width))
        self.height.set(str(height))
        self.size_note.set(f'Anteprima e nuovo livello: {width} × {height} px. Non viene ingrandito automaticamente alla risoluzione originale.')

    @staticmethod
    def _photo(image, size=(480, 310)):
        copy = image.copy()
        copy.thumbnail(size)
        return ImageTk.PhotoImage(copy)

    def _show_source(self):
        if self.source is None:
            return
        self.source_photo = self._photo(self.source)
        self.source_preview.configure(image=self.source_photo, text='')
        self._set_dimensions()
        self.result_path = None
        self.result_photo = None
        self.result_preview.configure(image='', text='Aggiorna anteprima per vedere il risultato')
        self.apply_button.configure(state='disabled')

    def choose_source(self):
        if self.running:
            return
        path = filedialog.askopenfilename(parent=self.window, filetypes=[('Immagini', '*.png *.jpg *.jpeg *.webp *.bmp')])
        if not path:
            return
        try:
            with Image.open(path) as image:
                self.source = image.convert('RGBA').copy()
            self.source_path = path
            self.source_name.set(Path(path).name)
            self._show_source()
        except Exception as error:
            messagebox.showerror('Immagine', str(error), parent=self.window)

    def use_document(self):
        if self.running:
            return
        if self.studio.doc is None:
            self.status.set('Apri un’immagine nell’editor oppure scegli un file.')
            return
        self.source = self.studio.doc.composite().convert('RGBA').copy()
        self.source_path = None
        self.source_name.set('Copia della composizione aperta — originale invariato')
        self._show_source()

    def _settings(self):
        settings = dict(self.defaults)
        settings.update(
            prompt=self.prompt.get('1.0', 'end').strip(),
            strength=float(self.strength.get()),
            control_strength=float(self.control_strength.get()),
            width=int(self.width.get()), height=int(self.height.get()), seed=int(self.seed.get()),
            preserve_alpha=bool(self.preserve_alpha.get()),
        )
        if self.lcm.get():
            settings.update(steps=6, cfg=1, sampling_method='lcm')
        else:
            settings.update(steps=20, cfg=7, sampling_method='euler')
            settings['lcm_lora'] = ''
        return settings

    def _preflight(self, settings):
        missing = []
        for key, label in (('executable', 'sd-cli.exe'), ('model', 'modello SD 1.5'), ('control_net', 'ControlNet')):
            path = settings.get(key)
            if not path or not Path(path).is_file():
                missing.append(label)
        if self.lcm.get():
            path = settings.get('lcm_lora')
            if not path or not Path(path).is_file():
                missing.append('LoRA LCM')
        if missing:
            raise ValueError('Componenti locali mancanti: ' + ', '.join(missing) + '. Controlla la configurazione del generatore. Nessun file viene scaricato automaticamente.')

    def start(self):
        if self.running:
            return
        if self.source is None:
            self.status.set('Scegli prima un’immagine o usa la composizione aperta.')
            return
        try:
            settings = self._settings()
            if not settings['prompt']:
                raise ValueError('Scrivi una descrizione della modifica.')
            if min(settings['width'], settings['height']) <= 0 or max(settings['width'], settings['height']) > 512:
                raise ValueError('Le dimensioni dell’anteprima devono essere positive e non superare 512 px.')
            self._preflight(settings)
        except Exception as error:
            self.status.set(str(error))
            return
        source = self.source.copy().convert('RGBA')
        self.stop.clear()
        self.running = True
        self.preview_button.configure(state='disabled')
        self.apply_button.configure(state='disabled')
        self.cancel_button.configure(state='normal')
        self.progress.start(12)
        self.status.set('Avvio modifica guidata…')

        def worker():
            try:
                from structural_edit_backend import generate_edit
                result = generate_edit(settings, source, self.stop, lambda message: self.events.put(('progress', str(message))))
                self.events.put(('done', result))
            except Exception as error:
                self.events.put(('error', error))
            finally:
                source.close()

        threading.Thread(target=worker, daemon=True).start()

    def cancel(self):
        if self.running:
            self.stop.set()
            self.status.set('Interruzione richiesta…')

    def poll(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == 'progress':
                    self.status.set(value)
                    match = re.search(r'\((\d{1,3})%\)$', value)
                    if match:
                        self.progress.stop()
                        self.progress.configure(mode='determinate', maximum=100,
                                                value=min(99, int(match.group(1))))
                    else:
                        self.progress.configure(mode='indeterminate')
                        self.progress.start(12)
                else:
                    self.running = False
                    self.progress.stop()
                    self.preview_button.configure(state='normal')
                    self.cancel_button.configure(state='disabled')
                    if kind == 'done':
                        self.progress.configure(mode='determinate', maximum=100, value=100)
                        self.result_path = Path(value)
                        with Image.open(self.result_path) as image:
                            self.result_photo = self._photo(image.convert('RGBA'))
                        self.result_preview.configure(image=self.result_photo, text='')
                        self.apply_button.configure(state='normal')
                        self.status.set(f'Anteprima pronta: {self.result_path.name}')
                    else:
                        self.progress.configure(mode='indeterminate', value=0)
                        self.status.set(str(value))
        except queue.Empty:
            pass
        if self.window.winfo_exists():
            self.window.after(100, self.poll)

    def apply_result(self):
        if self.running or not self.result_path:
            return
        if self.studio.doc is None and self.source_path and Path(self.source_path).is_file():
            self.studio.open(self.source_path)
        if self.studio.doc is None:
            self.status.set('Apri l’immagine di partenza nell’editor prima di aggiungere il risultato come livello.')
            return
        try:
            from editor import Layer
            with Image.open(self.result_path) as image:
                pixels = image.convert('RGBA').copy()
            self.studio.doc.checkpoint()
            self.studio.doc.layers.insert(self.studio.doc.active, Layer('Modifica ControlNet', pixels))
            self.studio.doc.changed()
            self.studio.doc.selection = None
            self.studio.ai_mask = self.studio.ai_layer = None
            self.studio.auto_selection = False
            self.studio.preview_ai.set(False)
            self.studio.layers_deselected = False
            self.studio.selected_layer_ids = {self.studio.doc.layer.identity}
            self.studio.refresh_layers()
            self.studio.fit()
            self.studio.status.set('Aggiunta anteprima come nuovo livello. Ctrl+Z per annullare.')
            self.close()
        except Exception as error:
            messagebox.showerror('Aggiungi livello', str(error), parent=self.window)

    def close(self):
        if self.running:
            self.cancel()
            return
        try:
            self.window.grab_release()
        except tk.TclError:
            pass
        self.source_photo = None
        self.result_photo = None
        self.window.destroy()
