# -*- coding: utf-8 -*-
"""コマンドの窓（2026-11-29 05:09Z うにさん・command_palette.py・goto_box.py・CN_COMMAND_PALETTE）。
「Ctrl+Shift+Pで、Ctrl+Gと同じウインドウを開く／開いたら、ウインドウを2行にして、以下を左側に書く　行番号でジャンプ　コマンドで
実行／右側は、上に入力欄、下にプルダウン／プルダウンを選ぶと、入力欄にコマンドが入る。引数が必要なものはコマンド後の半角スペースも
入れる。／上が空欄時に、プルダウンに書く文字列。ショートカットキーがあるものは、右端に括弧を付けずに書く。（19項目）／タブ移動は、
各タブへ移動できるようタブの分縦に並べる／（コマンドの書き方）／不足分は同じルールで用意する。／途中までコマンドを入れたら、残りの
予測をグレー文字で後ろに書く／また、プルダウンはフィルターをして候補のみ残す。」
・入力欄は1つ（上の段）。数字は今まで通りその行へ。コマンドの書き方に当たれば実行。どちらでもない字は今まで通り探す（Ctrl+G）
・プルダウン（下の段）は「名前＋右端にショートカット」。ショートカットはアプリのメニューの表示・キーの束縛から取る
・絞り込みは前方一致を上、部分一致を下。予測は一番上の候補の残りを灰色で。Tab・→（末尾）で受け入れる
・実行できない時は欄の下に理由を出し、窓は閉じない
CN_COMMAND_PALETTE=0 で前の形（1段の欄・Ctrl+Shift+P なし）。作り物の本体。窓は本体の中の欄だけ。"""
import os
import tkinter as tk
import unittest
from types import SimpleNamespace as NS
from unittest import mock
from unittest.mock import Mock

import command_palette as CP
import goto_box


class FakeWordBook:
    def __init__(self):
        self.calls = []
        self.window = None

    def select_set(self, i):
        self.calls.append(('set', i))

    def reset_current(self):
        self.calls.append(('reset',))


def fake_app(root=None, editor=None):
    calls = []
    tabs = [dict(title='会議のメモ'), dict(title='買い物リスト'), dict(title='議事録')]
    app = NS(root=root, editor=editor, result_view=None, status=Mock(), calls=calls,
             session=NS(tabs=tabs, active=0, current=lambda: tabs[0]))
    app._tab_full_name = lambda tab, active=None: tab['title']
    app._switch_tab = lambda i: calls.append(('tab', i))
    app.toggle_pick_mode = lambda *a, **k: calls.append(('quote',))
    app._pick_mode = None
    app._open_quick_capture = lambda src=None: calls.append(('quick',))
    app._toggle_word_book = lambda: calls.append(('wordbook',))
    app._word_book = FakeWordBook()
    app._goto_line = lambda line, centered=True, move_cursor=True, stay_at_top=False: calls.append(
        ('scroll', line, centered, move_cursor))
    app._toggle_ruler = lambda: calls.append(('ruler',))
    app._toggle_bookmark_from_menu = lambda: calls.append(('bookmark',))
    app._tab_path = lambda i: None
    app._reveal_in_explorer = lambda p: calls.append(('explorer', p))
    app.BACKUP_MANUAL_KEEP = 5
    app._make_manual_backup = lambda: calls.append(('backup',)) or 'x'
    app._open_in_window = lambda i: calls.append(('window', i))
    app._toggle_maximized = lambda: calls.append(('maximize',))
    app._minimize_window = lambda: calls.append(('minimize',))
    return app


