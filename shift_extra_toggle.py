# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""紫だけが残った行で、前後の字と音にならない小書き（かぇり・ちかぃ・くっを・ぃえ）を同じキーの並の字（Shift の押し過ぎ）に
戻して通し直し、紫も書き換えも出ない形が1つだけなら採る。

なぜ
----
かな入力で小書きの字は同じキーの Shift。Shift を押し過ぎると かえり → かぇり・くつを → くっを になる。読み直し（odd_respell）
はその字を抜く・ほかの字まで替える形を作り、守り（_small_vowel_extra_guard）がそれを止めて紫だけが残っていた
（2026-12-10 かな入力の誤字(2) の束: 本物の IME で変換した Shift の押し過ぎ 53 行のうち 23 行が紫だけ）。小書きを並に
戻すのは同じキーの1打の違いで、戻した行が紫なしで読めるなら決め手になる。

どうやって
----------
既存のファイルは変えない。install() が correction_entry.correct_line を外から包む（かな入力の行だけ）。
1. 答えが打った行のままで紫がある行の、小書きの字のうち、前の字と1つの音にならないもの（ぁぃぅぇぉ: 前が平仮名で
   odd_respell._SMALL_VOWEL_SOUNDS に無い・前が漢字や片仮名・行の頭、っ: 後ろが母音・ん・を・
   ー・句読点・行の終わり。どれも前が小書きなら音にならない）で、紫の所かその隣にあるものを選ぶ。
2. その字を1つずつ並にした行と全部並にした行を、内側の補正に通し直す。紫も書き換えも出ない形が1つだけならそれを採る。
   2つ以上なら迷うので紫のまま。並にした字が前の字の続きの語に入らない形（まい｜うそ）は採らない（_joins_prev）。
切り替え: CN_SHIFT_EXTRA_TOGGLE=0 で前のまま。特定の語や文字列には合わせない。
"""
import functools
import os

_orig = {}
_busy = []
_BIG = dict(zip('ぁぃぅぇぉゃゅょっ', 'あいうえおやゆよつ'))
_I_ROW = set('きぎしじちぢにひびぴみりゐ')
_AFTER_TSU = set('あいうえおんをー、。，．！？!?「」『』（）() 　')


def _hira(c):
    return 'ぁ' <= c <= 'ゖ'


def spots(line, odd):
    try:
        from odd_respell import _SMALL_VOWEL_SOUNDS as sounds
    except Exception:
        sounds = frozenset()
    out = []
    for i, c in enumerate(line):
        if c not in _BIG:
            continue
        prev = line[i - 1] if i > 0 else ''
        nxt = line[i + 1] if i + 1 < len(line) else ''
        if c in 'ぁぃぅぇぉ':
            bad = not prev or not _hira(prev) or prev in _BIG or (prev != 'ゎ' and prev + c not in sounds)
        elif c in 'ゃゅょ':
            # ゃゅょ は前の字が隣のキーの打ち違い（とゅ ← しゅ）のこともあり、並に戻すと別の語（とゆう）に読めてしまうので見ない
            continue
        else:
            bad = not nxt or nxt in _AFTER_TSU or nxt in _BIG
        if bad and any(s - 1 <= i <= e for s, e in odd):
            out.append(i)
    return out


def _joins_prev(plain, i):
    """並に戻した字 i が、前の字の続きの語に入るか。i を含む平仮名の並びを読みの格子（reading_lattice.best）で切り、
    i の語がすぐ前の字も含む（にも｜つ → 荷物・か｜え｜り → 帰り）か、i で始まる2字以上の語で、前が並びの頭か助詞・助動詞
    （が｜おそく → 遅く）なら真。Shift の押し過ぎなら前の字の続きとして打った字なので、こう切れる。前の語の続きに
    ならない形（まい｜うそ → 枚｜嘘・たい｜あ｜あ）は隣のキーの打ち違いの小書きのことがあるので採らない
    （2026-12-10 束: two_same_word-76・83）。CN_SHIFT_EXTRA_JOIN=0 で見ない"""
    if os.environ.get('CN_SHIFT_EXTRA_JOIN') == '0':
        return True
    import reading_lattice as lat
    s = i
    while s > 0 and (_hira(plain[s - 1]) or plain[s - 1] == 'ー'):
        s -= 1
    e = i + 1
    while e < len(plain) and (_hira(plain[e]) or plain[e] == 'ー'):
        e += 1
    r = lat.best(plain[s:e])
    if r is None or not r.words:
        return False
    at, prev = s, None
    for w in r.words:
        ws, we = at, at + len(w[1])
        at = we
        if ws <= i < we:
            if ws < i:
                return True
            return len(w[1]) >= 2 and (prev is None or prev[2] in ('助詞', '助動詞'))
        prev = w
    return False


def respell(line, result, again):
    if os.environ.get('CN_SHIFT_EXTRA_TOGGLE') == '0' or not isinstance(result, dict):
        return result
    if (result.get('corrected') or line) != line:
        return result
    odd = [tuple(x[:2]) for x in (result.get('odd_spans') or ())]
    if not odd:
        return result
    sp = spots(line, odd)
    if not sp or len(sp) > 3:
        return result
    tries = [[i] for i in sp] + ([sp] if len(sp) > 1 else [])
    ok = {}
    for t in tries:
        plain = ''.join(_BIG[c] if k in t else c for k, c in enumerate(line))
        r2 = again(plain)
        if not isinstance(r2, dict) or r2.get('odd_spans') or (r2.get('corrected') or plain) != plain:
            continue
        if not all(_joins_prev(plain, i) for i in t):
            continue
        ok.setdefault(plain, (t, r2))
    if len(ok) != 1:
        return result
    plain, (t, r2) = next(iter(ok.items()))
    back = dict(r2)
    back.update({'corrected': plain, 'changed': True,
                 'spans': [(i, i + 1) for i in t], 'original_spans': [(i, i + 1) for i in t],
                 'details': [[line[i], plain[i], 'かな入力'] for i in t], 'odd_spans': [], 'odd_reasons': []})
    return back


def correct_line(line, *args, **kwargs):
    result = _orig['correct_line'](line, *args, **kwargs)
    if _busy or os.environ.get('CN_SHIFT_EXTRA_TOGGLE') == '0' or not isinstance(line, str):
        return result
    im = kwargs.get('input_method', args[3] if len(args) > 3 else 'kana')
    if im != 'kana':
        return result
    _busy.append(1)
    try:
        return respell(line, result, lambda new: _orig['correct_line'](new, *args, **kwargs))
    except Exception:
        return result
    finally:
        _busy.pop()


def install():
    if _orig or os.environ.get('CN_SHIFT_EXTRA_TOGGLE') == '0':
        return bool(_orig)
    import correction_entry
    _orig['correct_line'] = correction_entry.correct_line
    functools.update_wrapper(correct_line, _orig['correct_line'])
    correction_entry.correct_line = correct_line
    return True


def uninstall():
    if not _orig:
        return
    import correction_entry
    correction_entry.correct_line = _orig.pop('correct_line')
