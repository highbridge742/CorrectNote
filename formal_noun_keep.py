# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""
かなの並びを漢字の語に寄せる直し（読みの区切り）で、並びが「形容詞の終止形＋形式名詞（わけ・はず・こと）」とも
読め、すぐ前が で・も・が・は・なら か で で終わる接続詞（それで）なら、述語の形（それで｜いい｜わけ）なので書き換えない
（2026-11-25 補正担当、正しい文2000行の壊した行: それでいいわけね → 言い訳ね）。どちらとも読めるので、かなのまま
にする（打ったかなを別の語にしない）。いつも｜いいわけ を する のように前が副詞・名詞の時は今まで通り。
切り替え: CN_FORMAL_NOUN_KEEP=0 で前のまま。
"""
import functools
import os

_orig = {}
_LEFT = ('で', 'も', 'が', 'は', 'なら', 'ば')


def _on():
    return os.environ.get('CN_FORMAL_NOUN_KEEP') != '0'


def _pred_formal(src):
    from morphology import tokenize
    for k in range(2, len(src) - 1):
        a, b = src[:k], src[k:]
        ta = list(tokenize(a))
        if len(ta) != 1 or ta[0].pos != '形容詞' or getattr(ta[0], 'infl_form', '') != '基本形':
            continue
        # 形式名詞かどうかは、ほかの形容詞（よい）のすぐ後ろに置いて辞書の読み方で見る（いいわけ は1語に読まれる）
        tb = list(tokenize('よい' + b + 'だ'))
        if (len(tb) >= 2 and tb[0].surface == 'よい' and tb[1].surface == b and tb[1].pos == '名詞'
                and str(tb[1].pos_sub or '').startswith('非自立')):
            return True
    return False


def keep(line, result):
    if not _on() or not isinstance(result, dict):
        return result
    done = result.get('corrected') or line
    if done == line:
        return result
    det = [d for d in result.get('details') or () if isinstance(d, (list, tuple)) and len(d) >= 3]
    if not det or not all(d[2] == '読みの区切り' for d in det):
        return result
    if len(det) != 1:
        return result
    src = det[0][0]
    if not isinstance(src, str) or not src or not all('ぁ' <= c <= 'ゖ' for c in src) or line.count(src) != 1:
        return result
    i1 = line.index(src)
    from morphology import tokenize
    left = [t for t in tokenize(line[:i1])]
    if not left:
        return result
    lt = left[-1]
    if not ((lt.pos == '助詞' and lt.surface in _LEFT) or (lt.pos == '接続詞' and lt.surface.endswith('で'))):
        return result
    if not _pred_formal(src):
        return result
    out = dict(result)
    out.update({'corrected': line, 'changed': False, 'spans': [], 'original_spans': [], 'details': []})
    return out


def correct_line(line, store=None, *args, **kwargs):
    result = _orig['correct_line'](line, store, *args, **kwargs)
    try:
        return keep(line, result)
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
