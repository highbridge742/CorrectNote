# -*- coding: utf-8 -*-
"""控えの pickle は「読んでよい種類だけ」を通す（2026-11-27・10-31 の外部分析の残り・safe_pickle.py）。
・悪い控え（os.system を呼ぶ __reduce__ を持つ物）を、reading_lattice・compact_tables._pickled・dict_index・synonyms・
  mapped_tables の5か所に置いても、読み込みは拒まれ、命令は実行されず（印のファイルができない）、作り直しの道に入る
・mapped_tables は builtins を丸ごと許していた（eval・getattr が通った）→ 入れ物の型だけ
・正しい控え（compact_tables の詰めた形・array・dict/list/tuple/set）は今までと同じ中身で読める
・CN_SAFE_PICKLE=0 で前の形（この試験では、前の形なら命令が実行されることも確かめる＝直す前は落ちる試験）
命令は TEMP の作業フォルダに空のファイルを作るだけ（無害）。"""
import gzip
import io
import os
import pickle
import shutil
import tempfile
import unittest
from array import array
from unittest import mock

import compact_tables
import mapped_tables
import safe_pickle


class _Evil:
    def __init__(self, mark):
        self.mark = mark

    def __reduce__(self):
        return (os.system, ('type nul > "%s"' % self.mark,))


class _Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix='cn-safe-pk-')
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.mark = os.path.join(self.dir, 'ran.txt')
        env = mock.patch.dict(os.environ, {safe_pickle.SAFE_PICKLE_ENV: '1'})
        env.start()
        self.addCleanup(env.stop)

    def path(self, name):
        return os.path.join(self.dir, name)

    def evil(self, *head):
        return head + (_Evil(self.mark),)

    def assertNotRan(self):
        self.assertFalse(os.path.exists(self.mark), '控えの中の命令が実行された')


class Loader(_Base):
    def test_evil_is_refused(self):
        data = pickle.dumps(self.evil('s'), protocol=4)
        with self.assertRaises(pickle.UnpicklingError):
            safe_pickle.load(io.BytesIO(data))
        self.assertNotRan()

    def test_old_form_switch_runs_it(self):
        # 前の形（直す前と同じ pickle.load）では命令が実行されてしまう＝この試験は直す前の形で落ちる
        data = pickle.dumps(self.evil('s'), protocol=4)
        with mock.patch.dict(os.environ, {safe_pickle.SAFE_PICKLE_ENV: '0'}):
            safe_pickle.load(io.BytesIO(data))
        self.assertTrue(os.path.exists(self.mark))

    def test_other_dangerous_globals(self):
        for module, name in (('builtins', 'eval'), ('builtins', 'exec'), ('builtins', 'getattr'),
                             ('builtins', '__import__'), ('os', 'system'), ('nt', 'system'),
                             ('subprocess', 'Popen'), ('copyreg', '_reconstructor'), ('compact_tables', 'os')):
            with self.subTest(name='%s.%s' % (module, name)):
                data = b'\x80\x04c' + ('%s\n%s\n' % (module, name)).encode() + b'.'
                with self.assertRaises(pickle.UnpicklingError):
                    safe_pickle.load(io.BytesIO(data))

    def test_tables_read_the_same(self):
        words = compact_tables.CompactWords.of({'かな', 'カナ', '仮名', 'abc'})
        lattice_like = {'あ': [('亜', 1, 2, 3)], 'い': [('胃', 4, 5, 6)]}
        value = {'w': words, 'a': array('i', [1, 2, 3]), 'l': lattice_like, 's': {1, 2}, 'f': frozenset('ab'),
                 'b': bytearray(b'xy'), 't': ('x', 1.5, None, True), 'r': range(3)}
        data = pickle.dumps((('v',), value), protocol=4)
        got = safe_pickle.load(io.BytesIO(data))
        plain = pickle.loads(data)
        self.assertEqual(got[1]['w']._keys._blob, plain[1]['w']._keys._blob)
        for key in ('a', 'l', 's', 'f', 'b', 't', 'r'):
            self.assertEqual(got[1][key], plain[1][key])


