# -*- coding: utf-8 -*-
"""再変換の右の欄のキーは、語に当たる字の分だけを出す（2026-11-28・CN_REINPUT_KEYS_SLICE / CN_STROKE_SPLIT_MIDDLE）。

うにさん 11-28 01:22 JST「出ることは確認した。見出しに「押したキー」と書く。出るものと出ないものと、別のものが出るものが
ある。確認していると書き、しているをクリックすると「かくにんして」と出る」。
・別のものが出る: 語の範囲に掛かる確定（確認して）の打鍵を丸ごと出していた。確定の読みと表記を字ごとに対応させ、
  語に当たる読みの分の打鍵だけを出す。対応が取れない（語の切れ目が漢字の途中・打鍵を読みで切れない）時は、ずれた
  キーを出さず、キーの段を出さない（符号 keys_misaligned）
・見出し: キーの段の上に「－ 押したキー －」（品詞判定・補正根拠の見出しと同じ形）
・出ないもの（log: 文節が4つの確定で keys_split_failed）: 続けて打つ変換（かくにん→変換→して→確定）では、打鍵の途中に
  変換のキーが入るので、文節に分けられず全部の文節が打鍵なしになっていた。並びを変えない変換のキーは途中にあっても
  前の字に付け、かな入力で変換の前の BackSpace は打った字を1つ消してから合わせる。分けられない理由も符号で数える
作り物の記録だけ（打鍵は JIS かな配列・QWERTY の作り物）。窓は作らない。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import reinput_keys as R
import stroke_split as S
from stroke_keys import NonChar

KANA = {'か': 't', 'く': 'h', 'に': 'i', 'ん': 'y', 'し': 'd', 'て': 'w', 'い': 'e', 'る': '.', 'き': 'g'}


def kana_strokes(text, at=0):
    out = []
    for ch in text:
        if ch == '⌫':
            out.append((NonChar('BackSpace'), at))
        elif ch == '␣':
            out.append((NonChar('space'), at))
        elif ch == '⏎':
            out.append((NonChar('Return'), at))
        else:
            out.append((KANA[ch], at))
        at += 10
    return tuple(out)


def romaji_strokes(letters, at=0):
    return tuple((c, at + 10 * i) for i, c in enumerate(letters))


def occ(start, surface, reading, strokes):
    return NS(start=start, end=start + len(surface), surface=surface, reading=reading, strokes=strokes, shifts=())


class Inst:
    def __init__(self, found):
        self.found = found

    def _line_readings(self, row):
        return self.found


def app_with(found, method='kana'):
    return NS(_reinput=Inst(found), settings={'input_method': method})


class Base(unittest.TestCase):
    def setUp(self):
        R._reasons.clear()
        for name in ('CN_REINPUT_KEYS_SLICE', 'CN_STROKE_SPLIT_MIDDLE', 'CN_REINPUT_KEYS_TRACE'):
            p = mock.patch.dict(os.environ, {name: ''})
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(R, '_log_on', lambda: False)
        p.start()
        self.addCleanup(p.stop)


class Slice(Base):
    def test_back_part_of_one_commit(self):
        app = app_with([occ(0, '確認して', 'かくにんして', kana_strokes('かくにんして␣⏎'))])
        self.assertEqual(R.keys_lines(app, 'editor', 1, 2, 4), ['して'])

    def test_word_over_two_commits(self):
        app = app_with([occ(0, '確認して', 'かくにんして', kana_strokes('かくにんして␣⏎')),
                        occ(4, 'いる', 'いる', kana_strokes('いる⏎', 1000))])
        self.assertEqual(R.keys_lines(app, 'editor', 1, 2, 6), ['して', 'いる'])

    def test_clauses_of_one_commit(self):
        keys = kana_strokes('かくにん␣してい␣⏎')
        got = S.split(keys, (), ['かくにん', 'してい'], 'kana')     # 続けて打つ変換（途中に変換のキー）
        self.assertIsNotNone(got)
        app = app_with([occ(0, '確認', 'かくにん', got[0][0]), occ(2, 'してい', 'してい', got[1][0])])
        self.assertEqual(R.keys_lines(app, 'editor', 1, 0, 2), ['かくにん'])
        self.assertEqual(R.keys_lines(app, 'editor', 1, 2, 4), ['して'])

    def test_whole_commit_inside_the_word_is_as_before(self):
        app = app_with([occ(0, '確認して', 'かくにんして', kana_strokes('かくにんして⏎'))])
        self.assertEqual(R.keys_lines(app, 'editor', 1, 0, 4), ['かくにんして'])

    def test_cut_inside_kanji_shows_no_keys(self):
        app = app_with([occ(0, '確認して', 'かくにんして', kana_strokes('かくにんして⏎'))])
        self.assertEqual(R.keys_lines(app, 'editor', 1, 1, 4), [])
        self.assertEqual(R.reasons().get('keys_misaligned'), 1)

    def test_one_misaligned_commit_drops_the_whole_row(self):
        app = app_with([occ(0, '確認', 'かくにん', kana_strokes('かくにん⏎')),
                        occ(2, '支手', 'して', kana_strokes('して⏎', 1000))])
        self.assertEqual(R.keys_lines(app, 'editor', 1, 1, 3), [])

    def test_romaji(self):
        app = app_with([occ(0, '確認して', 'かくにんして', romaji_strokes('kakuninnsite'))], method='romaji')
        with mock.patch('input_record.recorded_method', lambda s: 'romaji'):
            self.assertEqual(R.keys_lines(app, 'editor', 1, 2, 4), ['si te'])

    def test_switch_off_is_the_whole_commit(self):
        app = app_with([occ(0, '確認して', 'かくにんして', kana_strokes('かくにんして⏎'))])
        with mock.patch.dict(os.environ, {'CN_REINPUT_KEYS_SLICE': '0'}):
            self.assertEqual(R.keys_lines(app, 'editor', 1, 2, 4), ['かくにんして'])


class Heading(Base):
    def test_keys_get_a_heading(self):
        self.assertEqual(R.panel_lines(['して'], ['－ 品詞判定 －', '動詞']),
                         ['－ 押したキー －', 'して', '', '－ 品詞判定 －', '動詞'])

    def test_no_keys_no_heading(self):
        self.assertEqual(R.panel_lines([], ['－ 品詞判定 －']), ['－ 品詞判定 －'])


class SplitMiddle(Base):
    def test_convert_key_in_the_middle(self):
        got = S.split(kana_strokes('かくにん␣して␣⏎'), (), ['かくにん', 'して'], 'kana')
        self.assertIsNotNone(got)
        self.assertEqual(''.join(k for k, _t in got[0][0] if k), 'thiy')
        self.assertEqual(''.join(k for k, _t in got[1][0] if k), 'dw')

    def test_backspace_before_converting(self):
        got = S.split(kana_strokes('かき⌫くにんして␣⏎'), (), ['かくにん', 'して'], 'kana')
        self.assertIsNotNone(got)
        self.assertEqual(''.join(k for k, _t in got[1][0] if k), 'dw')

    def test_romaji_convert_key_in_the_middle(self):
        keys = romaji_strokes('kakuninn') + ((NonChar('space'), 200),) + romaji_strokes('site', 300)
        got = S.split(keys, (), ['かくにん', 'して'], 'romaji')
        self.assertIsNotNone(got)
        self.assertEqual(''.join(k for k, _t in got[1][0] if k), 'site')

    def test_why_codes(self):
        self.assertEqual(S.why(kana_strokes('かくにん␣して'), (), ['かくにん', 'してい'], 'kana'), 'reading_differs')
        arrow = kana_strokes('かく') + ((NonChar('Left'), 99),) + kana_strokes('にん', 200)
        self.assertEqual(S.why(arrow, (), ['かく', 'にん'], 'kana'), 'edit_keys')

    def test_switch_off_is_the_old_split(self):
        with mock.patch.dict(os.environ, {'CN_STROKE_SPLIT_MIDDLE': '0'}):
            self.assertIsNone(S.split(kana_strokes('かくにん␣して␣⏎'), (), ['かくにん', 'して'], 'kana'))


if __name__ == '__main__':
    unittest.main()
