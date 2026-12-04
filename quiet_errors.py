# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""黙って捨てていたエラーを、動きを変えずに数える（2026-11-26 うにさん「よいです。進めて。」・AI分析 11-25 版 第3章の5）。

app.py の `except Exception: pass`（中身が pass だけの所）を `_quiet('場所')` に置き換えた。捨てる動きはそのまま（例外は
外へ出さない）で、どこで何回、どの種類のエラーを捨てたかをメモリの中で数える。
・ファイルに書くのは開発版だけ: このファイルの隣に quiet_errors.enable を置くか CN_QUIET_ERRORS_LOG=1。リリース版は既定で
  ログ無し（数はメモリの中だけで、どこにも書かない）
・書くのは 時刻・場所・エラーの種類の名前だけ（エラーの文は本文の字を含むことがあるので書かない）。同じ場所と種類は1回の
  起動で最初の LOG_FIRST 回だけ書く
・CN_QUIET_ERRORS=0 で数えもしない（前の形）
counts() で数を返す（デバッグ用）。"""
import os
import sys
import time

LOG_NAME = 'quiet_errors.log'
MARKER = 'quiet_errors.enable'
LOG_FIRST = 3
_counts = {}
_log_on = None


def _enabled():
    return os.environ.get('CN_QUIET_ERRORS') != '0'


def _logging():
    global _log_on
    if _log_on is None:
        here = os.path.dirname(os.path.abspath(__file__))
        _log_on = os.environ.get('CN_QUIET_ERRORS_LOG') == '1' or os.path.exists(os.path.join(here, MARKER))
    return _log_on


def note(where):
    """捨てたエラーを1つ数える（例外は出さない）。"""
    try:
        if not _enabled():
            return
        kind = sys.exc_info()[0]
        key = (where, kind.__name__ if kind is not None else '?')
        n = _counts.get(key, 0) + 1
        _counts[key] = n
        if n <= LOG_FIRST and _logging():
            here = os.path.dirname(os.path.abspath(__file__))
            with open(os.path.join(here, LOG_NAME), 'a', encoding='utf-8') as f:
                f.write('%s\t%s\t%s\t%d\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), key[0], key[1], n))
    except Exception:
        pass


def counts():
    """{(場所, エラーの種類): 回数}（写し）。"""
    return dict(_counts)
