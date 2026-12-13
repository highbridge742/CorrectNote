# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""1字を抜く直しで、別の1字を抜いても語に読めるなら、決めずに紫だけにする
（2026-11-24 補正担当、うに タイピング検査: 余分に打った1字を抜く直しが、別の字を抜いて別の語にしていた。
本当は隣の字が余分で、手本の語には届かなかった）。

なぜ
----
余分の1打は、どの字が余分かが読みだけでは決まらないことが多い（まわよ → まわ／まよ）。抜く字を1つ決めても、
別の字を抜いた形も同じくらい語に読めるなら、決め手は無い。間違った書き換えは紫より悪い。

どうやって
----------
既存のファイルは変えない。install() が correction_entry.correct_line を外から包む（functools.update_wrapper あり）。
かな入力で、答えの直しが1つで、直した所の元の読み（kanji_guess.reading_combos）から1字を抜くと直した語の読みに
なるとき、ほかの位置の1字を抜いた読みを、元の所にかなのまま置いた行を解析する。その読みが1つの動詞・名詞・
形容詞の語として元の所の頭から読め、行に読めない語が無ければ、直しは戻して元の所に紫を付ける。
切り替え: CN_DROP_AMBIGUITY=0 で前のまま。
"""
import difflib
import functools
import os

_orig = {}
REASON = '余分な1字を抜く直し方が2通り考えられるので、書き換えずに紫だけにしました'


def _on():
    return os.environ.get('CN_DROP_AMBIGUITY') != '0'


def _readings(text, di):
    if all('ぁ' <= c <= 'ゖ' or c == 'ー' for c in text):
        return [text]
    try:
        import kanji_guess
        return list(kanji_guess.reading_combos(text, di)[:6])
    except Exception:
        return []


def _hira_reading(r):
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in r)


def _odd_alt(toks, head):
    """別の字を抜いた読みの語が、今の文の語として読めない形か（2026-11-26 補正担当: 文語の形容詞・後ろに直に
    接続詞が続く やすい｜なので は、直しと並ぶ別の読みにならない。人の名前の読みは解析が普通の語（やすみ）にも
    付けるので見ない）。
    CN_DROP_AMBIGUITY_ODD_ALT=0 で前のまま（どれも並ぶ読みとして見る）。"""
    if os.environ.get('CN_DROP_AMBIGUITY_ODD_ALT') == '0':
        return False
    if head.pos == '形容詞' and head.infl_form == '文語基本形':
        return True
    # 話し言葉の縮まった活用（すける の → すけん: 体言接続特殊）は、書いた文の並ぶ読みにならない
    if head.pos in ('動詞', '形容詞') and '特殊' in str(head.infl_form or ''):
        return True
    nxt = [t for t in toks if t.start == head.end]
    if bool(nxt) and nxt[0].pos == '接続詞':
        return True
    return _name_only(head)


def _name_only(head):
    """解析が人の名前と読んだ語で、その読みの語が辞書では文語の形容詞（等し・高し）しか無いか。今の文の語としては
    名前にしか読めないので、直しと並ぶ別の読みにならない（2026-11-26 補正担当: こひとし の こ を抜いた ひとし）。
    普通の語の読みが在る名前（やすみ → 休み）は見ない。CN_DROP_AMBIGUITY_NAME_ONLY=0 で前のまま。"""
    if os.environ.get('CN_DROP_AMBIGUITY_NAME_ONLY') == '0':
        return False
    if head.pos != '名詞' or not str(head.pos_sub or '').startswith('固有名詞:人名'):
        return False
    r = _hira_reading(head.reading or head.surface)
    try:
        di = _DI[0]
        if di is None:
            return False
        if di.surfaces_for_reading(r):
            return False
        faces = [f for f in di.inflected_surfaces_for_reading(r) if f != r]
        if not faces:
            return False
        from morphology import tokenize
        for f in faces:
            ts = list(tokenize(f))
            if len(ts) != 1 or ts[0].pos != '形容詞' or not f.endswith('し'):     # 今の形容詞は い で終わる
                return False
        return True
    except Exception:
        return False


_DI = [None]


def _frame_prefers_fix(done, cand, toks, head):
    """別の読みの動詞の前が 名詞＋を・に で、直した行のその 名詞＋助詞＋動詞 は例文の組に在り、別の読みの方は無いなら、
    組が直しの方を選ぶ（写真を｜撮った と 写真を｜知った）。CN_DROP_AMBIGUITY_FRAME=0 で前のまま。"""
    if os.environ.get('CN_DROP_AMBIGUITY_FRAME') == '0' or head.pos != '動詞':
        return False
    k = next((i for i, t in enumerate(toks) if t is head), None)
    if k is None or k < 2:
        return False
    n, p = toks[k - 2], toks[k - 1]
    if n.pos != '名詞' or p.pos != '助詞' or p.surface not in ('を', 'に'):
        return False
    try:
        import correction_entry as ce
        return ce._frame_at(done, n.start) is True and ce._frame_at(cand, n.start) is False
    except Exception:
        return False


def _splits_fixed_word(done, j1, toks, i1):
    """直した語が直した所より前の字から始まり（透｜す咳 → 透析: 透 も語の頭）、別の読みの行ではその前の字が漢字1字
    だけの語に離れる（透｜すき）なら、別の読みは語を作らない。並ぶ読みにしない（2026-12-01 うにの誤変換タブ）。
    CN_DROP_AMBIGUITY_WORD_HEAD=0 で前のまま"""
    if os.environ.get('CN_DROP_AMBIGUITY_WORD_HEAD') == '0':
        return False
    try:
        from morphology import tokenize
        cover = [t for t in tokenize(done) if t.start < j1 < t.end]
    except Exception:
        return False
    if not cover:
        return False
    lone = [t for t in toks if t.end == i1 and t.start >= cover[0].start]
    # 接頭詞（再｜きすれ の 再）は後ろの語に付く字なので、離れても語を割ったことにならない（run850: 再喜怒すれ）
    return (bool(lone) and len(lone[0].surface) == 1 and '一' <= lone[0].surface <= '鿿'
            and lone[0].pos != '接頭詞')


def _typed_clean(line, i1, i2):
    """字を抜いた所が、打った漢字と送りがなを含む辞書の3字以上の名詞（箇条書き）にかかり、元の行が読めない語も異様な並びも無く
    読めるなら、字を抜く直しは正しい文の書き換え（2026-12-06 補正担当、写しアプリの記録入り: 箇条書きして が
    箇条が来て に読み直され、戻した所に紫が残っていた）。戻して紫も付けない。CN_DROP_AMBIGUITY_TYPED_CLEAN=0 で前のまま"""
    if os.environ.get('CN_DROP_AMBIGUITY_TYPED_CLEAN') == '0':
        return False
    if not any('一' <= c <= '鿿' for c in line[i1:i2]):
        return False
    try:
        import corrector as C
        import oddness
        from morphology import tokenize
        tk = C.make_tokenizer(None)
        toks = list(tokenize(line))
        if any(not getattr(t, 'has_reading', True) for t in toks):
            return False
        cover = [t for t in toks if t.start < i2 and i1 < t.end]
        if not any(len(t.surface) >= 3 and t.pos == '名詞' and any('ぁ' <= c <= 'ゖ' for c in t.surface) and any('一' <= c <= '鿿' for c in t.surface)
                   and t.start < i2 and i1 < t.end and any('一' <= c <= '鿿' for c in line[max(t.start, i1):min(t.end, i2)])
                   for t in cover):
            return False
        return not oddness.is_odd_run(line, tk)
    except Exception:
        return False


def check(line, result, di=None):
    if not _on() or not isinstance(line, str) or not isinstance(result, dict):
        return result
    _DI[0] = di
    done = result.get('corrected')
    if not isinstance(done, str) or done == line:
        return result
    ops = [o for o in difflib.SequenceMatcher(None, line, done, autojunk=False).get_opcodes() if o[0] != 'equal']
    if len(ops) != 1:
        return result
    tag, i1, i2, j1, j2 = ops[0]
    old, new = line[i1:i2], done[j1:j2]
    if not old or not new:
        return result
    try:
        from morphology import tokenize
    except Exception:
        return result
    ro_all, rn_all = _readings(old, di), _readings(new, di)
    # 送り仮名の付く語（廻っ）は、直した後の行の解析の読みから、後ろの送り仮名の分を除いた読みも見る
    try:
        for t in tokenize(done):
            tail = t.end - j2
            if t.start == j1 and tail >= 0 and t.reading and t.surface[len(t.surface) - tail:] == t.reading[len(t.reading) - tail:]:
                rn_all.append(_hira_reading(t.reading[:len(t.reading) - tail]))
    except Exception:
        pass
    # 同じ読みの別の表記への直し（専制 → 先生 の同音の選び直し）は、字を抜く直しではない
    # （2026-11-25 補正担当、うに タイピング検査: 読みの候補の短い方が、字を抜いた形に見えて戻していた）
    if set(ro_all) & set(rn_all):
        return result
    # 同じ字数の読みで1字だけ違う組（ようせん → ゆうせん: 1字の打ち違い）が在れば、字を抜く直しではない。読みの候補の
    # 珍しい読み（優＝う）で字を抜いた形に見えていた（2026-12-01 うにの誤変換タブ）。CN_DROP_AMBIGUITY_SUBST=0 で前のまま
    if os.environ.get('CN_DROP_AMBIGUITY_SUBST') != '0' and any(
            len(ro) == len(rn) and sum(a != b for a, b in zip(ro, rn)) == 1 for ro in ro_all for rn in rn_all):
        return result
    pair = None
    for ro in ro_all:
        for rn in rn_all:
            if len(ro) == len(rn) + 1 and any(ro[:k] + ro[k + 1:] == rn for k in range(len(ro))):
                pair = (ro, rn)
                break
        if pair:
            break
    if pair is None:
        return result
    ro, rn = pair
    if _typed_clean(line, i1, i2):
        out = dict(result)
        out.update({'corrected': line, 'changed': False, 'spans': [], 'original_spans': [], 'details': [],
                    'odd_spans': [], 'odd_reasons': []})
        out.pop('unsure_spans', None)
        return out
    alts = {ro[:k] + ro[k + 1:] for k in range(len(ro))} - {rn}
    for alt in sorted(alts):
        if not alt:
            continue
        cand = line[:i1] + alt + line[i2:]
        try:
            toks = list(tokenize(cand))
        except Exception:
            continue
        if any(not getattr(t, 'has_reading', True) for t in toks):
            continue
        head = [t for t in toks if t.start == i1]
        if not head or head[0].pos not in ('動詞', '名詞', '形容詞'):
            continue
        if head[0].end < i1 + len(alt) or len(head[0].surface) < 2:
            continue
        if _odd_alt(toks, head[0]):
            continue
        if _splits_fixed_word(done, j1, toks, i1):
            continue
        if _frame_prefers_fix(done, cand, toks, head[0]):
            continue
        out = dict(result)
        out.update({'corrected': line, 'changed': False, 'spans': [], 'original_spans': [], 'details': [],
                    'odd_spans': [(i1, i2)], 'odd_reasons': [(i1, i2, REASON)]})
        out.pop('unsure_spans', None)
        return out
    return result


def correct_line(line, store=None, *args, **kwargs):
    result = _orig['correct_line'](line, store, *args, **kwargs)
    try:
        method = kwargs.get('input_method', args[2] if len(args) > 2 else 'kana')
        if method != 'kana':
            return result
        di = kwargs.get('dict_index', args[4] if len(args) > 4 else None)
        return check(line, result, di)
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
