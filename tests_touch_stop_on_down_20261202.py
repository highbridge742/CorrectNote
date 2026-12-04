# -*- coding: utf-8 -*-
"""指でスクロールした後の惰性の途中で、もう一度画面に触れたら止める（2026-12-02 05:00Z うにさん「タッチスクリーンで指で
スクロール中に、再度タッチしたらスクロールをとめる」・CN_TOUCH_STOP_ON_DOWN）。
R-20261130-19 の惰性は Tk の <ButtonPress-1> で止める形だったが、本物の指では左の押し（WM_LBUTTONDOWN）は指が触れた時には
来ない（タップか長押しかが決まるまで OS が待つ・なぞりになれば来ない）。指が触れた最初の知らせ（WM_POINTERDOWN・
WM_GESTURE の GID_BEGIN）を窓の手続きで数え（Tk を呼ばない）、惰性の1コマごとにその数が変わっていたら止める。
・触れて離した（タップ）: 止まったまま。そのタップはクリックにしない（カーソルを動かさない・選ばない）
・触れてなぞった: 指でそのままスクロールが続く
・惰性の無い時のタップは今までどおりクリック
本文の欄の手続きの GID_BEGIN は、手続きの GESTUREINFO が _load の argtypes と別の型で、GetGestureInfo が毎回 ArgumentError に
なっていた（読めていなかった）。_load と同じ型で読む。
CN_TOUCH_STOP_ON_DOWN=0 で前の形。窓の手続きの試験は本物の Tk の窓へ作り物の知らせを SendMessage で送る（run_on_desktop で）。"""
import ctypes
import os
import sys
import time
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import paper_window as P
from scroll_inertia import ScrollInertia

WM_POINTERDOWN = 0x0246
TOUCH_EXTRA = 0xFF515700 | 0x80


class FakeLoop:
    def __init__(self):
        self.now = 0.0
        self.jobs = {}
        self.n = 0
        self.pixels = []

    def after(self, delay, call):
        self.n += 1
        self.jobs[self.n] = (self.now + delay / 1000.0, call)
        return self.n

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


class FakeTouch:
    def __init__(self):
        self.downs = 0
        self.flinging = []

    def finger_downs(self):
        return self.downs

    def set_flinging(self, on):
        self.flinging.append(bool(on))


class InertiaStops(unittest.TestCase):
    def make(self, touch):
        loop = FakeLoop()
        root = NS(after=loop.after, after_cancel=lambda key: loop.jobs.pop(key, None))
        owner = object()
        s = ScrollInertia(root, lambda n: loop.pixels.append(n) or True, lambda: owner, lambda: loop.now, touch=touch)
        return loop, s

    def test_a_new_finger_stops_the_glide(self):
        touch = FakeTouch()
        loop, s = self.make(touch)
        s.fling(1500.0)
        loop.advance(0.05)
        moved = sum(loop.pixels)
        self.assertGreater(moved, 0)
        self.assertEqual(touch.flinging[-1], True)            # 惰性の間は「流れている」を窓の手続きへ知らせる
        touch.downs += 1                                       # 指が触れた（窓の手続きが数えた）
        loop.advance(0.03)
        self.assertLessEqual(sum(loop.pixels) - moved, 0)      # 次のコマからもう進まない
        self.assertFalse(loop.jobs)
        self.assertIsNone(s.kind)
        self.assertEqual(touch.flinging[-1], False)

    def test_a_finger_already_down_does_not_stop_the_wheel_it_makes(self):
        touch = FakeTouch()
        touch.downs = 5                                        # 触れた後になぞってホイールが来る
        loop, s = self.make(touch)
        s.wheel(120)
        loop.advance(0.05)
        self.assertTrue(loop.jobs or sum(loop.pixels) > 0)
        self.assertEqual(s.kind, 'wheel')

    def test_switch_off_keeps_the_old_way(self):
        touch = FakeTouch()
        loop, s = self.make(touch)
        with mock.patch.dict(os.environ, {'CN_TOUCH_STOP_ON_DOWN': '0'}):
            s.fling(1500.0)
            loop.advance(0.03)
            touch.downs += 1
            before = sum(loop.pixels)
            loop.advance(0.05)
            self.assertGreater(sum(loop.pixels), before)       # 前の形: 触れても進む


