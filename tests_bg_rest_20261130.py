# -*- coding: utf-8 -*-
"""見ていないタブの解き直しに休みを入れる（2026-11-29 21:34Z うにさん「メモリ使用量、低・中はB案の休みを入れる」・取りまとめの指示:
裏のタブを1行解いたら、かかった時間と同じだけ休む＝子の CPU 約半分。案A（通常以下）は重ねたまま。高は休まない・analysis_async.bg_rest_on）。
・休むのは裏のタブの求め（background_step が出す求め）だけ。見ているタブ・打った行・見えている範囲・一覧の求めは休まない
・休みの長さ＝その行を頼んでから答えが来るまでの時間。休みの間は次の求めを出さない（届いた答えの受け取りは休まない）
・メモリ使用量の設定は求めのたびに見る（途中で変えたら次の求めから効く）
CN_BG_REST=0 で前の形（休まない）。作り物のアプリと子。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import analysis_async as AA
import memory_usage


class FakeWorker:
    def __init__(self):
        self.serial = 0
        self.sent = []
        self.answers = {}
        self.process = NS(pid=1, is_alive=lambda: True)

    def submit(self, task, data):
        self.serial += 1
        self.sent.append(task.get('kind'))
        return self.serial

    def poll(self, identifier):
        return self.answers.pop(identifier, None)


class Rest(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_BG_REST': ''})
        p.start()
        self.addCleanup(p.stop)
        self.now = [100.0]
        q = mock.patch.object(AA.time, 'monotonic', lambda: self.now[0])
        q.start()
        self.addCleanup(q.stop)
        self.tier = memory_usage.MEMORY_MID
        self.app = NS(settings=NS(get=lambda k: self.tier if k == 'memory_usage' else None))

    def answer_after(self, seconds):
        self.app._async_background_request_at = self.now[0]
        self.now[0] += seconds
        AA.note_background_answer(self.app)

    def test_mid_rests_as_long_as_the_row_took(self):
        self.answer_after(2.0)
        self.assertTrue(AA.bg_resting(self.app))
        self.now[0] += 1.9
        self.assertTrue(AA.bg_resting(self.app))
        self.now[0] += 0.2
        self.assertFalse(AA.bg_resting(self.app))

    def test_low_rests_too(self):
        self.tier = memory_usage.MEMORY_LOW
        self.answer_after(1.0)
        self.assertTrue(AA.bg_resting(self.app))

    def test_high_does_not_rest(self):
        self.tier = memory_usage.MEMORY_HIGH
        self.answer_after(2.0)
        self.assertFalse(AA.bg_resting(self.app))

    def test_tier_change_takes_effect_on_the_next_request(self):
        self.answer_after(2.0)
        self.tier = memory_usage.MEMORY_HIGH
        self.assertFalse(AA.bg_resting(self.app))

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_BG_REST': '0'}):
            self.answer_after(2.0)
            self.assertFalse(AA.bg_resting(self.app))


class InTheStep(unittest.TestCase):
    """background_step: 答えを受け取った後、休みの間は次の行を頼まない。休みが明けたら頼む。"""
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_BG_REST': ''})
        p.start()
        self.addCleanup(p.stop)
        self.now = [100.0]
        q = mock.patch.object(AA.time, 'monotonic', lambda: self.now[0])
        q.start()
        self.addCleanup(q.stop)
        self.worker = FakeWorker()
        settings = {'memory_usage': memory_usage.MEMORY_MID, 'input_method': 'kana'}
        self.app = NS(settings=NS(get=settings.get), _prefetch_worker=self.worker, _correction_worker=None,
                      _worker_state=None, _prefetch_worker_state=None,
                      _async_request=None, _async_background_request=None, recent_words=None)
        for name, value in (('state_key', lambda app: 's'), ('snapshot', lambda app: None),
                            ('child_priority', lambda w, b: False),
                            ('_worker_fields', lambda background, app=None:
                                ('_prefetch_worker', '_prefetch_worker_state', '_async_background_request'))):
            m = mock.patch.object(AA, name, value)
            m.start()
            self.addCleanup(m.stop)
        for name in ('cached_context',):
            m = mock.patch.object(AA, name, lambda app, text: None)
            m.start()
            self.addCleanup(m.stop)
        m = mock.patch.object(AA.shared_rows, 'take_for', lambda *a, **k: None)
        m.start()
        self.addCleanup(m.stop)
        m = mock.patch.object(AA.memory_usage, 'foreground_busy', lambda app: False)
        m.start()
        self.addCleanup(m.stop)
        m = mock.patch.object(AA.memory_usage, 'shares_worker', lambda app: False)
        m.start()
        self.addCleanup(m.stop)
        m = mock.patch.object(AA, 'analysis_context', NS(completed=lambda v: v['result'],
                                                         previous_line_of=lambda lines, i: None,
                                                         Reads=None))
        m.start()
        self.addCleanup(m.stop)
        import context_vec
        m = mock.patch.object(context_vec, 'build_nearby_words', lambda n, i, f: ())
        m.start()
        self.addCleanup(m.stop)
        import boundary_colors
        m = mock.patch.object(boundary_colors, 'remember', lambda app, nav: None)
        m.start()
        self.addCleanup(m.stop)
        lines = ['一行目です', '二行目です', '三行目です']
        self.st = dict(text='\n'.join(lines), lines=lines, results=[None] * 3, pos=0, ctx={'c': 1}, owner='o',
                       words={}, attested={}, units={}, suspect_units={})
        m = mock.patch('tab_analysis.display_pending', lambda r, u, s: r is None)
        m.start()
        self.addCleanup(m.stop)

    def answer(self, seconds):
        identifier = self.app._async_background_request[1]
        self.now[0] += seconds
        self.worker.answers[identifier] = dict(result=dict(original='x', corrected='x'), corrected_units=(), original_units=(),
                                               navigation=None)

    def test_waits_then_asks(self):
        AA.background_step(self.app, self.st)
        self.assertEqual(len(self.worker.sent), 1)
        self.answer(3.0)
        AA.background_step(self.app, self.st)          # 答えを受け取る（休みに入る）
        self.assertEqual(self.st['pos'], 1)
        AA.background_step(self.app, self.st)
        self.assertEqual(len(self.worker.sent), 1)      # 休みの間は頼まない
        self.now[0] += 3.1
        AA.background_step(self.app, self.st)
        self.assertEqual(len(self.worker.sent), 2)

    def test_switch_off_asks_at_once(self):
        with mock.patch.dict(os.environ, {'CN_BG_REST': '0'}):
            AA.background_step(self.app, self.st)
            self.answer(3.0)
            AA.background_step(self.app, self.st)
            AA.background_step(self.app, self.st)
            self.assertEqual(len(self.worker.sent), 2)


if __name__ == '__main__':
    unittest.main()
