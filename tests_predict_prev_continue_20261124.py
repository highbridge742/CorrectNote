# -*- coding: utf-8 -*-
"""予測候補に「直前の語を前に使った所の続き」を入れる（2026-11-24 うにさん「予測候補で行頭または文末ではない時、直前の単語を、
それより1つ前に使ったところの後ろに続く文字を先頭候補に入れる。先頭だが閉じる括弧のほうが先で、その次」）。
・カーソルの直前の語を、同じ欄のカーソルより前で最後に使った所で探し、その後ろの字（句読点・閉じ括弧・行末の手前まで・最長20字）
・閉じ括弧の候補があればその次、無ければ先頭
・行頭・文の終わり・読点・閉じ括弧の後では出さない。見つからなければ出さない。長い本文でも速い
CN_PREDICT_PREV_CONTINUE=0 で前の形。自分の Text の窓だけ・作った例文。"""
import os
import time
import tkinter as tk
import unittest
from unittest import mock

import f5_predict as F


class PrevContinue(unittest.TestCase):
    def setUp(self):
        import ime_watch
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.w = tk.Text(self.root)
        F.set_provider(None)
        p = mock.patch.object(ime_watch, 'wide_input', lambda hwnd: None)
        p.start()
        self.addCleanup(p.stop)

    def at_end(self, text):
        self.w.delete('1.0', 'end')
        self.w.insert('1.0', text)
        self.w.mark_set('insert', 'end-1c')
        before = self.w.get('insert linestart', 'insert')
        row = int(self.w.index('insert').split('.')[0])
        return F.predict(None, self.w, row, len(before), before)

    def test_continuation_comes_first(self):
        got = self.at_end('会議の資料を確認します。' + chr(10) + '明日も会議')
        self.assertEqual(got[0], 'の資料を確認します', got)

    def test_most_recent_use_above(self):
        text = '会議の資料を作ります。' + chr(10) + '会議の予定を決めました。' + chr(10) + '次の会議'
        got = self.at_end(text)
        self.assertEqual(got[0], 'の予定を決めました', got)            # 上へ探して最初に当たる所

    def test_after_the_closing_bracket(self):
        got = self.at_end('会議の資料を確認します。' + chr(10) + '（明日の会議')
        self.assertEqual(got[0], '）', got)                             # 閉じ括弧が先
        self.assertEqual(got[1], 'の資料を確認します', got)              # その次

    def test_cut_at_punctuation_and_length(self):
        got = self.at_end('予定、それから資料。' + chr(10) + 'あの予定')
        self.assertNotIn('、それから資料', got)
        long = 'あいうえおかきくけこさしすせそたちつてとなにぬねの'
        got = self.at_end('資料' + long + chr(10) + '次の資料')
        self.assertEqual(got[0], long[:F.PREV_CONTINUE_MAX], got)

    def test_not_at_head_or_sentence_end_or_when_missing(self):
        self.assertIsNone(F.prev_continue(None, self.w, 1, 0, ''))
        self.w.delete('1.0', 'end'); self.w.insert('1.0', '会議の資料。' + chr(10) + '会議。')
        self.assertIsNone(F.prev_continue(None, self.w, 2, 3, '会議。'))       # 文の終わりの後
        self.w.delete('1.0', 'end'); self.w.insert('1.0', '雨の日' + chr(10) + '会議')
        self.assertIsNone(F.prev_continue(None, self.w, 2, 2, '会議'))         # 前に使った所が無い
        self.w.delete('1.0', 'end'); self.w.insert('1.0', '会議' + chr(10) + '会議の資料')
        self.assertIsNone(F.prev_continue(None, self.w, 1, 2, '会議'))         # 下は探さない

    def test_fast_on_a_long_text(self):
        filler = chr(10).join('%d行目の作った文です。' % i for i in range(8000))                 # 約12万字（探す上限の20万字の中）
        self.w.delete('1.0', 'end')
        self.w.insert('1.0', '会議の資料を確認します。' + chr(10) + filler + chr(10) + '明日の会議')
        row = int(self.w.index('end-1c').split('.')[0])
        t = time.perf_counter()
        got = F.prev_continue(None, self.w, row, 5, '明日の会議')
        self.assertLess(time.perf_counter() - t, 0.5)
        self.assertEqual(got, 'の資料を確認します')

    def test_switch_back(self):
        with mock.patch.dict(os.environ, {'CN_PREDICT_PREV_CONTINUE': '0'}):
            got = self.at_end('会議の資料を確認します。' + chr(10) + '明日も会議')
        self.assertNotIn('の資料を確認します', got)


if __name__ == '__main__':
    unittest.main()