class StopTap(unittest.TestCase):
    def setUp(self):
        P._stop_tap.clear()
        self.clock = [100.0]
        self.p = mock.patch.object(P, '_now', lambda: self.clock[0])
        self.p.start()
        self.addCleanup(self.p.stop)
        self.addCleanup(P.set_flinging, False)

    def test_the_tap_that_stops_is_not_a_click(self):
        P.set_flinging(True)
        n = P.finger_downs()
        P.finger_down()
        self.assertEqual(P.finger_downs(), n + 1)
        P.set_flinging(False)                                   # 次のコマで惰性が止まった
        P.finger_down()                                         # 同じ指の GID_BEGIN（POINTERDOWN のすぐ後）
        state = {}
        self.clock[0] += 0.12
        self.assertFalse(P.touch_step_guarded(state, P.WM_LBUTTONDOWN, 200, True)[1])   # Tk へ渡さない
        self.clock[0] += 0.02
        self.assertFalse(P.touch_step_guarded(state, P.WM_LBUTTONUP, 200, True)[1])
        self.assertNotIn('released', state)                     # 動いていないので惰性も始めない
        # 次の普通のタップはクリック
        self.clock[0] += 1.0
        P.finger_down()
        self.assertTrue(P.touch_step_guarded(state, P.WM_LBUTTONDOWN, 210, True)[1])
        self.assertTrue(P.touch_step_guarded(state, P.WM_LBUTTONUP, 210, True)[1])

    def test_touch_then_drag_keeps_scrolling(self):
        P.set_flinging(True)
        P.finger_down()
        P.set_flinging(False)
        state = {}
        self.assertFalse(P.touch_step_guarded(state, P.WM_LBUTTONDOWN, 300, True)[1])
        total = 0
        for k in range(1, 8):
            self.clock[0] += 0.016
            delta, keep = P.touch_step_guarded(state, P.WM_MOUSEMOVE, 300 - 12 * k, True)
            self.assertFalse(keep)                              # 選択を広げない
            total += delta
        self.assertNotEqual(total, 0)                           # 指でそのままスクロール
        self.clock[0] += 0.005
        self.assertFalse(P.touch_step_guarded(state, P.WM_LBUTTONUP, 216, True)[1])
        self.assertIn('released', state)                        # 離せばまた惰性（touch_inertia が受け取る）

    def test_mouse_click_is_never_eaten(self):
        P.set_flinging(True)
        P.finger_down()
        state = {}
        self.assertTrue(P.touch_step_guarded(state, P.WM_LBUTTONDOWN, 200, False)[1])

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_TOUCH_STOP_ON_DOWN': '0'}):
            P.set_flinging(True)
            n = P.finger_downs()
            P.finger_down()
            self.assertEqual(P.finger_downs(), n)
            state = {}
            self.assertTrue(P.touch_step_guarded(state, P.WM_LBUTTONDOWN, 200, True)[1])


