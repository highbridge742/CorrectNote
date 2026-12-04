# -*- coding: utf-8 -*-
"""三点リーダー（… ‥）・閉じ括弧（） 」 』 】 〕 ］ ｝ 》 ＞ ) ] ＞ >）の後でも予測候補の一覧を開く（2026-11-24 うにさん「…　や、　）の
次にカーソルがあると、予測候補が開かない。開くようにする」）。中身は文の終わり・読点の後と同じく、クリップボード →
近くの行で多い名詞。接続詞は出さない。F5 は左の語の再変換に回らない。CN_PREDICT_AFTER_CLOSER=0 で前の形。
前半は自分の Text の窓だけ、後半はアプリを試しの写し（作った例文）で子として起こす（窓は画面の外）。"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import unittest
from pathlib import Path
from unittest import mock

import f5_predict as F

ENDS = ('…', '‥', '）', '」', ')', '』', '】', '》', ']')
CONJ = set(F.CONJ_DEFAULT) | set(F.CONJ_AFTER_COMMA)


class AfterCloserPure(unittest.TestCase):
    def setUp(self):
        import tkinter as tk
        import ime_watch
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.w = tk.Text(self.root)
        F.set_provider(None)
        p = mock.patch.object(ime_watch, 'wide_input', lambda hwnd: None)
        p.start()
        self.addCleanup(p.stop)

    def at_end(self, text):
        self.w.delete('1.0', 'end')
        self.w.insert('1.0', text)
        self.w.mark_set('insert', 'end-1c')
        before = self.w.get('insert linestart', 'insert')
        row = int(self.w.index('insert').split('.')[0])
        return F.candidates(None, self.w, row, len(before), before)

    def test_clipboard_and_nouns(self):
        for end in ENDS:
            text = '会議の資料を確認します。' + chr(10) + '会議の予定を連絡します。予定' + end
            with mock.patch.object(F, 'clipboard_text', lambda app: '議事録'):
                got = self.at_end(text)
            self.assertEqual(got[:1], ['議事録'], (end, got))
            self.assertIn('会議', got, (end, got))
            self.assertFalse(set(got) & CONJ, (end, got))
            self.assertTrue(F.ends_sentence_here('予定' + end), end)       # F5 を左の語の再変換に回さない

    def test_switch_back(self):
        with mock.patch.dict(os.environ, {'CN_PREDICT_AFTER_CLOSER': '0'}):
            self.assertFalse(F.ends_sentence_here('予定…'))
            self.assertFalse(F.after_closer('予定）'))
        self.assertFalse(F.after_closer('予定です'))


def child():
    import tkinter as tk
    from types import SimpleNamespace as NS
    from unittest.mock import Mock, patch
    import app
    import auto_candidates as AC
    from session import new_tab
    here = Path.cwd().resolve()
    assert (here / '.ui-after-closer-test-isolated').is_file()
    (here / 'settings.json').write_text(json.dumps(dict(layout='split', input_method='kana', input_method_auto=False)),
                                        encoding='utf-8')
    rows = ['会議の資料を確認します。', '会議の予定を連絡します。'] + ['予定の会議' + e for e in ('…', '‥', '）', '」', ')')]
    (here / 'session.json').write_text(json.dumps(dict(version=1, active=0, tabs=[new_tab(text=chr(10).join(rows))]),
                                                  ensure_ascii=False), encoding='utf-8')
    root = tk.Tk(); errors = []
    root.report_callback_exception = lambda *e: errors.append(''.join(traceback.format_exception(*e)))

    def pump(s, until=None):
        end = time.monotonic() + s
        while time.monotonic() < end:
            root.update(); time.sleep(0.005)
            if until is not None and until():
                return True
        return False
    out = {'auto': [], 'f5': [], 'texts': []}
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), patch.object(app.CorrectNoteApp, '_learn_now', lambda *a: None), \
            patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *a: None):
        import offscreen_window; offscreen_window.hold(root)
        a = app.CorrectNoteApp(root)
        offscreen_window.hold(root, '1000x600')
        pump(60, lambda: not a._foreground_analysis_pending() and len(a.line_results) >= len(rows) and all(a.line_results[:len(rows)]))
        pump(0.5)
        ed = a.editor
        ed.winfo_pointerxy = lambda: (-20000, -20000)
        app.monitor_work_area = lambda x, y: None
        import f5_predict
        focus = {'w': ed}
        with patch.object(root, 'focus_get', lambda: focus['w']), patch.object(f5_predict, 'clipboard_text', lambda app: 'クリップの字'):
            for r in range(3, len(rows) + 1):
                before_text = ed.get('1.0', 'end-1c')
                # 行の末尾の自動
                a._close_dropdown(); AC.close(a); a._line_end_dismissed = None
                ed.mark_set('insert', '%d.end' % r)
                a._last_edit_at = 0.0; a._auto_scroll_hold = False; a._auto_jump_hold = False; a._auto_settle = None
                a._auto_user_at = time.monotonic()
                opened = AC.line_end_check(a)
                parts = getattr(a, '_dropdown_parts', None) or {}
                items = list(parts['lb'].get(0, 'end')) if parts.get('lb') is not None else []
                out['auto'].append([bool(opened), parts.get('passive'), 'クリップの字' in items])
                # F5
                a._close_dropdown(); AC.close(a); pump(0.1)
                a._on_f2_candidates(NS(widget=ed, keysym=a.CANDIDATE_KEY, char='', state=0, keycode=0))
                pump(3.0, lambda: a._dropdown is not None)
                parts = getattr(a, '_dropdown_parts', None) or {}
                items = list(parts['lb'].get(0, 'end')) if parts.get('lb') is not None else []
                out['f5'].append([a._dropdown is not None, a._f5_predict is not None, 'クリップの字' in items])
                a._close_dropdown(); pump(0.1)
                out['texts'].append(ed.get('1.0', 'end-1c') == before_text)      # 左の語を書き換えていない
    out['errors'] = errors[:3]
    print('AFTER_CLOSER ' + json.dumps(out, ensure_ascii=False), flush=True)
    os._exit(0)


def run_child(test, env=None):
    from bundle_manifest import NAMES
    source = Path(__file__).resolve().parent
    if source == Path(r'C:\CorrectNote') or (source / 'vocabulary.json').exists():
        test.skipTest('写しの中で回す')
    with tempfile.TemporaryDirectory(prefix='correctnote-after-closer-') as directory:
        dest = Path(directory).resolve()
        for entry in source.iterdir():
            if entry.is_file() and (entry.suffix == '.py' or entry.name in NAMES):
                shutil.copy2(entry, dest / entry.name)
        (dest / '.ui-after-closer-test-isolated').touch()
        environ = dict(os.environ)
        environ.update(env or {})
        run = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(dest / Path(__file__).name), '--child'],
                             cwd=dest, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=environ,
                             encoding='utf-8', errors='replace', timeout=300)
        test.assertEqual(run.returncode, 0, run.stdout[-3000:])
        line = [l for l in run.stdout.splitlines() if l.startswith('AFTER_CLOSER ')]
        test.assertTrue(line, run.stdout[-3000:])
        return json.loads(line[0][len('AFTER_CLOSER '):])


class AfterCloserInTheApp(unittest.TestCase):
    def test_auto_and_f5_open(self):
        got = run_child(self)
        self.assertEqual(got['errors'], [], got)
        for auto in got['auto']:
            self.assertEqual(auto, [True, 'line_end', True], got)             # 行の末尾の自動で一覧が開く
        for f5 in got['f5']:
            self.assertEqual(f5, [True, True, True], got)                     # F5 で予測の一覧が開く
        self.assertTrue(all(got['texts']), got)                              # 左の語の再変換をしていない

    def test_switch_back(self):
        got = run_child(self, {'CN_PREDICT_AFTER_CLOSER': '0'})
        self.assertFalse(all(a[0] for a in got['auto']) and all(f[1] for f in got['f5']), got)   # 前の形: 開かない所がある


if __name__ == '__main__':
    if '--child' in sys.argv:
        child()
    else:
        unittest.main()
