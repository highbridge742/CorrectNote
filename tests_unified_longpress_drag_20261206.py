# -*- coding: utf-8 -*-
"""統合表示でも、本文の欄の長押しで語を選び、選んだ範囲をドラッグで移せる（2026-12-06 11:57Z うにさん「統合モードで、
長押しの単語選択と、ドラッグ移動が動いていない」・R-20261206-01）。分割表示も同じに動くこと。
本物のアプリ（写しのフォルダ・作った文）に、欄の字の位置から作ったマウスの知らせ（event_generate）を送る。"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import unittest

LINE = '今日は駅前の本屋で新しい本を買いました。'


def child():
    import tkinter as tk
    from unittest.mock import Mock, patch
    import app
    import analysis_worker
    import analysis_work_app as work
    from session import new_tab
    here = Path.cwd().resolve()
    assert (here / '.ui-unified-drag-test-isolated').is_file()
    (here / 'settings.json').write_text(json.dumps(dict(layout='split', input_method='kana', input_method_auto=False)),
                                        encoding='utf-8')
    (here / 'session.json').write_text(json.dumps(dict(version=1, active=0, tabs=[new_tab(text=LINE + '\n二行目です。')]),
                                       ensure_ascii=False), encoding='utf-8')
    root = tk.Tk(); errors = []
    root.report_callback_exception = lambda *e: errors.append(''.join(traceback.format_exception(*e)))
    a = None

    def pump(seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            root.update(); time.sleep(0.005)

    def until(pred, seconds=60):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            root.update()
            if pred():
                return
            time.sleep(0.005)
        raise AssertionError('not settled')

    def done():
        return (not a._foreground_analysis_pending() and a._analyze_text == a.editor_source_text()
                and a._analyze_work == work.token(a) and a._analyze_dependencies == analysis_worker.state_key(a)
                and getattr(a, '_right_later_job', None) is None)

    def point(w, index):
        box = w.bbox(index)
        assert box, (index, w.yview())
        return box[0] + box[2] // 2, box[1] + box[3] // 2

    def send(w, kind, x, y, state=0):
        w.event_generate(kind, x=x, y=y, state=state, warp=False)

    got = {}
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), \
            patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *x: None), \
            patch.object(app.CorrectNoteApp, '_learn_now', lambda *x: None):
        a = app.CorrectNoteApp(root)
        root.geometry('1000x500+40+40'); until(done); pump(0.5)
        for layout in ('split', 'unified', 'split'):
            (a._set_layout_unified if layout == 'unified' else a._set_layout_split)()
            until(done); pump(0.5)
            w = a.editor
            w.focus_force(); pump(0.1)
            w.tag_remove('sel', '1.0', 'end')
            col = LINE.index('本屋')
            x, y = point(w, '1.%d' % (col + 1))
            send(w, '<ButtonPress-1>', x, y)
            pump(0.6)
            send(w, '<ButtonRelease-1>', x, y, state=0x100)
            pump(0.2)
            ranges = w.tag_ranges('sel')
            word = w.get(ranges[0], ranges[-1]) if ranges else ''
            moved = None
            if ranges:
                pump(0.6)       # 二度押しにならない間を空ける
                first, last = str(ranges[0]), str(ranges[-1])
                x, y = point(w, '%s +1c' % first) if w.compare('%s +1c' % first, '<', last) else point(w, first)
                send(w, '<ButtonPress-1>', x, y)
                for step in range(1, 8):
                    send(w, '<B1-Motion>', x + step * 6, y, state=0x100)
                    pump(0.02)
                ex, ey = point(w, '1.%d' % (len(LINE) - 1))
                send(w, '<B1-Motion>', ex + 6, ey, state=0x100); pump(0.05)
                send(w, '<ButtonRelease-1>', ex + 6, ey, state=0x100)
                pump(0.3)
                moved = w.get('1.0', '1.end')
                w.edit_undo(); pump(0.1)
                a._on_change(); until(done)
            got.setdefault(layout, []).append(dict(word=word, moved=moved, editor_text=a.editor_source_text().split('\n')[0]))
        assert not errors, errors
        print('UDRAG', json.dumps(got, ensure_ascii=False), flush=True)
        a._on_close()


class UnifiedLongPressDrag(unittest.TestCase):
    def run_child(self, env=None):
        from bundle_manifest import NAMES
        source = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix='correctnote-udrag-') as directory:
            dest = Path(directory).resolve()
            for entry in source.iterdir():
                if entry.is_file() and (entry.suffix == '.py' or entry.name in NAMES):
                    shutil.copy2(entry, dest / entry.name)
            (dest / '.ui-unified-drag-test-isolated').touch()
            run = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(dest / Path(__file__).name), '--child'],
                                 cwd=dest, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=dict(os.environ, **(env or {})),
                                 encoding='utf-8', errors='replace', timeout=400)
            self.assertEqual(run.returncode, 0, run.stdout[-3000:])
            line = [l for l in run.stdout.splitlines() if l.startswith('UDRAG ')]
            self.assertTrue(line, run.stdout[-3000:])
            return json.loads(line[0][len('UDRAG '):]), run.stdout

    def test_long_press_and_drag_in_both_layouts(self):
        got, out = self.run_child()
        print(json.dumps(got, ensure_ascii=False))
        for layout, runs in got.items():
            for r in runs:
                self.assertEqual(r['word'], '本屋', (layout, r))
                self.assertIsNotNone(r['moved'], (layout, r))
                self.assertTrue(r['moved'].endswith('本屋。') or r['moved'].endswith('本屋'), (layout, r))
                self.assertNotIn('本屋で', r['moved'], (layout, r))
                self.assertEqual(r['editor_text'], LINE, (layout, r))


if __name__ == '__main__':
    if '--child' in sys.argv: child()
    else: unittest.main()
