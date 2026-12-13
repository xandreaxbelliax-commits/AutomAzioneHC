"""AutomAzioneHC: AI selection and an editable RGBA layer document. GPL-3.0-or-later."""
import os
import math
import queue
import threading
import time
import json
import zipfile
import uuid
import webbrowser
from bisect import bisect_left,bisect_right
from dataclasses import replace
from pathlib import Path
from PIL import Image,ImageTk,ImageDraw,ImageOps
ROOT=Path(__file__).resolve().parent
from release_info import read_app_version
APP_VERSION=read_app_version(ROOT)
from app_paths import cache_dir,user_config_path
WINDOWS_APP_USER_MODEL_ID='AutomAzioneHC.Photoshop'
DONATION_URL='https://paypal.me/6Sh6in6'
if (ROOT/'tcl').exists():
    os.environ['TCL_LIBRARY']=str(ROOT/'tcl'/'tcl8.6')
    os.environ['TK_LIBRARY']=str(ROOT/'tcl'/'tk8.6')
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
import color_picker as colorchooser
from engine import Engine,MODELS,load_image,adjust_mask,compose,selection,checkerboard,combine_selection,combine_selection_region
from external_components import MissingComponentError
from editor import (Document,Layer,cache_layer_alpha_info,layer_has_alpha_in_box,
                    color_range_mask,polygon_bounds,polygon_selection,
                    color_intensity_layer_selection,_feather_mask_patch,MAX_PIXELS,
                    transform_selection,start_polygon_rasterizer_warmup,
                    brush_stroke_needs_coverage_state,brush_tip_outline,
                    stabilize_brush_point)
from automation import automate_layer,cleanup_parameters
from session_video import save_session,load_session
from history_archive import read_edit_history,HistoryMemoryError
from content_fill import reconstruct
from video_tools import VideoBatchInterrupted,extract_video,process_frames,chosen_frames,overlay_frames,crop_frames,overlay_document,_atomic_json
from video_frame_cache import VideoFramePrefetchCache
from panel_layout import (normalize_window_geometry,panel_insertion_index,
                          move_panel_group as move_panel_group_layout,normalize_panel_layout,
                          prepare_startup_panel_layout,PANEL_LAYOUT_VERSION)
from tool_layout import drag_threshold_reached,normalize_tool_order,reorder_tool
from chrome_layout import (chrome_dock_locations,chrome_is_horizontal,
                           panel_dock_edge_target,root_edge_target)
from export_formats import EXPORT_FORMATS,export_warning,save_export,save_gif_animation

DELETION_COLORS=[('Giallo','#ffe000'),('Verde','#20d050'),('Rosso','#ff3030'),('Blu','#3060ff'),('Arancione','#ff9000'),('Viola','#b040ef'),('Rosa','#ff69b4'),('Celeste','#60d8ff'),('Marrone','#985020'),('Grigio','#909090')]
PAINT_COLORS=['#111111','#555555','#999999','#ffffff',
              '#7b1f1f','#e53935','#ff7043','#fb8c00',
              '#fdd835','#fff176','#7cb342','#00a651',
              '#009688','#00bcd4','#29b6f6','#1565c0',
              '#3949ab','#673ab7','#ab47bc','#ec407a',
              '#8d6e63','#c49a6c','#f2d3a2','#b0bec5']
PAINT_COLOR_NAMES=['Nero','Grigio scuro','Grigio','Bianco','Borgogna','Rosso','Corallo','Arancione',
                   'Giallo','Giallo chiaro','Verde','Verde brillante','Petrolio','Ciano','Azzurro','Blu',
                   'Indaco','Viola','Magenta','Rosa','Marrone','Caramello','Beige','Grigio azzurro']
CONTEXT_PANEL_NAMES=('Strumento','Storia')
PANEL_DEFAULT_GROUPS={'Livelli':'items','Video':'items','IA':'tools','Proprietà':'tools',
                      'Selezione':'tools','Strumento':'context',
                      'Automazioni':'tools','Cartella':'tools','Storia':'context'}
PANEL_DEFAULT_ORDER={'items':['Livelli','Video'],
                     'tools':['IA','Proprietà','Selezione','Automazioni','Cartella'],
                     'context':['Strumento','Storia']}
PANEL_DEFAULT_GROUPS['Stili']='tools'
PANEL_DEFAULT_ORDER['tools'].insert(2,'Stili')
ZOOM_PREVIEW_MIN_INTERVAL=1/30
LASSO_MARKER_TILE_THRESHOLD=256
LASSO_MARKER_TILE_SIZE=128

class CommandProgressBar(tk.Canvas):
    """Three-pixel command-bar progress track, independent of ttk theme sizing."""
    def __init__(self,master,maximum=100,length=48,mode='determinate',**kwargs):
        self.maximum=max(1.0,float(maximum));self.value=0.0;self.mode=mode
        self._offset=0;self._timer=None;self._interval=50
        super().__init__(master,width=length,height=3,bg='#1f2226',bd=0,
                         highlightthickness=0,takefocus=0,**kwargs)
        self._fill=self.create_rectangle(0,0,0,3,fill='#9225b8',outline='',width=0)
        self.bind('<Configure>',self._on_resize,add='+')

    def configure(self,cnf=None,**kwargs):
        mode=kwargs.pop('mode',None);maximum=kwargs.pop('maximum',None)
        length=kwargs.pop('length',None)
        if maximum is not None:self.maximum=max(1.0,float(maximum))
        if mode is not None:
            self.mode=mode
            if mode!='indeterminate':self.stop()
        if length is not None:kwargs['width']=max(1,int(length))
        result=super().configure(cnf,**kwargs)
        self._redraw()
        return result

    config=configure

    def __getitem__(self,key):
        return self.value if key=='value' else super().__getitem__(key)

    def __setitem__(self,key,value):
        if key=='value':
            try:self.value=max(0.0,min(self.maximum,float(value)))
            except (TypeError,ValueError):self.value=0.0
            self._redraw()
            return
        super().__setitem__(key,value)

    def start(self,interval=None):
        if interval is not None:self._interval=max(1,int(interval))
        self.mode='indeterminate'
        if self._timer is None:
            self._offset=-max(8,self.winfo_width()//5)
            self._animate()

    def stop(self):
        if self._timer is not None:
            try:self.after_cancel(self._timer)
            except tk.TclError:pass
            self._timer=None

    def _on_resize(self,_event=None):
        self._redraw()

    def _redraw(self):
        if not hasattr(self,'_fill'):return
        width=max(0,self.winfo_width())
        if self.mode=='indeterminate':
            segment=max(8,width//5);left=self._offset
            right=left+segment
        else:
            left=0;right=width*self.value/self.maximum
        self.coords(self._fill,left,0,right,3)
        self.itemconfigure(self._fill,state=('normal' if right>left else 'hidden'))

    def _animate(self):
        self._timer=None
        if self.mode!='indeterminate':return
        width=max(1,self.winfo_width());segment=max(8,width//5)
        self._offset+=max(2,width//30)
        if self._offset>width:self._offset=-segment
        self._redraw()
        self._timer=self.after(self._interval,self._animate)


class StartupSplash:
    """Small branded startup screen shown while the main window is prepared."""
    def __init__(self,root):
        self.root=root;self._closing=False;self._animation_after=None;self._offset=0
        self.window=tk.Toplevel(root)
        self.window.overrideredirect(True)
        self.window.configure(bg='#9225b8')
        try:self.window.attributes('-topmost',True)
        except tk.TclError:pass
        shell=tk.Frame(self.window,bg='#9225b8',padx=1,pady=1)
        shell.pack(fill='both',expand=True)
        body=tk.Frame(shell,bg='#25272d',padx=24,pady=20)
        body.pack(fill='both',expand=True)
        self.logo_image=None
        try:
            with Image.open(ROOT/'assets'/'automazionehc-mark.png') as source:
                logo=ImageOps.contain(source.convert('RGBA'),(82,82),Image.Resampling.LANCZOS)
            self.logo_image=ImageTk.PhotoImage(logo,master=self.window)
            tk.Label(body,image=self.logo_image,bg='#25272d',bd=0).pack(pady=(0,7))
        except (OSError,tk.TclError):
            pass
        tk.Label(body,text='AutomAzioneHC',
                 bg='#25272d',fg='#f4f4f5',font=('Segoe UI',16,'bold')).pack()
        self.status=tk.Label(body,text='Avvio in corso…',bg='#25272d',fg='#c6c8cf',
                             font=('Segoe UI',9))
        self.status.pack(pady=(12,8))
        self.track=tk.Canvas(body,width=300,height=5,bg='#191a1f',bd=0,
                             highlightthickness=0,takefocus=0)
        self.track.pack(fill='x')
        self.track.create_rectangle(0,0,300,5,fill='#191a1f',outline='',tags='track')
        self.track.create_rectangle(0,0,52,5,fill='#b52bd4',outline='',tags='fill')
        self.window.update_idletasks()
        width=max(360,self.window.winfo_reqwidth());height=max(220,self.window.winfo_reqheight())
        x=max(0,(root.winfo_screenwidth()-width)//2);y=max(0,(root.winfo_screenheight()-height)//2)
        self.window.geometry(f'{width}x{height}+{x}+{y}')
        self.window.deiconify();self.window.lift()
        self._animate()

    def present(self):
        try:
            self.window.update_idletasks()
            self.window.update()
        except tk.TclError:pass

    def set_status(self,message):
        try:
            if self.window.winfo_exists():self.status.configure(text=str(message))
        except tk.TclError:pass

    def _animate(self):
        self._animation_after=None
        try:
            if not self.window.winfo_exists() or self._closing:return
            width=max(1,self.track.winfo_width());segment=max(36,width//6)
            self._offset+=max(4,width//36)
            if self._offset>width:self._offset=-segment
            self.track.coords('fill',self._offset,0,self._offset+segment,5)
            self._animation_after=self.window.after(35,self._animate)
        except tk.TclError:pass

    def finish(self,callback):
        if self._closing:return
        self._closing=True;self.set_status('Pronto')
        try:
            self.track.coords('fill',0,0,max(1,self.track.winfo_width()),5)
            self.window.after(120,lambda:self._close_and_call(callback))
        except tk.TclError:self._close_and_call(callback)

    def _close_and_call(self,callback):
        self.close()
        callback()

    def close(self):
        if self._animation_after is not None:
            try:self.window.after_cancel(self._animation_after)
            except tk.TclError:pass
            self._animation_after=None
        try:
            if self.window.winfo_exists():self.window.destroy()
        except tk.TclError:pass

def zoom_preview_due(last_render,now):
    return last_render is None or now-last_render>=ZOOM_PREVIEW_MIN_INTERVAL-1e-9

def selection_bitmap_xbm_data(mask):
    """Encode a monochrome mask as XBM without initializing Pillow's save plugins."""
    import binascii
    import numpy as np
    pixels=np.asarray(mask,dtype=np.uint8)
    if pixels.ndim!=2:raise ValueError('La maschera XBM deve essere bidimensionale.')
    height,width=pixels.shape
    if height<1 or width<1:
        height=width=1
        pixels=np.zeros((1,1),dtype=np.uint8)
    packed=np.packbits(pixels!=0,axis=1,bitorder='little').reshape(-1).tobytes()
    values=(b'0x'+binascii.hexlify(packed,sep=b',').replace(b',',b',0x')).decode('ascii')
    return (f'#define im_width {width}\n#define im_height {height}\n'
            f'static char im_bits[] = {{\n{values}\n}};\n')

def selection_bitmap_tile_boxes(width,height,tile_width=320,tile_height=160):
    """Partition a rendered selection mask into bounded, non-overlapping tiles."""
    width=max(1,int(width));height=max(1,int(height))
    tile_width=max(1,int(tile_width));tile_height=max(1,int(tile_height))
    return tuple((x,y,min(width,x+tile_width),min(height,y+tile_height))
                 for y in range(0,height,tile_height)
                 for x in range(0,width,tile_width))

def rounded_rectangle_points(x1,y1,x2,y2,radius):
    """Canvas polygon points for a small rounded rectangle, clockwise."""
    import math
    radius=max(0.0,min(float(radius),(x2-x1)/2,(y2-y1)/2))
    points=[]
    for cx,cy,start in ((x2-radius,y1+radius,-90),(x2-radius,y2-radius,0),
                        (x1+radius,y2-radius,90),(x1+radius,y1+radius,180)):
        for step in range(5):
            angle=math.radians(start+step*90/4)
            points.append((cx+radius*math.cos(angle),cy+radius*math.sin(angle)))
    return [coordinate for point in points for coordinate in point]

def make_color_chip(parent,color,command,size=18,background='#272a2e'):
    """A compact, keyboard-neutral rounded color swatch for the tool palettes."""
    chip=tk.Canvas(parent,width=size,height=size,bg=background,highlightthickness=0,
                   bd=0,cursor='hand2',takefocus=True)
    shape=chip.create_polygon(rounded_rectangle_points(1,1,size-1,size-1,4),
        smooth=True,splinesteps=10,fill=color,outline='#68717b',width=1)
    chip.bind('<Button-1>',lambda event,value=color:command(value))
    chip.bind('<Enter>',lambda event,item=shape:chip.itemconfigure(item,outline='#20d9f2',width=2))
    chip.bind('<Leave>',lambda event,item=shape:chip.itemconfigure(item,outline='#68717b',width=1))
    chip.bind('<space>',lambda event,value=color:command(value))
    chip.bind('<Return>',lambda event,value=color:command(value))
    return chip

def next_surviving_video_frame(rows,current,deleted):
    current_row=bisect_left(rows,current)
    if current_row<len(rows) and rows[current_row]==current and current not in deleted:return current
    row=bisect_right(rows,current)
    while row<len(rows):
        candidate=rows[row]
        if candidate not in deleted:return candidate
        row+=1
    row=current_row-1
    while row>=0:
        candidate=rows[row]
        if candidate not in deleted:return candidate
        row-=1
    return None

def selection_outline_values(selection_mask,box,outline_size,fast_zoom=False):
    """Sample the selection mask for the visible marching-ants outline."""
    import numpy as np
    source_size=(box[2]-box[0],box[3]-box[1])
    if outline_size==source_size:
        return np.asarray(selection_mask.crop(box))
    integer_nearest_scale=all(min(source,target)>0 and max(source,target)%min(source,target)==0
                              for source,target in zip(source_size,outline_size))
    if integer_nearest_scale or fast_zoom:
        return np.asarray(selection_mask.transform(outline_size,Image.Transform.EXTENT,box,
                                                   resample=Image.Resampling.NEAREST))
    return np.asarray(selection_mask.crop(box).resize(outline_size,Image.Resampling.NEAREST))

def selection_vector_contours_usable(contours):
    """Allow tiny contours of up to four points beside a simple outline."""
    import cv2
    if not 0<len(contours)<=200:return False
    points=sum(len(contour) for contour in contours)
    return (8<=points<=20_000 and
            all(len(contour)<=4 or cv2.arcLength(contour,True)>=8
                for contour in contours))

def selection_outline_contour_path(contour):
    """Give one/two-pixel contours a visible closed vector path."""
    import numpy as np
    points=np.asarray(contour,dtype=np.float32).reshape(-1,2)
    if len(points)>=3:return points
    if not len(points):return points
    low=points.min(axis=0);high=np.maximum(points.max(axis=0),low+1.0)
    return np.asarray(((low[0],low[1]),(high[0],low[1]),
                       (high[0],high[1]),(low[0],high[1])),dtype=np.float32)

from upscale_ui import UpscaleUI
from tool_icons import TOOLS,tool_images,ToolTip,COLOR_INTENSITY_TOOL
from lasso_modes import LASSO_SHARED_TOOL,LASSO_INDEPENDENT_TOOL,LEGACY_LASSO_TOOL,LASSO_TOOLS,is_lasso_tool,lasso_tool_for_scope
from wand_modes import (LEGACY_WAND_TOOL,WAND_SHARED_TOOL,WAND_INDEPENDENT_TOOL,
                        WAND_TOOLS,is_wand_tool,independent_scope_for_wand,wand_tool_for_scope)
from brush_presets import BrushPresetUI
from folder_ui import FolderBatchUI
from image_batch import ImageBatchInterrupted
from animation_preview import AnimationPreview,_position_frame
from automation_presets import (PresetUI,default_preset,normalize_step_order,normalize_workflow,
                                add_step,remove_step,move_step,STEP_KEYS,STEP_LABELS)
from magnetic_lasso import magnetic_trace
from lasso_presets import LassoPresetUI
from input_modifiers import ALT_MASK
from lasso_angles import LassoAngleUI
from brush_lines import BrushLineUI
import brush_dynamics
import brush_effects
from selection_transform_ui import SelectionTransformUI
from layer_documents import LayerDocumentsUI,LAYER_TRANSFORM_COMMANDS
from layer_styles_ui import LayerStylesUI
from advanced_editing import AdvancedEditingUI,clone_overlay_patch
from command_palette import CommandPalette
from help_center import HelpCenter
from shortcuts import (load_bindings as load_shortcut_bindings,
                       install as install_shortcuts,
                       show_settings as show_shortcut_settings,
                       MENU_SHORTCUT_ACTIONS)
from document_tabs import APP_VARIANT_TITLE,path_key,tab_bounds_at
from project_format import PROJECT_EXTENSION, is_project_file
import localization


class Studio(BrushLineUI,AdvancedEditingUI,LayerDocumentsUI,SelectionTransformUI,UpscaleUI,FolderBatchUI,PresetUI,LassoPresetUI,BrushPresetUI,LassoAngleUI,LayerStylesUI):
    @property
    def selected_layer_ids(self):
        return self._selected_layer_ids

    @selected_layer_ids.setter
    def selected_layer_ids(self,identities):
        previous=getattr(self,'_selected_layer_ids',None)
        self._selected_layer_ids=identities if isinstance(identities,set) else set(identities)
        self.selected_layer_revision=0 if previous is None else getattr(self,'selected_layer_revision',0)+1

    @staticmethod
    def add_resize_grip_indicator(grip,edge,color='#b62bd6'):
        """Keep a forgiving hit area but draw only one-pixel resize lines."""
        if 'n' in edge:
            line=tk.Frame(grip,bg=color,bd=0,highlightthickness=0)
            line.place(relx=0,rely=0,relwidth=1,height=1)
        if 's' in edge:
            line=tk.Frame(grip,bg=color,bd=0,highlightthickness=0)
            line.place(relx=0,rely=1,relwidth=1,height=1,y=-1)
        if 'w' in edge:
            line=tk.Frame(grip,bg=color,bd=0,highlightthickness=0)
            line.place(relx=0,rely=0,relheight=1,width=1)
        if 'e' in edge:
            line=tk.Frame(grip,bg=color,bd=0,highlightthickness=0)
            line.place(relx=1,rely=0,relheight=1,width=1,x=-1)

    def __init__(self,root):
        self.root=root;root.title(APP_VARIANT_TITLE)
        self.shortcut_bindings=load_shortcut_bindings();self.menu_shortcut_items=[]
        root.bind('<Destroy>',self.close_video_frame_prefetch,add='+')
        self.brand_mark=None;self.window_icon_images=()
        try:
            root.iconbitmap(str(ROOT/'assets'/'automazionehc.ico'))
            with Image.open(ROOT/'assets'/'automazionehc-mark.png') as brand_image:
                brand_image=brand_image.convert('RGBA')
                self.brand_mark=ImageTk.PhotoImage(brand_image.resize((36,36),Image.Resampling.LANCZOS),master=root)
                self.window_icon_images=tuple(ImageTk.PhotoImage(
                    brand_image.resize((size,size),Image.Resampling.LANCZOS),master=root)
                    for size in (16,24,32,48,64))
            root.iconphoto(True,*self.window_icon_images)
        except (OSError,tk.TclError):
            self.brand_mark=None;self.window_icon_images=()
        root.geometry(f'{min(1400,root.winfo_screenwidth()-60)}x{min(900,root.winfo_screenheight()-100)}');root.minsize(1060,720)
        self.engine=Engine();self.doc=None;self.path=None;self.busy=False
        self.events=queue.Queue();self.redraw_id=None;self.zoom=1.;self.recenter=True;self.zoom_preview_timer=None;self.zoom_preview_last_render=None;self.zoom_preview_canvas_item=None;self.zoom_preview_source=None;self.zoom_preview_display_pixels=None;self.last_display_geometry=None;self.layer_preview_timer=None;self.composition_preview_timer=None
        self.ai_mask=None;self.ai_layer=None;self.auto_selection=False;self.ai_preview_rollback=None
        self.lasso_points=[];self.lasso_mode='replace';self.lasso_mode_control=tk.StringVar(value='replace');self.lasso_magnet_only_append=tk.BooleanVar(value=False);self.last_point=None;self.layer_marquee=None;self.lasso_trace_cache=None
        self.lasso_path_node=None;self.lasso_path_list=self.lasso_points;self.lasso_path_length=0;self.lasso_path_last=None;self.lasso_path_epoch=0
        self.lasso_history=[];self.closed_lasso=None;self.closed_lasso_stack=[];self.lasso_start_state=None;self.lasso_last_time=0;self.lasso_plus_key=None;self.lasso_key_ctrl=False;self.lasso_key_alt=False;self.lasso_key_shift=False;self.lasso_shift_toggled=False
        self.lasso_key_space=False;self.lasso_angle_step=tk.IntVar(value=45);self.lasso_angle_drag=None
        self.lasso_dragging=False;self.lasso_edit_drag=None;self.lasso_edit_suppress=False;self.lasso_press_start=None;self.lasso_combo_down=False;self.lasso_magnet_radius=tk.IntVar(value=12);self.lasso_magnet_color=tk.IntVar(value=12);self.lasso_magnet_opacity=tk.DoubleVar(value=5);self.lasso_magnet_use_color=tk.BooleanVar(value=True);self.lasso_magnet_use_opacity=tk.BooleanVar(value=True);self.lasso_magnet_target=None;self.lasso_magnet_trace_cache=None;self.lasso_click_only=False
        self.selection_move_state=None;self.pixel_move_state=None
        self.cached_revision=None;self.cached_document=None;self.layer_rows=[];self.only_selected=tk.BooleanVar(value=False);self.isolated_preview_cache=None;self.isolated_viewport_cache=None;self.moving_selected_source=None;self.layer_move_start=None
        self.video_paste_undo=[];self.transfer_clipboard=None;self.visibility_stroke=None;self.layers_deselected=False;self.selected_layer_ids=set();self.layer_drag=None;self.layer_name_entry=None
        self.layer_selection_anchor=None;self.video_selection_anchor=None
        self.automation_steps={key:tk.BooleanVar(value=key!='repeat_cleanup') for key in STEP_KEYS}
        self.automation_step_order=list(default_preset()['step_order'])
        self.automation_workflow=[];self.automation_step_vars={};self.automation_step_counts={};self.automation_step_amounts={}
        saved={}
        self.independent_selection=tk.BooleanVar(value=True);self.automation_control=tk.BooleanVar(value=True);self.selection_maps={};self.selection_owner=None;self.review_pending=None;self.layer_review_pending=None
        self.automation_crop=tk.BooleanVar(value=False)
        self.automation_export=tk.BooleanVar(value=False)
        self.automation_expand=tk.StringVar(value='0.2')
        self.automation_first_count=tk.StringVar(value='3');self.automation_second_count=tk.StringVar(value='1')
        self.automation_cleanup_count=tk.StringVar(value='1');self.automation_cleanup_expand=tk.StringVar(value='0.6')
        self.automation_cleanup_flatten=tk.BooleanVar(value=False)
        try:
            saved=json.loads(user_config_path('automation_config.json',
                legacy_path=ROOT/'automation_config.json').read_text(encoding='utf-8'))
            self.automation_control.set(bool(saved.get('control',True)));self.automation_step_order=normalize_step_order(saved);self.independent_selection.set(bool(saved.get('independent_selection',True)));self.automation_export.set(bool(saved.get('export',False)));self.automation_crop.set(bool(saved.get('crop_content',False)))
            if saved.get('version',0)>=4:
                self.automation_expand.set(str(saved.get('expand',.2)))
                self.automation_first_count.set(str(saved.get('first_count',3)));self.automation_second_count.set(str(saved.get('second_count',1)))
            self.automation_cleanup_count.set(str(saved.get('cleanup_count',1)));self.automation_cleanup_expand.set(str(saved.get('cleanup_expand',.6)))
            self.automation_cleanup_flatten.set(bool(saved.get('cleanup_flatten',saved.get('selection_flatten',False))))
            self.set_automation_workflow(normalize_workflow(saved))
        except (OSError,ValueError,TypeError): pass
        if not self.automation_workflow:self.set_automation_workflow(default_preset()['workflow'])
        self.model=tk.StringVar(value=list(MODELS)[0]);self.side=tk.StringVar(value='Automatica')
        self.tool=tk.StringVar(value='Naviga');self.view=tk.StringVar(value='Trasparenza')
        self.low=tk.IntVar(value=0);self.high=tk.IntVar(value=255);self.edge=tk.IntVar(value=0)
        self.feather=tk.DoubleVar(value=0);self.border_width=tk.IntVar(value=0)
        self.border_transparency=tk.IntVar(value=0);self.brush=tk.IntVar(value=15)
        self.clean=tk.BooleanVar(value=False)
        if saved.get('version',0)>=3 and len(saved.get('mask',[]))==6:
            try:
                for var,value in zip([self.low,self.high,self.edge,self.feather,self.border_width,self.border_transparency],saved['mask']): var.set(value)
                self.clean.set(bool(saved.get('clean',False)))
            except tk.TclError: pass
        self.export_format=tk.StringVar(value='PNG trasparente')
        self.selection_margin=tk.StringVar(value='1.0')
        self.selection_flatten=tk.BooleanVar(value=False);self.wand_stroke=None
        self.selection_flatten.set(bool(saved.get('selection_flatten',False)))
        self.show_delete_area=tk.BooleanVar(value=False);self.delete_colors_opaque=tk.BooleanVar(value=False);self.cursor_modifier_state=0
        self.show_unselected=tk.BooleanVar(value=True)
        self.deletion_color_enabled=[tk.BooleanVar(value=True) for _ in DELETION_COLORS];self.deletion_detail=tk.IntVar(value=10);self.lasso_strength=tk.IntVar(value=100);self.selection_percent_label=tk.StringVar(value='Selezione sotto cursore: —')
        self.selection_antialias=tk.BooleanVar(value=True);self.selection_feather=tk.DoubleVar(value=0)
        self.selection_feather_intensity=tk.IntVar(value=100)
        self.selection_feather_sharpness=tk.IntVar(value=0)
        self.wand_advanced=tk.BooleanVar(value=False)
        self.wand_keep_colors=tk.BooleanVar(value=False)
        self.wand_limit=tk.StringVar(value='1')
        self.selection_feather_lasso=tk.BooleanVar(value=False);self.selection_feather_wand=tk.BooleanVar(value=False)
        self.free_transform_state=None
        self.ai_adjust_cache=None;self.ai_preview_cache=None
        self.display_cache_key=None;self.display_cache_refs=None
        self.wand_tolerance=tk.IntVar(value=32);self.wand_contiguous=tk.BooleanVar(value=True);self.wand_mode=tk.StringVar(value='Nuova selezione')
        self.wand_weighted=tk.BooleanVar(value=False)
        self.wand_falloff=tk.IntVar(value=100)
        self.wand_channels={key:tk.BooleanVar(value=key in ('r','g','b'))
                            for key in ('r','g','b','hue','gray','lighter','darker')}
        self.preview_selection=tk.BooleanVar(value=False)
        self.preview_ai=tk.BooleanVar(value=True)
        self.status=tk.StringVar(value='Trascina un’immagine sulla tela per aggiungerla come livello; trascinala sulla barra delle schede per aprirla in un nuovo documento.')
        self.note=tk.StringVar(value='Documento modificabile • nessuna ricolorazione dei bordi')
        self.foreground=tk.StringVar(value='#000000');self.background=tk.StringVar(value='#ffffff')
        self.active_color_target=tk.StringVar(value='foreground');self.eyedropper_alt_down=False;self.eyedropper_cursor_item=None;self.color_control_last_action=None
        self.brush_opacity=tk.IntVar(value=100)
        # Keep the traditional hard default, but let the hardness slider work
        # immediately: “Netto” remains an explicit override in paint_at().
        self.brush_hardness=tk.IntVar(value=100);self.brush_edge=tk.StringVar(value='Graduale');self.brush_tip=tk.StringVar(value='Rotonda')
        self.brush_stabilization=tk.IntVar(value=0);self.brush_cursor_angle=0.0;self.paint_smoothed_point=None
        self.brush_spacing=tk.IntVar(value=0);self.brush_flow=tk.IntVar(value=100)
        self.clone_rotation=tk.DoubleVar(value=0.0)
        self.clone_flip_horizontal=tk.BooleanVar(value=False);self.clone_flip_vertical=tk.BooleanVar(value=False)
        self.adjustment_preview=None
        self.content_engine=tk.StringVar(value='PatchMatch');self.content_sampling=tk.StringVar(value='Auto');self.content_method=tk.StringVar(value='Texture e dettagli');self.content_patch=tk.IntVar(value=11);self.content_context=tk.IntVar(value=96);self.content_sample_all=tk.BooleanVar(value=True);self.content_adaptation=tk.StringVar(value='Predefinito')
        self.content_blend=tk.DoubleVar(value=0)
        self.cursor_position=None
        self.paint_stroke=None;self.paint_stroke_state=None;self.paint_dirty=None;self.paint_base_revision=None;self.paint_last_revision=None
        self.composition_damage=None;self.composition_damage_base_revision=None;self.composition_damage_revision=None;self.composition_damage_layer_indices=None
        self.middle_last=None
        self.pixel_grid=tk.BooleanVar(value=True);self.pixel_grid_items=[];self.pixel_grid_cache_key=None
        self.show_rulers=tk.BooleanVar(value=False);self.ruler_snap=tk.BooleanVar(value=False)
        self.ruler_zero_x_mode=tk.StringVar(value='sinistra');self.ruler_zero_y_mode=tk.StringVar(value='alto')
        self.ruler_zero_x_custom=0.0;self.ruler_zero_y_custom=0.0
        self.ruler_redraw_id=None;self.ruler_tick_size=1;self.guide_drag_state=None
        self.ruler_snap_latches={'vertical':None,'horizontal':None}
        self.layer_opacity=tk.IntVar(value=100);self.opacity_stroke=None
        self.layer_blend_mode=tk.StringVar(value='Normale');self.layer_lock_pixels=tk.BooleanVar(value=False)
        self.layer_lock_alpha=tk.BooleanVar(value=False);self.layer_lock_position=tk.BooleanVar(value=False)
        self.layer_clip_to_below=tk.BooleanVar(value=False);self.layer_options_sync=False
        self.video_resume=None
        self.video_info=None;self.video_results={};self.video_current=None;self.video_document=None;self.video_mode='original'
        self.video_stop=threading.Event();self.video_every=tk.StringVar(value='1');self.video_start=tk.StringVar(value='1');self.video_end=tk.StringVar(value='1')
        self.video_enabled=set();self.video_deleted=set();self.video_rows=[];self.video_row_by_index={};self._video_rows_signature=None;self.video_history=[]
        self.video_overlay=tk.BooleanVar(value=False);self.video_is_overlay=False
        self.panel_group_visibility=tk.BooleanVar(value=True)
        self.canvas_auto_select=tk.BooleanVar(value=True);self.video_offsets={};self.ants_phase=0;self.ants_vector_mode=False;self.ants_vector_contours=();self.ants_vector_items=[];self.ants_vector_box=None;self.ants_vector_size=None;self.ants_tile_mode=False;self.ants_tile_boxes=();self.ants_tile_items=[];self.ants_tile_generation=0;self.ants_tile_after=None;self.ants_tile_build=None;self.selection_vector_cache=None;self.selection_outline_cache=[];self.selection_animation=tk.BooleanVar(value=True);self.selection_animation_after=None
        self.crop_rect=None;self.crop_drag=None;self.crop_bounds_cache=None
        self.crop_snap=tk.BooleanVar(value=True);self.crop_distance=tk.IntVar(value=10)
        self.video_processed=tk.BooleanVar(value=True);self.video_label=tk.StringVar(value='Nessun video aperto')
        self.buttons=[]
        style=ttk.Style();style.theme_use('clam')
        surface='#272a2e';surface_raised='#30343a';surface_hover='#3a424b';canvas_bg='#202328'
        text_color='#e5e8ec';muted_text='#a8afb8';border='#3a3f46';accent='#5aa9ef'
        root.configure(bg=canvas_bg)
        style.configure('.',background=surface,foreground=text_color,fieldbackground='#1f2226',
                        bordercolor=border,lightcolor=surface,darkcolor='#22252a',font=('Segoe UI',9))
        style.configure('TFrame',background=surface)
        style.configure('TLabel',background=surface,foreground=text_color)
        # The command bar is a classic Tk frame, so give its ttk brand labels
        # the same background to avoid a dark rectangle behind the mark/title.
        style.configure('Brand.TLabel',background='#333333',foreground=text_color)
        style.configure('TButton',padding=(9,5),background=surface_raised,foreground=text_color,
                        bordercolor=border,lightcolor=surface_raised,darkcolor='#292c31',relief='flat')
        style.map('TButton',background=[('pressed','#355d7d'),('active',surface_hover)],
                  foreground=[('disabled','#858b93')],bordercolor=[('focus',accent)])
        style.configure('Donate.TButton',padding=(11,6),background='#9225b8',foreground='white',
                        bordercolor='#c851ed',font=('Segoe UI',9,'bold'),relief='flat')
        style.map('Donate.TButton',background=[('pressed','#6e168e'),('active','#ad37d2')],
                  foreground=[('disabled','#d4c7da')],bordercolor=[('focus','#20d9f2')])
        style.configure('CommandProgress.TLabel',background='#333333',foreground=text_color,
                        font=('Segoe UI',7))
        style.configure('TNotebook',background=canvas_bg,bordercolor=border,tabmargins=(2,2,2,0))
        style.configure('TNotebook.Tab',padding=(5,4),font=('Segoe UI',8),background=surface_raised,foreground=muted_text,
                        bordercolor=border,lightcolor=surface_raised,darkcolor=canvas_bg)
        style.map('TNotebook.Tab',background=[('selected','#414b56'),('active','#353b42')],
                  foreground=[('selected',text_color),('active',text_color)])
        style.configure('TLabelframe',background=surface,bordercolor=border,lightcolor=surface,darkcolor=surface)
        style.configure('TLabelframe.Label',background=surface,foreground='#c7d3df',font=('Segoe UI',9,'bold'))
        style.configure('TCheckbutton',background=surface,foreground=text_color,focuscolor=surface)
        style.map('TCheckbutton',background=[('active',surface)],foreground=[('disabled','#858b93')])
        style.configure('TRadiobutton',background=surface,foreground=text_color,focuscolor=surface)
        style.map('TRadiobutton',background=[('active',surface)])
        style.configure('TEntry',fieldbackground='#1f2226',foreground=text_color,bordercolor=border,
                        lightcolor='#1f2226',darkcolor='#1b1e22',insertcolor=text_color)
        style.configure('TCombobox',fieldbackground='#1f2226',foreground=text_color,
                        background=surface_raised,bordercolor=border,lightcolor=surface_raised,darkcolor='#24272c')
        style.map('TCombobox',fieldbackground=[('readonly','#1f2226')],foreground=[('readonly',text_color)],
                  selectbackground=[('readonly','#38536a')],selectforeground=[('readonly',text_color)])
        style.configure('TSpinbox',fieldbackground='#1f2226',foreground=text_color,
                        background=surface_raised,bordercolor=border,lightcolor=surface_raised,darkcolor='#24272c')
        style.configure('Horizontal.TProgressbar',thickness=5,background=accent,troughcolor='#1f2226')
        style.configure('TPanedwindow',background='#46515b')
        style.configure('Sash',sashthickness=12,gripcount=8)
        style.configure('DockTarget.TFrame',background='#263b48',relief='solid',borderwidth=1)
        root.option_add('*Scale.background',surface);root.option_add('*Scale.foreground',text_color)
        root.option_add('*Scale.troughColor','#1f2226');root.option_add('*Listbox.background','#1f2226')
        root.option_add('*Listbox.foreground',text_color);root.option_add('*Listbox.selectBackground','#365b79')
        root.option_add('*Listbox.selectForeground',text_color)
        top=tk.Frame(root,bg='#333333',padx=10,pady=6);top.pack(fill='x');self.command_bar=top
        self.commandbar_widgets=[];self.commandbar_pack_specs=[];self.commandbar_buttons={}
        def add_commandbar_widget(widget,side='left',visible=True,**pack_options):
            if visible:widget.pack(side=side,**pack_options)
            self.commandbar_widgets.append(widget)
            self.commandbar_pack_specs.append((widget,side,dict(pack_options)))
            return widget
        self.commandbar_rows=[[],[],[]]
        self.commandbar_handle=ttk.Label(top,text='⠿',font=('Segoe UI',15,'bold'),foreground='#20d9f2',cursor='fleur')
        add_commandbar_widget(self.commandbar_handle,padx=(0,7));self.commandbar_rows[0].append(self.commandbar_handle)
        self.commandbar_brand=None
        if self.brand_mark is not None:
            brand=ttk.Label(top,image=self.brand_mark,style='Brand.TLabel',padding=0)
            self.commandbar_brand=brand
            add_commandbar_widget(brand,padx=(0,7));self.commandbar_rows[0].append(brand)
        title=ttk.Label(top,text='AutomAzioneHC',font=('Segoe UI',15,'bold'),style='Brand.TLabel',padding=0)
        add_commandbar_widget(title,padx=(0,8));self.commandbar_rows[0].append(title)
        donation_button=self.button(top,'☕ Dona',self.open_donation_dialog)
        donation_button.configure(style='Donate.TButton')
        add_commandbar_widget(donation_button,padx=(0,8))
        self.commandbar_buttons['☕ Dona']=donation_button
        self.commandbar_rows[0].append(donation_button)
        self.ai_preview_indicator=tk.Label(top,text='⚠ ANTEPRIMA IA',font=('Segoe UI',8,'bold'),
            bg='#6b4b00',fg='#ffe08a',activebackground='#835c00',activeforeground='white',
            padx=7,pady=4,highlightthickness=1,highlightbackground='#ffd24a',cursor='hand2')
        add_commandbar_widget(self.ai_preview_indicator,padx=(0,8),visible=False)
        self.ai_preview_indicator.bind('<Button-1>',lambda event:self.select_panel('IA'))
        self.ai_preview_indicator_visible=False
        self.commandbar_rows[0].append(self.ai_preview_indicator)
        self.progress_text=tk.StringVar(master=root,value='')
        self.total_progress_text=tk.StringVar(master=root,value='')
        self.commandbar_progress_visible=False;self.progress_hide_after=None
        self.commandbar_total_progress_visible=False
        self.commandbar_progress_item_caption='Livello'
        self.commandbar_progress_frame=tk.Frame(top,bg='#333333',width=270,height=24)
        self.commandbar_progress_frame.pack_propagate(False);self.commandbar_progress_frame.grid_propagate(False)
        self.commandbar_progress_frame.grid_columnconfigure(1,weight=1)
        self.commandbar_progress_frame.grid_rowconfigure(0,weight=1)
        self.commandbar_progress_label=ttk.Label(self.commandbar_progress_frame,
                  textvariable=self.progress_text,width=4,anchor='w',style='CommandProgress.TLabel')
        self.commandbar_progress_label.grid(row=0,column=0,sticky='w',padx=(3,4),pady=0)
        self.phase_progress=CommandProgressBar(self.commandbar_progress_frame,mode='determinate',
                                               maximum=100,length=48)
        self.phase_progress.grid(row=0,column=1,sticky='ew',padx=(0,4),pady=0)
        self.commandbar_total_progress_label=ttk.Label(self.commandbar_progress_frame,
                  textvariable=self.total_progress_text,width=4,anchor='w',style='CommandProgress.TLabel')
        self.commandbar_total_progress_label.grid(row=1,column=0,sticky='w',padx=(3,4),pady=0)
        self.commandbar_total_progress=CommandProgressBar(self.commandbar_progress_frame,mode='determinate',
                                                          maximum=100,length=48)
        self.commandbar_total_progress.grid(row=1,column=1,sticky='ew',padx=(0,4),pady=0)
        self.commandbar_total_progress_label.grid_remove();self.commandbar_total_progress.grid_remove()
        add_commandbar_widget(self.commandbar_progress_frame,side='right',padx=4,visible=False)
        self.commandbar_rows[2].append(self.commandbar_progress_frame)
        for text,cmd in [('Nuovo',self.new_project),('Apri…',self.open),('Salva',self.save_project),('Esporta…',self.export)]:
            button=self.button(top,text,cmd);add_commandbar_widget(button,padx=2);self.commandbar_buttons[text]=button
            self.commandbar_rows[0 if text in ('Nuovo','Apri…') else 1].append(button)
        separator=ttk.Separator(top,orient='vertical')
        add_commandbar_widget(separator,fill='y',padx=10)
        for text,cmd in [('Annulla',self.undo),('Ripristina',self.redo),('⟲ Storia',self.open_edit_history)]:
            button=self.button(top,text,cmd);add_commandbar_widget(button,padx=2);self.commandbar_rows[1].append(button);self.commandbar_buttons[text]=button
        for text,cmd in [('Riconosci soggetto',self.recognize),('Cancella sfondo IA',self.remove_background),('Ingrandisci IA',self.open_upscale)]:
            button=self.button(top,text,cmd);add_commandbar_widget(button,side='right',padx=2);self.commandbar_rows[2].append(button);self.commandbar_buttons[text]=button
        self.commandbar_compact=None
        self.commandbar_last_width=0
        self.commandbar_short_labels={'Riconosci soggetto':'Riconosci IA',
            'Cancella sfondo IA':'Rimuovi sfondo','Ingrandisci IA':'Upscale IA'}
        top.bind('<Configure>',lambda event:self.layout_command_bar(),add='+')
        body=ttk.Frame(root);body.pack(fill='both',expand=True);self.main_body=body
        rail=tk.Frame(body,bg='#333333',padx=6,pady=10);rail.pack(side='left',fill='y')
        self.toolbox_rail=rail
        self.toolbox_handle=ttk.Label(rail,text='⠿  STRUMENTI',font=('Segoe UI',8,'bold'),
                                      foreground='#20d9f2',cursor='fleur')
        self.toolbox_handle.pack(anchor='w',padx=6,pady=(0,8))
        self.toolbox_instructions=ttk.Label(rail,text='Trascina le icone per riordinarle',font=('Segoe UI',7),foreground='#8e99a6',
                  wraplength=92)
        self.toolbox_instructions.pack(anchor='w',padx=6,pady=(0,5))
        toolbox=ttk.Frame(rail);toolbox.pack(anchor='w');self.toolbox=toolbox
        self.tool_icons=tool_images(root);self.tool_buttons={}
        self.tool_tips=[ToolTip(self.commandbar_handle,'Trascina la maniglia su uno dei quattro bordi per spostare la barra. Clic destro per scegliere finestra, dock o scheda; l’anteprima mostra il rilascio.'),
                        ToolTip(self.toolbox_handle,'Trascina la maniglia su un bordo per mettere Strumenti in alto, in basso o ai lati; vicino a Video/Livelli puoi agganciarla sopra, sotto o ai lati. Clic destro per scegliere la posizione.')]
        self.tool_tips.append(ToolTip(self.ai_preview_indicator,'Anteprima IA non applicata. Clicca per aprire i comandi Annulla, Cancella sfondo o Mantieni selezione.'))
        self.tool_order=normalize_tool_order(self.read_ui_preferences().get('tool_order'),TOOLS)
        self.tool_drag=None;self.tool_button_names={}
        for index,name in enumerate(self.tool_order):
            button=tk.Button(toolbox,image=self.tool_icons[name],command=lambda item=name:self.activate_tool(item),
                bg='#292d32',fg='white',activebackground='#394652',activeforeground='white',
                relief='flat',overrelief='flat',bd=0,highlightthickness=1,highlightbackground='#292d32',
                highlightcolor='#82b7e8',padx=3,pady=3,cursor='hand2',takefocus=True)
            button.grid(row=index//2,column=index%2,padx=2,pady=2)
            button.bind('<ButtonPress-1>',lambda e,item=name:self.tool_drag_press(e,item))
            button.bind('<B1-Motion>',self.tool_drag_motion)
            button.bind('<ButtonRelease-1>',lambda e,item=name:self.tool_drag_release(e,item))
            self.tool_buttons[name]=button;self.tool_button_names[str(button)]=name
            tip=({'Naviga':'Naviga: trascina per spostare la vista; con selezione automatica clicca e trascina un livello/frame.',
                  'Sposta livello':'Sposta livello o frame selezionati sulla tela.',
                  'Sposta selezione':'Trascina per spostare il bordo della selezione; i pixel dell’immagine restano fermi.',
                  'Sposta pixel selezionati':'Taglia e sposta i pixel coperti dalla selezione; la selezione segue lo spostamento.'}.get(name)
                 or ('Campiona un pixel: la selezione indica la percentuale di quel colore presente nei pixel.'
                     if name==COLOR_INTENSITY_TOOL else name+' · Trascina per riordinare'))
            self.tool_tips.append(ToolTip(button,tip))
        self.refresh_tool_button_states()
        self.rail_color_panel=ttk.LabelFrame(rail,text='Colore',padding=4)
        self.rail_color_panel.pack(fill='x',pady=(7,3))
        self.color_pair_canvas=tk.Canvas(self.rail_color_panel,width=88,height=60,bg='#333333',highlightthickness=0)
        self.color_pair_canvas.pack(anchor='center',pady=(0,2))
        self.color_pair_canvas.bind('<Button-1>',self.select_color_target_at)
        self.color_pair_canvas.bind('<Double-Button-1>',self.open_color_target_at)
        color_actions=ttk.Frame(self.rail_color_panel);color_actions.pack(fill='x',pady=(0,3));self.color_actions=color_actions
        self.color_swap_button=ttk.Button(color_actions,text='⇄',width=4,command=self.swap_colors)
        self.color_swap_button.pack(side='left',expand=True,fill='x',padx=(0,2))
        self.color_default_button=ttk.Button(color_actions,text='B/N',width=5,command=self.default_colors)
        self.color_default_button.pack(side='left',expand=True,fill='x',padx=(2,0))
        self.color_eyedropper_icon=ImageTk.PhotoImage(ImageTk.getimage(self.tool_icons['Contagocce']).resize((18,18),Image.Resampling.LANCZOS),master=root)
        self.color_picker_button=ttk.Button(self.rail_color_panel,text='Colore…',image=self.color_eyedropper_icon,compound='left',
                   command=self.choose_color)
        self.color_picker_button.pack(fill='x',pady=(0,3))
        self.color_target_label=ttk.Label(self.rail_color_panel,text='Primo piano',anchor='center')
        self.color_target_label.pack(fill='x',pady=(0,2))
        self.color_palette_expanded=tk.BooleanVar(master=root,value=True)
        self.palette_toggle_button=ttk.Button(self.rail_color_panel,text='Palette colori  ▾',
            command=self.toggle_color_palette)
        self.palette_toggle_button.pack(fill='x',pady=(1,3))
        self.rail_palette_frame=ttk.Frame(self.rail_color_panel)
        self.rail_palette_frame.pack(anchor='center',pady=(0,2))
        for index,color in enumerate(PAINT_COLORS):
            chip=make_color_chip(self.rail_palette_frame,color,self.set_color,size=17)
            chip.grid(row=index//4,column=index%4,padx=2,pady=2)
            self.tool_tips.append(ToolTip(chip,f'{PAINT_COLOR_NAMES[index]} · {color}'))
        self.color_palette_help=ttk.Label(self.rail_color_panel,text='Alt sulla tela: contagocce',image=self.color_eyedropper_icon,
                  compound='left',wraplength=78,foreground='#bbbbbb')
        self.color_palette_help.pack(anchor='w',pady=(2,0))
        self.eyedropper_cursor_icon=ImageTk.PhotoImage(ImageTk.getimage(self.tool_icons['Contagocce']).resize((36,36),Image.Resampling.LANCZOS),master=root)
        self.draw_color_swatches()
        self.toolbox_separator=ttk.Separator(rail)
        self.toolbox_separator.pack(fill='x',pady=12)
        self.tool_caption=tk.StringVar(value='Naviga')
        self.toolbox_caption=ttk.Label(rail,textvariable=self.tool_caption,wraplength=85,font=('Segoe UI',9,'bold'))
        self.toolbox_caption.pack(anchor='w',padx=6)
        self.toolbox_help=ttk.Label(rail,text='Tasto centrale:\nsposta la vista\n\nRotella: zoom\nCtrl+rotella: ↔\nShift+rotella: ↕',wraplength=85,foreground='#aaaaaa')
        self.toolbox_help.pack(anchor='w',padx=6,pady=10)
        self.workspace=ttk.Panedwindow(body,orient='horizontal');self.workspace.pack(fill='both',expand=True)
        main=ttk.Frame(self.workspace);self.workspace_main=main;self.workspace.add(main,weight=3)
        host=ttk.Frame(self.workspace,width=390);self.workspace.add(host,weight=1)
        self.workspace.pane(main,weight=3)
        self.workspace.pane(host,weight=1)
        self.panel_dock_frame=host;self.panel_group_side='right';self.panel_group_floating=False
        self.panel_group_geometry=None;self.panel_group_drag_state=None;self.panel_group_resize_state=None
        group_header=ttk.Frame(host,padding=(4,2));group_header.pack(fill='x')
        self.panel_group_handle=ttk.Label(group_header,text='⠿  PANNELLI · VIDEO / LIVELLI',
            foreground='#20d9f2',font=('Segoe UI',8,'bold'),cursor='fleur')
        self.panel_group_handle.pack(side='left',fill='x',expand=True)
        self.panel_group_dock_button=ttk.Button(group_header,text='↗',width=3,command=self.toggle_panel_group_floating)
        self.panel_group_dock_button.pack(side='right')
        self.panel_group_handle.bind('<ButtonRelease-1>',self.panel_group_drag_release,add='+')
        self.panel_group_handle.bind('<Button-3>',self.panel_group_menu)
        self.panel_group_dock_button.bind('<Button-3>',self.panel_group_menu)
        self.panel_group_close_callback=None
        # Resize handles are used while the whole Video/Layers dock floats.
        # When docked, the PanedWindow sash remains the resize control.
        self.panel_group_resize_edges={}
        for edge,cursor in (('n','sb_v_double_arrow'),('s','sb_v_double_arrow'),
                            ('e','sb_h_double_arrow'),('w','sb_h_double_arrow'),
                            ('nw','size_nw_se'),('ne','size_ne_sw'),('sw','size_ne_sw'),('se','size_nw_se')):
            grip=tk.Frame(host,bg='#333333',bd=0,highlightthickness=0,cursor=cursor)
            self.add_resize_grip_indicator(grip,edge)
            grip.bind('<ButtonPress-1>',lambda event,side=edge:self.panel_group_resize_start(event,side))
            self.panel_group_resize_edges[edge]=grip
        self.panel_dock_layout=ttk.Frame(host);self.panel_dock_layout.pack(fill='both',expand=True)
        self.panel_dock_layout.rowconfigure(1,weight=1)
        self.panel_dock_layout.columnconfigure(0,weight=0)
        self.panel_dock_layout.columnconfigure(1,weight=1,minsize=240)
        self.panel_dock_layout.columnconfigure(2,weight=0)
        # This notebook is an unmapped parking owner for the movable palette.
        # Keeping it out of panel_dock_layout prevents it changing Video/Layers.
        self.panel_context_dock=ttk.Frame(host,width=290,height=360)
        self.panel_context_notebook=ttk.Notebook(self.panel_context_dock)
        self.panel_context_visible=tk.BooleanVar(master=root,value=False)
        # The contextual icon strip is a separate PanedWindow pane, never a
        # child of the Video/Layers dock. It can sit beside that dock without
        # becoming part of its width or tab group.
        self.panel_context_rail=ttk.Frame(self.workspace,width=48,padding=(3,5))
        self.panel_context_rail.pack_propagate(False)
        # Top/bottom slots belong inside Video/Layers. Left/right slots are
        # separate workspace panes, so a toolbar docks beside the whole group
        # instead of covering its tabs and content.
        self.panel_dock_slots={
            'alto':ttk.Frame(self.panel_dock_layout),
            'centro':ttk.Frame(self.panel_dock_layout),
            'basso':ttk.Frame(self.panel_dock_layout),
            'sinistra':ttk.Frame(self.workspace,width=1),
            'destra':ttk.Frame(self.workspace,width=1),
        }
        self.panel_dock_slots['alto'].grid(row=0,column=1,sticky='ew')
        self.panel_dock_slots['centro'].grid(row=1,column=1,sticky='nsew')
        self.panel_dock_slots['basso'].grid(row=2,column=1,sticky='ew')
        self.context_options_button=tk.Button(self.panel_context_rail,command=self.context_options_icon_click,
            width=34,height=34,bd=1,relief='raised',bg='#29323a',activebackground='#435665',
            highlightthickness=1,highlightbackground='#20d9f2',cursor='hand2')
        self.context_options_button.bind('<ButtonPress-1>',self.context_options_icon_press,add='+')
        self.context_options_button.bind('<ButtonRelease-1>',
            lambda event:self.context_icon_release(event),add='+')
        self.context_options_button.pack(padx=1,pady=(0,5))
        self.context_options_tooltip=ToolTip(self.context_options_button,
            localization.tr('Opzioni dello strumento attivo'))
        self.tool_tips.append(self.context_options_tooltip)
        history_image=Image.new('RGBA',(36,36),(0,0,0,0));history_draw=ImageDraw.Draw(history_image)
        history_draw.arc((6,6,30,30),48,330,fill='#20d9f2',width=2)
        history_draw.polygon(((5,9),(12,9),(8,15)),fill='#20d9f2')
        history_draw.line(((18,11),(18,18),(23,21)),fill='#e8f4f8',width=2)
        self.history_panel_icon=ImageTk.PhotoImage(history_image,master=root)
        history_button=tk.Button(self.panel_context_rail,image=self.history_panel_icon,
            command=lambda:self.context_panel_icon_click('Storia'),width=34,height=34,bd=1,relief='raised',
            bg='#29323a',activebackground='#435665',highlightthickness=1,
            highlightbackground='#7699b8',cursor='hand2')
        history_button.bind('<ButtonPress-1>',lambda event:self.context_panel_icon_press(event,'Storia'),add='+')
        history_button.bind('<ButtonRelease-1>',
            lambda event:self.context_icon_release(event,'Storia'),add='+')
        history_button.image=self.history_panel_icon
        self.history_panel_button=history_button
        self.history_panel_tooltip=ToolTip(history_button,localization.tr('Storia'))
        self.tool_tips.append(self.history_panel_tooltip)
        self.dock=ttk.Panedwindow(self.panel_dock_slots['centro'],orient='vertical');self.dock.pack(fill='both',expand=True)
        upper=ttk.Frame(self.dock,height=370);lower=ttk.Frame(self.dock,height=380)
        self.dock.add(upper,weight=3);self.dock.add(lower,weight=2)
        self.dock.pane(upper,weight=3)
        self.dock.pane(lower,weight=2)
        self.paned_sash_drag=None
        self.bind_paned_sash_resize(self.workspace,'horizontal')
        self.bind_paned_sash_resize(self.dock,'vertical')
        self.item_panels=ttk.Notebook(upper);self.item_panels.pack(fill='both',expand=True)
        notebook=ttk.Notebook(lower);notebook.pack(fill='both',expand=True)
        self.panels=notebook;self.panel_tabs={}
        self.panel_home={};self.panel_groups={};self.panel_order={'items':[],'tools':[],'context':[]}
        self.panel_visibility={};self.panel_headers={};self.panel_header_titles={};self.panel_header_icons={};self.panel_dock_buttons={};self.panel_close_buttons={};self.panel_drag_handles={};self.panel_scroll_canvases={};self.panel_scrollbars={};self.panel_close_callbacks={};self.panel_resize_grips={};self.panel_resize_edges={}
        self.panel_floating={};self.panel_popovers=set();self.panel_collapsed=set();self.panel_geometry={};self.panel_layout_save_after=None
        self.panel_drag_state=None;self.panel_resize_state=None
        def make_panel(name,icon=None):
            owner=(self.item_panels if name in ('Livelli','Video') else
                   self.panel_context_notebook if name in CONTEXT_PANEL_NAMES else notebook)
            tab=tk.Frame(host,bg='#333333');owner.add(tab,text=self.dock_tab_title(name));self.panel_tabs[name]=tab
            group=('items' if owner is self.item_panels else
                   'context' if owner is self.panel_context_notebook else 'tools')
            self.panel_home[name]=owner;self.panel_groups[name]=group;self.panel_order[group].append(name)
            self.panel_visibility[name]=tk.BooleanVar(master=root,value=group!='context')
            header=ttk.Frame(tab)
            drag_handle=ttk.Label(header,text='⠿',foreground='#20d9f2',cursor='fleur',font=('Segoe UI',12,'bold'))
            drag_handle.pack(side='left',padx=(2,4));self.panel_drag_handles[name]=drag_handle
            drag_handle.bind('<ButtonPress-1>',lambda event,item=name:self.panel_drag_start(event,name=item))
            header.bind('<ButtonPress-1>',lambda event,item=name:self.panel_drag_start(event,name=item))
            self.tool_tips.append(ToolTip(drag_handle,'Trascina la scheda per riordinarla o spostarla nell’altro gruppo; doppio clic per staccarla. Menu destro: chiudi o sposta. Visualizza la riapre.'))
            if icon:
                icon_button=tk.Button(header,command=lambda item=name:self.panel_header_icon_click(item),
                    width=34,height=34,bd=1,relief='raised',bg='#29323a',activebackground='#435665',
                    highlightthickness=1,highlightbackground='#20d9f2',cursor='hand2')
                icon_button.bind('<ButtonPress-1>',
                    lambda event,item=name:self.panel_drag_start(event,name=item),add='+')
                self.panel_header_icons[name]=icon_button
            title=ttk.Label(header,text=name,font=('Segoe UI',9,'bold'))
            title.pack(side='left',fill='x',expand=True);self.panel_header_titles[name]=title
            title.bind('<ButtonPress-1>',lambda event,item=name:self.panel_drag_start(event,name=item))
            dock_button=ttk.Button(header,text='↙ Riaggancia',command=(
                lambda item=name:(self.reattach_context_palette(item) if item in CONTEXT_PANEL_NAMES
                                  else self.dock_panel(item))))
            dock_button.pack(side='right');self.panel_headers[name]=header;self.panel_dock_buttons[name]=dock_button
            close_button=ttk.Button(header,text='×',width=3,command=lambda item=name:self.hide_panel(item))
            close_button.pack(side='right');self.panel_close_buttons[name]=close_button
            tab.bind('<Configure>',lambda event,item=name:self.schedule_panel_layout_save(item),add='+')
            sc=tk.Canvas(tab,width=370,bg='#333333',highlightthickness=0)
            self.panel_scroll_canvases[name]=sc
            scrollbar=ttk.Scrollbar(tab,orient='vertical',command=sc.yview);self.panel_scrollbars[name]=scrollbar;scrollbar.pack(side='right',fill='y')
            sc.pack(side='left',fill='both',expand=True);sc.configure(yscrollcommand=scrollbar.set)
            grip=tk.Canvas(tab,width=16,height=16,bg='#333333',highlightthickness=0,
                           cursor='size_nw_se')
            grip.create_line(4,14,14,4,fill='#b62bd6',width=1)
            grip.create_line(8,14,14,8,fill='#b62bd6',width=1)
            grip.create_line(12,14,14,12,fill='#b62bd6',width=1)
            grip.bind('<ButtonPress-1>',lambda event,item=name:self.panel_resize_start(event,item))
            grip.bind('<B1-Motion>',self.panel_resize_motion,add='+')
            grip.bind('<ButtonRelease-1>',self.panel_resize_release,add='+')
            self.panel_resize_grips[name]=grip
            edge_grips={}
            for edge,cursor in (('n','sb_v_double_arrow'),('s','sb_v_double_arrow'),
                                ('e','sb_h_double_arrow'),('w','sb_h_double_arrow'),
                                ('nw','size_nw_se'),('ne','size_ne_sw'),('sw','size_ne_sw')):
                edge_grip=tk.Frame(tab,bg='#333333',bd=0,highlightthickness=0,cursor=cursor)
                self.add_resize_grip_indicator(edge_grip,edge)
                edge_grip.bind('<ButtonPress-1>',lambda event,item=name,side=edge:self.panel_resize_start(event,item,side))
                edge_grip.bind('<B1-Motion>',self.panel_resize_motion,add='+')
                edge_grip.bind('<ButtonRelease-1>',self.panel_resize_release,add='+')
                edge_grips[edge]=edge_grip
            self.panel_resize_edges[name]=edge_grips
            self.tool_tips.append(ToolTip(grip,'Trascina per ridimensionare il pannello'))
            panel=ttk.Frame(sc,padding=10);window=sc.create_window((0,0),window=panel,anchor='nw')
            self.panel_close_callbacks[name]=tab.register(lambda item=name:self.hide_panel(item))
            panel.bind('<Configure>',lambda e:sc.configure(scrollregion=sc.bbox('all')))
            sc.bind('<Configure>',lambda e:sc.itemconfigure(window,width=e.width))
            def scroll(event): sc.yview_scroll(-1 if event.delta>0 else 1,'units');return 'break'
            sc.bind('<MouseWheel>',scroll)
            return panel,sc,scroll
        layer_panel,layer_scroll,layer_wheel=make_panel('Livelli')
        for panel_owner in (self.item_panels,self.panels,self.panel_context_notebook):
            panel_owner.bind('<Button-3>',lambda event,owner=panel_owner:self.panel_tab_menu(event,owner),add='+')
            panel_owner.bind('<ButtonPress-1>',lambda event,owner=panel_owner:self.panel_drag_start(event,owner),add='+')
            panel_owner.bind('<Double-Button-1>',lambda event,owner=panel_owner:self.panel_tab_double_click(event,owner),add='+')
        ai_panel,ai_scroll,ai_wheel=make_panel('IA')
        tool_panel,tool_scroll,tool_wheel=make_panel('Strumento','⚙')
        property_panel,property_scroll,property_wheel=make_panel('Proprietà','◈')
        style_panel,style_scroll,style_wheel=make_panel('Stili')
        self.build_layer_styles_panel(style_panel)
        selection_panel,selection_scroll,selection_wheel=make_panel('Selezione')
        automation_panel,automation_scroll,automation_wheel=make_panel('Automazioni')
        ttk.Label(automation_panel,text='SCONTORNO AUTOMATICO',font=('Segoe UI',10,'bold')).pack(anchor='w')
        ttk.Checkbutton(automation_panel,text='Selezioni indipendenti per livello / frame',variable=self.independent_selection,command=self.switch_selection_mode).pack(anchor='w',pady=4)
        self.build_folder_upscale_controls(automation_panel)
        self.automation_sequence_box=ttk.LabelFrame(automation_panel,text='SEQUENZA DI SELEZIONE E PULIZIA',padding=7);self.automation_sequence_box.pack(fill='x',pady=5)
        self.automation_sequence_rows=ttk.Frame(self.automation_sequence_box);self.automation_sequence_rows.pack(fill='x')
        self.automation_add_step_key=tk.StringVar(value='')
        self.refresh_automation_steps()
        output_box=ttk.LabelFrame(automation_panel,text='OUTPUT (DOPO LA PULIZIA)',padding=7);output_box.pack(fill='x',pady=5)
        ttk.Checkbutton(output_box,text='Ritaglia immagine / frame al contenuto',variable=self.automation_crop).pack(anchor='w',pady=3)
        ttk.Checkbutton(output_box,text='Esporta il risultato dopo l’automazione',variable=self.automation_export).pack(anchor='w',pady=3)
        self.button(automation_panel,'Esegui solo salvataggio / esportazione…',lambda:self.export_active_frames() if self.video_info else self.export()).pack(fill='x',pady=4)
        ttk.Separator(automation_panel).pack(fill='x',pady=8)
        ttk.Label(automation_panel,text='PARAMETRI IA CONDIVISI',font=('Segoe UI',10,'bold')).pack(anchor='w')
        ttk.Label(automation_panel,text='Sono gli stessi controlli della scheda IA: modificarli qui li aggiorna anche lì.',wraplength=275).pack(anchor='w',pady=5)
        for label,var,lo,hi,res in [('Soglia sfondo',self.low,0,100,1),('Soglia soggetto',self.high,155,255,1),
            ('Bordo IA (px)',self.edge,-5,5,1),('Sfumatura IA (px)',self.feather,0,3,.1),
            ('Fascia trasparenza (px)',self.border_width,0,20,1),('Trasparenza fascia (%)',self.border_transparency,0,100,1)]:
            ttk.Label(automation_panel,text=label).pack(anchor='w')
            tk.Scale(automation_panel,variable=var,from_=lo,to=hi,resolution=res,orient='horizontal',highlightthickness=0,command=lambda _:self.schedule()).pack(fill='x')
        ttk.Checkbutton(automation_panel,text='Correggi aloni nella prima cancellazione',variable=self.clean,command=self.schedule).pack(anchor='w',pady=5)
        self.automation_actions=ttk.LabelFrame(automation_panel,text='AZIONI AUTOMAZIONE',padding=8);self.automation_actions.pack(fill='x',pady=6)
        for text,command in [('▶ Esegui automazione',self.run_automation),('Esegui sul solo frame selezionato',self.run_single_frame_automation),('Continua dopo errore…',self.continue_video_batch),('Ripristina sequenza base',self.reset_automation),('Salva configurazione',self.save_automation_config)]:
            self.button(self.automation_actions,text,command).pack(fill='x',pady=3)
        ttk.Label(automation_panel,text='Base: 3 Canc iniziali, bordo 0,2 px, 1 Canc finale. Ogni passaggio può essere disattivato. I parametri IA sono condivisi, senza valori nascosti. Ctrl+Z annulla tutta la sequenza. Per confrontare due prove, riparti sempre dalla stessa immagine originale.',wraplength=275).pack(anchor='w',pady=10)
        folder_panel,folder_scroll,folder_wheel=make_panel('Cartella');self.build_folder_panel(folder_panel)
        history_panel,history_scroll,history_wheel=make_panel('Storia','↶')
        self.panel_context_buttons={'Strumento':self.context_options_button,'Storia':self.history_panel_button}
        self._palette_anchor_job=None
        for widget in (self.root,self.panel_context_rail,*self.panel_context_buttons.values()):
            for sequence in ('<Configure>','<Map>'):
                widget.bind(sequence,self.queue_palette_anchor,add='+')
        self.root.bind('<FocusIn>',self.queue_palette_anchor,add='+')
        for name in self.panel_context_buttons:
            self.panel_tabs[name].bind('<Unmap>',self.queue_palette_anchor,add='+')
        self.refresh_context_panel_rail()
        self.build_preset_controls(automation_panel)
        self.preset_combo.master.pack_configure(before=automation_panel.winfo_children()[0])
        self.automation_actions.pack_configure(before=self.preset_combo.master)
        self.root.after_idle(self.restore_preferred_preset)
        video_panel,video_scroll,video_wheel=make_panel('Video')
        self.button(video_panel,'Apri video…',self.open_video).pack(fill='x',pady=5)
        self.button(video_panel,'Riproduci animazione…',self.play_video_animation).pack(fill='x',pady=5)
        ttk.Label(video_panel,textvariable=self.video_label,wraplength=275).pack(anchor='w',pady=5)
        self.video_only_selected_check=ttk.Checkbutton(video_panel,text='Mostra solo i frame selezionati',variable=self.only_selected,command=self.toggle_selected_view)
        self.video_only_selected_check.pack(anchor='w',pady=4)
        video_list_frame=ttk.Frame(video_panel);video_list_frame.pack(fill='x',pady=5)
        self.video_list_items=tk.StringVar(value=())
        self.video_list=tk.Listbox(video_list_frame,listvariable=self.video_list_items,height=9,exportselection=False,selectmode='extended',selectbackground='#1769aa',selectforeground='white',activestyle='dotbox')
        self.video_list.pack(side='left',fill='both',expand=True)
        vscroll=ttk.Scrollbar(video_list_frame,command=self.video_list.yview);vscroll.pack(side='right',fill='y')
        self.video_list.configure(yscrollcommand=vscroll.set)
        self.video_list.bind('<<ListboxSelect>>',self.select_video_frame)
        self.video_list.bind('<Button-1>',self.video_list_press)
        self.video_list.bind('<Button-3>',self.video_context_menu)
        self.video_list.bind('<B1-Motion>',self.video_visibility_motion)
        self.video_list.bind('<ButtonRelease-1>',self.visibility_release)
        self.video_list.bind('<Double-Button-1>',lambda e:'break' if e.x<=28 else (self.toggle_video_selected(),'break')[1])
        row=ttk.Frame(video_panel);row.pack(fill='x')
        self.button(row,'Attiva tutti',lambda:self.set_video_all(True)).pack(side='left',padx=2)
        self.button(row,'Disattiva tutti',lambda:self.set_video_all(False)).pack(side='left',padx=2)
        self.button(video_panel,'Attiva solo elaborati',self.activate_processed_frames).pack(fill='x',pady=3)
        self.button(video_panel,'Esporta frame attivi…',self.export_active_frames).pack(fill='x',pady=3)
        self.button(video_panel,'Attiva/disattiva selezionati',self.toggle_video_selected).pack(fill='x',pady=3)
        ttk.Checkbutton(video_panel,text='Vista livelli: mostra insieme i frame attivi',variable=self.video_overlay,command=self.refresh_video_overlay).pack(anchor='w',pady=5)
        self.button(video_panel,'Modifica solo il frame selezionato',self.edit_selected_video_frame).pack(fill='x',pady=3)
        ttk.Label(video_panel,text='Clic sul pallino: mostra/nasconde il frame. Nella vista livelli i frame opachi coprono quelli sotto.',wraplength=275).pack(anchor='w',pady=3)
        self.button(video_panel,'Galleria di tutti i frame…',self.video_gallery).pack(fill='x',pady=4)
        ttk.Checkbutton(video_panel,text='Mostra frame elaborati, se disponibili',variable=self.video_processed,command=self.reload_video_frame).pack(anchor='w',pady=5)
        for label,var in [('Primo frame',self.video_start),('Ultimo frame',self.video_end),('Elabora ogni N frame',self.video_every)]:
            ttk.Label(video_panel,text=label).pack(anchor='w')
            ttk.Spinbox(video_panel,from_=1,to=1000000,textvariable=var,width=10).pack(anchor='w',pady=3)
        ttk.Label(video_panel,text='N=1: tutti. N=2: uno sì e uno no. N=3: uno ogni tre. Parte dal Primo frame.',wraplength=275).pack(anchor='w',pady=5)
        self.button(video_panel,'Automazione sul solo frame selezionato',self.run_single_frame_automation).pack(fill='x',pady=5)
        self.button(video_panel,'Automazione sui frame…',self.run_video_automation).pack(fill='x',pady=5)
        self.button(video_panel,'Continua dopo errore…',self.continue_video_batch).pack(fill='x',pady=4)
        ttk.Button(video_panel,text='Interrompi lettura / elaborazione',command=self.video_stop.set).pack(fill='x',pady=5)
        ttk.Label(video_panel,text='Usa la configurazione della scheda Automazioni sui frame originali. Salva una nuova sequenza PNG trasparente; i frame saltati non vengono elaborati.',wraplength=275).pack(anchor='w',pady=5)
        panel=layer_panel
        ttk.Label(panel,text='LIVELLI',font=('Segoe UI',10,'bold')).pack(anchor='w')
        ttk.Checkbutton(panel,text='Mostra solo selezionati',variable=self.only_selected,command=self.toggle_selected_view).pack(anchor='w',pady=4)
        visibility_row=ttk.Frame(panel);visibility_row.pack(fill='x',pady=3)
        self.button(visibility_row,'Attiva tutti',lambda:self.set_layer_all(True)).pack(side='left',padx=2)
        self.button(visibility_row,'Disattiva tutti',lambda:self.set_layer_all(False)).pack(side='left',padx=2)
        layer_list_frame=ttk.Frame(panel);layer_list_frame.pack(fill='x',pady=5)
        self.layer_list_items=tk.StringVar(value=())
        self.layer_list=tk.Listbox(layer_list_frame,listvariable=self.layer_list_items,height=8,exportselection=False,selectmode='extended',selectbackground='#1769aa',selectforeground='white',activestyle='dotbox')
        self.layer_list.pack(side='left',fill='both',expand=True)
        layer_bar=ttk.Scrollbar(layer_list_frame,command=self.layer_list.yview);layer_bar.pack(side='right',fill='y');self.layer_list.configure(yscrollcommand=layer_bar.set)
        self.layer_list.bind('<ButtonPress-1>',self.layer_press)
        self.layer_list.bind('<<ListboxSelect>>',self.select_layer)
        self.layer_list.bind('<B1-Motion>',self.layer_motion)
        self.layer_list.bind('<ButtonRelease-1>',self.layer_release)
        self.layer_list.bind('<Button-3>',self.layer_context_menu)
        for widget in (self.layer_list,self.video_list):
            widget.bind('<B1-Leave>',self.stop_list_autoscroll)
            widget.bind('<B1-Enter>',self.stop_list_autoscroll)
        row=ttk.Frame(panel);row.pack(fill='x')
        for text,cmd in [('Nuovo',self.new_layer),('Visibile',self.toggle_layer),('Elimina',self.remove_layer)]:
            self.button(row,text,cmd).pack(side='left',padx=2)
        self.button(panel,'Duplica livello · Ctrl+J',self.duplicate_layer).pack(fill='x',pady=3)
        transforms=ttk.LabelFrame(panel,text='Trasforma livelli selezionati',padding=4);transforms.pack(fill='x',pady=4)
        for index,(label,operation) in enumerate(LAYER_TRANSFORM_COMMANDS):
            self.button(transforms,label,lambda value=operation:self.transform_layers(value)).grid(row=index//2,column=index%2,sticky='ew',padx=2,pady=2)
        transforms.columnconfigure(0,weight=1);transforms.columnconfigure(1,weight=1)
        row=ttk.Frame(panel);row.pack(fill='x',pady=4)
        for text,cmd in [('Sopra',lambda:self.reorder_layer(True)),('Sotto',lambda:self.reorder_layer(False)),('Rinomina',self.rename_layer)]:
            self.button(row,text,cmd).pack(side='left',padx=2)
        row=ttk.Frame(panel);row.pack(fill='x',pady=4)
        self.button(row,'Unisci sotto',self.merge_down).pack(side='left',padx=2)
        self.button(row,'Unisci visibili',self.merge_visible).pack(side='left',padx=2)
        self.button(panel,'Unisci selezionati',self.merge_selected).pack(fill='x',pady=3)
        self.layer_list.bind('<Double-Button-1>',lambda e:(self.rename_layer(),'break')[1])
        ttk.Label(panel,text='In alto = davanti. [●] visibile, [○] nascosto. Le modifiche agiscono solo sul livello evidenziato.',wraplength=245).pack(anchor='w',pady=4)
        ttk.Separator(panel).pack(fill='x',pady=8)
        panel=ai_panel
        ttk.Label(panel,text='SELEZIONE IA',font=('Segoe UI',10,'bold')).pack(anchor='w')
        self.ai_preview_banner=tk.Frame(panel,bg='#6b4b00',highlightbackground='#ffd24a',highlightthickness=2,padx=7,pady=6)
        tk.Label(self.ai_preview_banner,text='ANTEPRIMA IA ATTIVA',font=('Segoe UI',10,'bold'),bg='#6b4b00',fg='#ffe08a').pack(anchor='w')
        tk.Label(self.ai_preview_banner,text='I pixel non sono ancora stati modificati. Scegli come proseguire:',wraplength=245,justify='left',bg='#6b4b00',fg='white').pack(anchor='w',pady=(2,5))
        self.button(self.ai_preview_banner,'Annulla anteprima',self.cancel_ai_preview).pack(fill='x',pady=2)
        self.button(self.ai_preview_banner,'Cancella sfondo IA',self.remove_background).pack(fill='x',pady=2)
        self.button(self.ai_preview_banner,'Mantieni selezione',self.keep_ai_selection).pack(fill='x',pady=2)
        self.ai_model_combo=ttk.Combobox(panel,textvariable=self.model,values=list(MODELS),state='readonly')
        self.ai_model_combo.pack(fill='x',pady=5)
        ttk.Label(panel,text='Analisi BiRefNet (InSPyReNet: 1024 fissi)',wraplength=245).pack(anchor='w')
        ttk.Combobox(panel,textvariable=self.side,values=['Automatica','256','384','512','640','768','1024'],state='readonly').pack(fill='x',pady=5)
        for label,var,lo,hi,res in [
            ('Soglia sfondo',self.low,0,100,1),('Soglia soggetto',self.high,155,255,1),
            ('Bordo: restringi − / amplia + (px)',self.edge,-5,5,1),('Sfumatura (px)',self.feather,0,3,.1),
            ('Fascia trasparenza (px, 0=disattiva)',self.border_width,0,20,1),
            ('Trasparenza della fascia (%)',self.border_transparency,0,100,1)]:
            ttk.Label(panel,text=label,wraplength=245).pack(anchor='w',pady=(4,0))
            tk.Scale(panel,variable=var,from_=lo,to=hi,resolution=res,orient='horizontal',highlightthickness=0,
                     command=lambda _:self.schedule()).pack(fill='x')
        ttk.Checkbutton(panel,text='Correggi aloni nel ritaglio IA',variable=self.clean,command=self.schedule).pack(anchor='w',pady=4)
        ttk.Checkbutton(panel,text='Anteprima parametri IA',variable=self.preview_ai,command=self.preview_ai_changed).pack(anchor='w',pady=4)
        ttk.Label(panel,text='Riconosci crea una selezione. Cancella sfondo IA applica questi parametri ai pixel. Per cambiare un ritaglio già applicato, prima usa Annulla.',wraplength=245).pack(anchor='w',pady=4)
        ttk.Separator(panel).pack(fill='x',pady=8)
        panel=layer_panel
        ttk.Label(panel,text='Opacità livello (0 = trasparente, 100 = piena)').pack(anchor='w')
        opacity_scale=tk.Scale(panel,variable=self.layer_opacity,from_=0,to=100,orient='horizontal',command=self.set_layer_opacity,highlightthickness=0)
        opacity_scale.pack(fill='x')
        opacity_scale.bind('<ButtonRelease-1>',lambda e:setattr(self,'opacity_stroke',None))
        options=ttk.LabelFrame(panel,text='Opzioni livello',padding=5);options.pack(fill='x',pady=4)
        ttk.Label(options,text='Modalità fusione').pack(anchor='w')
        self.layer_blend_combo=ttk.Combobox(options,textvariable=self.layer_blend_mode,state='readonly',
            values=('Normale','Moltiplica','Scolora','Sovrapponi','Scurisci','Schiarisci','Differenza','Aggiungi'))
        self.layer_blend_combo.pack(fill='x',pady=(0,3));self.layer_blend_combo.bind('<<ComboboxSelected>>',self.apply_layer_options)
        locks=ttk.Frame(options);locks.pack(fill='x')
        for label,variable in (('Blocca pixel',self.layer_lock_pixels),
                               ('Blocca trasparenza',self.layer_lock_alpha),
                               ('Blocca posizione',self.layer_lock_position),
                               ('Ritaglia al livello sotto',self.layer_clip_to_below)):
            ttk.Checkbutton(locks,text=label,variable=variable,command=self.apply_layer_options).pack(anchor='w')
        groups=ttk.Frame(options);groups.pack(fill='x',pady=(4,0))
        self.button(groups,'Raggruppa selezionati',self.group_selected_layers).pack(fill='x',pady=1)
        group_row=ttk.Frame(groups);group_row.pack(fill='x')
        self.button(group_row,'Separa gruppo',self.ungroup_selected_layers).pack(side='left',fill='x',expand=True,padx=(0,2))
        self.button(group_row,'Seleziona gruppo',self.select_active_group).pack(side='left',fill='x',expand=True,padx=(2,0))
        self.button(groups,'Mostra/Nascondi gruppo',self.toggle_active_group_visibility).pack(fill='x',pady=1)
        ttk.Separator(panel).pack(fill='x',pady=8)
        self.tool_option_sections=[]
        def tool_group(title,tools):
            group=ttk.LabelFrame(tool_panel,text=title,padding=8);group.pack(fill='x',pady=5)
            self.tool_option_sections.append((group,tools));return group
        def feather_fields(parent):
            for label,var,minimum,step in [('Sfumatura (px)',self.selection_feather,0,.1),
                                           ('Intensità sfumatura (%)',self.selection_feather_intensity,1,1),
                                           ('Nettezza bordo (%)',self.selection_feather_sharpness,0,1)]:
                row=ttk.Frame(parent);row.pack(fill='x',pady=2)
                ttk.Label(row,text=label).pack(side='left')
                ttk.Spinbox(row,from_=minimum,to=100,textvariable=var,width=7,increment=step).pack(side='right')
        panel=tool_group('Laccio poligonale',LASSO_TOOLS)
        ttk.Label(panel,text='Laccio: Invio/doppio clic chiude. + oppure Alt aggiunge, Ctrl sottrae. Tasto centrale + trascina sposta la vista con ogni strumento.',wraplength=275).pack(anchor='w',pady=3)
        self.button(panel,'Chiudi laccio',self.close_lasso).pack(fill='x',pady=3)
        lasso_modes=ttk.LabelFrame(panel,text='Modalità laccio',padding=4);lasso_modes.pack(fill='x',pady=3)
        ttk.Label(lasso_modes,text='Nessun tasto: nuova selezione verde.\nAlt: aggiungi. Ctrl: sottrai.\nCtrl+Shift: inverti il laccio in corso.',wraplength=275).pack(anchor='w')
        self.build_lasso_presets(panel)
        ttk.Checkbutton(panel,text='Antialias laccio · bordo più regolare',variable=self.selection_antialias).pack(anchor='w',pady=3)
        ttk.Label(panel,text='L’antialias assegna valori parziali ai pixel sul bordo, riducendo l’effetto a scalini. La sfumatura invece ammorbidisce il contorno su una fascia più ampia.',wraplength=275).pack(anchor='w',pady=(0,4))
        ttk.Checkbutton(panel,text='Applica automaticamente al laccio',variable=self.selection_feather_lasso).pack(anchor='w',pady=3)
        feather_fields(panel)
        ttk.Label(panel,text='Alt+clic sulla linea: aggiungi un punto. Alt+trascina: spostalo. Ctrl+clic sul punto: elimina. Shift: calamita; Ctrl+Shift: scambia +/−.',wraplength=275).pack(anchor='w',pady=3)
        ttk.Checkbutton(panel,text='Con Shift, punti solo sui bordi agganciati (Ctrl+A)',variable=self.lasso_magnet_only_append,command=self.update_lasso_magnet_mode).pack(anchor='w',pady=3)
        angle_row=ttk.Frame(panel);angle_row.pack(fill='x',pady=3)
        ttk.Label(angle_row,text='Angoli con Spazio · passo (°)').pack(side='left')
        ttk.Combobox(angle_row,textvariable=self.lasso_angle_step,values=(15,30,45,60,90),state='readonly',width=5).pack(side='right')
        ttk.Label(panel,text='Tieni Spazio per linee dritte; l’anteprima mostra il punto prima del clic. Spazio dà priorità all’angolo rispetto alla calamita.',wraplength=275).pack(anchor='w',pady=3)
        self.lasso_angle_step.trace_add('write',lambda *args:self.draw_lasso_preview())
        magnet_row=ttk.Frame(panel);magnet_row.pack(fill='x',pady=3)
        ttk.Label(magnet_row,text='Raggio magnete (px sullo schermo)').pack(side='left')
        ttk.Spinbox(magnet_row,from_=2,to=40,textvariable=self.lasso_magnet_radius,width=5).pack(side='right')
        for label,enabled,var,lo,hi,step in [
            ('Differenza colore (0–255)',self.lasso_magnet_use_color,self.lasso_magnet_color,0,255,1),
            ('Differenza trasparenza (alpha, %)',self.lasso_magnet_use_opacity,self.lasso_magnet_opacity,0,100,.1)]:
            magnet_option=ttk.Frame(panel);magnet_option.pack(fill='x',pady=3)
            ttk.Checkbutton(magnet_option,text=label,variable=enabled,command=self.refresh_lasso_magnet_preview).pack(side='left')
            threshold=ttk.Spinbox(magnet_option,from_=lo,to=hi,increment=step,textvariable=var,width=6,command=self.refresh_lasso_magnet_preview);threshold.pack(side='right')
            threshold.bind('<Return>',lambda e:self.refresh_lasso_magnet_preview());threshold.bind('<FocusOut>',lambda e:self.refresh_lasso_magnet_preview())
        ttk.Label(panel,text='Differenza minima per agganciare: abbassa per bordi deboli, alza per bordi netti. Basta una delle due soglie attive. Bianco/nero: usa Colore; alpha misura la trasparenza reale del livello, non la luminosità né l’anteprima IA.',wraplength=330).pack(anchor='w',pady=4)
        strength_row=ttk.Frame(panel);strength_row.pack(fill='x',pady=3)
        ttk.Label(strength_row,text='Intensità laccio (%)').pack(side='left')
        ttk.Spinbox(strength_row,from_=1,to=100,textvariable=self.lasso_strength,width=7).pack(side='right')
        panel=tool_group('Ritaglia',('Ritaglia',))
        ttk.Checkbutton(panel,text='Magnete sui pixel visibili',variable=self.crop_snap).pack(anchor='w')
        ttk.Label(panel,text='Distanza aggancio (pixel sullo schermo)').pack(anchor='w')
        ttk.Spinbox(panel,from_=1,to=50,textvariable=self.crop_distance,width=6).pack(anchor='w')
        self.button(panel,'Adatta ritaglio al contenuto',self.crop_to_content).pack(fill='x',pady=4)
        self.button(panel,'Applica ritaglio',self.apply_crop).pack(fill='x',pady=4)
        self.button(panel,'Annulla riquadro ritaglio',self.cancel_crop).pack(fill='x',pady=4)
        ttk.Label(panel,text='Trascina per disegnare un riquadro, oppure sposta i bordi. Puoi estenderli oltre l’immagine: le nuove aree saranno trasparenti. Invio applica. Nella sovrapposizione video modifica tutti i frame attivi.',wraplength=275).pack(anchor='w',pady=4)
        panel=tool_group('Selezione per intensità',(COLOR_INTENSITY_TOOL,))
        ttk.Label(panel,text='Clicca un pixel per campionare il colore. Ogni pixel riceve una selezione proporzionale alla quantità di quel colore: il campione è al 100%, le componenti più deboli restano parzialmente selezionate. Ctrl sottrae, Alt o + aggiunge.',wraplength=275).pack(anchor='w')
        panel=selection_panel
        ttk.Label(panel,text='Ambito della selezione').pack(anchor='w')
        ttk.Radiobutton(panel,text='1 — condivisa tra i livelli',variable=self.independent_selection,value=False,command=self.switch_selection_mode).pack(anchor='w')
        ttk.Radiobutton(panel,text='∞ — indipendente per livello / frame',variable=self.independent_selection,value=True,command=self.switch_selection_mode).pack(anchor='w')
        ttk.Checkbutton(panel,text='Seleziona livello / frame con clic sulla tela',variable=self.canvas_auto_select).pack(anchor='w',pady=5)
        fill_tool_panel=tool_group('Riempi',('Riempi',))
        basic_fill=ttk.LabelFrame(fill_tool_panel,text='Riempimento colore',padding=5);basic_fill.pack(fill='x',pady=3)
        self.button(basic_fill,'Riempi la selezione',self.fill_selection).pack(fill='x',pady=2)
        ttk.Label(basic_fill,text='Usa il colore di primo piano dalla barra Colore. Alt+clic campiona un colore dalla tela.',wraplength=275).pack(anchor='w')
        from fill_gradient import GradientPanel
        self.fill_gradient=GradientPanel(basic_fill,self.foreground)
        self.gradient_drag=None
        panel=ttk.LabelFrame(fill_tool_panel,text='In base al contenuto',padding=5);panel.pack(fill='x',pady=3)
        ttk.Checkbutton(panel,text='Campiona tutti i livelli visibili',variable=self.content_sample_all).pack(anchor='w',pady=3)
        ttk.Label(panel,text='Usa il composito come sorgente, ma applica il risultato solo al livello attivo.',wraplength=275).pack(anchor='w')
        ttk.Label(panel,text='Area sorgente').pack(anchor='w')
        ttk.Combobox(panel,textvariable=self.content_sampling,values=['Auto','Auto simile al bordo','Rettangolare','Personalizzata'],state='readonly').pack(fill='x')
        ttk.Label(panel,text='Personalizzata: dipingi in verde le zone da cui copiare; col destro le escludi. Come in PhotoCraft, le sorgenti restano separate dalla zona da riempire.',wraplength=275).pack(anchor='w')
        ttk.Label(panel,text='Motore').pack(anchor='w')
        ttk.Combobox(panel,textvariable=self.content_engine,values=['Automatico','Standard','PatchMatch','Riempimento contestuale'],state='readonly').pack(fill='x')
        ttk.Label(panel,text='Automatico sceglie il motore anche in base alla forma del foro: i tratti sottili restano alla scala originale e seguono il contesto.',wraplength=275).pack(anchor='w')
        ttk.Label(panel,text='Adattamento colore delle toppe (usato dal motore contestuale e dai tratti sottili automatici)').pack(anchor='w')
        ttk.Combobox(panel,textvariable=self.content_adaptation,values=['Nessuno','Predefinito','Alto','Molto alto'],state='readonly').pack(fill='x')
        ttk.Combobox(panel,textvariable=self.content_method,values=['Texture e dettagli','Superfici uniformi','Navier–Stokes · linee e sfumature'],state='readonly').pack(fill='x')
        ttk.Label(panel,text='Dimensione dettaglio (px)').pack(anchor='w')
        ttk.Spinbox(panel,from_=3,to=31,increment=2,textvariable=self.content_patch,width=8).pack(anchor='w')
        ttk.Label(panel,text='Margine sorgenti (px; minimo in Auto)').pack(anchor='w')
        ttk.Spinbox(panel,from_=16,to=512,increment=16,textvariable=self.content_context,width=8).pack(anchor='w')
        self.button(panel,'Riempi in base al contenuto della selezione',self.content_fill).pack(fill='x',pady=4)
        ttk.Label(panel,text='Fusione bordo (px)').pack(anchor='w')
        ttk.Spinbox(panel,from_=0,to=20,increment=.5,textvariable=self.content_blend,width=8).pack(anchor='w')
        panel=tool_group('Bacchetta magica',WAND_TOOLS)
        self.wand_filter_channels={key:tk.BooleanVar(value=key in ('r','g','b')) for key in self.wand_channels}
        def channel_checks(title,variables):
            group=ttk.LabelFrame(panel,text=title);group.pack(fill='x',pady=4)
            buttons=[]
            for items in ((('r','R'),('g','G'),('b','B')),
                          (('hue','Tonalità del pixel cliccato'),),
                          (('gray','Luminosità (scala di grigi)'),),
                          (('lighter','Solo più chiari'),('darker','Solo più scuri'))):
                line=ttk.Frame(group);line.pack(fill='x')
                for key,caption in items:
                    check=ttk.Checkbutton(line,text=caption,variable=variables[key])
                    check.pack(side='left',padx=(0,8));buttons.append(check)
            return buttons
        ttk.Label(panel,text='Tolleranza colore (0–255)').pack(anchor='w')
        ttk.Spinbox(panel,from_=0,to=255,textvariable=self.wand_tolerance,width=6).pack(anchor='w')
        ttk.Checkbutton(panel,text='Solo aree contigue',variable=self.wand_contiguous).pack(anchor='w')
        ttk.Checkbutton(panel,text='Opzioni avanzate della bacchetta',variable=self.wand_advanced).pack(anchor='w')
        wand_panel=panel
        advanced_box=ttk.Frame(wand_panel)
        panel=advanced_box
        channel_checks('Tolleranza · quali pixel includere',self.wand_filter_channels)
        ttk.Checkbutton(panel,text='Selezione percentuale',variable=self.wand_weighted).pack(anchor='w',pady=(6,0))
        weighted=ttk.Frame(panel);weighted.pack(fill='x')
        ttk.Label(weighted,text='Tolleranza graduale (%)').pack(side='left')
        amount=ttk.Spinbox(weighted,from_=0,to=100,textvariable=self.wand_falloff,width=6)
        amount.pack(side='left',padx=6)
        checks=channel_checks('Percentuale · intensità della selezione',self.wand_channels)
        keep=ttk.Checkbutton(panel,text='Mantieni riferimenti della selezione',variable=self.wand_keep_colors)
        keep.pack(anchor='w')
        checks.append(keep)
        refs=ttk.Frame(panel);refs.pack(fill='x')
        ttk.Label(refs,text='Riferimenti').pack(side='left')
        limit=ttk.Combobox(refs,textvariable=self.wand_limit,values=tuple(map(str,range(1,11)))+('Tutti',),width=6,state='readonly')
        limit.pack(side='left',padx=4)
        clear_refs=ttk.Button(refs,text='Azzera riferimenti',command=self.clear_wand_colors)
        clear_refs.pack(side='left')
        self.wand_swatches=tk.Canvas(panel,height=23,width=200,bg='#272a2e',highlightthickness=0)
        self.wand_swatches.pack(fill='x',pady=3)
        ttk.Label(panel,text='Conta la differenza maggiore tra i criteri attivi. Per la sola tonalità, deseleziona R, G e B. Con entrambi i filtri di luminosità attivi sono ammesse entrambe le direzioni.',wraplength=310).pack(anchor='w')
        def weighted_controls(*args):
            enabled=self.wand_weighted.get()
            amount.configure(state='normal' if enabled else 'disabled')
            for check in checks:check.configure(state='normal' if enabled else 'disabled')
            active=enabled and self.wand_keep_colors.get()
            limit.configure(state='readonly' if active else 'disabled')
            clear_refs.configure(state='normal' if active else 'disabled')
            self.refresh_wand_colors()
        self.wand_weighted.trace_add('write',weighted_controls)
        self.wand_keep_colors.trace_add('write',weighted_controls)
        self.wand_limit.trace_add('write',weighted_controls)
        weighted_controls()
        ttk.Label(panel,text='0% = solo corrispondenze esatte. A 100% ogni 1% di differenza riduce la selezione di un punto. A 50% la riduce di due.',wraplength=310).pack(anchor='w')
        panel=wand_panel
        auto_wand=ttk.Checkbutton(panel,text='Sfumatura automatica',variable=self.selection_feather_wand)
        auto_wand.pack(anchor='w',pady=3)
        def toggle_advanced(*args):
            if self.wand_advanced.get():advanced_box.pack(fill='x',before=auto_wand)
            else:advanced_box.pack_forget()
        self.wand_advanced.trace_add('write',toggle_advanced)
        toggle_advanced()
        feather_fields(panel)
        ttk.Label(panel,text='Modalità bacchetta').pack(anchor='w',pady=(6,0))
        wand_modes=ttk.Combobox(panel,textvariable=self.wand_mode,values=['Nuova selezione','Aggiungi +','Sottrai −'],state='readonly');wand_modes.pack(fill='x',pady=4)
        wand_modes.bind('<<ComboboxSelected>>',lambda e:self.draw_brush_cursor())
        ttk.Label(panel,text='Tieni premuto e trascina per selezionare altre aree. Alt/+ aggiunge, Ctrl sottrae. Un trascinamento si annulla con un solo Ctrl+Z.',wraplength=330).pack(anchor='w',pady=3)
        ttk.Label(panel,text='Alt o +: aggiungi. Ctrl: sottrai. Un clic su Shift scambia + e −.',wraplength=320).pack(anchor='w',pady=4)
        ttk.Separator(panel).pack(fill='x',pady=8)
        panel=tool_group('Pennello e gomma',('Pennello','Gomma','Contagocce'))
        brush_tabs=ttk.Notebook(panel);brush_tabs.pack(fill='both',expand=True)
        brush_settings_tab=ttk.Frame(brush_tabs,padding=6);brush_presets_tab=ttk.Frame(brush_tabs,padding=6)
        brush_tabs.add(brush_settings_tab,text=localization.tr('Impostazioni pennello'))
        brush_tabs.add(brush_presets_tab,text=localization.tr('Pennelli'))
        self.brush_options_tabs=brush_tabs
        self.build_brush_preset_controls(brush_presets_tab)
        self.build_brush_actions(panel,brush_tabs)
        self.build_line_options(brush_settings_tab)
        self.build_color_sets(brush_settings_tab)
        ttk.LabelFrame(brush_settings_tab,text=localization.tr('Colore'),padding=6).pack(fill='x',pady=3)
        color_group=brush_settings_tab.winfo_children()[-1]
        self.swatch=tk.Button(color_group,text='Colore…',bg='#000000',fg='white',command=self.choose_color);self.swatch.pack(fill='x',pady=4)
        palette=ttk.Frame(color_group);palette.pack(fill='x')
        for index,color in enumerate(PAINT_COLORS):
            chip=make_color_chip(palette,color,self.set_color,size=20,background='#272a2e')
            chip.grid(row=index//8,column=index%8,padx=2,pady=2)
        shape_group=ttk.LabelFrame(brush_settings_tab,text=localization.tr('Forma e dimensione'),padding=6);shape_group.pack(fill='x',pady=3)
        ttk.Label(shape_group,text=localization.tr('Tipo di pennello')).pack(anchor='w')
        self.brush_type_choice=ttk.Combobox(shape_group,textvariable=self.brush_type_choice_var,
            values=list(self.brush_quick_preset_by_label),state='readonly')
        self.brush_type_choice.pack(fill='x',pady=(0,5))
        self.brush_type_choice.bind('<<ComboboxSelected>>',self.choose_brush_type_preset)
        ttk.Label(shape_group,text=localization.tr('Forma della punta')).pack(anchor='w')
        ttk.Combobox(shape_group,textvariable=self.brush_tip,values=['Rotonda','Quadrata','Diamante','Calligrafica'],state='readonly').pack(fill='x',pady=(0,4))
        ttk.Label(shape_group,text=localization.tr('Dimensione (px)')).pack(anchor='w')
        from brush_collections import diameter_control
        diameter_control(shape_group,self.brush)
        brush_dynamics.setup(self,brush_settings_tab)
        dynamics_group=ttk.LabelFrame(brush_settings_tab,text=localization.tr('Tratto'),padding=6);dynamics_group.pack(fill='x',pady=3)
        ttk.Label(dynamics_group,text=localization.tr('Opacità (%)')).pack(anchor='w')
        tk.Scale(dynamics_group,variable=self.brush_opacity,from_=0,to=100,orient='horizontal',highlightthickness=0).pack(fill='x')
        ttk.Label(dynamics_group,text=localization.tr('Bordo pennello / gomma (Netto ignora la durezza)')).pack(anchor='w')
        ttk.Combobox(dynamics_group,textvariable=self.brush_edge,values=['Netto','Graduale'],state='readonly').pack(fill='x')
        ttk.Label(dynamics_group,text=localization.tr('Durezza (0 = sfumato · 100 = netto)')).pack(anchor='w')
        tk.Scale(dynamics_group,variable=self.brush_hardness,from_=0,to=100,orient='horizontal',highlightthickness=0).pack(fill='x')
        ttk.Label(dynamics_group,text=localization.tr('Flusso (%)')).pack(anchor='w')
        tk.Scale(dynamics_group,variable=self.brush_flow,from_=1,to=100,orient='horizontal',highlightthickness=0).pack(fill='x')
        ttk.Label(dynamics_group,text=localization.tr('Spaziatura (% diametro · 0 = continua; flusso basso: 12% automatico)')).pack(anchor='w')
        tk.Scale(dynamics_group,variable=self.brush_spacing,from_=0,to=200,orient='horizontal',highlightthickness=0).pack(fill='x')
        ttk.Label(dynamics_group,text=localization.tr('Stabilizzazione tratto (%)')).pack(anchor='w')
        tk.Scale(dynamics_group,variable=self.brush_stabilization,from_=0,to=500,orient='horizontal',highlightthickness=0).pack(fill='x')
        ttk.Label(dynamics_group,text='101–500% · Raddrizza al rilascio. A 500% il tratto è quasi rettilineo.',wraplength=260).pack(anchor='w')
        preview_group=ttk.LabelFrame(brush_settings_tab,text=localization.tr('Anteprima pennello'),padding=5)
        preview_group.pack(fill='x',pady=3)
        self.brush_settings_preview=tk.Canvas(preview_group,height=58,bg='#252a30',highlightthickness=1,
                                              highlightbackground='#52616d')
        self.brush_settings_preview.pack(fill='x')
        self.register_brush_preview_canvas(self.brush_settings_preview)
        self.build_advanced_controls(tool_group('Timbro clone / Marionetta / Liquify',('Timbro clone','Marionetta','Liquify')))
        self.properties_common=ttk.LabelFrame(property_panel,text='Regolazioni ed esportazione',padding=8);self.properties_common.pack(fill='x',pady=5)
        panel=self.properties_common
        self.button(panel,'Luminosità / contrasto / colore…',self.adjustments_dialog).pack(fill='x',pady=8)
        self.button(panel,'Bilanciamento colore…',self.color_balance_dialog).pack(fill='x',pady=5)
        ttk.Label(panel,text='Formato di esportazione').pack(anchor='w',pady=(6,0))
        ttk.Combobox(panel,textvariable=self.export_format,values=['PNG trasparente','PNG su bianco','JPEG su bianco','TIFF','WebP','GIF','BMP','PDF'],state='readonly').pack(fill='x',pady=5)
        ttk.Label(panel,text=localization.tr('PNG, TIFF e WebP mantengono l’alpha; JPEG, BMP e PDF usano lo sfondo bianco; GIF riduce la trasparenza a 1 bit. Tutti i formati esportati appiattiscono i livelli.')).pack(anchor='w',pady=3)
        # Selection controls live in the dock, leaving the canvas unobstructed.
        panel=selection_panel
        def section(title):
            ttk.Label(panel,text=title,font=('Segoe UI',10,'bold')).pack(anchor='w',pady=(10,5))
        def commands(items):
            row=ttk.Frame(panel);row.pack(fill='x',pady=3)
            for i,(text,cmd) in enumerate(items):
                self.button(row,text,cmd).grid(row=i//2,column=i%2,sticky='ew',padx=2,pady=2)
            row.columnconfigure(0,weight=1);row.columnconfigure(1,weight=1)
        section('SELEZIONE')
        commands([('Selezione IA',self.select_ai),('Pixel del livello',self.select_visible),('Inverti',self.invert_selection),('Deseleziona',self.deselect),('Cancella pixel',self.delete_selected)])
        commands([('Copia · Ctrl+C',self.copy),('Incolla · Ctrl+V',self.paste_new)])
        ttk.Checkbutton(panel,text='Anteprima ritaglio selezione',variable=self.preview_selection,command=self.render).pack(anchor='w',pady=4)
        commands([('Intervallo colori…',self.color_range_dialog),('Prendi colori da livello…',self.colors_dialog)])
        section('BORDO E SFUMATURA')
        row=ttk.Frame(panel);row.pack(fill='x',pady=3)
        ttk.Label(row,text='Espandi / riduci (px)').pack(side='left')
        ttk.Spinbox(row,from_=0,to=200,increment=.1,textvariable=self.selection_margin,width=7).pack(side='right')
        ttk.Checkbutton(panel,text='Appiattisci percentuali quando espandi/riduci',variable=self.selection_flatten).pack(anchor='w',pady=3)
        commands([('Espandi',lambda:self.resize_selection(True)),('Riduci',lambda:self.resize_selection(False))])
        feather_fields(panel)
        self.button(panel,'Applica sfumatura',self.feather_selected).pack(fill='x',pady=3)
        section('PESO DELLA SELEZIONE')
        ttk.Checkbutton(panel,text='Anima contorno selezione',variable=self.selection_animation,command=self.change_selection_animation).pack(anchor='w',pady=3)
        ttk.Checkbutton(panel,text='Mostra peso della selezione a colori',variable=self.show_delete_area,command=self.toggle_delete_color_view).pack(anchor='w',pady=3)
        ttk.Checkbutton(panel,text='Colori opachi',variable=self.delete_colors_opaque,command=self.render).pack(anchor='w',pady=3)
        legend=ttk.Frame(panel);legend.pack(fill='x',pady=5);self.deletion_legend=legend
        for index,(name,color) in enumerate(DELETION_COLORS):
            check=tk.Checkbutton(legend,text=f'{index*10+1}–{(index+1)*10}% {name}',variable=self.deletion_color_enabled[index],command=self.render,bg=color,fg='white' if name in ('Blu','Viola','Marrone') else 'black',selectcolor=color,activebackground=color,padx=3,pady=3)
            check.grid(row=index//3,column=index%3,sticky='ew',padx=1,pady=1)
        self.zero_color_check=tk.Checkbutton(legend,text='0% Bianco',variable=self.show_unselected,command=self.render,bg='white',fg='black',selectcolor='white',activebackground='white',padx=3,pady=3)
        self.zero_color_check.grid(row=3,column=1,sticky='ew',padx=1,pady=1)
        for column in range(3): legend.columnconfigure(column,weight=1)
        row=ttk.Frame(panel);row.pack(fill='x',pady=4)
        ttk.Label(row,text='Dettaglio fasce (%)').pack(side='left')
        detail=ttk.Spinbox(row,from_=1,to=10,textvariable=self.deletion_detail,width=7,command=self.render);detail.pack(side='right')
        detail.bind('<Return>',lambda e:self.render());detail.bind('<FocusOut>',lambda e:self.render())
        ttk.Label(panel,textvariable=self.selection_percent_label).pack(anchor='w',pady=5)
        self.build_selection_weights(panel,DELETION_COLORS)
        for target,wheel in [(layer_panel,layer_wheel),(ai_panel,ai_wheel),(tool_panel,tool_wheel),(selection_panel,selection_wheel),(automation_panel,automation_wheel),(video_panel,video_wheel),(folder_panel,folder_wheel),(history_panel,history_wheel)]:
            def bind_scroll(widget,wheel=wheel):
                if isinstance(widget,(ttk.Combobox,ttk.Spinbox,tk.Scale)) or widget in (self.layer_list,self.video_list): return
                widget.bind('<MouseWheel>',wheel)
                for child in widget.winfo_children(): bind_scroll(child)
            bind_scroll(target)
        # Document tabs stay in the canvas pane and are never part of the panel notebooks.
        self.document_tabs_host=ttk.Frame(main,padding=(4,2));self.document_tabs_host.pack(fill='x')
        row=ttk.Frame(main,padding=(8,6));row.pack(fill='x')
        ttk.Label(row,text='Sfondo').pack(side='left',padx=(0,6))
        views=ttk.Combobox(row,textvariable=self.view,values=['Trasparenza','Selezione','Bianco','Fondo scuro','Maschera','Maschera IA'],state='readonly',width=15)
        views.pack(side='left');views.bind('<<ComboboxSelected>>',lambda e:self.render())
        ttk.Checkbutton(row,text='Griglia pixel',variable=self.pixel_grid,command=self.render).pack(side='left',padx=12)
        self.button(row,'Adatta',self.fit).pack(side='right',padx=2)
        self.button(row,'100%',self.actual_pixels).pack(side='right',padx=2)
        ttk.Label(main,textvariable=self.note,padding=(8,4),foreground='#aaaaaa',wraplength=680).pack(fill='x')
        self.canvas_image_item=None
        self.canvas_host=ttk.Frame(main);self.canvas_host.pack(fill='both',expand=True)
        self.ruler_corner=tk.Frame(self.canvas_host,width=112,height=24,bg='#30343a',highlightthickness=1,highlightbackground='#515861')
        self.ruler_corner.grid_propagate(False)
        self.ruler_snap_button=tk.Checkbutton(self.ruler_corner,text='Calamita OFF',variable=self.ruler_snap,
            command=self.toggle_ruler_snap,indicatoron=False,bg='#30343a',fg='#d7e2ed',
            activebackground='#43515e',activeforeground='#20d9f2',selectcolor='#20d9f2',
            relief='flat',bd=0,cursor='hand2',font=('Segoe UI',8,'bold'))
        self.ruler_snap_button.place(relx=.5,rely=.5,anchor='center')
        self.tool_tips.append(ToolTip(self.ruler_snap_button,
            'Aggancia durante lo spostamento a bordi e centro della tela, guide trascinate dai righelli e tacche principali.'))
        self.horizontal_ruler=tk.Canvas(self.canvas_host,height=24,bg='#30343a',highlightthickness=0)
        self.vertical_ruler=tk.Canvas(self.canvas_host,width=28,bg='#30343a',highlightthickness=0)
        self.canvas=tk.Canvas(self.canvas_host,background='#242831',highlightthickness=0)
        self.canvas.grid(row=0,column=0,sticky='nsew')
        self.canvas_host.rowconfigure(0,weight=1);self.canvas_host.columnconfigure(0,weight=1)
        self.horizontal_ruler.bind('<Button-1>',lambda e:self.set_ruler_origin(e,False))
        self.vertical_ruler.bind('<Button-1>',lambda e:self.set_ruler_origin(e,True))
        self.horizontal_ruler.bind('<Button-3>',lambda e:self.ruler_zero_context_menu(e,False))
        self.vertical_ruler.bind('<Button-3>',lambda e:self.ruler_zero_context_menu(e,True))
        self.horizontal_ruler.bind('<Configure>',lambda e:self.schedule_ruler_redraw())
        self.vertical_ruler.bind('<Configure>',lambda e:self.schedule_ruler_redraw())
        self.canvas.bind('<Configure>',lambda e:(self.schedule(),self.schedule_ruler_redraw()))
        self.canvas.bind('<ButtonPress-1>',self.press);self.canvas.bind('<B1-Motion>',self.drag)
        self.canvas.bind('<ButtonRelease-1>',self.release)
        self.canvas.bind('<Double-Button-1>',self.double_click)
        self.canvas.bind('<Button-3>',self.right_click)
        self.canvas.bind('<ButtonPress-2>',self.middle_press);self.canvas.bind('<B2-Motion>',self.middle_drag)
        self.canvas.bind('<ButtonRelease-2>',self.middle_release)
        self.canvas.bind('<Motion>',self.brush_cursor)
        self.canvas.bind('<Leave>',self.hide_brush_cursor)
        self.canvas.bind('<Motion>',self.guide_hover_motion,add='+')
        self.canvas.bind('<Leave>',self.guide_hover_leave,add='+')
        self.canvas.bind('<FocusOut>',self.reset_held_selection_keys)
        for key in ('Alt_L','Alt_R'):
            self.canvas.bind('<KeyPress-'+key+'>',lambda e:(self.lasso_key_press(e),'break')[1] if (is_lasso_tool(self.tool.get()) or is_wand_tool(self.tool.get())) else None)
            self.canvas.bind('<KeyRelease-'+key+'>',lambda e:(self.lasso_key_release(e),'break')[1] if (is_lasso_tool(self.tool.get()) or is_wand_tool(self.tool.get())) else None)
        root.bind('<KeyPress>',self.lasso_key_press,add='+');root.bind('<KeyRelease>',self.lasso_key_release,add='+')
        for key in ('Alt_L','Alt_R'):
            root.bind('<KeyPress-'+key+'>',lambda e:(self.lasso_key_press(e),'break')[1] if (is_lasso_tool(self.tool.get()) or is_wand_tool(self.tool.get())) else None)
            root.bind('<KeyRelease-'+key+'>',lambda e:(self.lasso_key_release(e),'break')[1] if (is_lasso_tool(self.tool.get()) or is_wand_tool(self.tool.get())) else None)
            root.bind('<KeyPress-'+key+'>',self.eyedropper_modifier_press,add='+')
            root.bind('<KeyRelease-'+key+'>',self.eyedropper_modifier_release,add='+')
        self.brush.trace_add('write',lambda *args:self.draw_brush_cursor())
        self.brush_edge.trace_add('write',lambda *args:self.draw_brush_cursor())
        self.brush_hardness.trace_add('write',lambda *args:self.draw_brush_cursor())
        self.brush_tip.trace_add('write',lambda *args:(self.draw_brush_cursor(),self.remember_brush_tip()))
        self.canvas.bind('<MouseWheel>',self.wheel);self.canvas.bind('<Configure>',lambda e:(self.schedule(),self.schedule_ruler_redraw()))
        root.bind_all('<KP_Enter>',lambda e:self.route_puppet_hotkey(e),add='+')
        for sequence,cmd in [('<Return>',self.confirm_tool),('<Escape>',self.cancel_tool)]:
            root.bind_all(sequence,lambda e,command=cmd:self.route_puppet_hotkey(e,command))
        footer=ttk.Frame(root,padding=(10,3));footer.pack(fill='x');self.footer_frame=footer
        ttk.Label(footer,textvariable=self.status,wraplength=1100).pack(side='left',fill='x',expand=True)
        for key,dx,dy in [('Left',-1,0),('Right',1,0),('Up',0,-1),('Down',0,1)]:
            self.canvas.bind('<'+key+'>',lambda e,x=dx,y=dy:self.nudge_layers(x*(10 if e.state&1 else 1),y*(10 if e.state&1 else 1)))
        if self.selection_animation.get():self.selection_animation_after=self.root.after(100,self.animate_selection)
        self.chrome_frames={'Barra comandi':self.command_bar,'Strumenti':self.toolbox_rail}
        self.chrome_docks={'Barra comandi':'alto','Strumenti':'sinistra'}
        self.chrome_tab_wrappers={name:tk.Frame(host,bg='#333333') for name in self.chrome_frames}
        self.chrome_tab_owners={name:None for name in self.chrome_frames}
        self.chrome_resize_state=None;self.chrome_resize_sizes={};self.chrome_resize_grips={}
        for name,frame in self.chrome_frames.items():
            grips={}
            for edge,cursor in (('n','sb_v_double_arrow'),('s','sb_v_double_arrow'),
                                ('e','sb_h_double_arrow'),('w','sb_h_double_arrow')):
                grip=tk.Frame(frame,bg='#333333',bd=0,highlightthickness=0,cursor=cursor)
                self.add_resize_grip_indicator(grip,edge)
                grip.bind('<ButtonPress-1>',
                    lambda event,item=name,side=edge:self.chrome_resize_start(event,item,side))
                grips[edge]=grip
            self.chrome_resize_grips[name]=grips
            frame.bind('<Configure>',lambda _event,item=name:self.position_chrome_resize_grips(item),add='+')
        for owner in (self.item_panels,self.panels):
            owner.bind('<<NotebookTabChanged>>',lambda event:self.sync_chrome_tab_frames(event.widget),add='+')
        self.chrome_floating={};self.chrome_window_geometry={};self.chrome_drag_state=None;self.chrome_drag_preview=None;self.chrome_close_callbacks={}
        self.chrome_visibility={name:tk.BooleanVar(value=True) for name in self.chrome_frames}
        self.chrome_layout_save_after=None;self.restoring_chrome_layout=False
        for handle,name in ((self.commandbar_handle,'Barra comandi'),(self.toolbox_handle,'Strumenti')):
            handle.bind('<ButtonPress-1>',lambda event,item=name:self.chrome_drag_start(event,item))
            handle.bind('<Button-3>',lambda event,item=name:self.chrome_menu(event,item))
            self.chrome_frames[name].bind('<Configure>',lambda event,item=name:self.schedule_chrome_layout_save(item),add='+')
        root.bind_all('<B1-Motion>',self.chrome_drag_motion,add='+')
        root.bind_all('<ButtonRelease-1>',self.chrome_drag_release,add='+')
        root.bind_all('<B1-Motion>',self.chrome_resize_motion,add='+')
        root.bind_all('<ButtonRelease-1>',self.chrome_resize_release,add='+')
        root.bind_all('<B1-Motion>',self.panel_group_drag_motion,add='+')
        root.bind_all('<ButtonRelease-1>',self.panel_group_drag_release,add='+')
        root.bind_all('<B1-Motion>',self.panel_group_resize_motion,add='+')
        root.bind_all('<ButtonRelease-1>',self.panel_group_resize_release,add='+')
        root.bind_all('<ButtonPress-1>',self.panel_group_drag_start_if_handle,add='+')
        root.bind_all('<B1-Motion>',self.panel_drag_motion,add='+')
        root.bind_all('<ButtonRelease-1>',self.panel_drag_release,add='+')
        root.bind_all('<B1-Motion>',self.guide_drag_motion,add='+')
        root.bind_all('<ButtonRelease-1>',self.guide_drag_release,add='+')
        menu=tk.Menu(root,bg='#333333',fg='#eeeeee',activebackground='#555555',activeforeground='white')
        root.configure(menu=menu)
        self.command_entries=[]
        for title,commands in [
            ('File',[('Nuovo progetto…',self.new_project),('Apri file… · Ctrl+O',self.open),('Apri video…',self.open_video),('Chiudi scheda · Ctrl+W',self.close_document),('Salva progetto…',self.save_project),('Esporta…',self.export)]),
            ('Modifica',[('Annulla',self.undo),('Ripristina',self.redo),('Storia modifiche…',self.open_edit_history),('Copia',self.copy),('Taglia',self.cut),('Incolla nuovo livello',self.paste_new),('Incolla qui',self.paste_here),('Riempi selezione',self.fill_selection),('Riempi in base al contenuto…',self.content_fill)]),
            ('Immagine',[('Modifica immagine mantenendo la struttura (ControlNet)…',self.open_structural_edit),('Genera o trasforma immagine (IA locale)…',self.open_generation),('Cronologia generazioni…',self.open_generation_history),('Luminosità / contrasto / vividezza…',self.adjustments_dialog),('Bilanciamento colore…',self.color_balance_dialog)]),
            ('Componenti esterni',[('Gestisci componenti esterni…',self.open_component_manager)]),
            ('Selezione',[('Seleziona tutto',self.select_all),('Intervallo colori…',self.color_range_dialog),('Selezione per intensità',lambda:self.activate_tool(COLOR_INTENSITY_TOOL)),('Pixel del livello',self.select_visible),('Inverti',self.invert_selection),('Deseleziona',self.deselect)]),
            ('Livelli',[('Nuovo',self.new_layer),('Duplica livello · Ctrl+J',self.duplicate_layer),('Copia livelli interi',self.copy_layers),('Trasformazione libera · Ctrl+T',self.begin_free_transform),('Rinomina…',self.rename_layer),*[(label,lambda op=value:self.transform_layers(op)) for label,value in LAYER_TRANSFORM_COMMANDS],('Unisci sotto',self.merge_down),('Unisci selezionati',self.merge_selected),('Unisci visibili',self.merge_visible)]),
            ('Visualizza',[('Adatta',self.fit),('100% / pixel reali',self.actual_pixels)])]:
            submenu=tk.Menu(menu,tearoff=False,bg='#333333',fg='#eeeeee',activebackground='#555555')
            for text,command in commands:
                label=text.split(' · ',1)[0]
                submenu.add_command(label=label,command=command)
                menu_index=submenu.index('end')
                shortcut_action=MENU_SHORTCUT_ACTIONS.get(label)
                if shortcut_action:self.menu_shortcut_items.append((submenu,menu_index,label,shortcut_action))
                shortcut=self.shortcut_bindings.get(shortcut_action,'') if shortcut_action else ''
                self.command_entries.append({'category':title,'label':label,
                    'shortcut':shortcut,'menu_path':f'{title} → {label}',
                    'keywords':'modelli installa disinstalla dipendenze scontorno onnx ffmpeg video' if label=='Gestisci componenti esterni…' else '',
                    'action':command})
            if title=='Visualizza':
                workspace_menu=tk.Menu(submenu,tearoff=False,bg='#333333',fg='#eeeeee',activebackground='#555555')
                workspace_menu.add_command(label='Ripristina tutto predefinito',command=self.reset_workspace_layout)
                workspace_menu.add_separator()
                self.workspace_menu=workspace_menu
                self.refresh_workspace_menu()
                submenu.add_cascade(label='Aree di lavoro',menu=workspace_menu)
                self.command_entries.append({'category':'Visualizza','label':'Salva area di lavoro…',
                    'menu_path':'Visualizza → Aree di lavoro','keywords':'pannelli layout workspace','action':self.save_workspace_layout})
                self.command_entries.append({'category':'Visualizza','label':'Ripristina tutto predefinito',
                    'menu_path':'Visualizza → Aree di lavoro','keywords':'ripristina pannelli workspace','action':self.reset_workspace_layout})
                panels_menu=tk.Menu(submenu,tearoff=False,bg='#333333',fg='#eeeeee',activebackground='#555555')
                for panel_name,panel_visible in self.panel_visibility.items():
                    panels_menu.add_checkbutton(label=panel_name,variable=panel_visible,
                        command=lambda name=panel_name:self.toggle_panel(name))
                panels_menu.add_separator()
                for bar_name,bar_visible in self.chrome_visibility.items():
                    panels_menu.add_checkbutton(label=bar_name,variable=bar_visible,
                        command=lambda name=bar_name:self.toggle_chrome(name))
                panels_menu.add_checkbutton(label='Dock pannelli · Video/Livelli',variable=self.panel_group_visibility,
                    command=self.toggle_panel_group)
                submenu.add_cascade(label='Finestre e barre',menu=panels_menu)
                submenu.add_separator()
                submenu.add_checkbutton(label='Righelli',variable=self.show_rulers,command=self.toggle_rulers)
                submenu.add_checkbutton(label='Aggancio magnetico · bordi, centro, guide e tacche',
                    variable=self.ruler_snap,command=self.toggle_ruler_snap)
                submenu.add_command(label='Ripristina tutto predefinito',command=self.reset_workspace_layout)
                submenu.add_separator()
                submenu.add_command(label='Cerca comandi…',command=self.open_command_palette)
                self.menu_shortcut_items.append((submenu,submenu.index('end'),'Cerca comandi…','command_palette'))
            menu.add_cascade(label=title,menu=submenu)
        help_menu=tk.Menu(menu,tearoff=False,bg='#333333',fg='#eeeeee',activebackground='#555555')
        help_menu.add_command(label='Istruzioni strumenti…',command=self.open_tool_instructions)
        help_menu.add_command(label='Comandi rapidi…',command=self.open_shortcut_reference)
        help_menu.add_separator()
        help_menu.add_command(label='Informazioni su AutomAzioneHC…',command=self.open_about)
        help_menu.add_command(label='Cerca comandi…',command=self.open_command_palette)
        self.menu_shortcut_items.append((help_menu,help_menu.index('end'),'Cerca comandi…','command_palette'))
        menu.add_cascade(label='Guida',menu=help_menu)
        self.language_var=tk.StringVar(root,value=localization.current_language())
        language_menu=tk.Menu(menu,tearoff=False,bg='#333333',fg='#eeeeee',activebackground='#555555')
        for language_code,language_label in localization.LANGUAGES:
            language_menu.add_radiobutton(label=language_label,variable=self.language_var,
                value=language_code,command=lambda code=language_code:self.change_language(code))
        menu.add_cascade(label='Lingua',menu=language_menu)
        self.language_menu=language_menu
        self.command_palette=CommandPalette(root,lambda:self.command_entries)
        self.help_center=HelpCenter(root,self.open_command_palette,self.open_shortcut_settings,
                                    lambda:self.shortcut_bindings)
        # Keep help actions available in the existing searchable command palette.
        self.command_entries.extend([
            {'category':'Guida','label':'Istruzioni strumenti…','menu_path':'Guida → Istruzioni strumenti…',
             'keywords':'uso modificatori opzioni requisiti AI','action':self.open_tool_instructions},
            {'category':'Guida','label':'Comandi rapidi…','menu_path':'Guida → Comandi rapidi…',
             'shortcut':'','keywords':'scorciatoie tastiera tasti','action':self.open_shortcut_reference},
            {'category':'Guida','label':'Informazioni su AutomAzioneHC…','menu_path':'Guida → Informazioni su AutomAzioneHC…',
             'keywords':'versione versione corrente informazioni about','action':self.open_about},
            {'category':'Guida','label':'Cerca comandi…','menu_path':'Guida → Cerca comandi…',
             'shortcut':self.shortcut_bindings.get('command_palette',''),'keywords':'palette ricerca azioni','action':self.open_command_palette},
        ])
        self.refresh_menu_shortcut_labels()
        self.select_tool()
        self.root.after_idle(self.restore_layout_preferences)
        from edit_history import EditHistory
        self.edit_history=EditHistory(self)
        self.edit_history.build_panel(history_panel)
        from document_tabs import DocumentTabs
        self.document_tabs=DocumentTabs(self,self.document_tabs_host)
        install_shortcuts(self)
        self.poll_id=root.after(100,self.poll)

    def open_edit_history(self):
        self.edit_history.show()

    def open_command_palette(self):
        self.command_palette.show()

    def open_tool_instructions(self):
        self.help_center.show('tools')

    def open_shortcut_reference(self):
        self.help_center.show('shortcuts')

    def open_shortcut_settings(self):
        show_shortcut_settings(self)

    def refresh_menu_shortcut_labels(self):
        for menu,index,label,action in getattr(self,'menu_shortcut_items',()):
            key=self.shortcut_bindings.get(action,'')
            display=localization.tr(label)+(('    '+key) if key else '')
            try:menu.entryconfigure(index,label=display)
            except tk.TclError:continue
        for entry in getattr(self,'command_entries',()):
            action=MENU_SHORTCUT_ACTIONS.get(entry.get('label'))
            if action:entry['shortcut']=self.shortcut_bindings.get(action,'')

    def open_about(self):
        messagebox.showinfo(
            'Informazioni su AutomAzioneHC',
            f'AutomAzioneHC\nVersione {APP_VERSION}\n\nSoftware libero · GPL-3.0-or-later',
            parent=self.root,
        )

    def open_donation_url(self):
        try:
            if not webbrowser.open(DONATION_URL,new=2):
                raise RuntimeError('Windows non ha aperto il browser predefinito.')
        except Exception as error:
            messagebox.showerror('Dona con PayPal',str(error),parent=self.root)

    def open_donation_dialog(self):
        dialog=tk.Toplevel(self.root)
        dialog.title('Sostieni AutomAzioneHC')
        dialog.transient(self.root)
        dialog.resizable(False,False)
        background='#f4f2f6'
        dialog.configure(bg=background)
        width,height=820,590
        try:
            self.root.update_idletasks()
            x=self.root.winfo_rootx()+max(0,(self.root.winfo_width()-width)//2)
            y=self.root.winfo_rooty()+max(0,(self.root.winfo_height()-height)//2)
        except tk.TclError:
            x=y=40
        dialog.geometry(f'{width}x{height}+{x}+{y}')

        tk.Label(dialog,text='Il programma è gratis e open source. Il caffè, purtroppo, no.',
            bg=background,fg='#800080',font=('Segoe UI',16,'bold'),wraplength=770,
            justify='center').pack(fill='x',padx=22,pady=(22,18))

        body=tk.Frame(dialog,bg=background)
        body.pack(fill='both',expand=True,padx=34,pady=(0,12))
        copy=('Se AutomAzioneHC ti evita qualche clic o il mouse in sciopero, '
              'puoi sostenere sviluppo e manutenzione.\n\n'
              'Anche 2 spicci fanno la differenza.\n\n'
              'È facoltativo: puoi continuare senza donare.\n'
              'Niente paywall, niente ricatto cyberpunk.')
        tk.Label(body,text=copy,bg=background,fg='#1E5AA8',font=('Segoe UI',13,'bold'),
            justify='left',anchor='center',wraplength=390).pack(side='left',fill='both',
            expand=True,padx=(0,26))

        qr_panel=tk.Frame(body,bg='white',highlightthickness=1,highlightbackground='#d5d0da',
                          padx=12,pady=12)
        qr_panel.pack(side='right',anchor='center')
        qr_path=ROOT/'assets'/'paypal-support-qr-padded.bmp'
        try:
            with Image.open(qr_path) as source:
                source=source.convert('RGB')
                source.thumbnail((330,350),Image.Resampling.LANCZOS)
                qr_image=ImageTk.PhotoImage(source.copy(),master=dialog)
        except (OSError,tk.TclError) as error:
            dialog.destroy()
            messagebox.showerror('Dona con PayPal',f'QR PayPal non disponibile: {error}',parent=self.root)
            return
        qr_label=tk.Label(qr_panel,image=qr_image,bg='white',bd=0,takefocus=0)
        qr_label.image=qr_image
        qr_label.pack()
        qr_link=tk.Label(qr_panel,text='paypal.me/6Sh6in6',bg='white',fg='#1E5AA8',
            font=('Segoe UI',11,'bold','underline'),cursor='hand2',takefocus=True,pady=8)
        qr_link.pack(fill='x')
        qr_link.bind('<Button-1>',lambda event:self.open_donation_url())
        qr_link.bind('<Return>',lambda event:self.open_donation_url())

        tk.Label(dialog,text='Grazie per la collaborazione e goditi il programma.',
            bg=background,fg='#1E5AA8',font=('Segoe UI',11,'bold')).pack(fill='x',pady=(0,14))
        buttons=tk.Frame(dialog,bg=background)
        buttons.pack(fill='x',padx=20,pady=(0,18))
        ttk.Button(buttons,text='Chiudi',command=dialog.destroy).pack(side='right')
        ttk.Button(buttons,text='☕ Dona con PayPal',style='Donate.TButton',
            command=self.open_donation_url).pack(side='right',padx=(0,8))
        dialog.bind('<Escape>',lambda event:dialog.destroy())
        dialog.grab_set()
        dialog.focus_set()

    def handle_drop(self,paths):
        if self.busy:return False
        return self.open(paths) if paths else False

    def handle_canvas_drop(self,paths):
        if self.busy or self.puppet_apply_guard('importare immagini come livelli'):return False
        video_suffixes={'.mp4','.mov','.mkv','.avi','.webm','.m4v','.gif','.mpg','.mpeg',
                        '.wmv','.mts','.m2ts','.ts','.ogv','.3gp','.asf','.flv'}
        if any(is_project_file(path) or Path(path).suffix.lower() in video_suffixes for path in paths):
            return self.open(paths)
        image_suffixes={'.png','.jpg','.jpeg','.webp','.bmp','.tif','.tiff','.gif'}
        image_paths=[str(path) for path in paths if Path(path).suffix.lower() in image_suffixes]
        if not image_paths:return False
        if self.doc is None or self.doc is getattr(self,'folder_document',None):return self.open(image_paths)
        document=self.doc;document_id=id(document);size=document.size
        base_revision=document.composition_revision;insert_index=document.active+1
        cache_ready=(self.cached_revision==(document_id,base_revision) and self.cached_document is not None and
                     self.composition_damage is None and self.paint_dirty is None and
                     not getattr(self,'move_preview_active',False) and self.paint_stroke is None and self.wand_stroke is None and
                     self.adjustment_preview is None and self.free_transform_state is None)
        base_composite=self.cached_document if cache_ready else None
        composition_snapshot=document.snapshot_for_composition()
        def load_dropped_layers():
            layers=[]
            for path in image_paths:
                pixels=load_image(path)
                if pixels.width*pixels.height>MAX_PIXELS:
                    raise ValueError(f'Immagine troppo grande per un livello: {Path(path).name} ({pixels.width} × {pixels.height}).')
                layer=Layer(Path(path).stem,pixels,(size[0]-pixels.width)//2,(size[1]-pixels.height)//2)
                cache_layer_alpha_info(layer)
                layers.append(layer)
            composite=None;composition_error=None
            try:
                composite=(composition_snapshot.composite_with_inserted_layers_region(layers,insert_index,base_composite)
                           if base_composite is not None else
                           composition_snapshot.composite_with_inserted_layers(layers,insert_index))
            except Exception as error:composition_error=str(error)
            return ('dropped_layers',document_id,base_revision,insert_index,layers,composite,composition_error)
        return self.run_job(load_dropped_layers,'Caricamento immagini come nuovi livelli…')

    def close_document(self):
        self.document_tabs.close_current()

    def open_generation(self):
        if self.busy: return
        try:
            from generation import GenerationDialog
            GenerationDialog(self)
        except Exception as error:
            messagebox.showerror('Generatore opzionale',str(error))

    def open_component_manager(self, focus_component_id=None):
        dialog=getattr(self,'component_manager_dialog',None)
        try:
            if dialog is not None and dialog.window.winfo_exists():
                dialog.window.deiconify();dialog.window.lift();dialog.window.focus_force()
                if focus_component_id:dialog.focus_component(focus_component_id)
                return
        except tk.TclError:pass
        try:
            from component_manager import ComponentManagerDialog
            self.component_manager_dialog=ComponentManagerDialog(self.root)
            if focus_component_id:self.component_manager_dialog.focus_component(focus_component_id)
        except Exception as error:
            messagebox.showerror('Componenti IA',str(error),parent=self.root)

    def open_generation_history(self):
        try:
            from generation_history_ui import HistoryDialog
            HistoryDialog(self)
        except Exception as error:
            messagebox.showerror('Cronologia generazioni',str(error))

    def open_structural_edit(self):
        if self.busy: return
        try:
            from structural_edit_ui import StructuralEditDialog
            StructuralEditDialog(self)
        except Exception as error:
            messagebox.showerror('Modifica guidata',str(error))

    def button(self,parent,text,command):
        button=ttk.Button(parent,text=text,command=command);self.buttons.append(button);return button

    def activate_tool(self,name):
        if name!=self.tool.get():self.keep_ai_preview_before_action()
        self.tool.set(name)
        self.select_tool()

    def context_options_icon_press(self,event):
        name=self.context_options_panel_name()
        if name in CONTEXT_PANEL_NAMES and self.panel_groups.get(name)=='context':
            self.panel_drag_start(event,name=name,from_icon=True)

    def context_options_icon_click(self):
        name=self.context_options_panel_name()
        if self.panel_icon_dragging(name):return
        self.toggle_context_options()

    def context_icon_release(self,event,name=None):
        """Finish an icon drag before Tk can also invoke its click command."""
        state=self.panel_drag_state
        if state is None or not state.get('from_icon'):return
        if name is not None and state.get('name')!=name:return
        if state.get('dragging') or drag_threshold_reached(
                state.get('start',(event.x_root,event.y_root)),
                (event.x_root,event.y_root),threshold=12):
            self.panel_drag_release(event)
            return 'break'

    def context_panel_icon_press(self,event,name):
        if self.panel_groups.get(name)=='context' and name not in self.panel_floating:
            self.panel_drag_start(event,name=name,from_icon=True)

    def context_panel_icon_click(self,name):
        if self.panel_icon_dragging(name):return
        self.toggle_context_palette(name)

    def panel_icon_dragging(self,name):
        state=self.panel_drag_state
        return bool(state and state.get('name')==name and state.get('dragging'))

    def panel_header_icon_click(self,name):
        if self.panel_icon_dragging(name):return
        if name in CONTEXT_PANEL_NAMES:
            if name in self.panel_floating:self.toggle_context_floating_panel(name)
            else:self.toggle_context_palette(name)
            return
        visibility=self.panel_visibility.get(name)
        if visibility is not None and visibility.get():self.hide_panel(name)
        else:self.show_panel(name)

    def preview_ai_changed(self):
        if self.ai_preview_is_active() and not self.preview_ai.get():
            self.keep_ai_selection()
        else:self.render()

    def refresh_tool_button_states(self):
        selected=self.tool.get();drag=getattr(self,'tool_drag',None)
        target=drag.get('target') if isinstance(drag,dict) and drag.get('moved') else None
        for name,button in getattr(self,'tool_buttons',{}).items():
            active=name==selected;drop=name==target
            button.configure(bg='#435665' if active else '#3b4852' if drop else '#292d32',
                             highlightbackground='#82b7e8' if active else '#7699b8' if drop else '#292d32',
                             highlightthickness=2 if active or drop else 1)

    def refresh_context_options_button(self):
        button=getattr(self,'context_options_button',None)
        if button is not None:
            name=self.tool.get();image=self.tool_icons.get(name,self.tool_icons.get('Naviga'))
            if image is not None:
                button.configure(image=image);button.image=image
            self.context_options_tooltip.text=(localization.tr('Opzioni dello strumento attivo')+
                                               ': '+localization.tr(name))
        self.refresh_context_panel_icons()

    def refresh_context_panel_icons(self):
        for name,button in getattr(self,'panel_header_icons',{}).items():
            try:
                # The square travels with a detached contextual panel. When
                # the panel is a tab, its icon belongs to the separate rail.
                is_floating=name in self.panel_floating
                is_popover=name in self.panel_popovers and not is_floating
                if name in self.panel_collapsed:
                    image=(self.tool_icons.get(self.tool.get(),self.tool_icons.get('Naviga'))
                           if name=='Strumento' else self.history_panel_icon)
                    button.configure(image=image,text='');button.image=image
                    for widget in (self.panel_drag_handles.get(name),
                                   self.panel_header_titles.get(name),
                                   self.panel_close_buttons.get(name),
                                   self.panel_dock_buttons.get(name)):
                        if widget is not None:widget.pack_forget()
                    header=self.panel_headers.get(name)
                    if header is not None:header.pack_configure(fill='both',expand=True,padx=0,pady=0)
                    button.pack_forget();button.pack(fill='both',expand=True,padx=0,pady=0)
                    continue
                if is_floating:
                    image=(self.tool_icons.get(self.tool.get(),self.tool_icons.get('Naviga'))
                           if name=='Strumento' else self.history_panel_icon)
                    button.configure(image=image,text='')
                    button.image=image
                    title=self.panel_header_titles.get(name)
                    if title is not None:
                        if not title.winfo_manager():title.pack(side='left',fill='x',expand=True)
                        button.pack_forget()
                        button.pack(side='left',before=title,padx=(2,5))
                else:
                    button.pack_forget()
                drag_handle=self.panel_drag_handles.get(name)
                title=self.panel_header_titles.get(name)
                close_button=self.panel_close_buttons.get(name)
                dock_button=self.panel_dock_buttons.get(name)
                if is_popover:
                    # The anchored popover looks and behaves like a panel
                    # attached to its rail icon; only dragging its title
                    # turns it into a free-floating panel.
                    if drag_handle is not None:drag_handle.pack_forget()
                    if close_button is not None:close_button.pack_forget()
                    if title is not None:title.configure(cursor='fleur')
                else:
                    if drag_handle is not None and not drag_handle.winfo_manager():
                        drag_handle.pack(side='left',padx=(2,4))
                    if close_button is not None and not close_button.winfo_manager():
                        close_button.pack(side='right')
                    if title is not None:title.configure(cursor='fleur' if is_floating else '')
                if dock_button is not None:
                    if is_popover:
                        dock_button.pack_forget()
                    elif is_floating and not dock_button.winfo_manager():
                        dock_button.pack(side='right')
            except (AttributeError,tk.TclError):pass

    def refresh_context_panel_rail(self,force_show=None):
        buttons=getattr(self,'panel_context_buttons',{})
        if not buttons:
            self.refresh_context_panel_icons()
            return
        for button in buttons.values():
            try:button.pack_forget()
            except tk.TclError:pass
        for name in CONTEXT_PANEL_NAMES:
            button=buttons.get(name)
            if button is None:continue
            visibility=self.panel_visibility.get(name)
            is_visible=visibility.get() if visibility is not None else True
            should_show=(self.panel_groups.get(name)=='context' and
                         (name not in self.panel_floating or not is_visible))
            if should_show or name==force_show:
                try:button.pack(padx=1,pady=(0,5 if name=='Strumento' else 2))
                except tk.TclError:pass
        visible=any(button.winfo_manager() for button in buttons.values())
        self.reposition_context_rail(visible)
        self.refresh_context_panel_icons()

    def reposition_context_rail(self,visible=None):
        """Place the icon strip as its own workspace pane beside Video/Layers."""
        workspace=getattr(self,'workspace',None);rail=getattr(self,'panel_context_rail',None)
        if workspace is None or rail is None:return
        if visible is None:
            visible=any(button.winfo_manager() for button in
                        getattr(self,'panel_context_buttons',{}).values())
        rail_path=str(rail)
        panes=list(workspace.panes())
        if not visible:
            if rail_path in panes:workspace.forget(rail)
            return
        base_panes=[path for path in panes if path!=rail_path]
        host_path=str(self.panel_dock_frame)
        if host_path in base_panes and not self.panel_group_floating:
            index=base_panes.index(host_path)+(0 if self.panel_group_side=='right' else 1)
        else:
            index=0 if self.panel_group_side=='left' else len(base_panes)
        if rail_path in panes and panes.index(rail_path)==index:
            try:workspace.pane(rail,weight=0,minsize=44)
            except tk.TclError:pass
            return
        if rail_path in panes:workspace.forget(rail)
        if index>=len(panes):workspace.add(rail,weight=0)
        else:workspace.insert(index,rail,weight=0)
        try:workspace.pane(rail,weight=0,minsize=44)
        except tk.TclError:pass

    def context_options_panel_name(self):
        name=self.tool.get()
        if any(name in tools for _,tools in getattr(self,'tool_option_sections',())):
            return 'Strumento'
        selection_tools=(is_lasso_tool(name) or is_wand_tool(name) or name in
            ('Seleziona livelli con riquadro','Sposta selezione','Sposta pixel selezionati',COLOR_INTENSITY_TOOL))
        return 'Selezione' if selection_tools else 'Strumento'

    def queue_palette_anchor(self,event):
        if event.widget not in (self.root,self.panel_context_rail,*self.panel_context_buttons.values(),
                                *(self.panel_tabs[n] for n in self.panel_context_buttons)):return
        if self.panel_popovers and self._palette_anchor_job is None:
            self._palette_anchor_job=self.root.after_idle(self.sync_palette_anchors)

    def sync_palette_anchors(self):
        self._palette_anchor_job=None
        if not self.root.winfo_viewable() or self.panel_resize_state or self.panel_drag_state:return
        for name in self.panel_context_buttons:
            if (name not in self.panel_popovers or name in self.panel_floating or
                    self.panel_groups.get(name)!='context' or not self.panel_visibility[name].get()
                    or not self.panel_context_buttons[name].winfo_viewable()):continue
            tab=self.panel_tabs[name]
            geometry=self.context_palette_default_geometry(name,settled=True)
            if self.root.tk.call('wm','geometry',tab._w)!=geometry:
                self.root.tk.call('wm','geometry',tab._w,geometry)
                self.panel_geometry[name]=geometry
            if not tab.winfo_ismapped():
                self.root.tk.call('wm','deiconify',tab._w)
            if not self.root.grab_current():
                self.root.tk.call('raise',tab._w)

    def context_palette_default_geometry(self,name='Strumento',settled=False):
        """Place a contextual panel beside its own icon rail."""
        button=getattr(self,'panel_context_buttons',{}).get(name)
        if button is None:button=self.context_options_button
        if not settled:button.update_idletasks()
        width,height=(360,460) if name=='Strumento' else (330,420)
        saved=self.panel_geometry.get(name)
        if saved:
            try:
                import re
                match=re.match(r'(\d+)x(\d+)',str(saved))
                if match:width,height=map(int,match.groups())
            except (TypeError,ValueError):pass
        screen_width=self.root.winfo_screenwidth();screen_height=self.root.winfo_screenheight()
        x=button.winfo_rootx()-width-8
        if x<0:x=button.winfo_rootx()+button.winfo_width()+8
        y=button.winfo_rooty()
        x=max(0,min(screen_width-width,x));y=max(0,min(screen_height-height,y))
        return normalize_window_geometry(f'{width}x{height}+{x}+{y}',screen_width,screen_height)

    def open_context_options(self):
        name=self.tool.get();panel_name=self.context_options_panel_name()
        if panel_name in CONTEXT_PANEL_NAMES and self.panel_groups.get(panel_name)=='context':
            self.set_context_palette_visible(panel_name,True)
        else:self.select_panel(panel_name)
        group=next((group for group,tools in self.tool_option_sections if name in tools),None)
        if group is None:return
        canvas=self.panel_scroll_canvases.get(panel_name)
        if canvas is None:return
        def reveal():
            try:
                canvas.update_idletasks();group.update_idletasks()
                region=canvas.cget('scrollregion').split()
                total=float(region[3]) if len(region)==4 else float(canvas.bbox('all')[3])
                document_y=group.winfo_rooty()-canvas.winfo_rooty()+canvas.canvasy(0)
                if total>0:canvas.yview_moveto(max(0.0,min(1.0,document_y/total)))
            except (tk.TclError,TypeError,ValueError,IndexError):pass
        self.root.after_idle(reveal)

    def toggle_context_options(self):
        """Toggle the floating tool palette or the separate selection settings tab."""
        panel_name=self.context_options_panel_name()
        if panel_name in CONTEXT_PANEL_NAMES and self.panel_groups.get(panel_name)=='context':
            if panel_name in self.panel_floating:
                self.toggle_context_floating_panel(panel_name)
            else:self.set_context_palette_visible(panel_name,not self.panel_visibility[panel_name].get())
            return
        if self.panel_groups.get(panel_name)=='context':
            if panel_name in self.panel_floating:
                if self.panel_visibility[panel_name].get():self.hide_panel(panel_name)
                else:self.open_context_options()
                return
            tab=self.panel_tabs[panel_name];owner=self.panel_context_notebook
            try:selected=str(owner.select())==str(tab) and str(tab) in owner.tabs()
            except tk.TclError:selected=False
            if self.panel_context_visible.get() and selected:
                self.set_context_panel_visible(False)
            else:self.open_context_options()
            return
        if not self.panel_visibility[panel_name].get():
            self.open_context_options();return
        if panel_name in self.panel_floating:
            self.hide_panel(panel_name);return
        tab=self.panel_tabs[panel_name];owner=self.panel_home[panel_name]
        try:
            selected=str(owner.select())==str(tab)
            present=str(tab) in owner.tabs()
        except tk.TclError:
            selected=False;present=False
        if selected and present:self.hide_panel(panel_name)
        else:self.open_context_options()

    def set_context_palette_visible(self,name,visible,save=True):
        if name not in CONTEXT_PANEL_NAMES or self.panel_groups.get(name)!='context':
            if name=='Strumento':self.panel_context_visible.set(False)
            return
        visible=bool(visible)
        if name in self.panel_collapsed:self.expand_context_floating_panel(name,save=False)
        if visible and name not in self.panel_floating and name not in self.panel_popovers:
            geometry=self.context_palette_default_geometry(name)
            self.detach_panel(name,geometry=geometry,save=False,popover=True)
        elif visible and name in self.panel_popovers:
            geometry=self.context_palette_default_geometry(name)
            try:self.root.tk.call('wm','geometry',self.panel_tabs[name]._w,geometry)
            except tk.TclError:pass
            self.panel_geometry[name]=geometry
        if visible:
            try:
                self.root.tk.call('wm','deiconify',self.panel_tabs[name]._w)
                self.root.tk.call('raise',self.panel_tabs[name]._w)
            except tk.TclError as error:
                self.status.set(f'Impossibile aprire il pannello {name}: {error}')
                visible=False
        elif name in self.panel_floating or name in self.panel_popovers:
            tab=self.panel_tabs[name]
            try:
                geometry=self.root.tk.call('wm','geometry',tab._w)
                if geometry:self.panel_geometry[name]=normalize_window_geometry(
                    geometry,self.root.winfo_screenwidth(),self.root.winfo_screenheight())
                self.root.tk.call('wm','withdraw',tab._w)
            except tk.TclError as error:
                self.status.set(f'Impossibile nascondere il pannello {name}: {error}')
                return
        if name=='Strumento':self.panel_context_visible.set(visible)
        self.panel_visibility[name].set(visible)
        self.refresh_context_panel_rail()
        self.refresh_context_panel_icons()
        if save:self.schedule_panel_layout_save()

    def toggle_context_palette(self,name):
        if name in CONTEXT_PANEL_NAMES and self.panel_groups.get(name)=='context':
            if name in self.panel_floating:self.toggle_context_floating_panel(name)
            else:self.set_context_palette_visible(name,not self.panel_visibility[name].get())
        elif self.panel_visibility.get(name) and self.panel_visibility[name].get():
            self.hide_panel(name)
        else:
            self.show_panel(name)

    def toggle_context_floating_panel(self,name,save=True):
        """Toggle a detached palette between its square launcher and open panel."""
        if name not in CONTEXT_PANEL_NAMES or name not in self.panel_floating:return
        if name in self.panel_collapsed:
            self.expand_context_floating_panel(name,save=save)
        elif not self.panel_visibility[name].get():
            self.show_panel(name,save=save)
        else:
            self.collapse_context_floating_panel(name,save=save)

    def collapse_context_floating_panel(self,name,save=True):
        if name not in CONTEXT_PANEL_NAMES or name not in self.panel_floating:return
        tab=self.panel_tabs[name]
        try:
            geometry=self.root.tk.call('wm','geometry',tab._w)
            if geometry:self.panel_geometry[name]=normalize_window_geometry(
                geometry,self.root.winfo_screenwidth(),self.root.winfo_screenheight())
            geometry=self.panel_geometry.get(name,'')
            import re
            match=re.fullmatch(r'(\d+)x(\d+)\+(-?\d+)\+(-?\d+)',str(geometry))
            if match is None:return
            _,_,x,y=map(int,match.groups())
            self.root.tk.call('wm','minsize',tab._w,44,44)
            self.panel_collapsed.add(name)
            self.panel_scroll_canvases[name].pack_forget()
            self.panel_scrollbars[name].pack_forget()
            self.hide_panel_resize_grips(name)
            self.refresh_context_panel_icons()
            self.root.tk.call('wm','geometry',tab._w,f'48x48+{x}+{y}')
            self.root.tk.call('wm','deiconify',tab._w)
            self.root.tk.call('raise',tab._w)
            self.panel_visibility[name].set(True)
            if name=='Strumento':self.panel_context_visible.set(True)
        except (AttributeError,tk.TclError,TypeError,ValueError) as error:
            self.status.set(f'Impossibile ridurre il pannello a quadratino: {error}')
            self.panel_collapsed.discard(name)
            return
        self.refresh_context_panel_rail()
        if save:self.schedule_panel_layout_save()

    def expand_context_floating_panel(self,name,save=True):
        if name not in self.panel_collapsed:return
        tab=self.panel_tabs[name]
        geometry=self.panel_geometry.get(name) or self.context_palette_default_geometry(name)
        try:
            geometry=normalize_window_geometry(geometry,
                self.root.winfo_screenwidth(),self.root.winfo_screenheight())
            self.root.tk.call('wm','minsize',tab._w,
                min(320,self.root.winfo_screenwidth()),min(240,self.root.winfo_screenheight()))
            self.root.tk.call('wm','geometry',tab._w,geometry)
            scrollbar=self.panel_scrollbars[name];canvas=self.panel_scroll_canvases[name]
            scrollbar.pack(side='right',fill='y')
            canvas.pack(side='left',fill='both',expand=True)
            header=self.panel_headers[name]
            header.pack_forget()
            header.pack(fill='x',padx=6,pady=4,before=canvas)
            self.panel_collapsed.discard(name)
            self.refresh_context_panel_icons()
            self.root.tk.call('wm','deiconify',tab._w)
            self.root.tk.call('raise',tab._w)
            self.panel_visibility[name].set(True)
            if name=='Strumento':self.panel_context_visible.set(True)
            self.place_panel_resize_grips(name)
        except (AttributeError,tk.TclError,TypeError,ValueError) as error:
            self.status.set(f'Impossibile riaprire il pannello: {error}')
            return
        self.refresh_context_panel_rail()
        if save:self.schedule_panel_layout_save()

    def set_context_panel_visible(self,visible,save=True):
        """Compatibility wrapper for the contextual tool palette."""
        self.set_context_palette_visible('Strumento',visible,save=save)

    def reattach_context_palette(self,name='Strumento',save=True):
        """Snap a floating contextual panel beside its matching icon."""
        if name in self.panel_collapsed:self.expand_context_floating_panel(name,save=False)
        # Restore the matching square briefly so a contextual tab embedded in
        # another group can be moved back to its own rail anchor.
        self.refresh_context_panel_rail(force_show=name)
        if self.panel_groups.get(name)!='context':
            self.move_panel_group(name,'context',save=False,select=False,open_context=False)
            self.refresh_context_panel_rail(force_show=name)
        geometry=self.context_palette_default_geometry(name)
        if name not in self.panel_floating:
            self.panel_geometry[name]=geometry
            self.set_context_palette_visible(name,True,save=save)
            self.refresh_context_panel_rail()
            return
        try:
            tab=self.panel_tabs[name]
            self.root.tk.call('wm','geometry',tab._w,geometry)
            self.panel_floating.pop(name,None)
            self.panel_popovers.add(name)
            self.panel_geometry[name]=geometry
            self.place_panel_resize_grips(name)
            self.root.tk.call('wm','deiconify',tab._w)
            self.root.tk.call('raise',tab._w)
        except tk.TclError as error:
            self.status.set(f'Impossibile riagganciare il pannello {name}: {error}')
            return
        self.panel_visibility[name].set(True)
        if name=='Strumento':self.panel_context_visible.set(True)
        self.refresh_context_panel_rail()
        if save:self.schedule_panel_layout_save()

    def tool_drag_press(self,event,name):
        self.tool_drag={'source':name,'start':(event.x_root,event.y_root),'moved':False,'target':None}

    def tool_drop_target_at(self,x_root,y_root):
        widget=self.root.winfo_containing(x_root,y_root)
        while widget is not None:
            name=self.tool_button_names.get(str(widget))
            if name is not None:return name
            widget=getattr(widget,'master',None)
        return None

    def tool_drag_motion(self,event):
        drag=self.tool_drag
        if not isinstance(drag,dict):return
        start_x,start_y=drag['start']
        if not drag['moved'] and max(abs(event.x_root-start_x),abs(event.y_root-start_y))<5:return
        drag['moved']=True
        target=self.tool_drop_target_at(event.x_root,event.y_root)
        if target!=drag['target']:
            drag['target']=target;self.refresh_tool_button_states()

    def tool_drag_release(self,event,name):
        drag=self.tool_drag;self.tool_drag=None
        if not isinstance(drag,dict):
            self.activate_tool(name);return 'break'
        moved=(drag['moved'] or drag_threshold_reached(drag['start'],(event.x_root,event.y_root)))
        if moved:
            target=self.tool_drop_target_at(event.x_root,event.y_root) or drag.get('target')
            if target and target!=drag['source']:
                self.tool_order=reorder_tool(self.tool_order,drag['source'],target)
                self.reflow_tool_buttons();self.save_tool_order()
            else:self.refresh_tool_button_states()
            return 'break'
        self.activate_tool(drag['source'])
        return 'break'

    def reflow_tool_buttons(self):
        columns=9 if getattr(self,'toolbox_horizontal',False) else 2
        for index,name in enumerate(self.tool_order):
            self.tool_buttons[name].grid_configure(row=index//columns,column=index%columns)

    def set_toolbox_orientation(self, horizontal):
        """Lay out the toolbox as a short strip on top/bottom, as a rail on sides."""
        horizontal=bool(horizontal)
        if getattr(self,'toolbox_horizontal',None)==horizontal:return
        self.toolbox_horizontal=horizontal
        rail=self.toolbox_rail
        for child in (self.toolbox_handle,self.toolbox_instructions,self.toolbox,
                      self.rail_color_panel,self.toolbox_separator,self.toolbox_caption,self.toolbox_help):
            child.pack_forget()
        for child in (self.color_pair_canvas,self.color_actions,self.color_picker_button,
                      self.color_target_label,self.palette_toggle_button,self.rail_palette_frame,
                      self.color_palette_help):
            child.pack_forget()
        for index,color_chip in enumerate(self.rail_palette_frame.winfo_children()):
            color_chip.grid_configure(row=index//(12 if horizontal else 4),
                                      column=index%(12 if horizontal else 4))
        self.reflow_tool_buttons()
        if horizontal:
            rail.configure(padx=8,pady=4)
            self.toolbox_handle.configure(text='⠿  STRUMENTI')
            self.toolbox_handle.pack(side='left',anchor='center',padx=(0,8))
            self.toolbox.pack(side='left',anchor='center',padx=(0,8))
            self.toolbox_separator.configure(orient='vertical')
            self.toolbox_separator.pack(side='left',fill='y',padx=6,pady=4)
            self.rail_color_panel.pack(side='left',fill='y',padx=4,pady=0)
            self.color_pair_canvas.pack(side='left',anchor='center',padx=3,pady=2)
            self.color_actions.pack(side='left',fill='y',padx=2)
            self.color_picker_button.pack(side='left',fill='y',padx=2)
            self.color_target_label.pack(side='left',fill='y',padx=3)
            self.palette_toggle_button.pack(side='left',fill='y',padx=2)
            if self.color_palette_expanded.get():
                self.rail_palette_frame.pack(side='left',anchor='center',padx=3,pady=1)
            self.toolbox_caption.pack(side='left',anchor='center',padx=7)
        else:
            rail.configure(padx=6,pady=10)
            self.toolbox_handle.configure(text='⠿  STRUMENTI')
            self.toolbox_handle.pack(anchor='w',padx=6,pady=(0,8))
            self.toolbox_instructions.pack(anchor='w',padx=6,pady=(0,5))
            self.toolbox.pack(anchor='center')
            self.toolbox_separator.configure(orient='horizontal')
            self.rail_color_panel.pack(fill='x',pady=(7,3))
            self.color_pair_canvas.pack(anchor='center',pady=(0,2))
            self.color_actions.pack(fill='x',pady=(0,3))
            self.color_picker_button.pack(fill='x',pady=(0,3))
            self.color_target_label.pack(fill='x',pady=(0,2))
            self.palette_toggle_button.pack(fill='x',pady=(1,3))
            if self.color_palette_expanded.get():
                self.rail_palette_frame.pack(anchor='center',pady=(0,2))
            self.color_palette_help.pack(anchor='w',pady=(2,0))
            self.toolbox_separator.pack(fill='x',pady=12)
            self.toolbox_caption.pack(anchor='w',padx=6)
            self.toolbox_help.pack(anchor='w',padx=6,pady=10)

    def save_tool_order(self):
        try:
            preferences=self.read_ui_preferences();preferences['tool_order']=list(self.tool_order)
            _atomic_json(user_config_path('ui_preferences.json',legacy_path=ROOT/'ui_preferences.json'),preferences)
        except (OSError,ValueError,TypeError) as error:
            self.status.set('Ordine strumenti non salvato: '+str(error))

    def shortcut(self,command):
        if isinstance(self.root.focus_get(),(tk.Entry,ttk.Entry,ttk.Spinbox,ttk.Combobox,tk.Text)): return
        if self.root.grab_current() is None and self.doc is not None:
            command();return 'break'

    def route_puppet_hotkey(self,event,command=None):
        if getattr(self,'puppet',None) is not None:
            key=str(getattr(event,'keysym','')).lower()
            text_focus=isinstance(self.root.focus_get(),(tk.Entry,ttk.Entry,ttk.Spinbox,ttk.Combobox,tk.Text))
            # Enter confirms Puppet Warp even when focus is still on one of its
            # numeric controls; other global shortcuts remain suppressed there.
            if text_focus and key not in ('return','kp_enter'):return
            handled=self.puppet_key_action(event)
            if handled:return handled
        if command is not None:return self.shortcut(command)

    def schedule(self):
        if self.redraw_id: return
        self.redraw_id=self.root.after(16,self.render)

    def params(self):
        return self.low.get(),self.high.get(),self.edge.get(),self.feather.get(),self.border_width.get(),self.border_transparency.get()

    def adjusted_ai(self):
        if self.ai_mask is None: return None
        key=(id(self.ai_mask),self.params())
        if self.ai_adjust_cache is None or self.ai_adjust_cache[0]!=key:
            self.ai_adjust_cache=(key,adjust_mask(self.ai_mask,*key[1]))
        return self.ai_adjust_cache[1]

    def capture_ai_preview_state(self):
        return {'document':self.doc,'layer':self.doc.layer.identity,'selection':self.doc.selection,
                'auto_selection':self.auto_selection,'view':self.view.get(),'ai_mask':self.ai_mask,
                'ai_layer':self.ai_layer,'preview_ai':self.preview_ai.get(),
                'layer_selection':self.selection_maps.get(self.doc.layer.identity),
                'selection_owner':self.selection_owner,'revision':self.doc.revision}

    def ai_preview_is_active(self):
        state=self.ai_preview_rollback
        return (state is not None and self.doc is state['document'] and self.doc is not None and
                self.ai_mask is not None and self.ai_layer==self.doc.layer.identity)

    def update_ai_preview_controls(self):
        banner=getattr(self,'ai_preview_banner',None)
        visible=self.ai_preview_is_active()
        if banner is not None:
            if visible and not banner.winfo_manager():banner.pack(fill='x',pady=5,before=self.ai_model_combo)
            elif not visible and banner.winfo_manager():banner.pack_forget()
        indicator=getattr(self,'ai_preview_indicator',None)
        if indicator is not None and visible!=getattr(self,'ai_preview_indicator_visible',False):
            self.ai_preview_indicator_visible=visible
            self.commandbar_compact=None
            self.layout_command_bar()

    def cancel_ai_preview(self):
        state=self.ai_preview_rollback
        if state is None or self.doc is not state['document'] or self.doc is None:return
        same_layer=self.doc.layer.identity==state['layer']
        self.ai_mask,self.ai_layer=state['ai_mask'],state['ai_layer']
        self.preview_ai.set(state['preview_ai']);self.view.set(state['view'])
        if same_layer or not self.independent_selection.get():
            self.doc.selection=state['selection'];self.auto_selection=state['auto_selection']
            if self.independent_selection.get():
                if state['layer_selection'] is None:self.selection_maps.pop(state['layer'],None)
                else:self.selection_maps[state['layer']]=state['layer_selection']
                self.doc.selection_maps=self.selection_maps
                self.selection_owner=state['selection_owner']
        else:
            if state['layer_selection'] is None:self.selection_maps.pop(state['layer'],None)
            else:self.selection_maps[state['layer']]=state['layer_selection']
            self.doc.selection_maps=self.selection_maps
            self.selection_owner=(id(self.doc),self.doc.layer.identity)
            self.auto_selection=False
        self.ai_preview_rollback=None;self.doc.changed(composition=False);self.render()
        self.status.set('Anteprima IA annullata: ripristinata la selezione precedente, pixel invariati.')

    def keep_ai_selection(self):
        if not self.ai_preview_is_active():return
        identity=self.doc.layer.identity;self.doc.selection=self.adjusted_ai()
        if self.independent_selection.get():
            self.selection_maps[identity]=self.doc.selection;self.doc.selection_maps=self.selection_maps
        self.selection_owner=(id(self.doc),identity);self.auto_selection=False
        self.preview_ai.set(False);self.view.set('Selezione');self.ai_preview_rollback=None
        self.doc.changed(composition=False);self.render()
        self.status.set('Selezione IA mantenuta. I pixel del livello sono invariati.')

    def keep_ai_preview_before_action(self):
        if self.ai_preview_is_active():
            self.keep_ai_selection();return True
        return False

    def finish_ai_preview_after_operation(self):
        state=self.ai_preview_rollback
        if state is None or self.doc is not state['document'] or self.ai_layer!=state['layer']:return False
        same_layer=self.doc.layer.identity==state['layer']
        changed=(self.doc.revision!=state.get('revision') or not self.auto_selection or
                 not self.preview_ai.get() or not same_layer)
        if not changed:return False
        identity=state['layer']
        if same_layer and self.auto_selection and self.ai_mask is not None:
            self.doc.selection=self.adjusted_ai()
        if self.independent_selection.get():
            self.selection_maps[identity]=self.adjusted_ai() if self.auto_selection else self.doc.selection
            self.doc.selection_maps=self.selection_maps
        if same_layer:self.selection_owner=(id(self.doc),identity)
        self.auto_selection=False;self.preview_ai.set(False);self.ai_preview_rollback=None
        if self.doc.revision==state.get('revision'):self.doc.changed(composition=False)
        return True

    def action(self,fn,message='',damage_layers=None):
        self.paint_stroke=None;self.paint_stroke_state=None
        if self.busy or self.doc is None or getattr(self,'puppet_apply_lock',None) is not None:return
        self.keep_ai_preview_before_action()
        if hasattr(self,'edit_history'):self.edit_history.record()
        try:
            base_revision=self.doc.composition_revision;result=fn()
            if damage_layers and self.doc.composition_revision!=base_revision:self.record_composition_damage(damage_layers,base_revision)
            self.auto_selection=False;self.refresh_layers();self.render()
            if message: self.status.set(message)
            return result
        except Exception as error: self.status.set(str(error))

    def new_project(self):
        if self.busy: return
        dialog=tk.Toplevel(self.root);dialog.title('Nuovo progetto');dialog.transient(self.root);dialog.grab_set()
        frame=ttk.Frame(dialog,padding=16);frame.pack()
        width=tk.StringVar(value='1280');height=tk.StringVar(value='720')
        for label,var in [('Larghezza (px)',width),('Altezza (px)',height)]:
            ttk.Label(frame,text=label).pack(anchor='w');ttk.Entry(frame,textvariable=var,width=16).pack(fill='x',pady=4)
        def create():
            try:
                w,h=int(width.get()),int(height.get())
                if min(w,h)<1 or w*h>MAX_PIXELS: raise ValueError('Dimensioni positive, massimo 320 milioni di pixel.')
            except ValueError as error: messagebox.showerror('Dimensioni',str(error),parent=dialog);return
            if self.document_tabs.new_canvas(w,h):dialog.destroy()
        ttk.Button(frame,text='Crea progetto',command=create).pack(fill='x',pady=8)
        ttk.Button(frame,text='Annulla',command=dialog.destroy).pack(fill='x')
        dialog.bind('<Return>',lambda e:create())

    def open(self,path=None):
        if self.busy:return False
        if path is None:
            path=filedialog.askopenfilenames(title='Apri uno o più file',filetypes=[('Tutti i file','*.*'),('Immagini e progetti',('*.png','*.jpg','*.jpeg','*.webp','*.bmp','*.tif','*.tiff','*.aahc','*.scontorno')),('Video',('*.mp4','*.mov','*.mkv','*.avi','*.webm','*.gif'))])
        if not path:return False
        paths=path if isinstance(path,(tuple,list)) else [path]
        return self.document_tabs.open_many(paths)

    def _load_document(self,path):
        if self.busy:return False
        self.stash_folder_review()
        if Path(path).suffix.lower() in ('.mp4','.mov','.mkv','.avi','.webm','.m4v','.gif','.mpg','.mpeg','.wmv','.mts','.m2ts','.ts','.ogv','.3gp','.asf','.flv'):
            self.path=Path(path)
            return self._import_video(path)
        self.stash_video_frame()
        return self.run_job(lambda:self._read_document(path),f'Apertura di {Path(path).name}…')

    @staticmethod
    def _read_document(path):
        """Decode an image or project archive without blocking the Tk event loop."""
        if is_project_file(path):
            document,settings=Document.load(path)
            session=load_session(path,cache_dir()/'videos')
            try:
                edit_history=read_edit_history(path,document)
                history_error=None
            except (OSError,ValueError,KeyError,zipfile.BadZipFile) as error:
                edit_history=None;history_error=str(error)
            if edit_history is not None or history_error:
                if session is None:session={}
                session['_edit_history']=edit_history
                session['_edit_history_error']=history_error
        else:
            document=Document.from_owned_image(load_image(path));settings={};session=None
        composite=document.composite_for_display()
        return ('document_load',str(path),document,settings,session,composite)

    def _finish_document_load(self,path,document,saved_settings,session,composite):
        config=saved_settings.get('automation')
        if config and not self.preset_selected.get():
            self.selection_flatten.set(bool(config.get('selection_flatten',False)))
            self.automation_control.set(config.get('control',True));self.automation_step_order=normalize_step_order(config);self.independent_selection.set(config.get('independent_selection',True));self.automation_export.set(config.get('export',False));self.automation_crop.set(config.get('crop_content',False));self.automation_expand.set(str(config.get('expand',.2)))
            self.automation_first_count.set(str(config.get('first_count',3)));self.automation_second_count.set(str(config.get('second_count',1)))
            self.automation_cleanup_count.set(str(config.get('cleanup_count',1)));self.automation_cleanup_expand.set(str(config.get('cleanup_expand',.6)))
            self.automation_cleanup_flatten.set(bool(config.get('cleanup_flatten',config.get('selection_flatten',False))))
            self.set_automation_workflow(normalize_workflow(config))
            self.refresh_automation_steps()
            for var,value in zip([self.low,self.high,self.edge,self.feather,self.border_width,self.border_transparency],config.get('mask',[0,255,0,0,0,0])):var.set(value)
            self.clean.set(config.get('clean',False))
        self.doc=document
        self.video_resume=None;self.video_info=None;self.video_results={};self.video_list.delete(0,'end');self.video_rows=[];self.video_row_by_index={};self._video_rows_signature=None;self._video_list_enabled=None
        self.video_selection_anchor=None
        self.video_document=None;self.video_current=None;self.video_is_overlay=False;self.video_overlay.set(False);self.crop_rect=None
        self.selection_maps=getattr(self.doc,'selection_maps',{});self.selection_owner=(id(self.doc),self.doc.layer.identity);self.review_pending=None;self.layer_review_pending=None;self.continue_button.configure(state='normal')
        self.path=Path(path);self.ai_mask=self.ai_layer=None;self.auto_selection=False;self.lasso_points=[]
        self.cached_document=composite;self.cached_revision=(id(self.doc),self.doc.composition_revision)
        self.display_cache_key=None;self.display_cache_refs=None
        self.view.set('Trasparenza');self.refresh_layers();self.fit()
        # Restore the video session first so the persisted history's current
        # checkpoint can be rebound to the actual relocated frame-cache paths.
        video_session=session if session and 'info' in session else None
        edit_history=session.get('_edit_history') if session else None
        history_error=session.get('_edit_history_error') if session else None
        if video_session:
            self.video_info=video_session['info'];self.video_results=video_session['results'];self.video_offsets={int(k):tuple(v) for k,v in video_session.get('offsets',{}).items()};self.video_enabled=set(video_session['enabled']);self.video_deleted=set(video_session['deleted']);self.video_history=[]
            self.video_processed.set(video_session['processed']);self.video_current=video_session['current'];self.refresh_video_list()
            for var,key in [(self.video_start,'start'),(self.video_end,'end'),(self.video_every,'every')]:var.set(video_session[key])
            self.video_label.set(f'{Path(self.video_info["source"]).name} • {self.video_info["count"]} frame')
            self.video_overlay.set(video_session['overlay'])
            if video_session['overlay']:
                self.video_is_overlay=True;self.video_document=None
                if 'offsets' not in video_session and video_session['processed'] and self.video_results:
                    # Old projects saved a flattened mixture; rebuild only the saved processed frames.
                    self.video_enabled.intersection_update(self.video_results)
                    reference=self.video_results.get(self.video_current,next(iter(self.video_results.values())))
                    with Image.open(reference) as image:self.video_info['size']=list(image.size)
                    self.refresh_video_list();self.refresh_video_overlay()
                else:self.refresh_layers();self.fit()
            elif self.video_current in self.video_rows:self.load_video_frame(self.video_current)
        if edit_history is not None:
            from redo import capture
            self.edit_history.load_data(edit_history,self.doc,capture(self)[4])
            self.status.set(localization.tr('Documento aperto')+' · '+localization.tr('Storia'))
        else:
            self.edit_history.record()
            self.status.set('Progetto aperto, inclusa la sessione video.' if video_session else 'Documento aperto.')
        if history_error:
            self.status.set(localization.tr('Cronologia non caricata; il documento è stato aperto.')+' '+history_error)

    def toggle_delete_color_view(self):
        self.render()

    def toggle_selected_view(self):
        if self.video_info is not None and (self.only_selected.get() or self.video_is_overlay):
            self.video_overlay.set(True);self.refresh_video_overlay(visibility_only=True)
        else: self.render()

    def display_layer_visible(self,layer):
        return layer.identity in self.selected_layer_ids if self.only_selected.get() else layer.visible

    def clear_composition_damage(self):
        self.composition_damage=None;self.composition_damage_base_revision=None;self.composition_damage_revision=None;self.composition_damage_layer_indices=None

    def record_composition_damage(self,layers,base_revision,move_delta=None):
        doc=self.doc
        if doc is None:return False
        layers=tuple(layers)
        if move_delta is None:self.start_composition_preview()
        if self.paint_dirty is not None:
            self.clear_composition_damage();return False
        pending=self.composition_damage
        pending_indices=self.composition_damage_layer_indices
        merge_pending=pending is not None and self.composition_damage_revision==base_revision
        if merge_pending:
            base_revision=self.composition_damage_base_revision
        elif self.cached_revision!=(id(doc),base_revision):
            self.clear_composition_damage();return False
        x0=y0=doc.size[0];x1=y1=0
        changed_indices=set();indices_valid=True
        row_by_identity=getattr(self,'layer_row_by_identity',{})
        layer_rows=getattr(self,'layer_rows',())
        offsets=((0,0),(-move_delta[0],-move_delta[1])) if move_delta is not None else ((0,0),)
        for layer in layers:
            row=row_by_identity.get(layer.identity)
            if row is None or not 0<=row<len(layer_rows):indices_valid=False
            else:
                index=layer_rows[row]
                if not 0<=index<len(doc.layers) or doc.layers[index] is not layer:indices_valid=False
                else:changed_indices.add(index)
            if move_delta is not None and (not layer.visible or not layer.opacity):continue
            bounds,_=cache_layer_alpha_info(layer)
            if not bounds:continue
            for dx,dy in offsets:
                left=max(0,layer.x+dx+bounds[0]);top=max(0,layer.y+dy+bounds[1])
                right=min(doc.size[0],layer.x+dx+bounds[2]);bottom=min(doc.size[1],layer.y+dy+bounds[3])
                if right>left and bottom>top:
                    x0=min(x0,left);y0=min(y0,top);x1=max(x1,right);y1=max(y1,bottom)
        if pending is not None and pending[2]>pending[0] and pending[3]>pending[1]:
            x0=min(x0,pending[0]);y0=min(y0,pending[1]);x1=max(x1,pending[2]);y1=max(y1,pending[3])
        if merge_pending:
            if pending_indices is None:indices_valid=False
            else:changed_indices.update(pending_indices)
        damage=(x0,y0,x1,y1) if x1>x0 and y1>y0 else (0,0,0,0)
        if damage[2]>damage[0] and damage[3]>damage[1]:
            area=(damage[2]-damage[0])*(damage[3]-damage[1])
            if area*4>=doc.size[0]*doc.size[1]*3:
                self.clear_composition_damage();return False
        self.composition_damage=damage
        self.composition_damage_base_revision=base_revision
        self.composition_damage_revision=doc.composition_revision
        self.composition_damage_layer_indices=tuple(sorted(changed_indices)) if indices_valid else None
        return True

    def refresh_layers(self):
        scroll=self.layer_list.yview()[0];horizontal=self.layer_list.xview()[0]
        if self.layer_name_entry is not None:
            self.layer_name_entry.destroy();self.layer_name_entry=None
        if self.doc is not None: self.layer_opacity.set(self.doc.layer.opacity)
        if self.doc is None:
            self.layer_list.delete(0,'end');self.layer_rows=[];self.layer_row_by_identity={};self._layer_list_labels=None;self.layer_selection_anchor=None;return
        valid={layer.identity for layer in self.doc.layers}
        self.selected_layer_ids &= valid
        if self.doc.layer.identity not in self.selected_layer_ids and not self.layers_deselected: self.selected_layer_ids={self.doc.layer.identity}
        self.layer_rows=list(range(len(self.doc.layers)-1,-1,-1))
        self.layer_row_by_identity={self.doc.layers[index].identity:row for row,index in enumerate(self.layer_rows)}
        if self.layer_selection_anchor not in valid:self.layer_selection_anchor=self.doc.layer.identity
        labels=tuple(Studio.layer_label(self.doc.layers[index]) for index in self.layer_rows)
        rebuild=labels!=getattr(self,'_layer_list_labels',None) or self.layer_list.size()!=len(labels)
        if rebuild:
            self.layer_list_items.set(labels)
            self._layer_list_labels=labels
        selected=tuple(row for row,index in enumerate(self.layer_rows) if self.doc.layers[index].identity in self.selected_layer_ids)
        if rebuild or selected!=self.layer_list.curselection():
            self.layer_list.selection_clear(0,'end');first=last=None
            for row in selected:
                if first is None: first=last=row
                elif row==last+1: last=row
                else: self.layer_list.selection_set(first,last);first=last=row
            if first is not None: self.layer_list.selection_set(first,last)
        self.layer_list.activate(self.layer_rows.index(self.doc.active))
        anchor_row=self.layer_row_by_identity.get(self.layer_selection_anchor,self.layer_rows.index(self.doc.active))
        self.layer_selection_anchor=self.doc.layers[self.layer_rows[anchor_row]].identity
        self.layer_list.selection_anchor(anchor_row)
        Studio.sync_layer_option_controls(self)
        self.layer_list.yview_moveto(scroll);self.layer_list.xview_moveto(horizontal)

    def refresh_layer_selection(self):
        if self.doc is None: return
        if len(self.layer_rows)!=len(self.doc.layers) or len(self.layer_row_by_identity)!=len(self.doc.layers):
            self.refresh_layers();return
        selected={self.layer_row_by_identity[identity] for identity in self.selected_layer_ids if identity in self.layer_row_by_identity}
        current=set(self.layer_list.curselection())
        for rows,operation in ((current-selected,self.layer_list.selection_clear),(selected-current,self.layer_list.selection_set)):
            first=last=None
            for row in sorted(rows):
                if first is None: first=last=row
                elif row==last+1: last=row
                else: operation(first,last);first=last=row
            if first is not None: operation(first,last)
        row=self.layer_row_by_identity.get(self.doc.layer.identity)
        if row is None:self.refresh_layers();return
        self.layer_list.activate(row)
        anchor_row=self.layer_row_by_identity.get(self.layer_selection_anchor,row)
        self.layer_selection_anchor=self.doc.layers[self.layer_rows[anchor_row]].identity
        self.layer_list.selection_anchor(anchor_row)
        self.layer_opacity.set(self.doc.layer.opacity)
        Studio.sync_layer_option_controls(self)
        Studio.sync_layer_styles_panel(self)

    @staticmethod
    def layer_label(layer):
        group=(f'{layer.group_name} › ' if layer.group_id else '')
        group_state='' if layer.group_visible else '⦸ '
        return f"[{'●' if layer.visible else '○'}] {group_state}{group}{layer.name}"

    def sync_layer_option_controls(self):
        if self.doc is None or not hasattr(self,'layer_blend_combo'):return
        labels={'normal':'Normale','multiply':'Moltiplica','screen':'Scolora','overlay':'Sovrapponi',
                'darken':'Scurisci','lighten':'Schiarisci','difference':'Differenza','add':'Aggiungi'}
        self.layer_options_sync=True
        try:
            layer=self.doc.layer
            self.layer_blend_mode.set(labels.get(layer.blend_mode,'Normale'))
            self.layer_lock_pixels.set(layer.lock_pixels);self.layer_lock_alpha.set(layer.lock_alpha)
            self.layer_lock_position.set(layer.lock_position);self.layer_clip_to_below.set(layer.clipped_to_below)
        finally:self.layer_options_sync=False

    def apply_layer_options(self,event=None):
        if self.layer_options_sync or self.doc is None or self.busy:return
        labels={'Normale':'normal','Moltiplica':'multiply','Scolora':'screen','Sovrapponi':'overlay',
                'Scurisci':'darken','Schiarisci':'lighten','Differenza':'difference','Aggiungi':'add'}
        mode=labels.get(self.layer_blend_mode.get(),'normal')
        layer=self.doc.layer
        values=(mode,bool(self.layer_lock_pixels.get()),bool(self.layer_lock_alpha.get()),
                bool(self.layer_lock_position.get()),bool(self.layer_clip_to_below.get()))
        previous=(layer.blend_mode,layer.lock_pixels,layer.lock_alpha,layer.lock_position,layer.clipped_to_below)
        if values==previous:return
        def apply():
            self.doc.checkpoint()
            (layer.blend_mode,layer.lock_pixels,layer.lock_alpha,layer.lock_position,
             layer.clipped_to_below)=values
            self.doc.changed(composition=(values[0]!=previous[0] or values[4]!=previous[4]))
        self.action(apply,localization.tr('Proprietà del livello aggiornate. Ctrl+Z annulla.'))

    def group_selected_layers(self):
        if self.doc is None or self.busy:return
        indices=self.selected_layer_indices()
        if len(indices)<2:self.status.set(localization.tr('Seleziona almeno due livelli da raggruppare.'));return
        names={layer.group_name.casefold() for layer in self.doc.layers if layer.group_id}
        name='Gruppo';suffix=2
        while name.casefold() in names:name=f'Gruppo {suffix}';suffix+=1
        self.action(lambda:self.doc.group_layers(indices,name),
                    localization.tr('Livelli raggruppati. Ctrl+Z annulla.'))

    def ungroup_selected_layers(self):
        if self.doc is None or self.busy:return
        indices=self.selected_layer_indices()
        self.action(lambda:self.doc.ungroup_layers(indices),
                    localization.tr('Livelli separati dal gruppo. Ctrl+Z annulla.'))

    def select_active_group(self):
        if self.doc is None or self.busy:return
        group_id=self.doc.layer.group_id
        if not group_id:self.status.set(localization.tr('Il livello attivo non appartiene a un gruppo.'));return
        self.selected_layer_ids={self.doc.layers[index].identity for index in self.doc.group_indices(group_id)}
        self.layers_deselected=False;self.selected_layer_revision+=1
        self.refresh_layer_selection();self.render()

    def toggle_active_group_visibility(self):
        if self.doc is None or self.busy:return
        group_id=self.doc.layer.group_id
        if not group_id:self.status.set(localization.tr('Il livello attivo non appartiene a un gruppo.'));return
        indices=self.doc.group_indices(group_id)
        visible=not all(self.doc.layers[index].group_visible for index in indices)
        self.action(lambda:self.doc.set_group_visible(group_id,visible),
                    localization.tr('Visibilità del gruppo aggiornata. Ctrl+Z annulla.'))

    def selected_layer_indices(self,include_active_fallback=True):
        if self.doc is None: return []
        row_by_identity=getattr(self,'layer_row_by_identity',{})
        rows=getattr(self,'layer_rows',())
        revision=getattr(self,'selected_layer_revision',None)
        key=(revision,self.doc,rows,row_by_identity,bool(include_active_fallback),
             self.doc.active,self.layers_deselected)
        cached=getattr(self,'_selected_layer_indices_cache',None)
        if revision is not None and cached is not None:
            old_key=cached[0]
            if (old_key[0]==revision and old_key[1] is self.doc and old_key[2] is rows
                    and old_key[3] is row_by_identity and old_key[4:]==key[4:]):
                return list(cached[1])
        selected=sorted(rows[row] for identity in self.selected_layer_ids
                        if (row:=row_by_identity.get(identity)) is not None and row<len(rows))
        if not selected and include_active_fallback and not self.layers_deselected:
            selected=[self.doc.active]
        if revision is not None:self._selected_layer_indices_cache=(key,tuple(selected))
        return selected

    def toggle_layer_identity(self,identity):
        if identity in self.selected_layer_ids:self.selected_layer_ids.remove(identity)
        else:self.selected_layer_ids.add(identity)
        self.selected_layer_revision+=1

    def select_layer(self,event=None):
        if self.doc is None or self.busy: return
        self.keep_ai_preview_before_action()
        chosen=self.layer_list.curselection()
        if chosen:
            anchor_row=self.layer_list.index('anchor')
            if 0<=anchor_row<len(self.layer_rows):self.layer_selection_anchor=self.doc.layers[self.layer_rows[anchor_row]].identity
            self.layers_deselected=False;self.selected_layer_ids={self.doc.layers[self.layer_rows[row]].identity for row in chosen}
            active=self.layer_list.index('active')
            self.doc.active=self.layer_rows[active if active in chosen else chosen[0]]
            self.layer_opacity.set(self.doc.layer.opacity);self.opacity_stroke=None;self.auto_selection=False;self.paint_stroke=None;self.paint_stroke_state=None
            if self.video_is_overlay: self.sync_canvas_selection()
            else:
                self.start_layer_preview()
                self.render()
            self.status.set(f'{len(chosen)} livelli selezionati • attivo: {self.doc.layer.name}')

    def start_layer_preview(self):
        if not self.only_selected.get():return
        if self.layer_preview_timer is not None:self.root.after_cancel(self.layer_preview_timer)
        self.layer_preview_timer=self.root.after(120,self.finish_layer_preview)

    def start_composition_preview(self):
        if self.composition_preview_timer is not None:self.root.after_cancel(self.composition_preview_timer)
        self.composition_preview_timer=self.root.after(120,self.finish_composition_preview)

    def finish_composition_preview(self):
        self.composition_preview_timer=None;self.schedule()

    def finish_layer_preview(self):
        self.layer_preview_timer=None;self.render()

    def change_selection_animation(self):
        if self.selection_animation.get():
            if self.selection_animation_after is None:self.selection_animation_after=self.root.after(0,self.animate_selection)
        elif self.selection_animation_after is not None:
            self.root.after_cancel(self.selection_animation_after);self.selection_animation_after=None
        self.render();self.remember_selection_animation()

    def stop_list_autoscroll(self,event=None):
        # Custom dragging must not start Tk's repeating ListboxAutoScan timer.
        self.root.tk.call('tk::CancelRepeat')
        return 'break'

    def layer_press(self,event):
        self.stop_list_autoscroll()
        if self.doc is None or self.busy: return 'break'
        row=self.layer_list.nearest(event.y)
        if not 0<=row<len(self.layer_rows): return 'break'
        if event.x<=28:
            self.start_visibility_stroke('layer',row);return 'break'
        self.layer_list.focus_set();identity=self.doc.layers[self.layer_rows[row]].identity
        control=bool(event.state&4);shift=bool(event.state&1)
        if shift:
            anchor_row=self.layer_row_by_identity.get(self.layer_selection_anchor,row)
            chosen={self.doc.layers[self.layer_rows[index]].identity
                    for index in range(min(anchor_row,row),max(anchor_row,row)+1)}
            if control:chosen.update(self.selected_layer_ids)
            self.selected_layer_ids=chosen
            self.doc.active=self.layer_rows[row]
            if self.layer_selection_anchor not in self.layer_row_by_identity:
                self.layer_selection_anchor=self.doc.layers[self.layer_rows[anchor_row]].identity
        elif control:
            self.toggle_layer_identity(identity)
            self.layer_selection_anchor=identity
        elif identity not in self.selected_layer_ids: self.selected_layer_ids={identity}
        if not control and not shift:self.layer_selection_anchor=identity
        if identity in self.selected_layer_ids: self.doc.active=self.layer_rows[row]
        elif self.selected_layer_ids:
            remaining=self.selected_layer_indices(include_active_fallback=False)
            if remaining:self.doc.active=remaining[0]
        self.layers_deselected=not bool(self.selected_layer_ids)
        self.layer_drag={'start':event.y,'start_x':event.x,'row':row,'moved':False,'control':control or shift}
        self.auto_selection=False
        if self.video_is_overlay: self.sync_canvas_selection()
        else: self.refresh_layer_selection();self.render()
        return 'break'

    def layer_motion(self,event):
        if self.visibility_stroke is not None:
            self.continue_visibility_stroke(event);return 'break'
        if self.layer_drag is None or self.layer_drag['control'] or self.busy: return 'break'
        if max(abs(event.y-self.layer_drag['start']),abs(event.x-self.layer_drag.get('start_x',event.x)))>=5:
            self.layer_drag['moved']=True;self.layer_list.configure(cursor='fleur')
            if self.over_document_bar(event):
                self.layer_list.configure(cursor='plus');self.status.set('Rilascia sulla barra: apri tutti i livelli selezionati in una nuova scheda.');return 'break'
            row=self.layer_list.nearest(event.y)
            self.status.set(f'Sposta i livelli selezionati vicino a: {self.doc.layers[self.layer_rows[row]].name}')
        return 'break'

    def layer_release(self,event):
        self.stop_list_autoscroll()
        if self.visibility_stroke is not None: return self.visibility_release(event)
        drag=self.layer_drag;self.layer_drag=None;self.layer_list.configure(cursor='')
        if drag is None or not drag['moved'] or self.doc is None or self.busy: return 'break'
        if self.over_document_bar(event):self.open_layers_in_tab();return 'break'
        if not (self.layer_list.winfo_rootx()<=event.x_root<self.layer_list.winfo_rootx()+self.layer_list.winfo_width() and self.layer_list.winfo_rooty()<=event.y_root<self.layer_list.winfo_rooty()+self.layer_list.winfo_height()):return 'break'
        row=self.layer_list.nearest(event.y)
        order=list(reversed(self.doc.layers));moving=[layer for layer in order if layer.identity in self.selected_layer_ids]
        target=order[row]
        if target.identity in self.selected_layer_ids: return 'break'
        remaining=[layer for layer in order if layer.identity not in self.selected_layer_ids]
        position=remaining.index(target)+(1 if row>drag['row'] else 0)
        result=remaining[:position]+moving+remaining[position:]
        active_id=self.doc.layer.identity
        self.doc.checkpoint();self.doc.layers=list(reversed(result))
        self.doc.active=next(i for i,layer in enumerate(self.doc.layers) if layer.identity==active_id)
        self.doc.changed();self.refresh_layers();self.render();self.status.set('Ordine dei livelli aggiornato. Ctrl+Z annulla.')
        return 'break'

    def new_layer(self): self.action(self.doc.new_layer if self.doc else lambda:None,'Creato un livello trasparente.')
    def duplicate_layer(self):
        if self.doc is None or self.busy:return
        indices=self.selected_layer_indices()
        if not indices:
            self.status.set('Seleziona un livello da duplicare.');return
        if self.video_is_overlay and self.video_info is not None:
            saved=self.transfer_clipboard
            try:
                self.transfer_clipboard=('layers',[replace(self.doc.layers[index],pixels=self.doc.layers[index].pixels.copy()) for index in indices])
                self.paste_new()
            finally:self.transfer_clipboard=saved
            return
        def duplicate():
            identities=self.doc.duplicate_layers(indices)
            self.layers_deselected=False;self.selected_layer_ids=set(identities)
        self.action(duplicate,'Livello duplicato. La copia è selezionata; Ctrl+Z annulla.')

    def transform_layers(self,operation):
        if self.doc is None or self.busy or not self.finish_selection():return
        indices=self.selected_layer_indices()
        if not indices:
            self.status.set('Seleziona almeno un livello da trasformare.');return
        label=dict((value,text) for text,value in LAYER_TRANSFORM_COMMANDS).get(operation,'Trasformazione')
        def transform():
            self.sync_independent_selection()
            maps=dict(self.selection_maps);owner=self.selection_owner
            changes=self.doc.transform_layers(indices,operation)
            for identity,(box,position) in changes.items():
                if identity in maps:
                    self.selection_maps[identity]=transform_selection(maps[identity],box,position,operation,self.doc.size)
            stack=getattr(self,'layer_transform_undo_stack',[])
            stack.append((id(self.doc),id(self.doc.history[-1]),maps,owner))
            self.layer_transform_undo_stack=stack[-12:]
            self.ai_mask=self.ai_layer=None;self.preview_ai.set(False)
        self.action(transform,f'{label}: {len(indices)} livelli trasformati. Ctrl+Z annulla.')

    def remove_layer(self):
        if self.doc is None or self.busy: return
        if self.video_is_overlay:
            indices=[int(self.doc.layers[n].identity.split(':')[1]) for n in self.selected_layer_indices() if self.doc.layers[n].identity.startswith('video:')]
            if indices:
                self.video_list.selection_clear(0,'end')
                for index in indices: self.video_list.selection_set(self.video_rows.index(index))
                self.delete_video_selected();return
        indices=self.selected_layer_indices();affected=[self.doc.layers[index] for index in indices]
        self.action(lambda:self.doc.remove_selected_layers(indices),'Livelli selezionati eliminati. Ctrl+Z li ripristina.',damage_layers=affected)
    def set_layer_opacity(self,value):
        if self.doc is None or self.busy: return
        opacity=int(float(value))
        if opacity==self.doc.layer.opacity: return
        if self.opacity_stroke!=self.doc.layer.identity:
            self.doc.checkpoint();self.opacity_stroke=self.doc.layer.identity
        self.doc.layer.opacity=opacity;self.doc.changed();self.render()
        self.status.set(f'Opacità del livello: {opacity}%. I pixel originali sono conservati.')

    def set_layer_all(self,enabled):
        if self.doc is None or self.busy: return
        if self.video_is_overlay and self.video_info is not None:
            self.set_video_all(enabled);return
        if all(layer.visible==enabled for layer in self.doc.layers): return
        base_revision=self.doc.composition_revision;changed_layers=[layer for layer in self.doc.layers if layer.visible!=enabled]
        self.doc.checkpoint()
        for layer in self.doc.layers: layer.visible=enabled
        self.doc.changed(invalidate_composite=False);self.record_composition_damage(changed_layers,base_revision);self.refresh_layers();self.render()
        self.status.set('Tutti i livelli attivati.' if enabled else 'Tutti i livelli disattivati.')

    def toggle_layer(self):
        self.action(self.doc.toggle_visible if self.doc else lambda:None,'Visibilità del livello cambiata.',damage_layers=[self.doc.layer] if self.doc else None)
        if self.video_is_overlay:
            for layer in self.doc.layers:
                if layer.identity.startswith('video:'):
                    index=int(layer.identity.split(':')[1])
                    if layer.visible: self.video_enabled.add(index)
                    else: self.video_enabled.discard(index)
            self.refresh_video_list()

    def reorder_layer(self,up): self.action(lambda:self.doc.reorder(up),'Ordine dei livelli aggiornato.')
    def merge_down(self):
        self.action(self.doc.merge_down if self.doc else lambda:None,'Livelli uniti. Ctrl+Z ripristina i livelli separati.')
        self.ai_mask=self.ai_layer=None

    def merge_up(self):
        self.action(self.doc.merge_up if self.doc else lambda:None,'Livelli uniti. Ctrl+Z ripristina i livelli separati.')
        self.ai_mask=self.ai_layer=None

    def merge_selected(self):
        if self.doc is None or self.busy: return
        self.action(lambda:self.doc.merge_selected(self.selected_layer_indices()),'Livelli selezionati uniti. Ctrl+Z li ripristina separati.')
        self.ai_mask=self.ai_layer=None

    def merge_visible(self):
        self.action(self.doc.merge_visible if self.doc else lambda:None,'Livelli visibili uniti. Ctrl+Z ripristina i livelli separati.')
        self.ai_mask=self.ai_layer=None

    def rename_layer(self):
        if self.doc is None or self.busy: return
        if self.layer_name_entry is not None: return
        row=self.layer_rows.index(self.doc.active);self.layer_list.see(row);self.layer_list.update_idletasks()
        bounds=self.layer_list.bbox(row)
        if bounds is None: return
        x,y,w,h=bounds;identity=self.doc.layer.identity
        entry=ttk.Entry(self.layer_list);self.layer_name_entry=entry
        entry.insert(0,self.doc.layer.name);entry.place(x=30,y=y,width=max(80,self.layer_list.winfo_width()-34),height=h+3)
        entry.focus_set();entry.selection_range(0,'end')
        def finish(save):
            if self.layer_name_entry is not entry: return 'break'
            name=entry.get().strip();self.layer_name_entry=None;entry.destroy()
            layer=next((layer for layer in self.doc.layers if layer.identity==identity),None)
            if save and name and layer is not None and name!=layer.name:
                self.doc.checkpoint();layer.name=name;self.doc.changed(composition=False)
            self.refresh_layers();self.layer_list.focus_set();return 'break'
        entry.bind('<Return>',lambda e:finish(True));entry.bind('<Escape>',lambda e:finish(False))
        entry.bind('<FocusOut>',lambda e:finish(True))

    def copy_layers(self):
        self.copy(whole_layers=True)

    def copy(self,whole_layers=False):
        if self.doc is None or self.busy: return
        if not whole_layers and not self.finish_selection():return
        focus=self.root.focus_get()
        # A pixel selection takes priority, even after switching to Move or
        # clicking the layer list. Full layers have their own explicit command.
        whole=whole_layers or self.doc.selection is None
        if whole:
            items=[]
            if focus is self.video_list and self.video_info is not None:
                indices=[self.video_rows[row] for row in self.video_list.curselection()]
                for index in indices:
                    layer=next((l for l in self.doc.layers if l.identity==f'video:{index}'),None) if self.video_is_overlay else None
                    if layer is not None: items.append(replace(layer,pixels=layer.pixels.copy()))
                    else:
                        source=self.video_sources([index],prefer_results=True)[0]
                        image=Document.load(source[2])[0].composite() if source[2] and Path(source[2]).exists() else Image.open(source[1]).convert('RGBA')
                        x,y=self.video_offsets.get(index,(0,0));items.append(Layer(f'Frame {index}',image,x,y,index in self.video_enabled))
            else: items=[replace(self.doc.layers[n],pixels=self.doc.layers[n].pixels.copy()) for n in self.selected_layer_indices()]
            if not items: self.status.set('Seleziona almeno un livello o frame da copiare.');return
            self.transfer_clipboard=('layers',items);self.status.set(f'Copiati {len(items)} livelli / frame. Ctrl+V li incolla anche in un altro progetto.');return
        if not self.finish_selection(): return
        clip=self.action(lambda:self.doc.copy())
        if clip is not None: self.transfer_clipboard=('pixels',clip);self.status.set('Selezione copiata. Puoi incollarla anche in un altro progetto.')

    def cut(self):
        if self.doc is None or self.busy: return
        if not self.finish_selection(): return
        result=self.action(lambda:self.doc.cut())
        if result is not None:
            self.transfer_clipboard=('pixels',self.doc.clipboard)
            self.preview_ai.set(False)
            self.render();self.status.set(f'Tagliati {result:,} pixel reali. Ctrl+V li incolla in un nuovo livello.')
    def paste_new(self):
        if self.doc is None or self.busy: return
        if self.transfer_clipboard is None:
            self.status.set('Prima copia un livello, frame o selezione.');return
        kind,content=self.transfer_clipboard
        if not self.finish_selection():return
        if kind=='pixels':
            self.doc.clipboard=content
            def paste_pixels():
                self.doc.paste(True)
                self.layers_deselected=False;self.selected_layer_ids={self.doc.layer.identity}
            self.action(paste_pixels,'Selezione incollata in un nuovo livello, nella posizione originale. La copia è sovrapposta: usa Sposta livello per trascinarla.');return
        self.doc.checkpoint();pasted=[]
        if self.video_is_overlay and self.video_info is not None:
            self.video_paste_undo.append((id(self.doc),len(self.doc.history),self.video_info['count'],dict(self.video_results),dict(self.video_offsets),set(self.video_enabled)))
        for source in content:
            layer=replace(source,pixels=source.pixels.copy(),identity=uuid.uuid4().hex)
            if self.video_is_overlay and self.video_info is not None:
                self.video_info['count']+=1;index=self.video_info['count'];layer.identity=f'video:{index}';layer.name=f'Frame {index} (copia)'
                folder=Path(self.video_info['folder']);path=folder/f'frame_{index:08d}.png';layer.pixels.save(path)
                thumb=layer.pixels.copy();thumb.thumbnail((180,120));thumb.convert('RGB').save(folder/f'thumb_{index:08d}.jpg')
                self.video_results[index]=str(path);self.video_offsets[index]=(layer.x,layer.y)
                if layer.visible: self.video_enabled.add(index)
            self.doc.layers.append(layer);pasted.append(layer.identity)
        self.doc.active=len(self.doc.layers)-1;self.layers_deselected=False;self.selected_layer_ids=set(pasted);self.doc.selection=None;self.doc.changed()
        if self.video_is_overlay: self.refresh_video_list()
        self.refresh_layers();self.render();self.status.set(f'Incollati {len(pasted)} livelli / frame nel progetto corrente. Ctrl+Z annulla.')

    def paste_here(self):
        if self.doc is None or self.busy or not self.finish_selection():return
        if not self.transfer_clipboard or self.transfer_clipboard[0]!='pixels':
            self.status.set('Copia prima una selezione di pixel. Per incollare livelli interi usa Ctrl+V.');return
        self.doc.clipboard=self.transfer_clipboard[1]
        self.action(lambda:self.doc.paste(False),'Incollato nei pixel del livello attivo.')

    def delete_key(self):
        # StudioEditorShortcuts is intentionally first in Tk's bindtags, so it
        # reaches this method before the later app-wide Marionetta key router.
        # Consume Delete here too, or the generic command would erase pixels.
        if getattr(self,'puppet',None) is not None:
            self.delete_puppet_pin();return 'break'
        if self.doc is None or self.busy: return
        focus=self.root.focus_get()
        if focus is self.layer_list: self.remove_layer();return 'break'
        if focus is self.video_list: self.delete_video_selected();return 'break'
        if self.lasso_points:
            self.lasso_checkpoint();self.lasso_points.pop();self.invalidate_lasso_path();self.render();return 'break'
        tool=self.tool.get()
        moving_layers=tool=='Sposta livello' or (tool=='Naviga' and self.canvas_auto_select.get())
        if moving_layers and self.doc.selection is None and not self.ai_preview_is_active():
            if self.selected_layer_indices():
                self.layer_move_start=None;self.last_point=None;self.move_preview_active=False
                self.moving_layer_cache=None;self.moving_screen_cache=None
                self.moving_viewport_group_cache=None;self.moving_selected_source=None
                self.moving_preview_approximate=False;self.draw_ruler_snap_feedback()
                self.remove_layer()
            else:self.status.set('Seleziona un livello da eliminare.')
            return 'break'
        self.delete_selected();return 'break'

    def delete_selected(self):
        if self.doc is None or self.busy or not self.finish_selection(): return
        indices=self.selected_layer_indices()
        if not indices:
            self.status.set('Seleziona almeno un livello su cui cancellare i pixel.');return
        masks={}
        for index in indices:
            layer=self.doc.layers[index]
            own=self.selection_maps.get(layer.identity) if self.independent_selection.get() else None
            masks[index]=self.doc.selection if index==self.doc.active or own is None else own
        self.preview_ai.set(False)
        count=self.action(lambda:self.doc.delete_layers(indices,masks))
        if count is not None:
            self.status.set(f'Cancellati {count:,} pixel su {len(indices)} livelli selezionati. Ctrl+Z annulla. Eventuali livelli non selezionati sotto possono restare visibili.')
    def lasso_checkpoint(self,append=False):
        if self.doc is None: return
        self._redo_states=[]
        self.ensure_lasso_path_node()
        state=('append',len(self.lasso_points),self.lasso_path_node,self.lasso_path_epoch) if append else ('snapshot',tuple(self.lasso_points),self.lasso_path_node,self.lasso_path_epoch)
        self.lasso_history.append((id(self.doc),self.doc.revision,state,self.lasso_mode,self.doc.selection,self.auto_selection))
        self.lasso_history=self.lasso_history[-150:]

    def invalidate_lasso_trace(self):
        self.lasso_marker_cache=None;self.lasso_trace_cache=None

    def invalidate_lasso_path(self):
        self.invalidate_lasso_trace();self.lasso_path_epoch+=1;self.lasso_path_node=None
        self.lasso_path_list=None;self.lasso_path_length=-1;self.lasso_path_last=None

    def ensure_lasso_path_node(self):
        points=self.lasso_points;last=points[-1] if points else None
        if (self.lasso_path_list is points and self.lasso_path_length==len(points) and
                self.lasso_path_last==last):return
        node=None
        for point in points:node=(node,point)
        self.lasso_path_node=node;self.lasso_path_list=points
        self.lasso_path_length=len(points);self.lasso_path_last=last

    def append_lasso_point(self,point):
        self.ensure_lasso_path_node();self.lasso_points.append(point)
        self.lasso_path_node=(self.lasso_path_node,point);self.lasso_path_list=self.lasso_points
        self.lasso_path_length=len(self.lasso_points);self.lasso_path_last=point

    @staticmethod
    def lasso_points_from_node(node):
        points=[]
        while node is not None:node,point=node;points.append(point)
        points.reverse();return points

    def lasso_checkpoint_matches(self,entry):
        state=entry[2]
        if state[0]=='append':
            self.ensure_lasso_path_node()
            return state[1]==len(self.lasso_points) and state[2] is self.lasso_path_node and state[3]==self.lasso_path_epoch
        return state[1]==tuple(self.lasso_points)

    def restore_lasso_checkpoint(self,entry):
        state=entry[2]
        if state[0]=='append':
            count,node,epoch=state[1:]
            fast=(self.lasso_path_epoch==epoch and self.lasso_path_list is self.lasso_points and
                  self.lasso_path_length==len(self.lasso_points) and len(self.lasso_points)>=count)
            if fast:del self.lasso_points[count:]
            else:self.lasso_points=self.lasso_points_from_node(node)
        else:
            self.lasso_points=list(state[1]);node=state[2];epoch=state[3]
        self.lasso_path_node=node;self.lasso_path_epoch=epoch;self.lasso_path_list=self.lasso_points
        self.lasso_path_length=len(self.lasso_points);self.lasso_path_last=self.lasso_points[-1] if self.lasso_points else None
        self.lasso_mode=entry[3];self.doc.selection=entry[4];self.auto_selection=entry[5]
        self.invalidate_lasso_trace()

    def undo(self):
        from redo import undo
        if hasattr(self,'edit_history'):self.edit_history.record()
        undo(self,self._undo_impl)
        if hasattr(self,'edit_history'):self.edit_history.record('undo')

    def redo(self):
        from redo import redo
        if hasattr(self,'edit_history'):
            history=self.edit_history
            history.record()
            if not getattr(self,'_redo_states',[]) and history.index+1<len(history.states):
                history.go(history.index+1);return
        redo(self)
        if hasattr(self,'edit_history'):self.edit_history.record('redo')

    def _undo_impl(self):
        if self.doc is None or self.busy: return
        self.lasso_edit_drag=None;self.lasso_angle_drag=None
        transform_stack=getattr(self,'layer_transform_undo_stack',[])
        if transform_stack and not self.lasso_points and self.doc.history and transform_stack[-1][:2]==(id(self.doc),id(self.doc.history[-1])):
            _,_,self.selection_maps,self.selection_owner=transform_stack.pop()
            self.doc.undo();self.refresh_layers();self.render();self.status.set('Trasformazione dei livelli annullata.');return
        canvas_stack=getattr(self,'canvas_resize_undo_stack',[])
        if canvas_stack and not self.lasso_points and self.doc.history and canvas_stack[-1][:2]==(id(self.doc),id(self.doc.history[-1])):
            _,_,self.selection_maps,self.selection_owner=canvas_stack.pop()
            self.doc.undo();self.crop_rect=self.crop_drag=None
            self.refresh_layers();self.fit();self.status.set('Modifica della tela annullata.');return
        upscale_stack=getattr(self,'upscale_undo_stack',[])
        upscale_undo=upscale_stack[-1] if upscale_stack else None
        if upscale_undo and not self.lasso_points and self.doc.history and upscale_undo[:2]==(id(self.doc),id(self.doc.history[-1])):
            self.doc.undo();self.selection_maps=upscale_undo[2];self.selection_owner=upscale_undo[3];self.upscale_undo_stack.pop()
            self.refresh_layers();self.fit();self.status.set('Ingrandimento IA annullato.');return
        self.crop_rect=None;self.crop_drag=None
        # An unfinished trace always takes priority over older document actions.
        if self.lasso_points:
            previous=None
            while self.lasso_history and self.lasso_history[-1][:2]==(id(self.doc),self.doc.revision):
                entry=self.lasso_history.pop()
                if not self.lasso_checkpoint_matches(entry): previous=entry;break
            if previous is not None:
                self.restore_lasso_checkpoint(previous)
            else:self.lasso_points.pop();self.invalidate_lasso_path()
            if not self.lasso_points and self.lasso_start_state is not None:
                self.doc.selection,self.auto_selection=self.lasso_start_state
            self.last_point=None;self.lasso_press_start=None
            self.render();self.status.set(f'Laccio: restano {len(self.lasso_points)} punti.');return
        if self.video_paste_undo and self.video_paste_undo[-1][:2]==(id(self.doc),len(self.doc.history)):
            _,_,count,results,offsets,enabled=self.video_paste_undo.pop();self.doc.undo()
            self.video_info['count']=count;self.video_results=results;self.video_offsets=offsets;self.video_enabled=enabled
            self.refresh_video_list();self.refresh_layers();self.render();return
        if (self.root.focus_get() is self.video_list or (self.video_is_overlay and not self.doc.history)) and self.video_history:
            state=self.video_history.pop()
            (self.video_enabled,self.video_deleted,self.video_results,self.video_offsets,
             video_size,video_count,processed,self.selection_maps,self.selection_owner,selection)=state
            self.video_info['size']=list(video_size);self.video_info['count']=video_count
            self.video_processed.set(processed);self.overlay_saved_key=(id(self.doc),self.doc.revision)
            self.video_document=None;self.refresh_video_list();self.refresh_video_overlay()
            if self.doc is not None:self.doc.selection=selection
            return
        self.opacity_stroke=None;self.paint_stroke=None;self.paint_stroke_state=None;self.paint_dirty=None
        if self.lasso_history and self.lasso_history[-1][:2]==(id(self.doc),self.doc.revision):
            self.restore_lasso_checkpoint(self.lasso_history.pop())
            self.render();self.status.set('Ultima modifica del laccio annullata.');return
        if self.doc.history:
            token=id(self.doc.history[-1])
            record=next((entry for entry in reversed(self.closed_lasso_stack) if entry[0]==id(self.doc) and entry[1]==token),None)
            if record is not None:
                _,_,points,mode,point_history,start_state=record;self.closed_lasso_stack.remove(record)
                self.doc.undo();self.lasso_points=list(points);self.lasso_mode=mode;self.auto_selection=False;self.closed_lasso=None;self.lasso_start_state=start_state
                self.lasso_history=[(identity,self.doc.revision,p,m,sel,auto) for identity,rev,p,m,sel,auto in point_history]
                self.render();self.status.set('Laccio precedente riaperto: Ctrl+Z rimuove i suoi punti uno alla volta.');return
        self.lasso_history=[];self.closed_lasso=None
        self.action(lambda:self.doc.undo(),'Ultima modifica annullata.')
        if self.doc is not None and self.independent_selection.get():
            owner=(id(self.doc),self.doc.layer.identity)
            self.selection_owner=owner;self.selection_maps[owner[1]]=self.doc.selection
            self.doc.selection_maps=self.selection_maps;self.render()

    def fill_selection(self):
        if self.doc is None or self.busy or not self.finish_selection(): return
        self.preview_ai.set(False)
        gradient=self.fill_gradient.config()
        opacity=self.fill_gradient.opacity.get() if gradient else self.brush_opacity.get()
        self.action(lambda:self.doc.fill(self.foreground.get(),opacity,gradient=gradient),'Area riempita con il colore scelto. Ctrl+Z annulla.')

    @staticmethod
    def _content_fill_composite(document,layer):
        width,height=layer.pixels.size
        image=Image.new('RGBA',(width,height),(0,0,0,0))
        left=max(0,layer.x);top=max(0,layer.y)
        right=min(document.size[0],layer.x+width);bottom=min(document.size[1],layer.y+height)
        if right>left and bottom>top:
            region=document.composite_region((left,top,right,bottom))
            region.putalpha(region.getchannel('A').point(lambda alpha:255 if alpha else 0))
            image.paste(region,(left-layer.x,top-layer.y))
        return image

    def content_fill(self,source_mask=None,sample_image=None,target_image=None):
        if self.doc is None or self.busy or not self.finish_selection(): return
        if getattr(self.doc.layer,'lock_pixels',False) or getattr(self.doc.layer,'lock_alpha',False):
            self.status.set(localization.tr('Il livello attivo è bloccato.'));return
        if self.doc.selection is None or not self.doc.selection.getbbox():
            self.status.set('Seleziona prima la zona da ricostruire.');return
        layer=self.doc.layer;identity=layer.identity
        target_image=target_image.copy() if target_image is not None else layer.pixels.copy()
        sample_all=bool(self.content_sample_all.get())
        sampling=self.content_sampling.get()
        mask=Image.new('L',target_image.size)
        mask.paste(self.doc.selection,(-layer.x,-layer.y))
        snapshot=self.doc.snapshot_for_composition() if sample_all and sample_image is None else None
        if sampling=='Personalizzata' and source_mask is None:
            if sample_all:
                def prepare_sampling():
                    image=self._content_fill_composite(snapshot,layer)
                    return ('content_sampling_ready',image,target_image,mask,identity)
                self.run_job(prepare_sampling,'Preparazione del composito visibile per scegliere l’area sorgente…')
            else:
                self.content_sampling_dialog(identity,target_image,mask,target_image)
            return
        from PIL import ImageFilter,ImageChops
        try:blend=float(self.content_blend.get())
        except tk.TclError:self.status.set('Fusione bordo: da 0 a 20 px.');return
        if not 0<=blend<=20:self.status.set('Fusione bordo: da 0 a 20 px.');return
        if blend:mask=ImageChops.darker(mask,mask.filter(ImageFilter.GaussianBlur(blend)))
        try:
            engine=self.content_engine.get();method=self.content_method.get();patch=int(self.content_patch.get());context=int(self.content_context.get())
            if not 3<=patch<=31 or not 16<=context<=512: raise ValueError('Dettaglio: 3–31 px. Campionamento: 16–512 px.')
        except (ValueError,tk.TclError) as error: self.status.set(str(error));return
        def worker():
            image=sample_image
            if image is None:image=self._content_fill_composite(snapshot,layer) if sample_all else target_image
            result=reconstruct(image,mask,method,patch,context,lambda message:self.events.put(('progress',message)),engine=engine,sampling=sampling,source_mask=source_mask,color_adaptation=self.content_adaptation.get())
            if sample_all:
                # Sample the merged view but write only the edited selection back
                # into the active layer, preserving its pixels everywhere else.
                import numpy as np
                filled=np.asarray(result)
                output=np.asarray(target_image).copy()
                selected=np.asarray(mask)>0
                output[selected]=filled[selected]
                result=Image.fromarray(output,'RGBA')
            return ('content_fill',result,identity)
        self.run_job(worker,'Ricostruzione del contenuto dai dettagli circostanti…')

    def content_sampling_dialog(self,identity,image,selection,target_image=None):
        import cv2
        import numpy as np
        target_image=image if target_image is None else target_image
        rgba=np.asarray(image).copy();selected=np.asarray(selection)>0
        if not selected.any():return
        height,width=selected.shape;ys,xs=np.where(selected)
        box_left,box_right=int(xs.min()),int(xs.max())+1
        box_top,box_bottom=int(ys.min()),int(ys.max())+1
        try:context=int(self.content_context.get())
        except (tk.TclError,ValueError):context=96
        side=max(int(np.ceil(4*np.sqrt(max(box_right-box_left,50)*max(box_bottom-box_top,50)))),
                 max(box_right-box_left,box_bottom-box_top)+2*context)
        window_w=min(width,side);window_h=min(height,side)
        center_x=(box_left+box_right)/2;center_y=(box_top+box_bottom)/2
        left=max(0,min(width-window_w,int(np.floor(center_x-window_w/2))))
        top=max(0,min(height-window_h,int(np.floor(center_y-window_h/2))))
        valid=(rgba[:,:,3]>=250)&~selected
        initial=np.zeros((height,width),dtype=np.uint8)
        initial[top:top+window_h,left:left+window_w]=255
        initial[~valid]=0
        source=initial.copy()
        background=Image.new('RGBA',(width,height),(43,46,52,255))
        background.alpha_composite(image.convert('RGBA'))
        rgb=np.asarray(background.convert('RGB'))
        scale=min(1.0,760/max(1,width),520/max(1,height))
        view_size=(max(1,round(width*scale)),max(1,round(height*scale)))
        sx=view_size[0]/width;sy=view_size[1]/height
        base=np.asarray(Image.fromarray(rgb).resize(view_size,Image.Resampling.LANCZOS)).copy()
        view_selection=cv2.resize(selected.astype(np.uint8),view_size,interpolation=cv2.INTER_NEAREST)>0
        source_view=cv2.resize(source,view_size,interpolation=cv2.INTER_NEAREST)
        valid_view=cv2.resize(valid.astype(np.uint8),view_size,interpolation=cv2.INTER_NEAREST)>0
        def preview_image():
            shown=base.copy()
            small_source=(source_view>0)&valid_view
            shown[small_source]=np.rint(shown[small_source]*0.62+np.array((50,220,115))*0.38).astype(np.uint8)
            shown[view_selection]=np.rint(shown[view_selection]*0.55+np.array((255,135,45))*0.45).astype(np.uint8)
            return ImageTk.PhotoImage(Image.fromarray(shown),master=dialog)
        dialog=tk.Toplevel(self.root);dialog.title('Area sorgente del riempimento');dialog.transient(self.root)
        dialog.resizable(True,True);dialog.grab_set()
        outer=ttk.Frame(dialog,padding=8);outer.pack(fill='both',expand=True)
        ttk.Label(outer,text='Verde = pixel utilizzabili come sorgente · arancione = selezione da ricostruire',wraplength=760).pack(anchor='w')
        canvas=tk.Canvas(outer,width=view_size[0],height=view_size[1],background='#242831',highlightthickness=0)
        canvas.pack(fill='both',expand=True,pady=6)
        photo=preview_image();item=canvas.create_image(0,0,anchor='nw',image=photo)
        brush=tk.IntVar(value=max(8,min(120,int(round(36/max(scale,0.01))))))
        control=ttk.Frame(outer);control.pack(fill='x')
        ttk.Label(control,text='Diametro pennello sorgenti (px)').pack(side='left')
        ttk.Spinbox(control,from_=1,to=1000,width=7,textvariable=brush).pack(side='left',padx=6)
        hint=ttk.Label(outer,text='Sinistro aggiunge sorgenti · destro le esclude · Annulla non modifica l’immagine.',wraplength=760)
        hint.pack(anchor='w',pady=4)
        previous=[None,None];cursor=canvas.create_oval(0,0,0,0,outline='white',width=1)
        def redraw():
            nonlocal photo
            photo=preview_image();canvas.itemconfigure(item,image=photo)
        def paint(event,add):
            x=int(round(event.x/max(sx,0.001)));y=int(round(event.y/max(sy,0.001)))
            if not (0<=x<width and 0<=y<height):return
            try:radius=max(1,int(brush.get())//2)
            except (tk.TclError,ValueError):radius=18
            value=255 if add else 0
            point=(x,y)
            screen_point=(int(round(x*sx)),int(round(y*sy)))
            screen_radius=max(1,int(round(radius*(sx+sy)/2)))
            if previous[0] is None:
                cv2.circle(source,point,radius,value,-1)
                cv2.circle(source_view,screen_point,screen_radius,value,-1)
            else:
                cv2.line(source,previous[0],point,value,thickness=max(1,2*radius),lineType=cv2.LINE_8)
                cv2.line(source_view,previous[1],screen_point,value,thickness=max(1,2*screen_radius),lineType=cv2.LINE_8)
            source[~valid]=0;source_view[~valid_view]=0
            previous[0]=point;previous[1]=screen_point;redraw()
        def move_cursor(event):
            try:radius=max(1,int(brush.get())//2)
            except (tk.TclError,ValueError):radius=18
            rx=radius*sx;ry=radius*sy
            canvas.coords(cursor,event.x-rx,event.y-ry,event.x+rx,event.y+ry)
            canvas.tag_raise(cursor)
        def release(_event=None):previous[0]=None;previous[1]=None
        canvas.bind('<ButtonPress-1>',lambda event:paint(event,True));canvas.bind('<B1-Motion>',lambda event:paint(event,True))
        canvas.bind('<ButtonRelease-1>',release)
        canvas.bind('<ButtonPress-3>',lambda event:paint(event,False));canvas.bind('<B3-Motion>',lambda event:paint(event,False))
        canvas.bind('<ButtonRelease-3>',release);canvas.bind('<Motion>',move_cursor)
        buttons=ttk.Frame(outer);buttons.pack(fill='x',pady=(6,0))
        def reset_area():
            source[:]=initial;source_view[:]=cv2.resize(source,view_size,interpolation=cv2.INTER_NEAREST);redraw()
        def clear_area():
            source[:]=0;source_view[:]=0;redraw()
        self.button(buttons,'Ripristina Auto',reset_area).pack(side='left')
        self.button(buttons,'Svuota',clear_area).pack(side='left',padx=5)
        self.button(buttons,'Annulla',dialog.destroy).pack(side='right')
        def confirm():
            if self.doc is None or self.doc.layer.identity!=identity:
                dialog.destroy();self.status.set('Il livello attivo è cambiato: area sorgente annullata.');return
            if not np.any(source):
                hint.configure(text='Aggiungi almeno una zona sorgente opaca fuori dalla selezione.',foreground='#ff7777');return
            selected_source=Image.fromarray(source.copy(),'L');dialog.destroy()
            self.content_fill(selected_source,sample_image=image if self.content_sample_all.get() else None,target_image=target_image)
        self.button(buttons,'Usa area e riempi',confirm).pack(side='right',padx=5)

    def resize_selection(self,expand):
        if self.doc is None or self.busy or not self.finish_selection(): return
        def change():
            pixels=abs(float(self.selection_margin.get().replace(',','.')))
            self.auto_selection=False
            self.doc.resize_selection(pixels if expand else -pixels,self.selection_flatten.get())
        self.action(change,'Dimensioni della selezione aggiornate. I pixel del livello sono invariati.')

    def feather_selected(self):
        if self.doc is None or self.busy: return
        self.auto_selection=False
        self.action(lambda:self.doc.feather_selection(self.selection_feather.get(),intensity=self.selection_feather_intensity.get(),
                    sharpness=self.selection_feather_sharpness.get()),'Sfumatura e nettezza applicate alla selezione.')

    def color_range_dialog(self):
        if self.doc is None or self.busy or not self.finish_selection(): return
        dialog=tk.Toplevel(self.root);dialog.title('Intervallo colori');dialog.transient(self.root);dialog.grab_set()
        frame=ttk.Frame(dialog,padding=12);frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='Clicca sulla foto per campionare. Shift aggiunge colori, Ctrl li esclude.').pack(anchor='w')
        samples=[];excluded=[];fuzz=tk.IntVar(value=40);inverse=tk.BooleanVar(value=False)
        merged=tk.BooleanVar(value=True);picker=tk.StringVar(value='Sostituisci campione')
        operation=tk.StringVar(value='Sostituisci selezione')
        canvases=ttk.Frame(frame);canvases.pack(pady=8)
        photo_box=ttk.Frame(canvases);photo_box.pack(side='left',padx=3)
        mask_box=ttk.Frame(canvases);mask_box.pack(side='left',padx=3)
        ttk.Label(photo_box,text='FOTO — clicca per scegliere il colore').pack()
        ttk.Label(mask_box,text='MASCHERA — bianco = selezionato').pack()
        photo_canvas=tk.Canvas(photo_box,width=360,height=280,bg='#202020',highlightthickness=0)
        mask_canvas=tk.Canvas(mask_box,width=360,height=280,bg='#202020',highlightthickness=0)
        photo_canvas.pack();mask_canvas.pack()
        state={};description=tk.StringVar(value='Nessun colore campionato')
        ttk.Label(frame,textvariable=description).pack(anchor='w')
        color_row=ttk.Frame(frame);color_row.pack(fill='x',pady=6)
        sample_swatch=tk.Label(color_row,text='Nessun campione',width=24,relief='sunken');sample_swatch.pack(side='left',padx=4)
        ttk.Label(frame,text='Tolleranza / sfumatura (0 = colore esatto)').pack(anchor='w')
        def refresh(*args):
            key=(id(self.doc),self.doc.revision,merged.get(),self.doc.layer.identity)
            if state.get('source_key')!=key:
                image=self.doc.composite() if merged.get() else self.doc.render_layer()
                scale=min(360/image.width,280/image.height)
                size=(max(1,round(image.width*scale)),max(1,round(image.height*scale)))
                small=image.resize(size,Image.Resampling.NEAREST)
                rgb=Image.alpha_composite(checkerboard(size),small)
                state.update(source_key=key,image=image,small=small,size=size,ox=(360-size[0])/2,oy=(280-size[1])/2,photo=ImageTk.PhotoImage(rgb))
            mask=color_range_mask(state['small'],samples,fuzz.get(),excluded,inverse.get())
            state['mask']=ImageTk.PhotoImage(mask)
            for canvas,key in [(photo_canvas,'photo'),(mask_canvas,'mask')]:
                canvas.delete('all');canvas.create_image(state['ox'],state['oy'],anchor='nw',image=state[key])
            description.set(f'{len(samples)} colori inclusi, {len(excluded)} esclusi. Maschera: bianco selezionato, grigio parziale.')
        tk.Scale(frame,variable=fuzz,from_=0,to=255,orient='horizontal',length=700,command=refresh).pack(fill='x')
        row=ttk.Frame(frame);row.pack(fill='x')
        for name in ['Sostituisci campione','Aggiungi campione','Escludi campione']:
            ttk.Radiobutton(row,text=name,variable=picker,value=name).pack(side='left',padx=4)
        def register_color(color,event_state=0):
            mode='Escludi campione' if event_state&4 else 'Aggiungi campione' if event_state&1 else picker.get()
            if mode=='Sostituisci campione': samples.clear();excluded.clear()
            target=excluded if mode=='Escludi campione' else samples
            color=tuple(int(v) for v in color[:3])
            if color not in target: target.append(color)
            hex_color='#%02x%02x%02x'%color
            sample_swatch.configure(text=f'{hex_color}  RGB {color}',bg=hex_color,fg='white' if sum(color)<380 else 'black')
            refresh()
        def choose_sample():
            chosen=colorchooser.askcolor(parent=dialog,title='Scegli il colore da selezionare')[0]
            if chosen is not None: register_color(chosen)
        ttk.Button(color_row,text='Scegli colore…',command=choose_sample).pack(side='left',padx=4)
        def pick(event):
            x,y=event.x-state['ox'],event.y-state['oy']
            w,h=state['size']
            if not (0<=x<w and 0<=y<h): return
            image=state['image'];point=(min(image.width-1,int(x*image.width/w)),min(image.height-1,int(y*image.height/h)))
            color=image.getpixel(point)
            if color[3]==0:
                description.set('Questo punto è completamente trasparente: scegli un pixel visibile.');return
            register_color(color,event.state)
        photo_canvas.bind('<Button-1>',pick)
        mask_canvas.bind('<Button-1>',pick)
        photo_canvas.configure(cursor='crosshair');mask_canvas.configure(cursor='crosshair')
        ttk.Checkbutton(frame,text='Campiona tutti i livelli visibili',variable=merged,command=refresh).pack(anchor='w')
        ttk.Checkbutton(frame,text='Inverti (esclude sempre i pixel completamente trasparenti)',variable=inverse,command=refresh).pack(anchor='w')
        ttk.Combobox(frame,textvariable=operation,state='readonly',values=['Sostituisci selezione','Aggiungi alla selezione','Sottrai dalla selezione'],width=32).pack(anchor='w',pady=6)
        def apply():
            if not samples:
                description.set('Campiona almeno un colore sulla foto prima di applicare.');return
            self.keep_ai_preview_before_action()
            image=self.doc.composite() if merged.get() else self.doc.render_layer()
            mask=color_range_mask(image,samples,fuzz.get(),excluded,inverse.get())
            mode={'Sostituisci selezione':'replace','Aggiungi alla selezione':'add','Sottrai dalla selezione':'subtract'}[operation.get()]
            if mode=='subtract' and self.doc.selection is None:
                description.set('Crea prima una selezione da cui sottrarre.');return
            self.doc.checkpoint_selection();self.doc.selection=combine_selection(self.doc.selection,mask,mode)
            self.doc.changed(composition=False);self.auto_selection=False;self.lasso_points=[]
            dialog.destroy();self.view.set('Selezione');self.preview_selection.set(False);self.render()
            self.status.set('Intervallo colori selezionato. Non sono stati modificati pixel; Ctrl+Z annulla la selezione.')
        row=ttk.Frame(frame);row.pack(fill='x',pady=6)
        ttk.Button(row,text='Applica selezione',command=apply).pack(side='left')
        ttk.Button(row,text='Annulla',command=dialog.destroy).pack(side='right')
        refresh()

    def select_color_intensity(self,point,event_state=0):
        if self.doc is None or self.busy:return
        self.keep_ai_preview_before_action()
        x,y=int(point[0]),int(point[1])
        if not (0<=x<self.doc.size[0] and 0<=y<self.doc.size[1]):return
        sample,mask=color_intensity_layer_selection(self.doc.layer,self.doc.size,(x,y))
        if sample is None or sample[3]==0:
            self.status.set('Il punto è trasparente nel livello attivo: campiona un pixel visibile.')
            return
        mode=self.wand_modifier(event_state)
        if mode=='subtract' and self.doc.selection is None:
            self.status.set('Crea prima una selezione da cui sottrarre.')
            return
        try:
            self.doc.checkpoint_selection()
            self.doc.selection=combine_selection(self.doc.selection,mask,mode)
            self.doc.changed(composition=False)
            self.preview_ai.set(False);self.auto_selection=False;self.lasso_points=[]
            self.view.set('Selezione');self.preview_selection.set(False);self.render()
            self.status.set(f'Selezione per intensità dal campione RGB {sample[:3]}. Il colore campionato vale 100%; gli altri pixel sono selezionati in proporzione. Ctrl+Z annulla.')
        except (ValueError,tk.TclError) as error:
            self.status.set(str(error))

    def hide_brush_cursor(self,event=None):
        self.cursor_position=None;self.canvas.delete('brush_cursor');self.canvas.delete('eyedropper_cursor');self.canvas.delete('eyedropper_hotspot');self.eyedropper_cursor_item=None
        self.canvas.delete('lasso_preview');self.canvas.configure(cursor='')
        self.canvas.delete('transform_cursor')
        if self.free_transform_state is not None:
            self.free_transform_state['hover']=None;self.draw_free_transform()

    def reset_held_selection_keys(self,event=None):
        if hasattr(self,'brush_line'):self.cancel_brush_line()
        self.lasso_key_ctrl=False;self.lasso_key_shift=False;self.lasso_key_alt=False;self.lasso_plus_key=None
        self.lasso_key_space=False;self.lasso_angle_drag=None
        self.lasso_combo_down=False;self.cursor_modifier_state=0;self.lasso_magnet_target=None
        self.eyedropper_alt_down=False
        self.draw_lasso_preview();self.draw_brush_cursor()

    def update_lasso_mode(self):
        if self.lasso_points and not self.busy:
            mode=self.lasso_mode_control.get()
            if mode in ('replace','add','subtract') and mode!=self.lasso_mode:
                self.lasso_checkpoint();self.lasso_mode=mode;self.draw_lasso_trace()

    def lasso_modifier(self,state):
        ctrl=bool(state&4 or self.lasso_key_ctrl)
        alt=bool(state&ALT_MASK or self.lasso_key_alt or self.lasso_plus_key is not None)
        if ctrl:return 'subtract'
        if alt:return 'add'
        return 'replace'

    def wand_modifier(self,state):
        mode='subtract' if state&4 or self.lasso_key_ctrl else 'add' if self.lasso_plus_key is not None or self.lasso_key_alt or state&ALT_MASK else {'Aggiungi +':'add','Sottrai −':'subtract'}.get(self.wand_mode.get(),'replace')
        if self.lasso_shift_toggled:mode={'add':'subtract','subtract':'add'}.get(mode,mode)
        return mode

    def lasso_key_press(self,event):
        if isinstance(self.root.focus_get(),(tk.Entry,tk.Text,ttk.Entry,ttk.Spinbox,ttk.Combobox)) or self.root.grab_current() is not None:return
        if self.tool.get()=='Pennello':return self.brush_line_key(event,True)
        was_shift=self.lasso_key_shift
        if event.keysym=='space' and is_lasso_tool(self.tool.get()):
            if not self.lasso_key_space and self.lasso_points and self.lasso_press_start is not None:
                self.lasso_angle_drag=dict(anchor=self.lasso_points[-1],index=None,document=(id(self.doc),self.doc.revision))
            self.lasso_key_space=True
        state=getattr(event,'state',0)
        if event.keysym in ('Shift_L','Shift_R') and state&4:self.lasso_key_ctrl=True
        if event.keysym in ('Control_L','Control_R') and state&1:self.lasso_key_shift=True
        if event.keysym in ('plus','KP_Add') or event.char=='+':self.lasso_plus_key=event.keycode
        if event.keysym in ('Control_L','Control_R'):self.lasso_key_ctrl=True
        if event.keysym in ('Shift_L','Shift_R'):self.lasso_key_shift=True
        if event.keysym in ('Alt_L','Alt_R'):self.lasso_key_alt=True
        if is_lasso_tool(self.tool.get()):
            combo=self.lasso_key_ctrl and self.lasso_key_shift
            if combo and not self.lasso_combo_down and self.lasso_points and self.lasso_mode in ('add','subtract'):
                self.lasso_checkpoint()
                self.lasso_mode={'add':'subtract','subtract':'add'}[self.lasso_mode]
                self.draw_lasso_trace()
                self.status.set('Laccio: '+('aggiungi' if self.lasso_mode=='add' else 'sottrai')+'. Ctrl+Shift inverte nuovamente.')
            self.lasso_combo_down=combo
        elif is_wand_tool(self.tool.get()) and self.lasso_key_shift and not was_shift:
            self.lasso_shift_toggled=not self.lasso_shift_toggled
        if (is_lasso_tool(self.tool.get()) or is_wand_tool(self.tool.get())):self.draw_lasso_preview();self.draw_brush_cursor()

    def lasso_key_release(self,event):
        if self.tool.get()=='Pennello':return self.brush_line_key(event,False)
        if event.keysym=='space':self.lasso_key_space=False;self.lasso_angle_drag=None
        if event.keysym in ('Shift_L','Shift_R'): self.lasso_key_shift=False;self.cursor_modifier_state&=~1
        if event.keycode==self.lasso_plus_key: self.lasso_plus_key=None
        if event.keysym in ('Control_L','Control_R'): self.lasso_key_ctrl=False;self.cursor_modifier_state&=~4
        if event.keysym in ('Alt_L','Alt_R'): self.lasso_key_alt=False;self.cursor_modifier_state&=~ALT_MASK
        self.lasso_combo_down=self.lasso_key_ctrl and self.lasso_key_shift
        if not self.lasso_key_shift:self.lasso_magnet_target=None
        if (is_lasso_tool(self.tool.get()) or is_wand_tool(self.tool.get())):
            self.draw_lasso_preview();self.draw_brush_cursor()

    def update_lasso_magnet_mode(self):
        if is_lasso_tool(self.tool.get()):
            state='attiva: con Shift, aggiungi punti solo sui bordi; senza Shift, laccio normale.' if self.lasso_magnet_only_append.get() else 'disattiva: con Shift, calamita con punti liberi se non aggancia.'
            self.status.set('Modalità punti agganciati '+state)
            self.draw_lasso_preview();self.draw_brush_cursor()

    def lasso_magnet_toggle_shortcut(self,event=None):
        if not is_lasso_tool(self.tool.get()):
            return self.shortcut(self.select_all)
        try:
            if self.root.grab_current() is not None:return
            focus=self.root.focus_get()
        except tk.TclError:
            focus=None
        if isinstance(focus,(tk.Entry,tk.Text,ttk.Entry,ttk.Spinbox,ttk.Combobox)):
            return
        self.lasso_magnet_only_append.set(not self.lasso_magnet_only_append.get())
        self.update_lasso_magnet_mode()
        return 'break'

    def lasso_is_magnetic(self,state=0):
        if not is_lasso_tool(self.tool.get()):return False
        if self.lasso_angle_active():return False
        return self.lasso_key_shift or bool(state&1)

    def lasso_trace_points(self,point,state=0,follow=False,return_hit=False):
        if self.lasso_angle_active():point=self.angle_lasso_point(point)
        if not self.lasso_is_magnetic(state):
            self.lasso_magnet_target=None
            return ([point],False) if return_hit else [point]
        try:radius=max(2,min(40,int(self.lasso_magnet_radius.get())))
        except (ValueError,tk.TclError):radius=12
        previous=self.lasso_points[-1] if follow and self.lasso_points else None
        layer=self.doc.layer
        try:
            color=float(self.lasso_magnet_color.get());opacity=float(self.lasso_magnet_opacity.get())*255/100
            if not (0<=color<=255 and 0<=opacity<=255):raise ValueError()
        except (ValueError,tk.TclError):
            self.status.set('Calamita: colore da 0 a 255, opacità da 0 a 100%.');self.lasso_magnet_target=None;return ([],False) if return_hit else [point]
        use_color=self.lasso_magnet_use_color.get();use_opacity=self.lasso_magnet_use_opacity.get()
        search_radius=radius/max(.05,self.scale)
        cache_key=(id(self.doc),self.doc.revision,layer.identity,id(layer.pixels),layer.x,layer.y,
                   tuple(point),tuple(previous) if previous is not None else None,search_radius,
                   color,opacity,use_color,use_opacity)
        cached=getattr(self,'lasso_magnet_trace_cache',None)
        if cached is not None and cached[0]==cache_key:route,hit=cached[1],cached[2]
        else:
            route,hit=magnetic_trace(layer.pixels,(layer.x,layer.y),point,previous,search_radius,
                                     color,opacity,use_color,use_opacity,return_hit=True)
            self.lasso_magnet_trace_cache=(cache_key,route,hit)
        self.lasso_magnet_target=route[-1] if route else None
        if return_hit:return route,hit
        return route if route else [point]

    def refresh_lasso_magnet_preview(self):
        if self.doc is not None and self.cursor_position is not None and hasattr(self,'scale'):
            x,y=self.cursor_position;point=((self.canvas.canvasx(x)-self.ox)/self.scale,(self.canvas.canvasy(y)-self.oy)/self.scale)
            self.lasso_trace_points(point,self.cursor_modifier_state)
        self.draw_lasso_preview();self.draw_brush_cursor()

    def append_lasso_points(self,point,state=0):
        magnetic=self.lasso_is_magnetic(state)
        route,hit=self.lasso_trace_points(point,state,follow=False,return_hit=True)
        if self.lasso_magnet_only_append.get() and magnetic and not hit:return False
        if not route:route=[point]
        additions=[p for p in route if not self.lasso_points or p!=self.lasso_points[-1]]
        if not additions:return False
        for point in additions:self.lasso_checkpoint(append=True);self.append_lasso_point(point)
        self.lasso_last_time=time.monotonic();return True

    def brush_cursor(self,event):
        if getattr(self,"brush_line",None):self.preview_brush_line(event)
        self.cursor_position=(event.x,event.y);self.cursor_modifier_state=event.state
        # Windows does not always include Alt in the Motion state; keep the
        # key binding's state until KeyRelease instead of dropping the icon.
        if event.state&ALT_MASK:self.eyedropper_alt_down=True
        if self.eyedropper_is_active():self.draw_eyedropper_cursor();return
        if self.free_transform_state is not None:
            self.cursor_position=(event.x,event.y);self.free_transform_hover(event);return
        if self.doc is not None and self.doc.selection is not None:
            point=self.point(event)
            if point is not None:
                value=self.doc.selection.getpixel((int(point[0]),int(point[1])))
                self.selection_percent_label.set(f'Selezione sotto cursore: {value*100/255:.1f}%')
            else: self.selection_percent_label.set('Selezione sotto cursore: —')
        self.cursor_position=(event.x,event.y);self.cursor_modifier_state=event.state
        self.lasso_magnet_target=None
        if self.tool.get()=='Ritaglia':
            edges=self.crop_hit_edges(self.point(event,bounded=False)) if self.doc is not None else []
            cursor='sizing' if len(edges)==2 else 'sb_h_double_arrow' if edges and edges[0]%2==0 else 'sb_v_double_arrow' if edges else 'crosshair'
            self.canvas.configure(cursor=cursor)
        self.draw_lasso_preview();self.draw_brush_cursor()

    def draw_brush_cursor(self):
        if not hasattr(self,'canvas'): return
        import brush_library
        previous=getattr(self,'_stamp_cursor',None)
        self._stamp_cursor=None
        stamp_key=None
        if (self.doc is not None and self.cursor_position is not None and hasattr(self,'scale')
                and self.tool.get() in ('Pennello','Gomma') and not self.eyedropper_is_active()
                and brush_library.sampled(self.brush_tip.get())):
            opts=getattr(self,'dynamic_vars',{})
            shape=tuple(opts[k].get() if k in opts else None for k in
                        ('angle','roundness','flip_x','flip_y','follow'))
            stamp_key=(self.brush_tip.get(),self.brush.get(),self.scale,shape,
                       self.brush_cursor_angle if shape[-1] else 0)
            if previous and previous[0]==stamp_key and self.canvas.type(previous[3]):
                x=self.canvas.canvasx(self.cursor_position[0])
                y=self.canvas.canvasy(self.cursor_position[1])
                self.canvas.move('brush_cursor',x-previous[1],y-previous[2])
                self.canvas.tag_raise('brush_cursor')
                self._stamp_cursor=(stamp_key,x,y,previous[3])
                return
        self.canvas.delete('brush_cursor')
        self.canvas.delete('brush_overlay')
        self.clone_overlay_photo=None
        if self.eyedropper_is_active():self.draw_eyedropper_cursor();return
        self.canvas.delete('eyedropper_cursor');self.canvas.delete('eyedropper_hotspot');self.eyedropper_cursor_item=None
        if (is_lasso_tool(self.tool.get()) or is_wand_tool(self.tool.get())) and self.cursor_position is not None:
            x,y=self.cursor_position;x=self.canvas.canvasx(x);y=self.canvas.canvasy(y);self.canvas.configure(cursor='none')
            color='white'
            if hasattr(self,'cursor_pixels'):
                px=int(x-self.cursor_image_origin[0]);py=int(y-self.cursor_image_origin[1])
                if 0<=px<self.cursor_pixels.width and 0<=py<self.cursor_pixels.height:
                    rgb=self.cursor_pixels.getpixel((px,py));color='black' if sum(rgb[:3])>384 else 'white'
            opposite='white' if color=='black' else 'black'
            self.canvas.create_oval(x-3,y-3,x+3,y+3,outline=opposite,width=3,tags='brush_cursor')
            self.canvas.create_oval(x-3,y-3,x+3,y+3,outline=color,width=1,tags='brush_cursor')
            for coords in [(x-8,y,x-4,y),(x+4,y,x+8,y),(x,y-8,x,y-4),(x,y+4,x,y+8)]:
                self.canvas.create_line(*coords,fill=opposite,width=3,tags='brush_cursor');self.canvas.create_line(*coords,fill=color,width=1,tags='brush_cursor')
            mode=self.wand_modifier(self.cursor_modifier_state) if is_wand_tool(self.tool.get()) else (self.lasso_mode if self.lasso_points else self.lasso_modifier(self.cursor_modifier_state))
            edit=None;edit_action=None
            if is_lasso_tool(self.tool.get()) and self.doc is not None:
                edit_action=self.lasso_edit_modifier(self.cursor_modifier_state)
                if edit_action is not None:edit=self.lasso_edit_hit(((x-self.ox)/self.scale,(y-self.oy)/self.scale))
            if mode!='replace' or edit is not None:
                symbol=('−' if edit_action=='remove' else '↔' if edit[0]=='point' else '+') if edit is not None else ('−' if mode=='subtract' else '+')
                for dx,dy in [(-1,0),(1,0),(0,-1),(0,1)]: self.canvas.create_text(x+14+dx,y+9+dy,text=symbol,fill=opposite,font=('Segoe UI',14,'bold'),tags='brush_cursor')
                self.canvas.create_text(x+14,y+9,text=symbol,fill=color,font=('Segoe UI',14,'bold'),tags='brush_cursor')
            if self.lasso_is_magnetic(self.cursor_modifier_state):
                magnet_color='#ffd24a' if self.lasso_magnet_only_append.get() else color
                self.canvas.create_text(x+17,y-12,text='M',fill=magnet_color,font=('Segoe UI',8,'bold'),tags=('brush_cursor','magnet_label'))
                if self.lasso_magnet_target is not None:
                    mx=self.ox+self.lasso_magnet_target[0]*self.scale;my=self.oy+self.lasso_magnet_target[1]*self.scale
                    self.canvas.create_oval(mx-3,my-3,mx+3,my+3,outline='black',fill='#ffd24a',tags='brush_cursor')
            return
        if self.tool.get()=='Riempi':
            self.canvas.configure(cursor='crosshair');return
        if self.doc is None or self.cursor_position is None or self.tool.get() not in ('Pennello','Gomma','Timbro clone') or not hasattr(self,'scale'): return
        x,y=self.cursor_position
        x,y=self.canvas.canvasx(x),self.canvas.canvasy(y)
        radius=max(.5,self.brush.get()*self.scale/2)
        self.canvas.configure(cursor='none')
        if (self.tool.get()=='Timbro clone' and self.doc is not None and self.clone_source is not None
                and self.clone_source.get('doc') is self.doc
                and getattr(self,'clone_show_overlay',None) is not None and self.clone_show_overlay.get()
                and not (self.clone_stroke is not None and self.clone_overlay_auto_hide.get())):
            target=((x-self.ox)/self.scale,(y-self.oy)/self.scale)
            if 0<=target[0]<self.doc.size[0] and 0<=target[1]<self.doc.size[1]:
                stroke=self.clone_stroke
                if stroke is not None and stroke.get('doc') is self.doc:
                    source_image=stroke['image'];sample=(target[0]+stroke['offset'][0],target[1]+stroke['offset'][1])
                else:
                    source_image=self.clone_sample_image()
                    source_state=self.clone_source
                    base=source_state.get('offset')
                    if base is None:base=(source_state['point'][0]-target[0],source_state['point'][1]-target[1])
                    sample=(target[0]+base[0]+self.clone_offset_x.get(),
                            target[1]+base[1]+self.clone_offset_y.get())
                if source_image is not None:
                    preview=clone_overlay_patch(source_image,sample,max(.5,float(self.brush.get())/2),
                        self.brush_hardness.get(),self.brush_tip.get(),self.clone_overlay_opacity.get(),
                        self.clone_rotation.get(),self.clone_flip_horizontal.get(),self.clone_flip_vertical.get(),
                        self.clone_scale_x.get()/100,self.clone_scale_y.get()/100,self.clone_invert.get())
                    preview_zoom=self.scale
                    max_side=1200
                    if max(preview.size)*preview_zoom>max_side:preview_zoom=max_side/max(preview.size)
                    output_size=(max(1,round(preview.width*preview_zoom)),max(1,round(preview.height*preview_zoom)))
                    if output_size!=preview.size:
                        preview=preview.resize(output_size,Image.Resampling.NEAREST if self.scale>=4 else Image.Resampling.BILINEAR)
                    self.clone_overlay_photo=ImageTk.PhotoImage(preview,master=self.root)
                    self.canvas.create_image(x,y,anchor='center',image=self.clone_overlay_photo,
                                             tags=('render_overlay','brush_overlay'))
        tip=self.brush_tip.get()
        sampled=brush_library.sampled(tip)
        if sampled:
            import numpy as np
            opts=getattr(self,'dynamic_vars',{})
            def value(key,default=0):
                return opts[key].get() if key in opts else default
            angle=math.radians(value('angle'))+(self.brush_cursor_angle if value('follow') else 0)
            c,s=math.cos(angle),math.sin(angle)
            transform=np.array([[c,s],[-s,c]])*2*radius
            transform[0]*=1-2*value('flip_x')
            transform[1]*=(1-2*value('flip_y'))*value('roundness',100)/100
            try:paths=brush_library.cursor_contours(tip,min(512,max(8,round(radius*2))))
            except OSError:paths=()
            for path in paths:
                coords=((path@transform)+(x,y)).ravel().tolist()
                self.canvas.create_line(*coords,fill='black',width=2,tags='brush_cursor')
                self.canvas.create_line(*coords,fill='white',width=1,tags='brush_cursor')
        else:
            shape_kind,outline=brush_tip_outline(tip,x,y,radius,self.brush_cursor_angle)
            create_shape=self.canvas.create_polygon if shape_kind=='polygon' else self.canvas.create_oval
            create_shape(*outline,fill='',outline='black',width=3,tags='brush_cursor')
            create_shape(*outline,fill='',outline='white',width=1,tags='brush_cursor')
        for coords in ((x-3,y,x+3,y),(x,y-3,x,y+3)):
            self.canvas.create_line(*coords,fill='black',width=3,tags='brush_cursor')
            self.canvas.create_line(*coords,fill='white',width=1,tags='brush_cursor')
        if self.tool.get()=='Timbro clone' and self.clone_source is not None:
            sample=self.clone_source['point']
            if self.clone_source['offset'] is not None:
                point=self.point(type('Pointer',(),dict(x=self.cursor_position[0],y=self.cursor_position[1]))())
                if point is not None:sample=(point[0]+self.clone_source['offset'][0]+self.clone_offset_x.get(),
                                             point[1]+self.clone_source['offset'][1]+self.clone_offset_y.get())
            else:sample=(sample[0]+self.clone_offset_x.get(),sample[1]+self.clone_offset_y.get())
            sx,sy=self.ox+sample[0]*self.scale,self.oy+sample[1]*self.scale
            self.canvas.create_line(sx-7,sy,sx+7,sy,fill='#ffd64d',tags='brush_cursor');self.canvas.create_line(sx,sy-7,sx,sy+7,fill='#ffd64d',tags='brush_cursor')
        if not sampled and self.brush_edge.get()=='Graduale':
            inner=radius*min(99,self.brush_hardness.get())/100
            if inner>1:
                inner_kind,inner_outline=brush_tip_outline(self.brush_tip.get(),x,y,inner,self.brush_cursor_angle)
                inner_shape=self.canvas.create_polygon if inner_kind=='polygon' else self.canvas.create_oval
                inner_shape(*inner_outline,fill='',outline='white',dash=(2,3),tags='brush_cursor')
        self.canvas.tag_raise('brush_cursor')
        if stamp_key is not None:
            self._stamp_cursor=(stamp_key,x,y,self.canvas.find_withtag('brush_cursor')[0])

    def eyedropper_is_active(self):
        return (getattr(self,'color_picker',None) is not None or self.tool.get()=='Contagocce' or
                (self.eyedropper_alt_down and self.tool.get() in ('Pennello','Riempi')))

    def draw_eyedropper_cursor(self):
        if self.cursor_position is None:return
        x,y=self.cursor_position;x=self.canvas.canvasx(x);y=self.canvas.canvasy(y)
        self.canvas.configure(cursor='none')
        if self.eyedropper_cursor_item is None or not self.canvas.type(self.eyedropper_cursor_item):
            self.eyedropper_cursor_item=self.canvas.create_image(x-6,y-30,anchor='nw',image=self.eyedropper_cursor_icon,
                                                                 tags='eyedropper_cursor')
        else:self.canvas.coords(self.eyedropper_cursor_item,x-6,y-30)
        self.canvas.delete('eyedropper_hotspot')
        self.canvas.create_oval(x-5,y-5,x+5,y+5,outline='black',width=3,tags='eyedropper_hotspot')
        self.canvas.create_oval(x-4,y-4,x+4,y+4,outline='white',width=1,tags='eyedropper_hotspot')
        self.canvas.create_oval(x-1,y-1,x+1,y+1,fill='#ffdc4a',outline='black',width=1,tags='eyedropper_hotspot')
        self.canvas.tag_raise(self.eyedropper_cursor_item)
        self.canvas.tag_raise('eyedropper_hotspot')

    def eyedropper_modifier_press(self,event):
        if self.tool.get() in ('Pennello','Riempi'):
            self.eyedropper_alt_down=True;self.draw_brush_cursor()

    def eyedropper_modifier_release(self,event):
        if self.eyedropper_alt_down:
            self.eyedropper_alt_down=False;self.draw_brush_cursor()

    def toggle_color_palette(self):
        expanded=not self.color_palette_expanded.get()
        self.color_palette_expanded.set(expanded)
        if expanded:
            if getattr(self,'toolbox_horizontal',False):
                self.rail_palette_frame.pack(side='left',anchor='center',padx=3,pady=1)
            else:self.rail_palette_frame.pack(anchor='center',pady=(0,2),before=self.color_palette_help)
        else:
            self.rail_palette_frame.pack_forget()
        self.palette_toggle_button.configure(text='Palette colori  ▾' if expanded else 'Palette colori  ▸')

    def draw_color_swatches(self):
        canvas=getattr(self,'color_pair_canvas',None)
        if canvas is None:return
        canvas.delete('all')
        def label_color(color):
            rgb=tuple(int(color[index:index+2],16) for index in (1,3,5))
            return 'black' if sum(component*weight for component,weight in zip(rgb,(299,587,114)))>128000 else 'white'
        active=self.active_color_target.get()
        bg_outline='#32b7ff' if active=='background' else '#eeeeee'
        fg_outline='#32b7ff' if active=='foreground' else '#eeeeee'
        canvas.create_polygon(rounded_rectangle_points(31,19,76,56,7),smooth=True,splinesteps=12,
            fill=self.background.get(),outline='#111111',width=4,tags='background_swatch')
        canvas.create_polygon(rounded_rectangle_points(31,19,76,56,7),smooth=True,splinesteps=12,
            fill=self.background.get(),outline=bg_outline,width=2,tags='background_swatch')
        canvas.create_text(53,37,text='SF',fill=label_color(self.background.get()),font=('Segoe UI',8,'bold'),tags='background_swatch')
        canvas.create_polygon(rounded_rectangle_points(5,3,51,41,7),smooth=True,splinesteps=12,
            fill=self.foreground.get(),outline='#111111',width=4,tags='foreground_swatch')
        canvas.create_polygon(rounded_rectangle_points(5,3,51,41,7),smooth=True,splinesteps=12,
            fill=self.foreground.get(),outline=fg_outline,width=2,tags='foreground_swatch')
        canvas.create_text(28,21,text='PP',fill=label_color(self.foreground.get()),font=('Segoe UI',8,'bold'),tags='foreground_swatch')
        # A Photoshop-like swap affordance in the top-right corner of the pair.
        canvas.create_polygon(rounded_rectangle_points(64,0,87,18,4),smooth=True,splinesteps=8,
            fill='#333333',outline='',tags='swap_colors')
        canvas.create_text(75,9,text='⇄',fill='#f2f2f2',font=('Segoe UI',11,'bold'),tags='swap_colors')
        canvas.create_polygon(rounded_rectangle_points(5,48,16,59,2),smooth=True,splinesteps=8,
            fill='#000000',outline='#eeeeee',width=1,tags='default_colors')
        canvas.create_polygon(rounded_rectangle_points(10,53,21,60,2),smooth=True,splinesteps=8,
            fill='#ffffff',outline='#111111',width=1,tags='default_colors')
        canvas.tag_raise('foreground_swatch')
        if hasattr(self,'color_target_label'):
            self.color_target_label.configure(text='Primo piano' if active=='foreground' else 'Sfondo')
        color=self.foreground.get() if active=='foreground' else self.background.get()
        rgb=tuple(int(color[index:index+2],16) for index in (1,3,5))
        text_color='black' if sum(component*weight for component,weight in zip(rgb,(299,587,114)))>128000 else 'white'
        if getattr(self,'swatch',None) is not None:self.swatch.configure(bg=color,fg=text_color)
        for key,button in getattr(self,'color_picker_swatch_buttons',{}).items():
            try:
                value=self.foreground.get() if key=='foreground' else self.background.get()
                rgb=tuple(int(value[index:index+2],16) for index in (1,3,5))
                contrast='black' if sum(component*weight for component,weight in zip(rgb,(299,587,114)))>128000 else 'white'
                button.configure(bg=value,fg=contrast,activebackground=value)
            except (tk.TclError,ValueError):pass

    def color_target_at(self,event):
        x,y=event.x,event.y
        if (64<=x<=88 and 0<=y<=18) or (x<=22 and y>=47):return None
        # Foreground is drawn on top of background in their shared area.
        if 5<=x<=51 and 3<=y<=41:return 'foreground'
        if 31<=x<=76 and 19<=y<=56:return 'background'
        return self.active_color_target.get()

    def select_color_target_at(self,event):
        if 64<=event.x<=88 and event.y<=18:
            now=time.monotonic()
            previous=self.color_control_last_action
            if previous is None or previous[0]!='swap' or now-previous[1]>.35:
                self.swap_colors()
            self.color_control_last_action=('swap',now);return
        if event.x<=22 and event.y>=47:
            self.default_colors();return
        target=self.color_target_at(event)
        self.active_color_target.set(target);self.draw_color_swatches()

    def open_color_target_at(self,event):
        target=self.color_target_at(event)
        if target is not None:self.open_color_picker(target)

    def set_color(self,color,target=None):
        target=target or self.active_color_target.get()
        variable=self.foreground if target=='foreground' else self.background
        variable.set(color.lower())
        self.draw_color_swatches()
        self.sync_color_picker_fields(target)

    def sync_color_picker_fields(self,target=None):
        if getattr(self,'color_picker',None) is None or not self.color_picker.winfo_exists():return
        if target is not None and getattr(self,'color_picker_target',None)!=target:return
        variable=self.foreground if self.color_picker_target=='foreground' else self.background
        color=variable.get()
        for field,value in zip(getattr(self,'color_variables',()),tuple(int(color[i:i+2],16) for i in (1,3,5))):field.set(value)
        color_value=getattr(self,'color_picker_value',None)
        if color_value is not None:color_value.set(color)

    def swap_colors(self):
        foreground,background=self.foreground.get(),self.background.get()
        self.foreground.set(background);self.background.set(foreground)
        self.active_color_target.set('foreground');self.draw_color_swatches();self.sync_color_picker_fields()

    def default_colors(self):
        self.foreground.set('#000000');self.background.set('#ffffff')
        self.active_color_target.set('foreground');self.draw_color_swatches();self.sync_color_picker_fields()

    def swap_color_shortcut(self,event):
        if event.state&(4|ALT_MASK):return
        if isinstance(self.root.focus_get(),(tk.Entry,tk.Text,ttk.Entry,ttk.Spinbox,ttk.Combobox)):return
        self.swap_colors();return 'break'

    def choose_color(self):
        self.open_color_picker(self.active_color_target.get())

    def update_adjustment_preview(self,dialog,parameters,enabled):
        pending=getattr(dialog,'adjustment_timer',None)
        if pending is not None: dialog.after_cancel(pending);dialog.adjustment_timer=None
        document=self.doc
        self.adjustment_preview=document.adjusted_pixels(**parameters,preview_max=500) if enabled else None
        self.render()
        if enabled and max(document.layer.pixels.size)>500:
            def finish():
                dialog.adjustment_timer=None
                if self.doc is document:
                    self.adjustment_preview=document.adjusted_pixels(**parameters);self.render()
            dialog.adjustment_timer=dialog.after(250,finish)

    def color_balance_dialog(self):
        if self.doc is None or self.busy: return
        dialog=tk.Toplevel(self.root);dialog.title('Bilanciamento colore');dialog.transient(self.root);dialog.grab_set()
        frame=ttk.Frame(dialog,padding=14);frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='Livello: '+self.doc.layer.name+' — selezione rispettata').pack(anchor='w')
        preserve=tk.BooleanVar(value=True);enabled=tk.BooleanVar(value=True)
        values={tone:[tk.DoubleVar(value=0) for _ in range(3)] for tone in ['Ombre','Mezzitoni','Luci']}
        tonal={tone:[tk.DoubleVar(value=0) for _ in range(3)] for tone in values}
        def params(): return dict(tonal_adjustments={tone:[var.get() for var in variables] for tone,variables in tonal.items()},balance={tone:[var.get() for var in variables] for tone,variables in values.items()},preserve_luminosity=preserve.get())
        def update(*args):
            self.update_adjustment_preview(dialog,params(),enabled.get())
        tabs=ttk.Notebook(frame);tabs.pack(fill='x',pady=8)
        for tone,variables in values.items():
            panel=ttk.Frame(tabs,padding=8);tabs.add(panel,text=tone)
            for label,var in zip(['Ciano ↔ Rosso','Magenta ↔ Verde','Giallo ↔ Blu'],variables):
                ttk.Label(panel,text=label).pack(anchor='w')
                tk.Scale(panel,variable=var,from_=-100,to=100,orient='horizontal',length=400,command=update).pack(fill='x')
            ttk.Separator(panel).pack(fill='x',pady=7)
            for label,var in zip(['Luminosità di questo intervallo','Contrasto di questo intervallo','Vividezza di questo intervallo'],tonal[tone]):
                ttk.Label(panel,text=label).pack(anchor='w')
                tk.Scale(panel,variable=var,from_=-100,to=100,orient='horizontal',length=400,command=update).pack(fill='x')
        tabs.select(1)
        ttk.Checkbutton(frame,text='Conserva luminosità',variable=preserve,command=update).pack(anchor='w')
        ttk.Checkbutton(frame,text='Anteprima',variable=enabled,command=update).pack(anchor='w')
        def close(): self.adjustment_preview=None;dialog.destroy();self.render()
        def apply():
            parameters=params();self.adjustment_preview=None;dialog.destroy();self.preview_ai.set(False)
            self.action(lambda:self.doc.apply_adjustments(**parameters),'Bilanciamento colore applicato. Ctrl+Z ripristina i colori.')
        def reset():
            for variables in list(values.values())+list(tonal.values()):
                for var in variables: var.set(0)
            preserve.set(True);update()
        row=ttk.Frame(frame);row.pack(fill='x',pady=8)
        ttk.Button(row,text='Applica',command=apply).pack(side='left')
        ttk.Button(row,text='Azzera tutti',command=reset).pack(side='left',padx=5)
        ttk.Button(row,text='Annulla',command=close).pack(side='right')
        dialog.protocol('WM_DELETE_WINDOW',close);update()

    def adjustments_dialog(self):
        if self.doc is None or self.busy: return
        dialog=tk.Toplevel(self.root);dialog.title('Regolazioni del livello');dialog.transient(self.root);dialog.grab_set()
        frame=ttk.Frame(dialog,padding=14);frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='Livello: '+self.doc.layer.name+' — solo la selezione, se presente').pack(anchor='w')
        variables={key:tk.DoubleVar(value=0) for key in ['brightness','contrast','vibrance','red','green','blue']}
        labels=['Luminosità','Contrasto','Vividezza','Ciano ↔ Rosso','Magenta ↔ Verde','Giallo ↔ Blu']
        enabled=tk.BooleanVar(value=True)
        def update(*args):
            self.update_adjustment_preview(dialog,{key:var.get() for key,var in variables.items()},enabled.get())
        for (key,var),label in zip(variables.items(),labels):
            ttk.Label(frame,text=label).pack(anchor='w')
            tk.Scale(frame,variable=var,from_=-100,to=100,resolution=1,orient='horizontal',length=400,command=update).pack(fill='x')
        ttk.Checkbutton(frame,text='Anteprima',variable=enabled,command=update).pack(anchor='w')
        def close():
            self.adjustment_preview=None;dialog.destroy();self.render()
        def apply():
            params={key:var.get() for key,var in variables.items()}
            self.adjustment_preview=None;dialog.destroy();self.preview_ai.set(False)
            self.action(lambda:self.doc.apply_adjustments(**params),'Regolazioni applicate al livello. Annulla ripristina i pixel.')
        def reset():
            for var in variables.values(): var.set(0)
            update()
        row=ttk.Frame(frame);row.pack(fill='x',pady=8)
        ttk.Button(row,text='Applica',command=apply).pack(side='left')
        ttk.Button(row,text='Azzera',command=reset).pack(side='left',padx=5)
        ttk.Button(row,text='Annulla',command=close).pack(side='right')
        dialog.protocol('WM_DELETE_WINDOW',close);update()

    def paint_at(self,p,previous=None):
        if self.paint_dirty is None: self.paint_base_revision=self.doc.composition_revision
        slider_hardness=max(0,min(100,self.brush_hardness.get()))
        hardness=100 if self.brush_edge.get()=='Netto' or slider_hardness==100 else slider_hardness
        if getattr(self,'brush_effects',None) and self.tool.get()=='Pennello' and self.paint_stroke_state is not None:
            self.paint_stroke_state.setdefault('style_tiles',{})
        self.doc.paint(p,max(.5,float(self.brush.get())/2),erase=self.tool.get()=='Gomma',previous=previous,
                       opacity=self.brush_opacity.get(),hardness=hardness,color=self.foreground.get(),inplace=self.paint_stroke==(id(self.doc),self.doc.layer.identity),
                       stroke_state=self.paint_stroke_state,tip=self.brush_tip.get(),
                       options={k:v.get() for k,v in getattr(self,'dynamic_vars',{}).items()},
                       palette=self.brush_colors if getattr(self,'brush_multicolor',False) else (),
                       feather=self.brush_feather.get() if hasattr(self,'brush_feather') else 0,
                       weights=getattr(self,'brush_weights',()),tip_gradient=getattr(self,'brush_gradient',None),
                       spacing=self.brush_spacing.get(),flow=self.brush_flow.get())
        if self.paint_stroke_state and self.paint_stroke_state.get('spacing_degraded') and not self.paint_stroke_state.get('spacing_warning'):
            self.paint_stroke_state['spacing_warning']=True
            self.status.set('Pennellata: spaziatura adattata su un tratto lungo per mantenere la fluidità.')
        box=getattr(self.doc,'last_dirty_box',None)
        if box and box[2]>box[0] and box[3]>box[1]:
            old=self.paint_dirty
            self.paint_dirty=box if old is None else (min(old[0],box[0]),min(old[1],box[1]),max(old[2],box[2]),max(old[3],box[3]))
        self.paint_last_revision=self.doc.revision

    def colors_dialog(self):
        if self.doc is None or self.busy or not self.finish_selection(): return
        try: self.doc.selection_area()
        except ValueError as error: self.status.set(str(error));return
        choices=[(i,layer) for i,layer in enumerate(self.doc.layers) if i!=self.doc.active]
        if not choices:
            self.status.set('Servono almeno due livelli. Seleziona prima i pixel da ricolorare.');return
        dialog=tk.Toplevel(self.root);dialog.title('Prendi colori da altro livello')
        dialog.transient(self.root);dialog.grab_set();dialog.resizable(False,False)
        frame=ttk.Frame(dialog,padding=16);frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='Destinazione: '+self.doc.layer.name).pack(anchor='w')
        ttk.Label(frame,text='Livello da cui prendere i colori:').pack(anchor='w',pady=(12,4))
        source=ttk.Combobox(frame,state='readonly',width=42,
                            values=[f'{i+1} — {layer.name}' for i,layer in choices]);source.pack(fill='x');source.current(0)
        radius=tk.IntVar(value=10)
        ttk.Label(frame,text='Distanza massima di ricerca (pixel originali):').pack(anchor='w',pady=(12,4))
        ttk.Spinbox(frame,from_=0,to=1000,textvariable=radius,width=8).pack(anchor='w')
        ttk.Label(frame,text='Copia il colore del pixel non trasparente più vicino. Se esiste alla stessa posizione, usa quello.\nModifica solo i pixel selezionati; mantiene la trasparenza. Il livello sorgente può essere nascosto.',
                  wraplength=380).pack(anchor='w',pady=12)
        def apply():
            try:
                distance=radius.get()
                if distance<0: raise ValueError('Inserisci una distanza almeno pari a zero.')
            except (ValueError,tk.TclError):
                messagebox.showerror('Distanza non valida','Inserisci un numero intero almeno pari a zero.',parent=dialog);return
            index=choices[source.current()][0]
            dialog.destroy();self.auto_selection=False;self.preview_ai.set(False);self.preview_selection.set(False)
            count=self.action(lambda:self.doc.take_colors(index,distance))
            if count is not None:
                self.render();self.status.set(f'Ricolorati {count:,} pixel. Trasparenza invariata; Annulla ripristina i colori.')
        buttons=ttk.Frame(frame);buttons.pack(fill='x')
        ttk.Button(buttons,text='Applica colori',command=apply).pack(side='left')
        ttk.Button(buttons,text='Annulla',command=dialog.destroy).pack(side='right')

    def select_visible(self):
        if self.doc is None or self.busy: return
        self.lasso_points=[];self.auto_selection=False
        self.action(self.doc.visible_selection,'Selezionati tutti i pixel non trasparenti del livello attivo.')

    def finish_selection(self):
        self.keep_ai_preview_before_action()
        if self.lasso_points:
            self.close_lasso()
            if self.lasso_points: return False
        return True

    def select_all(self):
        if self.doc is not None and not self.busy:
            self.keep_ai_preview_before_action()
            self.doc.selection=Image.new('L',self.doc.size,255);self.lasso_points=[];self.auto_selection=False;self.view.set('Selezione');self.render()
    def deselect(self):
        if self.doc is not None and not self.busy:
            self.keep_ai_preview_before_action()
            self.doc.selection=None;self.lasso_points=[];self.auto_selection=False;self.render()
    def select_ai(self):
        if self.doc is None or self.busy: return
        self.keep_ai_preview_before_action()
        if self.ai_mask is None or self.ai_layer!=self.doc.layer.identity:
            self.status.set('Riconosci prima il soggetto di questo livello.');return
        self.lasso_points=[];self.auto_selection=True;self.view.set('Selezione');self.render()
    def invert_selection(self):
        if self.doc is None or self.busy or not self.finish_selection(): return
        if self.doc.selection is None:
            self.select_ai()
            if self.doc.selection is None: return
        self.doc.selection=ImageOps.invert(self.doc.selection);self.auto_selection=False
        self.view.set('Selezione');self.render()

    def run_job(self,fn,message):
        if self.puppet_apply_guard('avviare un’altra operazione'):return False
        if self.busy: return False
        self.keep_ai_preview_before_action()
        self.lasso_preset_combo.configure(state='disabled')
        self.preset_combo.configure(state='disabled')
        self.set_commandbar_total_progress_visible(False)
        self.busy=True;self.status.set(message);self.phase_progress['value']=0
        self.update_operation_progress(message,0);self.set_commandbar_progress_visible(True)
        for button in self.buttons: button.configure(state='disabled')
        self.schedule_poll(16)
        def worker():
            self.engine.progress_callback=lambda percent,label:self.events.put(('ai_progress',(percent,label)))
            try: result=('ok',fn())
            except Exception as error: result=('error',error)
            finally: self.engine.progress_callback=None
            self.events.put(result)
        threading.Thread(target=worker,daemon=True).start()
        return True

    def schedule_poll(self,delay):
        pending=getattr(self,'poll_id',None)
        if pending is not None:
            try:self.root.after_cancel(pending)
            except tk.TclError:pass
        self.poll_id=self.root.after(delay,self.poll)

    def update_operation_progress(self,label,percent=None):
        import re
        text=str(label)
        if percent is None:
            fraction=re.search(r'(?<!\d)(\d+)\s*/\s*(\d+)',text)
            explicit=re.search(r'(?<!\d)(\d{1,3})\s*%',text)
            if fraction and int(fraction.group(2))>0:
                percent=round(int(fraction.group(1))*100/int(fraction.group(2)))
            elif explicit:percent=int(explicit.group(1))
        if percent is not None:
            try:value=max(0,min(100,float(percent)))
            except (TypeError,ValueError):value=None
            if value is not None:
                self.phase_progress['value']=value
                caption=localization.tr(self.commandbar_progress_item_caption)
                self.progress_text.set(f'{caption}: {round(value)}%' if self.commandbar_total_progress_visible else f'{round(value)}%')
                return
        caption=localization.tr(self.commandbar_progress_item_caption)
        self.progress_text.set(f'{caption}: …' if self.commandbar_total_progress_visible else '…')

    def update_dual_operation_progress(self,label,level_percent,total_percent,item_caption='Livello'):
        self.set_commandbar_progress_visible(True)
        self.set_commandbar_total_progress_visible(True)
        self.status.set(str(label))
        self.commandbar_progress_item_caption=item_caption
        item_caption=localization.tr(item_caption)
        if level_percent is None:
            self.progress_text.set(f'{item_caption}: …')
            self.phase_progress.configure(mode='indeterminate')
            self.phase_progress.start(12)
        else:
            try:level=max(0.0,min(100.0,float(level_percent)))
            except (TypeError,ValueError):level=0.0
            self.phase_progress.stop();self.phase_progress.configure(mode='determinate')
            self.progress_text.set(f'{item_caption}: {round(level)}%')
            self.phase_progress['value']=level
        try:total=max(0.0,min(99.0,float(total_percent)))
        except (TypeError,ValueError):total=0.0
        self.total_progress_text.set(f'{localization.tr("Totale")}: {round(total)}%')
        self.commandbar_total_progress['value']=total

    def video_checkpoint(self):
        self.video_history.append((set(self.video_enabled),set(self.video_deleted),dict(self.video_results),
                                   dict(self.video_offsets),tuple(self.video_info['size']),
                                   self.video_info['count'],self.video_processed.get(),
                                   dict(self.selection_maps),self.selection_owner,
                                   self.doc.selection if self.doc is not None else None))
        self.video_history=self.video_history[-12:]

    def refresh_video_list(self,changed_indices=None,force_rebuild=False):
        scroll=self.video_list.yview()[0];horizontal=self.video_list.xview()[0]
        old=[self.video_rows[row] for row in self.video_list.curselection() if row<len(self.video_rows)]
        old_set=set(old)
        if self.video_info is None:
            self.video_list.delete(0,'end');self.video_rows=[];self.video_row_by_index={};self._video_rows_signature=None;self._video_list_enabled=None;return
        count=self.video_info['count'];signature=(self.video_info.get('source'),count,frozenset(self.video_deleted))
        rows_changed=(signature!=getattr(self,'_video_rows_signature',None) or self.video_list.size()!=len(self.video_rows))
        if rows_changed:
            rows=[index for index in range(1,count+1) if index not in self.video_deleted]
            self.video_rows=rows;self.video_row_by_index={index:row for row,index in enumerate(rows)};self._video_rows_signature=signature
        else:rows=self.video_rows
        previous=getattr(self,'_video_list_enabled',None)
        same_rows=not rows_changed and previous is not None
        if same_rows and changed_indices is not None:
            changed=[]
            for index in changed_indices:
                row=self.video_row_by_index.get(index)
                if row is None:continue
                was_enabled=index in previous;is_enabled=index in self.video_enabled
                if was_enabled!=is_enabled:changed.append(row)
                if is_enabled:previous.add(index)
                else:previous.discard(index)
            self._video_list_enabled=previous
        else:
            changed=[row for row,index in enumerate(rows) if (index in previous)!=(index in self.video_enabled)] if same_rows else []
            self._video_list_enabled=set(self.video_enabled)
        rebuild=force_rebuild or not same_rows or len(changed)>64
        if rebuild:
            labels=[f"[{'●' if index in self.video_enabled else '○'}] {localization.tr(f'Frame {index}')}" for index in rows]
            self.video_list_items.set(tuple(labels))
        else:
            for row in changed:
                index=rows[row];self.root.tk.call('lset',self.video_list_items._name,row,f"[{'●' if index in self.video_enabled else '○'}] {localization.tr(f'Frame {index}')}")
        if rebuild:
            self.video_list.selection_clear(0,'end');first=last=None
            for row in sorted(self.video_row_by_index[index] for index in old_set if index in self.video_row_by_index):
                if first is None:first=last=row
                elif row==last+1:last=row
                else:self.video_list.selection_set(first,last);first=last=row
            if first is not None:self.video_list.selection_set(first,last)
        if rows:
            current=self.video_current if self.video_current in self.video_row_by_index else next((i for i in old if i in self.video_row_by_index),rows[0])
            anchor=self.video_selection_anchor if self.video_selection_anchor in self.video_row_by_index else current
            self.video_selection_anchor=anchor
            self.video_list.activate(self.video_row_by_index[current])
            self.video_list.selection_anchor(self.video_row_by_index[anchor])
        else:self.video_selection_anchor=None
        self.video_list.yview_moveto(scroll);self.video_list.xview_moveto(horizontal)

    def set_video_all(self,enabled):
        if self.busy or self.video_info is None: return
        changed_indices=tuple(index for index in self.video_rows if (index in self.video_enabled)!=enabled)
        self.video_checkpoint();self.video_enabled=set(self.video_rows) if enabled else set()
        self.refresh_video_list(changed_indices=changed_indices);self.show_video_layers(changed_indices)

    def activate_processed_frames(self):
        if self.busy or self.video_info is None: return
        changed_indices=self.video_enabled ^ (set(self.video_results)-self.video_deleted)
        self.video_checkpoint();self.video_enabled=set(self.video_results)-self.video_deleted
        self.refresh_video_list(changed_indices=changed_indices);self.show_video_layers(changed_indices)

    def export_active_frames(self,indices=None):
        if self.puppet_apply_guard('esportare i frame'):return False
        if self.busy or self.video_info is None: return
        indices=sorted(self.video_enabled-self.video_deleted) if indices is None else list(indices)
        if not indices: self.status.set('Nessun frame attivo da esportare.');return
        destination=filedialog.askdirectory(title='Esporta PNG dei frame attivi, con le modifiche attuali')
        if not destination: return
        self.stash_video_frame();sources=self.video_sources(indices,prefer_results=True,positioned=True);self.video_stop.clear()
        folder=Path(destination)/(Path(self.video_info['source']).stem+'_frame_'+uuid.uuid4().hex[:8])
        self.run_job(lambda:('video_export',folder,crop_frames(sources,None,folder,self.video_stop,lambda message:self.events.put(('progress',message)))), 'Esportazione dei frame attivi…')

    def toggle_video_selected(self):
        if self.busy or self.video_info is None: return
        indices=[self.video_rows[row] for row in self.video_list.curselection()]
        if not indices: return
        self.video_checkpoint()
        for index in indices:
            if index in self.video_enabled: self.video_enabled.remove(index)
            else: self.video_enabled.add(index)
        self.refresh_video_list(changed_indices=indices);self.show_video_layers(indices)

    def duplicate_video_frames(self):
        if self.busy or self.video_info is None:return
        indices=[self.video_rows[row] for row in self.video_list.curselection()
                 if row<len(self.video_rows)]
        if not indices:return
        self.stash_video_frame()
        info=self.video_info;size=tuple(info['size']);folder=Path(info['folder'])
        images=[]
        try:
            for index in indices:
                _,source,project=self.video_sources([index],prefer_results=True,positioned=True)[0]
                if project and Path(project).exists():
                    pixels=Document.load(project)[0].composite()
                else:
                    with Image.open(source) as image:pixels=image.convert('RGBA')
                if pixels.size!=size:
                    x,y=self.video_offsets.get(index,(0,0));canvas=Image.new('RGBA',size)
                    left=max(0,-int(x));top=max(0,-int(y))
                    right=min(pixels.width,size[0]-int(x));bottom=min(pixels.height,size[1]-int(y))
                    if right>left and bottom>top:
                        canvas.alpha_composite(pixels.crop((left,top,right,bottom)),
                                               dest=(max(0,int(x)),max(0,int(y))))
                    pixels=canvas
                images.append(pixels)
        except (OSError,ValueError) as error:
            self.status.set(f'Impossibile leggere i frame da duplicare: {error}');return
        self.video_checkpoint();checkpoint=self.video_history[-1];duplicates=[]
        try:
            for pixels,index in zip(images,indices):
                new_index=info['count']+1;info['count']=new_index
                path=folder/f'frame_{new_index:08d}.png';pixels.save(path)
                thumb=pixels.copy();thumb.thumbnail((180,120));thumb.convert('RGB').save(folder/f'thumb_{new_index:08d}.jpg')
                self.video_results[new_index]=str(path);self.video_offsets[new_index]=(0,0)
                if index in self.video_enabled:self.video_enabled.add(new_index)
                duplicates.append(new_index)
        except (OSError,ValueError) as error:
            (self.video_enabled,self.video_deleted,self.video_results,self.video_offsets,
             video_size,video_count,processed,self.selection_maps,self.selection_owner,selection)=checkpoint
            info['size']=list(video_size);info['count']=video_count;self.video_processed.set(processed)
            if self.doc is not None:self.doc.selection=selection
            self.video_history.pop();self.refresh_video_list(force_rebuild=True)
            self.status.set(f'Impossibile duplicare i frame: {error}');return
        self.video_processed.set(True);self.video_current=duplicates[-1]
        self.refresh_video_list(force_rebuild=True);self.video_list.selection_clear(0,'end')
        for index in duplicates:
            row=self.video_row_by_index.get(index)
            if row is not None:self.video_list.selection_set(row)
        self.video_selection_anchor=duplicates[-1];self.video_list.activate(self.video_row_by_index[duplicates[-1]])
        self.video_list.selection_anchor(self.video_row_by_index[duplicates[-1]]);self.video_list.focus_set()
        if self.video_overlay.get():self.refresh_video_overlay()
        else:self.load_video_frame(duplicates[-1])
        self.status.set(f'Duplicati {len(duplicates)} frame in coda al video. Ctrl+Z annulla.')

    def open_video_frames_as_layers(self,indices=None,merge=False):
        if self.busy or self.video_info is None:return
        if indices is None:
            indices=[self.video_rows[row] for row in self.video_list.curselection()
                     if row<len(self.video_rows)]
        indices=tuple(sorted({int(index) for index in indices if index in self.video_rows}))
        if not indices:self.status.set('Seleziona almeno un frame.');return
        if merge and len(indices)<2:self.status.set('Seleziona almeno due frame da unire.');return
        self.stash_video_frame();size=tuple(self.video_info['size']);layers=[]
        try:
            for index,source,project in self.video_sources(indices,prefer_results=True,positioned=True):
                if project and Path(project).exists():pixels=Document.load(project)[0].composite()
                else:
                    with Image.open(source) as image:pixels=image.convert('RGBA')
                if pixels.size!=size:
                    x,y=map(int,self.video_offsets.get(index,(0,0)));canvas=Image.new('RGBA',size)
                    left=max(0,-x);top=max(0,-y)
                    right=min(pixels.width,size[0]-x);bottom=min(pixels.height,size[1]-y)
                    if right>left and bottom>top:
                        canvas.alpha_composite(pixels.crop((left,top,right,bottom)),
                                               dest=(max(0,x),max(0,y)))
                    pixels=canvas
                visible=bool(merge or index in self.video_enabled)
                layers.append(Layer(f'Frame {index}',pixels,0,0,visible,uuid.uuid4().hex))
        except (OSError,ValueError) as error:
            self.status.set(f'Impossibile aprire i frame come livelli: {error}');return
        document=Document(Image.new('RGBA',size));document.layers=layers;document.active=len(layers)-1
        document.selection=None;document.selection_maps={}
        if merge:
            try:document.merge_selected(range(len(layers)))
            except ValueError as error:self.status.set(str(error));return
            name=f'Frame uniti ({len(indices)})'
        else:name=f'Frame come livelli ({len(indices)})'
        def create():
            self.doc=document;self.path=None;self.selection_maps={}
            self.selection_owner=(id(document),document.layer.identity)
            self.selected_layer_ids={layer.identity for layer in document.layers};self.layers_deselected=False
            self.auto_selection=False;self.ai_mask=self.ai_layer=None;self.preview_ai.set(False)
            self.only_selected.set(False);self.video_info=None;self.video_results={};self.video_offsets={}
            self.video_enabled=set();self.video_deleted=set();self.video_history=[];self.video_paste_undo=[]
            self.video_document=None;self.video_current=None;self.video_is_overlay=False;self.video_overlay.set(False)
            self.video_label.set('Nessun video aperto');self.refresh_video_list();self.refresh_layers();self.fit()
            return True
        if self.document_tabs.open_one(None,create,new=True):
            self.document_tabs.records[self.document_tabs.active]['name']=name
            self.document_tabs.refresh();self.item_panels.select(self.panel_tabs['Livelli'])
            self.status.set(f'Aperti {len(indices)} frame come livelli in una nuova scheda.'+
                            (' Sono stati uniti.' if merge else ''))

    def delete_video_selected(self):
        if self.busy or self.video_info is None: return
        indices=[self.video_rows[row] for row in self.video_list.curselection()]
        if not indices: return
        current=self.video_current if self.video_current is not None else indices[0]
        if not self.video_is_overlay: self.stash_video_frame()
        self.video_checkpoint();self.video_deleted.update(indices);self.video_enabled.difference_update(indices)
        target=next_surviving_video_frame(self.video_rows,current,set(indices))
        self.video_current=target
        self.refresh_video_list()
        self.video_list.selection_clear(0,'end')
        if target is not None:
            row=self.video_row_by_index[target];self.video_selection_anchor=target;self.video_list.selection_set(row);self.video_list.activate(row);self.video_list.selection_anchor(row);self.video_list.see(row)
        if self.video_overlay.get(): self.refresh_video_overlay(visibility_only=True)
        elif self.video_rows:
            target=current if current in self.video_rows else next((index for index in self.video_rows if index>current),self.video_rows[-1])
            self.load_video_frame(target)
        else: self.doc=Document(Image.new('RGBA',tuple(self.video_info['size'])));self.video_document=None;self.refresh_layers();self.fit()
        self.status.set('Frame rimossi dal video di lavoro. Ctrl+Z nell’elenco li ripristina; il video originale resta integro.')

    def video_sources(self,indices,prefer_results=False,positioned=False):
        result=[]
        for index in indices:
            processed=(prefer_results or self.video_processed.get()) and index in self.video_results
            mode='processed_'+Path(self.video_results[index]).parent.name[-8:] if processed else 'original'
            source=Path(self.video_results[index]) if processed else Path(self.video_info['folder'])/f'frame_{index:08d}.png'
            project=Path(self.video_info['folder'])/'edits'/f'{mode}_{index:08d}.scontorno'
            if positioned and self.video_offsets.get(index,(0,0))!=(0,0):
                image=Document.load(project)[0].composite() if project.exists() else Image.open(source).convert('RGBA')
                canvas=Image.new('RGBA',tuple(self.video_info['size']));canvas.alpha_composite(image,dest=tuple(self.video_offsets[index]))
                folder=Path(self.video_info['folder'])/'positioned';folder.mkdir(exist_ok=True);source=folder/f'frame_{index:08d}.png';canvas.save(source);project=None
            result.append((index,str(source),str(project) if project is not None else None))
        return result

    def refresh_video_overlay(self,visibility_only=False,changed_indices=None):
        if self.busy or self.video_info is None: return
        if not self.video_overlay.get():
            if self.video_rows: self.load_video_frame(self.video_current if self.video_current in self.video_rows else self.video_rows[0])
            return
        if visibility_only and self.video_is_overlay and self.doc is not None:
            if changed_indices is not None and self.apply_video_visibility_delta(changed_indices):return
            existing={int(layer.identity.split(':')[1]):layer for layer in self.doc.layers if layer.identity.startswith('video:') and int(layer.identity.split(':')[1]) not in self.video_deleted}
            removed_layers=[layer for layer in self.doc.layers if layer.identity.startswith('video:') and int(layer.identity.split(':')[1]) in self.video_deleted]
            desired=({self.video_rows[row] for row in self.video_list.curselection()} if self.only_selected.get() else self.video_enabled)-self.video_deleted
            missing=desired-set(existing)
            visibility_layers=[layer for index,layer in existing.items() if layer.visible!=(index in self.video_enabled)]
            visibility_changed=bool(visibility_layers)
            for index,layer in existing.items(): layer.visible=index in self.video_enabled
            if not missing:
                self.apply_cached_video_layers(existing,visibility_changed,visibility_layers,removed_layers);return
            sources=self.video_sources(sorted(missing));offsets=dict(self.video_offsets);size=tuple(self.video_info['size']);self.video_stop.clear()
            self.run_job(lambda:('video_overlay_incremental',overlay_document(sources,size,self.video_stop,offsets),existing),'Caricamento dei soli nuovi frame…');return
        self.stash_video_frame();self.video_stop.clear()
        indices=self.video_enabled-self.video_deleted
        if self.only_selected.get(): indices|={self.video_rows[row] for row in self.video_list.curselection()}
        sources=self.video_sources(sorted(indices))
        self.run_job(lambda:('video_overlay',overlay_document(sources,tuple(self.video_info['size']),self.video_stop,dict(self.video_offsets),lambda message:self.events.put(('progress',message)))), 'Sovrapposizione dei frame attivi…')

    def apply_video_visibility_delta(self,indices):
        indices=tuple(indices)
        if self.doc is None or not self.doc.layers or not self.video_is_overlay or self.video_deleted.intersection(indices):return False
        rows=self.layer_rows;row_by_identity=self.layer_row_by_identity
        if len(rows)!=len(self.doc.layers) or len(row_by_identity)!=len(self.doc.layers):return False
        changes=[]
        for index in indices:
            identity=f'video:{index}';row=row_by_identity.get(identity)
            if row is None:
                if index in self.video_enabled:return False
                continue
            if not 0<=row<len(rows):return False
            layer_index=rows[row]
            if not 0<=layer_index<len(self.doc.layers):return False
            layer=self.doc.layers[layer_index]
            if layer.identity!=identity:return False
            target=index in self.video_enabled
            if layer.visible!=target:changes.append((layer,target))
        if self.only_selected.get():
            selected={self.video_rows[row] for row in self.video_list.curselection() if row<len(self.video_rows)}
            if any(index not in self.video_deleted and f'video:{index}' not in row_by_identity for index in selected):return False

        base_revision=self.doc.composition_revision
        for layer,target in changes:layer.visible=target
        if changes:
            self.doc.changed(invalidate_composite=False)
            changed_layers=[layer for layer,_ in changes]
            self.record_composition_damage(changed_layers,base_revision)
            if len(changed_layers)>64:self.refresh_layers()
            else:self.refresh_layer_visibility_labels(changed_layers)
        active_row=row_by_identity.get(f'video:{self.video_current}')
        self.doc.active=rows[active_row] if active_row is not None else len(self.doc.layers)-1
        if self.only_selected.get():
            self.selected_layer_ids={f'video:{index}' for index in selected};self.layers_deselected=not bool(selected)
        else:
            self.layers_deselected=False;self.selected_layer_ids={self.doc.layer.identity}
        self.refresh_layer_selection();self.render()
        return True

    def refresh_layer_visibility_labels(self,layers):
        if not layers:return
        if (self.doc is None or self._layer_list_labels is None or
                len(self._layer_list_labels)!=len(self.doc.layers) or self.layer_list.size()!=len(self.doc.layers)):
            self.refresh_layers();return
        updates=[]
        for layer in layers:
            row=self.layer_row_by_identity.get(layer.identity)
            if row is not None and 0<=row<len(self._layer_list_labels):
                updates.append((row,Studio.layer_label(layer)))
        if not updates:return
        if len(updates)>64:
            self.refresh_layers();return
        labels=list(self._layer_list_labels)
        for row,label in updates:
            self.root.tk.call('lset',self.layer_list_items._name,row,label);labels[row]=label
        self._layer_list_labels=tuple(labels)

    def apply_cached_video_layers(self,layers,changed=True,visibility_layers=None,removed_layers=None):
        updated=[layers[index] for index in sorted(layers)]
        previous_layers=list(self.doc.layers)
        composition_changed=len(updated)!=len(self.doc.layers) or any(a is not b for a,b in zip(updated,self.doc.layers))
        pure_removal=bool(removed_layers) and [layer for layer in previous_layers if layer not in removed_layers]==updated
        changed=changed or composition_changed
        base_revision=self.doc.composition_revision
        self.doc.layers=updated
        if not self.doc.layers: self.doc.layers=[Layer('Nessun frame attivo',Image.new('RGBA',self.doc.size))]
        active=next((n for n,l in enumerate(self.doc.layers) if l.identity==f'video:{self.video_current}'),len(self.doc.layers)-1)
        self.doc.active=active
        if self.only_selected.get():
            self.selected_layer_ids={f'video:{self.video_rows[row]}' for row in self.video_list.curselection()};self.layers_deselected=not bool(self.selected_layer_ids)
        else: self.layers_deselected=False;self.selected_layer_ids={self.doc.layer.identity}
        if changed:
            self.doc.changed(invalidate_composite=composition_changed)
            damage_layers=list(visibility_layers or ())
            if pure_removal:damage_layers.extend(removed_layers)
            if damage_layers:self.record_composition_damage(damage_layers,base_revision)
            self.refresh_layers()
        else: self.refresh_layer_selection()
        self.render()

    def confirm_tool(self):
        if getattr(self,'puppet',None) is not None:
            self.apply_puppet(self.puppet)
            return
        if self.free_transform_state is not None: self.apply_free_transform();return
        self.apply_crop() if self.tool.get()=='Ritaglia' else self.close_lasso()

    def cancel_tool(self):
        if hasattr(self,'brush_line'):self.cancel_brush_line()
        if getattr(self,'segment_drag',None):
            self.segment_drag=None
            self.canvas.delete('segment_trace')
            return
        if getattr(self,'gradient_drag',None):
            self.gradient_drag=None
            self.canvas.delete('fill_direction')
            return
        if self.free_transform_state is not None: self.cancel_free_transform();return
        self.cancel_crop() if self.tool.get()=='Ritaglia' else self.cancel_lasso()

    def crop_to_content(self):
        if self.doc is None or self.busy: return
        bounds=self.crop_content_bounds()
        if not bounds: self.status.set('Nessun pixel visibile da ritagliare.');return
        box=(max(0,min(b[0] for b in bounds)),max(0,min(b[1] for b in bounds)),min(self.doc.size[0],max(b[2] for b in bounds)),min(self.doc.size[1],max(b[3] for b in bounds)))
        if box[2]<=box[0] or box[3]<=box[1]: return
        self.tool.set('Ritaglia');self.crop_rect=box;self.render()

    def cancel_crop(self):
        self.crop_rect=None;self.crop_drag=None;self.render()

    def crop_content_bounds(self):
        key=(id(self.doc),self.doc.composition_revision,self.preview_ai.get(),self.params(),id(self.ai_mask))
        if self.crop_bounds_cache is None or self.crop_bounds_cache[0]!=key:
            bounds=[]
            if self.preview_ai.get() and self.ai_mask is not None and self.ai_layer==self.doc.layer.identity: bounds=[self.preview_pixels().getchannel('A').getbbox()]
            else:
                for layer in self.doc.layers:
                    if not layer.visible or layer.opacity==0: continue
                    rectangle=cache_layer_alpha_info(layer)[0]
                    if rectangle: bounds.append(tuple(v+(layer.x if n%2==0 else layer.y) for n,v in enumerate(rectangle)))
            self.crop_bounds_cache=(key,[b for b in bounds if b])
        return self.crop_bounds_cache[1]

    def snap_crop(self,box,edges):
        box=list(box)
        if not self.crop_snap.get(): return tuple(box)
        bounds=self.crop_content_bounds()
        for edge in edges:
            candidates=[b[edge] for b in bounds]
            if candidates:
                closest=min(candidates,key=lambda value:abs(value-box[edge]))
                if abs(closest-box[edge])*self.scale<=self.crop_distance.get(): box[edge]=closest
        return tuple(box)

    def apply_crop(self):
        if self.doc is None or self.busy or self.crop_rect is None: return
        import math
        left,top,right,bottom=self.crop_rect
        box=(math.floor(left),math.floor(top),math.ceil(right),math.ceil(bottom))
        if right<=left or bottom<=top: return
        if (box[2]-box[0])*(box[3]-box[1])>MAX_PIXELS:
            self.status.set('La nuova tela supera 320 megapixel. Riduci il riquadro.');return
        if self.video_is_overlay and self.video_overlay.get():
            self.stash_video_frame()
            sources=self.video_sources(sorted(self.video_enabled-self.video_deleted),positioned=True)
            if not sources: self.status.set('Attiva almeno un frame prima di ritagliare.');return
            folder=Path(self.video_info['folder'])/('crop_'+uuid.uuid4().hex[:8]);self.video_stop.clear()
            self.run_job(lambda:('video_crop',crop_frames(sources,box,folder,self.video_stop,lambda message:self.events.put(('progress',message)))), 'Ritaglio di tutti i frame attivi…')
        else:
            previous_revision=self.doc.revision
            def resize_canvas():
                maps=dict(self.selection_maps);owner=self.selection_owner
                self.doc.crop(box)
                self.selection_maps={identity:(mask.crop(box) if mask is not None else None) for identity,mask in maps.items()}
                stack=getattr(self,'canvas_resize_undo_stack',[])
                stack.append((id(self.doc),id(self.doc.history[-1]),maps,owner))
                self.canvas_resize_undo_stack=stack[-12:]
                self.ai_mask=self.ai_layer=None;self.preview_ai.set(False)
            self.action(resize_canvas,'Tela modificata. Le nuove aree sono trasparenti; Ctrl+Z annulla.')
            if self.doc.revision!=previous_revision:
                self.crop_rect=None;self.crop_drag=None;self.ai_mask=self.ai_layer=None;self.preview_ai.set(False);self.fit()

    def stash_video_frame(self):
        if self.video_is_overlay and self.video_info is not None and self.doc is not None and self.doc.revision and getattr(self,'overlay_saved_key',None)!=(id(self.doc),self.doc.revision):
            folder=Path(self.video_info['folder'])/('edited_'+uuid.uuid4().hex[:8]);folder.mkdir(parents=True)
            for layer in self.doc.layers:
                if not layer.identity.startswith('video:'): continue
                index=int(layer.identity.split(':')[1]);path=folder/f'frame_{index:08d}.png';pixels=layer.pixels
                if layer.opacity!=100: pixels=self.doc.display_pixels(layer)
                pixels.save(path);self.video_results[index]=str(path);self.video_offsets[index]=(layer.x,layer.y)
            self.video_processed.set(True);self.overlay_saved_key=(id(self.doc),self.doc.revision)
            return
        if self.doc is None or self.video_info is None or self.video_current is None or self.doc is not self.video_document: return
        if self.doc.revision:
            folder=Path(self.video_info['folder'])/'edits';folder.mkdir(exist_ok=True)
            self.doc.save(folder/f'{self.video_mode}_{self.video_current:08d}.scontorno')

    def open_video(self,path=None):
        if self.busy:return False
        if path is None:path=filedialog.askopenfilename(title='Apri video',filetypes=[('Video','*.mp4 *.mov *.mkv *.avi *.webm *.m4v *.gif'),('Tutti','*.*')])
        return self.open(path) if path else False

    def _import_video(self,path):
        if self.busy: return
        self.stash_folder_review()
        if path is None: path=filedialog.askopenfilename(title='Apri video',filetypes=[('Video','*.mp4 *.mov *.mkv *.avi *.webm *.m4v *.gif'),('Tutti','*.*')])
        if not path: return
        self.stash_video_frame();self.video_stop.clear()
        return self.run_job(lambda:('video_import',extract_video(path,cache_dir()/'videos',self.video_stop,lambda message:self.events.put(('progress',message)))), 'Lettura dei frame del video…')

    def close_video_frame_prefetch(self,event):
        if event.widget is not self.root:return
        cache=getattr(self,'video_frame_prefetch',None)
        if cache is not None:cache.close()

    def video_frame_asset(self,index):
        processed=self.video_processed.get() and index in self.video_results
        mode='processed_'+Path(self.video_results[index]).parent.name[-8:] if processed else 'original'
        source=Path(self.video_results[index]) if processed else Path(self.video_info['folder'])/f'frame_{index:08d}.png'
        project=Path(self.video_info['folder'])/'edits'/f'{mode}_{index:08d}.scontorno'
        return source,project,mode,processed

    def prefetch_video_neighbor(self,index,previous_index):
        if not self.video_rows:return
        cache=getattr(self,'video_frame_prefetch',None)
        if cache is None:
            cache=VideoFramePrefetchCache(load_image)
            self.video_frame_prefetch=cache
        try:row=self.video_row_by_index[index]
        except (AttributeError,KeyError):
            try:row=self.video_rows.index(index)
            except ValueError:
                cache.cancel();return
        direction=-1 if previous_index is not None and index<previous_index else 1
        for offset in (direction,-direction):
            adjacent=row+offset
            if not 0<=adjacent<len(self.video_rows):continue
            source,project,_,_=self.video_frame_asset(self.video_rows[adjacent])
            if not project.exists():
                cache.prefetch(source)
                return
        cache.cancel()

    def load_video_frame(self,index):
        if self.busy or self.video_info is None: return
        try:
            previous_index=self.video_current
            self.stash_video_frame();index=int(index)
            if not 1<=index<=self.video_info['count']: return
            source,project,mode,processed=self.video_frame_asset(index)
            self.video_is_overlay=False;self.crop_rect=None;self.crop_drag=None
            if project.exists():self.doc=Document.load(project)[0]
            else:
                cache=getattr(self,'video_frame_prefetch',None)
                pixels=cache.take(source) if cache is not None else None
                if pixels is None:pixels=load_image(source)
                self.doc=Document.from_owned_image(pixels)
            self.video_current=index;self.video_selection_anchor=index;self.video_document=self.doc;self.video_mode=mode;self.path=source
            self.ai_mask=self.ai_layer=None;self.auto_selection=False;self.preview_ai.set(False);self.lasso_points=[];self.lasso_history=[];self.closed_lasso=None
            self.layers_deselected=False;self.selected_layer_ids=set();self.cached_revision=None;self.refresh_layers();self.fit()
            if index in self.video_rows:
                row=self.video_rows.index(index)
                if row not in self.video_list.curselection(): self.video_list.selection_clear(0,'end');self.video_list.selection_set(row)
                self.video_selection_anchor=index;self.video_list.activate(row);self.video_list.selection_anchor(row);self.video_list.see(row)
            self.status.set(f'Frame {index}/{self.video_info["count"]} • '+('elaborato' if processed else 'originale'))
            self.prefetch_video_neighbor(index,previous_index)
        except Exception as error: self.status.set(str(error))

    def play_video_animation(self):
        if self.busy or self.video_info is None:return
        indices=[i for i in self.video_rows if i in self.video_enabled and i not in self.video_deleted]
        if not indices:self.status.set('Attiva almeno un frame per avviare l’animazione.');return
        # Snapshot the editor without toggling visibility or changing selection.
        size=tuple(self.video_info['size']);offsets=dict(self.video_offsets)
        resident={}
        if self.video_is_overlay and self.doc is not None:
            resident={int(l.identity.split(':')[1]):replace(l) for l in self.doc.layers if l.identity.startswith('video:')}
            size=self.doc.size
        single=None
        if not self.video_is_overlay and self.video_current is not None and self.doc is not None:
            single=Document(Image.new('RGBA',(1,1)));single.size=self.doc.size;single.layers=[replace(l) for l in self.doc.layers]
        sources={i:(path,project) for i,path,project in self.video_sources(indices)}
        current=self.video_current
        def loader(index):
            if single is not None and index==current:
                pixels=single.composite();x,y=0,0
            elif index in resident:
                layer=resident[index];pixels=layer.pixels.copy()
                if layer.opacity<100:
                    pixels.putalpha(pixels.getchannel('A').point(lambda a:round(a*layer.opacity/100)))
                x,y=layer.x,layer.y
            else:
                source,project=sources[index]
                if project and Path(project).exists():pixels=Document.load(project)[0].composite()
                else:
                    with Image.open(source) as image:pixels=image.copy()
                x,y=offsets.get(index,(0,0))
            return _position_frame(pixels,size,(x,y))
        previous=getattr(self,'animation_player',None)
        if previous is not None and not previous.closed:previous.close()
        self.animation_player=AnimationPreview(self.root,indices,loader,self.video_info.get('fps') or 12)

    def show_video_layers(self,changed_indices=None):
        if self.busy or self.video_info is None: return
        self.video_overlay.set(True);self.refresh_video_overlay(visibility_only=True,changed_indices=changed_indices)

    def video_context_menu(self,event):
        if self.busy or self.video_info is None or not self.video_rows:return 'break'
        row=self.video_list.nearest(event.y);box=self.video_list.bbox(row)
        if box is None or not box[1]<=event.y<box[1]+box[3] or row>=len(self.video_rows):return 'break'
        selected_rows=set(self.video_list.curselection())
        if row not in selected_rows:
            self.video_list.selection_clear(0,'end');self.video_list.selection_set(row)
            self.video_selection_anchor=self.video_rows[row]
        self.video_list.activate(row);self.video_list.focus_set();self.select_video_frame()
        if self.busy:return 'break'
        indices=tuple(self.video_rows[index] for index in self.video_list.curselection()
                      if index<len(self.video_rows))
        if self.video_is_overlay and self.selected_video_layers_loaded():
            return self.layer_context_menu(event,identity_override=f'video:{self.video_rows[row]}',
                                           video_indices=indices)
        menu=tk.Menu(self.root,tearoff=False)
        if len(indices)==1:
            menu.add_command(label='Modifica frame selezionato',command=self.edit_selected_video_frame)
        menu.add_command(label='Copia frame selezionati',command=self.copy_layers)
        menu.add_command(label='Duplica frame selezionati',command=self.duplicate_video_frames)
        menu.add_command(label='Apri frame selezionati come livelli',
                         command=lambda:self.open_video_frames_as_layers(indices))
        if len(indices)>1:
            menu.add_command(label='Unisci i frame selezionati in una nuova scheda',
                             command=lambda:self.open_video_frames_as_layers(indices,merge=True))
        elif indices:
            video_row=self.video_row_by_index.get(indices[0])
            if video_row is not None and video_row>0:
                menu.add_command(label='Unisci con il frame precedente in una nuova scheda',
                    command=lambda:self.open_video_frames_as_layers(
                        (self.video_rows[video_row-1],indices[0]),merge=True))
            if video_row is not None and video_row+1<len(self.video_rows):
                menu.add_command(label='Unisci con il frame successivo in una nuova scheda',
                    command=lambda:self.open_video_frames_as_layers(
                        (indices[0],self.video_rows[video_row+1]),merge=True))
        if (self.video_is_overlay and self.selected_video_layers_loaded()) or (
                not self.video_overlay.get() and len(indices)==1):
            transform_menu=tk.Menu(menu,tearoff=False)
            for label,operation in LAYER_TRANSFORM_COMMANDS:
                transform_menu.add_command(label=label,
                    command=lambda value=operation:self.transform_layers(value))
            menu.add_cascade(label='Trasforma frame selezionati' if self.video_is_overlay else
                             'Trasforma frame attivo',menu=transform_menu)
        menu.add_separator()
        menu.add_command(label='Attiva/disattiva frame selezionati',command=self.toggle_video_selected)
        menu.add_command(label='Elimina frame selezionati',command=self.delete_video_selected)
        menu.add_separator()
        menu.add_checkbutton(label='Vista livelli: mostra insieme i frame attivi',
                             variable=self.video_overlay,command=self.refresh_video_overlay)
        if hasattr(self,'video_popup'):self.video_popup.destroy()
        self.video_popup=menu
        try:menu.tk_popup(event.x_root,event.y_root)
        finally:menu.grab_release()
        return 'break'

    def video_list_press(self,event):
        if event.x<=28:return self.video_visibility_click(event)
        if self.busy or not self.video_rows:return 'break'
        row=self.video_list.nearest(event.y)
        box=self.video_list.bbox(row)
        if not box or not box[1]<=event.y<=box[1]+box[3]:return 'break'
        current=set(self.video_list.curselection());control=bool(event.state&4);shift=bool(event.state&1)
        if shift:
            anchor_row=self.video_row_by_index.get(self.video_selection_anchor,row)
            selected=set(range(min(anchor_row,row),max(anchor_row,row)+1))
            if control:selected.update(current)
        elif control:
            selected=current
            if row in selected:selected.remove(row)
            else:selected.add(row)
            anchor_row=row;self.video_selection_anchor=self.video_rows[row]
        else:
            selected={row};anchor_row=row;self.video_selection_anchor=self.video_rows[row]
        if shift and self.video_selection_anchor not in self.video_row_by_index:
            anchor_row=row;self.video_selection_anchor=self.video_rows[row]
        self.video_list.selection_clear(0,'end');first=last=None
        for selected_row in sorted(selected):
            if first is None:first=last=selected_row
            elif selected_row==last+1:last=selected_row
            else:self.video_list.selection_set(first,last);first=last=selected_row
        if first is not None:self.video_list.selection_set(first,last)
        self.video_list.activate(row);self.video_list.selection_anchor(anchor_row)
        self.select_video_frame();return 'break'

    def video_visibility_click(self,event):
        if event.x>28 or self.busy or not self.video_rows: return 'break'
        row=self.video_list.nearest(event.y);box=self.video_list.bbox(row)
        if not box or not box[1]<=event.y<=box[1]+box[3]: return 'break'
        self.start_visibility_stroke('video',row);return 'break'

    def start_visibility_stroke(self,kind,row):
        if kind=='video':
            if not self.video_is_overlay: self.stash_video_frame()
            self.video_checkpoint();target=self.video_rows[row] not in self.video_enabled
        else:
            self.doc.checkpoint();target=not self.doc.layers[self.layer_rows[row]].visible
        self.visibility_stroke={'kind':kind,'target':target,'last':row,'missing_layers':False}
        self.apply_visibility_rows([row])

    def apply_visibility_rows(self,rows):
        stroke=self.visibility_stroke;target=stroke['target'];kind=stroke['kind']
        widget=self.video_list if kind=='video' else self.layer_list
        items=self.video_list_items if kind=='video' else self.layer_list_items
        layers=stroke.get('layers')
        labels=None
        changed=False;changed_layers=[];document_changed=False
        for row in rows:
            if kind=='video':
                if not 0<=row<len(self.video_rows): continue
                index=self.video_rows[row]
                if (index in self.video_enabled)==target: continue
                if target: self.video_enabled.add(index)
                else: self.video_enabled.discard(index)
                if layers is None:
                    layers={}
                    stroke['layers']=layers
                identity=f'video:{index}';layer=layers.get(identity)
                if layer is None and self.video_is_overlay and self.doc is not None:
                    row=getattr(self,'layer_row_by_identity',{}).get(identity)
                    layer_rows=getattr(self,'layer_rows',())
                    if row is not None and row<len(layer_rows):
                        layer_index=layer_rows[row]
                        if 0<=layer_index<len(self.doc.layers):
                            candidate=self.doc.layers[layer_index]
                            if candidate.identity==identity:
                                layer=candidate;layers[identity]=candidate
                if layer is not None: layer.visible=target;changed_layers.append(layer);document_changed=True
                else:stroke['missing_layers']=True
                label=f"[{'●' if target else '○'}] {localization.tr(f'Frame {index}')}"
            else:
                if not 0<=row<len(self.layer_rows): continue
                layer=self.doc.layers[self.layer_rows[row]]
                if layer.visible==target: continue
                layer.visible=target;changed_layers.append(layer);document_changed=True
                if self.video_is_overlay and layer.identity.startswith('video:'):
                    index=int(layer.identity.split(':')[1])
                    if target: self.video_enabled.add(index)
                    else: self.video_enabled.discard(index)
                label=Studio.layer_label(layer)
                if labels is None and getattr(self,'_layer_list_labels',None) is not None: labels=list(self._layer_list_labels)
                if labels is not None: labels[row]=label
            self.root.tk.call('lset',items._name,row,label);changed=True
            if kind=='video' and layer is not None:
                layer_row=getattr(self,'layer_row_by_identity',{}).get(layer.identity)
                if layer_row is not None:
                    self.root.tk.call('lset',self.layer_list_items._name,layer_row,Studio.layer_label(layer))
                    self._layer_list_labels=None
            if kind=='video' and self._video_list_enabled is not None:
                if target:self._video_list_enabled.add(index)
                else:self._video_list_enabled.discard(index)
        if not changed: return
        if kind!='video' and labels is not None: self._layer_list_labels=tuple(labels)
        if self.doc and document_changed:
            base_revision=self.doc.composition_revision;self.doc.changed(invalidate_composite=False)
            self.record_composition_damage(changed_layers,base_revision);self.schedule()

    def continue_visibility_stroke(self,event):
        if self.visibility_stroke is None: return
        widget=self.video_list if self.visibility_stroke['kind']=='video' else self.layer_list
        row=widget.nearest(event.y);last=self.visibility_stroke['last']
        self.apply_visibility_rows(range(min(last,row),max(last,row)+1));self.visibility_stroke['last']=row

    def video_visibility_motion(self,event):
        if self.visibility_stroke is not None:
            self.continue_visibility_stroke(event);return 'break'

    def visibility_release(self,event):
        self.stop_list_autoscroll()
        if self.visibility_stroke is None: return
        self.continue_visibility_stroke(event);stroke=self.visibility_stroke;kind=stroke['kind'];self.visibility_stroke=None
        if kind=='video':
            # Overlay rows and layer labels were updated incrementally while
            # dragging; rebuilding both full lists here caused a second pass.
            if not self.video_is_overlay or stroke.get('missing_layers'):
                self.show_video_layers()
            return 'break'
        self.refresh_layers()
        if self.video_is_overlay:self.refresh_video_list()
        self.render()
        return 'break'

    def edit_selected_video_frame(self):
        if self.busy or self.video_info is None: return
        self.keep_ai_preview_before_action()
        selected=self.video_list.curselection()
        active_row=self.video_list.index('active')
        index=self.video_rows[active_row] if active_row in selected else (self.video_rows[selected[-1]] if selected else self.video_current)
        if index not in self.video_rows: return
        self.video_overlay.set(False);self.load_video_frame(index)

    def select_video_frame(self,event=None):
        if self.busy or self.video_info is None: return
        self.keep_ai_preview_before_action()
        selected=self.video_list.curselection()
        anchor_row=self.video_list.index('anchor')
        if 0<=anchor_row<len(self.video_rows):self.video_selection_anchor=self.video_rows[anchor_row]
        if self.video_overlay.get() and self.doc is not None:
            self.selected_layer_ids={f'video:{self.video_rows[row]}' for row in selected}
            self.layers_deselected=not bool(selected)
            if selected:
                self.start_layer_preview()
                active_row=self.video_list.index('active')
                if active_row not in selected:active_row=selected[-1]
                index=self.video_rows[active_row];self.video_current=index
                layer_row=self.layer_row_by_identity.get(f'video:{index}')
                if layer_row is None:
                    self.refresh_layers();layer_row=self.layer_row_by_identity.get(f'video:{index}')
                if layer_row is not None:self.doc.active=self.layer_rows[layer_row]
            if self.only_selected.get():
                if self.selected_video_layers_loaded():
                    if not selected:
                        row=self.layer_row_by_identity[f'video:{self.video_current}']
                        self.doc.active=self.layer_rows[row]
                    self.refresh_layer_selection();self.render()
                else:self.refresh_video_overlay(visibility_only=True)
            else: self.refresh_layers();self.render()
        elif selected:
            active_row=self.video_list.index('active')
            if active_row not in selected:active_row=selected[-1]
            self.load_video_frame(self.video_rows[active_row])

    def selected_video_layers_loaded(self):
        if self.doc is None or not self.video_is_overlay:return False
        rows=self.layer_rows;row_by_identity=self.layer_row_by_identity
        if len(rows)!=len(self.doc.layers) or len(row_by_identity)!=len(self.doc.layers):return False
        deleted=getattr(self,'video_deleted',set())
        required=self.selected_layer_ids or ({f'video:{self.video_current}'} if self.video_current is not None else set())
        if not required:return False
        for identity in required:
            if not identity.startswith('video:'):return False
            try:index=int(identity.partition(':')[2])
            except ValueError:return False
            if index in deleted:return False
            row=row_by_identity.get(identity)
            if row is None or not 0<=row<len(rows):return False
            layer_index=rows[row]
            if not 0<=layer_index<len(self.doc.layers) or self.doc.layers[layer_index].identity!=identity:return False
        return True

    def reload_video_frame(self):
        if self.video_overlay.get(): self.refresh_video_overlay();return
        if self.video_current is not None: self.load_video_frame(self.video_current)

    def video_gallery(self):
        if self.busy or self.video_info is None: return
        dialog=tk.Toplevel(self.root);dialog.title('Frame del video');dialog.transient(self.root)
        frame=ttk.Frame(dialog,padding=10);frame.pack(fill='both',expand=True)
        grid=ttk.Frame(frame);grid.pack();controls=ttk.Frame(frame);controls.pack(fill='x',pady=8)
        page=[0];images=[];label=tk.StringVar()
        def show():
            for child in grid.winfo_children(): child.destroy()
            images.clear();available=list(self.video_rows);start=page[0]*12;indices=available[start:start+12]
            for offset,index in enumerate(indices):
                source=Path(self.video_results[index]) if self.video_processed.get() and index in self.video_results else Path(self.video_info['folder'])/f'thumb_{index:08d}.jpg'
                with Image.open(source) as image:
                    image=image.convert('RGBA');image.thumbnail((180,120));image=Image.alpha_composite(checkerboard(image.size),image);photo=ImageTk.PhotoImage(image)
                images.append(photo);cell=ttk.Frame(grid);cell.grid(row=offset//4,column=offset%4,padx=3,pady=3)
                ttk.Button(cell,image=photo,text=f'Frame {index}',compound='top',command=lambda n=index:choose(n)).pack()
                active=tk.BooleanVar(value=index in self.video_enabled);images.append(active)
                ttk.Checkbutton(cell,text='Attivo',variable=active,command=lambda n=index:toggle(n)).pack()
            label.set(localization.tr(f'{start+1 if indices else 0}–{start+len(indices)} di {len(available)} frame'))
        def toggle(index):
            if self.busy: show();return
            self.video_checkpoint()
            if index in self.video_enabled: self.video_enabled.remove(index)
            else: self.video_enabled.add(index)
            self.refresh_video_list(changed_indices=(index,));self.show_video_layers()
        def choose(index): dialog.destroy();self.video_overlay.set(False);self.load_video_frame(index)
        def move(delta):
            page[0]=max(0,min(max(0,(len(self.video_rows)-1)//12),page[0]+delta));show()
        ttk.Button(controls,text='Precedenti',command=lambda:move(-1)).pack(side='left')
        ttk.Label(controls,textvariable=label).pack(side='left',padx=20)
        ttk.Button(controls,text='Successivi',command=lambda:move(1)).pack(side='right')
        show()

    def run_single_frame_automation(self):
        if self.busy:return
        if self.video_info is None:self.status.set('Apri un video e scegli un frame.');return
        index=self.video_current
        if self.video_is_overlay and self.doc is not None and self.doc.layer.identity.startswith('video:'):index=int(self.doc.layer.identity.split(':')[1])
        selected=[self.video_rows[row] for row in self.video_list.curselection()]
        if selected and index not in selected:index=selected[-1]
        if index is None or index in self.video_deleted:self.status.set('Seleziona un frame da elaborare.');return
        try:settings=self.automation_parameters()
        except (ValueError,tk.TclError) as error:self.status.set(str(error));return
        settings=dict(settings,_single_frame=index,independent_selection=True)
        self.video_resume=None
        if settings['control'] and settings['steps'].get('recognize',True):self.start_selection_review(settings,index,index,1);return
        if not any(settings['steps'].values()) and not settings['crop_content']:
            if settings['export']:self.export_active_frames([index])
            else:self.status.set('Nessun passaggio attivo: il frame resta invariato.')
            return
        destination=filedialog.askdirectory(title='Esporta il singolo frame') if settings['export'] else str(cache_dir()/'video_work')
        if not destination:return
        self.stash_video_frame();self.video_stop.clear();info=dict(self.video_info);info.update(enabled=[index],deleted=[])
        sources=None
        if not any(settings['steps'].values()):sources={i:(path,project) for i,path,project in self.video_sources([index],prefer_results=True,positioned=True)}
        self.run_job(lambda:('video_batch',process_frames(info,destination,self.engine,settings,index,index,1,self.video_stop,lambda message:self.events.put(('progress',message)),sources=sources)),f'Automazione del solo frame {index}…')

    def apply_single_frame_result(self,result):
        index=result['single_frame']
        if index not in result['indices']:self.status.set(f'Frame {index}: elaborazione interrotta.');return
        self.video_checkpoint();path=str(Path(result['folder'])/f'frame_{index:08d}.png')
        self.overlay_saved_key=(id(self.doc),self.doc.revision) if self.doc is not None else None
        self.video_results[index]=path;self.video_processed.set(True)
        box=result.get('crop_box');offset=(box[0],box[1]) if box else (0,0);self.video_offsets[index]=offset
        if self.video_is_overlay and self.doc is not None:
            with Image.open(path) as saved:pixels=saved.convert('RGBA')
            layer=next((l for l in self.doc.layers if l.identity==f'video:{index}'),None)
            self.doc.checkpoint()
            if layer is None:self.doc.layers.append(Layer(f'Frame {index}',pixels,*offset,index in self.video_enabled,f'video:{index}'))
            else:layer.pixels=pixels;layer.x,layer.y=offset;layer.opacity=100
            self.doc.changed();self.overlay_saved_key=(id(self.doc),self.doc.revision);self.refresh_layers();self.render()
        else:self.load_video_frame(index)
        self.refresh_video_list();self.status.set(f'Automazione completata solo sul frame {index}.')
        if result.get('export'):messagebox.showinfo('Frame esportato',result['folder'])

    def run_video_automation(self):
        if self.busy or self.video_info is None: return
        if not any(var.get() for var in self.automation_steps.values()) and not self.automation_crop.get():
            if not self.automation_export.get():
                self.status.set('Nessun passaggio attivo: i frame restano invariati.');return
            try:
                indices=[i for i in chosen_frames(self.video_info['count'],int(self.video_start.get()),int(self.video_end.get()),int(self.video_every.get())) if i in self.video_enabled and i not in self.video_deleted]
            except (ValueError,tk.TclError) as error: self.status.set(str(error));return
            self.export_active_frames(indices);return
        try:
            settings=self.automation_parameters();start=int(self.video_start.get());end=int(self.video_end.get());every=int(self.video_every.get())
            chosen_frames(self.video_info['count'],start,end,every)
        except (ValueError,tk.TclError) as error: self.status.set(str(error));return
        self.video_resume=None
        if settings['control'] and settings['steps'].get('recognize',True):
            self.start_selection_review(settings,start,end,every);return
        destination=filedialog.askdirectory(title='Cartella per i PNG trasparenti dei frame') if settings['export'] else str(cache_dir()/'video_work')
        if not destination: return
        self.stash_video_frame();self.video_stop.clear();info=dict(self.video_info);info['enabled']=sorted(self.video_enabled);info['deleted']=sorted(self.video_deleted)
        if not any(index in self.video_enabled and index not in self.video_deleted for index in chosen_frames(info['count'],start,end,every)):
            self.status.set('Nessun frame attivo nell’intervallo scelto.');return
        sources=None
        if not any(settings['steps'].values()):
            sources={index:(path,project) for index,path,project in self.video_sources(chosen_frames(info['count'],start,end,every),prefer_results=True,positioned=True) if index in self.video_enabled and index not in self.video_deleted}
        self.run_job(lambda:('video_batch',process_frames(info,destination,self.engine,settings,start,end,every,self.video_stop,lambda message:self.events.put(('progress',message)),sources=sources)), 'Avvio automazione sui frame…')

    def continue_video_batch(self):
        if self.busy:return
        if self.video_info is None:self.status.set('Apri prima il video a cui appartiene il lavoro.');return
        context=self.video_resume
        if context is None:
            folder=filedialog.askdirectory(title='Scegli la cartella del lavoro interrotto (sequenza.json)',initialdir=str(cache_dir()/'video_work'))
            if not folder:return
            try:
                folder=Path(folder);state=folder/'riprendi.json'
                if state.exists():
                    context=json.loads(state.read_text(encoding='utf-8'))
                    if context.get('sources') is not None:context['sources']={int(i):tuple(v) for i,v in context['sources'].items()}
                    context['resume_folder']=str(folder)
                else:
                    manifest=json.loads((folder/'sequenza.json').read_text(encoding='utf-8'))
                    if manifest['source']!=self.video_info['source']:raise ValueError('La cartella appartiene a un altro video.')
                    info=dict(self.video_info);info['enabled']=sorted(self.video_enabled);info['deleted']=sorted(self.video_deleted)
                    context=dict(info=info,destination=str(folder.parent),settings=manifest['automation'],start=manifest['start'],end=manifest['end'],every=manifest['every'],sources=None,resume_folder=str(folder))
            except (OSError,ValueError,KeyError) as error:self.status.set(f'Impossibile riprendere: {error}');return
        if context['info']['folder']!=self.video_info['folder']:
            self.status.set('Il lavoro appartiene a un altro video: riapri il progetto originale.');return
        self.video_resume=context;self.video_stop.clear()
        import gc
        gc.collect()
        self.run_job(lambda:('video_batch',process_frames(engine=self.engine,stop=self.video_stop,progress=lambda message:self.events.put(('progress',message)),**context)),'Ripresa del lavoro interrotto…')

    def independent_lasso(self):
        self.tool.set(LASSO_INDEPENDENT_TOOL);self.select_tool()

    def switch_selection_mode(self):
        self.sync_independent_selection()
        if is_lasso_tool(self.tool.get()):
            self.tool.set(lasso_tool_for_scope(self.independent_selection.get()))
            self.tool_caption.set(self.tool.get())
        elif self.tool.get() in WAND_TOOLS:
            self.tool.set(wand_tool_for_scope(self.independent_selection.get()))
            self.tool_caption.set(self.tool.get())
        self.render()

    def sync_independent_selection(self):
        if self.doc is None: return
        owner=(id(self.doc),self.doc.layer.identity)
        if self.independent_selection.get():
            if self.selection_owner is not None and self.selection_owner!=owner:
                if self.selection_owner[0]==id(self.doc): self.selection_maps[self.selection_owner[1]]=self.doc.selection
                self.doc.selection=self.selection_maps.get(owner[1])
                if self.doc.selection is not None and self.doc.selection.size!=self.doc.size: self.doc.selection=None
            self.selection_owner=owner
            self.selection_maps[owner[1]]=self.doc.selection
        else: self.selection_owner=owner

    def start_layer_review(self,settings):
        layers=[replace(layer) for layer in self.doc.layers if layer.visible];size=self.doc.size;document_id=id(self.doc)
        if not layers: self.status.set('Nessun livello visibile da controllare.');return
        def worker():
            masks={};total=len(layers);progress_callback=self.engine.progress_callback
            for index,layer in enumerate(layers):
                layer_label=f'{localization.tr("Livello")} {index+1}/{total} • {layer.name}'
                overall=index*100/total
                self.events.put(('progress',(layer_label,0,overall)))
                image=Image.new('RGBA',size);image.alpha_composite(layer.pixels,dest=(layer.x,layer.y))
                def report(percent,phase,_index=index,_label=layer_label):
                    try:current=max(0.0,min(100.0,float(percent)))
                    except (TypeError,ValueError):current=0.0
                    overall=min(99.0,(_index+0.9*current/100)/total*100)
                    self.events.put(('progress',(_label,current,overall)))
                self.engine.progress_callback=report
                try:raw_mask=self.engine.predict(image,'inspyrenet-onnx','Automatica')
                finally:self.engine.progress_callback=progress_callback
                overall=(index+0.95)/total*100
                overall=min(99.0,overall)
                self.events.put(('progress',(f'{layer_label} • {localization.tr("Maschera")}',95,overall)))
                masks[layer.identity]=adjust_mask(raw_mask,*settings['mask'])
                overall=min(99.0,(index+1)*100/total)
                self.events.put(('progress',(layer_label,100,overall)))
            return ('layer_review',masks,settings,document_id)
        self.run_job(worker,'Selezione dei soggetti di tutti i livelli visibili…')

    def start_selection_review(self,settings,start,end,every):
        indices=[i for i in chosen_frames(self.video_info['count'],start,end,every) if (i in self.video_enabled or i==settings.get('_single_frame')) and i not in self.video_deleted]
        if not indices: self.status.set('Nessun frame attivo da controllare.');return
        self.stash_video_frame();info=dict(self.video_info);self.video_stop.clear()
        def worker():
            masks={};total=len(indices);progress_callback=self.engine.progress_callback
            for position,index in enumerate(indices):
                if self.video_stop.is_set(): return ('review_cancelled',)
                frame_label=f'Frame {position+1}/{total} • {index}'
                overall=position*100/total
                self.events.put(('progress',(frame_label,0,overall,'Frame')))
                def report(percent,phase,_position=position,_label=frame_label):
                    try:current=max(0.0,min(100.0,float(percent)))
                    except (TypeError,ValueError):current=0.0
                    overall=min(99.0,(_position+0.9*current/100)/total*100)
                    self.events.put(('progress',(_label,current,overall,'Frame')))
                self.engine.progress_callback=report
                try:
                    with Image.open(Path(info['folder'])/f'frame_{index:08d}.png') as image:
                        raw=self.engine.predict(image.convert('RGBA'),'inspyrenet-onnx','Automatica')
                finally:self.engine.progress_callback=progress_callback
                overall=min(99.0,(position+0.95)/total*100)
                self.events.put(('progress',(f'{frame_label} • {localization.tr("Maschera")}',95,overall,'Frame')))
                masks[index]=adjust_mask(raw,*settings['mask'])
                overall=min(99.0,(position+1)*100/total)
                self.events.put(('progress',(frame_label,100,overall,'Frame')))
            return ('selection_review',masks,settings,start,end,every,info)
        self.run_job(worker,'Preparazione delle selezioni per il controllo…')

    def continue_automation(self):
        if self.busy: return
        if self.folder_review is not None:self.resume_image_folder();return
        if self.video_resume is not None: self.continue_video_batch();return
        if self.doc is None: return
        if self.layer_review_pending is None and self.review_pending is None:
            self.sync_independent_selection()
            try:
                settings=self.automation_parameters();settings['_continue_existing']=True
                if self.video_info is not None and self.video_is_overlay:
                    start=int(self.video_start.get());end=int(self.video_end.get());every=int(self.video_every.get())
                    indices=[i for i in chosen_frames(self.video_info['count'],start,end,every) if i in self.video_enabled and i not in self.video_deleted]
                    if not indices: raise ValueError('Nessun frame attivo da continuare.')
                    self.review_pending=(settings,start,end,every,dict(self.video_info),indices)
                else:
                    identities=[l.identity for l in self.doc.layers if l.visible]
                    if not identities: raise ValueError('Nessun livello attivo da continuare.')
                    self.layer_review_pending=(settings,id(self.doc),identities)
            except (ValueError,tk.TclError) as error: self.status.set(str(error));return
        if self.layer_review_pending is not None:
            settings,document_id,identities=self.layer_review_pending
            if id(self.doc)!=document_id: self.status.set('Il progetto è cambiato: avvia un nuovo controllo.');return
            self.sync_independent_selection();layers=[replace(l) for l in self.doc.layers if l.identity in identities];size=self.doc.size
            masks={l.identity:(self.selection_maps.get(l.identity) if self.independent_selection.get() else self.doc.selection) for l in layers}
            if any(m is None for m in masks.values()): self.status.set('Ogni livello deve avere una selezione da controllare.');return
            self.layer_review_pending=None;self.continue_button.configure(state='normal')
            def worker():
                results={}
                for layer in layers: results[layer.identity]=automate_layer(layer,size,self.engine,settings,prepared_mask=masks[layer.identity])[2]
                return ('layer_review_done',results,settings,document_id)
            self.run_job(worker,'Applicazione delle selezioni corrette ai livelli…');return
        if self.review_pending is None: return
        self.sync_independent_selection();settings,start,end,every,info,indices=self.review_pending
        if settings.get('_single_frame') and not self.video_is_overlay and self.doc is not None:
            self.selection_maps[f'video:{settings["_single_frame"]}']=self.doc.selection
        if self.video_info is None or self.video_info['folder']!=info['folder']:
            self.status.set('Il video è cambiato: avvia un nuovo controllo.');return
        indices=[i for i in indices if (i in self.video_enabled or i==settings.get('_single_frame')) and i not in self.video_deleted]
        if not indices: self.status.set('Nessun frame attivo da continuare.');return
        masks={}
        for index in indices:
            mask=self.selection_maps.get(f'video:{index}') if self.independent_selection.get() else self.doc.selection
            if mask is None: self.status.set(f'Manca la selezione del frame {index}.');return
            masks[index]=mask.copy()
        destination=filedialog.askdirectory(title='Esporta frame dopo controllo e ritaglio') if settings['export'] else str(cache_dir()/'video_work')
        if not destination: return
        info=dict(info);info['enabled']=indices;info['deleted']=[];self.video_stop.clear()
        sources=None
        if settings.get('_continue_existing'):
            self.stash_video_frame()
            sources={index:(path,project) for index,path,project in self.video_sources(indices,prefer_results=True,positioned=True)}
        self.review_pending=None;self.continue_button.configure(state='normal')
        self.run_job(lambda:('video_batch',process_frames(info,destination,self.engine,settings,start,end,every,self.video_stop,lambda message:self.events.put(('progress',message)),prepared_masks=masks,sources=sources)),'Continuazione con le selezioni corrette…')

    def set_automation_workflow(self,workflow):
        from copy import deepcopy
        self.automation_workflow=deepcopy(normalize_workflow({'workflow':workflow}))
        self.automation_step_order=[item['id'] for item in self.automation_workflow]
        self.automation_step_vars={item['id']:tk.BooleanVar(value=item.get('enabled',True)) for item in self.automation_workflow}
        self.automation_step_counts={item['id']:tk.StringVar(value=str(item.get('count',1))) for item in self.automation_workflow if item['action']=='delete'}
        self.automation_step_amounts={item['id']:tk.StringVar(value=str(item.get('amount',1.0))) for item in self.automation_workflow if item['action']=='feather'}
        self.automation_feather_strengths={item['id']:tk.StringVar(value=str(item.get('intensity',100))) for item in self.automation_workflow if item['action']=='feather'}
        self.automation_feather_sharpness={item['id']:tk.StringVar(value=str(item.get('sharpness',0))) for item in self.automation_workflow if item['action']=='feather'}
        cleanup=next((item for item in self.automation_workflow if item['action']=='repeat_cleanup'),None)
        if cleanup:
            self.automation_cleanup_count.set(str(cleanup.get('count',1)))
            self.automation_cleanup_expand.set(str(cleanup.get('amount',.6)))
            self.automation_cleanup_flatten.set(bool(cleanup.get('flatten',False)))
        self.sync_legacy_automation_steps()

    def sync_legacy_automation_steps(self):
        for action,var in self.automation_steps.items():
            var.set(action=='recognize' or any(
                item['action']==action and (self.automation_step_vars[item['id']].get() if item['id'] in self.automation_step_vars else item.get('enabled',True))
                for item in self.automation_workflow))

    def refresh_automation_steps(self):
        rows=self.automation_sequence_rows
        for child in rows.winfo_children():child.destroy()
        control_placed=False

        def add_review_controls():
            nonlocal control_placed
            if control_placed:return
            control_placed=True
            ttk.Checkbutton(rows,text='Controllo: pausa dopo tutte le selezioni',variable=self.automation_control).pack(anchor='w',pady=(4,2))
            self.continue_button=ttk.Button(rows,text='Continua dalle selezioni',command=self.continue_automation)
            self.continue_button.pack(fill='x',pady=(0,5))

        steps_by_id={item['id']:item for item in self.automation_workflow}
        for index,step_id in enumerate(self.automation_step_order):
            step=steps_by_id[step_id];action=step['action']
            line=ttk.Frame(rows);line.pack(fill='x',pady=2)
            ttk.Checkbutton(line,text=f'{index+1}. {STEP_LABELS[action]}',variable=self.automation_step_vars[step_id],state='disabled' if action=='recognize' else 'normal',command=self.sync_legacy_automation_steps).pack(side='left',anchor='w',fill='x',expand=True)
            if action=='delete':
                ttk.Label(line,text='Canc').pack(side='left',padx=(3,2))
                ttk.Spinbox(line,from_=1,to=100,textvariable=self.automation_step_counts[step_id],width=5).pack(side='left',padx=(0,3))
            elif action in ('expand','contract'):
                ttk.Spinbox(line,from_=0,to=200,increment=.1,textvariable=self.automation_expand,width=6).pack(side='left',padx=(3,2))
                ttk.Label(line,text='px').pack(side='left')
            elif action=='feather':
                options=ttk.Frame(rows);options.pack(fill='x',padx=12)
                ttk.Label(options,text='px').pack(side='left')
                ttk.Spinbox(options,from_=0,to=100,increment=.1,textvariable=self.automation_step_amounts[step_id],width=6).pack(side='left',padx=4)
                ttk.Label(options,text='Intensità (%)').pack(side='left')
                ttk.Spinbox(options,from_=1,to=100,textvariable=self.automation_feather_strengths[step_id],width=5).pack(side='left',padx=4)
                edge_row=ttk.Frame(rows);edge_row.pack(fill='x',padx=12)
                ttk.Label(edge_row,text='Nettezza bordo (%)').pack(side='left')
                ttk.Spinbox(edge_row,from_=0,to=100,textvariable=self.automation_feather_sharpness[step_id],width=5).pack(side='left',padx=4)
            can_move_up=index>1 and action!='recognize'
            can_move_down=index<len(self.automation_step_order)-1 and action!='recognize'
            ttk.Button(line,text='↑',width=2,command=lambda i=index:self.move_automation_step(i,-1),state='normal' if can_move_up else 'disabled').pack(side='left',padx=(4,1))
            ttk.Button(line,text='↓',width=2,command=lambda i=index:self.move_automation_step(i,1),state='normal' if can_move_down else 'disabled').pack(side='left',padx=1)
            ttk.Button(line,text='−',width=2,command=lambda i=index:self.remove_automation_step(i),state='disabled' if action=='recognize' else 'normal').pack(side='left',padx=(1,0))
            if action=='recognize':add_review_controls()
            elif action=='expand' or action=='contract':
                ttk.Checkbutton(rows,text='Appiattisci percentuali quando espandi/riduci',variable=self.selection_flatten).pack(anchor='w',padx=(18,0),pady=(0,3))
            elif action=='repeat_cleanup':
                ttk.Checkbutton(rows,text='Appiattisci selezione in questi cicli',variable=self.automation_cleanup_flatten).pack(anchor='w',padx=(18,0),pady=2)
                options=ttk.Frame(rows);options.pack(fill='x',padx=(18,0),pady=(0,3))
                ttk.Label(options,text='Espansione/ciclo').pack(side='left')
                ttk.Spinbox(options,from_=0,to=200,increment=.1,textvariable=self.automation_cleanup_expand,width=6).pack(side='left',padx=(3,8))
                ttk.Label(options,text='Cicli').pack(side='left')
                ttk.Spinbox(options,from_=1,to=100,textvariable=self.automation_cleanup_count,width=5).pack(side='left',padx=3)
                ttk.Label(rows,text='Ogni ciclo espande la selezione attuale e cancella una volta.',wraplength=275).pack(anchor='w',padx=(18,0),pady=(0,3))
        if not control_placed:add_review_controls()
        choices={STEP_LABELS[key]:key for key in STEP_KEYS if key!='recognize'}
        addrow=ttk.Frame(rows);addrow.pack(fill='x',pady=(6,2))
        ttk.Label(addrow,text='Aggiungi').pack(side='left',padx=(0,4))
        self.automation_add_step_combo=ttk.Combobox(addrow,textvariable=self.automation_add_step_key,values=list(choices),state='readonly',width=22)
        self.automation_add_step_combo.pack(side='left',fill='x',expand=True)
        ttk.Button(addrow,text='+',width=3,command=lambda mapping=choices:self.add_automation_step(mapping)).pack(side='left',padx=(4,0))
        positionrow=ttk.Frame(rows);positionrow.pack(fill='x',pady=(2,0))
        ttk.Label(positionrow,text='Inserisci alla posizione').pack(side='left')
        self.automation_add_position=tk.StringVar(value=str(len(self.automation_step_order)+1))
        ttk.Spinbox(positionrow,from_=2,to=max(2,len(self.automation_step_order)+1),textvariable=self.automation_add_position,width=5).pack(side='left',padx=5)

    def add_automation_step(self,choices):
        action=choices.get(self.automation_add_step_key.get())
        if action is None:return
        used={item['id'] for item in self.automation_workflow};number=1;identifier=f'{action}_{number}'
        while identifier in used:number+=1;identifier=f'{action}_{number}'
        item={'id':identifier,'action':action,'enabled':True}
        if action=='delete':item['count']=1
        elif action=='feather':item['amount']=1.0
        elif action=='repeat_cleanup':item.update(count=1,amount=.6,flatten=False)
        try:position=max(2,min(len(self.automation_step_order)+1,int(self.automation_add_position.get())))
        except ValueError:position=len(self.automation_step_order)+1
        insertion=position-1
        self.automation_workflow.insert(insertion,item);self.automation_step_order.insert(insertion,identifier)
        self.automation_step_vars[identifier]=tk.BooleanVar(value=True)
        if action=='delete':self.automation_step_counts[identifier]=tk.StringVar(value='1')
        if action=='feather':
            self.automation_step_amounts[identifier]=tk.StringVar(value='1.0')
            self.automation_feather_strengths[identifier]=tk.StringVar(value='100')
            self.automation_feather_sharpness[identifier]=tk.StringVar(value='0')
        self.automation_add_step_key.set('');self.sync_legacy_automation_steps();self.refresh_automation_steps()

    def remove_automation_step(self,index):
        if not 0<=index<len(self.automation_step_order):return
        step_id=self.automation_step_order[index]
        if step_id=='recognize':return
        self.automation_step_order.pop(index);self.automation_workflow=[item for item in self.automation_workflow if item['id']!=step_id]
        self.automation_step_vars.pop(step_id,None);self.automation_step_counts.pop(step_id,None);self.automation_step_amounts.pop(step_id,None)
        self.automation_feather_strengths.pop(step_id,None)
        self.automation_feather_sharpness.pop(step_id,None)
        self.sync_legacy_automation_steps();self.refresh_automation_steps()

    def move_automation_step(self,index,direction):
        self.automation_step_order=move_step(self.automation_step_order,index,direction)
        by_id={item['id']:item for item in self.automation_workflow}
        self.automation_workflow=[by_id[step_id] for step_id in self.automation_step_order]
        self.refresh_automation_steps()

    def automation_parameters(self):
        import math
        expand=float(self.automation_expand.get().replace(',','.'))
        if not math.isfinite(expand) or not 0<=expand<=200: raise ValueError('Espansione da 0 a 200 pixel.')
        low,high,edge,feather,width,transparency=self.params()
        if not (0<=low<high<=255 and -5<=edge<=5 and 0<=feather<=3 and 0<=width<=20 and 0<=transparency<=100): raise ValueError('Parametri della maschera non validi.')
        cleanup_count,cleanup_expand=cleanup_parameters(dict(cleanup_count=self.automation_cleanup_count.get(),cleanup_expand=self.automation_cleanup_expand.get()))
        workflow=[]
        for item in self.automation_workflow:
            current=dict(item,enabled=self.automation_step_vars[item['id']].get())
            if item['action']=='delete':
                count=int(self.automation_step_counts[item['id']].get())
                if not 1<=count<=100:raise ValueError('Numero Canc: da 1 a 100 per passaggio.')
                current['count']=count
            elif item['action']=='feather':
                amount=float(self.automation_step_amounts[item['id']].get().replace(',','.'))
                if not math.isfinite(amount) or not 0<=amount<=100:raise ValueError('Sfumatura: da 0 a 100 pixel.')
                current['amount']=amount
                intensity=int(self.automation_feather_strengths[item['id']].get())
                if not 1<=intensity<=100:raise ValueError('Intensità sfumatura da 1 a 100%.')
                current['intensity']=intensity
                sharpness=int(self.automation_feather_sharpness[item['id']].get())
                if not 0<=sharpness<=100:raise ValueError('Nettezza bordo da 0 a 100%.')
                current['sharpness']=sharpness
            elif item['action']=='repeat_cleanup':current.update(count=cleanup_count,amount=cleanup_expand,flatten=self.automation_cleanup_flatten.get())
            workflow.append(current)
        steps={key:any(item['action']==key and item['enabled'] for item in workflow) for key in STEP_KEYS}
        delete_counts=[item['count'] for item in workflow if item['action']=='delete']
        return dict(cleanup_flatten=self.automation_cleanup_flatten.get(),cleanup_count=cleanup_count,cleanup_expand=cleanup_expand,selection_flatten=self.selection_flatten.get(),independent_selection=self.independent_selection.get(),control=self.automation_control.get(),crop_content=self.automation_crop.get(),export=self.automation_export.get(),version=6,model='inspyrenet-onnx',first_count=delete_counts[0] if delete_counts else 3,second_count=delete_counts[1] if len(delete_counts)>1 else 1,expand=expand,steps=steps,workflow=workflow,step_order=[item['id'] for item in workflow],mask=list(self.params()),clean=self.clean.get())

    def reset_automation(self):
        if self.busy:return
        self.apply_automation_preset(default_preset());self.preset_selected.set('Default');self.preset_name.set('');self.preset_note.set('Caricato: Default');self.refresh_preset_delete_state()
        self.remember_preferred_preset()

    def save_automation_config(self):
        try:
            config=self.automation_parameters()
            user_config_path('automation_config.json',legacy_path=ROOT/'automation_config.json').write_text(
                json.dumps(config,ensure_ascii=False,indent=2),encoding='utf-8')
            self.status.set('Configurazione automazione salvata per i prossimi avvii.')
        except Exception as error: self.status.set(str(error))

    def run_automation(self):
        if self.doc is None or self.busy: return
        if self.doc is self.folder_document:
            self.run_image_folder();return
        if self.video_info is not None and (self.automation_crop.get() or self.automation_control.get()):
            self.run_video_automation();return
        if not any(var.get() for var in self.automation_steps.values()) and not self.automation_crop.get():
            if self.automation_export.get():
                self.export_active_frames() if self.video_info else self.export()
            else: self.status.set('Nessun passaggio attivo: documento invariato.')
            return
        try: settings=self.automation_parameters()
        except (ValueError,tk.TclError) as error: self.status.set(str(error));return
        if settings['control'] and settings['steps'].get('recognize',True):
            self.start_layer_review(settings);return
        layer=replace(self.doc.layer);size=self.doc.size;initial_selection=self.doc.selection.copy() if self.doc.selection is not None else None
        def worker():
            raw_mask,selected,pixels,count=automate_layer(layer,size,self.engine,settings,initial_selection)
            steps=settings['steps']
            return ('automation',raw_mask,selected,pixels,layer.identity,count,steps.get('delete',False) or steps.get('repeat_cleanup',False),settings['export'],settings['crop_content'])
        self.run_job(worker,'Automazione InSPyReNet: prima cancellazione → selezione dal livello → bordo → seconda cancellazione…')

    def recognize(self):
        if self.doc is None or self.busy: return
        self.keep_ai_preview_before_action()
        image=self.doc.render_layer();model=MODELS[self.model.get()];side=self.side.get();identity=self.doc.layer.identity
        rollback=self.capture_ai_preview_state()
        self.run_job(lambda:('ai',self.engine.predict(image,model,side),identity,rollback),'Riconoscimento del livello attivo… Questa operazione crea la selezione, senza cancellare pixel.')

    def crop_automation_document(self,maps,owner):
        old=self.doc.size
        box=self.doc.composite().getchannel('A').getbbox()
        if not box:return 'Ritaglio: nessun pixel visibile; tela conservata.'
        if box==(0,0,*old):return 'Ritaglio: il contenuto visibile raggiunge già i bordi della tela.'
        self.doc.crop(box,checkpoint=False)
        self.selection_maps={identity:(mask.crop(box) if mask is not None else None) for identity,mask in self.selection_maps.items()}
        self.doc.selection_maps=self.selection_maps
        stack=getattr(self,'canvas_resize_undo_stack',[])
        stack.append((id(self.doc),id(self.doc.history[-1]),maps,owner));self.canvas_resize_undo_stack=stack[-12:]
        self.ai_mask=self.ai_layer=None;self.crop_rect=None
        return f'Ritaglio: {old[0]} × {old[1]} → {self.doc.size[0]} × {self.doc.size[1]} px.'

    def remove_background(self):
        if self.doc is None or self.busy: return
        if self.doc.layer.lock_pixels or self.doc.layer.lock_alpha:
            self.status.set(localization.tr('Il livello attivo è bloccato.'));return
        if self.ai_mask is None or self.ai_layer!=self.doc.layer.identity:
            self.status.set('Prima premi Riconosci soggetto sul livello attivo.');return
        mask=self.adjusted_ai();image=self.doc.render_layer();clean=self.clean.get()
        self.run_job(lambda:('apply',mask,compose(image,mask,True)[0] if clean else None),
                     'Cancellazione dello sfondo dai pixel del livello…')

    def poll(self):
        self.poll_id=None
        try:
            kind,value=self.events.get_nowait()
            if kind=='folder_progress':
                position,total,name=value;self.folder_label.set(f'{position}/{total} • {name}')
                percent=round(position*100/max(1,total));self.update_operation_progress(self.folder_label.get(),percent)
                self.status.set('Scontorno immagini: '+self.folder_label.get())
                self.schedule_poll(10);return
            if kind=='ai_progress':
                percent,label=value
                self.update_operation_progress(f'{label} · fase IA',percent)
                self.schedule_poll(10);return
            if kind=='progress':
                if isinstance(value,(tuple,list)) and value:
                    label=value[0];percent=value[1] if len(value)>1 else None
                    if len(value)>2:
                        item_caption=value[3] if len(value)>3 else 'Livello'
                        self.update_dual_operation_progress(label,percent,value[2],item_caption)
                        self.schedule_poll(16 if self.busy else 100);return
                else:label=value;percent=None
                self.update_operation_progress(label,percent)
                self.status.set(str(label));self.schedule_poll(16 if self.busy else 100);return
            self.busy=False
            if self.commandbar_total_progress_visible:
                self.phase_progress.stop();self.phase_progress.configure(mode='determinate')
                self.phase_progress['value']=100 if kind!='error' else 0
                caption=localization.tr(self.commandbar_progress_item_caption)
                self.progress_text.set(f'{caption}: 100%' if kind!='error' else 'ERR')
                if kind!='error':
                    self.commandbar_total_progress['value']=100
                    self.total_progress_text.set(f'{localization.tr("Totale")}: 100%')
            else:
                self.phase_progress['value']=100 if kind!='error' else 0
                self.progress_text.set('100%' if kind!='error' else 'ERR')
            if self.progress_hide_after is not None:
                try:self.root.after_cancel(self.progress_hide_after)
                except tk.TclError:pass
            self.progress_hide_after=self.root.after(2200,self.hide_commandbar_progress)
            for button in self.buttons: button.configure(state='normal')
            self.preset_combo.configure(state='readonly');self.refresh_preset_delete_state()
            self.lasso_preset_combo.configure(state='readonly');self.refresh_lasso_preset_delete()
            if kind=='error':
                self.document_tabs.job_failed()
                if isinstance(value,VideoBatchInterrupted):self.video_resume=value.context
                if isinstance(value,ImageBatchInterrupted):self.folder_interrupted(value)
                self.status.set(str(value))
                if isinstance(value,MissingComponentError):
                    self.open_component_manager(value.component_id)
                else:
                    messagebox.showerror('Operazione non completata',str(value),parent=self.root)
            elif value[0]=='transform_apply':
                _,state_id,document_id,revision,identity,snapshot,candidate,selected,_bounds=value
                self.finish_free_transform_apply(state_id,document_id,revision,identity,
                                                 snapshot,candidate,selected)
            elif value[0]=='transform_apply_failed':
                _,state_id,error=value
                state=getattr(self,'free_transform_state',None)
                if state is not None and id(state)==state_id:
                    state['applying']=False
                    try:state['window'].attributes('-disabled',False)
                    except (AttributeError,tk.TclError):pass
                self.status.set(f'Trasformazione non completata: {error}')
                messagebox.showerror('Trasformazione non completata',str(error),parent=self.root)
            elif value[0]=='document_load':
                try:
                    self.document_tabs.prepare_async_load()
                    self._finish_document_load(*value[1:])
                except Exception as error:
                    self.doc=None;self.document_tabs.job_failed(discard_pending=True);self.status.set(str(error))
                    messagebox.showerror('Apertura',str(error),parent=self.root)
            elif value[0]=='image_batch':self.show_folder_result(value[1])
            elif value[0]=='image_export':
                self.folder_label.set(f'{value[2]} PNG esportati in {value[1]}');self.status.set(self.folder_label.get())
            elif value[0]=='dropped_layers':
                _,document_id,base_revision,insert_index,layers,composite,composition_error=value
                if self.doc is not None and id(self.doc)==document_id and layers:
                    can_use_precomputed=(composite is not None and self.doc.composition_revision==base_revision and
                                         self.doc.active+1==insert_index)
                    identities=self.doc.add_layers(layers)
                    if can_use_precomputed:
                        self.cached_document=composite
                        self.cached_revision=(document_id,self.doc.composition_revision)
                    else:self.cached_revision=None
                    self.selection_maps.update({identity:None for identity in identities})
                    self.doc.selection_maps=self.selection_maps
                    self.selection_owner=(id(self.doc),self.doc.layer.identity)
                    self.selected_layer_ids={self.doc.layer.identity};self.layers_deselected=False
                    self.ai_mask=self.ai_layer=None;self.preview_ai.set(False);self.auto_selection=False;self.lasso_points=[]
                    self.refresh_layers();self.render()
                    message=f'Aggiunte {len(layers)} immagini come livelli centrati sulla tela.'
                    if composition_error:message+=f' Composizione finale di recupero: {composition_error}'
                    self.status.set(message)
            elif value[0]=='move_composite':
                _,document_id,revision,pixels,error=value
                self.move_preview_active=False;self.moving_screen_cache=None;self.moving_viewport_group_cache=None;self.moving_layer_cache=None;self.moving_selected_source=None
                self.moving_preview_approximate=False;self.clear_composition_damage()
                if self.doc is not None and id(self.doc)==document_id and self.doc.composition_revision==revision:
                    if error is None:
                        self.cached_document=pixels;self.cached_revision=(document_id,revision)
                        self.status.set('Spostamento completato.')
                    else:
                        try:
                            self.cached_document=self.composite_moving_layer(approximate=False)
                            self.cached_revision=(document_id,revision)
                            self.status.set(f'Spostamento completato con composizione di recupero: {error}')
                        except Exception as fallback_error:
                            self.cached_revision=None
                            self.status.set(f'Anteprima pronta; composizione finale non riuscita: {fallback_error}')
                else:
                    self.cached_revision=None
                self.schedule()
            elif value[0]=='video_import':
                self.document_tabs.prepare_async_load()
                info=value[1]
                if info.get('source'):self.path=Path(info['source'])
                if info['count']:
                    self.video_resume=None;self.video_info=info;self.video_results={};self.video_current=None;self.video_selection_anchor=None;self.video_document=None
                    self.video_enabled=set(range(1,info['count']+1));self.video_deleted=set();self.video_history=[];self.video_offsets={};self.video_overlay.set(True)
                    self.video_start.set('1');self.video_end.set(str(info['count']));self.video_list.delete(0,'end')
                    self.refresh_video_list()
                    self.video_label.set(f'{Path(info["source"]).name} • {info["count"]} frame • {info["fps"]:.2f} fps'+(' • lettura interrotta' if info['cancelled'] else ''))
                    self.video_current=1;self.refresh_video_overlay()
                else:
                    self.status.set('Nessun frame letto: importazione interrotta.')
                    self.document_tabs.finish_empty_load()
            elif value[0]=='layer_review':
                _,masks,settings,document_id=value
                if id(self.doc)==document_id:
                    self.selection_maps.update(masks);self.layer_review_pending=(settings,document_id,list(masks))
                    self.selection_owner=(document_id,self.doc.layer.identity);self.doc.selection=masks.get(self.doc.layer.identity)
                    self.auto_selection=False;self.preview_ai.set(False);self.continue_button.configure(state='normal');self.render()
                    self.status.set('Controllo: tutti i soggetti selezionati. Correggi le selezioni dei livelli e premi Continua.')
            elif value[0]=='layer_review_done':
                _,results,settings,document_id=value
                if id(self.doc)==document_id:
                    maps=dict(self.selection_maps);owner=self.selection_owner
                    skipped=[layer.name for layer in self.doc.layers
                             if layer.identity in results and (layer.lock_pixels or layer.lock_alpha)]
                    self.doc.checkpoint()
                    for layer in self.doc.layers:
                        if layer.identity in results and not (layer.lock_pixels or layer.lock_alpha):layer.pixels=results[layer.identity]
                    self.doc.changed()
                    if settings.get('crop_content'):
                        self.status.set(self.crop_automation_document(maps,owner))
                    self.refresh_layers();self.fit()
                    if skipped:self.status.set(localization.tr(f'{len(skipped)} livelli bloccati esclusi dall’automazione.'))
                    if settings['export']: self.export()
            elif value[0]=='review_cancelled':
                self.status.set('Preparazione selezioni interrotta; pixel invariati.')
            elif value[0]=='selection_review':
                _,masks,settings,start,end,every,info=value
                if settings.get('_single_frame'):
                    index=settings['_single_frame'];self.review_pending=(settings,start,end,every,info,[index])
                    self.video_overlay.set(False);self.video_processed.set(False);self.load_video_frame(index)
                    self.selection_maps[f'video:{index}']=masks[index]
                    self.doc.selection=masks[index];self.selection_maps[self.doc.layer.identity]=masks[index];self.selection_owner=(id(self.doc),self.doc.layer.identity)
                    self.auto_selection=False;self.preview_ai.set(False);self.render()
                    self.status.set(f'Controllo del solo frame {index}: correggi la selezione e premi Continua dalle selezioni.')
                else:
                    self.review_pending=(settings,start,end,every,info,list(masks));self.selection_maps={f'video:{i}':m for i,m in masks.items()}
                    self.video_enabled=set(masks);self.video_processed.set(False);self.video_current=next(iter(masks));self.selection_owner=None
                    self.refresh_video_list();self.video_overlay.set(True);self.refresh_video_overlay()
                    self.continue_button.configure(state='normal');self.status.set('Controllo: correggi le selezioni dei frame, poi premi Continua automazione.')
            elif value[0]=='video_overlay_incremental':
                existing=value[2]
                for layer in value[1].layers:
                    if layer.identity.startswith('video:'): existing[int(layer.identity.split(':')[1])]=layer
                for index,layer in existing.items(): layer.visible=index in self.video_enabled
                self.apply_cached_video_layers(existing)
            elif value[0]=='video_overlay':
                self.doc=value[1]
                if self.review_pending is not None:
                    self.selection_owner=(id(self.doc),f'video:{self.video_current}');self.doc.selection=self.selection_maps.get(f'video:{self.video_current}')
                self.video_document=None;self.video_is_overlay=True;self.ai_mask=self.ai_layer=None;self.preview_ai.set(False);self.auto_selection=False;self.crop_rect=None
                self.layers_deselected=False;self.selected_layer_ids=set()
                current_video_layer=None
                for n,layer in enumerate(self.doc.layers):
                    if layer.identity==f'video:{self.video_current}':
                        self.doc.active=n;self.selected_layer_ids={layer.identity};current_video_layer=layer;break
                if self.review_pending is None and current_video_layer is not None:
                    self.selection_owner=(id(self.doc),current_video_layer.identity)
                    self.doc.selection=self.selection_maps.get(current_video_layer.identity)
                if self.only_selected.get():
                    self.selected_layer_ids={f'video:{self.video_rows[row]}' for row in self.video_list.curselection()};self.layers_deselected=not bool(self.selected_layer_ids)
                for layer in self.doc.layers:
                    if layer.identity.startswith('video:'): layer.visible=int(layer.identity.split(':')[1]) in self.video_enabled
                self.refresh_layers();self.fit()
            elif value[0]=='video_export':
                self.status.set(f'{len(value[2])} frame esportati in {value[1]}');messagebox.showinfo('Frame esportati',str(value[1]))
            elif value[0]=='gif_export':
                self.status.set(f'{value[2]} frame esportati in {value[1]}');messagebox.showinfo(localization.tr('GIF esportata'),str(value[1]))
            elif value[0]=='video_crop':
                self.video_checkpoint();self.overlay_saved_key=(id(self.doc),self.doc.revision) if self.doc is not None else None
                self.video_results.update(value[1]);self.video_processed.set(True);self.crop_rect=None
                if value[1]:
                    self.video_info['size']=list(Image.open(next(iter(value[1].values()))).size)
                    for index in value[1]: self.video_offsets[index]=(0,0)
                self.refresh_video_overlay()
                self.status.set(f'Ritagliati {len(value[1])} frame attivi. Ctrl+Z ripristina i riferimenti precedenti.')
            elif value[0]=='video_batch':
                result=value[1];self.video_resume=result.get('resume_context')
                if result.get('single_frame'):self.apply_single_frame_result(result)
                else:
                    # The displayed document still contains the pre-job pixels. Never stash it over new results.
                    self.overlay_saved_key=(id(self.doc),self.doc.revision) if self.doc is not None else None
                    self.video_results.update({index:str(Path(result['folder'])/f'frame_{index:08d}.png') for index in result['indices']})
                    self.video_processed.set(True)
                    if result['indices']:
                        with Image.open(self.video_results[result['indices'][0]]) as output: self.video_info['size']=list(output.size)
                        for index in result['indices']: self.video_offsets[index]=(0,0)
                    if result.get('size'):
                        self.video_info['size']=result['size']
                        for index in result['indices']: self.video_offsets[index]=(0,0)
                    if result['indices']: self.video_enabled=set(result['indices']);self.refresh_video_list()
                    if result['indices']:
                        if self.video_overlay.get(): self.video_current=result['indices'][0];self.refresh_video_overlay()
                        else: self.load_video_frame(result['indices'][0])
                    self.status.set(f'{len(result["indices"])} frame elaborati'+(' • interrotto' if result['cancelled'] else '')+' • '+result['folder'])
                    if result.get('export',False): messagebox.showinfo('Frame esportati',str(result['folder']))
                    else: self.status.set(f'{len(result["indices"])} frame elaborati nel lavoro. Esporta quando vuoi.')
            elif value[0]=='ai':
                _,self.ai_mask,self.ai_layer,self.ai_preview_rollback=value
                self.preview_ai.set(True);self.auto_selection=True;self.view.set('Selezione')
                self.select_panel('IA');self.render()
                self.status.set('ANTEPRIMA IA attiva: annulla, cancella realmente lo sfondo oppure mantieni la selezione dal riquadro evidenziato.')
            elif value[0]=='automation':
                _,mask,selected,pixels,identity,count,deleted,export_result,crop_content=value
                if self.doc.layer.identity==identity:
                    if self.doc.layer.lock_pixels or self.doc.layer.lock_alpha:
                        self.status.set(localization.tr('Il livello attivo è bloccato; automazione interrotta senza modificare i pixel.'))
                        self.refresh_layers();self.render();return
                    maps=dict(self.selection_maps);owner=self.selection_owner
                    self.doc.checkpoint();self.doc.layer.pixels=pixels;self.doc.selection=selected;self.doc.changed()
                    if self.independent_selection.get():self.selection_maps[identity]=selected
                    self.ai_mask=mask;self.ai_layer=identity;self.preview_ai.set(False);self.auto_selection=False;self.lasso_points=[]
                    crop_message=self.crop_automation_document(maps,owner) if crop_content else ''
                    self.refresh_layers();self.fit() if crop_content else self.render()
                    self.status.set(f'Automazione completata: {count:,} pixel modificati. Ctrl+Z annulla tutta la sequenza.' if deleted else 'Automazione completata: selezione pronta, pixel invariati.')
                    if crop_message:self.status.set(self.status.get()+' '+crop_message)
                    if export_result: self.export()
            elif value[0]=='content_sampling_ready':
                _,sample_image,target_image,selection,identity=value
                if self.doc is not None and self.doc.layer.identity==identity:
                    self.content_sampling_dialog(identity,sample_image,selection,target_image)
            elif value[0]=='content_fill':
                if self.doc.layer.identity==value[2]:
                    if self.doc.layer.lock_pixels or self.doc.layer.lock_alpha:
                        self.status.set(localization.tr('Il livello attivo è bloccato.'));self.render();return
                    self.doc.checkpoint();self.doc.layer.pixels=value[1];self.doc.changed();self.preview_ai.set(False);self.refresh_layers();self.render()
                    self.status.set('Contenuto ricostruito nella selezione. Ctrl+Z annulla.')
            elif value[0]=='apply':
                self.doc.apply_mask(value[1],value[2]);self.preview_ai.set(False);self.auto_selection=False;self.ai_preview_rollback=None
                self.refresh_layers();self.render();self.status.set('Sfondo cancellato realmente dal livello. PNG trasparente salva esattamente questi pixel.')
            elif value[0]=='project_saved':
                closing=self.document_tabs.mark_saved(value[1],value[2],value[3])
                if not closing:self.status.set('Progetto salvato: '+str(value[1]));messagebox.showinfo('Salvato',str(value[1]))
            else:
                self.status.set('Salvato: '+str(value[1]));messagebox.showinfo('Salvato',str(value[1]))
            self.document_tabs.schedule();self.root.after_idle(self.document_tabs.process_queue)
        except queue.Empty: pass
        self.schedule_poll(16 if self.busy else 100)

    def puppet_apply_guard(self,operation):
        if getattr(self,'puppet_apply_lock',None) is None:return False
        self.status.set(f'Applica Marionetta è in corso: potrai {operation} al termine oppure dopo averlo annullato.')
        return True

    def save_project(self):
        if self.puppet_apply_guard('salvare il progetto'):return False
        if self.doc is None or self.busy or not self.finish_selection(): return False
        path=filedialog.asksaveasfilename(title='Salva progetto AutomAzioneHC',defaultextension=PROJECT_EXTENSION,
                                        initialfile=(self.path.stem if self.path else 'progetto')+PROJECT_EXTENSION,
                                        filetypes=[('Progetto AutomAzioneHC','*.aahc'),('Progetto precedente Scontorno Studio','*.scontorno')])
        if path:
            self.stash_video_frame()
            settings={'modello':self.model.get(),'automation':self.automation_parameters()}
            state=None if self.video_info is None else dict(offsets=dict(self.video_offsets),info=dict(self.video_info),results=dict(self.video_results),enabled=sorted(self.video_enabled),deleted=sorted(self.video_deleted),current=self.video_current,processed=self.video_processed.get(),overlay=self.video_overlay.get(),mode=getattr(self,'video_mode','original'),start=self.video_start.get(),end=self.video_end.get(),every=self.video_every.get())
            self.sync_independent_selection();valid_layers={layer.identity for layer in self.doc.layers}
            self.doc.selection_maps={k:v for k,v in self.selection_maps.items() if v is not None and k in valid_layers}
            document=self.doc
            revision=document.revision
            snapshot=Document.__new__(Document);snapshot.__dict__=dict(document.__dict__)
            snapshot.layers=[replace(layer) for layer in document.layers]
            snapshot.selection_maps=dict(document.selection_maps)
            history_data=self.edit_history.export_data()
            def save():
                save_session(snapshot,path,settings,state,history_data)
                return ('project_saved',Path(path),id(document),revision)
            self.run_job(save, 'Salvataggio progetto e sessione video…')
            return True
        return False

    def export(self):
        if self.puppet_apply_guard('esportare i livelli'):return False
        if self.doc is None or self.busy:return False
        mode=self.export_format.get()
        if mode not in EXPORT_FORMATS:
            messagebox.showerror(localization.tr('Esportazione'),localization.tr('Formato di esportazione non supportato.'),parent=self.root)
            return False
        animation=mode=='GIF' and self.video_info is not None
        indices=sorted(self.video_enabled-self.video_deleted) if animation else []
        if animation and not indices:
            self.status.set(localization.tr('Nessun frame attivo da esportare.'));return False
        if animation:self.stash_video_frame()
        sources=self.video_sources(indices,prefer_results=True,positioned=True) if animation else []
        layer_count=len(self.doc.layers)
        visible_layers=sum(1 for layer in self.doc.layers if layer.visible)
        warning=export_warning(mode,layers=layer_count,visible_layers=visible_layers,
                               video_frames=len(indices) if animation else (len(self.video_rows) if self.video_info else 1),
                               translate=localization.tr)
        if warning and not messagebox.askyesno(localization.tr('Esportazione'),warning+'\n\n'+
                localization.tr('Vuoi continuare?'),parent=self.root):return False
        extension,format_name=EXPORT_FORMATS[mode]
        title=localization.tr('Esporta la sequenza GIF attiva') if animation else localization.tr('Esporta immagine')
        filetypes={'PNG trasparente':[('PNG','*.png')],
                   'PNG su bianco':[('PNG','*.png')],
                   'JPEG su bianco':[('JPEG','*.jpg *.jpeg')],
                   'TIFF':[('TIFF','*.tif *.tiff')],
                   'WebP':[('WebP','*.webp')],
                   'GIF':[('GIF','*.gif')],
                   'BMP':[('BMP','*.bmp')],
                   'PDF':[('PDF','*.pdf')]}[mode]
        path=filedialog.asksaveasfilename(title=title,defaultextension=extension,
                initialfile=(self.path.stem if self.path else 'immagine')+'_modificata'+extension,
                filetypes=filetypes)
        if not path:return False
        if animation:
            fps=max(.1,float(self.video_info.get('fps') or 10.0));duration=max(10,round(1000/fps))
            def frames():
                for position,(index,source,project) in enumerate(sources,1):
                    self.events.put(('progress',f'GIF: frame {position}/{len(sources)}…'))
                    if project is not None and Path(project).exists():
                        yield Document.load(project)[0].composite()
                    else:
                        with Image.open(source) as image:yield image.convert('RGBA')
            def task():
                count=save_gif_animation(frames(),path,duration_ms=duration)
                return ('gif_export',Path(path),count)
            self.run_job(task,localization.tr('Esportazione GIF animata…'))
            return True
        pixels=self.doc.composite()
        def task():
            save_export(pixels,path,mode)
            return ('saved',Path(path))
        self.run_job(task,localization.tr('Esportazione dei pixel reali dei livelli visibili…'))
        return True

    def fit(self): self.zoom=1.;self.recenter=True;self.render()
    def actual_pixels(self):
        if self.doc is None: return
        base=min(max(1,self.canvas.winfo_width())/self.doc.size[0],max(1,self.canvas.winfo_height())/self.doc.size[1])
        self.zoom=1/base;self.recenter=True;self.render()

    def preview_pixels(self):
        if not (self.preview_ai.get() and self.ai_mask is not None and
                self.ai_layer==self.doc.layer.identity):
            return self.doc.composite()
        key=(id(self.doc),self.doc.composition_revision,self.doc.active,id(self.ai_mask),self.params(),self.clean.get())
        if self.ai_preview_cache is not None and self.ai_preview_cache[0]==key: return self.ai_preview_cache[1]
        # Temporary cutout of the active layer; the document remains unchanged.
        candidate=compose(self.doc.render_layer(),self.adjusted_ai(),self.clean.get())[0]
        if self.doc._has_advanced_layers():
            snapshot=self.doc.snapshot_for_composition()
            snapshot.layers[self.doc.active]=replace(self.doc.layer,pixels=candidate)
            pixels=snapshot.composite()
            self.ai_preview_cache=(key,pixels)
            return pixels
        pixels=Image.new('RGBA',self.doc.size,(0,0,0,0))
        for layer in self.doc.layers:
            if not layer.visible: continue
            if layer is self.doc.layer: pixels.alpha_composite(self.doc.display_pixels(layer,candidate))
            else: pixels.alpha_composite(self.doc.display_pixels(layer),dest=(layer.x,layer.y))
        self.ai_preview_cache=(key,pixels)
        return pixels

    def composite_moving_layer(self,approximate=True):
        if self.doc._has_advanced_layers():return self.doc.composite()
        selected=set(self.selected_layer_indices())
        visible=[(index,layer) for index,layer in enumerate(self.doc.layers) if layer.visible]
        first=next((position for position,(index,_) in enumerate(visible) if index in selected),None)
        if first is None or any(index not in selected for index,_ in visible[first:]):return self.doc.composite()
        others=[layer for _,layer in visible[:first]]
        moving=[layer for _,layer in visible[first:] if layer.opacity]
        if not moving:return self.doc.composite()
        move_x=min(layer.x for layer in moving);move_y=min(layer.y for layer in moving)
        group_width=max(layer.x+layer.pixels.width for layer in moving)-move_x
        group_height=max(layer.y+layer.pixels.height for layer in moving)-move_y
        group_key=tuple((layer.identity,id(layer.pixels),layer.opacity,layer.x-move_x,layer.y-move_y) for layer in moving)
        key=(id(self.doc),self.doc.size,
             tuple((layer.identity,id(layer.pixels),layer.x,layer.y,layer.opacity) for layer in others),
             group_key,approximate)
        cache=getattr(self,'moving_layer_cache',None)
        if cache is None or cache[0]!=key:
            background=Image.new('RGBA',self.doc.size)
            for layer in others:
                if layer.opacity:background.alpha_composite(self.doc.display_pixels(layer),dest=(layer.x,layer.y))
            group=None;sources=None
            if approximate and group_width>0 and group_height>0 and group_width*group_height<=self.doc.size[0]*self.doc.size[1]*2:
                group=Image.new('RGBA',(group_width,group_height))
                for layer in moving:
                    group.alpha_composite(self.doc.display_pixels(layer),dest=(layer.x-move_x,layer.y-move_y))
            else:
                sources=tuple((self.doc.display_pixels(layer),layer.x-move_x,layer.y-move_y) for layer in moving)
            cache=(key,background,group,sources);self.moving_layer_cache=cache
        result=cache[1].copy()
        if cache[2] is not None:
            result.alpha_composite(cache[2],dest=(move_x,move_y))
            if approximate and len(moving)>1:self.moving_preview_approximate=True
        else:
            for pixels,x,y in cache[3]:result.alpha_composite(pixels,dest=(move_x+x,move_y+y))
        return result

    def composite_moving_layer_display(self,box,shown_size,scale):
        """Build a screen-resolution drag preview and reuse its fixed stack between motions."""
        if self.doc._has_advanced_layers():
            composite=self.doc.composite()
            tile=composite.crop(box)
            if tile.size!=shown_size:tile=tile.resize(shown_size,Image.Resampling.NEAREST)
            return tile
        only_selected=self.only_selected.get()
        if only_selected:
            moving=[layer for layer in self.doc.layers if layer.identity in self.selected_layer_ids and layer.opacity]
            prefix=[]
            ordered=[];mode='group'
        else:
            selected=set(self.selected_layer_indices())
            visible=[(index,layer) for index,layer in enumerate(self.doc.layers) if layer.visible]
            first=next((position for position,(index,_) in enumerate(visible) if index in selected),None)
            if first is None:return None
            if any(index not in selected for index,_ in visible[first:]):
                mode='stack';prefix=[];moving=[layer for index,layer in visible if index in selected and layer.opacity]
                ordered=[(layer,index in selected) for index,layer in visible if layer.opacity]
            else:
                mode='suffix';prefix=[layer for _,layer in visible[:first] if layer.opacity]
                moving=[layer for _,layer in visible[first:] if layer.opacity];ordered=[]
        if scale>=1:
            return self.composite_moving_layer_viewport(box,shown_size,scale,mode,prefix,moving,ordered)
        move_x=min((layer.x for layer in moving),default=0)
        move_y=min((layer.y for layer in moving),default=0)
        moving_signature=tuple((layer.identity,id(layer.pixels),layer.opacity,
                               round((layer.x-move_x)*scale),round((layer.y-move_y)*scale)) for layer in moving)
        prefix_signature=tuple((layer.identity,id(layer.pixels),layer.opacity,layer.x,layer.y) for layer in prefix)
        stack_signature=tuple((layer.identity,id(layer.pixels),layer.opacity,is_moving,
                               (round((layer.x-move_x)*scale),round((layer.y-move_y)*scale)) if is_moving else (layer.x,layer.y))
                              for layer,is_moving in ordered)
        key=(id(self.doc),self.doc.size,box,shown_size,round(scale,8),only_selected,mode,prefix_signature,moving_signature,stack_signature)
        cache=getattr(self,'moving_screen_cache',None)
        if cache is None or cache[0]!=key:
            sources=(prefix+moving) if mode!='stack' else [layer for layer,_ in ordered]
            proxy_sizes=[(max(1,round(layer.pixels.width*scale)),max(1,round(layer.pixels.height*scale))) for layer in sources]
            if sum(width*height*4 for width,height in proxy_sizes)>64*1024*1024:return None
            proxies={}
            for layer,size in zip(sources,proxy_sizes):
                proxy=layer.pixels.resize(size,Image.Resampling.NEAREST)
                if layer.opacity<100:
                    proxy.putalpha(proxy.getchannel('A').point(lambda alpha:round(alpha*layer.opacity/100)))
                proxies[layer.identity]=proxy
            base=Image.new('RGBA',shown_size)
            if mode=='suffix':
                for layer in prefix:
                    base.alpha_composite(proxies[layer.identity],dest=(round((layer.x-box[0])*scale),round((layer.y-box[1])*scale)))
            group=None
            if mode!='stack' and moving:
                relative=[(layer,round((layer.x-move_x)*scale),round((layer.y-move_y)*scale)) for layer in moving]
                group_w=max(x+proxies[layer.identity].width for layer,x,_ in relative)
                group_h=max(y+proxies[layer.identity].height for layer,_,y in relative)
                if group_w*group_h*4>64*1024*1024:return None
                group=Image.new('RGBA',(max(1,group_w),max(1,group_h)))
                for layer,x,y in relative:group.alpha_composite(proxies[layer.identity],dest=(x,y))
            cache=(key,base,group,proxies,mode,tuple(ordered));self.moving_screen_cache=cache
        result=cache[1].copy()
        if cache[4]=='stack':
            for layer,is_moving in cache[5]:
                x=round((layer.x-box[0])*scale);y=round((layer.y-box[1])*scale)
                result.alpha_composite(cache[3][layer.identity],dest=(x,y))
        elif cache[2] is not None:
            result.alpha_composite(cache[2],dest=(round((move_x-box[0])*scale),round((move_y-box[1])*scale)))
        return result

    def composite_moving_layer_viewport(self,box,shown_size,scale,mode,prefix,moving,ordered):
        """Composite only viewport pixels when zoom makes whole-layer proxies too large."""
        def draw_layer(target,layer):
            left=max(box[0],layer.x);top=max(box[1],layer.y)
            right=min(box[2],layer.x+layer.pixels.width)
            bottom=min(box[3],layer.y+layer.pixels.height)
            if right<=left or bottom<=top:return
            x0=max(0,round((left-box[0])*shown_size[0]/(box[2]-box[0])))
            y0=max(0,round((top-box[1])*shown_size[1]/(box[3]-box[1])))
            x1=min(shown_size[0],round((right-box[0])*shown_size[0]/(box[2]-box[0])))
            y1=min(shown_size[1],round((bottom-box[1])*shown_size[1]/(box[3]-box[1])))
            if x1<=x0 or y1<=y0:return
            tile=layer.pixels.crop((left-layer.x,top-layer.y,right-layer.x,bottom-layer.y))
            if layer.opacity<100:
                tile.putalpha(tile.getchannel('A').point(lambda alpha:round(alpha*layer.opacity/100)))
            if tile.size!=(x1-x0,y1-y0):
                tile=tile.resize((x1-x0,y1-y0),Image.Resampling.NEAREST)
            target.alpha_composite(tile,(x0,y0))

        if mode=='suffix':
            prefix_signature=tuple((layer.identity,id(layer.pixels),layer.opacity,layer.x,layer.y)
                                   for layer in prefix)
            key=(id(self.doc),box,shown_size,round(scale,8),prefix_signature)
            cached=getattr(self,'moving_viewport_cache',None)
            if cached is None or cached[0]!=key:
                base=Image.new('RGBA',shown_size)
                for layer in prefix:draw_layer(base,layer)
                self.moving_viewport_cache=(key,base)
            result=self.moving_viewport_cache[1].copy()
        else:
            result=Image.new('RGBA',shown_size)

        if mode!='stack' and moving:
            move_x=min(layer.x for layer in moving)
            move_y=min(layer.y for layer in moving)
            relative=tuple((layer,layer.x-move_x,layer.y-move_y) for layer in moving)
            group_width=max(x+layer.pixels.width for layer,x,_ in relative)
            group_height=max(y+layer.pixels.height for layer,_,y in relative)
            group_key=(id(self.doc),tuple((layer.identity,id(layer.pixels),layer.opacity,x,y)
                                          for layer,x,y in relative))
            cached_group=getattr(self,'moving_viewport_group_cache',None)
            if cached_group is None or cached_group[0]!=group_key:
                if group_width*group_height*4>64*1024*1024:
                    for layer in moving:draw_layer(result,layer)
                    return result
                group=Image.new('RGBA',(max(1,group_width),max(1,group_height)))
                for layer,x,y in relative:
                    group.alpha_composite(self.doc.display_pixels(layer),dest=(x,y))
                cached_group=(group_key,move_x,move_y,group)
                self.moving_viewport_group_cache=cached_group
            else:
                group=cached_group[3]

            left=max(box[0],move_x);top=max(box[1],move_y)
            right=min(box[2],move_x+group.width);bottom=min(box[3],move_y+group.height)
            if right>left and bottom>top:
                x0=max(0,round((left-box[0])*shown_size[0]/(box[2]-box[0])))
                y0=max(0,round((top-box[1])*shown_size[1]/(box[3]-box[1])))
                x1=min(shown_size[0],round((right-box[0])*shown_size[0]/(box[2]-box[0])))
                y1=min(shown_size[1],round((bottom-box[1])*shown_size[1]/(box[3]-box[1])))
                if x1>x0 and y1>y0:
                    tile=group.crop((left-move_x,top-move_y,right-move_x,bottom-move_y))
                    if tile.size!=(x1-x0,y1-y0):
                        tile=tile.resize((x1-x0,y1-y0),Image.Resampling.NEAREST)
                    result.alpha_composite(tile,(x0,y0))
            return result

        layers=(layer for layer,is_moving in ordered)
        for layer in layers:draw_layer(result,layer)
        return result

    def capture_selected_move_source(self,layers):
        """Keep the last isolated composite as a movable preview until its viewport edge runs out."""
        indices=self.selected_layer_indices(include_active_fallback=False)
        identities=tuple(self.doc.layers[index].identity for index in indices)
        if not identities or identities!=tuple(layer.identity for layer in layers):
            self.moving_selected_source=None;return
        cached=getattr(self,'isolated_preview_cache',None)
        if cached is None:return
        key=cached[0]
        if (key[0]!=id(self.doc) or key[1]!=self.doc.composition_revision or
                key[2]!=self.selected_layer_revision or key[4] or self.adjustment_preview is not None or
                self.view.get()=='Maschera IA'):
            return
        positions=tuple((layer.identity,layer.x,layer.y) for layer in layers)
        self.moving_selected_source=(id(self.doc),self.selected_layer_revision,identities,
                                     cached[1],cached[2],positions,len(identities)==1)

    def selected_move_preview(self,box):
        source=getattr(self,'moving_selected_source',None)
        if source is None or source[0]!=id(self.doc) or source[1]!=self.selected_layer_revision:
            return None
        indices=self.selected_layer_indices(include_active_fallback=False)
        layers=[self.doc.layers[index] for index in indices]
        if tuple(layer.identity for layer in layers)!=source[2] or len(layers)!=len(source[5]):return None
        offsets=[(layer.x-old_x,layer.y-old_y) for layer,(_,old_x,old_y) in zip(layers,source[5])]
        if not offsets or any(offset!=offsets[0] for offset in offsets[1:]):return None
        dx,dy=offsets[0];origin=(source[4][0]+dx,source[4][1]+dy);image=source[3]
        if not source[6] and (origin[0]>box[0] or origin[1]>box[1] or origin[0]+image.width<box[2] or origin[1]+image.height<box[3]):
            return None
        return image,origin

    def crop_viewport_source(self,pixels,origin,box):
        if origin==(0,0) and pixels.size==self.doc.size:
            return pixels if box==(0,0,*self.doc.size) else pixels.crop(box)
        if origin==box[:2] and pixels.size==(box[2]-box[0],box[3]-box[1]):
            return pixels
        key=(id(pixels),self.doc.composition_revision,origin,box)
        cached=getattr(self,'isolated_viewport_cache',None)
        if cached is not None and cached[0]==key and cached[1] is pixels:return cached[2]
        x0,y0,x1,y1=box;ox,oy=origin
        source=Image.new('RGBA',(max(1,x1-x0),max(1,y1-y0)))
        left=max(x0,ox);top=max(y0,oy);right=min(x1,ox+pixels.width);bottom=min(y1,oy+pixels.height)
        if right>left and bottom>top:
            source.paste(pixels.crop((left-ox,top-oy,right-ox,bottom-oy)),(left-x0,top-y0))
        self.isolated_viewport_cache=(key,pixels,source)
        return source

    def display_source_array(self,pixels,origin,box):
        """Reuse the full-resolution NumPy view across zooms of the cached composite."""
        import numpy as np
        if pixels is not self.cached_document or origin!=(0,0) or pixels.size!=self.doc.size:
            return np.asarray(self.crop_viewport_source(pixels,origin,box))
        key=(id(self.doc),id(pixels),self.doc.composition_revision,pixels.size)
        cached=getattr(self,'display_source_array_cache',None)
        if cached is None or cached[0]!=key or cached[1] is not pixels:
            if pixels.width*pixels.height*4>64*1024*1024:
                self.display_source_array_cache=None
                return np.asarray(self.crop_viewport_source(pixels,origin,box))
            source=np.asarray(pixels)
            self.display_source_array_cache=(key,pixels,source)
        else:source=cached[2]
        return source[box[1]:box[3],box[0]:box[2]]

    def composite_selected_region(self,layers,box):
        if self.doc._has_advanced_layers():
            snapshot=self.doc.snapshot_for_composition();snapshot.layers=list(layers)
            return snapshot.composite_region(box)
        x0,y0,x1,y1=box
        result=Image.new('RGBA',(max(1,x1-x0),max(1,y1-y0)))
        for layer in layers:
            if not layer.opacity:continue
            alpha_bounds=None
            alpha_info=getattr(layer,'_alpha_info_cache',None)
            if alpha_info is not None and alpha_info[0]() is layer.pixels:
                cached_bounds=alpha_info[1]
                if cached_bounds is None:continue
                if isinstance(cached_bounds,tuple):alpha_bounds=cached_bounds
            left=max(x0,layer.x+(alpha_bounds[0] if alpha_bounds else 0))
            top=max(y0,layer.y+(alpha_bounds[1] if alpha_bounds else 0))
            right=min(x1,layer.x+(alpha_bounds[2] if alpha_bounds else layer.pixels.width))
            bottom=min(y1,layer.y+(alpha_bounds[3] if alpha_bounds else layer.pixels.height))
            if right<=left or bottom<=top:continue
            tile=layer.pixels.crop((left-layer.x,top-layer.y,right-layer.x,bottom-layer.y))
            result.alpha_composite(self.doc.display_pixels(layer,tile),dest=(left-x0,top-y0))
        return result

    def viewport_cache_region(self,box):
        import math
        doc_w,doc_h=self.doc.size
        padding=max(32,int(math.ceil(64/max(self.scale,1e-6))))
        x0=max(0,(box[0]//padding)*padding-padding);y0=max(0,(box[1]//padding)*padding-padding)
        x1=min(doc_w,((box[2]+padding-1)//padding)*padding+padding);y1=min(doc_h,((box[3]+padding-1)//padding)*padding+padding)
        return x0,y0,x1,y1

    def update_display_damage(self,pixels,box,shown_size,damage,view,display_key,resample):
        old=self.display_cache_key;refs=self.display_cache_refs
        if (damage is None or old is None or len(old)!=len(display_key) or old[0]!=display_key[0] or
                old[1]==display_key[1] or old[2:]!=display_key[2:] or refs is None or refs[0] is not pixels):return False
        if (pixels is not self.cached_document or resample!=Image.Resampling.NEAREST or
                view not in ('Trasparenza','Bianco','Fondo scuro') or self.only_selected.get() or
                self.preview_selection.get() or self.show_delete_area.get() or self.adjustment_preview is not None or
                self.free_transform_state is not None or self.zoom_preview_timer is not None or
                self.layer_preview_timer is not None or
                getattr(self,'puppet',None) is not None):return False
        if (self.cursor_pixels is pixels or self.cursor_pixels.size!=shown_size or self.photo.width()!=shown_size[0] or
                self.photo.height()!=shown_size[1]):return False
        background=getattr(self,'background_cache',None)
        if background is None or background[0]!=view or background[1].width<shown_size[0] or background[1].height<shown_size[1]:return False
        left=max(box[0],damage[0]);top=max(box[1],damage[1])
        right=min(box[2],damage[2]);bottom=min(box[3],damage[3])
        if right<=left or bottom<=top:return True
        import math
        width,height=shown_size;doc_width,doc_height=box[2]-box[0],box[3]-box[1]
        x0=max(0,math.floor((left-box[0])*width/doc_width)-2);y0=max(0,math.floor((top-box[1])*height/doc_height)-2)
        x1=min(width,math.ceil((right-box[0])*width/doc_width)+2);y1=min(height,math.ceil((bottom-box[1])*height/doc_height)+2)
        if x1<=x0 or y1<=y0:return True
        extent=(box[0]+x0*doc_width/width,box[1]+y0*doc_height/height,
                box[0]+x1*doc_width/width,box[1]+y1*doc_height/height)
        patch=pixels.transform((x1-x0,y1-y0),Image.Transform.EXTENT,extent,resample=Image.Resampling.NEAREST)
        patch=Image.alpha_composite(background[1].crop((x0,y0,x1,y1)),patch)
        self.cursor_pixels.paste(patch,(x0,y0))
        patch_photo=ImageTk.PhotoImage(patch,master=self.root)
        try:self.root.tk.call(str(self.photo),'copy',str(patch_photo),'-to',x0,y0,'-compositingrule','set')
        finally:del patch_photo
        return True

    def update_zoom_preview_photo(self,box,shown_size,view):
        """Resample cached pixels; return None when this frame is coalesced."""
        source=self.zoom_preview_source
        if source is None:return False
        source_pixels,geometry=source
        if (geometry is None or len(geometry)!=6 or not geometry[4] or
                geometry[0]!=id(self.doc) or geometry[1]!=self.doc.composition_revision or
                geometry[3]!=view or geometry[5]!=self.zoom_preview_mode_signature() or
                view not in ('Trasparenza','Bianco','Fondo scuro')):return False
        if ((self.preview_ai.get() and self.ai_mask is not None and self.ai_layer==self.doc.layer.identity) or
                self.adjustment_preview is not None or
                self.free_transform_state is not None or getattr(self,'puppet',None) is not None or
                getattr(self,'move_preview_active',False) or self.paint_stroke is not None or
                self.wand_stroke is not None or self.layer_preview_timer is not None):return False
        old_box=geometry[2]
        if min(shown_size[0],shown_size[1],source_pixels.width,source_pixels.height)<1:return False
        old_w,old_h=old_box[2]-old_box[0],old_box[3]-old_box[1]
        new_w,new_h=box[2]-box[0],box[3]-box[1]
        if min(old_w,old_h,new_w,new_h)<1:return False
        now=time.monotonic()
        if not zoom_preview_due(self.zoom_preview_last_render,now):return None
        cache_miss=(box[0]<old_box[0] or box[1]<old_box[1] or
                    box[2]>old_box[2] or box[3]>old_box[3])
        if not cache_miss:
            extent=((box[0]-old_box[0])*source_pixels.width/old_w,
                    (box[1]-old_box[1])*source_pixels.height/old_h,
                    (box[2]-old_box[0])*source_pixels.width/old_w,
                    (box[3]-old_box[1])*source_pixels.height/old_h)
            preview=source_pixels.transform(shown_size,Image.Transform.EXTENT,extent,resample=Image.Resampling.NEAREST)
        else:
            # Keep zoom/pan interactive when the viewport leaves the last cached
            # crop: show its overlap over a fresh backdrop and defer exact redraw
            # until the existing quiet-period timer fires.
            import math
            preview=self.zoom_preview_background(view,shown_size)
            left=max(box[0],old_box[0]);top=max(box[1],old_box[1])
            right=min(box[2],old_box[2]);bottom=min(box[3],old_box[3])
            if right>left and bottom>top:
                target_left=max(0,math.floor((left-box[0])*shown_size[0]/new_w))
                target_top=max(0,math.floor((top-box[1])*shown_size[1]/new_h))
                target_right=min(shown_size[0],math.ceil((right-box[0])*shown_size[0]/new_w))
                target_bottom=min(shown_size[1],math.ceil((bottom-box[1])*shown_size[1]/new_h))
                sample_left=box[0]+target_left*new_w/shown_size[0]
                sample_top=box[1]+target_top*new_h/shown_size[1]
                sample_right=box[0]+target_right*new_w/shown_size[0]
                sample_bottom=box[1]+target_bottom*new_h/shown_size[1]
                extent=((sample_left-old_box[0])*source_pixels.width/old_w,
                        (sample_top-old_box[1])*source_pixels.height/old_h,
                        (sample_right-old_box[0])*source_pixels.width/old_w,
                        (sample_bottom-old_box[1])*source_pixels.height/old_h)
                patch=source_pixels.transform((target_right-target_left,target_bottom-target_top),
                    Image.Transform.EXTENT,extent,resample=Image.Resampling.NEAREST,
                    fillcolor=(0,0,0,0))
                preview.alpha_composite(patch,(target_left,target_top))
        if self.photo.width()==shown_size[0] and self.photo.height()==shown_size[1]:self.photo.paste(preview)
        else:self.photo=ImageTk.PhotoImage(preview,master=self.root)
        self.cursor_pixels=preview
        self.zoom_preview_last_render=now
        if cache_miss:
            updated_geometry=(id(self.doc),self.doc.composition_revision,box,view,True,
                              self.zoom_preview_mode_signature())
            self.zoom_preview_source=(preview,updated_geometry)
        return True

    def zoom_preview_background(self,view,size):
        """Reuse the view backdrop when an approximate crop exposes unseen pixels."""
        background=getattr(self,'background_cache',None)
        if (background is None or background[0]!=view or
                background[1].width<size[0] or background[1].height<size[1]):
            pixels=(Image.new('RGBA',size,'white' if view=='Bianco' else '#202020')
                    if view in ('Bianco','Fondo scuro') else checkerboard(size))
            self.background_cache=(view,pixels)
            background=self.background_cache
        return background[1].crop((0,0,size[0],size[1])).convert('RGBA')

    def zoom_preview_mode_signature(self):
        isolated=bool(self.only_selected.get())
        document=self.doc
        selection=document.selection if document is not None else None
        return (isolated,self.selected_layer_revision if isolated else 0,
                id(selection),document.selection_revision if document is not None else None,
                bool(self.preview_selection.get()),bool(self.show_delete_area.get()),
                bool(self.delete_colors_opaque.get()),bool(self.show_unselected.get()),
                tuple(bool(flag.get()) for flag in self.deletion_color_enabled),
                int(self.deletion_detail.get()),bool(self.selection_animation.get()))

    def render_zoom_preview(self):
        """Move the cached screen image during zoom/pan without recompositing document layers."""
        source=self.zoom_preview_source
        if self.doc is None or source is None:return False
        geometry=source[1]
        if (geometry is None or len(geometry)!=6 or not geometry[4] or
                geometry[0]!=id(self.doc) or geometry[1]!=self.doc.composition_revision or
                geometry[3]!=self.view.get() or geometry[5]!=self.zoom_preview_mode_signature()):return False
        cw,ch=max(1,self.canvas.winfo_width()),max(1,self.canvas.winfo_height())
        scale=min(cw/self.doc.size[0],ch/self.doc.size[1])*self.zoom
        size=tuple(max(1,round(v*scale)) for v in self.doc.size)
        self.scale=scale
        self.ox,self.oy=max(0,(cw-size[0])//2),max(0,(ch-size[1])//2)
        vx,vy=self.canvas.canvasx(0),self.canvas.canvasy(0)
        if self.recenter:vx=vy=0
        box=(0,0,*self.doc.size);draw_x,draw_y=self.ox,self.oy
        if size[0]>cw+128 or size[1]>ch+128:
            import math
            x0=max(0,min(self.doc.size[0]-1,math.floor((vx-self.ox)/scale)-1))
            y0=max(0,min(self.doc.size[1]-1,math.floor((vy-self.oy)/scale)-1))
            x1=max(x0+1,min(self.doc.size[0],math.ceil((vx+cw-self.ox)/scale)+1))
            y1=max(y0+1,min(self.doc.size[1],math.ceil((vy+ch-self.oy)/scale)+1))
            box=(x0,y0,x1,y1);draw_x=self.ox+x0*scale;draw_y=self.oy+y0*scale
        shown_size=(max(1,round((box[2]-box[0])*scale)),max(1,round((box[3]-box[1])*scale)))
        preview_updated=self.update_zoom_preview_photo(box,shown_size,self.view.get())
        if preview_updated is None:return True
        if not preview_updated:return False
        self.cursor_image_origin=(draw_x,draw_y)
        if self.zoom_preview_canvas_item is None:self.clear_canvas_render_items(include_selection=True,include_pixel_grid=True)
        self.zoom_preview_canvas_item=self.update_canvas_image_item(draw_x,draw_y)
        if self.recenter:vx=vy=0;self.recenter=False
        right,bottom=max(cw,size[0])+cw,max(ch,size[1])+ch
        self.canvas.configure(scrollregion=(-cw,-ch,right,bottom))
        self.canvas.xview_moveto((vx+cw)/(right+cw));self.canvas.yview_moveto((vy+ch)/(bottom+ch))
        self.note.set(f'Pixel reali del documento • zoom {scale*100:.0f}% • livello attivo: {self.doc.layer.name} • {len(self.doc.layers)} livelli • {self.doc.size[0]} × {self.doc.size[1]} px')
        return True

    def update_canvas_image_item(self,x,y):
        item=self.canvas_image_item
        if item is None or not self.canvas.type(item):
            item=self.canvas.create_image(x,y,anchor='nw',image=self.photo,tags='canvas_photo')
            self.canvas_image_item=item
        else:
            self.canvas.coords(item,x,y)
            self.canvas.itemconfigure(item,image=self.photo)
        self.canvas.tag_lower(item)
        return item

    def update_pixel_grid(self,box,shown_size,scale,x_range,y_range,viewport,draw_x,draw_y):
        vx,vy,cw,ch,ox,oy,image_width,image_height=viewport
        key=(box,shown_size,scale,x_range,y_range,viewport,draw_x,draw_y)
        items=getattr(self,'pixel_grid_items',[])
        if (key==getattr(self,'pixel_grid_cache_key',None) and
                all(self.canvas.type(item) for item in items)):
            self.canvas.itemconfigure('pixel_grid',state='normal')
            self.canvas.tag_raise('pixel_grid')
            return
        if any(not self.canvas.type(item) for item in items):items=[]
        x0=round(max(vx,ox)-draw_x);x1=round(min(vx+cw,ox+image_width)-draw_x)
        y0=round(max(vy,oy)-draw_y);y1=round(min(vy+ch,oy+image_height)-draw_y)
        lines=[]
        for x in range(*x_range):
            x_pos=draw_x+round((x-box[0])*scale)
            lines.append((x_pos,draw_y+y0,x_pos,draw_y+y1))
        for y in range(*y_range):
            y_pos=draw_y+round((y-box[1])*scale)
            lines.append((draw_x+x0,y_pos,draw_x+x1,y_pos))
        for index,coords in enumerate(lines):
            if index<len(items):self.canvas.coords(items[index],*coords)
            else:items.append(self.canvas.create_line(*coords,fill='#777777',width=1,tags=('pixel_grid',)))
        for item in items[len(lines):]:self.canvas.coords(item,-1_000_000,-1_000_000,-1_000_000,-999_999)
        self.canvas.itemconfigure('pixel_grid',state='normal' if lines else 'hidden')
        self.canvas.tag_raise('pixel_grid')
        self.pixel_grid_items=items;self.pixel_grid_cache_key=key

    def clear_canvas_render_items(self,include_selection=False,include_pixel_grid=False):
        self.canvas.delete('render_overlay')
        self.canvas.delete('brush_cursor');self.canvas.delete('transform_cursor')
        if include_pixel_grid:self.canvas.itemconfigure('pixel_grid',state='hidden')
        for tag in ('puppet_pins','puppet_rotation_ring','puppet_rotation_cursor'):
            self.canvas.delete(tag)
        if getattr(self,'puppet',None) is not None:self.puppet['main_mesh_draw_key']=None
        if include_selection:
            self.cancel_selection_bitmap_jobs()
            self.canvas.delete('selection_outline')
            self.ants_vector_items=[];self.ants_vector_mode=False;self.ants_vector_contours=()

    def render(self):
        if hasattr(self,'wand_swatches'):self.refresh_wand_colors()
        if self.zoom_preview_timer is not None:
            if self.redraw_id:
                self.root.after_cancel(self.redraw_id)
            self.redraw_id=None
            if self.render_zoom_preview():self.schedule_ruler_redraw();return
        if getattr(self,'puppet',None) is not None:self.invalidate_stale_puppet(redraw=False)
        if self.zoom_preview_timer is None and self.paint_stroke is None and self.wand_stroke is None:
            if hasattr(self,'edit_history'):self.edit_history.schedule()
            if hasattr(self,'document_tabs'):self.document_tabs.schedule()
        self.finish_ai_preview_after_operation()
        self.sync_independent_selection()
        if self.redraw_id:
            self.root.after_cancel(self.redraw_id)
        self.redraw_id=None
        if self.doc is None:
            self.update_ai_preview_controls();self.schedule_ruler_redraw();return
        self.update_ai_preview_controls()
        if self.auto_selection and self.ai_mask is not None and self.ai_layer==self.doc.layer.identity:
            self.doc.selection=self.adjusted_ai()
        cw,ch=max(1,self.canvas.winfo_width()),max(1,self.canvas.winfo_height())
        scale=min(cw/self.doc.size[0],ch/self.doc.size[1])*self.zoom
        size=tuple(max(1,round(v*scale)) for v in self.doc.size)
        self.scale=scale
        self.ox,self.oy=max(0,(cw-size[0])//2),max(0,(ch-size[1])//2)
        vx,vy=self.canvas.canvasx(0),self.canvas.canvasy(0)
        if self.recenter:vx=vy=0
        box=(0,0,*self.doc.size);draw_x,draw_y=self.ox,self.oy
        if size[0]>cw+128 or size[1]>ch+128:
            import math
            x0=max(0,min(self.doc.size[0]-1,math.floor((vx-self.ox)/scale)-1))
            y0=max(0,min(self.doc.size[1]-1,math.floor((vy-self.oy)/scale)-1))
            x1=max(x0+1,min(self.doc.size[0],math.ceil((vx+cw-self.ox)/scale)+1))
            y1=max(y0+1,min(self.doc.size[1],math.ceil((vy+ch-self.oy)/scale)+1))
            box=(x0,y0,x1,y1);draw_x=self.ox+x0*scale;draw_y=self.oy+y0*scale
        previewing=self.preview_ai.get() and self.ai_mask is not None and self.ai_layer==self.doc.layer.identity
        shown_size=(max(1,round((box[2]-box[0])*scale)),max(1,round((box[3]-box[1])*scale)))
        display_damage=None
        pixels_origin=(0,0)
        pixels_pre_scaled=False
        move_display_preview=None
        if (getattr(self,'move_preview_active',False) and not previewing and self.adjustment_preview is None and
                self.free_transform_state is None and getattr(self,'puppet',None) is None and
                (self.only_selected.get() or self.composition_damage is None)):
            move_display_preview=self.composite_moving_layer_display(box,shown_size,scale)
            if move_display_preview is not None:self.moving_preview_approximate=True
        if move_display_preview is not None:
            pixels=move_display_preview;pixels_origin=box[:2]
        elif self.only_selected.get():
            shifted=self.selected_move_preview(box) if getattr(self,'move_preview_active',False) else None
            if shifted is not None:
                pixels,pixels_origin=shifted
            else:
                viewport_composite=(len(self.selected_layer_ids)>1 and not previewing and self.adjustment_preview is None and
                                    self.free_transform_state is None and getattr(self,'puppet',None) is None and self.view.get()!='Maschera IA')
                composite_box=self.viewport_cache_region(box) if viewport_composite else None
                key=(id(self.doc),self.doc.composition_revision,self.selected_layer_revision,self.doc.layer.identity if previewing or self.adjustment_preview is not None else None,previewing,id(self.ai_mask) if previewing else None,self.params() if previewing else None,id(self.adjustment_preview),composite_box)
                if viewport_composite and self.isolated_preview_cache is not None and self.isolated_preview_cache[0][:-1]==key[:-1]:
                    cached_pixels=self.isolated_preview_cache[1];cached_origin=self.isolated_preview_cache[2]
                    cached_box=(cached_origin[0],cached_origin[1],cached_origin[0]+cached_pixels.width,cached_origin[1]+cached_pixels.height)
                    if cached_box[0]<=box[0] and cached_box[1]<=box[1] and cached_box[2]>=box[2] and cached_box[3]>=box[3]:
                        key=self.isolated_preview_cache[0]
                if self.isolated_preview_cache is None or self.isolated_preview_cache[0]!=key:
                    chosen=[self.doc.layers[index] for index in self.selected_layer_indices(include_active_fallback=False)]
                    advanced_layers=self.doc._has_advanced_layers()
                    single=(len(chosen)==1 and not previewing and self.adjustment_preview is None and
                            not advanced_layers)
                    if single:
                        isolated=self.doc.display_pixels(chosen[0]);isolated_origin=(chosen[0].x,chosen[0].y)
                    elif viewport_composite:
                        isolated=self.composite_selected_region(chosen,composite_box);isolated_origin=composite_box[:2]
                    elif advanced_layers:
                        snapshot=self.doc.snapshot_for_composition();snapshot.layers=list(chosen)
                        if self.adjustment_preview is not None or previewing:
                            active_index=next((index for index,layer in enumerate(chosen)
                                               if layer.identity==self.doc.layer.identity),None)
                            if active_index is not None:
                                candidate=(self.adjustment_preview if self.adjustment_preview is not None else
                                    compose(self.doc.render_layer(),self.adjusted_ai(),self.clean.get())[0])
                                snapshot.layers[active_index]=replace(chosen[active_index],pixels=candidate)
                        isolated=snapshot.composite();isolated_origin=(0,0)
                    else:
                        isolated=Image.new('RGBA',self.doc.size);isolated_origin=(0,0)
                        for layer in chosen:
                            candidate=layer.pixels
                            if layer is self.doc.layer:
                                if self.adjustment_preview is not None: candidate=self.adjustment_preview
                                elif previewing: candidate=compose(self.doc.render_layer(),self.adjusted_ai(),self.clean.get())[0];isolated.alpha_composite(self.doc.display_pixels(layer,candidate),dest=(layer.x,layer.y));continue
                            isolated.alpha_composite(self.doc.display_pixels(layer,candidate),dest=(layer.x,layer.y))
                    self.isolated_preview_cache=(key,isolated,isolated_origin)
                pixels=self.isolated_preview_cache[1];pixels_origin=self.isolated_preview_cache[2]
        else:
            self.isolated_viewport_cache=None
            if self.cached_revision!=(id(self.doc),self.doc.composition_revision):
                paint_damage_valid=(self.paint_dirty is not None and self.paint_last_revision==self.doc.revision and
                                    self.cached_revision==(id(self.doc),self.paint_base_revision))
                composition_damage_valid=(self.composition_damage is not None and
                                          self.composition_damage_revision==self.doc.composition_revision and
                                          self.cached_revision==(id(self.doc),self.composition_damage_base_revision))
                if paint_damage_valid or composition_damage_valid:
                    damages=[damage for damage,valid in ((self.paint_dirty,paint_damage_valid),(self.composition_damage,composition_damage_valid)) if valid]
                    display_damage=(min(d[0] for d in damages),min(d[1] for d in damages),max(d[2] for d in damages),max(d[3] for d in damages))
                    if display_damage[2]>display_damage[0] and display_damage[3]>display_damage[1]:
                        changed_indices=getattr(self,'composition_damage_layer_indices',None)
                        if composition_damage_valid and not paint_damage_valid and changed_indices is not None:
                            region=self.doc.composite_region_from_changes(display_damage,changed_indices,self.composition_damage_base_revision)
                        else:region=self.doc.composite_region(display_damage)
                        self.cached_document.paste(region,display_damage[:2])
                elif getattr(self,'move_preview_active',False):self.cached_document=self.composite_moving_layer()
                else: self.cached_document=self.doc.composite_for_display()
                self.cached_revision=(id(self.doc),self.doc.composition_revision)
                self.clear_composition_damage()
            self.paint_dirty=None;self.paint_base_revision=None
            pixels=self.preview_pixels() if previewing else self.cached_document
            if self.adjustment_preview is not None:
                if self.doc._has_advanced_layers():
                    snapshot=self.doc.snapshot_for_composition()
                    snapshot.layers[self.doc.active]=replace(self.doc.layer,pixels=self.adjustment_preview)
                    pixels=snapshot.composite()
                else:
                    pixels=Image.new('RGBA',self.doc.size,(0,0,0,0))
                    for layer in self.doc.layers:
                        if layer.visible: pixels.alpha_composite(self.doc.display_pixels(layer,self.adjustment_preview if layer is self.doc.layer else layer.pixels),dest=(layer.x,layer.y))
        self.paint_dirty=None;self.paint_base_revision=None
        if self.free_transform_state is not None:
            transform_preview=self.free_transform_preview(box,shown_size)
            if transform_preview is not None:
                pixels,pixels_origin=transform_preview[:2]
                pixels_pre_scaled=len(transform_preview)>2 and transform_preview[2]
        style_preview=self.layer_style_canvas_preview()
        if style_preview is not None:
            pixels=style_preview;pixels_origin=(0,0);pixels_pre_scaled=False
        resample=Image.Resampling.NEAREST if scale>=1 or self.paint_stroke is not None or self.zoom_preview_timer is not None or self.layer_preview_timer is not None or self.composition_preview_timer is not None or getattr(self,'move_preview_active',False) else Image.Resampling.LANCZOS
        color_overlay_key=None
        if self.zoom_preview_timer is None and self.free_transform_state is None:
            self.draw_selection_outline(box,shown_size,place=False)
            if self.ants_bitmap_mode and self.show_delete_area.get():
                color_overlay_key=(id(self.doc.selection),self.doc.selection_revision,self.delete_colors_opaque.get(),self.show_unselected.get(),tuple(flag.get() for flag in self.deletion_color_enabled),self.root.globalgetvar(self.deletion_detail._name))
        view=self.view.get();zoom_approximate=self.zoom_preview_timer is not None
        display_key=(id(pixels),self.doc.composition_revision,pixels_origin,box,shown_size,view,(id(self.doc.selection),self.doc.selection_revision) if self.preview_selection.get() else None,self.preview_selection.get(),color_overlay_key,id(self.ai_mask) if view=='Maschera IA' else None,self.params() if view=='Maschera IA' else None)
        puppet_state=getattr(self,'puppet',None)
        puppet_display_key=(id(puppet_state),id(puppet_state.get('preview_result')),puppet_state.get('preview_version')) if puppet_state is not None else None
        display_key=(*display_key,puppet_display_key,resample,zoom_approximate)
        partial_updated=False
        if self.display_cache_key!=display_key and not pixels_pre_scaled:
            partial_updated=self.update_display_damage(pixels,box,shown_size,display_damage,view,display_key,resample)
            if partial_updated:
                self.display_cache_key=display_key;self.display_cache_refs=(pixels,self.doc.selection,self.ai_mask)
                self.zoom_preview_display_pixels=self.cursor_pixels
        zoom_photo_updated=False
        if self.display_cache_key!=display_key and not partial_updated and zoom_approximate:
            zoom_photo_updated=self.update_zoom_preview_photo(box,shown_size,view)
            if zoom_photo_updated:self.display_cache_key=display_key;self.display_cache_refs=(pixels,self.doc.selection,self.ai_mask)
        if self.display_cache_key!=display_key and not partial_updated and not zoom_photo_updated:
            puppet_display=(self.puppet_display_composite(puppet_state,box,shown_size,scale)
                            if puppet_state is not None else None)
            if puppet_display is None:
                full_box=(0,0,*self.doc.size)
                offset_source=pixels_origin!=(0,0) or pixels.size!=self.doc.size
                if pixels_pre_scaled:
                    cut=pixels
                elif move_display_preview is pixels:
                    cut=move_display_preview
                elif self.preview_selection.get() and self.doc.selection is not None:
                    from PIL import ImageChops
                    source=self.crop_viewport_source(pixels,pixels_origin,box).copy()
                    source.putalpha(ImageChops.multiply(source.getchannel('A'),self.doc.selection.crop(box)))
                    cut=source.resize(shown_size,resample,reducing_gap=3.0)
                elif zoom_approximate and box!=full_box and not offset_source:
                    cut=pixels.transform(shown_size,Image.Transform.EXTENT,box,resample=resample)
                else:
                    source_size=(box[2]-box[0],box[3]-box[1])
                    if (resample==Image.Resampling.LANCZOS and source_size[0]*source_size[1]>=400_000 and
                            shown_size[0]<source_size[0] and shown_size[1]<source_size[1]):
                        import cv2,numpy as np
                        source_array=self.display_source_array(pixels,pixels_origin,box)
                        cut=Image.fromarray(cv2.resize(source_array,shown_size,interpolation=cv2.INTER_AREA))
                    else:
                        source=self.crop_viewport_source(pixels,pixels_origin,box)
                        cut=source.resize(shown_size,resample,reducing_gap=3.0)
            else:
                cut=puppet_display
                if self.preview_selection.get() and self.doc.selection is not None:
                    from PIL import ImageChops
                    mask=self.doc.selection.crop(box).resize(shown_size,Image.Resampling.NEAREST)
                    cut=cut.copy();cut.putalpha(ImageChops.multiply(cut.getchannel('A'),mask))
            view=self.view.get()
            if view=='Maschera': img=cut.getchannel('A').convert('RGB')
            elif view=='Maschera IA' and self.ai_mask is not None:
                mask=self.adjusted_ai()
                mask=(mask.transform(shown_size,Image.Transform.EXTENT,box,resample=resample)
                      if zoom_approximate and box!=(0,0,*self.doc.size) else mask.crop(box).resize(shown_size,resample))
                img=mask.convert('RGB')
            else:
                cached=getattr(self,'background_cache',None)
                bg=cached[1] if cached is not None and cached[0]==view else None
                if bg is None or bg.width<shown_size[0] or bg.height<shown_size[1]:
                    bg_size=(max(shown_size[0],cw+32),max(shown_size[1],ch+32))
                    bg=Image.new('RGBA',bg_size,'white' if view=='Bianco' else '#202020') if view in ('Bianco','Fondo scuro') else checkerboard(bg_size)
                    self.background_cache=(view,bg)
                if bg.size!=shown_size: bg=bg.crop((0,0,*shown_size))
                opaque_backdrop=(pixels is self.cached_document and pixels_origin==(0,0) and
                                 view in ('Trasparenza','Bianco','Fondo scuro') and not self.preview_selection.get() and
                                 self.adjustment_preview is None and self.free_transform_state is None and
                                 getattr(self,'puppet',None) is None and not getattr(self,'move_preview_active',False) and
                                 self.doc.has_cached_opaque_base_layer())
                img=cut if opaque_backdrop else Image.alpha_composite(bg,cut)
                if self.doc.selection is not None and not self.preview_selection.get():
                    pass  # selection drawn as animated canvas outline
            self.cursor_pixels=img
            if color_overlay_key is not None and self.ants_base[:,:,3].any():
                img=Image.alpha_composite(img.convert('RGBA'),Image.fromarray(self.ants_base))
            self.zoom_preview_display_pixels=img
            if getattr(self,'photo',None) is not None and hasattr(self.photo,'paste') and self.photo.width()==img.width and self.photo.height()==img.height:
                self.photo.paste(img)
            else:self.photo=ImageTk.PhotoImage(img)
            self.display_cache_key=display_key;self.display_cache_refs=(pixels,self.doc.selection,self.ai_mask)
        self.cursor_image_origin=(draw_x,draw_y)
        if self.zoom_preview_timer is not None:
            # Keep the cached approximation and hide tool overlays until the 300 ms quiet-period redraw.
            if self.zoom_preview_canvas_item is None:
                self.clear_canvas_render_items(include_selection=True)
            self.zoom_preview_canvas_item=self.update_canvas_image_item(draw_x,draw_y)
            if self.recenter:vx=vy=0;self.recenter=False
            right,bottom=max(cw,size[0])+cw,max(ch,size[1])+ch
            self.canvas.configure(scrollregion=(-cw,-ch,right,bottom));self.canvas.xview_moveto((vx+cw)/(right+cw));self.canvas.yview_moveto((vy+ch)/(bottom+ch))
            return
        self.zoom_preview_canvas_item=None
        self.clear_canvas_render_items()
        self.update_canvas_image_item(draw_x,draw_y)
        vx,vy=self.canvas.canvasx(0),self.canvas.canvasy(0)
        if self.recenter: vx=vy=0;self.recenter=False
        right,bottom=max(cw,size[0])+cw,max(ch,size[1])+ch
        self.canvas.configure(scrollregion=(-cw,-ch,right,bottom))
        self.canvas.xview_moveto((vx+cw)/(right+cw));self.canvas.yview_moveto((vy+ch)/(bottom+ch))
        if self.pixel_grid.get() and scale>=8:
            import math
            x_range=(max(0,math.ceil((vx-self.ox)/scale)),min(self.doc.size[0],math.floor((vx+cw-self.ox)/scale))+1)
            y_range=(max(0,math.ceil((vy-self.oy)/scale)),min(self.doc.size[1],math.floor((vy+ch-self.oy)/scale))+1)
            viewport=(vx,vy,cw,ch,self.ox,self.oy,size[0],size[1])
            self.update_pixel_grid(box,shown_size,scale,x_range,y_range,viewport,draw_x,draw_y)
        else:
            self.canvas.itemconfigure('pixel_grid',state='hidden')
        if self.layer_marquee is not None:
            start,end,add=self.layer_marquee
            self.canvas.create_rectangle(self.ox+start[0]*scale,self.oy+start[1]*scale,self.ox+end[0]*scale,self.oy+end[1]*scale,outline='#4da6ff',dash=(3,3),tags=('render_overlay','layer_marquee'))
        if self.zoom_preview_timer is not None:self.ants_boundary=None
        elif self.free_transform_state is None:
            if self.ants_boundary is not None or self.ants_vector_mode:
                self.place_selection_outline(self.ox+box[0]*scale,self.oy+box[1]*scale)
                self.canvas.tag_raise('selection_outline')
        else:
            self.cancel_selection_bitmap_jobs();self.canvas.delete('selection_outline');self.ants_vector_items=[]
        self.draw_free_transform()
        self.draw_puppet_pins()
        if self.tool.get() in ('Naviga','Sposta livello','Seleziona livelli con riquadro') and self.canvas_auto_select.get():
            drawn_bounds=set()
            for index in self.selected_layer_indices():
                layer=self.doc.layers[index]
                if not self.display_layer_visible(layer):continue
                if getattr(self,'move_preview_active',False):
                    bounds=cache_layer_alpha_info(layer)[0]
                else:
                    bounds_key=(id(self.doc),self.doc.composition_revision,layer.identity)
                    if getattr(self,'layer_bounds_revision',None)!=(id(self.doc),self.doc.composition_revision):
                        self.layer_bounds_revision=(id(self.doc),self.doc.composition_revision);self.layer_bounds_cache={}
                    if bounds_key not in self.layer_bounds_cache:
                        self.layer_bounds_cache[bounds_key]=layer.pixels.getchannel('A').getbbox()
                    bounds=self.layer_bounds_cache[bounds_key]
                if bounds:
                    x0,y0,x1,y1=bounds
                    x0+=layer.x;x1+=layer.x;y0+=layer.y;y1+=layer.y
                    if x1<box[0] or y1<box[1] or x0>box[2] or y0>box[3]:continue
                    rect=(self.ox+x0*scale,self.oy+y0*scale,self.ox+x1*scale,self.oy+y1*scale)
                    if rect in drawn_bounds:continue
                    drawn_bounds.add(rect)
                    self.canvas.create_rectangle(*rect,outline='#4da6ff',width=1,tags=('render_overlay','selected_object'))
        if self.tool.get()=='Ritaglia' and self.crop_rect is not None:
            left,top,right,bottom=self.crop_rect
            coords=(self.ox+left*self.scale,self.oy+top*self.scale,self.ox+right*self.scale,self.oy+bottom*self.scale)
            self.canvas.create_rectangle(*coords,outline='#ffd34d',width=2,tags=('render_overlay','crop_box'))
            for x,y in [(coords[0],coords[1]),(coords[2],coords[1]),(coords[0],coords[3]),(coords[2],coords[3])]: self.canvas.create_rectangle(x-4,y-4,x+4,y+4,fill='#ffd34d',tags=('render_overlay','crop_box'))
        self.draw_lasso_trace()
        label='Maschera IA da applicare' if view=='Maschera IA' else ('ANTEPRIMA IA ATTIVA — scegli un’azione nel riquadro evidenziato' if self.ai_preview_is_active() else ('Anteprima parametri IA' if previewing else 'Pixel reali del documento'))
        if self.preview_selection.get() and self.doc.selection is not None and not self.ai_preview_is_active(): label='Anteprima ritaglio selezione — solo anteprima'
        self.note.set(f'{label} • zoom {scale*100:.0f}% • livello attivo: {self.doc.layer.name} • {len(self.doc.layers)} livelli • {self.doc.size[0]} × {self.doc.size[1]} px')
        if self.only_selected.get():
            isolated_cache=getattr(self,'isolated_preview_cache',None)
            source_pixels=isolated_cache is not None and pixels is isolated_cache[1]
        else:source_pixels=pixels is self.cached_document
        safe_source=(view in ('Trasparenza','Bianco','Fondo scuro') and source_pixels and
                     not previewing and self.adjustment_preview is None and
                     self.free_transform_state is None and getattr(self,'puppet',None) is None and
                     not getattr(self,'move_preview_active',False) and self.paint_stroke is None and
                     self.wand_stroke is None and self.layer_preview_timer is None and self.composition_preview_timer is None)
        geometry=(id(self.doc),self.doc.composition_revision,box,view,bool(safe_source),self.zoom_preview_mode_signature())
        if self.zoom_preview_timer is None:
            self.last_display_geometry=geometry
        elif safe_source and not zoom_photo_updated:
            # If a pan leaves the old viewport, the exact fallback render becomes
            # the new source so the following wheel events can stay approximate.
            self.last_display_geometry=geometry
            self.zoom_preview_source=(self.zoom_preview_display_pixels,geometry)
        if self.canvas.find_withtag('ruler_snap_feedback'):
            self.canvas.tag_raise('ruler_snap_feedback')
        self.schedule_ruler_redraw()

    def draw_lasso_marker_tiles(self,key,color,viewport):
        cache=getattr(self,'lasso_marker_cache',None)
        cache_live=(isinstance(cache,dict) and cache['key']==key and cache['points'] is self.lasso_points and
                    cache['length']<=len(self.lasso_points) and
                    (not cache['tiles'] or bool(self.canvas.type(next(iter(cache['tiles'].values()))['item']))))
        if cache_live:
            dirty=set()
            for point in self.lasso_points[cache['length']:]:
                dirty.update(self.add_lasso_marker_to_tiles(cache,point,color))
            for tile_key in dirty:
                tile=cache['tiles'][tile_key]
                if tile['photo'] is None:
                    tile['photo']=ImageTk.PhotoImage(tile['image'],master=self.root)
                    tile_x,tile_y=tile_key
                    tile['item']=self.canvas.create_image(tile_x*LASSO_MARKER_TILE_SIZE-3,tile_y*LASSO_MARKER_TILE_SIZE-3,
                        anchor='nw',image=tile['photo'],tags=('render_overlay','lasso_trace','lasso_marker'))
                else:tile['photo'].paste(tile['image'])
            cache['length']=len(self.lasso_points)
            return
        self.canvas.delete('lasso_marker')
        size=LASSO_MARKER_TILE_SIZE
        cache={'key':key,'points':self.lasso_points,'length':0,'tiles':{},'viewport':viewport}
        self.lasso_marker_cache=cache
        for point in self.lasso_points:self.add_lasso_marker_to_tiles(cache,point,color)
        for (tile_x,tile_y),tile in cache['tiles'].items():
            tile['photo']=ImageTk.PhotoImage(tile['image'],master=self.root)
            tile['item']=self.canvas.create_image(tile_x*size-3,tile_y*size-3,anchor='nw',image=tile['photo'],
                tags=('render_overlay','lasso_trace','lasso_marker'))
        cache['length']=len(self.lasso_points)

    def add_lasso_marker_to_tiles(self,cache,point,color):
        import math
        size=LASSO_MARKER_TILE_SIZE
        x=round(self.ox+point[0]*self.scale);y=round(self.oy+point[1]*self.scale)
        radius=3
        viewport=cache['viewport'];left,top,width,height=viewport
        if x+radius<left or y+radius<top or x-radius>left+width or y-radius>top+height:return set()
        tile_x=math.floor(x/size);tile_y=math.floor(y/size);key=(tile_x,tile_y)
        tile=cache['tiles'].get(key)
        if tile is None:
            tile_image=Image.new('RGBA',(size+radius*2,size+radius*2))
            tile={'image':tile_image,'draw':ImageDraw.Draw(tile_image),'photo':None,'item':None}
            cache['tiles'][key]=tile
        local_x=x-tile_x*size+radius;local_y=y-tile_y*size+radius
        tile['draw'].ellipse((local_x-radius,local_y-radius,local_x+radius,local_y+radius),fill=color)
        return {key}

    def draw_lasso_trace(self):
        if hasattr(self,'edit_history'):self.edit_history.schedule()
        if not self.lasso_points:
            self.canvas.delete('lasso_trace');self.lasso_marker_cache=None;self.lasso_trace_cache=None
        if self.lasso_points:
            color={'subtract':'#ff4242','add':'#4285ff'}.get(self.lasso_mode,'#21da86')
            border='white'
            if self.cursor_position is not None and hasattr(self,'cursor_pixels'):
                cx,cy=self.cursor_position;px=int(self.canvas.canvasx(cx)-self.cursor_image_origin[0]);py=int(self.canvas.canvasy(cy)-self.cursor_image_origin[1])
                if 0<=px<self.cursor_pixels.width and 0<=py<self.cursor_pixels.height: border='black' if sum(self.cursor_pixels.getpixel((px,py))[:3])>384 else 'white'
            key=(id(self.doc),self.scale,self.ox,self.oy,color)
            trace_key=(*key,border)
            marker_viewport=(self.canvas.canvasx(0),self.canvas.canvasy(0),
                             max(1,self.canvas.winfo_width()),max(1,self.canvas.winfo_height()))
            marker_key=(*key,marker_viewport)
            def screen_point(point):return self.ox+point[0]*self.scale,self.oy+point[1]*self.scale
            if len(self.lasso_points)>=LASSO_MARKER_TILE_THRESHOLD:self.draw_lasso_marker_tiles(marker_key,color,marker_viewport)
            else:
                cache=getattr(self,'lasso_marker_cache',None)
                if isinstance(cache,dict):self.canvas.delete('lasso_marker');cache=None
                marker_live=(cache is not None and cache[0]==key and cache[1] is self.lasso_points and
                             (not cache[3] or bool(self.canvas.type(cache[3][0]))))
                if marker_live:old_length,markers=cache[2],cache[3]
                else:
                    self.canvas.delete('lasso_marker');old_length=0;markers=[]
                while len(markers)>len(self.lasso_points):self.canvas.delete(markers.pop())
                for i in range(max(old_length,len(markers)),len(self.lasso_points)):
                    x,y=screen_point(self.lasso_points[i]);markers.append(self.canvas.create_oval(x-3,y-3,x+3,y+3,fill=color,outline=color,tags=('render_overlay','lasso_trace','lasso_marker')))
                self.lasso_marker_cache=(key,self.lasso_points,len(self.lasso_points),markers)
            trace=getattr(self,'lasso_trace_cache',None)
            trace_live=(trace is not None and trace[0]==trace_key and trace[1] is self.lasso_points and
                        trace[2]<=len(self.lasso_points) and
                        (not trace[3] or bool(self.canvas.type(trace[3][0][0]))))
            if trace_live:
                old_length=trace[2];chunks=list(trace[3])
                rebuild_from=len(chunks) if len(self.lasso_points)==old_length else max(0,(old_length-1)//63)
                for border_id,color_id in chunks[rebuild_from:]:
                    self.canvas.delete(border_id);self.canvas.delete(color_id)
                chunks=chunks[:rebuild_from]
            else:
                self.canvas.delete('lasso_trace_line');chunks=[];rebuild_from=0
            chunk_index=rebuild_from
            while chunk_index*63+1<len(self.lasso_points):
                start=chunk_index*63;end=min(start+64,len(self.lasso_points))
                coords=[value for point in self.lasso_points[start:end] for value in screen_point(point)]
                border_id=self.canvas.create_line(*coords,fill=border,width=3,tags=('render_overlay','lasso_trace','lasso_trace_line'))
                color_id=self.canvas.create_line(*coords,fill=color,width=1,tags=('render_overlay','lasso_trace','lasso_trace_line'))
                chunks.append((border_id,color_id));chunk_index+=1
            self.lasso_trace_cache=(trace_key,self.lasso_points,len(self.lasso_points),chunks)
            self.canvas.tag_raise('lasso_marker')
        self.draw_lasso_preview();self.draw_brush_cursor()

    def point(self,e,bounded=True):
        p=((self.canvas.canvasx(e.x)-self.ox)/self.scale,(self.canvas.canvasy(e.y)-self.oy)/self.scale)
        if not bounded or (0<=p[0]<self.doc.size[0] and 0<=p[1]<self.doc.size[1]): return p

    def select_tool(self):
        if hasattr(self,'brush_line'):self.cancel_brush_line()
        if getattr(self,'segment_drag',None):
            self.segment_drag=None
            self.canvas.delete('segment_trace')
        if getattr(self,'gradient_drag',None):
            self.gradient_drag=None
            self.canvas.delete('fill_direction')
        selected_tool=self.tool.get()
        if selected_tool==LEGACY_LASSO_TOOL:
            self.tool.set(lasso_tool_for_scope(self.independent_selection.get()))
        elif is_lasso_tool(selected_tool):
            scope=selected_tool==LASSO_INDEPENDENT_TOOL
            if scope!=self.independent_selection.get():
                self.independent_selection.set(scope)
                self.sync_independent_selection()
        elif selected_tool==LEGACY_WAND_TOOL:
            self.tool.set(wand_tool_for_scope(self.independent_selection.get()))
        elif selected_tool in WAND_TOOLS:
            scope=independent_scope_for_wand(selected_tool)
            if scope is not None and scope!=self.independent_selection.get():
                self.independent_selection.set(scope)
                self.sync_independent_selection()
        if self.puppet is not None and self.tool.get()!='Marionetta':
            self.close_puppet(redraw=False)
        active_option_group=None
        for group,tools in self.tool_option_sections:group.pack_forget()
        for group,tools in self.tool_option_sections:
            if self.tool.get() in tools:
                group.pack(fill='x',pady=5);active_option_group=group
        advanced_tool=self.tool.get() in getattr(self,'advanced_tool_sections',{})
        if advanced_tool:self.show_advanced_tool_options(self.tool.get())
        if active_option_group is not None or advanced_tool:
            if self.tool.get() in ('Pennello','Gomma') and getattr(self,'brush_options_tabs',None) is not None:
                self.brush_options_tabs.select(0)
            # Selecting a tool must reveal its controls, not just open the
            # generic tool tab at whatever scroll position was left before.
            self.open_context_options()
        if self.tool.get()=='Trasforma': self.begin_free_transform();self.refresh_tool_button_states();self.refresh_context_options_button();return
        if self.tool.get()=='Marionetta':self.begin_puppet();self.refresh_tool_button_states();self.refresh_context_options_button();return
        if self.free_transform_state is not None: self.cancel_free_transform(redraw=False)
        if self.tool.get()=='Liquify':
            self.tool_caption.set('Liquify')
            self.begin_liquify();self.refresh_tool_button_states();self.refresh_context_options_button();return
        if not is_lasso_tool(self.tool.get()):self.lasso_key_space=False;self.lasso_angle_drag=None
        self.tool_caption.set(self.tool.get())
        if self.tool.get() in ('Seleziona livelli con riquadro','Sposta selezione','Sposta pixel selezionati'): self.select_panel('Selezione')
        self.canvas.configure(cursor=('fleur' if self.tool.get() in ('Sposta selezione','Sposta pixel selezionati') else
                                      'crosshair' if self.tool.get()==COLOR_INTENSITY_TOOL else ''))
        if self.tool.get()=='Ritaglia' and self.doc is not None and self.crop_rect is None: self.crop_rect=(0,0,*self.doc.size)
        self.render();self.refresh_tool_button_states();self.refresh_context_options_button()

    def chrome_menu(self,event,name):
        menu=tk.Menu(self.root,tearoff=False,bg='#333333',fg='#eeeeee',activebackground='#555555')
        if name in self.chrome_floating:
            menu.add_command(label='Aggancia',command=lambda:self.dock_chrome(name,self.chrome_docks[name]))
        else:
            menu.add_command(label='Stacca e sposta',command=lambda:self.detach_chrome(name))
        menu.add_command(label='Nascondi',command=lambda:self.hide_chrome(name))
        menu.add_separator()
        labels={'alto':'Finestra · in alto','basso':'Finestra · in basso',
                'sinistra':'Finestra · a sinistra','destra':'Finestra · a destra',
                'dock_alto':'Dock Livelli/Video · sopra','dock_basso':'Dock Livelli/Video · sotto',
                'dock_sinistra':'Dock Livelli/Video · lato sinistro',
                'dock_destra':'Dock Livelli/Video · lato destro',
                'tab_items':'Scheda nel gruppo Video / Livelli',
                'tab_tools':'Scheda nel gruppo strumenti'}
        locations=tuple((location,labels[location]) for location in chrome_dock_locations(name))
        for location,label in locations:
            menu.add_command(label=label,command=lambda target=location:self.dock_chrome(name,target))
        menu.tk_popup(event.x_root,event.y_root);menu.grab_release();return 'break'

    def panel_group_menu(self,event):
        menu=tk.Menu(self.root,tearoff=False,bg='#333333',fg='#eeeeee',activebackground='#555555')
        if self.panel_group_floating:
            menu.add_command(label='Aggancia a destra',command=lambda:self.dock_panel_group('right'))
            menu.add_command(label='Aggancia a sinistra',command=lambda:self.dock_panel_group('left'))
        else:menu.add_command(label='Stacca e sposta il dock intero',command=self.detach_panel_group)
        menu.add_command(label='Nascondi dock pannelli',command=self.hide_panel_group)
        menu.tk_popup(event.x_root,event.y_root);menu.grab_release();return 'break'

    def toggle_panel_group(self):
        if self.panel_group_visibility.get():self.show_panel_group()
        else:self.hide_panel_group()

    def show_panel_group(self,save=True):
        if self.panel_group_floating:
            geometry=self.panel_group_geometry or {}
            self.panel_dock_frame.place(in_=self.workspace,x=geometry.get('x',20),y=geometry.get('y',20),
                width=geometry.get('width',max(300,self.panel_dock_frame.winfo_reqwidth())),
                height=geometry.get('height',max(260,self.panel_dock_frame.winfo_reqheight())) )
            self.place_panel_group_resize_grips()
        elif str(self.panel_dock_frame) not in self.workspace.panes():
            position=0 if self.panel_group_side=='left' else 'end'
            self.workspace.insert(position,self.panel_dock_frame,weight=0)
            self.reposition_panel_side_slots()
        self.reposition_context_rail()
        self.panel_group_visibility.set(True)
        if save: self.save_chrome_layout()

    def hide_panel_group(self,save=True):
        if self.panel_group_floating:
            self.panel_dock_frame.place_forget()
            self.hide_panel_group_resize_grips()
        elif str(self.panel_dock_frame) in self.workspace.panes():
            self.workspace.forget(self.panel_dock_frame)
        self.reposition_context_rail()
        self.panel_group_visibility.set(False)
        if save:self.save_chrome_layout()

    def toggle_panel_group_floating(self):
        if self.panel_group_floating:self.dock_panel_group(self.panel_group_side)
        else:self.detach_panel_group()

    def detach_panel_group(self,geometry=None,save=True):
        if self.panel_group_floating:return
        frame=self.panel_dock_frame
        if str(frame) in self.workspace.panes():self.workspace.forget(frame)
        if geometry is None:
            width=max(300,frame.winfo_width());height=max(260,frame.winfo_height())
            x=max(0,frame.winfo_rootx()-self.workspace.winfo_rootx()+20)
            y=max(0,frame.winfo_rooty()-self.workspace.winfo_rooty()+20)
            geometry={'x':x,'y':y,'width':width,'height':height}
        try:
            if isinstance(geometry,str):
                width,height,x,y=map(int,__import__('re').fullmatch(r'(\d+)x(\d+)\+(-?\d+)\+(-?\d+)',geometry).groups())
                geometry={'x':max(0,x-self.workspace.winfo_rootx()),'y':max(0,y-self.workspace.winfo_rooty()),
                          'width':width,'height':height}
            self.panel_group_geometry=dict(geometry)
            frame.place(in_=self.workspace,x=geometry['x'],y=geometry['y'],width=geometry['width'],height=geometry['height'])
        except (tk.TclError,AttributeError,TypeError,ValueError) as error:
            self.show_panel_group(save=False);self.status.set('Impossibile staccare il dock: '+str(error));return
        self.panel_group_floating=True;self.panel_group_visibility.set(True)
        self.panel_group_dock_button.configure(text='↙')
        self.place_panel_group_resize_grips()
        self.reposition_context_rail()
        if save:self.save_chrome_layout()

    def dock_panel_group(self,side=None,save=True):
        frame=self.panel_dock_frame;side=side or self.panel_group_side
        if side not in ('left','right'):side='right'
        if self.panel_group_floating:
            try:frame.place_forget()
            except tk.TclError as error:self.status.set('Impossibile riagganciare il dock: '+str(error));return False
            self.hide_panel_group_resize_grips()
            self.panel_group_floating=False
        if str(frame) in self.workspace.panes():self.workspace.forget(frame)
        position=0 if side=='left' else 'end'
        self.workspace.insert(position,frame,weight=0)
        self.panel_group_side=side;self.panel_group_visibility.set(True)
        self.panel_group_dock_button.configure(text='↗')
        self.reposition_panel_side_slots()
        self.reposition_context_rail()
        if save:self.save_chrome_layout()
        return True

    def reposition_panel_side_slots(self):
        """Keep active left/right toolbar panes immediately beside Video/Layers."""
        workspace=self.workspace
        active=[]
        for side in ('sinistra','destra'):
            for name,target in self.chrome_docks.items():
                visible=self.chrome_visibility.get(name)
                if target==f'dock_{side}' and (visible is None or visible.get()):
                    active.append(side);break
        for side in active:
            slot=self.panel_dock_slots[side]
            panes=list(workspace.panes())
            if str(slot) in panes:workspace.forget(slot)
            panes=list(workspace.panes())
            host_path=str(self.panel_dock_frame)
            if host_path in panes and not self.panel_group_floating:
                index=panes.index(host_path)+(1 if side=='destra' else 0)
            else:
                index=len(panes) if side=='destra' else 0
            if index>=len(panes):workspace.add(slot,weight=0)
            else:workspace.insert(index,slot,weight=0)
        self.reposition_context_rail()

    def place_panel_group_resize_grips(self):
        frame=self.panel_dock_frame
        placements={
            'n':dict(relx=0,rely=0,relwidth=1,height=6),
            's':dict(relx=0,rely=1,relwidth=1,height=6,y=-6),
            'e':dict(relx=1,rely=0,relheight=1,width=6,x=-6),
            'w':dict(relx=0,rely=0,relheight=1,width=6),
            'nw':dict(relx=0,rely=0,width=14,height=14),
            'ne':dict(relx=1,rely=0,width=14,height=14,x=-14),
            'sw':dict(relx=0,rely=1,width=14,height=14,y=-14),
            'se':dict(relx=1,rely=1,width=14,height=14,x=-14,y=-14),
        }
        for edge,grip in self.panel_group_resize_edges.items():
            try:grip.place(**placements[edge]);grip.lift()
            except (KeyError,tk.TclError):pass

    def hide_panel_group_resize_grips(self):
        for grip in self.panel_group_resize_edges.values():
            try:grip.place_forget()
            except tk.TclError:pass

    def panel_group_resize_start(self,event,edge):
        if not self.panel_group_floating:return
        frame=self.panel_dock_frame
        self.panel_group_resize_state={'start':(event.x_root,event.y_root),
            'position':(frame.winfo_rootx(),frame.winfo_rooty()),
            'size':(max(320,frame.winfo_width()),max(240,frame.winfo_height())),
            'edge':edge,'grip':event.widget}
        try:self.root.grab_set()
        except tk.TclError:pass
        return 'break'

    def panel_group_resize_motion(self,event):
        state=self.panel_group_resize_state
        if state is None:return
        start_x,start_y=state['start'];x,y=state['position'];width,height=state['size']
        geometry=self.resized_panel_geometry(width,height,event.x_root-start_x,event.y_root-start_y,
            x,y,self.root.winfo_screenwidth(),self.root.winfo_screenheight(),state['edge'])
        import re
        match=re.fullmatch(r'(\d+)x(\d+)\+(-?\d+)\+(-?\d+)',geometry)
        if match is None:return 'break'
        width,height,x,y=map(int,match.groups())
        workspace_x=workspace_y=0
        try:workspace_x=self.workspace.winfo_rootx();workspace_y=self.workspace.winfo_rooty()
        except tk.TclError:pass
        relative={'x':x-workspace_x,'y':y-workspace_y,'width':width,'height':height}
        try:self.panel_dock_frame.place_configure(in_=self.workspace,**relative)
        except tk.TclError:return 'break'
        self.panel_group_geometry=relative
        return 'break'

    def panel_group_resize_release(self,_event):
        state=self.panel_group_resize_state
        if state is None:return
        self.panel_group_resize_state=None
        try:
            grabbed=self.root.grab_current()
            if grabbed is not None and str(grabbed)==str(self.root):self.root.grab_release()
        except tk.TclError:pass
        self.save_chrome_layout()
        return 'break'

    def panel_group_drag_start_if_handle(self,event):
        if event.widget is not self.panel_group_handle:return
        if self.panel_group_drag_state is not None:return 'break'
        return self.panel_group_drag_start(event)

    def panel_group_drag_start(self,event):
        frame=self.panel_dock_frame
        self.panel_group_drag_state={'start':(event.x_root,event.y_root),'offset':(
            event.x_root-frame.winfo_rootx(),event.y_root-frame.winfo_rooty()),
            'size':(max(300,frame.winfo_width()),max(260,frame.winfo_height())),
            'floating':self.panel_group_floating,'moved':False}
        # Use the toplevel grab, like the command and tool bars. Tk delivers
        # subsequent motion/release events through bind_all even when the drag
        # leaves the narrow header widget or crosses another dock.
        try:self.root.grab_set()
        except tk.TclError:pass
        return 'break'

    def panel_group_drop_target(self,x,y):
        left=self.workspace.winfo_rootx();right=left+self.workspace.winfo_width()
        top=self.workspace.winfo_rooty();bottom=top+self.workspace.winfo_height()
        if not (top<=y<=bottom):return None
        if left<=x<=left+72:return 'gruppo_sinistra'
        if right-72<=x<=right:return 'gruppo_destra'
        return None

    def panel_group_preview_geometry(self,target):
        left=self.workspace.winfo_rootx();top=self.workspace.winfo_rooty()
        width=max(1,self.workspace.winfo_width());height=max(1,self.workspace.winfo_height())
        pane_width=min(width,max(250,self.panel_dock_frame.winfo_width()))
        x=left if target=='gruppo_sinistra' else left+width-pane_width
        return f'{pane_width}x{height}+{x}+{top}'

    @staticmethod
    def paned_sash_index_at(widget,orientation,x,y,tolerance=12):
        """Return the closest sash within an easy-to-grab hit area."""
        try:
            count=max(0,len(widget.panes())-1)
            coordinate=x if orientation=='horizontal' else y
            distances=[(abs(coordinate-widget.sashpos(index)),index)
                       for index in range(count)]
        except (AttributeError,tk.TclError,TypeError,ValueError):
            return None
        if not distances:return None
        distance,index=min(distances)
        return index if distance<=tolerance else None

    def bind_paned_sash_resize(self,widget,orientation):
        cursor='sb_h_double_arrow' if orientation=='horizontal' else 'sb_v_double_arrow'
        widget.bind('<Motion>',lambda event,w=widget,o=orientation,c=cursor:
                    self.paned_sash_hover(event,w,o,c),add='+')
        widget.bind('<Leave>',lambda _event,w=widget:self.paned_sash_leave(w),add='+')
        widget.bind('<ButtonPress-1>',lambda event,w=widget,o=orientation,c=cursor:
                    self.paned_sash_press(event,w,o,c),add='+')
        if not getattr(self,'_paned_sash_global_bindings',False):
            self.root.bind_all('<B1-Motion>',self.paned_sash_drag_motion,add='+')
            self.root.bind_all('<ButtonRelease-1>',self.paned_sash_drag_release,add='+')
            self._paned_sash_global_bindings=True

    def paned_sash_hover(self,event,widget,orientation,cursor):
        if self.paned_sash_drag is not None:return
        index=self.paned_sash_index_at(widget,orientation,event.x,event.y)
        try:widget.configure(cursor=cursor if index is not None else '')
        except tk.TclError:pass

    def paned_sash_leave(self,widget):
        if self.paned_sash_drag is not None and self.paned_sash_drag.get('widget') is widget:return
        try:widget.configure(cursor='')
        except tk.TclError:pass

    def paned_sash_press(self,event,widget,orientation,cursor):
        index=self.paned_sash_index_at(widget,orientation,event.x,event.y)
        if index is None:return
        self.paned_sash_drag={'widget':widget,'orientation':orientation,'index':index}
        try:widget.configure(cursor=cursor)
        except tk.TclError:pass
        return 'break'

    def paned_sash_drag_motion(self,event):
        state=self.paned_sash_drag
        if state is None:return
        widget=state['widget'];orientation=state['orientation']
        try:
            coordinate=(event.x_root-widget.winfo_rootx() if orientation=='horizontal'
                        else event.y_root-widget.winfo_rooty())
            widget.sashpos(state['index'],max(1,coordinate))
        except (tk.TclError,AttributeError,TypeError,ValueError):pass
        return 'break'

    def paned_sash_drag_release(self,_event):
        state=self.paned_sash_drag
        if state is None:return
        self.paned_sash_drag=None
        try:state['widget'].configure(cursor='')
        except (tk.TclError,AttributeError):pass
        return 'break'

    def panel_group_drag_motion(self,event):
        state=self.panel_group_drag_state
        if state is None:return
        x0,y0=state['start']
        if not state['moved'] and max(abs(event.x_root-x0),abs(event.y_root-y0))<8:return
        state['moved']=True;state['target']=self.panel_group_drop_target(event.x_root,event.y_root)
        if state['target'] is None:
            x=max(0,event.x_root-state['offset'][0]-self.workspace.winfo_rootx())
            y=max(0,event.y_root-state['offset'][1]-self.workspace.winfo_rooty())
            width,height=state['size']
            geometry=(f'{width}x{height}+'
                      f'{self.workspace.winfo_rootx()+x}+{self.workspace.winfo_rooty()+y}')
        else:geometry=self.panel_group_preview_geometry(state['target'])
        self.show_chrome_drag_preview('Dock pannelli',state['target'],geometry)
        return 'break'

    def panel_group_drag_release(self,event):
        state=self.panel_group_drag_state;self.panel_group_drag_state=None
        if state is None:return
        state['moved']=state['moved'] or drag_threshold_reached(
            state['start'],(event.x_root,event.y_root),threshold=8)
        try:
            grabbed=self.root.grab_current()
            if grabbed is not None and str(grabbed)==str(self.root):
                self.root.grab_release()
        except tk.TclError:pass
        self.hide_chrome_drag_preview()
        target=self.panel_group_drop_target(event.x_root,event.y_root)
        if not state['moved']:return
        if target is not None:self.dock_panel_group('left' if target.endswith('sinistra') else 'right')
        else:
            x=max(0,event.x_root-state['offset'][0]-self.workspace.winfo_rootx())
            y=max(0,event.y_root-state['offset'][1]-self.workspace.winfo_rooty())
            width,height=state['size'];geometry={'x':x,'y':y,'width':width,'height':height}
            if self.panel_group_floating:
                self.panel_dock_frame.place_configure(in_=self.workspace,**geometry)
                self.panel_group_geometry=geometry;self.save_chrome_layout()
            else:self.detach_panel_group(geometry=geometry)
        return 'break'

    def toggle_chrome(self,name):
        if name not in self.chrome_frames:return
        if self.chrome_visibility[name].get():self.show_chrome(name)
        else:self.hide_chrome(name)

    def hide_chrome(self,name,save=True):
        if name not in self.chrome_frames:return
        frame=self.chrome_frames[name]
        try:
            if name in self.chrome_floating:self.root.tk.call('wm','withdraw',frame._w)
            else:
                self.forget_chrome_widget(frame)
                self.release_panel_dock_slot(name)
                if self.chrome_docks.get(name,'').startswith('tab_'):
                    owner=self.chrome_tab_owners.get(name)
                    wrapper=self.chrome_tab_wrappers[name]
                    if owner is not None and str(wrapper) in owner.tabs():owner.forget(wrapper)
            self.chrome_visibility[name].set(False)
        except tk.TclError:return
        if save:self.save_chrome_layout()

    def show_chrome(self,name,save=True):
        if name not in self.chrome_frames:return
        frame=self.chrome_frames[name]
        try:
            if name in self.chrome_floating:self.root.tk.call('wm','deiconify',frame._w)
            else:
                location=self.chrome_docks[name]
                occupied=self.chrome_slot_occupant(name,location)
                if occupied is not None:
                    self.status.set(f'Posizione già occupata da {occupied}. Scegli un altro lato o una scheda.')
                    return
                self.pack_chrome(name,location)
            self.chrome_visibility[name].set(True)
            if name=='Barra comandi':self.root.after_idle(self.layout_command_bar)
        except tk.TclError:return
        if save:self.save_chrome_layout()

    @staticmethod
    def forget_chrome_widget(frame):
        manager=frame.winfo_manager()
        if manager=='pack':frame.pack_forget()
        elif manager=='place':frame.place_forget()
        elif manager=='grid':frame.grid_remove()

    def toggle_rulers(self):
        if self.show_rulers.get():
            self.canvas_host.rowconfigure(0,weight=0);self.canvas_host.rowconfigure(1,weight=1)
            self.canvas_host.columnconfigure(0,weight=0);self.canvas_host.columnconfigure(1,weight=1)
            self.ruler_corner.grid(row=0,column=0,sticky='nsew')
            self.horizontal_ruler.grid(row=0,column=1,sticky='ew')
            self.vertical_ruler.grid(row=1,column=0,sticky='ns')
            self.canvas.grid(row=1,column=1,sticky='nsew')
        else:
            self.ruler_corner.grid_remove();self.horizontal_ruler.grid_remove();self.vertical_ruler.grid_remove()
            self.canvas_host.rowconfigure(0,weight=1);self.canvas_host.rowconfigure(1,weight=0)
            self.canvas_host.columnconfigure(0,weight=1);self.canvas_host.columnconfigure(1,weight=0)
            self.canvas.grid(row=0,column=0,sticky='nsew')
        if not getattr(self,'restoring_chrome_layout',False):self.save_chrome_layout()
        self.schedule_ruler_redraw();self.schedule()

    def toggle_ruler_snap(self):
        if self.ruler_snap.get() and not self.show_rulers.get():
            self.show_rulers.set(True);self.toggle_rulers()
        enabled=bool(self.ruler_snap.get())
        if not enabled:self.ruler_snap_latches={'vertical':None,'horizontal':None}
        self.ruler_snap_button.configure(text='Calamita ON' if enabled else 'Calamita OFF',
            bg='#20d9f2' if enabled else '#30343a',fg='#10171c' if enabled else '#d7e2ed',
            activebackground='#59efff' if enabled else '#43515e',
            activeforeground='#10171c' if enabled else '#20d9f2',
            relief='sunken' if enabled else 'flat')
        if not getattr(self,'restoring_chrome_layout',False):self.save_chrome_layout()

    def schedule_ruler_redraw(self):
        if (not self.show_rulers.get() and self.doc is not None and
                not getattr(self.doc,'guides',{}).get('horizontal') and
                not getattr(self.doc,'guides',{}).get('vertical') and self.guide_drag_state is None):return
        if self.ruler_redraw_id is not None:return
        try:self.ruler_redraw_id=self.root.after_idle(self.draw_rulers)
        except tk.TclError:self.ruler_redraw_id=None

    @staticmethod
    def ruler_major_step(scale):
        import math
        target=64/max(scale,1e-6);power=10**math.floor(math.log10(max(target,1e-6)))
        return max(1,min((factor*power for factor in (1,2,5,10)),key=lambda step:abs(step*scale-64)))

    def draw_rulers(self):
        self.ruler_redraw_id=None
        if not self.show_rulers.get():
            self.draw_guides();return
        horizontal,vertical=self.horizontal_ruler,self.vertical_ruler
        horizontal.delete('tick');horizontal.delete('tick-bg');vertical.delete('tick');vertical.delete('tick-bg')
        horizontal.create_rectangle(0,0,max(1,horizontal.winfo_width()),24,fill='#30343a',outline='',tags='tick-bg')
        vertical.create_rectangle(0,0,28,max(1,vertical.winfo_height()),fill='#30343a',outline='',tags='tick-bg')
        if self.doc is None:self.draw_guides();return
        if not all(hasattr(self,name) for name in ('ox','oy','scale')):self.draw_guides();return
        scale=max(.00001,getattr(self,'scale',1.0));major=self.ruler_major_step(scale);minor=major/5
        self.ruler_tick_size=major
        vx,vy=self.canvas.canvasx(0),self.canvas.canvasy(0)
        zero_x=self.ruler_zero_coordinate('x');zero_y=self.ruler_zero_coordinate('y')
        start_x=(vx-self.ox)/scale-zero_x;end_x=start_x+horizontal.winfo_width()/scale
        start_y=(vy-self.oy)/scale-zero_y;end_y=start_y+vertical.winfo_height()/scale
        import math
        first=math.floor(start_x/minor);last=math.ceil(end_x/minor)
        for index in range(first,last+1):
            value=index*minor;screen=self.ox+(value+zero_x)*scale-vx
            major_tick=abs(value/major-round(value/major))<1e-6
            length=13 if major_tick else (8 if index%5==0 else 4)
            horizontal.create_line(screen,24,screen,24-length,fill='#aeb9c4' if major_tick else '#727d88',tags='tick')
            if major_tick and -4<=screen<=horizontal.winfo_width()+4:
                horizontal.create_text(screen+2,2,text=f'{value:g}',anchor='nw',fill='#d9e2eb',font=('Segoe UI',7),tags='tick')
        first=math.floor(start_y/minor);last=math.ceil(end_y/minor)
        for index in range(first,last+1):
            value=index*minor;screen=self.oy+(value+zero_y)*scale-vy
            major_tick=abs(value/major-round(value/major))<1e-6
            length=13 if major_tick else (8 if index%5==0 else 4)
            vertical.create_line(28,screen,28-length,screen,fill='#aeb9c4' if major_tick else '#727d88',tags='tick')
            if major_tick and -4<=screen<=vertical.winfo_height()+4:
                vertical.create_text(2,screen+2,text=f'{value:g}',anchor='nw',fill='#d9e2eb',font=('Segoe UI',7),tags='tick')
        self.draw_guides()

    def ruler_zero_coordinate(self,axis):
        mode_var=self.ruler_zero_x_mode if axis=='x' else self.ruler_zero_y_mode
        custom_name='ruler_zero_x_custom' if axis=='x' else 'ruler_zero_y_custom'
        dimension=(self.doc.size[0 if axis=='x' else 1] if self.doc is not None else 0)
        mode=mode_var.get()
        if mode in ('centro',):return float(dimension)/2
        if mode in ('destra','basso'):return float(dimension)
        if mode=='personalizzato':
            try:
                import math
                value=float(getattr(self,custom_name,0.0))
                if math.isfinite(value):return value
            except (TypeError,ValueError):pass
        return 0.0

    def ruler_zero_changed(self):
        self.schedule_ruler_redraw();self.save_chrome_layout()

    def ruler_zero_context_menu(self,event,vertical=False):
        axis='y' if vertical else 'x'
        variable=self.ruler_zero_y_mode if vertical else self.ruler_zero_x_mode
        choices=(('Alto','alto'),('Centro','centro'),('Basso','basso')) if vertical else (
            ('Sinistra','sinistra'),('Centro','centro'),('Destra','destra'))
        menu=tk.Menu(self.root,tearoff=False,bg='#333333',fg='#eeeeee',
                     activebackground='#20d9f2',activeforeground='#10171c')
        menu.add_command(label='Origine 0',state='disabled')
        menu.add_separator()
        for label,value in choices:
            menu.add_radiobutton(label=label,variable=variable,value=value,command=self.ruler_zero_changed)
        menu.add_radiobutton(label='Posizione personalizzata',variable=variable,value='personalizzato',
                             command=self.ruler_zero_changed)
        menu.add_separator()
        menu.add_command(label='Imposta lo 0 in questo punto',
                         command=lambda e=event,a=axis:self.set_ruler_zero_here(e,a))
        try:menu.tk_popup(event.x_root,event.y_root)
        finally:menu.grab_release()
        return 'break'

    def set_ruler_zero_here(self,event,axis):
        if self.doc is None:return
        scale=max(1e-6,float(getattr(self,'scale',1.0)))
        if axis=='x':
            screen=self.canvas.canvasx(0)+float(event.x)
            value=(screen-float(self.ox))/scale
            self.ruler_zero_x_custom=value;self.ruler_zero_x_mode.set('personalizzato')
        else:
            screen=self.canvas.canvasy(0)+float(event.y)
            value=(screen-float(self.oy))/scale
            self.ruler_zero_y_custom=value;self.ruler_zero_y_mode.set('personalizzato')
        self.schedule_ruler_redraw();self.save_chrome_layout()
        self.status.set(f'Zero del righello {"orizzontale" if axis=="x" else "verticale"} impostato nel punto scelto.')

    def set_ruler_origin(self,event,vertical=False):
        """Start a Photoshop-style guide drag from either ruler."""
        if self.doc is None:return 'break'
        self.show_rulers.set(True)
        if not self.horizontal_ruler.winfo_ismapped():self.toggle_rulers()
        axis='vertical' if vertical else 'horizontal'
        self.guide_drag_state={'axis':axis,'source':'ruler','index':None,'coordinate':None,
                               'inside':False,'snap_target':None}
        self.remember_guide_drag_cursors(self.guide_drag_state)
        self.guide_drag_motion(event)
        return 'break'

    def remember_guide_drag_cursors(self,state):
        state['cursor_before']=[]
        for widget in (self.canvas,self.horizontal_ruler,self.vertical_ruler):
            try:state['cursor_before'].append((widget,widget.cget('cursor')))
            except tk.TclError:pass

    def set_guide_drag_cursor(self,state,active=True):
        cursor=('hand2' if state.get('snap_target') is not None else
                'crosshair' if state.get('inside') else 'X_cursor')
        for widget in (self.canvas,self.horizontal_ruler,self.vertical_ruler):
            try:
                previous=dict((item[0],item[1]) for item in state.get('cursor_before',())).get(widget,'')
                widget.configure(cursor=cursor if active else previous)
            except tk.TclError:pass

    def guide_coordinate_from_event(self,event,axis):
        if self.doc is None:return None
        x=event.x_root-self.canvas.winfo_rootx();y=event.y_root-self.canvas.winfo_rooty()
        if not (0<=x<self.canvas.winfo_width() and 0<=y<self.canvas.winfo_height()):return None
        screen=self.canvas.canvasx(x) if axis=='vertical' else self.canvas.canvasy(y)
        origin=self.ox if axis=='vertical' else self.oy
        scale=max(1e-6,self.scale);coordinate=(screen-origin)/scale
        maximum=self.doc.size[0] if axis=='vertical' else self.doc.size[1]
        return max(0.0,min(float(maximum),coordinate))

    def guide_drag_motion(self,event):
        state=self.guide_drag_state
        if state is None:return
        coordinate=self.guide_coordinate_from_event(event,state['axis'])
        state['inside']=coordinate is not None
        state['snap_target']=None
        if coordinate is not None:
            coordinate,state['snap_target']=self.snap_guide_coordinate(coordinate,state['axis'],state)
            state['coordinate']=coordinate
        self.set_guide_drag_cursor(state)
        self.schedule_ruler_redraw()
        return 'break'

    def guide_drag_release(self,event):
        state=self.guide_drag_state
        if state is None:return
        coordinate=self.guide_coordinate_from_event(event,state['axis'])
        if coordinate is not None:coordinate,_=self.snap_guide_coordinate(coordinate,state['axis'],state)
        self.set_guide_drag_cursor(state,active=False)
        self.guide_drag_state=None
        guides=getattr(self.doc,'guides',None) if self.doc is not None else None
        changed=False
        if guides is not None:
            values=guides.setdefault(state['axis'],[])
            if state['source']=='ruler':
                if coordinate is not None:values.append(float(coordinate));changed=True
            elif state['index'] is not None and state['index']<len(values):
                if coordinate is None:values.pop(state['index'])
                else:values[state['index']]=float(coordinate)
                changed=True
        if changed:
            self.doc.revision+=1
            if hasattr(self,'document_tabs'):self.document_tabs.schedule()
            self.status.set('Guida aggiornata. Trascinala fuori dalla tela per rimuoverla; Salva conserva le guide nel progetto.')
        self.schedule_ruler_redraw()
        x=event.x_root-self.canvas.winfo_rootx();y=event.y_root-self.canvas.winfo_rooty()
        if 0<=x<self.canvas.winfo_width() and 0<=y<self.canvas.winfo_height():
            self.cursor_position=(x,y);self.cursor_modifier_state=event.state
            self.canvas.configure(cursor='');self.draw_brush_cursor()
            self.update_guide_hover_position(x,y)
        return 'break'

    def guide_near_canvas_point(self,event,tolerance=10):
        return self.guide_near_canvas_coords(event.x,event.y,tolerance)

    def guide_near_canvas_coords(self,x,y,tolerance=10):
        if self.doc is None:return None
        x=self.canvas.canvasx(x);y=self.canvas.canvasy(y)
        candidates=[]
        for axis in ('vertical','horizontal'):
            for index,value in enumerate(getattr(self.doc,'guides',{}).get(axis,())):
                position=(self.ox+value*self.scale if axis=='vertical' else self.oy+value*self.scale)
                distance=abs((x if axis=='vertical' else y)-position)
                if distance<=tolerance:candidates.append((distance,axis,index))
        return min(candidates) if candidates else None

    def guide_hover_motion(self,event):
        if self.guide_drag_state is None:
            self.update_guide_hover_position(event.x,event.y)

    def guide_hover_leave(self,event=None):
        if hasattr(self,'canvas'):self.hide_snap_indicator('guide_hover_indicator')
        self.guide_hover_active=False

    def update_guide_hover_position(self,x,y):
        if self.doc is None or self.guide_drag_state is not None:
            self.hide_snap_indicator('guide_hover_indicator');self.guide_hover_active=False
            return
        hit=self.guide_near_canvas_coords(x,y,12)
        if hit is None:
            self.hide_snap_indicator('guide_hover_indicator');self.guide_hover_active=False
            return
        _,axis,index=hit;cx=self.canvas.canvasx(x);cy=self.canvas.canvasy(y)
        value=getattr(self.doc,'guides',{}).get(axis,())[index]
        if axis=='vertical':cx=self.ox+float(value)*self.scale
        else:cy=self.oy+float(value)*self.scale
        self.draw_snap_indicator(cx,cy,'guide_hover_indicator')
        self.canvas.tag_raise('guide_hover_indicator');self.canvas.configure(cursor='hand2')
        self.guide_hover_active=True

    def begin_guide_move(self,event):
        hit=self.guide_near_canvas_point(event)
        if hit is None:return False
        _,axis,index=hit
        self.guide_drag_state={'axis':axis,'source':'canvas','index':index,'coordinate':None,
                               'inside':True,'snap_target':None}
        self.remember_guide_drag_cursors(self.guide_drag_state)
        self.guide_drag_motion(event)
        return True

    def snap_guide_coordinate(self,coordinate,axis,state=None):
        """Snap a dragged guide to document edges, center, guide lines, or major ticks."""
        state=state if state is not None else {}
        if not self.ruler_snap.get() or self.doc is None:
            state['snap_target']=None
            return coordinate,None
        dimension=self.doc.size[0] if axis=='vertical' else self.doc.size[1]
        scale=max(1e-6,getattr(self,'scale',1.0))
        release=8/scale
        latched=state.get('snap_target')
        if latched is not None and abs(latched-coordinate)<=release:
            return float(latched),float(latched)
        state['snap_target']=None
        targets=[(0.0,2),(dimension/2,0),(float(dimension),2)]
        step=self.ruler_major_step(scale)
        tick=round(coordinate/step)*step
        if 0<=tick<=dimension:targets.append((float(tick),3))
        for index,value in enumerate(getattr(self.doc,'guides',{}).get(axis,())):
            if state.get('source')=='canvas' and index==state.get('index'):continue
            targets.append((float(value),1))
        tolerance_px={0:6.0,1:7.0,2:3.0,3:3.0}
        candidates=[]
        for target,priority in targets:
            distance=abs(target-coordinate)
            if distance>tolerance_px.get(priority,3.0)/scale:continue
            bias=(2.0/scale) if priority in (2,3) else 0.0
            candidates.append((distance+bias,priority,target))
        if not candidates:return coordinate,None
        _,_,target=min(candidates)
        state['snap_target']=target
        return target,target

    def draw_guides(self):
        if not hasattr(self,'canvas'):return
        self.canvas.delete('guides');self.hide_snap_indicator('guide_snap_indicator')
        self.hide_snap_indicator('guide_hover_indicator')
        self.horizontal_ruler.delete('guide_marker');self.vertical_ruler.delete('guide_marker')
        if self.doc is None or not all(hasattr(self,name) for name in ('ox','oy','scale')):return
        guides=getattr(self.doc,'guides',{})
        left=self.canvas.canvasx(0);top=self.canvas.canvasy(0)
        right=left+max(1,self.canvas.winfo_width());bottom=top+max(1,self.canvas.winfo_height())
        for axis,values in guides.items():
            for value in values:
                position=self.ox+float(value)*self.scale if axis=='vertical' else self.oy+float(value)*self.scale
                if axis=='vertical' and self.ox<=position<=self.ox+self.doc.size[0]*self.scale:
                    self.canvas.create_line(position,top,position,bottom,fill='#27e8ff',width=1,
                                            tags=('guides','guide_vertical'))
                    if self.show_rulers.get():self.horizontal_ruler.create_line(position-left,0,position-left,24,fill='#27e8ff',width=3,tags='guide_marker')
                elif axis=='horizontal' and self.oy<=position<=self.oy+self.doc.size[1]*self.scale:
                    self.canvas.create_line(left,position,right,position,fill='#27e8ff',width=1,
                                            tags=('guides','guide_horizontal'))
                    if self.show_rulers.get():self.vertical_ruler.create_line(0,position-top,28,position-top,fill='#27e8ff',width=3,tags='guide_marker')
        state=self.guide_drag_state
        if state is not None and state.get('inside') and state.get('coordinate') is not None:
            position=(self.ox+state['coordinate']*self.scale if state['axis']=='vertical'
                      else self.oy+state['coordinate']*self.scale)
            if state['axis']=='vertical':
                self.canvas.create_line(position,top,position,bottom,fill='#ff4b9b',width=1,dash=(3,2),tags=('guides','guide_preview'))
            else:self.canvas.create_line(left,position,right,position,fill='#ff4b9b',width=1,dash=(3,2),tags=('guides','guide_preview'))
            if state.get('snap_target') is not None:
                self.draw_snap_indicator(position if state['axis']=='vertical' else left+38,
                                         top+14 if state['axis']=='vertical' else position,
                                         'guide_snap_indicator')
        if self.canvas_image_item is not None and self.canvas.type(self.canvas_image_item):
            self.canvas.tag_raise('guides',self.canvas_image_item)
            self.canvas.tag_raise('guide_snap_indicator')
        if self.guide_drag_state is None and self.cursor_position is not None:
            self.update_guide_hover_position(*self.cursor_position)

    def draw_snap_indicator(self,x,y,tag):
        radius=7
        items=self.canvas.find_withtag(tag)
        if len(items)!=4:
            if items:self.canvas.delete(tag)
            items=(self.canvas.create_oval(0,0,0,0,fill='#10242d',outline='#20d9f2',width=2,tags=(tag,)),
                   self.canvas.create_line(0,0,0,0,fill='#20d9f2',width=1,tags=(tag,)),
                   self.canvas.create_line(0,0,0,0,fill='#20d9f2',width=1,tags=(tag,)),
                   self.canvas.create_oval(0,0,0,0,fill='#ff4b9b',outline='',tags=(tag,)))
        for item,coords in zip(items,((x-radius,y-radius,x+radius,y+radius),
                (x-radius-2,y,x+radius+2,y),(x,y-radius-2,x,y+radius+2),
                (x-1.5,y-1.5,x+1.5,y+1.5))):
            self.canvas.coords(item,*coords);self.canvas.itemconfigure(item,state='normal')

    def hide_snap_indicator(self,tag):
        for item in self.canvas.find_withtag(tag):self.canvas.itemconfigure(item,state='hidden')

    def snap_layer_move_delta(self,dx,dy):
        """Snap a proposed layer drag to document edges, center, guides, or ruler ticks."""
        if not self.ruler_snap.get() or self.doc is None:return dx,dy,None,None
        indices=[index for index in self.selected_layer_indices()
                 if not self.doc.layers[index].lock_position]
        if not indices:return dx,dy,None,None
        active=self.doc.active if self.doc.active in indices else indices[-1]
        anchor=self.doc.layers[active]
        scale=max(1e-6,getattr(self,'scale',1.0));step=self.ruler_major_step(scale)
        self.ruler_tick_size=step
        bounds=cache_layer_alpha_info(anchor)[0]
        if bounds is None:bounds=(0,0,anchor.pixels.width,anchor.pixels.height)
        left,top,right,bottom=bounds
        tolerance_px={0:6.0,1:7.0,2:3.0,3:3.0}

        def snap_axis(delta,axis,origin,near_edge,far_edge,dimension):
            predicted=origin+delta
            features=((near_edge,0),(far_edge,1),((near_edge+far_edge)/2,2))
            targets=[(0.0,2),(dimension/2,0),(float(dimension),2)]
            targets.extend((float(value),1) for value in getattr(self.doc,'guides',{}).get(axis,()))
            latch=self.ruler_snap_latches.get(axis)
            if latch is not None:
                correction=latch['target']-(predicted+latch['offset'])
                release_px=8.0 if latch.get('priority',1) in (0,1) else 4.5
                if abs(correction)<=release_px/scale:
                    return delta+latch['origin']-predicted,latch['target']
                self.ruler_snap_latches[axis]=None
            best=None
            for offset,feature_priority in features:
                feature=predicted+offset
                candidates=list(targets)
                tick=round(feature/step)*step
                candidates.append((float(tick),3))
                for target,target_priority in candidates:
                    correction=target-feature
                    if abs(correction)>tolerance_px.get(target_priority,3.0)/scale:continue
                    bias=(2.0/scale) if target_priority in (2,3) else 0.0
                    rank=(abs(correction)+bias,target_priority,feature_priority)
                    if best is None or rank<best[0]:best=(rank,correction,target,offset,target_priority)
            if best is None:return delta,None
            _,correction,target,offset,target_priority=best
            snapped_origin=round(predicted+correction)
            self.ruler_snap_latches[axis]={'target':target,'offset':offset,'origin':snapped_origin,
                                           'priority':target_priority}
            return delta+snapped_origin-predicted,target

        dx,target_x=snap_axis(dx,'vertical',anchor.x,left,right,self.doc.size[0])
        dy,target_y=snap_axis(dy,'horizontal',anchor.y,top,bottom,self.doc.size[1])
        return dx,dy,target_x,target_y

    def draw_ruler_snap_feedback(self,target_x=None,target_y=None):
        if not hasattr(self,'canvas'):return
        if self.doc is None or (target_x is None and target_y is None):
            for name in ('vertical','horizontal'):
                item=getattr(self,f'ruler_snap_{name}_item',None)
                if item is not None and self.canvas.type(item):self.canvas.itemconfigure(item,state='hidden')
            self.hide_snap_indicator('ruler_snap_indicator')
            return
        left=self.canvas.canvasx(0);top=self.canvas.canvasy(0)
        right=left+max(1,self.canvas.winfo_width());bottom=top+max(1,self.canvas.winfo_height())
        for name,target,start,end in (('vertical',target_x,(0,top),(0,bottom)),
                                      ('horizontal',target_y,(left,0),(right,0))):
            item=getattr(self,f'ruler_snap_{name}_item',None)
            if item is None or not self.canvas.type(item):
                item=self.canvas.create_line(0,0,0,0,fill='#ff4b9b',width=1,dash=(4,3),
                    state='hidden',tags=('ruler_snap_feedback',f'ruler_snap_{name}'))
                setattr(self,f'ruler_snap_{name}_item',item)
            if target is None:self.canvas.itemconfigure(item,state='hidden');continue
            position=self.ox+target*self.scale if name=='vertical' else self.oy+target*self.scale
            coords=(position,start[1],position,end[1]) if name=='vertical' else (start[0],position,end[0],position)
            self.canvas.coords(item,*coords);self.canvas.itemconfigure(item,state='normal')
        self.canvas.tag_raise('ruler_snap_feedback')
        marker_x=(self.ox+target_x*self.scale if target_x is not None else left+36)
        marker_y=(self.oy+target_y*self.scale if target_y is not None else top+16)
        self.draw_snap_indicator(marker_x,marker_y,'ruler_snap_indicator')
        self.canvas.tag_raise('ruler_snap_indicator')

    def snap_layer_positions_to_rulers(self):
        dx,dy,target_x,target_y=self.snap_layer_move_delta(0,0)
        self.draw_ruler_snap_feedback(target_x,target_y)
        indices=self.selected_layer_indices() if self.doc is not None else []
        if dx or dy:
            for index in indices:
                layer=self.doc.layers[index]
                if layer.lock_position:continue
                layer.x+=dx;layer.y+=dy
            self.doc.changed();self.cached_revision=None;self.isolated_preview_cache=None
            self.schedule_ruler_redraw()
        self.ruler_snap_latches={'vertical':None,'horizontal':None}

    def set_commandbar_progress_visible(self,visible):
        visible=bool(visible)
        if visible and self.progress_hide_after is not None:
            try:self.root.after_cancel(self.progress_hide_after)
            except tk.TclError:pass
            self.progress_hide_after=None
        if visible==self.commandbar_progress_visible:return
        self.commandbar_progress_visible=visible
        self.commandbar_compact=None;self.layout_command_bar()

    def set_commandbar_total_progress_visible(self,visible):
        visible=bool(visible)
        if visible==self.commandbar_total_progress_visible:return
        self.commandbar_total_progress_visible=visible
        if visible:
            self.commandbar_progress_label.configure(width=0)
            self.commandbar_total_progress_label.configure(width=0)
            self.commandbar_progress_frame.grid_rowconfigure(1,weight=1)
            self.commandbar_total_progress_label.grid()
            self.commandbar_total_progress.grid()
            self.commandbar_progress_frame.configure(height=36)
        else:
            self.phase_progress.stop();self.phase_progress.configure(mode='determinate')
            self.commandbar_progress_item_caption='Livello'
            self.commandbar_progress_label.configure(width=4)
            self.commandbar_total_progress_label.configure(width=4)
            self.commandbar_progress_frame.grid_rowconfigure(1,weight=0)
            self.commandbar_total_progress_label.grid_remove()
            self.commandbar_total_progress.grid_remove()
            self.commandbar_progress_frame.configure(height=24)
        if self.commandbar_progress_visible:
            self.commandbar_compact=None;self.layout_command_bar()

    def hide_commandbar_progress(self):
        self.progress_hide_after=None
        self.set_commandbar_total_progress_visible(False)
        self.set_commandbar_progress_visible(False)

    def place_commandbar_progress_between_actions(self):
        """Show progress in the fixed gap between History and the first AI action."""
        frame=getattr(self,'commandbar_progress_frame',None)
        if frame is None:return
        try:
            if not self.commandbar_progress_visible or self.commandbar_compact:
                frame.place_forget();return
            history=self.commandbar_buttons['⟲ Storia']
            first_ai=self.commandbar_buttons['Ingrandisci IA']
            left=history.winfo_x()+history.winfo_width()+4
            right=first_ai.winfo_x()-4
            width=right-left
            if width<42:
                frame.place_forget();return
            self.commandbar_progress_label.configure(width=(0 if self.commandbar_total_progress_visible else 4 if width>=82 else 3))
            reserved=self.commandbar_progress_label.winfo_reqwidth()+10
            self.phase_progress.configure(length=max(22,width-reserved))
            self.commandbar_total_progress.configure(length=max(22,width-reserved))
            progress_height=36 if self.commandbar_total_progress_visible else 24
            progress_y=max(1,(self.command_bar.winfo_height()-progress_height)//2-
                           (12 if self.commandbar_total_progress_visible else 0))
            frame.place(x=left,y=progress_y,
                        width=width,height=progress_height)
        except (KeyError,AttributeError,tk.TclError):
            try:frame.place_forget()
            except tk.TclError:pass

    def layout_command_bar(self):
        """Wrap command buttons into compact rows inside a panel tab or narrow dock."""
        if not getattr(self,'commandbar_widgets',None):return
        location=getattr(self,'chrome_docks',{}).get('Barra comandi','')
        vertical=location in ('sinistra','destra','dock_sinistra','dock_destra')
        docked_compact=(location.startswith(('tab_','dock_')) and
                        'Barra comandi' not in getattr(self,'chrome_floating',{}))
        resize_size=getattr(self,'chrome_resize_sizes',{}).get('Barra comandi',{})
        try:
            width=(max(180,int(resize_size.get('width',280))) if vertical else
                   max(1,self.command_bar.winfo_width()))
            compact=vertical or docked_compact or width<760
        except tk.TclError:return
        if compact==self.commandbar_compact:
            if not compact:
                if self.commandbar_progress_visible:
                    try:self.root.after_idle(self.place_commandbar_progress_between_actions)
                    except tk.TclError:pass
                return
            if abs(width-getattr(self,'commandbar_last_width',0))<8:return
        self.commandbar_compact=compact
        self.commandbar_last_width=width
        for widget in self.commandbar_widgets:
            try:
                widget.pack_forget();widget.grid_forget();widget.place_forget()
            except tk.TclError:pass
        if compact:
            self.command_bar.configure(padx=4,pady=4,width=280 if vertical else self.command_bar.cget('width'))
            for text,short_text in self.commandbar_short_labels.items():
                self.commandbar_buttons[text].configure(text=short_text)
            # Grid shares column widths across rows, wasting space in a narrow
            # tab. Lay out each row independently and wrap by the actual dock
            # width so all actions stay visible in either dock orientation.
            available=max(150,width-12)
            fixed=[self.commandbar_handle]
            if self.commandbar_brand is not None:fixed.append(self.commandbar_brand)
            actions=([self.ai_preview_indicator] if self.ai_preview_indicator_visible else [])
            actions.extend(self.commandbar_buttons[text] for text in
                ('Nuovo','Apri…','Salva','Esporta…','Annulla','Ripristina','⟲ Storia','☕ Dona',
                 'Riconosci soggetto','Cancella sfondo IA','Ingrandisci IA'))
            rows=[fixed]
            row_width=sum(widget.winfo_reqwidth()+4 for widget in fixed)
            for widget in actions:
                requested=widget.winfo_reqwidth()+4
                if rows[-1] and row_width+requested>available:
                    rows.append([]);row_width=0
                rows[-1].append(widget);row_width+=requested
            row_heights=[max((widget.winfo_reqheight() for widget in row),default=24) for row in rows]
            y=4
            for row,row_height in zip(rows,row_heights):
                x=4
                for widget in row:
                    widget.place(x=x,y=y)
                    x+=widget.winfo_reqwidth()+4
                y+=row_height+3
            if self.commandbar_progress_visible:
                progress_width=min(270,max(150,available))
                progress_height=36 if self.commandbar_total_progress_visible else 24
                self.commandbar_progress_frame.place(x=4,y=y,width=progress_width,height=progress_height)
                y+=progress_height+3
            self.command_bar.pack_propagate(False)
            target_height=max(32,int(resize_size.get('height',y+1)))
            self.command_bar.configure(height=target_height,
                width=width if vertical else self.command_bar.cget('width'))
        else:
            self.command_bar.configure(padx=10,pady=6)
            for text in self.commandbar_short_labels:
                self.commandbar_buttons[text].configure(text=text)
            custom_height=resize_size.get('height')
            if custom_height is None:self.command_bar.pack_propagate(True)
            else:
                self.command_bar.pack_propagate(False)
                self.command_bar.configure(height=max(32,int(custom_height)))
            for widget,side,options in self.commandbar_pack_specs:
                if widget is self.ai_preview_indicator and not self.ai_preview_indicator_visible:continue
                if widget is self.commandbar_progress_frame:continue
                widget.pack(side=side,**options)
            if self.commandbar_progress_visible:
                try:self.root.after_idle(self.place_commandbar_progress_between_actions)
                except tk.TclError:pass
        if compact and location.startswith('dock_'):
            side=location.removeprefix('dock_')
            try:self.root.after_idle(lambda:self.size_panel_dock_slot(side,self.command_bar))
            except tk.TclError:pass

    def chrome_resize_edges(self,name):
        if name in self.chrome_floating:return ('n','s','e','w')
        location=self.chrome_docks.get(name,'')
        if location.startswith('tab_'):return ()
        side=location.removeprefix('dock_')
        if side=='alto':return ('s',)
        if side=='basso':return ('n',)
        if side=='sinistra':return ('e',)
        if side=='destra':return ('w',)
        return ()

    def position_chrome_resize_grips(self,name):
        grips=getattr(self,'chrome_resize_grips',{}).get(name,{})
        if not grips:return
        placements={
            'n':dict(relx=0,rely=0,relwidth=1,height=6),
            's':dict(relx=0,rely=1,relwidth=1,height=6,y=-6),
            'e':dict(relx=1,rely=0,relheight=1,width=6,x=-6),
            'w':dict(relx=0,rely=0,relheight=1,width=6),
        }
        active=set(self.chrome_resize_edges(name))
        for edge,grip in grips.items():
            try:
                if edge in active:grip.place(**placements[edge]);grip.lift()
                else:grip.place_forget()
            except (KeyError,tk.TclError):pass

    def chrome_resize_start(self,event,name,edge):
        frame=self.chrome_frames.get(name)
        if frame is None:return 'break'
        floating=name in self.chrome_floating
        try:
            if floating:
                import re
                match=re.fullmatch(r'(\d+)x(\d+)\+(-?\d+)\+(-?\d+)',
                                   str(self.root.tk.call('wm','geometry',frame._w)))
                if match is None:return 'break'
                width,height,x,y=map(int,match.groups())
            else:
                width=max(1,frame.winfo_width());height=max(1,frame.winfo_height())
                x=frame.winfo_rootx();y=frame.winfo_rooty()
        except (tk.TclError,TypeError,ValueError):return 'break'
        self.chrome_resize_state={'name':name,'edge':edge,'floating':floating,
            'location':self.chrome_docks.get(name,''),'start':(event.x_root,event.y_root),
            'geometry':(x,y,width,height)}
        try:self.root.grab_set()
        except tk.TclError:pass
        return 'break'

    def apply_chrome_resize_size(self,name):
        if name in self.chrome_floating:return
        location=self.chrome_docks.get(name,'')
        if location.startswith('tab_'):return
        sizes=getattr(self,'chrome_resize_sizes',{}).get(name,{})
        frame=self.chrome_frames[name]
        horizontal=chrome_is_horizontal(location)
        dimension='height' if horizontal else 'width'
        if name=='Barra comandi':
            if dimension in sizes:
                frame.pack_propagate(False);frame.configure(**{dimension:int(sizes[dimension])})
            self.layout_command_bar()
        else:
            if dimension in sizes:
                frame.pack_propagate(False);frame.configure(**{dimension:int(sizes[dimension])})
            else:frame.pack_propagate(True)
        if location.startswith('dock_'):
            self.size_panel_dock_slot(location.removeprefix('dock_'),frame)
        self.position_chrome_resize_grips(name)

    def chrome_resize_motion(self,event):
        state=self.chrome_resize_state
        if state is None:return
        name=state['name'];edge=state['edge'];floating=state['floating']
        start_x,start_y=state['start'];x,y,width,height=state['geometry']
        dx=event.x_root-start_x;dy=event.y_root-start_y
        if 'e' in edge:width+=dx
        elif 'w' in edge:width-=dx;x+=dx
        if 's' in edge:height+=dy
        elif 'n' in edge:height-=dy;y+=dy
        min_width=180 if name=='Barra comandi' else 88
        min_height=32 if name=='Barra comandi' else 70
        max_width=max(min_width,self.root.winfo_screenwidth())
        max_height=max(min_height,self.root.winfo_screenheight())
        old_right=state['geometry'][0]+state['geometry'][2]
        old_bottom=state['geometry'][1]+state['geometry'][3]
        width=max(min_width,min(max_width,width));height=max(min_height,min(max_height,height))
        if 'w' in edge:x=old_right-width
        if 'n' in edge:y=old_bottom-height
        if floating:
            x=max(0,min(self.root.winfo_screenwidth()-width,x))
            y=max(0,min(self.root.winfo_screenheight()-height,y))
            geometry=f'{width}x{height}+{x}+{y}'
            try:self.root.tk.call('wm','geometry',self.chrome_frames[name]._w,geometry)
            except tk.TclError:return 'break'
            self.chrome_window_geometry[name]=geometry
        else:
            dimension='height' if edge in ('n','s') else 'width'
            self.chrome_resize_sizes.setdefault(name,{})[dimension]=height if dimension=='height' else width
            self.apply_chrome_resize_size(name)
        return 'break'

    def chrome_resize_release(self,_event):
        if self.chrome_resize_state is None:return
        self.chrome_resize_state=None
        try:
            grabbed=self.root.grab_current()
            if grabbed is not None and str(grabbed)==str(self.root):self.root.grab_release()
        except tk.TclError:pass
        self.save_chrome_layout()
        return 'break'

    def chrome_drag_start(self,event,name):
        frame=self.chrome_frames[name]
        self.chrome_drag_state={'name':name,'start':(event.x_root,event.y_root),'moved':False,
            'offset':(event.x_root-frame.winfo_rootx(),event.y_root-frame.winfo_rooty()),
            'detached':name in self.chrome_floating,
            'size':(max(180,frame.winfo_width()),max(100,frame.winfo_height()))}
        try:self.root.grab_set()
        except tk.TclError:pass

    def chrome_drag_motion(self,event):
        state=self.chrome_drag_state
        if state is None:return
        start_x,start_y=state['start']
        if not state['moved'] and max(abs(event.x_root-start_x),abs(event.y_root-start_y))<8:return
        state['moved']=True
        state['target']=self.chrome_drop_target(state['name'],event.x_root,event.y_root)
        state['preview_geometry']=self.chrome_preview_geometry(
            state['name'],state['target'],event.x_root,event.y_root,state['offset'],state['size'])
        self.show_chrome_drag_preview(state['name'],state['target'],state['preview_geometry'])
        return 'break'

    def chrome_drag_release(self,event):
        state=self.chrome_drag_state;self.chrome_drag_state=None
        if state is None:return
        try:
            grabbed=self.root.grab_current()
            if grabbed is not None and str(grabbed)==str(self.root):self.root.grab_release()
        except tk.TclError:pass
        self.hide_chrome_drag_preview()
        moved=state['moved'] or drag_threshold_reached(
            state['start'],(event.x_root,event.y_root),threshold=8)
        if not moved:return
        name=state['name'];target=self.chrome_drop_target(name,event.x_root,event.y_root)
        if target is not None:
            self.dock_chrome(name,target)
            if target in ('tab_items','tab_tools') and state.get('source_tab_owner') is not None:
                owner=self.item_panels if target=='tab_items' else self.panels
                if state['source_tab_owner'] is owner:self.reorder_chrome_tab_at(name,event.x_root,event.y_root,owner)
        else:
            geometry=self.chrome_preview_geometry(name,None,event.x_root,event.y_root,state['offset'],state['size'])
            if name in self.chrome_floating:
                self.root.tk.call('wm','geometry',self.chrome_frames[name]._w,geometry)
                self.save_chrome_layout()
            else:
                self.detach_chrome(name,geometry=geometry)
        return 'break'

    def chrome_drop_target(self,name,x,y):
        snap=56
        root_bounds=(self.root.winfo_rootx(),self.root.winfo_rooty(),
                     self.root.winfo_width(),self.root.winfo_height())
        root_target=root_edge_target(x,y,root_bounds,snap=snap)
        # Give only the outermost third of the snap radius priority. On Windows
        # the panel host can begin ~20 px below the client origin; a wider lane
        # swallowed drops aimed at its top edge. The root target remains
        # reachable at the actual window edge, while panel edges stay usable.
        if root_target is not None:
            left,top,width,height=root_bounds
            edge_distance={'alto':abs(y-top),'basso':abs(y-(top+height)),
                           'sinistra':abs(x-left),'destra':abs(x-(left+width))}[root_target]
            if edge_distance<=snap//3:return root_target
        host=self.panel_dock_layout
        if self.panel_group_is_available_for_docking():
            host_bounds=(host.winfo_rootx(),host.winfo_rooty(),host.winfo_width(),host.winfo_height())
            edge=panel_dock_edge_target(x,y,host_bounds,snap=snap)
            if edge is not None:return edge
        tab_group=self.panel_drop_target(x,y)
        if tab_group is not None:return 'tab_'+tab_group
        return root_target

    def panel_group_is_available_for_docking(self):
        try:return bool(self.panel_group_visibility.get()) and bool(self.panel_dock_frame.winfo_ismapped())
        except (AttributeError,tk.TclError):return False

    def chrome_preview_geometry(self,name,target,x,y,offset,size):
        if target in ('tab_items','tab_tools'):
            return self.panel_drop_preview_geometry(target.removeprefix('tab_'))
        left,top=self.root.winfo_rootx(),self.root.winfo_rooty()
        width=max(1,self.root.winfo_width());height=max(1,self.root.winfo_height())
        if target in ('dock_alto','dock_basso','dock_sinistra','dock_destra'):
            host=(self.panel_dock_frame if target in ('dock_sinistra','dock_destra')
                  else self.panel_dock_layout)
            hx,hy=host.winfo_rootx(),host.winfo_rooty()
            hw=max(1,host.winfo_width());hh=max(1,host.winfo_height())
            if chrome_is_horizontal(target):
                desired_height=112
                if name=='Barra comandi':
                    try:desired_height=max(1,self.chrome_frames[name].winfo_reqheight())
                    except (AttributeError,tk.TclError):desired_height=52
                ghost_height=min(hh,desired_height)
                ghost_y=hy if target=='dock_alto' else hy+hh-ghost_height
                return f'{hw}x{ghost_height}+{hx}+{ghost_y}'
            desired_width=280 if name=='Barra comandi' else 130
            if name=='Strumenti':
                try:desired_width=max(1,self.chrome_frames[name].winfo_reqwidth())
                except (AttributeError,tk.TclError):pass
            ghost_width=min(max(1,self.workspace.winfo_width()),desired_width)
            workspace_x=self.workspace.winfo_rootx();workspace_width=max(1,self.workspace.winfo_width())
            workspace_y=self.workspace.winfo_rooty();workspace_height=max(1,self.workspace.winfo_height())
            panes=list(self.workspace.panes());host_path=str(self.panel_dock_frame)
            if host_path in panes:
                host_index=panes.index(host_path)
                if target=='dock_sinistra':
                    ghost_x=workspace_x if host_index==0 else hx-ghost_width
                else:
                    ghost_x=(workspace_x+workspace_width-ghost_width if host_index==len(panes)-1
                             else hx+hw)
            else:
                ghost_x=workspace_x if target=='dock_sinistra' else workspace_x+workspace_width-ghost_width
            return f'{ghost_width}x{workspace_height}+{ghost_x}+{workspace_y}'
        if target in ('alto','basso'):
            desired_height=112
            if name=='Barra comandi':
                try:desired_height=max(1,self.chrome_frames[name].winfo_reqheight())
                except (AttributeError,tk.TclError):desired_height=52
            if name=='Strumenti':
                area_x,area_y=self.main_body.winfo_rootx(),self.main_body.winfo_rooty()
                area_width=max(1,self.main_body.winfo_width());area_height=max(1,self.main_body.winfo_height())
                ghost_height=min(area_height,desired_height)
                ghost_y=area_y if target=='alto' else area_y+area_height-ghost_height
                return f'{area_width}x{ghost_height}+{area_x}+{ghost_y}'
            ghost_height=min(height,desired_height)
            if target=='alto':ghost_y=top
            else:
                try:footer_height=max(0,int(self.footer_frame.winfo_reqheight()))
                except (AttributeError,tk.TclError,TypeError,ValueError):footer_height=0
                body=getattr(self,'main_body',None)
                try:bottom_edge=body.winfo_rooty()+body.winfo_height()
                except (AttributeError,tk.TclError):bottom_edge=top+height
                ghost_y=max(top,bottom_edge-footer_height-ghost_height)
            return f'{width}x{ghost_height}+{left}+{ghost_y}'
        if target in ('sinistra','destra'):
            desired_width=280 if name=='Barra comandi' else 130
            if name=='Barra comandi':
                area_x,area_y,area_width,area_height=left,top,width,height
            else:
                area_x,area_y=self.main_body.winfo_rootx(),self.main_body.winfo_rooty()
                area_width=max(1,self.main_body.winfo_width());area_height=max(1,self.main_body.winfo_height())
            ghost_width=min(area_width,desired_width)
            ghost_x=area_x if target=='sinistra' else area_x+area_width-ghost_width
            return f'{ghost_width}x{area_height}+{ghost_x}+{area_y}'
        width=max(180,size[0]);height=max(100,size[1]);ox,oy=offset
        px=max(0,min(self.root.winfo_screenwidth()-width,x-ox))
        py=max(0,min(self.root.winfo_screenheight()-height,y-oy))
        return f'{width}x{height}+{px}+{py}'

    @staticmethod
    def chrome_drag_preview_label(name,target):
        labels={'alto':'AGGANCIA · ALTO','basso':'AGGANCIA · BASSO',
                'sinistra':'AGGANCIA · SINISTRA','destra':'AGGANCIA · DESTRA',
                'dock_alto':'DOCK PANNELLI · SOPRA','dock_basso':'DOCK PANNELLI · SOTTO',
                'dock_sinistra':'DOCK PANNELLI · SINISTRA','dock_destra':'DOCK PANNELLI · DESTRA',
                'tab_items':'AGGIUNGI COME SCHEDA · VIDEO / LIVELLI',
                'tab_tools':'AGGIUNGI COME SCHEDA · PANNELLI',
                'gruppo_sinistra':'DOCK INTERO · SINISTRA','gruppo_destra':'DOCK INTERO · DESTRA',
                'pannello_items':'INSERISCI · VIDEO / LIVELLI','pannello_tools':'INSERISCI · PANNELLI STRUMENTI',
                'pannello_context':'AGGANCIA · OPZIONI CONTESTUALI',
                None:f'FINESTRA · {name}'}
        return labels.get(target,f'DOCK · {name.upper()}')

    def show_chrome_drag_preview(self,name,target,geometry):
        preview=self.chrome_drag_preview
        try:
            if preview is None or not preview.winfo_exists():
                preview=tk.Toplevel(self.root);preview.overrideredirect(True)
                preview.attributes('-topmost',True);preview.attributes('-alpha',0.76)
                self.chrome_drag_preview=preview
                frame=tk.Frame(preview,bg='#17232c',highlightthickness=3,
                               highlightbackground='#20d9f2',highlightcolor='#20d9f2')
                frame.pack(fill='both',expand=True,padx=3,pady=3)
                label=tk.Label(frame,text='',bg='#17232c',fg='#f4f8ff',
                               font=('Segoe UI',10,'bold'),justify='center')
                label.pack(expand=True,padx=10,pady=8)
            else:
                preview.attributes('-alpha',0.76)
                label=preview.winfo_children()[0].winfo_children()[0]
            label.configure(text=self.chrome_drag_preview_label(name,target))
            preview.geometry(geometry);preview.deiconify();preview.lift()
        except tk.TclError:
            self.hide_chrome_drag_preview()

    def hide_chrome_drag_preview(self):
        preview=self.chrome_drag_preview;self.chrome_drag_preview=None
        if preview is not None:
            try:preview.destroy()
            except tk.TclError:pass

    def detach_chrome(self,name,geometry=None,save=True):
        if name not in self.chrome_frames or name in self.chrome_floating:return
        frame=self.chrome_frames[name];width=max(180,frame.winfo_width());height=max(100,frame.winfo_height())
        if geometry is None:
            x=max(0,frame.winfo_rootx()+24);y=max(0,frame.winfo_rooty()+24)
            geometry=f'{width}x{height}+{x}+{y}'
        owner=self.chrome_tab_owners.get(name);wrapper=self.chrome_tab_wrappers[name]
        if owner is not None and str(wrapper) in owner.tabs():owner.forget(wrapper)
        self.release_panel_dock_slot(name)
        self.forget_chrome_widget(frame)
        try:
            self.root.tk.call('wm','manage',frame._w)
            self.root.tk.call('wm','overrideredirect',frame._w,1)
            localization.set_window_title(frame,name)
            geometry=normalize_window_geometry(geometry,self.root.winfo_screenwidth(),self.root.winfo_screenheight())
            self.root.tk.call('wm','geometry',frame._w,geometry)
            callback=frame.register(lambda item=name:self.dock_chrome(item,self.chrome_docks[item]))
            self.chrome_close_callbacks[name]=callback
            self.root.tk.call('wm','protocol',frame._w,'WM_DELETE_WINDOW',callback)
        except tk.TclError as error:
            try:self.root.tk.call('wm','forget',frame._w)
            except tk.TclError:pass
            self.pack_chrome(name,self.chrome_docks[name])
            self.status.set(f'Impossibile staccare {name}: {error}');return
        self.chrome_floating[name]=True
        self.position_chrome_resize_grips(name)
        if save:self.save_chrome_layout()

    @staticmethod
    def dock_tab_title(name):
        """Keep full source labels; the notebook localizer translates each tab."""
        return name

    def pack_chrome(self,name,location):
        frame=self.chrome_frames[name];self.forget_chrome_widget(frame)
        self.release_panel_dock_slot(name)
        if location in ('tab_items','tab_tools'):
            target='items' if location=='tab_items' else 'tools'
            owner=self.item_panels if target=='items' else self.panels
            wrapper=self.chrome_tab_wrappers[name];old_owner=self.chrome_tab_owners.get(name)
            if old_owner is not None and old_owner is not owner and str(wrapper) in old_owner.tabs():old_owner.forget(wrapper)
            self.chrome_tab_owners[name]=owner
            tab_title=self.dock_tab_title(name)
            if str(wrapper) not in owner.tabs():owner.add(wrapper,text=tab_title)
            else:owner.tab(wrapper,text=tab_title)
            frame.place(in_=wrapper,x=0,y=0,relwidth=1,relheight=1)
            frame.tkraise(self.workspace)
            owner.select(wrapper)
            self.sync_chrome_tab_frames(owner)
            return
        old_owner=self.chrome_tab_owners.get(name);wrapper=self.chrome_tab_wrappers[name]
        if old_owner is not None and str(wrapper) in old_owner.tabs():old_owner.forget(wrapper)
        self.chrome_tab_owners[name]=None
        if location.startswith('dock_'):
            side=location.removeprefix('dock_')
            slot=self.panel_dock_slots[side]
            if side in ('sinistra','destra'):
                self.ensure_panel_side_slot(side)
            slot.configure(style='DockTarget.TFrame')
            frame.place(in_=slot,x=0,y=0,relwidth=1,relheight=1)
            frame.tkraise(self.workspace)
            if name=='Strumenti':self.set_toolbox_orientation(chrome_is_horizontal(location))
            self.size_panel_dock_slot(side,frame)
            return
        if name=='Barra comandi':
            if location=='basso':
                # Keep both bottom bars ahead of the expanding editor body in
                # pack order; otherwise the body's large requested size can
                # consume the remaining parcel and leave the toolbar unmapped.
                footer=getattr(self,'footer_frame',None)
                body=getattr(self,'main_body',None)
                if body is not None and body.winfo_exists():
                    if footer is not None and footer.winfo_exists():
                        footer.pack_forget();footer.pack(side='bottom',fill='x',before=body)
                    frame.pack(side='bottom',fill='x',before=body)
                else:
                    frame.pack(side='bottom',fill='x')
                    if footer is not None and footer.winfo_exists():
                        footer.pack_forget();footer.pack(side='bottom',fill='x',before=frame)
            elif location in ('sinistra','destra'):
                frame.pack(side='left' if location=='sinistra' else 'right',fill='y',before=self.main_body)
            else:frame.pack(fill='x',before=self.main_body)
        else:
            self.set_toolbox_orientation(chrome_is_horizontal(location))
            # Reinsert the workspace after the toolbar so top/bottom positions
            # span the full editor body and side positions reserve a true column.
            self.workspace.pack_forget()
            if location in ('alto','basso'):
                frame.pack(side='top' if location=='alto' else 'bottom',fill='x')
            else:
                frame.pack(side='left' if location=='sinistra' else 'right',fill='y')
            self.workspace.pack(fill='both',expand=True)

    def sync_chrome_tab_frames(self,owner):
        if owner not in (self.item_panels,self.panels):return
        selected=owner.select()
        for name,tab_owner in self.chrome_tab_owners.items():
            if tab_owner is not owner:continue
            wrapper=self.chrome_tab_wrappers[name];frame=self.chrome_frames[name]
            try:
                if str(wrapper) in owner.tabs() and selected==str(wrapper):
                    frame.place(in_=wrapper,x=0,y=0,relwidth=1,relheight=1)
                    frame.tkraise(self.workspace)
                else:frame.place_forget()
            except tk.TclError:pass

    def chrome_slot_occupant(self,name,location):
        if not location.startswith('dock_'):return None
        for other,target in self.chrome_docks.items():
            if other==name or target!=location:continue
            visible=self.chrome_visibility.get(other)
            if visible is None or visible.get():return other
        return None

    def dock_chrome(self,name,location,save=True):
        if name not in self.chrome_frames:return False
        if location not in chrome_dock_locations(name):return False
        occupied=self.chrome_slot_occupant(name,location)
        if occupied is not None:
            if hasattr(self,'status'):
                self.status.set(f'Posizione già occupata da {occupied}. Scegli un altro lato o una scheda.')
            return False
        frame=self.chrome_frames[name]
        if name in self.chrome_floating:
            try:
                geometry=self.root.tk.call('wm','geometry',frame._w)
                self.root.tk.call('wm','withdraw',frame._w);self.root.tk.call('wm','forget',frame._w)
                self.chrome_window_geometry[name]=normalize_window_geometry(
                    geometry,self.root.winfo_screenwidth(),self.root.winfo_screenheight())
                import re
                match=re.match(r'(\d+)x(\d+)',str(geometry))
                if match:
                    width,height=map(int,match.groups())
                    dimension='height' if chrome_is_horizontal(location) else 'width'
                    self.chrome_resize_sizes.setdefault(name,{})[dimension]=(
                        height if dimension=='height' else width)
            except (tk.TclError,AttributeError):pass
            self.chrome_floating.pop(name,None)
        self.pack_chrome(name,location);self.chrome_docks[name]=location
        self.apply_chrome_resize_size(name)
        self.position_chrome_resize_grips(name)
        if name=='Barra comandi':
            try:self.root.after_idle(self.layout_command_bar)
            except tk.TclError:pass
        if save:self.save_chrome_layout()
        return True

    def size_panel_dock_slot(self,side,frame):
        chrome_name=next((name for name,item in getattr(self,'chrome_frames',{}).items()
                          if item is frame),None)
        sizes=getattr(self,'chrome_resize_sizes',{}).get(chrome_name,{})
        width=max(1,int(sizes.get('width',frame.winfo_reqwidth())))
        height=max(1,int(sizes.get('height',frame.winfo_reqheight())))
        if side in ('sinistra','destra'):
            slot=self.panel_dock_slots[side]
            slot.configure(width=width,height=1)
            self.workspace.update_idletasks()
            try:self.workspace.pane(slot,weight=0)
            except tk.TclError:pass
            return
        self.panel_dock_layout.update_idletasks()
        if side in ('alto','basso'):
            row=0 if side=='alto' else 2
            self.panel_dock_layout.rowconfigure(row,minsize=height,weight=0)
            self.panel_dock_layout.columnconfigure(1,minsize=0,weight=1)
            slot=self.panel_dock_slots[side];slot.configure(height=height);slot.grid_propagate(False)
        else:
            column=0 if side=='sinistra' else 2
            self.panel_dock_layout.columnconfigure(column,minsize=width,weight=0)
            self.panel_dock_layout.rowconfigure(1,minsize=0,weight=1)
            slot=self.panel_dock_slots[side];slot.configure(width=width);slot.grid_propagate(False)

    def release_panel_dock_slot(self,name):
        location=self.chrome_docks.get(name,'')
        if not location.startswith('dock_'):return
        if self.chrome_slot_occupant(name,location) is not None:return
        side=location.removeprefix('dock_')
        slot=self.panel_dock_slots.get(side)
        if slot is not None:
            if side in ('sinistra','destra'):
                if str(slot) in self.workspace.panes():self.workspace.forget(slot)
                slot.configure(style='TFrame',width=1,height=1)
                return
            # Tk retains a stale requested size when a ttk.Frame is set to
            # width/height=0 after grid propagation was disabled. Use one
            # pixel as the empty slot size, while the parent minsize stays 0.
            slot.configure(style='TFrame',width=1,height=1)
            slot.grid_propagate(True)
        if side in ('alto','basso'):
            self.panel_dock_layout.rowconfigure(0 if side=='alto' else 2,minsize=0,weight=0)
        # Only one toolbar occupies each slot; keep it sized only while occupied.

    def ensure_panel_side_slot(self,side):
        """Insert a side-docked toolbar slot as a Panedwindow sibling of Video/Layers."""
        if side not in ('sinistra','destra'):return self.panel_dock_slots[side]
        workspace=self.workspace;slot=self.panel_dock_slots[side]
        panes=list(workspace.panes())
        if str(slot) in panes:workspace.forget(slot)
        panes=list(workspace.panes())
        host_path=str(self.panel_dock_frame)
        if host_path in panes and not self.panel_group_floating:
            index=panes.index(host_path)+(1 if side=='destra' else 0)
        else:
            index=len(panes) if side=='destra' else 0
        if index>=len(panes):workspace.add(slot,weight=0)
        else:workspace.insert(index,slot,weight=0)
        try:workspace.pane(slot,weight=0)
        except tk.TclError:pass
        self.reposition_context_rail()
        return slot

    def chrome_layout_snapshot(self):
        floating={}
        for name in self.chrome_floating:
            try:geometry=self.root.tk.call('wm','geometry',self.chrome_frames[name]._w)
            except tk.TclError:geometry=getattr(self,'chrome_window_geometry',{}).get(name,'')
            if geometry:floating[name]=geometry
        tab_order={}
        for group,owner in (('items',self.item_panels),('tools',self.panels)):
            entries=[]
            for path in owner.tabs():
                panel=next((key for key,tab in self.panel_tabs.items() if str(tab)==path),None)
                chrome=next((key for key,tab in self.chrome_tab_wrappers.items() if str(tab)==path),None)
                if panel is not None:entries.append('panel:'+panel)
                elif chrome is not None:entries.append('chrome:'+chrome)
            tab_order[group]=entries
        return {'docks':dict(self.chrome_docks),'floating':floating,
                'resize_sizes':{name:dict(values) for name,values in self.chrome_resize_sizes.items()},
                'hidden':[name for name,var in self.chrome_visibility.items() if not var.get()],
                'panel_group_side':self.panel_group_side,
                'panel_group_floating':bool(self.panel_group_floating),
                'panel_group_geometry':self.panel_group_geometry,
                'panel_group_hidden':not bool(self.panel_group_visibility.get()),
                'rulers':bool(self.show_rulers.get()),'ruler_snap':bool(self.ruler_snap.get()),
                'ruler_zero_x_mode':self.ruler_zero_x_mode.get(),
                'ruler_zero_y_mode':self.ruler_zero_y_mode.get(),
                'ruler_zero_x_custom':float(self.ruler_zero_x_custom),
                'ruler_zero_y_custom':float(self.ruler_zero_y_custom),
                'tab_order':tab_order}

    def save_chrome_layout(self):
        self.chrome_layout_save_after=None
        try:
            data=self.read_ui_preferences();data['chrome_layout']=self.chrome_layout_snapshot()
            _atomic_json(user_config_path('ui_preferences.json',legacy_path=ROOT/'ui_preferences.json'),data)
        except (OSError,ValueError,TypeError,tk.TclError) as error:
            if hasattr(self,'status'):self.status.set('Layout delle barre non salvato: '+str(error))

    def schedule_chrome_layout_save(self,name=None):
        if self.restoring_chrome_layout or (name is not None and name not in self.chrome_floating):return
        if self.chrome_layout_save_after is not None:
            try:self.root.after_cancel(self.chrome_layout_save_after)
            except tk.TclError:pass
        self.chrome_layout_save_after=self.root.after(450,self.save_chrome_layout)

    def apply_chrome_layout(self,layout,save=False):
        if not isinstance(layout,dict):layout={}
        docks=layout.get('docks',{});floating=layout.get('floating',{});hidden=layout.get('hidden',[])
        if not isinstance(docks,dict):docks={}
        if not isinstance(floating,dict):floating={}
        if not isinstance(hidden,(list,tuple,set)):hidden=[]
        raw_sizes=layout.get('resize_sizes',{})
        if not isinstance(raw_sizes,dict):raw_sizes={}
        resize_sizes={}
        for name in self.chrome_frames:
            raw=raw_sizes.get(name,{})
            if not isinstance(raw,dict):continue
            safe={}
            for key,minimum,maximum in (
                    ('width',88,self.root.winfo_screenwidth()),
                    ('height',32,self.root.winfo_screenheight())):
                try:value=int(raw.get(key,0))
                except (TypeError,ValueError):continue
                if value>=minimum:safe[key]=min(maximum,value)
            if safe:resize_sizes[name]=safe
        self.chrome_resize_sizes=resize_sizes
        defaults={'Barra comandi':'alto','Strumenti':'sinistra'}
        self.restoring_chrome_layout=True
        try:
            panel_side=layout.get('panel_group_side','right')
            if panel_side not in ('left','right'):panel_side='right'
            self.dock_panel_group(panel_side,save=False)
            if layout.get('panel_group_floating'):
                geometry=layout.get('panel_group_geometry')
                if not isinstance(geometry,dict):geometry=None
                self.detach_panel_group(geometry=geometry,save=False)
            if layout.get('panel_group_hidden'):self.hide_panel_group(save=False)
            else:self.show_panel_group(save=False)
            for name in self.chrome_frames:
                target=docks.get(name,defaults[name])
                if target not in chrome_dock_locations(name):target=defaults[name]
                if name in self.chrome_floating or self.chrome_docks[name]!=target:
                    if not self.dock_chrome(name,target,save=False):
                        self.dock_chrome(name,defaults[name],save=False)
            for name,geometry in floating.items():
                if name not in self.chrome_frames or name in self.chrome_floating:continue
                if not isinstance(geometry,str):continue
                self.detach_chrome(name,geometry=geometry,save=False)
            for name in self.chrome_frames:
                if name in hidden:self.hide_chrome(name,save=False)
                else:self.show_chrome(name,save=False)
            self.restore_mixed_tab_order(layout.get('tab_order',{}))
            for name in self.chrome_frames:
                self.apply_chrome_resize_size(name)
                self.position_chrome_resize_grips(name)
        finally:self.restoring_chrome_layout=False
        self.show_rulers.set(bool(layout.get('rulers',False)))
        self.ruler_snap.set(bool(layout.get('ruler_snap',False)))
        x_mode=layout.get('ruler_zero_x_mode','sinistra')
        y_mode=layout.get('ruler_zero_y_mode','alto')
        self.ruler_zero_x_mode.set(x_mode if x_mode in ('sinistra','centro','destra','personalizzato') else 'sinistra')
        self.ruler_zero_y_mode.set(y_mode if y_mode in ('alto','centro','basso','personalizzato') else 'alto')
        import math
        for name,key in (('ruler_zero_x_custom','ruler_zero_x_custom'),
                         ('ruler_zero_y_custom','ruler_zero_y_custom')):
            try:value=float(layout.get(key,0.0))
            except (TypeError,ValueError):value=0.0
            setattr(self,name,value if math.isfinite(value) else 0.0)
        self.toggle_rulers();self.toggle_ruler_snap()
        if save:self.save_chrome_layout()

    def restore_layout_preferences(self):
        self.restore_panel_layout()
        self.apply_chrome_layout(self.read_ui_preferences().get('chrome_layout',{}),save=False)

    def restore_mixed_tab_order(self,orders):
        if not isinstance(orders,dict):return
        for group,owner in (('items',self.item_panels),('tools',self.panels)):
            order=orders.get(group,())
            if not isinstance(order,(list,tuple)):continue
            position=0
            for key in order:
                if not isinstance(key,str) or ':' not in key:continue
                kind,name=key.split(':',1)
                widget=(self.panel_tabs.get(name) if kind=='panel' else
                        self.chrome_tab_wrappers.get(name) if kind=='chrome' else None)
                if widget is None or str(widget) not in owner.tabs():continue
                owner.insert(position,widget);position+=1

    def panel_drag_start(self,event,owner=None,name=None,from_icon=False):
        if name is None and owner is not None:
            try:
                index=owner.index(f'@{event.x},{event.y}');path=owner.tabs()[index]
            except (tk.TclError,IndexError):self.panel_drag_state=None;return
            name=next((key for key,tab in self.panel_tabs.items() if str(tab)==path),None)
            if name is None:
                chrome_name=next((key for key,tab in self.chrome_tab_wrappers.items() if str(tab)==path),None)
                if chrome_name is not None:
                    frame=self.chrome_frames[chrome_name]
                    self.chrome_drag_state={'name':chrome_name,'start':(event.x_root,event.y_root),'moved':False,
                        'offset':(18,18),'detached':False,
                        'size':(max(180,frame.winfo_width()),max(100,frame.winfo_height())),
                        'source_tab_owner':owner}
                    try:self.root.grab_set()
                    except tk.TclError:pass
                    return
        if name is None:return
        self.begin_panel_drag(event,name,owner,from_icon=from_icon)

    def begin_panel_drag(self,event,name,owner=None,from_icon=False):
        frame=self.panel_tabs[name];floating=(name in self.panel_floating or name in self.panel_popovers)
        if name in self.panel_collapsed:
            offset=(event.x_root-frame.winfo_rootx(),event.y_root-frame.winfo_rooty())
            size=(48,48)
        elif from_icon and name in CONTEXT_PANEL_NAMES:
            if floating:
                size=(max(320,frame.winfo_width()),max(240,frame.winfo_height()))
            else:
                import re
                geometry=self.context_palette_default_geometry(name)
                match=re.fullmatch(r'(\d+)x(\d+)\+(-?\d+)\+(-?\d+)',geometry)
                if match is None:return
                width,height,_,_=map(int,match.groups());size=(width,height)
            # Keep the drag preview beside the pointer; the old anchor offset
            # placed it a whole panel-width away from the dragged square.
            offset=(14,14)
        elif floating:
            offset=(event.x_root-frame.winfo_rootx(),event.y_root-frame.winfo_rooty())
            size=(max(320,frame.winfo_width()),max(240,frame.winfo_height()))
        else:
            offset=(200,24)
            geometry=self.panel_geometry.get(name)
            try:
                import re
                match=re.match(r'(\d+)x(\d+)',str(geometry or ''))
                size=tuple(map(int,match.groups())) if match else (420,520)
            except (TypeError,ValueError):size=(420,520)
        self.panel_drag_state={'owner':owner or self.panel_home[name],'name':name,
            'start':(event.x_root,event.y_root),'dragging':False,'floating':floating,
            'offset':offset,'size':size,'from_icon':bool(from_icon)}
        try:self.root.grab_set()
        except tk.TclError:pass

    def context_rail_root_bounds(self):
        """Return the visible or remembered workspace slot for contextual icons."""
        try:
            workspace=self.workspace;rail=self.panel_context_rail
            workspace.update_idletasks()
            wx,wy=workspace.winfo_rootx(),workspace.winfo_rooty()
            ww,wh=max(1,workspace.winfo_width()),max(1,workspace.winfo_height())
            if rail.winfo_ismapped():
                return (rail.winfo_rootx(),rail.winfo_rooty(),
                        max(48,rail.winfo_width()),max(1,rail.winfo_height()))
            rail_width=48
            panes=list(workspace.panes());host_path=str(self.panel_dock_frame)
            if not self.panel_group_floating and host_path in panes:
                host=self.panel_dock_frame
                hx,hw=host.winfo_rootx(),max(1,host.winfo_width())
                rx=hx-rail_width if self.panel_group_side=='right' else hx+hw
            else:
                rx=wx if self.panel_group_side=='left' else wx+ww-rail_width
            return (rx,wy,rail_width,wh)
        except (AttributeError,tk.TclError):
            return None

    def panel_drop_target(self,x,y,name=None):
        try:
            hx,hy=self.panel_group_handle.winfo_rootx(),self.panel_group_handle.winfo_rooty()
            if hx<=x<hx+self.panel_group_handle.winfo_width() and hy<=y<hy+self.panel_group_handle.winfo_height():return 'items'
        except tk.TclError:pass
        # Context icons remain a drop target when their palettes are detached.
        try:
            bounds=self.context_rail_root_bounds()
            if bounds is not None:
                rx,ry,width,height=bounds
                if rx<=x<rx+width and ry<=y<ry+height:
                    if self.panel_context_rail.winfo_ismapped() or name in CONTEXT_PANEL_NAMES:
                        return 'context'
        except (AttributeError,tk.TclError):pass
        for group in ('context','items','tools'):
            owner=self.panel_owner_for_group(group)
            try:
                if owner.winfo_ismapped():
                    ox,oy=owner.winfo_rootx(),owner.winfo_rooty()
                    if ox<=x<ox+owner.winfo_width() and oy<=y<oy+owner.winfo_height():return group
            except tk.TclError:continue
        return None

    def panel_owner_for_group(self,group):
        return {'items':self.item_panels,'tools':self.panels,
                'context':self.panel_context_notebook}[group]

    def panel_drop_preview_geometry(self,group,name=None):
        owner=self.panel_owner_for_group(group)
        if group=='context':
            try:
                if not owner.winfo_ismapped():
                    bounds=self.context_rail_root_bounds()
                    if bounds is not None:
                        rx,ry,rail_width,_=bounds
                        panel_name=name or 'Strumento';saved=self.panel_geometry.get(panel_name)
                        width,height=(360,460) if panel_name=='Strumento' else (330,420)
                        if saved:
                            import re
                            match=re.match(r'(\d+)x(\d+)',str(saved))
                            if match:width,height=map(int,match.groups())
                        x=rx-width-8
                        if x<0:x=rx+rail_width+8
                        y=ry
                        x=max(0,min(self.root.winfo_screenwidth()-width,x))
                        y=max(0,min(self.root.winfo_screenheight()-height,y))
                        return normalize_window_geometry(
                            f'{width}x{height}+{x}+{y}',
                            self.root.winfo_screenwidth(),self.root.winfo_screenheight())
                    return self.context_palette_default_geometry(name or 'Strumento')
            except (AttributeError,tk.TclError,TypeError,ValueError):pass
        return f'{max(1,owner.winfo_width())}x{max(1,owner.winfo_height())}+{owner.winfo_rootx()}+{owner.winfo_rooty()}'

    def panel_drag_motion(self,event):
        state=self.panel_drag_state
        if state is None:return
        start_x,start_y=state['start']
        if max(abs(event.x_root-start_x),abs(event.y_root-start_y))>=12:state['dragging']=True
        if not state['dragging']:return
        target=self.panel_drop_target(event.x_root,event.y_root,state.get('name'));state['target']=target
        if target=='context' and state['name'] not in CONTEXT_PANEL_NAMES:
            target=None;state['target']=None
        if target is not None:geometry=self.panel_drop_preview_geometry(target,state['name'])
        else:
            x=max(0,event.x_root-state['offset'][0]);y=max(0,event.y_root-state['offset'][1])
            width,height=state['size'];geometry=f'{width}x{height}+{x}+{y}'
        label=f'PANNELLO · {state["name"].upper()}'
        target_key={'items':'pannello_items','tools':'pannello_tools',
                    'context':'pannello_context'}.get(target)
        self.show_chrome_drag_preview(label,target_key,geometry)
        return 'break'

    def reorder_chrome_tab_at(self,name,x_root,y_root,owner):
        wrapper=self.chrome_tab_wrappers[name]
        if str(wrapper) not in owner.tabs():return
        x=x_root-owner.winfo_rootx();y=y_root-owner.winfo_rooty()
        try:index=owner.index(f'@{x},{y}');target_path=owner.tabs()[index]
        except (tk.TclError,IndexError):return
        if target_path==str(wrapper):return
        try:
            bounds=owner.bbox(index)
            if not bounds or bounds[2]<=0:bounds=tab_bounds_at(owner,index,x,y)
            insert=index+(1 if bounds and x>bounds[0]+bounds[2]/2 else 0)
            owner.insert(max(0,min(len(owner.tabs())-1,insert)),wrapper)
            owner.select(wrapper);self.save_chrome_layout()
        except tk.TclError:pass

    def panel_drag_release(self,event):
        state=self.panel_drag_state;self.panel_drag_state=None
        if state is None:return
        try:
            grabbed=self.root.grab_current()
            if grabbed is not None and str(grabbed)==str(self.root):self.root.grab_release()
        except tk.TclError:pass
        dragging=state['dragging'] or drag_threshold_reached(
            state['start'],(event.x_root,event.y_root),threshold=12)
        if not dragging:return
        self.hide_chrome_drag_preview();name=state['name'];target=self.panel_drop_target(
            event.x_root,event.y_root,name)
        if target=='context' and name not in CONTEXT_PANEL_NAMES:return 'break'
        if name in CONTEXT_PANEL_NAMES:
            if target=='context':
                if self.panel_groups.get(name)!='context':
                    self.move_panel_group(name,'context',save=False,select=False)
                if name not in self.panel_floating and name not in self.panel_popovers:
                    self.detach_panel(name,geometry=self.panel_geometry.get(name) or
                                      self.context_palette_default_geometry(name),save=False)
                self.reattach_context_palette(name,save=False)
                self.schedule_panel_layout_save();return 'break'
        if target is not None:
            if name in self.panel_floating or name in self.panel_popovers:
                self.dock_panel(name,save=False,show_context=(target=='context'))
            if self.panel_groups[name]!=target:self.move_panel_group(name,target,save=False,select=False)
            owner=self.panel_owner_for_group(target)
            if str(self.panel_tabs[name]) in owner.tabs():
                owner.select(self.panel_tabs[name])
                if not state['floating']:
                    self.reorder_panel_at(name,event.x_root,event.y_root,owner)
            self.schedule_panel_layout_save();return 'break'
        x=max(0,event.x_root-state['offset'][0]);y=max(0,event.y_root-state['offset'][1])
        width,height=state['size'];geometry=f'{width}x{height}+{x}+{y}'
        if name in self.panel_floating:
            self.root.tk.call('wm','geometry',self.panel_tabs[name]._w,geometry)
            if name in self.panel_collapsed:
                import re
                saved=self.panel_geometry.get(name) or self.context_palette_default_geometry(name)
                match=re.fullmatch(r'(\d+)x(\d+)\+(-?\d+)\+(-?\d+)',str(saved))
                if match:self.panel_geometry[name]=f'{match.group(1)}x{match.group(2)}+{x}+{y}'
            else:self.panel_geometry[name]=geometry
            self.place_panel_resize_grips(name)
            self.schedule_panel_layout_save()
        else:self.detach_panel(name,geometry=geometry)
        return 'break'

    def context_palette_anchor_edge(self,name):
        if name not in CONTEXT_PANEL_NAMES or self.panel_groups.get(name)!='context':return None
        button=getattr(self,'panel_context_buttons',{}).get(name)
        if button is None:return None
        try:
            button.update_idletasks()
            geometry=self.root.tk.call('wm','geometry',self.panel_tabs[name]._w)
            import re
            match=re.fullmatch(r'(\d+)x(\d+)\+(-?\d+)\+(-?\d+)',str(geometry))
            if match is None:return None
            width,_,x,_=map(int,match.groups())
            button_left=button.winfo_rootx();button_right=button_left+button.winfo_width()
            if abs(x+width-button_left)<=24:return 'e'
            if abs(x-button_right)<=24:return 'w'
        except (AttributeError,tk.TclError,TypeError,ValueError):pass
        return None

    def place_panel_resize_grips(self,name):
        """Show edge and corner grips only while a panel is detached."""
        tab=self.panel_tabs.get(name)
        if tab is None:return
        grips=getattr(self,'panel_resize_edges',{}).get(name,{})
        anchored_edge=self.context_palette_anchor_edge(name)
        hidden_edges=({'e','ne','se'} if anchored_edge=='e' else
                      {'w','nw','sw'} if anchored_edge=='w' else set())
        placements={
            'n':dict(relx=0,rely=0,relwidth=1,height=6),
            's':dict(relx=0,rely=1,relwidth=1,height=6,y=-6),
            'e':dict(relx=1,rely=0,relheight=1,width=6,x=-6),
            'w':dict(relx=0,rely=0,relheight=1,width=6),
            'nw':dict(relx=0,rely=0,width=14,height=14),
            'ne':dict(relx=1,rely=0,width=14,height=14,x=-14),
            'sw':dict(relx=0,rely=1,width=14,height=14,y=-14),
        }
        for edge,grip in grips.items():
            try:
                if edge in hidden_edges:grip.place_forget()
                else:grip.place(**placements[edge]);grip.lift()
            except (KeyError,tk.TclError):pass
        grip=getattr(self,'panel_resize_grips',{}).get(name)
        if grip is not None:
            try:
                if anchored_edge=='e':grip.place_forget()
                else:grip.place(relx=1,rely=1,x=-16,y=-16);grip.lift()
            except tk.TclError:pass

    def hide_panel_resize_grips(self,name):
        for grip in (getattr(self,'panel_resize_edges',{}).get(name,{}) or {}).values():
            try:grip.place_forget()
            except tk.TclError:pass
        grip=getattr(self,'panel_resize_grips',{}).get(name)
        if grip is not None:
            try:grip.place_forget()
            except tk.TclError:pass

    @staticmethod
    def resized_panel_geometry(start_width,start_height,delta_x,delta_y,x,y,
                               screen_width,screen_height,edge='se'):
        """Resize from the selected edge while keeping its opposite edge fixed."""
        x=int(x);y=int(y);width=int(start_width);height=int(start_height)
        dx=int(delta_x);dy=int(delta_y)
        right=x+width;bottom=y+height
        if 'w' in edge:
            min_width=min(320,max(1,right))
            left=max(0,min(right-min_width,x+dx))
            width=right-left;x=left
        elif 'e' in edge:
            min_width=min(320,max(1,int(screen_width)-x))
            right=max(x+min_width,min(int(screen_width),right+dx))
            width=right-x
        if 'n' in edge:
            min_height=min(240,max(1,bottom))
            top=max(0,min(bottom-min_height,y+dy))
            height=bottom-top;y=top
        elif 's' in edge:
            min_height=min(240,max(1,int(screen_height)-y))
            bottom=max(y+min_height,min(int(screen_height),bottom+dy))
            height=bottom-y
        return f'{width}x{height}+{x}+{y}'

    def panel_resize_start(self,event,name,edge='se'):
        if name not in self.panel_floating and name not in self.panel_popovers:return
        tab=self.panel_tabs[name]
        try:geometry=self.root.tk.call('wm','geometry',tab._w)
        except tk.TclError:return
        import re
        match=re.fullmatch(r'(\d+)x(\d+)\+(-?\d+)\+(-?\d+)',str(geometry))
        if match is None:return
        width,height,x,y=map(int,match.groups())
        self.panel_resize_state={'name':name,'start':(event.x_root,event.y_root),
            'size':(width,height),'position':(x,y),'edge':edge,'grip':event.widget}
        try:event.widget.grab_set()
        except tk.TclError:pass
        return 'break'

    def panel_resize_motion(self,event):
        state=self.panel_resize_state
        if state is None:return
        name=state['name'];start_x,start_y=state['start']
        x,y=state['position'];width,height=state['size']
        geometry=self.resized_panel_geometry(width,height,event.x_root-start_x,
            event.y_root-start_y,x,y,self.root.winfo_screenwidth(),self.root.winfo_screenheight(),
            state.get('edge','se'))
        try:self.root.tk.call('wm','geometry',self.panel_tabs[name]._w,geometry)
        except tk.TclError:return 'break'
        self.panel_geometry[name]=geometry
        return 'break'

    def panel_resize_release(self,_event):
        if self.panel_resize_state is None:return
        state=self.panel_resize_state
        self.panel_resize_state=None
        try:
            grip=state.get('grip')
            if grip is not None:grip.grab_release()
        except (AttributeError,tk.TclError):pass
        self.schedule_panel_layout_save()
        return 'break'

    def panel_tab_double_click(self,event,owner):
        try:path=owner.tabs()[owner.index(f'@{event.x},{event.y}')]
        except (tk.TclError,IndexError):return
        name=next((key for key,tab in self.panel_tabs.items() if str(tab)==path),None)
        if name is not None:self.detach_panel(name)
        else:
            chrome_name=next((key for key,tab in self.chrome_tab_wrappers.items() if str(tab)==path),None)
            if chrome_name is not None:self.detach_chrome(chrome_name)
        return 'break'

    def reorder_panel_at(self,name,x_root,y_root,owner):
        x,y=x_root-owner.winfo_rootx(),y_root-owner.winfo_rooty()
        try:index=owner.index(f'@{x},{y}');path=owner.tabs()[index]
        except (tk.TclError,IndexError):return
        target=next((key for key,tab in self.panel_tabs.items() if str(tab)==path),None)
        if target is None or target==name:return
        order=self.panel_order[self.panel_groups[name]]
        try:position=order.index(target)
        except ValueError:return
        try:
            bx,by,bw,bh=owner.bbox(index);after=x>bx+bw/2
        except (tk.TclError,TypeError):after=False
        order.remove(name);position=order.index(target)+(1 if after else 0);order.insert(position,name)
        visible={item for item in order if str(self.panel_tabs[item]) in owner.tabs()}
        owner.insert(panel_insertion_index(order,name,visible),self.panel_tabs[name])
        owner.select(self.panel_tabs[name]);self.schedule_panel_layout_save()

    def panel_tab_menu(self,event,owner):
        try:
            index=owner.index(f'@{event.x},{event.y}')
            tab_path=owner.tabs()[index]
        except (tk.TclError,IndexError):return
        name=next((key for key,tab in self.panel_tabs.items() if str(tab)==tab_path),None)
        chrome_name=next((key for key,tab in self.chrome_tab_wrappers.items() if str(tab)==tab_path),None)
        if name is None and chrome_name is None:return
        menu=tk.Menu(self.root,tearoff=False,bg='#333333',fg='#eeeeee',activebackground='#555555')
        if name is not None:
            source_group=self.panel_groups[name]
            target_group=('context' if source_group=='tools' else 'tools') if name=='Strumento' else {
                'items':'tools','tools':'items','context':'tools'}[source_group]
            target_name={'items':'Livelli / Video','tools':'Strumenti / Automazioni',
                         'context':'Opzioni strumento'}[target_group]
            include_before=index>0
            include_after=index<len(owner.tabs())-1
            labels=localization.panel_tab_context_menu_labels(
                target_name,include_before=include_before,include_after=include_after)
            menu.add_command(label=labels[0],command=lambda:self.hide_panel(name))
            menu.add_command(label=labels[1],command=lambda:self.detach_panel(name))
            menu.add_command(label=labels[2],command=lambda:self.move_panel_group(name,target_group))
            menu.add_separator()
            next_label=3
            if include_before:
                menu.add_command(label=labels[next_label],command=lambda:self.reorder_panel(name,-1))
                next_label+=1
            if include_after:
                menu.add_command(label=labels[next_label],command=lambda:self.reorder_panel(name,1))
        else:
            menu.add_command(label=localization.tr('Chiudi'),command=lambda:self.hide_chrome(chrome_name))
            menu.add_command(label=localization.tr('Stacca barra'),command=lambda:self.detach_chrome(chrome_name))
        menu.tk_popup(event.x_root,event.y_root)
        menu.grab_release()

    def reorder_panel(self,name,direction):
        owner=self.panel_home[name];tab=self.panel_tabs[name]
        if name in self.panel_floating or str(tab) not in owner.tabs():return
        order=self.panel_order[self.panel_groups[name]]
        current=order.index(name);target=max(0,min(len(order)-1,current+direction))
        if target==current:return
        order.pop(current);order.insert(target,name)
        visible={item for item in order if str(self.panel_tabs[item]) in owner.tabs()}
        owner.insert(panel_insertion_index(order,name,visible),tab)
        owner.select(tab);self.schedule_panel_layout_save()

    def move_panel_group(self,name,target_group,save=True,select=True,open_context=True):
        if name not in self.panel_tabs or target_group not in self.panel_order:return False
        old_group=self.panel_groups[name];old_owner=self.panel_home[name]
        if old_group==target_group:return False
        tab=self.panel_tabs[name];floating=(name in self.panel_floating or name in self.panel_popovers)
        if name in CONTEXT_PANEL_NAMES and old_group=='context' and target_group!='context' and floating:
            self.dock_panel(name,save=False,show_context=False)
            old_owner=self.panel_home[name];floating=False
        visible=str(tab) in old_owner.tabs()
        if visible:old_owner.forget(tab)
        self.panel_order,self.panel_groups=move_panel_group_layout(
            self.panel_order,self.panel_groups,name,target_group)
        owner=self.panel_owner_for_group(target_group)
        self.panel_home[name]=owner
        if visible:
            self.insert_panel_in_order(name)
            if select:owner.select(tab)
            if target_group=='context' and open_context:
                self.set_context_palette_visible(name,True,save=False)
        elif floating and select:
            self.root.tk.call('wm','deiconify',tab._w);self.root.tk.call('raise',tab._w)
        if old_group=='context' and name=='Strumento' and target_group!='context':
            self.panel_context_visible.set(False)
        self.refresh_context_panel_rail()
        if save:self.schedule_panel_layout_save()
        return True

    def insert_panel_in_order(self,name):
        owner=self.panel_home[name];tab=self.panel_tabs[name]
        order=self.panel_order[self.panel_groups[name]]
        visible={item for item in order if str(self.panel_tabs[item]) in owner.tabs()}
        position=panel_insertion_index(order,name,visible)
        tab_title=self.dock_tab_title(name)
        if position>=len(owner.tabs()):owner.add(tab,text=tab_title)
        else:owner.insert(position,tab,text=tab_title)

    def detach_panel(self,name,geometry=None,save=True,popover=False):
        if name in self.panel_floating:return
        owner=self.panel_home[name];tab=self.panel_tabs[name]
        if name in self.panel_popovers:
            try:
                geometry=normalize_window_geometry(geometry or self.panel_geometry.get(name),
                    self.root.winfo_screenwidth(),self.root.winfo_screenheight())
                self.root.tk.call('wm','geometry',tab._w,geometry)
                if not popover:
                    self.root.tk.call('wm','deiconify',tab._w)
                    self.root.tk.call('raise',tab._w)
            except tk.TclError as error:
                self.status.set(f'Impossibile spostare il pannello {name}: {error}')
                return
            if not popover:
                self.panel_popovers.discard(name)
                self.panel_floating[name]=True
            self.panel_visibility[name].set(True)
            self.panel_geometry[name]=geometry
            self.place_panel_resize_grips(name)
            self.refresh_context_panel_rail()
            if save:self.schedule_panel_layout_save()
            return
        if str(tab) not in owner.tabs():return
        owner.forget(tab);self.panel_headers[name].pack(fill='x',padx=6,pady=4,before=self.panel_scroll_canvases[name])
        try:
            self.root.tk.call('wm','manage',tab._w)
            self.root.tk.call('wm','transient',tab._w,self.root._w)
            self.root.tk.call('wm','overrideredirect',tab._w,1)
            localization.set_window_title(tab,name)
            fallback=(self.context_palette_default_geometry(name) if name in CONTEXT_PANEL_NAMES and
                      self.panel_groups.get(name)=='context' else None)
            geometry=normalize_window_geometry(geometry or self.panel_geometry.get(name) or fallback,
                self.root.winfo_screenwidth(),self.root.winfo_screenheight())
            self.root.tk.call('wm','geometry',tab._w,geometry)
            self.root.tk.call('wm','minsize',tab._w,min(320,self.root.winfo_screenwidth()),min(240,self.root.winfo_screenheight()))
            self.root.tk.call('wm','protocol',tab._w,'WM_DELETE_WINDOW',self.panel_close_callbacks[name])
            if not popover:
                # The frame may have been withdrawn on its previous dock.
                self.root.tk.call('wm','deiconify',tab._w)
                self.root.tk.call('raise',tab._w)
        except tk.TclError as error:
            try:self.root.tk.call('wm','withdraw',tab._w)
            except tk.TclError:pass
            try:self.root.tk.call('wm','forget',tab._w)
            except tk.TclError:pass
            self.panel_headers[name].pack_forget()
            self.panel_floating.pop(name,None);self.panel_popovers.discard(name)
            self.panel_collapsed.discard(name);self.panel_visibility[name].set(True)
            if str(tab) not in owner.tabs():
                try:self.insert_panel_in_order(name)
                except (AttributeError,IndexError,KeyError,tk.TclError,ValueError):
                    owner.add(tab,text=self.dock_tab_title(name))
            self.refresh_context_panel_rail()
            self.status.set(f'Impossibile staccare il pannello {name}: {error}')
            return
        if popover:self.panel_popovers.add(name)
        else:self.panel_floating[name]=True
        self.panel_visibility[name].set(True)
        self.panel_geometry[name]=geometry
        self.refresh_context_panel_icons()
        self.place_panel_resize_grips(name)
        if name=='Strumento' and self.panel_groups.get(name)=='context':self.panel_context_visible.set(True)
        self.refresh_context_panel_rail()
        if save:self.schedule_panel_layout_save()

    def dock_panel(self,name,save=True,show_context=True):
        if name not in self.panel_floating and name not in self.panel_popovers:return
        if name in self.panel_collapsed:self.expand_context_floating_panel(name,save=False)
        tab=self.panel_tabs[name];owner=self.panel_home[name]
        try:
            geometry=self.root.tk.call('wm','geometry',tab._w)
            self.panel_geometry[name]=normalize_window_geometry(geometry,self.root.winfo_screenwidth(),self.root.winfo_screenheight())
            self.root.tk.call('wm','withdraw',tab._w)
            self.root.tk.call('wm','forget',tab._w)
        except tk.TclError as error:
            self.status.set(f'Impossibile riagganciare il pannello {name}: {error}')
            return
        self.panel_headers[name].pack_forget();self.panel_floating.pop(name,None);self.panel_popovers.discard(name)
        self.hide_panel_resize_grips(name)
        self.insert_panel_in_order(name)
        self.panel_visibility[name].set(True);owner.select(tab)
        if name=='Strumento' and self.panel_groups.get(name)=='context':self.panel_context_visible.set(True)
        self.refresh_context_panel_rail()
        if show_context and name in CONTEXT_PANEL_NAMES and self.panel_groups.get(name)=='context':
            self.set_context_palette_visible(name,True,save=False)
        if save:self.schedule_panel_layout_save()

    def hide_panel(self,name,save=True):
        if name in CONTEXT_PANEL_NAMES and self.panel_groups.get(name)=='context':
            self.set_context_palette_visible(name,False,save=save);return
        tab=self.panel_tabs[name]
        if name in self.panel_floating:
            try:
                geometry=self.root.tk.call('wm','geometry',tab._w)
                if geometry:
                    self.panel_geometry[name]=normalize_window_geometry(
                        geometry,self.root.winfo_screenwidth(),self.root.winfo_screenheight())
                self.root.tk.call('wm','withdraw',tab._w)
            except tk.TclError as error:
                self.status.set(f'Impossibile nascondere il pannello {name}: {error}')
                return
        else:
            owner=self.panel_home[name]
            if str(tab) in owner.tabs():owner.forget(tab)
        self.panel_visibility[name].set(False)
        self.refresh_context_panel_rail()
        if save:self.schedule_panel_layout_save()

    def show_panel(self,name,save=True):
        if name in CONTEXT_PANEL_NAMES and self.panel_groups.get(name)=='context':
            self.set_context_palette_visible(name,True,save=save);return
        if name in self.panel_floating:
            self.root.tk.call('wm','deiconify',self.panel_tabs[name]._w)
        else:
            owner=self.panel_home[name];tab=self.panel_tabs[name]
            if str(tab) not in owner.tabs():
                self.insert_panel_in_order(name)
            if self.panel_groups.get(name)=='context':
                self.set_context_panel_visible(True,save=False)
            owner.select(tab)
        self.panel_visibility[name].set(True)
        self.refresh_context_panel_rail()
        if save:self.schedule_panel_layout_save()

    def select_panel(self,name):
        self.show_panel(name)
        if name in self.panel_floating or name in self.panel_popovers:
            self.root.tk.call('wm','deiconify',self.panel_tabs[name]._w)
            self.root.tk.call('raise',self.panel_tabs[name]._w)
        else:self.panel_home[name].select(self.panel_tabs[name])

    def toggle_panel(self,name):
        if self.panel_visibility[name].get():self.show_panel(name)
        else:self.hide_panel(name)

    def schedule_panel_layout_save(self,name=None):
        if (getattr(self,'restoring_panel_layout',False) or
                (name is not None and name not in self.panel_floating and name not in self.panel_popovers)):return
        if self.panel_layout_save_after is not None:
            try:self.root.after_cancel(self.panel_layout_save_after)
            except tk.TclError:pass
        self.panel_layout_save_after=self.root.after(450,self.save_panel_layout)

    def save_panel_layout(self):
        self.panel_layout_save_after=None
        try:
            data=self.read_ui_preferences();data['panel_layout']=self.panel_layout_snapshot()
            data['chrome_layout']=self.chrome_layout_snapshot()
            _atomic_json(user_config_path('ui_preferences.json',legacy_path=ROOT/'ui_preferences.json'),data)
        except (OSError,ValueError,TypeError,tk.TclError) as error:self.status.set('Layout pannelli non salvato: '+str(error))

    def read_ui_preferences(self):
        path=user_config_path('ui_preferences.json',legacy_path=ROOT/'ui_preferences.json')
        try:data=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
        except (OSError,ValueError,TypeError):data={}
        return data if isinstance(data,dict) else {}

    def change_language(self,code):
        previous=localization.current_language()
        try:
            localization.save_language(user_config_path('language.json'),code)
        except (OSError,ValueError,TypeError) as error:
            self.language_var.set(previous)
            messagebox.showerror('Lingua non salvata',f'Impossibile salvare la lingua scelta: {error}',parent=self.root)
            return
        selected=localization.set_language(code,self.root)
        self.language_var.set(selected)
        self.refresh_context_options_button()
        self.history_panel_tooltip.text=localization.tr('Storia')
        self.refresh_menu_shortcut_labels()
        if self.video_info is not None:
            self.refresh_video_list(force_rebuild=True)
        self.command_palette.refresh_language()
        self.help_center.refresh_language()
        self.status.set(localization.tr('Lingua aggiornata.'))

    def panel_layout_snapshot(self):
        floating={}
        geometries=dict(getattr(self,'panel_geometry',{}))
        for name in set(self.panel_floating)|set(self.panel_popovers):
            if name not in self.panel_tabs:continue
            if name in self.panel_collapsed:
                geometry=self.panel_geometry.get(name,'')
            else:
                try:geometry=self.root.tk.call('wm','geometry',self.panel_tabs[name]._w)
                except tk.TclError:geometry=self.panel_geometry.get(name,'')
            if geometry:
                geometry=normalize_window_geometry(geometry,self.root.winfo_screenwidth(),self.root.winfo_screenheight())
                geometries[name]=geometry
                if name in self.panel_floating and not (name in CONTEXT_PANEL_NAMES and self.panel_groups.get(name)=='context'):
                    floating[name]=geometry
        context_visible_panels=[name for name in CONTEXT_PANEL_NAMES
            if self.panel_groups.get(name)=='context' and
               self.panel_visibility.get(name) and self.panel_visibility[name].get()]
        return {'version':PANEL_LAYOUT_VERSION,
                'order':{group:list(names) for group,names in self.panel_order.items()},
                'groups':dict(self.panel_groups),
                'hidden':[name for name,var in self.panel_visibility.items() if not var.get()],
                'floating':floating,'geometry':geometries,
                'collapsed':[name for name in CONTEXT_PANEL_NAMES if name in self.panel_collapsed],
                'context_visible_panels':context_visible_panels,
                'context_visible':bool(self.panel_visibility.get('Strumento') and
                                       self.panel_visibility['Strumento'].get() and
                                       self.panel_groups.get('Strumento')=='context')}

    def refresh_workspace_menu(self):
        menu=getattr(self,'workspace_menu',None)
        if menu is None:return
        try:menu.delete(2,'end')
        except tk.TclError:pass
        menu.add_command(label='Salva area di lavoro…',command=self.save_workspace_layout)
        workspaces=self.read_ui_preferences().get('workspaces',{})
        if not isinstance(workspaces,dict):workspaces={}
        names=[name for name in workspaces if isinstance(name,str) and name.strip()]
        if names:
            menu.add_separator()
            for name in names:
                menu.add_command(label=name,command=lambda item=name:self.load_workspace_layout(item))
            menu.add_separator()
            menu.add_command(label='Elimina area di lavoro…',command=self.delete_workspace_layout)

    def save_workspace_layout(self):
        name=simpledialog.askstring('Salva area di lavoro','Nome del layout da salvare:',parent=self.root)
        if name is None:return
        name=name.strip()
        if not name:return
        data=self.read_ui_preferences();workspaces=data.get('workspaces',{})
        if not isinstance(workspaces,dict):workspaces={}
        if name in workspaces and not messagebox.askyesno('Sovrascrivi area di lavoro',
                f"L’area di lavoro ‘{name}’ esiste già. Vuoi sostituirla?",parent=self.root):return
        workspaces[name]={'panels':self.panel_layout_snapshot(),'chrome':self.chrome_layout_snapshot(),
                          'tools':list(self.tool_order)};data['workspaces']=workspaces
        try:
            _atomic_json(user_config_path('ui_preferences.json',legacy_path=ROOT/'ui_preferences.json'),data)
            self.refresh_workspace_menu();self.status.set(f"Area di lavoro ‘{name}’ salvata.")
        except (OSError,ValueError,TypeError) as error:self.status.set('Area di lavoro non salvata: '+str(error))

    def load_workspace_layout(self,name):
        workspaces=self.read_ui_preferences().get('workspaces',{})
        layout=workspaces.get(name) if isinstance(workspaces,dict) else None
        if not isinstance(layout,dict):
            self.status.set(f"Area di lavoro ‘{name}’ non trovata.");self.refresh_workspace_menu();return
        if isinstance(layout.get('panels'),dict):
            self.apply_panel_layout(layout['panels'],save=False)
            self.apply_chrome_layout(layout.get('chrome',{}),save=False)
            if isinstance(layout.get('tools'),list):
                self.tool_order=normalize_tool_order(layout['tools'],TOOLS);self.reflow_tool_buttons();self.save_tool_order()
        else:
            self.apply_panel_layout(layout,save=False)
        self.save_panel_layout();self.save_chrome_layout()
        self.status.set(f"Area di lavoro ‘{name}’ caricata.")

    def delete_workspace_layout(self):
        data=self.read_ui_preferences();workspaces=data.get('workspaces',{})
        if not isinstance(workspaces,dict) or not workspaces:
            self.refresh_workspace_menu();return
        name=simpledialog.askstring('Elimina area di lavoro',
            'Nome da eliminare ('+', '.join(workspaces)+'):',parent=self.root)
        if name is None:return
        name=name.strip()
        if name not in workspaces:
            self.status.set(f"Area di lavoro ‘{name}’ non trovata.");return
        if not messagebox.askyesno('Elimina area di lavoro',f"Eliminare ‘{name}’?",parent=self.root):return
        del workspaces[name];data['workspaces']=workspaces
        try:
            _atomic_json(user_config_path('ui_preferences.json',legacy_path=ROOT/'ui_preferences.json'),data)
            self.refresh_workspace_menu();self.status.set(f"Area di lavoro ‘{name}’ eliminata.")
        except (OSError,ValueError,TypeError) as error:self.status.set('Area di lavoro non eliminata: '+str(error))

    def reset_workspace_layout(self):
        self.tool_order=list(TOOLS);self.reflow_tool_buttons();self.save_tool_order()
        self.apply_panel_layout({'order':PANEL_DEFAULT_ORDER,'groups':PANEL_DEFAULT_GROUPS,
                                 'hidden':[],'floating':{}},save=True)
        self.apply_chrome_layout({'docks':{'Barra comandi':'alto','Strumenti':'sinistra'},'floating':{},
                                  'hidden':[],'panel_group_side':'right','panel_group_floating':False,
                                  'panel_group_hidden':False,'rulers':False,'ruler_snap':False},save=True)
        self.status.set('Finestre, barre e righelli ripristinati al layout predefinito.')

    def apply_panel_layout(self,layout,save=False):
        defaults={name:PANEL_DEFAULT_GROUPS.get(name,'tools') for name in self.panel_tabs}
        normalized=normalize_panel_layout(layout,list(self.panel_tabs),defaults,
            self.root.winfo_screenwidth(),self.root.winfo_screenheight())
        requested_collapsed=layout.get('collapsed',()) if isinstance(layout,dict) else ()
        if not isinstance(requested_collapsed,(list,tuple,set)):requested_collapsed=()
        collapsed={name for name in requested_collapsed if name in CONTEXT_PANEL_NAMES}
        collapsed_geometries={name:normalized['geometry'].get(name) for name in collapsed}
        self.restoring_panel_layout=True
        try:
            for name in list(set(self.panel_floating)|set(self.panel_popovers)):
                self.dock_panel(name,save=False,show_context=False)
            for name,group in normalized['groups'].items():
                if self.panel_groups.get(name)!=group:self.move_panel_group(name,group,save=False,select=False)
            self.panel_order={group:list(normalized['order'].get(group,[]))
                              for group in ('items','tools','context')}
            self.panel_geometry.update(normalized['geometry'])
            for group in ('items','tools','context'):
                owner=self.panel_owner_for_group(group)
                for index,name in enumerate(self.panel_order[group]):
                    owner.insert(index,self.panel_tabs[name])
            for name,geometry in normalized['floating'].items():
                if name in CONTEXT_PANEL_NAMES and normalized['groups'].get(name)=='context':
                    self.panel_geometry[name]=geometry;continue
                self.detach_panel(name,geometry=geometry,save=False)
            for name in normalized['hidden']:self.hide_panel(name,save=False)
            for name in self.panel_tabs:
                if name in normalized['hidden']:
                    self.panel_visibility[name].set(False)
                elif not (name in CONTEXT_PANEL_NAMES and
                          normalized['groups'].get(name)=='context'):
                    self.panel_visibility[name].set(True)
            visible_context=set(normalized.get('context_visible_panels',()))
            for name in CONTEXT_PANEL_NAMES:
                if normalized['groups'].get(name)=='context':
                    self.set_context_palette_visible(name,name in visible_context,save=False)
            for name in collapsed & visible_context:
                if normalized['groups'].get(name)!='context':continue
                geometry=collapsed_geometries.get(name)
                if geometry:self.panel_geometry[name]=geometry
                if name not in self.panel_floating:
                    self.detach_panel(name,geometry=geometry or self.panel_geometry.get(name),save=False)
                self.collapse_context_floating_panel(name,save=False)
            self.refresh_context_panel_rail()
            for owner in (self.item_panels,self.panels,self.panel_context_notebook):
                if owner.tabs():owner.select(owner.tabs()[0])
        except (AttributeError,KeyError,TypeError,tk.TclError) as error:
            self.status.set('Layout pannelli ignorato: '+str(error))
        finally:self.restoring_panel_layout=False
        if save:self.save_panel_layout()

    def restore_panel_layout(self):
        preferences=self.read_ui_preferences()
        layout=prepare_startup_panel_layout(
            preferences.get('panel_layout',{}),list(self.panel_tabs),
            {name:PANEL_DEFAULT_GROUPS.get(name,'tools') for name in self.panel_tabs},
            self.root.winfo_screenwidth(),self.root.winfo_screenheight())
        self.apply_panel_layout(layout,save=False)

    def animate_selection(self):
        self.selection_animation_after=None
        if not self.selection_animation.get():return
        interaction_active=(self.zoom_preview_timer is not None or self.wand_stroke is not None or
                            self.paint_stroke is not None or self.middle_last is not None or
                            getattr(self,'move_preview_active',False) or self.layer_preview_timer is not None or
                            self.composition_preview_timer is not None or self.busy or self.lasso_dragging or
                            bool(self.lasso_points))
        if interaction_active:
            # Dense raster ants can cost tens of milliseconds per frame. Freeze
            # them while the user is performing another gesture, then resume.
            self.selection_animation_after=self.root.after(160,self.animate_selection)
            return
        self.ants_phase=(self.ants_phase+1)%8
        try:self.update_selection_animation()
        finally:
            if self.selection_animation.get():
                self.selection_animation_after=self.root.after(80,self.animate_selection)

    def update_selection_animation(self):
        if getattr(self,'ants_vector_mode',False):
            phase=self.ants_phase%8
            self.canvas.itemconfigure('selection_ants_vector_white',dashoffset=phase)
            self.canvas.itemconfigure('selection_ants_vector_black',dashoffset=(phase+4)%8)
            return
        if getattr(self,'ants_tile_mode',False) and self.ants_boundary is not None:
            self.update_selection_bitmap_tiles()
            return
        if getattr(self,'ants_bitmap_mode',False) and self.ants_boundary is not None:
            import cv2,numpy as np
            edge=self.ants_boundary>0
            def bitmap(color,mask):
                x,y,w,h=cv2.boundingRect(np.uint8(mask))
                data=selection_bitmap_xbm_data(mask[y:y+h,x:x+w]) if w and h else selection_bitmap_xbm_data(np.zeros((1,1),dtype=np.uint8))
                return tk.BitmapImage(master=self.root,data=data,foreground=color),x,y
            if self.ants_band_edges is None and self.ants_zero_edges is None:
                # At low zoom dense masks reuse two complementary phases.
                phase=self.ants_phase%8 if getattr(self,'scale',1.0)>=2 else (0 if self.ants_phase%8<4 else 4)
                if phase not in self.ants_frames:
                    white=((self.ants_pattern+phase)%8)<4
                    images=(bitmap('white',edge&white),bitmap('black',edge&~white))
                    self.ants_frames[phase]=images
                self.ants_photo=self.ants_frames[phase]
            else:
                if self.ants_phase not in self.ants_frames:
                    white=((self.ants_pattern+self.ants_phase)%8)<4
                    images=[]
                    for color,mask in (('white',edge&white),('black',edge&~white)):
                        images.append(bitmap(color,mask))
                    if self.ants_band_edges is not None:
                        mask=(self.ants_band_edges>0)&~white
                        images.append(bitmap('black',mask))
                    if self.ants_zero_edges is not None:
                        zero=self.ants_zero_edges>0;tri=((self.ants_pattern.astype('uint16')+self.ants_phase)//3)%3
                        for color,value in (('white',0),('black',1),('#6e0014',2)):
                            images.append(bitmap(color,zero&(tri==value)))
                    self.ants_frames[self.ants_phase]=tuple(images)
                self.ants_photo=self.ants_frames[self.ants_phase]
            if self.canvas.find_withtag('selection_ants_white'):
                tags=['selection_ants_white','selection_ants_black']
                if self.ants_band_edges is not None:
                    tags.append('selection_ants_band')
                if self.ants_zero_edges is not None:
                    tags.extend(('selection_ants_zero_white','selection_ants_zero_black','selection_ants_zero_red'))
                for tag,(photo,x,y) in zip(tags,self.ants_photo):
                    self.canvas.itemconfigure(tag,image=photo);self.canvas.coords(tag,self.ants_origin[0]+x,self.ants_origin[1]+y)
            return
        if not self.canvas.find_withtag('selection_ants') or getattr(self,'ants_boundary',None) is None: return
        import numpy as np
        if self.ants_phase not in self.ants_frames:
            if self.ants_coordinates is None:
                rgba=self.ants_base.copy();white=((self.ants_pattern+self.ants_phase)%8)<4;strong=self.ants_boundary>0
                rgba[strong,:3]=np.uint8(white[strong,None])*255;rgba[strong,3]=255
                if self.ants_band_edges is not None:
                    edges=self.ants_band_edges>0;rgba[edges,:3]=np.where(white[edges,None],self.ants_base[edges,:3],0);rgba[edges,3]=255
                if self.ants_zero_edges is not None:
                    edges=self.ants_zero_edges>0;tri=((self.ants_pattern.astype('uint16')+self.ants_phase)//3)%3
                    rgba[edges,:3]=np.array([[255,255,255],[0,0,0],[110,0,20]],dtype='uint8')[tri[edges]];rgba[edges,3]=255
            else:
                rgba=self.ants_base.copy()
                strong,band,zero=self.ants_coordinates
                white=((self.ants_pattern[strong]+self.ants_phase)%8)<4
                rgba[strong]=np.column_stack((np.uint8(white)*255,np.uint8(white)*255,np.uint8(white)*255,np.full(white.shape,255,dtype='uint8')))
                if band is not None:
                    white=((self.ants_pattern[band]+self.ants_phase)%8)<4
                    rgba[band[0],band[1],:3]=np.where(white[:,None],self.ants_base[band[0],band[1],:3],0);rgba[band[0],band[1],3]=255
                if zero is not None:
                    tri=((self.ants_pattern[zero].astype('uint16')+self.ants_phase)//3)%3
                    rgba[zero[0],zero[1],:3]=np.array([[255,255,255],[0,0,0],[110,0,20]],dtype='uint8')[tri];rgba[zero[0],zero[1],3]=255
            image=Image.fromarray(rgba)
            if image.size!=self.ants_target_size: image=image.resize(self.ants_target_size,Image.Resampling.NEAREST)
            self.ants_frames[self.ants_phase]=ImageTk.PhotoImage(image)
        self.ants_photo=self.ants_frames[self.ants_phase]
        self.canvas.itemconfigure('selection_ants',image=self.ants_photo)

    def cancel_selection_bitmap_jobs(self):
        """Invalidate pending tile callbacks before replacing the visible outline."""
        self.ants_tile_generation=getattr(self,'ants_tile_generation',0)+1
        pending=getattr(self,'ants_tile_after',None)
        if pending is not None:
            try:self.root.after_cancel(pending)
            except (AttributeError,tk.TclError):pass
        self.ants_tile_after=None;self.ants_tile_build=None;self.ants_tile_items=[]

    def show_selection_bitmap_tiles(self,tiles):
        """Create or update the Canvas pair for each tiled monochrome phase."""
        for index,(white,white_x,white_y,black,black_x,black_y) in enumerate(tiles):
            self.show_selection_bitmap_tile(index,(white,white_x,white_y,black,black_x,black_y))
        self.ants_photo=tiles

    def show_selection_bitmap_tile(self,index,tile):
        white,white_x,white_y,black,black_x,black_y=tile
        items=self.ants_tile_items
        if index<len(items):white_item,black_item=items[index]
        else:
            white_item=self.canvas.create_image(0,0,anchor='nw',image=white,
                tags=('selection_outline','selection_ants','selection_ants_white'))
            black_item=self.canvas.create_image(0,0,anchor='nw',image=black,
                tags=('selection_outline','selection_ants','selection_ants_black'))
            items.append((white_item,black_item))
        self.canvas.itemconfigure(white_item,image=white)
        self.canvas.coords(white_item,self.ants_origin[0]+white_x,self.ants_origin[1]+white_y)
        self.canvas.itemconfigure(black_item,image=black)
        self.canvas.coords(black_item,self.ants_origin[0]+black_x,self.ants_origin[1]+black_y)
        self.ants_tile_items=items

    def update_selection_bitmap_tiles(self):
        """Yield dense bitmap-outline uploads to Tk between bounded tile callbacks."""
        phase=self.ants_phase%8 if getattr(self,'scale',1.0)>=2 else (0 if self.ants_phase%8<4 else 4)
        tiles=self.ants_frames.get(phase)
        if tiles is not None:
            self.show_selection_bitmap_tiles(tiles)
            return
        build=getattr(self,'ants_tile_build',None)
        if build is not None:
            if build['tiles']:self.show_selection_bitmap_tiles(build['tiles'])
            return
        if self.ants_frames:
            nearest=min(self.ants_frames,key=lambda cached:abs(cached-phase))
            self.show_selection_bitmap_tiles(self.ants_frames[nearest])
        build={'phase':phase,'generation':self.ants_tile_generation,'index':0,'tiles':[]}
        self.ants_tile_build=build
        self.ants_tile_after=self.root.after_idle(lambda state=build:self.build_selection_bitmap_tile(state))

    def build_selection_bitmap_tile(self,build):
        if build is not self.ants_tile_build or build['generation']!=self.ants_tile_generation:return
        self.ants_tile_after=None
        index=build['index']
        if index>=len(self.ants_tile_boxes):
            self.ants_frames[build['phase']]=tuple(build['tiles'])
            self.ants_tile_build=None
            self.update_selection_bitmap_tiles()
            return
        import numpy as np
        x0,y0,x1,y1=self.ants_tile_boxes[index]
        edge=self.ants_boundary[y0:y1,x0:x1]>0
        white=((self.ants_pattern[y0:y1,x0:x1]+build['phase'])%8)<4
        def make_bitmap(color,mask):
            points=np.argwhere(mask)
            if points.size:
                top,left=points.min(axis=0);bottom,right=points.max(axis=0)+1
                bitmap_mask=mask[top:bottom,left:right]
                offset_x,offset_y=int(left),int(top)
            else:
                bitmap_mask=np.zeros((1,1),dtype=np.uint8);offset_x=offset_y=0
            data=selection_bitmap_xbm_data(bitmap_mask)
            image=tk.BitmapImage(master=self.root,data=data,foreground=color)
            return image,x0+offset_x,y0+offset_y
        white_image,white_x,white_y=make_bitmap('white',edge&white)
        black_image,black_x,black_y=make_bitmap('black',edge&~white)
        tile=(white_image,white_x,white_y,black_image,black_x,black_y)
        build['tiles'].append(tile);build['index']+=1
        self.show_selection_bitmap_tile(index,tile)
        self.ants_tile_after=self.root.after_idle(lambda state=build:self.build_selection_bitmap_tile(state))

    def place_selection_outline(self,x,y):
        if self.ants_vector_mode:
            import numpy as np
            box=getattr(self,'ants_vector_box',None);vector_size=getattr(self,'ants_vector_size',None)
            if box is not None and vector_size is not None:
                sx=(box[2]-box[0])*self.scale/vector_size[0];sy=(box[3]-box[1])*self.scale/vector_size[1]
                origin_x=self.ox+box[0]*self.scale;origin_y=self.oy+box[1]*self.scale
            items=getattr(self,'ants_vector_items',[])
            reusable=(len(items)==len(self.ants_vector_contours) and
                      all(self.canvas.type(white) and self.canvas.type(black) for white,black in items))
            if not reusable:
                self.canvas.delete('selection_outline');items=[]
            for index,contour in enumerate(self.ants_vector_contours):
                coords=selection_outline_contour_path(contour).copy()
                if box is None or vector_size is None:coords+=np.array((x,y),dtype=np.float32)
                else:
                    coords[:,0]=origin_x+coords[:,0]*sx;coords[:,1]=origin_y+coords[:,1]*sy
                coords=coords.reshape(-1).tolist()
                coords.extend(coords[:2])
                if reusable:
                    white,black=items[index]
                    self.canvas.coords(white,*coords);self.canvas.coords(black,*coords)
                    self.canvas.itemconfigure(white,dashoffset=self.ants_phase%8)
                    self.canvas.itemconfigure(black,dashoffset=(self.ants_phase+4)%8)
                else:
                    white=self.canvas.create_line(*coords,fill='white',width=1,dash=(4,4),dashoffset=self.ants_phase%8,tags=('selection_outline','selection_ants','selection_ants_vector_white'))
                    black=self.canvas.create_line(*coords,fill='black',width=1,dash=(4,4),dashoffset=(self.ants_phase+4)%8,tags=('selection_outline','selection_ants','selection_ants_vector_black'))
                    items.append((white,black))
            self.ants_vector_items=items
            return
        if getattr(self,'ants_tile_mode',False):
            self.ants_origin=(x,y)
            self.update_selection_animation()
            return
        if self.ants_bitmap_mode:
            self.ants_origin=(x,y)
            self.update_selection_animation()
            index=2
            if self.ants_band_edges is not None:
                photo,dx,dy=self.ants_photo[index];self.canvas.create_image(x+dx,y+dy,anchor='nw',image=photo,tags=('selection_outline','selection_ants_band'));index+=1
            if self.ants_zero_edges is not None:
                for offset,tag in enumerate(('selection_ants_zero_white','selection_ants_zero_black','selection_ants_zero_red')):
                    photo,dx,dy=self.ants_photo[index+offset];self.canvas.create_image(x+dx,y+dy,anchor='nw',image=photo,tags=('selection_outline',tag))
            for i,color in enumerate(('white','black')):
                photo,dx,dy=self.ants_photo[i];self.canvas.create_image(x+dx,y+dy,anchor='nw',image=photo,tags=('selection_outline','selection_ants','selection_ants_'+color))
        else:
            self.canvas.create_image(x,y,anchor='nw',tags=('selection_outline','selection_ants'))
            self.update_selection_animation()

    def draw_selection_outline(self,box,shown_size,place=True):
        previous_vector_mode=self.ants_vector_mode;previous_vector_items=getattr(self,'ants_vector_items',[])
        self.cancel_selection_bitmap_jobs()
        self.ants_boundary=None;self.ants_low_boundary=None;self.ants_delete_values=None;self.ants_band_edges=None
        self.ants_bitmap_mode=False;self.ants_tile_mode=False;self.ants_tile_boxes=();self.ants_tile_items=[]
        self.ants_vector_mode=False;self.ants_vector_contours=();self.ants_vector_box=None;self.ants_vector_size=None
        if self.doc.selection is None or self.preview_selection.get():
            self.canvas.delete('selection_outline');self.ants_vector_items=[]
            return
        color_view=self.show_delete_area.get()
        fast_zoom=self.zoom_preview_timer is not None or self.wand_stroke is not None
        preview_limit=128 if self.wand_stroke is not None else 300
        # At high zoom draw at screen resolution. Overlapping Tk dashed lines
        # can lose their phase offset on Windows and hide the white stroke.
        use_vectors=not fast_zoom and not color_view
        if use_vectors and shown_size[0]*shown_size[1]>200_000:
            import cv2,numpy as np,math
            doc_w,doc_h=self.doc.size
            padding=max(32,int(math.ceil(64/max(self.scale,1e-6))))
            x0=max(0,(box[0]//padding)*padding-padding);y0=max(0,(box[1]//padding)*padding-padding)
            x1=min(doc_w,((box[2]+padding-1)//padding)*padding+padding);y1=min(doc_h,((box[3]+padding-1)//padding)*padding+padding)
            vector_box=(x0,y0,x1,y1);vector_size=(max(1,x1-x0),max(1,y1-y0))
            vector_key=(id(self.doc),id(self.doc.selection),self.doc.selection_revision,vector_box)
            vector_cache=getattr(self,'selection_vector_cache',None)
            if vector_cache is not None and vector_cache[0]==vector_key and vector_cache[1] is self.doc.selection:
                vector_result=vector_cache[2]
            else:
                vector_result=None
                source_area=vector_size[0]*vector_size[1]
                if vector_box and source_area<=2_000_000:
                    region=self.doc.selection.crop(vector_box)
                    mask=np.uint8(np.asarray(region)>=128)*255
                    kernel=cv2.getStructuringElement(cv2.MORPH_CROSS,(3,3))
                    eroded=cv2.erode(mask,kernel,borderType=cv2.BORDER_CONSTANT,borderValue=0)
                    rough_boundary=cv2.bitwise_and(mask,cv2.bitwise_not(eroded))
                    if cv2.countNonZero(rough_boundary)<=max(5_000,rough_boundary.size//100):
                        contours,_=cv2.findContours(mask,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
                        if selection_vector_contours_usable(contours):
                            vector_result=(tuple(contour.reshape(-1,2).copy() for contour in contours),None)
                self.selection_vector_cache=(vector_key,self.doc.selection,vector_result)
            if vector_result is not None:
                reusable=(previous_vector_mode and len(previous_vector_items)==len(vector_result[0]) and
                          all(self.canvas.type(white) and self.canvas.type(black) for white,black in previous_vector_items))
                if not reusable:self.canvas.delete('selection_outline');previous_vector_items=[]
                self.ants_boundary=None;self.ants_vector_mode=True;self.ants_vector_contours=vector_result[0]
                self.ants_vector_items=previous_vector_items if reusable else []
                self.ants_vector_box=vector_box;self.ants_vector_size=vector_size;self.ants_target_size=shown_size;self.ants_frames={}
                if place:self.place_selection_outline(0,0)
                return
        self.canvas.delete('selection_outline');self.ants_vector_items=[]
        key=(id(self.doc),id(self.doc.selection),self.doc.selection_revision,box,shown_size,color_view,fast_zoom,preview_limit,self.selection_animation.get(),use_vectors,
             self.delete_colors_opaque.get() if color_view else None,
             self.show_unselected.get() if color_view else None,
             tuple(flag.get() for flag in self.deletion_color_enabled) if color_view else None,
             self.root.globalgetvar(self.deletion_detail._name) if color_view else None)
        cache=getattr(self,'selection_outline_cache',None)
        if not isinstance(cache,list):cache=[] if cache is None else [cache]
        cached_index=next((index for index,item in enumerate(cache)
                           if item[0]==key and item[1] is self.doc.selection),None)
        if cached_index is not None:
            cached=cache.pop(cached_index);cache.append(cached);self.selection_outline_cache=cache
            (self.ants_boundary,self.ants_low_boundary,self.ants_delete_values,self.ants_band_edges,
             self.ants_base,self.ants_zero_edges,self.ants_pattern,self.ants_frames,self.ants_coordinates,self.ants_target_size,
             self.ants_vector_mode,self.ants_vector_contours,self.ants_bitmap_mode,
             self.ants_tile_mode,self.ants_tile_boxes)=cached[2]
            x=self.ox+box[0]*self.scale;y=self.oy+box[1]*self.scale
            if place:self.place_selection_outline(x,y)
            return
        import cv2,numpy as np
        self.ants_target_size=shown_size
        factor=min(1.0,preview_limit/max(shown_size)) if fast_zoom else 1.0
        outline_size=tuple(max(1,round(v*factor)) for v in shown_size)
        values=selection_outline_values(self.doc.selection,box,outline_size,fast_zoom)
        self.ants_delete_values=values;mask=np.uint8(values>=128)*255
        self.ants_low_boundary=None
        kernel=cv2.getStructuringElement(cv2.MORPH_CROSS,(3,3))
        eroded=cv2.erode(mask,kernel,borderType=cv2.BORDER_CONSTANT,borderValue=0)
        boundary=cv2.bitwise_and(mask,cv2.bitwise_not(eroded))
        if not boundary.any() and not (self.show_delete_area.get() and values.any()) and not (self.show_delete_area.get() and self.show_unselected.get()): return
        self.ants_boundary=boundary
        # Raster edges are exact without contour tracing; trace only sparse candidates for vectors.
        boundary_pixels=cv2.countNonZero(boundary)
        vector_limit=max(5_000,boundary.size//100)
        vector_candidate=use_vectors and boundary.size>200_000
        contours=()
        if vector_candidate and boundary_pixels<=vector_limit:
            contours,_=cv2.findContours(mask,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
        self.ants_vector_mode=(vector_candidate and selection_vector_contours_usable(contours))
        self.ants_vector_contours=tuple(contour.reshape(-1,2) for contour in contours) if self.ants_vector_mode else ()
        # Sparse RGBA PhotoImages can be very slow in Tk when a dense mask
        # leaves many isolated opaque edge pixels; use two native bitmaps then.
        dense_raster_edge=boundary_pixels>512
        self.ants_bitmap_mode=(not self.ants_vector_mode and not fast_zoom and
                               (boundary.size>200_000 or dense_raster_edge) and
                               not (color_view and self.selection_animation.get() and boundary.size<=1_000_000))
        rows=np.arange(values.shape[0],dtype=np.uint8)[:,None]
        columns=np.arange(values.shape[1],dtype=np.uint8)
        self.ants_pattern=(rows+columns)&7
        self.ants_zero_edges=None
        if color_view:
            # Each 8-bit selection weight has a fixed color and subdivision.
            percentages=np.maximum(1,np.rint(np.arange(1,256,dtype=np.float32)*100/255)).astype(np.int16)
            bands=(percentages-1)//10
            try: detail=max(1,min(10,int(self.deletion_detail.get())))
            except (ValueError,tk.TclError): detail=10
            colors=np.array([tuple(bytes.fromhex(color[1:])) for _,color in DELETION_COLORS],dtype=np.uint8)
            visible=np.array([flag.get() for flag in self.deletion_color_enabled])[bands]
            alpha=255 if self.delete_colors_opaque.get() else 110
            show_zero=self.show_unselected.get()
            palette=np.zeros((256,4),dtype=np.uint8)
            palette[1:,:3]=colors[bands]
            palette[1:,3]=visible*alpha
            if show_zero:
                palette[0]=(255,255,255,alpha)
            # Index whole RGBA pixels and view the result as four bytes again.
            packed_palette=palette.view(np.uint32).ravel()
            self.ants_base=packed_palette[values].view(np.uint8).reshape((*values.shape,4))
            if not fast_zoom:
                label_table=np.zeros(256,dtype=np.uint8)
                label_table[1:]=np.where(visible,bands*10+(percentages-1)%10//detail+1,0)
                labels=cv2.LUT(values,label_table)
                padded=cv2.copyMakeBorder(labels,1,1,1,1,cv2.BORDER_CONSTANT,value=0)
                low=cv2.erode(padded,kernel)[1:-1,1:-1]
                high=cv2.dilate(padded,kernel)[1:-1,1:-1]
                self.ants_band_edges=np.uint8((labels>0)&((labels!=low)|(labels!=high)))*255
                if show_zero:
                    zero_mask=np.uint8(values==0)*255
                    zero_eroded=cv2.erode(zero_mask,kernel,borderType=cv2.BORDER_CONSTANT,borderValue=0)
                    self.ants_zero_edges=cv2.bitwise_and(zero_mask,cv2.bitwise_not(zero_eroded))
                if self.ants_bitmap_mode:
                    self.ants_base[self.ants_band_edges>0,3]=255
                    if self.ants_zero_edges is not None:
                        self.ants_base[self.ants_zero_edges>0,3]=0
        else:
            # Bitmap ants draw their two colors as native Tk bitmaps and never
            # read the transparent RGBA backing image. Avoid retaining a full
            # four-byte-per-pixel allocation in every cached zoom view.
            self.ants_base=None if self.ants_bitmap_mode else np.zeros((*values.shape,4),dtype=np.uint8)
        self.ants_tile_mode=(self.ants_bitmap_mode and not color_view and
                             self.ants_band_edges is None and self.ants_zero_edges is None and
                             boundary.size>200_000)
        if self.ants_tile_mode:
            boxes=selection_bitmap_tile_boxes(values.shape[1],values.shape[0])
            self.ants_tile_boxes=tuple((a,b,c,d) for a,b,c,d in boxes if boundary[b:d,a:c].any())
        self.ants_frames={}
        edge_arrays=(self.ants_boundary,self.ants_band_edges,self.ants_zero_edges)
        # Dense edges use masks to avoid retaining large coordinate arrays.
        self.ants_coordinates=None
        if not self.ants_bitmap_mode and not self.ants_vector_mode:
            if sum(cv2.countNonZero(edge) for edge in edge_arrays if edge is not None)<=values.size//8:
                coordinates=[]
                for edge in edge_arrays:
                    if edge is None:
                        coordinates.append(None)
                        continue
                    points=cv2.findNonZero(edge)
                    if points is None:
                        empty=np.empty(0,dtype=np.int32)
                        coordinates.append((empty,empty))
                    else:
                        x_coords,y_coords=points.reshape(-1,2).T
                        coordinates.append((y_coords,x_coords))
                self.ants_coordinates=tuple(coordinates)
        # The sampled coverage has already been converted into the boundary,
        # color overlay and edge masks above; no renderer reads it afterward.
        self.ants_delete_values=None
        state=(self.ants_boundary,self.ants_low_boundary,self.ants_delete_values,self.ants_band_edges,
               self.ants_base,self.ants_zero_edges,self.ants_pattern,self.ants_frames,self.ants_coordinates,
               self.ants_target_size,self.ants_vector_mode,self.ants_vector_contours,self.ants_bitmap_mode,
               self.ants_tile_mode,self.ants_tile_boxes)
        cache=[item for item in cache if item[0]!=key]
        cache.append((key,self.doc.selection,state))
        cache_limit=(1 if self.scale>=2 else 4 if self.ants_bitmap_mode and not color_view else
                     1 if shown_size[0]*shown_size[1]>1_000_000 else 2)
        cache=cache[-cache_limit:]
        self.selection_outline_cache=cache
        x=self.ox+box[0]*self.scale;y=self.oy+box[1]*self.scale
        if place:self.place_selection_outline(x,y)

    def nudge_layers(self,dx,dy):
        if self.doc is None or self.busy: return 'break'
        indices=[index for index in self.selected_layer_indices() if not self.doc.layers[index].lock_position]
        if not indices:return 'break'
        self.doc.checkpoint()
        for index in indices: self.doc.layers[index].x+=dx;self.doc.layers[index].y+=dy
        self.doc.changed();self.render();return 'break'

    def sync_canvas_selection(self):
        self.refresh_layer_selection()
        if self.video_is_overlay:
            self.video_list.selection_clear(0,'end')
            for identity in self.selected_layer_ids:
                if not identity.startswith('video:') or identity not in self.layer_row_by_identity:continue
                try:index=int(identity.partition(':')[2])
                except ValueError:continue
                row=self.video_row_by_index.get(index)
                if row is not None:self.video_list.selection_set(row)
            if self.doc.layer.identity.startswith('video:'):
                self.video_current=int(self.doc.layer.identity.partition(':')[2]);row=self.video_row_by_index.get(self.video_current)
                if row is not None:self.video_selection_anchor=self.video_current;self.video_list.activate(row);self.video_list.selection_anchor(row)
        self.status.set(f'{len(self.selected_layer_ids)} livelli / frame selezionati');self.render()

    def pick_canvas_layer(self,p,add=False):
        import math
        for index in range(len(self.doc.layers)-1,-1,-1):
            layer=self.doc.layers[index]
            if not self.display_layer_visible(layer) or not layer.opacity:continue
            x=math.floor(p[0]-layer.x);y=math.floor(p[1]-layer.y)
            if not (0<=x<layer.pixels.width and 0<=y<layer.pixels.height):continue
            alpha_info=getattr(layer,'_alpha_info_cache',None)
            if alpha_info is not None and alpha_info[0]() is layer.pixels:
                bounds,opaque=alpha_info[1],alpha_info[2]
                if bounds is None:continue
                if isinstance(bounds,tuple) and not (bounds[0]<=x<bounds[2] and bounds[1]<=y<bounds[3]):continue
                hit=opaque or layer.pixels.getpixel((x,y))[3]>0
            else:hit=layer.pixels.getpixel((x,y))[3]>0
            if hit:
                if add:
                    if layer.identity in self.selected_layer_ids:
                        self.toggle_layer_identity(layer.identity)
                        if self.selected_layer_ids:
                            remaining=self.selected_layer_indices(include_active_fallback=False)
                            if remaining:self.doc.active=remaining[0]
                    else: self.toggle_layer_identity(layer.identity);self.doc.active=index
                else:
                    if layer.identity not in self.selected_layer_ids: self.selected_layer_ids={layer.identity}
                    self.doc.active=index
                self.layers_deselected=not bool(self.selected_layer_ids);self.sync_canvas_selection();return
        if not add:
            self.selected_layer_ids=set();self.layers_deselected=True;self.sync_canvas_selection()

    def select_layers_box(self,start,end,add=False):
        import math
        left,top=min(start[0],end[0]),min(start[1],end[1]);right,bottom=max(start[0],end[0]),max(start[1],end[1])
        chosen=set()
        for layer in self.doc.layers:
            if not layer.visible or not layer.opacity: continue
            box=(max(0,math.floor(left-layer.x)),max(0,math.floor(top-layer.y)),min(layer.pixels.width,math.ceil(right-layer.x)),min(layer.pixels.height,math.ceil(bottom-layer.y)))
            if box[2]>box[0] and box[3]>box[1] and layer_has_alpha_in_box(layer,box): chosen.add(layer.identity)
        if add: chosen|=self.selected_layer_ids
        if chosen:
            self.layers_deselected=False;self.selected_layer_ids=chosen;self.doc.active=next(n for n in range(len(self.doc.layers)-1,-1,-1) if self.doc.layers[n].identity in chosen)
            self.sync_canvas_selection()
        else:
            self.selected_layer_ids=set();self.layers_deselected=True;self.sync_canvas_selection()

    def crop_hit_edges(self,p):
        if p is None or self.crop_rect is None: return []
        left,top,right,bottom=self.crop_rect;threshold=18/max(self.scale,.001)
        x,y=p;edges=[]
        if top-threshold<=y<=bottom+threshold:
            horizontal=min([0,2],key=lambda n:abs(x-self.crop_rect[n]))
            if abs(x-self.crop_rect[horizontal])<=threshold: edges.append(horizontal)
        if left-threshold<=x<=right+threshold:
            vertical=min([1,3],key=lambda n:abs(y-self.crop_rect[n]))
            if abs(y-self.crop_rect[vertical])<=threshold: edges.append(vertical)
        return edges

    def lasso_edit_modifier(self,state):
        if state&1 or self.lasso_key_shift:return None
        if state&4 or self.lasso_key_ctrl:return 'remove'
        if state&ALT_MASK or self.lasso_key_alt:return 'edit'
        return None

    def lasso_edit_hit(self,point):
        if len(self.lasso_points)<1:return None
        radius=8/max(self.scale,.001);limit=radius*radius
        nearest=min(range(len(self.lasso_points)),key=lambda i:(point[0]-self.lasso_points[i][0])**2+(point[1]-self.lasso_points[i][1])**2)
        vertex=self.lasso_points[nearest]
        if (point[0]-vertex[0])**2+(point[1]-vertex[1])**2<=limit:return ('point',nearest,vertex)
        best=None
        for index,(a,b) in enumerate(zip(self.lasso_points,self.lasso_points[1:])):
            dx,dy=b[0]-a[0],b[1]-a[1];length=dx*dx+dy*dy
            if not length:continue
            t=max(0,min(1,((point[0]-a[0])*dx+(point[1]-a[1])*dy)/length));projection=(a[0]+t*dx,a[1]+t*dy)
            distance=(point[0]-projection[0])**2+(point[1]-projection[1])**2
            if distance<=limit and (best is None or distance<best[0]):best=(distance,index+1,projection)
        return None if best is None else ('segment',best[1],best[2])

    def move_lasso_vertex(self,event):
        drag=self.lasso_edit_drag
        if drag is None:return
        if self.doc is None or drag['document']!=(id(self.doc),self.doc.revision) or drag['index']>=len(self.lasso_points):self.lasso_edit_drag=None;return
        point=self.point(event,bounded=False)
        target=(max(0,min(self.doc.size[0],drag['anchor'][0]+point[0]-drag['start'][0])),max(0,min(self.doc.size[1],drag['anchor'][1]+point[1]-drag['start'][1])))
        if target==self.lasso_points[drag['index']]:return
        if not drag['checkpoint']:self.lasso_checkpoint();drag['checkpoint']=True
        self.invalidate_lasso_path();self.lasso_points[drag['index']]=target;self.cursor_position=(event.x,event.y);self.draw_lasso_trace()

    def press(self,e):
        if self.doc is not None and not self.busy:self.keep_ai_preview_before_action()
        if self.begin_guide_move(e):return 'break'
        if self.advanced_press(e):return
        if self.doc is None or self.busy: return
        if self.free_transform_state is not None:
            self.canvas.focus_set();self.free_transform_press(e);return
        self.canvas.focus_set();tool=self.tool.get();self.layer_move_start=None;self.cursor_position=(e.x,e.y);self.cursor_modifier_state=e.state
        if tool=='Naviga' and not self.canvas_auto_select.get(): self.canvas.scan_mark(e.x,e.y);return
        p=self.point(e,bounded=tool not in ('Sposta livello','Ritaglia') and not is_lasso_tool(tool))
        if p is None: return
        if self.canvas_auto_select.get() and tool in ('Naviga','Sposta livello'): self.pick_canvas_layer(p,add=bool(e.state&4))
        if tool=='Sposta selezione':
            if not self.finish_selection():return
            self.sync_independent_selection()
            if self.doc.selection is None:
                self.status.set('Crea prima una selezione da spostare.');return
            self.auto_selection=False
            source,offset=self.doc.selection_extent()
            self.selection_move_state={'document':self.doc,'source':source,'source_offset':offset,
                'start':p,'identity':self.doc.layer.identity,'checkpoint':False,'moved':False}
            self.status.set('Trascina per spostare la selezione. I pixel dell’immagine restano fermi.')
            return
        if tool=='Sposta pixel selezionati':
            if not self.finish_selection():return
            self.sync_independent_selection()
            if self.doc.selection is None:
                self.status.set('Crea prima una selezione di pixel da spostare.');return
            source,offset=self.doc.selection_extent();layer=self.doc.layer
            if layer.lock_pixels or layer.lock_position:
                self.status.set(localization.tr('Il livello attivo è bloccato per lo spostamento dei pixel.'));return
            self.pixel_move_state={'document':self.doc,'identity':layer.identity,'start':p,
                'source':source,'source_offset':offset,'base_pixels':layer.pixels,
                'base_origin':(layer.x,layer.y),'checkpoint':False,'moved':False,
                'last_delta':(0,0),'empty_notified':False}
            self.auto_selection=False
            self.status.set('Trascina per tagliare e spostare i pixel selezionati. I pixel restano nel livello anche fuori dalla tela.')
            return
        if tool=='Seleziona livelli con riquadro':
            self.layer_marquee=(p,p,bool(e.state&4));self.render();return
        if tool=='Ritaglia':
            self.crop_rect=self.crop_rect or (0,0,*self.doc.size)
            edges=self.crop_hit_edges(p)
            self.crop_drag=(p,tuple(self.crop_rect),edges) if edges else (p,(p[0],p[1],p[0],p[1]),[2,3])
            self.last_point=p;return
        if is_lasso_tool(tool):
            self.lasso_edit_drag=None;self.lasso_edit_suppress=False
            angle_anchor=self.lasso_points[-1] if self.lasso_points else None
            angle_count=len(self.lasso_points)
            edit_action=self.lasso_edit_modifier(e.state)
            if edit_action is not None:
                hit=self.lasso_edit_hit(p)
                if hit is not None:
                    kind,index,anchor=hit
                    self.last_point=None;self.lasso_press_start=None
                    if edit_action=='remove':
                        self.lasso_edit_suppress=True
                        if kind=='point':
                            self.lasso_checkpoint();self.lasso_points.pop(index)
                            self.invalidate_lasso_path()
                            if not self.lasso_points and self.lasso_start_state is not None:self.doc.selection,self.auto_selection=self.lasso_start_state
                            self.render() if not self.lasso_points else self.draw_lasso_trace()
                            self.status.set('Punto del laccio eliminato. Ctrl+Z ripristina.')
                        return
                    if kind=='segment':self.lasso_checkpoint();self.lasso_points.insert(index,anchor);self.invalidate_lasso_path()
                    self.lasso_edit_drag=dict(document=(id(self.doc),self.doc.revision),index=index,start=p,anchor=anchor,checkpoint=kind=='segment')
                    self.draw_lasso_trace();self.status.set('Alt: trascina per spostare il punto. Ctrl+Z annulla.');return
            route,hit=self.lasso_trace_points(p,e.state,follow=False,return_hit=True)
            magnetic=self.lasso_is_magnetic(e.state)
            if self.lasso_magnet_only_append.get() and magnetic and not hit:
                self.status.set('Calamita: nessun bordo agganciato; punto ignorato.')
                return
            if not route:route=[p]
            self.lasso_dragging=False;self.lasso_press_start=(e.x,e.y);self.lasso_click_only=self.lasso_is_magnetic(e.state)
            self.lasso_checkpoint(append=bool(self.lasso_points))
            if not self.lasso_points:
                self.lasso_start_state=(self.doc.selection,self.auto_selection)
                self.lasso_mode=self.lasso_modifier(e.state)
                if self.lasso_mode=='replace': self.doc.selection=None;self.auto_selection=False
            for i,q in enumerate(route):
                if not self.lasso_points or q!=self.lasso_points[-1]:
                    if i:self.lasso_checkpoint(append=True)
                    self.append_lasso_point(q)
            if self.lasso_angle_active():
                index=angle_count if angle_count and len(self.lasso_points)>angle_count else None
                self.lasso_angle_drag=dict(anchor=angle_anchor or self.lasso_points[-1],index=index,document=(id(self.doc),self.doc.revision))
                self.lasso_click_only=True
            self.lasso_last_time=time.monotonic();self.last_point=p
            if len(self.lasso_points)==1: self.render()
            else: self.draw_lasso_trace()
        elif tool=='Riempi':
            self.preview_ai.set(False)
            if self.fill_gradient.enabled.get():
                self.gradient_drag=(self.doc,self.doc.layer.identity,p)
                return
            self.action(lambda:self.doc.fill(self.foreground.get(),self.brush_opacity.get(),p,self.wand_tolerance.get(),self.wand_contiguous.get()),'Riempita l’area del colore cliccato. Ctrl+Z annulla.')
        elif tool==COLOR_INTENSITY_TOOL:
            self.select_color_intensity(p,e.state)
        elif is_wand_tool(tool):
            self.auto_selection=False;self.lasso_points=[]
            self.edit_history.record()
            self.wand_stroke=dict(document=self.doc,layer=self.doc.layer.identity,changed=False,started=False,last=0)
            self.wand_at(e,force=True)
        elif tool in ('Gomma','Pennello','Sposta livello') or (tool=='Naviga' and self.canvas_auto_select.get()):
            if ((tool=='Pennello' and self.doc.layer.lock_pixels) or
                    (tool=='Gomma' and (self.doc.layer.lock_pixels or self.doc.layer.lock_alpha))):
                self.status.set(localization.tr('Il livello attivo è bloccato.'));return
            movable=[index for index in self.selected_layer_indices()
                     if not self.doc.layers[index].lock_position]
            if (tool=='Sposta livello' or (tool=='Naviga' and self.canvas_auto_select.get())) and not movable:
                self.status.set(localization.tr('I livelli selezionati sono bloccati per lo spostamento.'));return
            self.line_just_fixed=False
            self.steady_path=None
            self.canvas.delete('steady_trace')
            if tool=='Pennello' and getattr(self,'line_enabled',None) and self.line_enabled.get() and (self.brush_line or e.state&1):
                if not self.brush_line:self.begin_brush_line(p,True)
                self.brush_line['down']=True
                self.preview_brush_line(e)
                return
            if tool=='Pennello' and getattr(self,'brush_segments',None) and self.segment_enabled.get():
                self.segment_drag=(self.doc,self.doc.layer.identity,self.doc.revision,[p])
                self.last_point=None
                return
            self.doc.checkpoint();self.last_point=p;self.auto_selection=False
            if tool in ('Sposta livello','Naviga'):
                self.move_preview_active=False;self.moving_layer_cache=None;self.moving_screen_cache=None;self.moving_viewport_group_cache=None;self.moving_selected_source=None;self.moving_preview_approximate=False
                self.ruler_snap_latches={'vertical':None,'horizontal':None}
                self.layer_move_start=(id(self.doc),tuple((self.doc.layers[index].identity,
                    self.doc.layers[index].x,self.doc.layers[index].y) for index in movable))
            if tool in ('Gomma','Pennello'):
                base_pixels=self.doc.layer.pixels
                self.doc.layer.pixels=base_pixels.copy()
                self.paint_stroke=(id(self.doc),self.doc.layer.identity)
                self.paint_smoothed_point=p;self.brush_cursor_angle=0.0
                if (tool=='Pennello' and getattr(self,'brush_effects',None)) or (hasattr(self,'dynamic_vars') and brush_dynamics.active({k:v.get() for k,v in self.dynamic_vars.items()})) or (hasattr(self,'brush_feather') and self.brush_feather.get()) or (self.tool.get()=='Pennello' and (getattr(self,'brush_multicolor',False) or getattr(self,'brush_gradient',None))) or brush_stroke_needs_coverage_state(
                        self.brush_edge.get(),self.brush_hardness.get(),
                        self.brush_spacing.get(),self.brush_flow.get(),self.brush_opacity.get()):
                    self.paint_stroke_state={'base':base_pixels,'coverage':{},'tile_size':32,
                                             'spacing_residual':0.0,'dab_count':0,'dab_work':0}
                else:self.paint_stroke_state=None
                self.preview_ai.set(False);self.paint_at(p);self.schedule()

    def drag(self,e):
        if getattr(self,'brush_line',None):
            self.preview_brush_line(e)
            return
        self.line_just_fixed=False
        if hasattr(self,'guide_stabilized') and self.guide_stabilized(e):return
        if getattr(self,'segment_drag',None):
            points=self.segment_drag[3]
            p=self.point(e,bounded=False)
            if math.dist(p,points[-1])>=max(1,2/self.scale):
                points.append(p)
                coords=[v for x,y in points for v in (self.ox+x*self.scale,self.oy+y*self.scale)]
                self.canvas.delete('segment_trace')
                self.canvas.create_line(*coords,width=max(1,self.brush.get()*self.scale),fill='#baa374',
                    stipple='gray50',capstyle='round',joinstyle='round',tags='segment_trace')
            return
        if getattr(self,'gradient_drag',None):
            _,_,(x,y)=self.gradient_drag
            x=self.ox+x*self.scale;y=self.oy+y*self.scale
            u=self.canvas.canvasx(e.x);v=self.canvas.canvasy(e.y)
            self.canvas.delete('fill_direction')
            if self.fill_gradient.mode.get()=='Circolare':
                radius=math.hypot(u-x,v-y)
                self.canvas.create_oval(x-radius,y-radius,x+radius,y+radius,outline='#00eaff',dash=(4,3),tags='fill_direction')
            for color,width in [('black',3),('white',1)]:
                self.canvas.create_line(x,y,u,v,arrow='last',fill=color,width=width,tags='fill_direction')
            return
        if self.guide_drag_state is not None:
            self.guide_drag_motion(e);return 'break'
        if self.clone_stroke is not None:
            point=self.point(e)
            if point is not None:self.clone_to(point)
            return
        if self.puppet is not None:
            state=self.puppet
            if self.doc is None or state['doc'] is not self.doc or self.doc.layer.identity!=state['identity'] or self.doc.revision!=state['revision']:
                self.close_puppet(redraw=False);return
            point=self.point(e,bounded=False)
            local=(point[0]-self.doc.layer.x,point[1]-self.doc.layer.y)
            self.puppet_drag_to(local,self.scale)
            return
        if self.selection_move_state is not None:
            state=self.selection_move_state
            if self.doc is not state['document'] or self.doc.layer.identity!=state['identity']:
                self.selection_move_state=None;return
            point=self.point(e,bounded=False)
            if point is None:return
            dx=round(point[0]-state['start'][0]);dy=round(point[1]-state['start'][1])
            try:
                changed=self.doc.translate_selection(dx,dy,source=state['source'],
                    source_offset=state['source_offset'],checkpoint=not state['checkpoint'])
            except ValueError as error:
                self.status.set(str(error));self.selection_move_state=None;return
            if changed:
                state['checkpoint']=True;state['moved']=True
                self.cursor_position=(e.x,e.y);self.schedule()
            return
        if self.pixel_move_state is not None:
            state=self.pixel_move_state
            if self.doc is not state['document'] or self.doc.layer.identity!=state['identity']:
                self.pixel_move_state=None;return
            point=self.point(e,bounded=False)
            if point is None:return
            dx=round(point[0]-state['start'][0]);dy=round(point[1]-state['start'][1])
            if (dx,dy)==state['last_delta']:return
            try:
                changed=self.doc.move_selected_pixels(dx,dy,state['source'],state['source_offset'],
                    state['base_pixels'],state['base_origin'],checkpoint=not state['checkpoint'])
                if changed:
                    self.doc.translate_selection(dx,dy,source=state['source'],
                        source_offset=state['source_offset'],checkpoint=False)
            except ValueError as error:
                self.status.set(str(error));return
            if changed:
                state['checkpoint']=True;state['moved']=True;state['last_delta']=(dx,dy)
                self.cursor_position=(e.x,e.y);self.schedule()
            elif not state['empty_notified']:
                state['empty_notified']=True
                self.status.set('La selezione non copre pixel visibili del livello attivo.')
            return
        if self.free_transform_state is not None:
            self.free_transform_drag(e);return
        if self.lasso_edit_suppress:return
        if self.lasso_edit_drag is not None:
            if not self.busy:self.move_lasso_vertex(e)
            return
        if self.layer_marquee is not None and self.doc is not None and not self.busy:
            start,_,add=self.layer_marquee;self.layer_marquee=(start,self.point(e,bounded=False),add);self.schedule();return
        self.cursor_position=(e.x,e.y)
        if self.doc is None or self.busy: return
        tool=self.tool.get()
        if is_wand_tool(tool) and self.wand_stroke is not None:
            self.wand_at(e);return
        if tool=='Ritaglia' and self.crop_drag is not None:
            p=self.point(e,False)
            start,original,edges=self.crop_drag;box=list(original)
            for edge in edges: box[edge]=p[edge%2]
            box=self.snap_crop(box,edges)
            self.crop_rect=(min(box[0],box[2]),min(box[1],box[3]),max(box[0],box[2]),max(box[1],box[3]))
            self.schedule();return
        if tool=='Naviga' and not self.canvas_auto_select.get(): self.canvas.scan_dragto(e.x,e.y,gain=1);self.start_view_preview();self.render();return
        if is_lasso_tool(tool) and self.lasso_points:
            self.cursor_modifier_state=e.state
            if self.lasso_press_start is not None and max(abs(e.x-self.lasso_press_start[0]),abs(e.y-self.lasso_press_start[1]))>=3:
                self.lasso_dragging=True
            if self.lasso_angle_active():
                if self.lasso_angle_drag is None:
                    self.lasso_angle_drag=dict(anchor=self.lasso_points[-1],index=None,document=(id(self.doc),self.doc.revision))
                if self.lasso_dragging:self.update_lasso_angle_drag(e)
                else:self.draw_lasso_preview()
                return
            p=self.point(e,bounded=False)
            if p is not None and p!=self.lasso_points[-1] and time.monotonic()-self.lasso_last_time>=1/60:
                    if self.append_lasso_points(p,e.state):self.draw_lasso_trace()
            return
        if self.last_point is None: return
        p=self.point(e,bounded=tool not in ('Sposta livello','Ritaglia'))
        if p is None: return
        if tool in ('Gomma','Pennello'):
            previous_smoothed=self.paint_smoothed_point or self.last_point
            smoothed=stabilize_brush_point(previous_smoothed,p,self.brush_stabilization.get())
            if hasattr(self,'brush_curve') and self.brush_curve.get():
                smoothed=brush_dynamics.smooth(previous_smoothed,smoothed,self.brush_curve.get())
            dx=smoothed[0]-previous_smoothed[0];dy=smoothed[1]-previous_smoothed[1]
            if dx*dx+dy*dy>1e-10:self.brush_cursor_angle=math.atan2(dy,dx)
            self.paint_at(smoothed,previous=self.last_point)
            self.paint_smoothed_point=smoothed;self.last_point=smoothed
        elif tool=='Sposta livello' or (tool=='Naviga' and self.canvas_auto_select.get()):
            raw_dx,raw_dy=round(p[0]-self.last_point[0]),round(p[1]-self.last_point[1])
            if raw_dx or raw_dy:
                dx,dy,target_x,target_y=self.snap_layer_move_delta(raw_dx,raw_dy)
                self.draw_ruler_snap_feedback(target_x,target_y)
                if not dx and not dy:
                    self.last_point=(self.last_point[0]+raw_dx,self.last_point[1]+raw_dy)
                    return
                moving_layers=[self.doc.layers[index] for index in self.selected_layer_indices()
                               if not self.doc.layers[index].lock_position]
                if not moving_layers:
                    self.status.set(localization.tr('I livelli selezionati sono bloccati per lo spostamento.'));return
                if self.only_selected.get():self.capture_selected_move_source(moving_layers)
                self.move_preview_active=True
                base_revision=self.doc.composition_revision
                for layer in moving_layers:
                    layer.x+=dx;layer.y+=dy
                self.doc.changed();self.doc.selection=None;self.ai_mask=self.ai_layer=None
                if not self.only_selected.get():
                    self.record_composition_damage(moving_layers,base_revision,move_delta=(dx,dy))
                self.last_point=(self.last_point[0]+raw_dx,self.last_point[1]+raw_dy)
        if tool not in ('Sposta livello','Gomma','Pennello'): self.last_point=p
        if tool in ('Gomma','Pennello'):self.draw_brush_cursor()
        self.schedule()

    def release(self,e):
        if getattr(self,'steady_path',None):
            self.flush_stabilized(self.point(e,bounded=not getattr(self,'segment_drag',None)))
        if getattr(self,'brush_line',None):
            self.preview_brush_line(e)
            self.brush_line['down']=False
            return
        if getattr(self,'line_just_fixed',False):
            brush_effects.finish(self)
            self.line_just_fixed=False
            self.last_point=self.paint_stroke=self.paint_stroke_state=self.paint_smoothed_point=None
            self.segment_drag=None
            return
        if getattr(self,'segment_drag',None):
            doc,identity,revision,points=self.segment_drag[:4]
            self.canvas.delete('segment_trace')
            if (self.doc is doc and doc.layer.identity==identity and doc.revision==revision
                    and not self.busy and self.tool.get()=='Pennello' and self.brush_segments):
                points.append(self.point(e,bounded=False))
                self.finish_segment_path(points)
            self.segment_drag=None
            return
        if getattr(self,'gradient_drag',None):
            doc,identity,start=self.gradient_drag
            self.gradient_drag=None
            self.canvas.delete('fill_direction')
            if self.doc is not doc or self.busy or doc.layer.identity!=identity or self.tool.get()!='Riempi':return
            end=self.point(e,bounded=False)
            if math.dist(start,end)*self.scale<3:end=None
            panel=self.fill_gradient
            if panel.enabled.get():
                self.action(lambda:doc.fill(self.foreground.get(),panel.opacity.get(),start,
                    self.wand_tolerance.get(),self.wand_contiguous.get(),gradient=panel.config(),end=end),
                    'Sfumatura applicata. Ctrl+Z annulla.')
            return
        self.draw_ruler_snap_feedback()
        if self.guide_drag_state is not None:
            self.guide_drag_release(e);return 'break'
        if self.pixel_move_state is not None:
            state=self.pixel_move_state;self.pixel_move_state=None
            if state['moved'] and self.doc is state['document']:
                self.sync_independent_selection();self.doc.selection_maps=self.selection_maps
                self.edit_history.record();self.refresh_layers();self.schedule()
                self.status.set('Pixel selezionati spostati; i pixel fuori tela restano nel livello. Ctrl+Z annulla.')
            return
        if self.selection_move_state is not None:
            state=self.selection_move_state;self.selection_move_state=None
            if state['moved'] and self.doc is state['document']:
                self.sync_independent_selection()
                self.doc.selection_maps=self.selection_maps
                self.edit_history.record();self.schedule()
                self.status.set('Selezione spostata; contenuto immagine invariato. Ctrl+Z annulla.')
            return
        if self.clone_stroke is not None:self.clone_stroke=None;self.draw_brush_cursor();return
        if self.puppet is not None:
            point=self.point(e,bounded=False) if self.doc is not None else None
            local=None if point is None else (point[0]-self.doc.layer.x,point[1]-self.doc.layer.y)
            self.puppet_pointer_release(local,self.scale);return
        if self.wand_stroke is not None:
            if is_wand_tool(self.tool.get()) and not self.busy:self.wand_at(e,force=True)
            self.wand_stroke=None;self.schedule();self.edit_history.record();return
        if self.free_transform_state is not None:
            self.free_transform_drag(e);self.free_transform_state['drag']=None;return
        if self.lasso_edit_suppress:
            self.lasso_edit_suppress=False;self.last_point=None;self.lasso_press_start=None;return
        if self.lasso_edit_drag is not None:
            self.move_lasso_vertex(e);self.lasso_edit_drag=None;self.last_point=None;self.lasso_press_start=None;self.draw_lasso_trace();return
        if self.layer_marquee is not None:
            start,end,add=self.layer_marquee;self.layer_marquee=None
            self.select_layers_box(start,end,add);self.render();return
        if self.lasso_angle_drag is not None:
            if self.lasso_angle_active() and self.lasso_dragging:self.update_lasso_angle_drag(e)
            self.lasso_angle_drag=None;self.last_point=None;self.lasso_press_start=None;self.lasso_click_only=False;self.lasso_dragging=False
            self.draw_lasso_trace();return
        if self.doc is not None and not self.busy and is_lasso_tool(self.tool.get()) and self.last_point is not None and self.lasso_points and not self.lasso_click_only and not self.lasso_is_magnetic(e.state):
            p=self.point(e,bounded=False)
            if p is not None and self.lasso_points and p!=self.lasso_points[-1]:
                if self.append_lasso_points(p,e.state):self.draw_lasso_trace()
        self.crop_drag=None
        was_painting=self.paint_stroke is not None
        if was_painting and self.doc is not None and self.tool.get() in ('Gomma','Pennello') and self.last_point is not None:
            endpoint=self.point(e)
            if endpoint is not None and math.hypot(endpoint[0]-self.last_point[0],endpoint[1]-self.last_point[1])>0.05:
                self.paint_at(endpoint,previous=self.last_point)
        if was_painting:brush_effects.finish(self)
        was_moving=getattr(self,'move_preview_active',False)
        was_approximate=was_moving and getattr(self,'moving_preview_approximate',False)
        move_start=self.layer_move_start;self.layer_move_start=None
        if was_moving and move_start is not None and self.doc is not None and move_start[0]==id(self.doc):
            self.snap_layer_positions_to_rulers()
        self.last_point=None;self.lasso_press_start=None;self.paint_stroke=None;self.paint_stroke_state=None;self.paint_smoothed_point=None;self.lasso_click_only=False
        if was_approximate:
            if self.doc is not None and not self.only_selected.get():
                self.clear_composition_damage()
                document_id=id(self.doc);revision=self.doc.composition_revision
                def finish_composite():
                    try:pixels=self.composite_moving_layer(approximate=False);error=None
                    except Exception as failure:pixels=None;error=str(failure)
                    return ('move_composite',document_id,revision,pixels,error)
                if self.run_job(finish_composite,'Finalizzazione della composizione dei livelli…'):
                    return
            else:self.cached_revision=None
        self.move_preview_active=False;self.moving_screen_cache=None;self.moving_viewport_group_cache=None;self.moving_selected_source=None
        if was_approximate and self.doc is not None and not self.only_selected.get():
            self.cached_document=self.composite_moving_layer(approximate=False)
            self.cached_revision=(id(self.doc),self.doc.composition_revision)
            self.clear_composition_damage()
        self.moving_layer_cache=None;self.moving_preview_approximate=False
        if was_painting or was_moving:self.schedule()

    def wand_reference_limit(self):
        if not (self.wand_advanced.get() and self.wand_weighted.get() and self.wand_keep_colors.get()):return 0
        value=self.wand_limit.get()
        return int(value) if value.isdigit() else 2**31-1

    def clear_wand_colors(self):
        if self.doc is not None and self.doc.selection is not None:
            self.doc.selection._wand_colors=()
        self.refresh_wand_colors()

    def refresh_wand_colors(self):
        colors=getattr(getattr(self.doc,'selection',None),'_wand_colors',())[:self.wand_reference_limit()]
        if colors==getattr(self,'_shown_wand_colors',None):return
        self._shown_wand_colors=colors
        canvas=self.wand_swatches;canvas.delete('all')
        for i,color in enumerate(colors[:10]):
            canvas.create_rectangle(i*19+1,2,i*19+17,19,fill='#%02x%02x%02x'%color,outline='#999999')
        if len(colors)>10:canvas.create_text(194,11,text=f'+{len(colors)-10}',anchor='w',fill='white')

    def wand_at(self,event,force=False):
        stroke=self.wand_stroke
        if stroke is None or self.doc is not stroke['document'] or self.doc.layer.identity!=stroke['layer']:return
        now=time.monotonic()
        if not force and now-stroke['last']<.03:return
        point=self.point(event)
        if point is None:return
        mode=self.wand_modifier(event.state)
        try:
            tolerance=self.wand_tolerance.get();contiguous=self.wand_contiguous.get()
            feather=max(0.0,float(self.selection_feather.get())) if self.selection_feather_wand.get() else 0.0
            advanced=self.wand_advanced.get()
            intensity=self.selection_feather_intensity.get() if feather else 100
            sharpness=self.selection_feather_sharpness.get() if self.selection_feather_wand.get() else 0
            falloff=max(0,min(100,self.wand_falloff.get())) if advanced and self.wand_weighted.get() else None
            metric=tuple(k for k,v in self.wand_channels.items() if v.get()) if falloff is not None else 'rgb'
            if not metric:
                self.status.set('Seleziona almeno un canale, la tonalità o la luminosità.');return
            criteria=tuple(k for k,v in self.wand_filter_channels.items() if v.get()) if advanced else ('r','g','b')
            if not criteria:
                self.status.set('Scegli almeno un criterio per la tolleranza colore.');return
            settings=(point,mode,tolerance,contiguous,feather,falloff,metric,criteria,intensity,sharpness)
            signature=(*settings,self.doc.revision,id(self.doc.selection))
            if signature==stroke.get('last_signature'): return
            operation='add' if mode=='replace' and stroke['started'] else mode
            changed=self.doc.magic_selection(point,tolerance,contiguous,operation,
                checkpoint=not stroke['changed'],feather=feather,falloff=falloff,metric=metric,criteria=criteria,feather_intensity=intensity,
                reference_limit=self.wand_reference_limit(),sample_reference=not stroke['started'],feather_sharpness=sharpness)
            self.refresh_wand_colors()
            stroke['last']=now;stroke['started']=True
            stroke['last_signature']=(*settings,self.doc.revision,id(self.doc.selection))
            if changed:
                stroke['changed']=True;self.schedule()
                self.status.set('Bacchetta: trascina per altre aree. Alt/+ aggiunge, Ctrl sottrae; Ctrl+Z annulla il trascinamento.')
        except (ValueError,tk.TclError) as error:self.status.set(str(error))

    def close_lasso(self):
        self.lasso_angle_drag=None
        if self.doc is None or self.busy or not self.lasso_points: return
        if len(self.lasso_points)<3: self.status.set('Servono almeno tre punti per il laccio.');return
        try:
            strength=max(1,min(100,int(self.lasso_strength.get())))
            feather=max(0.0,float(self.selection_feather.get())) if self.selection_feather_lasso.get() else 0.0
            feather_intensity=self.selection_feather_intensity.get() if feather else 100
            sharpness=self.selection_feather_sharpness.get() if self.selection_feather_lasso.get() else 0
        except (ValueError,tk.TclError):
            self.status.set('Controlla l’intensità e la sfumatura del laccio.');return
        if self.lasso_mode=='subtract' and self.doc.selection is None:
            self.status.set('Per sottrarre crea prima una selezione.');self.lasso_points=[];self.render();return
        antialias=self.selection_antialias.get()
        merge_selection=self.lasso_mode in ('add','subtract') and self.doc.selection is not None
        candidate_bounds=polygon_bounds(self.doc.size,self.lasso_points) if merge_selection else None
        crop_polygon=(candidate_bounds is not None and
                      (candidate_bounds[2]-candidate_bounds[0])*(candidate_bounds[3]-candidate_bounds[1])*6 <
                      self.doc.size[0]*self.doc.size[1])
        polygon,bounds=polygon_selection(self.doc.size,self.lasso_points,antialias,return_bounds=True,
                                         cropped=crop_polygon,precomputed_bounds=candidate_bounds)
        if strength<100 and bounds is not None and bounds[2]>bounds[0] and bounds[3]>bounds[1]:
            curve=[round(value*strength/100) for value in range(256)]
            if crop_polygon:polygon=polygon.point(curve)
            else:
                patch=polygon.crop(bounds).point(curve)
                polygon.paste(patch,bounds[:2])
        if feather>0 or sharpness:
            polygon,bounds=_feather_mask_patch(polygon,bounds,self.doc.size,feather,feather_intensity,sharpness)
            if bounds is None:crop_polygon=False
            if not crop_polygon:
                full_polygon=Image.new('L',self.doc.size,0)
                if bounds is not None:full_polygon.paste(polygon,bounds[:2])
                polygon=full_polygon
        points=list(self.lasso_points);mode=self.lasso_mode
        point_history=[entry for entry in self.lasso_history if entry[:2]==(id(self.doc),self.doc.revision)]
        self.doc.checkpoint_selection()
        if self.lasso_mode=='replace' or (self.lasso_mode=='add' and self.doc.selection is None):self.doc.selection=polygon
        elif crop_polygon:
            self.doc.selection=combine_selection_region(self.doc.selection,polygon,bounds,self.lasso_mode)
        else:self.doc.selection=combine_selection(self.doc.selection,polygon,self.lasso_mode,bounds=bounds)
        self.doc.changed(composition=False)
        self.closed_lasso=(id(self.doc),self.doc.revision,points,mode)
        self.closed_lasso_stack.append((id(self.doc),id(self.doc.history[-1]),points,mode,point_history,self.lasso_start_state))
        self.closed_lasso_stack=self.closed_lasso_stack[-12:]
        self.lasso_points=[];self.auto_selection=False;self.render()
        self.status.set('Area selezionata. Canc elimina i pixel; Ctrl+X taglia; Ctrl+C copia; Ctrl+V incolla in un nuovo livello.')

    def double_click(self,e):
        if is_lasso_tool(self.tool.get()) and self.lasso_edit_modifier(e.state) is not None:return
        if self.doc is not None and is_lasso_tool(self.tool.get()) and self.lasso_points:
            p=self.point(e,bounded=False)
            if p and p!=self.lasso_points[-1]:self.append_lasso_points(p,e.state)
            self.close_lasso()
    def right_click(self,e):
        if self.doc is None or self.busy: return 'break'
        hit=self.guide_near_canvas_point(e)
        if hit is not None:
            _,axis,index=hit;self.doc.guides[axis].pop(index);self.doc.revision+=1
            if hasattr(self,'document_tabs'):self.document_tabs.schedule()
            self.schedule_ruler_redraw();self.status.set('Guida rimossa.');return 'break'
        if is_lasso_tool(self.tool.get()) and self.lasso_points:
            self.cancel_lasso();self.status.set('Laccio annullato. Ctrl+Z ripristina il tracciato aperto.')
        else:
            self.canvas.focus_set()
            if hasattr(self,'lasso_menu'): self.lasso_menu.destroy()
            menu=self.lasso_menu=tk.Menu(self.root,tearoff=False)
            selected=self.doc.selection is not None and self.doc.selection.getbbox() is not None
            menu.add_command(label='Copia selezione · Ctrl+C' if selected else 'Copia livello · Ctrl+C',command=self.copy)
            menu.add_command(label='Incolla in nuovo livello · Ctrl+V',command=self.paste_new,state='normal' if self.transfer_clipboard is not None else 'disabled')
            menu.add_command(label='Duplica livello · Ctrl+J',command=self.duplicate_layer)
            transform_menu=tk.Menu(menu,tearoff=False)
            for label,operation in LAYER_TRANSFORM_COMMANDS:
                transform_menu.add_command(label=label,command=lambda value=operation:self.transform_layers(value))
            menu.add_cascade(label='Trasforma livelli',menu=transform_menu)
            menu.add_separator()
            menu.add_command(label='Riempi in base al contenuto…',command=self.content_fill,state='normal' if selected else 'disabled')
            menu.add_command(label='Riempi con il colore scelto',command=self.fill_selection)
            menu.add_separator()
            menu.add_command(label='Luminosità / contrasto / vividezza…',command=self.adjustments_dialog)
            menu.add_command(label='Bilanciamento colore…',command=self.color_balance_dialog)
            menu.add_separator()
            menu.add_command(label='Inverti selezione',command=self.invert_selection)
            menu.add_command(label='Deseleziona',command=self.deselect)
            menu.add_command(label='Cancella pixel selezionati',command=self.delete_selected,state='normal' if selected else 'disabled')
            try: menu.tk_popup(e.x_root,e.y_root)
            finally: menu.grab_release()
        return 'break'

    def cancel_lasso(self):
        self.lasso_angle_drag=None
        self.lasso_edit_drag=None
        if self.doc is None or self.busy: return
        if self.lasso_points: self.lasso_checkpoint()
        self.lasso_points=[];self.last_point=None;self.render()
    def start_view_preview(self):
        if self.zoom_preview_timer is None:
            self.zoom_preview_last_render=None
            geometry=self.last_display_geometry
            source_pixels=self.zoom_preview_display_pixels if self.zoom_preview_display_pixels is not None else getattr(self,'cursor_pixels',None)
            self.zoom_preview_source=(source_pixels,geometry) if geometry is not None and source_pixels is not None else None
        if self.zoom_preview_timer is not None: self.root.after_cancel(self.zoom_preview_timer)
        def finish():
            self.zoom_preview_timer=None;self.zoom_preview_last_render=None;self.zoom_preview_source=None;self.schedule()
        # Treat adjacent wheel/drag events as one gesture so dense selection
        # overlays are rebuilt once after the movement settles.
        self.zoom_preview_timer=self.root.after(300,finish)

    def pan_view(self,dx,dy):
        region=[float(v) for v in self.canvas.cget('scrollregion').split()]
        if len(region)!=4: return
        self.start_view_preview()
        left,top,right,bottom=region
        vx,vy=self.canvas.canvasx(0),self.canvas.canvasy(0)
        self.recenter=False
        if right>left: self.canvas.xview_moveto((vx+dx-left)/(right-left))
        if bottom>top: self.canvas.yview_moveto((vy+dy-top)/(bottom-top))
        self.schedule()

    def middle_press(self,e):
        if self.doc is None: return 'break'
        self.canvas.focus_set();self.middle_last=(e.x,e.y)
        self.canvas.configure(cursor='fleur');return 'break'
    def middle_drag(self,e):
        if self.middle_last is not None:
            x,y=self.middle_last;self.middle_last=(e.x,e.y)
            self.pan_view(x-e.x,y-e.y)
        return 'break'
    def middle_release(self,e):
        self.middle_last=None;self.canvas.configure(cursor='');self.draw_brush_cursor();return 'break'
    def wheel(self,e):
        if self.doc is None or not e.delta: return
        state=getattr(e,'state',0)
        if state&4:
            self.pan_view(-e.delta/120*50,0);return 'break'
        if state&1:
            self.pan_view(0,-e.delta/120*50);return 'break'
        self.start_view_preview()
        cw,ch=self.canvas.winfo_width(),self.canvas.winfo_height()
        base=min(cw/self.doc.size[0],ch/self.doc.size[1])
        old_scale=base*self.zoom
        old_size=(self.doc.size[0]*old_scale,self.doc.size[1]*old_scale)
        old_ox,old_oy=max(0,(cw-old_size[0])/2),max(0,(ch-old_size[1])/2)
        # Derive the anchor from current zoom, even if a queued render is pending.
        px=(self.canvas.canvasx(e.x)-old_ox)/old_scale
        py=(self.canvas.canvasy(e.y)-old_oy)/old_scale
        self.zoom=min(64/max(base,.00001),max(.05,self.zoom*(1.15 if e.delta>0 else 1/1.15)))
        scale=base*self.zoom;size=(self.doc.size[0]*scale,self.doc.size[1]*scale)
        ox,oy=max(0,(cw-size[0])/2),max(0,(ch-size[1])/2)
        vx=ox+px*scale-e.x;vy=oy+py*scale-e.y
        right=max(cw,size[0])+cw;bottom=max(ch,size[1])+ch
        self.recenter=False;self.canvas.configure(scrollregion=(-cw,-ch,right,bottom))
        self.canvas.xview_moveto((vx+cw)/(right+cw));self.canvas.yview_moveto((vy+ch)/(bottom+ch))
        self.schedule()

def set_windows_app_user_model_id():
    """Keep this Tk window grouped under AutomAzioneHC, not its Python host."""
    if os.name!='nt':return
    try:
        import ctypes
        setter=ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID
        setter.argtypes=(ctypes.c_wchar_p,)
        setter.restype=ctypes.c_long
        setter(WINDOWS_APP_USER_MODEL_ID)
    except (AttributeError,OSError,TypeError):
        pass

def set_windows_taskbar_identity(root):
    """Give Windows the app icon for this window instead of pythonw.exe's icon."""
    if os.name!='nt':return
    try:
        import ctypes,uuid
        from ctypes import wintypes
        class GUID(ctypes.Structure):
            _fields_=[('Data1',ctypes.c_uint32),('Data2',ctypes.c_uint16),('Data3',ctypes.c_uint16),('Data4',ctypes.c_ubyte*8)]
        class PROPERTYKEY(ctypes.Structure):
            _fields_=[('fmtid',GUID),('pid',wintypes.DWORD)]
        class PROPVARIANT(ctypes.Structure):
            _fields_=[('vt',wintypes.USHORT),('reserved1',wintypes.USHORT),('reserved2',wintypes.USHORT),('reserved3',wintypes.USHORT),('value',ctypes.c_void_p)]
        iid=GUID.from_buffer_copy(uuid.UUID('886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99').bytes_le)
        fmtid=GUID.from_buffer_copy(uuid.UUID('9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3').bytes_le)
        user32=ctypes.WinDLL('user32',use_last_error=True)
        hwnd=wintypes.HWND(root.winfo_id())
        get_ancestor=user32.GetAncestor
        get_ancestor.argtypes=(wintypes.HWND,wintypes.UINT)
        get_ancestor.restype=wintypes.HWND
        hwnd=get_ancestor(hwnd,2) or hwnd  # GA_ROOT: Tk may expose a child HWND.
        store=ctypes.c_void_p()
        shell32=ctypes.WinDLL('shell32',use_last_error=True)
        get_store=shell32.SHGetPropertyStoreForWindow
        get_store.argtypes=(wintypes.HWND,ctypes.POINTER(GUID),ctypes.POINTER(ctypes.c_void_p))
        get_store.restype=ctypes.c_long
        if get_store(hwnd,ctypes.byref(iid),ctypes.byref(store))<0:return
        vtable=ctypes.cast(store,ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        set_value=ctypes.WINFUNCTYPE(ctypes.c_long,ctypes.c_void_p,ctypes.POINTER(PROPERTYKEY),ctypes.POINTER(PROPVARIANT))(vtable[6])
        commit=ctypes.WINFUNCTYPE(ctypes.c_long,ctypes.c_void_p)(vtable[7])
        release=ctypes.WINFUNCTYPE(wintypes.ULONG,ctypes.c_void_p)(vtable[2])
        icon=str(ROOT/'assets'/'automazionehc.ico')+',0'
        relaunch=f'"{ROOT / "AutomAzioneHC.cmd"}"'
        values=((2,relaunch),(4,'AutomAzioneHC'),(3,icon),(5,WINDOWS_APP_USER_MODEL_ID))
        for pid,value in values:
            buffer=ctypes.create_unicode_buffer(value)
            variant=PROPVARIANT(31,0,0,0,ctypes.cast(buffer,ctypes.c_void_p))
            key=PROPERTYKEY(fmtid,pid)
            if set_value(store,ctypes.byref(key),ctypes.byref(variant))<0:return
        commit(store)
        # Tk's caption can show the small icon while the taskbar falls back to
        # the host executable's large icon. Set both icons on the actual root HWND.
        load_image=user32.LoadImageW
        load_image.argtypes=(wintypes.HINSTANCE,wintypes.LPCWSTR,wintypes.UINT,ctypes.c_int,ctypes.c_int,wintypes.UINT)
        load_image.restype=ctypes.c_void_p
        send_message=user32.SendMessageW
        send_message.argtypes=(wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM)
        send_message.restype=wintypes.LPARAM
        icon_path=str(ROOT/'assets'/'automazionehc.ico')
        small=load_image(None,icon_path,1,16,16,0x10)  # IMAGE_ICON | LR_LOADFROMFILE
        big=load_image(None,icon_path,1,32,32,0x10)
        if small and big:
            send_message(hwnd,0x80,0,ctypes.c_ssize_t(small))  # WM_SETICON / ICON_SMALL
            send_message(hwnd,0x80,1,ctypes.c_ssize_t(big))    # WM_SETICON / ICON_BIG
            root._windows_taskbar_icons=(small,big)
        root._windows_taskbar_hwnd=hwnd
        root._windows_taskbar_property_store=store
        root._windows_taskbar_property_release=release
    except (AttributeError,OSError,TypeError,ValueError,tk.TclError):
        return

    def release_window_properties(event):
        if event.widget is root:
            try:
                empty=PROPVARIANT(0,0,0,0,None)
                for pid in (2,3,4,5):
                    key=PROPERTYKEY(fmtid,pid)
                    set_value(store,ctypes.byref(key),ctypes.byref(empty))
                root._windows_taskbar_property_release(store)
                del root._windows_taskbar_property_store
                icons=getattr(root,'_windows_taskbar_icons',())
                if icons:
                    destroy_icon=ctypes.WinDLL('user32',use_last_error=True).DestroyIcon
                    destroy_icon.argtypes=(ctypes.c_void_p,)
                    for icon in icons:destroy_icon(icon)
                    del root._windows_taskbar_icons
            except (AttributeError,OSError,TypeError):
                pass
    root.bind('<Destroy>',release_window_properties,add='+')

def main(argv=None):
    import sys
    args=list(sys.argv[1:] if argv is None else argv)
    new_document='--nuovo-documento' in args
    paths=[arg for arg in args if arg not in ('--esempio','--nuovo-documento')]
    from single_instance import InstanceBroker,InstanceForwardError
    broker=InstanceBroker()
    try:
        # A direct executable launch has no paths and opens a separate window;
        # shell file-open requests carry paths and are sent to the active broker.
        start_app=broker.start_or_forward(paths,new_document,allow_new_instance=not paths)
    except (InstanceForwardError,OSError) as error:
        broker.close()
        if os.name=='nt':
            try:
                import ctypes
                ctypes.windll.user32.MessageBoxW(None,str(error),'AutomAzioneHC',0x10)
            except (AttributeError,OSError):
                print(error,file=sys.stderr)
        else:
            print(error,file=sys.stderr)
        return
    if not start_app:
        return
    localization.install_tk(localization.read_language(user_config_path('language.json')))
    set_windows_app_user_model_id()
    try:
        from drag_drop import create_root,install_drop_targets
        root=create_root();root.withdraw()
        try:
            splash=StartupSplash(root);splash.present()
        except (OSError,tk.TclError):
            splash=None
        if splash is not None:splash.set_status('Preparazione dell’interfaccia…')
        try:
            ui=Studio(root)
        except Exception as error:
            if splash is not None:splash.close()
            root.deiconify()
            messagebox.showerror('Avvio non riuscito',str(error),parent=root)
            root.destroy()
            return
        if splash is not None:splash.set_status('Configurazione dell’applicazione…')
        root.after_idle(lambda:set_windows_taskbar_identity(root))
        def warm_lasso_when_idle():
            if ui.busy:
                root.after(1000,warm_lasso_when_idle)
                return
            start_polygon_rasterizer_warmup()
        root.after(2500,warm_lasso_when_idle)
        def preload_selection_runtime():
            def load_opencv():
                try:__import__('cv2')
                except ImportError:return
            threading.Thread(target=load_opencv,name='opencv-warmup',daemon=True).start()
        root.after_idle(preload_selection_runtime)
        open_drop_targets=install_drop_targets((ui.document_tabs.bar,),ui.handle_drop)
        workspace_drop_targets=install_drop_targets((root,),ui.handle_canvas_drop)
        canvas_drop_targets=install_drop_targets((ui.canvas,),ui.handle_canvas_drop)
        if not getattr(root,'_scontorno_dnd_available',False):
            ui.status.set('Trascinamento file non disponibile: installa i requisiti del programma.')
        elif open_drop_targets<1 or workspace_drop_targets<1 or canvas_drop_targets<1:
            ui.status.set('Trascinamento parzialmente disponibile: riavvia il programma per registrare tutte le aree.')
        startup_ready=False

        def reveal_when_ready():
            if ui.busy or ui.document_tabs.loading or ui.document_tabs.queue:
                if splash is not None:splash.set_status('Apertura del documento…')
                root.after(100,reveal_when_ready)
                return

            def show_main_window():
                nonlocal startup_ready
                startup_ready=True
                try:
                    root.deiconify();root.lift();root.focus_force()
                except tk.TclError:pass

            if splash is not None:splash.finish(show_main_window)
            else:show_main_window()

        if paths:
            # Windows preserves spaces and Unicode in each argv item.
            def open_startup_files():
                try:
                    if splash is not None:splash.set_status('Apertura del documento…')
                    ui.open(paths)
                    if new_document and ui.doc is not None:
                        ui.path=None;ui.document_tabs.flush()
                        item=ui.document_tabs.records[ui.document_tabs.active]
                        item.update(source=None,saved=None,name=ui.doc.layer.name if len(ui.doc.layers)==1 else 'Livelli selezionati')
                        ui.document_tabs.refresh()
                except Exception as error:
                    ui.status.set(f'Impossibile aprire il file richiesto: {error}')
                finally:
                    root.after(100,reveal_when_ready)
            root.after(150,open_startup_files)
        elif '--esempio' in args and (ROOT/'esempio'/'originale.jpg').exists():
            ui.path=ROOT/'esempio'/'originale.jpg';ui.doc=Document.from_owned_image(load_image(ui.path))
            ui.ai_mask=Image.open(ROOT/'esempio'/'maschera.png').convert('L');ui.ai_layer=ui.doc.layer.identity
            ui.auto_selection=True;ui.view.set('Selezione');ui.refresh_layers();root.after(150,ui.fit)
            root.after(180,reveal_when_ready)
        else:
            root.after_idle(reveal_when_ready)

        pending_requests=[]
        def poll_open_requests():
            try:
                while True:
                    request=broker.get_request()
                    if request is None:break
                    pending_requests.append(request)
                if pending_requests and startup_ready and not ui.busy:
                    request=pending_requests.pop(0)
                    try:
                        root.deiconify();root.lift();root.focus_force()
                    except tk.TclError:
                        pass
                    if request['paths']:
                        ui.open(request['paths'])
                        if request['new_document']:
                            expected_path=path_key(request['paths'][-1])
                            def mark_new_document_when_ready(expected_path=expected_path):
                                if ui.busy or ui.document_tabs.queue or ui.document_tabs.loading:
                                    root.after(80,mark_new_document_when_ready)
                                    return
                                item=ui.document_tabs.records.get(ui.document_tabs.active)
                                if item and item.get('source')==expected_path and ui.doc is not None:
                                    ui.path=None;ui.document_tabs.flush()
                                    item=ui.document_tabs.records.get(ui.document_tabs.active)
                                    if item:
                                        item.update(source=None,saved=None,
                                                    name=ui.doc.layer.name if len(ui.doc.layers)==1 else 'Livelli selezionati')
                                        ui.document_tabs.refresh()
                            root.after(80,mark_new_document_when_ready)
            except Exception as error:
                try:ui.status.set(f'Impossibile aprire il file richiesto: {error}')
                except tk.TclError:pass
            finally:
                root.after(80,poll_open_requests)
        root.after(80,poll_open_requests)
        root.mainloop()
    finally:
        broker.close()


if __name__=='__main__':
    main()



