# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""バックアップの数を0件にした時、今あるバックアップも消す（2026-11-25 09:00Z うにさん・AI分析「バックアップの数を0件にしても、
今あるバックアップが消えない」・CN_BACKUP_ZERO_PURGE）。

デバッグメニューの【保存】で「タブのバックアップを、1タブにつき残す数」（毎日の分）か「手動のバックアップの数」を0件にした時、
少し待って（スライダーを引いている途中で聞かないように）まだ0件なら、消える件数を示して確かめる。「はい」で、その種類の
バックアップ（全部のタブの分）を消す。「いいえ」なら残す（0件のまま・新しくは作らない）。もう一方の種類は消さない。
消すのは tab_backup の形の名前のファイルだけ（.txt）。その種類も残りも無くなったフォルダは、タブの名前の控え（tab.json）
ごと消す。"""
from quiet_errors import note as _quiet   # 黙って捨てるエラーを数える（第3章の5・CN_QUIET_ERRORS）
import os
import re

WAIT_MS = 800
KEYS = {'backup_keep': False, 'backup_manual_keep': True}      # 鍵 → 手動の分か
TITLE = 'バックアップを消す'
QUESTION_DAILY = '毎日のバックアップを0件にしました。今あるバックアップ %d 件（%d タブ分）も消しますか？\n消したバックアップは元に戻せません。'
QUESTION_MANUAL = '手動のバックアップを0件にしました。今ある手動のバックアップ %d 件（%d タブ分）も消しますか？\n消したバックアップは元に戻せません。'
DONE = 'バックアップを %d 件消しました'


def enabled(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_BACKUP_ZERO_PURGE') != '0'


def _folders(base):
    import tab_backup
    root = os.path.join(base, tab_backup.FOLDER)
    try:
        names = os.listdir(root)
    except OSError:
        return []
    return [os.path.join(root, n) for n in sorted(names) if os.path.isdir(os.path.join(root, n))]


def files(base, manual):
    """[(フォルダ, ファイル)]: その種類のバックアップ（全部のタブ）。"""
    import tab_backup
    out = []
    for folder in _folders(base):
        try:
            names = os.listdir(folder)
        except OSError:
            continue
        for name in sorted(names):
            m = tab_backup._NAME.match(name)
            if m and bool(m.group(2)) == manual:
                out.append((folder, os.path.join(folder, name)))
    return out


def purge(base, manual):
    """その種類のバックアップを消す。消した件数。"""
    import tab_backup
    found = files(base, manual)
    done = 0
    for _folder, path in found:
        if tab_backup.remove(path):
            done += 1
    for folder in sorted({f for f, _p in found}):
        try:
            rest = [n for n in os.listdir(folder) if tab_backup._NAME.match(n)]
            if not rest:
                info = os.path.join(folder, 'tab.json')
                if os.path.exists(info):
                    os.remove(info)
                os.rmdir(folder)
        except OSError:
            pass
    return done


def _tr(text):
    try:
        import ui_lang
        return ui_lang.tr(text)
    except Exception:
        return text


def ask(app, manual, count, tabs, parent=None):
    from tkinter import messagebox
    question = _tr(QUESTION_MANUAL if manual else QUESTION_DAILY)
    try:
        question = question % (count, tabs)
    except (TypeError, ValueError):
        question = '%s (%d / %d)' % (question, count, tabs)
    options = dict(icon='warning', default='no')
    if parent is not None:
        options['parent'] = parent
    return messagebox.askyesno(_tr(TITLE), question, **options)


def changed(app, key, before, after, base=None, asker=None, parent=None):
    """debug_menu.set_value から: 0 件になった時、少し待って確かめる。予約したら True。"""
    if key not in KEYS or not enabled() or not before or after != 0:
        return False
    job = getattr(app, '_backup_purge_job', None)
    root = getattr(app, 'root', None)
    if root is None:
        return False
    if job is not None:
        try:
            root.after_cancel(job)
        except Exception:
            _quiet('backup_purge.changed#1')
    app._backup_purge_job = root.after(WAIT_MS, lambda: check(app, key, base, asker, parent))
    return True


def check(app, key, base=None, asker=None, parent=None):
    """まだ0件なら、件数を示して確かめ、「はい」なら消す。消した件数（聞かなかった・いいえは 0）。"""
    app._backup_purge_job = None
    manual = KEYS[key]
    name = 'BACKUP_MANUAL_KEEP' if manual else 'BACKUP_KEEP'
    if getattr(app, name, 1) != 0:
        return 0                                    # 0 のまま止めなかった（スライダーを通っただけ）
    if base is None:
        import sys
        module = sys.modules.get(type(app).__module__)     # 本体（__main__ の app.py）を読み直さない
        get = getattr(module, 'savedata_dir', None)
        if get is None:
            return 0
        base = get()
    found = files(base, manual)
    if not found:
        return 0
    tabs = len({f for f, _p in found})
    if not (asker or ask)(app, manual, len(found), tabs, parent):
        return 0
    done = purge(base, manual)
    try:
        app._flash_editor_header(DONE % done)
    except Exception:
        _quiet('backup_purge.check#1')
    return done
