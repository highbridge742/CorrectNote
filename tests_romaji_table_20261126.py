# -*- coding: utf-8 -*-
"""ローマ字⇄かなの表を1か所に（romaji_table・2026-11-26 うにさん「入れてみてください」・AI分析 11-25 版 第3章の1）。
公開前の検査（tools_local\\bench_20261110\\release_check.py）に入れる: xtu・ltsu・n'・vu・BackSpace と、IME と同じ決まり
（ye・wi・we・nn・n の後の字・子音の重なり）。再入力変換の打鍵の読み（input_record）がこの表を使うことも見る。"""
import unittest

import romaji_table as R


class Table(unittest.TestCase):
    def test_small_and_special_spellings(self):
        for letters, want in (('xtu', 'っ'), ('ltu', 'っ'), ('xtsu', 'っ'), ('ltsu', 'っ'), ("kan'i", 'かんい'),
                              ('xn', 'ん'), ('vu', 'ゔ'), ('va', 'ゔぁ'), ('xya', 'ゃ'), ('lyo', 'ょ'), ('xwa', 'ゎ'),
                              ('xka', 'ゕ'), ('lke', 'ゖ')):
            self.assertEqual(R.read_letters(letters), want, letters)

    def test_ime_rules(self):
        for letters, want in (('ye', 'いぇ'), ('wi', 'うぃ'), ('we', 'うぇ'), ('wu', 'う'), ('yi', 'い'),
                              ('konnnichiha', 'こんにちは'), ('onna', 'おんあ'), ('onnna', 'おんな'), ('kanji', 'かんじ'),
                              ('gakkou', 'がっこう'), ('nyuuryoku', 'にゅうりょく'), ('shinbun', 'しんぶん'),
                              ('tenn', 'てん'), ('ten', 'てん'), ('kya', 'きゃ'), ('tsu', 'つ'), ('chi', 'ち')):
            self.assertEqual(R.read_letters(letters), want, letters)

    def test_spellings(self):
        self.assertEqual(R.spellings('っ'), ['ltu', 'xtu', 'ltsu', 'xtsu'])
        self.assertIn("n'", R.spellings('ん'))
        self.assertEqual(R.spellings('ゔ'), ['vu'])

    def test_profiles(self):
        # IME ごとの読み方の型（2026-11-25 23:49Z うにさん「ほかのIMEも視野に」）。既定は Microsoft IME（答えは変わらない）
        import os
        from unittest import mock
        self.assertEqual(R.profile_name({}), 'ms_ime')
        self.assertEqual(R.profile_table(), R.ms_table())
        g = R.profile_table('google')
        self.assertEqual(R.read_letters('xka', g), 'ヵ')                        # Mozc の表: 片仮名の小書き
        self.assertEqual(R.read_letters('xka'), 'ゕ')
        self.assertNotIn('yi', g)
        for letters in ('konnnichiha', 'xtu', "kan'i", 'vu', 'ye', 'wi'):
            self.assertEqual(R.read_letters(letters, g), R.read_letters(letters), letters)   # 同じ所は同じ
        self.assertEqual(R.profile_table('atok'), R.ms_table())                # 確かめられないので MS と同じ
        self.assertEqual(R.profile_name({'CN_ROMAJI_PROFILE': 'nothing'}), 'ms_ime')

    def test_backspace_on_keys(self):
        import typed_kana
        import input_record
        from stroke_keys import NonChar
        from types import SimpleNamespace as NS

        class Settings(dict):
            def get(self, key, default=None):
                return dict.get(self, key, default)
        input_record.install(NS(settings=Settings(input_method='romaji', keyboard_layout='qwerty_jis')))
        self.addCleanup(input_record.uninstall)
        keys = lambda s, at=0: [(c, 10.0 * (i + at)) for i, c in enumerate(s)]
        bs = lambda t: (NonChar('BackSpace'), t)
        self.assertEqual(typed_kana.from_keys(keys('kya') + [bs(30.0)], (), 'romaji'), 'き')     # ゃ だけ消える
        self.assertEqual(typed_kana.from_keys(keys('ky') + [bs(20.0)] + keys('o', 3), (), 'romaji'), 'こ')
        self.assertEqual(typed_kana.from_keys(keys('xtu') + [bs(30.0)] + keys('a', 4), (), 'romaji'), 'あ')
        self.assertEqual(typed_kana.from_keys(keys('vu'), (), 'romaji'), 'ゔ')
        self.assertIs(input_record.ms_table, R.ms_table)                                       # 表は1か所


if __name__ == '__main__':
    unittest.main()
