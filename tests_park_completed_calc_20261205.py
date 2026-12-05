# -*- coding: utf-8 -*-
"""済んだタブを裏の休みに入れない形（R-20261201-16・CN_PARK_COMPLETED_ONCE）は、読み・計算付きのタブには使わない
（2026-12-05・R-20261205-02・GitHub の tests_gui_features が落ちた）。
読み・計算付きのタブの表示の単位は、タブを替える時に本文だけの控え（_tab_units_cache）へ預けず（_swap_tab_units）、裏の休み
（_bg_parked）にだけ残る。そこへ入れないと、戻った後に前に出した計算（F1）と同じ字・同じ計算をした行の単位が見つからず、
統合表示の自動反映が効かなかった。控え（_completed_tabs）は今の字の単位しか持たないので「同じ中身の二重持ち」ではない。
・読みも計算も無いタブ: 今まで通り、全部済んで控えにあれば裏の休みに入れない
・読みか計算があるタブ: 裏の休みに入れる（前の形）
CN_PARK_COMPLETED_CALC=0 で、読み・計算付きでも入れない形（直す前）。作り物の app。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import analysis_work_app as work
import tab_analysis as T


def make_app(readings=(), calculations=()):
    tab = NS(id=1)
    app = NS(session=NS(tabs=[tab]))
    owner = work.owner_for_tab(app, tab)
    app._completed_tabs = {owner: dict(text='一行目\n二行目', dependencies='deps', readings=tuple(readings),
                                       calculations=tuple(calculations),
                                       results=[dict(original='一行目', corrected='一行目', analysis_status='complete'),
                                                dict(original='二行目', corrected='二行目', analysis_status='complete')])}
    return app, owner


class ParkCompletedCalcTests(unittest.TestCase):
    def whole(self, readings=(), calculations=(), env=None):
        app, owner = make_app(readings, calculations)
        with mock.patch.dict(os.environ, env or {}), mock.patch.object(T, 'reusable_result', return_value=True):
            return T.saved_whole(app, '一行目\n二行目\n', owner, 'deps', tuple(readings), tuple(calculations))

    def test_plain_completed_tab_is_not_parked_twice(self):
        self.assertTrue(self.whole())

    def test_tab_with_calculations_is_parked(self):
        self.assertFalse(self.whole(calculations=('calc',)))

    def test_tab_with_readings_is_parked(self):
        self.assertFalse(self.whole(readings=('reading',)))

    def test_switch_off_is_the_form_before(self):
        self.assertTrue(self.whole(calculations=('calc',), env={'CN_PARK_COMPLETED_CALC': '0'}))

    def test_old_form_parks_everything(self):
        self.assertFalse(self.whole(env={'CN_PARK_COMPLETED_ONCE': '0'}))


if __name__ == '__main__':
    unittest.main()
