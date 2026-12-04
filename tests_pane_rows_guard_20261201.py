# -*- coding: utf-8 -*-
"""補正欄の行の数が答えの行の数と違ったら、全面で組み直す（2026-12-01 うにさん「誤判定」タブ・CN_PANE_ROWS_GUARD）。
うにさんの画面: メモ欄の 23〜26 は空の行、補正欄では 23〜25 だけが空の行で、26行目から下が1行ずつ上にずれたまま残った
（行の状態の「右の欄」は 26行から下が不一致）。1行だけ描き直す道（_refresh_typed_row）の「描くものが無い」は、欄の行の数を
見ずに返っていたので、ずれた補正欄はそのまま残った。
・補正欄から空の行を1つ消した姿を作り、解析の終わり（描くものが無い）を通すと、補正欄が答えどおりに戻る
・行の状態の表を作った時に、右の欄が不一致で行の数が違えば組み直す
・CN_PANE_ROWS_GUARD=0 で前の形（ずれたまま）
写しのフォルダ・作った文。"""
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
    import app
    from session import new_tab
    here = Path.cwd().resolve()
    assert (here / '.ui-pane-rows-guard-test-isolated').is_file()
    rows = ['会議の資料を明日までに作っておく。'] * 22 + ['', '', '', ''] + ['えきまえのみせでひるごはんをたべた', '手紙を書いてポストに入れた。'] * 6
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
    import ui_projection, row_state
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), patch.object(app.CorrectNoteApp, '_learn_now', lambda *a: None), \
            patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *a: None):
        a = app.CorrectNoteApp(root)
        root.geometry('900x600+40+40')
        assert pump(120, lambda: a.line_results and a._analyze_pos >= len(a._analyze_todo or ()) and
                    not any(r.get('pending') for r in a.line_results)), 'analysis did not finish'
        pump(1.0)
        rv = a.result_view

        def pane_rows():
            return int(rv.index('end-1c').split('.')[0])

        def lose_blank_row():
            ui_projection.start_writing(rv)
            rv.delete('26.0', '27.0')            # 空の行を1つ消す（うにさんの画面の形）
            ui_projection.stop_writing(rv)
        got = {}
        for mode in ('0', ''):
            os.environ['CN_PANE_ROWS_GUARD'] = mode
            a._render_corrected(); pump(0.3)
            before = pane_rows()
            lose_blank_row()
            lost = pane_rows()
            a._analyze_typed_pass = True
            a._refresh_after_analysis(learn=True); pump(0.5)
            a._analyze_typed_pass = False
            after_refresh = pane_rows()
            same_text = rv.get('1.0', 'end-1c') == '\n'.join(a.line_texts)
            # 行の状態の表から
            a._render_corrected(); pump(0.3)
            lose_blank_row()
            row_state.table(a, list(range(20, 30)))
            pump(0.5)
            got[mode or 'new'] = dict(before=before, lost=lost, after_refresh=after_refresh, same_text=same_text,
                                      after_table=pane_rows(), editor=int(a.editor.index('end-1c').split('.')[0]))
        assert not errors, errors
        print('PANE_ROWS', json.dumps(got), flush=True)
        a._on_close()


class PaneRowsGuard(unittest.TestCase):
    def test_mended(self):
        from bundle_manifest import NAMES
        source = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix='correctnote-pane-rows-') as directory:
            dest = Path(directory).resolve()
            for entry in source.iterdir():
                if entry.is_file() and (entry.suffix == '.py' or entry.name in NAMES):
                    shutil.copy2(entry, dest / entry.name)
            (dest / '.ui-pane-rows-guard-test-isolated').touch()
            run = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(dest / Path(__file__).name), '--child'],
                                 cwd=dest, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 encoding='utf-8', errors='replace', timeout=400)
            self.assertEqual(run.returncode, 0, run.stdout[-3000:])
            line = [l for l in run.stdout.splitlines() if l.startswith('PANE_ROWS ')]
            self.assertTrue(line, run.stdout[-3000:])
            got = json.loads(line[0][len('PANE_ROWS '):])
            old, new = got['0'], got['new']
            self.assertEqual(new['before'], new['editor'])
            self.assertEqual(new['lost'], new['editor'] - 1)
            self.assertEqual(new['after_refresh'], new['editor'])          # 解析の終わりで組み直した
            self.assertTrue(new['same_text'])
            self.assertEqual(new['after_table'], new['editor'])            # 行の状態の表からも組み直した
            self.assertEqual(old['after_refresh'], old['editor'] - 1)      # 前の形はずれたまま
            self.assertEqual(old['after_table'], old['editor'] - 1)


if __name__ == '__main__':
    if '--child' in sys.argv: child()
    else: unittest.main()
