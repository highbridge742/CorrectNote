# -*- coding: utf-8 -*-
"""タイピング検査の 11-29 14:55Z の2点（うにさん「末尾に句点がない例文に対して、句点を付けてしまっても一致とする。スキップすると
次の例文に品詞フォントが適用されない。決定しない場合も次の文の判定を進めておく」）。
1. 例文の末尾に「。」が無く、打った文の末尾に「。」（全角・半角の ｡）が1つだけ付いている時は、それを外して比べる（一致・変換の
   不一致・スコアとも同じ・字数は例文のまま）。例文に句点がある時は今まで通り（CN_TYPING_CHECK_EXTRA_PERIOD）
2. 次の例文の品詞判定は、例文を出した時点（打ち始める前）に頼む。スキップ・時間切れ・決定のどれでも、次の文は塗られた状態で出る
   （CN_TYPING_CHECK_PREFETCH_ON_SHOW）
自分の窓だけ（アプリは作り物）。"""
import os
import shutil
import tempfile
import time
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import typing_check as TC

NO_PERIOD = '今日は雨です'


class Base(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_TYPING_CHECK_EXTRA_PERIOD': '', 'CN_TYPING_CHECK_PREFETCH_ON_SHOW': '',
                                         'CN_TYPING_CHECK_SCORE_KEEP': '0'})
        p.start()
        self.addCleanup(p.stop)
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.dir = tempfile.mkdtemp(prefix='cn-tcperiod-')
        self.addCleanup(shutil.rmtree, self.dir, True)

    def open(self, samples):
        app = NS(root=self.root, settings=NS(get=lambda k: None), _attested_surfaces={})
        with mock.patch.object(TC, 'art_dir', lambda: os.path.join(self.dir, 'none')):
            check = TC.TypingCheck(app, log=TC.Log(os.path.join(self.dir, 'log.jsonl')), samples=samples)
        check.win.geometry('+10000+100')
        check._composition = lambda: ''
        check._pump = lambda: None
        self.root.update()
        self.addCleanup(check.close)
        return check


class Period(Base):
    def answer(self, check, sample, corrected, typed_kana, sample_reading):
        job = dict(id='t-%d' % len(check.results), sample=sample, typed=corrected, asked=time.monotonic(),
                   sample_reading=sample_reading, typed_kana=typed_kana, timer_left=1.0)
        check._answered(job, dict(corrected=corrected, original=corrected))
        return check.results[-1]

    def test_extra_period_still_matches(self):
        check = self.open([NO_PERIOD])
        for tail in ('。', '｡'):
            rec = self.answer(check, NO_PERIOD, NO_PERIOD + tail, 'きょうはあめです' + tail, 'きょうはあめです')
            self.assertTrue(rec['match'], tail)
            self.assertEqual(rec['score'], TC.score_for('match', 1.0, NO_PERIOD))      # 字数は例文のまま
            self.assertEqual(rec['corrected'], NO_PERIOD + tail)                       # 記録は打った字のまま

    def test_conversion_mismatch_with_extra_period(self):
        check = self.open([NO_PERIOD])
        rec = self.answer(check, NO_PERIOD, '今日は飴です。', 'きょうはあめです。', 'きょうはあめです')
        self.assertEqual(rec['verdict'], 'conversion_mismatch')

    def test_only_one_period_and_only_when_the_sample_has_none(self):
        check = self.open([NO_PERIOD])
        self.assertFalse(self.answer(check, NO_PERIOD, NO_PERIOD + '。。', 'x', 'y')['match'])
        self.assertFalse(self.answer(check, '今日は雨です。', '今日は雨です。。', 'x', 'y')['match'])
        self.assertTrue(self.answer(check, '今日は雨です。', '今日は雨です。', 'x', 'y')['match'])

    def test_switch_off(self):
        check = self.open([NO_PERIOD])
        with mock.patch.dict(os.environ, {'CN_TYPING_CHECK_EXTRA_PERIOD': '0'}):
            self.assertFalse(self.answer(check, NO_PERIOD, NO_PERIOD + '。', 'x', 'y')['match'])


class Prefetch(Base):
    def test_next_is_asked_when_a_sample_is_shown(self):
        check = self.open(['今日は雨です。', '本を読みます。', '駅まで歩きます。'])
        coming = check.bag.peek()
        self.assertIn(coming, [j['text'] for j in check.plan_jobs])        # 打ち始める前に頼んである

    def test_skip_shows_the_next_painted(self):
        check = self.open(['今日は雨です。', '本を読みます。', '駅まで歩きます。'])
        coming = check.bag.peek()
        check._plans_answered({coming: ((), (), [('名詞', 0, 1)])})
        check.skip()
        self.assertEqual(check.sample, coming)
        self.assertTrue(check.model.tag_ranges(TC.pos_tag('名詞')))         # スキップでも塗られて出る
        self.assertIn(check.bag.peek(), [j['text'] for j in check.plan_jobs])   # その次も頼んである

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_TYPING_CHECK_PREFETCH_ON_SHOW': '0'}):
            check = self.open(['今日は雨です。', '本を読みます。', '駅まで歩きます。'])
            coming = check.bag.peek()
            self.assertNotIn(coming, [j['text'] for j in check.plan_jobs])


if __name__ == '__main__':
    unittest.main()
