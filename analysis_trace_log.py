# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""解析の子への頼みの流れを、字を入れずに記録する（開発の印があるときだけ・2026-11-28・CN_ANALYSIS_TRACE_LOG）。

うにさん 11-28 01:58 JST「解析は、開いているタブの見えている範囲が一向に終わらなかった。立ち上げ直して進んだ」。
止まりの記録（freeze_log）には子が何を解いていたかが残らず、写しでは同じ形が出なかった。次に起きた時に道を絞れる
よう、開いているタブの頼み（行の番号・頼みの種類）・取り消し（取り消した呼び手の関数の名前）・答え（かかった秒）を
1行ずつ書く。行の字・語・打鍵は書かない。

・印: このファイルの隣の analysis_trace.enable（または CN_ANALYSIS_TRACE_LOG=1）。印が無ければ何も書かない
・書き先: analysis_trace.log（2MB を超えたら analysis_trace.old.log に回す）
・CN_ANALYSIS_TRACE_LOG=0 で印があっても書かない
"""
import os
import sys
import time

LOG_NAME = 'analysis_trace.log'
OLD_NAME = 'analysis_trace.old.log'
MARKER = 'analysis_trace.enable'
MAX_BYTES = 2 * 1024 * 1024
_HERE = os.path.dirname(os.path.abspath(__file__))
_installed = {}


def log_on():
    flag = os.environ.get('CN_ANALYSIS_TRACE_LOG')
    if flag == '0':
        return False
    if flag == '1':
        return True
    return os.path.exists(os.path.join(_HERE, MARKER))


def _write(line, here=None):
    try:
        here = here or os.environ.get('CN_ANALYSIS_TRACE_DIR') or _HERE     # 試験の写しの外へ書く時だけ（測り用）
        path = os.path.join(here, LOG_NAME)
        try:
            if os.path.getsize(path) > MAX_BYTES:
                os.replace(path, os.path.join(here, OLD_NAME))
        except OSError:
            pass
        with open(path, 'a', encoding='utf-8') as f:
            f.write(line + '\n')
    except Exception:
        pass


def _scope_text(scope):
    """頼みの種類と行の番号だけ（字は入れない）。"""
    try:
        if isinstance(scope, tuple) and scope:
            kind = str(scope[0])
            if kind == 'line' and len(scope) > 4:
                return 'line row=%s units_only=%s' % (int(scope[4]) + 1, bool(scope[5]) if len(scope) > 5 else '')
            return kind
        return type(scope).__name__
    except Exception:
        return '?'


def _caller(depth=2):
    try:
        f = sys._getframe(depth)
        names = []
        for _ in range(3):
            if f is None:
                break
            names.append(f.f_code.co_name)
            f = f.f_back
        return '<'.join(names)
    except Exception:
        return '?'


def _where(app):
    try:
        todo = getattr(app, '_analyze_todo', None) or ()
        return 'pos=%s/%s tab=%s' % (getattr(app, '_analyze_pos', None), len(todo),
                                         getattr(getattr(app, 'session', None), 'active', '?'))
    except Exception:
        return ''


def install(module=None, write=None):
    """analysis_async の頼む・取り消す・受け取る所を包む（何度呼んでも1回）。アプリからは印がある時だけ包む。"""
    if module is None:
        if not log_on():
            return False
        import analysis_async as module
    if _installed.get(id(module)):
        return False
    out = write or _write
    real_request = module._request
    real_cancel = module.cancel_foreground_request
    real_poll = module._poll
    asked = {}

    def _request(app, task, scope, background=False, fields=None):
        got = real_request(app, task, scope, background, fields)
        if not background and fields is None and log_on():
            asked[id(app)] = (scope, time.monotonic())
            out('%s ask %s kind=%s id=%s %s by=%s' % (time.strftime('%H:%M:%S'), _scope_text(scope),
                                                    (task or {}).get('kind'), got, _where(app), _caller()))
        return got

    def cancel_foreground_request(app):
        if log_on():
            pending = getattr(app, '_async_request', None)
            if pending is not None:
                started = asked.get(id(app))
                age = time.monotonic() - started[1] if started and started[0] == pending[0] else -1
                out('%s cancel %s age=%.1f %s by=%s' % (time.strftime('%H:%M:%S'), _scope_text(pending[0]), age,
                                                         _where(app), _caller()))
        return real_cancel(app)

    def _poll(app, scope, background=False):
        got = real_poll(app, scope, background)
        if not background and log_on():
            try:
                present, value = got
                if present and value is not None:
                    started = asked.get(id(app))
                    age = time.monotonic() - started[1] if started and started[0] == scope else -1
                    out('%s answer %s age=%.1f %s' % (time.strftime('%H:%M:%S'), _scope_text(scope), age, _where(app)))
            except Exception:
                pass
        return got
    module._request = _request
    module.cancel_foreground_request = cancel_foreground_request
    module._poll = _poll
    _installed[id(module)] = True
    return True


def install_app(app, write=None):
    """解析の始め直し（app._analyze）も書く。呼び手の関数の名前だけ。"""
    if write is None and not log_on():
        return False
    real = getattr(app, '_analyze', None)
    if real is None or getattr(real, '_cn_trace', False):
        return False
    out = write or _write

    def _analyze(*args, **kwargs):
        if log_on():
            out('%s restart %s by=%s' % (time.strftime('%H:%M:%S'), _where(app), _caller()))
        return real(*args, **kwargs)
    _analyze._cn_trace = True
    app._analyze = _analyze
    return True


def note(event, **fields):
    """ほかの出来事を1行で（印がある時だけ・字は入れない）。小分けの例外（chunk_error・例外の種類の名前）・閉じる見分けの先送り
    （release_postpone・訳）・タブ替え（tab_switch・番号）。2026-11-30 取りまとめ 01:34Z。試験: tests_chunk_error_resume_20261130"""
    try:
        if not log_on():
            return False
        parts = ' '.join('%s=%s' % (k, fields[k]) for k in sorted(fields))
        _write('%s %s %s' % (time.strftime('%H:%M:%S'), event, parts))
        return True
    except Exception:
        return False
