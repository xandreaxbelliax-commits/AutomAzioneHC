"""Session edit history with restorable states and a modeless history panel."""
from dataclasses import replace
import tkinter as tk
from tkinter import ttk,simpledialog
from redo import capture, restore, clone
from localization import tr


def _layer_history_key(layer):
    return (layer.identity,id(layer.pixels),layer.name,layer.x,layer.y,
            layer.visible,layer.opacity,getattr(layer,'blend_mode','normal'),
            getattr(layer,'lock_pixels',False),getattr(layer,'lock_alpha',False),
            getattr(layer,'lock_position',False),getattr(layer,'group_id',''),
            getattr(layer,'group_name',''),getattr(layer,'group_visible',True),
            getattr(layer,'clipped_to_below',False),
            tuple(sorted((name,tuple(sorted(config.items())))
                         for name,config in getattr(layer,'effects',{}).items())))


def state_key(app):
    doc=app.doc
    if doc is None:return None
    return (id(doc),doc.size,doc.active,id(doc.selection),
            tuple(_layer_history_key(layer) for layer in doc.layers),
            tuple(app.lasso_points),app.lasso_mode if app.lasso_points else None,
            tuple(sorted(getattr(app,'video_enabled',()))),
            tuple(sorted(getattr(app,'video_deleted',()))),
            tuple(sorted(getattr(app,'video_results',{}).items())))


def state_key_for_saved(document,saved):
    layers,active,selection,size,_=saved[2]
    fields=saved[4]
    points=tuple(fields.get('lasso_points',()))
    return (id(document),tuple(size),active,id(selection),
            tuple(_layer_history_key(layer) for layer in layers),
            points,fields.get('lasso_mode') if points else None,
            tuple(sorted(fields.get('video_enabled',()))),
            tuple(sorted(fields.get('video_deleted',()))),
            tuple(sorted(fields.get('video_results',{}).items())))


def label_for(previous,current,app):
    if previous is None:return 'Documento aperto'
    if current[5]!=previous[5]:
        if not app.lasso_points and current[3]!=previous[3]:return 'Chiudi laccio: selezione'
        return f'Laccio: {len(app.lasso_points)} punti'
    if current[6]!=previous[6]:return 'Inverti modalità del laccio'
    if current[1]!=previous[1]:return 'Ritaglio / ridimensionamento'
    if len(current[4])!=len(previous[4]):return 'Aggiungi livello' if len(current[4])>len(previous[4]) else 'Elimina / unisci livelli'
    if current[4]!=previous[4]:return 'Modifica livello / pixel'
    if current[3]!=previous[3]:return 'Modifica selezione'
    if current[7:]!=previous[7:]:return 'Modifica fotogrammi'
    return 'Cambia livello attivo'


