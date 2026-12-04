# -*- coding: utf-8 -*-
"""IME の確定の受付の、画面に触らない部分（ime_intake_core・2026-11-29 06:52Z うにさん「キー入力と IME の受け口を、画面の
クラスから切り出す」・取りまとめ 06:54Z「画面なしで試せる形、届く順を入れ替えた試験、補正の答えは変えない」・CN_IME_INTAKE_CORE）。
・見回り（_ime_reading_tick）が読んだ値の並びを、画面なしで CompositionTracker に流し、覚える対・先読み・終わりが決まること
・届く順の入れ替え: 確定の知らせ（ime_events・ime_burst）が見回りより先でも後でも、覚える対は同じ（覚える側は同じ対を2回でも
  1回分）。確定の表記を見回りが取り逃した時だけ、直前の変換中の字で照合する
・画面の側（input_intake._ime_reading_tick）は、前の書き方（CN_IME_INTAKE_CORE=0）と同じ呼び出しを同じ順にする（答えは同じ）
作り物の本体・作り物の IME の値。窓は作らない。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import ime_intake_core as CORE

KANA = lambda t: bool(t) and all('ぁ' <= c <= 'ゖ' or c == 'ー' for c in t)


def got(comp='', reading='', result='', result_reading=''):
    return dict(comp=comp, comp_reading=reading, result=result, result_reading=result_reading)


# 「かいぎ」を打って「会議」に変換して確定する見回りの並び
TYPING = [(True, got('か', 'か')), (True, got('かい', 'かい')), (True, got('かいぎ', 'かいぎ')),
          (True, got('会議', 'かいぎ')), (False, got('', '', '会議', 'かいぎ')), (False, got())]


class Tracker(unittest.TestCase):
    def run_steps(self, steps):
        t = CORE.CompositionTracker(KANA)
        return t, [t.step(a, g) for a, g in steps]

    def test_one_commit(self):
        t, out = self.run_steps(TYPING)
        self.assertTrue(out[0].started)
        self.assertEqual(sum(s.started for s in out), 1)
        self.assertEqual(out[2].speculate, ('かいぎ', 'かいぎ'))
        pairs = [p for s in out for p in s.pairs]
        self.assertEqual(pairs, [('会議', 'かいぎ', False)])
        self.assertTrue(out[4].ended)
        self.assertEqual((t.comp, t.comp_reading, t.first_kana, t.last_result), ('', '', '', ''))

    def test_result_missed_falls_back_to_the_last_composition(self):
        steps = TYPING[:4] + [(False, got())]                               # 確定の表記を取り逃した
        _t, out = self.run_steps(steps)
        pairs = [p for s in out for p in s.pairs]
        self.assertEqual(pairs, [('会議', 'かいぎ', True)])                 # 本文に入った時だけ覚える照合

    def test_clauses_commit_one_by_one(self):
        steps = [(True, got('はるがきた', 'はるがきた')), (True, got('来た', 'きた', '春が', 'はるが')),
                 (False, got('', '', '来た', 'きた'))]
        _t, out = self.run_steps(steps)
        self.assertEqual([p for s in out for p in s.pairs], [('春が', 'はるが', False), ('来た', 'きた', False)])

    def test_same_result_twice_is_one_pair(self):
        steps = [(True, got('かいぎ', 'かいぎ')), (True, got('', '', '会議', 'かいぎ')), (False, got('', '', '会議', 'かいぎ'))]
        _t, out = self.run_steps(steps)
        self.assertEqual([p for s in out for p in s.pairs], [('会議', 'かいぎ', False)])

    def test_unreadable_context_is_not_a_commit(self):
        t, out = self.run_steps([(True, got('か', 'か')), (True, None), (None, None)])
        self.assertEqual([p for s in out for p in s.pairs], [])
        self.assertTrue(out[1].fast and out[2].fast)
        self.assertEqual(t.comp, 'か')

    def test_order_of_arrival_does_not_change_what_is_remembered(self):
        # 確定の知らせ（窓の手続き）が先・見回りが先・二重に届く、の3通りで、覚える側に残る対は同じ
        def remembered(order):
            book = []
            remember = lambda s, r: (s, r) not in book and book.append((s, r))   # ime_readings.remember: 同じ対は1回分
            t = CORE.CompositionTracker(KANA)
            for source, value in order:
                if source == 'event':
                    remember(*value)
                else:
                    for s, r, _req in t.step(*value).pairs:
                        remember(s, r)
            return book
        event = ('event', ('会議', 'かいぎ'))
        polls = [('poll', step) for step in TYPING]
        first = remembered([event] + polls)
        last = remembered(polls + [event])
        twice = remembered(polls[:4] + [event] + polls[4:] + [event])
        self.assertEqual(first, [('会議', 'かいぎ')])
        self.assertEqual(first, last)
        self.assertEqual(first, twice)


class SameAsBefore(unittest.TestCase):
    """画面の側（input_intake._ime_reading_tick）が、前の書き方と同じ呼び出しを同じ順にする。"""

    def run_tick(self, switch, steps):
        import input_intake
        calls = []
        app = NS(_IME_POLL_IDLE_MS=150, _IME_POLL_ACTIVE_MS=30, _ime_text_queue=[], _drop_icon_pending=False,
                 _ime_comp='', _ime_comp_reading='', _ime_first_kana='', _ime_last_result='', _typing_pointer=None,
                 editor=NS(winfo_id=lambda: 1), _unified_autofix_waiting_ime=False, _after_id=None)
        app._take_ime_commits = lambda: None
        app._remember_ime_pair = lambda s, r, require_insertion=False: calls.append(('pair', s, r, require_insertion))
        app._on_change = lambda: calls.append(('change',))
        delays = []
        app.root = NS(after=lambda ms, fn: delays.append(ms) or 'job')
        it = iter(steps)
        current = [None]

        def active(hwnd):
            current[0] = next(it)
            return current[0][0]
        with mock.patch.dict(os.environ, {'CN_IME_INTAKE_CORE': switch}), \
                mock.patch.object(input_intake, 'CorrectNoteApp', NS(_drain_ime_result_events=lambda self: False), create=True), \
                mock.patch.object(input_intake, 'ime_readings_kana', KANA, create=True), \
                mock.patch('ime_watch.composition_active', active), \
                mock.patch('ime_watch.read_composition', lambda hwnd: current[0][1]), \
                mock.patch('ime_watch.app_behind', lambda: False), \
                mock.patch('analysis_work_app.drain_quick_readings', lambda app: False), \
                mock.patch('analysis_work_app.token', lambda app: 'work'), \
                mock.patch('ime_speculation.speculate', lambda app, comp, reading: calls.append(('spec', comp, reading))):
            for _ in steps:
                input_intake._ime_reading_tick(app)
        state = (app._ime_comp, app._ime_comp_reading, app._ime_first_kana, app._ime_last_result,
                 getattr(app, '_ime_origin_work', 'unset'))
        return calls, delays, state

    def test_same_calls_as_the_old_form(self):
        for steps in (TYPING, TYPING[:4] + [(False, got())],
                      [(True, got('はるがきた', 'はるがきた')), (True, got('来た', 'きた', '春が', 'はるが')),
                       (False, got('', '', '来た', 'きた')), (None, None)]):
            old = self.run_tick('0', steps)
            new = self.run_tick('', steps)
            self.assertEqual(new, old)


if __name__ == '__main__':
    unittest.main()
