# -*- coding: utf-8 -*-
"""ローマ字の読み方の型を解析の子へ届ける（2026-11-27 取りまとめ・CN_ROMAJI_IME_TO_CHILD）。子は IME に尋ねず、頼み（task）に
載った型の名前で romaji_table.profile_table() を引く。型は糸ごと（同じプロセスの中で糸の Worker が動いても、本体の糸の
読み方は動かない）。作り物の設定・作り物の頼みだけ。窓は作らない。"""
import os
import threading
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import romaji_ime as RI
import romaji_table as R


class FakeSettings(dict):
    def get(self, k, d=None):
        return dict.get(self, k, d)


class ToChild(unittest.TestCase):
    def tearDown(self):
        RI.set_setting('auto')
        RI._detected = None
        RI.use_child_profile(None)

    def env(self, **kw):
        base = {'CN_ROMAJI_PROFILE': '', 'CN_ROMAJI_IME_SETTING': '', 'CN_ROMAJI_IME_TO_CHILD': ''}
        base.update(kw)
        return mock.patch.dict(os.environ, base)

    def test_task_carries_the_resolved_profile(self):
        RI.set_setting('auto')
        RI.tick(lambda: 'Google 日本語入力')
        with self.env():
            self.assertEqual(RI.task_profile(), 'google')
            RI.set_setting('atok')
            self.assertEqual(RI.task_profile(), 'atok')
        with self.env(CN_ROMAJI_IME_TO_CHILD='0'):
            self.assertIsNone(RI.task_profile())

    def test_line_and_quick_tasks_have_it(self):
        import inspect
        import analysis_async
        import quick_analysis
        self.assertIn('romaji_profile=romaji_ime.task_profile()', inspect.getsource(analysis_async.line_task))
        self.assertGreaterEqual(inspect.getsource(analysis_async).count('romaji_profile=romaji_ime.task_profile()'), 2)
        self.assertIn('romaji_profile=romaji_ime.task_profile()', inspect.getsource(quick_analysis))
        self.assertIs(analysis_async.romaji_ime, RI)           # 頼みを作る所で名前が引ける（11-27: import が抜けて落ちた）
        self.assertIs(quick_analysis.romaji_ime, RI)

    def test_worker_reads_with_the_task_profile_without_asking_the_ime(self):
        import analysis_worker
        asked = []
        with self.env(), mock.patch.object(RI, 'active_ime_name', lambda: asked.append(1)):
            got = []

            def child():
                analysis_worker.apply_romaji_profile(dict(kind='line', romaji_profile='google'))
                got.append((R.profile_name(), R.profile_table()['xka']))
                analysis_worker.apply_romaji_profile(dict(kind='line'))          # 載っていない頼み（前の形の本体）
                got.append(R.profile_name())
            th = threading.Thread(target=child)
            th.start(); th.join()
            self.assertEqual(got, [('google', 'ヵ'), 'ms_ime'])
            self.assertEqual(R.profile_name(), 'ms_ime')       # 本体の糸の読み方は動かない
        self.assertEqual(asked, [])

    def test_execute_applies_it_first(self):
        import inspect
        import analysis_worker
        src = inspect.getsource(analysis_worker.Runtime.execute)
        self.assertIn('apply_romaji_profile(task)', src)

    def test_switch_off_ignores_the_task(self):
        import analysis_worker
        with self.env(CN_ROMAJI_IME_TO_CHILD='0'):
            got = []

            def child():
                analysis_worker.apply_romaji_profile(dict(kind='line', romaji_profile='google'))
                got.append(R.profile_name())
            th = threading.Thread(target=child)
            th.start(); th.join()
        self.assertEqual(got, ['ms_ime'])

    def test_bad_name_is_ignored(self):
        import analysis_worker
        with self.env():
            got = []

            def child():
                analysis_worker.apply_romaji_profile(dict(kind='line', romaji_profile='nonsense'))
                got.append(R.profile_name())
            th = threading.Thread(target=child)
            th.start(); th.join()
        self.assertEqual(got, ['ms_ime'])


if __name__ == '__main__':
    unittest.main()
