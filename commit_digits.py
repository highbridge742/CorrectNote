# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""数字を含む IME の確定を、数字の所で切って読みの控えに渡す（2026-11-25 補正担当の決定・CN_COMMIT_SPLIT_DIGITS）。

本体の読みの控え（analysis_work.Document.remember）は、読みがかなだけの確定しか受け取らない（is_kana_reading）。数字を含む
確定（表記「5分ほどの」・読み「5ふんほどの」）は丸ごと捨てられ、補正に渡る読みと打鍵から抜けていた。表記と読みで、同じ値の
数字の並び（半角・全角とも）を切れ目にし、前後のかなの所を別々の確定として渡す（「分ほどの／ふんほどの」）。
・表記と読みで数字の並びが合わない時（数・値・前後の空の所）は切らない（今までどおり捨てる）
・打鍵は数字のキーを除き、所ごとの読みに stroke_split で分ける。分けられなければ打鍵なしで渡す（本体と同じ扱い）
analysis_work（指紋のファイル）は変えず、呼ぶ側（app の本文の欄・タイピング検査の入力欄）が remember の前に切る。"""
import os
import re
import unicodedata

_DIGITS = re.compile(r'[0-9０-９]+')


def enabled(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_COMMIT_SPLIT_DIGITS') != '0'


def _norm(run):
    return unicodedata.normalize('NFKC', run)


def pieces(surface, reading):
    """[(表記の中の位置, 表記, 読み), ...]（数字の所を除いた前後の所）。切れない時は None。"""
    if not surface or not reading:
        return None
    s_runs = list(_DIGITS.finditer(surface))
    r_runs = list(_DIGITS.finditer(reading))
    if not s_runs or len(s_runs) != len(r_runs):
        return None
    if any(_norm(a.group()) != _norm(b.group()) for a, b in zip(s_runs, r_runs)):
        return None
    out = []
    s_at = r_at = 0
    for a, b in list(zip(s_runs, r_runs)) + [(None, None)]:
        s_end = a.start() if a is not None else len(surface)
        r_end = b.start() if b is not None else len(reading)
        sub_s, sub_r = surface[s_at:s_end], reading[r_at:r_end]
        if bool(sub_s) != bool(sub_r):
            return None                      # 片方だけ空: 合わない
        if sub_s:
            out.append((s_at, sub_s, sub_r))
        if a is not None:
            s_at, r_at = a.end(), b.end()
    return out or None


def _key_char(item):
    return item[0] if isinstance(item, (tuple, list)) and item else item


def split_strokes(strokes, shifts, readings, input_method, keyboard_spec):
    """数字のキーを除いた打鍵を、所ごとの読みに分ける。[(打鍵, シフト), ...]。分けられなければ空の組。"""
    strokes = tuple(strokes or ())
    shifts = tuple(shifts or ())
    empty = [((), ())] * len(readings)
    rest = tuple(s for s in strokes if not (str(_key_char(s) or '').isdigit()))
    if not rest:
        return empty
    if len(readings) == 1:
        return [(rest, shifts)]
    try:
        import stroke_split
        got = stroke_split.split(rest, shifts, list(readings), input_method or 'kana', keyboard_spec)
    except Exception:
        got = None
    if got is None or len(got) != len(readings):
        return empty
    return [(tuple(k), tuple(s)) for k, s in got]


def remember(doc, start, end, surface, reading, strokes=(), shifts=(), input_method='kana', keyboard_spec=None):
    """doc.remember の代わり。そのまま受け取れれば今までどおり。数字の所で切って受け取れたら True。
    戻り: (受け取ったか, 切って渡した所の数（切らなければ 0）)。"""
    if doc.remember(start, end, surface, reading, strokes, shifts):
        return True, 0
    if not enabled():
        return False, 0
    try:
        from ime_readings import reading_to_hiragana
        hira = reading_to_hiragana(reading)
    except Exception:
        hira = reading
    parts = pieces(surface, hira)
    if not parts:
        return False, 0
    keys = split_strokes(strokes, shifts, [r for _o, _s, r in parts], input_method, keyboard_spec)
    done = 0
    for (offset, sub_s, sub_r), (k, sh) in zip(parts, keys):
        if doc.remember(start + offset, start + offset + len(sub_s), sub_s, sub_r, k, sh):
            done += 1
    return done > 0, done
