"""Open selected layers together in a new document, keeping the source intact."""
from dataclasses import replace
from pathlib import Path
import subprocess,sys,uuid
import tkinter as tk
from editor import Document,MAX_PIXELS
from app_paths import cache_dir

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
    def layer_context_menu(self,event):
        if self.doc is None or self.busy:return 'break'
        row=self.layer_list.nearest(event.y);box=self.layer_list.bbox(row)
        if box is None or not box[1]<=event.y<box[1]+box[3] or row>=len(self.layer_rows):return 'break'
        identity=self.doc.layers[self.layer_rows[row]].identity
        self.sync_independent_selection()
        if identity not in self.selected_layer_ids:self.selected_layer_ids={identity}
        self.doc.active=self.layer_rows[row];self.layers_deselected=False
        self.sync_independent_selection();self.refresh_layer_selection();self.render()
        menu=tk.Menu(self.root,tearoff=False)
        menu.add_command(label='Apri in una nuova scheda',command=self.open_layers_in_tab)
        menu.add_command(label='Apri in una nuova finestra',command=lambda:self.open_layers_in_tab(new_window=True))
        menu.add_separator();menu.add_command(label='Duplica livelli',command=self.duplicate_layer)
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
            executable=Path(sys.executable).with_name('pythonw.exe')
            if not executable.exists():executable=Path(sys.executable)
            try:
                document.save(path)
                subprocess.Popen([str(executable),str(Path(__file__).with_name('app.py')),'--nuovo-documento',str(path)],cwd=str(Path(__file__).resolve().parent),creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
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
