# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""数字のすぐ後ろの紫の かな・片仮名 を、1打の戻しで助数詞になる形に直す
（2026-11-25 補正担当、うに タイピング検査: 数字の後ろの 年 の読みを打ち違え、片仮名とかなが混じったまま紫だけだった）。

なぜ
----
数字の後ろは助数詞の席で、そこに説明の付かないかなが在れば、助数詞の読みの打ち違いがいちばん筋が通る。
1打の戻し（contextual_repair.key_repairs）で助数詞の読み（numeric_mark_repair.counter_faces）になる候補を、行の解析の
費用で比べ、元より十分に軽く、2番目より十分に軽いものが1つに決まる時だけ直す。

どうやって
----------
既存のファイルは変えない。install() が correction_entry.correct_line を外から包む（functools.update_wrapper あり）。
かな入力で、答えが元の行のまま、数字の並びのすぐ後ろの かな・片仮名 の並び（1〜3字、辞書の片仮名語でない）に紫が
掛かっているときだけ見る。費用の差は GAIN（元より）と MARGIN（2番目より）。決まらなければ元の答えのまま。
切り替え: CN_NUMERIC_COUNTER_SLIP=0 で前のまま。
"""
import functools
import os
import re

_orig = {}
GAIN = 5000
MARGIN = 2500
_RUN = re.compile('[0-9０-９]+([ぁ-ゖァ-ヶー]{1,3})')


def _on():
    return os.environ.get('CN_NUMERIC_COUNTER_SLIP') != '0'


def _hira(s):
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in s)


def _number_word_head(line, n, a, b):
    """数字の並び line[n:a] と、すぐ後ろのかなの頭（b より手前まで）を、解析が辞書の1語（1つ・2つ）に読むか。"""
    try:
        from morphology import tokenize
        toks = list(tokenize(line[n:b]))
    except Exception:
        return False
    t = toks[0] if toks else None
    return bool(t is not None and t.start == 0 and a - n < t.end < b - n
                and getattr(t, 'has_reading', True) and t.pos == '名詞' and not (t.pos_sub or '').startswith('数'))


def fix(line, result):
    if not _on() or not isinstance(line, str) or not isinstance(result, dict):
        return result
    if (result.get('corrected') or line) != line or not result.get('odd_spans'):
        return result
    odd = [tuple(x[:2]) for x in result.get('odd_spans') or ()]
    try:
        import contextual_repair as CR
        import numeric_mark_repair as N
        from morphology import path_cost, tokenize
    except Exception:
        return result
    for m in _RUN.finditer(line):
        a, b = m.start(1), m.end(1)
        # 紫の付いた所までを切り出す（2024ルんの の の は含めない）
        end = a
        for x, y in sorted(odd):
            if x <= end < y or (x == end and x < b):
                end = max(end, min(y, b))
        if end == a:
            continue
        b = end
        chunk = line[a:b]
        if N.counter_faces(_hira(chunk)):
            continue                # もう助数詞の読み
        if os.environ.get('CN_NUMERIC_COUNTER_HEAD') != '0' and (
                any(N.counter_faces(_hira(chunk[:k])) for k in range(1, len(chunk)))
                or _number_word_head(line, m.start(), a, b)):
            # 頭がもう助数詞の読み（1つ＋で）なら、数字の後ろは助数詞が付いていて、残りは後ろに続く付属語。
            # 全体を1つの助数詞に替えない（2026-12-06 補正担当、写しのタブの正しい文: 1つで が 1粒 になった）。
            # CN_NUMERIC_COUNTER_HEAD=0 で前のまま
            continue
        if any('ァ' <= c <= 'ヶ' for c in chunk) and all('ァ' <= c <= 'ヶ' or c == 'ー' for c in chunk):
            try:
                if any(t.pos == '名詞' and t.surface == chunk and getattr(t, 'has_reading', True) for t in tokenize(chunk)):
                    continue        # 辞書の片仮名語（3ルーム など）
            except Exception:
                pass
        nxt = line[b:b + 1]
        try:
            reps = CR.key_repairs(_hira(chunk), '', nxt)
        except Exception:
            continue
        base = path_cost(line)
        cands = {}
        for v in reps:
            rd = getattr(v, 'reading', None)
            if not isinstance(rd, str):
                continue
            for face in N.counter_faces(rd):
                new = line[:a] + face + line[b:]
                c = path_cost(new)
                if face not in cands or c < cands[face][0]:
                    cands[face] = (c, new)
        if not cands:
            continue
        ranked = sorted(cands.items(), key=lambda kv: kv[1][0])
        best_face, (best, new) = ranked[0]
        if base - best < GAIN or (len(ranked) > 1 and ranked[1][1][0] - best < MARGIN):
            continue
        out = dict(result)
        out.update({'corrected': new, 'changed': True, 'spans': [[a, a + len(best_face)]], 'original_spans': [[a, b]],
                    'details': [[chunk, best_face, 'かな入力']],
                    'odd_spans': [x for x in result.get('odd_spans') or () if not (x[0] < b and a < x[1])],
                    'odd_reasons': [r for r in result.get('odd_reasons') or () if not (r[0] < b and a < r[1])]})
        if out['odd_spans']:
            return result       # 行のほかの所にまだ紫が在る時は、ずれを避けて見送る
        out['odd_reasons'] = []      # 紫が残らない行に理由だけ残さない（2026-11-25 検査: ちぅっくいん）
        out.pop('unsure_spans', None)
        return out
    return result


def correct_line(line, store=None, *args, **kwargs):
    result = _orig['correct_line'](line, store, *args, **kwargs)
    try:
        method = kwargs.get('input_method', args[2] if len(args) > 2 else 'kana')
        if method != 'kana':
            return result
        return fix(line, result)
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
