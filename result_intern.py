# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""答えの診断（diagnosis）・探した記録（search_reports）を、同じ中身なら行どうしで1つの物にまとめる（2026-12-01・本体の私用メモリ・
CN_RESULT_INTERN）。どの行もほぼ同じ中身で、メモリ「高」は全タブの答えを本体に持つので、1行あたり約3.5KB が行の数だけ並んでいた。
本体はこの2つを読むだけで書き換えない（控えに書く時は analysis_cache._pack が写しを作る）。まとめる表は上限あり。
試験: tests_result_intern_20261201"""
import json
import os

KEYS = ('diagnosis', 'search_reports')
INTERN_LIMIT = 4096
_TABLE = {}


def enabled(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_RESULT_INTERN') != '0'


def forget():
    _TABLE.clear()


def _one(value):
    try:
        key = json.dumps(value, ensure_ascii=False, sort_keys=True)
    except Exception:
        return value
    got = _TABLE.get(key)
    if got is not None:
        return got
    if len(_TABLE) >= INTERN_LIMIT:
        _TABLE.clear()
    _TABLE[key] = value
    return value


def intern(result):
    """result（dict）の診断・探した記録を、同じ中身の共有の物に置き換えた result（同じ dict を書き換えて返す）。"""
    if not enabled() or not isinstance(result, dict):
        return result
    for key in KEYS:
        value = result.get(key)
        if value is not None and not isinstance(value, (str, int, float, bool)):
            result[key] = _one(value)
    return result
