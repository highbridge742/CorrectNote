# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""かなだけの行で、平仮名で書いた外来語（どあ＝ドア・けーき＝ケーキ）の字を、1打の打ち違いとして別のかなに替えた直し
（どあしめて → どうしめて）を戻す（2026-12-10 正しい文の紫の担当、作ったかなだけの正しい文）。

なぜ
----
corrector は かなの並び どあ を 同（どう）の打ち違いと読むことがある。読みの格子（reading_lattice.best）が並びを
片仮名の名詞（ドア）とその後ろの語にちょうど区切れるなら、平仮名で書いた外来語で、打ち違いの証にならない
（外来語は片仮名・うにの決まり。かなのままでも正しい語）。

どうやって
----------
既存のファイルは変えない。install() が correction_entry.correct_line を外から包む（functools.update_wrapper あり）。
元の行に漢字・片仮名が無く（平仮名・ー・記号だけ）、直しの1つ1つの所が、格子の一番良い区切りで片仮名だけの名詞
（読み2字以上）の中に収まるなら、その直しを戻す。直しが全部戻れば紫も外す。
切り替え: CN_KANA_LOAN_KEEP=0 で前のまま。特定の語や文字列には合わせない。
"""
import difflib
import functools
import os

_orig = {}


def _hira(c):
    return 'ぁ' <= c <= 'ゖ' or c == 'ー'


def _kata_word(f):
    return bool(f) and all('ァ' <= c <= 'ヶ' or c == 'ー' for c in f)


def _loan_spans(line):
    try:
        import reading_lattice as lat
    except Exception:
        return []
    out = []
    i = 0
    while i < len(line):
        if not _hira(line[i]):
            i += 1
            continue
        j = i
        while j < len(line) and _hira(line[j]):
            j += 1
        try:
            words = list(lat.best(line[i:j]).words)
        except Exception:
            words = []
        at = i
        for w in words:
            s, e = at, at + len(w[1])
            at = e
            if w[2] == '名詞' and len(w[1]) >= 2 and _kata_word(w[0]):
                out.append((s, e))
        if at != j:
            out = [x for x in out if not (i <= x[0] < j)]
        i = j
    return out


def filter_result(line, result):
    if os.environ.get('CN_KANA_LOAN_KEEP') == '0' or not isinstance(result, dict) or not isinstance(line, str):
        return result
    text = result.get('corrected')
    if not isinstance(text, str) or text == line:
        return result
    if any('一' <= c <= '鿿' or 'ァ' <= c <= 'ヶ' or c.isascii() and c.isalnum() for c in line):
        return result
    spans = _loan_spans(line)
    if not spans:
        return result
    ops = [o for o in difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes() if o[0] != 'equal']
    back = [o for o in ops if o[2] > o[1] and any(s <= o[1] and o[2] <= e for s, e in spans)
            and all(_hira(c) for c in text[o[3]:o[4]])]
    if not back:
        return result
    keep = [o for o in ops if o not in back]
    new, k = [], 0
    for o in keep:
        new.append(line[k:o[1]])
        new.append(text[o[3]:o[4]])
        k = o[2]
    new.append(line[k:])
    new = ''.join(new)
    ops2 = [o for o in difflib.SequenceMatcher(None, line, new, autojunk=False).get_opcodes() if o[0] != 'equal']
    out = dict(result)
    out.update({'corrected': new, 'changed': bool(ops2),
                'spans': [[o[3], o[4]] for o in ops2], 'original_spans': [[o[1], o[2]] for o in ops2],
                'details': [d for d in result.get('details') or () if isinstance(d, (list, tuple)) and len(d) >= 2
                            and isinstance(d[1], str) and d[1] and d[1] in new and ops2]})
    if not ops2:
        for key in ('odd_spans', 'unsure_spans', 'odd_reasons'):
            if key in out:
                out[key] = []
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
