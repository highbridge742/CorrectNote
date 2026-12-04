# -*- coding: utf-8 -*-
"""ローマ字の読み方（nn など）を IME に合わせる設定（2026-11-27 うにさん・romaji_ime・CN_ROMAJI_IME_SETTING）。
作り物の IME 情報と作り物の設定だけ。窓は作らない（メニューの1件だけ自分の窓）。"""
import json
import os
import tempfile
import tkinter as tk
import unittest
from unittest import mock

import romaji_ime as RI
import romaji_table as R


def read(word, profile, environ=None):
    with mock.patch.dict(os.environ, environ or {}, clear=False):
        table = R.profile_table(profile)
        return R.romaji_to_kana(word, table)[0], R.read_letters(word, table)


class Readings(unittest.TestCase):
    def tearDown(self):
        RI.set_setting('auto')
        RI._detected = None

    def test_nn_and_apostrophe_per_profile(self):
        # Microsoft IME・Google 日本語入力（確かめた表）・ATOK（今は Microsoft IME と同じ）: nn はいつも ん
        for profile in ('ms_ime', 'google', 'atok'):
            with self.subTest(profile=profile):
                self.assertEqual(read('nn', profile), ('ん', 'ん'))
                self.assertEqual(read("n'", profile), ('ん', 'ん'))
                self.assertEqual(read("nn'", profile), ("ん'", "ん'"))
                self.assertEqual(read("kan'i", profile), ('かんい', 'かんい'))
                self.assertEqual(read('konnnichiha', profile), ('こんにちは', 'こんにちは'))
                self.assertEqual(read('konnichiha', profile)[0], 'こんいちは')

    def test_carry_mode_reads_like_such_imes(self):
        table = R.ProfileTable(R.ms_table())
        table.nn = 'carry'
        for word, want in (('konnichiha', 'こんにちは'), ('onna', 'おんな'), ('nn', 'ん'), ("n'", 'ん'), ("nn'", "ん'"),
                           ('konnnichiha', 'こんにちは'), ('kinnyou', 'きんにょう'), ("kan'i", 'かんい')):
            with self.subTest(word=word):
                self.assertEqual(R.romaji_to_kana(word, table)[0], want)
                self.assertEqual(R.read_letters(word, table), want)        # 打鍵を1つずつ読んでも同じ

    def test_auto_uses_the_detected_ime(self):
        for name, want in (('Microsoft IME', 'ms_ime'), ('Google 日本語入力', 'google'), ('ATOK', 'atok'),
                           ('Mozc', 'google'), ('Some other', 'ms_ime'), (None, 'ms_ime')):
            with self.subTest(name=name):
                RI.set_setting('auto')
                RI.tick(lambda: name)
                with mock.patch.dict(os.environ, {'CN_ROMAJI_PROFILE': '', 'CN_ROMAJI_IME_SETTING': ''}):
                    self.assertEqual(R.profile_name(), want)
                    self.assertEqual(R.profile_table().nn, R.NN_MODE[want])

    def test_setting_wins_over_detection_and_env_wins_over_setting(self):
        RI.tick(lambda: 'Google 日本語入力')
        RI.set_setting('atok')
        with mock.patch.dict(os.environ, {'CN_ROMAJI_PROFILE': '', 'CN_ROMAJI_IME_SETTING': ''}):
            self.assertEqual(R.profile_name(), 'atok')
        with mock.patch.dict(os.environ, {'CN_ROMAJI_PROFILE': 'google', 'CN_ROMAJI_IME_SETTING': ''}):
            self.assertEqual(R.profile_name(), 'google')

    def test_switch_off_is_the_old_form(self):
        RI.tick(lambda: 'Google 日本語入力')
        RI.set_setting('google')
        with mock.patch.dict(os.environ, {'CN_ROMAJI_PROFILE': '', 'CN_ROMAJI_IME_SETTING': '0'}):
            self.assertEqual(R.profile_name(), 'ms_ime')
            self.assertEqual(R.romaji_to_kana("nn'")[0], "ん'")
            self.assertFalse(RI.start(object()))                 # IME を見に行かない

    def test_switch_follows_the_ime(self):
        # IME を切り替えたら、次の見直しで型が替わる
        names = iter(['Microsoft IME', 'Google 日本語入力'])
        RI.set_setting('auto')
        with mock.patch.dict(os.environ, {'CN_ROMAJI_PROFILE': '', 'CN_ROMAJI_IME_SETTING': ''}):
            RI.tick(lambda: next(names))
            self.assertEqual(R.profile_name(), 'ms_ime')
            RI.tick(lambda: next(names))
            self.assertEqual(R.profile_name(), 'google')

    def test_live_ask_is_quick_and_safe(self):
        import time
        t = time.perf_counter()
        name = RI.active_ime_name()
        self.assertLess(time.perf_counter() - t, 0.2)
        self.assertTrue(name is None or isinstance(name, str))


class Saved(unittest.TestCase):
    def test_saved_and_read_back(self):
        from settings import Settings
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, 'settings.json')
            s = Settings(path)
            self.assertEqual(s.get('romaji_ime'), 'auto')
            s.set('romaji_ime', 'google')
            s.save()
            self.assertEqual(Settings(path).get('romaji_ime'), 'google')
            with open(path, 'w', encoding='utf-8') as f:
                json.dump({'romaji_ime': 'nonsense'}, f)
            self.assertEqual(Settings(path).get('romaji_ime'), 'auto')    # 読めない値は既定


class Menu(unittest.TestCase):
    def test_app_has_the_menu_and_applies_the_choice(self):
        import inspect
        import app
        src = inspect.getsource(app.CorrectNoteApp._build_menubar)
        self.assertIn('romaji_ime.MENU_LABEL', src)
        a = app.CorrectNoteApp.__new__(app.CorrectNoteApp)
        saved = []

        class S(dict):
            def get(self, k, d=None):
                return dict.get(self, k, d)

            def set(self, k, v):
                self[k] = v

            def save(self):
                saved.append(dict(self))
        a.settings = S(romaji_ime='auto')
        root = tk.Tk()
        root.withdraw()
        try:
            a.romaji_ime_var = tk.StringVar(master=root, value='atok')
            a._on_choose_romaji_ime()
        finally:
            root.destroy()
        self.assertEqual(a.settings['romaji_ime'], 'atok')
        self.assertEqual(saved[-1]['romaji_ime'], 'atok')
        self.assertEqual(RI.setting(), 'atok')
        RI.set_setting('auto')


if __name__ == '__main__':
    unittest.main()
