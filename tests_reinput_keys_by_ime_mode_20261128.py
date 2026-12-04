# -*- coding: utf-8 -*-
"""再入力変換: IME のかなのモードで打った確定は、英字の大文字・小文字を問わずローマ字として読む（2026-11-28・
CN_REINPUT_KEYS_BY_IME_MODE）。

うにさん 11-28 01:48 JST「kakuninshimasuと打って、かくにんしますのひらがなに置き換わり、確認しますと変換しているなら、
かくにんします、に再入力変換で平仮名にする。KAKUNINSHIMASUと打って、かくにんしますのひらがなに置き換わり、確認しますと
漢字にしたなら、再入力変換で平仮名にする。半角モードで打った半角は、ひらがなにしない。」
・確定の記録の打鍵は、IME の変換（かなのモード）で確定した時にだけ付く。前の形は Shift を押していた英字のキーを読めない
  字として、打鍵からかなを作らなかった（IME の読みに戻るだけ）。かなのモードの確定では Shift の英字もローマ字として読む
・半角のモード（IME オフ）で打った字には確定の記録が無いので、再入力変換は英字をそのまま残す（今まで通り）
作り物の打鍵だけ。窓は作らない。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import input_record as IR
import reinput


def keys(letters, shifted=False, at=0):
    out, shifts = [], []
    for i, c in enumerate(letters):
        t = at + 10 * i
        out.append((c.lower(), t))
        if shifted or c.isupper():
            shifts.append((t - 1, t + 1))
    return tuple(out), tuple(shifts)


class ByMode(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_REINPUT_KEYS_BY_IME_MODE': '', 'CN_ROMAJI_KEYS': '', 'CN_ROMAJI_MS_TABLE': ''})
        p.start()
        self.addCleanup(p.stop)

    def test_lower_case(self):
        self.assertEqual(IR.romaji_from_keys(*keys('kakuninshimasu')), 'かくにんします')

    def test_upper_case(self):
        self.assertEqual(IR.romaji_from_keys(*keys('KAKUNINSHIMASU')), 'かくにんします')

    def test_mixed_shift(self):
        self.assertEqual(IR.romaji_from_keys(*keys('KakuninShimasu')), 'かくにんします')

    def test_halfwidth_mode_text_stays(self):
        # 半角のモードの字には確定の記録が無い: 行の字の英字はそのまま残る
        got = reinput.ReInput._read_gap(NS(_read_run=lambda t: 'よみ'), 'kakunin')
        self.assertEqual(got, 'kakunin')

    def test_switch_off_is_the_old_form(self):
        with mock.patch.dict(os.environ, {'CN_REINPUT_KEYS_BY_IME_MODE': '0'}):
            self.assertIsNone(IR.romaji_from_keys(*keys('KAKUNINSHIMASU')))
            self.assertEqual(IR.romaji_from_keys(*keys('kakuninshimasu')), 'かくにんします')


if __name__ == '__main__':
    unittest.main()
