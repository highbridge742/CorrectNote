# -*- coding: utf-8 -*-
"""AI分析の4件の直し（2026-11-25 07:21Z うにさん「まずそれを対応してください」）。
1. 確定した時の入力方式を確定の打鍵の記録に残し、再入力変換はその方式で読み直す（input_record・CN_COMMIT_INPUT_METHOD）
2. Ctrl・Alt・Win と一緒に押したキーを打鍵の記録に入れない（stroke_keys・CN_STROKE_SKIP_MODIFIED）
3. 読みに ゔ・ゕ・ゖ を含む確定も記録する（input_record・CN_KANA_READING_VU）
4. 再入力変換のローマ字の読み直しを標準の MS-IME の表に（input_record・CN_ROMAJI_MS_TABLE）
作り物のキーの知らせだけ（窓もキーも本物は使わない）。"""
import os
import pickle
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import analysis_work
import input_record as IR
import reinput
import stroke_keys
import typed_kana


class Settings(dict):
    def get(self, key, default=None):
        return dict.get(self, key, default)


class Installed(unittest.TestCase):
    def setUp(self):
        self.app = NS(settings=Settings(input_method='romaji'))
        IR.install(self.app)
        self.addCleanup(IR.uninstall)

    def keys(self, letters):
        return [(c, 10.0 * i) for i, c in enumerate(letters)]


class InputMethod(Installed):
    def commit(self, method):
        self.app.settings['input_method'] = method
        doc = analysis_work.Document(None, '愛')
        self.assertTrue(doc.remember(0, 1, '愛', 'あい', self.keys('ai'), ()))
        return doc.occurrences[0]

    def test_commit_keeps_the_method(self):
        x = self.commit('romaji')
        self.assertEqual(IR.recorded_method(x.strokes), 'romaji')
        self.assertEqual(x.strokes, (('a', 0.0), ('i', 10.0)))                           # 値は前と同じ
        self.assertEqual(type(pickle.loads(pickle.dumps(x.strokes[0]))), tuple)           # 子のプロセスへはただの組

    def test_reinput_reads_with_the_recorded_method(self):
        x = self.commit('romaji')
        self.app.settings['input_method'] = 'kana'                                        # 後でかな入力に変えた
        me = NS(app=self.app)
        self.assertEqual(reinput.ReInput._typed_reading(me, x), 'あい')                   # 「ちに」で始まらない
        with mock.patch.dict(os.environ, {'CN_COMMIT_INPUT_METHOD': '0'}):
            # 今の設定（かな）で読むと「ちに」。2026-11-25 21:37Z うにさんの指定で、IME の読み（あい）と食い違う時は IME の読み
            self.assertEqual(reinput.ReInput._typed_reading(me, x), 'あい')
            with mock.patch.dict(os.environ, {'CN_REINPUT_PREFER_IME': '0'}):
                self.assertEqual(reinput.ReInput._typed_reading(me, x), 'ちに')           # 前の形: 今の設定で読む

    def test_old_record_uses_the_current_setting(self):
        x = analysis_work.Occurrence(0, 1, '愛', 'あい', (('a', 0.0), ('i', 10.0)), ())   # 方式の無い古い確定
        self.app.settings['input_method'] = 'kana'
        # 2026-11-25 21:37Z うにさんの指定: 打ったキーの読み（ちに）が IME の読み（あい）と食い違うので IME の読み
        self.assertEqual(reinput.ReInput._typed_reading(NS(app=self.app), x), 'あい')
        with mock.patch.dict(os.environ, {'CN_REINPUT_PREFER_IME': '0'}):
            self.assertEqual(reinput.ReInput._typed_reading(NS(app=self.app), x), 'ちに')     # 方式の無い古い確定は今の設定

    def test_kana_commit_after_switch_to_romaji(self):
        self.app.settings['input_method'] = 'kana'
        doc = analysis_work.Document(None, '地')
        doc.remember(0, 1, '地', 'ち', [('a', 0.0)], ())
        x = doc.occurrences[0]
        self.app.settings['input_method'] = 'romaji'
        self.assertEqual(reinput.ReInput._typed_reading(NS(app=self.app), x), 'ち')

    def test_moved_with_edits(self):
        doc = analysis_work.Document(None, '愛')
        doc.remember(0, 1, '愛', 'あい', self.keys('ai'), ())
        doc.update('あ愛')
        self.assertEqual(IR.recorded_method(doc.occurrences[0].strokes), 'romaji')


class Vu(Installed):
    def test_vu_and_small_ka_ke(self):
        for surface, reading in (('ヴァイオリン', 'ゔぁいおりん'), ('ヴァイオリン', 'ｳﾞｧｲｵﾘﾝ'), ('ヴ', 'ヴ'),
                                 ('ヵ', 'ゕ'), ('ヶ', 'ヶ')):
            doc = analysis_work.Document(None, surface)
            self.assertTrue(doc.remember(0, len(surface), surface, reading, self.keys('vu'), ()), surface)
            want = {'ヴァイオリン': 'ゔぁいおりん', 'ヴ': 'ゔ', 'ヵ': 'ゕ', 'ヶ': 'ゖ'}[surface]
            self.assertEqual(doc.occurrences[0].reading, want)
            self.assertTrue(doc.occurrences[0].strokes)

    def test_plain_kana_unchanged(self):
        doc = analysis_work.Document(None, '雨')
        self.assertTrue(doc.remember(0, 1, '雨', 'あめ', (), ()))
        self.assertEqual(doc.occurrences[0].reading, 'あめ')
        self.assertFalse(doc.remember(0, 1, '雨', 'ame', (), ()))                       # かなでない読みは今までどおり捨てる

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_KANA_READING_VU': '0'}):
            doc = analysis_work.Document(None, 'ヴ')
            self.assertFalse(doc.remember(0, 1, 'ヴ', 'ゔ', (), ()))                    # 前の形: 記録されない

    def test_kana_reading(self):
        self.assertTrue(IR.kana_reading('ゔぁゕゖ'))
        self.assertFalse(IR.kana_reading('ヴ'))


