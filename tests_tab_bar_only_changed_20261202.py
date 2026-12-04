# -*- coding: utf-8 -*-
"""タブの帯の描き直しで、値の変わった部品だけを configure する（2026-12-02 取りまとめ・CN_TAB_BAR_ONLY_CHANGED）。
タブを替える1回で、全部のタブの部品（枠・下線・名前・閉じる）を同じ値でも configure し直していた（同じ値でも Tk は部品の
大きさを測り直す）。
・替えた後のタブの帯の見た目（名前・地の色・字の色・下線の色）は前の形と同じ
・何も変わらない描き直しの configure は、名前の部品（絵文字を色付きにする所が触る）だけ
CN_TAB_BAR_ONLY_CHANGED=0 で前の形。写しのフォルダ・作った文。"""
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
    assert (here / '.ui-tab-bar-changed-test-isolated').is_file()
    tabs = [new_tab(text='%d番目のタブの文です。' % i) for i in range(8)]
    (here / 'settings.json').write_text(json.dumps(dict(layout='split', input_method='kana', input_method_auto=False)), encoding='utf-8')
    (here / 'session.json').write_text(json.dumps(dict(version=1, active=0, tabs=tabs), ensure_ascii=False), encoding='utf-8')
    root = tk.Tk(); errors = []
    root.report_callback_exception = lambda *e: errors.append(''.join(traceback.format_exception(*e)))

    def pump(seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            root.update(); time.sleep(0.005)
    got = {}
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *a: None):
        a = app.CorrectNoteApp(root)
        root.geometry('1000x600+40+40')
        pump(4)
        for mode in ('0', ''):
            os.environ['CN_TAB_BAR_ONLY_CHANGED'] = mode
            calls = []
            for w in a._tab_widgets:
                for part in ('frame', 'line', 'label', 'close'):
                    widget = w[part]
                    real = widget.configure
                    widget.configure = (lambda real=real: (lambda *x, **k: (calls.append(1), real(*x, **k))[1]))()
            a._switch_tab(3)
            pump(0.5)
            del calls[:]
            t = time.perf_counter()
            a._refresh_tab_bar()
            ms = round((time.perf_counter() - t) * 1000, 1)
            a._switch_tab(5)
            pump(0.5)
            look = [dict(text=str(w['label'].cget('text')), bg=str(w['label'].cget('bg')), fg=str(w['label'].cget('fg')),
                         line=str(w['line'].cget('bg')), frame=str(w['frame'].cget('bg'))) for w in a._tab_widgets]
            got[mode or 'new'] = dict(same_refresh_calls=len(calls), ms=ms, look=look)
            for w in a._tab_widgets:
                for part in ('frame', 'line', 'label', 'close'):
                    try:
                        del w[part].configure
                    except AttributeError:
                        pass
        assert not errors, errors
        print('TAB_BAR', json.dumps(got, ensure_ascii=False), flush=True)
        a._on_close()


class TabBarOnlyChanged(unittest.TestCase):
    def test_same_look_fewer_configures(self):
        from bundle_manifest import NAMES
        source = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix='correctnote-tab-bar-') as directory:
            dest = Path(directory).resolve()
            for entry in source.iterdir():
                if entry.is_file() and (entry.suffix == '.py' or entry.name in NAMES):
                    shutil.copy2(entry, dest / entry.name)
            (dest / '.ui-tab-bar-changed-test-isolated').touch()
            run = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(dest / Path(__file__).name), '--child'],
                                 cwd=dest, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 encoding='utf-8', errors='replace', timeout=300)
            self.assertEqual(run.returncode, 0, run.stdout[-3000:])
            line = [l for l in run.stdout.splitlines() if l.startswith('TAB_BAR ')]
            self.assertTrue(line, run.stdout[-3000:])
            got = json.loads(line[0][len('TAB_BAR '):])
            old, new = got['0'], got['new']
            self.assertEqual(new['look'], old['look'], got)                    # 見た目は同じ
            self.assertGreaterEqual(old['same_refresh_calls'], 8 * 4, got)     # 前の形は全部の部品を掛け直した
            # 何も変わらない描き直しでは、名前の絵文字を色付きにする所（emoji_widgets.label）が触る名前の部品だけ
            self.assertLessEqual(new['same_refresh_calls'], 8, got)
            self.assertLess(new['same_refresh_calls'], old['same_refresh_calls'], got)


if __name__ == '__main__':
    if '--child' in sys.argv: child()
    else: unittest.main()
