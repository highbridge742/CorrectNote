# -*- coding: utf-8 -*-
"""解析の控えの書き出し（analysis_cache.save・裏の糸）が、本体の糸を長く待たせない（2026-11-29・
CN_ANALYSIS_SAVE_YIELD）。

11-29 03時台のうにさんの記録（字なし）: 30秒ごと（控えの書き出しの見回りと同じ間合い）に 0.4〜1.0秒の止まり。
その時の本体の糸の CPU は 0、プロセスは止まりと同じだけ CPU を使っていた＝裏の糸が GIL を持ったまま。
書き出しの json.dumps（控え全体・数MB）と、前のファイルの json.load（_entries_on_disk）は、どちらも1回の
C の呼び出しで、終わるまで GIL を離さない（作った 9MB の控えで dumps 183ms・load 302ms。PC が忙しいと倍）。
・書き出す字は前と同じ（json.dumps と1字も違わない）。表を小分けに作り、合間に GIL を手放す
・自分が書いたファイルは読み直さない（書いた後に誰も変えていない＝大きさと時刻が書いた時のまま、の時だけ）
CN_ANALYSIS_SAVE_YIELD=0 で前の形。作り物の控えだけ。窓は作らない。"""
import json
import os
import shutil
import tempfile
import threading
import time
import unittest
from unittest import mock

import analysis_cache as C

FP = {'cache_version': 1, 'engine': 'x', 'vocab': [3, 'abc'], 'stamp': [1, 2]}   # 本物の指紋も JSON で読み戻して同じ形（組は使わない）


def row(i, line):
    return {'original': line, 'corrected': line.replace('確認', '確認'),
            'details': [(0, 2, '会議', 'かいぎ', 0.5)] * 6,
            'spans': [(j, j + 2) for j in range(10)],
            'odd_spans': [(1, 3)], 'odd_reasons': [(1, 3, '理由%d' % i)],
            'analysis_status': 'complete'}


def tab(name, rows):
    lines = ['%s の %d 行目は会議の資料を確認するための作った文です' % (name, i)
             for i in range(rows)]
    return '\n'.join(lines), [row(i, line) for i, line in enumerate(lines)]


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix='cn-cache-yield-')
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.path = os.path.join(self.dir, 'analysis_cache.json')
        p = mock.patch.dict(os.environ, {'CN_ANALYSIS_SAVE_YIELD': ''})
        p.start()
        self.addCleanup(p.stop)

    def read(self):
        with open(self.path, encoding='utf-8') as f:
            return f.read()


class SameText(Base):
    def test_text_is_the_same_as_json_dumps(self):
        data = {'fingerprint': FP, 'tabs': [
            {'text': 'あ\nい', 'tab_has_kana': True, 'results': [
                {'o': 'あ', 'd': [], 's': [[1, 2]], 'meta': {'a': None, 'b': 1.5, 'c': (1, '"\\')},
                 'ce': {}, 'x': 1}, None]},
            {'text': '', 'tab_has_kana': None, 'partial': True, 'results': []},
            {'text': 'k', 'meta': {1: 'int key', None: 'none key', True: 'b'}, 'results': [{}]}]}
        expected = json.dumps(data, ensure_ascii=False)
        self.assertEqual(C._dumps_yielding(data), expected)
        self.assertEqual(C._dumps_yielding([]), '[]')
        self.assertEqual(C._dumps_yielding({}), '{}')
        self.assertEqual(C._dumps_yielding('字'), json.dumps('字', ensure_ascii=False))

    def test_file_is_the_same_as_before(self):
        text_a, rows_a = tab('A', 300)
        text_b, rows_b = tab('B', 50)
        C.save(self.path, FP, {text_a: rows_a}, {text_b: rows_b[:20] + [None] * 30})
        new = self.read()
        os.remove(self.path)
        with mock.patch.dict(os.environ, {'CN_ANALYSIS_SAVE_YIELD': '0'}):
            C.save(self.path, FP, {text_a: rows_a}, {text_b: rows_b[:20] + [None] * 30})
        self.assertEqual(new, self.read())


