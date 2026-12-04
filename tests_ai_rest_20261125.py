# -*- coding: utf-8 -*-
"""AI分析の残りの直し（2026-11-25 09:00Z うにさん「2と3と4と、pickleが必要であれば進めてください」）。
A. 実行できるファイル・ネットワークの共有フォルダ（UNC）のリンクだけ、開く前に確かめる（text_links・CN_LINK_CONFIRM_EXEC）
B. 変換中に Ctrl+V を2回押すと2回目が捨てられる → 1つ目の後に続けて貼る（app._complete_bracket_composition・CN_PASTE_DURING_COMP）
C. 閉じたタブ・空にする前の本文を解析の控えのファイルに書かない（app._analysis_cache_payload・CN_CACHE_DROP_CLOSED）
D. バックアップの数を0件にしたら、確かめて今あるものも消す（backup_purge・CN_BACKUP_ZERO_PURGE）
作り物のフォルダ・作り物の変換中の状態だけ（本物のファイル・IME・窓は使わない）。"""
import os
import shutil
import tempfile
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import text_links as TL


class LinkConfirm(unittest.TestCase):
    def link(self, target):
        return TL.Link(0, len(target), target, 'url' if target.startswith('http') else 'path')

    def test_which_links_ask(self):
        for target in (r'C:\tools\setup.exe', r'C:\a\run.BAT', r'D:\x\y.cmd', r'C:\s\a.ps1', r'C:\s\a.vbs',
                       r'C:\s\a.js', r'C:\s\a.msi', r'C:\s\a.scr', r'C:\Users\me\Desktop\app.lnk', 'C:/a/b.com',
                       '"C:\\a b\\c.exe"'):
            self.assertEqual(TL.needs_confirm(self.link(target)), TL.CONFIRM_EXEC, target)
        for target in (r'\\server\share', r'\\server\share\memo.txt', r'\\nas\docs\a.exe'):
            self.assertEqual(TL.needs_confirm(self.link(target)), TL.CONFIRM_UNC, target)
        for target in (r'C:\memo\a.txt', r'C:\memo', 'C:/memo/', r'D:\pics\a.png', r'C:\a\exe', r'C:\a.exe\b.txt',
                       'https://example.com/a.exe'):
            self.assertIsNone(TL.needs_confirm(self.link(target)), target)

    def test_open_asks_and_respects_no(self):
        opened = []
        with mock.patch('os.startfile', create=True, new=lambda p: opened.append(p)):
            self.assertFalse(TL.open_link(self.link(r'C:\a\b.exe'), ask=lambda q, t, p: False))
            self.assertEqual(opened, [])                                         # 「いいえ」: 開かない
            self.assertTrue(TL.open_link(self.link(r'C:\a\b.exe'), ask=lambda q, t, p: True))
            asked = []
            self.assertTrue(TL.open_link(self.link(r'C:\a\b.txt'), ask=lambda q, t, p: asked.append(t)))
            self.assertEqual(asked, [])                                          # ほかは確かめずに開く
            self.assertEqual(opened, [r'C:\a\b.exe', r'C:\a\b.txt'])
            with mock.patch.dict(os.environ, {'CN_LINK_CONFIRM_EXEC': '0'}):
                TL.open_link(self.link(r'\\srv\s'), ask=lambda q, t, p: asked.append(t))
            self.assertEqual(asked, [])                                          # 前の形: 確かめない

    def test_english(self):
        import ui_lang
        saved = ui_lang._lang
        try:
            ui_lang._lang = 'en'
            ui_lang._cache.clear()
            for text in (TL.CONFIRM_EXEC, TL.CONFIRM_UNC, TL.CONFIRM_TITLE):
                self.assertNotRegex(ui_lang.tr(text), '[ぁ-んァ-ン一-龥]', text)
        finally:
            ui_lang._lang = saved
            ui_lang._cache.clear()


