"""Multiple document sessions sharing one canvas, engine and properties dock."""
from pathlib import Path
import os
from tkinter import ttk,messagebox
from redo import FIELDS,clone

TAB_CLOSE_HIT_WIDTH=22
APP_VARIANT_TITLE='AutomAzioneHC'


def document_tab_label(name,dirty=False):
    return f"{name}{' *' if dirty else ''}  ×"


def document_window_title(name=None,dirty=False):
    if not name:return APP_VARIANT_TITLE
    return f"{name}{' *' if dirty else ''} — {APP_VARIANT_TITLE}"


def tab_close_hit(event_x,bbox,hit_width=TAB_CLOSE_HIT_WIDTH):
    if not bbox or len(bbox)<3 or bbox[2]<=0:return False
    x,_,width,_=bbox
    return x+width-hit_width<=event_x<=x+width


def tab_bounds_at(notebook,tab_index,event_x,event_y):
    """Find a tab's horizontal bounds when ttk reports an empty ``bbox``."""
    width=notebook.winfo_width()
    def index_at(x):
        try:return notebook.index('@%d,%d'%(x,event_y))
        except Exception:return None
    if index_at(event_x)!=tab_index:return None
    left=event_x;right=event_x+1
    while left>0 and index_at(left-1)==tab_index:left-=1
    while right<width and index_at(right)==tab_index:right+=1
    if right<=left:return None
    return left,0,right-left,notebook.winfo_height()

ATTRS=set(FIELDS)|set(('doc path zoom recenter _redo_states video_resume video_document video_current '
    'video_mode video_is_overlay overlay_saved_key folder_review_owner review_pending layer_review_pending '
    'crop_rect closed_lasso closed_lasso_stack lasso_start_state').split())
VARS=('view preview_ai preview_selection only_selected independent_selection selection_flatten model side low high edge '
      'feather border_width border_transparency clean video_overlay video_processed video_start video_end '
      'video_every video_label automation_control automation_crop automation_export automation_expand '
      'automation_first_count automation_second_count automation_cleanup_count automation_cleanup_expand automation_cleanup_flatten').split()
CACHES=('cached_revision cached_document isolated_preview_cache ai_adjust_cache ai_preview_cache '
        'display_cache_key display_cache_refs crop_bounds_cache adjustment_preview layer_bounds_revision '
        'composition_damage composition_damage_base_revision composition_damage_revision').split()


def path_key(path):
    return os.path.normcase(str(Path(path).resolve())) if path else None


def content_key(state):
    values=state['values'];doc=values.get('doc')
    if doc is None:return None
    info=values.get('video_info') or {}
    return (doc.size,tuple((layer.identity,id(layer.pixels),layer.name,layer.x,layer.y,layer.visible,layer.opacity)
                          for layer in doc.layers),id(doc.selection),
            tuple(sorted((key,id(mask)) for key,mask in values.get('selection_maps',{}).items() if mask is not None)),
            tuple(values.get('lasso_points',())),info.get('source'),info.get('count'),
            tuple((axis,tuple(getattr(doc,'guides',{}).get(axis,()))) for axis in ('horizontal','vertical')),
            tuple(sorted(values.get('video_results',{}).items())),tuple(sorted(values.get('video_offsets',{}).items())),
            tuple(sorted(values.get('video_enabled',()))),tuple(sorted(values.get('video_deleted',()))))


