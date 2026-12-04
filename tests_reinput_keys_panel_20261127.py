# -*- coding: utf-8 -*-
"""再変換の欄に打ったキーを見せる（2026-11-27 うにさん「2-8のAを入れます」・reinput_keys）。
・ローマ字は固まりごとに半角スペース・かなは ゛ ゜ を1つのキーに・記録が無ければ出さない
・「確かめています…」は見出しでなく項目の所（CN_REINPUT_CHECKING_IN_ITEM）
・欄の横幅は字の幅に合わせる（CN_REINPUT_FIT_WIDTH）
作り物の記録・自分の Tk の窓だけ。"""
import inspect
import os
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import app
import reinput_keys as K


def panel_labels(dd):
    """窓の中の右の欄の字（Label・線の Frame の中も）。"""
    out = []
    for w in dd.pack_slaves():
        if isinstance(w, tk.Label):
            out.append(w)
        elif isinstance(w, tk.Frame):
            out.extend(x for x in w.pack_slaves() if isinstance(x, tk.Label))
    return out


def strokes(text, step=10):
    return tuple((c, i * step) for i, c in enumerate(text))


class Chunks(unittest.TestCase):
    def test_romaji_is_split_at_each_kana(self):
        for typed, want in (('kanji', 'ka n ji'), ('kya', 'kya'), ('katta', 'ka t ta'), ('nn', 'nn'),
                            ('konnnichiha', 'ko nn ni chi ha'), ('sore,ha.', 'so re 、 ha 。')):
            with self.subTest(typed=typed):
                self.assertEqual(K.commit_text(strokes(typed), (), 'romaji'), want)

    def test_apostrophe_and_backspace(self):
        self.assertEqual(K.commit_text(strokes('kan7i'), ((25, 35),), 'romaji'), "ka n' i")   # Shift+7 は '
        keys = (('k', 0), ('a', 10), ('', 20), ('i', 30))
        import stroke_keys
        bs = getattr(stroke_keys, 'NonChar', None)
        if bs is not None:
            keys = (('k', 0), ('a', 10), (bs('BackSpace'), 20), ('i', 30))
            self.assertEqual(K.commit_text(keys, (), 'romaji'), 'ka ⌫ i')

    def test_kana_marks_are_their_own_keys(self):
        self.assertEqual(K.commit_text(strokes('t@'), (), 'kana'), 'か゛')
        self.assertEqual(K.commit_text(strokes('f['), (), 'kana'), 'は゜')
        self.assertEqual(K.kana_keys(strokes('t@f[')), ['か', '゛', 'は', '゜'])


