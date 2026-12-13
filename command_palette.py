# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""コマンドの窓（Ctrl+G・Ctrl+Shift+P の欄の下の段・2026-11-29 05:09Z うにさん）。

うにさん「Ctrl+Shift+Pで、Ctrl+Gと同じウインドウを開く／開いたら、ウインドウを2行にして、以下を左側に書く　行番号でジャンプ
コマンドで実行／右側は、上に入力欄、下にプルダウン／プルダウンを選ぶと、入力欄にコマンドが入る。引数が必要なものはコマンド後の
半角スペースも入れる。／（上が空欄時に）ショートカットキーがあるものは、右端に括弧を付けずに書く。／タブ移動は、各タブへ移動
できるようタブの分縦に並べる／（コマンドの書き方）／不足分は同じルールで用意する。／途中までコマンドを入れたら、残りの予測を
グレー文字で後ろに書く／また、プルダウンはフィルターをして候補のみ残す。」

ここは窓を持たない部分（コマンドの表・書き方の読み取り・絞り込み・予測・実行）。窓は goto_box.py。
・書き方は「日本語の名前そのまま／短い日本語／英語」。うにさんが書いた書き方はそのまま（woodbook・wood book・wood・book）。
  打ち違いの吸収で wordbook・word book・word も同じに受ける。字は NFKC（全角の数字・空白も）・英字は小文字で比べる
