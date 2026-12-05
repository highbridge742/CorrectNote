# -*- coding: utf-8 -*-
"""上の方の行へ飛ぶと、タイトルと目次（1行目の上の見出しの欄）まで見える一番上に戻す（2026-12-01 13:53Z うにさん「前のブックマークを
押して1行目付近にスクロールすると、タイトルと目次が表示されない」・CN_NAV_TOP_HEADER）。
飛び先を窓の中央に置く道（_goto_line → _center_navigation_line）は、1行目に中央寄せの余白（navigation_head・spacing1）を掛けて
覆い（mask）を置くので、1行目の上の見出しの余白（title_toc の PAD_TAG）が消え、見出しが隠れていた。
・見出しがある時に、一番上に戻しても飛び先が窓の中央より上に見える行なら、中央寄せをせずに一番上へ戻す
・前のブックマーク・1行目ボタン（Ctrl+Home と同じ道）・行へ飛ぶ（検索・ジャンプと同じ _goto_line）で見る
・下の方の行へ飛ぶ時は今まで通り中央
CN_NAV_TOP_HEADER=0 で前の形。写しのフォルダ・作った文。"""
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
    assert (here / '.ui-nav-top-header-test-isolated').is_file()
    rows = ['%d行目の作った文です。' % (i + 1) for i in range(300)]
    (here / 'settings.json').write_text(json.dumps(dict(layout='split', input_method='kana', input_method_auto=False)), encoding='utf-8')
    tab = new_tab(text='\n'.join(rows), bookmarks=[3, 250], doc_title='作ったタイトル')
    (here / 'session.json').write_text(json.dumps(dict(version=1, active=0, tabs=[tab]), ensure_ascii=False), encoding='utf-8')
    root = tk.Tk(); errors = []
    root.report_callback_exception = lambda *e: errors.append(''.join(traceback.format_exception(*e)))

    def pump(seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            root.update(); time.sleep(0.005)
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *a: None):
        a = app.CorrectNoteApp(root)
        root.geometry('900x600+40+40')
        pump(3)
        toc = a._title_toc
        assert toc is not None and toc.get_title(), 'no title'
        import body_index

        def look():
            pump(0.4)
            return dict(top=round(a.editor.yview()[0], 4), head=bool(a.editor.tag_ranges('navigation_head')),
                        # 見出しは本文の中の行（title_inline）なら一番上の生の行が見えていること、余白の形なら欄が出ていること
                        shown=bool((body_index.height(a.editor) > 0 and a.editor.yview()[0] == 0.0)
                                   or (body_index.height(a.editor) == 0 and toc.clip.winfo_ismapped())),
                        insert=a.editor.index('insert').split('.')[0])

        def far():
            a._goto_line(120); pump(0.3)
            a.editor.mark_set('insert', '120.0')
        got = {}
        # 2026-12-05 うにさん（取りまとめ経由のカード）「窓に収まれば上」: 一番上に置いても窓の中に見える行なら一番上
        # （CN_NAV_TOP_FITS・=0 は前の「中央より上なら一番上」）。8行目は窓に収まるが中央より下、30行目は窓の外
        for mode, fits in (('0', ''), ('', '0'), ('', '')):
            os.environ['CN_NAV_TOP_HEADER'] = mode
            os.environ['CN_NAV_TOP_FITS'] = fits
            out = {}
            far(); a._goto_bookmark(forward=False); out['bookmark'] = look()
            far(); a._edge_back = None; a._goto_document_edge(last=False); out['first_row'] = look()
            far(); a._goto_line(2); out['line2'] = look()
            far(); a._goto_line(8); out['line8'] = look()
            far(); a._goto_line(30); out['line30'] = look()
            a._goto_line(1); a._goto_line(200); out['line200'] = look()
            got['0' if mode == '0' else ('middle' if fits == '0' else 'new')] = out
        assert not errors, errors
        print('NAV_TOP', json.dumps(got), flush=True)
        a._on_close()


class NavTopHeader(unittest.TestCase):
    def test_header_shown(self):
        from bundle_manifest import NAMES
        source = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix='correctnote-nav-top-') as directory:
            dest = Path(directory).resolve()
            for entry in source.iterdir():
                if entry.is_file() and (entry.suffix == '.py' or entry.name in NAMES):
                    shutil.copy2(entry, dest / entry.name)
            (dest / '.ui-nav-top-header-test-isolated').touch()
            run = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(dest / Path(__file__).name), '--child'],
                                 cwd=dest, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 encoding='utf-8', errors='replace', timeout=400)
            self.assertEqual(run.returncode, 0, run.stdout[-3000:])
            line = [l for l in run.stdout.splitlines() if l.startswith('NAV_TOP ')]
            self.assertTrue(line, run.stdout[-3000:])
            got = json.loads(line[0][len('NAV_TOP '):])
            new = got['new']
            for name in ('bookmark', 'first_row', 'line2'):
                self.assertEqual(new[name]['top'], 0.0, (name, new[name]))
                self.assertFalse(new[name]['head'], (name, new[name]))
                self.assertTrue(new[name]['shown'], (name, new[name]))
            self.assertEqual(new['bookmark']['insert'], '3')
            self.assertEqual(new['line2']['insert'], '2')
            self.assertGreater(new['line200']['top'], 0.0)              # 下の方は今まで通り中央へ
            old = got['0']
            self.assertFalse(old['bookmark']['shown'], old['bookmark'])     # 前の形は見出しが隠れた
            for name in ('line8', 'bookmark'):                          # 窓に収まる行は一番上（12-05「窓に収まれば上」）
                self.assertEqual(new[name]['top'], 0.0, (name, new[name]))
                self.assertTrue(new[name]['shown'], (name, new[name]))
            self.assertEqual(new['line8']['insert'], '8')
            self.assertTrue(new['line30']['head'], new['line30'])         # 窓の外になる行は今どおり中央
            self.assertGreater(new['line30']['top'], 0.0, new['line30'])
            middle = got['middle']                                      # CN_NAV_TOP_FITS=0: 中央より下の8行目は中央
            self.assertTrue(middle['line8']['head'], middle['line8'])
            self.assertEqual(middle['line2']['top'], 0.0, middle['line2'])


if __name__ == '__main__':
    if '--child' in sys.argv: child()
    else: unittest.main()