@unittest.skipUnless(sys.platform == 'win32', 'Windows only')
class WindowProcedure(unittest.TestCase):
    """本物の Tk の本文の欄に手続きを掛け、作り物の WM_POINTERDOWN・WM_GESTURE(GID_BEGIN)・指の左の押しを送る。"""

    def setUp(self):
        import tkinter as tk
        P._stop_tap.clear()
        self.root = tk.Tk()
        self.root.geometry('400x300+30+30')
        self.text = tk.Text(self.root, wrap='none')
        self.text.pack(fill='both', expand=True)
        self.text.insert('1.0', '\n'.join('row %d' % k for k in range(400)))
        self.text.mark_set('insert', '1.0')
        self.root.update()
        self.hwnd = int(self.text.winfo_id())
        self.assertTrue(P.attach_text_touch(self.hwnd))
        self.user32 = P._load()[1]
        self.user32.SendMessageW.argtypes = (ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t)
        self.user32.SendMessageW.restype = ctypes.c_ssize_t
        self.saved = {}
        self.addCleanup(self.restore)

    def restore(self):
        for name, real in self.saved.items():
            setattr(self.user32, name, real)
        P.set_flinging(False)
        try:
            self.root.destroy()
        except Exception:
            pass

    def fake(self, name, func):
        if name not in self.saved:
            self.saved[name] = getattr(self.user32, name)
        setattr(self.user32, name, func)

    def pump(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.root.update()
            time.sleep(0.005)

    def inertia(self):
        moved = []

        def scroll(n):
            moved.append(n)
            self.text.yview_scroll(n, 'pixels') if hasattr(self.text, 'yview_scroll') else None
            return True
        owner = object()
        return ScrollInertia(self.root, scroll, lambda: owner, touch=P), moved

    def test_pointerdown_stops_the_glide(self):
        s, moved = self.inertia()
        s.fling(1200.0)
        self.pump(0.06)
        self.assertTrue(moved)
        self.user32.SendMessageW(self.hwnd, WM_POINTERDOWN, 1, 0)
        self.pump(0.03)
        count = len(moved)
        self.pump(0.15)
        self.assertEqual(len(moved), count)
        self.assertIsNone(s.kind)

    def record_passed(self):
        """本文の欄の手続きが Tk（既定の手続き）へ渡した知らせを控える。作り物の WM_GESTURE は既定の手続きへ渡さない。"""
        comctl = P._load()[2]
        real = comctl.DefSubclassProc
        passed = []

        def wrapped(hwnd, msg, wparam, lparam):
            passed.append(msg)
            return 0 if msg == P.WM_GESTURE else real(hwnd, msg, wparam, lparam)
        self.saved_comctl = (comctl, real)
        comctl.DefSubclassProc = wrapped
        self.addCleanup(lambda: setattr(comctl, 'DefSubclassProc', real))
        return passed

    def test_gesture_begin_stops_the_glide(self):
        # WM_GESTURE は OS が手続きの外から送らせない（作り物の取っ手を落とす）ので、本文の欄の手続きを直に呼ぶ
        def get_info(handle, ref):
            ref._obj.dwID = P.GID_BEGIN
            ref._obj.x, ref._obj.y = 50, 50
            return True
        self.fake('GetGestureInfo', get_info)
        self.fake('CloseGestureInfoHandle', lambda handle: True)
        self.record_passed()
        s, moved = self.inertia()
        s.fling(1200.0)
        self.pump(0.06)
        self.assertTrue(moved)
        P._touch_proc(self.hwnd, P.WM_GESTURE, 0, 0x1234, P.TOUCH_SUBCLASS_ID, 0)
        self.pump(0.03)
        count = len(moved)
        self.pump(0.15)
        self.assertEqual(len(moved), count)
        self.assertIsNone(s.kind)

    def test_the_stopping_tap_does_not_reach_tk(self):
        self.fake('GetMessageExtraInfo', lambda: TOUCH_EXTRA)
        passed = self.record_passed()
        s, moved = self.inertia()
        s.fling(1200.0)
        self.pump(0.06)
        self.user32.SendMessageW(self.hwnd, WM_POINTERDOWN, 1, 0)
        self.pump(0.05)
        self.assertIsNone(s.kind)
        lparam = (60 << 16) | 40
        del passed[:]
        self.user32.SendMessageW(self.hwnd, P.WM_LBUTTONDOWN, 1, lparam)
        self.user32.SendMessageW(self.hwnd, P.WM_LBUTTONUP, 0, lparam)
        self.assertNotIn(P.WM_LBUTTONDOWN, passed)              # Tk は押しを見ない（カーソルを動かさない・選ばない）
        self.assertNotIn(P.WM_LBUTTONUP, passed)
        # 惰性の無い時のタップは今までどおり Tk へ（カーソルを置く）
        time.sleep(0.35)
        self.user32.SendMessageW(self.hwnd, WM_POINTERDOWN, 1, 0)
        self.user32.SendMessageW(self.hwnd, P.WM_LBUTTONDOWN, 1, lparam)
        self.user32.SendMessageW(self.hwnd, P.WM_LBUTTONUP, 0, lparam)
        self.assertIn(P.WM_LBUTTONDOWN, passed)
        self.assertIn(P.WM_LBUTTONUP, passed)


if __name__ == '__main__':
    unittest.main()
