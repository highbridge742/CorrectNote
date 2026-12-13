# -*- coding: utf-8 -*-
"""再変換（F5・再変換のボタン）の候補一覧の「かな表記」が、打った読み（IME の確定の記録・再入力変換の記録）でなく、形態素の
読みで出ていた（2026-12-13 うにさん「再入力変換で平仮名の並びが分かっているのに、再変換でかな表記を見ると、別の読み方が
出る。」）。再入力変換は確定の記録の読み（reinput.ReInput._committed）で開くのに、候補一覧は解析の語の読み（unit['reading']）
からかな表記を作っていた。
・語がまるごと確定の記録に入っていれば、かな表記はその読み（平仮名・片仮名）を先に出し、違う読みのかなは出さない
・記録の無い語は今まで通り
・分割表示の補正欄の語をクリックした候補一覧も同じ（2026-12-13 13:31Z うにさん「入れてください」）。補正で字が変わって
  いない語だけ（本文の行の同じ位置の字が同じ）。補正で字が変わった語は今まで通り
CN_RECONVERT_TYPED_KANA=0 で前の形。写しのフォルダ・作った文。"""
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

LINE = '明日は日本に行く'
WORD = '日本'
# かな表記が出る語でも確かめる（形態素の読みのかなが出ていた形）
LINE2 = '今日の天気は晴れ'
WORD2 = '今日'
READINGS2 = ('きょう', 'こんにち')


def child():
    import tkinter as tk
    from unittest.mock import Mock, patch
    import app
    import analysis_work_app
    from session import new_tab
    from kana_text import katakana_to_hiragana
    here = Path.cwd().resolve()
    assert (here / '.ui-reconvert-kana-isolated').is_file()
    (here / 'settings.json').write_text(json.dumps(dict(layout='unified', unified_autofix=False, input_method='kana',
                                                        input_method_auto=False)), encoding='utf-8')
    rows = ['前の行の文です%d。' % i for i in range(3)] + [LINE, LINE2, '後の行です。']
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
    out = {}
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), \
            patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *x: None):
        a = app.CorrectNoteApp(root)
        root.geometry('1000x600+40+40')
        assert pump(120, finished), 'analysis did not finish'
        row = 4
        units = a.line_units[row - 1]
        unit = next(u for u in units if u['text'] == WORD)
        morph = katakana_to_hiragana(unit.get('reading') or '')
        typed = 'にっぽん' if morph != 'にっぽん' else 'にほん'
        out['morph'] = morph
        out['typed'] = typed

        def kana_rows(row=row, unit=unit, units=units):
            items = a._editor_dropdown_items(row, unit, units)
            labels = [label for label, _fn in items]
            got = []
            for k, label in enumerate(labels):
                if label.startswith('―') and 'かな表記' in label:
                    for more in labels[k + 1:]:
                        if not more.startswith('  '):
                            break
                        got.append(more.strip())
            return got
        out['other_word'] = None
        # 記録の無い時（今まで通り）
        out['before'] = kana_rows()
        # 打った確定の記録（「日本」を typed の読みで確定した）
        col = LINE.index(WORD) + len(WORD)
        a.editor.mark_set('insert', '%d.%d' % (row, col))
        assert analysis_work_app.remember(a, WORD, typed), 'remember failed'
        a._dropdown_cache = None
        out['after'] = kana_rows()
        # 記録の無い語（行く）は今まで通り
        other = next((u for u in units if u['text'] == '行く'), None)
        if other is not None:
            items = a._editor_dropdown_items(row, other, units)
            out['other_word'] = [label.strip() for label, _fn in items]
        row2 = row + 1
        units2 = a.line_units[row2 - 1]
        unit2 = next(u for u in units2 if u['text'] == WORD2)
        morph2 = katakana_to_hiragana(unit2.get('reading') or '')
        typed2 = next(r for r in READINGS2 if r != morph2)
        out['morph2'], out['typed2'] = morph2, typed2
        a._dropdown_cache = None
        out['before2'] = kana_rows(row2, unit2, units2)
        a.editor.mark_set('insert', '%d.%d' % (row2, LINE2.index(WORD2) + len(WORD2)))
        assert analysis_work_app.remember(a, WORD2, typed2), 'remember2 failed'
        a._dropdown_cache = None
        out['after2'] = kana_rows(row2, unit2, units2)
        assert not errors, errors
        print('RECONVERT_KANA', json.dumps(out, ensure_ascii=False), flush=True)
        a._on_close()


