# -*- coding: utf-8 -*-
"""見ているタブの子を10分で閉じる時、段取りが残っていても、子に何も頼んでいなければ閉じる（2026-11-30 取りまとめ 01:11Z・うにさん
11-01「10分で閉じる」の決まりの範囲・memory_usage._in_use・CN_RELEASE_STALLED）。
うにさんのアプリ（07:02 起動）で、子が1時間以上 CPU 0・作業セット 0 のまま閉じなかった。閉じる時の「使っている最中か」の見分けが、
頼みが無くても「解析の段取りが残っている」（_foreground_analysis_pending）だけで最中とし、10分ずつ先へ送っていた。
・最中: 子への頼みが出ている（_async_request・_async_context_scope）・中で裏のタブの頼みが出ている
・頼みが無ければ、段取りが残っていても閉じる（次の頼みで作り直す）
・子を分け合うかの見分け（foreground_busy）は変えない
CN_RELEASE_STALLED=0 で前の形。作り物の root と子。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import memory_usage as M


class FakeRoot:
    def __init__(self):
        self.jobs = {}
        self.n = 0

    def after(self, ms, fn):
        self.n += 1
        self.jobs[self.n] = (ms, fn)
        return self.n

    def after_cancel(self, job):
        self.jobs.pop(job, None)

    def fire(self, ms):
        for job, (delay, fn) in sorted(self.jobs.items()):
            if delay == ms:
                del self.jobs[job]
                fn()
                return True
        return False


class Release(unittest.TestCase):
    def make(self, **state):
        closed = []
        worker = NS(close=lambda: closed.append(1), trim_memory=lambda: True)
        settings = {'memory_usage': M.MEMORY_MID}
        app = NS(root=FakeRoot(), settings=NS(get=settings.get), _correction_worker=worker, _worker_state='s',
                 _async_request=None, _async_context_scope=None, _async_background_request=None,
                 _analyze_todo=[1, 2, 3], _analyze_pos=1, _closing=False)
        app._foreground_analysis_pending = lambda: app._analyze_pos < len(app._analyze_todo)
        for k, v in state.items():
            setattr(app, k, v)
        return app, closed

    def run_release(self, app):
        import analysis_async
        with mock.patch.object(analysis_async, 'keep_rows', lambda app, worker: None):
            M.queue_release(app, 'foreground')
            self.assertTrue(app.root.fire(M.IDLE_RELEASE_KEPT_MS))

    def test_stalled_plan_without_requests_is_closed(self):
        with mock.patch.dict(os.environ, {'CN_RELEASE_STALLED': ''}):
            app, closed = self.make()
            self.run_release(app)
            self.assertEqual(closed, [1])
            self.assertIsNone(app._correction_worker)

    def test_a_request_in_flight_keeps_it(self):
        with mock.patch.dict(os.environ, {'CN_RELEASE_STALLED': ''}):
            app, closed = self.make(_async_request=(('line',), 3))
            self.run_release(app)
            self.assertEqual(closed, [])                                   # 10分先へ送る
            app, closed = self.make(_async_background_request=(('background',), 4))
            self.run_release(app)
            self.assertEqual(closed, [])                                   # 中: 裏のタブの頼みが出ている

    def test_foreground_busy_is_unchanged(self):
        app, closed = self.make()
        self.assertTrue(M.foreground_busy(app))                            # 子を分け合う見分けは今まで通り

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_RELEASE_STALLED': '0'}):
            app, closed = self.make()
            self.run_release(app)
            self.assertEqual(closed, [])


if __name__ == '__main__':
    unittest.main()
