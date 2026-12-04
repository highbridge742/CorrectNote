# -*- coding: utf-8 -*-
"""左右の行そろえ（_align_pane_rows）で行の高さを変えた後、窓全体の溜まった仕事（update_idletasks）ではなく、2つの欄の表示の
組み立てだけを今させる（2026-11-29・CN_ALIGN_TARGETED_LAYOUT）。

取りまとめ 11-29「応答の待ち時間を結果を変えずに減らす（大きいタブへ戻る時 0.3〜0.4秒・右ダブルクリックの俯瞰）」。写し
（4000行・分割表示）で測ると、大きいタブへ戻る時の右の補正欄の作り直し 363〜449ms のうち約300ms が、そろえた後の
update_idletasks（窓全体の描き直しと、溜まった after_idle の仕事を今その場で全部済ませる）だった。そろえの後に要るのは、
2つの欄の行の位置（dlineinfo で欄の表示が古ければ組み立て直す）だけ。
・写しで: 大きいタブへ戻る 363〜449ms → 74〜120ms・縮小表示に入る最長 459ms → 336ms
・左右のずれ（見えている行の左右の y の差）は、前の形と同じ（タブ戻り・スクロール10回・打鍵・改行・左右で折り返しが違う文）
・ほかの描き直しは、いつもどおり Tk が手の空いた時にする（打鍵・クリックを先に通せる）
11-23 に update_idletasks を「外す」と左右が24〜25行ずれた（memory）。ここでは外すのではなく、欄の組み立てを今させる。
CN_ALIGN_TARGETED_LAYOUT=0 で前の形。作り物の本体だけ。窓は作らない。"""
import os
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import app
import text_layout


class Pane:
    def __init__(self, log, name):
        self.log, self.name = log, name

    def dlineinfo(self, index):
        self.log.append((self.name, 'dlineinfo'))
        return (0, 0, 10, 10, 8)

    def winfo_height(self):
        return 300

    def update_idletasks(self):
        self.log.append((self.name, 'update_idletasks'))

    def yview(self):
        return (0.0, 1.0)


def fake():
    log = []
    a = NS(editor=Pane(log, 'editor'), result_view=Pane(log, 'result'), _syncing=False, _right_later_job=None,
           _ov_right_font=None, _overview=None, _icons_wait_for_map=False, _sync_force=False)
    a._layout_is_unified = lambda: False
    a._pane_row_partners = lambda: None
    a._flush_paper = lambda: log.append(('app', 'flush'))
    a._sync_partner_to_line = lambda *x: log.append(('app', 'sync'))
    a.editor_gutter = NS(redraw=lambda: None)
    a.result_gutter = NS(redraw=lambda: None)
    return a, log


class Targeted(unittest.TestCase):
    def run_align(self, env):
        a, log = fake()
        with mock.patch.dict(os.environ, {'CN_ALIGN_TARGETED_LAYOUT': env}), \
                mock.patch.object(text_layout, 'align_rows', lambda *x, **k: True):
            app.CorrectNoteApp._align_pane_rows(a)
        return log

    def test_only_the_two_panes_are_laid_out(self):
        log = self.run_align('')
        self.assertNotIn(('editor', 'update_idletasks'), log)
        self.assertIn(('editor', 'dlineinfo'), log)
        self.assertIn(('result', 'dlineinfo'), log)
        self.assertEqual(log[-1], ('app', 'sync'))                 # そろえた後の位置合わせは、組み立ての後

    def test_switch_off_is_the_old_form(self):
        log = self.run_align('0')
        self.assertIn(('editor', 'update_idletasks'), log)


if __name__ == '__main__':
    unittest.main()
