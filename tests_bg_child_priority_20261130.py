# -*- coding: utf-8 -*-
"""見ていないタブの解き直しの間だけ、解析の子の優先度を Windows の「通常以下」に下げる（2026-11-29 取りまとめ 17:31Z・うにさんに
A〜D を尋ねている間は勧めた A・analysis_async.child_priority・CN_BG_CHILD_PRIORITY）。
・裏のタブの求め（background）の前に「通常以下」、見ているタブ・打った行・見えている範囲・一覧など（それ以外）の前に「通常」
・変えるのは求めの種類が変わった時だけ（同じ種類が続く間は変えない）
・自分の子のプロセスの優先度だけ（OpenProcess＋SetPriorityClass）
CN_BG_CHILD_PRIORITY=0 で前の形（いつも通常）。作り物の子・本物の子の優先度は写しで別に測る。"""
import os
import sys
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import analysis_async as AA


class Priority(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_BG_CHILD_PRIORITY': ''})
        p.start()
        self.addCleanup(p.stop)
        self.calls = []
        q = mock.patch.object(AA, 'set_process_priority', lambda pid, value: self.calls.append(value) or True)
        q.start()
        self.addCleanup(q.stop)
        self.worker = NS(process=NS(pid=1234))

    def test_changes_only_when_the_kind_changes(self):
        for background in (False, True, True, True, False, False, True):
            AA.child_priority(self.worker, background)
        self.assertEqual(self.calls, [AA.PRIORITY_BELOW_NORMAL, AA.PRIORITY_NORMAL, AA.PRIORITY_BELOW_NORMAL])

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_BG_CHILD_PRIORITY': '0'}):
            for background in (True, False, True):
                AA.child_priority(self.worker, background)
        self.assertEqual(self.calls, [])

    def test_request_sets_it(self):
        app = NS(_correction_worker=self.worker, _worker_state='s', _async_request=None, _async_background_request=None)
        self.worker.submit = lambda task, data: 7
        self.worker.process.is_alive = lambda: True
        with mock.patch.object(AA, 'state_key', lambda app: 's'), \
                mock.patch.object(AA.memory_usage, 'shares_worker', lambda app: True), \
                mock.patch.object(AA.memory_usage, 'foreground_busy', lambda app: False), \
                mock.patch.object(AA.memory_usage, 'cancel_release', lambda app, name: None):
            AA._request(app, dict(kind='line'), ('background',), background=True)
            AA._request(app, dict(kind='line'), ('line',))
        self.assertEqual(self.calls, [AA.PRIORITY_BELOW_NORMAL, AA.PRIORITY_NORMAL])


@unittest.skipUnless(sys.platform == 'win32', 'Windows の優先度')
class RealProcess(unittest.TestCase):
    def test_own_child_priority(self):
        import subprocess
        import ctypes
        p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(5)'])
        self.addCleanup(p.kill)
        self.assertTrue(AA.set_process_priority(p.pid, AA.PRIORITY_BELOW_NORMAL))
        k = ctypes.WinDLL('kernel32')
        k.OpenProcess.restype = ctypes.c_void_p
        h = k.OpenProcess(0x1000, False, p.pid)
        self.assertEqual(k.GetPriorityClass(ctypes.c_void_p(h)), AA.PRIORITY_BELOW_NORMAL)
        k.CloseHandle(ctypes.c_void_p(h))


if __name__ == '__main__':
    unittest.main()
