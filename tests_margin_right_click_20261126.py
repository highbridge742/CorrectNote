# -*- coding: utf-8 -*-
"""行の右の余白での右クリックでは候補（再変換）を開かない（2026-11-26 06:50Z うにさん・margin_click・
CN_RIGHT_MARGIN_NO_REINPUT）。自分の Tk の窓だけ・作った文。"""
import inspect
import os
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import app
import margin_click as M


class Margin(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        __import__('offscreen_window').hold(self.root, '700x400')
        self.t = tk.Text(self.root, wrap='char', font=('Meiryo', 12))
        self.t.pack(fill='both', expand=True)
        self.t.insert('1.0', '会議の資料を確認する。\n\n短い行')
        self.root.update()

    def tearDown(self):
        self.root.destroy()

    def last_box(self, row):
        return self.t.bbox('%d.end -1c' % row)

    def test_on_the_letters_and_just_right_is_not_margin(self):
        bb = self.t.bbox('1.2')
        self.assertFalse(M.in_right_margin(self.t, bb[0] + 1, bb[1] + bb[3] // 2))
        bb = self.last_box(1)
        self.assertFalse(M.in_right_margin(self.t, bb[0] + bb[2] + bb[2] // 3, bb[1] + bb[3] // 2))

    def test_far_right_is_margin(self):
        bb = self.last_box(1)
        self.assertTrue(M.in_right_margin(self.t, bb[0] + bb[2] * 4, bb[1] + bb[3] // 2))
        bb = self.last_box(3)
        self.assertTrue(M.in_right_margin(self.t, 600, bb[1] + bb[3] // 2))

    def test_empty_row_is_margin(self):
        bb = self.t.bbox('2.0')
        self.assertTrue(M.in_right_margin(self.t, 200, bb[1] + bb[3] // 2))

    def test_switch_off(self):
        bb = self.last_box(1)
        self.assertFalse(M.in_right_margin(self.t, bb[0] + bb[2] * 4, bb[1] + bb[3] // 2,
                                           environ={'CN_RIGHT_MARGIN_NO_REINPUT': '0'}))


class EditorPath(unittest.TestCase):
    """メモ欄の右クリックの道: 余白では候補を開かない・選択は残す。字の上では今まで通り開く。"""

    def setUp(self):
        self.root = tk.Tk()
        __import__('offscreen_window').hold(self.root, '700x400')
        t = self.t = tk.Text(self.root, wrap='char', font=('Meiryo', 12))
        t.pack(fill='both', expand=True)
        t.insert('1.0', '会議の資料を確認する。')
        self.root.update()
        a = self.a = app.CorrectNoteApp.__new__(app.CorrectNoteApp)
        a.editor = t
        a._r3_press = None
        a._drag_release = lambda event, widget: False
        a._close_dropdown = lambda keep_target=False: None
        self.opened = []
        a._open_candidates_soon = lambda widget, fn: self.opened.append(widget)
        a._units_for_row = lambda row: [dict(start=0, end=2, text='会議'), dict(start=2, end=3, text='の'),
                                        dict(start=3, end=5, text='資料'), dict(start=5, end=6, text='を'),
                                        dict(start=6, end=10, text='確認する'), dict(start=10, end=11, text='。')]
        a._odd_span_at = lambda *a: None

    def tearDown(self):
        self.root.destroy()

    def click(self, x, y, env=''):
        with mock.patch.dict(os.environ, {'CN_RIGHT_MARGIN_NO_REINPUT': env}):
            import mouse_words
            with mock.patch.object(mouse_words, 'take_chord', lambda app: False):
                return self.a._on_editor_right_click(NS(x=x, y=y, x_root=x, y_root=y, widget=self.t))

    def test_letters_open_candidates(self):
        bb = self.t.bbox('1.3')
        self.click(bb[0] + 1, bb[1] + bb[3] // 2)
        self.assertEqual(self.opened, [self.t])

    def test_margin_opens_nothing_and_keeps_selection(self):
        self.t.tag_add('sel', '1.0', '1.2')
        bb = self.t.bbox('1.end -1c')
        self.assertEqual(self.click(bb[0] + bb[2] * 6, bb[1] + bb[3] // 2), 'break')
        self.assertEqual(self.opened, [])
        self.assertEqual([str(i) for i in self.t.tag_ranges('sel')], ['1.0', '1.2'])

    def test_switch_off_is_the_old_form(self):
        # 前の形: 余白は行の終わりの位置になり、選択の外なので選択を外していた（候補は単位が無いので開かない）
        self.t.tag_add('sel', '1.0', '1.2')
        bb = self.t.bbox('1.end -1c')
        self.click(bb[0] + bb[2] * 6, bb[1] + bb[3] // 2, env='0')
        self.assertEqual(self.t.tag_ranges('sel'), ())


class ResultPath(unittest.TestCase):
    """補正欄の右クリックの道: 選択（長押しで選んだ語）があると、どこで離しても選択の再変換を開いていた。余白では開かない。"""

    def setUp(self):
        self.root = tk.Tk()
        __import__('offscreen_window').hold(self.root, '700x400')
        t = self.t = tk.Text(self.root, wrap='char', font=('Meiryo', 12))
        t.pack(fill='both', expand=True)
        line = '会議の資料を確認する。'
        t.insert('1.0', line)
        self.root.update()
        a = self.a = app.CorrectNoteApp.__new__(app.CorrectNoteApp)
        a.result_view = t
        a._pick_mode = False
        a._cancel_autoscan = lambda: None
        a._drag_release = lambda event, widget: False
        a._trim_mouse_selection = lambda event: False
        a.line_texts = [line]
        a.line_units = [[dict(start=0, end=2, text='会議', reading='かいぎ'),
                         dict(start=2, end=11, text='の資料を確認する。', reading='のしりょうをかくにんする。')]]
        self.opened = []
        a._open_candidates_soon = lambda widget, fn: self.opened.append(widget)
        t.tag_add('sel', '1.0', '1.2')

    def tearDown(self):
        self.root.destroy()

    def release(self, x, y, env=''):
        import mouse_words
        with mock.patch.dict(os.environ, {'CN_RIGHT_MARGIN_NO_REINPUT': env}),                 mock.patch.object(mouse_words, 'take_chord', lambda app: False):
            return self.a._on_result_release(NS(x=x, y=y, x_root=x, y_root=y, widget=self.t))

    def test_on_the_selection_opens(self):
        bb = self.t.bbox('1.1')
        self.release(bb[0] + 1, bb[1] + bb[3] // 2)
        self.assertEqual(self.opened, [self.t])

    def test_margin_opens_nothing_and_keeps_selection(self):
        bb = self.t.bbox('1.end -1c')
        self.assertEqual(self.release(bb[0] + bb[2] * 6, bb[1] + bb[3] // 2), 'break')
        self.assertEqual(self.opened, [])
        self.assertEqual([str(i) for i in self.t.tag_ranges('sel')], ['1.0', '1.2'])

    def test_switch_off_opens_the_selection_as_before(self):
        bb = self.t.bbox('1.end -1c')
        self.release(bb[0] + bb[2] * 6, bb[1] + bb[3] // 2, env='0')
        self.assertEqual(self.opened, [self.t])


if __name__ == '__main__':
    unittest.main()
