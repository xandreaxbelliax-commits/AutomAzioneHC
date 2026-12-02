import unittest

from panel_layout import (normalize_window_geometry, panel_insertion_index, move_panel_group,
                          normalize_panel_layout)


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

    def test_workspace_layout_filters_unknown_panels_and_preserves_saved_order(self):
        panels=['Livelli','Video','IA','Proprietà','Selezione']
        defaults={'Livelli':'items','Video':'items','IA':'tools','Proprietà':'tools','Selezione':'tools'}
        saved={'order':{'items':['Video','sconosciuto'],'tools':['Proprietà','IA']},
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


if __name__ == '__main__':
    unittest.main()
