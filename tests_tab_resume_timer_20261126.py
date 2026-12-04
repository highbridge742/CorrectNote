# -*- coding: utf-8 -*-
"""タブを切り替えた後の解析の再開（_resume_tab_analysis）は、暇の頼み（after_idle）でなく時計の頼み（after 1ms）で出す
（2026-11-26・応答の待ち時間・答えは変えない）。

分割の表示では右の補正欄を後から描き（split_right_later）、その中の行そろえ（_align_pane_rows の update_idletasks）が
待っている暇の頼みを全部その場で回す。暇の頼みだった解析の再開もそこで回り、右の描き直しと解析の再開と補正欄の
作り直しが1回の仕事になって、2万行の作った文のタブで 0.67〜0.73 秒本体が止まった。時計の頼みにすると update_idletasks
では回らず、右を描いた後の別の出来事になる（その間にキーやクリックが通る）。CN_TAB_RESUME_TIMER=0 で前の形。窓は作らない。
"""
import os
import unittest
from unittest import mock

import app


class FakeRoot:
    def __init__(self):
        self.calls = []

    def after_idle(self, fn):
        self.calls.append(('idle', fn))
        return 'idle-job'

    def after(self, ms, fn=None):
        self.calls.append(('after', ms, fn))
        return 'after-job'


class TabResumeTimer(unittest.TestCase):
    def make(self):
        a = app.CorrectNoteApp.__new__(app.CorrectNoteApp)
        a.root = FakeRoot()
        return a

    def test_resume_is_a_timer(self):
        a = self.make()
        with mock.patch.dict(os.environ, {'CN_TAB_RESUME_TIMER': ''}):
            job = a._queue_tab_resume()
        self.assertEqual(job, 'after-job')
        self.assertEqual(a.root.calls, [('after', 1, a._resume_tab_analysis)])

    def test_switch_off_is_idle(self):
        a = self.make()
        with mock.patch.dict(os.environ, {'CN_TAB_RESUME_TIMER': '0'}):
            job = a._queue_tab_resume()
        self.assertEqual(job, 'idle-job')
        self.assertEqual(a.root.calls, [('idle', a._resume_tab_analysis)])

    def test_load_tab_uses_it(self):
        import inspect
        src = inspect.getsource(app.CorrectNoteApp._load_active_tab_core)
        self.assertIn('self._tab_analysis_job = self._queue_tab_resume()', src)
        self.assertNotIn('self.root.after_idle(self._resume_tab_analysis)', src)


if __name__ == '__main__':
    unittest.main()