class Callers(_Base):
    def test_reading_lattice(self):
        import reading_lattice
        stamp = (reading_lattice.TABLE_VERSION, 'janome-x')
        p = self.path('lattice.gz')
        with gzip.open(p, 'wb') as f:
            pickle.dump(self.evil(stamp + ('compact', reading_lattice.COMPACT_VERSION)), f, protocol=4)
        self.assertIsNone(reading_lattice._load_compact(p, stamp))
        self.assertNotRan()

    def test_compact_tables_pickled_rebuilds(self):
        built = []

        def build():
            built.append(1)
            return {'k': 'v'}
        with mock.patch.object(compact_tables, '_pickle_folder', lambda: self.dir), \
                mock.patch.dict(os.environ, {mapped_tables.ENV: '0'}):
            full = (compact_tables._PICKLE_FORMAT, compact_tables._shape(), 'v', 1)
            with open(self.path('cn_test.cache.pickle'), 'wb') as f:
                pickle.dump((full, _Evil(self.mark)), f, protocol=4)
            got = compact_tables._pickled('cn_test.cache.pickle', ('v', 1), build)
            self.assertEqual((got, len(built)), ({'k': 'v'}, 1))   # 読まずに作り直した
            self.assertNotRan()
            self.assertEqual(compact_tables._pickled('cn_test.cache.pickle', ('v', 1), build), {'k': 'v'})
            self.assertEqual(len(built), 1)                        # 作り直した控えは次から読める

    def test_dict_index(self):
        import dict_index
        src = self.path('dict_index.json')
        with open(src, 'w', encoding='utf-8') as f:
            f.write('{}')
        di = dict_index.DictIndex(src)
        with open(di._compact_path(), 'wb') as f:
            pickle.dump((di._compact_stamp(), (_Evil(self.mark),)), f, protocol=4)
        with mock.patch.object(di, '_load_mapped_cache', lambda: False):
            self.assertFalse(di._load_compact_cache())
        self.assertNotRan()

    def test_synonyms(self):
        import synonyms
        table = self.path('table.json.gz')
        with gzip.open(table, 'wb') as f:
            f.write(b'{}')
        cache = self.path('syn.gz')
        with gzip.open(cache, 'wb') as f:
            pickle.dump((synonyms._table_stamp(table), _Evil(self.mark)), f, protocol=4)
        with mock.patch.object(synonyms, '_compact_cache_path', lambda: cache), \
                mock.patch.object(compact_tables, 'enabled', lambda: True):
            self.assertIsNone(synonyms._load_compact(table))
        self.assertNotRan()

    def test_mapped_tables(self):
        evil = pickle.dumps(self.evil(('s',)), protocol=4)
        with self.assertRaises(pickle.UnpicklingError):
            mapped_tables._Reader(io.BytesIO(evil), None, 0).load()
        self.assertNotRan()
        # builtins も丸ごとは通さない（前は eval・getattr が通った）
        for name in ('eval', 'getattr', '__import__'):
            with self.subTest(name=name):
                data = b'\x80\x04cbuiltins\n' + name.encode() + b'\n.'
                with self.assertRaises(pickle.UnpicklingError):
                    mapped_tables._Reader(io.BytesIO(data), None, 0).load()
        # 正しい写像の控えは読める
        p = self.path('t.mapped')
        value = {'w': compact_tables.CompactWords.of({'かな', '仮名'}), 'l': [1, (2, 3)]}
        self.assertTrue(mapped_tables.write(p, ('s',), value))
        ok, got = mapped_tables.read(p, ('s',))
        self.assertTrue(ok)
        self.assertEqual(sorted(got['w']), sorted(value['w']))
        self.assertEqual(got['l'], [1, (2, 3)])
        del got


if __name__ == '__main__':
    unittest.main()
