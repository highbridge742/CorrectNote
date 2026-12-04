# -*- coding: utf-8 -*-
"""タイピング検査の窓の 16:54Z の追加（2026-11-24 うにさん・CN_TYPING_CHECK_CHARA2）。
・タイマーは 0 で隠れる（次へは進まない）・絵の右下
・開いた時は chara_start、1字目で chara_normal。半角／全角などの切り替えキーではタイマーも絵も始めない
・決定: タイマーとお手本を消し、0.3秒後にお手本の1行下に打った文、2秒止めて次の文
・chara_normal のまま13秒キーが無ければ chara_waiting、キーで戻る
・5字以上少ない決定が3回続いたら chara_bind、2字以内の決定で解ける（3〜4字少ないのは数をそのまま）
・絵が無い時は chara_normal で代わり
・=0 で前の形
作り物の小さな PNG・自分の窓だけ（アプリは作り物）。"""
import os
import shutil
import tempfile
import time
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import typing_check as TC


class Chara2(unittest.TestCase):
    def setUp(self):
        # 決定後の時間は 11-29 06:35Z うにさんの指定で既定が変わった（入力文まで 1200・次まで 3000・スコアまで 2700）。
        # この試験は流れを見るので、前の既定の時間で見る（新しい既定は tests_typing_check_pos_20261129）
        _times = mock.patch.multiple(TC, SHOW_TYPED_AFTER_MS=300, HOLD2_MS=2000, PLEASE_MS=1200, SCORE_ADD_DELAY_MS=0)
        _times.start()
        self.addCleanup(_times.stop)
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.dir = tempfile.mkdtemp(prefix='cn-chara2-')
        self.addCleanup(shutil.rmtree, self.dir, True)

    def png(self, name, color):
        img = tk.PhotoImage(master=self.root, width=40, height=40)
        img.put(color, to=(0, 0, 40, 40))
        img.write(os.path.join(self.dir, 'chara_%s.png' % name), format='png')

    def open(self, names=('normal', 'surprised', 'please', 'start', 'waiting', 'bind')):
        for i, name in enumerate(names):
            self.png(name, '#%02x%02x%02x' % (40 * i, 200 - 30 * i, 120))
        app = NS(root=self.root, settings=NS(get=lambda k: None), _attested_surfaces={})
        log = TC.Log(os.path.join(self.dir, 'log.jsonl'))
        with mock.patch.object(TC, 'art_dir', lambda: self.dir):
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

    def key(self, check, sym='a', code=65):
        return check._key_down(NS(keysym=sym, keycode=code))

    def shown(self, check):
        c = check.chara
        return str(c.canvas.itemcget(c.picture, 'image'))

    def test_start_then_normal_and_switch_keys(self):
        check = self.open()
        self.assertEqual(check.chara.state, 'start')
        self.assertEqual(self.shown(check), str(check.chara.images['start']))
        for sym, code in (('Kanji', 0x19), ('Zenkaku_Hankaku', 0xF3), ('Eisu_toggle', 0xF0), ('Shift_L', 0x10)):
            self.key(check, sym, code)                                         # 切り替えキー
        self.assertEqual(check.chara.state, 'start')
        self.assertIsNone(check.timer_start)                                   # タイマーも始まらない
        self.key(check)
        self.assertEqual(check.chara.state, 'normal')
        self.assertIsNotNone(check.timer_start)

    def test_timer_bottom_right_and_hidden_at_zero(self):
        check = self.open()
        c = check.chara.canvas
        x, y = c.coords(check.timer_item)
        self.assertGreater(x, int(c.cget('width')) / 2)
        self.assertGreater(y, int(c.cget('height')) / 2)                       # 絵の右下
        sample = check.sample
        check.limit = 0.3
        self.key(check)
        self.pump(0.6)
        self.assertEqual(check.timer_text, '')                                 # 0 で隠れる
        self.assertTrue(check.timer_up)
        self.assertEqual(check.sample, sample)                                 # 次へは進まない

    def test_decide_shows_typed_below_after_a_pause(self):
        check = self.open()
        first = check.sample
        self.key(check)
        check.text.insert('end', 'きょうはあめがふっています')
        check.decide()
        self.assertEqual(check.model.get('1.0', 'end-1c'), '')                 # お手本を消す
        # タイマーは 11-29 03:19Z うにさんの指定で消さずに止めて黄色で残す（前は消した・tests_typing_check_score_20261129）
        self.assertRegex(check.timer_text, r'^\d+\.\d$')
        self.pump(0.45)
        self.assertEqual(check.model.get('1.0', 'end-1c'), chr(10) + 'きょうはあめがふっています')   # 1行下
        self.assertEqual(self.key(check, 'b', 66), 'break')                    # 止めの間は受け付けない
        self.pump(1.5)
        self.assertEqual(check.sample, first)                                  # まだ（2秒止める）
        self.pump(0.8)
        self.assertNotEqual(check.sample, first)
        self.assertEqual(check.text.get('1.0', 'end-1c'), '')

    def test_waiting_after_13_seconds(self):
        check = self.open()
        self.key(check)
        self.assertEqual(check.chara.state, 'normal')
        check.last_key_at = time.monotonic() - 19                              # 18秒キーが無い（11-29 03:39Z うにさんの指定で 13→18秒・tests_typing_check_icons_20261129）
        self.pump(0.7)
        self.assertEqual(check.chara.state, 'waiting')
        self.key(check, 'Kanji', 0x19)                                         # どのキーでも戻る
        self.assertEqual(check.chara.state, 'normal')

    def test_bind_after_three_short_decides(self):
        check = self.open()
        for i in range(3):
            check.holding = False
            check.text.delete('1.0', 'end')
            check.text.insert('end', 'あ')                                     # 5字以上少ない
            check.decide()
            check._end_hold() if check.hold_job is None else None
        self.assertTrue(check.bound)
        self.assertEqual(check.chara.state, 'bind')
        check.holding = False
        check.text.delete('1.0', 'end')
        check.text.insert('end', check.sample[:-4])                            # 3〜4字少ない: そのまま
        check.decide()
        self.assertTrue(check.bound)
        self.assertEqual(check.chara.state, 'bind')                           # ええっにも替えない
        check.holding = False
        check.text.delete('1.0', 'end')
        check.text.insert('end', check.sample[:-1])                           # 2字以内: 解ける
        check.decide()
        self.assertFalse(check.bound)
        self.assertEqual(check.chara.state, 'surprised')                      # いつもの流れ
        rec = [r for r in check.session_records if r['kind'] == 'decide'][-1]
        self.assertIn('chara', rec)
        self.assertIn('bind_count', rec)

    def test_missing_pictures_use_normal(self):
        check = self.open(names=('normal',))
        self.assertEqual(check.chara.state, 'start')
        self.assertEqual(self.shown(check), str(check.chara.images['normal']))  # 代わりに標準・吹き出し無し
        self.assertEqual(check.chara.bubble, [])

    def test_switch_back(self):
        with mock.patch.dict(os.environ, {'CN_TYPING_CHECK_CHARA2': '0'}):
            check = self.open()
            self.assertEqual(check.chara.state, 'normal')                      # 前の形: 開いた時は標準
            self.assertFalse(TC.chara2_on())


if __name__ == '__main__':
    unittest.main()
