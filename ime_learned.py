# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""IME の確定で覚えた（変わった）読みの表記を、版ごとに数えておく（2026-11-27・CN_RESTORED_IME_SURFACES）。

控えから戻した行は、どの語の読みを使ったか（_ime_evidence）を控えに残していないので、読みが1つ増えるだけで全部の行を
解き直していた（うにさん 11-27「不自然な解析をしている」・決まり A11「1字打っただけで全行補正し直さない」）。
覚えた表記を含まない戻した行は、今の答えのままにできる（analysis_worker.result_compatible が聞く）。

・数えるのは表記と版だけ（メモリの中・保存しない）。覚える以外の道（消す・読み直す）で版が動いた時は数え切れないので、
  今までどおり解き直す
・行の字はどこにも書かない
"""
import os

KEEP = 2000


def on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_RESTORED_IME_SURFACES') != '0'


def install(app):
    """app.ime_readings の覚える道を包んで、版ごとの表記を数え始める（何度呼んでも1回）。"""
    ime = getattr(app, 'ime_readings', None)
    if ime is None or getattr(ime, '_cn_learned', None) is not None:
        return False
    try:
        start = ime.revision()
    except Exception:
        return False
    ime._cn_learned = {'start': start, 'steps': {}}     # 版 → 表記（その版にした覚え）

    def wrap(name):
        real = getattr(ime, name, None)
        if real is None:
            return

        def remember(surface, reading, *args, **kwargs):
            before = ime.revision()
            got = real(surface, reading, *args, **kwargs)
            try:
                after = ime.revision()
                steps = ime._cn_learned['steps']
                if after == before + 1:
                    steps[after] = surface
                    if len(steps) > KEEP:
                        for old in sorted(steps)[:len(steps) - KEEP]:
                            steps.pop(old, None)
            except Exception:
                pass
            return got
        setattr(ime, name, remember)
    for name in ('remember', 'remember_mixed'):
        wrap(name)
    return True


def surfaces_between(ime, before, after):
    """版 before から after までに覚えた表記の集まり。覚える以外で動いた版があれば None（数え切れない）。"""
    info = getattr(ime, '_cn_learned', None)
    if info is None or before is None or after is None or after < before:
        return None
    steps = info['steps']
    out = set()
    for revision in range(before + 1, after + 1):
        surface = steps.get(revision)
        if surface is None:
            return None
        out.add(surface)
    return out


def restored_row_unaffected(app, result, previous, current):
    """控えから戻した行（使った読みの記録が無い）で、動いたのが IME の読みの版だけ・覚えた表記を1つも含まないなら True。"""
    if not on():
        return False
    try:
        if not (isinstance(result, dict) and result.get('_from_file') and result.get('_ime_evidence') is None):
            return False
        if len(previous) != len(current) or previous[:-1] != current[:-1] or previous[-1][0] != current[-1][0]:
            return False
        surfaces = surfaces_between(getattr(app, 'ime_readings', None), previous[-1][1], current[-1][1])
        if surfaces is None:
            return False
        original = result.get('original') or ''
        return not any(s and s in original for s in surfaces)
    except Exception:
        return False
