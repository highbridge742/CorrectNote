# -*- coding: utf-8 -*-
"""今の IME の名前を2秒ごとに尋ねる所（romaji_ime.active_ime_name・本体の糸）で、型の名前（説明の字）は型ごとに一度だけ
Windows に尋ねる（2026-11-29・CN_IME_NAME_CACHE）。

11-29 04:38 のうにさんの記録（字なし）: この問い合わせで本体が 6.6秒止まった（04:08 にも 1.4秒。その間アプリの CPU は 0＝
Windows の返事待ち）。写しで1段ずつ測ると、遅くなるのはいつも最後の「型の説明の字」（TSF の
GetLanguageProfileDescription・レジストリを読む）だけ: ふだん 1.6ms・時々 120ms、ほかの試験を回している間は 318ms。
今の型（GetActiveProfile）は 0.1ms 以下で、遅くならなかった。
・今の型は今まで通り毎回尋ねる（IME を切り替えたら次の見回りで分かる）
・型の説明の字は、同じ型（clsid・言語・profile）なら覚えたものを使う（同じ型の説明は動かない＝答えは今と同じ）
・型が違えば今まで通り尋ねる・説明を尋ねられなかった（None）時は覚えない
CN_IME_NAME_CACHE=0 で前の形（毎回説明を尋ねる）。作り物の問い合わせ＋この PC の本物の問い合わせ1回。窓は作らない。"""
import os
import sys
import unittest
from unittest import mock

import romaji_ime as R


class Fake:
    def __init__(self):
        self.profile = ('clsid-A', 0x411, 'guid-A')
        self.names = {('clsid-A', 0x411, 'guid-A'): 'Microsoft IME', ('clsid-B', 0x411, 'guid-B'): 'Google 日本語入力'}
        self.described = []

    def active(self):
        return self.profile

    def describe(self, key):
        self.described.append(key)
        return self.names.get(key)


class NameCache(unittest.TestCase):
    def setUp(self):
        self.fake = Fake()
        p = mock.patch.dict(os.environ, {'CN_IME_NAME_CACHE': ''})
        p.start()
        self.addCleanup(p.stop)
        for name, value in (('_active_profile_key', self.fake.active), ('_profile_description', self.fake.describe)):
            q = mock.patch.object(R, name, value)
            q.start()
            self.addCleanup(q.stop)
        R._NAME_CACHE.clear()
        self.addCleanup(R._NAME_CACHE.clear)
        q = mock.patch.object(sys, 'platform', 'win32')
        q.start()
        self.addCleanup(q.stop)

    def test_same_profile_is_described_once(self):
        self.assertEqual([R.active_ime_name() for _ in range(5)], ['Microsoft IME'] * 5)
        self.assertEqual(len(self.fake.described), 1)

    def test_switching_profile_is_seen_at_once(self):
        self.assertEqual(R.active_ime_name(), 'Microsoft IME')
        self.fake.profile = ('clsid-B', 0x411, 'guid-B')
        self.assertEqual(R.active_ime_name(), 'Google 日本語入力')
        self.fake.profile = ('clsid-A', 0x411, 'guid-A')
        self.assertEqual(R.active_ime_name(), 'Microsoft IME')
        self.assertEqual(len(self.fake.described), 2)

    def test_not_an_ime_or_no_answer(self):
        self.fake.profile = None                        # キーボードの配列だけ・尋ねられない
        self.assertIsNone(R.active_ime_name())
        self.assertEqual(self.fake.described, [])
        self.fake.profile = ('clsid-C', 0x409, 'guid-C')    # 説明が取れない型は覚えない
        self.assertIsNone(R.active_ime_name())
        self.assertIsNone(R.active_ime_name())
        self.assertEqual(len(self.fake.described), 2)

    def test_switch_off_is_the_old_form(self):
        with mock.patch.dict(os.environ, {'CN_IME_NAME_CACHE': '0'}):
            for _ in range(3):
                R.active_ime_name()
        self.assertEqual(len(self.fake.described), 3)


@unittest.skipUnless(sys.platform == 'win32', 'Windows の TSF')
class RealAnswerIsTheSame(unittest.TestCase):
    def test_cached_name_equals_the_uncached_name(self):
        import ctypes
        ctypes.windll.ole32.CoInitializeEx(None, 2)
        R._NAME_CACHE.clear()
        with mock.patch.dict(os.environ, {'CN_IME_NAME_CACHE': '0'}):
            old = R.active_ime_name()
        with mock.patch.dict(os.environ, {'CN_IME_NAME_CACHE': ''}):
            first = R.active_ime_name()
            second = R.active_ime_name()
        R._NAME_CACHE.clear()
        self.assertEqual((first, second), (old, old))


if __name__ == '__main__':
    unittest.main()
