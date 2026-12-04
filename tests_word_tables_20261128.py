# -*- coding: utf-8 -*-
"""大きな語の表を、隣の圧縮データ（<名前>.tables.gz）から読む（2026-11-28 うにさん「語の表を圧縮データに移すのを対応する。
進めて。」・word_tables・CN_WORD_TABLES_DATA）。
・読み込み口の .py は今までと同じ名前を同じ型で出す（中身は置き換えた日に元の .py と型・並び・値とも同じことを
  tools_local\\word_tables_20261128\\build.py --check で確かめた。ここではデータと読み込み口がそろっていることを見る）
・データの形は版と表ごとの sha を頭に持つ。sha が合わない・壊れたデータは使わない（前の .py があればそちらを読み、
  無ければ ImportError。黙って空の表にしない）
・CN_WORD_TABLES_DATA=0 は前の .py（main_before の <名前>.py.20261128_tables）から読む
・同梱の名簿（bundle_manifest）にデータが載っている（EXE・写しに入る）。名詞索引の照合は seed_katakana のデータも見る
作り物の表と、本物のデータを読むだけ。窓は作らない。"""
import gzip
import os
import tempfile
import unittest
from unittest import mock

import word_tables as W

MODULES = {
    'seed_english': ('ENGLISH_WORDS', 'EXTRA_WORDS'),
    'ngram_yomi': ('TRIGRAMS',),
    'ngram_ja': ('TRIGRAMS',),
    'seed_english_names': ('PROPER_NAMES', 'SHORT_WORDS'),
    'seed_katakana': ('KATAKANA_WORDS', 'AMBIGUOUS_WORDS', 'COMMON_WORDS'),
}
SAMPLE = [('WORDS', ('b', 'a', '', 'b')), ('NAMES', frozenset({'x', 'y'})), ('COUNTS', {'ab': 3, 'aa': 0, 'c': -2}),
          ('EMPTY', ()), ('SIZE', 12), ('RATE', 0.001)]


class Format(unittest.TestCase):
    def test_round_trip_keeps_type_order_and_value(self):
        back = W.decode(W.encode('m', SAMPLE))
        for name, value in SAMPLE:
            self.assertIs(type(back[name]), type(value), name)
            self.assertEqual(back[name], value, name)
        self.assertEqual(list(back['COUNTS']), ['ab', 'aa', 'c'])          # 入れた順
        self.assertEqual(back['WORDS'], ('b', 'a', '', 'b'))               # 並びと重なりもそのまま

    def test_same_tables_same_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = os.path.join(d, 'a.gz'), os.path.join(d, 'b.gz')
            self.assertEqual(W.write(a, 'm', SAMPLE), W.write(b, 'm', SAMPLE))

    def test_broken_data_is_refused(self):
        raw = W.encode('m', SAMPLE)
        bad = raw.replace(b'ab\n', b'ac\n', 1)
        with self.assertRaises(ValueError):
            W.decode(bad)

    def test_words_with_line_breaks_cannot_be_written(self):
        with self.assertRaises(ValueError):
            W.encode('m', [('W', ('a\nb',))])


class Loading(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.data = os.path.join(self.d.name, 'fake.tables.gz')
        self.backup = os.path.join(self.d.name, 'fake.py.20261128_tables')
        W.write(self.data, 'fake', [('WORDS', ('new',))])
        open(self.backup, 'w', encoding='utf-8').write("WORDS = ('old',)\n")
        p1 = mock.patch.object(W, 'data_path', lambda m: self.data)
        p2 = mock.patch.object(W, 'backup_path', lambda m: self.backup)
        p1.start(); p2.start()
        self.addCleanup(p1.stop); self.addCleanup(p2.stop)

    def env(self, value):
        return mock.patch.dict(os.environ, {'CN_WORD_TABLES_DATA': value})

    def test_data_is_read(self):
        with self.env(''):
            self.assertEqual(W.load('fake', ('WORDS',)), {'WORDS': ('new',)})

    def test_switch_off_reads_the_previous_py(self):
        with self.env('0'):
            self.assertEqual(W.load('fake', ('WORDS',)), {'WORDS': ('old',)})

    def test_broken_data_falls_back_to_the_previous_py(self):
        with gzip.open(self.data, 'wb') as f:
            f.write(b'not a table\n')
        with self.env(''):
            self.assertEqual(W.load('fake', ('WORDS',)), {'WORDS': ('old',)})

    def test_broken_data_without_previous_py_is_an_error(self):
        with gzip.open(self.data, 'wb') as f:
            f.write(b'not a table\n')
        os.remove(self.backup)
        with self.env(''):
            with self.assertRaises(ImportError):
                W.load('fake', ('WORDS',))


class RealTables(unittest.TestCase):
    def test_modules_give_the_data_tables(self):
        import importlib
        for module, names in MODULES.items():
            mod = importlib.import_module(module)
            data = W.read(W.data_path(module))
            for name in names:
                self.assertIs(getattr(mod, name), getattr(mod, '_TABLES')[name], (module, name))
                self.assertEqual(getattr(mod, name), data[name], (module, name))
                self.assertGreater(len(getattr(mod, name)), 1000, (module, name))

    def test_thin_py_has_no_table_literal(self):
        here = os.path.dirname(os.path.abspath(W.__file__))
        for module in MODULES:
            size = os.path.getsize(os.path.join(here, module + '.py'))
            self.assertLess(size, 64 * 1024, module)

    def test_types_are_as_before(self):
        import seed_english, ngram_yomi, ngram_ja, seed_english_names, seed_katakana
        self.assertIsInstance(seed_english.ENGLISH_WORDS, tuple)
        self.assertIsInstance(seed_english.EXTRA_WORDS, tuple)
        self.assertIsInstance(ngram_yomi.TRIGRAMS, dict)
        self.assertIsInstance(ngram_ja.TRIGRAMS, dict)
        self.assertIsInstance(seed_english_names.PROPER_NAMES, frozenset)
        self.assertIsInstance(seed_katakana.KATAKANA_WORDS, tuple)
        self.assertGreater(ngram_yomi.next_count('かく', 'に')[0], 0)          # 表を使う関数もそのまま

    def test_bundled_and_watched(self):
        import bundle_manifest
        import public_nominal_cache
        for module in MODULES:
            self.assertIn(module + W.SUFFIX, bundle_manifest.NAMES)
        self.assertIn('seed_katakana' + W.SUFFIX, public_nominal_cache.RESOURCE_SHA256)
        self.assertTrue(W.available())


if __name__ == '__main__':
    unittest.main()
