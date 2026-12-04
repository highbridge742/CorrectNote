# -*- coding: utf-8 -*-
"""タイピング検査の窓のキャラの絵（2026-11-24 うにさん・CN_TYPING_CHECK_CHARA）。作り物の小さな PNG で確かめる。
・決定 → ええっ → どうぞ → 少したって標準。スキップは どうぞ → 標準
・ええっ・どうぞの絵が無い時は、標準の絵に吹き出し（！？・どうぞ）を重ねる
・絵が1枚も無ければ、絵の場所を出さない
・絵は窓を開いた時に1回だけ読む（打つたびに作り直さない）
・=0 で前の形
自分の窓だけ（アプリは作り物）。"""
import os
import shutil
import tempfile
import time
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import typing_check as TC


class Chara(unittest.TestCase):
    def setUp(self):
        # 2026-11-24 16:15Z うにさんの指定で、決定の後は打った文を1秒止めて出してから次の文へ進む（制限時間・CN_TYPING_CHECK_TIMER）。
        # この試験は止めの無い形で見る（止めは tests_typing_check_timer_20261125）
        _p_timer = mock.patch.dict(os.environ, {'CN_TYPING_CHECK_TIMER': '0'})
        _p_timer.start()
        self.addCleanup(_p_timer.stop)
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.dir = tempfile.mkdtemp(prefix='cn-chara-')
        self.addCleanup(shutil.rmtree, self.dir, True)

    def png(self, name, color):
        img = tk.PhotoImage(master=self.root, width=60, height=80)
        img.put(color, to=(0, 0, 60, 80))
        img.write(os.path.join(self.dir, 'chara_%s.png' % name), format='png')

    def open(self):
        app = NS(root=self.root, settings=NS(get=lambda k: None), _attested_surfaces={})
        log = TC.Log(os.path.join(self.dir, 'log.jsonl'))
        with mock.patch.object(TC, 'art_dir', lambda: self.dir):
            check = TC.TypingCheck(app, log=log, samples=['あいう', 'えおか'])
        check.win.geometry('+10000+100')
        check._composition = lambda: ''
        self.root.update()
        self.addCleanup(check.close)
        return check

    def pump(self, s):
        end = time.monotonic() + s
        while time.monotonic() < end:
            self.root.update(); time.sleep(0.01)

    def shown(self, check):
        c = check.chara
        return str(c.canvas.itemcget(c.picture, 'image'))

    def test_states_with_all_pictures(self):
        self.png('normal', '#ff0000'); self.png('surprised', '#00ff00'); self.png('please', '#0000ff')
        check = self.open()
        c = check.chara
        self.assertIsNotNone(c)
        names = {k: str(v) for k, v in c.images.items()}
        self.assertEqual(self.shown(check), names['normal'])
        loads = c.loads
        check.text.insert('end', 'あいう')
        check.decide()
        self.assertEqual(c.state, 'surprised')
        self.assertEqual(self.shown(check), names['surprised'])
        self.pump(TC.SURPRISED_MS / 1000 + 0.2)
        self.assertEqual(c.state, 'please')
        self.assertEqual(self.shown(check), names['please'])
        self.pump(TC.PLEASE_MS / 1000 + 0.2)
        self.assertEqual(c.state, 'normal')
        for _ in range(5):
            check.text.insert('end', 'x'); check.update_progress(); check.decide()
        self.assertEqual(c.loads, loads)                                       # 打つたび・決定のたびに作り直さない
        check.skip()
        self.assertEqual(c.state, 'please')                                    # スキップはどうぞから
        # 天使の輪は重ねない（2026-11-24 15:10Z うにさんの指定で既定を変えた。前は既定で重ねていた）
        self.assertIsNone(c.halo)

    def test_art_above_the_sample_at_its_own_size(self):
        # 2026-11-24 15:10Z うにさん「問題文の上に横長で配置してください。1024*512で。引き延ばしたり縮めない」
        # 15:14Z うにさんの指定で 512×256 に変えた（「大きすぎたので512*256で」）
        self.assertEqual((TC.ART_W, TC.ART_H), (512, 256))
        self.png('normal', '#ff0000')
        check = self.open()
        c = check.chara
        self.root.update()
        self.assertEqual((int(c.canvas.cget('width')), int(c.canvas.cget('height'))), (TC.ART_W, TC.ART_H))
        self.assertEqual((c.images['normal'].width(), c.images['normal'].height()), (60, 80))   # 縮めない
        self.assertEqual(c.canvas.coords(c.picture), [TC.ART_W / 2, TC.ART_H / 2])             # 中央
        self.assertLess(c.canvas.winfo_y(), check.model.winfo_y())                           # お手本の上

    def test_bubbles_without_the_other_pictures(self):
        self.png('normal', '#ff0000')
        check = self.open()
        c = check.chara
        check.text.insert('end', 'あいう')
        check.decide()
        self.assertEqual(c.state, 'surprised')
        texts = [c.canvas.itemcget(i, 'text') for i in c.bubble if c.canvas.type(i) == 'text']
        self.assertEqual(texts, ['！？'])
        self.pump(TC.SURPRISED_MS / 1000 + 0.2)
        texts = [c.canvas.itemcget(i, 'text') for i in c.bubble if c.canvas.type(i) == 'text']
        self.assertEqual(texts, [TC._tr('どうぞ')])
        self.pump(TC.PLEASE_MS / 1000 + 0.2)
        self.assertEqual(c.bubble, [])                                         # 標準に戻れば吹き出しは消える

    def test_no_picture_no_place(self):
        check = self.open()
        self.assertIsNone(check.chara)
        self.assertFalse([w for w in check.win.winfo_children() if isinstance(w, tk.Canvas)])

    def test_switch_back(self):
        self.png('normal', '#ff0000')
        with mock.patch.dict(os.environ, {'CN_TYPING_CHECK_CHARA': '0'}):
            check = self.open()
        self.assertIsNone(check.chara)

    def test_halo_off_and_position(self):
        # 既定は重ねない（2026-11-24 15:10Z うにさんの指定で変えた）。CN_TYPING_CHECK_HALO=1 で重ねる
        self.assertIsNone(TC.halo_spec({}))
        self.assertIsNone(TC.halo_spec({'CN_TYPING_CHECK_HALO': '0'}))
        self.assertEqual(TC.halo_spec({'CN_TYPING_CHECK_HALO': '1', 'CN_TYPING_CHECK_HALO_POS': '0.4,0.1,0.3,0.06'}),
                         (0.4, 0.1, 0.3, 0.06))
        self.assertEqual(TC.halo_spec({'CN_TYPING_CHECK_HALO': '1'}), TC.HALO)


if __name__ == '__main__':
    unittest.main()
