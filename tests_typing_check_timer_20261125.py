# -*- coding: utf-8 -*-
"""タイピング検査の制限時間（2026-11-24 16:15Z うにさん「制限時間を付ける。ただしタイムアップしても次には進まない。例文の
ひらがな文字数*0.7秒を制限時間として、イラストの右側にカウントを表示する。小数点以下第1位まで。1文字目を打ったらカウントが始まり、
最後に決定したらタイマーと例題を非表示にして、代わりに入力した文を表示する。これを1秒止めて待ち、次の文に進む」・CN_TYPING_CHECK_TIMER）。
・制限時間＝お手本の読みのかなの字数×0.7秒（句読点・記号は数えない。数字は読みの字数）
・1字目（最初のキーの押し）で始まり、小数第1位で数え下げ、0.0 で止まり赤くなる。次へは進まない
・決定で打った文が出て、1秒後に次の文。止めの間のキーは持ち越さない
・記録に time_limit・time_up
・=0 で前の形
自分の窓だけ（アプリは作り物）。"""
import os
import re
import shutil
import tempfile
import time
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import typing_check as TC


class Count(unittest.TestCase):
    def test_kana_count(self):
        self.assertEqual(TC.timer_kana_count('今日は雨です。'), 8)            # きょうはあめです（ょも1字・。は数えない）
        self.assertEqual(TC.time_limit('今日は雨です。'), 4.4)                 # 11-29 06:35Z うにさんの指定で 1字 0.555 秒（前は 0.6 で 4.8・0.7 で 5.6）
        self.assertEqual(TC.timer_kana_count('5分待つ'), 5)                    # ごふんまつ（数字は読みの字数）
        self.assertEqual(TC.timer_kana_count('コーヒー、ください'), 8)         # こーひー（長音も1字）・ください


class Timer(unittest.TestCase):
    def setUp(self):
        # 16:54Z うにさんの指定で、0 で隠す・2秒の待ち・0.3秒後に1行下などに変わった（CN_TYPING_CHECK_CHARA2）。この試験は
        # 16:15Z の形を見る（新しい形は tests_typing_check_chara2_20261125）
        _p = mock.patch.dict(os.environ, {'CN_TYPING_CHECK_CHARA2': '0'})
        _p.start()
        self.addCleanup(_p.stop)
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.dir = tempfile.mkdtemp(prefix='cn-tctimer-')
        self.addCleanup(shutil.rmtree, self.dir, True)

    def open(self):
        app = NS(root=self.root, settings=NS(get=lambda k: None), _attested_surfaces={})
        log = TC.Log(os.path.join(self.dir, 'log.jsonl'))
        with mock.patch.object(TC, 'art_dir', lambda: os.path.join(self.dir, 'no-art')):
            check = TC.TypingCheck(app, log=log, samples=['今日は雨です。', '本を読む。'])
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

    def key(self, check, sym='a', code=65):
        return check._key_down(NS(keysym=sym, keycode=code))

    def test_counts_down_from_the_first_key(self):
        check = self.open()
        full = TC.time_limit(check.sample)
        self.assertEqual(check.timer_text, '%.1f' % full)                    # 打つ前は満の値
        self.pump(0.3)
        self.assertEqual(check.timer_text, '%.1f' % full)                    # 打つまでは始まらない
        self.key(check)
        self.pump(0.45)
        self.assertRegex(check.timer_text, r'^\d+\.\d$')                      # 小数第1位
        self.assertLess(float(check.timer_text), full)

    def test_time_up_stays_and_turns_red(self):
        check = self.open()
        sample = check.sample
        check.limit = 0.3
        self.key(check)
        self.pump(0.6)
        self.assertEqual(check.timer_text, '0.0')
        self.assertTrue(check.timer_up)
        self.assertEqual(str(check.timer_label.cget('fg')).lower(), TC.TIMER_UP_COLOR.lower())
        self.assertEqual(check.sample, sample)                               # 次へは進まない
        check.text.insert('end', 'きょうはあめです')
        check.decide()                                                       # 決定はできる
        rec = [r for r in check.session_records if r['kind'] == 'decide'][-1]
        self.assertTrue(rec['time_up'])
        self.assertEqual(rec['time_limit'], 0.3)

    def test_decide_shows_typed_text_then_next(self):
        check = self.open()
        first = check.sample
        self.key(check)
        check.text.insert('end', 'きょうはあめです')
        check.decide()
        self.assertTrue(check.holding)
        self.assertEqual(check.model.get('1.0', 'end-1c'), 'きょうはあめです')   # お手本の代わりに打った文
        # タイマーは 11-29 03:19Z うにさんの指定で隠さずに止めて黄色で残す（前は隠した・tests_typing_check_score_20261129）
        self.assertRegex(check.timer_text, r'^\d+\.\d$')
        self.assertEqual(self.key(check, 'b', 66), 'break')                  # 止めの間のキーは受け付けない
        check.text.insert('end', 'x')                                       # 止めの間に入った字も
        self.pump(0.5)
        self.assertEqual(check.sample, first)                                # まだ次へ進まない
        self.pump(0.8)
        self.assertFalse(check.holding)
        self.assertNotEqual(check.sample, first)                             # 1秒後に次の文
        self.assertEqual(check.text.get('1.0', 'end-1c'), '')                # 持ち越さない
        self.assertEqual(check.keys, [])
        self.assertEqual(check.timer_text, '%.1f' % TC.time_limit(check.sample))   # 満の値に戻る
        rec = [r for r in check.session_records if r['kind'] == 'decide'][-1]
        self.assertFalse(rec['time_up'])
        self.assertEqual(rec['time_limit'], TC.time_limit(first))

    def test_skip_has_no_hold(self):
        check = self.open()
        first = check.sample
        check.skip()
        self.assertFalse(check.holding)
        self.assertNotEqual(check.sample, first)

    def test_switch_back(self):
        with mock.patch.dict(os.environ, {'CN_TYPING_CHECK_TIMER': '0'}):
            check = self.open()
            first = check.sample
            self.assertIsNone(check.timer_label)
            check.text.insert('end', 'あ')
            check.decide()
            self.assertNotEqual(check.sample, first)                         # 前の形: すぐ次の文
            self.assertNotIn('time_limit', check.session_records[-1])


if __name__ == '__main__':
    unittest.main()
