# -*- coding: utf-8 -*-
"""壊れた・版違いの控え（pickle・写像）を読んだ時に、落ちずに作り直しの道へ進むか（2026-11-25 コーディネーターの依頼・
補正担当の判断で読み込みの作りは今のまま）。指紋のファイルは変えず、読み込む所を作り物のフォルダで叩く。
・compact_tables._pickled（cn_*.cache.pickle）: 壊れた・途中で切れた・版違い → 作り直す（build）。写像も同じ
・mapped_tables.read: 途中で切れた・別のバイト・頭の印が違う → (False, None)
・reading_lattice._load_compact・synonyms._load_compact・dict_index の詰めた控え: 壊れた・版違い → 使わない（None／False）
・janome_import の janome_entries: 壊れた・版違い → 例外を出さず、読めない組はモジュールから読む
全部の控えを本物の補正まで通して確かめた道具は tools_local/pickle_corrupt_probe.py（重いので試験にはしない）。
確かめた限界（試験にはしない・報告済み）: 写像（.mapped）の中身の所（頭の後ろ）だけが壊れると、読めてしまい、壊れた値をそのまま使う。"""
import gzip
import os
import pickle
import random
import shutil
import tempfile
import unittest
from unittest import mock

import compact_tables
import mapped_tables

RNG = random.Random(20261125)


