# -*- coding: utf-8 -*-
"""解析の小分け（_analyze_chunk）で例外が出ても、次の小分けを必ず予約する（2026-11-30 取りまとめ 01:34Z・うにさんのアプリの記録で、
見ているタブの解析が 228/274 行の答えの後に次の頼みを出さないまま止まった形への備え・CN_CHUNK_ERROR_RESUME）。
・例外は quiet_errors に数え（'app.CorrectNoteApp._analyze_chunk#error'）、CHUNK_ERROR_RETRY_MS 後に次の小分けを予約する
・解析の記録（analysis_trace・印がある時だけ・字なし）に、例外の種類の名前・閉じる見分けの先送りとその訳・タブ替えを書く
CN_CHUNK_ERROR_RESUME=0 で前の形（例外は外へ出て、次の予約が無くなる）。作り物の root。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import app as A


class Resume(unittest.TestCase):
    def make(self):
        jobs = []
        root = NS(after=lambda ms, fn: jobs.append((ms, fn)) or len(jobs))
        a = NS(root=root, _analyze_job=None, _closing=False, _analyze_todo=[1, 2, 3], _analyze_pos=1,
               CHUNK_ERROR_RETRY_MS=A.CorrectNoteApp.__dict__.get('CHUNK_ERROR_RETRY_MS', 1000))

        def boom():
            raise ValueError('x')
        a._analyze_chunk_body = boom
        a._analyze_chunk = lambda: A.CorrectNoteApp._analyze_chunk(a)
        return a, jobs

    def test_error_reschedules_and_counts(self):
        a, jobs = self.make()
        noted = []
        with mock.patch.dict(os.environ, {'CN_CHUNK_ERROR_RESUME': ''}), \
                mock.patch.object(A, '_quiet', lambda where: noted.append(where)):
            A.CorrectNoteApp._analyze_chunk(a)
        self.assertEqual(noted, ['app.CorrectNoteApp._analyze_chunk#error'])
        self.assertEqual([ms for ms, _fn in jobs], [a.CHUNK_ERROR_RETRY_MS])
        self.assertIsNotNone(a._analyze_job)

    def test_no_retry_when_done_or_closing(self):
        a, jobs = self.make()
        a._analyze_pos = 3
        with mock.patch.object(A, '_quiet', lambda where: None):
            A.CorrectNoteApp._analyze_chunk(a)
        self.assertEqual(jobs, [])
        a, jobs = self.make()
        a._closing = True
        with mock.patch.object(A, '_quiet', lambda where: None):
            A.CorrectNoteApp._analyze_chunk(a)
        self.assertEqual(jobs, [])

    def test_switch_off_raises(self):
        a, jobs = self.make()
        with mock.patch.dict(os.environ, {'CN_CHUNK_ERROR_RESUME': '0'}):
            with self.assertRaises(ValueError):
                A.CorrectNoteApp._analyze_chunk(a)


class Trace(unittest.TestCase):
    def test_events_are_written_without_text(self):
        import analysis_trace_log as T
        lines = []
        with mock.patch.object(T, 'log_on', lambda: True), mock.patch.object(T, '_write', lambda line, here=None: lines.append(line)):
            T.note('chunk_error', error='ValueError', pos='1/3')
            T.note('release_postpone', request=True, plan=False, background=False)
            T.note('tab_switch', frm=2, to=5)
        self.assertEqual([l.split(' ', 2)[1] for l in lines], ['chunk_error', 'release_postpone', 'tab_switch'])
        self.assertIn('error=ValueError', lines[0])
        self.assertIn('request=True', lines[1])
        with mock.patch.object(T, 'log_on', lambda: False), mock.patch.object(T, '_write', lambda line, here=None: lines.append(line)):
            T.note('tab_switch', frm=1, to=2)
        self.assertEqual(len(lines), 3)                                  # 印が無ければ書かない

    def test_release_postpone_is_noted(self):
        import memory_usage as M
        import analysis_trace_log as T
        notes = []
        jobs = {}

        def after(ms, fn):
            jobs[len(jobs) + 1] = (ms, fn)
            return len(jobs)
        settings = {'memory_usage': M.MEMORY_MID}
        worker = NS(close=lambda: None, trim_memory=lambda: True)
        app = NS(root=NS(after=after, after_cancel=lambda j: jobs.pop(j, None)), settings=NS(get=settings.get),
                 _correction_worker=worker, _worker_state='s', _async_request=(('line',), 1),
                 _async_context_scope=None, _async_background_request=None, _closing=False,
                 _foreground_analysis_pending=lambda: True)
        with mock.patch.object(T, 'note', lambda event, **k: notes.append((event, k))):
            M.queue_release(app, 'foreground')
            ms, fn = [v for v in jobs.values() if v[0] == M.IDLE_RELEASE_KEPT_MS][0]
            fn()
        self.assertEqual(notes[0][0], 'release_postpone')
        self.assertTrue(notes[0][1]['request'])


if __name__ == '__main__':
    unittest.main()
