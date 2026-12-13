"""Layer effects editor inspired by PhotoCraft's effect list and preview dialog."""
import copy
import math
from dataclasses import replace
import tkinter as tk
from tkinter import ttk
import color_picker as colorchooser

from layer_styles import EFFECT_DEFAULTS, EFFECT_KEYS, normalize_layer_effects
from localization import tr


EFFECT_LABELS = {
    'drop_shadow': 'Ombra esterna', 'inner_shadow': 'Ombra interna',
    'outer_glow': 'Bagliore esterno', 'inner_glow': 'Bagliore interno',
    'bevel': 'Smusso e rilievo', 'satin': 'Raso',
    'color_overlay': 'Sovrapposizione colore',
    'gradient_overlay': 'Sovrapposizione gradiente',
    'pattern_overlay': 'Sovrapposizione pattern', 'stroke': 'Contorno',
}
FIELD_LABELS = {
    'color': 'Colore', 'end_color': 'Colore finale', 'highlight_color': 'Colore luce',
    'shadow_color': 'Colore ombra', 'opacity': 'Opacità (%)', 'size': 'Dimensione (px)',
    'distance': 'Distanza (px)', 'angle': 'Angolo (°)', 'spread': 'Diffusione (%)',
    'depth': 'Profondità (%)', 'scale': 'Scala (%)', 'position': 'Posizione', 'pattern': 'Motivo',
}
EFFECT_FIELDS = {
    'drop_shadow': ('color', 'opacity', 'size', 'distance', 'angle', 'spread'),
    'inner_shadow': ('color', 'opacity', 'size', 'distance', 'angle', 'spread'),
    'outer_glow': ('color', 'opacity', 'size', 'spread'),
    'inner_glow': ('color', 'opacity', 'size', 'spread'),
    'bevel': ('opacity', 'size', 'depth', 'angle', 'highlight_color', 'shadow_color'),
    'satin': ('color', 'opacity', 'size', 'distance', 'angle'),
    'color_overlay': ('color', 'opacity'),
    'gradient_overlay': ('color', 'end_color', 'opacity', 'angle'),
    'pattern_overlay': ('pattern', 'color', 'end_color', 'opacity', 'scale', 'angle'),
    'stroke': ('color', 'opacity', 'size', 'position'),
}
PATTERN_LABELS = {'stripes': 'Righe', 'dots': 'Punti', 'checker': 'Scacchi'}
POSITION_LABELS = {'inside': 'Interno', 'center': 'Centro', 'outside': 'Esterno'}


class AngleDial(tk.Canvas):
    """Circular layer-effect angle control, paired with a numeric field."""

    def __init__(self, parent, variable, size=64):
        super().__init__(parent, width=size, height=size, background='#282c33',
                         highlightthickness=0, cursor='hand2')
        self.variable = variable
        self.variable.trace_add('write', lambda *_args: self.redraw())
        self.bind('<Configure>', lambda _event: self.redraw())
        self.bind('<Button-1>', self._set_from_pointer)
        self.bind('<B1-Motion>', self._set_from_pointer)
        self.redraw()

    def _set_from_pointer(self, event):
        self.set_angle_from_point(event.x, event.y,
                                  max(1, self.winfo_width()), max(1, self.winfo_height()))

    def set_angle_from_point(self, x, y, width, height):
        width, height = max(1, width), max(1, height)
        x, y = x - width / 2, y - height / 2
        if math.hypot(x, y) < 4:
            return
        self.variable.set(str(round(math.degrees(math.atan2(y, x)) % 360)))

    def redraw(self):
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        self.delete('all')
        width, height = max(1, self.winfo_width()), max(1, self.winfo_height())
        cx, cy = width / 2, height / 2
        radius = max(8, min(width, height) / 2 - 7)
        self.create_oval(cx-radius, cy-radius, cx+radius, cy+radius,
                         fill='#1d2229', outline='#697681', width=1)
        for degree in range(0, 360, 45):
            angle = math.radians(degree)
            inner = radius - (5 if degree % 90 == 0 else 3)
            self.create_line(cx + math.cos(angle) * inner,
                             cy + math.sin(angle) * inner,
                             cx + math.cos(angle) * radius,
                             cy + math.sin(angle) * radius,
                             fill='#89959e', width=1)
        try:
            angle = math.radians(float(self.variable.get()) % 360)
        except (TypeError, ValueError):
            angle = 0.0
        tip = radius - 7
        self.create_line(cx, cy, cx + math.cos(angle) * tip,
                         cy + math.sin(angle) * tip, fill='#42d7ff', width=2)
        self.create_oval(cx-3, cy-3, cx+3, cy+3, fill='#e7faff', outline='#42d7ff')


