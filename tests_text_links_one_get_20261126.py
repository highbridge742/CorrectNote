# -*- coding: utf-8 -*-
"""行の数が変わる編集の後、リンクの見直し（text_links._follow_rows）は、変わった範囲の字を1回で読む（2026-11-26・
応答の待ち時間・答えは変えない）。前は1行ずつ widget.get を呼び、タブを戻した時の補正欄の作り直し（全部の行の
置き換え）で2万行なら2万回呼んで 0.3 秒かかった。残るタグ・リンクの控えは前と同じ。CN_LINK_FOLLOW_ONE_GET=0 で前の形。
自分の Tk の窓だけ・作った文。"""
import os
import random
import tkinter as tk
import unittest
from unittest import mock

from analysis_work import observe_text
from text_links import TextLinks

URI = 'data:image/png;base64,' + 'iVBORw0KGgo' * 40


def rows(n, rnd):
    out = []
    for k in range(n):
        kind = rnd.randrange(5)
        out.append('作り物の行 %d です' % k if kind < 2 else
                   'ここ https://example.com/p%d を見る' % k if kind == 2 else
                   URI if kind == 3 else '')
    return out


class OneGet(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        __import__('offscreen_window').hold(self.root, '500x300')
        self.t = tk.Text(self.root, wrap='char')
        self.t.pack(fill='both', expand=True)
        observe_text(self.t)
        self.links = TextLinks(self.t)
        self.root.update()

    def tearDown(self):
        self.root.destroy()

    def state(self):
        self.root.update()
        return ({tag: tuple(map(str, self.t.tag_ranges(tag)))
                 for tag in (TextLinks.TAG, TextLinks.UNWRAPPED_TAG, TextLinks.ELIDED_TAG)},
                {r: [(a, b) for a, b, _l in v] for r, v in self.links._rows.items()},
                dict(self.links._unwrapped_rows), dict(self.links._row_text))

    def run_edits(self, switch):
        rnd = random.Random(5)
        self.t.delete('1.0', 'end')
        self.links.changed(None)
        self.t.insert('1.0', '\n'.join(rows(80, rnd)))
        self.root.update()
        got = []
        gets = []
        real_get = self.t.get

        def counting_get(*a):
            gets.append(a)
            return real_get(*a)
        with mock.patch.dict(os.environ, {'CN_LINK_FOLLOW_ONE_GET': switch}):
            for step in range(30):
                count = int(self.t.index('end-1c').split('.')[0])
                row = rnd.randint(1, count)
                if step % 3 == 0:          # たくさんの行の置き換え（補正欄の作り直しと同じ形）
                    self.t.replace('1.0', 'end-1c', '\n'.join(rows(rnd.randint(60, 120), rnd)))
                elif step % 3 == 1:
                    self.t.insert('%d.0' % row, '\n'.join(rows(rnd.randint(2, 6), rnd)) + '\n')
                else:
                    self.t.delete('%d.0' % row, '%d.0' % min(count, row + 3))
                got.append(self.state())
            self.t.get = counting_get
            self.t.replace('1.0', 'end-1c', '\n'.join(rows(200, rnd)))
            self.t.get = real_get
            got.append(self.state())
        return got, len(gets)

    def test_same_tags_and_rows_as_before(self):
        new, new_gets = self.run_edits('')
        old, old_gets = self.run_edits('0')
        self.assertEqual(new, old)
        self.assertLess(new_gets, 20)              # 1行ずつ読まない（前は 200行で 200回より多い）
        self.assertGreater(old_gets, 150)


if __name__ == '__main__':
    unittest.main()
