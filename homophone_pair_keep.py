# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""語の組の段が、書かれた名詞を同じ読みの別の名詞に書き換えた所で、書かれた表記の組も普通に言えるなら書き換えない
（2026-12-10 同音異義語の担当(2)、まとめ役の頼み: 財布に硬貨がある→効果・抗議を受ける→講義・紙を染める→髪）。

なぜ
----
語の組の段（collocation_repair・pair_choice）は、書かれた名詞＋助詞＋述語 の組が表（語の組の表・Tatoeba の例文の組）に
無く、同じ読みの別の名詞の組なら在るとき、IME の表記の選び違いとして直す。表は狭いので、組が無いことは
「その組が言えない」の証にならない。書かれた名詞が、その述語と組む名詞と意味の仲間（分類語彙表の同じ分類項目）なら
書かれた組も普通に言える（硬貨 は お金・小銭 と同じ 1.4040 → 硬貨がある）。述語が色々な名詞を取る組（を受ける:
例文で84語）なら、中項目（1.35 交わり）の仲間でも言える（抗議を受ける）。述語と組む名詞が例文に少ない組（を染める:
髪・手・空 だけ）は、言える名詞の幅が分からないので、直さず紫（迷うなら紫）。

どうやって
----------
既存のファイルは変えない。install() が correction_entry.correct_line を外から包む（答えが出た後に見る）。
答えの直しのうち、理由が「語の組」で同じ読みの名詞どうし（dict_word_keep._same_reading）のものについて、元の行の
その名詞＋助詞＋述語（間に副詞1つまで）を取り出し、
1. 書かれた組が例文か語の組の表に在る → 書き換えを戻す
2. 書かれた名詞が、その (助詞, 述語) と組む名詞（例文と表: correction_entry._frame_nouns）の SAME_CLASS 語以上と
   同じ分類項目 → 戻す
