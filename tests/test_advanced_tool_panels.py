import unittest
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app import PANEL_DEFAULT_GROUPS,PANEL_DEFAULT_ORDER,Studio
from panel_layout import PANEL_LAYOUT_VERSION


class Flag:
    def __init__(self, value):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class FakePanel:
    def __init__(self):
        self.visible = False
        self.pack_calls = 0

    def pack_forget(self):
        self.visible = False

    def pack(self, **_kwargs):
        self.visible = True
        self.pack_calls += 1

    def grid(self, **_kwargs):self.visible=True
    def grid_remove(self):self.visible=False


class FakeWindowManager:
    def __init__(self, geometry):
        self.geometry = geometry
        self.calls = []

    def call(self, *args):
        self.calls.append(args)
        if args[:2] == ('wm', 'geometry'):
            return self.geometry
        return ''


class FakeNotebook:
    def __init__(self):
        self.items=[]
        self.selected=None

    def insert(self,index,item,**_kwargs):
        item=str(item)
        if item in self.items:self.items.remove(item)
        if index=='end':self.items.append(item)
        else:self.items.insert(index,item)

    def add(self,item,**kwargs):self.insert('end',item,**kwargs)
    def forget(self,item):self.items.remove(str(item))

    def tabs(self):
        return tuple(self.items)

    def select(self,_item=None):
        if _item is not None:self.selected=str(_item)
        return self.selected


class CursorCanvas:
    def __init__(self):self.calls=[]
    def delete(self,*args):self.calls.append(('delete',args,{}))
    def canvasx(self,value):return value
    def canvasy(self,value):return value
    def configure(self,**kwargs):self.calls.append(('configure',(),kwargs))
    def create_oval(self,*args,**kwargs):self.calls.append(('oval',args,kwargs))
    def create_polygon(self,*args,**kwargs):self.calls.append(('polygon',args,kwargs))
    def create_line(self,*args,**kwargs):self.calls.append(('line',args,kwargs))
    def tag_raise(self,*args):self.calls.append(('raise',args,{}))


class GeometryWidget:
    def __init__(self,x,y,width,height):
        self.position=(x,y);self.size=(width,height)
    def update_idletasks(self):pass
    def winfo_rootx(self):return self.position[0]
    def winfo_rooty(self):return self.position[1]
    def winfo_width(self):return self.size[0]
    def winfo_height(self):return self.size[1]


class FakePanedWindow:
    def __init__(self,positions):self.positions=positions
    def panes(self):return tuple(f'.pane{index}' for index in range(len(self.positions)+1))
    def sashpos(self,index):return self.positions[index]


def new_studio():
    studio=Studio.__new__(Studio)
    studio.panel_popovers=set();studio.panel_collapsed=set();studio.panel_geometry={}
    studio.panel_drag_state=None;studio.panel_scrollbars={}
    studio.panel_resize_edges={};studio.panel_resize_grips={}
    return studio


