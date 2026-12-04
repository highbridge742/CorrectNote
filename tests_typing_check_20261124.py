# -*- coding: utf-8 -*-
"""タイピング検査（typing_check・2026-11-24 うにさん「デバッグ用に、タイピング検査を追加」「完走しなくても情報を残す。完走は
なくエンドレスに続ける」）。
・デバッグメニューにボタン（CN_TYPING_CHECK=0 で出さない）。押すと別の窓が開く
・Enter で次の文になり、改行は入らない。スキップで次の文へ。どちらも記録に1行ずつ足す（書くたびに flush）
・打ちかけで閉じても「途中」として記録に残る。終わりは無く、全部出たら混ぜ直して続ける（同じ文は続けない）
・決定した文は解析の子で補正し、答え（補正後の文・紫・一致したか）を記録と窓の下に出す。待つ間も本体は止まらない
前半は自分の窓だけ、後半はアプリを試しの写し（作った例文）で子として起こす。"""
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
import unittest
from pathlib import Path
from unittest import mock

import typing_check as TC


class Pure(unittest.TestCase):
    def test_samples_file(self):
        samples = TC.load_samples()
        self.assertGreaterEqual(len(samples), 100)
        self.assertEqual(len(samples), len(set(samples)))
        self.assertTrue(all('\n' not in s for s in samples))

    def test_endless_without_repeats(self):
        bag = TC.SampleBag(['あ', 'い', 'う'], random.Random(3))
        got = [bag.next() for _ in range(300)]
        self.assertTrue(all(got))                                       # 終わりが無い
        self.assertFalse(any(a == b for a, b in zip(got, got[1:])))      # 同じ文は続けない
        self.assertGreaterEqual(bag.rounds, 100)                        # 全部出たら混ぜ直す
        self.assertEqual(set(got[:3]), {'あ', 'い', 'う'})                # 1巡で全部出る

    def test_log_appends(self):
        d = tempfile.mkdtemp(prefix='cn-tclog-')
        log = TC.Log(os.path.join(d, 'typing_check', 'log.jsonl'))
        log.add(dict(id='a', kind='decide'))
        log.add(dict(id='b', kind='skip'))
        lines = Path(log.path).read_text(encoding='utf-8').splitlines()
        self.assertEqual([json.loads(l)['id'] for l in lines], ['a', 'b'])
        TC.Log(log.path).add(dict(id='c', kind='partial'))                  # 開き直しても足すだけ
        self.assertEqual(len(Path(log.path).read_text(encoding='utf-8').splitlines()), 3)
        shutil.rmtree(d, ignore_errors=True)

    def test_switch(self):
        self.assertTrue(TC.enabled({}))
        self.assertFalse(TC.enabled({'CN_TYPING_CHECK': '0'}))


