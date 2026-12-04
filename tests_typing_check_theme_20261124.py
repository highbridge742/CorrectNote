# -*- coding: utf-8 -*-
"""タイピング検査の窓の色を本体の配色に合わせる（2026-11-24 うにさん「例文がありません」・ダーク系でお手本の字が地の色に
埋もれ、ボタン・答えの帯だけ明るい灰色で浮いていた）。どの配色でも:
・お手本のまだ打っていない字と地のコントラストが十分（4.5 以上）
・打った分の灰色は、まだ打っていない字と違う色で、地の上でも読める（コントラスト比 2 以上）
・ボタン・数・答えの帯・隠した入力欄の地は、窓の地と同じ
CN_TYPING_CHECK_THEME=0 で前の形。自分の窓だけ（アプリは作り物・配色は本体の配色の表から）。"""
import os
import tempfile
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import app
import appearance
import typing_check as TC


def colors_of(theme):
    pal, dark = appearance.theme_palette(theme, app.LIGHT_PALETTE, app.DARK_PALETTE, app.FIXED_FG)
    return dict(bg=pal['BG'], ink=pal['INK'], muted=pal['MUTED'], panel=pal['PANEL']), dark


class Theme(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)

    def open(self, colors):
        fake = NS(root=self.root, settings=NS(get=lambda k: None), _attested_surfaces={})
        log = TC.Log(os.path.join(tempfile.mkdtemp(prefix='cn-tctheme-'), 'log.jsonl'))
        with mock.patch.object(TC, 'art_dir', lambda: os.path.join(tempfile.gettempdir(), 'cn-no-art')):
            check = TC.TypingCheck(fake, colors=colors, log=log, samples=['今日は雨です'])
        check.win.geometry('+10000+100')
        check._composition = lambda: ''
        self.root.update()
        self.addCleanup(check.close)
        return check

    def test_every_theme(self):
        seen = {}
        for theme in appearance.THEME_ORDER:
            colors, dark = colors_of(theme)
            check = self.open(colors)
            win_bg = str(check.win.cget('bg'))
            fg = str(check.model.cget('fg'))
            mbg = str(check.model.cget('bg'))
            gray = str(check.model.tag_cget('done', 'foreground'))
            seen[theme] = (win_bg, fg, gray, round(TC.contrast(fg, mbg), 2), round(TC.contrast(gray, mbg), 2))
            self.assertEqual(win_bg.lower(), colors['bg'].lower(), seen)
            self.assertEqual(mbg.lower(), win_bg.lower(), seen)
            self.assertGreaterEqual(TC.contrast(fg, mbg), 4.5, seen)                 # まだ打っていない字は読める
            self.assertNotEqual(gray.lower(), fg.lower(), seen)                      # 打った分は別の色
            self.assertGreaterEqual(TC.contrast(gray, mbg), TC.GRAY_MIN_CONTRAST, seen)   # 地の上でも読める
            self.assertGreater(TC.contrast(fg, mbg), TC.contrast(gray, mbg), seen)   # 打っていない字のほうが濃い
            for w in (check.skip_button, check.count_label, check.answer, check.skip_button.master, check.text):
                self.assertEqual(str(w.cget('bg')).lower(), win_bg.lower(), (theme, str(w)))   # 帯が浮かない
            check.text.insert('end', 'ab')
            check.update_progress()
            self.assertEqual([str(i) for i in check.model.tag_ranges('done')], ['1.0', '1.2'])
            check.close()
        print('theme', seen)

    def test_switch_back(self):
        colors, dark = colors_of('dark')
        with mock.patch.dict(os.environ, {'CN_TYPING_CHECK_THEME': '0'}):
            check = self.open(colors)
        self.assertIsNone(check.pal)
        self.assertEqual(str(check.model.tag_cget('done', 'foreground')), TC.PROGRESS_GRAY)


if __name__ == '__main__':
    unittest.main()
