# -*- coding: utf-8 -*-
"""再入力変換の読みの選び方と確定の記録（2026-11-25 21:37Z うにさん「入れてみてください」・AI分析 11-25 版 第3章の1）。
・打ったキーの読みが IME の読みと食い違う時は、字数が同じでも IME の読みを採る（reinput・CN_REINPUT_PREFER_IME）
・食い違ったことを帯（状態の欄）に出す（2-8 の案 B を控えめに: 読みの出どころ＝IME の読み と、打ったキーの読み）
・確定の記録に、打った時の条件（入力方式・配列・Ctrl などと一緒に押して外したキーの数）を書き足す（input_record・
  CN_COMMIT_CONDITIONS）。再入力変換は確定した時の配列で読む
作り物の確定だけ（本物の IME・窓は使わない）。"""
import os
import pickle
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import analysis_work
import input_record as IR
import reinput


class Settings(dict):
    def get(self, key, default=None):
        return dict.get(self, key, default)


class Status:
    def __init__(self):
        self.text = ''

    def config(self, text=''):
        self.text = text


def occ(reading, keys, shifts=()):
    return analysis_work.Occurrence(0, 1, '字', reading, tuple((k, 10.0 * i) for i, k in enumerate(keys)), shifts)


class PreferIme(unittest.TestCase):
    def setUp(self):
        self.app = NS(settings=Settings(input_method='kana', keyboard_layout='qwerty_jis'), status=Status())
        self.me = NS(app=self.app)
        self.me.note_mismatch = lambda typed, reading: reinput.ReInput.note_mismatch(self.me, typed, reading)

    def test_same_reading_uses_keys(self):
        self.assertEqual(reinput.ReInput._typed_reading(self.me, occ('ちに', 'ai')), 'ちに')
        self.assertFalse(getattr(self.me, '_mismatches', None))

    def test_mismatch_of_same_length_uses_ime(self):
        x = occ('さる', 'ai')                                               # 打ったキーは「ちに」・IME は「さる」
        self.assertEqual(reinput.ReInput._typed_reading(self.me, x), 'さる')
        self.assertEqual(self.me._mismatches, [('ちに', 'さる')])
        with mock.patch.dict(os.environ, {'CN_REINPUT_PREFER_IME': '0'}):
            self.assertEqual(reinput.ReInput._typed_reading(self.me, x), 'ちに')   # 前の形: 字数が同じなら打ったキー

    def test_different_length_unchanged(self):
        self.assertEqual(reinput.ReInput._typed_reading(self.me, occ('あい', 'a')), 'あい')

    def test_note_on_the_band(self):
        import inspect
        text = reinput.FROM_IME_NOTE % 'ちに'
        self.assertIn('IME の読み', text)                                   # 読みの出どころ
        self.assertIn('ちに', text)                                         # 打ったキーの読み
        src = inspect.getsource(reinput.ReInput._open_span)
        self.assertIn('FROM_IME_NOTE', src)                                 # 再入力変換を始めた時に帯へ出す
        self.assertIn("reading_source='ime'", src)


