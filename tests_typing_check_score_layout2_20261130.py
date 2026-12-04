# -*- coding: utf-8 -*-
"""タイピング検査のスコアの出し方（2026-11-29 15:15Z うにさん「決定とスキップのカウント表示を消す／ハートのアイコンは、累計の文字の
右に置く。累計だけ1行上にずらし、右揃えで右端に置く。／今回の獲得スコアは、累計の下に置き、括弧を外して、採点時の入力した文字列を
書き、その右に（ハートのアイコン +点数）と括弧に括って書く。」・CN_TYPING_CHECK_SCORE_LAYOUT2）。
・「決定 n・スキップ n」は出さない（記録は今まで通り・「記録をコピー」の知らせは出す）
・累計の行はボタンの行の1行上・右端に右寄せで「累計♥ N」（15:24Z うにさん「累計・ハート・スコア　とする。累計とハートの間には
  スペースを入れない」）
・その下（ボタンの行の右）に、採点した時に打った文字列と「（♥ +M）」。スコアの入らない時は「（♥ +0）」
・長い文字列は頭を「…」で詰め、右端の（♥ +M）は必ず見える
・スキップと記録をコピーは累計の行の左端に左詰め（15:30Z うにさん「スキップボタンを1行上に移し、スキップと記録をコピーボタンを
  左詰めで置く」）。一番下の行は打った文字列と（♥ +M）だけで、閉じ括弧は累計の右端とそろう所まで字を入れる（15:30Z「閉じた
  括弧の右側に」空きがあった）。CN_TYPING_CHECK_BUTTONS_UP=0 でボタンは一番下の行
CN_TYPING_CHECK_SCORE_LAYOUT2=0 で前の形（「累計 N（今回 +M）」と数え）。自分の窓だけ（アプリは作り物）。"""
import os
import shutil
import tempfile
import time
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import typing_check as TC

SAMPLE = '今日は雨が降っています。'


class Layout2(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_TYPING_CHECK_SCORE_LAYOUT2': '', 'CN_TYPING_CHECK_SCORE_KEEP': '0'})
        p.start()
        self.addCleanup(p.stop)
        q = mock.patch.multiple(TC, SCORE_ADD_DELAY_MS=0)
        q.start()
        self.addCleanup(q.stop)
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.dir = tempfile.mkdtemp(prefix='cn-tclayout2-')
        self.addCleanup(shutil.rmtree, self.dir, True)

    def open(self):
        app = NS(root=self.root, settings=NS(get=lambda k: None), _attested_surfaces={})
        with mock.patch.object(TC, 'art_dir', lambda: os.path.join(self.dir, 'none')):
            check = TC.TypingCheck(app, log=TC.Log(os.path.join(self.dir, 'log.jsonl')), samples=[SAMPLE])
        check.win.geometry('+10000+100')
        check._composition = lambda: ''
        check._pump = lambda: None
        self.root.update()
        self.addCleanup(check.close)
        return check

    def answer(self, check, typed, match=True):
        job = dict(id='t-%d' % len(check.results), sample=SAMPLE, typed=typed, asked=time.monotonic(),
                   sample_reading='きょうはあめがふっています', typed_kana='きょうはあめがふっています' if match else 'あ',
                   timer_left=1.0)
        check._answered(job, dict(corrected=SAMPLE if match else 'あ', original=typed))
        self.root.update()
        return check.results[-1]

    def test_total_row_and_gain_row(self):
        check = self.open()
        check._key_down(NS(keysym='a', keycode=65))
        check.text.insert('end', 'きょうはあめがふっています')
        check.decide()
        self.root.update()
        self.assertEqual(check.count_label.cget('text'), '')                  # 決定・スキップの数は出さない
        rec = self.answer(check, '今日は雨が降っています。')
        self.assertEqual(check.score_word.cget('text'), '累計')
        self.assertEqual(check.score_label.cget('text'), '%d' % rec['score_total'])
        heart, word, number = check.score_heart, check.score_word, check.score_label
        self.assertLessEqual(abs(heart.winfo_rootx() - (word.winfo_rootx() + word.winfo_width())), 1)   # 累計のすぐ右（空けない）
        self.assertGreaterEqual(number.winfo_rootx(), heart.winfo_rootx() + heart.winfo_width() - 1)   # その右に数字
        self.assertLessEqual(abs(number.winfo_rooty() + number.winfo_height() / 2
                                 - (check.skip_button.winfo_rooty() + check.skip_button.winfo_height() / 2)), 4)   # ボタンと同じ行
        self.assertLess(check.skip_button.winfo_rootx(), number.winfo_rootx())                        # ボタンは左
        right = check.win.winfo_rootx() + check.win.winfo_width()
        self.assertLessEqual(right - (number.winfo_rootx() + number.winfo_width()), 20)               # 右端
        self.assertEqual(check.gain_text.cget('text'), '今日は雨が降っています。')
        self.assertEqual(check.gain_points.cget('text'), '+%d）' % rec['score'])
        self.assertTrue(check.gain_heart.winfo_ismapped())
        self.assertGreater(check.gain_points.winfo_rooty(), check.score_label.winfo_rooty())  # 累計の下

    def test_no_score_shows_zero(self):
        check = self.open()
        self.answer(check, 'あ', match=False)
        self.assertEqual(check.gain_points.cget('text'), '+0）')

    def test_long_text_is_cut_at_the_head(self):
        check = self.open()
        long = 'きょうはあめがふっていますがかさをもっていないのでこまっていますそれでもでかけます'
        self.answer(check, long)
        shown = check.gain_text.cget('text')
        self.assertTrue(shown.startswith('…'), shown)
        self.assertTrue(long.endswith(shown[1:]))
        right = check.win.winfo_rootx() + check.win.winfo_width()
        paren = check.gain_points.winfo_rootx() + check.gain_points.winfo_width()
        self.assertLessEqual(paren, right)                                                            # 必ず見える
        total_right = check.score_label.winfo_rootx() + check.score_label.winfo_width()
        self.assertLessEqual(abs(total_right - paren), 3)                                             # 閉じ括弧は累計の右端まで
        foot = check.gain_frame.master
        self.assertLessEqual(check.gain_text.winfo_rootx() - foot.winfo_rootx(), 20)                  # 左端まで使う
        self.assertGreater(check.gain_points.winfo_rooty(), check.skip_button.winfo_rooty())          # ボタンは上の行

    def test_buttons_down_switch(self):
        with mock.patch.dict(os.environ, {'CN_TYPING_CHECK_BUTTONS_UP': '0'}):
            check = self.open()
            self.answer(check, '今日は雨が降っています。')
            self.assertGreater(check.skip_button.winfo_rooty(), check.score_label.winfo_rooty())

    def test_switch_off_is_the_old_form(self):
        with mock.patch.dict(os.environ, {'CN_TYPING_CHECK_SCORE_LAYOUT2': '0'}):
            check = self.open()
            rec = self.answer(check, '今日は雨が降っています。')
            self.assertEqual(check.score_label.cget('text'), '累計 %d（今回 +%d）' % (rec['score_total'], rec['score']))


if __name__ == '__main__':
    unittest.main()
