# -*- coding: utf-8 -*-
"""タイピング検査で、決定後に出す入力文（回答の行）も欄の幅の中央に置く（2026-11-29 14:46Z うにさん「決定時、表示する入力文も
センタリングする。」・CN_TYPING_CHECK_ANSWER_CENTER）。
・回答の行（お手本の欄の2行目）を中央に。折り返す長さの時は、折り返した行もそれぞれ中央
・前の形の流れ（CN_TYPING_CHECK_CHARA2=0・1行目に出す）も中央
CN_TYPING_CHECK_ANSWER_CENTER=0 で前の形（左から）。自分の窓だけ（アプリは作り物）。"""
import os
import shutil
import tempfile
import time
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import typing_check as TC


class Center(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_TYPING_CHECK_ANSWER_CENTER': '', 'CN_TYPING_CHECK_SCORE_KEEP': '0'})
        p.start()
        self.addCleanup(p.stop)
        q = mock.patch.multiple(TC, SHOW_TYPED_AFTER_MS=100, HOLD2_MS=3000)
        q.start()
        self.addCleanup(q.stop)
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.dir = tempfile.mkdtemp(prefix='cn-tccenter-')
        self.addCleanup(shutil.rmtree, self.dir, True)

    def open(self):
        app = NS(root=self.root, settings=NS(get=lambda k: None), _attested_surfaces={})
        with mock.patch.object(TC, 'art_dir', lambda: os.path.join(self.dir, 'none')):
            check = TC.TypingCheck(app, log=TC.Log(os.path.join(self.dir, 'log.jsonl')), samples=['今日は雨です。'])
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

    def answer_x(self, typed):
        check = self.open()
        check._key_down(NS(keysym='a', keycode=65))
        check.text.insert('end', typed)
        check.decide()
        self.pump(0.4)
        m = check.model
        self.assertEqual(m.get('2.0', '2.end'), typed)
        first = m.dlineinfo('2.0')
        return check, first

    def test_short_answer_is_centered(self):
        check, line = self.answer_x('きょうはあめです')
        m = check.model
        left, width = line[0], line[2]
        self.assertGreater(left, 20)
        self.assertLessEqual(abs((left + width / 2) - m.winfo_width() / 2), 3)

    def test_long_answer_wraps_and_each_line_is_centered(self):
        typed = 'きょうはあめがふっていますがかさをもっていないのでこまっています' * 2
        check, first = self.answer_x(typed)
        m = check.model
        last = m.dlineinfo('2.end')
        self.assertGreater(last[1], first[1])                               # 折り返した
        self.assertLessEqual(abs((last[0] + last[2] / 2) - m.winfo_width() / 2), 3)

    def test_switch_off_is_the_old_form(self):
        with mock.patch.dict(os.environ, {'CN_TYPING_CHECK_ANSWER_CENTER': '0'}):
            check, line = self.answer_x('きょうはあめです')
        self.assertLess(line[0], 10)                                        # 左から


if __name__ == '__main__':
    unittest.main()
