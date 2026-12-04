# -*- coding: utf-8 -*-
"""数字を含む IME の確定を、数字の所で切って読みの控えに渡す（2026-11-25 補正担当の決定・commit_digits・CN_COMMIT_SPLIT_DIGITS）。
本体の読みの控え（analysis_work.Document.remember）は読みがかなだけの確定しか受け取らず、数字を含む確定は丸ごと捨てられていた。
・5分ほどの・3日・2024年・全角数字が、数字の前後の所に切られて控えに入る
・表記と読みで数字の並びが合わない時は捨てる（今までどおり）
・打鍵は数字のキーを除いて所ごとに分かれる
・=0 で前の形
作った確定だけ（本物の IME は使わない）。"""
import os
import unittest
from unittest import mock

import commit_digits as C
from analysis_work import Document


def occ(doc):
    return [(o.start, o.end, o.surface, o.reading) for o in doc.occurrences]


class Pieces(unittest.TestCase):
    def test_pieces(self):
        self.assertEqual(C.pieces('5分ほどの', '5ふんほどの'), [(1, '分ほどの', 'ふんほどの')])
        self.assertEqual(C.pieces('3日', '3にち'), [(1, '日', 'にち')])
        self.assertEqual(C.pieces('2024年', '2024ねん'), [(4, '年', 'ねん')])
        self.assertEqual(C.pieces('５分', '5ふん'), [(1, '分', 'ふん')])               # 全角と半角は同じ値
        self.assertEqual(C.pieces('3日から5日', '3かから5か'), [(1, '日から', 'かから'), (5, '日', 'か')])

    def test_mismatch_is_dropped(self):
        self.assertIsNone(C.pieces('5分', '6ふん'))                                  # 値が違う
        self.assertIsNone(C.pieces('5分3日', '5ふん'))                                # 数字の並びの数が違う
        self.assertIsNone(C.pieces('分5', 'ふん'))
        self.assertIsNone(C.pieces('会議', 'かいぎ'))                                  # 数字の無い確定は切らない


class Remember(unittest.TestCase):
    def test_commits_with_digits_enter_the_doc(self):
        cases = [('歩いて5分ほどの所', 3, '5分ほどの', '5ﾌﾝﾎﾄﾞﾉ', [(4, 8, '分ほどの', 'ふんほどの')]),
                 ('3日の予定', 0, '3日', '3ﾆﾁ', [(1, 2, '日', 'にち')]),
                 ('2024年の売上', 0, '2024年', '2024ﾈﾝ', [(4, 5, '年', 'ねん')]),
                 ('５分待つ', 0, '５分', '５ﾌﾝ', [(1, 2, '分', 'ふん')])]
        for text, start, surface, reading, want in cases:
            doc = Document(None, text)
            self.assertFalse(doc.remember(start, start + len(surface), surface, reading))   # 本体の形では入らない
            kept, parts = C.remember(doc, start, start + len(surface), surface, reading)
            self.assertTrue(kept, surface)
            self.assertEqual(occ(doc), want, surface)

    def test_mismatch_is_not_kept(self):
        doc = Document(None, '5分待つ')
        self.assertEqual(C.remember(doc, 0, 2, '5分', '6ﾌﾝ'), (False, 0))
        self.assertEqual(occ(doc), [])

    def test_strokes_split_per_piece(self):
        doc = Document(None, '1個2枚です')
        strokes = [('1', 1.0), ('k', 2.0), ('o', 3.0), ('2', 4.0), ('m', 5.0), ('a', 6.0), ('i', 7.0)]
        kept, parts = C.remember(doc, 0, 4, '1個2枚', '1こ2まい', strokes, (), 'romaji', None)
        self.assertEqual((kept, parts), (True, 2))
        keys = {o.surface: [k for k, _t in o.strokes] for o in doc.occurrences}
        self.assertEqual(keys, {'個': ['k', 'o'], '枚': ['m', 'a', 'i']})            # 数字のキーは含めない

    def test_plain_commits_unchanged(self):
        doc = Document(None, '会議の資料')
        self.assertEqual(C.remember(doc, 0, 2, '会議', 'ｶｲｷﾞ'), (True, 0))           # 今までどおり
        self.assertEqual(occ(doc), [(0, 2, '会議', 'かいぎ')])

    def test_switch_back(self):
        doc = Document(None, '5分待つ')
        with mock.patch.dict(os.environ, {'CN_COMMIT_SPLIT_DIGITS': '0'}):
            self.assertEqual(C.remember(doc, 0, 2, '5分', '5ﾌﾝ'), (False, 0))
        self.assertEqual(occ(doc), [])


if __name__ == '__main__':
    unittest.main()