class Panel(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)

    def fake_app(self, occurrences):
        inst = NS(_line_readings=lambda row: occurrences)
        return NS(_reinput=inst, _quick_reinput=None, settings={'input_method': 'romaji'}, _dropdown_keys_for=None)

    def occ(self, start, end, typed):
        return NS(start=start, end=end, strokes=strokes(typed), shifts=())

    def attach(self, a, env=''):
        dd = tk.Toplevel(self.root)
        lb = tk.Listbox(dd)
        lb.pack(side='left')
        with mock.patch.dict(os.environ, {'CN_REINPUT_KEYS_PANEL': env}):
            got = K.attach(a, dd, lb, ('#ffffff', '#666666'))
        labels = panel_labels(dd)
        return got, [str(w.cget('text')) for w in labels], a._dropdown_keys_for

    def test_keys_of_the_word_are_shown_to_the_right(self):
        a = self.fake_app([self.occ(0, 2, 'kanji'), self.occ(2, 3, 'wo'), self.occ(5, 9, 'kakunin')])
        a._dropdown_keys_for = ('editor', 1, 0, 3)
        got, texts, left = self.attach(a)
        self.assertTrue(got)
        self.assertEqual(texts, ['－ 押したキー －\nka n ji\nwo'])   # 語に掛かる確定だけ・確定ごとに1行。# 見出し「押したキー」（2026-11-28 01:22 JST うにさん「見出しに「押したキー」と書く」）
        self.assertIsNone(left)                                 # 一度使ったら外す（ほかの一覧に出さない）

    def test_no_record_shows_nothing(self):
        a = self.fake_app([NS(start=0, end=2, strokes=(), shifts=())])
        a._dropdown_keys_for = ('editor', 1, 0, 2)
        self.assertEqual(self.attach(a)[:2], (False, []))
        a._dropdown_keys_for = None
        self.assertEqual(self.attach(a)[:2], (False, []))

    def attach_extra(self, a, extra, env=''):
        dd = tk.Toplevel(self.root)
        lb = tk.Listbox(dd)
        lb.pack(side='left')
        with mock.patch.dict(os.environ, {'CN_REINPUT_KEYS_PANEL': env}):
            got = K.attach(a, dd, lb, ('#ffffff', '#666666'), extra)
        return got, [str(w.cget('text')) for w in panel_labels(dd)]

    def test_keys_on_top_then_the_explanations(self):
        # 2026-11-27 09:26 JST うにさん「品詞の判定と根拠も右の欄に移します。一番上が入力キー」
        a = self.fake_app([self.occ(0, 2, 'kanji')])
        a._dropdown_keys_for = ('editor', 1, 0, 2)
        got = self.attach_extra(a, ['－ 品詞判定 －', '名詞', '－ 補正根拠 －', '直していません'])
        self.assertEqual(got, (True, ['－ 押したキー －\nka n ji\n\n－ 品詞判定 －\n名詞\n－ 補正根拠 －\n直していません']))

    def test_explanations_alone_still_show_the_panel(self):
        a = self.fake_app([])
        a._dropdown_keys_for = ('editor', 1, 0, 2)              # キーの記録が無い語: キーの段だけ省く
        self.assertEqual(self.attach_extra(a, ['－ 品詞判定 －', '名詞']), (True, ['－ 品詞判定 －\n名詞']))
        a._dropdown_keys_for = None                             # 補正欄の再変換（キーは見せない）でも説明は出す
        self.assertEqual(self.attach_extra(a, ['－ 補正根拠 －', 'x']), (True, ['－ 補正根拠 －\nx']))

    def test_split_explanations(self):
        items = [('「漢字」', None), ('  幹事', 1), (app.ANALYSIS_HEAD_POS, None), ('名詞', None),
                 (app.ANALYSIS_HEAD_WHY, None), ('理由', None)]
        keep, moved = K.split_explanations(items, (app.ANALYSIS_HEAD_POS, app.ANALYSIS_HEAD_WHY))
        self.assertEqual(keep, 2)
        self.assertEqual([t for t, _ in moved], [app.ANALYSIS_HEAD_POS, '名詞', app.ANALYSIS_HEAD_WHY, '理由'])
        self.assertEqual(K.split_explanations(items[:2], (app.ANALYSIS_HEAD_POS,)), (2, []))

    def test_make_dropdown_moves_them_only_for_reconvert_lists(self):
        src = inspect.getsource(app.CorrectNoteApp._make_dropdown)
        self.assertIn('reinput_keys.pos_in_panel_on()', src)
        self.assertIn("getattr(self, '_dropdown_reconvert', False)", src)
        with mock.patch.dict(os.environ, {'CN_REINPUT_POS_IN_PANEL': '0'}):
            self.assertFalse(K.pos_in_panel_on())

    def test_switch_off(self):
        a = self.fake_app([self.occ(0, 2, 'kanji')])
        a._dropdown_keys_for = ('editor', 1, 0, 2)
        self.assertEqual(self.attach(a, env='0')[:2], (False, []))


class Reasons(unittest.TestCase):
    """キーの段を出さなかった理由を符号で数える（2026-11-27・行の字は書かない）。右の欄の枠の線。"""

    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        K._reasons.clear()

    def app_with(self, occurrences):
        inst = NS(_line_readings=lambda row: occurrences)
        return NS(_reinput=inst, _quick_reinput=None, settings={'input_method': 'kana'}, _dropdown_keys_for=None)

    def test_codes(self):
        occ = lambda s, e, st: NS(start=s, end=e, strokes=st, shifts=())
        K.keys_lines(self.app_with([]), 'editor', 1, 0, 2)
        K.keys_lines(self.app_with([occ(5, 7, (('t', 0),))]), 'editor', 1, 0, 2)
        K.keys_lines(self.app_with([occ(0, 2, ())]), 'editor', 1, 0, 2)
        K.keys_lines(self.app_with([occ(0, 2, (('t', 0), ('@', 10)))]), 'editor', 1, 0, 2)
        K.keys_lines(NS(_reinput=None, _quick_reinput=None), 'editor', 1, 0, 2)
        self.assertEqual(K.reasons(), {'no_record': 2, 'no_keys': 1, 'shown': 1, 'no_reinput': 1})

    def test_log_only_with_the_mark_and_no_text(self):
        log = os.path.join(os.path.dirname(os.path.abspath(K.__file__)), K.LOG_NAME)
        if os.path.exists(log):
            os.remove(log)
        with mock.patch.dict(os.environ, {'CN_REINPUT_KEYS_LOG': ''}):
            K.note('no_keys')
        self.assertFalse(os.path.exists(log))
        with mock.patch.dict(os.environ, {'CN_REINPUT_KEYS_LOG': '1'}):
            K.note('no_keys')
        try:
            text = open(log, encoding='utf-8').read()
        finally:
            os.remove(log)
        self.assertEqual(text.strip().split('\t')[1:], ['no_keys', '2'])

    def test_panel_has_the_same_line_as_the_list(self):
        a = self.app_with([NS(start=0, end=2, strokes=(('t', 0),), shifts=())])
        a._dropdown_keys_for = ('editor', 1, 0, 2)
        dd = tk.Toplevel(self.root)
        lb = tk.Listbox(dd)
        lb.pack(side='left')
        lb.configure(highlightcolor='#123456')
        with mock.patch.dict(os.environ, {'CN_REINPUT_PANEL_LIST_LINE': ''}):
            self.assertTrue(K.attach(a, dd, lb, ('#ffffff', '#666666', '#abcdef')))
        frame = [w for w in dd.pack_slaves() if isinstance(w, tk.Frame)][0]
        # 一覧の周りに見えている線（Listbox の焦点の枠の色）と同じ色の1画素の縁で囲む（2026-11-27 16:01 JST「枠に線がない」:
        # Windows の Tk は Label の highlight を描かなかった）
        self.assertEqual(str(frame.cget('bg')), '#123456')
        inner = frame.pack_slaves()[0]
        self.assertEqual((int(inner.pack_info()['padx']), int(inner.pack_info()['pady'])), (1, 1))
        a._dropdown_keys_for = ('editor', 1, 0, 2)
        with mock.patch.dict(os.environ, {'CN_REINPUT_PANEL_LIST_LINE': '0'}):
            K.attach(a, dd, lb, ('#ffffff', '#666666', '#abcdef'))
        old = [w for w in dd.pack_slaves() if isinstance(w, tk.Frame)][-1]
        self.assertEqual(str(old.cget('bg')), '#abcdef')


