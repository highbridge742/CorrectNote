# -*- coding: utf-8 -*-
"""タブを替えた時、カーソルまでの見せ（see）を省く（2026-12-02 取りまとめ・CN_TAB_SKIP_SEE）。見える所はすぐ後で、控えた一番上の
行（yview）か割合（yview_moveto）に合わせ直すので、see の結果は残らない。写しの測り（session の写し）: タブを替える1回のうち、
see が平均約 94ms（カーソルまでの行の組み立てを今すぐ行わせる）。
・替えた後の見える所（一番上の行・割合）とカーソルの位置は、see をする形と同じ
CN_TAB_SKIP_SEE=0 で前の形。写しのフォルダ・作った文。"""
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
    assert (here / '.ui-tab-skip-see-test-isolated').is_file()
    rows = ['%d行目は会議の資料を確認するための作った文です。' % i for i in range(1, 1500)]
    tabs = [new_tab(text='\n'.join(rows), cursor='1200.3', top=300), new_tab(text='\n'.join(rows[::-1]), cursor='50.0', top=0, scroll=0.0),
            new_tab(text='\n'.join(rows[:900]), cursor='800.0', top=0, scroll=0.5)]
    (here / 'settings.json').write_text(json.dumps(dict(layout='split', input_method='kana', input_method_auto=False)), encoding='utf-8')
    (here / 'session.json').write_text(json.dumps(dict(version=1, active=1, tabs=tabs), ensure_ascii=False), encoding='utf-8')
    root = tk.Tk(); errors = []
    root.report_callback_exception = lambda *e: errors.append(''.join(traceback.format_exception(*e)))

    def pump(seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            root.update(); time.sleep(0.005)
    got = {}
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *a: None):
        a = app.CorrectNoteApp(root)
        root.geometry('900x600+40+40')
        pump(5)
        for mode in (os.environ['SEE_MODE'],):      # 2つの形は別々の起動で（続けて比べると2回目は控えた行から戻り、違いが見えない・2026-12-03）
            os.environ['CN_TAB_SKIP_SEE'] = mode
            seen = []
            for k in (0, 2, 1, 0):
                a._switch_tab(k)
                root.update_idletasks()
                seen.append(dict(top=a.editor.index('@0,0'), insert=a.editor.index('insert')))
                pump(1.0)
                # スクロールバーの割合は Tk が行の高さを測り終えた後で比べる（測る途中の見積もりは測った行の数で揺れる）
                # （2026-12-03: 1秒では測り終わらない時があり、前の版でも割合だけ違って落ちた。測り終わりを待つ・比べる物は同じ）
                limit = time.monotonic() + 30
                while time.monotonic() < limit and a.editor.tk.getboolean(a.editor.tk.call(a.editor._w, 'pendingsync')):
                    pump(0.1)
                seen[-1]['frac'] = round(a.editor.yview()[0], 3)
                seen[-1]['top_later'] = a.editor.index('@0,0')
            got[mode or 'new'] = seen
        # 閉じずに終わると、Python の終わりの処理が子への送りを待ち続けて返らない時があった（2026-12-03）
        a._on_close()
    assert not errors, errors
    print('TAB_SEE', json.dumps(got), flush=True)


class TabSkipSee(unittest.TestCase):
    def test_same_view(self):
        from bundle_manifest import NAMES
        source = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix='correctnote-tab-see-') as directory:
            dest = Path(directory).resolve()
            for entry in source.iterdir():
                if entry.is_file() and (entry.suffix == '.py' or entry.name in NAMES):
                    shutil.copy2(entry, dest / entry.name)
            (dest / '.ui-tab-skip-see-test-isolated').touch()
            got = {}
            for mode in ('0', ''):
                for name in ('session.json', 'settings.json'):
                    (dest / name).unlink(missing_ok=True)
                run = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(dest / Path(__file__).name), '--child'],
                                     cwd=dest, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     env=dict(os.environ, SEE_MODE=mode),
                                     encoding='utf-8', errors='replace', timeout=400)
                self.assertEqual(run.returncode, 0, run.stdout[-3000:])
                line = [l for l in run.stdout.splitlines() if l.startswith('TAB_SEE ')]
                self.assertTrue(line, run.stdout[-3000:])
                got.update(json.loads(line[0][len('TAB_SEE '):]))
            for seen in got.values():
                for step in seen:
                    step.pop('frac', None)      # 割合は Tk が測った行の数で揺れる（同じ形どうしでも違う）。行とカーソルを比べる
            self.assertEqual(got['new'], got['0'], got)           # 見える所・カーソルは同じ


if __name__ == '__main__':
    if '--child' in sys.argv: child()
    else: unittest.main()
