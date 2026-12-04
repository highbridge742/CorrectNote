# -*- coding: utf-8 -*-
"""子が打った行を解いている間（finish_typed_inflight が 'wait'）に行の数が変わる編集をしても、補正欄の行の並びをメモ欄に合わせる
（2026-12-02 取りまとめ・うにさん 12-01「誤判定」タブの空の行が1つ消えた件・CN_PANE_FOLLOW_WHILE_WAIT）。
写しの再現（空の行と区切り線の近くで打つ・消す・改行・タブ替えを重ねる）: ずれた時は、解析の段取りが打った行の答えを待って（20ms
ごとに _analyze を見直すだけで段取りを作り直さず）、補正欄は前の本文の行の並びのまま 25秒以上残っていた（重い行では数分）。
・待っている間に行の数が変われば、補正欄を今の本文の行の並びで描き直す（答えの無い行は仮置き・前の答えは位置を合わせて残す）
・同じ本文では1回だけ（20ms ごとに描き直さない）
・解析の段取り・答えは変えない
CN_PANE_FOLLOW_WHILE_WAIT=0 で前の形。写しのフォルダ・作った文。"""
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


def child():
    import tkinter as tk
    from unittest.mock import Mock, patch
    import app, analysis_async
    from session import new_tab
    here = Path.cwd().resolve()
    assert (here / '.ui-pane-follow-test-isolated').is_file()
    rows = ['会議の資料を明日までに作っておく。'] * 22 + ['', '', '', ''] + ['手紙を書いてポストに入れた。', '駅前の店で昼ご飯を食べた。'] * 10
    (here / 'settings.json').write_text(json.dumps(dict(layout='split', input_method='kana', input_method_auto=False)), encoding='utf-8')
    (here / 'session.json').write_text(json.dumps(dict(version=1, active=0, tabs=[new_tab(text='\n'.join(rows))]),
                                                  ensure_ascii=False), encoding='utf-8')
    root = tk.Tk(); errors = []
    root.report_callback_exception = lambda *e: errors.append(''.join(traceback.format_exception(*e)))

    def pump(seconds, until=None):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            root.update(); time.sleep(0.005)
            if until is not None and until():
                return True
        return False
    got = {}
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *a: None):
        a = app.CorrectNoteApp(root)
        root.geometry('900x600+40+40')
        assert pump(120, lambda: a.line_results and a._analyze_pos >= len(a._analyze_todo or ()) and
                    not any(r.get('pending') for r in a.line_results)), 'analysis did not finish'
        pump(1.0)
        ed, rv = a.editor, a.result_view

        def rows(w):
            return int(w.index('end-1c').split('.')[0])
        renders = []
        real_render = a._render_corrected
        a._render_corrected = lambda *x, **k: (renders.append(1), real_render(*x, **k))[1]
        for mode in ('0', ''):
            os.environ['CN_PANE_FOLLOW_WHILE_WAIT'] = mode
            del renders[:]
            with patch.object(analysis_async, 'finish_typed_inflight', lambda app_: 'wait'):   # 子が打った行を解いている
                ed.delete('24.0', '25.0')                       # 空の行を1つ消す
                a._on_change()
                pump(1.5)
                waiting = dict(editor=rows(ed), pane=rows(rv), renders=len(renders))
                pump(0.5)
                waiting['renders_later'] = len(renders)
            ed.insert('24.0', '\n')                             # 元に戻す（次の形のために）
            a._on_change()
            pump(60, lambda: a._analyze_pos >= len(a._analyze_todo or ()) and not any(r.get('pending') for r in a.line_results))
            pump(1.0)
            waiting['after'] = dict(editor=rows(ed), pane=rows(rv))
            got[mode or 'new'] = waiting
        assert not errors, errors
        print('PANE_FOLLOW', json.dumps(got), flush=True)
        a._on_close()


class PaneFollowWhileWait(unittest.TestCase):
    def test_pane_follows(self):
        from bundle_manifest import NAMES
        source = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix='correctnote-pane-follow-') as directory:
            dest = Path(directory).resolve()
            for entry in source.iterdir():
                if entry.is_file() and (entry.suffix == '.py' or entry.name in NAMES):
                    shutil.copy2(entry, dest / entry.name)
            (dest / '.ui-pane-follow-test-isolated').touch()
            run = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(dest / Path(__file__).name), '--child'],
                                 cwd=dest, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 encoding='utf-8', errors='replace', timeout=400)
            self.assertEqual(run.returncode, 0, run.stdout[-3000:])
            line = [l for l in run.stdout.splitlines() if l.startswith('PANE_FOLLOW ')]
            self.assertTrue(line, run.stdout[-3000:])
            got = json.loads(line[0][len('PANE_FOLLOW '):])
            old, new = got['0'], got['new']
            self.assertEqual(old['pane'], old['editor'] + 1, got)            # 前の形: 補正欄は前の本文の行の並びのまま
            self.assertEqual(new['pane'], new['editor'], got)                # 今の形: 待っている間も合わせる
            self.assertLessEqual(new['renders_later'] - new['renders'], 0, got)   # 同じ本文では描き直しを繰り返さない
            self.assertEqual(new['after']['pane'], new['after']['editor'], got)


if __name__ == '__main__':
    if '--child' in sys.argv: child()
    else: unittest.main()
