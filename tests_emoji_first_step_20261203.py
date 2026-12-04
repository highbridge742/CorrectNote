# -*- coding: utf-8 -*-
"""止まっていた所から動き出した最初の一歩で、絵文字の重ねの前の場所がすぐ描き直される（2026-12-03・取りまとめ 12:37Z
「動き出しの最初の一歩で前の場所に 0.2〜0.45 秒残る件を直す」・CN_EMOJI_CLEAR_OLD_NOW）。
動き出しの一歩: ホイールなどで欄が動くと、手すきの見直し（_idle）が予約され、見回り（_tick）が重ねを置き直す。見回りの中の
今すぐの描き直し（update_idletasks）がその _idle を回し、前は _idle の終わりで「自分の回」の印（_flush）が外れた。見回りの
残り（前の場所の描き直し・_clear_old）は呼んだ側の命令の中の扱いになって後回しになり、間に重い仕事（右の欄の描き・解析）が
入ると、前の場所に重ねの画が 0.2 秒ほど残った（アプリの写しの窓の画: ホイール・スクロールバー・タッチの惰性）。
・見回りで置き直した直後（ほかの仕事を1つも回さない時点）で、前の場所に絵文字の画が残っていない
・呼んだ側の命令の中から置き直した時も、時刻の予約だけが回れば（手すきの回が来なくても）前の場所は描き直される
・CN_EMOJI_CLEAR_OLD_NOW=0（前の形）では残る（この試験が見分けられることの確かめ）
画は窓の DC から写す（画面に出る画）。自分の窓だけ・Windows の色の絵文字の描き方が使える時だけ。run_on_desktop で回す。"""
import ctypes
import os
import time
import tkinter as tk
import _tkinter
import unittest
from unittest import mock

import emoji_color as E

TEXT = '\n'.join(('%d行目 会議の資料😀を確認する' if i == 12 else '%d行目 会議の資料を確認する') % i for i in range(1, 80))


class BIH(ctypes.Structure):
    _fields_ = [('a', ctypes.c_uint32), ('w', ctypes.c_int32), ('h', ctypes.c_int32), ('p', ctypes.c_uint16), ('b', ctypes.c_uint16),
                ('c', ctypes.c_uint32), ('s', ctypes.c_uint32), ('x', ctypes.c_int32), ('y', ctypes.c_int32), ('u', ctypes.c_uint32),
                ('i', ctypes.c_uint32)]


def yellow_rows(widget):
    """欄の中で、絵文字（😀）の黄色の画素がある行（px）の塊 [(上, 下)]。"""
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
    x0, y0 = widget.winfo_rootx() - r[0], widget.winfo_rooty() - r[1]
    rows = []
    for y in range(y0, y0 + widget.winfo_height()):
        base = y * w * 4
        n = 0
        for x in range(x0, x0 + widget.winfo_width()):
            b, gg, rr = buf[base + x * 4], buf[base + x * 4 + 1], buf[base + x * 4 + 2]
            if rr > 230 and 160 < gg < 225 and b < 90:      # 絵文字の顔の黄色（字のにじみの色は数個まで）
                n += 1
        hit = n >= 4
        if hit:
            if rows and rows[-1][1] >= y - y0 - 6:      # 6px までの切れ目は同じ絵文字
                rows[-1][1] = y - y0
            else:
                rows.append([y - y0, y - y0])
    return [tuple(r) for r in rows]


class FirstStep(unittest.TestCase):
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
        self.overlay._stop()             # 見回り（90ms ごと）は止める: 置き直しは試験が呼ぶ時だけ
        self.pump(1.0)

    def pump(self, s):
        end = time.monotonic() + s
        while time.monotonic() < end:
            self.root.update(); time.sleep(0.01)

    def settle(self):
        ov = self.overlay
        ov.stopped = False
        ov._flush = True
        ov.refresh()                     # 止まっている所の重ね
        ov._flush = False
        self.pump(0.5)
        before = yellow_rows(self.text)
        self.assertEqual(len(before), 1, before)
        return before

    def own_turn_step(self):
        """アプリと同じ道: 欄が動く → 手すきの見直しが予約される → 見回りが置き直す。見回りが終わった時点の画を見る。"""
        ov = self.overlay
        before = self.settle()
        self.text.yview_scroll(3, 'units')
        ov.schedule()                    # ホイール・動いた知らせで予約される手すきの見直し
        ov._tick()                       # 見回り（自分の回）
        if ov.poll is not None:
            ov.w.after_cancel(ov.poll); ov.poll = None      # 予約した欄で取り消す（root では欄の後始末と二重に消える）
        after = yellow_rows(self.text)   # ほかの仕事を1つも回さない（重い仕事が続く間の画）
        y_new = int(ov.shown[0][1]) if ov.shown else None
        return before, after, y_new

    def caller_step(self):
        """呼んだ側の命令の中から置き直す（_flush ではない）。手すきの回が来ない間（時刻の予約だけ回る）の画を見る。"""
        ov = self.overlay
        before = self.settle()
        self.text.yview_scroll(3, 'units')
        ov.refresh()
        time.sleep(0.01)
        for _ in range(5):
            self.root.dooneevent(_tkinter.TIMER_EVENTS | _tkinter.DONT_WAIT)
        after = yellow_rows(self.text)
        y_new = int(ov.shown[0][1]) if ov.shown else None
        return before, after, y_new

    def check(self, got, left):
        before, after, y_new = got
        old = [r for r in after if abs(r[0] - before[0][0]) <= 2]
        if left:
            self.assertTrue(old, got)                       # 前の形: 前の場所に残る
        else:
            self.assertEqual(old, [], got)                  # 前の場所に絵文字の画が残っていない
            self.assertTrue(after, got)                     # 新しい場所には出ている

    def test_own_turn_old_place_is_drawn_again(self):
        with mock.patch.dict(os.environ, {'CN_EMOJI_CLEAR_OLD_NOW': ''}):
            self.check(self.own_turn_step(), left=False)

    def test_own_turn_switch_off_leaves_it(self):
        with mock.patch.dict(os.environ, {'CN_EMOJI_CLEAR_OLD_NOW': '0'}):
            self.check(self.own_turn_step(), left=True)

    def test_caller_old_place_is_drawn_again(self):
        with mock.patch.dict(os.environ, {'CN_EMOJI_CLEAR_OLD_NOW': ''}):
            self.check(self.caller_step(), left=False)

    def test_caller_switch_off_leaves_it(self):
        with mock.patch.dict(os.environ, {'CN_EMOJI_CLEAR_OLD_NOW': '0'}):
            self.check(self.caller_step(), left=True)


if __name__ == '__main__':
    unittest.main()
