# -*- coding: utf-8 -*-
"""タイピング検査の 11-29 03:39Z の追加の直し（うにさん）:
「・タイマーの数字の左に、時計のアイコンを出す。絵文字でもよい。タイマーの桁が下がってもずれないように。
・累計の右に、ハートのアイコンを出す。絵文字でもよい。
・文字を確定する位置と、決定後に回答が出る位置の縦の位置を合わせる。すると余白ができるので、2行分ほどウインドウの縦幅を縮める。
・chara_waitingが出る待ち時間を5秒増やす」
・時計とハートは Tk の絵（Canvas の丸と線）で描く（Tk 8.6 の絵文字は色が付かず、字によっては白黒の箱になる）
・タイマーの数字は右の端をそろえ、時計は一番広い数字（88.8）の左に固定する（数字が 10.0 → 9.9 と短くなっても時計は動かない）
・変換中の字（隠した入力欄の所に描く）は、決定後に打った文が出るお手本の2行目と同じ高さ。前回足した2行の空きは外す
・chara_waiting は 13秒 → 18秒
自分の窓だけ（アプリは作り物）。"""
import os
import shutil
import tempfile
import time
import tkinter as tk
import tkinter.font as tkfont
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import typing_check as TC


class Base(unittest.TestCase):
    def setUp(self):
        # 決定後の時間は 11-29 06:35Z うにさんの指定で既定が変わった（入力文まで 1200・次まで 3000・スコアまで 2700）。
        # この試験は流れを見るので、前の既定の時間で見る（新しい既定は tests_typing_check_pos_20261129）
        _times = mock.patch.multiple(TC, SHOW_TYPED_AFTER_MS=300, HOLD2_MS=2000, PLEASE_MS=1200, SCORE_ADD_DELAY_MS=0)
        _times.start()
        self.addCleanup(_times.stop)
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.dir = tempfile.mkdtemp(prefix='cn-tcicons-')
        self.addCleanup(shutil.rmtree, self.dir, True)

    def png(self, name, color):
        img = tk.PhotoImage(master=self.root, width=40, height=40)
        img.put(color, to=(0, 0, 40, 40))
        img.write(os.path.join(self.dir, 'chara_%s.png' % name), format='png')

    def open(self, art=True):
        if art:
            for i, name in enumerate(('normal', 'surprised', 'please', 'start', 'waiting', 'bind')):
                self.png(name, '#%02x%02x%02x' % (40 * i, 200 - 30 * i, 120))
        app = NS(root=self.root, settings=NS(get=lambda k: None), _attested_surfaces={})
        log = TC.Log(os.path.join(self.dir, 'log.jsonl'))
        with mock.patch.object(TC, 'art_dir', lambda: self.dir if art else os.path.join(self.dir, 'none')):
            check = TC.TypingCheck(app, log=log, samples=['今日は雨が降っています。', '本を読むのが好きです。'])
        check.win.geometry('+10000+100')
        check._composition = lambda: ''
        check._pump = lambda: None
        self.root.update()
        self.addCleanup(check.close)
        return check

    def pump(self, s):
        end = time.monotonic() + s
        while time.monotonic() < end:
            self.root.update(); time.sleep(0.01)


class Clock(Base):
    def test_clock_stays_left_of_the_number(self):
        check = self.open()
        c = check.chara.canvas
        self.assertTrue(c.find_withtag('clock'))
        spots = []
        for seconds in (12.3, 9.9, 0.4):
            check._show_timer(seconds)
            self.root.update()
            spots.append((c.bbox('clock'), c.bbox(check.timer_item)[2], c.bbox(check.timer_item)[0]))
        self.assertEqual(len({s[0] for s in spots}), 1)                     # 時計は動かない
        self.assertEqual(len({s[1] for s in spots}), 1)                     # 数字の右の端もそろう
        self.assertLessEqual(spots[0][0][2], min(s[2] for s in spots))      # 時計は数字の左
        check._show_timer(0.0, hidden=True)
        self.assertEqual(c.itemcget(c.find_withtag('clock')[0], 'state'), 'hidden')   # 隠す時は一緒に

    def test_clock_without_art(self):
        check = self.open(art=False)
        self.assertIsNotNone(check.timer_clock)
        self.root.update()
        self.assertLess(check.timer_clock.winfo_rootx(), check.timer_label.winfo_rootx())
        x = check.timer_clock.winfo_rootx()
        check._show_timer(12.3); self.root.update()
        check._show_timer(2.3); self.root.update()
        self.assertEqual(check.timer_clock.winfo_rootx(), x)


class Heart(Base):
    def test_heart_right_of_the_total(self):
        check = self.open()
        self.root.update()
        heart = check.score_heart
        self.assertTrue(heart.find_all())
        # 15:24Z うにさん「累計・ハート・スコア　とする。累計とハートの間にはスペースを入れない」: ハートは「累計」の字のすぐ右
        # （数字の左・tests_typing_check_score_layout2_20261130）。前の出し方（=0）は数字の右
        left = getattr(check, 'score_word', None) if getattr(check, 'layout2', False) else check.score_label
        self.assertGreaterEqual(heart.winfo_rootx(), left.winfo_rootx() + left.winfo_width() - 1)


class SameLine(Base):
    def test_composition_and_answer_share_a_line(self):
        check = self.open()
        self.root.update()
        typed_y = check.text.winfo_rooty()                                  # 変換中の字はここに描く
        check._key_down(NS(keysym='a', keycode=65))
        check.text.insert('end', 'きょうはあめがふっています')
        check.decide()
        self.pump(0.45)
        line2 = check.model.dlineinfo('2.0')
        self.assertIsNotNone(line2)
        self.assertLessEqual(abs(check.model.winfo_rooty() + line2[1] - typed_y), 2)
        foot = check.skip_button.master
        if getattr(check, 'layout2', False):
            foot = check.score_label.master     # 11-29 15:15Z: 累計の行がボタンの行の1行上に入った（その行までの空きを見る）
        line = tkfont.Font(root=self.root, font=('Yu Gothic UI', 14)).metrics('linespace')
        gap = foot.winfo_rooty() - (check.model.winfo_rooty() + check.model.winfo_height())
        self.assertLess(gap, line)                                          # お手本とボタンの間の空きは外した


class Waiting(unittest.TestCase):
    def test_waiting_is_five_seconds_longer(self):
        self.assertEqual(TC.WAITING_S, 18.0)


if __name__ == '__main__':
    unittest.main()