class Conditions(unittest.TestCase):
    def setUp(self):
        self.app = NS(settings=Settings(input_method='romaji', keyboard_layout='qwerty_us'), status=Status())
        IR.install(self.app)
        self.addCleanup(IR.uninstall)

    def test_commit_keeps_method_layout_and_modified(self):
        doc = analysis_work.Document(None, '愛')
        keys = IR.mark_modified(((('a', 0.0)), ('i', 10.0)), 2)
        self.assertTrue(doc.remember(0, 1, '愛', 'あい', keys, ()))
        got = IR.conditions(doc.occurrences[0].strokes)
        self.assertEqual(got, {'input_method': 'romaji', 'keyboard_layout': 'qwerty_us', 'modified': 2})
        self.assertEqual(type(pickle.loads(pickle.dumps(doc.occurrences[0].strokes[0]))), tuple)   # 子へはただの組
        with mock.patch.dict(os.environ, {'CN_COMMIT_CONDITIONS': '0'}):
            doc2 = analysis_work.Document(None, '愛')
            doc2.remember(0, 1, '愛', 'あい', (('a', 0.0), ('i', 10.0)), ())
            self.assertIsNone(IR.conditions(doc2.occurrences[0].strokes)['keyboard_layout'])    # 前の形

    def test_reinput_reads_with_the_recorded_layout(self):
        doc = analysis_work.Document(None, '漢意')
        keys = tuple((k, 10.0 * i) for i, k in enumerate('kan^i'))                        # US の ' のキー
        doc.remember(0, 2, '漢意', 'かんい', keys, ())
        x = doc.occurrences[0]
        self.app.settings['keyboard_layout'] = 'qwerty_jis'                               # 後で JIS に替えた
        me = NS(app=self.app, note_mismatch=lambda t, r: None)
        self.assertEqual(reinput.ReInput._typed_reading(me, x), 'かんい')

    def test_recorded_method_path_also_prefers_ime(self):
        doc = analysis_work.Document(None, '猿')
        doc.remember(0, 1, '猿', 'さる', (('a', 0.0), ('i', 10.0)), ())                   # ローマ字で「あい」と打った記録
        self.app.settings['input_method'] = 'kana'
        seen = []
        me = NS(app=self.app, note_mismatch=lambda t, r: seen.append((t, r)))
        self.assertEqual(reinput.ReInput._typed_reading(me, doc.occurrences[0]), 'さる')
        self.assertEqual(seen, [('あい', 'さる')])

    def test_stroke_keys_marks_skipped_modified_keys(self):
        import stroke_keys
        s = stroke_keys.Strokes()
        ev = lambda code, state=0: NS(keycode=code, state=state)
        s._press(ev(0x11)); s._press(ev(0x53, 0x4)); s._release(ev(0x53, 0x4)); s._release(ev(0x11))   # Ctrl+S
        s._press(ev(0x41)); s._release(ev(0x41))
        keys, _shifts = s.for_commits(1)
        self.assertEqual(IR.conditions(keys)['modified'], 1)
        keys, _shifts = s.for_commits(1)
        self.assertEqual(IR.conditions(keys)['modified'], 0)                              # 次の確定には付かない


class OneRead(unittest.TestCase):
    """1語の読みと打ったキーを取るのに、本文全体を読むのは1回だけ（2026-11-25 21:42Z うにさん・CN_REINPUT_ONE_READ）。"""

    def fake(self, memo):
        calls = []

        class W:
            def get(self, a, b):
                calls.append((a, b))
                return 'あ' + chr(10) + 'い' + chr(10) + 'う'
        me = NS(widget=W(), quick=False, app=NS(), _lines_memo=memo)
        return me, calls

    def test_whole_text_once_and_same_answer(self):
        import analysis_work_app
        seen = []
        with mock.patch.object(analysis_work_app, 'line_readings', lambda app, i, lines: seen.append((i, tuple(lines))) or ['R%d' % i]):
            me, calls = self.fake({})
            first = reinput.ReInput._line_readings(me, 2)
            second = reinput.ReInput._line_readings(me, 2)
            self.assertEqual((first, second), (['R1'], ['R1']))
            self.assertEqual(len(calls), 1)                                  # 本文全体は1回
            me, calls = self.fake(None)                                      # =0 の時と同じ（覚えない）
            self.assertEqual(reinput.ReInput._line_readings(me, 2), ['R1'])
            reinput.ReInput._line_readings(me, 2)
            self.assertEqual(len(calls), 2)
        self.assertEqual(seen[0], seen[-1])                                  # 渡す行は前と同じ

    def test_open_span_uses_one_read_and_switch(self):
        import inspect
        src = inspect.getsource(reinput.ReInput._open_span)
        self.assertIn('_lines_memo', src)
        self.assertIn('CN_REINPUT_ONE_READ', src)


class MatchRate(unittest.TestCase):
    def test_counts_only(self):
        import importlib.util
        here = os.path.dirname(os.path.abspath(__file__))
        path = os.path.join(here, 'tools_local', 'reading_match_rate.py')
        if not os.path.exists(path):
            path = os.path.join(os.environ.get('CN_DESK_SRC', 'C:\CorrectNote'), 'tools_local', 'reading_match_rate.py')
        spec = importlib.util.spec_from_file_location('reading_match_rate', path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        got = mod.count([((('a', 0.0), ('i', 10.0)), (), 'ちに', 'kana'), ((('a', 0.0),), (), 'さ', 'kana'),
                         ((), (), 'あ', 'kana')], 'kana')
        IR.uninstall()
        self.assertEqual((got['commits'], got['with_keys'], got['match'], got['differ_same_length']), (3, 2, 1, 1))
        self.assertEqual(got['match_rate_of_made'], 0.5)


if __name__ == '__main__':
    unittest.main()
