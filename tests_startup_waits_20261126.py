# -*- coding: utf-8 -*-
"""起動の止まりを減らす（2026-11-26 取りまとめ「応答の待ち時間」・答えは変えない）。窓は作らない。

1. 名詞の下ごしらえ（auto_candidates.warm_nouns）の1回の仕事に時間の上限（WARM_STEP_BUDGET_S）。前は4行ずつで、最初の
   1回は読みの表（助数詞の読み）を作るのと重なり 0.3〜0.44 秒本体が止まった。上限を超えたら次の回へ回す（数える行と
   答えは同じ）。CN_AUTO_NOUN_WARM_BUDGET=0 で前の形（4行ずつ）
2. 助数詞の読みの表（reading_segments の native_counter_readings ほか・一度だけ作る）を、下ごしらえの前に裏の糸で作る。
   糸が作っている間は、下ごしらえは待つ（同じ表を二度作らない）。CN_AUTO_NOUN_WARM_TABLES_THREAD=0 で前の形
3. ファイルのドロップの受け口（_setup_file_drop の _attach）は、窓がもう映っていれば update_idletasks を呼ばない
   （_window_hwnd_win32 と同じ・2026-10-27）。前は窓が出た直後に、待っている描き直しを全部その場で回して 0.46 秒止まった。
   CN_DROP_ATTACH_NO_IDLE=0 で前の形
"""
import os
import threading
import time
import unittest
from unittest import mock

import auto_candidates as AC


class FakeWidget:
    def __init__(self, lines, row=1):
        self.lines = lines
        self.row = row

    def get(self, a, b=None):
        if a == 'insert linestart':
            return ''
        if a == '1.0' and b == '3.0':
            return '\n'.join(self.lines[:2])
        r = int(a.split('.')[0])
        return self.lines[r - 1]

    def index(self, what):
        if what == 'insert':
            return '%d.0' % self.row
        return '%d.0' % len(self.lines)


class FakeRoot:
    def __init__(self):
        self.jobs = []

    def after(self, ms, fn):
        self.jobs.append((ms, fn))
        return 'job%d' % len(self.jobs)

    def after_cancel(self, job):
        pass


class FakeApp:
    def __init__(self):
        self.root = FakeRoot()
        self._noun_warm_job = None


def run_all(app, limit=500):
    steps = 0
    while app.root.jobs and steps < limit:
        ms, fn = app.root.jobs.pop(0)
        fn()
        steps += 1
    return steps