TYPO_LINE = 'てがみをかいてぽすとにいれた'


def split_child():
    """分割表示の補正欄の候補一覧（_open_dropdown）のかな表記。"""
    import tkinter as tk
    from types import SimpleNamespace
    from unittest.mock import Mock, patch
    import app
    import analysis_work_app
    from session import new_tab
    from kana_text import katakana_to_hiragana
    here = Path.cwd().resolve()
    assert (here / '.ui-reconvert-kana-isolated').is_file()
    (here / 'settings.json').write_text(json.dumps(dict(layout='split', input_method='kana',
                                                        input_method_auto=False)), encoding='utf-8')
    rows = ['前の行の文です%d。' % i for i in range(3)] + [LINE2, TYPO_LINE, '後の行です。']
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
    out = {}
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), \
            patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *x: None):
        a = app.CorrectNoteApp(root)
        root.geometry('1000x600+40+40')
        assert pump(120, finished), 'analysis did not finish'
        pump(1.0)
        assert not a._layout_is_unified()
        seen = []
        a._make_dropdown = lambda items, x, y, **k: seen.append([label for label, _fn in items])

        def kana_rows(row, unit):
            del seen[:]
            a._dropdown_cache = None
            a._open_dropdown(SimpleNamespace(x_root=100, y_root=100, x=0, y=0, widget=a.result_view), row, unit)
            labels = seen[-1] if seen else []
            got = []
            for k, label in enumerate(labels):
                if label.startswith('―') and 'かな表記' in label:
                    for more in labels[k + 1:]:
                        if not more.startswith('  '):
                            break
                        got.append(more.strip())
            return got
        # 補正で字が変わっていない語（今日）
        row = 4
        unit = next(u for u in a.line_units[row - 1] if u['text'] == WORD2)
        morph = katakana_to_hiragana(unit.get('reading') or '')
        typed = next(r for r in READINGS2 if r != morph)
        out['morph2'], out['typed2'] = morph, typed
        out['before2'] = kana_rows(row, unit)
        a.editor.mark_set('insert', '%d.%d' % (row, LINE2.index(WORD2) + len(WORD2)))
        assert analysis_work_app.remember(a, WORD2, typed), 'remember failed'
        out['after2'] = kana_rows(row, unit)
        # 補正で字が変わった語（本文は打った字のまま・補正欄は直した字）: 今まで通り
        row3 = 5
        shown = a.result_view.get('%d.0' % row3, '%d.end' % row3)
        out['shown3'] = shown
        from text_positions import map_column
        out['units3'] = [[u['text'], u.get('base'), u.get('kind')] for u in a.line_units[row3 - 1]]
        unit3 = next((u for u in a.line_units[row3 - 1] if u['text'].strip() and u['text'] not in TYPO_LINE), None)
        if unit3 is not None:
            s3 = map_column(shown, TYPO_LINE, unit3['start'], edge='start')
            e3 = map_column(shown, TYPO_LINE, unit3['end'], edge='end')
            base = TYPO_LINE[s3:e3]
            out['unit3'] = [unit3['text'], base]
            out['before3'] = kana_rows(row3, unit3)
            if base:            # 本文の打った字（かな）を打った読みで確定した記録
                a.editor.mark_set('insert', '%d.%d' % (row3, e3))
                analysis_work_app.remember(a, base, katakana_to_hiragana(base))
            out['after3'] = kana_rows(row3, unit3)
        assert not errors, errors
        print('RECONVERT_KANA', json.dumps(out, ensure_ascii=False), flush=True)
        a._on_close()


