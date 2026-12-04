# -*- coding: utf-8 -*-
"""表示準備の見張り（view_prep_watch）は、子が少しでも計算を始めた行の求めを、5秒で取り消さない（2026-11-28・
CN_VIEW_PREP_STARTED）。

11-28 22:14 JST の再起動後の記録（字なし）: 表示準備中のタブで、解き始めて 5.3秒の行（重い行）の求めを、見張りの heal が
取り消していた（analysis_trace の cancel ... by=heal<tick）。見張りは「5秒の間に子が CPU を 0.5秒以上使った＝計算している」で
見分ける。重い行は IME への問い合わせ（別のプロセスで計算する）や表を読む間に子の CPU が少なく、最初の5秒で 0.5秒に届かない
ことがある。取り消すと子は途中までを捨てて初めから解き直す（見えている範囲が終わらない形）。
・最初の5秒の間に子が少しでも計算していれば（STARTED_CPU_S＝0.15秒。休んでいる子の見回りは5秒で0.1秒ほど）、求めは子に届いて解いている: 計算していた子と同じく、
  続けて PATIENT_IDLE_S 秒休むまで取り消さない
・まったく計算していない（求めが届いていない）時は今まで通り5秒で取り消す
作り物の本体だけ。窓は作らない。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import view_prep_watch as V


class Started(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_VIEW_PREP_STARTED': '', 'CN_VIEW_PREP_HEAL': '', 'CN_VIEW_PREP_PATIENT': ''})
        p.start()
        self.addCleanup(p.stop)
        for name, value in (('enabled', lambda *a: True), ('preparing', lambda a: True), ('_alive', lambda a, j: True),
                            ('state', lambda a: {}), ('log', lambda *a: None)):
            q = mock.patch.object(V, name, value)
            q.start()
            self.addCleanup(q.stop)
        self.healed = []
        q = mock.patch.object(V, 'heal', lambda app, info: (self.healed.append(info.get('request')), 'cancel_request')[1])
        q.start()
        self.addCleanup(q.stop)

    def run_watch(self, cpu_values):
        cpu = iter(cpu_values)
        app = NS(_closing=False, _analyze_pos=4, _analyze_job='j', _after_id=None, _tab_analysis_job=None,
                 _view_prep_watch_job=None, _async_request=(('line', 1, 2, 3, 153, False), 9),
                 root=NS(after=lambda ms, fn: 'job'))
        with mock.patch.object(V, 'child_cpu', lambda a: next(cpu)), \
                mock.patch.object(V, 'detail', lambda a: dict(request='line', request_age=5.3, child_busy=V.child_busy(a))):
            V.tick(app, now=100.0)
            V.tick(app, now=105.2)
        return self.healed

    def test_started_row_is_not_cancelled_at_five_seconds(self):
        # 子の CPU: 止まった時 10.00秒 → 5秒後 10.20秒（0.2秒だけ計算した＝始めている）
        self.assertEqual(self.run_watch([10.0, 10.2, 10.2, 10.2]), [])

    def test_request_that_never_started_is_cancelled_as_before(self):
        self.assertEqual(self.run_watch([10.0, 10.0, 10.0, 10.0]), ['line'])

    def test_switch_off_is_the_old_form(self):
        with mock.patch.dict(os.environ, {'CN_VIEW_PREP_STARTED': '0'}):
            self.assertEqual(self.run_watch([10.0, 10.2, 10.2, 10.2]), ['line'])


if __name__ == '__main__':
    unittest.main()
