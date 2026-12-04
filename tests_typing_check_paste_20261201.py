# -*- coding: utf-8 -*-
"""タイピング検査で、入力文を一部でもペーストで入れた時（2026-12-01 00:01Z うにさん・CN_TYPING_CHECK_PASTE）。
・ペーストのコマンド（Ctrl+V・Shift+Insert・<<Paste>> の出来事＝右クリックや編集メニューの貼り付けもこれ）で「ペーストあり」の印。
  IME の確定（予測変換を含む）はペースト扱いにしない
・ペーストありの決定は、字が例文と同じでも不一致として、不一致の採点（頭から一致＋末尾から一致の字数）で点を付ける。決定時の絵は
  chara_waiting
・結果をコピーでは、本当に一致したかどうかを正しく書き、あわせてペーストありかどうかも書く
・ペーストありの決定が3回続いたら、3回目からは決定時の絵を chara_bind。ペーストなしの決定・スキップで数え直す
・次の文では印を消す
CN_TYPING_CHECK_PASTE=0 で前の形。自分の窓だけ（アプリは作り物）・クリップボードは使わない（<<Paste>> を受けた時の既定の貼り付けは止める）。"""
import os
import shutil
import tempfile
import time
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import typing_check as TC

SAMPLE = '今日は雨です。'


class Paste(unittest.TestCase):
    def setUp(self):
        _times = mock.patch.multiple(TC, SCORE_ADD_DELAY_MS=0)
        _times.start()
        self.addCleanup(_times.stop)
        p = mock.patch.dict(os.environ, {'CN_TYPING_CHECK_PASTE': '', 'CN_TYPING_CHECK_SCORE_KEEP': '0'})
        p.start()
        self.addCleanup(p.stop)
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.dir = tempfile.mkdtemp(prefix='cn-tcpaste-')
        self.addCleanup(shutil.rmtree, self.dir, True)

    def png(self, name, color):
        img = tk.PhotoImage(master=self.root, width=40, height=40)
        img.put(color, to=(0, 0, 40, 40))
        img.write(os.path.join(self.dir, 'chara_%s.png' % name), format='png')

    def open(self):
        for i, name in enumerate(('normal', 'surprised', 'please', 'start', 'waiting', 'bind')):
            self.png(name, '#%02x%02x%02x' % (40 * i, 200 - 30 * i, 120))
        app = NS(root=self.root, settings=NS(get=lambda k: None), _attested_surfaces={})
        log = TC.Log(os.path.join(self.dir, 'log.jsonl'))
        with mock.patch.object(TC, 'art_dir', lambda: self.dir):
            check = TC.TypingCheck(app, log=log, samples=[SAMPLE])
        check.win.geometry('+10000+100')
        check._composition = lambda: ''
        check._pump = lambda: None
        # 既定の貼り付け（クリップボードを読む）は止める。印を付けるのはこちらの束ね（add=True）の方
        check.text.bind_class('PasteBlock', '<<Paste>>', lambda e: 'break')
        check.text.bindtags((str(check.text), 'PasteBlock') + tuple(t for t in check.text.bindtags() if t != str(check.text)))
        self.root.update()
        self.addCleanup(check.close)
        return check

    def type_in(self, check, text, paste=None):
        check.holding = False
        if check.hold_job is not None:
            try:
                self.root.after_cancel(check.hold_job)
            except tk.TclError:
                pass
            check.hold_job = None
        check._clear_input()
        check.sample = SAMPLE
        if paste == 'event':
            check.text.event_generate('<<Paste>>')
        elif paste == 'ctrl_v':
            check._key_down(NS(keysym='v', keycode=86, state=0x4))
        elif paste == 'shift_insert':
            check._key_down(NS(keysym='Insert', keycode=45, state=0x1))
        check.text.insert('end', text)

    def decided_face(self, check):
        return check.chara.state

    def answer(self, check, corrected):
        job = check.jobs[-1]
        job['asked'] = time.monotonic()
        check._answered(job, dict(corrected=corrected, original=corrected))
        return check.results[-1]

    def test_paste_commands_mark(self):
        for how in ('event', 'ctrl_v', 'shift_insert'):
            check = self.open()
            self.type_in(check, SAMPLE, paste=how)
            self.assertTrue(check.pasted, how)
            check._clear_input()
            self.assertFalse(check.pasted)                                     # 次の文では消す

    def test_ctrl_alone_and_ime_keys_do_not_mark(self):
        check = self.open()
        check._clear_input()
        check._key_down(NS(keysym='v', keycode=86, state=0))                   # Ctrl なしの v
        check._key_down(NS(keysym='Control_L', keycode=17, state=0x4))
        check._key_down(NS(keysym='??', keycode=229, state=0))                 # IME が受けた押し
        self.assertFalse(check.pasted)

    def test_pasted_match_scores_as_mismatch_and_waiting(self):
        check = self.open()
        self.type_in(check, SAMPLE, paste='event')
        check.decide()
        self.assertEqual(self.decided_face(check), 'waiting')
        rec = self.answer(check, SAMPLE)
        self.assertTrue(rec['match'])                                          # 本当は一致
        self.assertTrue(rec['pasted'])
        self.assertEqual(rec['score'], TC.partial_score(SAMPLE, SAMPLE))      # 不一致の採点
        self.assertNotEqual(rec['score'], TC.score_for('match', check.jobs[-1].get('timer_left'), SAMPLE))
        text, n = TC.format_records(check.session_records)
        head = text.split(chr(10))[0]
        self.assertIn('一致', head)
        self.assertNotIn('不一致', head)
        self.assertIn('ペースト', head)

    def test_unpasted_unchanged(self):
        check = self.open()
        self.type_in(check, SAMPLE)
        check.decide()
        self.assertEqual(self.decided_face(check), 'surprised')
        rec = self.answer(check, SAMPLE)
        self.assertNotIn('pasted', rec)
        text, n = TC.format_records(check.session_records)
        self.assertNotIn('ペースト', text)

    def test_three_pastes_bind_and_reset(self):
        check = self.open()
        faces = []
        for _ in range(4):
            self.type_in(check, SAMPLE, paste='ctrl_v')
            check.decide()
            faces.append(self.decided_face(check))
        self.assertEqual(faces, ['waiting', 'waiting', 'bind', 'bind'])
        self.type_in(check, SAMPLE)                                            # ペーストなしで数え直す
        check.decide()
        self.assertEqual(self.decided_face(check), 'surprised')
        self.type_in(check, SAMPLE, paste='event')
        check.decide()
        self.assertEqual(self.decided_face(check), 'waiting')
        self.type_in(check, SAMPLE, paste='event')
        check.decide()
        check.holding = False
        check.skip()                                                           # スキップでも数え直す
        self.type_in(check, SAMPLE, paste='event')
        check.decide()
        self.assertEqual(self.decided_face(check), 'waiting')

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_TYPING_CHECK_PASTE': '0'}):
            check = self.open()
            self.type_in(check, SAMPLE, paste='ctrl_v')
            check.decide()
            self.assertEqual(self.decided_face(check), 'surprised')
            rec = self.answer(check, SAMPLE)
            self.assertNotIn('pasted', rec)


if __name__ == '__main__':
    unittest.main()
