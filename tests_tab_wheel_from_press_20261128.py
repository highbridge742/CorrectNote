# -*- coding: utf-8 -*-
"""右ボタンを押し直した後の逆向きのホイールは、押し直してからの間合いで跳ね返りかを見る（2026-11-28・CN_TAB_WHEEL_FROM_PRESS）。

tests_gui_tab_wheel の lost_release_first_direction が5回中4回落ちていた（今日の挙動の変更を戻しても5回中5回）。押し直した後の
逆向きを、前のタブ替えを処理した時の時計と比べていたので、間の処理（タブ替え・解析が済むまで待つ）の長さで判定が変わった。
本体の糸が忙しい時にも同じずれが起きる。
・押し直してから REVERSE_MS（30ms）以上たったホイールは、人がもう一度回した物として効かせる（跳ね返りは押し直した直後だけ）
・押し直してすぐの逆向き（試験の quick_new_gesture_reverse_suppressed）・押したままの 30ms 以内の逆向きは今まで通り捨てる
・押した・回した時の Windows の知らせの時刻が両方あればその差で、無ければ処理した時の時計の差で見る
作り物の本体だけ。窓は作らない。"""
import os
import time as _t
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import app

A = app.CorrectNoteApp


def fake():
    moves = []
    a = NS(_tab_wheel_used=False, _tab_wheel_remainder=0, _tab_wheel_last_step=None, _scroll_inertia=None,
           _tab_viewport=None, TAB_WHEEL_SAME_MS=A.TAB_WHEEL_SAME_MS, TAB_WHEEL_REVERSE_MS=A.TAB_WHEEL_REVERSE_MS,
           TAB_WHEEL_STEP=A.TAB_WHEEL_STEP)
    a._close_dropdown = lambda *x, **k: None
    a._drag_release = lambda *x, **k: None
    a._finish_tab_wheel_gesture = lambda: None
    a._next_tab = moves.append
    return a, moves


def wheel(delta):
    return NS(state=0x0400, delta=delta, time=0, widget=None, x_root=0, y_root=0)


def at(seconds):
    # 壁時計（monotonic）と、押し直してからを測る時計（perf_counter）の両方を同じ作り物の時刻に
    return mock.patch.object(app, 'time', mock.Mock(wraps=_t, monotonic=mock.Mock(return_value=seconds),
                                                    perf_counter=mock.Mock(return_value=seconds)))


class FromPress(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_TAB_WHEEL_FROM_PRESS': ''})
        p.start()
        self.addCleanup(p.stop)

    def case(self, last_switch, press, reverse):
        a, moves = fake()
        with at(last_switch):
            A._tab_wheel(a, wheel(120))                  # 前のタブ替え（上へ）
        with at(press):
            A._on_tab_wheel_press(a, NS(time=0))         # 押し直し
        with at(reverse):
            A._tab_wheel(a, wheel(-120))                 # 逆向き（下へ）
        return moves

    def test_reverse_long_after_the_press_switches(self):
        # 前のタブ替えは時計の上では今に近い（間の処理が短い・時刻が先に控えられた）が、押し直してから 0.31秒たっている
        self.assertEqual(self.case(100.300, 99.990, 100.300), [-1, 1])

    def test_reverse_right_after_the_press_is_a_rebound(self):
        self.assertEqual(self.case(100.000, 100.005, 100.020), [-1])

    def test_switch_off_is_the_old_form(self):
        with mock.patch.dict(os.environ, {'CN_TAB_WHEEL_FROM_PRESS': '0'}):
            self.assertEqual(self.case(100.300, 99.990, 100.300), [-1])


if __name__ == '__main__':
    unittest.main()
