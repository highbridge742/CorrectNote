# -*- coding: utf-8 -*-
"""タッチの1本指のなぞりで、指を離した後も慣性でしばらくスクロールを続ける（2026-11-30 05:53Z うにさん「タッチスクリーン1本指で
スクロールできたが、指を離した瞬間にスクロールが止まる。慣性でしばらく続ける」・touch_inertia・CN_TOUCH_INERTIA）。
・なぞりの間、指の縦の動きを時刻と一緒に控える（paper_window.touch_step・窓の手続きの中・Tk を呼ばない）
・指を離したら、離す直前の約100ms の動きから速さを求め、その速さで続けて少しずつ遅くして止める（ScrollInertia.fling・
  約16ms で 0.95倍の割合で減る）。動きが遅い・離す前に指が止まっていた時は続けない
・惰性の途中で新しいタッチ・キー・ホイール・クリックがあったら止める（ScrollInertia の止め方のまま・ホイールは wheel が止める）。
  上下の端に届いたら止める（_scroll_pixels が動かなかった）
・本文の欄と補正欄・行番号は一緒に動く（app._scroll_pixels・右ドラッグの惰性と同じ道）。本体の糸を止めない（after で回す）
CN_TOUCH_INERTIA=0 で前の形（離したら止まる）。作り物の時計・作り物の欄。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import paper_window as P
from scroll_inertia import ScrollInertia


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


class Samples(unittest.TestCase):
    def test_drag_records_motion_and_release(self):
        clock = Clock()
        state = {}
        with mock.patch.object(P, '_now', clock):
            P.touch_step(state, P.WM_LBUTTONDOWN, 300, True)
            self.assertTrue(P.touch_active_state(state))
            for k in range(1, 6):
                clock.now += 0.016
                P.touch_step(state, P.WM_MOUSEMOVE, 300 - 10 * k, True)     # 指を上へ 10px ずつ
            clock.now += 0.005
            P.touch_step(state, P.WM_LBUTTONUP, 250, True)
        self.assertFalse(P.touch_active_state(state))
        at, samples = state['released']
        self.assertAlmostEqual(at, clock.now)
        self.assertEqual([d for _t, d in samples], [-10] * 5)

    def test_gesture_pan_records_too(self):
        clock = Clock()
        state = {}
        with mock.patch.object(P, '_now', clock):
            P.touch_step(state, P.WM_GESTURE, 0, True, gesture_y=400)
            for k in range(1, 4):
                clock.now += 0.016
                P.touch_step(state, P.WM_GESTURE, 0, True, gesture_y=400 + 12 * k)
            self.assertTrue(P.touch_active_state(state))
            P.gesture_end(state)
        self.assertFalse(P.touch_active_state(state))
        self.assertEqual([d for _t, d in state['released'][1]], [12, 12, 12])


class Velocity(unittest.TestCase):
    def test_speed_from_the_last_100ms(self):
        import touch_inertia as T
        samples = [(100.0 + 0.016 * k, -10) for k in range(1, 9)]
        v = T.finger_velocity(samples, released_at=100.0 + 0.016 * 8 + 0.005)
        self.assertAlmostEqual(v, -10 / 0.016, delta=60)              # 指は上へ約 625px/秒
        self.assertIsNone(T.finger_velocity(samples, released_at=100.0 + 0.016 * 8 + 0.2))   # 離す前に止まっていた
        self.assertIsNone(T.finger_velocity([(100.0, -1), (100.05, -1)], released_at=100.06))   # 遅い
        self.assertIsNone(T.finger_velocity([(100.0, -30)], released_at=100.01))                # 1つだけ

    def test_release_starts_a_fling_in_the_scroll_direction(self):
        import touch_inertia as T
        flings = []
        app = NS(_scroll_inertia=NS(fling=lambda v: flings.append(v)), _get_line_height=lambda: 24)
        samples = [(100.0 + 0.016 * k, -10) for k in range(1, 9)]
        with mock.patch.dict(os.environ, {'CN_TOUCH_INERTIA': ''}):
            self.assertTrue(T.release(app, (100.0 + 0.016 * 8 + 0.005, samples)))
        self.assertEqual(len(flings), 1)
        self.assertGreater(flings[0], 0)                                # 指を上へ＝本文は下へ送る（正の画素）
        with mock.patch.dict(os.environ, {'CN_TOUCH_INERTIA': '0'}):
            self.assertFalse(T.release(app, (100.0 + 0.016 * 8 + 0.005, samples)))
        self.assertEqual(len(flings), 1)


class Fling(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.jobs = {}
        self.n = 0
        self.pixels = []
        self.at_end = False

        def after(delay, call):
            self.n += 1
            self.jobs[self.n] = (self.now + delay / 1000.0, call)
            return self.n
        root = NS(after=after, after_cancel=lambda key: self.jobs.pop(key, None))

        def scroll(n):
            if self.at_end:
                return False
            self.pixels.append(n)
            return True
        self.owner = object()
        self.s = ScrollInertia(root, scroll, lambda: self.owner, lambda: self.now)

    def advance(self, seconds):
        end = self.now + seconds
        while self.jobs:
            key, (at, call) = min(self.jobs.items(), key=lambda item: item[1][0])
            if at > end:
                break
            self.now = at
            del self.jobs[key]
            call()
        self.now = end

    def test_glides_and_slows_then_stops(self):
        self.s.fling(1000.0)                                  # 1000px/秒
        self.advance(0.05)
        early = sum(self.pixels)
        self.assertGreater(early, 20)
        self.advance(3.0)
        total = sum(self.pixels)
        self.assertGreater(total, 200)                       # 速さ × 約0.31秒 ぶん進む
        self.assertLess(total, 400)
        self.assertFalse(self.jobs)
        self.assertIsNone(self.s.kind)

    def test_stops_at_the_end_and_on_cancel(self):
        self.s.fling(1000.0)
        self.advance(0.05)
        self.at_end = True
        self.advance(0.05)
        self.assertFalse(self.jobs)                          # 端に届いた
        self.s.fling(-800.0)
        self.advance(0.03)
        self.s.cancel()                                      # キー・クリック・新しいタッチ（install の束縛が呼ぶ）
        self.assertFalse(self.jobs)

    def test_wheel_takes_over(self):
        self.s.fling(1000.0)
        self.advance(0.03)
        self.s.wheel(40)                                     # ホイール: 惰性はやめてホイールの動きに
        self.assertEqual(self.s.kind, 'wheel')


if __name__ == '__main__':
    unittest.main()
