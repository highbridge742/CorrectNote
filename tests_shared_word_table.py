# -*- coding: utf-8 -*-
"""Public source readers share immutable contents without hiding file changes or failures."""
import gzip,tempfile,unittest
from pathlib import Path
import word_table as W


class SharedWordTableTests(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory();self.addCleanup(self.directory.cleanup)
        self.path=Path(self.directory.name)/'words.txt.gz';W._cached.cache_clear();self.addCleanup(W._cached.cache_clear)
    def write(self,text):
        with gzip.open(self.path,'wt',encoding='utf-8') as out:out.write(text)
    def test_marked_and_unmarked_entries_keep_their_distinct_roles(self):
        self.write('通常語\n*一般語\n\n通常語\n')
        wide,narrow=W.read_word_sets(self.path)
        self.assertEqual(wide,{'通常語','一般語'});self.assertEqual(narrow,{'一般語'})
        with self.assertRaises(AttributeError):wide.add('新しい語')
    def test_readers_of_the_same_resolved_file_share_the_content(self):
        self.write('*共有語\n')
        first=W.read_word_sets(self.path);second=W.read_word_sets(self.path.parent/'subdir'/'..'/self.path.name)
        self.assertIs(first,second)
    def test_replaced_public_file_does_not_reuse_its_previous_contents(self):
        self.write('以前の語\n');first=W.read_word_sets(self.path)
        self.write('新しい長い語\n別の語\n');second=W.read_word_sets(self.path)
        self.assertEqual(first[0],{'以前の語'});self.assertEqual(second[0],{'新しい長い語','別の語'})
    def test_missing_and_invalid_files_are_not_cached_as_valid_empty_tables(self):
        with self.assertRaises(FileNotFoundError):W.read_word_sets(self.path)
        self.path.write_bytes(b'invalid gzip')
        with self.assertRaises(gzip.BadGzipFile):W.read_word_sets(self.path)
        # 2026-11-26 中身で比べる形にした（前は集合そのものと比べた）。語の表は compact_tables の小さな形（CompactWords・
        # 2026-10-31 から・答えは同じ）で返ることがあり、その形は集合と == で比べられない。読み直した中身が同じことは見る
        self.write('*復旧語\n');self.assertEqual(set(W.read_word_sets(self.path)[0]),{'復旧語'})

    def test_identical_roles_share_one_immutable_set(self):
        self.write('*同じ語\n同じ語\n*別の語\n')
        wide,narrow=W.read_word_sets(self.path)
        self.assertIs(wide,narrow);self.assertEqual(wide,{'同じ語','別の語'})
    def test_unmarked_only_and_mixed_duplicate_entries_keep_their_roles(self):
        self.write('通常語\n');wide,narrow=W.read_word_sets(self.path)
        self.assertEqual(wide,{'通常語'});self.assertEqual(narrow,set())
        self.write('通常語\n*一般語\n一般語\n');wide,narrow=W.read_word_sets(self.path)
        self.assertEqual(wide,{'通常語','一般語'});self.assertEqual(narrow,{'一般語'})

class DerivedCompoundTableTests(unittest.TestCase):
    def setUp(self):
        import hashlib,json
        from unittest.mock import patch
        self.directory=tempfile.TemporaryDirectory();self.addCleanup(self.directory.cleanup)
        self.source=Path(self.directory.name)/'source.gz';self.index=Path(self.directory.name)/'index.gz'
        self.source.write_bytes(gzip.compress('漢\n字\n漢字\n'.encode('utf-8'),mtime=0))
        self.source_sha=hashlib.sha256(self.source.read_bytes()).hexdigest()
        self.saved={'schema':1,'source_sha256':self.source_sha,'left':{'漢':1},'right':{'字':1},'pairs':[['漢','字']]}
        self.write_payload(self.saved)
        patcher=patch.object(W,'_COMPOUND_SOURCE_SHA256',self.source_sha);patcher.start();self.addCleanup(patcher.stop)
    def write_payload(self,saved):
        import hashlib,json
        from unittest.mock import patch
        self.index.write_bytes(gzip.compress(json.dumps(saved,ensure_ascii=False).encode('utf-8'),mtime=0))
        patcher=patch.object(W,'_COMPOUND_INDEX_SHA256',hashlib.sha256(self.index.read_bytes()).hexdigest());patcher.start();self.addCleanup(patcher.stop)
    def test_exact_pinned_payload_preserves_counter_and_pair_types(self):
        # 2026-11-26 型の確かめだけを今の型にした（前は Counter・set）。複合語の表は compact_tables の小さな形（数は CompactCosts・
        # 組は CompactTuples）で返る（word_table.read_compound_tables）。中身（数と組）は前と同じに確かめる
        import compact_tables
        left,right,pairs=W.read_compound_tables(self.source,self.index)
        self.assertIs(type(left),compact_tables.CompactCosts);self.assertIs(type(right),compact_tables.CompactCosts)
        self.assertIs(type(pairs),compact_tables.CompactTuples)
        self.assertEqual((dict(left.items()),dict(right.items()),set(pairs)),({'漢':1},{'字':1},{('漢','字')}))
        self.assertEqual((left['漢'],right['字'],('漢','字') in pairs,('字','漢') in pairs),(1,1,True,False))
    def test_missing_corrupt_and_changed_source_reject_derived_values(self):
        self.assertIsNone(W.read_compound_tables(self.source,self.index.with_name('missing.gz')))
        packed=self.index.read_bytes();self.index.write_bytes(packed+b'changed')
        self.assertIsNone(W.read_compound_tables(self.source,self.index))
        self.index.write_bytes(packed);self.source.write_bytes(self.source.read_bytes()+b'changed')
        self.assertIsNone(W.read_compound_tables(self.source,self.index))
    def test_unknown_schema_and_missing_fields_do_not_become_valid_empty_counts(self):
        self.write_payload(dict(self.saved,schema=2))
        self.assertIsNone(W.read_compound_tables(self.source,self.index))
        saved=dict(self.saved);del saved['pairs'];self.write_payload(saved)
        self.assertIsNone(W.read_compound_tables(self.source,self.index))


if __name__=='__main__':unittest.main()