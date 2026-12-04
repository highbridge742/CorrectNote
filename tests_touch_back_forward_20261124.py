# -*- coding: utf-8 -*-
"""装飾（背景の絵）のある欄（補正欄・統合の欄）でも、タッチの1本指のなぞりでスクロールする（2026-11-24 うにさん
「タッチモニター1本指でスクロールできない」「分割モードのメモ欄はできた。補正欄と統合モードでできない。装飾の対応」）。

装飾のある欄は地を透かしているので、地の画素の指は OS が後ろの Canvas へ渡す。Canvas は受けたマウスの知らせを本文の欄へ
送り直していたが、送り直した知らせには「タッチから来た」の印が付かず、本文の欄の手続きはマウスのドラッグと見て選択にして
いた。Canvas の手続き（paper_window.forward_touch）で印を見て、本文の欄と同じ決まりでなぞりをホイールにする。
本物のタッチは打てないので、user32 を作り物にして、送る知らせを数える。CN_TOUCH_SCROLL=0 で前の形。"""
import os
import unittest
from unittest import mock

import paper_window as P

TOUCH = 0xFF515780      # タッチから作ったマウスの知らせの印
PEN = 0xFF515700


class FakeUser32:
    def __init__(self):
        self.posted = []

    def PostMessageW(self, hwnd, msg, wparam, lparam):
        self.posted.append((int(hwnd), msg, wparam, lparam))
        return 1

    def ClientToScreen(self, hwnd, pt):
        return 0                 # 画面の位置は欄の中の位置のまま（試験では関係ない）

    def GetMessageExtraInfo(self):
        return 0


def lp(x, y):
    return ((y & 0xFFFF) << 16) | (x & 0xFFFF)


class ForwardTouch(unittest.TestCase):
    def setUp(self):
        P._touch_state.clear()
        P._press_touch.clear()
        P._forwarded_touch.clear()
        self.u = FakeUser32()
        self.target = 4242

    def kinds(self):
        return [m for _h, m, _w, _l in self.u.posted]

    def test_pan_becomes_wheel_without_moves(self):
        u, t = self.u, self.target
        self.assertTrue(P.forward_touch(u, t, P.WM_LBUTTONDOWN, 1, lp(100, 300), extra=TOUCH))
        for y in range(300, 100, -6):                                     # 指を上へなぞる
            self.assertTrue(P.forward_touch(u, t, P.WM_MOUSEMOVE, 1, lp(100, y), extra=TOUCH))
        self.assertTrue(P.forward_touch(u, t, P.WM_LBUTTONUP, 0, lp(100, 100), extra=TOUCH))
        kinds = self.kinds()
        self.assertEqual(kinds[0], P.WM_LBUTTONDOWN)                     # 押しは送る（タップはカーソルを置く）
        self.assertEqual(kinds[-1], P.WM_LBUTTONUP)
        self.assertNotIn(P.WM_MOUSEMOVE, kinds)                          # 動きは送らない（選択を広げない）
        wheels = [w for _h, m, w, _l in u.posted if m == P.WM_MOUSEWHEEL]
        self.assertTrue(wheels)                                          # ホイールにして送る
        deltas = [((w >> 16) & 0xFFFF) for w in wheels]
        deltas = [d - 0x10000 if d >= 0x8000 else d for d in deltas]
        self.assertTrue(all(d < 0 for d in deltas), deltas)              # 指を上へ＝下へ送る
        self.assertTrue(all(h == t for h, _m, _w, _l in u.posted))       # 本文の欄へ
        self.assertTrue(P._press_touch.get(t))                           # 押しが指から来たことを残す（drag_move・長押し）

    def test_tap(self):
        u, t = self.u, self.target
        P.forward_touch(u, t, P.WM_LBUTTONDOWN, 1, lp(50, 60), extra=TOUCH)
        P.forward_touch(u, t, P.WM_LBUTTONUP, 0, lp(50, 60), extra=TOUCH)
        self.assertEqual(self.kinds(), [P.WM_LBUTTONDOWN, P.WM_LBUTTONUP])   # そのままクリック

    def test_mouse_and_pen_unchanged(self):
        u, t = self.u, self.target
        for extra in (0, PEN):
            self.assertFalse(P.forward_touch(u, t, P.WM_LBUTTONDOWN, 1, lp(5, 5), extra=extra))
            self.assertFalse(P.forward_touch(u, t, P.WM_MOUSEMOVE, 1, lp(5, 50), extra=extra))
        self.assertEqual(u.posted, [])                                   # 呼び手が今までどおり送り直す

    def test_switch(self):
        self.assertTrue(P.back_touch_enabled({}))
        self.assertFalse(P.back_touch_enabled({'CN_TOUCH_SCROLL': '0'}))

    def test_text_proc_keeps_the_forwarded_touch_press(self):
        # 本文の欄の手続きは、送り直した押し（印が消えている）でも指として覚える
        P.forward_touch(self.u, self.target, P.WM_LBUTTONDOWN, 1, lp(5, 5), extra=TOUCH)
        self.assertTrue(P._forwarded_touch.get(self.target))


if __name__ == '__main__':
    unittest.main()
