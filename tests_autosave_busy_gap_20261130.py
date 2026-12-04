# -*- coding: utf-8 -*-
"""解析の控えの書き出し（30秒ごとの見回り）を、行が増え続けている間は2分に1回にする（2026-11-29 16:06Z うにさん「処理を軽くできる
ところがないか検討して」・CN_AUTOSAVE_BUSY_GAP）。
全部のタブの解き直しの間は、30秒ごとに済んだ行が増え、そのたびに控え全体（数MB）を JSON にして書いていた（1回 0.5〜1.3秒の
CPU・うにさんのアプリでは本体の CPU の大半）。
・前に書いてから AUTOSAVE_BUSY_GAP_S（120秒）たつまでは、行が増え続けている間は書かない
・増えるのが止まったら（前の見回りと同じ数）、次の見回りですぐ書く
・閉じる時に書くのは今まで通り（ここは関わらない）
CN_AUTOSAVE_BUSY_GAP=0 で前の形（増えていれば30秒ごと）。作り物の本体。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import app as A


def due(a, done, now):
    return A.CorrectNoteApp._autosave_due(a, done, now)


class Gap(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_AUTOSAVE_BUSY_GAP': ''})
        p.start()
        self.addCleanup(p.stop)

    def test_growing_rows_wait_two_minutes(self):
        a = NS(AUTOSAVE_BUSY_GAP_S=120)
        seen = [due(a, done, t) for done, t in ((100, 0), (200, 30), (300, 60), (400, 90), (500, 120), (600, 150))]
        self.assertEqual(seen, [True, False, False, False, True, False])

    def test_saves_at_once_when_it_stops(self):
        a = NS(AUTOSAVE_BUSY_GAP_S=120)
        self.assertTrue(due(a, 100, 0))
        self.assertFalse(due(a, 200, 30))
        self.assertTrue(due(a, 200, 60))                                    # 増えるのが止まった
        self.assertFalse(due(a, 200, 90))                                   # 同じ数はもう書かない

    def test_switch_off(self):
        a = NS(AUTOSAVE_BUSY_GAP_S=120)
        with mock.patch.dict(os.environ, {'CN_AUTOSAVE_BUSY_GAP': '0'}):
            seen = [due(a, done, t) for done, t in ((100, 0), (200, 30), (300, 60))]
        self.assertEqual(seen, [True, True, True])


if __name__ == '__main__':
    unittest.main()
