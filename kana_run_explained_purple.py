# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""かなの文法で説明の付くひらがなの並びの中に、解析の切り方（もんだ｜いない）だけから付いた
「過去形で終わった動作の後に…別の終止述語が続きます」の紫は外す（2026-12-10 正しい文の紫の担当）。

なぜ
----
corrector の解析は ぜんぜんもんだいない を 揉んだ｜いない と切り、過去形の後ろに終止の述語が続く形として紫にする。
同じ並びは かなの文法（pos_grammar.explain_kana_run）では 問題｜ない と説明が付き、正しい文。文法の紫は切り方の
1つから出たもので、並びの別の切り方で説明が付くなら打ち違いの証にならない。

どうやって
----------
既存のファイルは変えない。install() が correction_entry.correct_line を外から包む（functools.update_wrapper あり）。
行が書き換わっていない時だけ。紫の所に掛かる訳が全部「過去形で終わった動作の後に…」か、それと同じ所に重なる
「読める形を別の読める形に替える直しは決め手が無い」だけで、紫の所を含むひらがなの並びが explain_kana_run で説明が付き、
odd_kana_spans も無いなら、その紫と訳を外す。
切り替え: CN_KANA_RUN_EXPLAINED_PURPLE=0 で前のまま。特定の語や文字列には合わせない。
"""
import functools
import os

_orig = {}
_PAST = '過去形で終わった動作の後に'
_SWAP = '読める形を別の読める形に替える'


def _hira(c):
    return 'ぁ' <= c <= 'ゖ' or c == 'ー'


def _run(line, a, b):
    s, e = a, b
    while s > 0 and _hira(line[s - 1]):
        s -= 1
    while e < len(line) and _hira(line[e]):
        e += 1
    return s, e


def filter_result(line, result):
    if os.environ.get('CN_KANA_RUN_EXPLAINED_PURPLE') == '0' or not isinstance(result, dict):
        return result
    if (result.get('corrected') or line) != line:
        return result
    odd = result.get('odd_spans') or []
    reasons = result.get('odd_reasons') or []
    if not odd or not any(len(r) >= 3 and _PAST in str(r[2]) for r in reasons):
        return result
    try:
        import pos_grammar
    except Exception:
        return result
    dropped = set()
    for o in odd:
        a, b = o[0], o[1]
        if not all(_hira(c) for c in line[a:b]):
            continue
        why = [r for r in reasons if len(r) >= 3 and r[0] < b and a < r[1]]
        if not why or not any(_PAST in str(r[2]) for r in why) \
                or not all(_PAST in str(r[2]) or _SWAP in str(r[2]) for r in why):
            continue
        s, e = _run(line, a, b)
        run = line[s:e]
        try:
            if not pos_grammar.explain_kana_run(run) or pos_grammar.odd_kana_spans(run):
                continue
        except Exception:
            continue
        dropped.add((a, b))
        dropped.update((r[0], r[1]) for r in why)
    if not dropped:
        return result
    out = dict(result)
    out['odd_spans'] = [o for o in odd if (o[0], o[1]) not in dropped]
    out['odd_reasons'] = [r for r in reasons if (r[0], r[1]) not in dropped]
    if out.get('unsure_spans'):
        out['unsure_spans'] = [o for o in out['unsure_spans'] if (o[0], o[1]) not in dropped]
    return out


def correct_line(line, *args, **kwargs):
    result = _orig['correct_line'](line, *args, **kwargs)
    try:
        return filter_result(line, result)
    except Exception:
        return result


def install():
    import correction_entry as ce
    if 'correct_line' in _orig:
        return
    _orig['correct_line'] = ce.correct_line
    functools.update_wrapper(correct_line, ce.correct_line)
    ce.correct_line = correct_line


def uninstall():
    import correction_entry as ce
    fn = _orig.pop('correct_line', None)
    if fn is not None and ce.correct_line is correct_line:
        ce.correct_line = fn
    correct_line.__dict__.pop('__wrapped__', None)