class DocumentTabs:
    def __init__(self,app,host):
        self.app=app;self.records={};self.active=None;self.loading=False;self.pending=None
        self.queue=[];self.pending_close=None;self.exiting=False;self.number=0
        self.bar=ttk.Notebook(host,height=1);self.bar.pack(side='left',fill='x',expand=True)
        self.bar.bind('<<NotebookTabChanged>>',self._selected)
        self.bar.bind('<Button-1>',self._close_tab_click,add='+')
        self.bar.bind('<Button-2>',self._middle_close)
        self.defaults=self.capture()
        app.root.protocol('WM_DELETE_WINDOW',self.request_exit)

    def capture(self):
        app=self.app;history=app.edit_history
        try:workflow=app.automation_parameters()['workflow']
        except (ValueError,TypeError,KeyError):workflow=clone(app.automation_workflow)
        return dict(values={name:clone(getattr(app,name)) for name in ATTRS if hasattr(app,name)},
                    variables={name:getattr(app,name).get() for name in VARS},
                    steps={name:var.get() for name,var in app.automation_steps.items()},
                    workflow=workflow,
                    history=(list(history.states),history.index,history.document,list(history.snapshots)),
                    video_selection=[app.video_rows[row] for row in app.video_list.curselection() if row<len(app.video_rows)],
                    viewport=(app.canvas.cget('scrollregion'),app.canvas.xview()[0],app.canvas.yview()[0]))

    def flush(self):
        app=self.app
        app.stash_folder_review();app.stash_video_frame()
        history=app.edit_history
        if history.pending is not None:app.root.after_cancel(history.pending);history.pending=None
        history.record()
        if self.active in self.records:
            item=self.records[self.active];item['state']=self.capture()
            item['dirty']=content_key(item['state'])!=item['saved']

    def apply(self,state):
        app=self.app;history=app.edit_history
        app.cancel_puppet_session(redraw=False)
        sticky={name:getattr(app,name).get() for name in VARS if (name.startswith('automation_') or name in ('independent_selection','selection_flatten','clean','low','high','edge','feather','border_width','border_transparency'))} if app.preset_selected.get() else {}
        try:sticky_workflow=app.automation_parameters()['workflow'] if sticky else None
        except (ValueError,TypeError,KeyError):sticky_workflow=clone(app.automation_workflow) if sticky else None
        if history.pending is not None:app.root.after_cancel(history.pending);history.pending=None
        if app.redraw_id is not None:app.root.after_cancel(app.redraw_id);app.redraw_id=None
        if app.composition_preview_timer is not None:app.root.after_cancel(app.composition_preview_timer);app.composition_preview_timer=None
        for name in ATTRS:
            if name in state['values']:setattr(app,name,clone(state['values'][name]))
            elif hasattr(app,name):delattr(app,name)
        for name,value in state['variables'].items():getattr(app,name).set(value)
        for name,value in state['steps'].items():app.automation_steps[name].set(value)
        for name,value in sticky.items():getattr(app,name).set(value)
        app.set_automation_workflow(sticky_workflow if sticky_workflow is not None else state.get('workflow',app.automation_workflow))
        if hasattr(app,'automation_sequence_rows'):app.refresh_automation_steps()
        saved_history=state['history']
        history.states,history.index,history.document=list(saved_history[0]),saved_history[1],saved_history[2]
        history.snapshots=list(saved_history[3]) if len(saved_history)>3 else []
        for name in CACHES:setattr(app,name,None)
        app.layer_bounds_cache={};app.cursor_position=None;app.cursor_modifier_state=0
        app.lasso_key_ctrl=app.lasso_key_alt=app.lasso_key_shift=app.lasso_key_space=False
        app.lasso_plus_key=None;app.lasso_combo_down=False;app.lasso_magnet_target=None
        app.lasso_angle_drag=app.lasso_edit_drag=None;app.lasso_edit_suppress=False
        app.last_point=app.lasso_press_start=None;app.lasso_dragging=False;app.lasso_click_only=False
        app.paint_stroke=app.paint_dirty=app.opacity_stroke=app.crop_drag=app.layer_drag=app.layer_marquee=None
        app.paint_base_revision=app.paint_last_revision=None
        app.continue_button.configure(state='normal')
        app.canvas.delete('all');app.ants_boundary=None
        app.ants_frames={};app.ants_photo=None;app.ants_base=None;app.ants_delete_values=None
        for name in ('photo','cursor_pixels'):
            if hasattr(app,name):delattr(app,name)
        app.refresh_layers();app.video_list.selection_clear(0,'end');app.refresh_video_list();history.refresh()
        for index in state.get('video_selection',()):
            if index in app.video_rows:app.video_list.selection_set(app.video_rows.index(index))
        region,x,y=state['viewport']
        if region:
            app.canvas.configure(scrollregion=region);app.canvas.xview_moveto(x);app.canvas.yview_moveto(y)
        if app.doc is not None:app.render()
        else:app.note.set('Nessun documento aperto');app.status.set('Apri uno o più file per iniziare.')

    def schedule(self):
        if self.pending is None:self.pending=self.app.root.after_idle(self.observe)

    def observe(self):
        self.pending=None
        if self.loading:return
        app=self.app
        if self.active is None:
            if app.doc is None:return
            self._add(self.capture(),app.path,False)
        else:
            item=self.records[self.active];item['state']=self.capture()
            key=content_key(item['state'])
            if item['awaiting'] and app.doc is not None and not app.busy:
                item['awaiting']=False;item['load_stage']='done';item['return_to']=None
                item['saved']=key;item['dirty']=False
            else:
                item['dirty']=key!=item['saved']
        self.refresh()

    def _add(self,state,path,new,awaiting=False,return_to=None):
        self.number+=1
        frame=ttk.Frame(self.bar,height=1);key=str(frame)
        name=Path(path).name if path else f'Senza titolo {self.number}'
        signature=content_key(state)
        self.records[key]=dict(state=state,source=path_key(path),name=name,
                               saved=None if new else signature,dirty=bool(new),awaiting=awaiting,
                               load_stage='opening' if awaiting else None,return_to=return_to)
        self.bar.add(frame,text=name);self.active=key;self.bar.select(key)
        self.refresh();return key

    def refresh(self):
        for key,item in self.records.items():
            self.bar.tab(key,text=document_tab_label(item['name'],item.get('dirty',False)))
        active=self.records.get(self.active)
        self.app.root.title(document_window_title(active['name'],active.get('dirty',False))
                            if active else document_window_title())

    def _selected(self,event=None):
        key=self.bar.select()
        if key and key!=self.active:self.activate(key)

    def activate(self,key):
        if key not in self.records:return False
        if self.loading or self.app.busy:
            if self.active:self.bar.select(self.active)
            return False
        if key==self.active:return True
        self.loading=True
        try:
            self.flush();self.active=key;self.bar.select(key)
            self.apply(self.records[key]['state'])
            self.app.status.set('Documento attivo: '+self.records[key]['name'])
        finally:self.loading=False
        self.refresh();return True

    def open_many(self,paths):
        self.queue.extend(str(path) for path in paths if path)
        return self.process_queue()>0 or bool(self.queue)

    def process_queue(self):
        count=0
        while self.queue and not self.app.busy:
            path=self.queue.pop(0)
            count+=bool(self.open_one(path,lambda path=path:self.app._load_document(path)))
        return count

    def open_one(self,path,loader,new=False):
        if self.app.busy:return False
        source=path_key(path)
        if source:
            existing=next((key for key,item in self.records.items() if item['source']==source),None)
            if existing:return self.activate(existing)
        self.flush()
        previous=self.capture();previous_key=self.active
        self.loading=True
        try:
            # Keep the current canvas visible while file bytes are decoded on a
            # worker. A new/blank canvas still starts from the normal defaults.
            if not source:self.apply(self.defaults)
            success=loader()
            if not success:
                self.apply(previous);self.active=previous_key;return False
            self.app.edit_history.record()
            self._add(self.capture(),path,new,awaiting=self.app.busy,
                      return_to=previous_key if self.app.busy else None)
        except Exception:
            self.apply(previous);self.active=previous_key;raise
        finally:self.loading=False
        self.refresh();return True

    def new_canvas(self,width,height):
        from editor import Document
        from PIL import Image
        def create():
            app=self.app;app.doc=Document(Image.new('RGBA',(width,height)));app.doc.layer.name='Livello 1'
            app.path=None;app.preview_ai.set(False);app.refresh_layers();app.fit()
            app.status.set(f'Nuovo progetto: {width} × {height} px, fondo trasparente.');return True
        return self.open_one(None,create,new=True)

    def cycle(self,direction=1):
        keys=list(self.records)
        if keys and self.active in keys:self.activate(keys[(keys.index(self.active)+direction)%len(keys)])

    def _middle_close(self,event):
        try:key=self.bar.tabs()[self.bar.index('@%d,%d'%(event.x,event.y))]
        except Exception:return
        if self.activate(key):self.close_current()

    def _close_tab_click(self,event):
        try:
            index=self.bar.index('@%d,%d'%(event.x,event.y))
            key=self.bar.tabs()[index]
            bbox=tab_bounds_at(self.bar,index,event.x,event.y)
        except Exception:return
        if not tab_close_hit(event.x,bbox):return
        if self.app.busy:return 'break'
        if key!=self.active and not self.activate(key):return 'break'
        self.close_current()
        return 'break'

    def close_current(self):
        if self.app.busy or self.active is None:return False
        self.flush();item=self.records[self.active]
        if item.get('dirty',False):
            answer=messagebox.askyesnocancel('Salvare le modifiche?',f'Salvare le modifiche a «{item["name"]}» prima di chiudere?',parent=self.app.root)
            if answer is None:self.exiting=False;return False
            if answer:
                self.pending_close=self.active
                if not self.app.save_project():self.pending_close=None;self.exiting=False
                return False
        self._close_now();return True

    def _close_now(self):
        key=self.active;keys=list(self.records);position=keys.index(key)
        return_to=self.records[key].get('return_to')
        self.bar.forget(key);self.app.root.nametowidget(key).destroy();del self.records[key];self.active=None
        if self.records:
            self.active=return_to if return_to in self.records else list(self.records)[min(position,len(self.records)-1)]
            self.loading=True
            try:self.bar.select(self.active);self.apply(self.records[self.active]['state'])
            finally:self.loading=False
        else:self.apply(self.defaults)
        self.refresh()
        if self.exiting:self.app.root.after_idle(self.request_exit)

    def mark_saved(self,path,document_id,revision):
        if self.active is None or id(self.app.doc)!=document_id:return
        if self.app.doc.revision!=revision:
            self.pending_close=None;self.exiting=False;return False
        self.app.path=Path(path);self.flush();item=self.records[self.active]
        item['source']=path_key(path);item['name']=Path(path).name;item['saved']=content_key(item['state']);item['dirty']=False
        self.refresh()
        if self.pending_close==self.active:
            self.pending_close=None;self._close_now();return True
        return False

    def _sync_pending_navigation(self):
        if self.active not in self.records:return
        item=self.records[self.active]
        if not item['awaiting'] or item.get('load_stage')!='opening':return
        keys=list(self.records);position=keys.index(self.active)
        return_to=item.get('return_to')
        previous_key=return_to if return_to in self.records else (keys[position-1] if position>0 else None)
        if previous_key is None:return
        current=self.capture();previous=self.records[previous_key]['state']
        values=current['values'];previous_values=previous['values']
        if previous_values.get('doc') is not values.get('doc'):return
        for name in ('zoom','recenter'):
            if name in values:previous_values[name]=values[name]
        previous['viewport']=current['viewport']

    def prepare_async_load(self):
        """Switch to clean document defaults only when a background open succeeds."""
        if self.active in self.records and self.records[self.active]['awaiting']:
            self._sync_pending_navigation()
            self.records[self.active]['load_stage']='postload'
            self.apply(self.defaults)

    def finish_empty_load(self):
        """Finalize a valid import that produced no document, such as an empty video."""
        if self.active not in self.records or not self.records[self.active]['awaiting']:return
        item=self.records[self.active];item['state']=self.capture()
        item['awaiting']=False;item['load_stage']='done';item['return_to']=None
        item['saved']=content_key(item['state']);item['dirty']=False
        self.refresh()

    def job_failed(self,discard_pending=False):
        self.pending_close=None;self.exiting=False
        if self.active not in self.records or not self.records[self.active]['awaiting']:return
        item=self.records[self.active]
        if discard_pending or item.get('load_stage')=='opening':
            if not discard_pending:self._sync_pending_navigation()
            self._close_now()
        else:
            item['state']=self.capture();item['awaiting']=False;item['load_stage']='done';item['return_to']=None
            item['saved']=content_key(item['state']);item['dirty']=False;self.refresh()

    def request_exit(self):
        if hasattr(self.app,'save_chrome_layout'):self.app.save_chrome_layout()
        if self.app.busy:
            self.app.status.set('Attendi il completamento dell’operazione prima di chiudere.');return
        if not self.records:self.app.root.destroy();return
        self.queue.clear()
        self.exiting=True;self.close_current()
