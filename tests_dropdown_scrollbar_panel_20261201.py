# -*- coding: utf-8 -*-
"""右クリックの候補の窓（2026-11-30 17:01Z うにさん「再変換は割とすぐに出たが、スクロールバーの表示がおかしい／右の欄の、括弧の
注釈は改行してから書く。横幅を使うものは改行する」・CN_DROPDOWN_THEMED_BAR・CN_REINPUT_PANEL_BREAK）。
1. 一覧の縦のつまみは1本だけ（開いた時に作ったつまみを控えに残さず、行が増えた時の _dropdown_fit がもう1本作っていた）。
   つまみは配色に合う細い ttk のつまみ（全タブ検索の一覧と同じ clam の部品・溝は欄の地・つまみは線の色）
2. 右の欄（再変換の欄の品詞判定・補正根拠）の行で、括弧の注釈（「（」から）は改行して次の行に書く（行頭の字下げはそのまま）。
   欄の横幅は REINPUT_PANEL_WRAP_PX で折り返す（窓を横に広げない）
=0 で前の形。自分の窓だけ（写しのアプリ）。"""
import json
import os
import time
import unittest
import tkinter as tk
from pathlib import Path
from tkinter import ttk
from unittest import mock
from unittest.mock import Mock, patch

import reinput_keys


class PanelBreak(unittest.TestCase):
    def test_note_goes_to_the_next_line(self):
        with mock.patch.dict(os.environ, {'CN_REINPUT_PANEL_BREAK': ''}):
            got = reinput_keys.panel_lines([], ['― 品詞判定 ―', '  名詞の判定は立っていない（補正は別の道から届いた）', '（だけの行）'])
        self.assertEqual(got, ['― 品詞判定 ―', '  名詞の判定は立っていない', '  （補正は別の道から届いた）', '（だけの行）'])

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_REINPUT_PANEL_BREAK': '0'}):
            got = reinput_keys.panel_lines([], ['  名詞の判定は立っていない（補正は別の道から届いた）'])
        self.assertEqual(got, ['  名詞の判定は立っていない（補正は別の道から届いた）'])

    def test_wrap_is_narrower(self):
        self.assertLessEqual(reinput_keys.panel_wrap_px(), 360)
        with mock.patch.dict(os.environ, {'CN_REINPUT_PANEL_BREAK': '0'}):
            self.assertEqual(reinput_keys.panel_wrap_px(), reinput_keys.WRAP_PX)


class OneThemedBar(unittest.TestCase):
    def setUp(self):
        here = Path.cwd().resolve()
        if here == Path(r'C:\CorrectNote') or (here / 'vocabulary.json').exists():
            self.skipTest('写しの中で回す')
        from session import new_tab
        (here / 'settings.json').write_text(json.dumps(dict(layout='split', input_method='kana', input_method_auto=False,
                                                            dark_mode=True, vocab_repair_fragments_v2_done=True)), encoding='utf-8')
        (here / 'session.json').write_text(json.dumps(dict(version=1, active=0, tabs=[new_tab(text='会議の資料')]), ensure_ascii=False),
                                           encoding='utf-8')
        import app
        self.app_module = app
        self.root = tk.Tk()
        p1 = patch.object(app, 'GlobalHotkeys', return_value=Mock())
        p2 = patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *a: None)
        p1.start(); p2.start()
        self.addCleanup(p1.stop); self.addCleanup(p2.stop)
        self.a = app.CorrectNoteApp(self.root)
        self.root.geometry('900x600+20+20')
        self.addCleanup(self.close)
        end = time.monotonic() + 3
        while time.monotonic() < end:
            self.root.update(); time.sleep(0.01)

    def close(self):
        try:
            self.a._close_dropdown()
            self.a._on_close()
        except Exception:
            pass

    def bars(self):
        dd = self.a._dropdown
        out = []
        stack = [dd]
        while stack:
            w = stack.pop()
            for c in w.winfo_children():
                if isinstance(c, (tk.Scrollbar, ttk.Scrollbar)):
                    out.append(c)
                stack.append(c)
        return out

    def test_one_bar_after_growing(self):
        with mock.patch.dict(os.environ, {'CN_DROPDOWN_THEMED_BAR': ''}):
            items = [('候補%d' % i, (lambda: None)) for i in range(80)]
            ed = self.a.editor
            self.a._make_dropdown(items, ed.winfo_rootx() + 20, ed.winfo_rooty() + 20)
            self.root.update()
            self.a._dropdown_parts['items'].extend(('足した%d' % i, (lambda: None)) for i in range(5))
            self.a._dropdown_parts['lb'].insert('end', *['足した%d' % i for i in range(5)])
            self.a._dropdown_fit()
            self.root.update()
            bars = self.bars()
        self.assertEqual(len(bars), 1)
        self.assertIsInstance(bars[0], ttk.Scrollbar)
        self.assertEqual(str(bars[0].cget('style')), self.app_module.CorrectNoteApp.DROPDOWN_SCROLL_STYLE)

    def test_switch_off_is_the_old_bar(self):
        with mock.patch.dict(os.environ, {'CN_DROPDOWN_THEMED_BAR': '0'}):
            items = [('候補%d' % i, (lambda: None)) for i in range(80)]
            ed = self.a.editor
            self.a._make_dropdown(items, ed.winfo_rootx() + 20, ed.winfo_rooty() + 20)
            self.root.update()
            bars = self.bars()
        self.assertTrue(bars)
        self.assertIsInstance(bars[0], tk.Scrollbar)


if __name__ == '__main__':
    unittest.main()
