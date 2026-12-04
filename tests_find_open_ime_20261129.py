# -*- coding: utf-8 -*-
"""検索の窓を出してすぐに打った字が、変換されずに確定される（2026-11-29 03:19Z うにさん「検索欄を出してすぐに文字を打つと、
無変換で確定される。」）を調べる記録と、その直しの試験。写しのアプリ（作った文）で、本文を打った直後に Ctrl+F の道（_open_find_dialog_guarded）で
検索の窓を出し、出してから 1.5秒の間に、焦点（Tk と Windows）・IME の文脈（HIMC）・IME の開閉と変換の状態・アプリが焦点を
移す呼び出し・アプリが IME に確定を頼む呼び出しを 5ms ごとに書き留める。キーは送らない。"""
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
    import ctypes
    from ctypes import wintypes as W
    import tkinter as tk
    from unittest.mock import Mock, patch
    import app
    import ime_watch
    from session import new_tab
    here = Path.cwd().resolve()
    assert (here / '.ui-find-ime-test-isolated').is_file()
    tabs = [new_tab(text='資料の行です。\n会議の予定を確認します。')]
    (here / 'settings.json').write_text(json.dumps(dict(layout='split', input_method='kana', input_method_auto=False)),
                                        encoding='utf-8')
    (here / 'session.json').write_text(json.dumps(dict(version=1, active=0, tabs=tabs), ensure_ascii=False),
                                       encoding='utf-8')
    root = tk.Tk()
    errors = []
    root.report_callback_exception = lambda *e: errors.append(''.join(traceback.format_exception(*e)))
    u32 = ctypes.WinDLL('user32')
    imm = ctypes.WinDLL('imm32')
    u32.GetFocus.restype = W.HWND
    u32.GetActiveWindow.restype = W.HWND
    u32.GetAncestor.restype = W.HWND
    u32.GetAncestor.argtypes = [W.HWND, W.UINT]
    imm.ImmGetContext.restype = W.HANDLE
    imm.ImmGetContext.argtypes = [W.HWND]
    imm.ImmReleaseContext.argtypes = [W.HWND, W.HANDLE]
    imm.ImmGetOpenStatus.argtypes = [W.HANDLE]
    imm.ImmGetConversionStatus.argtypes = [W.HANDLE, ctypes.POINTER(W.DWORD), ctypes.POINTER(W.DWORD)]
    t0 = [time.perf_counter()]
    calls = []

    def note(kind, **kw):
        calls.append(dict(t=round((time.perf_counter() - t0[0]) * 1000), kind=kind, **kw))

    def where():
        import traceback as tb
        frames = [f for f in tb.extract_stack()[:-2] if 'tkinter' not in f.filename]
        return ' < '.join('%s:%d' % (os.path.basename(f.filename), f.lineno) for f in frames[-4:])
    real_focus_set, real_focus_force = tk.Misc.focus_set, tk.Misc.focus_force

    def focus_set(self):
        note('focus_set', w=str(self), at=where())
        return real_focus_set(self)

    def focus_force(self):
        note('focus_force', w=str(self), at=where())
        return real_focus_force(self)
    tk.Misc.focus_set = tk.Misc.focus = focus_set
    tk.Misc.focus_force = focus_force
    real_complete = ime_watch.complete_composition

    def complete(hwnd):
        note('complete_composition', hwnd=int(hwnd or 0), at=where())
        return real_complete(hwnd)
    ime_watch.complete_composition = complete

    def pump(seconds, sample=None):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            root.update()
            if sample:
                sample()
            time.sleep(0.005)
    timeline = []
    out = dict(timeline=timeline, calls=calls)
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), patch.object(app.CorrectNoteApp, '_learn_now', lambda *a: None), \
            patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *a: None):
        a = app.CorrectNoteApp(root)
        pump(3.0)
        names = {}

        def name_of(hwnd):
            if not hwnd:
                return None
            if hwnd in names:
                return names[hwnd]
            label = None
            for w in [root, a.editor] + ([a._find_dialog] if getattr(a, '_find_dialog', None) else []) + \
                    ([a._find_entry] if getattr(a, '_find_entry', None) else []):
                try:
                    if int(w.winfo_id()) == hwnd:
                        label = str(w)
                    elif int(u32.GetAncestor(w.winfo_id(), 2)) == hwnd:      # GA_ROOT（外枠）
                        label = 'frame-of-' + str(w)
                except Exception:
                    pass
                if label:
                    break
            if label:
                names[hwnd] = label
            return label or hex(hwnd)
        last = [None]

        def sample():
            hwnd = u32.GetFocus() or 0
            himc = imm.ImmGetContext(hwnd) if hwnd else None
            opened = conv = None
            if himc:
                c, s = W.DWORD(), W.DWORD()
                opened = int(imm.ImmGetOpenStatus(himc))
                if imm.ImmGetConversionStatus(himc, ctypes.byref(c), ctypes.byref(s)):
                    conv = int(c.value)
                imm.ImmReleaseContext(hwnd, himc)
            try:
                tkf = str(root.focus_get())
            except Exception:
                tkf = '?'
            visible = None
            d = getattr(a, '_find_dialog', None)
            if d is not None:
                try:
                    visible = bool(u32.IsWindowVisible(u32.GetAncestor(d.winfo_id(), 2)))
                except Exception:
                    visible = None
            state = (name_of(hwnd), int(himc or 0), opened, conv, tkf, name_of(u32.GetActiveWindow() or 0), visible)
            if state != last[0]:
                last[0] = state
                timeline.append(dict(t=round((time.perf_counter() - t0[0]) * 1000), focus=state[0], himc=state[1],
                                     open=state[2], conv=state[3], tk=state[4], active=state[5], visible=state[6]))
        a.editor.focus_set()
        pump(0.3)
        a.editor.insert('insert', 'あ')
        a._last_editor_change_at = time.monotonic()     # 本文を打った直後
        calls.clear()
        t0[0] = time.perf_counter()
        sample()
        a._open_find_dialog_guarded(False)
        note('opened_call_returned')
        pump(1.5, sample)
        out['dialog'] = str(getattr(a, '_find_dialog', None))
        assert not errors, errors
        print('FINDIME', json.dumps(out, ensure_ascii=False), flush=True)
        a._close_find_dialog()
        a._on_close()


