# -*- coding: utf-8 -*-
"""絵文字の色の重ね: 描き直しの回数・高さを減らす（案B・試し・2026-12-02 うにさん「試す」・CN_EMOJI_LESS_REPAINT）。
写しの測り: 全部の行に絵文字のある文でスクロール40回が約35秒（重ね無し 4.4秒）。重さの6割は、二重を防ぐための描き直し
（重ねのある列を欄の高さ全部で、1回のスクロールにつき最大3回: Tk が写す前・重ねを置いた直後・60ms 後）。
・Tk が写す前に描き直させた列は、重ねを置いた直後の今すぐの描き直し（update_idletasks）を省く
・重ねを置いた直後の描き直しの高さは、前と今の重ねのある行の上下だけ
・60ms 後の描き直しは、見えている所が変わっていなければ省く
・置いた重ねの位置は今まで通り（今の絵文字の位置・二重0件）
・開発版は既定オン、EXE（frozen）は既定オフ。コマンドパレットの「絵文字の描き直しを減らす（試し）」で、再起動せずに切り替わる
CN_EMOJI_LESS_REPAINT=0 で前の形（=1 で EXE でもオン）。自分の窓だけ（Windows の色の絵文字の描き方が使える時だけ）。"""
import os
import sys
import time
import tkinter as tk
import unittest
from unittest import mock

import emoji_color as E

TEXT = '\n'.join('%d行目 会議の資料😀を確認する🎉と書いた' % i for i in range(1, 160))


class Switch(unittest.TestCase):
    def tearDown(self):
        E._LESS_OVERRIDE = None

    def test_defaults(self):
        # 2026-12-03 既定オフに戻した（開発版も・うにさん 07:34Z「スクロールが変でした。修正が必要です」・
        # tests_emoji_scroll_ghost_20261203）。前は「開発版は既定オン」を見ていた
        with mock.patch.dict(os.environ, {'CN_EMOJI_LESS_REPAINT': ''}):
            self.assertFalse(E.less_repaint_on())                                # 既定オフ
            with mock.patch.object(sys, 'frozen', True, create=True):
                self.assertFalse(E.less_repaint_on())                            # EXE も既定オフ
        with mock.patch.dict(os.environ, {'CN_EMOJI_LESS_REPAINT': '0'}):
            self.assertFalse(E.less_repaint_on())
        with mock.patch.dict(os.environ, {'CN_EMOJI_LESS_REPAINT': '1'}), mock.patch.object(sys, 'frozen', True, create=True):
            self.assertTrue(E.less_repaint_on())

    def test_toggle_without_restart(self):
        with mock.patch.dict(os.environ, {'CN_EMOJI_LESS_REPAINT': ''}):
            self.assertFalse(E.less_repaint_on())                                # 既定オフ（2026-12-03）
            self.assertTrue(E.toggle_less_repaint())
            self.assertTrue(E.less_repaint_on())
            self.assertFalse(E.toggle_less_repaint())
            self.assertFalse(E.less_repaint_on())

    def test_palette_command(self):
        import command_palette as P
        self.assertIn('emoji_less_repaint', P.BY_KEY)
        with mock.patch.dict(os.environ, {'CN_EMOJI_LESS_REPAINT': ''}):
            app = mock.Mock()
            done, why = P.run(app, '絵文字の描き直しを減らす（試し）')
            self.assertTrue(done, why)
            self.assertTrue(E.less_repaint_on())          # 既定オフから入れ替えてオン（2026-12-03 既定オフに戻した）


class Overlay(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.geometry('700x500+30+30')
        self.addCleanup(self.root.destroy)
        self.text = tk.Text(self.root, font=('Yu Gothic UI', 12), wrap='word')
        self.text.pack(fill='both', expand=True)
        self.text.insert('1.0', TEXT)
        self.overlay = E.install(self.text)
        if self.overlay is None:
            self.skipTest('no colour emoji renderer')
        self.pump(1.0)

    def tearDown(self):
        E._LESS_OVERRIDE = None

    def pump(self, s):
        end = time.monotonic() + s
        while time.monotonic() < end:
            self.root.update(); time.sleep(0.01)

    def scroll_and_count(self, less):
        E._LESS_OVERRIDE = less
        flushes = []
        exposes = []
        real_flush = self.text.update_idletasks
        real_gen = self.text.event_generate
        self.text.update_idletasks = lambda: (flushes.append(1), real_flush())[1]
        self.text.event_generate = lambda seq, **k: (exposes.append(k.get('height')), real_gen(seq, **k))[1]
        bad = 0
        try:
            for _ in range(10):
                self.text.yview_scroll(2, 'units')
                self.pump(0.15)
                # 置いてある重ね（place されているラベル）が、今の絵文字の位置にあるか（古い位置に残っていない）
                fresh = {(x, y, t) for x, y, w, h, t, bg in E.EmojiOverlay.placements(self.overlay)}
                for (x, y, w, h, t, bg), label in zip(self.overlay.shown, self.overlay.labels):
                    if label.winfo_manager() and (x, y, t) not in fresh:
                        bad += 1
        finally:
            del self.text.update_idletasks
            del self.text.event_generate
        return len(flushes), exposes, bad

    def test_fewer_repaints_same_places(self):
        f_old, e_old, bad_old = self.scroll_and_count(False)
        f_new, e_new, bad_new = self.scroll_and_count(True)
        self.assertEqual((bad_old, bad_new), (0, 0), (f_old, f_new))         # 置いた重ねは今の位置
        self.assertLess(f_new, f_old)                                    # 今すぐの描き直しが減る
        self.assertLessEqual(len(e_new), len(e_old))                     # 描き直しの回数は増えない


if __name__ == '__main__':
    unittest.main()
