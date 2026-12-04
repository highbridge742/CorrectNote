# -*- coding: utf-8 -*-
"""タイピング検査の 11-29 03:45Z の追加（うにさん「決定後、スコアを加算するタイミングをパラメータにする。決定後、入力文を
表示してから次の例題に行く時間をパラメータにする。どちらも上限を4000」）。
・SCORE_ADD_DELAY_MS: 決定してから「累計／今回」の数字が増えるまで（既定 0＝補正の答えが来た時・今まで通り）
・HOLD2_MS: 入力文を出してから次の例題まで（既定 2000・今まで通り）
・どちらもデバッグのパラメータ（debug_menu・ms）に出し、0〜4000 に収める（範囲の外は端に丸める）
・記録（score・score_total）は答えが来た時に書く（表示だけを待たせる）
自分の窓だけ（アプリは作り物）。"""
import os
import shutil
import tempfile
import time
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import debug_menu
import typing_check as TC


class Params(unittest.TestCase):
    def test_defaults_and_limits(self):
        self.assertEqual((TC.SCORE_ADD_DELAY_MS, TC.HOLD2_MS), (2700, 3000))   # 11-29 06:35Z うにさんの既定（前は 0・2000）
        for key, name in (('typing_score_after', 'SCORE_ADD_DELAY_MS'), ('typing_hold_typed', 'HOLD2_MS')):
            self.assertIn(key, debug_menu.KEYS)
            self.assertEqual(debug_menu.maximum(key), 4000)
            self.assertEqual(debug_menu.minimum(key), 0)
            self.assertEqual(debug_menu.clamp(key, 9000), 4000)
        with mock.patch.object(TC, 'SCORE_ADD_DELAY_MS', 9000), mock.patch.object(TC, 'HOLD2_MS', -5):
            self.assertEqual((TC.score_add_delay_ms(), TC.hold_typed_ms()), (4000, 0))   # 書き換えても 0〜4000


class Timing(unittest.TestCase):
    def setUp(self):
        # スコアの出し方は 11-29 15:15Z うにさんの指定で変わった（tests_typing_check_score_layout2_20261130）。この試験は点数の
        # 足し方を見るので、前の出し方（「累計 N（今回 +M）」）で見る
        _layout = mock.patch.dict(os.environ, {'CN_TYPING_CHECK_SCORE_LAYOUT2': '0'})
        _layout.start()
        self.addCleanup(_layout.stop)
        # 決定後の時間は 11-29 06:35Z うにさんの指定で既定が変わった（入力文まで 1200・次まで 3000・スコアまで 2700）。
        # この試験は流れを見るので、前の既定の時間で見る（新しい既定は tests_typing_check_pos_20261129）
        _times = mock.patch.multiple(TC, SHOW_TYPED_AFTER_MS=300, HOLD2_MS=2000, PLEASE_MS=1200, SCORE_ADD_DELAY_MS=0)
        _times.start()
        self.addCleanup(_times.stop)
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.dir = tempfile.mkdtemp(prefix='cn-tcdelay-')
        self.addCleanup(shutil.rmtree, self.dir, True)
        for i, name in enumerate(('normal', 'surprised', 'please', 'start', 'waiting', 'bind')):
            img = tk.PhotoImage(master=self.root, width=40, height=40)
            img.put('#%02x%02x%02x' % (40 * i, 200 - 30 * i, 120), to=(0, 0, 40, 40))
            img.write(os.path.join(self.dir, 'chara_%s.png' % name), format='png')

    def open(self):
        app = NS(root=self.root, settings=NS(get=lambda k: None), _attested_surfaces={})
        log = TC.Log(os.path.join(self.dir, 'log.jsonl'))
        with mock.patch.object(TC, 'art_dir', lambda: self.dir):
            check = TC.TypingCheck(app, log=log, samples=['今日は雨が降っています。', '本を読むのが好きです。'])
        check.win.geometry('+10000+100')
        check._composition = lambda: ''
        check._pump = lambda: None
        self.root.update()
        self.addCleanup(check.close)
        return check

    def pump(self, s):
        end = time.monotonic() + s
        while time.monotonic() < end:
            self.root.update(); time.sleep(0.01)

    def decide_and_answer(self, check):
        check._key_down(NS(keysym='a', keycode=65))
        check.text.insert('end', 'きょうはあめがふっています')
        sample = check.sample
        check.decide()
        job = check.jobs.pop(0)
        check._answered(dict(job, asked=time.monotonic()), dict(corrected=sample, original=job['typed']))
        return check.results[-1]

    def test_score_shows_after_the_delay(self):
        check = self.open()
        with mock.patch.object(TC, 'SCORE_ADD_DELAY_MS', 400):
            rec = self.decide_and_answer(check)
            self.assertGreater(rec['score'], 0)                              # 記録はすぐ
            self.assertEqual(check.score_label.cget('text'), '累計 0')       # 表示はまだ
            self.pump(0.2)
            self.assertEqual(check.score_label.cget('text'), '累計 0')
            self.pump(0.35)
        self.assertEqual(check.score_label.cget('text'), '累計 %d（今回 +%d）' % (rec['score'], rec['score']))

    def test_no_delay_is_at_once(self):
        check = self.open()
        rec = self.decide_and_answer(check)
        self.assertEqual(check.score_label.cget('text'), '累計 %d（今回 +%d）' % (rec['score'], rec['score']))

    def test_hold_before_the_next_sample(self):
        check = self.open()
        first = check.sample
        with mock.patch.object(TC, 'HOLD2_MS', 400):
            self.decide_and_answer(check)
            self.pump(0.3 + 0.25)
            self.assertEqual(check.sample, first)                            # 出してから 0.4秒は止める
            self.pump(0.4)
        self.assertNotEqual(check.sample, first)


if __name__ == '__main__':
    unittest.main()
