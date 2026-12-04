# -*- coding: utf-8 -*-
"""解析の控えを小さくする（2026-11-30 取りまとめ 22:21Z「3. 控えの大きさと読み書きの時間（行ごとに要らない項目を持っていないか）」・
analysis_cache・CN_CACHE_SLIM）。
写しの測り（225行）: 1行の診断（meta.diagnosis）が控えの 45%（どの行もほぼ同じ形）、補正後の字（c）は 225行すべて元の字（o）と同じ。
・補正後の字が元の字と同じ行は c を書かない（読む時は元の字）
・診断は1つのタブの中で同じものを1回だけ書き（そのタブの 'diag' の表）、行はその番号を持つ。読む時は元の診断に戻す
・読んだ答えは前の形と同じ（字・印・診断・行の名詞など全部）。前の形で書いたファイルも読める
・形が変わるので控えの版を上げる（前の版のアプリは読まずに捨てる）
CN_CACHE_SLIM=0 で前の形（c も診断も全部の行に書く・版も前のまま）。作り物の答えと一時フォルダ。"""
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

import analysis_cache as C

DIAG = {'version': 1, 'resource_status': {'dict': 'ok', 'janome': 'ok'}, 'judgement': 'complete',
        'coordinate_system': 'original', 'language_state': 'ja'}


def row(line, corrected=None, diag=DIAG):
    r = dict(original=line, corrected=corrected or line, changed=(corrected or line) != line, details=[], spans=[],
             unsure_spans=[], original_spans=[], odd_spans=[], odd_reasons=[], analysis_status='complete',
             diagnosis=json.loads(json.dumps(diag)), row_nouns=[['会議', 'かいぎ']])
    return r


class Slim(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix='cn-slim-')
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.path = os.path.join(self.dir, 'analysis_cache.json')
        self.lines = ['会議の資料です', 'かいぎのしりょう', '明日の予定']
        self.text = '\n'.join(self.lines)
        other = dict(DIAG, judgement='incomplete-but-kept')
        self.results = [row(self.lines[0]), row(self.lines[1], '会議の資料'), row(self.lines[2], diag=other)]

    def fp(self):
        return {'cache_version': C.cache_version(), 'x': 1}

    def roundtrip(self):
        self.assertTrue(C.save(self.path, self.fp(), {self.text: self.results}))
        got = C.load(self.path, self.fp())
        return got[self.text]

    def strip(self, rows):
        return [{k: v for k, v in r.items() if k != '_from_file'} for r in rows]

    def test_same_answers_and_smaller(self):
        with mock.patch.dict(os.environ, {'CN_CACHE_SLIM': '0'}):
            old = self.strip(self.roundtrip())
            old_size = os.path.getsize(self.path)
        with mock.patch.dict(os.environ, {'CN_CACHE_SLIM': ''}):
            new = self.strip(self.roundtrip())
            new_size = os.path.getsize(self.path)
            data = json.load(open(self.path, encoding='utf-8'))
        self.assertEqual(new, old)
        self.assertEqual(new[1]['corrected'], '会議の資料')
        self.assertEqual(new[2]['diagnosis']['judgement'], 'incomplete-but-kept')
        self.assertLess(new_size, old_size)
        rows = data['tabs'][0]['results']
        self.assertNotIn('c', rows[0])                                   # 元の字と同じ
        self.assertIn('c', rows[1])
        self.assertEqual(len(data['tabs'][0]['diag']), 2)                # 違う診断は2つ

    def test_old_file_is_still_read(self):
        with mock.patch.dict(os.environ, {'CN_CACHE_SLIM': '0'}):
            self.assertTrue(C.save(self.path, self.fp(), {self.text: self.results}))
            fp = self.fp()
        with mock.patch.dict(os.environ, {'CN_CACHE_SLIM': ''}):
            got = C.load(self.path, fp)                                   # 指紋が同じなら前の形の行も読める
        self.assertEqual(self.strip(got[self.text])[1]['corrected'], '会議の資料')

    def test_version_moves_with_the_switch(self):
        with mock.patch.dict(os.environ, {'CN_CACHE_SLIM': '0'}):
            old = C.cache_version()
        with mock.patch.dict(os.environ, {'CN_CACHE_SLIM': ''}):
            new = C.cache_version()
        self.assertNotEqual(old, new)
        self.assertEqual(old, C.CACHE_VERSION)

    def test_partial_tab(self):
        with mock.patch.dict(os.environ, {'CN_CACHE_SLIM': ''}):
            part = [self.results[0], None, self.results[2]]
            self.assertTrue(C.save(self.path, self.fp(), {}, partial={self.text: part}))
            out, partial = C.load_all(self.path, self.fp())
        got = self.strip([r for r in partial[self.text] if r is not None])
        self.assertEqual(got[0]['diagnosis'], DIAG)
        self.assertEqual(got[1]['diagnosis']['judgement'], 'incomplete-but-kept')


if __name__ == '__main__':
    unittest.main()
