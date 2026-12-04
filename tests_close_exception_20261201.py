# -*- coding: utf-8 -*-
"""閉じる途中で例外が出ても、後の段（session・語彙・解析の控え・子を止める・窓を消す）へ必ず進む（2026-12-01 取りまとめ 17:57Z・
CN_CLOSE_ALWAYS_FINISH）。前は _on_close の途中の例外が外へ出ると、窓が消えずに mainloop が回り続け、裏の解析の予約が子へ
頼みを出し続けた（うにさんのアプリで、閉じ始めた後も子2つが約2時間 CPU を使った形と合う）。
・例外を差し込む段: 閉じ始めの片付け（_clear_pending_bracket_composition）・session の保存・控えの書き出しの後（_shutdown_guard
  の close）・子を止める所（analysis_async.close）
・どの段でも、閉じた後に窓は無く、子のプロセスは終わり、解析の控えは書けている
・例外は字を含まない記録（段の関数の名前と例外の型）に残る（close_hang_log.txt）
CN_CLOSE_ALWAYS_FINISH=0 で前の形。写しのフォルダ・作った文。"""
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

STAGES = ('early', 'session', 'guard', 'children')


def child():
    import tkinter as tk
    from unittest.mock import Mock, patch
    import app, analysis_async
    from session import new_tab
    here = Path.cwd().resolve()
    assert (here / '.ui-close-exception-test-isolated').is_file()
    stage = os.environ['CLOSE_STAGE']
    rows = ['会議の資料を明日までに確認しておく。', '駅前の店で昼ご飯を食べた。'] * 30
    (here / 'settings.json').write_text(json.dumps(dict(layout='split', input_method='kana', input_method_auto=False,
                                                        memory_usage='high')), encoding='utf-8')
    (here / 'session.json').write_text(json.dumps(dict(version=1, active=0, tabs=[new_tab(text='\n'.join(rows))]),
                                                  ensure_ascii=False), encoding='utf-8')
    root = tk.Tk()
    root.report_callback_exception = lambda *e: None
    out = {}

    class Boom(RuntimeError):
        pass

    def boom(*a, **k):
        raise Boom()
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *a: None):
        a = app.CorrectNoteApp(root)
        root.geometry('900x600+40+40')
        end = time.monotonic() + 20
        while time.monotonic() < end:
            root.update(); time.sleep(0.005)
        procs = [w.process for w in (a._correction_worker, getattr(a, '_prefetch_worker', None)) if w is not None]
        if stage == 'early':
            a._clear_pending_bracket_composition = boom
        elif stage == 'session':
            a._save_session = boom
        elif stage == 'guard':
            a._shutdown_guard = Mock(close=boom)
        elif stage == 'children':
            analysis_async.close = boom
        try:
            a._on_close()
            out['raised'] = False
        except Exception as e:
            out['raised'] = type(e).__name__
        try:
            out['window'] = bool(root.winfo_exists())
        except tk.TclError:
            out['window'] = False
        time.sleep(0.5)
        out['children'] = sum(1 for p in procs if p.is_alive())
        out['cache'] = (here / 'analysis_cache.json').exists()
        log = here / 'close_hang_log.txt'
        out['logged'] = 'Boom' in (log.read_text(encoding='utf-8') if log.exists() else '')
    for p in procs:
        try:
            p.terminate()
        except Exception:
            pass
    print('CLOSE_EXC', json.dumps(out), flush=True)


class CloseException(unittest.TestCase):
    def run_stage(self, stage, mode):
        from bundle_manifest import NAMES
        source = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix='correctnote-close-exc-') as directory:
            dest = Path(directory).resolve()
            for entry in source.iterdir():
                if entry.is_file() and (entry.suffix == '.py' or entry.name in NAMES):
                    shutil.copy2(entry, dest / entry.name)
            (dest / '.ui-close-exception-test-isolated').touch()
            env = dict(os.environ, CLOSE_STAGE=stage, CN_CLOSE_ALWAYS_FINISH=mode, CN_CLOSE_GUARD='0')
            run = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(dest / Path(__file__).name), '--child'],
                                 cwd=dest, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                                 encoding='utf-8', errors='replace', timeout=300)
            line = [l for l in run.stdout.splitlines() if l.startswith('CLOSE_EXC ')]
            self.assertTrue(line, run.stdout[-3000:])
            return json.loads(line[0][len('CLOSE_EXC '):])

    def test_every_stage_finishes(self):
        for stage in STAGES:
            got = self.run_stage(stage, '')
            self.assertFalse(got['window'], (stage, got))        # 窓は消えた
            self.assertEqual(got['children'], 0, (stage, got))   # 子は終わった
            self.assertTrue(got['cache'], (stage, got))          # 控えは書けた
            self.assertTrue(got['logged'], (stage, got))         # 例外の型が記録に残る
        old = self.run_stage('session', '0')
        self.assertTrue(old['window'] or old['children'], old)   # 前の形: 窓か子が残った


if __name__ == '__main__':
    if '--child' in sys.argv: child()
    else: unittest.main()