class OwnFile(Base):
    def counted_loads(self):
        real = json.load
        calls = []

        def load(*a, **k):
            calls.append(1)
            return real(*a, **k)
        return calls, mock.patch.object(C.json, 'load', load)

    def test_own_file_is_not_read_back(self):
        text_a, rows_a = tab('A', 40)
        text_b, rows_b = tab('B', 40)
        keep = {text_a, text_b}
        C.save(self.path, FP, {text_a: rows_a, text_b: rows_b}, keep_texts=keep)
        calls, patch = self.counted_loads()
        with patch:
            C.save(self.path, FP, {text_a: rows_a}, keep_texts=keep)       # B は本体の控えから落ちた
        self.assertEqual(calls, [])
        out = C.load_all(self.path, FP)[0]
        self.assertIn(text_b, out)                                          # ファイルの B は残っている
        self.assertEqual(len(out[text_b]), 40)

    def test_file_changed_by_someone_else_is_read(self):
        text_a, rows_a = tab('A', 40)
        text_b, rows_b = tab('B', 40)
        keep = {text_a, text_b}
        C.save(self.path, FP, {text_a: rows_a, text_b: rows_b}, keep_texts=keep)
        with open(self.path, 'a', encoding='utf-8') as f:
            f.write(' ')                                                    # 書いた後に変わった
        calls, patch = self.counted_loads()
        with patch:
            C.save(self.path, FP, {text_a: rows_a}, keep_texts=keep)
        self.assertEqual(calls, [1])

    def test_other_fingerprint_keeps_nothing(self):
        text_a, rows_a = tab('A', 40)
        text_b, rows_b = tab('B', 40)
        keep = {text_a, text_b}
        C.save(self.path, FP, {text_a: rows_a, text_b: rows_b}, keep_texts=keep)
        other = dict(FP, vocab=[4, 'abd'])
        C.save(self.path, other, {text_a: rows_a}, keep_texts=keep)
        self.assertNotIn(text_b, C.load_all(self.path, other)[0])

    def test_switch_off_reads_the_file_again(self):
        text_a, rows_a = tab('A', 40)
        keep = {text_a}
        C.save(self.path, FP, {text_a: rows_a}, keep_texts=keep)
        calls, patch = self.counted_loads()
        with patch, mock.patch.dict(os.environ, {'CN_ANALYSIS_SAVE_YIELD': '0'}):
            C.save(self.path, FP, {text_a: rows_a}, keep_texts=keep)
        self.assertEqual(calls, [1])


class MainThreadWaits(Base):
    """書き出し中に、本体の糸（ここではこの試験の糸）が 1ms ごとに起きられるか。最長の待ちを測る。"""

    def longest_wait(self):
        tabs = {}
        for k in range(8):
            text, rows = tab('T%d' % k, 2500)                              # 20000行・約9MB
            tabs[text] = rows
        keep = set(tabs)
        C.save(self.path, FP, tabs, keep_texts=keep)                       # 前のファイルがある形にする
        first = next(iter(tabs))
        tabs.pop(first)                                                    # 1つは本体の控えから落ちた
        done = threading.Event()
        worker = threading.Thread(target=lambda: (C.save(self.path, FP, tabs, keep_texts=keep), done.set()))
        longest = 0.0
        last = time.perf_counter()
        worker.start()
        while not done.is_set():
            time.sleep(0.001)
            now = time.perf_counter()
            longest = max(longest, now - last)
            last = now
        worker.join()
        self.assertIn(first, C.load_all(self.path, FP)[0])
        return longest

    def test_main_thread_is_not_held(self):
        # 前の形では 0.77秒（11-29 この PC・写し: 作った 9MB で dumps と load がそれぞれ1回で GIL を持ち続ける）
        self.assertLess(self.longest_wait(), 0.1)


if __name__ == '__main__':
    unittest.main()
