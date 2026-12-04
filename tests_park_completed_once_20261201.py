# -*- coding: utf-8 -*-
"""済んだタブから離れる時、控え（_completed_tabs）と同じ中身を裏のタブの休み（_bg_parked）に二重に持たない（2026-12-01 取りまとめ
15:10Z「答えを変えずに軽くできる所」・本体の私用メモリ・CN_PARK_COMPLETED_ONCE）。
写しの測り（メモリ「高」・8タブ 794行）: 裏のタブの休みが 20.5MB、そのうち控えと共有していない分が約7MB（1行あたり約9KB）。
済んだタブを離れるたびに、そのタブの全部（答え・単位・語の表）が、控えと前のタブの基準（_fg_parked）に加えて、裏の休みにも
入っていた。裏の休みは「途中まで済んだ分」を持つ所で、全部済んで控えにある時は要らない。
・全部済んで控えにある（字・状態・読みの記録が同じ）タブを離れる時は、裏の休みに入れない（前からある分も外す）
・戻った時の答えは同じで、解き直しも起きない（子への行の頼みが増えない）
・途中のタブは今まで通り裏の休みに入れる
・前のタブの基準（_fg_parked）も、全部済んで控えにある時は単位・語の表を控えの物と分け合う（写しを作らない・CN_FG_PARK_SHARE）
CN_PARK_COMPLETED_ONCE=0・CN_FG_PARK_SHARE=0 で前の形。写しのフォルダ・作った文。"""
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
    import analysis_async
    import analysis_work_app as work
    from session import new_tab
    here = Path.cwd().resolve()
    assert (here / '.ui-park-completed-test-isolated').is_file()
    a_rows = ['会議の資料を明日までに確認しておく。', '駅前の店で昼ご飯を食べた。', '手紙を書いてポストに入れた。'] * 6
    b_rows = ['あしたは雨が降るそうです。', '図書館で本を借りた。'] * 5
    (here / 'settings.json').write_text(json.dumps(dict(layout='split', input_method='kana', input_method_auto=False,
                                                        memory_usage='high')), encoding='utf-8')
    (here / 'session.json').write_text(json.dumps(dict(version=1, active=0, tabs=[new_tab(text='\n'.join(a_rows)),
                                                                                  new_tab(text='\n'.join(b_rows))]),
                                                  ensure_ascii=False), encoding='utf-8')
    root = tk.Tk(); errors = []
    root.report_callback_exception = lambda *e: errors.append(''.join(traceback.format_exception(*e)))
    asked = []
    real_request = analysis_async._request

    def counting(app_, task, scope, *args, **kw):
        if isinstance(task, dict) and task.get('kind') == 'line':
            asked.append(scope[0] if isinstance(scope, tuple) else scope)
        return real_request(app_, task, scope, *args, **kw)
    analysis_async._request = counting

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

        def done():
            return (a.line_results and a._analyze_pos >= len(a._analyze_todo or ())
                    and not any(r.get('pending') for r in a.line_results))
        got = {}
        for mode in ('0', ''):
            os.environ['CN_PARK_COMPLETED_ONCE'] = mode
            os.environ['CN_FG_PARK_SHARE'] = mode
            a._switch_tab(0)
            assert pump(120, done), 'tab A did not finish'
            pump(1.0)
            owner_a = work.owner(a)
            answers_a = [(r['original'], r['corrected']) for r in a.line_results]
            a._switch_tab(1)
            assert pump(120, done), 'tab B did not finish'
            pump(1.0)
            parked_a = owner_a in (getattr(a, '_bg_parked', None) or {})
            import tab_analysis
            saved = tab_analysis._registry(a).get(owner_a) or {}
            fg = (getattr(a, '_fg_parked', None) or {}).get(owner_a) or {}
            shared = fg.get('units') is saved.get('units') and fg.get('suspect') is saved.get('suspect')
            del asked[:]
            a._switch_tab(0)
            pump(120, done); pump(1.5)
            got[mode or 'new'] = dict(parked_a=parked_a, shared=shared, asked_back=len(asked),
                                      same=[(r['original'], r['corrected']) for r in a.line_results] == answers_a,
                                      pending=sum(1 for r in a.line_results if r.get('pending')))
        assert not errors, errors
        print('PARK_ONCE', json.dumps(got), flush=True)
        a._on_close()


class ParkCompletedOnce(unittest.TestCase):
    def test_completed_tab_not_parked_twice(self):
        from bundle_manifest import NAMES
        source = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix='correctnote-park-once-') as directory:
            dest = Path(directory).resolve()
            for entry in source.iterdir():
                if entry.is_file() and (entry.suffix == '.py' or entry.name in NAMES):
                    shutil.copy2(entry, dest / entry.name)
            (dest / '.ui-park-completed-test-isolated').touch()
            run = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(dest / Path(__file__).name), '--child'],
                                 cwd=dest, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 encoding='utf-8', errors='replace', timeout=600)
            self.assertEqual(run.returncode, 0, run.stdout[-3000:])
            line = [l for l in run.stdout.splitlines() if l.startswith('PARK_ONCE ')]
            self.assertTrue(line, run.stdout[-3000:])
            got = json.loads(line[0][len('PARK_ONCE '):])
            old, new = got['0'], got['new']
            self.assertTrue(old['parked_a'], got)                 # 前の形: 済んだタブも裏の休みに入った
            self.assertFalse(new['parked_a'], got)                # 今の形: 控えにあるので入れない
            self.assertFalse(old['shared'], got)                  # 前の形: 前のタブの基準は単位の写しを作った
            self.assertTrue(new['shared'], got)                   # 今の形: 控えの単位を分け合う（CN_FG_PARK_SHARE）
            self.assertTrue(new['same'], got)                     # 戻った時の答えは同じ
            self.assertEqual(new['pending'], 0, got)
            self.assertLessEqual(new['asked_back'], old['asked_back'], got)   # 解き直しは増えない


if __name__ == '__main__':
    if '--child' in sys.argv: child()
    else: unittest.main()
