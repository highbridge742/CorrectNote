# -*- coding: utf-8 -*-
"""タイトルの品詞のフォントのために、本体で形態素の表（janome）を読み込まない（2026-12-01 取りまとめ 15:10Z「答えを変えずに軽く
できる所」・本体の私用メモリ・CN_TITLE_POS_CHILD）。
写しの測り: タイトルのあるタブを開くと、title_toc.paint_pos が本体で store._tokenize_fn を呼び、janome の辞書を本体へ読み込んで
いた（本体の私用メモリ +約55MB・1回だけ）。本文の品詞のフォントは前から子（kind='plans'）に頼んでいる。
・本体に janome がまだ無い時は、タイトルの品詞の切れ目も子に頼み（analysis_async.plans_ask・待たない）、届いたら塗る
・本体に janome がもうある時は今まで通り本体で（速い・余計なメモリは要らない）
・子がいない・忙しい時は少し後に頼み直す（その間は品詞のフォント無しで出す）
CN_TITLE_POS_CHILD=0 で前の形（いつも本体で）。自分の窓だけ（アプリは作り物）。"""
import os
import sys
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import title_toc as T
import pos_font


class TitlePosChild(unittest.TestCase):
    def setUp(self):
        os.environ.pop('CN_TITLE_TOC', None)
        self.root = tk.Tk()
        self.root.geometry('900x500+40+40')
        self.addCleanup(self.root.destroy)
        body = tk.Frame(self.root)
        body.pack(fill='both', expand=True)
        font = ('Yu Gothic UI', 12)
        self.editor = tk.Text(body, font=font, width=1)
        self.result = tk.Text(body, font=font, width=1)
        self.editor.pack(side='left', fill='both', expand=True)
        self.result.pack(side='left', fill='both', expand=True)
        self.editor.insert('1.0', '本文の行です。')
        self.calls = []
        self.tokens = [('会議', '名詞,一般,*,*', 'かいぎ', 0, 2), ('の', '助詞,連体化,*,*', 'の', 2, 3)]
        self.app = NS(_body=body, editor=self.editor, result_view=self.result, _editor_wrap=body, _result_wrap=body,
                      bookmarks=set(), settings={'dark_mode': False}, root=self.root,
                      editor_source_text=lambda: self.editor.get('1.0', 'end-1c'),
                      _goto_line=lambda row: None, _layout_is_unified=lambda: False, _editor_font=lambda: font,
                      store=NS(_tokenize_fn=lambda line: (self.calls.append(line), self.tokens)[1]),
                      _show_copy_frame=mock.Mock(), _schedule_session_save=mock.Mock())
        self.toc = T.TitleToc(self.app)
        self.root.update()
        self.runs = pos_font.spans('会議の', self.tokens)

    def pos_tags(self):
        return sorted(t for t in self.toc.title.tag_names() if t.startswith('cn_title_pos_') and self.toc.title.tag_ranges(t))

    def pump(self, s):
        import time
        end = time.monotonic() + s
        while time.monotonic() < end:
            self.root.update(); time.sleep(0.01)

    def test_without_janome_in_main_ask_the_child(self):
        asked = []
        answers = {}

        def ask(app, texts):
            asked.append(list(texts))
            return ('plans', len(asked))

        def poll(app, scope):
            return (True, answers.get(scope))
        mods = {k: v for k, v in sys.modules.items() if k != 'janome.tokenizer'}
        with mock.patch.dict(os.environ, {'CN_TITLE_POS_CHILD': ''}), mock.patch.dict(sys.modules, mods, clear=True), \
                mock.patch('analysis_async.plans_ask', ask), mock.patch('analysis_async.plans_poll', poll):
            self.toc.set_title('会議の')
            self.pump(0.2)
            self.assertEqual(self.calls, [])                      # 本体で形態素の表を読まない
            self.assertEqual(asked, [['会議の']])
            self.assertEqual(self.pos_tags(), [])                 # 届くまでは品詞のフォント無し
            answers[('plans', 1)] = {'会議の': ((), (), self.runs)}
            self.pump(0.3)
            self.assertTrue(self.pos_tags())                      # 届いたら塗る
            self.assertEqual(self.calls, [])

    def test_with_janome_in_main_as_before(self):
        with mock.patch.dict(os.environ, {'CN_TITLE_POS_CHILD': ''}), \
                mock.patch.dict(sys.modules, {'janome.tokenizer': NS()}):
            self.toc.set_title('会議の')
            self.assertEqual(self.calls, ['会議の'])
            self.assertTrue(self.pos_tags())

    def test_switch_off(self):
        mods = {k: v for k, v in sys.modules.items() if k != 'janome.tokenizer'}
        with mock.patch.dict(os.environ, {'CN_TITLE_POS_CHILD': '0'}), mock.patch.dict(sys.modules, mods, clear=True):
            self.toc.set_title('会議の')
            self.assertEqual(self.calls, ['会議の'])


if __name__ == '__main__':
    unittest.main()
