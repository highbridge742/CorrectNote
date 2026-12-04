# -*- coding: utf-8 -*-
"""初回の準備（語を集める）の間は、助数詞の読みの表を裏の糸で作り始めない（2026-11-28・CN_AUTO_NOUN_WARM_AFTER_SETUP）。

見回りで tests_gui_initial_setup（初回の準備中のタブ替え＋打鍵が 250ms 未満）が 280〜340ms で落ちていた。時計で分けると、
タブ替えの 230ms の間にプロセスの CPU は 530ms 使っていて、本体の糸と一緒に裏の糸 cn-warm-tables（auto_candidates が
周りの名詞の下ごしらえの前に作る reading_segments の表・約0.3秒）が動いていた。同じプロセスの糸なので、本体の糸が待たされる。
初回の準備の間（app._initial_setup がある間）は作り始めず、終わってから作る（表の中身・下ごしらえの答えは同じ）。
作り物の本体だけ。窓・糸は作らない。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import auto_candidates as AC


class Thread:
    started = []

    def __init__(self, target=None, name=None, daemon=None):
        self.name = name

    def start(self):
        Thread.started.append(self.name)

    def is_alive(self):
        return True


class WarmAfterSetup(unittest.TestCase):
    def setUp(self):
        Thread.started = []
        p = mock.patch.dict(AC._TABLES, {}, clear=True)
        p.start()
        self.addCleanup(p.stop)
        q = mock.patch('threading.Thread', Thread)
        q.start()
        self.addCleanup(q.stop)
        e = mock.patch.dict(os.environ, {'CN_AUTO_NOUN_WARM_AFTER_SETUP': '', 'CN_AUTO_NOUN_WARM_TABLES_THREAD': ''})
        e.start()
        self.addCleanup(e.stop)

    def test_not_during_the_first_run_setup(self):
        app = NS(_initial_setup={'worker': object()})
        self.assertFalse(AC._tables_ready(app))
        self.assertEqual(Thread.started, [])

    def test_not_during_the_startup_warmup(self):
        app = NS(_initial_setup=None, _warmup=object())
        self.assertFalse(AC._tables_ready(app))
        self.assertEqual(Thread.started, [])

    def test_after_the_setup(self):
        app = NS(_initial_setup=None, _warmup=None)
        self.assertFalse(AC._tables_ready(app))
        self.assertEqual(Thread.started, ['cn-warm-tables'])

    def test_switch_off_is_the_old_form(self):
        app = NS(_initial_setup={'worker': object()})
        with mock.patch.dict(os.environ, {'CN_AUTO_NOUN_WARM_AFTER_SETUP': '0'}):
            AC._tables_ready(app)
        self.assertEqual(Thread.started, ['cn-warm-tables'])


if __name__ == '__main__':
    unittest.main()