3. その (助詞, 述語) が BROAD 語以上の名詞を取り、書かれた名詞が中項目で SAME_CLASS 語以上と重なる → 戻す
4. その (助詞, 述語) と組む名詞が NARROW 語より少ない → 戻して紫
どれでもなければ書き換えのまま（髪に書く→紙: に書く は24語と組み、髪 は体の部分でどれとも重ならない）。
書かれた名詞が例文に COMMON 回未満か、直し先の名詞より RATIO 倍以上少ない（ふだんの語でない）なら、どれも見ない。
同じタブの他の行は見ない。特定の語や文字列には合わせない（語の分類と例文の組の数だけで決める）。
切り替え: CN_HOMOPHONE_PAIR_KEEP=0 で前のまま。CN_HOMOPHONE_PAIR_KEEP_NARROW=0 で 4 を見ない。
書かれた名詞も直し先もまれな組（どちらも COMMON 回未満）は 1・2 だけ見る（CN_HOMOPHONE_PAIR_KEEP_RARE_BOTH=0 で見ない）。
"""
import difflib
import functools
import os

_orig = {}

SAME_CLASS = 2   # 同じ分類項目の名詞がこれだけ組の名詞に在れば、書かれた組も言える
BROAD = 15       # (助詞, 述語) がこれだけ以上の名詞を取るなら、中項目の仲間でも言える
NARROW = 8       # (助詞, 述語) と組む名詞がこれより少なければ、言える幅が分からない（紫）
MID = 4          # 中項目（1.35）
COMMON = 10      # 書かれた名詞が例文にこれだけ出る（ふだんの語）ときだけ守る
RATIO = 5        # 書かれた名詞が直し先の名詞より例文でこれ以上少ない（1/RATIO 未満）なら守らない
_PRED = ('動詞', '形容詞')


def _on():
    return os.environ.get('CN_HOMOPHONE_PAIR_KEEP') != '0'


def _frame(toks, i):
    """i の名詞のすぐ後ろの 助詞＋述語（間に副詞1つまで）→ (助詞, 述語の原形) か None。"""
    t = toks[i]
    if i + 2 >= len(toks):
        return None
    p = toks[i + 1]
    if p.pos != '助詞' or p.start != t.end or p.surface not in ('を', 'に', 'が', 'で', 'は', 'も', 'と', 'へ'):
        return None
    for j in (i + 2, i + 3):
        if j >= len(toks):
            break
        n = toks[j]
        if n.pos in _PRED:
            base = getattr(n, 'base_form', '') or n.surface
            ps = {'は': 'が', 'も': 'が'}.get(p.surface, p.surface)
            return ps, base
        if n.pos != '副詞':
            break
    return None


def judge(noun, p, v, alt=None):
    """'keep'（書き換えない）・'purple'（書き換えず紫）・None（書き換えのまま）。"""
    try:
        import correction_entry as ce
        import semantic_class as S
        import pair_choice as P
        import collocation_repair as C
    except Exception:
        return None
    try:
        tab = P._table()
        # 書かれた名詞がふだんの語でなければ（栄華を見る・相似をする・減員を調べる・偏向がある: 例文に0回）、IME の表記の
        # 選び違いのほうがありそう。守らない（同音の作り文 hom_cases で 映画・掃除・原因・変更 への直しを戻していた）
        if not tab:
            return None
        here = tab[1].get(noun, 0)
        there = tab[1].get(alt, 0) if alt else 0
        # 書かれた名詞も直し先の名詞も例文にまれ（前文を読む→全文: 0回と3回）なら、例文の数では表記の選び違いと言えない。
        # 書かれた名詞が述語と組む名詞と同じ分類項目なら（1 か 2）戻す。紫や中項目（3・4）は見ない（CN_HOMOPHONE_PAIR_KEEP_RARE_BOTH=0 で見ない）
        rare_both = (bool(alt) and here < COMMON and there < COMMON
                     and os.environ.get('CN_HOMOPHONE_PAIR_KEEP_RARE_BOTH') != '0')
        if not rare_both and (here < COMMON or (alt and here * RATIO < there)):
            return None
        if P._count(tab[0], p, noun, None, v) >= 1:
            return 'keep'
        if (noun, p, v) in C.table()[0]:
            return 'keep'
        fn = set(ce._frame_nouns(p, v)) - {noun}
        if not fn:
            return None
        mine = S.codes(noun) if S.available() else frozenset()
        if mine:
            full = sum(1 for x in fn if S.codes(x) & mine)
            if full >= SAME_CLASS:
                return 'keep'
            if len(fn) >= BROAD and not rare_both:
                mid = {c[:MID] for c in mine}
                if sum(1 for x in fn if {c[:MID] for c in S.codes(x)} & mid) >= SAME_CLASS:
                    return 'keep'
        if rare_both:
            return None
        if len(fn) < NARROW and os.environ.get('CN_HOMOPHONE_PAIR_KEEP_NARROW') != '0':
            return 'purple'
    except Exception:
        return None
    return None


def keep(line, result):
    if not _on() or not isinstance(line, str) or not isinstance(result, dict):
        return result
    text = result.get('corrected')
    details = [d for d in result.get('details') or () if isinstance(d, (list, tuple)) and len(d) >= 3]
    if not isinstance(text, str) or text == line or not any(d[2] == '語の組' for d in details):
        return result
    try:
        from dict_word_keep import _same_reading
        from morphology import tokenize
        toks = list(tokenize(line))
    except Exception:
        return result
    ops = difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes()
    undo, marks, undone = [], [], set()
    for tag, i1, i2, j1, j2 in ops:
        if tag != 'replace':
            continue
        mine = [d for d in details if d[2] == '語の組' and d[0] and d[0] in line[max(0, i1 - 3):i2 + 3]
                and d[1] and d[1] in text[max(0, j1 - 3):j2 + 3]]
        if not mine or not all(_same_reading(d[0], d[1]) for d in mine):
            continue
        # 書き換えた所が名詞1語にちょうど重なる所だけ
        hit = [k for k, t in enumerate(toks) if t.start < i2 and i1 < t.end]
        if len(hit) != 1:
            continue
        k = hit[0]
        t = toks[k]
        if t.pos != '名詞' or not (t.start <= i1 and i2 <= t.end):
            continue
        if any(d[0] != t.surface for d in mine):
            continue
        fr = _frame(toks, k)
        if not fr:
            continue
        alt = text[j1 - (i1 - t.start):j2 + (t.end - i2)]
        got = judge(t.surface, *fr, alt=alt)
        if got is None:
            continue
        undo.append((i1, i2, j1))
        undone.add(t.surface)
        if got == 'purple':
            marks.append((t.start, t.end, f'「{t.surface}」は「{alt}」かもしれません（同じ読みの語。'
                                          f'「{t.surface}{fr[0]}{fr[1]}」も言えるので決めていません）'))
    if not undo:
        return result
    parts = []
    for tag, i1, i2, j1, j2 in ops:
        if tag != 'equal' and (i1, i2, j1) in undo:
            parts.append(line[i1:i2])
        else:
            parts.append(text[j1:j2] if tag != 'equal' else line[i1:i2])
    new = ''.join(parts)
    out = dict(result)
    ops2 = [o for o in difflib.SequenceMatcher(None, line, new, autojunk=False).get_opcodes() if o[0] != 'equal']
    # 1字だけ違う語（前文→全文）は差分の所が語の一部なので、戻した名詞そのもので消す
    back = {line[i1:i2] for i1, i2, _j in undo} | undone
    out.update({'corrected': new, 'changed': bool(ops2), 'spans': [[o[3], o[4]] for o in ops2],
                'original_spans': [[o[1], o[2]] for o in ops2],
                'details': [d for d in result.get('details') or ()
                            if not (isinstance(d, (list, tuple)) and len(d) >= 3 and d[2] == '語の組' and d[0] in back)]})
    if marks:
        spans = [tuple(x[:2]) for x in out.get('odd_spans') or ()]
        reasons = list(out.get('odd_reasons') or ())
        for a, b, why in marks:
            if (a, b) not in spans:
                spans.append((a, b))
            reasons.append((a, b, why))
        out['odd_spans'] = spans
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
