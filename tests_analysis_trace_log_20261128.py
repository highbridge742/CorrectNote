# -*- coding: utf-8 -*-
"""解析の子への頼みの流れを字を入れずに記録する（2026-11-28・CN_ANALYSIS_TRACE_LOG・analysis_trace_log）。
うにさん 11-28 01:58 JST「開いているタブの見えている範囲が一向に終わらなかった」: 写しでは同じ形が出ず、うにさんの
アプリの記録には子が何を解いていたかが無かった。頼み・取り消し（呼び手）・答え・始め直しを1行ずつ書く。行の字は書かない。
作り物の部品だけ・窓は作らない。"""
import os
import types
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import analysis_trace_log as L


def fake_module():
    m = types.ModuleType('fake_async')

    def _request(app, task, scope, background=False, fields=None):
        app._async_request = (scope, 7)
        return 7

    def cancel_foreground_request(app):
        app._async_request = None

    def _poll(app, scope, background=False):
        return True, {'result': {}}

    def caller(app):
        m.cancel_foreground_request(app)          # 同じモジュールの中の呼び出しも包みを通る
    m._request, m.cancel_foreground_request, m._poll, m.caller = _request, cancel_foreground_request, _poll, caller
    return m


class TraceLog(unittest.TestCase):
    def run_flow(self, env):
        m = fake_module()
        lines = []
        L.install(m, write=lines.append)
        app = NS(_async_request=None, _analyze_todo=[1, 2, 3], _analyze_pos=1, current_tab=2)
        secret = '秘密の行の字'
        with mock.patch.dict(os.environ, {'CN_ANALYSIS_TRACE_LOG': env}):
            m._request(app, dict(kind='line', line=secret), ('line', 'w', 'd', secret, 4, False))
            m._poll(app, ('line', 'w', 'd', secret, 4, False))
            m._request(app, dict(kind='line', line=secret), ('line', 'w', 'd', secret, 5, False))
            m.caller(app)
            m._request(app, dict(kind='plans'), ('plans', 1.0), background=True)
        return lines, secret

    def test_flow_is_written_without_text(self):
        lines, secret = self.run_flow('1')
        kinds = [l.split()[1] for l in lines]
        self.assertEqual(kinds, ['ask', 'answer', 'ask', 'cancel'])
        self.assertIn('row=5', lines[0])                 # 行の番号は 1 始まり
        self.assertIn('row=6', lines[2])
        self.assertIn('by=caller', lines[3])
        self.assertTrue(all(secret not in l for l in lines))

    def test_nothing_without_the_marker(self):
        lines, _secret = self.run_flow('0')
        self.assertEqual(lines, [])

    def test_restart_is_written(self):
        lines = []
        calls = []
        app = NS(_analyze=lambda: calls.append(1), _analyze_todo=[], _analyze_pos=0, current_tab=0)
        L.install_app(app, write=lines.append)
        with mock.patch.dict(os.environ, {'CN_ANALYSIS_TRACE_LOG': '1'}):
            app._analyze()
        self.assertEqual(calls, [1])
        self.assertEqual(lines[0].split()[1], 'restart')

    def test_app_installs_it(self):
        import inspect
        import app
        self.assertIn('analysis_trace_log.install', inspect.getsource(app.CorrectNoteApp.__init__))


if __name__ == '__main__':
    unittest.main()
