# -*- coding: utf-8 -*-
"""パス・URL・file: の URL の上では再変換の候補を出さない／file:/// の URL をリンクにする（2026-12-01 14:39Z うにさん「パスを右クリック
すると、変換候補が出る。出ないようにしたはず。URLでも出た。file:///C:/ がリンクにならない」・CN_LINK_NO_REINPUT・CN_FILE_URL_LINKS）。
・前にオンマウスで止めたのは http(s):// と www. だけ（CN_HOVER_URL_NO_POS・11-22）で、右クリックとパス（C:\\…）は止めていなかった
・リンクの見分けは行の字だけで本体ですぐ（子の答えは待たない）
・file:/// の URL（% の符号・# の付いた物）は1つのリンク。開く時はファイルのリンクと同じに確かめ（実行できるファイル・共有フォルダ）、
  # の付いた物は既定のブラウザーで（本物のファイル・ブラウザーは開かない: 開く関数は差し替える）
=0 でそれぞれ前の形。写しのフォルダ・作った文。"""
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
from unittest import mock

import text_links as T

FILE_URL = 'file:///C:/Users/someone/Docs/%EF%BC%9Anote/page.html#ch1'


class FileLinks(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_FILE_URL_LINKS': '', 'CN_LINK_CONFIRM_EXEC': ''})
        p.start()
        self.addCleanup(p.stop)

    def test_file_url_is_one_link(self):
        line = '見て ' + FILE_URL + ' です'
        links = T.find_links(line)
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].kind, 'file')
        self.assertEqual(links[0].target, FILE_URL)
        self.assertEqual(line[links[0].start:links[0].end], FILE_URL)
        self.assertEqual(T.find_links('file:///C:/')[0].kind, 'file')

    def test_path_of_file_url(self):
        self.assertEqual(T.file_url_path(FILE_URL), 'C:\\Users\\someone\\Docs\\：note\\page.html')
        self.assertEqual(T.file_url_path('file://server/share/a.txt'), '\\\\server\\share\\a.txt')

    def test_open_like_file_links(self):
        # この試験と次の試験は前の形（CN_LINK_SELECT_IN_EXPLORER=0: os.startfile・実行できる種類の確認）を見る。2026-12-04 15:48Z
        # うにさん「ファイルパスをクリックした場合は、エクスプローラを開いて、そのファイルが選択された状態にします。実行したり開いたり
        # しません」で既定はエクスプローラーで選ぶ形になった（tests_link_select_in_explorer_20261204 が見る）
        p = mock.patch.dict(os.environ, {'CN_LINK_SELECT_IN_EXPLORER': '0'})
        p.start(); self.addCleanup(p.stop)
        opened = []
        with mock.patch('webbrowser.open', lambda url: opened.append(('web', url)) or True), \
                mock.patch('os.startfile', lambda path: opened.append(('file', path)), create=True):
            self.assertTrue(T.open_link(T.find_links(FILE_URL)[0], ask=lambda *a: self.fail('asked')))
            plain = T.find_links('file:///C:/Users/someone/a.txt')[0]
            self.assertTrue(T.open_link(plain, ask=lambda *a: self.fail('asked')))
            exe = T.find_links('file:///C:/Users/someone/tool.exe')[0]
            asked = []
            self.assertFalse(T.open_link(exe, ask=lambda q, t, p=None: asked.append(q) or False))   # 確かめて「いいえ」
            self.assertEqual(asked, [T.CONFIRM_EXEC])
            unc = T.find_links('file://server/share/a.txt')[0]
            self.assertFalse(T.open_link(unc, ask=lambda q, t, p=None: asked.append(q) or False))
            self.assertEqual(asked[-1], T.CONFIRM_UNC)
        self.assertEqual(opened, [('web', FILE_URL), ('file', 'C:\\Users\\someone\\a.txt')])

    def test_paths_never_go_to_the_browser(self):
        # 12-01 15:09Z うにさん「ファイルパスなのにブラウザが開いていた」: パス・フォルダ・file:///（# 無し・.html でない # 付き）は
        # エクスプローラー・関連付けのアプリ（os.startfile）へ。ブラウザーは http(s) と、# の付いた file:/// の .html/.htm だけ
        # （前の形 CN_LINK_SELECT_IN_EXPLORER=0 で見る・理由は前の試験。今の形でもブラウザーへ渡るのは http(s) だけ:
        # tests_link_select_in_explorer_20261204）
        p = mock.patch.dict(os.environ, {'CN_LINK_SELECT_IN_EXPLORER': '0'})
        p.start(); self.addCleanup(p.stop)
        opened = []
        with mock.patch('webbrowser.open', lambda url: opened.append(('web', url)) or True), \
                mock.patch('os.startfile', lambda path: opened.append(('file', path)), create=True):
            for text in (r'C:\Users\someone\Pictures\Screenshots', r'C:\Users\someone\page.html', r'\\server\share\folder',
                         'file:///C:/Users/someone/Pictures/', 'file:///C:/Users/someone/memo.txt#part',
                         'file:///C:/Users/someone/page.htm#ch2', 'https://example.com/a'):
                T.open_link(T.find_links(text)[0], ask=lambda *a: True)
        self.assertEqual(opened, [('file', r'C:\Users\someone\Pictures\Screenshots'), ('file', r'C:\Users\someone\page.html'),
                                  ('file', r'\\server\share\folder'), ('file', 'C:\\Users\\someone\\Pictures'),
                                  ('file', r'C:\Users\someone\memo.txt'), ('web', 'file:///C:/Users/someone/page.htm#ch2'),
                                  ('web', 'https://example.com/a')])

    def test_at(self):
        line = r'場所は C:\Users\someone\Pictures\Screenshots です'
        self.assertTrue(T.at(line, line.index('Users')))
        self.assertFalse(T.at(line, 0))
        self.assertTrue(T.at('https://example.com/a', 3))
        self.assertTrue(T.at('www.example.com を見る', 4))
        self.assertTrue(T.at(FILE_URL, 2))

    def test_switch_off(self):
        with mock.patch.dict(os.environ, {'CN_FILE_URL_LINKS': '0'}):
            self.assertEqual(T.find_links(FILE_URL)[0].kind, 'path')                 # 前の形: 中の C:/… だけ


