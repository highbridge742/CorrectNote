# -*- coding: utf-8 -*-
"""検索の窓が開いたまま、本文で範囲を選んで Ctrl+F: 選んだ字が検索欄に入り、焦点は検索欄（字は全部選んだ形）。続く Enter で
「次を検索」（2026-12-01 14:06Z うにさん「検索ウインドウを開いたまま、範囲選択してCtrl+Fで検索欄に入れたら、次にエンターで次を
検索を実行するようにする」・CN_FIND_REFOCUS_ENTRY）。
前は窓の焦点を窓そのもの（dlg.focus_force）に移すだけで、検索欄に焦点が無く、Enter は検索欄の束縛（次を検索）へ届かなかった。
・Enter で本文に改行を入れない
・窓が閉じている時の Ctrl+F（開く）は今まで通り
CN_FIND_REFOCUS_ENTRY=0 で前の形。写しのフォルダ・作った文。"""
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
    assert (here / '.ui-find-ctrl-f-test-isolated').is_file()
    rows = ['会議の資料を作る。', '駅前の店で昼ご飯。', '会議の時間を決める。', '手紙を書いた。', '会議は明日です。']
    (here / 'settings.json').write_text(json.dumps(dict(layout='split', input_method='kana', input_method_auto=False)), encoding='utf-8')
    (here / 'session.json').write_text(json.dumps(dict(version=1, active=0, tabs=[new_tab(text='\n'.join(rows))]),
                                                  ensure_ascii=False), encoding='utf-8')
    root = tk.Tk(); errors = []
    root.report_callback_exception = lambda *e: errors.append(''.join(traceback.format_exception(*e)))

    def pump(seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            root.update(); time.sleep(0.005)
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *a: None):
        a = app.CorrectNoteApp(root)
        root.geometry('900x600+40+40')
        pump(3)
        ed = a.editor
        got = {}
        for mode in ('0', ''):
            os.environ['CN_FIND_REFOCUS_ENTRY'] = mode
            out = {}
            a._close_find_dialog() if getattr(a, '_find_dialog', None) is not None else None
            pump(0.3)
            ed.focus_force(); ed.mark_set('insert', '1.0'); ed.tag_remove('sel', '1.0', 'end'); pump(0.2)
            a.open_find_dialog(False); pump(0.5)                         # 窓が閉じている時の Ctrl+F（開く）
            out['open_focus_entry'] = root.focus_get() is a._find_entry
            ed.focus_force(); pump(0.3)
            ed.tag_add('sel', '1.0', '1.2')                              # 本文で「会議」を選ぶ
            ed.mark_set('insert', '1.2')
            before = ed.get('1.0', 'end-1c')
            a.open_find_dialog(False); pump(0.5)                         # 開いたまま Ctrl+F
            focus = root.focus_get()
            out['query'] = a._find_query.get() == '会議'
            out['focus_entry'] = focus is a._find_entry
            try:
                out['all_selected'] = bool(a._find_entry.selection_present()) and a._find_entry.index('sel.first') == 0 \
                    and a._find_entry.index('sel.last') == len('会議')
            except Exception:
                out['all_selected'] = False
            target = focus if focus is not None else a._find_dialog
            target.event_generate('<Return>'); pump(0.5)                 # Enter
            out['text_same'] = ed.get('1.0', 'end-1c') == before
            sel = ed.tag_ranges('sel')
            out['found_row'] = int(str(sel[0]).split('.')[0]) if sel else None
            got[mode or 'new'] = out
        assert not errors, errors
        print('FIND_CTRL_F', json.dumps(got), flush=True)
        a._on_close()


class FindCtrlF(unittest.TestCase):
    def test_enter_finds_next(self):
        from bundle_manifest import NAMES
        source = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix='correctnote-find-ctrl-f-') as directory:
            dest = Path(directory).resolve()
            for entry in source.iterdir():
                if entry.is_file() and (entry.suffix == '.py' or entry.name in NAMES):
                    shutil.copy2(entry, dest / entry.name)
            (dest / '.ui-find-ctrl-f-test-isolated').touch()
            run = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(dest / Path(__file__).name), '--child'],
                                 cwd=dest, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 encoding='utf-8', errors='replace', timeout=400)
            self.assertEqual(run.returncode, 0, run.stdout[-3000:])
            line = [l for l in run.stdout.splitlines() if l.startswith('FIND_CTRL_F ')]
            self.assertTrue(line, run.stdout[-3000:])
            got = json.loads(line[0][len('FIND_CTRL_F '):])
            new = got['new']
            self.assertTrue(new['open_focus_entry'], got)                # 閉じている時は今まで通り検索欄へ
            self.assertTrue(new['query'], got)
            self.assertTrue(new['focus_entry'], got)
            self.assertTrue(new['all_selected'], got)
            self.assertTrue(new['text_same'], got)                        # 本文に改行を入れない
            self.assertEqual(new['found_row'], 3, got)                    # 次の「会議」（3行目）
            self.assertFalse(got['0']['focus_entry'] and got['0']['found_row'] == 3, got)   # 前の形は次を検索しなかった


if __name__ == '__main__':
    if '--child' in sys.argv: child()
    else: unittest.main()
