# -*- coding: utf-8 -*-
"""単語帳の複数行の語は改行を入れたまま出し、2行目以降は1行目の半分の字にする（2026-11-24 うにさん「単語帳に複数行を
登録した場合、今は1行にまとめられた表示だが、改行も入れてひょうじする。ただし、2行目以降のフォントサイズは半分にする」）。
選んで入れる（コピーする）中身は改行込みの全文。CN_WORDBOOK_MULTILINE=0 で前の形。作った単語帳だけ（本人の単語帳は読まない）。"""
import json
import os
import tempfile
import tkinter as tk
import tkinter.font as tkfont
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

from word_book import WordBook

MULTI = '一行目の語' + chr(10) + '二行目の説明' + chr(10) + '三行目'


class Multiline(unittest.TestCase):
    def make(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / 'word_book.json'
        path.write_text(json.dumps({'version': 2, 'sets': [['一つだけ', MULTI], [], [], []], 'active_set': 0, 'visible': False,
                                    'width': 260}, ensure_ascii=False), encoding='utf-8')
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        self.copied = []
        app = NS(root=root, status=Mock(), word_book_btn=Mock(), _editor_font=lambda: ('Yu Gothic UI', 14),
                 _start_word_book_add=lambda: None, _pick_mode=None, _set_window_icons_win32=lambda win: None)
        for name, value in (('_place', lambda book, near_pointer=False: None), ('_give_back_after_open', lambda book: None)):
            p = patch.object(WordBook, name, value); p.start(); self.addCleanup(p.stop)
        book = WordBook(app, path, lambda: ('#ffffff', '#000000', '#3366cc'), lambda: 260)
        book.copy = lambda text: self.copied.append(text)
        book.open()
        book.window.geometry('+10000+100')
        root.update()
        self.addCleanup(lambda: book.close())
        return book, root

    def test_lines_and_half_size(self):
        book, root = self.make()
        single, multi = book.buttons
        self.assertEqual(single.cget('text'), '一つだけ')
        self.assertEqual(multi.cget('text'), '一行目の語')                         # 1行目はボタン
        note = getattr(multi, '_cn_note', None)
        self.assertIsNotNone(note)
        self.assertEqual(note.cget('text'), '二行目の説明' + chr(10) + '三行目')   # 2行目以降は改行を入れたまま
        big = abs(int(tkfont.Font(root=root, font=multi.cget('font')).actual('size')))
        small = abs(int(tkfont.Font(root=root, font=note.cget('font')).actual('size')))
        self.assertEqual(small, max(book.SMALL_MIN_PT, big // 2))                 # 半分の字
        self.assertGreater(multi.master.winfo_reqheight(), single.master.winfo_reqheight())   # 行が高くなる
        # 選ぶと改行込みの全文
        multi.invoke()
        self.assertEqual(self.copied[-1], MULTI)
        note.event_generate('<ButtonPress-1>', x=5, y=5)
        note.event_generate('<ButtonRelease-1>', x=5, y=5)
        root.update()
        self.assertEqual(self.copied[-1], MULTI)                                  # 小さい字の所を押しても同じ

    def test_switch_back(self):
        with patch.dict(os.environ, {'CN_WORDBOOK_MULTILINE': '0'}):
            book, root = self.make()
            multi = book.buttons[1]
            self.assertEqual(multi.cget('text'), '一行目の語 二行目の説明 三行目')   # 前の形: 1行にまとめる
            self.assertIsNone(getattr(multi, '_cn_note', None))


if __name__ == '__main__':
    unittest.main()
