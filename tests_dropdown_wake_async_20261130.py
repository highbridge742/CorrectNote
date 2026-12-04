# -*- coding: utf-8 -*-
"""子が閉じている時（何もしない10分の後）の右クリック・F5・簡易入力の F2 で、本体を止めない（2026-11-30 取りまとめ 03:41Z・
f5_async._wake・CN_DROPDOWN_WAKE_ASYNC）。
写し: 子を閉じた直後の最初の右クリックで、本体が約2秒止まった（analysis_async.ask_child が子を作り直して、答えを本体の糸で
最長8秒待っていた）。
・子が閉じている時は、11-28 の CN_DROPDOWN_ASK_NO_SUPERSEDE と同じ形にする: 一覧は本体が持っている分ですぐ開き
  「（確かめています…）」を出す（_wait_shown）。子の作り直しは待たない頼み（kind='learn_tokens'・空の字・状態の写しが一緒に
  渡る）で始め、答えが来たら（子が今の状態を持った）待たない頼みで一覧の中身を尋ね、そろったら一覧を組み直す（_attempt）
・本体の糸は子の起動を待たない
CN_DROPDOWN_WAKE_ASYNC=0 で前の形（その場で子を作り直して待つ）。作り物のアプリと子。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import f5_async as F


class FakeRoot:
    def __init__(self):
        self.jobs = []

    def after(self, ms, fn):
        self.jobs.append((ms, fn))
        return len(self.jobs)

    def after_cancel(self, job):
        pass

    def run(self):
        jobs, self.jobs = self.jobs, []
        for _ms, fn in jobs:
            fn()


class Wake(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_DROPDOWN_WAKE_ASYNC': '', 'CN_F5_ASYNC': '', 'CN_RIGHT_CLICK_ASYNC': '',
                                         'CN_DROPDOWN_ASK_NO_SUPERSEDE': ''})
        p.start()
        self.addCleanup(p.stop)
        self.root = FakeRoot()
        self.app = NS(root=self.root, _correction_worker=None, _async_request=None, _async_background_request=None,
                      _f5_wait=None, _dropdown=None, _closing=False)
        self.requests = []
        self.answers = {}
        import analysis_async as AA

        def request(app, task, scope, background=False, fields=None):
            self.requests.append(task.get('kind'))
            app._async_request = (scope, len(self.requests))
            app._correction_worker = NS(closed=False, process=NS(is_alive=lambda: True))
            return len(self.requests)

        def poll(app, scope, background=False):
            pending = app._async_request
            if pending is None or pending[0] != scope:
                return False, None
            value = self.answers.pop(pending[1], None)
            if value is not None:
                app._async_request = None
            return True, value
        for name, value in (('_request', request), ('_poll', poll)):
            m = mock.patch.object(AA, name, value)
            m.start()
            self.addCleanup(m.stop)
        self.shown = []
        self.attempts = []
        for name, value in (('_snapshot', lambda app, widget: ('w',)), ('_same', lambda app, w: True),
                            ('_wait_shown', lambda app, w: self.shown.append(1)),
                            ('_attempt', lambda app, w: self.attempts.append(1) or 'deferred')):
            m = mock.patch.object(F, name, value)
            m.start()
            self.addCleanup(m.stop)
        import auto_candidates as AC
        m = mock.patch.object(AC, 'gap_async_on', lambda: True)
        m.start()
        self.addCleanup(m.stop)

    def test_closed_child_does_not_block(self):
        self.assertTrue(F.defer_action(self.app, 'editor', lambda: None, at=(1, 2)))
        self.assertEqual(self.shown, [1])                        # 本体にある分の一覧と「確かめています…」はすぐ
        self.assertEqual(self.requests, ['learn_tokens'])         # 子の作り直しは待たない頼みで
        self.assertEqual(self.attempts, [])
        self.root.run()                                           # まだ答えが無い
        self.assertEqual(self.attempts, [])
        self.answers[1] = []
        self.root.run()                                           # 子が今の状態を持った: 一覧の中身を待たない頼みで
        self.assertEqual(self.attempts, [1])

    def test_child_alive_and_idle_is_as_before(self):
        # 子が起きていて空いている時は、作り直しの頼みを出さない。その時の開き方は取りまとめ 04:04Z から待たない形
        # （tests_dropdown_idle_async_20261130）。ここは CN_DROPDOWN_IDLE_ASYNC=0（前の形・その場で開く）で見る
        self.app._correction_worker = NS(closed=False, process=NS(is_alive=lambda: True))
        with mock.patch.dict(os.environ, {'CN_DROPDOWN_IDLE_ASYNC': '0'}):
            self.assertFalse(F.defer_action(self.app, 'editor', lambda: None))   # 前の形: その場で開く（子は起きている）
        self.assertEqual(self.requests, [])

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_DROPDOWN_WAKE_ASYNC': '0'}):
            self.assertFalse(F.defer_action(self.app, 'editor', lambda: None))
        self.assertEqual(self.requests, [])

    def test_waiting_given_up_when_cancelled(self):
        F.defer_action(self.app, 'editor', lambda: None)
        F.cancel(self.app)
        self.answers[1] = []
        self.root.run()
        self.assertEqual(self.attempts, [])


if __name__ == '__main__':
    unittest.main()
