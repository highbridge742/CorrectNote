# -*- coding: utf-8 -*-
"""右ダブルクリック（俯瞰）に入る時、1回目の右クリックで待っていた一覧の頼みを取り消す（2026-11-26・俯瞰の待ち）。窓は作らない。"""
import os
import unittest
from unittest import mock

import app


class RightDoubleDropsPendingList(unittest.TestCase):
    """右ダブルクリック（俯瞰）に入る時、1回目の右クリックで待っていた一覧の頼み（f5_async の _f5_wait）を取り消す
    （2026-11-26）。前は子の答えが届いた時に、俯瞰の最中に一覧を作って開き（0.17〜0.34 秒止まる）、すぐ閉じていた。
    CN_OVERVIEW_DROP_F5_WAIT=0 で前の形。"""

    def make(self):
        a = app.CorrectNoteApp.__new__(app.CorrectNoteApp)
        cancelled = []

        class Root:
            def after_cancel(self, job):
                cancelled.append(job)
        a.root = Root()
        a._f5_wait = {'job': 'poll-job', 'action': lambda: None}
        a._close_dropdown = lambda keep_target=False: None
        a._overview = None
        a._r3_scrolled_at = None
        a._overview_enter = lambda event, widget: 'entered'
        return a, cancelled

    def test_pending_list_is_cancelled(self):
        a, cancelled = self.make()
        with mock.patch.dict(os.environ, {'CN_OVERVIEW_DROP_F5_WAIT': '', 'CN_OVERVIEW_FAST': '0'}):
            self.assertEqual(a._on_right_double(object(), object()), 'entered')
        self.assertIsNone(a._f5_wait)
        self.assertEqual(cancelled, ['poll-job'])

    def test_switch_off_keeps_the_wait(self):
        a, cancelled = self.make()
        with mock.patch.dict(os.environ, {'CN_OVERVIEW_DROP_F5_WAIT': '0', 'CN_OVERVIEW_FAST': '0'}):
            a._on_right_double(object(), object())
        self.assertIsNotNone(a._f5_wait)


if __name__ == '__main__':
    unittest.main()
