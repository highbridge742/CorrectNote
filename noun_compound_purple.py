# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""辞書の名詞2つ（どちらも2字以上の漢字・片仮名の語）の継ぎ目に「続けて置けない」として付いた紫を外す。

なぜ
----
名詞と名詞をつないだ複合語（会社名＋株式会社・時代＋末期）は日本語で自由に作れる形で、隣り合いの表に無くても
打ち違いの証にはならない（2026-11-22 うに「正しい文の紫の基準を見直す」・Fable 5.2 の方針: 弱い根拠の紫）。
打ち違いの跡の継ぎ目は、1字の漢字の切れ端（寺｜木｜升）か、辞書に無いかなの並び（ゅえはょの｜金額）になる。
2026-11-22 補正担当の数え: 692行の束と正しい文6000行の「続けて置けない」の紫で、両側が辞書の2字以上の名詞の組は
正しい文に2つ（明治｜末期 ほか）・誤字の当たりに0。

どうやって
----------
既存のファイルは変えない。install() が correction_entry.correct_line を外から包む。紫の所に掛かる訳が全部
「続けて置けない」で、その2つの語が上の形のときだけ、その紫と訳を外す。字は変えない。
切り替え: CN_NOUN_COMPOUND_PURPLE=0 で前のまま。特定の語や文字列には合わせない。
"""
import functools
import os
import re

_orig = {}
_ADJ = re.compile('「(.+?)」と「(.+?)」は続けて置けない')
_GENERIC = '前後の語とのつながりが辞書で確かめられません'


def _kata_unknown(t, face):
    """辞書に読みの無い片仮名だけの3字以上の名詞（グリム）。片仮名の語は読みが表記そのままで、外来語・名前の多くは
    辞書に無い（2026-11-28 補正担当、正しい文 グリム｜兄弟）。CN_NOUN_COMPOUND_KATA_UNKNOWN=0 で見ない"""
    return (os.environ.get('CN_NOUN_COMPOUND_KATA_UNKNOWN') != '0' and t.pos == '名詞' and len(face) >= 3
            and all('ァ' <= c <= 'ヶ' or c == 'ー' for c in face) and face[0] != 'ー')


def _word(t):
    face = t.surface or ''
    if t.pos != '名詞' or len(face) < 2 or not (getattr(t, 'has_reading', False) or _kata_unknown(t, face)):
        return False
    if str(t.pos_sub or '').startswith(('接尾', '数', '代名詞', '非自立')):
        return False
    return all('一' <= c <= '鿿' or c == '々' or 'ァ' <= c <= 'ヶ' or c == 'ー' for c in face)


def _compound_pair(toks, left, right):
    """left の語と right の語が隣り合って在り、どちらも辞書の2字以上の名詞か"""
    return any(p.surface == left and q.surface == right and p.end == q.start and _word(p) and _word(q)
               for p, q in zip(toks, toks[1:]))


def _noun_takes_suffix(suffix):
    """かなの接尾 suffix が、ふつうの2字の漢語の名詞（予定・指示）のすぐ後ろで接尾の語と解析されるか"""
    try:
        from morphology import tokenize
    except Exception:
        return False
    for head in ('予定', '指示'):
        ts = list(tokenize(head + suffix))
        if not (len(ts) == 2 and ts[0].surface == head and ts[1].surface == suffix
                and str(ts[1].pos_sub or '').startswith('接尾')):
            return False
    return True


def _counter_suffix_chain(toks, left, right):
    """数＋助数詞の後ろに続く接尾の語どうし（30｜ヶ国｜語｜版）。数で始まる名詞の並びの中の切れ目で、打ち違いの跡では
    ない（2026-12-07 補正担当、写しのタブの正しい文 …（30ヶ国語版）に紫）。CN_COUNTER_SUFFIX_CHAIN=0 で見ない"""
    if os.environ.get('CN_COUNTER_SUFFIX_CHAIN') == '0':
        return False
    sub = lambda t: str(t.pos_sub or '')
    if os.environ.get('CN_KANJI_SUFFIX_CHAIN') != '0':
        # 漢字2字以上の名詞＋漢字1字の接尾＋漢字1字の接尾（複音｜節｜語）も、漢字の複合語を解析が割った形
        # （2026-12-08 補正担当、写しのタブの正しい文 単音節語と複音節語）。CN_KANJI_SUFFIX_CHAIN=0 で見ない
        kj = lambda w: bool(w) and all('一' <= c <= '鿿' for c in w)
        for k in range(1, len(toks) - 1):
            n0, p, q = toks[k - 1], toks[k], toks[k + 1]
            if (p.surface == left and q.surface == right and n0.end == p.start and p.end == q.start
                    and n0.pos == '名詞' and sub(n0) in ('一般', 'サ変接続') and len(n0.surface) >= 2 and kj(n0.surface)
                    and n0.has_reading and sub(p).startswith('接尾') and sub(q).startswith('接尾')
                    and len(p.surface) == 1 and len(q.surface) == 1 and kj(p.surface) and kj(q.surface)):
                return True
            # 漢字2字以上の名詞＋漢字1字の接尾＋かなの接尾（説明｜書｜どおり・申込｜書｜ごと）も、漢字の複合語（説明書）に
            # 名詞に付くかなの接尾が付いた形（2026-12-10 正しい文の紫の担当、作った正しい文 説明書どおりに）。かなの接尾が
            # 2字の漢語の名詞のすぐ後ろでも接尾と解析される語（予定｜どおり）の時だけ。CN_KANA_SUFFIX_CHAIN=0 で見ない
            if (os.environ.get('CN_KANA_SUFFIX_CHAIN') != '0' and p.surface == left and q.surface == right
                    and n0.end == p.start and p.end == q.start and n0.pos == '名詞' and sub(n0) in ('一般', 'サ変接続')
                    and len(n0.surface) >= 2 and kj(n0.surface) and n0.has_reading and sub(p).startswith('接尾')
                    and len(p.surface) == 1 and kj(p.surface) and sub(q).startswith('接尾') and q.surface
                    and all('ぁ' <= c <= 'ゖ' for c in q.surface) and _noun_takes_suffix(q.surface)):
                return True
    for k in range(1, len(toks) - 1):
        p, q = toks[k], toks[k + 1]
        if not (p.surface == left and q.surface == right and p.end == q.start
                and p.pos == '名詞' and q.pos == '名詞' and sub(p).startswith('接尾') and sub(q).startswith('接尾')):
            continue
        j = k
        while j > 0 and toks[j - 1].end == toks[j].start and toks[j - 1].pos == '名詞' and sub(toks[j]).startswith('接尾'):
            j -= 1
            if sub(toks[j]).startswith('数'):
                return any(sub(toks[x]).startswith('接尾:助数詞') for x in range(j + 1, k + 1))
    return False


def _verb_continues(toks, k):
    """動詞 toks[k] の形が、すぐ後ろの語へ普通につながるか（未然 → 助動詞、未然ヌ接続 → ぬ・ん、連用タ接続 → て・た）"""
    q = toks[k]
    r = toks[k + 1] if k + 1 < len(toks) else None
    form = str(getattr(q, 'infl_form', '') or '')
    if form.startswith('未然ヌ接続'):
        return r is not None and r.surface in ('ぬ', 'ん')
    if form.startswith('未然'):
        return r is not None and r.pos == '助動詞'
    if form.startswith('連用タ接続'):
        return r is not None and r.surface[:1] in ('て', 'た', 'で', 'だ')
    return True


def _object_drop(toks, left, right):
    """名詞と動詞の間の を・が を省いた話し言葉（顔しないで・話聞いてた・口紅してる）か。名詞は辞書の一般の名詞
    （接尾・固有名詞・数・代名詞でない）、動詞は辞書の自立の動詞で、その形が後ろへ普通につながる時だけ。
    打ち違いの跡（手せ価値・汗せし）は動詞の形が後ろへつながらない。CN_NOUN_VERB_PURPLE=0 で見ない"""
    if os.environ.get('CN_NOUN_VERB_PURPLE') == '0':
        return False
    for k in range(1, len(toks)):
        p, q = toks[k - 1], toks[k]
        if p.surface != left or q.surface != right or p.end != q.start:
            continue
        sub = str(p.pos_sub or '')
        # 名詞の前にもう を があれば、を を省いた形ではない（書類を手する は打ち違いの跡）
        if k >= 2 and toks[k - 2].surface == 'を' and toks[k - 2].end == p.start:
            continue
        if (p.pos == '名詞' and getattr(p, 'has_reading', False) and sub in ('一般', 'サ変接続')
                and q.pos == '動詞' and str(q.pos_sub or '') == '自立' and getattr(q, 'has_reading', False)
                and _verb_continues(toks, k)):
            return True
    return False


def _spoken_pair(line, text, toks, a, b):
    """字を変えていない行で、組の紫が 言い切りの動詞＋連用形＋にくい（つかむ滑りにくい）か 名詞＋形容詞の言い切り
    （入浴剤いいですね）。全部の段の後で外す（入口で外すと、同じ行のほかの打ち違いの直しがこの紫を手がかりにできなくなる:
    フロアをとしっかりつかむ… の をと。2026-12-06 補正担当、写しアプリの比べ）。CN_VERB_THEN_EASY_STEM・
    CN_NOUN_BARE_ADJECTIVE=0 でそれぞれ見ない"""
    if text != line:
        return False
    try:
        import correction_entry as ce
        return ce._verb_then_easy_stem(toks, a, b) or ce._noun_bare_adjective(toks, a, b)
    except Exception:
        return False


def _de_shimasu(line, text, toks, left, right):
    """名詞＋でし＋ます（できる範囲でします）: でし を です の連用形と切った解析で、です に ます は付かないので、
    格助詞 で＋します の行。打ち違いの跡ではない（2026-12-07 補正担当、写しのタブの正しい文に紫）。
    CN_DE_SHIMASU=0 で見ない"""
    if os.environ.get('CN_DE_SHIMASU') == '0' or text != line or left != 'でし' or right != 'ます':
        return False
    for k in range(1, len(toks) - 1):
        t = toks[k]
        if (t.surface == 'でし' and t.pos == '助動詞' and toks[k + 1].surface == 'ます'
                and toks[k - 1].pos == '名詞' and toks[k - 1].end == t.start and t.end == toks[k + 1].start):
            return True
    return False


def filter_result(line, result):
    if os.environ.get('CN_NOUN_COMPOUND_PURPLE') == '0' or not isinstance(result, dict):
        return result
    odd = result.get('odd_spans') or []
    reasons = result.get('odd_reasons') or []
    if not odd or not reasons:
        return result
    text = result.get('corrected') or line
    try:
        from morphology import tokenize
        toks = list(tokenize(text))
    except Exception:
        return result
    dropped = set()
    for o in odd:
        a, b = o[0], o[1]
        why = [r for r in reasons if len(r) >= 3 and r[0] < b and a < r[1]]
        if not why:
            continue
        # 紫ぜんたいに付いた「辞書で確かめられません」だけの訳（odd_reason_fill の埋め）は、中の継ぎ目の訳がどれも外せる
        # 形なら一緒に外す（英語｜バイ｜グラム｜辞書: 2026-12-10 正しい文の紫の担当、写しのタブ）。CN_NOUN_COMPOUND_GENERIC_SAME=0 で前のまま
        if os.environ.get('CN_NOUN_COMPOUND_GENERIC_SAME') != '0':
            joins = [r for r in why if _ADJ.match(str(r[2]))]
            # 埋めの訳だと分かるのは、継ぎ目の訳が2つ以上で、その並びがちょうど紫ぜんたいになる時だけ（継ぎ目の訳と同じ
            # 所に付いた「確かめられません」は別の根拠として残す）
            if (len(joins) >= 2 and min(r[0] for r in joins) == a and max(r[1] for r in joins) == b
                    and not any((r[0], r[1]) == (a, b) for r in joins)):
                why = joins + [r for r in why if not _ADJ.match(str(r[2]))
                               and not (str(r[2]).startswith(_GENERIC) and (r[0], r[1]) == (a, b))]
                rest_generic = [r for r in reasons if len(r) >= 3 and (r[0], r[1]) == (a, b) and str(r[2]).startswith(_GENERIC)]
            else:
                rest_generic = []
        else:
            rest_generic = []
        ok = True
        for r in why:
            m = _ADJ.match(str(r[2]))
            if not m or not (_compound_pair(toks, m.group(1), m.group(2)) or _object_drop(toks, m.group(1), m.group(2))
                             or _counter_suffix_chain(toks, m.group(1), m.group(2))
                             or _spoken_pair(line, text, toks, r[0], r[1])
                             or _de_shimasu(line, text, toks, m.group(1), m.group(2))):
                ok = False
                break
        if ok:
            dropped.add((a, b))
            dropped.update((r[0], r[1]) for r in why)
            dropped.update((r[0], r[1]) for r in rest_generic)
    if not dropped:
        return result
    out = dict(result)
    out['odd_spans'] = [o for o in odd if (o[0], o[1]) not in dropped]
    out['odd_reasons'] = [r for r in reasons if (r[0], r[1]) not in dropped]
    if out.get('unsure_spans'):
        out['unsure_spans'] = [o for o in out['unsure_spans'] if (o[0], o[1]) not in dropped]
    return out


def correct_line(line, store, *a, **k):
    r = _orig['correct_line'](line, store, *a, **k)
    if os.environ.get('CN_NOUN_COMPOUND_PURPLE') == '0' or not isinstance(line, str):
        return r
    try:
        return filter_result(line, r)
    except Exception:
        return r


def install():
    if _orig or os.environ.get('CN_NOUN_COMPOUND_PURPLE') == '0':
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
