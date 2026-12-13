# -*- coding: utf-8 -*-
"""かな入力の誤字(2)（2026-12-10）: 入れ替わり・同じキーの Shift の打ち違いの直しを止めていた守りの手直し。
どれも雲でも回る（IME を使わない）。"""
import os
import unittest
from unittest import mock


class SwapTouch1210(unittest.TestCase):
    def test_off_mark_swap(self):
        import odd_respell as O
        # 紫 なっ [2,4) の端に接する のた → たの の入れ替わりは、紫に答えている
        self.assertFalse(O._off_mark('寒くなっのたで', '寒くなったので', 2, 4))
        with mock.patch.dict(os.environ, {'CN_RESPELL_OFF_MARK_SWAP': '0'}):
            self.assertTrue(O._off_mark('寒くなっのたで', '寒くなったので', 2, 4))
        # 入れ替わりでない紫の外の書き換えは今までどおり
        self.assertTrue(O._off_mark('察して返事', 'そっと返事', 3, 5))

    def test_swap_touch_and_inside_odd(self):
        import odd_respell as O
        self.assertEqual(O._swap_touch('寒くなっのたで', '寒くなったので', [(2, 4)]), [(4, 6)])
        self.assertEqual(O._swap_touch('寒くなっのたで', '寒くなったので', [(0, 1)]), [])
        self.assertTrue(O._inside_odd(4, 4, [(2, 4)]))
        self.assertTrue(O._inside_odd(7, 9, [(6, 8), (8, 14)]))
        self.assertFalse(O._inside_odd(5, 6, [(2, 4)]))

    def test_two_char_swap(self):
        import correction_entry as ce
        import dict_word_keep as d
        for f in (ce._two_char_swap, d._two_char_swap):
            self.assertTrue(f('なっのたで', 'なったので'))
            self.assertFalse(f('なっのたで', 'なっのたで'))
            self.assertFalse(f('もらつた', 'もらった'))


class ShiftFace1210(unittest.TestCase):
    def test_shift_face_only(self):
        import dict_word_keep as d
        self.assertTrue(d._shift_face_only('もらつた', 'もらった'))
        self.assertTrue(d._shift_face_only('きよう', 'きょう'))
        self.assertFalse(d._shift_face_only('もらつた', 'もらさた'))

    def test_shift_same_key(self):
        import odd_respell as O
        pre = [(1, '花束をもらった', 'をもらった'), (2, '花束を漏らさた', 'をもらさた')]
        src = {'をもらった': 'をもらつた', 'をもらさた': 'をもらつた'}
        self.assertTrue(O._shift_same_key(src, pre, '花束をもらった'))
        self.assertFalse(O._shift_same_key(src, pre, '花束を漏らさた'))

    def test_dangling_onbin_swap(self):
        import dict_word_keep as d
        self.assertTrue(d._dangling_onbin_near('寒くなっのたで', '寒くなったので'))
        self.assertFalse(d._dangling_onbin_near('いつボストンにおたちですか。', 'いつボストンにおちたですか。'))

    def test_mizen_aux(self):
        import dict_word_keep as d
        from morphology import tokenize
        self.assertTrue(d._mizen_aux_mismatch(list(tokenize('花束を盛らつた'))))
        self.assertFalse(d._mizen_aux_mismatch(list(tokenize('花束をもらわない'))))


class SmallVowelAny1210(unittest.TestCase):
    def test_extra_small_vowel_kept_purple(self):
        import odd_respell as O
        line = 'かぇりに牛肉を買った'
        result = {'corrected': line, 'odd_spans': [[1, 4]]}
        out = {'corrected': 'かりに牛肉を買った', 'odd_spans': []}
        self.assertIs(O._small_vowel_extra_guard(result, out, line), result)
        with mock.patch.dict(os.environ, {'CN_RESPELL_SMALL_VOWEL_ANY': '0'}):
            self.assertIs(O._small_vowel_extra_guard(result, out, line), out)
        # 音になる並び（ふぇ）は見ない
        self.assertNotIn('かぇ', O._SMALL_VOWEL_SOUNDS)
        self.assertIn('ふぇ', O._SMALL_VOWEL_SOUNDS)


if __name__ == '__main__':
    unittest.main()


