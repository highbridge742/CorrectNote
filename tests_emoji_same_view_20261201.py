# -*- coding: utf-8 -*-
"""絵文字の色の重ね: 見えている所が前回と同じなら、位置の問い合わせ・隠しの付け直し・欄の描き直しを飛ばす（2026-12-01 取りまとめ
16:47Z・本体の止まり・CN_EMOJI_SAME_VIEW_SKIP）。写しで、重ねの出し直し（90ms ごとの見回り _tick・_idle・_repaint_later）が、
絵文字の多い画面では1回で数百ms かかっていた。
・何も変わらない見回りでは、位置を問い合わせない（placements を呼ばない）
・スクロール・字の書き換え・欄の大きさ・焦点が変われば、今まで通り全部やり直し、重ねは今の絵文字の位置にある
CN_EMOJI_SAME_VIEW_SKIP=0 で前の形。自分の窓だけ（Windows の色の絵文字の描き方が使える時だけ）。"""
import os
import time
import tkinter as tk
import unittest
from unittest import mock

import emoji_color as E

TEXT = '\n'.join('%d行目 会議の資料😀を確認する🎉' % i for i in range(1, 80))


class SameView(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_EMOJI_SAME_VIEW_SKIP': ''})
        p.start()
        self.addCleanup(p.stop)
        self.root = tk.Tk()
        self.root.geometry('700x500+30+30')
        self.addCleanup(self.root.destroy)
        self.text = tk.Text(self.root, font=('Yu Gothic UI', 12))
        self.text.pack(fill='both', expand=True)
        self.text.insert('1.0', TEXT)
        self.overlay = E.install(self.text)
        if self.overlay is None:
            self.skipTest('no colour emoji renderer')
        self.pump(1.0)
        self.calls = []
        real = self.overlay.placements
        self.overlay.placements = lambda: (self.calls.append(1), real())[1]

    def pump(self, s):
        end = time.monotonic() + s
        while time.monotonic() < end:
            self.root.update(); time.sleep(0.01)

    def fresh_matches(self):
        real = E.EmojiOverlay.placements(self.overlay)
        return [(x, y, t) for x, y, w, h, t, bg in self.overlay.shown] == [(x, y, t) for x, y, w, h, t, bg in real]

    def test_idle_ticks_do_not_ask_again(self):
        self.pump(0.2)
        del self.calls[:]
        self.pump(1.0)                                   # 何も変えない（90ms ごとの見回りが約10回）
        self.assertEqual(self.calls, [])
        self.assertTrue(self.fresh_matches())

    def test_changes_are_redone(self):
        for change in (lambda: self.text.yview_scroll(3, 'units'),
                       lambda: self.text.insert('1.0', '🌸'),
                       lambda: self.root.geometry('640x480+30+30'),
                       lambda: self.text.tag_add('sel', '2.0', '2.end')):
            del self.calls[:]
            change()
            self.pump(0.5)
            self.assertTrue(self.calls)                  # やり直した
            self.assertTrue(self.fresh_matches())        # 重ねは今の位置（二重にならない）

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_EMOJI_SAME_VIEW_SKIP': '0'}):
            del self.calls[:]
            self.pump(0.5)
            self.assertTrue(self.calls)


if __name__ == '__main__':
    unittest.main()
