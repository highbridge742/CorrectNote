# -*- coding: utf-8 -*-
"""タイピング検査の一致の判定で、数字は半角でも全角でも同じとする（2026-11-29 14:10Z うにさん「数字は半角でも全角でも一致とします。
3は３でもよい」・CN_TYPING_CHECK_DIGITS）。
・0〜9 と ０〜９ だけを同じ物として比べる（記号・英字の全角／半角はそのまま違う物）
・一致・変換の不一致・スコアの判定とも同じ。記録（log.jsonl）の打った字・補正後の字はそのまま
CN_TYPING_CHECK_DIGITS=0 で前の形。自分の窓だけ（アプリは作り物）。"""
import os
import shutil
import tempfile
import time
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import typing_check as TC

SAMPLE = '駅から5分ほどの3番線です。'


class Digits(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_TYPING_CHECK_DIGITS': '', 'CN_TYPING_CHECK_SCORE_KEEP': '0'})
        p.start()
        self.addCleanup(p.stop)
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.dir = tempfile.mkdtemp(prefix='cn-tcdigits-')
        self.addCleanup(shutil.rmtree, self.dir, True)
        app = NS(root=self.root, settings=NS(get=lambda k: None), _attested_surfaces={})
        with mock.patch.object(TC, 'art_dir', lambda: os.path.join(self.dir, 'none')):
            self.check = TC.TypingCheck(app, log=TC.Log(os.path.join(self.dir, 'log.jsonl')), samples=[SAMPLE])
        self.check.win.geometry('+10000+100')
        self.check._pump = lambda: None
        self.addCleanup(self.check.close)

    def answer(self, corrected, typed_kana='えきからごふんほどのさんばんせんです'):
        job = dict(id='t-%d' % len(self.check.results), sample=SAMPLE, typed=corrected, asked=time.monotonic(),
                   sample_reading='えきからごふんほどのさんばんせんです', typed_kana=typed_kana, timer_left=1.0)
        self.check._answered(job, dict(corrected=corrected, original=corrected))
        return self.check.results[-1]

    def test_full_and_half_width_digits_match(self):
        for corrected in ('駅から５分ほどの３番線です。', '駅から5分ほどの３番線です。', SAMPLE):
            rec = self.answer(corrected)
            self.assertTrue(rec['match'], corrected)
            self.assertEqual(rec['verdict'], 'match', corrected)
            self.assertGreater(rec['score'], 0)
            self.assertEqual(rec['corrected'], corrected)                   # 記録は打った字のまま

    def test_other_letters_are_not_the_same(self):
        rec = self.answer('駅から5分ほどの３番線です．')                    # 全角のピリオドは句点ではない
        self.assertFalse(rec['match'])
        rec = self.answer('駅から6分ほどの3番線です。')                    # 違う数字
        self.assertFalse(rec['match'])

    def test_switch_off_is_the_old_form(self):
        with mock.patch.dict(os.environ, {'CN_TYPING_CHECK_DIGITS': '0'}):
            rec = self.answer('駅から５分ほどの３番線です。')
        self.assertFalse(rec['match'])


if __name__ == '__main__':
    unittest.main()