def run_child(env_extra=None, which='--child'):
    from bundle_manifest import NAMES
    source = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix='correctnote-reconvert-kana-') as directory:
        dest = Path(directory).resolve()
        for entry in source.iterdir():
            if entry.is_file() and (entry.suffix == '.py' or entry.name in NAMES):
                shutil.copy2(entry, dest / entry.name)
        (dest / '.ui-reconvert-kana-isolated').touch()
        env = dict(os.environ); env.update(env_extra or {})
        run = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(dest / Path(__file__).name), which],
                             cwd=dest, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                             encoding='utf-8', errors='replace', timeout=600)
        line = [l for l in run.stdout.splitlines() if l.startswith('RECONVERT_KANA ')]
        return run, (json.loads(line[0][len('RECONVERT_KANA '):]) if line else None)


def _kata(text):
    return ''.join(chr(ord(c) + 0x60) if 'ぁ' <= c <= 'ゖ' else c for c in text)


class ReconvertTypedKana(unittest.TestCase):
    def test_kana_rows_use_typed_reading(self):
        run, got = run_child()
        self.assertEqual(run.returncode, 0, run.stdout[-3000:])
        self.assertIsNotNone(got, run.stdout[-3000:])
        typed, morph = got['typed'], got['morph']
        self.assertTrue(got['after'], got)
        self.assertEqual(got['after'][0], typed, got)                       # 打った読みが先
        self.assertIn(_kata(typed), got['after'], got)
        self.assertNotIn(morph, got['after'], got)                          # 違う読みのかなは出さない
        self.assertNotIn(_kata(morph), got['after'], got)
        self.assertNotIn(typed, got['before'], got)                         # 記録の無い時は今まで通り（前提）
        # かな表記が出る語: 前は形態素の読みのかな（違う読み）が出ていた
        typed2, morph2 = got['typed2'], got['morph2']
        # 前提: 記録の無い時は形態素の読みのかな（平仮名はほかの段に出ていれば並ばない）
        self.assertTrue(morph2 in got['before2'] or _kata(morph2) in got['before2'], got)
        self.assertEqual(got['after2'][:2], [typed2, _kata(typed2)], got)
        self.assertNotIn(morph2, got['after2'], got)
        self.assertNotIn(_kata(morph2), got['after2'], got)

    def test_switch_off_is_the_former_way(self):
        run, got = run_child({'CN_RECONVERT_TYPED_KANA': '0'})
        self.assertEqual(run.returncode, 0, run.stdout[-3000:])
        self.assertIsNotNone(got, run.stdout[-3000:])
        self.assertEqual(got['after'], got['before'], got)
        self.assertEqual(got['after2'], got['before2'], got)

    def test_split_result_pane(self):
        run, got = run_child(which='--split-child')
        self.assertEqual(run.returncode, 0, run.stdout[-3000:])
        self.assertIsNotNone(got, run.stdout[-3000:])
        typed2, morph2 = got['typed2'], got['morph2']
        self.assertTrue(morph2 in got['before2'] or _kata(morph2) in got['before2'], got)   # 前提: 前は形態素の読み
        self.assertEqual(got['after2'][:2], [typed2, _kata(typed2)], got)
        self.assertNotIn(morph2, got['after2'], got)
        self.assertNotIn(_kata(morph2), got['after2'], got)
        self.assertIn('unit3', got, got)                                    # 前提: 補正で字が変わった語がある
        self.assertEqual(got['after3'], got['before3'], got)                # 字が変わった語は今まで通り

    def test_split_switch_off(self):
        run, got = run_child({'CN_RECONVERT_TYPED_KANA': '0'}, which='--split-child')
        self.assertEqual(run.returncode, 0, run.stdout[-3000:])
        self.assertIsNotNone(got, run.stdout[-3000:])
        self.assertEqual(got['after2'], got['before2'], got)


if __name__ == '__main__':
    if '--child' in sys.argv: child()
    elif '--split-child' in sys.argv: split_child()
    else: unittest.main()