def child():
    import tkinter as tk
    from unittest.mock import Mock, patch
    import app
    import debug_menu
    from session import new_tab
    from tests_tk_keys import deliver_key
    import typing_check as _TC
    # 決定後の時間は 11-29 06:35Z うにさんの指定で既定が変わった。この試験は流れを見るので、前の既定の時間で見る
    _TC.SHOW_TYPED_AFTER_MS, _TC.HOLD2_MS, _TC.PLEASE_MS, _TC.SCORE_ADD_DELAY_MS = 300, 2000, 1200, 0
    here = Path.cwd().resolve()
    assert (here / '.ui-typing-check-test-isolated').is_file()
    (here / 'settings.json').write_text(json.dumps(dict(layout='split', input_method='kana', input_method_auto=False)),
                                        encoding='utf-8')
    (here / 'session.json').write_text(json.dumps(dict(version=1, active=0, tabs=[new_tab(text='作った例文です。')]),
                                                  ensure_ascii=False), encoding='utf-8')
    root = tk.Tk(); errors = []
    root.report_callback_exception = lambda *e: errors.append(''.join(traceback.format_exception(*e)))
    gaps = []
    last = [time.monotonic()]

    def tick():
        now = time.monotonic(); gaps.append(now - last[0]); last[0] = now
        root.after(25, tick)

    def pump(s, until=None):
        end = time.monotonic() + s
        while time.monotonic() < end:
            root.update(); time.sleep(0.004)
            if until is not None and until():
                return True
        return False
    out = {}
    log_file = here / 'typing_check' / 'log.jsonl'

    def records():
        if not log_file.exists():
            return []
        return [json.loads(l) for l in log_file.read_text(encoding='utf-8').splitlines() if l.strip()]
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), patch.object(app.CorrectNoteApp, '_learn_now', lambda *a: None), \
            patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *a: None):
        import offscreen_window; offscreen_window.hold(root)
        a = app.CorrectNoteApp(root)
        offscreen_window.hold(root, '900x500')
        pump(6, lambda: not a._foreground_analysis_pending())
        a._place_dialog = lambda dlg, w, h: offscreen_window.hold(dlg, '%dx%d' % (w, h))
        dlg = a.open_debug_menu(); pump(0.3)
        button = getattr(dlg, '_typing_check_button', None)
        out['button'] = button is not None
        if button is None:
            out['errors'] = errors[:3]
            print('TYPING_CHECK ' + json.dumps(out, ensure_ascii=False), flush=True)
            os._exit(0)
        button.invoke(); pump(0.5)
        check = a._typing_check
        offscreen_window.hold(check.win, '760x260')
        out['opened'] = bool(check.win.winfo_exists())
        out['log_path'] = os.path.relpath(check.log.path, here)
        first = check.sample
        out['first_in_samples'] = first in TC.load_samples()
        # 打って Enter（決定）
        check.text.focus_set()
        for ch in '今日は雨です':
            deliver_key(check.text, '<KeyPress>', ch, 0, char=ch)
        deliver_key(check.text, '<Return>', 'Return', 13, char='\r')
        # 2026-11-24 16:15Z うにさんの指定: 決定の後は打った文を1秒出してから次の文へ（制限時間）。止めが終わるのを待つ
        out['held_text'] = check.text.get('1.0', 'end-1c')
        pump(2.7)                       # 16:54Z うにさんの指定: 0.3秒後に打った文を出し、2秒止めてから次の文
        out['after_enter_text'] = check.text.get('1.0', 'end-1c')
        out['sample_changed'] = check.sample != first
        recs = records()
        out['decide_logged'] = [r['kind'] for r in recs] == ['decide'] and recs[0]['typed'] == '今日は雨です' \
            and recs[0]['sample'] == first and isinstance(recs[0]['keys'], list) and len(recs[0]['keys']) >= 6
        # 答えを待つ間、本体は止まらない（25ms の時計の間が空かない）
        tick(); gaps.clear(); last[0] = time.monotonic()
        # 答えの前に、次の文を打ち始められる
        deliver_key(check.text, '<KeyPress>', 'あ', 0, char='あ')
        out['typing_while_waiting'] = check.text.get('1.0', 'end-1c') == 'あ'
        got = pump(90, lambda: check.results)
        out['answered'] = got
        out['max_gap'] = round(max(gaps or [0]), 3)
        recs = records()
        res = [r for r in recs if r['kind'] == 'result']
        out['result'] = dict(res[0], sample=None, typed=None, corrected=None) if res else None
        out['result_has'] = bool(res) and {'corrected', 'purple', 'match'} <= set(res[0]) and res[0]['id'] == recs[0]['id']
        out['answer_label'] = bool(str(check.answer.cget('text')).strip())
        # スキップ
        before = check.sample
        check.skip_button.invoke(); pump(0.2)
        recs = records()
        out['skip_logged'] = recs[-1]['kind'] == 'skip' and recs[-1]['sample'] == before and recs[-1]['skipped'] is True
        out['skip_changed'] = check.sample != before
        # 打ちかけで閉じる
        for ch in 'かいぎ':
            deliver_key(check.text, '<KeyPress>', ch, 0, char=ch)
        partial_sample = check.sample
        check.close(); pump(0.2)
        recs = records()
        out['partial_logged'] = recs[-1]['kind'] == 'partial' and recs[-1]['typed'] == 'かいぎ' \
            and recs[-1]['sample'] == partial_sample
        out['closed'] = a._typing_check is None
        out['count'] = len(recs)
        dlg.destroy()
    out['errors'] = errors[:3]
    print('TYPING_CHECK ' + json.dumps(out, ensure_ascii=False), flush=True)
    os._exit(0)


def run_child(test, env=None):
    from bundle_manifest import NAMES
    source = Path(__file__).resolve().parent
    if source == Path(r'C:\CorrectNote') or (source / 'vocabulary.json').exists():
        test.skipTest('写しの中で回す')
    with tempfile.TemporaryDirectory(prefix='correctnote-typing-check-') as directory:
        dest = Path(directory).resolve()
        for entry in source.iterdir():
            if entry.is_file() and (entry.suffix == '.py' or entry.name in NAMES or entry.name == TC.SAMPLES_NAME):
                shutil.copy2(entry, dest / entry.name)
        (dest / '.ui-typing-check-test-isolated').touch()
        environ = dict(os.environ)
        environ.update(env or {})
        run = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(dest / Path(__file__).name), '--child'],
                             cwd=dest, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=environ,
                             encoding='utf-8', errors='replace', timeout=300)
        test.assertEqual(run.returncode, 0, run.stdout[-3000:])
        line = [l for l in run.stdout.splitlines() if l.startswith('TYPING_CHECK ')]
        test.assertTrue(line, run.stdout[-3000:])
        return json.loads(line[0][len('TYPING_CHECK '):])


class InTheApp(unittest.TestCase):
    def test_window(self):
        got = run_child(self)
        self.assertEqual(got['errors'], [], got)
        self.assertTrue(got['button'] and got['opened'] and got['first_in_samples'], got)
        self.assertEqual(got['log_path'], os.path.join('typing_check', 'log.jsonl'), got)
        self.assertEqual(got['after_enter_text'], '', got)              # Enter で改行は入らず、入力欄は次の文のために空く
        self.assertTrue(got['sample_changed'], got)                     # 次の文
        self.assertTrue(got['decide_logged'], got)                      # 決定をすぐ記録（キーの記録つき）
        self.assertTrue(got['typing_while_waiting'], got)               # 答えの前に次を打てる
        self.assertTrue(got['answered'] and got['result_has'] and got['answer_label'], got)
        self.assertLess(got['max_gap'], 0.5, got)                        # 補正を待つ間も本体は止まらない
        self.assertTrue(got['skip_logged'] and got['skip_changed'], got)
        self.assertTrue(got['partial_logged'] and got['closed'], got)   # 打ちかけで閉じても残る
        self.assertEqual(got['count'], 4, got)                          # 決定・答え・スキップ・途中

    def test_switch_off(self):
        got = run_child(self, {'CN_TYPING_CHECK': '0'})
        self.assertFalse(got['button'], got)


if __name__ == '__main__':
    if '--child' in sys.argv:
        child()
    else:
        unittest.main()
