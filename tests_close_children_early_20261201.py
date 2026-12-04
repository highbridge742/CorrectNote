# -*- coding: utf-8 -*-
"""閉じる時、学習が済んだら、書き出し（session・語彙・解析の控え）の前に解析の子を止める（2026-12-01 取りまとめ 17:42Z・
CN_CLOSE_STOP_CHILDREN_EARLY）。うにさんのアプリでは、閉じる途中で止まった後も子2つが約2時間 CPU を使い続けた。
控えを書くのに子は要らない（書くのは本体の手元の答え）。
・session を書く時には、子のプロセスはもう終わっている
・解析の控えは今まで通り書ける（解き直しの途中でも、済んだ行が残る）
CN_CLOSE_STOP_CHILDREN_EARLY=0 で前の形（書き出しの後に止める）。写しのフォルダ・作った文。"""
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
    assert (here / '.ui-close-children-test-isolated').is_file()
    mode = os.environ.get('CN_CLOSE_STOP_CHILDREN_EARLY', '')
    rows = ['会議の資料を明日までに確認しておく。', '駅前の店で昼ご飯を食べた。', '手紙を書いてポストに入れた。'] * 80
    (here / 'settings.json').write_text(json.dumps(dict(layout='split', input_method='kana', input_method_auto=False,
                                                        memory_usage='high')), encoding='utf-8')
    (here / 'session.json').write_text(json.dumps(dict(version=1, active=0, tabs=[new_tab(text='\n'.join(rows)),
                                                                                  new_tab(text='\n'.join(rows[::-1]))]),
                                                  ensure_ascii=False), encoding='utf-8')
    root = tk.Tk(); errors = []
    root.report_callback_exception = lambda *e: errors.append(''.join(traceback.format_exception(*e)))
    out = {}
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *a: None):
        a = app.CorrectNoteApp(root)
        root.geometry('900x600+40+40')
        end = time.monotonic() + 25
        while time.monotonic() < end:
            root.update(); time.sleep(0.005)
        procs = [w.process for w in (a._correction_worker, getattr(a, '_prefetch_worker', None)) if w is not None]
        out['children_before'] = sum(1 for p in procs if p.is_alive())
        real = a._save_session

        def at_session(*x, **k):
            out['children_at_session'] = sum(1 for p in procs if p.is_alive())
            return real(*x, **k)
        a._save_session = at_session
        t = time.perf_counter()
        a._on_close()
        out['close_s'] = round(time.perf_counter() - t, 2)
        out['cache_written'] = (here / 'analysis_cache.json').exists()
    out['errors'] = len(errors)
    print('CLOSE_CHILDREN', json.dumps(out), flush=True)


class CloseChildrenEarly(unittest.TestCase):
    def run_mode(self, mode):
        from bundle_manifest import NAMES
        source = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix='correctnote-close-children-') as directory:
            dest = Path(directory).resolve()
            for entry in source.iterdir():
                if entry.is_file() and (entry.suffix == '.py' or entry.name in NAMES):
                    shutil.copy2(entry, dest / entry.name)
            (dest / '.ui-close-children-test-isolated').touch()
            env = dict(os.environ, CN_CLOSE_STOP_CHILDREN_EARLY=mode)
            run = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(dest / Path(__file__).name), '--child'],
                                 cwd=dest, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                                 encoding='utf-8', errors='replace', timeout=400)
            self.assertEqual(run.returncode, 0, run.stdout[-3000:])
            line = [l for l in run.stdout.splitlines() if l.startswith('CLOSE_CHILDREN ')]
            self.assertTrue(line, run.stdout[-3000:])
            return json.loads(line[0][len('CLOSE_CHILDREN '):])

    def test_children_stopped_before_writing(self):
        new = self.run_mode('')
        old = self.run_mode('0')
        self.assertGreaterEqual(new['children_before'], 1, new)
        self.assertEqual(new['children_at_session'], 0, new)        # session を書く時には子は終わっている
        self.assertGreaterEqual(old['children_at_session'], 1, old)  # 前の形は書き出しの後に止めた
        self.assertTrue(new['cache_written'], new)                   # 控えは今まで通り書ける
        self.assertEqual(new['errors'], 0, new)


if __name__ == '__main__':
    if '--child' in sys.argv: child()
    else: unittest.main()