class Parse(unittest.TestCase):
    def test_written_forms(self):
        cases = {
            'タブ移動 会議': ('tab', '会議'), 'タブ 買い': ('tab', '買い'), 'tab 議事': ('tab', '議事'),
            'Tab　会議': ('tab', '会議'),                                  # 全角の空白・大文字
            '単語帳セット 2': ('word_set', '2'), '単語帳 3': ('word_set', '3'), 'woodbook 1': ('word_set', '1'),
            'wood book 4': ('word_set', '4'), 'wood  2': ('word_set', '2'), 'book 1': ('word_set', '1'),
            'wordbook ２': ('word_set', '2'), 'word book 3': ('word_set', '3'),
            '別のウインドウで表示する': ('window', ''), '別ウインドウで表示する': ('window', ''), '別ウインドウ': ('window', ''),
            'デバッグ 行の状態': ('row_state', ''), 'debug 行の状態': ('row_state', ''), '行の状態': ('row_state', ''),
            'デバッグ：行の状態': ('row_state', ''),
            'デバッグ タイピング検査': ('typing_check', ''), 'debug タイピング検査': ('typing_check', ''),
            'タイピング検査': ('typing_check', ''),
            '引用を開始': ('quote', ''), '簡易入力': ('quick', ''), '単語帳を開く': ('word_book', ''),
            '単語帳をリセット': ('word_reset', ''), 'ruler': ('ruler', ''), 'ブックマーク': ('bookmark', ''),
            '最大化': ('maximize', ''), 'minimize': ('minimize', ''), '右のモニター': ('monitor_right', ''),
            'left monitor': ('monitor_left', ''), 'バックアップ': ('backup', ''), 'explorer': ('explorer', ''),
            'この行が上に来る位置にスクロール': ('scroll_top', ''), '中央にスクロール': ('scroll_center', ''),
        }
        for text, want in cases.items():
            got = CP.parse(text)
            self.assertIsNotNone(got, text)
            self.assertEqual((got[0]['key'], got[1]), want, text)

    def test_not_a_command(self):
        for text in ('Apple', '25', '会議', 'tabby', 'タブレット', ''):
            self.assertIsNone(CP.parse(text), text)


