# -*- coding: utf-8 -*-
"""設定・セッション・単語帳の JSON が読めない時に、上書きで消さない（2026-11-25 09:49Z うにさん「そうしてください」・json_keep）。
・壊れている・空・途中で切れた・UTF-8 でない・形が違う → 元のファイルを <名前>.broken-YYYYMMDD-HHMMSS<拡張子> に残す
  （在れば番号を足す・決して上書きしない・1回の起動で1回・同じ中身は1つだけ）（CN_KEEP_BROKEN_JSON）
・BOM 付きの UTF-8 も読む。書くのは BOM 無し（CN_READ_JSON_BOM）
・=0 で前の形
一時フォルダの作り物のファイルだけ（本物の settings.json などは開かない）。"""
import glob
import json
import os
import shutil
import tempfile
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import json_keep as JK

BROKEN = {'broken': b'{"a": 1,, }', 'empty': b'', 'truncated': b'{"version": 3, "tabs": [{"text": "ab',
          'not_utf8': b'{"a": "\xff\xfe"}', 'wrong_shape': b'[1, 2, 3]'}


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix='cn-json-keep-')
        self.addCleanup(shutil.rmtree, self.dir, True)
        JK._kept.clear()
        self.addCleanup(JK._kept.clear)

    def write(self, name, data):
        p = os.path.join(self.dir, name)
        with open(p, 'wb') as f:
            f.write(data)
        return p

    def kept(self, stem):
        return sorted(glob.glob(os.path.join(self.dir, stem + '.broken-*.json')))


class Read(Base):
    def test_broken_files_are_kept_before_anything_else(self):
        for kind, data in BROKEN.items():
            with self.subTest(kind=kind):
                JK._kept.clear()
                p = self.write(kind + '.json', data)
                self.assertEqual(JK.read(p), (None, 'broken'))
                copies = self.kept(kind)
                self.assertEqual(len(copies), 1)
                with open(copies[0], 'rb') as f:
                    self.assertEqual(f.read(), data)                                     # 中身はそのまま
                with open(p, 'rb') as f:
                    self.assertEqual(f.read(), data)                                     # 元は消さない・変えない
                self.assertRegex(os.path.basename(copies[0]), r'^%s\.broken-\d{8}-\d{6}(-\d+)?\.json$' % kind)

    def test_once_per_start_and_never_overwrites(self):
        p = self.write('settings.json', b'{oops')
        JK.read(p)
        JK.read(p)
        self.assertEqual(len(self.kept('settings')), 1)                                # 1回の起動で1回
        JK._kept.clear()
        JK.read(p)
        self.assertEqual(len(self.kept('settings')), 1)                                # 同じ中身は1つ（別のプロセスも）
        JK._kept.clear()
        self.write('settings.json', b'{oops 2')
        first = self.kept('settings')[0]
        with mock.patch.object(JK.time, 'strftime', lambda fmt, t=None: os.path.basename(first)[16:31]):
            JK.read(p)
        copies = self.kept('settings')
        self.assertEqual(len(copies), 2)                                               # 同じ時刻: 番号を足す
        self.assertTrue(copies[1].endswith('-2.json') or copies[0].endswith('-2.json'))
        with open(first, 'rb') as f:
            self.assertEqual(f.read(), b'{oops')                                        # 前に残した物は上書きしない

    def test_bom_and_missing(self):
        p = self.write('bom.json', b'\xef\xbb\xbf' + json.dumps({'a': 'あ'}, ensure_ascii=False).encode('utf-8'))
        self.assertEqual(JK.read(p), ({'a': 'あ'}, 'ok'))
        self.assertEqual(self.kept('bom'), [])
        self.assertEqual(JK.read(os.path.join(self.dir, 'none.json')), (None, 'missing'))
        with mock.patch.dict(os.environ, {'CN_READ_JSON_BOM': '0'}):
            self.assertEqual(JK.read(p)[1], 'broken')                                    # 前の形: BOM 付きは読めない

    def test_switch_off_keeps_nothing(self):
        p = self.write('x.json', b'{bad')
        with mock.patch.dict(os.environ, {'CN_KEEP_BROKEN_JSON': '0'}):
            self.assertEqual(JK.read(p), (None, 'broken'))
        self.assertEqual(self.kept('x'), [])


class Owners(Base):
    def test_settings(self):
        import settings
        p = self.write('settings.json', b'{"theme": "dark",')
        s = settings.Settings(p)
        s.load()
        self.assertEqual(len(self.kept('settings')), 1)
        s.save()                                                                        # 次の保存で上書きしても
        with open(self.kept('settings')[0], 'rb') as f:
            self.assertEqual(f.read(), b'{"theme": "dark",')                            # 元の中身は残っている
        with open(p, 'rb') as f:
            self.assertFalse(f.read().startswith(b'\xef\xbb\xbf'))                       # 書くのは BOM 無し
        bom = self.write('settings2.json', b'\xef\xbb\xbf' + json.dumps({'theme': 'dark'}).encode('utf-8'))
        s2 = settings.Settings(bom)
        s2.load()
        self.assertEqual(s2.get('theme'), 'dark')                                       # BOM 付きも読む

    def test_session(self):
        import session
        p = self.write('session.json', b'{"version": %d, "tabs": [{"text": "abc"' % session.SESSION_VERSION)
        store = session.SessionStore(p)
        self.assertFalse(store.load())
        self.assertEqual(len(self.kept('session')), 1)
        good = {'version': session.SESSION_VERSION, 'active': 0, 'tabs': [{'text': 'abc'}]}
        bom = self.write('session2.json', b'\xef\xbb\xbf' + json.dumps(good).encode('utf-8'))
        store2 = session.SessionStore(bom)
        self.assertTrue(store2.load())
        self.assertEqual(store2.tabs[0]['text'], 'abc')
        listed = self.write('session3.json', b'[]')
        self.assertFalse(session.SessionStore(listed).load())                           # 形が違っても落ちない
        self.assertEqual(len(self.kept('session3')), 1)

    def test_word_book(self):
        import word_book
        p = self.write('word_book.json', b'{"version": 2, "sets": [["a"')
        book = word_book.WordBook(NS(status=NS(config=lambda **k: None)), p, {}, 300)
        self.assertEqual(book.sets, [[], [], [], []])
        self.assertEqual(len(self.kept('word_book')), 1)
        good = {'version': 2, 'sets': [['あ'], [], [], []], 'active_set': 0}
        bom = self.write('wb2.json', b'\xef\xbb\xbf' + json.dumps(good, ensure_ascii=False).encode('utf-8'))
        self.assertEqual(word_book.WordBook(NS(status=NS(config=lambda **k: None)), bom, {}, 300).sets[0], ['あ'])
        missing = word_book.WordBook(NS(), os.path.join(self.dir, 'none.json'), {}, 300)
        self.assertEqual(missing.sets, [[], [], [], []])                                # 無い時は今まで通り


if __name__ == '__main__':
    unittest.main()
