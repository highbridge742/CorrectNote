# -*- coding: utf-8 -*-
"""タブを替えた時、左のメモ欄が画面に出た後で右の補正欄を作り直す（2026-11-21 うにさん「描く順は、右の補正欄は遅れてよい」・
2026-12-03・CN_RIGHT_AFTER_DRAW）。前は after(1) だけで予約していた。切り替えの呼び出し（約100ms）が終わった時にはもう時刻が
来ていて、Tk は手の空いた時の仕事（画面の描き直し）より時刻の来た予約を先に通すので、左が出るのは右を作り直した後だった。
・右は、予約より前に並んだ idle の仕事（左の描き直し）が済んでから
・手の空く間が来ない時も DRAW_LIMIT_MS で作り直す（1回だけ）
・取り消したら、どちらの予約も走らない
・アプリで替えた後（ゆっくり・速く）、左右の行のずれが0行・一番上の行が同じ（2026-12-02 22:52Z うにさん「左を先に」を選んだ）
CN_RIGHT_AFTER_DRAW=0 で前の形。本物の Tk の回り方（dooneevent）で見る。"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import tkinter as tk
import unittest
from pathlib import Path
from unittest import mock

import split_right_later as S


class FakeApp:
    _closing = False

    def __init__(self, root, log):
        self.root, self.log = root, log

    def _layout_is_unified(self):
        return False

    def _render_corrected(self):
        if S.take(self):
            return
        self.log.append('right')


class Order(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.root.update()
        patcher = mock.patch.object(S, 'input_waiting', lambda: False)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.log = []

    def pump(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if not self.root.dooneevent(2):
                time.sleep(0.002)

    def switch(self):
        """タブの切り替えの形: 左の描き直しが idle に並び、右を後へ回し、呼び出しが終わるまでに時間がかかる。"""
        self.root.after_idle(lambda: self.log.append('left drawn'))
        app = FakeApp(self.root, self.log)
        S.arm(app)
        app._render_corrected()
        S.disarm(app)
        time.sleep(0.02)
        return app

    def test_left_is_drawn_before_the_right_is_made(self):
        app = self.switch()
        self.pump(0.15)
        self.assertEqual(self.log, ['left drawn', 'right'])
        self.pump(0.8)
        self.assertEqual(self.log, ['left drawn', 'right'])     # 上限の予約で二重に描かない
        self.assertFalse(S.pending(app))

    def test_the_right_comes_even_when_never_idle(self):
        app = self.switch()
        stop = []

        def busy():
            time.sleep(0.003)
            if not stop:
                self.root.after(0, busy)
        self.root.after(0, busy)
        end = time.monotonic() + 1.5
        while time.monotonic() < end and 'right' not in self.log:
            self.root.dooneevent(2)
        stop.append(1)
        self.assertIn('right', self.log)
        self.pump(0.8)
        self.assertEqual(self.log.count('right'), 1)
        self.assertFalse(S.pending(app))

    def test_cancel_drops_both(self):
        app = self.switch()
        S.cancel(app)
        self.pump(0.8)
        self.assertNotIn('right', self.log)
        self.assertFalse(S.pending(app))

    def test_switch_off_is_the_old_way(self):
        with mock.patch.dict(os.environ, {'CN_RIGHT_AFTER_DRAW': '0'}):
            self.switch()
            self.pump(0.15)
        self.assertEqual(self.log, ['right', 'left drawn'])


CHILD = r'''
import json, os, sys, time, traceback
from pathlib import Path
def main():
    here = Path.cwd().resolve()
    assert not (here / 'vocabulary.json').exists()
    import tkinter as tk
    from unittest.mock import Mock, patch
    import app
    from session import new_tab
    words = ['会議', '資料', '確認', '連絡', '予定', '作業', '準備', '報告', '検討', '変更']
    def doc(n, k):
        return chr(10).join('%d行目は%sの%sを%sするための作った文です。' % (i + 1, words[(i + k) % 10], words[(i * 3 + 1) % 10],
                            words[(i * 7 + 2) % 10]) if i % 9 else '' for i in range(n))
    tabs = [new_tab(text=doc(300, 0)), new_tab(text=doc(200, 3)), new_tab(text=doc(30, 5))]
    (here / 'settings.json').write_text(json.dumps(dict(layout='split', input_method='kana', input_method_auto=False)), encoding='utf-8')
    (here / 'session.json').write_text(json.dumps(dict(version=1, active=0, tabs=tabs), ensure_ascii=False), encoding='utf-8')
    root = tk.Tk(); errors = []
    root.report_callback_exception = lambda *e: errors.append(''.join(traceback.format_exception(*e))[-500:])
    def pump(s):
        end = time.monotonic() + s
        while time.monotonic() < end:
            root.update(); time.sleep(0.003)
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), patch.object(app.CorrectNoteApp, '_learn_now', lambda *a: None), \
            patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *a: None):
        a = app.CorrectNoteApp(root)
        root.geometry('1300x900+40+40')
        pump(6)
        ed, rv = a.editor, a.result_view
        def look():
            top = int(ed.index('@0,0').split('.')[0])
            rows, bad = 0, 0
            for r in range(top, top + 25):
                d1, d2 = ed.dlineinfo('%d.0' % r), rv.dlineinfo('%d.0' % r)
                if d1 and d2:
                    rows += 1
                    bad += abs(d1[1] - d2[1]) > 1
            return dict(rows=rows, bad=bad, top=str(ed.index('@0,0')), rtop=str(rv.index('@0,0')), pending=bool(getattr(a, '_right_later_job', None)),
                        same_rows=ed.index('end') == rv.index('end'))
        def settled():              # 解析がフォントを付けている最中の一瞬のずれは、落ち着くまで待つ（最長5秒・残るずれだけを見る）
            end = time.monotonic() + 5
            got = look()
            while time.monotonic() < end and (got['bad'] or got['pending']):
                pump(0.2); got = look()
            return got
        looks = []
        for k in (1, 0, 2, 0, 1, 2):
            a._switch_tab(k); pump(1.5)
            ed.yview('%d.0' % (40 if k < 2 else 5)); pump(0.8)
            looks.append(settled())
        for k in (0, 1, 2, 1, 0):           # 速く続けて替える
            a._switch_tab(k); pump(0.05)
        pump(2.0)
        looks.append(settled())
        for k in (1, 0):                    # 位置を覚えたタブへ戻る
            a._switch_tab(k); pump(2.0)
            looks.append(settled())
        open('child_out.json', 'w', encoding='utf-8').write(json.dumps(dict(looks=looks, errors=errors), ensure_ascii=False))
        os._exit(0)
if __name__ == '__main__':
    try:
        main()
    except Exception:
        open('child_out.json', 'w', encoding='utf-8').write(json.dumps({'error': traceback.format_exc()}))
        os._exit(1)
'''


class InTheApp(unittest.TestCase):
    def test_no_row_is_out_of_line(self):
        here = Path(__file__).resolve().parent
        if here == Path(r'C:\CorrectNote') or (here / 'vocabulary.json').exists():
            self.skipTest('写しの中で回す')
        d = Path(tempfile.mkdtemp(prefix='cn-rightdraw-'))
        for e in here.iterdir():
            if e.is_file() and e.name not in ('settings.json', 'session.json', 'vocabulary.json', 'last_choice.json'):
                shutil.copy2(e, d / e.name)
        (d / 'zz_child.py').write_text(CHILD, encoding='utf-8')
        env = dict(os.environ); env.pop('PYTHONPATH', None); env.pop('CN_RIGHT_AFTER_DRAW', None)
        subprocess.run([sys.executable, '-B', '-X', 'utf8', 'zz_child.py'], cwd=d, env=env, timeout=240,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        got = json.loads((d / 'child_out.json').read_text(encoding='utf-8'))
        shutil.rmtree(d, ignore_errors=True)
        self.assertNotIn('error', got, got.get('error'))
        self.assertEqual(got['errors'], [], got)
        self.assertEqual(len(got['looks']), 9, got)
        for look in got['looks']:
            self.assertGreater(look['rows'], 5, got)
            self.assertFalse(look['pending'], got)              # 右は作り終わっている
            self.assertTrue(look['same_rows'], got)
            self.assertEqual(look['bad'], 0, got)               # 左右の行のずれ0
            self.assertEqual(look['top'], look['rtop'], got)


if __name__ == '__main__':
    unittest.main()
