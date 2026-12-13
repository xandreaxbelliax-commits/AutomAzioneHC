"""Named colour sets, personal brush gallery and progressive diameter control."""
import json
import re
import tkinter as tk
from tkinter import ttk, simpledialog, messagebox
from PIL import ImageTk
from app_paths import user_config_path
from video_tools import _atomic_json

MAX_SIZE=5000


def diameter_control(parent,variable):
    row=ttk.Frame(parent)
    row.pack(fill='x')
    value=tk.StringVar(row)
    position=tk.DoubleVar(row)
    slider=ttk.Scale(row,from_=0,to=1,variable=position,orient='horizontal',length=100)
    slider.pack(side='left',fill='x',expand=True)
    field=ttk.Spinbox(row,textvariable=value,from_=1,to=MAX_SIZE,width=6)
    field.pack(side='left',padx=4)
    ttk.Label(row,text='px').pack(side='left')
    def sync(*args):
        n=variable.get()
        value.set(str(n))
        position.set(((max(1,n)-1)/(MAX_SIZE-1))**(1/3))
    def commit(event=None):
        try:variable.set(max(1,min(MAX_SIZE,int(value.get()))))
        except ValueError:sync()
        return 'break'
    def drag(x):
        n=1+round((MAX_SIZE-1)*float(x)**3)
        if n!=variable.get():variable.set(n)
    field.configure(command=commit)
    field.bind('<Return>',commit)
    field.bind('<FocusOut>',commit)
    slider.configure(command=drag)
    variable.trace_add('write',sync)
    sync()


class BrushCollectionUI:
    def build_color_sets(self,parent):
        self.color_set_path=user_config_path('brush_color_sets.json')
        try:
            self.color_sets=json.loads(self.color_set_path.read_text(encoding='utf8'))
            if not isinstance(self.color_sets,dict):raise ValueError
        except FileNotFoundError:self.color_sets={}
        except (ValueError,OSError):
            ttk.Label(parent,text='Archivio combinazioni illeggibile. Salvataggio sospeso.').pack()
            return
        box=ttk.LabelFrame(parent,text='Combinazioni di colori',padding=3)
        box.pack(fill='x')
        self.color_choice=ttk.Combobox(box,values=list(self.color_sets),state='readonly',width=15)
        self.color_choice.pack(fill='x')
        self.color_choice.bind('<<ComboboxSelected>>',self.load_color_set)
        row=ttk.Frame(box);row.pack(fill='x')
        for name,fn in [('Applica',self.load_color_set),('Salva…',self.save_color_set),('Elimina',self.delete_color_set)]:
            ttk.Button(row,text=name,command=fn,width=7).pack(side='left',expand=True,fill='x')

    def save_color_set(self):
        name=(simpledialog.askstring('Salva combinazione','Nome della combinazione',
               initialvalue=self.color_choice.get(),parent=self.brush_actions) or '').strip()
        if not name:return
        if name in self.color_sets and not messagebox.askyesno('Aggiorna combinazione',
                f'Sostituire «{name}»?',parent=self.brush_actions):return
        settings=self.current_brush_settings()
        item={key:settings[key] for key in ('colors','weights','gradient','multicolor')}
        item['foreground']=self.foreground.get()
        self.write_color_sets({**self.color_sets,name:item},name)

    def write_color_sets(self,items,name):
        try:
            self.color_set_path.parent.mkdir(exist_ok=True,parents=True)
            _atomic_json(self.color_set_path,items)
        except OSError as exc:
            messagebox.showerror('Combinazioni',str(exc),parent=self.brush_actions)
            return
        self.color_sets=items
        self.color_choice.configure(values=list(items))
        self.color_choice.set(name)

    def delete_color_set(self):
        name=self.color_choice.get()
        if name and messagebox.askyesno('Elimina combinazione',f'Eliminare «{name}»?',parent=self.brush_actions):
            self.write_color_sets({k:v for k,v in self.color_sets.items() if k!=name},'')

    def load_color_set(self,event=None):
        from brush_presets import validate_brush
        name=self.color_choice.get()
        if not name:return
        try:
            item=self.color_sets[name]
            if not re.fullmatch('#[a-fA-F0-9]{6}',item['foreground']):raise ValueError
            cfg=validate_brush({k:item[k] for k in ('colors','weights','gradient','multicolor')})
        except (ValueError,TypeError,KeyError):
            messagebox.showerror('Combinazioni','Combinazione non valida.',parent=self.brush_actions)
            return
        self.brush_colors=cfg['colors']
        self.brush_weights=cfg['weights']
        self.brush_gradient=cfg['gradient']
        self.brush_multicolor=cfg['multicolor']
        self.set_color(item['foreground'],'foreground')
        self.palette_changed()
        self.brush_preset_note.set('Combinazione applicata · '+name)

    def refresh_created(self,page=0):
        from brush_presets import render_brush_preview
        if not hasattr(self,'created_gallery'):return
        box=self.created_gallery
        for child in box.winfo_children():child.destroy()
        names=[key for key in self.brush_presets if key!='Default']
        if not names:
            ttk.Label(box,text='Usa Nuovo… per salvare il primo pennello.').pack()
            return
        if isinstance(page,str):page=names.index(page)//6 if page in names else 0
        grid=ttk.Frame(box);grid.pack(fill='x')
        grid.columnconfigure((0,1),weight=1,uniform='personal')
        def choose(name):
            self.brush_preset_selected.set(name)
            self.load_brush_preset()
        for i,name in enumerate(names[page*6:page*6+6]):
            button=tk.Button(grid,text=name,compound='top',bg='#29323a',fg='white',
                             font=('Segoe UI',8),wraplength=105,command=lambda n=name:choose(n))
            try:
                image=render_brush_preview(self.brush_presets[name],(108,38))
                button.photo=ImageTk.PhotoImage(image,master=box)
                button.configure(image=button.photo)
            except OSError:button.configure(text=name+' · punta mancante',state='disabled')
            def expand(event,n=name):
                from brush_effects import large_preview
                large_preview(self,self.brush_presets[n])
                return 'break'
            button.bind('<Double-Button-1>',expand)
            button.grid(row=i//2,column=i%2,sticky='ew',padx=2,pady=2)
        if len(names)>6:
            nav=ttk.Frame(box);nav.pack()
            last=(len(names)-1)//6
            ttk.Button(nav,text='‹',width=3,command=lambda:self.refresh_created((page-1)%(last+1))).pack(side='left')
            ttk.Label(nav,text=f'{page+1} / {last+1}').pack(side='left')
            ttk.Button(nav,text='›',width=3,command=lambda:self.refresh_created((page+1)%(last+1))).pack(side='left')
