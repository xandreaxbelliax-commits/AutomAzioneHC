import unittest

from panel_layout import (normalize_window_geometry, panel_insertion_index, move_panel_group,
                          normalize_panel_layout, prepare_startup_panel_layout)


class PanelLayoutTests(unittest.TestCase):
    def test_geometry_is_clamped_to_visible_screen(self):
        self.assertEqual(normalize_window_geometry('900x700+1200+900', 1000, 800), '900x700+100+100')

    def test_invalid_geometry_uses_visible_default(self):
        self.assertEqual(normalize_window_geometry('nonsense', 1000, 800), '420x520+60+60')

    def test_restore_position_counts_only_visible_panels_before_target(self):
        order = ['IA', 'Selezione', 'Proprietà', 'Automazioni']
        visible = {'IA', 'Proprietà', 'Automazioni'}
        self.assertEqual(panel_insertion_index(order, 'Proprietà', visible), 1)

    def test_move_panel_between_docks_updates_both_orders_once(self):
        orders={'items':['Livelli','Video'],'tools':['IA','Proprietà']}
        groups={'Livelli':'items','Video':'items','IA':'tools','Proprietà':'tools'}
        moved_orders,moved_groups=move_panel_group(orders,groups,'Proprietà','items')
        self.assertEqual(moved_orders,{'items':['Livelli','Video','Proprietà'],'tools':['IA']})
        self.assertEqual(moved_groups['Proprietà'],'items')
        self.assertEqual(orders['tools'],['IA','Proprietà'])

    def test_moving_to_current_group_does_not_duplicate(self):
        orders={'items':['Livelli'],'tools':['IA']}
        groups={'Livelli':'items','IA':'tools'}
        moved_orders,moved_groups=move_panel_group(orders,groups,'IA','tools')
        self.assertEqual(moved_orders,orders)
        self.assertEqual(moved_groups,groups)

    def test_workspace_layout_supports_a_context_dock_and_remembers_tab_moves(self):
        normalized=normalize_panel_layout({
            'groups':{'Strumento':'context','Stili':'tools'},
            'order':{'context':['Strumento'],'tools':['Stili']}},
            ['Strumento','Stili'],{'Strumento':'context','Stili':'tools'},1920,1080)
        self.assertEqual(normalized['groups'],{'Strumento':'context','Stili':'tools'})
        self.assertEqual(normalized['order'],{
            'items':[],'tools':['Stili'],'context':['Strumento']})
        moved_orders,moved_groups=move_panel_group(
            normalized['order'],normalized['groups'],'Strumento','tools')
        self.assertEqual(moved_orders['context'],[])
        self.assertEqual(moved_orders['tools'],['Stili','Strumento'])
        self.assertEqual(moved_groups['Strumento'],'tools')

    def test_legacy_layout_migrates_only_tool_options_to_context_dock(self):
        normalized=normalize_panel_layout({
            'groups':{'Strumento':'tools','Selezione':'tools','Stili':'tools'},
            'order':{'tools':['Strumento','Stili','Selezione']}},
            ['Strumento','Selezione','Stili'],
            {'Strumento':'context','Selezione':'context','Stili':'tools'},1920,1080)
        self.assertEqual(normalized['groups'],{
            'Strumento':'context','Selezione':'tools','Stili':'tools'})
        self.assertEqual(normalized['order'],{
            'items':[],'tools':['Stili','Selezione'],'context':['Strumento']})

    def test_legacy_floating_tool_migrates_to_context_dock(self):
        normalized=normalize_panel_layout({
            'groups':{'Strumento':'tools','Selezione':'context','Stili':'tools'},
            'order':{'tools':['Strumento','Stili'],'context':['Selezione']},
            'floating':{'Strumento':'420x520+487+107','Stili':'300x400+10+10'},
            'geometry':{'Strumento':'420x520+487+107','Stili':'300x400+10+10'}},
            ['Strumento','Selezione','Stili'],
            {'Strumento':'context','Selezione':'tools','Stili':'tools'},1920,1080)
        self.assertEqual(normalized['groups'],{
            'Strumento':'context','Selezione':'tools','Stili':'tools'})
        self.assertEqual(normalized['order'],{
            'items':[],'tools':['Stili','Selezione'],'context':['Strumento']})
        self.assertEqual(normalized['floating'],{'Stili':'320x400+10+10'})
        self.assertEqual(normalized['geometry'],{'Stili':'320x400+10+10'})

    def test_latest_layout_preserves_user_dragged_tool_tab(self):
        normalized=normalize_panel_layout({
            'version':3,
            'groups':{'Strumento':'tools','Selezione':'context','Stili':'tools'},
            'order':{'tools':['Stili','Strumento'],'context':['Selezione']}},
            ['Strumento','Selezione','Stili'],
            {'Strumento':'context','Selezione':'tools','Stili':'tools'},1920,1080)
        self.assertEqual(normalized['groups'],{
            'Strumento':'tools','Selezione':'context','Stili':'tools'})
        self.assertEqual(normalized['order'],{
            'items':[],'tools':['Stili','Strumento'],'context':['Selezione']})

    def test_workspace_layout_filters_unknown_panels_and_preserves_saved_order(self):
        panels=['Livelli','Video','IA','Proprietà','Selezione']
        defaults={'Livelli':'items','Video':'items','IA':'tools','Proprietà':'tools','Selezione':'tools'}
        saved={'version':2,
               'order':{'items':['Video','sconosciuto'],'tools':['Proprietà','IA']},
               'groups':{'Video':'tools','IA':'inesistente'},
               'hidden':['IA','sconosciuto','IA'],
               'floating':{'Proprietà':'900x700+1200+900','sconosciuto':'bad'}}
        normalized=normalize_panel_layout(saved,panels,defaults,1000,800)
        self.assertEqual(normalized['groups'],{'Livelli':'items','Video':'tools','IA':'tools',
                                               'Proprietà':'tools','Selezione':'tools'})
        self.assertEqual(normalized['order'],{'items':['Livelli'],'tools':['Proprietà','IA','Video','Selezione']})
        self.assertEqual(normalized['hidden'],['IA'])
        self.assertEqual(normalized['floating'],{'Proprietà':'900x700+100+100'})

    def test_workspace_layout_ignores_non_mapping_data(self):
        normalized=normalize_panel_layout(None,['Livelli','IA'],
            {'Livelli':'items','IA':'tools'},1000,800)
        self.assertEqual(normalized['order'],{'items':['Livelli'],'tools':['IA']})
        self.assertEqual(normalized['hidden'],[])
        self.assertEqual(normalized['floating'],{})

    def test_hidden_floating_panel_keeps_its_saved_position(self):
        normalized=normalize_panel_layout({
            'version':3,
            'hidden':['Strumento'],
            'floating':{'Strumento':'420x520+487+107'}},
            ['Strumento'],{'Strumento':'tools'},1920,1080)
        self.assertEqual(normalized['hidden'],['Strumento'])
        self.assertEqual(normalized['floating'],{'Strumento':'420x520+487+107'})

    def test_saved_panel_geometry_is_restored_even_when_panel_is_docked(self):
        normalized=normalize_panel_layout({
            'version':3,
            'geometry':{'Strumento':'420x520+484+108','sconosciuto':'bad'}},
            ['Strumento'],{'Strumento':'tools'},1920,1080)
        self.assertEqual(normalized['geometry'],{'Strumento':'420x520+484+108'})

    def test_startup_collapses_context_palettes_to_their_icon_and_preserves_layout(self):
        layout={'version':5,
                'groups':{'Strumento':'context','Storia':'context','IA':'tools'},
                'order':{'context':['Strumento','Storia'],'tools':['IA']},
                'hidden':['Strumento','Storia'],
                'context_visible_panels':[],
                'geometry':{'Strumento':'420x520+300+100','Storia':'360x500+720+100'}}
        startup=prepare_startup_panel_layout(
            layout,['Strumento','Storia','IA'],
            {'Strumento':'context','Storia':'context','IA':'tools'},1920,1080)

        self.assertEqual(startup['groups'],layout['groups'])
        self.assertEqual(startup['order'],{'items':[],'tools':['IA'],'context':['Strumento','Storia']})
        self.assertEqual(startup['hidden'],[])
        self.assertEqual(startup['context_visible_panels'],[])
        self.assertEqual(startup['collapsed'],[])
        self.assertEqual(startup['geometry'],layout['geometry'])
        self.assertFalse(startup['context_visible'])

    def test_startup_restores_both_launchers_even_after_docking_elsewhere(self):
        layout={'version':5,'groups':{'Strumento':'tools','Storia':'items','IA':'tools'},
                'order':{'tools':['Strumento','IA'],'items':['Storia']},
                'hidden':['Strumento'],'context_visible_panels':[]}
        startup=prepare_startup_panel_layout(
            layout,['Strumento','Storia','IA'],
            {'Strumento':'context','Storia':'context','IA':'tools'},1920,1080)

        self.assertEqual(startup['order'],{'tools':['IA'],'items':[],'context':['Strumento','Storia']})
        self.assertEqual(startup['hidden'],[])
        self.assertEqual(startup['collapsed'],[])


if __name__ == '__main__':
    unittest.main()
