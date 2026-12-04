# -*- coding: utf-8 -*-
"""ファイルのパスのリンクは、エクスプローラーでそのファイルを選んだ状態にするだけ（2026-12-04 15:48Z うにさん
「ファイルパスをクリックした場合は、エクスプローラを開いて、そのファイルが選択された状態にします。実行したり開いたりしません。
エクスプローラの引数で選択状態にすることができます」・CN_LINK_SELECT_IN_EXPLORER）。
・ファイル（C:\\…・C:/…・file:///、.exe・.html・# の付いた .html も）: explorer.exe /select,"パス" を1つの文字列で shell=False。
  os.startfile もブラウザーも呼ばない。実行できる種類の確認は出さない
・フォルダ: エクスプローラーでそのフォルダを開く
・無いファイル: 親のフォルダがあれば開く・無ければ何も開かず OSError（ステータスに出る）
・空白・カンマ・日本語のパス: 引用符の中にそのまま入る（\\" にならない）
・ネットワークの共有（\\\\…）は今までどおり確かめる・http(s) はブラウザー
・CN_LINK_SELECT_IN_EXPLORER=0（前の形）では os.startfile で開く
本物のエクスプローラーは開かない（subprocess.Popen を差し替える）。"""
import os
import shutil
import tempfile
import unittest
from unittest import mock

import text_links as T


