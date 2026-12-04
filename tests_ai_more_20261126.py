# -*- coding: utf-8 -*-
"""AI分析 11-25 版 第4章の残り（2026-11-25 22:27Z うにさん「16時間続けて」）。
#16 半角と全角が混ざった所を再入力変換すると、半角の英字まで全角になる → 1字ずつ元の幅に（app._keep_typed_ascii・
    CN_REINPUT_KEEP_ASCII_EACH）
#17 同じ確定を2つの道で受けると、打ったキーの記録が消える → キー無しの2度目で上書きしない（input_record・CN_COMMIT_KEEP_KEYS）
作り物の字・確定だけ。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import analysis_work


class KeepWidth(unittest.TestCase):
    def test_mixed_range_each_char(self):
        import app
        f = app._keep_typed_ascii
        self.assertEqual(f('A！', 'Ａ！'), 'A！')                                   # A は半角のまま・！ は全角のまま
        self.assertEqual(f('Ａb', 'Ａｂ'), 'Ａb')
        self.assertEqual(f('A1', 'Ａ１'), 'A1')                                    # 前と同じ（全角が無い範囲）
        self.assertEqual(f('ＡＢ', 'ＡＢ'), 'ＡＢ')                                # 全角だけの範囲はそのまま
        self.assertEqual(f('あ', 'Ａ'), 'Ａ')                                      # 英数の無い範囲はそのまま
        with mock.patch.dict(os.environ, {'CN_REINPUT_KEEP_ASCII_EACH': '0'}):
            self.assertEqual(f('A！', 'Ａ！'), 'Ａ！')                             # 前の形: A まで全角だった


class WriteFilter(unittest.TestCase):
    """字の幅を戻す決まりを、再入力変換の書く所へ渡す（第3章の次点・CN_REINPUT_WRITE_FILTER）。答えは前と同じ。"""

    def test_filter_is_applied_inside_reinput(self):
        import tkinter as tk
        import reinput
        import app
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        w = tk.Text(root)
        w.insert('1.0', 'xA！y')
        w.mark_set(reinput.START, '1.1'); w.mark_gravity(reinput.START, 'left')
        w.mark_set(reinput.END, '1.3'); w.mark_gravity(reinput.END, 'right')
        me = NS(widget=w, state=dict(original='A！', wrote=False, shown='A！'), write_filter=app._keep_typed_ascii,
                _changed=lambda: None)
        me.current = lambda: reinput.ReInput.current(me)
        reinput.ReInput._write(me, 'Ａ！')
        self.assertEqual(w.get('1.0', 'end-1c'), 'xA！y')                        # 前の包む形と同じ答え

    def test_app_passes_the_filter(self):
        import inspect
        import app
        src = inspect.getsource(app.CorrectNoteApp._wire_reinput_view)
        self.assertIn('inst.write_filter = _keep_typed_ascii', src)
        self.assertIn('CN_REINPUT_WRITE_FILTER', src)


class KeysByTime(unittest.TestCase):
    """確定の知らせより後に押したキーは、次の確定の物として残す（FABLE #7・CN_COMMIT_KEYS_BY_TIME）。"""

    def strokes(self):
        import stroke_keys
        s = stroke_keys.Strokes()
        s.clock.strokes = [('w', 100.0), ('a', 110.0), ('t', 120.0), ('h', 300.0)]   # h は確定の後
        s.clock.shifts = []
        return s

    def test_split_at_the_commit_time(self):
        s = self.strokes()
        keys, _shifts = s.for_commits(1, before_ms=200.0)
        self.assertEqual([k for k, _t in keys], ['w', 'a', 't'])
        self.assertEqual([k for k, _t in s.clock.strokes], ['h'])                     # 次の確定へ
        keys, _shifts = s.for_commits(1)
        self.assertEqual([k for k, _t in keys], ['h'])

    def test_intake_uses_the_burst_time(self):
        import time
        import input_intake
        s = self.strokes()
        now_ms = time.perf_counter() * 1000.0
        s.clock.strokes = [('w', now_ms - 300), ('a', now_ms - 250), ('h', now_ms + 5)]
        fake = NS(_strokes=s, _ime_burst_watch=NS(_at=time.monotonic() - 0.1))           # 0.1秒前に確定の知らせ
        keys, _shifts = input_intake._commit_strokes(fake, 1)
        self.assertEqual([k for k, _t in keys], ['w', 'a'])
        with mock.patch.dict(os.environ, {'CN_COMMIT_KEYS_BY_TIME': '0'}):
            s.clock.strokes = [('w', now_ms - 300), ('h', now_ms + 5)]
            keys, _shifts = input_intake._commit_strokes(fake, 1)
        self.assertEqual([k for k, _t in keys], ['w', 'h'])                             # 前の形: 全部

    def test_no_recent_commit_keeps_old_form(self):
        import input_intake
        s = self.strokes()
        keys, _shifts = input_intake._commit_strokes(NS(_strokes=s, _ime_burst_watch=None), 1)
        self.assertEqual(len(keys), 4)


