# -*- coding: utf-8 -*-
"""文節に分かれた確定のキーつきの記録を、後から届く確定まるごとの読みだけの記録で消さない（2026-11-27・
CN_COMMIT_KEEP_KEYS_COVER）。

うにさん 11-27 09:48 JST「打っても、品詞判定と根拠は右に出ますが、キーは出ません」（普段かな入力）。確定の記録は
2つの道から届く: Windows の知らせ（文節ごと・打鍵つき・ime_events の範囲）と、定期の見回り（確定まるごと・読みだけ・
analysis_work_app.remember）。11-26 に「同じ範囲・同じ字のキーつきの記録は読みだけで上書きしない」を入れたが、文節に
分かれた確定（漢字｜を）では、見回りの記録は文節を2つまたぐ別の範囲なので守られず、重なるキーつきの記録を全部消して
いた（Document.remember は重なる記録を外して置き換える）。再変換の右の欄の打ったキー・打鍵から読む再入力変換が働かない。
重なるキーつきの記録が、新しい範囲をすき間なく同じ字で覆っている時は、読みだけの記録で置き換えない。
作り物の本文と作り物の打鍵だけ。窓は作らない。"""
import os
import unittest
from unittest import mock

import input_record
from analysis_work import Document


def keys(text, t0=0):
    return tuple((c, t0 + i * 10) for i, c in enumerate(text))


class Cover(unittest.TestCase):
    def setUp(self):
        input_record.install()
        self.addCleanup(input_record.uninstall)

    def doc(self):
        d = Document(None, '漢字を書く。')
        self.assertTrue(d.remember(0, 2, '漢字', 'かんじ', keys('tjhg'), ()))       # かな入力の打鍵（作り物）
        self.assertTrue(d.remember(2, 3, 'を', 'を', keys('0', 100), ()))
        return d

    def keyed(self, d):
        return [(x.start, x.end, x.surface, bool(x.strokes)) for x in d.occurrences]

    def test_whole_commit_reading_does_not_erase_the_keyed_clauses(self):
        d = self.doc()
        with mock.patch.dict(os.environ, {'CN_COMMIT_KEEP_KEYS_COVER': '', 'CN_COMMIT_KEEP_KEYS': ''}):
            d.remember(0, 3, '漢字を', 'かんじを')                                     # 見回りの記録（読みだけ）
        self.assertEqual(self.keyed(d), [(0, 2, '漢字', True), (2, 3, 'を', True)])

    def test_partial_cover_is_replaced_as_before(self):
        d = Document(None, '漢字を書く。')
        d.remember(0, 2, '漢字', 'かんじ', keys('tjhg'), ())
        with mock.patch.dict(os.environ, {'CN_COMMIT_KEEP_KEYS_COVER': ''}):
            d.remember(0, 3, '漢字を', 'かんじを')                                     # を にキーつきの記録が無い
        self.assertEqual(self.keyed(d), [(0, 3, '漢字を', False)])

    def test_keyed_clauses_after_the_whole_reading_replace_it(self):
        d = Document(None, '漢字を書く。')
        d.remember(0, 3, '漢字を', 'かんじを')
        d.remember(0, 2, '漢字', 'かんじ', keys('tjhg'), ())
        d.remember(2, 3, 'を', 'を', keys('0', 100), ())
        self.assertEqual(self.keyed(d), [(0, 2, '漢字', True), (2, 3, 'を', True)])

    def test_a_different_reading_replaces_as_before(self):
        d = self.doc()
        with mock.patch.dict(os.environ, {'CN_COMMIT_KEEP_KEYS_COVER': ''}):
            d.remember(0, 3, '漢字を', 'かんじお')                                     # IME が別の読みを返した
        self.assertEqual(self.keyed(d), [(0, 3, '漢字を', False)])

    def test_switch_off_is_the_old_form(self):
        d = self.doc()
        with mock.patch.dict(os.environ, {'CN_COMMIT_KEEP_KEYS_COVER': '0'}):
            d.remember(0, 3, '漢字を', 'かんじを')
        self.assertEqual(self.keyed(d), [(0, 3, '漢字を', False)])


if __name__ == '__main__':
    unittest.main()
