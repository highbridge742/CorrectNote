# -*- coding: utf-8 -*-
"""オンマウスの候補: 解析の子が閉じている時（何もしない10分の後・memory_usage.queue_release）も出す（2026-12-01 13:53Z うにさん
「オンマウスで単語の候補が出にくくなった気がする」・CN_HOVER_WAKE）。
前は、子が閉じている・子の持つ状態が今と違う時は、オンマウスの一覧の問い合わせ（auto_candidates._hover_ask）があきらめて
（_GiveUp）何も出さなかった。右クリックの一覧は子を待たない頼みで起こしてから出す（f5_async._wake・CN_DROPDOWN_WAKE_ASYNC）が、
オンマウスには無かった。子は何もしない10分で閉じるので、手を止めてからのオンマウスは出なかった。
・子を閉じた後のオンマウスで、子を待たない頼みで起こし、起きたら一覧を出す（本体は待たない）
・子が起きている時は今まで通り
CN_HOVER_WAKE=0 で前の形（出さない）。写しのフォルダ・作った文。マウスの位置は作り物（本物のマウスは動かさない）。"""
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
    from types import SimpleNamespace as NS
    import app
    import auto_candidates as AC
    import analysis_async
    from session import new_tab
    here = Path.cwd().resolve()
    assert (here / '.ui-hover-wake-test-isolated').is_file()
    rows = ['会議の資料を明日までに確認しておく。', '駅前の店で昼ご飯を食べた。', '手紙を書いてポストに入れた。'] * 10
    (here / 'settings.json').write_text(json.dumps(dict(layout='split', input_method='kana', input_method_auto=False,
                                                        hover_candidates=True)), encoding='utf-8')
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
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *a: None):
        a = app.CorrectNoteApp(root)
        root.geometry('1000x650+40+40')
        assert pump(120, lambda: a.line_results and a._analyze_pos >= len(a._analyze_todo or ()) and
                    not any(r.get('pending') for r in a.line_results)), 'analysis did not finish'
        pump(2.0)
        ed = a.editor

        def hover(row):
            AC.close(a); pump(0.3)
            a._last_edit_at = 0.0; a._auto_key_at = 0.0
            ed.see('%d.0' % row); pump(0.2)
            bbox = ed.bbox('%d.1' % row)
            x, y = bbox[0] + 2, bbox[1] + bbox[3] // 2
            ed.winfo_pointerxy = lambda: (ed.winfo_rootx() + x, ed.winfo_rooty() + y)
            t0 = time.monotonic()
            AC.on_motion(a, NS(widget=ed, x=x, y=y, x_root=ed.winfo_rootx() + x, y_root=ed.winfo_rooty() + y, state=0))
            shown = pump(8.0, lambda: (AC.passive(a) or {}).get('passive') == 'hover')
            return dict(shown=shown, s=round(time.monotonic() - t0, 2))

        def close_child():
            w = a._correction_worker
            if w is not None:
                analysis_async.keep_rows(a, w)
                w.close()
            a._correction_worker = None
            a._worker_state = None
        got = dict(alive=hover(5))                                       # 子が起きている時（測り方の確かめ）
        for mode in ('0', ''):
            os.environ['CN_HOVER_WAKE'] = mode
            out = {}
            close_child(); pump(0.5)
            out['closed'] = hover(8)
            out['child_after'] = a._correction_worker is not None
            out['request_left'] = getattr(a, '_async_request', None) is not None
            got[mode or 'new'] = out
        assert not errors, errors
        print('HOVER_WAKE', json.dumps(got), flush=True)
        a._on_close()


class HoverWake(unittest.TestCase):
    def test_hover_after_child_closed(self):
        from bundle_manifest import NAMES
        source = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix='correctnote-hover-wake-') as directory:
            dest = Path(directory).resolve()
            for entry in source.iterdir():
                if entry.is_file() and (entry.suffix == '.py' or entry.name in NAMES):
                    shutil.copy2(entry, dest / entry.name)
            (dest / '.ui-hover-wake-test-isolated').touch()
            run = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(dest / Path(__file__).name), '--child'],
                                 cwd=dest, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 encoding='utf-8', errors='replace', timeout=500)
            self.assertEqual(run.returncode, 0, run.stdout[-3000:])
            line = [l for l in run.stdout.splitlines() if l.startswith('HOVER_WAKE ')]
            self.assertTrue(line, run.stdout[-3000:])
            got = json.loads(line[0][len('HOVER_WAKE '):])
            old, new = got['0'], got['new']
            self.assertTrue(got['alive']['shown'], got)                 # 子が起きていれば出る（測り方の確かめ）
            self.assertFalse(old['closed']['shown'], got)               # 前の形: 子が閉じていると出ない
            self.assertTrue(new['closed']['shown'], got)                # 子を起こして出す
            self.assertFalse(new['request_left'], got)                  # 起こす頼みが残って解析を塞がない


if __name__ == '__main__':
    if '--child' in sys.argv: child()
    else: unittest.main()
