# CorrectNote — Copyright (C) 2026 Takahashi Yuu
# SPDX-License-Identifier: GPL-3.0-or-later
"""子が行の名詞（row_nouns）を数える時、補正で解いた形態素の控えを使い回す（2026-12-05・R-20261205-02・GitHub の
tests_worker_scopes が「同じ行を2回解いた」で落ちた）。控えは「世の中の読み」無しで作った形なので、世の中の読みで答えが
変わり得る行（頭の1字の感動詞＋かな／それで1語に戻したかなの名詞）だけは前と同じく解き直す。答えは前の形と同じ。
CN_ROW_NOUNS_REUSE=0 で前の形（いつも解き直す）。"""
import os
import unittest
from types import SimpleNamespace
from unittest import mock

import morphology as M
import row_nouns as R

LINES = ('資料を会議室に置いた', 'おてほんを見ながら打つ', 'えいがかんで待ち合わせ', 'スクリーンをください。',
         'きょうはいい天気ですね', '新しいパソコンの設定に時間がかかった', 'おかしなてんきだ', 'あのう、すみません')


def world_index(words):
    return SimpleNamespace(_world=True, is_world_reading=lambda text: text in words)


@unittest.skipUnless(M.HAS_JANOME, 'requires native Janome dictionary')
class RowNounsReuseTests(unittest.TestCase):
    def counted(self, line, index, env):
        real = M._tokenize_uncached
        with mock.patch.dict(os.environ, env), mock.patch.object(M, '_tokenize_uncached', side_effect=real) as parse:
            with M.tokenization_scope():
                M.tokenize(line)
                before = parse.call_count
                got = R.child_items(line, index)
            return got, parse.call_count - before

    def test_no_world_reading_reuses_the_row_parse(self):
        for line in LINES:
            with self.subTest(line=line):
                got, extra = self.counted(line, None, {'CN_ROW_NOUNS_REUSE': '1'})
                self.assertEqual(extra, 0)
                self.assertEqual(got, self.counted(line, None, {'CN_ROW_NOUNS_REUSE': '0'})[0])

    def test_same_answers_with_world_readings(self):
        index = world_index({'おてほん', 'えいがかん', 'てんき', 'おかしな'})
        for line in LINES:
            with self.subTest(line=line):
                new = self.counted(line, index, {'CN_ROW_NOUNS_REUSE': '1'})[0]
                old = self.counted(line, index, {'CN_ROW_NOUNS_REUSE': '0'})[0]
                self.assertEqual(new, old)

    def test_plain_line_with_world_reading_parses_once(self):
        index = world_index({'おてほん'})
        got, extra = self.counted('資料を会議室に置いた', index, {'CN_ROW_NOUNS_REUSE': '1'})
        self.assertEqual(extra, 0)
        self.assertIn(('資料', 'しりょう'), got)

    def test_world_reading_already_set_reuses_the_row_parse(self):
        # 前の試験・本体が世の中の読みを登録した後でも（release_checks の中で tests_worker_scopes が落ちた形）
        world = lambda text: text in ('おてほん',)
        with mock.patch.object(M, '_WORLD_READING', world):
            for index in (None, SimpleNamespace(_world=True, is_world_reading=world)):
                for line in LINES:
                    with self.subTest(line=line, index=index is not None):
                        got, extra = self.counted(line, index, {'CN_ROW_NOUNS_REUSE': '1'})
                        self.assertEqual(extra, 0)
                        self.assertEqual(got, self.counted(line, index, {'CN_ROW_NOUNS_REUSE': '0'})[0])

    def test_switch_off_parses_again(self):
        self.assertEqual(self.counted('資料を会議室に置いた', None, {'CN_ROW_NOUNS_REUSE': '0'})[1], 1)


if __name__ == '__main__':
    unittest.main()
