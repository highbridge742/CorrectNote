# -*- coding: utf-8 -*-
"""再変換の右の欄（打ったキー・品詞の判定・補正の根拠）を、本物の部品の流れで確かめる（2026-11-27 09:26 JST うにさん
「右の欄は出ていません」「品詞の判定と根拠も右の欄に移します。一番上が入力キー」）。

アプリの写しを子のプロセスで起こし、IME の確定の流れを本物の部品でなぞる: 窓へ変換の始まり（WM_IME_STARTCOMPOSITION）
→ 打鍵の時計に打鍵 → 本文へ確定の字 → 確定の字と読み → 変換の終わり。確定の記録に打鍵が付き、語の再変換の欄の右に
「ka n ji」と品詞の判定が出ることを見る（本物の IME・ほかの窓は使わない。作った文）。
キーの記録は本文の控え（メモリの中だけ・保存しない）にあるので、アプリを開き直す前に打った語には出ない（その時は
キーの段を省き、品詞の判定と根拠だけを出す）。"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHILD = r'''
import json, os, time, traceback
from pathlib import Path


def main():
    here = Path.cwd().resolve()
    assert here != Path(r'C:\CorrectNote') and not (here / 'vocabulary.json').exists()
    import tkinter as tk
    from types import SimpleNamespace as NS
    from unittest.mock import Mock, patch
    text = '\n'.join(['作った文です。'] + ['%d行目の作った文です。' % i for i in range(2, 20)])
    from session import new_tab
    (here / 'settings.json').write_text(json.dumps(dict(layout=os.environ.get('LAYOUT', 'split'), input_method='romaji',
                                                        input_method_auto=False, show_pos_info=True, show_reason_info=True)),
                                       encoding='utf-8')
    (here / 'session.json').write_text(json.dumps(dict(version=1, active=0, tabs=[new_tab(text=text)]), ensure_ascii=False),
                                       encoding='utf-8')
    import app
    root = tk.Tk()
    out = {}

    def pump(s):
        end = time.monotonic() + s
        while time.monotonic() < end:
            root.update(); time.sleep(0.003)
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), patch.object(app.CorrectNoteApp, '_learn_now', lambda *a: None), \
            patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *a: None):
        a = app.CorrectNoteApp(root)
        root.geometry('1100x700+40+40')
        pump(5.0)
        ed = a.editor
        ev = getattr(a, '_ime_result_events', None)
        out['events'] = ev is not None and bool(ev.hwnd)
        out['strokes'] = getattr(a, '_strokes', None) is not None
        ed.focus_set(); ed.mark_set('insert', '1.0'); pump(0.3)
        # 1. 始まり（本物の窓へ WM_IME_STARTCOMPOSITION。手続きの鎖を通る）
        import ctypes
        user = ctypes.windll.user32
        user.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
        user.SendMessageW(int(root.winfo_id()), 0x010D, 0, 0)
        out['began'] = ev is not None and ev.ranges.current is not None
        # 2. 打鍵（打鍵の時計へ。本物は KeyPress の 229 から実のキーを引く）
        now = time.perf_counter() * 1000.0
        multi = os.environ.get('FLOW_MULTI') == '1'
        typed = 'kanjiwo' if multi else 'kanji'
        if a._strokes is not None:
            a._strokes.clock.strokes = [(c, now - 200 + i * 20) for i, c in enumerate(typed)]
        # 3. 確定の字が本文へ（IME が Tk へ渡す字の代わりに、Tk へ入れる）
        ed.insert('insert', '漢字を' if multi else '漢字')
        pump(0.05)
        # 4. 確定の字と読み（本物は WM_IME_COMPOSITION の GCS_RESULTSTR から読む）・終わり
        if ev is not None:
            ev.ranges.result('漢字', 'かんじ')
            if multi:
                ev.ranges.result('を', 'を')                 # 文節に分かれた確定（漢字｜を）
            ev.pending.append(('漢字を' if multi else '漢字', 'かんじを' if multi else 'かんじ'))
        user.SendMessageW(int(root.winfo_id()), 0x010E, 0, 0)
        pump(1.5)
        if multi:
            # 定期の見回りの道: 確定まるごとを読みだけで覚える（analysis_work_app.remember）
            import analysis_work_app
            ed.mark_set('insert', '1.3')
            out['poll'] = analysis_work_app.remember(a, '漢字を', 'かんじを')
            pump(0.3)
        doc = a._input_document
        occ = [(x.start, x.end, x.surface, x.reading, len(x.strokes)) for x in doc.occurrences]
        out['occurrences'] = occ
        units = a._units_for_row(1) or []
        unit = next((u for u in units if u.get('start') == 0), None)
        out['unit'] = unit and dict(start=unit['start'], end=unit['end'], text=unit['text'])
        if unit:
            a._open_editor_dropdown(NS(x_root=200, y_root=200), 1, unit)
            pump(1.0)
            parts = a._dropdown_parts or {}
            dd = parts.get('dd')
            labs = [w for w in dd.pack_slaves() if isinstance(w, tk.Label)] if dd else []
            for w in (dd.pack_slaves() if dd else ()):
                if isinstance(w, tk.Frame):
                    labs += [x for x in w.pack_slaves() if isinstance(x, tk.Label)]
            out['panel'] = [str(w.cget('text')) for w in labs] if dd else None
            a._close_dropdown()
    (here / 'child_out.json').write_text(json.dumps(out, ensure_ascii=False), encoding='utf-8')
    os._exit(0)


if __name__ == '__main__':
    try:
        main()
    except BaseException:
        (Path.cwd() / 'child_out.json').write_text(json.dumps(dict(error=traceback.format_exc())), encoding='utf-8')
        os._exit(1)
'''


def run_child(case, env_extra=None):
    here = Path(__file__).resolve().parent
    if here == Path(r'C:\CorrectNote') or (here / 'vocabulary.json').exists():
        case.skipTest('写しの中で回す')
    d = Path(tempfile.mkdtemp(prefix='cn-keysflow-'))
    try:
        for e in here.iterdir():
            if e.is_file() and e.name not in ('settings.json', 'session.json', 'vocabulary.json', 'last_choice.json'):
                shutil.copy2(e, d / e.name)
        (d / 'zz_child.py').write_text(CHILD, encoding='utf-8')
        env = dict(os.environ); env.pop('PYTHONPATH', None); env.update(env_extra or {})
        subprocess.run([sys.executable, '-B', '-X', 'utf8', 'zz_child.py'], cwd=d, env=env, timeout=300,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        got = json.loads((d / 'child_out.json').read_text(encoding='utf-8'))
    finally:
        shutil.rmtree(d, ignore_errors=True)
    case.assertNotIn('error', got, got.get('error'))
    return got


@unittest.skipUnless(sys.platform == 'win32', 'Windows only')
class Flow(unittest.TestCase):
    def test_typed_word_shows_keys_on_top_then_pos(self):
        got = run_child(self)
        self.assertTrue(got['began'])
        self.assertEqual(got['occurrences'], [[0, 2, '漢字', 'かんじ', 5]])          # 確定の記録に打鍵が付く
        self.assertEqual(len(got['panel']), 1)
        text = got['panel'][0]
        self.assertTrue(text.startswith('－ 押したキー －\nka n ji'), text)   # いちばん上が打ったキー。# 見出し「押したキー」（2026-11-28 01:22 JST うにさん「見出しに「押したキー」と書く」）
        self.assertIn('品詞判定', text)

    def test_clauses_keep_their_keys_after_the_whole_commit_reading(self):
        # 2026-11-27 うにさん「打っても…キーは出ません」: 文節に分かれた確定のキーつきの記録を、見回りの読みだけの記録が消していた
        got = run_child(self, {'FLOW_MULTI': '1'})
        self.assertEqual([o[:3] + [o[4] > 0] for o in got['occurrences']], [[0, 2, '漢字', True], [2, 3, 'を', True]])
        self.assertTrue(got['panel'][0].startswith('－ 押したキー －\nka n ji'), got['panel'])  # 見出し「押したキー」（2026-11-28 01:22 JST うにさん「見出しに「押したキー」と書く」）

    def test_clauses_lost_their_keys_in_the_old_form(self):
        got = run_child(self, {'FLOW_MULTI': '1', 'CN_COMMIT_KEEP_KEYS_COVER': '0'})
        self.assertEqual([o[:3] + [o[4] > 0] for o in got['occurrences']], [[0, 3, '漢字を', False]])
        self.assertNotIn('ka n ji', got['panel'][0])  # 見出し「押したキー」（2026-11-28 01:22 JST うにさん「見出しに「押したキー」と書く」）（キーの段が無い）

    def test_switches_off_are_the_old_list(self):
        got = run_child(self, {'CN_REINPUT_KEYS_PANEL': '0', 'CN_REINPUT_POS_IN_PANEL': '0'})
        self.assertEqual(got['panel'], [])


if __name__ == '__main__':
    unittest.main()