class FindOpenIme(unittest.TestCase):
    def run_child(self, env):
        from bundle_manifest import NAMES
        source = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix='correctnote-find-ime-') as directory:
            dest = Path(directory).resolve()
            for entry in source.iterdir():
                if entry.is_file() and (entry.suffix == '.py' or entry.name in NAMES):
                    shutil.copy2(entry, dest / entry.name)
            (dest / '.ui-find-ime-test-isolated').touch()
            run = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(dest / Path(__file__).name), '--child'],
                                 cwd=dest, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 encoding='utf-8', errors='replace', timeout=300, env=dict(os.environ, **env))
            self.assertEqual(run.returncode, 0, run.stdout[-3000:])
            line = [l for l in run.stdout.splitlines() if l.startswith('FINDIME ')]
            self.assertTrue(line, run.stdout[-3000:])
            return json.loads(line[0][len('FINDIME '):])

    def test_dialog_takes_focus_at_once(self):
        # 本文を打った直後の Ctrl+F でも、IME が変換中でなければ、検索欄へすぐに焦点を移す（tests_find_guard_ime_20261129・
        # CN_FIND_GUARD_IME）。前の形では、窓へ焦点を移すのが押してから 0.44秒後、Windows の焦点は 0.57〜0.6秒後だった
        got = self.run_child({})
        sets = [c['t'] for c in got['calls'] if c['kind'] == 'focus_set' and 'markedentry' in c.get('w', '')]
        moved = [r['t'] for r in got['timeline'] if r['focus'] == '.!toplevel']
        self.assertTrue(sets and sets[0] < 150, got)
        self.assertTrue(moved and moved[0] < 350, got)
        print('TIMELINE', json.dumps(got, ensure_ascii=False, indent=0))
        if os.environ.get('FINDIME_OUT'):
            Path(os.environ['FINDIME_OUT']).write_text(json.dumps(got, ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    if '--child' in sys.argv:
        child()
    else:
        unittest.main()