class SelectInExplorer(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_LINK_SELECT_IN_EXPLORER': '', 'CN_FILE_URL_LINKS': '', 'CN_LINK_CONFIRM_EXEC': ''})
        p.start(); self.addCleanup(p.stop)
        self.dir = tempfile.mkdtemp(prefix='cn link ')
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.sub = os.path.join(self.dir, '資料 a,b')
        os.mkdir(self.sub)
        self.files = {}
        for name in ('tool.exe', 'page.html', '会議 メモ, 下書き.txt', 'run.bat'):
            path = os.path.join(self.sub, name)
            open(path, 'w').close()
            self.files[name] = path
        self.calls = []
        self.opened = []
        for target, value in (('subprocess.Popen', lambda cmd, **kw: self.calls.append((cmd, kw))),
                              ('os.startfile', lambda *a, **k: self.opened.append(('startfile', a))),
                              ('webbrowser.open', lambda *a, **k: self.opened.append(('web', a)) or True)):
            q = mock.patch(target, value, create=True)
            q.start(); self.addCleanup(q.stop)
        self.explorer = '"%s"' % os.path.join(os.environ.get('SystemRoot') or os.environ.get('windir') or 'C:\\Windows', 'explorer.exe')

    def click(self, text, ask=None):
        links = T.find_links(text)
        self.assertEqual(len(links), 1, (text, links))
        return T.open_link(links[0], ask=ask or (lambda *a: self.fail('asked: %r' % (a,))))

    def test_files_are_selected_never_opened(self):
        for name in ('tool.exe', 'page.html', 'run.bat', '会議 メモ, 下書き.txt'):
            path = self.files[name]
            with self.subTest(name=name):
                self.calls.clear()
                self.assertTrue(self.click('"%s"' % path))                  # 空白入りは引用符で囲んだ時だけリンク
                self.assertEqual(self.calls, [('%s /select,"%s"' % (self.explorer, path), {'shell': False})])
        self.assertEqual(self.opened, [])                                    # 実行も関連付けでも開かない

    def test_forward_slashes_and_file_url(self):
        path = self.files['tool.exe']
        self.assertTrue(self.click('"%s"' % path.replace('\\', '/')))
        url = 'file:///' + self.files['page.html'].replace('\\', '/').replace(' ', '%20') + '#ch1'
        self.assertTrue(self.click(url))
        self.assertEqual(self.calls, [('%s /select,"%s"' % (self.explorer, path), {'shell': False}),
                                      ('%s /select,"%s"' % (self.explorer, self.files['page.html']), {'shell': False})])
        self.assertEqual(self.opened, [])                                    # # の付いた .html もブラウザーへ渡さない

    def test_folder_opens(self):
        self.assertTrue(self.click('"%s"' % self.sub))
        self.assertTrue(self.click('"%s\\"' % self.sub))
        self.assertEqual(self.calls, [('%s "%s"' % (self.explorer, self.sub), {'shell': False})] * 2)
        self.assertEqual(self.opened, [])

    def test_missing_file_opens_its_folder_or_nothing(self):
        self.assertTrue(self.click('"%s"' % os.path.join(self.sub, 'ない.txt')))
        self.assertEqual(self.calls, [('%s "%s"' % (self.explorer, self.sub), {'shell': False})])
        self.calls.clear()
        with self.assertRaises(OSError):
            self.click('"%s"' % os.path.join(self.dir, 'no_dir_x', 'none.txt'))
        self.assertEqual(self.calls, [])
        self.assertEqual(self.opened, [])

    def test_unc_is_still_confirmed_and_url_goes_to_browser(self):
        asked = []
        self.assertFalse(self.click(r'\\server\share\a.exe', ask=lambda q, t, p=None: asked.append(q) or False))
        self.assertEqual(asked, [T.CONFIRM_UNC])
        self.assertEqual(self.calls, [])
        self.assertTrue(self.click('https://example.com/a'))
        self.assertEqual(self.opened, [('web', ('https://example.com/a',))])
        self.assertEqual(self.calls, [])

    def test_no_exec_confirm(self):
        self.assertIsNone(T.needs_confirm(T.find_links('"%s"' % self.files['tool.exe'])[0]))
        self.assertEqual(T.needs_confirm(T.find_links(r'\\server\share\a.txt')[0]), T.CONFIRM_UNC)

    def test_switch_off_is_the_old_way(self):
        with mock.patch.dict(os.environ, {'CN_LINK_SELECT_IN_EXPLORER': '0'}):
            self.assertTrue(self.click('"%s"' % self.files['会議 メモ, 下書き.txt']))
            self.assertEqual(T.needs_confirm(T.find_links('"%s"' % self.files['tool.exe'])[0]), T.CONFIRM_EXEC)
        self.assertEqual(self.opened, [('startfile', (self.files['会議 メモ, 下書き.txt'],))])
        self.assertEqual(self.calls, [])


class StemMatch(SelectInExplorer):
    """拡張子を抜いたパス（2026-12-04 16:00Z うにさん「更新日時が最新の1つは可能か」・CN_LINK_SELECT_STEM_MATCH）。
    そのままでは見つからない時、親のフォルダの中で拡張子を除いた名前が同じファイル（大文字小文字は区別しない）を探し、
    1つならそれ、複数なら更新日時が最新の1つを選ぶ。同じ名前のフォルダは今どおり先に開く。無ければ今どおり親のフォルダ。"""

    def setUp(self):
        super().setUp()
        p = mock.patch.dict(os.environ, {'CN_LINK_SELECT_STEM_MATCH': ''})
        p.start(); self.addCleanup(p.stop)
        self.stem = os.path.join(self.dir, '議事録')
        os.mkdir(self.stem)
        self.notes = {}
        for i, name in enumerate(('週報 12月.txt', '週報 12月.DOCX', '週報 12月.md', '週報 12月の案.txt', '単独メモ.log')):
            path = os.path.join(self.stem, name)
            open(path, 'w').close()
            os.utime(path, (1700000000 + i * 10, 1700000000 + (100 if name.endswith('.DOCX') else i * 10)))
            self.notes[name] = path
        os.mkdir(os.path.join(self.stem, '資料'))
        open(os.path.join(self.stem, '資料.txt'), 'w').close()

    def select(self, path):
        return [('%s /select,"%s"' % (self.explorer, path), {'shell': False})]

    def test_one_match(self):
        self.assertTrue(self.click('"%s"' % os.path.join(self.stem, '単独メモ')))
        self.assertEqual(self.calls, self.select(self.notes['単独メモ.log']))
        self.assertEqual(self.opened, [])

    def test_newest_of_many_and_case(self):
        self.assertTrue(self.click('"%s"' % os.path.join(self.stem, '週報 12月')))          # .txt・.DOCX・.md の中で最新は .DOCX
        self.calls_newest = list(self.calls); self.calls.clear()
        os.utime(self.notes['週報 12月.md'], (1700000000, 1700000500))
        self.assertTrue(self.click('"%s"' % os.path.join(self.stem, '週報 12月')))
        self.assertEqual(self.calls_newest, self.select(self.notes['週報 12月.DOCX']))
        self.assertEqual(self.calls, self.select(self.notes['週報 12月.md']))        # 更新日時が変われば選ぶ物も変わる
        self.calls.clear()
        report = os.path.join(self.stem, 'Weekly Report.TXT')
        open(report, 'w').close()
        self.assertTrue(self.click('"%s"' % os.path.join(self.stem, 'weekly REPORT')))   # 大文字小文字は区別しない
        self.assertEqual(self.calls, self.select(report))
        self.assertEqual(self.opened, [])

    def test_same_named_folder_first(self):
        self.assertTrue(self.click('"%s"' % os.path.join(self.stem, '資料')))
        self.assertEqual(self.calls, [('%s "%s"' % (self.explorer, os.path.join(self.stem, '資料')), {'shell': False})])

    def test_no_match_opens_the_folder(self):
        self.assertTrue(self.click('"%s"' % os.path.join(self.stem, '月報')))
        self.assertEqual(self.calls, [('%s "%s"' % (self.explorer, self.stem), {'shell': False})])

    def test_switch_off_opens_the_folder(self):
        with mock.patch.dict(os.environ, {'CN_LINK_SELECT_STEM_MATCH': '0'}):
            self.assertTrue(self.click('"%s"' % os.path.join(self.stem, '単独メモ')))
        self.assertEqual(self.calls, [('%s "%s"' % (self.explorer, self.stem), {'shell': False})])


if __name__ == '__main__':
    unittest.main()
