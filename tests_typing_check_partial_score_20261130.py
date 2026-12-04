# -*- coding: utf-8 -*-
"""タイピング検査で、読みも違う不一致の時のスコア（2026-11-29 15:34Z うにさん「不一致の時、例文と頭から一致するまでの文字列＋末尾から
数えて一致するまでの文字列　をスコアとする」・CN_TYPING_CHECK_PARTIAL_SCORE）。
・点数＝例文と打った文（補正後）の、頭から同じ字が続く字数＋末尾から同じ字が続く字数（同じ字を二重に数えない・例文の字数まで）
・比べ方は一致の判定と同じ（数字の全角・半角は同じ・例文に句点が無い時の末尾の「。」は外す）。残り時間は掛けない
・一致・変換の不一致は今の式のまま。補正できなかった時は 0
CN_TYPING_CHECK_PARTIAL_SCORE=0 で前の形（0点）。自分の窓だけ（アプリは作り物）。"""
import os
import shutil
import tempfile
import time
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import typing_check as TC


class Partial(unittest.TestCase):
    def test_count(self):
        self.assertEqual(TC.partial_score('今日は雨です。', '今日は飴でした。'), 3 + 1)     # 今日は＋。
        self.assertEqual(TC.partial_score('今日は雨です。', '昨日は雨です。'), 0 + 6)       # 日は雨です。
        self.assertEqual(TC.partial_score('ああああ', 'ああ'), 2)                          # 二重に数えない
        self.assertEqual(TC.partial_score('3番線です', '３番線でした'), 4)                 # 数字の全角・半角は同じ
        self.assertEqual(TC.partial_score('雨です', '飴です。'), 2)                        # 付け足しの句点は外す
        self.assertEqual(TC.partial_score('雨です', '雨です'), 3)
        self.assertEqual(TC.partial_score('雨', ''), 0)


class InTheWindow(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_TYPING_CHECK_PARTIAL_SCORE': '', 'CN_TYPING_CHECK_SCORE_KEEP': '0'})
        p.start()
        self.addCleanup(p.stop)
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.dir = tempfile.mkdtemp(prefix='cn-tcpartial-')
        self.addCleanup(shutil.rmtree, self.dir, True)
        app = NS(root=self.root, settings=NS(get=lambda k: None), _attested_surfaces={})
        with mock.patch.object(TC, 'art_dir', lambda: os.path.join(self.dir, 'none')):
            self.check = TC.TypingCheck(app, log=TC.Log(os.path.join(self.dir, 'log.jsonl')), samples=['今日は雨です。'])
        self.check.win.geometry('+10000+100')
        self.check._pump = lambda: None
        self.addCleanup(self.check.close)

    def answer(self, corrected, typed_kana, error=None):
        job = dict(id='t-%d' % len(self.check.results), sample='今日は雨です。', typed=corrected, asked=time.monotonic(),
                   sample_reading='きょうはあめです', typed_kana=typed_kana, timer_left=2.0)
        self.check._answered(job, None if error else dict(corrected=corrected, original=corrected), error=error)
        return self.check.results[-1]

    def test_mismatch_gets_partial_points(self):
        rec = self.answer('今日は傘です。', 'きょうはかさです')
        self.assertEqual(rec['verdict'], 'mismatch')
        self.assertEqual(rec['score'], 3 + 3)                                # 今日は＋です。
        rec = self.answer('今日は雨です。', 'きょうはあめです')
        self.assertEqual(rec['score'], TC.score_for('match', 2.0, '今日は雨です。'))   # 一致は今の式

    def test_no_answer_is_zero(self):
        self.assertEqual(self.answer('', '', error='boom')['score'], 0)

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_TYPING_CHECK_PARTIAL_SCORE': '0'}):
            self.assertEqual(self.answer('今日は傘です。', 'きょうはかさです')['score'], 0)


if __name__ == '__main__':
    unittest.main()
