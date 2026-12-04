# -*- coding: utf-8 -*-
"""タイピング検査の窓の見た目（2026-11-24 うにさん「入力欄を隠す」「入力した文字に応じて、問題文を左からグレー文字にする。
文字の一致は見ない。読点があったらそこで足並みを合わせる」）。
・入力欄は見えない（幅・高さが小さく、字・地・入力カーソルが窓の地の色）が、打てて Enter・スキップが効く（CN_TYPING_CHECK_HIDE_INPUT）
・お手本は打った字数ぶん左から灰色。読点・句点の数でお手本の区切りに合わせ直し、次の区切りの手前で止める。消すと戻る
  （CN_TYPING_CHECK_PROGRESS）
・=0 で前の形（見える入力欄・お手本は Label）
前半は数え方だけ、後半は自分の窓（アプリは作り物）で窓を開く。"""
import os
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import typing_check as TC


class GrayCount(unittest.TestCase):
    def test_by_count_without_matching(self):
        self.assertEqual(TC.gray_count('今日は雨です', ''), 0)
        self.assertEqual(TC.gray_count('今日は雨です', 'abc'), 3)               # 字が合っているかは見ない
        self.assertEqual(TC.gray_count('今日は雨です', 'あいうえおかきくけ'), 6)  # はみ出さない

    def test_realign_at_commas(self):
        sample = 'あいう、えおか、きく。'
        self.assertEqual(TC.gray_count(sample, 'xx'), 2)
        self.assertEqual(TC.gray_count(sample, 'xxxxxx'), 3)                   # 読点の手前で止まる
        self.assertEqual(TC.gray_count(sample, 'x、'), 4)                      # 読点を打ったら読点の後へ合わせる
        self.assertEqual(TC.gray_count(sample, 'x、y'), 5)
        self.assertEqual(TC.gray_count(sample, 'xxxxx、yyyyyyy'), 7)           # 次の読点の手前まで
        self.assertEqual(TC.gray_count(sample, 'a、b，c'), 9)                  # 全角のカンマも読点
        self.assertEqual(TC.gray_count(sample, 'a、b、c。'), len(sample))
        self.assertEqual(TC.gray_count(sample, 'x、y')
                         - TC.gray_count(sample, 'x、'), 1)                    # 消すと戻る（字数で決まる）


class Window(unittest.TestCase):
    def setUp(self):
        # 2026-11-24 16:15Z うにさんの指定で、決定の後は打った文を1秒止めて出してから次の文へ進む（制限時間・CN_TYPING_CHECK_TIMER）。
        # この試験は止めの無い形で見る（止めは tests_typing_check_timer_20261125）
        _p_timer = mock.patch.dict(os.environ, {'CN_TYPING_CHECK_TIMER': '0'})
        _p_timer.start()
        self.addCleanup(_p_timer.stop)

    def open(self):
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        app = NS(root=root, settings=NS(get=lambda k: None), _attested_surfaces={})
        log = TC.Log(os.path.join(__import__('tempfile').mkdtemp(prefix='cn-tcview-'), 'log.jsonl'))
        check = TC.TypingCheck(app, log=log, samples=['あいう、えおか、きく。'])
        check.win.geometry('760x260+10000+100')
        check._composition = lambda: ''
        root.update()
        self.addCleanup(check.close)
        return check, root

    def test_hidden_input_and_gray(self):
        check, root = self.open()
        t = check.text
        self.assertTrue(check.hidden_input)
        self.assertLess(t.winfo_width(), 20)                                  # 見えない大きさ
        self.assertEqual(str(t.cget('fg')), str(t.cget('bg')))                 # 字も地の色
        self.assertEqual(str(t.cget('insertbackground')), str(t.cget('bg')))
        t.insert('end', 'xx')
        self.assertEqual(check.update_progress(), 2)
        self.assertEqual([str(i) for i in check.model.tag_ranges('done')], ['1.0', '1.2'])
        t.insert('end', '、y')
        self.assertEqual(check.update_progress(), 5)
        t.delete('end-2c', 'end-1c')                                          # 消す
        self.assertEqual(check.update_progress(), 4)
        self.assertEqual([str(i) for i in check.model.tag_ranges('done')], ['1.0', '1.4'])
        check.decide()                                                         # Enter（決定）は今までどおり
        self.assertEqual(t.get('1.0', 'end-1c'), '')
        self.assertEqual(check.update_progress(), 0)                           # 次の文は灰色なし
        check.skip()
        self.assertEqual(check.skipped, 1)
        # 変換中の字（未確定）では進まない（2026-11-24 15:10Z うにさん「文字を確定していない時は、まだグレーにしない」）
        check._composition = lambda: 'へんかんちゅう'
        t.insert('end', 'ab')
        self.assertEqual(check.update_progress(), 2)
        # 窓を押したら入力欄へ（焦点は試しの窓では見ない・束縛があること）
        self.assertTrue(check.model.bind('<Button-1>'))

    def test_switch_back(self):
        with mock.patch.dict(os.environ, {'CN_TYPING_CHECK_HIDE_INPUT': '0', 'CN_TYPING_CHECK_PROGRESS': '0'}):
            check, root = self.open()
        self.assertFalse(check.hidden_input)
        self.assertIsInstance(check.model, tk.Label)
        self.assertGreater(check.text.winfo_width(), 100)                      # 前の形: 見える入力欄
        self.assertIsNone(check.update_progress())


if __name__ == '__main__':
    unittest.main()
