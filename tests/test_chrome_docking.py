import unittest
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace

from app import PANEL_DEFAULT_GROUPS, PANEL_DEFAULT_ORDER, TOOLS, Studio
from chrome_layout import chrome_dock_locations, chrome_is_horizontal, panel_dock_edge_target


class FakeWidget:
    def __init__(self, manager=''):
        self.manager = manager
        self.pack_calls = []
        self.place_calls = []
        self.raise_calls = []
        self.configure_calls = []
        self.grid_propagate_calls = []

    def winfo_manager(self):
        return self.manager

    def winfo_exists(self):
        return True

    def pack_forget(self):
        self.manager = ''

    def place_forget(self):
        self.manager = ''

    def grid_remove(self):
        self.manager = ''

    def pack(self, **options):
        self.manager = 'pack'
        self.pack_calls.append(options)

    def place(self, **options):
        self.manager = 'place'
        self.place_calls.append(options)

    def tkraise(self, widget=None):
        self.raise_calls.append(widget)

    def configure(self, **options):
        self.configure_calls.append(options)

    def grid_propagate(self, value):
        self.grid_propagate_calls.append(value)


class FakeLayout:
    def __init__(self):
        self.row_calls = []
        self.column_calls = []

    def rowconfigure(self, row, **options):
        self.row_calls.append((row, options))

    def columnconfigure(self, column, **options):
        self.column_calls.append((column, options))


