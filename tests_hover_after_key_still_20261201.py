# -*- coding: utf-8 -*-
"""オンマウスの候補は、キーを打った後は、マウスを実際に動かすまで出さない（2026-12-01 13:53Z うにさん「オンマウスの候補表示は、
キーを打ったあとはマウスカーソルを動かすまで表示しない。デリートキーで下の行がマウス位置に入り込んできても、動かすまでは出さない」・
CN_HOVER_AFTER_KEY_STILL）。
・キーを押した時のマウスの位置を覚え、同じ位置の <Motion>（窓が出た・字が動いた時に Windows が送る）は動いたと見ない
・違う位置の <Motion> で止めを外し、今まで通り待ってから出す
・キーの前に待っていたオンマウス（止まるのを待つ・子を待つ見直し）も、キーで取り消し、止めの間は出さない
・修飾キー（Shift など）だけでは止めない
CN_HOVER_AFTER_KEY_STILL=0 で前の形。自分の窓だけ（アプリは作り物・本物のマウスは動かさない）。"""
import os
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import auto_candidates as AC


class Still(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_HOVER_AFTER_KEY_STILL': '', 'CN_HOVER_LIGHT': ''})
        p.start()
        self.addCleanup(p.stop)
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.text = tk.Text(self.root)
        self.text.insert('1.0', '会議の資料\n駅前の店')
        self.pointer = (500, 400)
        self.root.winfo_pointerxy = lambda: self.pointer
        self.app = NS(root=self.root, editor=self.text, settings={}, _dropdown_parts=None, _dropdown=None)

    def motion(self, x_root, y_root):
        return AC.on_motion(self.app, NS(widget=self.text, x=5, y=5, x_root=x_root, y_root=y_root, state=0))

    def key(self, keysym='a', char='a'):
        AC.on_key(self.app, NS(keysym=keysym, char=char, state=0, widget=self.text))

    def job(self):
        return getattr(self.app, '_hover_job', None)

    def test_same_position_motion_after_key_waits(self):
        self.motion(500, 400)
        self.assertIsNotNone(self.job())                 # 止まるのを待っている
        self.key('Delete', '')
        self.assertIsNone(self.job())                    # キーで取り消す
        self.motion(500, 400)                            # 下の行が入ってきた・窓が出た（マウスは動いていない）
        self.assertIsNone(self.job())
        self.assertFalse(AC.hover_show(self.app, self.text, ('editor', 1, 0, 2), dict(x=5, y=5, x_root=500, y_root=400)))
        self.motion(503, 400)                            # 動かした
        self.assertIsNotNone(self.job())

    def test_modifier_alone_does_not_hold(self):
        self.key('Shift_L', '')
        self.motion(500, 400)
        self.assertIsNotNone(self.job())

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_HOVER_AFTER_KEY_STILL': '0'}):
            self.key('a', 'a')
            self.motion(500, 400)
            self.assertIsNotNone(self.job())


if __name__ == '__main__':
    unittest.main()
