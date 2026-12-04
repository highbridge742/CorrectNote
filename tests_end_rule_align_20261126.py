# -*- coding: utf-8 -*-
"""終わりの二重罫線を、メモ欄と補正欄で同じ行に引く（2026-11-25 21:38Z うにさん「二重罫線が左右でずれています」・
CN_END_RULE_ALIGN）。
原因: メモ欄は、罫線の行（最後の字の行の次の空行）に入力カーソルがある間、打つ字と重ならないよう1つ下の行に引く
（CN_END_RULE_HIDE_BEFORE・2026-11-24）。補正欄はずらしていなかったので、1行ずれていた。
直し: 補正欄も、メモ欄と同じ行に罫線を引く時は、メモ欄がずらしていれば同じだけずらす（メモ欄の空のカーソル行も本文の
続きとして扱う形にそろえる）。自分の窓だけ。"""
import os
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import app as A


class Align(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.editor = tk.Text(self.root)
        self.result = tk.Text(self.root)
        for w in (self.editor, self.result):
            w.insert('1.0', '一行目\n二行目\n\n\n\n')
            w.tag_add(A.CorrectNoteApp.END_RULE_TAG, '3.0', '4.0')          # 罫線の行（最後の字の行の次の空行）
        names = ('_end_rule_draw_row', '_end_rule_editor_row', 'END_RULE_TAG')
        Fake = type('Fake', (), {n: A.CorrectNoteApp.__dict__[n] for n in names})
        self.f = Fake()
        self.f.editor, self.f.result_view = self.editor, self.result
        self.checked = []
        self.f._end_rule_check = lambda w: self.checked.append(w)

    def rows(self):
        return (self.f._end_rule_draw_row(self.editor, 3), self.f._end_rule_draw_row(self.result, 3))

    def test_cursor_on_the_rule_row_moves_both(self):
        self.editor.mark_set('insert', '3.0')                                  # 空のカーソル行
        self.assertEqual(self.rows(), (4, 4))                                  # 左右とも1つ下
        self.editor.mark_set('insert', '1.0')
        self.assertEqual(self.rows(), (3, 3))                                  # カーソルが離れたら左右とも元の行

    def test_result_is_redrawn_when_the_editor_moves(self):
        self.editor.mark_set('insert', '3.0')
        self.f._end_rule_draw_row(self.editor, 3)
        self.root.update()
        self.assertIn(self.result, self.checked)                               # 補正欄も置き直す

    def test_different_rows_stay(self):
        self.result.tag_remove(A.CorrectNoteApp.END_RULE_TAG, '1.0', 'end')
        self.editor.mark_set('insert', '3.0')
        self.assertEqual(self.f._end_rule_draw_row(self.result, 5), 5)        # 行が違う時は補正欄の行のまま

    def test_old_form(self):
        self.editor.mark_set('insert', '3.0')
        with mock.patch.dict(os.environ, {'CN_END_RULE_ALIGN': '0'}):
            self.assertEqual(self.rows(), (4, 3))                              # 前の形: 1行ずれていた


if __name__ == '__main__':
    unittest.main()
