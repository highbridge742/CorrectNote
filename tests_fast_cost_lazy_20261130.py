# -*- coding: utf-8 -*-
"""本体の path_cost の速い版への差し替えを、初めて使う時まで遅らせる（2026-11-30 うにさん 23:45Z カード「作り替える」＝本体が
形態素の表を読まない形・app・CN_FAST_COST_LAZY）。
・import app の時は janome の Tokenizer に触らない（差し替えの下ごしらえが辞書を読んでいた）
・初めて morphology.path_cost を呼んだ時に差し替え、答えは前と同じ（元の path_cost と同じ値）
・子（analysis_worker.Runtime）が差し替える時は、本体の口を外してから包む（口と速い版が呼び合わない・500字を超える行も答える）
CN_FAST_COST_LAZY=0 で前の形（import の時に差し替える）。別のプロセスで import app する。"""
import json
import os
import subprocess
import sys
import unittest

CHILD = r'''
import json, os, sys
sys.path.insert(0, os.getcwd())
import morphology
touched = []
real = morphology._TOKENIZER
class Spy:
    MAX_CHUNK_SIZE = type(real).MAX_CHUNK_SIZE
    CHUNK_SIZE = type(real).CHUNK_SIZE
    def __getattr__(self, name):
        touched.append(name)
        return getattr(real, name)
morphology._TOKENIZER = Spy()
import app
at_import = list(touched)
morphology._TOKENIZER = real
lazy = bool(getattr(morphology.path_cost, '_lazy_fast', False))
lines = ['今日は会議の資料を確認します。', 'あいうえおかきくけこ', '長い' * 300]
got = [morphology.path_cost(l) for l in lines]
fast = bool(getattr(morphology.path_cost, '_fast', False))
again = [morphology.path_cost(l) for l in lines]
plain = [getattr(morphology.path_cost, '__wrapped__', morphology.path_cost)(l) for l in lines]
print('JSON' + json.dumps(dict(at_import=at_import, lazy=lazy, fast=fast, got=got, again=again, plain=plain)))
'''

CHILD_RUNTIME = r'''
import json, os, sys
sys.path.insert(0, os.getcwd())
import app, morphology, analysis_worker
assert getattr(morphology.path_cost, '_lazy_fast', False) or os.environ.get('CN_FAST_COST_LAZY') == '0'
analysis_worker._fast_path_cost()
long_line = '長い' * 300
print('JSON' + json.dumps(dict(fast=bool(getattr(morphology.path_cost, '_fast', False)),
                               long=morphology.path_cost(long_line), short=morphology.path_cost('会議の資料'))))
'''


def run(code, env=None):
    e = dict(os.environ)
    e.update(env or {})
    p = subprocess.run([sys.executable, '-X', 'utf8', '-c', code], capture_output=True, text=True, encoding='utf-8', env=e)
    got = [l for l in p.stdout.splitlines() if l.startswith('JSON')]
    assert got, p.stderr[-2000:]
    return json.loads(got[-1][4:])


class Lazy(unittest.TestCase):
    def test_import_does_not_touch_the_tokenizer(self):
        got = run(CHILD, {'CN_FAST_COST_LAZY': ''})
        self.assertEqual(got['at_import'], [])
        self.assertTrue(got['lazy'])
        self.assertTrue(got['fast'])                         # 初めて使った時に差し替わった
        self.assertEqual(got['got'], got['plain'])           # 答えは元の path_cost と同じ
        self.assertEqual(got['again'], got['plain'])

    def test_switch_off_installs_at_import(self):
        got = run(CHILD, {'CN_FAST_COST_LAZY': '0'})
        self.assertTrue(got['at_import'])                    # 前の形: import の時に辞書に触る
        self.assertEqual(got['got'], got['plain'])

    def test_child_runtime_unwraps_the_shim(self):
        got = run(CHILD_RUNTIME, {'CN_FAST_COST_LAZY': ''})
        self.assertTrue(got['fast'])
        self.assertIsNotNone(got['short'])
        off = run(CHILD_RUNTIME, {'CN_FAST_COST_LAZY': '0'})
        self.assertEqual((got['long'], got['short']), (off['long'], off['short']))


if __name__ == '__main__':
    unittest.main()
