# -*- coding: utf-8 -*-
"""表示の単位の控え（app._units_cache・_suspect_units_cache）を、今の本文に無い行の分だけ捨てて、打つたびに増え続けないように
する（2026-12-01 うにさん 16:42Z「6時間続けて」・取りまとめ「本体の私用メモリの増えの原因を探して直す」・analysis_async._unit_values・
CN_UNITS_CACHE_PRUNE）。
写し（作った4タブ・メモリ「高」・20秒ごとに打って50分）: 本体 182→220MB。控えは打った行の途中の形ごとに足され（428→652件）、
分割の表示では捨てる所（_build_editor_units）を通らなかった。
・控えの数が「今の本文の行の数×2＋256」を超えたら、元の字が今の本文に無い行の分を捨てる（今の行の分は全部残す）
・答え・見え方は変わらない（捨てた行の字に戻れば、組むだけの頼みで作り直す）
CN_UNITS_CACHE_PRUNE=0 で前の形（捨てない）。作り物のアプリ。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import analysis_async as AA


def value(i):
    return dict(corrected_units=('c%d' % i, []), original_units=('o%d' % i, []), navigation=None)


class Prune(unittest.TestCase):
    def setUp(self):
        m = mock.patch('boundary_colors.remember', lambda app, nav: None)
        m.start()
        self.addCleanup(m.stop)

    def feed(self, app, count):
        for i in range(count):
            AA._unit_values(app, dict(original='打った途中%d' % i, corrected='打った途中%d' % i), value(i))

    def test_old_rows_are_dropped_and_current_rows_stay(self):
        lines = ['今の行%d' % i for i in range(10)]
        app = NS(_prev_lines=lines)
        with mock.patch.dict(os.environ, {'CN_UNITS_CACHE_PRUNE': ''}):
            for i, line in enumerate(lines):
                AA._unit_values(app, dict(original=line, corrected=line), value(i))
            self.feed(app, 600)
        limit = len(lines) * 2 + AA.UNITS_CACHE_SLACK
        self.assertLessEqual(len(app._units_cache), limit)
        self.assertLessEqual(len(app._suspect_units_cache), 2 * limit)
        for line in lines:
            self.assertIn((line, line), app._units_cache)                 # 今の行の分は残る
            self.assertIn((line, line, False), app._suspect_units_cache)

    def test_switch_off_keeps_everything(self):
        app = NS(_prev_lines=['今の行'])
        with mock.patch.dict(os.environ, {'CN_UNITS_CACHE_PRUNE': '0'}):
            self.feed(app, 600)
        self.assertEqual(len(app._units_cache), 600)


if __name__ == '__main__':
    unittest.main()