class CheckingInItem(unittest.TestCase):
    def make(self):
        a = app.CorrectNoteApp.__new__(app.CorrectNoteApp)
        a._typo_later = None
        w = NS(get=lambda *x: '作った行です')
        return a, w

    def test_header_has_no_checking_and_an_item_says_it(self):
        a, w = self.make()
        items = []
        with mock.patch.dict(os.environ, {'CN_REINPUT_CHECKING_IN_ITEM': ''}):
            a._typo_rows_later(items, '打ち間違いの可能性', [dict(surface='候補')], w, 1, dict(start=0, end=2), lambda c: None)
        self.assertEqual(items[0], ('― 打ち間違いの可能性 ―', None))
        self.assertEqual(items[1][1], None)
        self.assertIn('確かめています', items[1][0])
        self.assertTrue(a._typo_later['checking'])

    def test_switch_off_is_the_old_header(self):
        a, w = self.make()
        items = []
        with mock.patch.dict(os.environ, {'CN_REINPUT_CHECKING_IN_ITEM': '0'}):
            a._typo_rows_later(items, '打ち間違いの可能性', [dict(surface='候補')], w, 1, dict(start=0, end=2), lambda c: None)
        self.assertEqual(items, [('― 打ち間違いの可能性（確かめています…） ―', None)])

    def test_check_end_removes_the_item(self):
        a, w = self.make()
        items = [('― 見出し ―', None)]
        with mock.patch.dict(os.environ, {'CN_REINPUT_CHECKING_IN_ITEM': ''}):
            a._typo_rows_later(items, '打ち間違いの可能性', [dict(surface='候補')], w, 1, dict(start=0, end=2), lambda c: None)
        later = a._typo_later
        a._dropdown_parts = dict(items=items)
        done = {}

        class Checker:
            def start(self, line, rows, on_pass, on_done):
                done['pass'], done['done'] = on_pass, on_done
        a._typo_check = Checker()

        def insert(index, label, cb):
            items.insert(index, (label, cb))

        def remove(index):
            del items[index]
        a._dropdown_insert, a._dropdown_remove = insert, remove
        a._dropdown_relabel = lambda index, label: items.__setitem__(index, (label, items[index][1]))
        a._start_typo_check(later)
        done['pass'](dict(surface='候補'))
        done['done']()
        texts = [t for t, _ in items]
        self.assertEqual(texts, ['― 見出し ―', '― 打ち間違いの可能性 ―', '  候補'])


class FitWidth(unittest.TestCase):
    def test_width_follows_the_letters(self):
        measure = lambda s: 10 * len(s)
        self.assertEqual(K.fit_chars(['あい', 'あいうえお'], measure, 10), 7)       # いちばん長い字＋余白2
        self.assertEqual(K.fit_chars(['・'], measure, 10), 4)                       # 下限

    def test_reconvert_lists_use_it(self):
        src = inspect.getsource(app.CorrectNoteApp._make_dropdown)
        self.assertIn('reinput_keys.fit_width_on()', src)
        self.assertIn('reinput_keys.attach(', src)
        for name in ('_open_editor_dropdown', '_open_dropdown'):
            self.assertIn('_dropdown_reconvert', inspect.getsource(getattr(app.CorrectNoteApp, name)))
        self.assertIn("_dropdown_keys_for = ('editor'", inspect.getsource(app.CorrectNoteApp._open_editor_dropdown))


if __name__ == '__main__':
    unittest.main()
