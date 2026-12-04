# -*- coding: utf-8 -*-
"""控えから戻したタブの「表示準備中」（行ごとに子が表示の単位を組む・1行 数ms）は、答えを見に行く間合いを短くする（2026-11-29
22:21Z うにさん「16時間続けて」の起動の速さ・CN_UNITS_POLL_FAST）。
写しの測り（300行・控えあり・2回目の起動）: 1行ごとに 20ms 待って見に行くため 300行で 9.3秒、タブが済むまで 12.2秒（2ms なら 5.3秒）。
・組むだけの段（_analyze_units_only）で、人が触っていない時は ANALYZE_UNITS_POLL_MS（2ms）
・人が触っている間（ANALYZE_BUSY_GAP_MS）・打った行（ANALYZE_TYPED_POLL_MS）・補正の段（ANALYZE_POLL_MS）は今まで通り
CN_UNITS_POLL_FAST=0 で前の形。作り物の root。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import app as A


class Gap(unittest.TestCase):
    def make(self, units_only, interacting=False, typed=False):
        gaps = []
        root = NS(after=lambda ms, fn: gaps.append(ms) or 'job')
        a = NS(root=root, _analyze_units_only=units_only, _interacting=lambda: interacting,
               _typed_row_pending=lambda: typed, ANALYZE_BUSY_GAP_MS=30, ANALYZE_POLL_MS=20, ANALYZE_TYPED_POLL_MS=5,
               ANALYZE_UNITS_POLL_MS=A.CorrectNoteApp.ANALYZE_UNITS_POLL_MS if hasattr(A.CorrectNoteApp, 'ANALYZE_UNITS_POLL_MS') else 2)
        with mock.patch.object(A.analysis_async, 'pause_background', lambda app, on: None), \
                mock.patch('view_prep_watch.arm', lambda app: None):
            A.CorrectNoteApp._schedule_analysis_chunk(a)
        return gaps[0]

    def test_units_pass_polls_quickly(self):
        with mock.patch.dict(os.environ, {'CN_UNITS_POLL_FAST': ''}):
            self.assertEqual(self.make(True), 2)
            self.assertEqual(self.make(True, interacting=True), 30)      # 人が触っている間は今まで通り
            self.assertEqual(self.make(True, typed=True), 5)
            self.assertEqual(self.make(False), 20)                       # 補正の段は今まで通り

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_UNITS_POLL_FAST': '0'}):
            self.assertEqual(self.make(True), 20)


if __name__ == '__main__':
    unittest.main()