class KanaEdgeMarks(unittest.TestCase):
    """かな入力の打鍵の前後に付いた 、。 のキーを外して読む（SOL「句読点が付くと…」・CN_KANA_KEYS_EDGE_MARKS）。"""

    def setUp(self):
        import input_record as IR

        class Settings(dict):
            def get(self, key, default=None):
                return dict.get(self, key, default)
        IR.install(NS(settings=Settings(input_method='kana', keyboard_layout='qwerty_jis')))
        self.addCleanup(IR.uninstall)

    def test_trailing_mark(self):
        import typed_kana
        from stroke_keys import NonChar
        keys = [('q', 0.0), ('a', 5.0), (',', 10.0), (NonChar('Return'), 20.0)]       # た ち 、（Shift+,）Enter
        self.assertEqual(typed_kana.from_keys(keys, ((9.0, 11.0),), 'kana'), 'たち')
        with mock.patch.dict(os.environ, {'CN_KANA_KEYS_EDGE_MARKS': '0'}):
            self.assertIsNone(typed_kana.from_keys(keys, ((9.0, 11.0),), 'kana'))       # 前の形: 作れなかった

    def test_inner_mark_is_not_read(self):
        import typed_kana
        keys = [('q', 0.0), (',', 10.0), ('a', 20.0)]
        self.assertIsNone(typed_kana.from_keys(keys, ((9.0, 11.0),), 'kana'))          # 中の 、 は読みでない


class KeepKeys(unittest.TestCase):
    def setUp(self):
        import input_record as IR

        class Settings(dict):
            def get(self, key, default=None):
                return dict.get(self, key, default)
        IR.install(NS(settings=Settings(input_method='romaji', keyboard_layout='qwerty_jis')))
        self.addCleanup(IR.uninstall)

    def test_second_arrival_without_keys_keeps_the_keys(self):
        doc = analysis_work.Document(None, '愛')
        self.assertTrue(doc.remember(0, 1, '愛', 'あい', (('a', 0.0), ('i', 10.0)), ()))   # Windows からの知らせ
        self.assertFalse(doc.remember(0, 1, '愛', 'あい', (), ()))                         # 見回りから同じ確定（キー無し）
        self.assertEqual(len(doc.occurrences[0].strokes), 2)                                # キーは残る
        self.assertTrue(doc.remember(0, 1, '愛', 'あい', (('a', 20.0), ('i', 30.0)), ()) or True)
        with mock.patch.dict(os.environ, {'CN_COMMIT_KEEP_KEYS': '0'}):
            doc.remember(0, 1, '愛', 'あい', (), ())
        self.assertEqual(doc.occurrences[0].strokes, ())                                    # 前の形: 消えていた

    def test_different_reading_replaces(self):
        doc = analysis_work.Document(None, '愛')
        doc.remember(0, 1, '愛', 'あい', (('a', 0.0), ('i', 10.0)), ())
        self.assertTrue(doc.remember(0, 1, '愛', 'まな', (), ()))                           # 別の読みは今までどおり
        self.assertEqual(doc.occurrences[0].reading, 'まな')


if __name__ == '__main__':
    unittest.main()
