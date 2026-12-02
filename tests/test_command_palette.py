import unittest

from command_palette import filter_commands


class CommandPaletteFilterTests(unittest.TestCase):
    def setUp(self):
        self.commands = [
            {"category": "Livelli", "label": "Unisci visibili", "keywords": "fusione"},
            {"category": "Selezione", "label": "Intervallo colori…", "keywords": "colore"},
            {"category": "Immagine", "label": "Luminosità e contrasto", "keywords": "regolazioni"},
        ]

    def test_search_ignores_accents_and_case(self):
        result = filter_commands(self.commands, "luminosita contrasto")
        self.assertEqual([item["label"] for item in result], ["Luminosità e contrasto"])

    def test_terms_can_match_category_and_label(self):
        result = filter_commands(self.commands, "selezione intervallo")
        self.assertEqual([item["label"] for item in result], ["Intervallo colori…"])

    def test_empty_query_returns_commands_in_original_order(self):
        self.assertEqual(filter_commands(self.commands, "  "), self.commands)


if __name__ == "__main__":
    unittest.main()