class WarmBudget(unittest.TestCase):
    # 2026-11-30 うにさん 23:45Z カード「作り替える」（本体が形態素の表を読まない形）: 本体の名詞の下ごしらえは無くなった（行の名詞は
    # 解析の子の答えから取る・row_nouns・tests_row_nouns_child_20261130）。ここは前の形（CN_ROW_NOUNS_CHILD=0）の下ごしらえを見る
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_ROW_NOUNS_CHILD': '0'})
        p.start()
        self.addCleanup(p.stop)
        import f5_predict
        self.F = f5_predict
        self.memo = dict(f5_predict._NOUN_MEMO)
        f5_predict._NOUN_MEMO.clear()

    def tearDown(self):
        self.F._NOUN_MEMO.clear()
        self.F._NOUN_MEMO.update(self.memo)

    def slow_rows(self, delay):
        seen = []

        def fake(line):
            seen.append(line)
            t = time.perf_counter()
            time.sleep(delay)
            self.row_max = max(getattr(self, 'row_max', 0.0), time.perf_counter() - t)
            self.F._NOUN_MEMO[line] = []
            return []
        return seen, fake

    def test_a_step_stops_at_the_budget_and_all_rows_are_still_counted(self):
        lines = ['%d行目の作った文です。' % i for i in range(1, 30)]
        seen, fake = self.slow_rows(0.02)
        app = FakeApp()
        with mock.patch.dict(os.environ, {'CN_AUTO_NOUN_WARM_BUDGET': '', 'CN_AUTO_NOUN_WARM_TABLES_THREAD': '0'}), \
                mock.patch.object(self.F, '_row_nouns', fake), mock.patch.object(self.F, 'clip_nouns_on', lambda: True):
            AC.warm_nouns(app, FakeWidget(lines, row=10))
            longest = 0.0
            while app.root.jobs:
                ms, fn = app.root.jobs.pop(0)
                t = time.perf_counter()
                fn()
                longest = max(longest, time.perf_counter() - t)
        self.assertLess(longest, AC.WARM_STEP_BUDGET_S + self.row_max + 0.01)   # 1回の仕事は上限＋1行まで（Windows の sleep は長めに寝る）
        self.assertGreater(len(seen), 4)
        want = [l for l in lines[max(0, 10 - 1 - self.F.AROUND_ROWS):10 + self.F.AROUND_ROWS] if l.strip()]
        self.assertEqual(seen, want)                                 # 数える行と順番は前と同じ

    def test_switch_off_counts_four_rows_per_step(self):
        lines = ['%d行目の作った文です。' % i for i in range(1, 30)]
        seen, fake = self.slow_rows(0.0)
        app = FakeApp()
        counts = []
        with mock.patch.dict(os.environ, {'CN_AUTO_NOUN_WARM_BUDGET': '0', 'CN_AUTO_NOUN_WARM_TABLES_THREAD': '0'}), \
                mock.patch.object(self.F, '_row_nouns', fake), mock.patch.object(self.F, 'clip_nouns_on', lambda: True):
            AC.warm_nouns(app, FakeWidget(lines, row=10))
            while app.root.jobs:
                ms, fn = app.root.jobs.pop(0)
                n = len(seen)
                fn()
                counts.append(len(seen) - n)
        self.assertTrue(all(c == AC.WARM_ROWS_PER_STEP for c in counts[:-1]), counts)

    def test_tables_are_built_off_the_main_thread_and_steps_wait(self):
        built = []
        gate = threading.Event()

        def fake_build():
            built.append(threading.current_thread() is not threading.main_thread())
            gate.wait(2)
        lines = ['%d行目の作った文です。' % i for i in range(1, 8)]
        seen, fake = self.slow_rows(0.0)
        app = FakeApp()
        with mock.patch.dict(os.environ, {'CN_AUTO_NOUN_WARM_BUDGET': '', 'CN_AUTO_NOUN_WARM_TABLES_THREAD': ''}), \
                mock.patch.object(AC, '_build_tables', fake_build), mock.patch.object(AC, '_TABLES', {}), \
                mock.patch.object(self.F, '_row_nouns', fake), mock.patch.object(self.F, 'clip_nouns_on', lambda: True):
            AC.warm_nouns(app, FakeWidget(lines, row=3))
            for _ in range(3):                      # 表を作っている間は数えない（待って次の回へ）
                ms, fn = app.root.jobs.pop(0)
                fn()
                self.assertEqual(seen, [])
                time.sleep(0.01)
            gate.set()
            AC._TABLES['thread'].join(2)
            run_all(app)
        self.assertEqual(built, [True])
        self.assertEqual(len(seen), len([l for l in lines if l.strip()]))

    def test_real_tables_give_the_same_answer(self):
        import reading_segments as RS
        AC._build_tables()
        self.assertTrue(RS.native_counted_surface_readings())       # 一度作った表をそのまま使う（lru_cache）
        self.assertIs(RS.native_counted_surface_readings(), RS.native_counted_surface_readings())


class DropAttach(unittest.TestCase):
    def test_source_skips_idle_pass_when_mapped(self):
        import inspect
        import app
        src = inspect.getsource(app.CorrectNoteApp._setup_file_drop)
        self.assertIn("CN_DROP_ATTACH_NO_IDLE", src)
        self.assertIn("winfo_ismapped()", src)


if __name__ == '__main__':
    unittest.main()