class PasteTwice(unittest.TestCase):
    def test_second_paste_runs_after_the_first(self):
        import app
        done = []
        fake = NS(_pending_bracket_composition=dict(kind=None, pair=None, then=lambda: done.append(1)))
        f = app.CorrectNoteApp._complete_bracket_composition
        self.assertTrue(f(fake, None, None, None, then=lambda: done.append(2)))     # 確定を待っている間の2回目
        self.assertTrue(f(fake, None, None, None, then=lambda: done.append(3)))     # 3回目も
        fake._pending_bracket_composition['then']()                                   # 確定が届いた
        self.assertEqual(done, [1, 2, 3])

    def test_old_form_drops(self):
        import app
        done = []
        fake = NS(_pending_bracket_composition=dict(kind=None, pair=None, then=lambda: done.append(1)))
        with mock.patch.dict(os.environ, {'CN_PASTE_DURING_COMP': '0'}):
            app.CorrectNoteApp._complete_bracket_composition(fake, None, None, None, then=lambda: done.append(2))
        fake._pending_bracket_composition['then']()
        self.assertEqual(done, [1])                                                   # 前の形: 2回目は捨てられていた


class CacheDropClosed(unittest.TestCase):
    def fake(self, texts, editor=''):
        import app
        f = NS(session=NS(tabs=[{'text': t} for t in texts]), _analyze_text=editor,
               editor_source_text=lambda: editor, _analysis_key=app.CorrectNoteApp._analysis_key)
        f._live_tab_keys = lambda: app.CorrectNoteApp._live_tab_keys(f)
        return f

    def test_only_open_tabs_are_written(self):
        import app
        f = self.fake(['開いている\n', '二つ目'], editor='いま出している')
        tabs = {'開いている': [1], '閉じた': [2], '空にする前': [3], 'いま出している': [4]}
        partial = {'二つ目': [None], '閉じた途中': [None]}
        kept, kept_partial = app.CorrectNoteApp._drop_closed_from_cache(f, tabs, partial)
        self.assertEqual(set(kept), {'開いている', 'いま出している'})
        self.assertEqual(set(kept_partial), {'二つ目'})

    def test_payload_calls_the_filter_and_switch(self):
        import inspect
        import app
        src = inspect.getsource(app.CorrectNoteApp._analysis_cache_payload)
        self.assertIn("CN_CACHE_DROP_CLOSED", src)
        self.assertIn('_drop_closed_from_cache', src)
        src = inspect.getsource(app.CorrectNoteApp._close_tab)
        self.assertIn('_analysis_autosaved_rows = None', src)                        # 閉じたら次の見回りで書き直す

    def test_saved_file_keeps_only_given_tabs(self):
        import analysis_cache
        d = tempfile.mkdtemp(prefix='cn-cache-drop-')
        self.addCleanup(shutil.rmtree, d, True)
        path = os.path.join(d, 'analysis_cache.json')
        row = lambda line: {'original': line, 'analysis_status': 'complete'}
        with mock.patch.object(analysis_cache, 'reusable_result', lambda r: True):
            analysis_cache.save(path, 'fp', {'閉じた': [row('閉じた')], '開いている': [row('開いている')]})
            analysis_cache.save(path, 'fp', {'開いている': [row('開いている')]}, keep_texts={'開いている'})
        with open(path, encoding='utf-8') as fh:
            data = fh.read()
        self.assertNotIn('閉じた', data)                                              # 書き直すと消える


