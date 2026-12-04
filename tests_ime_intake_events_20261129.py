# -*- coding: utf-8 -*-
"""IME の確定の受付の切り出し 区切り2（2026-11-29・ime_intake_core・取りまとめ 07:08Z「先に前の書き方との突き合わせの試験（本文に
入った範囲と打鍵の結び付き・再入力変換の読み・二重／取り逃し・届く順の入れ替え）を作り、通ることを確かめてから ime_events・ime_burst
の受付を同じ部品に寄せる」・CN_IME_INTAKE_CORE）。
・確定の知らせ（ime_events）の受付: 知らせの対と、本文に入った範囲（ranges.take）と、確定ごとの打鍵から、「覚える対」と「本文の
  記録へ渡す確定（範囲・表記・読み・打鍵）」を決めるところを ime_intake_core.plan_event_commits に移す
・ime_burst の時刻: 確定の知らせが届いた時刻（打鍵を前後の確定に分ける）と、来なかった確定を待たない長さを ime_intake_core の
  関数に移す
・画面の側（input_intake._drain_ime_result_events・_commit_time_ms・ime_burst.Watch.arriving）は、前の書き方（=0）と同じ呼び出しを
  同じ順にし、同じ値を返す（突き合わせ）
作り物の本体・作り物の知らせ。窓は作らない。"""
import os
import time
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import ime_intake_core as CORE


class Ranges:
    def __init__(self, taken):
        self.taken = list(taken)

    def take(self, owner, text):
        out, self.taken = self.taken, []
        return out


class Events:
    def __init__(self, pairs, taken):
        self.pairs = list(pairs)
        self.ranges = Ranges(taken)

    def take(self):
        out, self.pairs = self.pairs, []
        return out


class Doc:
    def __init__(self):
        self.owner = 'owner'
        self.text = '昼から打ち合わせをします'
        self.calls = []

    def remember(self, start, end, surface, reading, strokes, shifts):
        self.calls.append((start, end, surface, reading, tuple(strokes), tuple(shifts)))
        return True


def fake_app(pairs, taken, keys_by_count):
    calls = []
    app = NS(_ime_result_events=Events(pairs, taken), _input_document=Doc(), calls=calls,
             settings=NS(get=lambda k: 'kana'))
    app._remember_ime_pair = lambda s, r, require_insertion=False, bind_occurrence=True: calls.append(
        ('pair', s, r, bind_occurrence))
    app._commit_strokes_for = lambda taken: keys_by_count(taken)
    return app


KEYS = ((('k', 1.0), ('a', 2.0)), ((0.5, 1.5),))


class SameAsBefore(unittest.TestCase):
    def run_drain(self, switch, pairs, taken, keys):
        import input_intake
        app = fake_app(pairs, taken, keys)
        with mock.patch.dict(os.environ, {'CN_IME_INTAKE_CORE': switch}), \
                mock.patch('analysis_work_app.owner', lambda app: 'owner'), \
                mock.patch('commit_digits.remember', side_effect=RuntimeError('fall back')):     # 本文の記録へ直に
            got = input_intake._drain_ime_result_events(app)
        return got, app.calls, app._input_document.calls, getattr(app, '_work_epoch', 0)

    def test_same_as_the_old_form(self):
        cases = [
            ([('打ち合わせ', 'うちあわせ')], [(3, 8, '打ち合わせ', 'うちあわせ')], lambda t: [KEYS] * len(t)),    # 1つの確定
            ([('春が', 'はるが'), ('来た', 'きた')], [(0, 2, '春が', 'はるが'), (2, 4, '来た', 'きた')],
             lambda t: [((('h', 1.0),), ()), ((('k', 2.0),), ())]),                                              # 文節ごと
            ([('会議', 'かいぎ')], [], lambda t: []),                                                            # 範囲がまだ無い
            ([], [(0, 2, '会議', 'かいぎ')], lambda t: [((), ())]),                                              # 打鍵の取り逃し
            ([('会議', 'かいぎ'), ('会議', 'かいぎ')], [(0, 2, '会議', 'かいぎ')], lambda t: [KEYS]),            # 二重の知らせ
            ([], [], lambda t: []),
        ]
        for pairs, taken, keys in cases:
            old = self.run_drain('0', pairs, taken, keys)
            new = self.run_drain('', pairs, taken, keys)
            self.assertEqual(new, old, (pairs, taken))

    def test_plan_without_a_screen(self):
        pair_calls, doc_calls = CORE.plan_event_commits([('会議', 'かいぎ')], [(0, 2, '会議', 'かいぎ')], lambda t: [KEYS])
        self.assertEqual(pair_calls, [('会議', 'かいぎ')])
        self.assertEqual(doc_calls, [(0, 2, '会議', 'かいぎ', KEYS[0], KEYS[1])])


class Times(unittest.TestCase):
    def test_commit_time(self):
        # 知らせが届いたのは 0.2秒前（monotonic）。perf の今が 5秒なら、届いた時刻は 4800ms ＋余裕
        self.assertAlmostEqual(CORE.commit_time_ms(at=10.0, now=10.2, perf_now_s=5.0, slack_ms=20.0), 5000.0 - 200.0 + 20.0)
        self.assertIsNone(CORE.commit_time_ms(at=0.0, now=10.0, perf_now_s=5.0, slack_ms=20.0))      # 届いていない
        self.assertIsNone(CORE.commit_time_ms(at=8.0, now=10.0, perf_now_s=5.0, slack_ms=20.0))      # 1秒より前

    def test_commit_time_same_as_before(self):
        import input_intake
        for at_ago in (0.0, 0.3, 2.0, None):
            now = time.monotonic()
            watch = NS(_at=(now - at_ago) if at_ago is not None else 0.0)
            app = NS(_ime_burst_watch=watch)
            values = []
            for switch in ('0', ''):
                with mock.patch.dict(os.environ, {'CN_IME_INTAKE_CORE': switch}), \
                        mock.patch('time.monotonic', lambda: now), mock.patch('time.perf_counter', lambda: 100.0):
                    values.append(input_intake._commit_time_ms(app))
            self.assertEqual(values[0], values[1], at_ago)

    def test_arriving_ages_out_same_as_before(self):
        import ime_burst
        for age in (0.1, 0.9, 1.5):
            got = []
            for switch in ('0', ''):
                w = ime_burst.Watch(0)
                w._arriving, w._at = '会議', 50.0
                with mock.patch.dict(os.environ, {'CN_IME_INTAKE_CORE': switch}), \
                        mock.patch('time.monotonic', lambda: 50.0 + age):
                    got.append(w.arriving)
            self.assertEqual(got[0], got[1], age)
        self.assertIsNone(CORE.arriving(value='会議', at=50.0, now=51.5, max_age_s=1.0))
        self.assertEqual(CORE.arriving(value='会議', at=50.0, now=50.5, max_age_s=1.0), '会議')


if __name__ == '__main__':
    unittest.main()
