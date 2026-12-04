# -*- coding: utf-8 -*-
"""タブを戻した時、離れる前に済んでいた行を、タブ替えの呼び出しの中で（解析の再開を後回しにする前に）戻す（2026-11-30 取りまとめ
02:22Z・tests_learned_parked_20261108 の意味「戻ったタブで、離れる前に済んでいた行がすぐ見える」・tab_analysis.finished_rows_now・
CN_TAB_ROWS_NOW）。
タブ替えの後の解析の再開は、表示の位置の当て直しの間（_view_changing）は 100ms ずつ先へ送るので、戻して 0.1秒の時点で行が全部
空（済んだ行 0）のことがあった（写しで 0.08・0.17秒に先送り、0.30秒に再開）。
・戻すのは、本文が離れた時と同じで、その行の字が同じで、済んでいて（reusable）、今の状態でも同じ答え（result_compatible）の行だけ
・表示の単位の控えも同じ決まりで戻す（選び直しの記憶が動いていなければ）。解析の段取り（todo など）には触らない（再開の時に
  restore_previous が同じ行を戻す）
CN_TAB_ROWS_NOW=0 で前の形（戻さない）。作り物のアプリ。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import tab_analysis as T


def done(line):
    return dict(original=line, corrected=line, details=[], spans=[], odd_spans=[])


class RowsNow(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_TAB_ROWS_NOW': ''})
        p.start()
        self.addCleanup(p.stop)
        self.lines = ['一行目', '二行目', '三行目', '四行目']
        base = dict(lines=list(self.lines), results=[done('一行目'), None, done('三行目'), done('別の字')],
                    dependencies='s', units={'u': 1}, suspect={'v': 2})
        self.base = base
        self.app = NS(_units_cache={}, _suspect_units_cache={},
                      _blank_result=lambda line: dict(original=line, corrected=line, pending=True))
        for name, value in (('previous_values', lambda app, owner: self.base), ('state_key', lambda app: 's'),
                            ('same_model_state', lambda a, b: a == b),
                            ('_readings', lambda app, owner: ()), ('_calculations', lambda app, owner: ())):
            m = mock.patch.object(T, name, value)
            m.start()
            self.addCleanup(m.stop)
        m = mock.patch.object(T.work, 'owner', lambda app: 'o')
        m.start()
        self.addCleanup(m.stop)

    def test_finished_rows_come_back(self):
        results = [self.app._blank_result(line) for line in self.lines]
        n = T.finished_rows_now(self.app, '\n'.join(self.lines), self.lines, results)
        self.assertEqual(n, 2)
        self.assertEqual([r.get('pending', False) for r in results], [False, True, False, True])
        self.assertEqual(self.app._units_cache, {'u': 1})
        self.assertEqual(self.app._suspect_units_cache, {'v': 2})

    def test_another_text_or_state_brings_nothing(self):
        results = [self.app._blank_result(line) for line in self.lines]
        self.assertEqual(T.finished_rows_now(self.app, '一行目\n違う', ['一行目', '違う'], results[:2]), 0)
        with mock.patch.object(T, 'state_key', lambda app: 'other'), \
                mock.patch.object(T, 'same_model_state', lambda a, b: False):
            self.assertEqual(T.finished_rows_now(self.app, '\n'.join(self.lines), self.lines, results), 0)

    def test_switch_off(self):
        results = [self.app._blank_result(line) for line in self.lines]
        with mock.patch.dict(os.environ, {'CN_TAB_ROWS_NOW': '0'}):
            self.assertEqual(T.finished_rows_now(self.app, '\n'.join(self.lines), self.lines, results), 0)
        self.assertTrue(all(r.get('pending') for r in results))


if __name__ == '__main__':
    unittest.main()
