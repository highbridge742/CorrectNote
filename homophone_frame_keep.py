# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""名詞＋格助詞＋述語 の組が例文に無い所で、述語の方を1キー足した・消した別の動詞（渡る → 渡せる）に書き換えない
（2026-12-10 正しい文(2)、同音異義語(2) の作り文 箸を渡る。 → 箸を渡せる。）。

なぜ
----
「箸を渡る」が変なのは、名詞を同じ読みの別の語（橋）に選び違えたからで、打ったかなは正しい。名詞を同じ読みの語に
替えると例文に在る組（橋を渡る）になるなら、打ち違いの無い説明が付く。それなのに述語の方へ1キー足して（渡せる）
組を合わせると、書き手の動詞を別の意味にしてしまう。間違った書き換えは紫より悪い（うに）。

どうやって
----------
既存のファイルは変えない。install() が correction_entry.correct_line を外から包む（functools.update_wrapper あり）。
答えが元の行と違う所のうち、元の行の1つの動詞（辞書に読みの在る動詞）の中だけの直しで、その動詞を述語にする
「名詞＋格助詞」の組（semantic_fit._pred）が例文に無く（semantic_fit._seen）、名詞の同じ読みの別の語のどれかなら
元の動詞のまま例文に在るときは、動詞の直しを戻し、名詞に紫を付ける。
切り替え: CN_HOMOPHONE_FRAME_KEEP=0 で前のまま。特定の語には合わせない。
"""
import difflib
import functools
import os

_orig = {}


def _on():
    return os.environ.get('CN_HOMOPHONE_FRAME_KEEP') != '0'


def _hira(s):
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in s or '')


def _spans(line, text):
    """[(元の動詞の始め, 終わり, 答えの始め, 終わり, 名詞の始め, 終わり, 同じ読みの語)]"""
    import semantic_fit as F
    from morphology import tokenize
    toks = list(tokenize(line))
    back = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes():
        if tag == 'equal':
            continue
        hit = [k for k, t in enumerate(toks) if t.start <= i1 and i2 <= t.end and (i1 < t.end or tag == 'insert')]
        if len(hit) != 1:
            continue
        k = hit[0]
        v = toks[k]
        if v.pos != '動詞' or not getattr(v, 'has_reading', True) or F._sub(v) == '非自立':
            continue
        # 動詞まるごとを消す・替える直し（居置いた → 置いた）は、動詞の形の直しではないので見ない
        if i1 <= v.start and v.end <= i2:
            continue
        base = getattr(v, 'base_form', '') or v.surface
        for i in range(k - 1, -1, -1):
            n = toks[i]
            if not F._noun(n):
                continue
            pv = F._pred(toks, i, F.CASES)
            if not pv or pv[1] != base:
                continue
            # 述語が この動詞か（間に別の動詞が無い）
            if any(F._verb_at(toks, j) for j in range(i + 2, k)):
                continue
            p = pv[0]
            if F._seen(p, n.surface, base):
                break
            same, _key = F._alternatives(n.surface, _hira(n.reading), 'kana')
            alts = sorted(a for a in same if a != n.surface and F._seen(p, a, base))
            if alts:
                a0 = v.start
                b0 = v.end
                ja = j1 - (i1 - a0)
                jb = j2 + (b0 - i2)
                back.append((a0, b0, ja, jb, n.start, n.end, alts))
            break
    return back


def keep(line, result):
    if not _on() or not isinstance(line, str) or not isinstance(result, dict):
        return result
    text = result.get('corrected')
    if not isinstance(text, str) or text == line:
        return result
    try:
        back = _spans(line, text)
    except Exception:
        return result
    if not back:
        return result
    new = text
    for i1, i2, j1, j2, _ns, _ne, _alts in sorted(back, key=lambda x: -x[2]):
        new = new[:j1] + line[i1:i2] + new[j2:]
    out = dict(result)
    out['corrected'] = new
    out['changed'] = new != line
    gone = {text[x[2]:x[3]] for x in back}
    if new == line:
        out['spans'] = []
        out['original_spans'] = []
        out['details'] = []
    else:
        ops = [o for o in difflib.SequenceMatcher(None, line, new, autojunk=False).get_opcodes() if o[0] != 'equal']
        out['spans'] = [[o[3], o[4]] for o in ops]
        out['original_spans'] = [[o[1], o[2]] for o in ops]
        out['details'] = [d for d in result.get('details') or ()
                          if not (isinstance(d, (list, tuple)) and len(d) >= 2 and d[1] in gone)]
    odd = set(tuple(x[:2]) for x in (result.get('odd_spans') or ()))
    reasons = list(result.get('odd_reasons') or ())
    for _i1, _i2, _j1, _j2, ns, ne, alts in back:
        if any(a < ne and ns < b for a, b in odd):
            continue
        odd.add((ns, ne))
        alt = '・'.join(f'「{a}」' for a in alts[:3])
        reasons.append((ns, ne, f'「{line[ns:ne]}」は後ろの述語と組になりにくい語です。同じ読みの{alt}かもしれません'))
    out['odd_spans'] = sorted(odd)
    out['odd_reasons'] = reasons
    return out


def correct_line(line, *args, **kwargs):
    result = _orig['correct_line'](line, *args, **kwargs)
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
    correct_line.__dict__.pop('__wrapped__', None)