class LayerStylesUI:
    def build_layer_styles_panel(self, panel):
        self.layer_style_target_id = None
        self.layer_style_dialog = None
        self.layer_style_clipboard = None
        self.layer_style_document_preview = None
        self._layer_style_document = None
        self.layer_style_layer_name = tk.StringVar(master=self.root, value='')
        self.layer_style_summary = tk.StringVar(master=self.root, value='')
        ttk.Label(panel, text=tr('Stili livello'), font=('Segoe UI', 10, 'bold')).pack(anchor='w')
        ttk.Label(panel, text=tr('Applica ombre, bagliori, contorni e sovrapposizioni senza modificare i pixel.'),
                  wraplength=275).pack(anchor='w', pady=(3, 8))
        ttk.Label(panel, text=tr('Livello selezionato'), font=('Segoe UI', 9, 'bold')).pack(anchor='w')
        ttk.Label(panel, textvariable=self.layer_style_layer_name, wraplength=275).pack(anchor='w', pady=(1, 8))
        transfer = ttk.Frame(panel)
        transfer.pack(fill='x', pady=(0, 3))
        transfer.columnconfigure(0, weight=1)
        transfer.columnconfigure(1, weight=1)
        self.layer_style_copy_button = self.button(
            transfer, tr('Copia stili livello'), self.copy_layer_styles)
        self.layer_style_copy_button.grid(row=0, column=0, sticky='ew', padx=(0, 3))
        self.layer_style_paste_button = self.button(
            transfer, tr('Incolla stili livello'), self.paste_layer_styles)
        self.layer_style_paste_button.grid(row=0, column=1, sticky='ew')
        self.button(panel, tr('Apri opzioni livello…'), self.open_layer_styles_dialog).pack(fill='x', pady=2)
        ttk.Label(panel, textvariable=self.layer_style_summary, wraplength=275,
                  justify='left').pack(anchor='w', pady=(6, 8))
        self.button(panel, tr('Rimuovi tutti gli stili'), self.remove_layer_styles_from_panel).pack(fill='x', pady=2)
        self.sync_layer_styles_panel()

    def sync_layer_styles_panel(self):
        if not hasattr(self, 'layer_style_layer_name'):
            return
        if self.doc is None:
            self.layer_style_target_id = None
            self.layer_style_layer_name.set(tr('Nessun livello selezionato.'))
            self.layer_style_summary.set(tr('Seleziona un livello per configurare gli effetti.'))
            self._sync_layer_style_transfer_buttons()
            return
        layer = self.doc.layer
        self.layer_style_target_id = layer.identity
        self.layer_style_layer_name.set(layer.name)
        effects = normalize_layer_effects(getattr(layer, 'effects', {}))
        names = [tr(EFFECT_LABELS[key]) for key in EFFECT_KEYS if key in effects]
        self.layer_style_summary.set(
            tr('Nessun effetto attivo.') if not names else tr('Effetti attivi:') + '\n' + '\n'.join('• ' + name for name in names))
        self._sync_layer_style_transfer_buttons()

    def _sync_layer_style_transfer_buttons(self):
        if not hasattr(self, 'layer_style_copy_button'):
            return
        self.layer_style_copy_button.configure(state='normal' if self.doc is not None else 'disabled')
        self.layer_style_paste_button.configure(
            state='normal' if self.doc is not None and self.layer_style_clipboard is not None else 'disabled')

    def _build_layer_style_field(self, parent, effect, field, variables, color_buttons, owner):
        row = ttk.Frame(parent)
        row.pack(fill='x', pady=3)
        ttk.Label(row, text=tr(FIELD_LABELS[field])).pack(side='left', anchor='w')
        if field in ('color', 'end_color', 'highlight_color', 'shadow_color'):
            value = tk.StringVar(master=owner, value=EFFECT_DEFAULTS[effect][field])
            button = tk.Button(
                row, text='', width=9, height=1, background=value.get(),
                activebackground=value.get(), relief='flat', bd=0,
                highlightthickness=1, highlightbackground='#818b95',
                highlightcolor='#42d7ff', takefocus=True,
                command=lambda e=effect, f=field, v=value:
                    self.choose_layer_style_color(e, f, v))
            button.pack(side='right')
            value.trace_add('write', lambda *_args, b=button, v=value:
                            b.configure(background=v.get(), activebackground=v.get()))
            variables[effect][field] = value
            color_buttons[(effect, field)] = button
            return
        if field == 'pattern':
            value = tk.StringVar(master=owner, value=PATTERN_LABELS['stripes'])
            ttk.Combobox(row, textvariable=value, state='readonly', width=12,
                         values=tuple(PATTERN_LABELS.values())).pack(side='right')
            variables[effect][field] = value
            return
        if field == 'position':
            value = tk.StringVar(master=owner, value=tr(POSITION_LABELS['outside']))
            choices = ttk.Frame(row)
            choices.pack(side='right', fill='x', expand=True, padx=(8, 0))
            for label in POSITION_LABELS.values():
                ttk.Radiobutton(choices, text=tr(label), value=tr(label),
                                variable=value).pack(side='left', padx=(0, 7))
            variables[effect][field] = value
            return
        if field == 'angle':
            value = tk.StringVar(master=owner, value=str(EFFECT_DEFAULTS[effect][field]))
            control = ttk.Frame(row)
            control.pack(side='right', fill='x', expand=True, padx=(10, 0))
            dial = AngleDial(control, value)
            dial.pack(side='left', padx=(0, 8))
            ttk.Spinbox(control, from_=-360, to=360, increment=1,
                        textvariable=value, width=7, justify='right').pack(side='left')
            variables[effect][field] = value
            self.layer_style_angle_dials[effect] = dial
            return
        limits = {'opacity': (0, 100), 'spread': (0, 100), 'depth': (0, 100),
                  'size': (0, 100), 'scale': (1, 100), 'distance': (-100, 100), 'angle': (-360, 360)}
        low, high = limits[field]
        value = tk.StringVar(master=owner, value=str(EFFECT_DEFAULTS[effect][field]))
        control = ttk.Frame(row)
        control.pack(side='right', fill='x', expand=True, padx=(10, 0))
        scale_value = tk.DoubleVar(master=owner, value=float(EFFECT_DEFAULTS[effect][field]))
        syncing = {'active': False}

        def update_entry(raw, variable=value, state=syncing):
            if state['active']:
                return
            try:
                number = round(float(raw))
            except (TypeError, ValueError):
                return
            state['active'] = True
            variable.set(str(number))
            state['active'] = False
            self.schedule_layer_style_preview()

        def update_scale(*_args, variable=value, scale=scale_value, state=syncing,
                         minimum=low, maximum=high):
            if state['active']:
                return
            try:
                number = float(variable.get())
            except (TypeError, ValueError):
                return
            state['active'] = True
            scale.set(max(minimum, min(maximum, number)))
            state['active'] = False

        ttk.Scale(control, from_=low, to=high, variable=scale_value,
                  command=update_entry).pack(side='left', fill='x', expand=True)
        ttk.Spinbox(control, from_=low, to=high, increment=1, textvariable=value,
                    width=7, justify='right').pack(side='right', padx=(8, 0))
        value.trace_add('write', update_scale)
        variables[effect][field] = value

    def choose_layer_style_color(self, effect, field, variable=None):
        variable = variable or self.layer_style_values[effect][field]
        parent = self.layer_style_dialog or self.root
        selected = colorchooser.askcolor(color=variable.get(), parent=parent,
                                         title=tr(FIELD_LABELS[field]))[1]
        if not selected:
            return
        variable.set(selected.upper())
        button = self.layer_style_color_buttons.get((effect, field))
        if button is not None:
            button.configure(background=selected.upper(), activebackground=selected.upper())

    def open_layer_styles_dialog(self):
        if self.doc is None:
            self.status.set(tr('Seleziona un livello per modificarne gli stili.'))
            return
        if self.layer_style_dialog is not None and self.layer_style_dialog.winfo_exists():
            self.layer_style_dialog.deiconify()
            self.layer_style_dialog.lift()
            return

        self._layer_style_target = self.doc.layer.identity
        self._layer_style_document = self.doc
        self.layer_style_document_preview = None
        current = normalize_layer_effects(getattr(self.doc.layer, 'effects', {}))
        dialog = tk.Toplevel(self.root)
        self.layer_style_dialog = dialog
        dialog.title(tr('Opzioni livello') + ' — ' + self.doc.layer.name)
        dialog.transient(self.root)
        dialog.minsize(760, 540)
        dialog.geometry('880x620')
        dialog.protocol('WM_DELETE_WINDOW', self.cancel_layer_styles_dialog)
        dialog.grab_set()

        self.layer_style_enabled = {}
        self.layer_style_values = {key: {} for key in EFFECT_KEYS}
        self.layer_style_color_buttons = {}
        self.layer_style_angle_dials = {}
        self.layer_style_pages = {}
        self.layer_style_preview_job = None

        body = ttk.Frame(dialog, padding=10)
        body.pack(fill='both', expand=True)
        ttk.Label(body, text=tr('Stili livello'), font=('Segoe UI', 12, 'bold')).pack(anchor='w')
        ttk.Label(body, text=tr('L’anteprima aggiorna il foglio. Applica o OK confermano; Annulla ripristina.'),
                  wraplength=820).pack(anchor='w', pady=(2, 8))

        columns = ttk.Frame(body)
        columns.pack(fill='both', expand=True)
        columns.columnconfigure(0, minsize=215)
        columns.columnconfigure(1, weight=1)
        columns.rowconfigure(0, weight=1)

        effects_box = ttk.LabelFrame(columns, text=tr('Effetti'), padding=7)
        effects_box.grid(row=0, column=0, sticky='nsew', padx=(0, 8))
        self.layer_style_effect_list = ttk.Frame(effects_box)
        self.layer_style_effect_list.pack(fill='y', expand=True)

        settings_box = ttk.LabelFrame(columns, text=tr('Impostazioni'), padding=8)
        settings_box.grid(row=0, column=1, sticky='nsew')
        self.layer_style_settings_host = ttk.Frame(settings_box)
        self.layer_style_settings_host.pack(fill='both', expand=True)
        self.layer_style_current_effect_var = tk.StringVar(master=dialog, value=EFFECT_KEYS[0])

        for key in EFFECT_KEYS:
            config = dict(EFFECT_DEFAULTS[key])
            config.update(current.get(key, {}))
            enabled = tk.BooleanVar(master=dialog, value=key in current)
            self.layer_style_enabled[key] = enabled
            row = ttk.Frame(self.layer_style_effect_list)
            row.pack(fill='x', pady=1)
            ttk.Checkbutton(row, variable=enabled, command=lambda item=key: self._toggle_layer_style_effect(item)).pack(side='left')
            ttk.Radiobutton(row, text=tr(EFFECT_LABELS[key]),
                            variable=self.layer_style_current_effect_var, value=key,
                            command=lambda item=key: self.show_layer_style_page(item)).pack(
                                side='left', fill='x', expand=True, anchor='w')

            page = ttk.LabelFrame(self.layer_style_settings_host, text=tr(EFFECT_LABELS[key]), padding=7)
            self.layer_style_pages[key] = page
            for field in EFFECT_FIELDS[key]:
                self._build_layer_style_field(page, key, field, self.layer_style_values,
                                              self.layer_style_color_buttons, dialog)
            for field, variable in self.layer_style_values[key].items():
                value = config[field]
                if field == 'pattern':
                    value = PATTERN_LABELS.get(value, 'Righe')
                elif field == 'position':
                    value = tr(POSITION_LABELS.get(value, 'Esterno'))
                variable.set(value)
                variable.trace_add('write', lambda *_args: self.schedule_layer_style_preview())
                button = self.layer_style_color_buttons.get((key, field))
                if button is not None:
                    button.configure(background=value, activebackground=value)

        actions = ttk.Frame(body)
        actions.pack(fill='x', pady=(8, 0))
        ttk.Label(actions, textvariable=self.layer_style_layer_name).pack(side='left', anchor='w')
        ttk.Button(actions, text=tr('Annulla'), command=self.cancel_layer_styles_dialog).pack(side='right', padx=(6, 0))
        ttk.Button(actions, text=tr('OK'), command=self.accept_layer_styles_dialog).pack(side='right')
        ttk.Button(actions, text=tr('Applica'), command=self.apply_layer_styles_dialog).pack(side='right', padx=(0, 6))
        self.show_layer_style_page(next(iter(EFFECT_KEYS)))
        dialog.after_idle(self.update_layer_style_preview)

    def show_layer_style_page(self, effect):
        for page in self.layer_style_pages.values():
            page.pack_forget()
        self.layer_style_pages[effect].pack(fill='x', anchor='nw')
        self.layer_style_current_effect = effect
        self.layer_style_current_effect_var.set(effect)
        self.schedule_layer_style_preview()

    def _toggle_layer_style_effect(self, effect):
        self.show_layer_style_page(effect)

    def _collect_layer_style_effects(self):
        result = {}
        pattern_from_label = {label: key for key, label in PATTERN_LABELS.items()}
        position_from_label = {tr(label): key for key, label in POSITION_LABELS.items()}
        for key in EFFECT_KEYS:
            if not self.layer_style_enabled[key].get():
                continue
            config = dict(EFFECT_DEFAULTS[key])
            for field, variable in self.layer_style_values[key].items():
                value = variable.get()
                if field == 'pattern':
                    value = pattern_from_label.get(value, 'stripes')
                elif field == 'position':
                    value = position_from_label.get(value, 'outside')
                config[field] = value
            config['enabled'] = True
            result[key] = config
        return normalize_layer_effects(result)

    def schedule_layer_style_preview(self):
        if not getattr(self, 'layer_style_dialog', None):
            return
        if self.layer_style_preview_job is not None:
            try:
                self.layer_style_dialog.after_cancel(self.layer_style_preview_job)
            except tk.TclError:
                pass
        self.layer_style_preview_job = self.layer_style_dialog.after(140, self.update_layer_style_preview)

    def layer_style_canvas_preview(self):
        preview = self.layer_style_document_preview
        if preview is None or preview[0] is not self.doc:
            return None
        if getattr(getattr(self, 'view', None), 'get', lambda: '')() in ('Maschera', 'Maschera IA'):
            return None
        return preview[1]

    def update_layer_style_preview(self):
        self.layer_style_preview_job = None
        document = self._layer_style_document
        layer = next((item for item in document.layers
                      if item.identity == self._layer_style_target), None) if document is not None else None
        if layer is None:
            self.layer_style_document_preview = None
            return
        index = next(i for i, item in enumerate(document.layers) if item.identity == self._layer_style_target)
        snapshot = document.snapshot_for_composition()
        snapshot.layers[index] = replace(layer, effects=self._collect_layer_style_effects())
        if getattr(self, 'only_selected', None) is not None and self.only_selected.get():
            indices = self.selected_layer_indices() if hasattr(self, 'selected_layer_indices') else [index]
            selected = set(indices or [index])
            snapshot.layers = [item for i, item in enumerate(snapshot.layers) if i in selected]
        self.layer_style_document_preview = (document, snapshot.composite())
        if self.doc is document:
            self.render()

    def apply_layer_styles_dialog(self):
        if self.layer_style_dialog is None:
            return
        self._commit_layer_styles(self._collect_layer_style_effects(), self._layer_style_target)

    def accept_layer_styles_dialog(self):
        self.apply_layer_styles_dialog()
        self.cancel_layer_styles_dialog()

    def cancel_layer_styles_dialog(self):
        dialog = self.layer_style_dialog
        if self.layer_style_preview_job is not None and dialog is not None:
            try:
                dialog.after_cancel(self.layer_style_preview_job)
            except tk.TclError:
                pass
        self.layer_style_preview_job = None
        self.layer_style_dialog = None
        self.layer_style_document_preview = None
        self._layer_style_document = None
        if dialog is not None:
            try:
                dialog.grab_release()
                dialog.destroy()
            except tk.TclError:
                pass
        if self.doc is not None:
            self.render()

    def apply_layer_styles_from_panel(self):
        self._commit_layer_styles(self._collect_layer_style_effects())

    def remove_layer_styles_from_panel(self):
        if self.doc is None:
            return
        self._commit_layer_styles({})

    def _commit_layer_styles(self, effects, target_id=None):
        if self.doc is None or self.busy:
            return
        document = self.doc
        target_id = target_id or self.layer_style_target_id
        index = next((i for i, layer in enumerate(document.layers)
                      if layer.identity == target_id), None)
        if index is None:
            return
        layer = document.layers[index]
        previous = normalize_layer_effects(getattr(layer, 'effects', {}))
        effects = normalize_layer_effects(effects)
        if previous == effects:
            return

        def apply():
            document.checkpoint()
            layer.effects = copy.deepcopy(effects)
            document.changed(composition=True)
            return True

        result = self.action(apply, tr('Stili livello applicati. Ctrl+Z annulla.'))
        if result:
            self.sync_layer_styles_panel()

    def copy_layer_styles(self):
        if self.doc is None:
            return
        self.layer_style_clipboard = copy.deepcopy(normalize_layer_effects(self.doc.layer.effects))
        if hasattr(self, 'status'):
            self.status.set(tr('Stili livello copiati.'))
        self._sync_layer_style_transfer_buttons()

    def paste_layer_styles(self):
        if self.doc is None or self.busy or self.layer_style_clipboard is None:
            return
        indices = self.selected_layer_indices() if hasattr(self, 'selected_layer_indices') else [self.doc.active]
        indices = sorted(set(indices or [self.doc.active]))
        effects = copy.deepcopy(self.layer_style_clipboard)
        targets = [self.doc.layers[index] for index in indices]
        if all(normalize_layer_effects(layer.effects) == effects for layer in targets):
            return

        def apply():
            self.doc.checkpoint()
            for layer in targets:
                layer.effects = copy.deepcopy(effects)
            self.doc.changed(composition=True)
            return True

        result = self.action(apply, tr('Stili livello incollati.'))
        if result:
            self.sync_layer_styles_panel()
        else:
            self._sync_layer_style_transfer_buttons()

    def clear_selected_layer_styles(self):
        if self.doc is None or self.busy:
            return
        indices = self.selected_layer_indices() if hasattr(self, 'selected_layer_indices') else [self.doc.active]
        targets = [self.doc.layers[index] for index in sorted(set(indices or [self.doc.active]))]
        if not any(getattr(layer, 'effects', {}) for layer in targets):
            return

        def apply():
            self.doc.checkpoint()
            for layer in targets:
                layer.effects = {}
            self.doc.changed(composition=True)
            return True

        result = self.action(apply, tr('Stili livello rimossi.'))
        if result:
            self.sync_layer_styles_panel()

    def open_layer_styles_panel(self):
        if self.doc is None:
            self.status.set(tr('Seleziona un livello per modificarne gli stili.'))
            return
        if hasattr(self, 'select_panel'):
            self.select_panel('Stili')
        self.sync_layer_styles_panel()
        self.open_layer_styles_dialog()
