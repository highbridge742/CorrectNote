# -*- coding: utf-8 -*-
"""絵のあるテーマ（補正欄の窓が地の色を透かす形・paper_window.show_through）で、タブを替えて右を作り直す間は、欄の窓
そのものを透明にする（CN_RIGHT_COVER_PAPER）。2026-12-08 うにさん「オフの時はこうです。タブ移動前の文字が見える」
「オンにするとこうです。重なった文字は、タブ移動前のものが出る瞬間もある」（画像: 行番号の列は空なのに本文の欄は前のタブの
字／画と本物の字が2重）。透かす窓の字は、上に置いた板・画では隠れなかった（後ろの絵の Canvas は兄弟の上にも描く）。
・板を出す時に、欄の窓の不透明度が 0 になる
・作り直した後（手の空いた時）に、元の透かしに戻る（不透明度の指定が外れる）
・続けて替えても、最後に作り直すまで透明のまま・最後には戻る
・このテーマでは画を撮らない・出さない
・CN_RIGHT_COVER_PAPER=0 で前の形（透明にしない）
自分の Tk の窓だけ（見えない机で回す）。"""
import os
import time
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import paper_window
import split_right_later as S


# 作った app（tests_right_shot_20261208 から写した。その試験は画の試しを外したので tools_local\_unused へ移した）
COLORS = ('#d02020', '#2040e0')


class FakeApp:
    _closing = False

    def __init__(self, root):
        self.root = root
        self.session = NS(tabs=[dict(n=0, cursor='1.0', top='1.0'), dict(n=1, cursor='1.0', top='1.0')], active=0)
        frame = tk.Frame(root)
        frame.pack(fill='both', expand=True)
        self.editor = tk.Text(frame, width=20, font=('Courier New', 12))
        self.editor.pack(side='left', fill='y')
        self.result_gutter = tk.Canvas(frame, width=40, bg='#101010', highlightthickness=0)
        self.result_gutter.pack(side='left', fill='y')
        self.result_view = tk.Text(frame, bg='#101010', bd=0, highlightthickness=0, font=('Courier New', 30, 'bold'))
        self.result_view.pack(side='left', fill='both', expand=True)
        self._completed_tabs = {}
        self.finish(0)
        self.finish(1)
        self.load(0)
        self.show(0)

    def finish(self, n):
        """そのタブを解き終えた控え（tab_analysis の _completed_tabs と同じ置き場・作り直すたびに別の物）。"""
        import analysis_work_app as work
        tab = self.session.tabs[n]
        self._completed_tabs[work.owner_for_tab(self, tab)] = dict(results=[dict(original='%d-%d' % (n, i)) for i in range(200)])

    def load(self, n):
        """そのタブの左（字・カーソル・一番上の行）と解析の答え。"""
        tab = self.session.tabs[n]
        self.editor.delete('1.0', 'end')
        self.editor.insert('1.0', '\n'.join('%d-%d' % (n, i) for i in range(200)))
        self.editor.mark_set('insert', tab['cursor'])
        self.editor.yview(tab['top'])
        self.line_results = [dict(original='%d-%d' % (n, i), corrected='%d-%d' % (n, i)) for i in range(200)]

    def leave(self):
        tab = self.session.tabs[self.session.active]
        tab['cursor'] = self.editor.index('insert')
        tab['top'] = self.editor.index('@0,0')

    def show(self, n):
        """そのタブの補正欄の姿（タブごとに字の色を変える）。"""
        self.result_view.delete('1.0', 'end')
        self.result_view.tag_configure('ink', foreground=COLORS[n])    # 欄の色（テーマ）は同じ・字の色だけタブごとに替える
        self.result_view.insert('1.0', '\n'.join('■■■■■■' for _ in range(6)), 'ink')

    def _layout_is_unified(self):
        return False

    def _sync_partner_to_line(self, *a):
        pass

    def _render_corrected(self):
        if S.take(self):
            return
        self.show(self.session.active)




class PaperCover(unittest.TestCase):
    def setUp(self):
        if not paper_window.available():
            self.skipTest('透かす窓が使えない')
        self.root = tk.Tk()
        self.root.geometry('700x400+60+60')
        self.addCleanup(self.root.destroy)
        for patcher in (mock.patch.object(S, 'input_waiting', lambda: False),
                        mock.patch.dict(os.environ, {'CN_RIGHT_SHOT': '1'})):     # 外した画の試しの前のスイッチ（入れても画は出ない）
            patcher.start()
            self.addCleanup(patcher.stop)
        self.app = FakeApp(self.root)
        self.pump(0.3)
        view = self.app.result_view
        r, g, b = view.winfo_rgb(view.cget('bg'))
        self.assertTrue(paper_window.show_through(int(view.winfo_id()), paper_window.colorref((r, g, b))))
        self.pump(0.1)
        self.assertEqual(self.state(), 'shown')

    def pump(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.root.update(); time.sleep(0.005)

    def attributes(self):
        """欄の窓の透かしの設定 (key, alpha, flags)（OS に直に訊く）。"""
        import ctypes
        from ctypes import wintypes as wt
        u = ctypes.WinDLL('user32')
        u.GetLayeredWindowAttributes.argtypes = (wt.HWND, ctypes.POINTER(wt.COLORREF), ctypes.POINTER(ctypes.c_ubyte),
                                                 ctypes.POINTER(wt.DWORD))
        key, alpha, flags = wt.COLORREF(), ctypes.c_ubyte(), wt.DWORD()
        self.assertTrue(u.GetLayeredWindowAttributes(int(self.app.result_view.winfo_id()), ctypes.byref(key),
                                                     ctypes.byref(alpha), ctypes.byref(flags)))
        return int(key.value), int(alpha.value), int(flags.value)

    def state(self):
        key, alpha, flags = self.attributes()
        return 'hidden' if flags & 2 and alpha == 0 else 'shown'

    def switch(self, index):
        app = self.app
        app.leave()
        S.leave(app, index)
        app.session.active = index
        app.load(index)
        S.arm(app)
        app._render_corrected()
        S.disarm(app)
        S.after_load(app)

    def test_hidden_while_rebuilding_then_back(self):
        self.switch(1)
        self.assertEqual(self.state(), 'hidden')
        self.pump(0.3)
        self.assertEqual(self.state(), 'shown')
        self.assertTrue(self.attributes()[2] & 1)        # 透かしの色はそのまま

    def test_quick_switches_stay_hidden_until_the_last(self):
        self.switch(1)
        self.switch(0)
        self.assertEqual(self.state(), 'hidden')
        self.pump(0.3)
        self.assertEqual(self.state(), 'shown')

    def test_no_picture_with_paper(self):
        for k in (1, 0, 1, 0):
            self.switch(k)
            self.root.update_idletasks()
            picture = (getattr(self.app, '_right_later_pictures', None) or {}).get('result_view')
            self.assertFalse(picture is not None and picture.winfo_ismapped(), k)
            self.pump(0.3)
        self.assertFalse(getattr(self.app, '_right_shots', None))      # 画は撮らない（試しは外した）

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_RIGHT_COVER_PAPER': '0'}):
            self.switch(1)
            self.assertEqual(self.state(), 'shown')
            self.pump(0.3)
            self.assertEqual(self.state(), 'shown')


if __name__ == '__main__':
    unittest.main()
