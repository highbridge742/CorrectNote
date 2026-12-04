# -*- coding: utf-8 -*-
"""カーソル移動の強調（editor_guides）の 2026-11-24 の形（うにさん「ライトモードのカーソル移動強調表示の色がわかりづらい。
標準の黒の色に近すぎる」「カーソルの強調表示で移動時にサイズを3にして戻すのは。ダークモードにも入れる」）。
・地の明るい配色: 強調の色は青（#1A73E8）。普段の入力カーソルの色（黒に近い）とはっきり違う。幅3にして戻す
・ダーク系: 色は今までの #ee963e のまま、強調の間だけ幅3にして戻す
・強調が終われば、色・点滅・太さは元へ戻る
CN_CARET_FLASH_BLUE=0／CN_CARET_FLASH_WIDE_DARK=0 で前の形。自分の Text の窓だけ。"""
import os
import tkinter as tk
import unittest
from unittest import mock

import app
import appearance
import editor_guides as G


def theme_colors(theme):
    pal, dark = appearance.theme_palette(theme, app.LIGHT_PALETTE, app.DARK_PALETTE, app.FIXED_FG)
    return pal, dark


class FlashBlueAndWide(unittest.TestCase):
    def setUp(self):
        # 2026-11-26 うにさん「ライトモードの時の入力カーソル強調は、オレンジ系にする」で、ライトの既定は暗めのオレンジになった
        # （tests_caret_flash_orange_20261126）。この試験は 11-24 の青の形を CN_CARET_FLASH_ORANGE=0 で確かめる
        patcher = mock.patch.dict(os.environ, {'CN_CARET_FLASH_ORANGE': '0'})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.w = tk.Text(self.root, insertwidth=2, insertofftime=300, insertbackground='#222222')
        self.w.pack()

    def flash_once(self):
        guides = G.EditorGuides.__new__(G.EditorGuides)
        guides.root = self.root
        guides._flash = None
        guides._restore_job = None
        guides._cancel = lambda name: None
        guides._begin_flash(self.w)
        during = (str(self.w.cget('insertbackground')), int(self.w.cget('insertwidth')), int(self.w.cget('insertofftime')))
        guides.restore()
        after = (str(self.w.cget('insertbackground')), int(self.w.cget('insertwidth')), int(self.w.cget('insertofftime')))
        return during, after

    def test_every_theme(self):
        got = {}
        for theme in appearance.THEME_ORDER:
            pal, dark = theme_colors(theme)
            for bg in (pal['PANEL'], pal['RESULT_BG']):
                self.w.configure(background=bg)
                color, width = G.flash_style(self.w)
                got[(theme, bg)] = (color, width, round(G.contrast(self.w, color, bg), 2))
                self.assertEqual(width, 3, got)                                          # どちらも幅3
                if dark:
                    self.assertEqual(color, G.FLASH_COLOR, got)                          # ダークの色は変えない
                else:
                    self.assertEqual(color, G.FLASH_COLOR_LIGHT_BLUE, got)
                    self.assertGreaterEqual(G.contrast(self.w, color, bg), 3.0, got)      # 地の上で見える
                    caret = pal.get('FG') or pal.get('TEXT') or '#000000'
                    self.assertGreaterEqual(G.contrast(self.w, color, '#000000'), 4.0, got)  # 黒とはっきり違う
        # 前の濃いオレンジは黒に近かった（数値で）
        self.assertLess(G.contrast(self.w, G.FLASH_COLOR_LIGHT, '#000000'), 4.0)
        print('flash', got)

    def test_light_flash_and_restore(self):
        self.w.configure(background=theme_colors('light')[0]['PANEL'])
        during, after = self.flash_once()
        self.assertEqual(during, (G.FLASH_COLOR_LIGHT_BLUE, 3, 0))
        self.assertEqual(after, ('#222222', 2, 300))

    def test_dark_flash_wide_and_restore(self):
        self.w.configure(background=theme_colors('dark')[0]['PANEL'])
        during, after = self.flash_once()
        self.assertEqual(during, (G.FLASH_COLOR, 3, 0))
        self.assertEqual(after, ('#222222', 2, 300))

    def test_switches(self):
        self.w.configure(background=theme_colors('light')[0]['PANEL'])
        with mock.patch.dict(os.environ, {'CN_CARET_FLASH_BLUE': '0'}):
            self.assertEqual(self.flash_once()[0][0], G.FLASH_COLOR_LIGHT)
        self.w.configure(background=theme_colors('dark')[0]['PANEL'])
        with mock.patch.dict(os.environ, {'CN_CARET_FLASH_WIDE_DARK': '0'}):
            self.assertEqual(self.flash_once()[0], (G.FLASH_COLOR, 2, 0))


if __name__ == '__main__':
    unittest.main()