class BackupPurge(unittest.TestCase):
    def setUp(self):
        import tab_backup
        self.base = tempfile.mkdtemp(prefix='cn-backup-purge-')
        self.addCleanup(shutil.rmtree, self.base, True)
        for key in ('id:a', 'id:b'):
            tab_backup.save(self.base, key, '本文' + key, 5, title='t')
            tab_backup.save_manual(self.base, key, '手動' + key, 5, title='t')
        tab_backup.save_manual(self.base, 'id:c', '手動だけ', 5, title='t')
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)

    def app(self, keep=0, manual=5):
        return NS(root=self.root, BACKUP_KEEP=keep, BACKUP_MANUAL_KEEP=manual, flashed=[],
                  _flash_editor_header=lambda text: None)

    def test_counts_and_purges_daily_only(self):
        import backup_purge as BP
        self.assertEqual(len(BP.files(self.base, False)), 2)
        self.assertEqual(len(BP.files(self.base, True)), 3)
        asked = []
        app = self.app(keep=0)
        n = BP.check(app, 'backup_keep', self.base, asker=lambda a, m, c, t, p: asked.append((m, c, t)) or True)
        self.assertEqual(asked, [(False, 2, 2)])                                     # 何件・何タブ分を示す
        self.assertEqual(n, 2)
        self.assertEqual(BP.files(self.base, False), [])
        self.assertEqual(len(BP.files(self.base, True)), 3)                          # 手動の分は消さない

    def test_no_keeps_them(self):
        import backup_purge as BP
        BP.check(self.app(keep=0), 'backup_keep', self.base, asker=lambda *a: False)
        self.assertEqual(len(BP.files(self.base, False)), 2)

    def test_manual_zero_and_empty_folder_goes(self):
        import backup_purge as BP
        import tab_backup
        BP.check(self.app(manual=0), 'backup_manual_keep', self.base, asker=lambda *a: True)
        self.assertEqual(BP.files(self.base, True), [])
        self.assertFalse(os.path.exists(tab_backup.folder_for(self.base, 'id:c')))   # 名前の控えごと
        self.assertTrue(os.path.exists(tab_backup.folder_for(self.base, 'id:a')))

    def test_waits_and_skips_when_not_zero_any_more(self):
        import backup_purge as BP
        app = self.app(keep=0)
        asked = []
        with mock.patch.object(BP, 'WAIT_MS', 30):
            self.assertTrue(BP.changed(app, 'backup_keep', 5, 0))
            app._backup_purge_job and self.root.after_cancel(app._backup_purge_job)
        app.BACKUP_KEEP = 3                                                           # スライダーが通っただけ
        self.assertEqual(BP.check(app, 'backup_keep', self.base, asker=lambda *a: asked.append(a) or True), 0)
        self.assertEqual(asked, [])
        self.assertFalse(BP.changed(app, 'backup_keep', 0, 0))                       # 0 から 0 は聞かない
        self.assertFalse(BP.changed(app, 'respell_attempts', 5, 0))

    def test_switch_off(self):
        import backup_purge as BP
        with mock.patch.dict(os.environ, {'CN_BACKUP_ZERO_PURGE': '0'}):
            self.assertFalse(BP.changed(self.app(keep=0), 'backup_keep', 5, 0))

    def test_debug_menu_hook(self):
        import debug_menu
        calls = []
        class FakeApp:
            BACKUP_KEEP = 5
            BACKUP_KEEP_MAX = 20
            BACKUP_MANUAL_KEEP = 5
            BACKUP_MANUAL_KEEP_MAX = 20
        app = FakeApp()
        app.settings = NS(get=lambda k: {}, set=lambda k, v: None, save=lambda: None)
        with mock.patch('backup_purge.changed', lambda *a: calls.append(a[1:])):
            debug_menu.set_value(app, 'backup_keep', 0, save=False)
        self.assertEqual(calls, [('backup_keep', 5, 0)])

    def test_english(self):
        import ui_lang
        import backup_purge as BP
        saved = ui_lang._lang
        try:
            ui_lang._lang = 'en'
            ui_lang._cache.clear()
            for text in (BP.TITLE, BP.QUESTION_DAILY, BP.QUESTION_MANUAL):
                self.assertNotRegex(ui_lang.tr(text), '[ぁ-んァ-ン一-龥]', text)
        finally:
            ui_lang._lang = saved
            ui_lang._cache.clear()


if __name__ == '__main__':
    unittest.main()
