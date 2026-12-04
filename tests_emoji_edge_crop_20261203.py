# -*- coding: utf-8 -*-
"""欄の下の端で切れた行の絵文字は、本来の大きさで、見えている分だけが見える（2026-12-03・取りまとめ 12:37Z
「上下半分が欠けて見える」を調べて見つけた・CN_EMOJI_EDGE_CROP）。
Tk の bbox は下の端で切れた字の箱を見えている分の高さで返し、前は重ねの絵文字をその高さに合わせて小さく描いた。見えている分が
4〜16px の間は点のような小さい絵文字か何も出ず、行が全部見えた時に急に出た。
・下の端で切れた行（見えている分 10px 以上）でも、絵文字の黄色が、全部見える行と同じ上からの位置で始まり、見えている下の端まで続く
・上の端で切れた行は、重ねの窓を欄の内側（枠と余白の内）から置き、絵文字の下の分が見える。枠と余白の所に絵文字の画が出ない
  （前は重ねの窓が枠の上まで出て、3px ずつ動かすと枠の所の 3px が欠けるコマが1つおきに出た）
・CN_EMOJI_EDGE_CROP=0（前の形）ではそうならない（この試験が見分けられることの確かめ）
画は窓の DC から写す（画面に出る画）。自分の窓だけ・Windows の色の絵文字の描き方が使える時だけ。run_on_desktop で回す。"""
import os
import time
import tkinter as tk
import unittest
from unittest import mock

import emoji_color as E

TEXT = '\n'.join(('%d行目 会議の資料😀を確認する' if i % 7 == 3 else '%d行目 会議の資料を確認する') % i for i in range(1, 120))


