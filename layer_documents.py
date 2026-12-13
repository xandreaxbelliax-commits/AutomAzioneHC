"""Open selected layers together in a new document, keeping the source intact."""
from dataclasses import replace
from pathlib import Path
import subprocess,sys,uuid
import tkinter as tk
from editor import Document,MAX_PIXELS
from app_paths import cache_dir
from localization import tr

LAYER_TRANSFORM_COMMANDS=[('Rifletti orizzontale','flip_horizontal'),('Rifletti verticale','flip_vertical'),
                          ('Ruota 90° orario','rotate_cw'),('Ruota 90° antiorario','rotate_ccw')]

def _new_window_command(project_path):
    project_path=str(project_path)
    if getattr(sys,'frozen',False):
        return [sys.executable,'--nuovo-documento',project_path]
    executable=Path(sys.executable).with_name('pythonw.exe')
    if not executable.exists():executable=Path(sys.executable)
    return [str(executable),str(Path(__file__).with_name('app.py')),'--nuovo-documento',project_path]

def document_from_layers(document,indices,masks):
    indices=sorted(set(indices))
    if not indices:raise ValueError('Seleziona almeno un livello.')
    layers=[document.layers[index] for index in indices]
    left=min(layer.x for layer in layers);top=min(layer.y for layer in layers)
    right=max(layer.x+layer.pixels.width for layer in layers);bottom=max(layer.y+layer.pixels.height for layer in layers)
    if (right-left)*(bottom-top)>MAX_PIXELS:raise ValueError('Il nuovo documento supera 320 megapixel.')
    result=Document(layers[0].pixels);result.size=(right-left,bottom-top)
    result.layers=[replace(layer,pixels=layer.pixels.copy(),x=layer.x-left,y=layer.y-top,identity=uuid.uuid4().hex) for layer in layers]
    result.active=indices.index(document.active) if document.active in indices else len(indices)-1
    result.selection_maps={}
    for original,copy in zip(layers,result.layers):
        mask=masks.get(original.identity)
        if mask is not None:result.selection_maps[copy.identity]=mask.crop((left,top,right,bottom))
    result.selection=document.selection.crop((left,top,right,bottom)) if document.selection is not None else None
    return result

