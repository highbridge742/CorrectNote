# -*- coding: utf-8 -*-
"""簡易入力から複数行を何度も送ってから箇条書きを押すと、前の送りの末尾に次の送りの字が続いたまま残る所があった
（2026-12-07 うにさん「簡易入力で複数行を何度も書き、そのあと本体の箇条書きを押したら、行分けが不完全で、前の簡易入力の
末尾に、次の簡易入力の文字が入る箇所が複数あった」）。
写しの再現: 統合表示で自動反映がオンの時だけ。送った字は次の送りの字と同じ行に続き（箇条書きで分けるまで）、その継ぎ目の
行を自動反映が行ごと書き換えると（例「ぽすとにいれたあしたはあめが」→「ポストに入れた明日葉雨が」）、送りごとの色
（quick_sent_a/b・箇条書きが切れ目を知る唯一の手がかり）がその行から外れて、箇条書きがそこで切れ目を見失った。
・2つの送りの継ぎ目がある行は、箇条書きで分けるまで自動反映で書き換えない（継ぎ目をまたいだ直しは、つないだ字の上の直し）
・継ぎ目の無い行を書き換えた時は、その行の送りの色を書き換えた後の字へ付け直す
CN_QUICK_SENT_AUTOFIX=0 で前の形。写しのフォルダ・作った文。"""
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

SENDS = ['きょうはえきまえで\nほんやにいった', 'こんにちわ、よろしく\nおねがいしmす', '会議の資料を\n明日までにまとめておきます',
         'てがみをかいて\nぽすとにいれた', 'あしたはあめが\nふるらしい', 'ひるごはんを\nたべた']


def child():
    import tkinter as tk
    from unittest.mock import Mock, patch
    import app
    from session import new_tab
    here = Path.cwd().resolve()
    assert (here / '.ui-quick-sent-autofix-isolated').is_file()
    (here / 'settings.json').write_text(json.dumps(dict(layout='unified', unified_autofix=True, input_method='kana',
                                                        input_method_auto=False)), encoding='utf-8')
    rows = ['前の行の文です%d。' % i for i in range(10)] + ['']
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

    def finished():
        return (a.line_results and a._analyze_pos >= len(a._analyze_todo or ())
                and not a._foreground_analysis_pending() and not any(r.get('pending') for r in a.line_results))
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), \
            patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *x: None):
        a = app.CorrectNoteApp(root)
        root.geometry('1000x600+40+40')
        assert pump(120, finished), 'analysis did not finish'
        e = a.editor
        e.mark_set('insert', '11.0')
        for content in SENDS:          # _close_quick_capture の差し込みと同じ手順（字を入れて、送りの色を付ける）
            start = e.index('insert')
            e.insert(start, content)
            e.mark_set('insert', '%s+%dc' % (start, len(content)))
            a._mark_quick_sent(start, len(content))
            a._on_change()
            pump(2.0)
        pump(120, finished)
        pump(3.0)                      # 自動反映が掛かり終わるまで
        before = e.get('11.0', 'end-1c').split('\n')
        a.toggle_list_mode()
        pump(1.0)
        after = [line for line in e.get('11.0', 'end-1c').split('\n') if line.strip()]
        assert not errors, errors
        print('QUICK_SENT', json.dumps(dict(before=before[:8], after=after), ensure_ascii=False), flush=True)
        a._on_close()


class QuickSentAutofixList(unittest.TestCase):
    def test_list_splits_every_send(self):
        from bundle_manifest import NAMES
        source = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix='correctnote-quick-sent-') as directory:
            dest = Path(directory).resolve()
            for entry in source.iterdir():
                if entry.is_file() and (entry.suffix == '.py' or entry.name in NAMES):
                    shutil.copy2(entry, dest / entry.name)
            (dest / '.ui-quick-sent-autofix-isolated').touch()
            run = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(dest / Path(__file__).name), '--child'],
                                 cwd=dest, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 encoding='utf-8', errors='replace', timeout=500)
            self.assertEqual(run.returncode, 0, run.stdout[-3000:])
            line = [l for l in run.stdout.splitlines() if l.startswith('QUICK_SENT ')]
            self.assertTrue(line, run.stdout[-3000:])
            got = json.loads(line[0][len('QUICK_SENT '):])
            pieces = [p for s in SENDS for p in s.split('\n')]
            # 送った字の行が全部1行ずつに分かれている（前の送りの末尾に次の送りが続く行が無い）
            self.assertEqual(len(got['after']), len(pieces), got)
            # 継ぎ目のある行（2行目〜6行目）は、分ける前に書き換えていない
            joined = [SENDS[k].split('\n')[-1] + SENDS[k + 1].split('\n')[0] for k in range(len(SENDS) - 1)]
            self.assertEqual(got['before'][1:6], joined, got)


if __name__ == '__main__':
    if '--child' in sys.argv: child()
    else: unittest.main()
