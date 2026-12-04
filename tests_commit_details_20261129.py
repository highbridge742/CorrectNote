# -*- coding: utf-8 -*-
"""確定の記録に「どの修飾キー（Ctrl・Alt・Win）と、どのキーか」と「確定した時刻」を足す（2026-11-29 06:50Z うにさん「確定の
記録に、打ったときの条件を残す　記録に「どの入力方式・配列で打ったか」「Ctrl などを押していたか」「いつ確定したか」が無い」・
取りまとめ 06:54Z・stroke_keys・input_record・CN_COMMIT_DETAILS）。
・Ctrl・Alt・Win と一緒に押して打鍵の記録から外したキーを、修飾キーの名前の組とキーの名前で、確定の打鍵の1つ目に付ける
  （modified_keys = ((('Ctrl',), 's'), ...)）。前からの外した数（modified）はそのまま
・確定した時刻（確定の知らせが届いた時刻・打鍵の時刻と同じ perf_counter の ms）を、確定の打鍵の1つ目に付ける（committed_ms）。
  知らせの時刻が分からない時は、打鍵を確定に渡した時刻
・どちらもメモリの中の確定の記録だけ（ファイルには書かない・子のプロセスへはただの組で渡る＝補正の答えは前と同じ）
・input_record.conditions が返す
CN_COMMIT_DETAILS=0 で前の形（付けない）。キーは送らない（作り物の押し）。"""
import os
import pickle
import time
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import input_record
import stroke_keys


class Details(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_COMMIT_DETAILS': '', 'CN_COMMIT_CONDITIONS': ''})
        p.start()
        self.addCleanup(p.stop)
        self.s = stroke_keys.Strokes()

    def ev(self, code, state=0):
        return NS(keycode=code, state=state)

    def tap(self, code, state=0):
        self.s._press(self.ev(code, state))
        self.s._release(self.ev(code, state))

    def test_modifier_and_key_and_time(self):
        self.s._press(self.ev(0x11)); self.tap(0x53, 0x4); self.s._release(self.ev(0x11))     # Ctrl+S
        self.s._press(self.ev(0x5B)); self.tap(0x45); self.s._release(self.ev(0x5B))          # Win+E
        self.tap(0x41); self.tap(0x49)                                                          # a i
        at = time.perf_counter() * 1000.0 + 5
        keys, _shifts = self.s.for_commits(1, before_ms=at)
        got = input_record.conditions(keys)
        self.assertEqual(got['modified'], 2)                                                     # 前からの数
        self.assertEqual(got['modified_keys'], ((('Ctrl',), 's'), (('Win',), 'e')))
        self.assertEqual(got['committed_ms'], at)
        self.assertEqual([k for k, _t in keys], ['a', 'i'])
        self.assertEqual(pickle.loads(pickle.dumps(keys)), tuple(tuple(k) for k in keys))   # 子へはただの組

    def test_time_without_the_notice(self):
        self.tap(0x41)
        before = time.perf_counter() * 1000.0
        keys, _ = self.s.for_commits(1)
        got = input_record.conditions(keys)
        self.assertGreaterEqual(got['committed_ms'], before)
        self.assertEqual(got['modified_keys'], ())

    def test_next_commit_starts_clean(self):
        self.s._press(self.ev(0x12)); self.tap(0x58, 0x20000); self.s._release(self.ev(0x12))  # Alt+X
        self.tap(0x41)
        self.s.for_commits(1)
        self.tap(0x42)
        keys, _ = self.s.for_commits(1)
        self.assertEqual(input_record.conditions(keys)['modified_keys'], ())

    def test_switch_off_is_the_old_form(self):
        with mock.patch.dict(os.environ, {'CN_COMMIT_DETAILS': '0'}):
            self.s._press(self.ev(0x11)); self.tap(0x53, 0x4); self.s._release(self.ev(0x11))
            self.tap(0x41)
            keys, _ = self.s.for_commits(1, before_ms=123.0)
            got = input_record.conditions(keys)
        self.assertEqual(got.get('modified_keys', ()), ())
        self.assertIsNone(got.get('committed_ms'))
        self.assertEqual(got['modified'], 1)


if __name__ == '__main__':
    unittest.main()
