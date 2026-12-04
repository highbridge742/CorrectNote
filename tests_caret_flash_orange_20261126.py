# -*- coding: utf-8 -*-
"""カーソル移動の強調（editor_guides.flash_style）の 2026-11-26 の形（06:48Z うにさん「ライトモードの時の入力カーソル強調は、
オレンジ系にする。以前のオレンジは白に近かったので、やや黒寄りにする。」）。
・地の明るい配色（どのライトの配色・全角/半角ごとの見た目のどちらでも、地の明るさで決まる）: 暗めのオレンジ #c8661e。
  前のオレンジ #ee963e より白との明るさの比が大きい。黒い入力カーソルとも見分けられる
・ダーク系: 今のまま（#ee963e・幅3）
CN_CARET_FLASH_ORANGE=0 で前の形（11-24 の青 #1A73E8）。自分の Text の窓だけ。"""
import os
import tkinter as tk
import unittest
from unittest import mock

import app
import appearance
import editor_guides as G


class FlashOrange(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.w = tk.Text(self.root, insertwidth=2)

    def styles(self, env):
        got = {}
        with mock.patch.dict(os.environ, {'CN_CARET_FLASH_ORANGE': env}):
            for theme in appearance.THEME_ORDER:
                pal, dark = appearance.theme_palette(theme, app.LIGHT_PALETTE, app.DARK_PALETTE, app.FIXED_FG)
                for bg in (pal['PANEL'], pal['RESULT_BG']):
                    self.w.configure(background=bg)
                    got[(theme, bg, dark)] = G.flash_style(self.w)
        return got

    def test_light_is_the_darker_orange_and_dark_is_unchanged(self):
        for (theme, bg, dark), (color, width) in self.styles('').items():
            self.assertEqual(width, 3)
            if dark:
                self.assertEqual(color, G.FLASH_COLOR)
            else:
                self.assertEqual(color, G.FLASH_COLOR_LIGHT_ORANGE)
                self.assertGreaterEqual(G.contrast(self.w, color, bg), 3.0, (theme, bg))   # 地の上で見える
        white = '#ffffff'
        self.assertGreater(G.contrast(self.w, G.FLASH_COLOR_LIGHT_ORANGE, white), G.contrast(self.w, G.FLASH_COLOR, white))
        self.assertGreaterEqual(G.contrast(self.w, G.FLASH_COLOR_LIGHT_ORANGE, '#000000'), 4.0)   # 黒いカーソルと見分ける
        self.assertEqual(G.FLASH_COLOR_LIGHT_ORANGE.lower(), '#c8661e')

    def test_switch_off_is_the_blue(self):
        for (theme, bg, dark), (color, width) in self.styles('0').items():
            self.assertEqual(color, G.FLASH_COLOR if dark else G.FLASH_COLOR_LIGHT_BLUE)


if __name__ == '__main__':
    unittest.main()
