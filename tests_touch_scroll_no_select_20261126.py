# -*- coding: utf-8 -*-
"""タッチの1本指で上下になぞった時は選択しない（2026-11-26 06:46Z うにさん・touch_select_guard・CN_TOUCH_SCROLL_NO_SELECT）。
指の印は paper_window.press_is_touch を差し替える。自分の Tk の窓だけ・作った文。"""
import inspect
import os
import tkinter as tk
import unittest
from unittest import mock

import paper_window
import touch_select_guard as G


class Guard(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        __import__('offscreen_window').hold(self.root, '600x400')
        self.t = tk.Text(self.root, wrap='char', font=('Meiryo', 12))
        self.t.pack(fill='both', expand=True)
        self.t.insert('1.0', '\n'.join('%d行目は会議の資料を確認するための作った文です。' % i for i in range(1, 60)))
        self.root.update()

    def tearDown(self):
        self.root.destroy()

    def drag(self, touch, dx, dy, steps=6, env='', row=5):
        with mock.patch.dict(os.environ, {'CN_TOUCH_SCROLL_NO_SELECT': env}), \
                mock.patch.object(paper_window, 'press_is_touch', lambda w, environ=None: touch):
            G.install(self.t)
            bb = self.t.bbox('%d.3' % row)
            x, y = bb[0] + 2, bb[1] + bb[3] // 2
            rx, ry = self.t.winfo_rootx(), self.t.winfo_rooty()
            self.t.event_generate('<ButtonPress-1>', x=x, y=y, rootx=rx + x, rooty=ry + y)
            for k in range(1, steps + 1):
                px, py = x + dx * k // steps, y + dy * k // steps
                self.t.event_generate('<B1-Motion>', x=px, y=py, rootx=rx + px, rooty=ry + py, state=0x100)
            px, py = x + dx, y + dy
            self.t.event_generate('<ButtonRelease-1>', x=px, y=py, rootx=rx + px, rooty=ry + py, state=0x100)
            self.root.update()
        return self.t.tag_ranges('sel')

    def test_touch_vertical_drag_does_not_select(self):
        self.assertEqual(self.drag(True, 0, 120), ())
        self.assertEqual(self.drag(True, 3, -60, row=12), ())     # 別の行（同じ所を続けて押すとダブルクリックになる）

    def test_mouse_drag_still_selects(self):
        self.assertNotEqual(self.drag(False, 0, 120), ())

    def test_touch_horizontal_drag_is_as_before(self):
        self.assertNotEqual(self.drag(True, 120, 4), ())

    def test_touch_tap_places_the_cursor(self):
        self.assertEqual(self.drag(True, 0, 0, steps=1), ())
        self.assertEqual(self.t.index('insert'), '5.3')

    def test_switch_off_is_the_old_form(self):
        self.assertNotEqual(self.drag(True, 0, 120, env='0'), ())
        self.assertNotIn(G.TAG, self.t.bindtags())


class Wiring(unittest.TestCase):
    def test_app_installs_on_both_panes(self):
        import app
        src = inspect.getsource(app.CorrectNoteApp._build_ui)
        self.assertIn('touch_select_guard', src)


if __name__ == '__main__':
    unittest.main()
