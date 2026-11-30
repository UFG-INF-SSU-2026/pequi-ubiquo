import unittest

from tower_stt.incremental import Word, advance


class IncrementalTests(unittest.TestCase):
    def test_keeps_revised_suffix_tentative_until_agreement_or_cut(self):
        first = (Word(0, 1200, " Vamos"), Word(16000, 27000, " prever"))
        second = (Word(0, 1200, " Vamos"), Word(16200, 30000, " revisar"))
        self.assertEqual(advance(0, (), first, 32000), ((), first, 0))
        stable, remaining, cursor = advance(0, first, second, 48000)
        self.assertEqual((stable, remaining, cursor), (second[:1], second[1:], 1200))
        self.assertEqual(advance(cursor, (), remaining, 50000, sealed=True), (remaining, (), 50000))

    def test_leaves_the_recent_tail_open_and_confirms_silence_before_advancing(self):
        word = Word(30000, 31300, " fim")
        self.assertEqual(advance(0, (word,), (word,), 32000), ((), (word,), 0))
        self.assertEqual(advance(0, None, (), 32000), ((), (), 0))
        self.assertEqual(advance(0, (), (), 48000, previous_end=32000), ((), (), 24000))
