# -*- coding: utf-8 -*-
"""文字入力の型を尋ねる ctypes の型（PROFILE・そのポインタ・関数の型）を1回だけ作る（2026-12-01 取りまとめ「本体の私用メモリの増えの
原因を探して直す」・romaji_ime._tsf_parts・CN_TSF_PARTS_ONCE）。
写し（20秒ごとに打って25分）: 本体の Python の物の中で、ctypes の型が打つたびに約8個ずつ増えて残っていた。名前を数えると
romaji_ime._tsf_parts の PROFILE（構造体の型）・LP_PROFILE（ポインタの型）・WINFUNCTYPE の関数の型が、7分で173組（_tsf_parts が呼ばれる
たびに型を新しく作り、ctypes の内の控えに残る）。
・PROFILE の型は1回だけ作り、2回目からは同じ型を返す（関数の型も同じ並びなら ctypes の控えから同じ物になる）
・尋ねる中身・答えは同じ
CN_TSF_PARTS_ONCE=0 で前の形（呼ぶたびに作る）。"""
import os
import unittest
from unittest import mock

import romaji_ime as R


class Once(unittest.TestCase):
    def test_same_types_on_each_call(self):
        with mock.patch.dict(os.environ, {'CN_TSF_PARTS_ONCE': ''}):
            a = R._tsf_parts()
            b = R._tsf_parts()
        self.assertIs(a[4], b[4])                         # PROFILE
        import ctypes
        self.assertIs(ctypes.POINTER(a[4]), ctypes.POINTER(b[4]))

    def test_profile_layout_is_unchanged(self):
        with mock.patch.dict(os.environ, {'CN_TSF_PARTS_ONCE': ''}):
            profile = R._tsf_parts()[4]
        names = [f[0] for f in profile._fields_]
        self.assertEqual(names, ['dwProfileType', 'langid', 'clsid', 'guidProfile', 'catid', 'hklSubstitute', 'dwCaps',
                                 'hkl', 'dwFlags'])

    def test_switch_off_makes_new_types(self):
        with mock.patch.dict(os.environ, {'CN_TSF_PARTS_ONCE': '0'}):
            a = R._tsf_parts()
            b = R._tsf_parts()
        self.assertIsNot(a[4], b[4])


if __name__ == '__main__':
    unittest.main()
