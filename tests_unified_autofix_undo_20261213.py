# -*- coding: utf-8 -*-
"""統合表示で自動反映した行を Ctrl+Z で戻すと、また自動反映されて戻れなかった（2026-12-13 うにさん「統合モードで、
自動補正された際にUndoすると、元に戻るがまた自動補正され、Undoを繰り返しても戻れない。」）。
自動反映を戻した行の字は「断った字」（タブの autofix_declined2・_autofix_decline）として覚えていたが、見るのは打っていない
行に掛ける時だけで、打った印のある行（自分で打った行＝ふつうの場合）はまた書き換えていた。
・打った行を自動反映 → Ctrl+Z で元の字に戻る → 解き直しても元の字のまま
・もう一度 Ctrl+Z でさらに前（打つ前）へ戻れる
・Ctrl+Y でやり直すと、打った字 → 直した字の順に戻る（前は打った字をやり直した所で、影との違いから「打った」印が付いて
  また直った。写しで再現できたのはこの形）
・その行を打ち直して字が変われば、また自動反映が掛かる
CN_AUTOFIX_DECLINED_TYPED=0 で前の形。写しのフォルダ・作った文。"""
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

TYPED = 'てがみをかいてぽすとにいれた'
RETYPED = 'ぽすとにいれた'


def child():
    import tkinter as tk
    from unittest.mock import Mock, patch
    import app
    from session import new_tab
    here = Path.cwd().resolve()
    assert (here / '.ui-autofix-undo-isolated').is_file()
    (here / 'settings.json').write_text(json.dumps(dict(layout='unified', unified_autofix=True, input_method='kana',
                                                        input_method_auto=False)), encoding='utf-8')
    rows = ['前の行の文です%d。' % i for i in range(5)] + ['', '後の行です。']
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
                and not a._foreground_analysis_pending() and not any(r.get('pending') for r in a.line_results))

    def settle():
        pump(60, finished); pump(3.0); pump(60, finished); pump(1.0)
    out = {}
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), \
            patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *x: None):
        a = app.CorrectNoteApp(root)
        root.geometry('1000x600+40+40')
        assert pump(120, finished), 'analysis did not finish'
        e = a.editor
        row = 6

        def line():
            return e.get('%d.0' % row, '%d.end' % row)

        def type_row(text):
            e.edit_separator()
            e.delete('%d.0' % row, '%d.end' % row)
            e.insert('%d.0' % row, text)
            a._mark_typed(row, 0, len(text))
            e.mark_set('insert', '%d.end' % row)
            e.edit_separator()
            a._on_change()
            e.mark_set('insert', '1.0')         # カーソルの行は後回しになるので、打ち終えて上の行へ動いた形
            a._on_change()
            settle()

        def key(name):
            e.event_generate(name)
            a._on_change()
            settle()
        type_row(TYPED)
        out['fixed'] = line()
        a._on_change()          # 自動反映の後にもう一度解いた形（ほかの所を打つ・見回り）: 影が直した字になる
        settle()
        key('<<Undo>>')
        out['undo1'] = line()
        key('<<Undo>>')
        out['undo2'] = line()
        key('<<Redo>>')
        out['redo1'] = line()
        key('<<Redo>>')
        out['redo2'] = line()
        key('<<Undo>>')
        out['undo3'] = line()
        type_row(RETYPED)
        out['retyped'] = line()
        assert not errors, errors
        print('AUTOFIX_UNDO', json.dumps(out, ensure_ascii=False), flush=True)
        a._on_close()


def run_child(env_extra=None):
    from bundle_manifest import NAMES
    source = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix='correctnote-autofix-undo-') as directory:
        dest = Path(directory).resolve()
        for entry in source.iterdir():
            if entry.is_file() and (entry.suffix == '.py' or entry.name in NAMES):
                shutil.copy2(entry, dest / entry.name)
        (dest / '.ui-autofix-undo-isolated').touch()
        env = dict(os.environ); env.update(env_extra or {})
        run = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(dest / Path(__file__).name), '--child'],
                             cwd=dest, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                             encoding='utf-8', errors='replace', timeout=600)
        line = [l for l in run.stdout.splitlines() if l.startswith('AUTOFIX_UNDO ')]
        return run, (json.loads(line[0][len('AUTOFIX_UNDO '):]) if line else None)


class UnifiedAutofixUndo(unittest.TestCase):
    def test_undo_stays_undone(self):
        run, got = run_child()
        self.assertEqual(run.returncode, 0, run.stdout[-3000:])
        self.assertIsNotNone(got, run.stdout[-3000:])
        self.assertNotEqual(got['fixed'], TYPED, got)            # 打った行に自動反映が掛かった（前提）
        self.assertEqual(got['undo1'], TYPED, got)               # Ctrl+Z で打った字に戻り、解き直しても戻ったまま
        self.assertEqual(got['undo2'], '', got)                  # もう一度でさらに前（打つ前）
        self.assertEqual(got['redo1'], TYPED, got)               # Ctrl+Y で打った字
        self.assertEqual(got['redo2'], got['fixed'], got)        # もう一度で直した字
        self.assertEqual(got['undo3'], TYPED, got)
        self.assertNotEqual(got['retyped'], RETYPED, got)        # 打ち直して字が変われば、また自動反映が掛かる

    def test_switch_off_is_the_former_way(self):
        run, got = run_child({'CN_AUTOFIX_DECLINED_TYPED': '0'})
        self.assertEqual(run.returncode, 0, run.stdout[-3000:])
        self.assertIsNotNone(got, run.stdout[-3000:])
        # 前の形: 打つ前まで戻してから Ctrl+Y で打った字をやり直すと、断った字なのに影との違いで「打った」印が付き、
        # また直った（写しで再現できた形。うにさんの「Undoを繰り返しても戻れない」と同じ道）
        self.assertEqual(got['redo1'], got['fixed'], got)


if __name__ == '__main__':
    if '--child' in sys.argv: child()
    else: unittest.main()
