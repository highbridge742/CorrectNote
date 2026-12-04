# -*- coding: utf-8 -*-
"""答えの診断（diagnosis）・探した記録（search_reports）を、同じ中身なら行どうしで1つの物にまとめて持つ（2026-12-01 取りまとめ
「本体の私用メモリの増えの原因を探して直す」・案A・result_intern・CN_RESULT_INTERN）。
写しの session（メモリ「高」）: 裏のタブの答えの控えは1行あたり約22KB。診断が約2KB・探した記録が約1.5KB で、どの行もほぼ同じ中身。
・子から届いた答え（analysis_context.completed）と、解析の控えから戻した答え（analysis_cache._unpack）の両方で、同じ中身の物を
  1つにする（中身は変えない・本体はこの2つを読むだけで書き換えない）
・まとめる表は上限あり（INTERN_LIMIT・超えたら空にする）
CN_RESULT_INTERN=0 で前の形（行ごとに別の物）。"""
import os
import unittest
from unittest import mock

import result_intern as R


def result(i):
    return dict(original='行%d' % i, corrected='行%d' % i,
                diagnosis={'version': 1, 'judgement': 'complete', 'resource_status': {'dict': 'ok'}},
                search_reports=[['stage', 0], ['other', 1]])


class Intern(unittest.TestCase):
    def setUp(self):
        R.forget()

    def test_same_content_becomes_one_object(self):
        with mock.patch.dict(os.environ, {'CN_RESULT_INTERN': ''}):
            a, b = R.intern(result(1)), R.intern(result(2))
        self.assertIs(a['diagnosis'], b['diagnosis'])
        self.assertIs(a['search_reports'], b['search_reports'])
        self.assertEqual(a['diagnosis'], result(0)['diagnosis'])         # 中身は同じ
        self.assertEqual(a['original'], '行1')

    def test_different_content_stays_apart(self):
        with mock.patch.dict(os.environ, {'CN_RESULT_INTERN': ''}):
            other = result(3)
            other['diagnosis'] = dict(other['diagnosis'], judgement='incomplete')
            a, b = R.intern(result(1)), R.intern(other)
        self.assertIsNot(a['diagnosis'], b['diagnosis'])
        self.assertEqual(b['diagnosis']['judgement'], 'incomplete')

    def test_bounded(self):
        with mock.patch.dict(os.environ, {'CN_RESULT_INTERN': ''}):
            for i in range(R.INTERN_LIMIT + 50):
                r = result(i)
                r['diagnosis'] = dict(r['diagnosis'], n=i)
                R.intern(r)
        self.assertLessEqual(len(R._TABLE), R.INTERN_LIMIT)

    def test_completed_and_unpack_use_it(self):
        import analysis_context, analysis_cache
        with mock.patch.dict(os.environ, {'CN_RESULT_INTERN': ''}):
            a = analysis_context.completed(dict(result=result(1)))
            b = analysis_context.completed(dict(result=result(2)))
            self.assertIs(a['diagnosis'], b['diagnosis'])
            packed = analysis_cache._pack(result(5))
            c = analysis_cache._unpack(packed)
            self.assertIs(c['diagnosis'], a['diagnosis'])

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_RESULT_INTERN': '0'}):
            a, b = R.intern(result(1)), R.intern(result(2))
        self.assertIsNot(a['diagnosis'], b['diagnosis'])


if __name__ == '__main__':
    unittest.main()
