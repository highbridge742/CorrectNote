# -*- coding: utf-8 -*-
"""止まりの記録に、本体の糸とプロセス全体が計算していた時間を足す（2026-11-27・CN_FREEZE_LOG_CPU）。打っていない時の
30秒ごとの止まりで Tk の呼び出し1回が 10〜50ms かかっていた: 本体が計算していたのか、待たされていたのかを分ける。
本文の字は書かない。作り物の本体だけ・窓は作らない。"""
import collections
import io
import os
import time
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import freeze_log as F


class Root:
    def after(self, ms, fn):
        return 'job'

    def after_idle(self, fn):
        return 'idle'


def make():
    log = F.FreezeLog.__new__(F.FreezeLog)
    log.app = NS(root=Root(), editor=None)
    log.calls = collections.deque()
    log.callbacks = collections.deque()
    log.closed = False
    log.arm_ms = []
    log.fh = io.StringIO()
    log.path = os.devnull
    written = []
    log._write = written.append
    return log, written


class Cpu(unittest.TestCase):
    def test_freeze_line_has_the_cpu_times(self):
        log, written = make()
        with mock.patch.dict(os.environ, {'CN_FREEZE_LOG_CPU': ''}):
            log.last = time.perf_counter()
            log._tick()                                   # 1回目は時間を控えるだけ
            log.last = time.perf_counter() - 2.0          # 2秒止まった（作り物）
            log._tick()
        lines = [w for w in written if w.startswith('freeze ')]
        self.assertEqual(len(lines), 1)
        self.assertRegex(lines[0], r'gap_ms=\d+ main_cpu_ms=\d+ proc_cpu_ms=\d+')

    def test_switch_off_is_the_old_line(self):
        log, written = make()
        with mock.patch.dict(os.environ, {'CN_FREEZE_LOG_CPU': '0'}):
            log.last = time.perf_counter()
            log._tick()
            log.last = time.perf_counter() - 2.0
            log._tick()
        line = [w for w in written if w.startswith('freeze ')][0]
        self.assertNotIn('cpu_ms', line)


if __name__ == '__main__':
    unittest.main()
