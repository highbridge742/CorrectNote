# -*- coding: utf-8 -*-
"""引用モード（F1）でメモ欄の上を動かすマウスは、行の単位を解析の子に尋ねない（2026-11-28・CN_PICK_HOVER_NO_CHILD_ASK）。

区切り5（本体の糸で子を待つ所を探す）で見つけた: 分割表示の引用モード中、マウスが動くたびに _on_editor_motion →
_editor_unit_under_pointer → _editor_line_units が、まだ単位の控えの無い行で analysis_async.ask_child を呼んでいた。
ask_child は子が解いている本体の行を取り消してから答えを最大8秒待つので、解析中にマウスを動かすだけで、見えている行の
解析が初めからになり、本体も止まる。印（オンマウスの背景色）だけの所なので、控えのある行だけに出す
（オンマウスの一覧の auto_candidates._units_ready と同じ決まり）。クリックで拾う所は今までどおり。
作り物の本体だけ。窓は作らない。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import app
import auto_candidates as AC


def fake():
    calls = []
    a = NS(_pick_mode=True, editor=NS(tag_remove=lambda *x: None, tag_add=lambda *x: None))
    a._layout_is_unified = lambda: False
    a._suppress_pick_hover = lambda event, widget: False
    a._editor_unit_under_pointer = lambda event: (calls.append(1), None)[1]
    return a, calls


class PickHover(unittest.TestCase):
    def test_rows_without_units_are_not_asked(self):
        a, calls = fake()
        with mock.patch.dict(os.environ, {'CN_PICK_HOVER_NO_CHILD_ASK': ''}), \
                mock.patch.object(AC, '_units_ready', lambda app_, w, e: False):
            app.CorrectNoteApp._on_editor_motion(a, NS(x=1, y=1))
        self.assertEqual(calls, [])

    def test_rows_with_units_are_marked(self):
        a, calls = fake()
        with mock.patch.dict(os.environ, {'CN_PICK_HOVER_NO_CHILD_ASK': ''}), \
                mock.patch.object(AC, '_units_ready', lambda app_, w, e: True):
            app.CorrectNoteApp._on_editor_motion(a, NS(x=1, y=1))
        self.assertEqual(calls, [1])

    def test_switch_off_is_the_old_form(self):
        a, calls = fake()
        with mock.patch.dict(os.environ, {'CN_PICK_HOVER_NO_CHILD_ASK': '0'}), \
                mock.patch.object(AC, '_units_ready', lambda app_, w, e: False):
            app.CorrectNoteApp._on_editor_motion(a, NS(x=1, y=1))
        self.assertEqual(calls, [1])


if __name__ == '__main__':
    unittest.main()
