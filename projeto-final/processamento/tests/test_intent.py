import unittest

from tower_intent.rules import classify, resolve


class VoiceRulesTests(unittest.TestCase):
    def test_wakeup_requires_a_single_explicit_command(self):
        cases = {
            "Tower, passe a palavra para Maria Eduarda Costa.": ("HANDOFF", "maria eduarda costa"),
            "Táuer, devolva a palavra ao coordenador.": ("RETURN_TO_COORDINATOR", ""),
            "Tower, encerrar minha fala.": ("RELEASE_TURN", ""),
            "Tower, encerre a reunião.": ("END", ""),
            "Estou encerrando.": ("NONE", ""),
            "Tower, estou encerrando.": ("NONE", ""),
            "Tower, não encerre a reunião.": ("NONE", ""),
            "Não diga Tower, encerre a reunião.": ("NONE", ""),
            "Tower, passe a palavra para Ana Lima e encerre a reunião.": ("NONE", ""),
            "No roteiro: ‘Tower, encerre a reunião’.": ("NONE", ""),
            "Tower, passe a palavra para Ana Costa, Tower, encerre a reunião.": ("NONE", ""),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(classify(text), expected)

    def test_checks_all_compatible_profiles_before_eligibility(self):
        people = [
            ("a", "Maria Eduarda", "Oliveira Costa"),
            ("b", "Maria Fernanda", "de Oliveira Lima"),
        ]
        cases = {
            "Maria Eduarda Costa": ("UNIQUE", ["a"]),
            "Maria Costa": ("GIVEN_NAME_REQUIRED", ["a"]),
            "Maria Eduarda": ("SURNAME_REQUIRED", ["a"]),
            "Maria Fernanda de": ("SURNAME_REQUIRED", ["b"]),
            "Maria Oliveira": ("AMBIGUOUS", ["a", "b"]),
            "Maria": ("AMBIGUOUS", ["a", "b"]),
            "Marina Costa": ("NOT_FOUND", []),
            "Maria Eduarda da Costa": ("NOT_FOUND", []),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(resolve(text, people), expected)
        self.assertEqual(resolve("maria eduarda costa", people + [("c", "Maria Eduarda", "Costa")]),
                         ("AMBIGUOUS", ["a", "c"]))

    def test_language_model_can_only_confirm_the_same_explicit_name(self):
        sentence = "Tower, gostaria de passar a palavra para Ana Costa."
        self.assertEqual(classify(sentence), ("NONE", ""))
        self.assertEqual(classify(sentence, lambda command: ("HANDOFF", "Ana Costa")), ("HANDOFF", "ana costa"))
        self.assertEqual(classify(sentence, lambda command: ("HANDOFF", "Bia Lima")), ("NONE", ""))
        self.assertEqual(classify("Tower, estou encerrando.", lambda command: ("END", "")), ("NONE", ""))