class Rows(unittest.TestCase):
    def test_empty_lists_all_with_one_row_per_tab(self):
        app = fake_app()
        rows = CP.rows(app, '')
        names = [r['name'] for r in rows]
        self.assertEqual(names[:3], ['タブ移動 会議のメモ', 'タブ移動 買い物リスト', 'タブ移動 議事録'])
        for name in ('引用を開始', '簡易入力を開く', '単語帳を開く', '単語帳セットを切り替え', '単語帳をリセット（現在のセット）',
                     'この行が上に来る位置にスクロール', 'この行が中央に来る位置にスクロール', 'ルーラーをオンオフ',
                     'ブックマークのオンオフ', 'エクスプローラで選択', 'バックアップを作成', '別のウインドウで表示する', '最大化',
                     '最小化', 'ウインドウを右のモニターに移動', 'ウインドウを左のモニターに移動', 'デバッグ：行の状態',
                     'デバッグ：タイピング検査'):
            self.assertIn(name, names)
        # 19番目の命令「絵文字の描き直しを減らす（試し）」（2026-12-02 うにさんが案B を「試す」を選んだ）
        self.assertIn('絵文字の描き直しを減らす（試し）', names)
        # 「タブ移動で補正欄の画を見せる（試し）」は外した（2026-12-08 うにさんがカードで「外す」: 裏に絵のあるテーマでは
        # 効かなかった）。一度足して20個になり、外して19個に戻った
        self.assertNotIn('タブ移動で補正欄の画を見せる（試し）', names)
        self.assertEqual(len(rows), 3 + 19)

    def test_filter_prefix_first_then_part(self):
        app = fake_app()
        names = [r['name'] for r in CP.rows(app, 'ル')]
        self.assertEqual(names[0], 'ルーラーをオンオフ')                    # 前方一致が上
        names = [r['name'] for r in CP.rows(app, 'スクロール')]
        self.assertEqual(names, ['この行が上に来る位置にスクロール', 'この行が中央に来る位置にスクロール'])   # 部分一致
        names = [r['name'] for r in CP.rows(app, 'タブ 買')]
        self.assertEqual(names, ['タブ移動 買い物リスト'])
        self.assertEqual(CP.rows(app, '25'), [])

    def test_inserted_text_has_a_space_for_arguments(self):
        app = fake_app()
        by = {r['name']: r for r in CP.rows(app, '')}
        self.assertEqual(by['単語帳セットを切り替え']['insert'], '単語帳セット ')
        self.assertEqual(by['タブ移動 議事録']['insert'], 'タブ移動 議事録')
        self.assertEqual(by['最大化']['insert'], '最大化')

    def test_prediction(self):
        app = fake_app()
        self.assertEqual(CP.predict(app, 'ルー'), 'ラーをオンオフ')
        self.assertEqual(CP.predict(app, 'tab 議'), '事録')
        self.assertEqual(CP.predict(app, 'woo'), 'dbook ')
        self.assertEqual(CP.predict(app, ''), '')
        self.assertEqual(CP.predict(app, 'Apple'), '')

    def test_shortcuts_come_from_the_app(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        menu = tk.Menu(root, tearoff=0)
        menu.add_command(label='ブックマーク切替', accelerator='Break / Ctrl+Space')
        menu.add_command(label='簡易入力ウィンドウを開く', accelerator='Ctrl+Insert')
        root.bind_all('<Control-Tab>', lambda e: None)
        app = fake_app(root)
        app._menus = [menu]
        by = {r['name']: r['shortcut'] for r in CP.rows(app, '')}
        self.assertEqual(by['ブックマークのオンオフ'], 'Break / Ctrl+Space')
        self.assertEqual(by['簡易入力を開く'], 'Ctrl+Insert')
        self.assertEqual(by['タブ移動 会議のメモ'], 'Ctrl+Tab')
        self.assertEqual(by['最大化'], '')
        menu.entryconfigure(0, accelerator='Ctrl+B')                       # 割り当てが変われば表示も
        self.assertEqual({r['name']: r['shortcut'] for r in CP.rows(app, '')}['ブックマークのオンオフ'], 'Ctrl+B')


class Run(unittest.TestCase):
    def test_commands_call_the_app(self):
        app = fake_app()
        target = NS(index=lambda i: '12.4')
        for text, want in (('タブ 買い', ('tab', 1)), ('tab 議', ('tab', 2)), ('単語帳 3', ('set', 2)),
                           ('引用を開始', ('quote',)), ('簡易入力', ('quick',)), ('ruler', ('ruler',)),
                           ('ブックマーク', ('bookmark',)), ('最大化', ('maximize',)), ('最小化', ('minimize',)),
                           ('別ウインドウ', ('window', 0)), ('バックアップ', ('backup',)),
                           ('上にスクロール', ('scroll', 12, False, False)), ('中央にスクロール', ('scroll', 12, True, False))):
            app.calls.clear()
            app._word_book.calls.clear()
            ok, message = CP.run(app, text, target)
            self.assertTrue(ok, (text, message))
            got = (app.calls + app._word_book.calls)[-1]
            self.assertEqual(got, want, text)

    def test_tabs_with_the_same_name(self):
        app = fake_app()
        app.session.tabs[:] = [dict(title='無題'), dict(title='無題'), dict(title='議事録')]
        names = [r['name'] for r in CP.rows(app, '')][:3]
        self.assertEqual(names, ['タブ移動 無題（1）', 'タブ移動 無題（2）', 'タブ移動 議事録'])   # 何番目かで分ける
        ok, _ = CP.run(app, 'タブ移動 無題（2）', NS(index=lambda i: '1.0'))
        self.assertTrue(ok)
        self.assertEqual(app.calls[-1], ('tab', 1))

    def test_reasons_when_it_cannot_run(self):
        app = fake_app()
        target = NS(index=lambda i: '1.0')
        for text in ('タブ ない名前', 'タブ', '単語帳 5', 'explorer'):
            ok, message = CP.run(app, text, target)
            self.assertFalse(ok, text)
            self.assertTrue(message, text)
        self.assertEqual(app.calls, [])


class Box(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'CN_COMMAND_PALETTE': ''})
        p.start()
        self.addCleanup(p.stop)
        self.root = tk.Tk()
        self.root.geometry('700x420+40+40')
        self.addCleanup(self.root.destroy)
        self.editor = tk.Text(self.root, height=12)
        self.editor.pack(fill='both', expand=True)
        self.editor.insert('1.0', '\n'.join('%d 行目' % i for i in range(1, 41)))
        self.app = fake_app(self.root, self.editor)
        self.box = goto_box.install(self.app)
        self.root.update()
        self.editor.focus_force()
        self.root.update()

    def labels(self):
        out, stack = [], [self.box.frame]
        while stack:
            w = stack.pop()
            if isinstance(w, tk.Label):
                out.append(str(w.cget('text')))
            stack.extend(w.winfo_children())
        return out

    def test_two_rows_and_the_list(self):
        self.assertEqual(self.box.open(), 'break')
        self.root.update()
        labels = self.labels()
        self.assertIn('行番号でジャンプ', labels)
        self.assertIn('コマンドで実行', labels)
        self.assertEqual(len(self.box.list_rows), 22)      # 絵文字の描き直しを減らす（12-02）で1つ増えた。タブ移動で補正欄の画（12-08）は足して、うにさんの「外す」で外した
        self.assertGreater(self.box.listbox.winfo_rooty(), self.box.entry.winfo_rooty())   # 入力欄の下
        self.box.var.set('ル')
        self.root.update()
        self.assertEqual(self.box.list_rows[0]['name'], 'ルーラーをオンオフ')
        self.assertEqual(self.box.ghost.cget('text'), 'ーラーをオンオフ')
        self.assertTrue(self.box.ghost.winfo_ismapped())
        self.box._accept_prediction()
        self.assertEqual(self.box.var.get(), 'ルーラーをオンオフ')
        self.box._enter()
        self.assertIn(('ruler',), self.app.calls)
        self.assertIsNone(self.box.frame)

    def test_choose_puts_the_command_in_the_box(self):
        self.box.open()
        self.root.update()
        names = [r['name'] for r in self.box.list_rows]
        self.box._choose(names.index('単語帳セットを切り替え'))
        self.assertEqual(self.box.var.get(), '単語帳セット ')
        self.assertIsNotNone(self.box.frame)                              # まだ実行しない
        self.box.var.set('単語帳セット 9')
        self.box._enter()
        self.assertIsNotNone(self.box.frame)                              # 実行できない: 閉じずに理由
        self.assertTrue(self.box.reason.cget('text'))
        self.box.var.set('単語帳セット 2')
        self.box._enter()
        self.assertEqual(self.app._word_book.calls, [('set', 1)])
        self.assertIsNone(self.box.frame)

    def test_ctrl_shift_p_and_numbers_still_jump(self):
        self.assertTrue(self.root.bind('<Control-P>'))
        self.box.open()
        self.box.var.set('25')
        self.box._enter()
        self.assertIn(('scroll', 25, True, True), self.app.calls)

    def test_box_is_empty_after_running(self):
        # 11-29 06:20Z うにさん「コマンドパレットの入力欄は、実行したら空欄に戻す」（CN_PALETTE_CLEAR）。行へ・探すも同じ
        for text in ('ruler', '25', '行目'):
            self.box.open()
            self.box.var.set(text)
            self.box._enter()
            self.box.open()
            self.assertEqual(self.box.var.get(), '', text)
            self.box.close()
        with mock.patch.dict(os.environ, {'CN_PALETTE_CLEAR': '0'}):
            self.box.open()
            self.box.var.set('25')
            self.box._enter()
            self.box.open()
            self.assertEqual(self.box.var.get(), '25')                    # 前の形: 前の入力を選んだ形で出す
            self.box.close()

    def test_switch_off_is_the_old_box(self):
        with mock.patch.dict(os.environ, {'CN_COMMAND_PALETTE': '0'}):
            self.box.open()
            self.root.update()
            self.assertIn('行番号か文字列', self.labels())
            self.assertIsNone(getattr(self.box, 'listbox', None))
            self.box.close()


if __name__ == '__main__':
    unittest.main()
