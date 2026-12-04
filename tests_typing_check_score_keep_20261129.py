# -*- coding: utf-8 -*-
"""タイピング検査の累計スコアを、アプリを閉じても次に引き継ぐ（2026-11-29 06:20Z うにさん「タイピング検査の累計スコアは、
アプリを閉じても保存して次回引き継ぐ」・CN_TYPING_CHECK_SCORE_KEEP）。
・記録（log.jsonl）と同じフォルダの score_total.json に累計だけを書く（log.jsonl とは別。書くたびに丸ごと置き換える）
・窓を開いた時に読み、「累計 N」から始める。スコアが増えるたびに書く（裏の糸で）
・読めない・壊れている時は 0 から
CN_TYPING_CHECK_SCORE_KEEP=0 で前の形（窓を閉じるまで）。自分の窓だけ（アプリは作り物）。"""
import json
import os
import shutil
import tempfile
import time
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import typing_check as TC


def shown_total(check):
    """表示している累計の数（出し方は 11-29 15:15Z・15:24Z に変わった: 「累計♥ N」）。"""
    import re
    return int(re.findall(r'\d+', check.score_label.cget('text'))[0])


class Keep(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_TYPING_CHECK_SCORE_KEEP': ''})
        p.start()
        self.addCleanup(p.stop)
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.dir = tempfile.mkdtemp(prefix='cn-tckeep-')
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.score_file = os.path.join(self.dir, 'score_total.json')

    def open(self):
        app = NS(root=self.root, settings=NS(get=lambda k: None), _attested_surfaces={})
        log = TC.Log(os.path.join(self.dir, 'log.jsonl'))
        with mock.patch.object(TC, 'art_dir', lambda: os.path.join(self.dir, 'none')):
            check = TC.TypingCheck(app, log=log, samples=['今日は雨が降っています。'])
        check.win.geometry('+10000+100')
        check._composition = lambda: ''
        check._pump = lambda: None
        self.root.update()
        return check

    def answer(self, check):
        sample = check.sample
        job = dict(id='t-%d' % len(check.results), sample=sample, typed=sample, asked=time.monotonic(),
                   sample_reading='きょうはあめがふっています', typed_kana='きょうはあめがふっています', timer_left=1.0)
        check._answered(job, dict(corrected=sample, original=sample))
        return check.results[-1]['score']

    def wait_file(self, want):
        end = time.monotonic() + 3
        while time.monotonic() < end:
            try:
                with open(self.score_file, encoding='utf-8') as f:
                    if json.load(f).get('total') == want:
                        return True
            except Exception:
                pass
            time.sleep(0.02)
        return False

    def test_total_is_kept_for_next_time(self):
        check = self.open()
        self.assertEqual(shown_total(check), 0)
        first = self.answer(check)
        self.assertTrue(self.wait_file(first))
        check.close()
        again = self.open()
        self.addCleanup(again.close)
        self.assertEqual(again.score_total, first)
        self.assertEqual(shown_total(again), first)
        second = self.answer(again)
        self.assertEqual(again.results[-1]['score_total'], first + second)
        self.assertTrue(self.wait_file(first + second))
        with open(os.path.join(self.dir, 'log.jsonl'), encoding='utf-8') as f:
            self.assertNotIn('"total"', f.read())                      # log.jsonl とは別

    def test_broken_file_starts_from_zero(self):
        with open(self.score_file, 'w', encoding='utf-8') as f:
            f.write('{broken')
        check = self.open()
        self.addCleanup(check.close)
        self.assertEqual(check.score_total, 0)

    def test_switch_off_is_the_old_form(self):
        with open(self.score_file, 'w', encoding='utf-8') as f:
            json.dump({'total': 500}, f)
        with mock.patch.dict(os.environ, {'CN_TYPING_CHECK_SCORE_KEEP': '0'}):
            check = self.open()
            self.addCleanup(check.close)
            self.assertEqual(check.score_total, 0)
            self.answer(check)
            time.sleep(0.2)
        with open(self.score_file, encoding='utf-8') as f:
            self.assertEqual(json.load(f), {'total': 500})            # 書かない


if __name__ == '__main__':
    unittest.main()