class LayerDocumentsUI:
    def layer_context_menu(self,event,identity_override=None,video_indices=None):
        if self.doc is None or self.busy:return 'break'
        if identity_override is None:
            row=self.layer_list.nearest(event.y);box=self.layer_list.bbox(row)
            if box is None or not box[1]<=event.y<box[1]+box[3] or row>=len(self.layer_rows):return 'break'
            identity=self.doc.layers[self.layer_rows[row]].identity
        else:
            identity=str(identity_override)
            layer_index=next((index for index,layer in enumerate(self.doc.layers)
                              if layer.identity==identity),None)
            if layer_index is None:return 'break'
            try:row=self.layer_rows.index(layer_index)
            except ValueError:return 'break'
        self.sync_independent_selection()
        if identity not in self.selected_layer_ids:self.selected_layer_ids={identity}
        self.doc.active=self.layer_rows[row];self.layers_deselected=False
        self.sync_independent_selection();self.refresh_layer_selection();self.render()
        indices=self.selected_layer_indices()
        video_indices=tuple(sorted(set(video_indices))) if video_indices is not None else None
        selected_count=len(video_indices) if video_indices is not None else len(indices)
        menu=tk.Menu(self.root,tearoff=False)
        if video_indices is None:
            menu.add_command(label='Apri in una nuova scheda',command=self.open_layers_in_tab)
            menu.add_command(label=tr('Opzioni livello…'),command=self.open_layer_styles_panel)
            menu.add_command(label=tr('Copia stili livello'),command=self.copy_layer_styles)
            menu.add_command(label=tr('Incolla stili livello'),command=self.paste_layer_styles,
                             state='normal' if getattr(self,'layer_style_clipboard',None) is not None else 'disabled')
            menu.add_command(label=tr('Rimuovi stili livello'),command=self.clear_selected_layer_styles,
                             state='normal' if any(getattr(layer,'effects',{}) for layer in self.doc.layers
                                                   if layer.identity in self.selected_layer_ids) else 'disabled')
            menu.add_separator()
            menu.add_command(label='Rinomina livello attivo',command=self.rename_layer)
        else:
            menu.add_command(label='Apri i frame selezionati come livelli',
                             command=lambda:self.open_video_frames_as_layers(video_indices))
            menu.add_command(label='Copia frame selezionati',command=self.copy_layers)
            menu.add_command(label='Duplica frame selezionati',command=self.duplicate_video_frames)
            menu.add_command(label='Attiva/disattiva frame selezionati',command=self.toggle_video_selected)
            menu.add_command(label='Elimina frame selezionati',command=self.delete_video_selected)
            menu.add_separator()
        transform_menu=tk.Menu(menu,tearoff=False)
        for label,operation in LAYER_TRANSFORM_COMMANDS:
            transform_menu.add_command(label=label,command=lambda value=operation:self.transform_layers(value))
        menu.add_cascade(label='Trasforma frame selezionati' if video_indices is not None else
                         'Trasforma livelli selezionati',menu=transform_menu)
        if video_indices is not None:
            if selected_count>1:
                menu.add_command(label='Unisci i frame selezionati in una nuova scheda',
                                 command=lambda:self.open_video_frames_as_layers(video_indices,merge=True))
            else:
                row=self.video_row_by_index.get(video_indices[0])
                if row is not None and row>0:
                    menu.add_command(label='Unisci con il frame precedente in una nuova scheda',
                        command=lambda:self.open_video_frames_as_layers(
                            (self.video_rows[row-1],video_indices[0]),merge=True))
                if row is not None and row+1<len(self.video_rows):
                    menu.add_command(label='Unisci con il frame successivo in una nuova scheda',
                        command=lambda:self.open_video_frames_as_layers(
                            (video_indices[0],self.video_rows[row+1]),merge=True))
        elif selected_count>1:
            menu.add_command(label='Unisci livelli selezionati',command=self.merge_selected)
        elif selected_count==1:
            layer_index=indices[0]
            menu.add_command(label='Unisci al livello sopra',command=self.merge_up,
                             state='normal' if layer_index<len(self.doc.layers)-1 else 'disabled')
            menu.add_command(label='Unisci al livello sotto',command=self.merge_down,
                             state='normal' if layer_index>0 else 'disabled')
        if video_indices is None:
            menu.add_separator();menu.add_command(label='Duplica livello/i',command=self.duplicate_layer)
        if hasattr(self,'layer_popup'):self.layer_popup.destroy()
        self.layer_popup=menu
        try:menu.tk_popup(event.x_root,event.y_root)
        finally:menu.grab_release()
        return 'break'

    def over_document_bar(self,event):
        bar=self.document_tabs.bar
        if not bar.winfo_viewable():return False
        return bar.winfo_rootx()<=event.x_root<bar.winfo_rootx()+bar.winfo_width() and bar.winfo_rooty()<=event.y_root<bar.winfo_rooty()+bar.winfo_height()

    def open_layers_in_tab(self,new_window=False):
        if self.doc is None or self.busy or not self.finish_selection():return
        if self.free_transform_state is not None:
            self.status.set('Applica o annulla prima la trasformazione.');return
        self.sync_independent_selection()
        try:document=document_from_layers(self.doc,self.selected_layer_indices(),self.selection_maps)
        except ValueError as error:self.status.set(str(error));return
        name=document.layer.name if len(document.layers)==1 else f'Livelli selezionati ({len(document.layers)})'
        if new_window:
            folder=cache_dir()/'document_windows'/uuid.uuid4().hex
            folder.mkdir(parents=True);path=folder/'Livelli selezionati.scontorno'
            try:
                document.save(path)
                subprocess.Popen(_new_window_command(path),cwd=str(Path(__file__).resolve().parent),creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            except OSError as error:self.status.set('Impossibile aprire la finestra: '+str(error));return
            self.status.set('Livelli aperti insieme in una nuova finestra.');return
        def create():
            self.doc=document;self.path=None;self.selection_maps=document.selection_maps.copy()
            self.selection_owner=(id(document),document.layer.identity);self.selected_layer_ids={layer.identity for layer in document.layers}
            self.layers_deselected=False;self.auto_selection=False;self.ai_mask=self.ai_layer=None
            self.preview_ai.set(False);self.only_selected.set(False);self.refresh_layers();self.fit();return True
        if self.document_tabs.open_one(None,create,new=True):
            self.document_tabs.records[self.document_tabs.active]['name']=name
            self.document_tabs.refresh();self.item_panels.select(self.panel_tabs['Livelli'])
            self.status.set(f'Aperti {len(document.layers)} livelli insieme in una nuova scheda.')