class AdvancedToolPanelTests(unittest.TestCase):
    def test_selection_settings_stay_with_the_regular_tool_tabs(self):
        self.assertEqual(PANEL_DEFAULT_GROUPS['Strumento'],'context')
        self.assertEqual(PANEL_DEFAULT_GROUPS['Selezione'],'tools')
        self.assertIn('Selezione',PANEL_DEFAULT_ORDER['tools'])
        self.assertEqual(PANEL_DEFAULT_ORDER['context'],['Strumento','Storia'])

    def test_tool_palette_default_anchor_is_beside_its_own_icon_rail(self):
        studio=new_studio()
        studio.context_options_button=GeometryWidget(600,80,34,34)
        studio.root=SimpleNamespace(winfo_screenwidth=lambda:1600,
                                    winfo_screenheight=lambda:900)

        geometry=Studio.context_palette_default_geometry(studio)

        self.assertEqual(geometry,'360x460+232+80')

    def make_studio(self, tool):
        studio = new_studio()
        studio.tool = Flag(tool)
        studio.puppet = None
        studio.doc = None
        studio.free_transform_state = None
        studio.lasso_key_space = False
        studio.lasso_angle_drag = None
        studio.tool_caption = Flag('')
        studio.canvas = Mock()
        studio.render = Mock()
        studio.refresh_tool_button_states = Mock()
        studio.refresh_context_options_button = Mock()
        studio.select_panel = Mock()
        studio.open_context_options = Mock()
        studio.brush_options_tabs = SimpleNamespace(select=Mock())
        studio.cancel_free_transform = Mock()
        studio.tool_buttons = {}
        studio.advanced_tool_sections = {
            name: FakePanel() for name in ('Timbro clone', 'Marionetta', 'Liquify')
        }
        studio.tool_option_sections = [
            (FakePanel(), ('Pennello', 'Gomma', 'Contagocce')),
            (FakePanel(), ('Timbro clone', 'Marionetta', 'Liquify')),
        ]
        return studio

    def test_selecting_clone_shows_only_clone_settings_once(self):
        studio = self.make_studio('Timbro clone')

        Studio.select_tool(studio)

        self.assertTrue(studio.advanced_tool_sections['Timbro clone'].visible)
        self.assertEqual(studio.advanced_tool_sections['Timbro clone'].pack_calls, 1)
        self.assertFalse(studio.advanced_tool_sections['Marionetta'].visible)
        self.assertFalse(studio.advanced_tool_sections['Liquify'].visible)
        studio.open_context_options.assert_called_once_with()
        studio.select_panel.assert_not_called()

    def test_selecting_brush_uses_its_panel_and_leaves_advanced_panels_hidden(self):
        studio = self.make_studio('Pennello')

        Studio.select_tool(studio)

        brush_panel = studio.tool_option_sections[0][0]
        self.assertTrue(brush_panel.visible)
        self.assertEqual(brush_panel.pack_calls, 1)
        self.assertTrue(all(not panel.visible for panel in studio.advanced_tool_sections.values()))
        studio.open_context_options.assert_called_once_with()
        studio.brush_options_tabs.select.assert_called_once_with(0)
        studio.select_panel.assert_not_called()

    def test_hiding_and_reopening_floating_tool_panel_keeps_its_custom_position(self):
        geometry='420x520+487+107'
        wm=FakeWindowManager(geometry)
        studio=new_studio()
        studio.panel_floating={'Strumento':True}
        studio.panel_tabs={'Strumento':SimpleNamespace(_w='.tool')}
        studio.panel_home={'Strumento':Mock()}
        studio.panel_visibility={'Strumento':Flag(True)}
        studio.panel_geometry={'Strumento':geometry}
        studio.panel_groups={'Strumento':'tools'}
        studio.root=SimpleNamespace(tk=wm,winfo_screenwidth=lambda:1920,winfo_screenheight=lambda:1080)
        studio.schedule_panel_layout_save=Mock()

        Studio.hide_panel(studio,'Strumento',save=False)
        self.assertIn('Strumento',studio.panel_floating)
        self.assertEqual(studio.panel_geometry['Strumento'],geometry)
        self.assertFalse(studio.panel_visibility['Strumento'].get())
        self.assertIn(('wm','withdraw','.tool'),wm.calls)
        self.assertNotIn(('wm','forget','.tool'),wm.calls)

        Studio.select_panel(studio,'Strumento')
        self.assertEqual(studio.panel_geometry['Strumento'],geometry)
        self.assertTrue(studio.panel_visibility['Strumento'].get())
        self.assertIn(('wm','deiconify','.tool'),wm.calls)
        self.assertIn(('raise','.tool'),wm.calls)

    def test_workspace_restore_restores_hidden_floating_tool_before_hiding_it(self):
        studio=new_studio()
        studio.panel_tabs={'Strumento':'tool-tab'}
        studio.panel_groups={'Strumento':'tools'}
        studio.panel_order={'items':[],'tools':['Strumento']}
        studio.panel_floating={}
        studio.panel_visibility={'Strumento':Flag(True)}
        studio.panel_geometry={}
        studio.panel_context_notebook=FakeNotebook()
        studio.panel_context_dock=FakePanel();studio.panel_context_visible=Flag(False)
        studio.item_panels=FakeNotebook();studio.panels=FakeNotebook()
        studio.root=SimpleNamespace(winfo_screenwidth=lambda:1920,winfo_screenheight=lambda:1080)
        studio.restoring_panel_layout=False
        events=[]

        def detach(name,geometry,save):
            events.append(('detach',name,geometry,save))
            studio.panel_floating[name]=True

        def hide(name,save):
            events.append(('hide',name,save))
            studio.panel_visibility[name].set(False)

        studio.detach_panel=detach
        studio.hide_panel=hide
        studio.save_panel_layout=Mock()
        Studio.apply_panel_layout(studio,{
            'version':PANEL_LAYOUT_VERSION,
            'order':{'items':[],'tools':['Strumento']},
            'groups':{'Strumento':'tools'},'hidden':['Strumento'],
            'floating':{'Strumento':'420x520+487+107'}},save=False)

        self.assertEqual([event[0] for event in events],['detach','hide'])
        self.assertIn('Strumento',studio.panel_floating)
        self.assertFalse(studio.panel_visibility['Strumento'].get())
        self.assertEqual(studio.panel_geometry['Strumento'],'420x520+487+107')

    def test_context_button_hides_visible_floating_tool_options(self):
        studio=new_studio()
        studio.tool=Flag('Pennello')
        studio.panel_visibility={'Strumento':Flag(True)}
        studio.panel_floating={'Strumento':True}
        studio.panel_groups={'Strumento':'tools'}
        studio.hide_panel=Mock()
        studio.open_context_options=Mock()

        Studio.toggle_context_options(studio)

        studio.hide_panel.assert_called_once_with('Strumento')
        studio.open_context_options.assert_not_called()

    def test_context_button_reopens_hidden_tool_options_at_saved_float_location(self):
        studio=new_studio()
        studio.tool=Flag('Pennello')
        studio.panel_visibility={'Strumento':Flag(False)}
        studio.panel_floating={'Strumento':True}
        studio.panel_groups={'Strumento':'tools'}
        studio.hide_panel=Mock()
        studio.open_context_options=Mock()

        Studio.toggle_context_options(studio)

        studio.open_context_options.assert_called_once_with()
        studio.hide_panel.assert_not_called()

    def test_context_button_hides_active_docked_tool_tab(self):
        studio=new_studio()
        studio.tool=Flag('Pennello')
        studio.panel_visibility={'Strumento':Flag(True)}
        studio.panel_floating={}
        studio.panel_groups={'Strumento':'tools'}
        studio.panel_tabs={'Strumento':'tool-tab'}
        owner=FakeNotebook();owner.items=['tool-tab'];owner.selected='tool-tab'
        studio.panel_home={'Strumento':owner}
        studio.hide_panel=Mock()
        studio.open_context_options=Mock()

        Studio.toggle_context_options(studio)

        studio.hide_panel.assert_called_once_with('Strumento')
        studio.open_context_options.assert_not_called()

    def test_opening_tool_options_shows_independent_palette_without_selecting_dock_tab(self):
        studio=new_studio()
        studio.tool=Flag('Pennello')
        studio.context_options_panel_name=lambda:'Strumento'
        tab=SimpleNamespace(_w='.tool')
        owner=FakeNotebook();owner.items=[str(tab)];owner.selected=str(tab)
        studio.panel_tabs={'Strumento':tab};studio.panel_home={'Strumento':owner}
        studio.panel_context_notebook=owner
        studio.panel_groups={'Strumento':'context'}
        studio.panel_order={'items':[],'tools':[],'context':['Strumento']}
        studio.panel_visibility={'Strumento':Flag(False)};studio.panel_floating={}
        studio.panel_context_dock=FakePanel();studio.panel_context_visible=Flag(False)
        studio.tool_option_sections=[(FakePanel(),('Pennello',))]
        studio.panel_scroll_canvases={'Strumento':object()}
        studio.context_options_button=GeometryWidget(100,50,34,34)
        studio.set_context_panel_visible=Mock();studio.set_context_palette_visible=Mock()
        studio.schedule_panel_layout_save=Mock()
        studio.root=SimpleNamespace(after_idle=Mock())
        studio.select_panel=Mock();studio.set_context_panel_visible=Mock()

        Studio.open_context_options(studio)

        studio.set_context_palette_visible.assert_called_once_with('Strumento',True)
        studio.select_panel.assert_not_called()

    def test_reattaching_tool_palette_returns_it_to_its_rail(self):
        studio=new_studio()
        tab=SimpleNamespace(_w='.tool')
        owner=FakeNotebook()
        manager=FakeWindowManager('320x480+300+100')
        studio.panel_tabs={'Strumento':tab};studio.panel_home={'Strumento':owner}
        studio.panel_groups={'Strumento':'context'}
        studio.panel_order={'items':[],'tools':[],'context':['Strumento']}
        studio.panel_floating={'Strumento':True};studio.panel_popovers=set()
        studio.panel_collapsed=set();studio.panel_geometry={}
        studio.panel_visibility={'Strumento':Flag(False)}
        studio.panel_context_visible=Flag(False)
        studio.context_palette_default_geometry=Mock(return_value='420x520+470+80')
        studio.panel_context_notebook=owner
        studio.refresh_context_panel_rail=Mock();studio.place_panel_resize_grips=Mock()
        studio.root=SimpleNamespace(tk=manager,winfo_screenwidth=lambda:1920,
                                    winfo_screenheight=lambda:1080)
        studio.schedule_panel_layout_save=Mock()

        Studio.reattach_context_palette(studio)

        self.assertNotIn('Strumento',studio.panel_floating)
        self.assertIn('Strumento',studio.panel_popovers)
        self.assertEqual(studio.panel_geometry['Strumento'],'420x520+470+80')
        self.assertTrue(studio.panel_visibility['Strumento'].get())
        self.assertTrue(studio.panel_context_visible.get())
        self.assertIn(('wm','geometry','.tool','420x520+470+80'),manager.calls)
        self.assertIn(('wm','deiconify','.tool'),manager.calls)
        self.assertIn(('raise','.tool'),manager.calls)

    def test_dragging_floating_panel_to_its_rail_reattaches_without_docking(self):
        studio=new_studio()
        tab=SimpleNamespace(_w='.tool')
        owner=FakeNotebook();owner.items=[str(tab)]
        studio.panel_drag_state={'name':'Strumento','dragging':True,'start':(0,0),
                                 'floating':True,'offset':(0,0),'size':(320,480)}
        studio.root=SimpleNamespace(grab_current=lambda:None)
        studio.hide_chrome_drag_preview=Mock()
        studio.panel_drop_target=Mock(return_value='context')
        studio.panel_floating={'Strumento':True}
        studio.dock_panel=Mock();studio.reattach_context_palette=Mock()
        studio.panel_groups={'Strumento':'context'}
        studio.panel_tabs={'Strumento':tab}
        studio.panel_owner_for_group=lambda _group:owner
        studio.schedule_panel_layout_save=Mock()

        result=Studio.panel_drag_release(studio,SimpleNamespace(x_root=240,y_root=300))

        studio.dock_panel.assert_not_called()
        studio.reattach_context_palette.assert_called_once_with('Strumento',save=False)
        studio.schedule_panel_layout_save.assert_called_once_with()
        self.assertEqual(result,'break')

    def test_hidden_context_rail_remains_a_drop_target_for_redocking(self):
        studio=new_studio()
        studio.panel_group_handle=GeometryWidget(900,700,40,24)
        studio.panel_context_notebook=SimpleNamespace(
            winfo_ismapped=lambda:False,tabs=lambda:())
        studio.panel_context_rail=GeometryWidget(120,80,42,90)
        studio.panel_context_rail.winfo_ismapped=lambda:True
        studio.workspace=GeometryWidget(100,50,1000,800)
        hidden_owner=SimpleNamespace(winfo_ismapped=lambda:False)
        studio.panel_owner_for_group=lambda _group:hidden_owner

        target=Studio.panel_drop_target(studio,130,100)

        self.assertEqual(target,'context')

    def test_context_drop_preview_uses_the_independent_palette_anchor(self):
        studio=new_studio()
        hidden_owner=SimpleNamespace(winfo_ismapped=lambda:False,winfo_width=lambda:1,
                                     winfo_height=lambda:1,winfo_rootx=lambda:0,
                                     winfo_rooty=lambda:0)
        studio.panel_owner_for_group=lambda _group:hidden_owner
        studio.context_options_button=GeometryWidget(420,180,34,34)
        studio.context_palette_default_geometry=Mock(return_value='420x520+0+180')
        studio.root=SimpleNamespace(winfo_screenwidth=lambda:1600,
                                    winfo_screenheight=lambda:900)

        geometry=Studio.panel_drop_preview_geometry(studio,'context')

        self.assertEqual(geometry,'420x520+0+180')

    def test_drag_preview_has_labels_for_panel_group_docking_targets(self):
        self.assertEqual(Studio.chrome_drag_preview_label('Dock pannelli','gruppo_sinistra'),
                         'DOCK INTERO · SINISTRA')
        self.assertEqual(Studio.chrome_drag_preview_label('Dock pannelli','gruppo_destra'),
                         'DOCK INTERO · DESTRA')

    def test_floating_panel_group_preview_uses_absolute_window_geometry(self):
        studio=new_studio()
        studio.panel_group_drag_state={'start':(200,100),'offset':(50,20),
            'size':(420,300),'floating':True,'moved':False}
        studio.panel_group_drop_target=Mock(return_value=None)
        studio.workspace=GeometryWidget(100,50,800,600)
        studio.show_chrome_drag_preview=Mock()

        result=Studio.panel_group_drag_motion(studio,
            SimpleNamespace(x_root=300,y_root=150))

        studio.show_chrome_drag_preview.assert_called_once_with(
            'Dock pannelli',None,'420x300+250+130')
        self.assertEqual(result,'break')

    def test_group_dock_preview_uses_the_left_drop_target_geometry(self):
        studio=new_studio()
        studio.panel_group_drag_state={'start':(200,100),'offset':(50,20),
            'size':(420,300),'floating':False,'moved':False}
        studio.panel_group_drop_target=Mock(return_value='gruppo_sinistra')
        studio.panel_group_preview_geometry=Mock(return_value='250x600+100+50')
        studio.show_chrome_drag_preview=Mock()

        result=Studio.panel_group_drag_motion(studio,
            SimpleNamespace(x_root=300,y_root=150))

        studio.show_chrome_drag_preview.assert_called_once_with(
            'Dock pannelli','gruppo_sinistra','250x600+100+50')
        self.assertEqual(result,'break')

    def test_paned_sash_has_a_wider_click_target(self):
        paned=FakePanedWindow([100])
        self.assertEqual(Studio.paned_sash_index_at(paned,'horizontal',111,20),0)
        self.assertIsNone(Studio.paned_sash_index_at(paned,'horizontal',113,20))
        self.assertEqual(Studio.paned_sash_index_at(paned,'vertical',20,90),0)

    def test_detached_panel_resize_keeps_its_anchor_and_clamps_to_screen(self):
        self.assertEqual(Studio.resized_panel_geometry(420,520,80,40,300,100,1200,900),
                         '500x560+300+100')
        self.assertEqual(Studio.resized_panel_geometry(420,520,900,900,900,700,1200,900),
                         '300x200+900+700')

    def test_detached_panel_resize_grabs_the_grip_and_updates_geometry(self):
        studio=new_studio()
        grip=Mock()
        tab=SimpleNamespace(_w='.tool-panel')
        studio.panel_floating={'Strumento':True}
        studio.panel_tabs={'Strumento':tab}
        studio.panel_resize_grips={'Strumento':grip}
        studio.root=SimpleNamespace(
            tk=FakeWindowManager('420x520+300+100'),
            winfo_screenwidth=lambda:1200,winfo_screenheight=lambda:900)
        studio.panel_geometry={}
        studio.schedule_panel_layout_save=Mock()

        Studio.panel_resize_start(studio,SimpleNamespace(widget=grip,x_root=720,y_root=620),
                                  'Strumento')
        grip.grab_set.assert_called_once_with()
        Studio.panel_resize_motion(studio,SimpleNamespace(x_root=800,y_root=660))
        Studio.panel_resize_release(studio,SimpleNamespace())

        self.assertIn(('wm','geometry','.tool-panel','500x560+300+100'),
                      studio.root.tk.calls)
        self.assertEqual(studio.panel_geometry['Strumento'],'500x560+300+100')
        grip.grab_release.assert_called_once_with()
        studio.schedule_panel_layout_save.assert_called_once_with()

    def test_tk_resize_grip_routes_drag_to_the_panel_resizer(self):
        try:
            root=tk.Tk()
        except tk.TclError as error:
            self.skipTest(f'Tk non disponibile: {error}')
        root.attributes('-alpha',0.0);root.geometry('500x400+0+0')
        tab=tk.Toplevel(root);tab.overrideredirect(True);tab.geometry('360x280+80+60')
        grip=tk.Canvas(tab,width=16,height=16,highlightthickness=0)
        grip.place(relx=1.0,rely=1.0,anchor='se')
        studio=new_studio()
        studio.root=root;studio.panel_floating={'Strumento':True}
        studio.panel_tabs={'Strumento':tab};studio.panel_resize_state=None
        studio.panel_geometry={};studio.panel_resize_grips={'Strumento':grip}
        studio.schedule_panel_layout_save=Mock()
        grip.bind('<ButtonPress-1>',lambda event:Studio.panel_resize_start(studio,event,'Strumento'))
        grip.bind('<B1-Motion>',lambda event:Studio.panel_resize_motion(studio,event))
        grip.bind('<ButtonRelease-1>',lambda event:Studio.panel_resize_release(studio,event))
        root.update_idletasks();root.update()

        start_x=tab.winfo_rootx()+tab.winfo_width()-8
        start_y=tab.winfo_rooty()+tab.winfo_height()-8
        grip.event_generate('<ButtonPress-1>',x=8,y=8,rootx=start_x,rooty=start_y)
        root.update()
        grip.event_generate('<B1-Motion>',x=12,y=12,rootx=start_x+70,rooty=start_y+50,state=0x0100)
        root.update()
        resized=(tab.winfo_width(),tab.winfo_height())
        grip.event_generate('<ButtonRelease-1>',x=12,y=12,rootx=start_x+70,rooty=start_y+50)
        root.update()
        root.destroy()

        self.assertEqual(resized,(430,330))

    def test_real_tk_tool_palette_does_not_resize_video_layers_host(self):
        try:
            root=tk.Tk()
        except tk.TclError as error:
            self.skipTest(f'Tk non disponibile: {error}')
        root.attributes('-alpha',0.0);root.geometry('800x600')
        workspace=ttk.Panedwindow(root,orient='horizontal');workspace.pack(fill='both',expand=True)
        canvas=ttk.Frame(workspace);layers_host=ttk.Frame(workspace,width=380)
        workspace.add(canvas,weight=1);workspace.add(layers_host,weight=0)
        ttk.Label(layers_host,text='Video / Livelli').pack(fill='x')
        rail_button=ttk.Button(layers_host,text='⚙');rail_button.pack(anchor='w')
        context_dock=ttk.Frame(layers_host,width=290,height=360)
        owner=ttk.Notebook(context_dock)
        tab=tk.Frame(owner,bg='#333333');owner.add(tab,text='Strumento')
        header=ttk.Frame(tab);scroll=tk.Canvas(tab)
        scroll.pack(fill='both',expand=True);header.pack(fill='x',before=scroll)
        studio=new_studio()
        studio.root=root;studio.panel_tabs={'Strumento':tab}
        studio.panel_home={'Strumento':owner};studio.panel_groups={'Strumento':'context'}
        studio.panel_order={'items':[],'tools':[],'context':['Strumento']}
        studio.panel_headers={'Strumento':header};studio.panel_scroll_canvases={'Strumento':scroll}
        studio.panel_close_callbacks={'Strumento':tab.register(lambda:None)}
        studio.panel_floating={};studio.panel_geometry={}
        studio.panel_visibility={'Strumento':tk.BooleanVar(master=root,value=True)}
        studio.panel_context_dock=context_dock
        studio.panel_context_notebook=owner
        studio.panel_context_visible=tk.BooleanVar(master=root,value=False)
        studio.context_options_button=rail_button
        studio.panel_group_side='right';studio.panel_group_floating=False
        studio.place_panel_resize_grips=Mock()
        studio.dock_tab_title=lambda name:name
        studio.schedule_panel_layout_save=Mock()
        studio.status=SimpleNamespace(set=lambda _message:None)
        root.update_idletasks()
        old_host_width=layers_host.winfo_width()
        old_workspace_width=workspace.winfo_width()

        try:
            with patch('app.localization.set_window_title'):
                Studio.set_context_panel_visible(studio,True,save=False)
                root.update_idletasks()
                self.assertIn('Strumento',studio.panel_popovers)
                self.assertFalse(context_dock.winfo_ismapped())
                self.assertEqual(layers_host.winfo_width(),old_host_width)
                self.assertEqual(workspace.winfo_width(),old_workspace_width)
                Studio.set_context_panel_visible(studio,False,save=False)
                root.update_idletasks()

            self.assertIn('Strumento',studio.panel_popovers)
            self.assertEqual(layers_host.winfo_width(),old_host_width)
            self.assertEqual(workspace.winfo_width(),old_workspace_width)
            self.assertFalse(studio.panel_context_visible.get())
        finally:
            root.destroy()

    def test_context_button_toggles_the_detached_tool_square(self):
        studio=new_studio()
        studio.tool=Flag('Pennello')
        studio.context_options_panel_name=lambda:'Strumento'
        studio.panel_groups={'Strumento':'context'}
        studio.panel_floating={'Strumento':True}
        studio.panel_collapsed=set()
        studio.panel_visibility={'Strumento':Flag(True)}
        studio.panel_context_visible=Flag(True)
        studio.toggle_context_floating_panel=Mock()
        studio.set_context_panel_visible=Mock();studio.hide_panel=Mock();studio.open_context_options=Mock()

        Studio.toggle_context_options(studio)
        studio.toggle_context_floating_panel.assert_called_once_with('Strumento')
        studio.hide_panel.assert_not_called()

        studio.panel_context_visible.set(False)
        Studio.toggle_context_options(studio)
        self.assertEqual(studio.toggle_context_floating_panel.call_count,2)
        studio.open_context_options.assert_not_called()

    def test_context_button_hides_palette_without_showing_an_extra_dock_column(self):
        studio=new_studio()
        studio.tool=Flag('Pennello')
        studio.context_options_panel_name=lambda:'Strumento'
        tab=SimpleNamespace(_w='.tool')
        owner=FakeNotebook();owner.items=[str(tab)];owner.selected=str(tab)
        studio.panel_tabs={'Strumento':tab};studio.panel_home={'Strumento':owner}
        studio.panel_groups={'Strumento':'context'}
        studio.panel_order={'items':[],'tools':[],'context':['Strumento']}
        studio.panel_visibility={'Strumento':Flag(True)};studio.panel_floating={}
        studio.panel_context_dock=FakePanel();studio.panel_context_visible=Flag(True)
        studio.panel_context_notebook=owner
        studio.set_context_panel_visible=Mock();studio.set_context_palette_visible=Mock()
        studio.tool_option_sections=[];studio.schedule_panel_layout_save=Mock()

        Studio.toggle_context_options(studio)

        studio.set_context_palette_visible.assert_called_once_with('Strumento',False)
        self.assertFalse(studio.panel_context_dock.visible)
        self.assertIn(str(tab),owner.tabs())

    def test_context_panel_can_be_dragged_into_the_tools_tab_list(self):
        studio=new_studio()
        tab=SimpleNamespace(_w='.tool')
        context=FakeNotebook();context.items=[str(tab)];context.selected=str(tab)
        tools=FakeNotebook();tools.items=['.styles']
        studio.panel_tabs={'Strumento':tab,'Stili':'.styles'}
        studio.panel_home={'Strumento':context,'Stili':tools}
        studio.panel_context_notebook=context
        studio.panel_groups={'Strumento':'context','Stili':'tools'}
        studio.panel_order={'items':[],'tools':['Stili'],'context':['Strumento']}
        studio.panel_floating={};studio.panel_visibility={'Strumento':Flag(True)}
        studio.panel_context_dock=FakePanel();studio.panel_context_visible=Flag(True)
        studio.item_panels=FakeNotebook();studio.panels=tools
        studio.schedule_panel_layout_save=Mock();studio.dock_tab_title=lambda name:name

        Studio.move_panel_group(studio,'Strumento','tools',save=False)

        self.assertEqual(studio.panel_groups['Strumento'],'tools')
        self.assertIs(studio.panel_home['Strumento'],tools)
        self.assertEqual(tools.tabs(),('.styles',str(tab)))
        self.assertEqual(context.tabs(),())
        self.assertFalse(studio.panel_context_dock.visible)

    def test_detached_panels_hide_native_titlebar_and_keep_internal_header(self):
        studio=new_studio()
        tab=SimpleNamespace(_w='.tool')
        owner=FakeNotebook();owner.items=[str(tab)]
        wm=FakeWindowManager('420x520+100+100')
        studio.panel_tabs={'Strumento':tab};studio.panel_home={'Strumento':owner}
        studio.panel_headers={'Strumento':FakePanel()}
        studio.panel_scroll_canvases={'Strumento':object()}
        studio.panel_close_callbacks={'Strumento':'close-callback'}
        studio.panel_groups={'Strumento':'tools'}
        studio.panel_context_dock=FakePanel();studio.panel_context_visible=Flag(False)
        studio.panel_floating={};studio.panel_geometry={}
        studio.panel_visibility={'Strumento':Flag(True)}
        studio.root=SimpleNamespace(tk=wm,_w='.',winfo_screenwidth=lambda:1920,
                                    winfo_screenheight=lambda:1080)
        studio.schedule_panel_layout_save=Mock()
        studio.refresh_context_panel_rail=Mock();studio.place_panel_resize_grips=Mock()

        with patch('app.localization.set_window_title'):
            Studio.detach_panel(studio,'Strumento',save=False)

        self.assertIn(('wm','overrideredirect','.tool',1),wm.calls)
        self.assertTrue(studio.panel_headers['Strumento'].visible)
        self.assertTrue(studio.panel_floating['Strumento'])

    def test_detached_toolbars_hide_native_titlebar_and_keep_context_menu_controls(self):
        studio=new_studio()
        frame=SimpleNamespace(_w='.tools',winfo_width=lambda:260,winfo_height=lambda:400,
                              winfo_rootx=lambda:100,winfo_rooty=lambda:100,
                              register=lambda _callback:'dock-callback')
        wm=FakeWindowManager('260x400+100+100')
        studio.chrome_frames={'Strumenti':frame};studio.chrome_floating={}
        studio.chrome_docks={'Strumenti':'sinistra'}
        studio.chrome_tab_owners={'Strumenti':None};studio.chrome_tab_wrappers={'Strumenti':object()}
        studio.chrome_close_callbacks={};studio.release_panel_dock_slot=Mock()
        studio.forget_chrome_widget=Mock();studio.save_chrome_layout=Mock()
        studio.root=SimpleNamespace(tk=wm,winfo_screenwidth=lambda:1920,
                                    winfo_screenheight=lambda:1080)

        with patch('app.localization.set_window_title'):
            Studio.detach_chrome(studio,'Strumenti',save=False)

        self.assertIn(('wm','overrideredirect','.tools',1),wm.calls)
        self.assertTrue(studio.chrome_floating['Strumenti'])
        self.assertEqual(studio.chrome_close_callbacks['Strumenti'],'dock-callback')

    def test_panel_layout_snapshot_keeps_tool_geometry_after_redocking(self):
        studio=new_studio()
        studio.panel_floating={}
        studio.panel_geometry={'Strumento':'420x520+650+180'}
        studio.panel_tabs={'Strumento':object()}
        studio.panel_order={'items':[],'tools':['Strumento']}
        studio.panel_groups={'Strumento':'tools'}
        studio.panel_visibility={'Strumento':Flag(True)}

        layout=Studio.panel_layout_snapshot(studio)

        self.assertEqual(layout['version'],PANEL_LAYOUT_VERSION)
        self.assertEqual(layout['floating'],{})
        self.assertEqual(layout['geometry']['Strumento'],'420x520+650+180')

    def test_detached_context_square_collapses_and_reopens_without_reattaching(self):
        try:
            root=tk.Tk()
        except tk.TclError as error:
            self.skipTest(f'Tk non disponibile: {error}')
        root.attributes('-alpha',0.0);root.geometry('700x520+30+30')
        rail=ttk.Frame(root);rail.pack(side='right',fill='y')
        rail_buttons={'Strumento':ttk.Button(rail,text='Strumento'),
                      'Storia':ttk.Button(rail,text='Storia')}
        owner=ttk.Notebook(root);owner.pack(fill='both',expand=True)
        item_owner=ttk.Notebook(root)
        tool_owner=ttk.Notebook(root)
        properties_tab=ttk.Frame(tool_owner);tool_owner.add(properties_tab,text='Proprietà')
        tab=tk.Frame(root,bg='#333333');owner.add(tab,text='Strumento')
        header=ttk.Frame(tab)
        drag=ttk.Label(header,text='⠿');drag.pack(side='left')
        square_image=tk.PhotoImage(master=root,width=12,height=12)
        square_image.put('#20d9f2',to=(0,0,12,12))
        square=tk.Button(header,image=square_image,width=34,height=34)
        title=ttk.Label(header,text='Strumento');title.pack(side='left',expand=True)
        dock=ttk.Button(header,text='Riaggancia');dock.pack(side='right')
        close=ttk.Button(header,text='×');close.pack(side='right')
        canvas=tk.Canvas(tab);scrollbar=ttk.Scrollbar(tab,orient='vertical',command=canvas.yview)
        scrollbar.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True)
        studio=new_studio()
        studio.root=root;studio.panel_tabs={'Strumento':tab};studio.panel_home={'Strumento':owner}
        studio.item_panels=item_owner;studio.panels=tool_owner
        studio.panel_groups={'Strumento':'context','Storia':'context'}
        studio.panel_order={'items':[],'tools':[],'context':['Strumento']}
        studio.panel_headers={'Strumento':header};studio.panel_header_icons={'Strumento':square}
        studio.panel_header_titles={'Strumento':title};studio.panel_drag_handles={'Strumento':drag}
        studio.panel_close_buttons={'Strumento':close};studio.panel_dock_buttons={'Strumento':dock}
        studio.panel_scroll_canvases={'Strumento':canvas};studio.panel_scrollbars={'Strumento':scrollbar}
        studio.panel_close_callbacks={'Strumento':tab.register(lambda:None)}
        studio.panel_context_buttons=rail_buttons;studio.panel_context_rail=rail
        studio.reposition_context_rail=Mock();studio.panel_context_notebook=owner
        studio.panel_floating={};studio.panel_popovers=set();studio.panel_collapsed=set()
        studio.panel_geometry={};studio.panel_visibility={
            'Strumento':tk.BooleanVar(master=root,value=True),
            'Storia':tk.BooleanVar(master=root,value=False)}
        studio.panel_context_visible=tk.BooleanVar(master=root,value=False)
        studio.panel_drag_state={'name':'Strumento','dragging':True,'start':(0,0),
            'floating':False,'offset':(14,14),'size':(360,280),'from_icon':False}
        studio.tool=Flag('Pennello');studio.tool_icons={'Pennello':square_image,'Naviga':square_image}
        studio.history_panel_icon=square_image;studio.status=SimpleNamespace(set=Mock())
        square.configure(command=lambda:Studio.panel_header_icon_click(studio,'Strumento'))
        dock.configure(command=lambda:Studio.reattach_context_palette(studio,'Strumento'))
        studio.context_palette_default_geometry=Mock(return_value='360x280+200+150')
        studio.dock_tab_title=lambda name:name
        studio.schedule_panel_layout_save=Mock();studio.hide_panel_resize_grips=Mock()
        studio.place_panel_resize_grips=Mock()
        studio.hide_chrome_drag_preview=Mock();studio.panel_drop_target=Mock(return_value=None)
        studio.refresh_context_panel_rail=lambda **kwargs:Studio.refresh_context_panel_rail(studio,**kwargs)
        root.update_idletasks()
        try:
            with patch('app.localization.set_window_title'):
                Studio.panel_drag_release(studio,SimpleNamespace(x_root=214,y_root=164))
            root.update_idletasks();root.update()
            self.assertTrue(studio.panel_floating.get('Strumento'))
            self.assertEqual(square.winfo_manager(),'pack')
            self.assertTrue(square.winfo_ismapped())

            square.invoke();root.update_idletasks();root.update()
            self.assertIn('Strumento',studio.panel_collapsed)
            self.assertEqual(root.tk.call('wm','geometry',tab._w).split('+')[0],'48x48')
            self.assertTrue(square.winfo_ismapped())
            self.assertEqual(title.winfo_manager(),'')
            self.assertEqual(dock.winfo_manager(),'')
            self.assertEqual(close.winfo_manager(),'')
            self.assertFalse(canvas.winfo_ismapped())

            square.invoke();root.update_idletasks();root.update()
            self.assertNotIn('Strumento',studio.panel_collapsed)
            self.assertIn('Strumento',studio.panel_floating)
            self.assertEqual(root.tk.call('wm','geometry',tab._w).split('+')[0],'360x280')
            self.assertTrue(square.winfo_ismapped())
            self.assertTrue(title.winfo_ismapped())
            self.assertTrue(dock.winfo_ismapped())
            self.assertTrue(close.winfo_ismapped())
            self.assertTrue(canvas.winfo_ismapped())

            dock.invoke();root.update_idletasks();root.update()
            self.assertNotIn('Strumento',studio.panel_floating)
            self.assertIn('Strumento',studio.panel_popovers)
            self.assertEqual(square.winfo_manager(),'')
            self.assertTrue(rail_buttons['Strumento'].winfo_ismapped())

            # Dock the contextual panel beside Properties/AI, then detach it.
            # The square must travel in the panel header, not remain lost in
            # the context rail or inside the tab group.
            self.assertTrue(Studio.move_panel_group(
                studio,'Strumento','tools',save=False,open_context=False))
            root.update_idletasks();root.update()
            self.assertIn(str(tab),tool_owner.tabs())
            self.assertEqual(square.winfo_manager(),'')
            # The detached header square must be restored independently of
            # whether its original context rail is currently available.
            studio.panel_context_buttons={}
            studio.panel_drag_state={'name':'Strumento','dragging':True,
                'start':(100,100),'offset':(14,14),'size':(360,280),
                'floating':False,'from_icon':False}
            with patch('app.localization.set_window_title'):
                Studio.panel_drag_release(studio,SimpleNamespace(x_root=514,y_root=314))
            root.update_idletasks();root.update()
            self.assertIn('Strumento',studio.panel_floating)
            self.assertEqual(square.winfo_manager(),'pack')
            self.assertTrue(square.winfo_ismapped())

            # Repeat through the Layers/Video group as well.
            Studio.dock_panel(studio,'Strumento',save=False,show_context=False)
            self.assertTrue(Studio.move_panel_group(
                studio,'Strumento','items',save=False,select=False))
            root.update_idletasks();root.update()
            self.assertIn(str(tab),item_owner.tabs())
            self.assertEqual(square.winfo_manager(),'')
            studio.panel_drag_state={'name':'Strumento','dragging':True,
                'start':(100,100),'offset':(14,14),'size':(360,280),
                'floating':False,'from_icon':False}
            with patch('app.localization.set_window_title'):
                Studio.panel_drag_release(studio,SimpleNamespace(x_root=514,y_root=314))
            root.update_idletasks();root.update()
            self.assertIn('Strumento',studio.panel_floating)
            self.assertEqual(square.winfo_manager(),'pack')
            self.assertTrue(square.winfo_ismapped())
        finally:
            root.destroy()

    def test_failed_context_detach_restores_tab_and_rail_icon(self):
        class FailingWindowManager:
            def call(self,*args):
                if args[:2]==('wm','manage'):raise tk.TclError('injected manage failure')
                return ''

        studio=new_studio()
        tab=SimpleNamespace(_w='.tool')
        owner=FakeNotebook();owner.items=[str(tab)]
        studio.panel_tabs={'Strumento':tab};studio.panel_home={'Strumento':owner}
        studio.panel_groups={'Strumento':'context'}
        studio.panel_order={'items':[],'tools':[],'context':['Strumento']}
        studio.panel_headers={'Strumento':FakePanel()}
        studio.panel_scroll_canvases={'Strumento':object()}
        studio.panel_close_callbacks={'Strumento':'close-callback'}
        studio.panel_floating={};studio.panel_popovers=set();studio.panel_collapsed=set()
        studio.panel_geometry={};studio.panel_visibility={'Strumento':Flag(True)}
        studio.root=SimpleNamespace(tk=FailingWindowManager(),
            winfo_screenwidth=lambda:1920,winfo_screenheight=lambda:1080)
        studio.dock_tab_title=lambda name:name
        studio.refresh_context_panel_rail=Mock();studio.schedule_panel_layout_save=Mock()
        studio.status=SimpleNamespace(set=Mock())

        Studio.detach_panel(studio,'Strumento','300x280+200+150',save=False)

        self.assertIn(str(tab),owner.tabs())
        self.assertTrue(studio.panel_visibility['Strumento'].get())
        self.assertNotIn('Strumento',studio.panel_floating)
        self.assertNotIn('Strumento',studio.panel_collapsed)
        studio.refresh_context_panel_rail.assert_called_once_with()

    def test_dragging_context_tabs_out_of_the_real_docks_restores_clickable_squares(self):
        from tempfile import TemporaryDirectory

        with TemporaryDirectory() as profile, patch.dict(
                'os.environ', {'AUTOMAZIONEHC_DATA_DIR': profile}):
            root = tk.Tk()
            def close_studio():
                for callback in root.tk.splitlist(root.tk.call('after', 'info')):
                    root.after_cancel(callback)
                root.destroy()
            self.addCleanup(close_studio)
            studio = Studio(root)
            root.geometry('1200x800+30+30')
            root.update()

            def drag(widget, x, y, target_x, target_y):
                widget.event_generate('<ButtonPress-1>', x=x, y=y)
                end = dict(x=target_x-widget.winfo_rootx(), y=target_y-widget.winfo_rooty())
                widget.event_generate('<B1-Motion>', **end)
                widget.event_generate('<ButtonRelease-1>', **end)
                root.update()

            canvas_x = studio.canvas.winfo_rootx() + 100
            canvas_y = studio.canvas.winfo_rooty() + 100
            for name in ('Strumento', 'Storia'):
                studio.detach_panel(name, '360x280+120+120', save=False)
                root.update()
                tab = studio.panel_tabs[name]
                square = studio.panel_header_icons[name]
                for owner in (studio.item_panels, studio.panels):
                    with self.subTest(name=name, dock=str(owner)):
                        drag(square, 14, 14, owner.winfo_rootx()+40, owner.winfo_rooty()+12)
                        self.assertIn(str(tab), owner.tabs())
                        self.assertFalse(square.winfo_ismapped())
                        tab_index = owner.index(tab)
                        def is_tab_at(x, y):
                            try:
                                return owner.index(f'@{x},{y}') == tab_index
                            except tk.TclError:
                                return False
                        tab_x, tab_y = next(
                            (x, y) for y in range(25) for x in range(owner.winfo_width())
                            if is_tab_at(x, y))
                        drag(owner, tab_x, tab_y, canvas_x, canvas_y)
                        self.assertNotIn(str(tab), owner.tabs())
                        self.assertTrue(square.winfo_ismapped())
                        self.assertTrue(square.winfo_viewable())
                        square_x = square.winfo_rootx() + square.winfo_width()//2
                        square_y = square.winfo_rooty() + square.winfo_height()//2
                        floating_window = square.winfo_toplevel()
                        left, top = floating_window.winfo_rootx(), floating_window.winfo_rooty()
                        self.assertGreaterEqual(square_x, left)
                        self.assertGreaterEqual(square_y, top)
                        self.assertLess(square_x, left + floating_window.winfo_width())
                        self.assertLess(square_y, top + floating_window.winfo_height())
                        square.invoke()
                        root.update()
                        self.assertIn(name, studio.panel_collapsed)
                        self.assertTrue(square.winfo_ismapped())
                        square.invoke()
                        root.update()
                        self.assertNotIn(name, studio.panel_collapsed)

    def test_brush_cursor_draws_each_tip_even_during_mouse_grab(self):
        for tip,primitive in (('Rotonda','oval'),('Quadrata','polygon'),
                              ('Diamante','polygon'),('Calligrafica','polygon')):
            canvas=CursorCanvas()
            studio=new_studio()
            studio.canvas=canvas;studio.tool=Flag('Pennello')
            studio.doc=SimpleNamespace(selection=None);studio.cursor_position=(35,42)
            studio.scale=1.5;studio.brush=Flag(20);studio.brush_tip=Flag(tip)
            studio.brush_edge=Flag('Netto');studio.brush_hardness=Flag(100)
            studio.brush_cursor_angle=0.4;studio.foreground=Flag('#ff0000')
            studio.clone_overlay_photo=None;studio.root=SimpleNamespace(grab_current=lambda:'canvas-grab')
            studio.eyedropper_alt_down=False

            Studio.draw_brush_cursor(studio)

            outlines=[call for call in canvas.calls if call[0]==primitive and
                      call[2].get('width') in (1,3) and
                      call[2].get('outline') in ('black','white')]
            self.assertEqual(len(outlines),2,tip)
            self.assertEqual([call[2]['outline'] for call in outlines],['black','white'],tip)
            self.assertEqual(canvas.calls[-1][0],'raise')


if __name__ == '__main__':
    unittest.main()
