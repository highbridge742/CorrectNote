# -*- coding: utf-8 -*-
"""右ドラッグで欄の外へ出たカーソルを戻す（_drag_left_the_pane）時、戻しの中から同じ戻しへ入り直さない（2026-11-26）。

カーソルを SetCursorPos で戻せない時（見えない机・画面が鍵の掛かった時など）、Tk の warp の Motion がその場で
右ドラッグの動きの束縛を呼び、まだ外にいるカーソルを見てまた戻す…を繰り返し、Python の呼び出しが尽きて落ちた
（tests_right_after_tab_wheel_20261107 の子が止まった）。戻している間の入り直しは戻さない（その歩は今まで通り数える）。
CN_DRAG_WARP_NO_REENTER=0 で前の形。窓は作らない。"""
import os
import unittest
from unittest import mock

import app

App = app.CorrectNoteApp


class Pane:
    def winfo_pointerx(self):
        return 5000                      # いつも欄の外（戻せない）

    def winfo_rootx(self):
        return 0

    def winfo_rooty(self):
        return 0

    def winfo_pointery(self):
        return 100

    def winfo_width(self):
        return 400

    def winfo_height(self):
        return 300


class Reenter(unittest.TestCase):
    def make(self):
        a = App.__new__(App)
        pane = Pane()
        d = {}
        calls = []

        def warp(widget, x, y):
            calls.append((x, y))
            if len(calls) > 50:
                raise RecursionError('the warp went into itself')
            a._drag_left_the_pane(d, widget, y)      # Tk の warp の Motion が、その場で動きの束縛を呼ぶ
            return 'async'
        a._warp_pointer = warp
        return a, pane, d, calls

    def test_no_reentry(self):
        a, pane, d, calls = self.make()
        with mock.patch.dict(os.environ, {'CN_DRAG_WARP_NO_REENTER': ''}):
            self.assertTrue(a._drag_left_the_pane(d, pane, 150))
        self.assertEqual(len(calls), 1)
        self.assertTrue(d['warped'])
        self.assertFalse(d.get('_warping'))
        with mock.patch.dict(os.environ, {'CN_DRAG_WARP_NO_REENTER': ''}):
            self.assertTrue(a._drag_left_the_pane(d, pane, 150))    # 次の歩はまた戻す
        self.assertEqual(len(calls), 2)

    def test_switch_off_recurses_as_before(self):
        a, pane, d, calls = self.make()
        with mock.patch.dict(os.environ, {'CN_DRAG_WARP_NO_REENTER': '0'}):
            with self.assertRaises(RecursionError):
                a._drag_left_the_pane(d, pane, 150)


if __name__ == '__main__':
    unittest.main()