class EditHistory:
    def __init__(self,app):
        self.app=app;self.states=[];self.index=-1;self.document=None;self.snapshots=[]
        self.pending=None;self.pending_lasso=False;self.listbox=None;self.snapshot_listbox=None;self.restoring=False

    def build_panel(self,panel):
        ttk.Label(panel,text='Stati recenti · seleziona per tornare a quel passaggio',
                  wraplength=300).pack(anchor='w',pady=(0,4))
        history_frame=ttk.Frame(panel);history_frame.pack(fill='both',expand=True)
        self.listbox=tk.Listbox(history_frame,exportselection=False,activestyle='none',height=9)
        history_scroll=ttk.Scrollbar(history_frame,command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=history_scroll.set)
        self.listbox.pack(side='left',fill='both',expand=True);history_scroll.pack(side='right',fill='y')
        self.listbox.bind('<<ListboxSelect>>',self._selected)
        self.listbox.bind('<Up>',lambda event:self._step(-1))
        self.listbox.bind('<Down>',lambda event:self._step(1))
        row=ttk.Frame(panel);row.pack(fill='x',pady=4)
        ttk.Button(row,text='↶ Indietro',command=self.app.undo).pack(side='left',expand=True,fill='x')
        ttk.Button(row,text='Avanti ↷',command=self.app.redo).pack(side='left',expand=True,fill='x',padx=(4,0))
        ttk.Button(panel,text='📌 Fissa stato selezionato',command=self.pin_selected).pack(fill='x',pady=(0,6))
        ttk.Label(panel,text='Snapshot fissati · restano disponibili anche dopo Annulla o nuove modifiche',
                  wraplength=300).pack(anchor='w',pady=(0,4))
        snapshot_frame=ttk.Frame(panel);snapshot_frame.pack(fill='both',expand=True)
        self.snapshot_listbox=tk.Listbox(snapshot_frame,exportselection=False,activestyle='none',height=5)
        snapshot_scroll=ttk.Scrollbar(snapshot_frame,command=self.snapshot_listbox.yview)
        self.snapshot_listbox.configure(yscrollcommand=snapshot_scroll.set)
        self.snapshot_listbox.pack(side='left',fill='both',expand=True);snapshot_scroll.pack(side='right',fill='y')
        self.snapshot_listbox.bind('<Double-Button-1>',lambda event:self.restore_selected_snapshot())
        row=ttk.Frame(panel);row.pack(fill='x',pady=4)
        ttk.Button(row,text='Ripristina snapshot',command=self.restore_selected_snapshot).pack(side='left',expand=True,fill='x')
        ttk.Button(row,text='Rinomina',command=self.rename_selected_snapshot).pack(side='left',padx=3)
        ttk.Button(row,text='Elimina',command=self.delete_selected_snapshot).pack(side='left')
        ttk.Label(panel,text='La cronologia viene salvata insieme al file di progetto.',
                  wraplength=300).pack(anchor='w',pady=(4,0))
        self.refresh()

    def schedule(self):
        if self.app.lasso_points:
            # The point-level Ctrl+Z stack is separate; coalesce the heavier
            # session-history snapshot while an open lasso is being edited.
            if self.pending is not None:self.app.root.after_cancel(self.pending)
            self.pending=self.app.root.after(250,self._flush)
            self.pending_lasso=True
            return
        if self.pending is not None and self.pending_lasso:
            self.app.root.after_cancel(self.pending)
            self.pending=None
            self.pending_lasso=False
        if self.pending is None:
            self.pending=self.app.root.after_idle(self._flush)

    def _flush(self):
        self.pending=None;self.pending_lasso=False;self.record()

    def record(self,navigation=None):
        if self.restoring or self.app.busy:return
        if getattr(self.app,'wand_stroke',None) is not None:return
        key=state_key(self.app)
        if key is None:return
        if self.document is not self.app.doc:
            self.states=[];self.index=-1;self.snapshots=[];self.document=self.app.doc
        if self.index>=0 and self.states[self.index][0]==key:return
        if navigation:
            indices=range(self.index-1,-1,-1) if navigation=='undo' else range(self.index+1,len(self.states))
            match=next((i for i in indices if self.states[i][0]==key),None)
            if match is not None:
                self.index=match;self.refresh();return
        previous=self.states[self.index][0] if self.index>=0 else None
        label=label_for(previous,key,self.app)
        self.states=self.states[:self.index+1]
        self.states.append((key,label,capture(self.app)))
        # Share image buffers; retain at most twelve different pixel states,
        # and up to 150 lightweight selection/lasso states in this session.
        while len({tuple(layer[1] for layer in entry[0][4]) for entry in self.states})>12:
            self.states.pop(0)
        self.states=self.states[-150:];self.index=len(self.states)-1
        self.refresh()

    @staticmethod
    def _copy_saved(saved):
        def copy_value(value):
            if isinstance(value,list):return [copy_value(item) for item in value]
            if isinstance(value,tuple):return tuple(copy_value(item) for item in value)
            if isinstance(value,dict):return {copy_value(key):copy_value(item) for key,item in value.items()}
            if isinstance(value,set):return {copy_value(item) for item in value}
            return value
        document,revision,state,undo_history,fields=saved
        layers,active,selection,size,overflow=state
        copied_state=([replace(layer) for layer in layers],active,selection,tuple(size),copy_value(overflow))
        copied_history=[]
        for layers,active,selection,size,overflow in undo_history:
            copied_history.append((None if layers is None else [replace(layer) for layer in layers],
                                   active,selection,tuple(size),copy_value(overflow)))
        return (document,revision,copied_state,copied_history,copy_value(fields))

    def export_data(self):
        """Return detached history entries for writing alongside the project."""
        if self.pending is not None:
            self.app.root.after_cancel(self.pending)
            self.pending=None;self.pending_lasso=False
        self.record()
        return {"index":self.index,
                "states":[(key,label,self._copy_saved(saved)) for key,label,saved in self.states],
                "snapshots":[(name,self._copy_saved(saved)) for name,saved in self.snapshots]}

    def load_data(self,data,document,current_fields=None):
        """Attach archived states to the newly opened document instance."""
        old_document_id=None

        def rebind(value):
            if old_document_id and isinstance(value,int) and not isinstance(value,bool) and value==old_document_id:
                return id(document)
            if isinstance(value,dict):return {rebind(key):rebind(item) for key,item in value.items()}
            if isinstance(value,list):return [rebind(item) for item in value]
            if isinstance(value,tuple):return tuple(rebind(item) for item in value)
            if isinstance(value,set):return {rebind(item) for item in value}
            return value

        def materialize(item,is_current=False):
            nonlocal old_document_id
            old_document_id=item.get('source_document')
            state=item['state']
            layers,active,selection,size,overflow=state
            if is_current:
                layers=[replace(layer) for layer in document.layers]
                active=document.active;selection=document.selection;size=document.size
                document._selection_overflow=clone(overflow)
                state=(layers,active,selection,tuple(size),clone(overflow))
            undo_history=[(None if entry[0] is None else entry[0],entry[1],entry[2],entry[3],entry[4])
                          for entry in item.get('undo_history',())]
            if is_current:document.history=list(undo_history)
            fields=rebind(item.get('fields',{}))
            if is_current and current_fields is not None:fields=clone(current_fields)
            saved=(document,item.get('revision',0),state,undo_history,fields)
            return (state_key_for_saved(document,saved),saved)

        self.states=[]
        source_states=data.get('states',())
        index=max(-1,min(int(data.get('index',-1)),len(source_states)-1))
        for position,item in enumerate(source_states):
            key,saved=materialize(item.get('saved',{}),position==index)
            self.states.append((key,tr(item.get('label','Modifica')),saved))
        self.index=index
        self.document=document
        self.app._redo_states=[]
        self.snapshots=[]
        for item in data.get('snapshots',()):
            _,saved=materialize(item.get('saved',{}))
            self.snapshots.append((str(item.get('name','Snapshot')),saved))
        self.refresh()

    def show(self):
        self.record()
        self.app.select_panel('Storia')

    def refresh(self):
        if self.listbox is not None and self.listbox.winfo_exists():
            scroll=self.listbox.yview()[0]
            self.listbox.delete(0,'end')
            for i,(_,label,_) in enumerate(self.states):
                self.listbox.insert('end',('▶ ' if i==self.index else '   ')+f'{i+1}. {tr(label)}')
                if i>self.index:self.listbox.itemconfigure(i,foreground='#888888')
            if self.index>=0:
                self.listbox.selection_clear(0,'end');self.listbox.selection_set(self.index)
                self.listbox.activate(self.index);self.listbox.selection_anchor(self.index)
                self.listbox.yview_moveto(scroll);self.listbox.see(self.index)
        if self.snapshot_listbox is not None and self.snapshot_listbox.winfo_exists():
            selected=self.snapshot_listbox.curselection()
            keep=selected[0] if selected else None
            self.snapshot_listbox.delete(0,'end')
            for name,_ in self.snapshots:self.snapshot_listbox.insert('end','📌 '+name)
            if keep is not None and keep<len(self.snapshots):
                self.snapshot_listbox.selection_set(keep)
                self.snapshot_listbox.activate(keep);self.snapshot_listbox.selection_anchor(keep)
                self.snapshot_listbox.see(keep)

    def _step(self,direction):
        # Rebuilding the list resets Tk's active row. Navigate from the restored state.
        self.go(self.index+direction)
        return 'break'

    def _selected(self,event):
        self.listbox.focus_set()
        selected=self.listbox.curselection()
        if selected:self.go(selected[0])

    def go(self,index):
        if self.app.busy or self.app.doc is not self.document or not 0<=index<len(self.states) or index==self.index:return
        self.restoring=True
        try:
            restore(self.app,self.states[index][2])
            self.app._redo_states=[]
            self.index=index
            self.app.status.set(tr('Storia')+': '+tr(self.states[index][1]))
        finally:self.restoring=False
        self.refresh()

    def pin_selected(self):
        selected=self.listbox.curselection() if self.listbox is not None else ()
        index=selected[0] if selected else self.index
        if self.app.busy or self.app.doc is None or not 0<=index<len(self.states):return
        saved=self.states[index][2]
        if saved[0] is not self.app.doc:return
        default=f'Snapshot {len(self.snapshots)+1}'
        name=simpledialog.askstring('Fissa stato della storia','Nome dello snapshot:',
                                    initialvalue=default,parent=self.app.root)
        if name is None:return
        name=name.strip()
        if not name:return
        self.snapshots.append((name,saved));self.refresh()
        self.app.status.set(f'Stato fissato: {name}. Resterà recuperabile anche dopo nuove modifiche.')

    def restore_selected_snapshot(self):
        selected=self.snapshot_listbox.curselection() if self.snapshot_listbox is not None else ()
        if not selected or self.app.busy or self.app.doc is None:return
        index=selected[0];name,saved=self.snapshots[index]
        if saved[0] is not self.app.doc:return
        from redo import undo as push_undo
        push_undo(self.app,lambda:restore(self.app,saved))
        self.record();self.app.status.set(f'Snapshot ripristinato: {name}. Ctrl+Z annulla il ripristino.')
        self.refresh()

    def rename_selected_snapshot(self):
        selected=self.snapshot_listbox.curselection() if self.snapshot_listbox is not None else ()
        if not selected:return
        index=selected[0];old_name,saved=self.snapshots[index]
        name=simpledialog.askstring('Rinomina snapshot','Nuovo nome:',initialvalue=old_name,parent=self.app.root)
        if name is None or not name.strip():return
        self.snapshots[index]=(name.strip(),saved);self.refresh();self.snapshot_listbox.selection_set(index)

    def delete_selected_snapshot(self):
        selected=self.snapshot_listbox.curselection() if self.snapshot_listbox is not None else ()
        if not selected:return
        del self.snapshots[selected[0]];self.refresh()
