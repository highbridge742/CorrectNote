# -*- coding: utf-8 -*-
"""タイピング検査の 23:33Z の直し（2026-11-24 うにさん「半角/全角でタイマーが動きはじめました。以下をパラメータに出して
・文字*0.6の制限時間・決定時の0.3秒・例題更新時のchara_pleaseを表示する長さ」）。
・半角／全角キーの押しは IME が受けて Tk には '??'・229 で届き、離しは 243/244 で届く（記録で確かめた）。229 の押しでは始めず、
  離しのキーで決める。0xF3・0xF4・243・244・Zenkaku_Hankaku・Kanji の押しと離し・IME の開閉ではタイマーが始まらない
  （CN_TYPING_CHECK_KEY_FIX）
・パラメータ（デバッグメニュー）: 制限時間 600ms／字・入力文を出すまでの待ち 300ms・「どうぞ」の長さ 1200ms。変えると次の文から効く
  （CN_TYPING_CHECK_PARAMS）
自分の窓だけ（アプリは作り物）。"""
import os
import shutil
import tempfile
import time
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import debug_menu
import typing_check as TC


class Keys(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.dir = tempfile.mkdtemp(prefix='cn-tckeys-')
        self.addCleanup(shutil.rmtree, self.dir, True)

    def open(self):
        app = NS(root=self.root, settings=NS(get=lambda k: None), _attested_surfaces={})
        log = TC.Log(os.path.join(self.dir, 'log.jsonl'))
        with mock.patch.object(TC, 'art_dir', lambda: os.path.join(self.dir, 'no-art')):
            check = TC.TypingCheck(app, log=log, samples=['今日は雨です。', '本を読む。'])
        check.win.geometry('+10000+100')
        check._composition = lambda: ''
        check._pump = lambda: None
        self.root.update()
        self.addCleanup(check.close)
        return check

    def down(self, check, sym, code):
        return check._key_down(NS(keysym=sym, keycode=code))

    def up(self, check, sym, code):
        return check._key_up(NS(keysym=sym, keycode=code))

    def test_switch_keys_do_not_start(self):
        check = self.open()
        for sym, code in (('??', 0xF3), ('??', 0xF4), ('??', 243), ('??', 244), ('Zenkaku_Hankaku', 0xF3),
                          ('Kanji', 0x19)):
            self.down(check, sym, code)
            self.up(check, sym, code)
        # 本物の半角／全角キー: 押しは IME が受けて 229、離しは 243／244
        self.down(check, '??', 229); self.up(check, '??', 243)
        self.down(check, '??', 229); self.up(check, '??', 244)
        check._tick()                                             # IME の開閉（変換中の字は空）
        self.assertIsNone(check.timer_start)
        # 字のキー: 押しは 229、離しは字のキー → 始まる
        self.down(check, '??', 229)
        self.assertIsNone(check.timer_start)                       # 押しだけでは決めない
        self.up(check, 'a', 65)
        self.assertIsNotNone(check.timer_start)

    def test_ime_off_letters_still_start(self):
        check = self.open()
        self.down(check, 'a', 65)                                  # IME が受けない押し（半角英数）
        self.assertIsNotNone(check.timer_start)

    def test_composition_starts(self):
        check = self.open()
        check._composition = lambda: 'か'
        check._tick()
        self.assertIsNotNone(check.timer_start)

    def test_old_form(self):
        with mock.patch.dict(os.environ, {'CN_TYPING_CHECK_KEY_FIX': '0'}):
            check = self.open()
            self.down(check, '??', 229)
            self.assertIsNotNone(check.timer_start)                # 前の形: 229 の押しで始まっていた


class Params(unittest.TestCase):
    def test_defaults(self):
        # 11-29 06:35Z うにさん「検査のデフォルトを画像のとおりにする」: 555・1200・2100（前は 600・300・1200）
        self.assertEqual(TC.TIMER_PER_KANA_MS, 555)
        self.assertEqual(TC.SHOW_TYPED_AFTER_MS, 1200)
        self.assertEqual(TC.PLEASE_MS, 2100)
        self.assertEqual(TC.time_limit('今日は雨です。'), round(8 * 0.555, 1))
        for key, low, high in (('typing_per_kana', 200, 2000), ('typing_show_after', 0, 2000), ('typing_please', 0, 5000)):
            self.assertIn(key, debug_menu.KEYS)
            self.assertEqual(debug_menu.minimum(key), low)
            self.assertEqual(debug_menu.maximum(key), high)
        self.assertEqual(debug_menu.default('typing_per_kana'), 555)

    def test_changes_take_effect(self):
        with mock.patch.object(TC, 'TIMER_PER_KANA_MS', 1000):
            self.assertEqual(TC.time_limit('今日は雨です。'), 8.0)
        with mock.patch.dict(os.environ, {'CN_TYPING_CHECK_PARAMS': '0'}):
            self.assertEqual(TC.time_limit('今日は雨です。'), 5.6)    # 前の形（0.7 秒）

    def test_debug_apply_sets_the_module(self):
        app = NS()
        try:
            debug_menu.apply(app, {'typing_per_kana': 900, 'typing_show_after': 500, 'typing_please': 2000})
            self.assertEqual((TC.TIMER_PER_KANA_MS, TC.SHOW_TYPED_AFTER_MS, TC.PLEASE_MS), (900, 500, 2000))
        finally:
            debug_menu.apply(app, {})
        self.assertEqual((TC.TIMER_PER_KANA_MS, TC.SHOW_TYPED_AFTER_MS, TC.PLEASE_MS), (555, 1200, 2100))   # 11-29 06:35Z の既定


if __name__ == '__main__':
    unittest.main()
