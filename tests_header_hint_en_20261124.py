# -*- coding: utf-8 -*-
"""欄の上の案内（メモ欄・補正欄の見出しの1行）が、英語表示でも日本語表示と同じ時に出る（2026-11-24 Store 登録の作業で
見つかった「英語表示にすると案内が出ず、空いた帯になる」）。日本語表示の案内は変えない。
アプリを試しの写し（作った例文）で子として起こす。窓は画面の外。"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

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
    body = chr(10).join('%d行目の本文です。' % i for i in range(1, 30))
    (here / 'settings.json').write_text(json.dumps(dict(layout='split', input_method='kana', input_method_auto=False,
                                                        language=os.environ.get('LANG_UI', 'ja'))), encoding='utf-8')
    (here / 'session.json').write_text(json.dumps(dict(version=1, active=0, tabs=[new_tab(text=body)]), ensure_ascii=False), encoding='utf-8')
    root = tk.Tk(); errors = []
    root.report_callback_exception = lambda *e: errors.append(''.join(traceback.format_exception(*e)))
    def pump(s):
        end = time.monotonic() + s
        while time.monotonic() < end:
            root.update(); time.sleep(0.005)
    out = {}
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), patch.object(app.CorrectNoteApp, '_learn_now', lambda *a: None), \
            patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *a: None):
        import offscreen_window; offscreen_window.hold(root)
        a = app.CorrectNoteApp(root)
        offscreen_window.hold(root, '1100x700')
        pump(5)
        def look():
            raw = lambda w: str(root.tk.call(w._w, 'cget', '-text'))         # 画面に出ている字（訳した後）
            import ui_lang
            return dict(editor=raw(a.editor_header), editor_shown=bool(a.editor_header.winfo_ismapped()),
                        result=raw(a.result_header), result_shown=bool(a.result_header.winfo_ismapped()),
                        editor_h=a.editor_header.winfo_height(), lang=ui_lang._lang)
        out['split'] = look()
        a.settings.set('layout', 'unified'); a._apply_layout(); pump(1.5)
        out['unified'] = look()
        a.settings.set('layout', 'split'); a._apply_layout(); pump(1.5)
        out['split_again'] = look()
        out['errors'] = errors[:3]
        open('child_out.json', 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False))
        os._exit(0)
if __name__ == '__main__':
    try:
        main()
    except Exception:
        open('child_out.json', 'w', encoding='utf-8').write(json.dumps({'error': traceback.format_exc()}))
        os._exit(1)
'''


def run_child(case, env_extra=None):
    here = Path(__file__).resolve().parent
    if here == Path(r'C:\CorrectNote') or (here / 'vocabulary.json').exists():
        case.skipTest('写しの中で回す')
    d = Path(tempfile.mkdtemp(prefix='cn-hinten-'))
    for e in here.iterdir():
        if e.is_file() and e.name not in ('settings.json', 'session.json', 'vocabulary.json', 'last_choice.json'):
            shutil.copy2(e, d / e.name)
    (d / 'zz_child.py').write_text(CHILD, encoding='utf-8')
    env = dict(os.environ); env.pop('PYTHONPATH', None); env.update(env_extra or {})
    subprocess.run([sys.executable, '-B', '-X', 'utf8', 'zz_child.py'], cwd=d, env=env, timeout=240,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    got = json.loads((d / 'child_out.json').read_text(encoding='utf-8'))
    shutil.rmtree(d, ignore_errors=True)
    case.assertNotIn('error', got, got.get('error'))
    if os.environ.get('CN_PROBE_OUT'):
        Path(os.environ['CN_PROBE_OUT']).write_text(json.dumps(got, ensure_ascii=False, indent=1), encoding='utf-8')
    return got


class HeaderHint(unittest.TestCase):
    def test_english(self):
        got = run_child(self, {'LANG_UI': 'en'})
        self.assertEqual(got['errors'], [], got)
        for k in ('split', 'unified', 'split_again'):
            self.assertTrue(got[k]['editor'].strip(), got)                # 英語の案内が空でない
            self.assertTrue(got[k]['editor_shown'], got)
            self.assertTrue(got[k]['editor'].isascii(), got)              # 英語
        self.assertTrue(got['split']['result'].strip() and got['split']['result_shown'], got)
        self.assertIn('Shows the text you typed', got['split']['editor'], got)
        self.assertIn('Right-click', got['unified']['editor'], got)

    def test_japanese_unchanged(self):
        got = run_child(self, {'LANG_UI': 'ja'})
        self.assertEqual(got['errors'], [], got)
        self.assertTrue(got['split']['editor'].startswith('入力したテキストを表示し'), got)
        self.assertTrue(got['unified']['editor'].startswith('確定済みの単語を右クリック'), got)
        self.assertTrue(got['split']['editor_shown'] and got['unified']['editor_shown'], got)


if __name__ == '__main__':
    unittest.main()