def child():
    import tkinter as tk
    from unittest.mock import Mock, patch
    from types import SimpleNamespace as NS
    import app
    import auto_candidates as AC
    from session import new_tab
    here = Path.cwd().resolve()
    assert (here / '.ui-links-no-reinput-test-isolated').is_file()
    rows = ['会議の資料を明日までに確認しておく。', r'C:\Users\someone\Pictures\Screenshots', 'https://example.com/page/index.html',
            FILE_URL, '駅前の店で昼ご飯を食べた。']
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
    with patch.object(app, 'GlobalHotkeys', return_value=Mock()), patch.object(app.CorrectNoteApp, '_first_run_setup', lambda *a: None), \
            patch('webbrowser.open', lambda *a, **k: True), patch('os.startfile', lambda *a, **k: None, create=True):
        a = app.CorrectNoteApp(root)
        root.geometry('1000x650+40+40')
        assert pump(120, lambda: a.line_results and a._analyze_pos >= len(a._analyze_todo or ()) and
                    not any(r.get('pending') for r in a.line_results)), 'analysis did not finish'
        pump(1.5)
        ed = a.editor

        def right_click(row, col):
            a._close_dropdown(); pump(0.2)
            ed.see('%d.0' % row); pump(0.1)
            bbox = ed.bbox('%d.%d' % (row, col))
            x, y = bbox[0] + 2, bbox[1] + bbox[3] // 2
            a._r3_press = None
            a._on_editor_right_click(NS(widget=ed, x=x, y=y, x_root=ed.winfo_rootx() + x, y_root=ed.winfo_rooty() + y, state=0))
            return pump(6.0, lambda: getattr(a, '_dropdown', None) is not None)

        def hover_ok(row, col):
            line = ed.get('%d.0' % row, '%d.end' % row)
            unit = dict(start=col, end=col + 3, text=line[col:col + 3])
            return AC._word_like(a, ed, 'editor', row, unit)
        got = {}
        for mode in ('0', ''):
            os.environ['CN_LINK_NO_REINPUT'] = mode
            out = dict(word=right_click(1, 1), path=right_click(2, 4), url=right_click(3, 9), file=right_click(4, 12),
                       hover_path=hover_ok(2, 3), hover_file=hover_ok(4, 12))
            a._close_dropdown(); pump(0.2)
            got[mode or 'new'] = out
        links = [l.kind for l in a._text_links.links_on_row(4)] if hasattr(a._text_links, 'links_on_row') else None
        got['file_link'] = [x.kind for x in __import__('text_links').find_links(rows[3])]
        assert not errors, errors
        print('LINKS', json.dumps(got), flush=True)
        a._on_close()


class InTheApp(unittest.TestCase):
    def test_no_reinput_on_links(self):
        from bundle_manifest import NAMES
        source = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix='correctnote-links-') as directory:
            dest = Path(directory).resolve()
            for entry in source.iterdir():
                if entry.is_file() and (entry.suffix == '.py' or entry.name in NAMES):
                    shutil.copy2(entry, dest / entry.name)
            (dest / '.ui-links-no-reinput-test-isolated').touch()
            run = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(dest / Path(__file__).name), '--child'],
                                 cwd=dest, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 encoding='utf-8', errors='replace', timeout=500)
            self.assertEqual(run.returncode, 0, run.stdout[-3000:])
            line = [l for l in run.stdout.splitlines() if l.startswith('LINKS ')]
            self.assertTrue(line, run.stdout[-3000:])
            got = json.loads(line[0][len('LINKS '):])
            new, old = got['new'], got['0']
            self.assertTrue(new['word'], got)                       # ふつうの語は今まで通り出る
            for name in ('path', 'url', 'file', 'hover_path', 'hover_file'):
                self.assertFalse(new[name], (name, got))
            self.assertTrue(old['path'] or old['url'] or old['file'], got)     # 前の形は出た
            self.assertEqual(got['file_link'], ['file'])


if __name__ == '__main__':
    if '--child' in sys.argv: child()
    else: unittest.main()
