# -*- coding: utf-8 -*-
"""分割表示で行を別の所へ移した後、打った行の答えだけを描く道（_refresh_typed_row）が、移した元の行を描き直さずに残していた
（2026-12-07 取りまとめ・うにさん「誤判定」タブ: 左 15「見して」16〜19 空 20「チーム分けしよーっ」、右 15「チーム分けしよーっ」
16「見して」17〜19 空 20「チーム分けしよーっ」・行の状態の表で 15・16 が「右の欄＝不一致」）。
正体: 本文の編集を見張る所（analysis_work_app.install の edited）が、描いた姿の控え（_display_state）を編集に合わせて動かす
（ui_projection.rebase・編集の端の行は前の答えのまま残す）。ところが補正欄そのものはまだ前の並び。行の数が変わらない移し
（切り取り→貼り付け・ドラッグの移動）の後に、全面の描き直しより先に「1行だけの描き直し」が走ると、控えと今の答えを比べて
違う行（貼った先の行）だけを描き直し、控えの上では描けている事になった移した元の行は、補正欄に前の字が残った。
・1行だけの描き直しの前に、補正欄の各行がどの行の字を描いているか（_result_sources）を今の本文と比べ、描き直す行の外で
  違う行があれば全面で描き直す
CN_PANE_SOURCES_CHECK=0 で前の形。写しのフォルダ・作った文。"""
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


def make_rows():
    rows = []
    for i in range(40):
        rows.append(['手紙を書いてポストに入れた%d。' % i, '駅前の店で昼ご飯を食べた%d。' % i,
                     '会議の資料を明日までにまとめておきます%d。' % i, ''][i % 4])
    rows[14] = 'チーム分けしよーっ'
    rows[15] = '見して'
    rows[16] = rows[17] = rows[18] = rows[19] = ''
    return rows


def child():
    import tkinter as tk
    from unittest.mock import Mock, patch
    import app, analysis_input
    from session import new_tab
    here = Path.cwd().resolve()
    assert (here / '.ui-pane-moved-test-isolated').is_file()
    rows = make_rows()
    (here / 'settings.json').write_text(json.dumps(dict(layout='split', input_method='kana', input_method_auto=False)),
                                        encoding='utf-8')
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

    def finished():
        return (a.line_results and a._analyze_pos >= len(a._analyze_todo or ())
                and not any(r.get('pending') for r in a.line_results))
    got = {}
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), \
            patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *x: None):
        a = app.CorrectNoteApp(root)
        root.geometry('900x600+40+40')
        assert pump(120, finished), 'analysis did not finish'
        pump(1.0)
        ed, rv = a.editor, a.result_view
        mode = os.environ.get('CN_PANE_SOURCES_CHECK', '')
        if True:
            source = ed.get('1.0', 'end-1c').split('\n')
            pane = rv.get('1.0', 'end-1c').split('\n')
            assert len(source) == len(pane) == len(a.line_results), (len(source), len(pane))
            answer = {r['original']: r for r in a.line_results}
            painted = {line: shown for line, shown in zip(source, pane)}
            # 15行目（チーム分けしよーっ）を切り取り、元の20行目の頭へ貼る（行の数は変わらない）。間で描かない
            line = ed.get('15.0', '16.0')
            ed.delete('15.0', '16.0')
            ed.insert('19.0', line)
            now = ed.get('1.0', 'end-1c').split('\n')
            # 打った行の答えが届いた所: 答えは今の本文の並びで全部そろっている。1行だけの描き直しの道で描く
            a.line_results = [answer[x] for x in now]
            with patch.object(analysis_input, 'defer_display', lambda *x: False):
                a._analyze_typed_pass = True
                try:
                    a._refresh_after_analysis(learn=False)
                finally:
                    a._analyze_typed_pass = False
            shown = rv.get('1.0', 'end-1c').split('\n')
            bad = [(i + 1, x, y) for i, (x, y) in enumerate(zip(now, shown)) if painted[x] != y]
            got[mode or 'new'] = dict(left=now[13:21], right=shown[13:21], bad=bad, rows=[len(now), len(shown)])
        assert not errors, errors
        print('PANE_MOVED', json.dumps(got, ensure_ascii=False), flush=True)
        a._on_close()


class PaneMovedRows(unittest.TestCase):
    def test_moved_rows_are_redrawn(self):
        from bundle_manifest import NAMES
        source = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix='correctnote-pane-moved-') as directory:
            dest = Path(directory).resolve()
            for entry in source.iterdir():
                if entry.is_file() and (entry.suffix == '.py' or entry.name in NAMES):
                    shutil.copy2(entry, dest / entry.name)
            (dest / '.ui-pane-moved-test-isolated').touch()
            got = {}
            for mode in ('0', ''):      # 形ごとに新しいアプリで（同じアプリで続けると、前の形の後始末で控えの姿が変わる）
                for name in ('session.json', 'settings.json'):
                    if (dest / name).exists():
                        (dest / name).unlink()
                run = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(dest / Path(__file__).name), '--child'],
                                     cwd=dest, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     env=dict(os.environ, CN_PANE_SOURCES_CHECK=mode),
                                     encoding='utf-8', errors='replace', timeout=400)
                self.assertEqual(run.returncode, 0, run.stdout[-3000:])
                line = [l for l in run.stdout.splitlines() if l.startswith('PANE_MOVED ')]
                self.assertTrue(line, run.stdout[-3000:])
                got.update(json.loads(line[0][len('PANE_MOVED '):]))
            self.assertTrue(got['0']['bad'], got)                    # 前の形: 移した元の行に前の字が残る
            self.assertEqual(got['new']['bad'], [], got)             # 今の形: 補正欄の全行が今の本文の並び
            self.assertEqual(got['new']['rows'][0], got['new']['rows'][1], got)


if __name__ == '__main__':
    if '--child' in sys.argv: child()
    else: unittest.main()