class ChromeDockingTests(unittest.TestCase):
    def test_reset_workspace_layout_sends_default_layouts_and_persists_them(self):
        studio = Studio.__new__(Studio)
        events = []
        studio.tool_order = []
        studio.reflow_tool_buttons = lambda: events.append(('reflow', list(studio.tool_order)))
        studio.save_tool_order = lambda: events.append(('save_tools', None))
        studio.apply_panel_layout = lambda layout, save: events.append(('panels', layout, save))
        studio.apply_chrome_layout = lambda layout, save: events.append(('chrome', layout, save))
        studio.status = SimpleNamespace(set=lambda message: events.append(('status', message)))

        Studio.reset_workspace_layout(studio)

        self.assertEqual(studio.tool_order, list(TOOLS))
        self.assertEqual(events[0], ('reflow', list(TOOLS)))
        self.assertEqual(events[1], ('save_tools', None))
        self.assertEqual(events[2], ('panels', {
            'order': PANEL_DEFAULT_ORDER, 'groups': PANEL_DEFAULT_GROUPS,
            'hidden': [], 'floating': {},
        }, True))
        self.assertEqual(events[3], ('chrome', {
            'docks': {'Barra comandi': 'alto', 'Strumenti': 'sinistra'},
            'floating': {}, 'hidden': [], 'panel_group_side': 'right',
            'panel_group_floating': False, 'panel_group_hidden': False,
            'rulers': False, 'ruler_snap': False,
        }, True))
        self.assertIn('ripristinati', events[4][1])

    def _studio_for_targets(self, host=(1000, 150, 350, 700)):
        studio = Studio.__new__(Studio)
        studio.root = SimpleNamespace(
            winfo_rootx=lambda: 100,
            winfo_rooty=lambda: 100,
            winfo_width=lambda: 1400,
            winfo_height=lambda: 900,
        )
        studio.panel_dock_layout = SimpleNamespace(
            winfo_rootx=lambda: host[0],
            winfo_rooty=lambda: host[1],
            winfo_width=lambda: host[2],
            winfo_height=lambda: host[3],
        )
        studio.panel_group_is_available_for_docking = lambda: True
        studio.panel_drop_target = lambda x, y: (
            'items' if host[0] <= x <= host[0] + host[2] and
            host[1] <= y <= host[1] + host[3] else None
        )
        return studio

    def test_command_bar_can_target_both_root_sides(self):
        studio = self._studio_for_targets()
        self.assertEqual(studio.chrome_drop_target('Barra comandi', 102, 500), 'sinistra')
        self.assertEqual(studio.chrome_drop_target('Barra comandi', 1498, 500), 'destra')
        self.assertEqual(studio.chrome_drop_target('Barra comandi', 700, 102), 'alto')

    def test_outer_window_edge_wins_when_video_layers_reach_the_edge(self):
        studio = self._studio_for_targets(host=(1100, 150, 400, 800))

        for name in ('Barra comandi', 'Strumenti'):
            with self.subTest(name=name):
                self.assertEqual(studio.chrome_drop_target(name, 1498, 500), 'destra')
        self.assertEqual(studio.chrome_drop_target('Strumenti', 1468, 500), 'dock_destra')
        self.assertEqual(studio.chrome_drop_target('Barra comandi', 700, 998), 'basso')

    def test_panel_edge_wins_inside_the_window_edge_snap_radius(self):
        # On Windows the panel host can start only ~20 px below the client
        # window edge. Its top edge must remain a reachable dock target.
        studio = self._studio_for_targets(host=(500, 120, 350, 700))
        self.assertEqual(studio.chrome_drop_target('Strumenti', 650, 123), 'dock_alto')

    def test_toolbox_can_target_root_top_and_bottom(self):
        studio = self._studio_for_targets()
        self.assertEqual(studio.chrome_drop_target('Strumenti', 700, 102), 'alto')
        self.assertEqual(studio.chrome_drop_target('Strumenti', 700, 998), 'basso')
        self.assertEqual(studio.chrome_drop_target('Strumenti', 102, 500), 'sinistra')
        self.assertEqual(studio.chrome_drop_target('Strumenti', 1498, 500), 'destra')

    def test_both_toolbars_offer_the_same_four_sides_and_panel_edges(self):
        expected = {'alto', 'basso', 'sinistra', 'destra', 'dock_alto', 'dock_basso',
                    'dock_sinistra', 'dock_destra', 'tab_items', 'tab_tools'}
        self.assertEqual(set(chrome_dock_locations('Barra comandi')), expected)
        self.assertEqual(set(chrome_dock_locations('Strumenti')), expected)
        self.assertTrue(chrome_is_horizontal('alto'))
        self.assertTrue(chrome_is_horizontal('dock_basso'))
        self.assertFalse(chrome_is_horizontal('sinistra'))

    def test_panel_dock_recognizes_all_four_edges_and_leaves_center_for_tabs(self):
        bounds = (1000, 150, 350, 700)
        self.assertEqual(panel_dock_edge_target(1100, 160, bounds), 'dock_alto')
        self.assertEqual(panel_dock_edge_target(1100, 840, bounds), 'dock_basso')
        self.assertEqual(panel_dock_edge_target(1010, 420, bounds), 'dock_sinistra')
        self.assertEqual(panel_dock_edge_target(1340, 420, bounds), 'dock_destra')
        self.assertIsNone(panel_dock_edge_target(1175, 420, bounds))

    def test_outer_thirds_of_video_layers_are_docking_slots(self):
        studio = self._studio_for_targets()
        self.assertEqual(studio.chrome_drop_target('Strumenti', 1100, 420), 'dock_sinistra')
        self.assertEqual(studio.chrome_drop_target('Strumenti', 1250, 420), 'dock_destra')
        self.assertEqual(studio.chrome_drop_target('Strumenti', 1175, 420), 'tab_items')

    def test_side_docked_toolbar_is_raised_above_workspace(self):
        studio = Studio.__new__(Studio)
        frame, slot, workspace = FakeWidget(), FakeWidget(), object()
        studio.chrome_frames = {'Strumenti': frame}
        studio.chrome_docks = {'Strumenti': 'sinistra'}
        studio.chrome_tab_wrappers = {'Strumenti': object()}
        studio.chrome_tab_owners = {'Strumenti': None}
        studio.panel_dock_slots = {'sinistra': slot}
        studio.workspace = workspace
        studio.ensure_panel_side_slot = lambda _side: slot
        studio.set_toolbox_orientation = lambda _horizontal: None
        studio.release_panel_dock_slot = lambda _name: None
        studio.size_panel_dock_slot = lambda _side, _frame: None

        Studio.pack_chrome(studio, 'Strumenti', 'dock_sinistra')

        self.assertEqual(frame.place_calls[0]['in_'], slot)
        self.assertEqual(frame.raise_calls, [workspace])

    def test_releasing_slot_restores_grid_propagation_and_minimum(self):
        studio = Studio.__new__(Studio)
        slot, layout = FakeWidget(), FakeLayout()
        studio.chrome_docks = {'Strumenti': 'dock_basso'}
        studio.panel_dock_slots = {'basso': slot}
        studio.panel_dock_layout = layout

        Studio.release_panel_dock_slot(studio, 'Strumenti')

        self.assertEqual(slot.grid_propagate_calls, [True])
        self.assertIn({'width': 1, 'height': 1, 'style': 'TFrame'}, slot.configure_calls)
        self.assertIn((2, {'minsize': 0, 'weight': 0}), layout.row_calls)

    def test_two_toolbars_cannot_overlap_in_one_panel_slot(self):
        studio=Studio.__new__(Studio)
        studio.chrome_frames={'Barra comandi':object(),'Strumenti':object()}
        studio.chrome_docks={'Barra comandi':'dock_sinistra','Strumenti':'sinistra'}
        studio.chrome_visibility={'Barra comandi':SimpleNamespace(get=lambda:True),
                                  'Strumenti':SimpleNamespace(get=lambda:True)}
        messages=[];studio.status=SimpleNamespace(set=messages.append)

        result=Studio.dock_chrome(studio,'Strumenti','dock_sinistra')

        self.assertFalse(result)
        self.assertEqual(studio.chrome_docks['Strumenti'],'sinistra')
        self.assertTrue(messages)

    def test_bottom_pack_keeps_command_bar_above_footer(self):
        studio = Studio.__new__(Studio)
        frame, footer = FakeWidget(), FakeWidget()
        studio.chrome_frames = {'Barra comandi': frame}
        studio.chrome_docks = {'Barra comandi': 'alto'}
        studio.chrome_tab_wrappers = {'Barra comandi': object()}
        studio.chrome_tab_owners = {'Barra comandi': None}
        studio.footer_frame = footer
        studio.release_panel_dock_slot = lambda _name: None

        Studio.pack_chrome(studio, 'Barra comandi', 'basso')

        self.assertEqual(frame.manager, 'pack')
        self.assertEqual(frame.pack_calls, [{'side': 'bottom', 'fill': 'x'}])

    def test_bottom_pack_real_tk_geometry_keeps_footer_at_bottom(self):
        try:
            root=tk.Tk()
        except tk.TclError as error:
            self.skipTest(f'Tk non disponibile: {error}')
        root.attributes('-alpha',0.0)
        root.geometry('800x600')
        frame=tk.Frame(root,height=40);frame.pack(fill='x')
        body=tk.Frame(root);body.pack(fill='both',expand=True)
        footer=tk.Frame(root,height=30);footer.pack(fill='x')
        root.update()
        studio=Studio.__new__(Studio)
        studio.chrome_frames={'Barra comandi':frame}
        studio.chrome_docks={'Barra comandi':'alto'}
        studio.chrome_tab_wrappers={'Barra comandi':object()}
        studio.chrome_tab_owners={'Barra comandi':None}
        studio.main_body=body;studio.footer_frame=footer
        studio.release_panel_dock_slot=lambda _name:None

        Studio.pack_chrome(studio,'Barra comandi','basso')
        root.update_idletasks()

        self.assertLessEqual(frame.winfo_y()+frame.winfo_height(),footer.winfo_y())
        self.assertEqual(footer.winfo_y()+footer.winfo_height(),root.winfo_height())
        root.destroy()

    def test_full_editor_docking_and_reset_keep_bars_visible_without_empty_slots(self):
        try:
            root=tk.Tk()
        except tk.TclError as error:
            self.skipTest(f'Tk non disponibile: {error}')
        root.attributes('-alpha',0.0)
        root.geometry('1280x900')
        studio=Studio(root)
        try:
            root.update()
            preview=studio.chrome_preview_geometry('Barra comandi','basso',0,0,(0,0),(100,40))
            preview_y=int(preview.rsplit('+',1)[1])
            studio.show_chrome_drag_preview('Barra comandi','basso',preview)
            root.update_idletasks()
            self.assertEqual(studio.chrome_drag_preview.winfo_rooty(),preview_y,
                'la finestra fantasma Tk deve comparire alla coordinata calcolata')
            studio.hide_chrome_drag_preview()

            self.assertTrue(studio.dock_chrome('Barra comandi','basso',save=False))
            root.update()

            command_bar=studio.chrome_frames['Barra comandi']
            body=studio.main_body
            footer=studio.footer_frame
            self.assertTrue(command_bar.winfo_ismapped())
            self.assertEqual(preview_y,command_bar.winfo_rooty(),
                'l’anteprima in basso deve coincidere con la posizione reale della barra')
            self.assertTrue(footer.winfo_ismapped())
            self.assertLessEqual(command_bar.winfo_y()+command_bar.winfo_height(),footer.winfo_y())
            self.assertLessEqual(footer.winfo_y()+footer.winfo_height(),root.winfo_height())
            self.assertLessEqual(body.winfo_y()+body.winfo_height(),footer.winfo_y())

            tools=studio.chrome_frames['Strumenti']
            tool_slot=studio.panel_dock_slots['sinistra']
            host=studio.panel_dock_frame
            left_preview=studio.chrome_preview_geometry('Strumenti','dock_sinistra',0,0,(0,0),(100,40))
            left_width=int(left_preview.split('x',1)[0]);left_x=int(left_preview.split('+')[1])
            self.assertEqual(left_x+left_width,host.winfo_rootx(),
                'l’anteprima a sinistra deve stare fuori dal gruppo Video/Livelli')
            self.assertTrue(studio.dock_chrome('Strumenti','dock_sinistra',save=False))
            root.update()
            self.assertEqual(tools.winfo_manager(),'place')
            self.assertTrue(tools.winfo_ismapped())
            self.assertIsNone(studio.chrome_tab_owners['Strumenti'])
            self.assertGreater(tool_slot.winfo_width(),1)
            panes=list(studio.workspace.panes())
            self.assertLess(panes.index(str(tool_slot)),panes.index(str(studio.panel_dock_frame)))
            context_rail=str(studio.panel_context_rail)
            if context_rail in panes:
                self.assertLess(panes.index(context_rail),panes.index(str(studio.panel_dock_frame)))
            self.assertIs(tool_slot.master,studio.workspace)
            self.assertLessEqual(tools.winfo_rootx()+tools.winfo_width(),
                                 host.winfo_rootx())

            right_preview=studio.chrome_preview_geometry('Strumenti','dock_destra',0,0,(0,0),(100,40))
            right_x=int(right_preview.split('+')[1])
            right_width=int(right_preview.split('x',1)[0])
            self.assertEqual(right_x,studio.workspace.winfo_rootx()+studio.workspace.winfo_width()-right_width,
                'l’anteprima a destra deve iniziare oltre il gruppo Video/Livelli')
            drag_start=SimpleNamespace(x_root=tools.winfo_rootx()+10,
                                       y_root=tools.winfo_rooty()+10)
            drag_target=SimpleNamespace(
                x_root=host.winfo_rootx()+host.winfo_width()-28,
                y_root=studio.panel_dock_layout.winfo_rooty()+studio.panel_dock_layout.winfo_height()//2)
            studio.chrome_drag_start(drag_start,'Strumenti')
            studio.chrome_drag_motion(drag_target)
            self.assertEqual(studio.chrome_drag_state['target'],'dock_destra',
                'il bordo destro di Video/Livelli deve scegliere il dock laterale esterno')
            studio.chrome_drag_release(drag_target)
            root.update()
            self.assertEqual(studio.chrome_docks['Strumenti'],'dock_destra')
            right_slot=studio.panel_dock_slots['destra']
            panes=list(studio.workspace.panes())
            self.assertEqual(panes.index(str(right_slot)),panes.index(str(studio.panel_dock_frame))+1)
            self.assertEqual(tools.winfo_rootx(),right_x)
            self.assertGreaterEqual(tools.winfo_rootx(),
                                    host.winfo_rootx()+host.winfo_width())

            studio.apply_chrome_layout({'docks':{'Barra comandi':'alto','Strumenti':'sinistra'}},save=False)
            root.update()
            self.assertTrue(tools.winfo_ismapped())
            self.assertNotIn(str(tool_slot),studio.workspace.panes())
            self.assertFalse(tool_slot.winfo_ismapped())
            restored_panes=set(studio.workspace.panes())
            self.assertNotIn(str(studio.panel_dock_slots['sinistra']),restored_panes)
            self.assertNotIn(str(studio.panel_dock_slots['destra']),restored_panes)
            self.assertIn(str(studio.workspace_main),restored_panes)
            self.assertIn(str(studio.panel_dock_frame),restored_panes)
            self.assertLessEqual(restored_panes,{str(studio.workspace_main),
                str(studio.panel_dock_frame),str(studio.panel_context_rail)},
                'il ripristino non deve lasciare slot dock vuoti')
            self.assertTrue(command_bar.winfo_ismapped())
        finally:
            for after_id in root.tk.call('after','info'):
                try:root.after_cancel(after_id)
                except tk.TclError:pass
            root.destroy()

    def test_command_bar_can_move_around_real_tk_root_edges(self):
        try:
            root=tk.Tk()
        except tk.TclError as error:
            self.skipTest(f'Tk non disponibile: {error}')
        root.attributes('-alpha',0.0);root.geometry('800x600')
        frame=tk.Frame(root,height=36);frame.pack(fill='x')
        body=tk.Frame(root);body.pack(fill='both',expand=True)
        footer=tk.Frame(root,height=24);footer.pack(fill='x')
        root.update()
        studio=Studio.__new__(Studio)
        studio.chrome_frames={'Barra comandi':frame};studio.chrome_docks={'Barra comandi':'alto'}
        studio.chrome_tab_wrappers={'Barra comandi':object()};studio.chrome_tab_owners={'Barra comandi':None}
        studio.main_body=body;studio.footer_frame=footer
        studio.release_panel_dock_slot=lambda _name:None

        try:
            Studio.pack_chrome(studio,'Barra comandi','sinistra');root.update_idletasks()
            self.assertTrue(frame.winfo_ismapped());self.assertLess(frame.winfo_x()+frame.winfo_width(),body.winfo_x()+1)
            Studio.pack_chrome(studio,'Barra comandi','destra');root.update_idletasks()
            self.assertTrue(frame.winfo_ismapped());self.assertGreaterEqual(frame.winfo_x(),body.winfo_x()+body.winfo_width()-1)
            Studio.pack_chrome(studio,'Barra comandi','alto');root.update_idletasks()
            self.assertTrue(frame.winfo_ismapped());self.assertLess(frame.winfo_y()+frame.winfo_height(),body.winfo_y()+1)
            Studio.pack_chrome(studio,'Barra comandi','basso');root.update_idletasks()
            self.assertTrue(frame.winfo_ismapped())
            self.assertLessEqual(frame.winfo_y()+frame.winfo_height(),footer.winfo_y())
            self.assertEqual(footer.winfo_y()+footer.winfo_height(),root.winfo_height())
        finally:
            root.destroy()

    def test_saved_bottom_command_bar_layout_restores_above_footer(self):
        try:
            root=tk.Tk()
        except tk.TclError as error:
            self.skipTest(f'Tk non disponibile: {error}')
        root.attributes('-alpha',0.0);root.geometry('800x600')
        frame=tk.Frame(root,height=36);frame.pack(fill='x')
        body=tk.Frame(root);body.pack(fill='both',expand=True)
        footer=tk.Frame(root,height=24);footer.pack(fill='x')
        root.update()
        studio=Studio.__new__(Studio)
        studio.root=root;studio.chrome_frames={'Barra comandi':frame}
        studio.chrome_docks={'Barra comandi':'alto'};studio.chrome_floating={}
        studio.chrome_visibility={'Barra comandi':tk.BooleanVar(master=root,value=True)}
        studio.chrome_window_geometry={};studio.chrome_tab_wrappers={'Barra comandi':object()}
        studio.chrome_tab_owners={'Barra comandi':None};studio.main_body=body;studio.footer_frame=footer
        studio.layout_command_bar=lambda:None;studio.restoring_chrome_layout=False
        studio.panel_group_side='right';studio.dock_panel_group=lambda _side,save=False:None
        studio.show_panel_group=lambda save=False:None;studio.hide_panel_group=lambda save=False:None
        studio.detach_panel_group=lambda geometry=None,save=False:None
        studio.item_panels=object();studio.panels=object()
        studio.show_rulers=studio.ruler_snap=tk.BooleanVar(master=root,value=False)
        studio.ruler_zero_x_mode=tk.StringVar(master=root,value='sinistra')
        studio.ruler_zero_y_mode=tk.StringVar(master=root,value='alto')
        studio.ruler_zero_x_custom=studio.ruler_zero_y_custom=0.0
        studio.toggle_rulers=lambda:None;studio.toggle_ruler_snap=lambda:None

        try:
            Studio.apply_chrome_layout(studio,{'docks':{'Barra comandi':'basso'}})
            root.update_idletasks();root.update()
            self.assertTrue(frame.winfo_ismapped())
            self.assertLessEqual(frame.winfo_y()+frame.winfo_height(),footer.winfo_y())
            self.assertEqual(footer.winfo_y()+footer.winfo_height(),root.winfo_height())

            Studio.apply_chrome_layout(studio,{'docks':{'Barra comandi':'alto'}})
            root.update_idletasks();root.update()
            self.assertTrue(frame.winfo_ismapped())
            self.assertLess(frame.winfo_y()+frame.winfo_height(),body.winfo_y()+1)
        finally:
            root.destroy()

    def test_command_bar_packs_on_left_and_right(self):
        for side in ('sinistra', 'destra'):
            with self.subTest(side=side):
                studio = Studio.__new__(Studio)
                frame, body = FakeWidget(), FakeWidget()
                studio.chrome_frames = {'Barra comandi': frame}
                studio.chrome_docks = {'Barra comandi': 'alto'}
                studio.chrome_tab_wrappers = {'Barra comandi': object()}
                studio.chrome_tab_owners = {'Barra comandi': None}
                studio.main_body = body
                studio.release_panel_dock_slot = lambda _name: None

                Studio.pack_chrome(studio, 'Barra comandi', side)

                self.assertEqual(frame.pack_calls, [{'side': 'left' if side=='sinistra' else 'right',
                                                     'fill': 'y', 'before': body}])

    def test_toolbox_packs_on_top_and_bottom_in_horizontal_orientation(self):
        for side in ('alto', 'basso'):
            with self.subTest(side=side):
                studio = Studio.__new__(Studio)
                frame, workspace = FakeWidget(), FakeWidget()
                studio.chrome_frames = {'Strumenti': frame}
                studio.chrome_docks = {'Strumenti': 'sinistra'}
                studio.chrome_tab_wrappers = {'Strumenti': object()}
                studio.chrome_tab_owners = {'Strumenti': None}
                studio.workspace = workspace
                studio.set_toolbox_orientation = lambda horizontal: setattr(studio, 'horizontal', horizontal)
                studio.release_panel_dock_slot = lambda _name: None

                Studio.pack_chrome(studio, 'Strumenti', side)

                self.assertTrue(studio.horizontal)
                self.assertEqual(frame.pack_calls, [{'side': 'top' if side == 'alto' else 'bottom', 'fill': 'x'}])
                self.assertEqual(workspace.pack_calls, [{'fill': 'both', 'expand': True}])

    def test_toolbox_packs_on_left_and_right_as_a_vertical_rail(self):
        for side in ('sinistra', 'destra'):
            with self.subTest(side=side):
                studio=Studio.__new__(Studio)
                frame,workspace=FakeWidget(),FakeWidget()
                studio.chrome_frames={'Strumenti':frame}
                studio.chrome_docks={'Strumenti':'alto'}
                studio.chrome_tab_wrappers={'Strumenti':object()}
                studio.chrome_tab_owners={'Strumenti':None}
                studio.workspace=workspace
                studio.set_toolbox_orientation=lambda horizontal:setattr(studio,'horizontal',horizontal)
                studio.release_panel_dock_slot=lambda _name:None

                Studio.pack_chrome(studio,'Strumenti',side)

                self.assertFalse(studio.horizontal)
                self.assertEqual(frame.pack_calls,[{'side':'left' if side=='sinistra' else 'right','fill':'y'}])
                self.assertEqual(workspace.pack_calls,[{'fill':'both','expand':True}])

    def test_toolbox_can_dock_on_each_side_of_video_and_layers(self):
        for side in ('alto','basso','sinistra','destra'):
            with self.subTest(side=side):
                studio=Studio.__new__(Studio)
                frame,slot,workspace=FakeWidget(),FakeWidget(),object()
                studio.chrome_frames={'Strumenti':frame}
                studio.chrome_docks={'Strumenti':'sinistra'}
                studio.chrome_tab_wrappers={'Strumenti':object()}
                studio.chrome_tab_owners={'Strumenti':None}
                studio.panel_dock_slots={side:slot}
                studio.workspace=workspace
                studio.set_toolbox_orientation=lambda horizontal:setattr(studio,'horizontal',horizontal)
                studio.release_panel_dock_slot=lambda _name:None
                studio.ensure_panel_side_slot=lambda _side:slot
                studio.size_panel_dock_slot=lambda dock_side,_frame:setattr(studio,'sized_side',dock_side)

                Studio.pack_chrome(studio,'Strumenti','dock_'+side)

                self.assertEqual(frame.place_calls[0]['in_'],slot)
                self.assertEqual(frame.raise_calls,[workspace])
                self.assertEqual(studio.horizontal,side in ('alto','basso'))
                self.assertEqual(studio.sized_side,side)

    def test_toolbox_docked_beside_video_layers_is_visible_in_real_tk(self):
        try:
            root=tk.Tk()
        except tk.TclError as error:
            self.skipTest(f'Tk non disponibile: {error}')
        root.attributes('-alpha',0.0);root.geometry('800x600')
        body=ttk.Frame(root);body.pack(fill='both',expand=True)
        workspace=ttk.Panedwindow(body,orient='horizontal');workspace.pack(fill='both',expand=True)
        workspace.add(ttk.Frame(workspace),weight=3)
        host=ttk.Frame(workspace,width=280);workspace.add(host,weight=0)
        layout=ttk.Frame(host);layout.pack(fill='both',expand=True)
        layout.rowconfigure(1,weight=1);layout.columnconfigure(1,weight=1)
        slots={'alto':ttk.Frame(layout),'centro':ttk.Frame(layout),'basso':ttk.Frame(layout),
               'sinistra':ttk.Frame(workspace,width=1),'destra':ttk.Frame(workspace,width=1)}
        slots['alto'].grid(row=0,column=1,sticky='ew')
        slots['centro'].grid(row=1,column=1,sticky='nsew')
        slots['basso'].grid(row=2,column=1,sticky='ew')
        toolbox=ttk.Frame(body,width=120,height=500);ttk.Button(toolbox,text='Pennello').pack()
        studio=Studio.__new__(Studio)
        studio.root=root
        studio.chrome_frames={'Strumenti':toolbox};studio.chrome_docks={'Strumenti':'sinistra'}
        studio.chrome_tab_wrappers={'Strumenti':object()};studio.chrome_tab_owners={'Strumenti':None}
        studio.chrome_floating={};studio.chrome_window_geometry={}
        studio.chrome_visibility={'Strumenti':tk.BooleanVar(master=root,value=True)}
        studio.panel_dock_slots=slots;studio.panel_dock_layout=layout;studio.workspace=workspace
        studio.panel_dock_frame=host;studio.panel_group_floating=False;studio.panel_group_side='right'
        studio.set_toolbox_orientation=lambda _horizontal:None
        studio.chrome_layout_save_after=None;studio.restoring_chrome_layout=False
        studio.status=SimpleNamespace(set=lambda _message:None)
        studio.dock_panel_group=lambda _side,save=False:None
        studio.show_panel_group=lambda save=False:None
        studio.hide_panel_group=lambda save=False:None
        studio.detach_panel_group=lambda geometry=None,save=False:None
        studio.item_panels=object();studio.panels=object()
        studio.show_rulers=tk.BooleanVar(master=root,value=False)
        studio.ruler_snap=tk.BooleanVar(master=root,value=False)
        studio.ruler_zero_x_mode=tk.StringVar(master=root,value='sinistra')
        studio.ruler_zero_y_mode=tk.StringVar(master=root,value='alto')
        studio.ruler_zero_x_custom=studio.ruler_zero_y_custom=0.0
        studio.toggle_rulers=lambda:None;studio.toggle_ruler_snap=lambda:None

        try:
            Studio.apply_chrome_layout(studio,{'docks':{'Strumenti':'dock_sinistra'}})
            root.update_idletasks();root.update()
            self.assertTrue(toolbox.winfo_ismapped())
            self.assertGreater(toolbox.winfo_width(),0)
            self.assertGreater(slots['sinistra'].winfo_width(),0)
            panes=list(workspace.panes())
            self.assertEqual(panes.index(str(slots['sinistra']))+1,panes.index(str(host)))
            self.assertLessEqual(toolbox.winfo_rootx()+toolbox.winfo_width(),host.winfo_rootx())
            self.assertIs(slots['sinistra'].master,workspace)

            Studio.apply_chrome_layout(studio,{'docks':{'Strumenti':'dock_destra'}})
            root.update_idletasks();root.update()
            self.assertNotIn(str(slots['sinistra']),workspace.panes())
            self.assertGreater(slots['destra'].winfo_width(),0)
            panes=list(workspace.panes())
            self.assertEqual(panes.index(str(slots['destra'])),panes.index(str(host))+1)
            self.assertGreaterEqual(toolbox.winfo_rootx(),host.winfo_rootx()+host.winfo_width())

            Studio.apply_chrome_layout(studio,{
                'docks':{'Barra comandi':'alto','Strumenti':'sinistra'},
                'floating':{},'hidden':[],'panel_group_side':'right',
                'panel_group_floating':False,'panel_group_hidden':False,
                'rulers':False,'ruler_snap':False,
            })
            root.update_idletasks();root.update()
            self.assertNotIn(str(slots['destra']),workspace.panes())
            self.assertNotIn(str(slots['destra']),workspace.panes())
            self.assertEqual(toolbox.winfo_manager(),'pack')
            self.assertTrue(toolbox.winfo_ismapped())
            self.assertLess(toolbox.winfo_rootx(),workspace.winfo_rootx())

            Studio.apply_chrome_layout(studio,{'docks':{'Strumenti':'sinistra'}})
            root.update_idletasks();root.update()
            self.assertNotIn(str(slots['destra']),workspace.panes())
            self.assertEqual(toolbox.winfo_manager(),'pack')
            self.assertTrue(toolbox.winfo_ismapped())

            Studio.apply_chrome_layout(studio,{'docks':{'Strumenti':'destra'}})
            root.update_idletasks();root.update()
            self.assertEqual(toolbox.winfo_manager(),'pack')
            self.assertTrue(toolbox.winfo_ismapped())
            self.assertGreaterEqual(toolbox.winfo_rootx(),workspace.winfo_rootx()+workspace.winfo_width())

            Studio.apply_chrome_layout(studio,{'docks':{'Strumenti':'sinistra'}})
            root.update_idletasks();root.update()
            self.assertEqual(toolbox.winfo_manager(),'pack')
            self.assertTrue(toolbox.winfo_ismapped())
        finally:
            root.destroy()

    def test_requested_toolbar_positions_remain_visible_in_real_tk(self):
        """Exercise the requested sides and top/bottom moves with real Tk geometry."""
        try:
            root=tk.Tk()
        except tk.TclError as error:
            self.skipTest(f'Tk non disponibile: {error}')
        root.attributes('-alpha',0.0);root.geometry('1000x700')
        command_bar=ttk.Frame(root,height=36);ttk.Button(command_bar,text='Apri').pack(side='left')
        command_bar.pack(fill='x')
        body=ttk.Frame(root);body.pack(fill='both',expand=True)
        workspace=ttk.Panedwindow(body,orient='horizontal');workspace.pack(fill='both',expand=True)
        workspace.add(ttk.Frame(workspace),weight=3)
        host=ttk.Frame(workspace,width=300);workspace.add(host,weight=0)
        layout=ttk.Frame(host);layout.pack(fill='both',expand=True)
        layout.rowconfigure(1,weight=1);layout.columnconfigure(1,weight=1)
        slots={'alto':ttk.Frame(layout),'centro':ttk.Frame(layout),'basso':ttk.Frame(layout),
               'sinistra':ttk.Frame(workspace,width=1),'destra':ttk.Frame(workspace,width=1)}
        slots['alto'].grid(row=0,column=1,sticky='ew')
        slots['centro'].grid(row=1,column=1,sticky='nsew')
        slots['basso'].grid(row=2,column=1,sticky='ew')
        ttk.Frame(slots['centro'],width=260,height=500).pack(fill='both',expand=True)
        toolbox=ttk.Frame(body,width=100,height=500);ttk.Button(toolbox,text='Pennello').pack()
        footer=ttk.Frame(root,height=24);footer.pack(fill='x')
        studio=Studio.__new__(Studio)
        studio.root=root;studio.main_body=body;studio.workspace=workspace;studio.footer_frame=footer
        studio.chrome_frames={'Barra comandi':command_bar,'Strumenti':toolbox}
        studio.chrome_docks={'Barra comandi':'alto','Strumenti':'sinistra'}
        studio.chrome_tab_wrappers={name:object() for name in studio.chrome_frames}
        studio.chrome_tab_owners={name:None for name in studio.chrome_frames}
        studio.chrome_floating={};studio.chrome_window_geometry={}
        studio.chrome_visibility={name:tk.BooleanVar(master=root,value=True) for name in studio.chrome_frames}
        studio.panel_dock_slots=slots;studio.panel_dock_layout=layout
        studio.panel_dock_frame=host;studio.panel_group_floating=False;studio.panel_group_side='right'
        studio.set_toolbox_orientation=lambda horizontal:setattr(studio,'toolbox_horizontal',horizontal)
        studio.release_panel_dock_slot=lambda name:Studio.release_panel_dock_slot(studio,name)
        studio.size_panel_dock_slot=lambda side,frame:Studio.size_panel_dock_slot(studio,side,frame)
        studio.layout_command_bar=lambda:None;studio.save_chrome_layout=lambda:None
        studio.status=SimpleNamespace(set=lambda _message:None)
        studio.panel_group_is_available_for_docking=lambda:True
        studio.panel_drop_target=lambda _x,_y:None
        studio.chrome_preview_geometry=lambda *_args:'200x80+0+0'
        studio.show_chrome_drag_preview=lambda *_args:None
        studio.hide_chrome_drag_preview=lambda:None

        try:
            # Verify the actual press/move/release path, not just the menu action.
            root.update_idletasks();root.update()
            start=SimpleNamespace(x_root=command_bar.winfo_rootx()+10,
                                  y_root=command_bar.winfo_rooty()+10)
            target=SimpleNamespace(x_root=root.winfo_rootx()+2,
                                   y_root=root.winfo_rooty()+root.winfo_height()//2)
            Studio.chrome_drag_start(studio,start,'Barra comandi')
            Studio.chrome_drag_motion(studio,target)
            self.assertEqual(studio.chrome_drag_state['target'],'sinistra')
            Studio.chrome_drag_release(studio,target)
            root.update_idletasks();root.update()
            self.assertEqual(studio.chrome_docks['Barra comandi'],'sinistra')
            self.assertTrue(command_bar.winfo_ismapped())
            self.assertLess(command_bar.winfo_rootx(),body.winfo_rootx())

            start=SimpleNamespace(x_root=toolbox.winfo_rootx()+10,
                                  y_root=toolbox.winfo_rooty()+10)
            target=SimpleNamespace(x_root=layout.winfo_rootx()+4,
                                   y_root=layout.winfo_rooty()+layout.winfo_height()//2)
            Studio.chrome_drag_start(studio,start,'Strumenti')
            Studio.chrome_drag_motion(studio,target)
            self.assertEqual(studio.chrome_drag_state['target'],'dock_sinistra',
                msg=f'layout={layout.winfo_rootx(),layout.winfo_rooty(),layout.winfo_width(),layout.winfo_height()} '
                    f'root={root.winfo_rootx(),root.winfo_rooty(),root.winfo_width(),root.winfo_height()}')
            Studio.chrome_drag_release(studio,target)
            root.update_idletasks();root.update()
            self.assertEqual(studio.chrome_docks['Strumenti'],'dock_sinistra')
            self.assertTrue(toolbox.winfo_ismapped())
            self.assertTrue(Studio.dock_chrome(studio,'Strumenti','basso',save=False))

            # The command bar can use the window sides and each Video/Layers edge.
            for location in ('sinistra','destra','dock_alto','dock_basso',
                             'dock_sinistra','dock_destra'):
                with self.subTest(name='Barra comandi',location=location):
                    self.assertTrue(Studio.dock_chrome(studio,'Barra comandi',location,save=False))
                    root.update_idletasks();root.update()
                    self.assertTrue(command_bar.winfo_ismapped())
                    self.assertGreater(command_bar.winfo_width(),0)
                    if location.startswith('dock_'):
                        self.assertEqual(command_bar.winfo_manager(),'place')
                        self.assertTrue(slots[location.removeprefix('dock_')].winfo_ismapped())
                    else:
                        self.assertEqual(command_bar.winfo_manager(),'pack')
                        if location=='sinistra':
                            self.assertLess(command_bar.winfo_rootx(),body.winfo_rootx())
                        elif location=='destra':
                            self.assertGreaterEqual(command_bar.winfo_rootx(),
                                body.winfo_rootx()+body.winfo_width())

            self.assertTrue(Studio.dock_chrome(studio,'Barra comandi','alto',save=False))

            # The toolbox can move to the editor's top/bottom and dock outside panels.
            for location in ('alto','basso','dock_alto','dock_basso',
                             'dock_sinistra','dock_destra'):
                with self.subTest(name='Strumenti',location=location):
                    self.assertTrue(Studio.dock_chrome(studio,'Strumenti',location,save=False))
                    root.update_idletasks();root.update()
                    self.assertTrue(toolbox.winfo_ismapped())
                    self.assertGreater(toolbox.winfo_width(),0)
                    if location.startswith('dock_'):
                        self.assertEqual(toolbox.winfo_manager(),'place')
                        self.assertTrue(slots[location.removeprefix('dock_')].winfo_ismapped())
                    else:
                        self.assertEqual(toolbox.winfo_manager(),'pack')
                        self.assertTrue(studio.toolbox_horizontal)
                        if location=='alto':
                            self.assertLess(toolbox.winfo_rooty(),workspace.winfo_rooty())
                        else:
                            self.assertGreater(toolbox.winfo_rooty(),workspace.winfo_rooty())

            def drop_point(location):
                root.update_idletasks();root.update()
                rx,ry,rw,rh=(root.winfo_rootx(),root.winfo_rooty(),
                             root.winfo_width(),root.winfo_height())
                if location in ('alto','basso','sinistra','destra'):
                    points={'alto':(rx+rw//2,ry+2),'basso':(rx+rw//2,ry+rh-2),
                            'sinistra':(rx+2,ry+rh//2),'destra':(rx+rw-2,ry+rh//2)}
                    return points[location]
                hx,hy,hw,hh=(layout.winfo_rootx(),layout.winfo_rooty(),
                             layout.winfo_width(),layout.winfo_height())
                points={'dock_alto':(hx+hw//2,hy+3),
                        # Stay outside the window's outer-edge priority lane.
                        'dock_basso':(hx+hw//2,hy+hh-25),
                        'dock_sinistra':(hx+4,hy+hh//2),
                        'dock_destra':(hx+hw-40,hy+hh//2)}
                return points[location]

            def drag_to(name,location):
                other='Strumenti' if name=='Barra comandi' else 'Barra comandi'
                if location.startswith('dock_'):
                    # Keep the shared panel slot free for the toolbar under test.
                    self.assertTrue(Studio.dock_chrome(studio,other,'alto',save=False))
                root.update_idletasks();root.update()
                frame=studio.chrome_frames[name]
                start=SimpleNamespace(x_root=frame.winfo_rootx()+10,
                                      y_root=frame.winfo_rooty()+10)
                x,y=drop_point(location)
                target=SimpleNamespace(x_root=x,y_root=y)
                Studio.chrome_drag_start(studio,start,name)
                Studio.chrome_drag_motion(studio,target)
                self.assertEqual(studio.chrome_drag_state['target'],location,
                    msg=f'root={(root.winfo_rootx(),root.winfo_rooty(),root.winfo_width(),root.winfo_height())} '
                        f'layout={(layout.winfo_rootx(),layout.winfo_rooty(),layout.winfo_width(),layout.winfo_height())} '
                        f'point={(x,y)}')
                Studio.chrome_drag_release(studio,target)
                root.update_idletasks();root.update()
                self.assertEqual(studio.chrome_docks[name],location)
                self.assertTrue(frame.winfo_ismapped())
                self.assertGreater(frame.winfo_width(),0)

            # Both bars use the same mouse-driven destinations. In particular,
            # the command bar can move to either window side and the toolbox
            # can move above/below the editor or alongside Video/Layers.
            for name in ('Barra comandi','Strumenti'):
                for location in ('alto','basso','sinistra','destra',
                                 'dock_alto','dock_basso','dock_sinistra','dock_destra'):
                    with self.subTest(drag=name,location=location):
                        drag_to(name,location)
        finally:
            root.destroy()


if __name__ == '__main__':
    unittest.main()
