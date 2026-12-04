# -*- coding: utf-8 -*-
"""紫の1字を余分に打った形（所ごと抜いた行）も候補にする（odd_respell._drop_candidate・2026-11-01 B）。作った例だけ。"""
import unittest
import odd_respell as O


class DropCandidateTests(unittest.TestCase):
    def test_one_kana_next_to_neighbour_key(self):
        # ち は前の た のキーの隣。2026-11-26 作った行を変えた（前は 本を読み終わった地 の行の終わりの 地）。理由: うにさん
        # 11-16「行の終わりの1字は抜かない」（odd_respell._drop_candidate の CN_DROP_LINE_END）の方が新しい（補正担当 11-26）。
        # 元の主旨（隣のキーの余分な1字を抜く）は、後ろに語が続く行で確かめる
        line = '本を読み終わった地あとで返す。'
        got = O._drop_candidate(line, 8, 9, ['ち'])
        self.assertIsNotNone(got)
        self.assertEqual(got[1], '本を読み終わったあとで返す。')
        self.assertEqual(got[2], '')

    def test_line_end_kana_is_not_dropped(self):
        # 行の終わりの1字は抜かない（うにさん 11-16・CN_DROP_LINE_END）。前の試験の行そのもの
        self.assertIsNone(O._drop_candidate('本を読み終わった地', 8, 9, ['ち']))

    def test_far_key_is_not_dropped(self):
        line = '本を読み終わった地'
        self.assertIsNone(O._drop_candidate(line, 8, 9, ['め']))

    def test_long_reading_is_not_dropped(self):
        line = '本を読み終わった地図'
        self.assertIsNone(O._drop_candidate(line, 8, 10, ['ちず']))


if __name__ == '__main__':
    unittest.main()