def damage(path, how):
    data = open(path, 'rb').read()
    if how == 'trunc':
        data = data[:max(1, len(data) // 2)]
    elif how == 'flip':
        at = len(data) // 2
        data = data[:at] + bytes(RNG.randrange(256) for _ in range(min(64, len(data) - at))) + data[at + 64:]
    elif how == 'random':
        data = bytes(RNG.randrange(256) for _ in range(len(data)))
    elif how == 'empty':
        data = b''
    with open(path, 'wb') as f:
        f.write(data)


class Folder(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix='cn-pk-test-')
        self.addCleanup(shutil.rmtree, self.dir, True)

    def path(self, name):
        return os.path.join(self.dir, name)


class Pickled(Folder):
    def run_pickled(self, stamp, value):
        built = []

        def build():
            built.append(1)
            return value
        with mock.patch.object(compact_tables, '_pickle_folder', lambda: self.dir):
            got = compact_tables._pickled('cn_test.cache.pickle', stamp, build)
        return got, len(built)

    def test_broken_or_old_kept_files_are_rebuilt(self):
        value = {'a': [1, 2, 3], 'b': 'かな' * 50}
        for mapped in ('1', '0'):
            for how in ('trunc', 'flip', 'random', 'empty', 'stamp'):
                with self.subTest(mapped=mapped, how=how), mock.patch.dict(os.environ, {mapped_tables.ENV: mapped}):
                    for name in os.listdir(self.dir):
                        os.remove(self.path(name))
                    self.assertEqual(self.run_pickled(('v', 1), value), (value, 1))       # 初めは作る
                    self.assertEqual(self.run_pickled(('v', 1), value), (value, 0))       # 次は控えから
                    if how == 'stamp':
                        got = self.run_pickled(('v', 2), value)                          # 版が変わった
                    else:
                        for name in os.listdir(self.dir):
                            damage(self.path(name), how)
                        got = self.run_pickled(('v', 1), value)
                    self.assertEqual(got[0], value)
                    if how in ('trunc', 'random', 'empty', 'stamp'):
                        self.assertEqual(got[1], 1)                                       # 読まずに作り直した
                    self.assertEqual(self.run_pickled(('v', 2) if how == 'stamp' else ('v', 1), value)[0], value)


class Mapped(Folder):
    def test_broken_heads_are_refused(self):
        p = self.path('t.mapped')
        for how in ('trunc', 'random', 'empty'):
            with self.subTest(how=how):
                self.assertTrue(mapped_tables.write(p, ('s',), {'x': 'あ' * 4000}))
                damage(p, how)
                self.assertEqual(mapped_tables.read(p, ('s',)), (False, None))
        self.assertTrue(mapped_tables.write(p, ('s',), {'x': 1}))
        self.assertEqual(mapped_tables.read(p, ('other',)), (False, None))                # 版違い

    def test_only_table_classes_are_unpickled(self):
        import io
        evil = pickle.dumps((('s',), os.getcwd), protocol=4)                             # 表でない物（関数）
        reader = mapped_tables._Reader(io.BytesIO(evil), None, 0)
        with self.assertRaises(pickle.UnpicklingError):
            reader.load()


class GzLoaders(Folder):
    def write_gz(self, name, obj):
        with gzip.open(self.path(name), 'wb') as f:
            pickle.dump(obj, f, protocol=4)
        return self.path(name)

    def test_reading_lattice_compact(self):
        import reading_lattice
        stamp = (reading_lattice.TABLE_VERSION, 'janome-x')
        for how in ('trunc', 'flip', 'random', 'empty'):
            with self.subTest(how=how):
                p = self.write_gz('lattice.gz', (stamp + ('compact', reading_lattice.COMPACT_VERSION), {'table': None}))
                damage(p, how)
                self.assertIsNone(reading_lattice._load_compact(p, stamp))
        p = self.write_gz('lattice.gz', (('old',), {}))
        self.assertIsNone(reading_lattice._load_compact(p, stamp))                       # 版違い

    def test_synonyms_compact(self):
        import synonyms
        table = self.write_gz('table.json.gz', {'words': {}, 'groups': {}})
        for how in ('trunc', 'flip', 'random', 'empty', 'stamp'):
            with self.subTest(how=how):
                cache = self.write_gz('syn.gz', (('bogus',) if how == 'stamp' else synonyms._table_stamp(table), {}))
                if how != 'stamp':
                    damage(cache, how)
                with mock.patch.object(synonyms, '_compact_cache_path', lambda: cache):
                    self.assertIsNone(synonyms._load_compact(table))

    def test_dict_index_compact(self):
        import dict_index
        src = self.path('dict_index.json')
        with open(src, 'w', encoding='utf-8') as f:
            f.write('{}')
        di = dict_index.DictIndex(src)
        with open(di._compact_path(), 'wb') as f:
            pickle.dump((di._compact_stamp(), ()), f, protocol=4)
        for how in ('trunc', 'flip', 'random', 'empty'):
            with self.subTest(how=how), mock.patch.object(di, '_load_mapped_cache', lambda: False):
                damage(di._compact_path(), how)
                self.assertFalse(di._load_compact_cache())
        with open(di._compact_path(), 'wb') as f:
            pickle.dump((('old',), ()), f, protocol=4)
        with mock.patch.object(di, '_load_mapped_cache', lambda: False):
            self.assertFalse(di._load_compact_cache())                                    # 版違い

    def test_janome_entries(self):
        import janome_import
        parts = [[('語%d' % i, '名詞', 'ご', i)] for i in range(10)]
        cache = self.path('janome_entries.pickle.gz')

        def write(stamp):
            with gzip.open(cache, 'wb') as f:
                pickle.dump(stamp, f, protocol=4)
                for p in parts:
                    pickle.dump(p, f, protocol=4)
        for how in ('trunc', 'flip', 'random', 'empty', 'stamp'):
            with self.subTest(how=how), \
                    mock.patch.object(janome_import, '_entries_cache_path', lambda: cache), \
                    mock.patch.object(janome_import, '_read_part', lambda i, check: parts[i]):
                write(('bogus',) if how == 'stamp' else janome_import._entries_stamp())
                if how != 'stamp':
                    damage(cache, how)
                got = list(janome_import._entry_parts(lambda: None))
                self.assertEqual(len(got), 10)                                             # 落ちずに10組そろう
                self.assertEqual(got[-1], parts[-1])


if __name__ == '__main__':
    unittest.main()