class SwapRivalTie1210(unittest.TestCase):
    def test_non_swap_fix_with_swap_rival_is_doubtful(self):
        import swap_rival_tie as S
        # っ → つ（Shift）の直しより、っと → とっ の入れ替わりの方が軽く読める
        self.assertTrue(S.doubtful('姉の結婚式で写真をっとた', '姉の結婚式で写真をつとた'))
        self.assertTrue(S.doubtful('メールの返信が遅くなってみすません', 'メールの返信が遅くなって見えません'))

    def test_swap_fix_and_kanji_only_not_doubtful(self):
        import swap_rival_tie as S
        # 採った直しが入れ替わりそのもの・かなを漢字にしただけの所は見ない
        self.assertEqual(S.doubtful('寒くなっのたで冬服を出した', '寒くなったので冬服を出した'), [])
        self.assertEqual(S.doubtful('保持される空いろ・学習', '保持される空色・学習'), [])

    def test_guard_and_switch(self):
        import swap_rival_tie as S
        r = {'corrected': '姉の結婚式で写真をつとた', 'odd_spans': [], 'odd_reasons': [], 'spans': [(9, 10)]}
        got = S.guard('姉の結婚式で写真をっとた', r)
        self.assertEqual(got['corrected'], '姉の結婚式で写真をっとた')
        self.assertEqual(got['odd_spans'], [(9, 11)])
        with mock.patch.dict(os.environ, {'CN_SWAP_RIVAL_TIE': '0'}):
            self.assertIs(S.guard('姉の結婚式で写真をっとた', r), r)


class ShiftNamePurple1210(unittest.TestCase):
    def test_unknown_katakana(self):
        import shift_name_purple as S
        self.assertEqual(S.spots('来月の旅行のキツプを予約した'), [(6, 9)])
        self.assertEqual(S.spots('来月の旅行の切符を予約した'), [])

    def test_proper_noun_with_ime_reading(self):
        import shift_name_purple as S
        import kanji_guess
        rd = {'松田': ['まつた']}
        with mock.patch.object(kanji_guess, '_IME_READINGS_PROVIDER', lambda s: rd.get(s, [])):
            self.assertEqual(S.spots('信号が青に変わるのを松田'), [(10, 12)])
            # 敬称の前の名前は見ない
            self.assertEqual(S.spots('信号が青に変わるのを松田さんと待った'), [])

    def test_skip_and_switch(self):
        import shift_name_purple as S
        self.assertEqual(S.spots('来月の旅行のキツプを予約した', [(7, 8)]), [])
        r = {'corrected': '来月の旅行のキツプを予約した', 'odd_spans': [], 'odd_reasons': []}
        self.assertEqual(S.guard('来月の旅行のキツプを予約した', r)['odd_spans'], [(6, 9)])
        with mock.patch.dict(os.environ, {'CN_SHIFT_NAME_PURPLE': '0'}):
            self.assertIs(S.guard('来月の旅行のキツプを予約した', r), r)


class SwapRivalTyped1210(unittest.TestCase):
    def test_typed_reading_rival(self):
        import swap_rival_tie as S
        # 打った読み かえりにぎゅうにくとたまねぎをっかた を IME が っ型 にした行を 塚田 に書き換えた: っか → かっ の方が軽い
        self.assertTrue(S.doubtful_typed('帰りに牛肉と玉ねぎをっ型', '帰りに牛肉と玉ねぎを塚田', 'かえりにぎゅうにくとたまねぎをっかた'))
        # 読ん手柄 → 読んでから は正しい直しのまま
        self.assertFalse(S.doubtful_typed('説明書を読ん手柄組み立てる', '説明書を読んでから組み立てる', 'せつめいしょをよんてがらくみたてる'))

    def test_kind(self):
        import swap_rival_tie as S
        self.assertEqual(S._kind('もらつた', 'もらった'), 'shift')
        self.assertEqual(S._kind('のきう', 'きのう'), 'swap')
        self.assertEqual(S._kind('てが', 'でか'), 'other')


class SwapRivalOneSwap1210(unittest.TestCase):
    def test_two_one_swap_fixes(self):
        import swap_rival_tie as S
        # もっらた: もったら（ら↔た）と もらった（っ↔ら）のどちらも入れ替え1つで語になる
        r = S.one_swap_rivals('誕生日に花束をもっらた', '誕生日に花束をもったら')
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0][1], '誕生日に花束をもらった')
        # 漢字にした直しは見ない
        self.assertEqual(S.one_swap_rivals('歯医者の予約をらいしうゅに変えた', '歯医者の予約を来週に変えた'), [])

    def test_guard_reruns_rival(self):
        import swap_rival_tie as S
        line, out = '誕生日に花束をもっらた', '誕生日に花束をもったら'
        res = {'corrected': out, 'changed': True, 'spans': [(7, 11)], 'odd_spans': [], 'odd_reasons': []}
        # 別の形の行も書き換え・紫が無い → 決められないので紫
        b = S.guard_one_swap(line, res, lambda s: {'corrected': s, 'odd_spans': []})
        self.assertEqual(b['corrected'], line)
        self.assertTrue(b['odd_spans'])
        # 別の形の行に紫が付く（語にならない形）→ 直しのまま
        b = S.guard_one_swap(line, res, lambda s: {'corrected': s, 'odd_spans': [(7, 9)]})
        self.assertEqual(b['corrected'], out)
