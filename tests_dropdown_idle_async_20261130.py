# -*- coding: utf-8 -*-
"""子が起きていて空いている時の右クリック・F5・簡易入力の F2 も、本体で子の答えを待たずに開く（2026-11-30 取りまとめ 04:04Z・
f5_async._start_now・CN_DROPDOWN_IDLE_ASYNC）。
写し（作った30行）: 語の上の F5 で本体が 157〜410ms、右クリックで 59〜130ms 止まった（analysis_async.ask_child が答えを本体の糸で待つ）。
・子が空いている時も、子が閉じている時（R-17）・解いている時（11-28）と同じ形: 本体にある分の一覧（F5 は「（確かめています…）」の
  小さい一覧）を出し、一覧の中身は待たない頼みで尋ね、そろったら組み直す（_attempt・押した回数・同じ候補・同じ選択位置）
・答えが控えにそろっていれば、その場で開く（_attempt が 'done'）
既定は切り（CN_DROPDOWN_IDLE_ASYNC=1 で入る）: 写しで出来上がった一覧が出るまでが遅くなったため（f5_async._idle_async の説明）。
作り物のアプリと子。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import f5_async as F


class Idle(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_DROPDOWN_IDLE_ASYNC': '1', 'CN_DROPDOWN_WAKE_ASYNC': '', 'CN_F5_ASYNC': '',
                                         'CN_RIGHT_CLICK_ASYNC': '', 'CN_DROPDOWN_ASK_NO_SUPERSEDE': ''})
        p.start()
        self.addCleanup(p.stop)
        self.app = NS(root=NS(after=lambda ms, fn: 1, after_cancel=lambda j: None),
                      _correction_worker=NS(closed=False, process=NS(is_alive=lambda: True)),
                      _async_request=None, _async_background_request=None, _f5_wait=None, _dropdown=None, _closing=False)
        self.shown = []
        self.attempts = []
        self.outcome = 'deferred'
        for name, value in (('_snapshot', lambda app, widget: ('w',)), ('_same', lambda app, w: True),
                            ('_wait_shown', lambda app, w: self.shown.append(1)),
                            ('_attempt', lambda app, w: self.attempts.append(1) or self.outcome)):
            m = mock.patch.object(F, name, value)
            m.start()
            self.addCleanup(m.stop)
        import auto_candidates as AC
        m = mock.patch.object(AC, 'gap_async_on', lambda: True)
        m.start()
        self.addCleanup(m.stop)

    def test_idle_child_is_not_waited_for(self):
        self.assertTrue(F.defer_action(self.app, 'editor', lambda: None))
        self.assertEqual(self.shown, [1])                       # すぐ出す
        self.assertEqual(self.attempts, [1])                    # 待たない頼みをすぐ出す（子は空いている）
        self.assertIsNotNone(self.app._f5_wait)

    def test_busy_outcome_waits_for_the_gap(self):
        self.outcome = 'busy'
        self.assertTrue(F.defer_action(self.app, 'editor', lambda: None))
        self.assertIsNone(self.app._f5_wait['asks'])

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_DROPDOWN_IDLE_ASYNC': ''}):      # 既定は切り
            self.assertFalse(F.defer_action(self.app, 'editor', lambda: None))
        self.assertEqual(self.attempts, [])


if __name__ == '__main__':
    unittest.main()
