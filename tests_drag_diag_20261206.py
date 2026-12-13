# -*- coding: utf-8 -*-
"""長押しの語選び・選んだ範囲の掴みが効かない理由を、状態の欄に出す診断（2026-12-06 うにさん「統合モードで、長押しの単語選択と、
ドラッグ移動が動いていない」「ダブルクリックは単語が選ばれる。その範囲を長押ししても掴めない。範囲選択になる」「同時に起動している
検査用のライトモードのウインドウではできる」・R-20261206-01）。写しのアプリでは再現しないので、うにさんのアプリで次に起きた時に
理由が見えるようにする。開発の PC だけ（アプリのフォルダに drag_diag.enable の印がある時・CN_DRAG_DIAG=1/0 で強制）。
ファイルには何も書かない（状態の欄に出すだけ）。自分の Tk の窓だけ・作った例文。"""
import os
import tempfile
import time
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import drag_move as D

TEXT = 'alpha beta gamma delta'


class FakeApp:
    def __init__(self, root):
        self.status = tk.Label(root, text='')
        self._title_toc = None
        self.frames = []

    def _show_copy_frame(self, widget, start, end):
        self.frames.append((start, end))

    def _clear_copy_emphasis(self):
        pass

    def _on_change(self, *a):
        pass


class DragDiagTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.geometry('600x200+40+40')
        self.w = tk.Text(self.root, undo=True, font=('Courier New', 12))
        self.w.pack(fill='both', expand=True)
        self.w.insert('1.0', TEXT)
        self.app = FakeApp(self.root)
        self.d = D.install(self.app, self.w)
        self.root.update()

    def tearDown(self):
        self.root.destroy()

    def ev(self, index, state=0):
        x, y, w, h = self.w.bbox(index)
        return NS(x=x + w // 2, y=y + h // 2, state=state)

    def status(self):
        return self.app.status.cget('text')

    def test_marker_file_and_switch(self):
        with tempfile.TemporaryDirectory() as folder:
            with mock.patch.dict(os.environ, {'CN_DRAG_DIAG': ''}):
                self.assertFalse(D.diag_on(folder=folder, frozen=False))
                open(os.path.join(folder, D.DIAG_MARKER), 'w').close()
                self.assertTrue(D.diag_on(folder=folder, frozen=False))
                self.assertFalse(D.diag_on(folder=folder, frozen=True))         # EXE では入らない
            with mock.patch.dict(os.environ, {'CN_DRAG_DIAG': '0'}):
                self.assertFalse(D.diag_on(folder=folder, frozen=False))

    def test_off_shows_nothing(self):
        with mock.patch.dict(os.environ, {'CN_DRAG_DIAG': '0'}):
            self.w.tag_add('sel', '1.6', '1.10')
            self.d.press(self.ev('1.8'))
            self.d._cancel_timer()
        self.assertEqual(self.status(), '')

    def test_grab_and_reasons_are_shown(self):
        with mock.patch.dict(os.environ, {'CN_DRAG_DIAG': '1'}):
            self.w.tag_add('sel', '1.6', '1.10')
            self.assertEqual(self.d.press(self.ev('1.8')), 'break')
            self.assertIn('掴んだ', self.status())
            self.d.release(self.ev('1.8'))
            self.w.tag_add('sel', '1.6', '1.10')
            self.d.press(self.ev('1.8', state=0x0001))                         # Shift
            self.assertIn('Shift', self.status())
            self.d._cancel_timer()
            with mock.patch.object(D.DragMove, '_by_touch', lambda self: True):
                self.d.press(self.ev('1.8'))
            self.assertIn('指', self.status())
            self.app._title_toc = NS(inline=True, has_cursor=lambda: True)
            self.d.press(self.ev('1.8'))
            self.assertIn('タイトル', self.status())
            self.app._title_toc = None
            self.d.press(self.ev('1.17'))                                       # 範囲の外
            self.assertIn('範囲の外', self.status())
            self.d._cancel_timer()

    def test_long_press_result_is_shown(self):
        with mock.patch.dict(os.environ, {'CN_DRAG_DIAG': '1'}), mock.patch.object(D, 'LONGPRESS_MS', 20):
            self.d.press(self.ev('1.7'))
            end = time.monotonic() + 0.3
            while time.monotonic() < end:
                self.root.update(); time.sleep(0.005)
        self.assertIn('長押し', self.status())
        self.assertTrue(self.w.tag_ranges('sel'))

    def test_release_reports_a_missing_bindtag_or_a_press_that_did_not_arrive(self):
        with mock.patch.dict(os.environ, {'CN_DRAG_DIAG': '1'}):
            D.check_release(self.app, self.w, self.ev('1.8'))
            self.assertIn('届いていません', self.status())                    # 押しが CnDragMove まで来なかった
            self.d.press(self.ev('1.8')); self.d._cancel_timer()
            self.app.status.configure(text='')
            D.check_release(self.app, self.w, self.ev('1.8'))
            self.assertEqual(self.status(), '')                              # 届いた押しは press が出したまま
            self.w.bindtags(tuple(t for t in self.w.bindtags() if t != D.TAG))
            D.check_release(self.app, self.w, self.ev('1.8'))
            self.assertIn('外れて', self.status())


if __name__ == '__main__':
    unittest.main()