・タブ移動の [文字列] はタブの名前の一部（前方一致を先・次に部分一致・同じなら左のタブ）
・ショートカットは決め打ちしない: アプリのメニューの右の表示（accelerator）か、キーの束縛があればその名前
CN_COMMAND_PALETTE=0 で使わない（goto_box が前の1段の欄になる）。試験: tests_command_palette_20261129"""
import os
import unicodedata


def enabled(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_COMMAND_PALETTE') != '0'


# 表の並び＝プルダウンの並び（うにさんの書いた順）。
# key: 実行の名前・name: プルダウンの名前・forms: 書き方（長いものから当てる）・arg: 引数の種類（None・'tab'・'set'）・
# insert: プルダウンで選んだ時に入力欄に入れる字・keys: ショートカットの出どころ（('menu', メニューの名前) か
# ('bind', 束縛, 表示)）
COMMANDS = (
    dict(key='tab', name='タブ移動', forms=('タブ移動', 'タブ', 'tab'), arg='tab',
         keys=(('bind', '<Control-Tab>', 'Ctrl+Tab'),)),
    dict(key='quote', name='引用を開始', forms=('引用を開始', '引用', 'quote'),
         keys=(('menu', '語を拾って差し込む'),)),
    dict(key='quick', name='簡易入力を開く', forms=('簡易入力を開く', '簡易入力', 'quick'),
         keys=(('menu', '簡易入力ウィンドウを開く'),)),
    dict(key='word_book', name='単語帳を開く', forms=('単語帳を開く', '単語帳表示', 'wordbook open'),
         keys=(('menu', '単語帳を開く／閉じる'),)),
    dict(key='word_set', name='単語帳セットを切り替え', insert='単語帳セット ', arg='set',
         forms=('単語帳セットを切り替え', '単語帳セット', '単語帳', 'woodbook', 'wood book', 'wood', 'book',
                'wordbook', 'word book', 'word')),
    dict(key='word_reset', name='単語帳をリセット（現在のセット）',
         forms=('単語帳をリセット（現在のセット）', '単語帳をリセット', 'リセット', 'reset wordbook', 'reset')),
    dict(key='scroll_top', name='この行が上に来る位置にスクロール',
         forms=('この行が上に来る位置にスクロール', '上にスクロール', 'scroll top')),
    dict(key='scroll_center', name='この行が中央に来る位置にスクロール',
         forms=('この行が中央に来る位置にスクロール', '中央にスクロール', 'scroll center')),
    dict(key='ruler', name='ルーラーをオンオフ', forms=('ルーラーをオンオフ', 'ルーラー', 'ruler')),
    dict(key='bookmark', name='ブックマークのオンオフ', forms=('ブックマークのオンオフ', 'ブックマーク', 'bookmark'),
         keys=(('menu', 'ブックマーク切替'),)),
    dict(key='explorer', name='エクスプローラで選択', forms=('エクスプローラで選択', 'エクスプローラ', 'explorer')),
    dict(key='backup', name='バックアップを作成', forms=('バックアップを作成', 'バックアップ', 'backup')),
    dict(key='window', name='別のウインドウで表示する',
         forms=('別のウインドウで表示する', '別ウインドウで表示する', '別ウインドウ', 'window')),
    dict(key='maximize', name='最大化', forms=('最大化', '最大', 'maximize')),
    dict(key='minimize', name='最小化', forms=('最小化', '最小', 'minimize')),
    dict(key='monitor_right', name='ウインドウを右のモニターに移動',
         forms=('ウインドウを右のモニターに移動', '右のモニター', 'right monitor')),
    dict(key='monitor_left', name='ウインドウを左のモニターに移動',
         forms=('ウインドウを左のモニターに移動', '左のモニター', 'left monitor')),
    dict(key='row_state', name='デバッグ：行の状態', dev=True,
         forms=('デバッグ：行の状態', 'デバッグ 行の状態', 'debug 行の状態', '行の状態')),
    dict(key='typing_check', name='デバッグ：タイピング検査',
         forms=('デバッグ：タイピング検査', 'デバッグ タイピング検査', 'debug タイピング検査', 'タイピング検査')),
    # 絵文字の色の重ねの描き直しを減らす試し（2026-12-02 うにさん・emoji_color.toggle_less_repaint・再起動せずに切り替わる）
    dict(key='emoji_less_repaint', name='絵文字の描き直しを減らす（試し）', dev=True,
         forms=('絵文字の描き直しを減らす（試し）', '絵文字の描き直しを減らす', '絵文字の描き直し', 'emoji repaint')),
)
BY_KEY = {c['key']: c for c in COMMANDS}


def shown_commands(environ=None, frozen=None):
    """出すコマンド。dev=True（試し・開発の道具）は開発版（.py で動かす時）だけ（2026-12-13 うにさん「パレットの、試しメニューも
    リリースには入らない想定」）。EXE（Store 版を含む）では出さない。CN_PALETTE_DEV=1 ならどこでも出す、=0 ならどこでも出さない。
    試験: tests_palette_release_20261213"""
    import sys
    environ = os.environ if environ is None else environ
    value = environ.get('CN_PALETTE_DEV')
    if value in ('0', '1'):
        dev = value == '1'
    else:
        dev = not (bool(getattr(sys, 'frozen', False)) if frozen is None else frozen)
    return [c for c in COMMANDS if dev or not c.get('dev')]


def norm(text):
    """比べる形: NFKC（全角の英数・空白・：）・英字は小文字・空白の続きは1つ・前後の空白は落とす。"""
    text = unicodedata.normalize('NFKC', text or '').lower()
    return ' '.join(text.split())


def _norm_keep_end(text):
    """norm と同じ。ただし末尾の空白は1つ残す（「単語帳セット 」の予測のため）。"""
    out = norm(text)
    if text and unicodedata.normalize('NFKC', text)[-1:].isspace() and out:
        out += ' '
    return out


def parse(text):
    """書き方に当たれば (コマンド, 引数の字)。当たらなければ None。"""
    t = norm(text)
    if not t:
        return None
    best = None
    for command in shown_commands():
        for form in command['forms']:
            f = norm(form)
            if command.get('arg'):
                if t == f:
                    hit = (command, '')
                elif t.startswith(f + ' '):
                    hit = (command, t[len(f) + 1:].strip())
                else:
                    continue
            elif t == f:
                hit = (command, '')
            else:
                continue
            if best is None or len(f) > best[2]:
                best = (hit[0], hit[1], len(f))
    return None if best is None else (best[0], best[1])


# ------------------------------------------------------------------ プルダウン
def _menus(app):
    menus = list(getattr(app, '_menus', None) or ())
    return [m for m in menus if m is not None]


def shortcut(app, command):
    """そのコマンドのショートカット（括弧なし）。無ければ ''。アプリのメニューの表示・キーの束縛から取る。"""
    for source in command.get('keys') or ():
        if source[0] == 'menu':
            for menu in _menus(app):
                try:
                    end = menu.index('end')
                except Exception:
                    continue
                if end is None:
                    continue
                for i in range(int(end) + 1):
                    try:
                        if menu.type(i) in ('separator', 'tearoff'):
                            continue
                        if str(menu.entrycget(i, 'label')) == source[1]:
                            return str(menu.entrycget(i, 'accelerator') or '').strip()
                    except Exception:
                        continue
        elif source[0] == 'bind':
            root = getattr(app, 'root', None)
            try:
                if root is not None and root.bind_all(source[1]):
                    return source[2]
            except Exception:
                pass
    return ''


def tab_names(app):
    session = getattr(app, 'session', None)
    tabs = list(getattr(session, 'tabs', None) or ())
    full = getattr(app, '_tab_full_name', None)
    out = []
    for i, tab in enumerate(tabs):
        try:
            name = full(tab) if callable(full) else (tab.get('title') or tab.get('path') or '')
        except Exception:
            name = ''
        out.append(str(name or ('タブ%d' % (i + 1))))
    # 同じ名前のタブ（無題など）は、何番目のタブかを後ろに付けて分ける
    return ['%s（%d）' % (n, i + 1) if out.count(n) > 1 else n for i, n in enumerate(out)]


def all_rows(app):
    """入力欄が空の時のプルダウン（タブ移動はタブの数だけ）。"""
    rows = []
    for command in shown_commands():
        keys = shortcut(app, command)
        if command['key'] == 'tab':
            for i, name in enumerate(tab_names(app)):
                rows.append(dict(key='tab', name='タブ移動 %s' % name, insert='タブ移動 %s' % name, shortcut=keys,
                                 forms=['%s %s' % (f, name) for f in command['forms']], tab=i))
            continue
        rows.append(dict(key=command['key'], name=command['name'], insert=command.get('insert', command['name']),
                         shortcut=keys, forms=[command['name']] + list(command['forms']), arg=bool(command.get('arg'))))
    return rows


def rows(app, text):
    """入力に合う行（前方一致を上・部分一致を下・それぞれは表の並び）。数字だけ（行番号）なら []。"""
    everything = all_rows(app)
    t = _norm_keep_end(text)
    if not t.strip():
        return everything
    if t.strip().isdigit():
        return []
    hit = parse(text)
    head, part = [], []
    for row in everything:
        forms = [norm(f) for f in row['forms']]
        if any(f.startswith(t) for f in forms):
            head.append(row)
        elif any(t.strip() in f for f in forms):
            part.append(row)
        elif hit is not None and hit[0]['key'] == row['key'] and row['key'] != 'tab':
            head.append(row)                    # 引数まで書いた（単語帳 2 など）
    if not head and not part and hit is not None and hit[0]['key'] == 'tab':
        found = find_tab(app, hit[1])
        head = [r for r in everything if r.get('tab') == found] if found is not None else []
    return head + part


def predict(app, text):
    """一番上の候補の書き方のうち、入力で始まるものの残り（灰色で後ろに描く字）。無ければ ''。"""
    t = _norm_keep_end(text)
    if not t.strip():
        return ''
    for row in rows(app, text)[:1]:
        for form in [row['insert'].rstrip()] + list(row['forms']):
            f = norm(form)
            if f.startswith(t) and len(f) > len(t):
                return _rest_of(form, t) + (' ' if row.get('arg') else '')     # 引数の要るコマンドは後ろの空白まで
            if row.get('arg') and f == t:
                return ' '
    return ''


def _rest_of(form, typed_norm):
    """書き方 form（元の字のまま）のうち、打った分（比べる形で typed_norm）の後ろの残り。全角の（）なども元の字で返す。"""
    for k in range(len(form) + 1):
        head = norm(form[:k])
        if head == typed_norm.rstrip() and (not typed_norm.endswith(' ') or form[k:k + 1] != ' '):
            rest = form[k:]
            if typed_norm.endswith(' '):
                rest = rest.lstrip(' ')
            return rest
    return norm(form)[len(typed_norm):]


# ------------------------------------------------------------------ 実行
def find_tab(app, words):
    """タブの名前の一部から、タブの番号（前方一致を先、次に部分一致・同じなら左）。無ければ None。"""
    w = norm(words)
    if not w:
        return None
    names = [norm(n) for n in tab_names(app)]
    for i, name in enumerate(names):
        if name.startswith(w):
            return i
    for i, name in enumerate(names):
        if w in name:
            return i
    return None


def _line_of(target):
    try:
        return int(str(target.index('insert')).split('.')[0])
    except Exception:
        return 1


def _colors(app):
    import sys
    A = sys.modules.get(type(app).__module__)
    if not hasattr(A, 'BG'):
        try:
            import app as A
        except Exception:
            A = None
    return dict(bg=getattr(A, 'BG', '#ffffff'), ink=getattr(A, 'INK', '#000000'),
                muted=getattr(A, 'MUTED', '#666666'), panel=getattr(A, 'PANEL', '#f0f0f0'))


def check(app, text):
    """実行できない時の理由（窓を閉じずに欄の下に出す）。実行できるなら ''。動かさない。"""
    hit = parse(text)
    if hit is None:
        return ''
    command, arg = hit
    key = command['key']
    if key == 'tab':
        if not arg:
            return 'タブの名前を入れてください（例: タブ 会議）'
        if find_tab(app, arg) is None:
            return '「%s」という名前のタブはありません' % arg
    elif key == 'word_set':
        if norm(arg) not in ('1', '2', '3', '4'):
            return '単語帳のセットは 1〜4 で入れてください（例: 単語帳 2）'
    elif key == 'quote':
        if getattr(app, '_pick_mode', None):
            return 'もう引用モードです'
    elif key == 'explorer':
        try:
            if not app._tab_path(app.session.active):
                return 'このタブはまだ保存していません'
        except Exception:
            return 'このタブのファイルが分かりません'
    elif key == 'backup':
        if getattr(app, 'BACKUP_MANUAL_KEEP', 0) <= 0:
            return '手動のバックアップの数が 0 です（デバッグのパラメータ）'
    elif key == 'maximize':
        try:
            if app.root.state() == 'zoomed':
                return 'もう最大化しています'
        except Exception:
            pass
    elif key in ('monitor_right', 'monitor_left'):
        try:
            root = app.root
            cx = root.winfo_rootx() + root.winfo_width() // 2
            cy = root.winfo_rooty() + root.winfo_height() // 2
            if pick_monitor(monitors(), cx, cy, 1 if key == 'monitor_right' else -1) is None:
                return '%sにモニターがありません' % ('右' if key == 'monitor_right' else '左')
        except Exception:
            pass
    return ''


def run(app, text, target=None):
    """書き方に当たれば実行する。(実行したか, 実行できない時の理由)。当たらなければ (None, '')。"""
    hit = parse(text)
    if hit is None:
        return None, ''
    command, arg = hit
    key = command['key']
    if key == 'tab':
        if not arg:
            return False, 'タブの名前を入れてください（例: タブ 会議）'
        index = find_tab(app, arg)
        if index is None:
            return False, '「%s」という名前のタブはありません' % arg
        app._switch_tab(index)
        return True, ''
    if key == 'word_set':
        number = norm(arg)
        if number not in ('1', '2', '3', '4'):
            return False, '単語帳のセットは 1〜4 で入れてください（例: 単語帳 2）'
        app._word_book.select_set(int(number) - 1)
        return True, ''
    if key == 'quote':
        if getattr(app, '_pick_mode', None):
            return False, 'もう引用モードです'
        app.toggle_pick_mode()
        return True, ''
    if key == 'quick':
        app._open_quick_capture(None)
        return True, ''
    if key == 'word_book':
        book = getattr(app, '_word_book', None)
        window = getattr(book, 'window', None)
        try:
            if window is not None and window.winfo_exists() and window.winfo_viewable():
                window.deiconify()
                window.lift()
                return True, ''
        except Exception:
            pass
        app._toggle_word_book()
        return True, ''
    if key == 'word_reset':
        app._word_book.reset_current()          # 消す前に確かめる（word_book.reset_current）
        return True, ''
    if key in ('scroll_top', 'scroll_center'):
        app._goto_line(_line_of(target), centered=(key == 'scroll_center'), move_cursor=False)
        return True, ''
    if key == 'ruler':
        app._toggle_ruler()
        return True, ''
    if key == 'bookmark':
        app._toggle_bookmark_from_menu()
        return True, ''
    if key == 'explorer':
        path = app._tab_path(app.session.active)
        if not path:
            return False, 'このタブはまだ保存していません'
        app._reveal_in_explorer(path)
        return True, ''
    if key == 'backup':
        if getattr(app, 'BACKUP_MANUAL_KEEP', 0) <= 0:
            return False, '手動のバックアップの数が 0 です（デバッグのパラメータ）'
        app._make_manual_backup()
        return True, ''
    if key == 'window':
        app._open_in_window(app.session.active)
        return True, ''
    if key == 'maximize':
        try:
            zoomed = app.root.state() == 'zoomed'
        except Exception:
            zoomed = False
        if zoomed:
            return False, 'もう最大化しています'
        app._toggle_maximized()
        return True, ''
    if key == 'minimize':
        app._minimize_window()
        return True, ''
    if key in ('monitor_right', 'monitor_left'):
        return move_to_monitor(app, 1 if key == 'monitor_right' else -1)
    if key == 'row_state':
        import row_state
        row_state.open_window(app, _colors(app))
        return True, ''
    if key == 'typing_check':
        import typing_check
        typing_check.open_window(app, _colors(app))
        return True, ''
    if key == 'emoji_less_repaint':
        import emoji_color
        on = emoji_color.toggle_less_repaint()
        try:
            app.status.config(text='絵文字の描き直しを減らす（試し）: ' + ('オン' if on else 'オフ'))
        except Exception:
            pass
        return True, ''
    return False, 'このコマンドはまだ使えません'


# ------------------------------------------------------------------ モニターの移動
def monitors():
    """画面ごとの作業領域 [(left, top, right, bottom), ...]（左から）。Windows 以外は []。"""
    try:
        import ctypes
        from ctypes import wintypes as W
    except Exception:
        return []
    found = []

    class MONITORINFO(ctypes.Structure):
        _fields_ = [('cbSize', W.DWORD), ('rcMonitor', W.RECT), ('rcWork', W.RECT), ('dwFlags', W.DWORD)]
    proc_type = ctypes.WINFUNCTYPE(W.BOOL, W.HANDLE, W.HDC, ctypes.POINTER(W.RECT), W.LPARAM)

    def each(hmon, hdc, rect, data):
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        if ctypes.windll.user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
            r = info.rcWork
            found.append((r.left, r.top, r.right, r.bottom))
        return True
    try:
        ctypes.windll.user32.EnumDisplayMonitors(None, None, proc_type(each), 0)
    except Exception:
        return []
    return sorted(found)


def pick_monitor(areas, x, y, step):
    """(x, y) のある画面の、右（step=1）か左（-1）の画面。無ければ None。"""
    if not areas:
        return None
    here = None
    for area in areas:
        if area[0] <= x < area[2] and area[1] <= y < area[3]:
            here = area
            break
    if here is None:
        here = min(areas, key=lambda a: abs((a[0] + a[2]) / 2 - x))
    if step > 0:
        right = [a for a in areas if a[0] >= here[2] - 1 and a != here]
        return min(right, key=lambda a: a[0]) if right else None
    left = [a for a in areas if a[2] <= here[0] + 1 and a != here]
    return max(left, key=lambda a: a[2]) if left else None


def move_to_monitor(app, step):
    root = app.root
    try:
        x, y = root.winfo_rootx(), root.winfo_rooty()
        w, h = root.winfo_width(), root.winfo_height()
    except Exception:
        return False, '窓の位置が読めません'
    areas = monitors()
    here = None
    for area in areas:
        if area[0] <= x + w // 2 < area[2] and area[1] <= y + h // 2 < area[3]:
            here = area
    goal = pick_monitor(areas, x + w // 2, y + h // 2, step)
    if goal is None:
        return False, '%sにモニターがありません' % ('右' if step > 0 else '左')
    zoomed = False
    try:
        zoomed = root.state() == 'zoomed'
        if zoomed:
            root.state('normal')
            w, h = root.winfo_width(), root.winfo_height()
    except Exception:
        zoomed = False
    gw, gh = goal[2] - goal[0], goal[3] - goal[1]
    w, h = min(w, gw), min(h, gh)
    if here is not None:
        nx = goal[0] + max(0, min(x - here[0], gw - w))
        ny = goal[1] + max(0, min(y - here[1], gh - h))
    else:
        nx, ny = goal[0] + (gw - w) // 2, goal[1] + (gh - h) // 2
    try:
        root.geometry('%dx%d+%d+%d' % (w, h, nx, ny))
        if zoomed:
            root.update_idletasks()
            app._toggle_maximized()
    except Exception:
        return False, '窓を動かせませんでした'
    return True, ''
