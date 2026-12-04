# -*- coding: utf-8 -*-
"""同じ確定を2つの道で受けた時に、打ったキーの記録を消さない（2026-12-01 13:18Z うにさん・AI レポートの指摘・
CN_KEEP_KEYED_COMMIT）。
1つの確定は、Windows からの知らせ（キーつき・input_intake._drain_with_core → doc.remember(..., strokes, shifts)）と、
定期的な確認（キー無し・input_intake._remember_ime_pair → analysis_work_app.remember → doc.remember(...)）の両方から
届くことがある。キーつきで覚えた後に、同じ範囲・同じ字・同じ読みをキー無しで覚え直すと、キーの無い記録に置き換わっていた。
・キーつき → キー無し（同じ範囲・字・読み）: キーつきのまま（修飾キー・時刻の項目も残る）
・キー無し → キーつき: キーつきになる（前から）
・読みが違えば、届いた方の読み（IME の読み）を採る（今の決まりのまま）
・範囲が違えば今まで通り重なる方を置き換える
CN_KEEP_KEYED_COMMIT=0 で前の形（キー無しで上書き）。"""
import os
import unittest
from unittest import mock

from analysis_work import Document

TEXT = 'あしたは会議です'
START, END, SURFACE, READING = 4, 6, '会議', 'かいぎ'
STROKES = (('t', 100, 0), ('i', 180, 0))        # （キー, 押した時刻, 修飾キー）の形
SHIFTS = ((90, 120),)


def doc():
    d = Document('owner', TEXT)
    return d


class KeepKeyed(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_KEEP_KEYED_COMMIT': ''})
        p.start()
        self.addCleanup(p.stop)

    def one(self, d):
        self.assertEqual(len(d.occurrences), 1)
        return d.occurrences[0]

    def test_event_then_poll_keeps_keys(self):
        d = doc()
        self.assertTrue(d.remember(START, END, SURFACE, READING, STROKES, SHIFTS))      # 知らせ（キーつき）
        d.remember(START, END, SURFACE, READING)                                        # 定期の確認（キー無し）
        o = self.one(d)
        self.assertEqual(o.strokes, STROKES)
        self.assertEqual(o.shifts, SHIFTS)
        self.assertEqual(o.reading, READING)

    def test_poll_then_event_gets_keys(self):
        d = doc()
        d.remember(START, END, SURFACE, READING)
        self.assertTrue(d.remember(START, END, SURFACE, READING, STROKES, SHIFTS))
        self.assertEqual(self.one(d).strokes, STROKES)

    def test_other_reading_takes_the_new_one(self):
        d = doc()
        d.remember(START, END, SURFACE, READING, STROKES, SHIFTS)
        self.assertTrue(d.remember(START, END, SURFACE, 'かいき'))
        o = self.one(d)
        self.assertEqual(o.reading, 'かいき')
        self.assertEqual(o.strokes, ())

    def test_other_range_replaces_as_before(self):
        d = doc()
        d.remember(START, END, SURFACE, READING, STROKES, SHIFTS)
        self.assertTrue(d.remember(START, END + 2, '会議です', 'かいぎです'))
        o = self.one(d)
        self.assertEqual(o.surface, '会議です')

    def test_generation_not_moved_when_kept(self):
        d = doc()
        d.remember(START, END, SURFACE, READING, STROKES, SHIFTS)
        g = d.generation
        self.assertFalse(d.remember(START, END, SURFACE, READING))     # 変わらない（解き直しを起こさない）
        self.assertEqual(d.generation, g)

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_KEEP_KEYED_COMMIT': '0'}):
            d = doc()
            d.remember(START, END, SURFACE, READING, STROKES, SHIFTS)
            d.remember(START, END, SURFACE, READING)
            self.assertEqual(self.one(d).strokes, ())


if __name__ == '__main__':
    unittest.main()