class Romaji(Installed):
    def kana(self, letters):
        return typed_kana.from_keys(self.keys(letters), (), 'romaji')

    def test_ms_ime_spellings(self):
        for letters, want in (('xtu', 'っ'), ('ltu', 'っ'), ('ltsu', 'っ'), ('xtsu', 'っ'), ('xya', 'ゃ'), ('lya', 'ゃ'),
                              ('xyu', 'ゅ'), ('lyo', 'ょ'), ('xwa', 'ゎ'), ('xka', 'ゕ'), ('lke', 'ゖ'),
                              ('va', 'ゔぁ'), ('vi', 'ゔぃ'), ('vu', 'ゔ'), ('ve', 'ゔぇ'), ('vo', 'ゔぉ'),
                              ('ye', 'いぇ'), ('wha', 'うぁ'), ('qa', 'くぁ'), ('tha', 'てゃ'), ('twu', 'とぅ'),
                              ('dwu', 'どぅ'), ('fyu', 'ふゅ'), ('kwa', 'くぁ'), ('xn', 'ん'),
                              ('vaiorinn', 'ゔぁいおりん'), ('kitte', 'きって'), ('ai', 'あい')):
            self.assertEqual(self.kana(letters), want, letters)

    def test_backspace_with_new_spellings(self):
        keys = self.keys('vu') + [(stroke_keys.NonChar('BackSpace'), 30.0)] + [('a', 40.0)]
        self.assertEqual(typed_kana.from_keys(keys, (), 'romaji'), 'あ')

    def test_halfwidth_table_untouched(self):
        # 2026-11-26 補正担当が batch711 で halfwidth の表を romaji_table に寄せた（vu は ゔ・xtu などを足した）。
        # 前は「補正の側の表は変えない」を見ていた。今は寄せた表が romaji_table と同じ答えを返すことを見る
        import halfwidth
        import romaji_table
        self.assertEqual(halfwidth.ROMAJI_TO_KANA['vu'], 'ゔ')
        for key in ('xtu', 'ltsu', "n'", 'xya'):
            self.assertEqual(halfwidth.ROMAJI_TO_KANA[key], romaji_table.ms_table()[key], key)

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_ROMAJI_MS_TABLE': '0'}):
            # =0 は halfwidth の表で読む形。2026-11-26 補正担当が batch711 で halfwidth の表を寄せたので、xtu・vu も読める
            self.assertEqual(self.kana('xtu'), 'っ')
            self.assertEqual(self.kana('vu'), 'ゔ')


class Modified(unittest.TestCase):
    def setUp(self):
        self.s = stroke_keys.Strokes()

    def ev(self, code, state=0):
        return NS(keycode=code, state=state)

    def tap(self, code, state=0):
        self.s._press(self.ev(code, state))
        self.s._release(self.ev(code, state))

    def test_ctrl_alt_win_keys_are_not_recorded(self):
        self.s._press(self.ev(0x11)); self.tap(0x53, 0x4); self.s._release(self.ev(0x11))     # Ctrl+S
        self.s._press(self.ev(0x12)); self.tap(0x58, 0x20000); self.s._release(self.ev(0x12))  # Alt+X
        self.s._press(self.ev(0x5B)); self.tap(0x45); self.s._release(self.ev(0x5B))          # Win+E
        self.tap(0x41)                                                                         # a
        self.assertEqual([k for k, _t in self.s.clock.strokes], ['a'])

    def test_shift_is_kept(self):
        self.s._press(self.ev(0x10)); self.tap(0x5A, 0x1); self.s._release(self.ev(0x10, 0x1))  # Shift+Z（っ）
        keys, shifts = self.s.for_commits(1)
        self.assertEqual([k for k, _t in keys], ['z'])
        self.assertEqual(len(shifts), 1)

    def test_altgr_char_is_skipped(self):
        self.s._press(self.ev(0x11)); self.s._press(self.ev(0x12))
        self.tap(0x45, 0x4 | 0x20000)                                                          # AltGr+E（€ などの配列）
        self.s._release(self.ev(0x12)); self.s._release(self.ev(0x11))
        self.assertEqual(self.s.clock.strokes, [])

    def test_ime_process_key_with_ctrl(self):
        self.s._press(self.ev(0x11))
        self.s._press(self.ev(229, 0x4))                                                       # IME が受けた押し
        self.s._release(self.ev(0x53, 0x4))
        self.s._release(self.ev(0x11))
        self.tap(0x41)
        self.assertEqual([k for k, _t in self.s.clock.strokes], ['a'])

    def test_stale_modifier_is_cleared(self):
        self.s._press(self.ev(0x11))                                                           # 離しを窓の外で
        self.tap(0x41, 0)                                                                      # state に Ctrl が無い
        self.s._press(self.ev(0x5B)); self.s._focus_in()                                       # Win の後に焦点が戻った
        self.tap(0x42)
        self.assertEqual([k for k, _t in self.s.clock.strokes], ['a', 'b'])

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_STROKE_SKIP_MODIFIED': '0'}):
            self.s._press(self.ev(0x11)); self.tap(0x53, 0x4); self.s._release(self.ev(0x11))
        self.assertEqual([k for k, _t in self.s.clock.strokes if k], ['s'])                    # 前の形: s が混ざる


if __name__ == '__main__':
    unittest.main()
