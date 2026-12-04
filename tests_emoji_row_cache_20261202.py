# -*- coding: utf-8 -*-
"""絵文字の色の重ね: 位置の問い合わせを行ごとに控える（2026-12-02 取りまとめ・CN_EMOJI_ROW_CACHE）。写しの測り: 全部の行に
絵文字のある文で、スクロール40回のうち位置の問い合わせ（placements）が 4.2秒。スクロールでは行の上下の位置が動くだけで、
行の中の位置・大きさ・地の色は変わらない。
・スクロールした後の重ねの位置は、控えを使わない時と1つも違わない（見た目は変わらない）
・スクロールの後は、絵文字ごとの bbox を尋ね直さない（行の頭の位置だけ）
・字・タグ（選択など）が変われば控えを捨てて尋ね直す
CN_EMOJI_ROW_CACHE=0 で前の形。自分の窓だけ（Windows の色の絵文字の描き方が使える時だけ）。"""
import os
import time
import tkinter as tk
import unittest
from unittest import mock

import emoji_color as E

TEXT = '\n'.join('%d行目 会議の資料😀を確認する🎉と書いた' % i for i in range(1, 120))


class RowCache(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_EMOJI_ROW_CACHE': ''})
        p.start()
        self.addCleanup(p.stop)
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

    def pump(self, s):
        end = time.monotonic() + s
        while time.monotonic() < end:
            self.root.update(); time.sleep(0.01)

    def fresh(self):
        with mock.patch.dict(os.environ, {'CN_EMOJI_ROW_CACHE': '0'}):
            return E.EmojiOverlay.placements(self.overlay)

    def counted(self):
        calls = []
        real = self.overlay._call
        self.overlay._call = lambda *a: (calls.append(a[0]), real(*a))[1]
        try:
            got = E.EmojiOverlay.placements(self.overlay)
        finally:
            self.overlay._call = real
        return got, calls.count('bbox')

    def test_scroll_uses_rows_and_matches(self):
        E.EmojiOverlay.placements(self.overlay)                 # 控えを作る
        for _ in range(5):
            self.text.yview_scroll(2, 'units')
            self.root.update()
            before = self.fresh()                               # Tk の行の組み立てを済ませてから比べる
            got, bboxes = self.counted()
            after = self.fresh()
            if before == after:
                self.assertEqual(got, after)                    # 位置は控えなしと同じ
            self.assertLess(bboxes, len(got))                   # 絵文字ごとには尋ねない（新しく見えた行だけ）

    def test_changes_drop_the_rows(self):
        E.EmojiOverlay.placements(self.overlay)
        self.text.insert('5.0', '🌸')                           # 字が変わる
        self.text.tag_add('sel', '6.0', '6.end')                # 選択（地の色）
        self.root.update()
        self.fresh()
        got, _ = self.counted()
        self.assertEqual(got, self.fresh())

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_EMOJI_ROW_CACHE': '0'}):
            E.EmojiOverlay.placements(self.overlay)
            self.text.yview_scroll(2, 'units')
            self.root.update_idletasks()
            got, bboxes = self.counted()
            self.assertGreaterEqual(bboxes, len(got))


if __name__ == '__main__':
    unittest.main()