class EdgeCrop(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.geometry('600x500+30+30')
        self.addCleanup(self.root.destroy)
        self.text = tk.Text(self.root, font=('Yu Gothic UI', 12), wrap='word', width=40)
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

    def cut_rows(self):
        """下の端で切れた行の重ねを作り、[(見えている高さ, 重ねの上, 黄色の画素の数の行ごとの並び)]（見えている分 10px 以上）と、
        全部見える行の重ねの上からの同じ並びを返す。"""
        t, ov = self.text, self.overlay
        bottom = t.winfo_height() - 4
        got = []
        full = None
        for px in range(0, 63, 3):
            t.yview('20.0'); self.pump(0.05)
            t.yview_scroll(px, 'pixels'); self.pump(0.4)
            prof = yellow_profile(t, ov.shown[0][0] if ov.shown else 0, 30)
            for x, y, w, h, text, bg in ov.shown:
                if y + h >= bottom:
                    if 10 <= h < 21:
                        got.append((h, y, prof[y:y + h]))
                elif full is None and y > 10:
                    full = prof[y:y + h]
        self.assertIsNotNone(full)
        self.assertTrue(got)
        self.assertGreater(max(full), 8, full)
        return got, full

    @staticmethod
    def same_top(cut, full):
        """切れた行の黄色の並びが、全部見える行の上からの並びと同じ（見えている下の端の1行は除く・1行に3画素までの差）。"""
        return all(abs(a - b) <= 3 for a, b in zip(cut[:-1], full))

    def test_cut_row_shows_its_top_part(self):
        with mock.patch.dict(os.environ, {'CN_EMOJI_EDGE_CROP': ''}):
            got, full = self.cut_rows()
        for h, y, cut in got:
            self.assertTrue(self.same_top(cut, full), (h, y, cut, full))        # 本来の大きさの上の分が見える

    def top_rows(self):
        """上の端で切れた行を作り、[(重ねの本来の上, 重ねの本来の高さ, 置いた重ねの窓の上, 黄色の並び)]と全部見える行の並びと
        欄の内側の上を返す。"""
        t, ov = self.text, self.overlay
        inset = int(str(t.cget('borderwidth'))) + int(str(t.cget('highlightthickness'))) + int(str(t.cget('pady')))
        full = None
        got = []
        for px in range(0, 21, 3):
            t.yview('24.0'); self.pump(0.05)
            t.yview_scroll(px, 'pixels'); self.pump(0.4)
            prof = yellow_profile(t, ov.shown[0][0] if ov.shown else 0, 30)
            for (x, y, w, h, text, bg), label in zip(ov.shown, ov.labels):
                if full is None and 10 < y and y + h < t.winfo_height() - 10:
                    full = prof[y:y + h]
                if y < inset:
                    got.append((y, h, label.winfo_y() if label.winfo_ismapped() else None, prof[:max(0, y + h)]))
        self.assertIsNotNone(full)
        self.assertTrue(got)
        return got, full, inset

    def test_top_cut_row_stays_inside(self):
        with mock.patch.dict(os.environ, {'CN_EMOJI_EDGE_CROP': ''}):
            got, full, inset = self.top_rows()
        for y, h, placed, prof in got:
            if placed is not None:
                self.assertGreaterEqual(placed, inset, (y, h, placed, inset))           # 重ねの窓は欄の内側から
            self.assertEqual(prof[:inset], [0] * len(prof[:inset]), (y, h, prof))     # 枠と余白の所に絵文字の画が出ない
            inner = prof[inset:]
            want = full[inset - y:]
            self.assertTrue(all(abs(a - b) <= 3 for a, b in zip(inner[1:], want[1:])), (y, h, inner, want))   # 本来の大きさの下の分

    def test_top_switch_off_goes_over_the_border(self):
        with mock.patch.dict(os.environ, {'CN_EMOJI_EDGE_CROP': '0'}):
            got, full, inset = self.top_rows()
        self.assertTrue([g for g in got if g[2] is not None and g[2] < inset], (got, inset))    # 前の形: 枠の上まで出る

    def test_switch_off_shrinks_it(self):
        with mock.patch.dict(os.environ, {'CN_EMOJI_EDGE_CROP': '0'}):
            got, full = self.cut_rows()
        self.assertTrue([g for g in got if not self.same_top(g[2], full)], (got, full))   # 前の形: 小さく描くか何も出ない


def yellow_profile(widget, x, width):
    """欄の行（px）ごとの、x から width 画素の中の絵文字（😀）の黄色の画素の数。"""
    import ctypes
    from tests_emoji_first_step_20261203 import BIH
    u = ctypes.windll.user32; g = ctypes.windll.gdi32
    hwnd = u.GetAncestor(widget.winfo_id(), 2)
    r = (ctypes.c_long * 4)(); u.GetWindowRect(hwnd, r)
    w, h = r[2] - r[0], r[3] - r[1]
    hdc = u.GetWindowDC(hwnd); mdc = g.CreateCompatibleDC(hdc); bmp = g.CreateCompatibleBitmap(hdc, w, h)
    old = g.SelectObject(mdc, bmp); g.BitBlt(mdc, 0, 0, w, h, hdc, 0, 0, 0x00CC0020)
    raw = ctypes.create_string_buffer(w * h * 4)
    bi = BIH(40, w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
    g.GetDIBits(mdc, bmp, 0, h, raw, ctypes.byref(bi), 0)
    buf = raw.raw
    g.SelectObject(mdc, old); g.DeleteObject(bmp); g.DeleteDC(mdc); u.ReleaseDC(hwnd, hdc)
    x0, y0 = widget.winfo_rootx() - r[0] + x, widget.winfo_rooty() - r[1]
    out = []
    for y in range(y0, y0 + widget.winfo_height()):
        base = y * w * 4
        n = 0
        for xx in range(x0, x0 + width):
            b, gg, rr = buf[base + xx * 4], buf[base + xx * 4 + 1], buf[base + xx * 4 + 2]
            if rr > 215 and 140 < gg < 235 and b < 110:
                n += 1
        out.append(n)
    return out


if __name__ == '__main__':
    unittest.main()
