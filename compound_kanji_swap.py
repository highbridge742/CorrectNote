# -*- coding: utf-8 -*-
"""複合語の中の1字の選び違いを直す段（compound_kanji_swap・2026-12-10 変換ミス担当 henkan_03）。

IME が複合語の読みを変換するとき、1字だけ同じ読みの別の字を選ぶことがある（みつもりしょ → 見積署・
たんとうしゃ → 担当社・ほうこくしょ → 奉告書）。行の中の漢字だけの2語の並び（名詞＋接尾の1字・珍しい頭の語＋語）が
1語として辞書（seed_japanese の狭い側）にも頻度の表にも無く、1字を同じ音読みの常用漢字に替えると、読みの同じ
辞書の1語（見積書・担当者・報告書）になる形が1つだけなら、その語に直す。2つ以上なら何もしない。

見ない所: 数・助数詞（1行目・一組）、接尾の 上・中・化 など副詞・サ変になる語（文法上・名詞化）、代名詞・
固有名詞、前が漢字や数字に続く並び、3語以上の並び。直す先は辞書の1語で、一般の文で身近（COMMON 以下）か、
頻度の表に無い複合語（見積書）。元の並びと読みが同じこと（解析の読みで確かめる）。

12-10 henkan_05: 漢字の2語の並びが語でない時、読みの同じ辞書の1語（seed_japanese の狭い側・固有名詞でない）が1つに
決まれば、その語に（_head_same）。(a) 名詞＋接尾の1字の頭の語を替える（浄化町 → 城下町・需要体 → 受容体）、(b) 1字の語＋
2字以上の語の並びで2字以上の語を残す形（刃医者 → 歯医者・府具合 → 不具合）。頭の語の読みの1打違いにも辞書の複合語が在れば
決めない（死因会: 委員会）。どの語にも付く 時・中・前・的 は見ない。前の段が並びの中だけを読みの違う語にした直し（斜陽車 →
使用者）より先に採る（打ち違い0の説明）。CN_COMPOUND_HEAD_SAME=0・CN_COMPOUND_WHOLE_SAME=0・CN_COMPOUND_HEAD_KEY_RIVAL=0・
CN_COMPOUND_OVER_KEY=0 でそれぞれ前のまま。
切り替え: CN_COMPOUND_KANJI_SWAP=0 で何もしない。ime_reconvert.repair_line の最後（ime_split_join の後）から呼ぶ。
"""
import os
from functools import lru_cache

COMMON = 480        # 直す先の語の身近さ（ime_reconvert._rank）。表に無い（800）複合語も辞書の1語なら採る
HEAD_COMMON = 650   # 名詞＋接尾の1字 の名詞の身近さ（見積 607）
RARE_HEAD = 600     # 頭の語の字を替えるのは、頭の語がこれ以上珍しい時（奉告）
_SKIP_SUB = ('数', '接尾:助数詞', '接尾:副詞可能', '接尾:サ変接続', '代名詞', '副詞可能', '接尾:形容動詞語幹',
             '接尾:人名', '接尾:地域', '固有名詞')


def _on():
    return os.environ.get('CN_COMPOUND_KANJI_SWAP') != '0'


def _R():
    import ime_reconvert
    return ime_reconvert


@lru_cache(maxsize=1)
def _rev():
    """音読み → 常用漢字の集まり。"""
    try:
        import kanji_onkun as K
        import kanji_doubt
        joyo = kanji_doubt.joyo_table()
        tab = K._load() or {}
    except Exception:
        return {}
    rev = {}
    for ch, rs in tab.items():
        if joyo and ch not in joyo:
            continue
        for r, k in rs.items():
            if k == 'on':
                rev.setdefault(r, set()).add(ch)
    return rev


@lru_cache(maxsize=4096)
def _on_readings(ch):
    try:
        import kanji_onkun as K
        return tuple(r for r in K.readings_of(ch) if K.kind_of(ch, r) == 'on')
    except Exception:
        return ()


@lru_cache(maxsize=8192)
def _reading(face):
    from morphology import tokenize
    return ''.join(_R()._hira(t.reading or '') for t in tokenize(face))


def _word(face):
    R = _R()
    try:
        import seed_japanese
        unit = seed_japanese.is_unit(face)
    except Exception:
        unit = None
    return R._rank(face) < 800 or R._dict_word(face) or unit is True


def _unit_target(face):
    R = _R()
    try:
        import seed_japanese
        ok = seed_japanese.is_common_unit(face)
    except Exception:
        return False
    return bool(ok) and (R._rank(face) <= COMMON or R._rank(face) >= 800)


def propose(text):
    """[(開始, 終了, 置く表記)]。"""
    if not _on() or not text or len(text) > 300:
        return []
    R = _R()
    from morphology import tokenize
    toks = list(tokenize(text))
    kan = lambda s: bool(s) and all(R._kanji(c) for c in s)
    out = []
    i = 0
    while i < len(toks):
        if not kan(toks[i].surface):
            i += 1
            continue
        j = i
        while j + 1 < len(toks) and toks[j + 1].start == toks[j].end and kan(toks[j + 1].surface):
            j += 1
        run = toks[i:j + 1]
        i = j + 1
        if len(run) != 2:
            continue
        s, e = run[0].start, run[-1].end
        face = text[s:e]
        if not (2 <= len(face) <= 4) or any((t.pos_sub or '').startswith(_SKIP_SUB) for t in run):
            continue
        if s > 0 and (text[s - 1].isdigit() or R._kanji(text[s - 1])):
            continue
        if _word(face):
            continue
        head, tail = run
        idxs = []
        if len(tail.surface) == 1 and len(head.surface) >= 2 and R._rank(head.surface) <= HEAD_COMMON:
            idxs.append(len(face) - 1)                        # 名詞＋接尾の1字（見積＋署）
        if len(head.surface) >= 2 and R._token_rarity(head, toks) >= RARE_HEAD and R._rank(tail.surface) <= 600:
            idxs += list(range(len(head.surface)))            # 珍しい頭の語（奉告＋書）
        if not idxs:
            continue
        rd = _reading(face)
        if not rd:
            continue
        cands = set()
        for k in idxs:
            ch = face[k]
            for r in _on_readings(ch):
                for y in _rev().get(r, ()):
                    if y == ch:
                        continue
                    f = face[:k] + y + face[k + 1:]
                    if _unit_target(f) and _reading(f) == rd:
                        cands.add(f)
        if len(cands) == 1:
            out.append((s, e, cands.pop()))
    if os.environ.get('CN_COMPOUND_HEAD_SAME') != '0':
        out = _merge(out, _head_same(text, toks))
    return out


def _head_same_mark(line, m):
    try:
        from morphology import tokenize
        return m in _head_same(line, list(tokenize(line)))
    except Exception:
        return False


def _merge(a, b):
    for m in b:
        if not any(x[0] < m[1] and m[0] < x[1] for x in a):
            a.append(m)
    return sorted(a)


def _target_ok(face):
    """置く先の複合語: 辞書（seed_japanese の狭い側）の1語で、解析が固有名詞（上下町）にしないもの。"""
    try:
        import seed_japanese
        if not seed_japanese.is_common_unit(face):
            return False
    except Exception:
        return False
    from morphology import tokenize
    ts = list(tokenize(face))
    return not any((t.pos_sub or '').startswith('固有名詞') for t in ts)


def _head_same(text, toks):
    """漢字の2語の並びが語でない時、読みの同じ辞書の1語（複合語）になる形が1つだけなら、その語に（2026-12-10 henkan_05）。
    (a) 名詞＋接尾の1字（浄化＋町・需要＋体）: 頭の語を同じ読みの別の語にする（城下町・受容体）。
    (b) 並び全体の読みの辞書の語のうち、字数が同じで同じ所の字を1つ以上残すもの（刃＋医者 → 歯医者・油＋身 → 脂身）。
    1打違いの読みにも辞書の複合語が在る（死因会 → 委員会）なら決めない。"""
    R = _R()
    kan = lambda s: bool(s) and all(R._kanji(c) for c in s)
    joyo = _joyo()
    out = []
    for k in range(len(toks) - 1):
        head, tail = toks[k], toks[k + 1]
        if head.end != tail.start or not kan(head.surface) or not kan(tail.surface):
            continue
        face = head.surface + tail.surface
        if not (2 <= len(face) <= 4):
            continue
        sub = tail.pos_sub or ''
        if sub.startswith(('接尾:副詞可能', '接尾:助数詞', '接尾:人名', '接尾:形容動詞語幹', '接尾:サ変接続', '副詞可能')):
            if not (sub.startswith('接尾:サ変接続') and len(head.surface) == 2):
                continue                               # どの語にも付く 時・中・前・的（移動時・操作中）は見ない
        if (k > 0 and toks[k - 1].end == head.start and any(R._kanji(c) or c.isdigit() for c in toks[k - 1].surface[-1:])) \
                or (k + 2 < len(toks) and toks[k + 2].start == tail.end and kan(toks[k + 2].surface[:1])):
            continue                                   # 3語以上の漢字の並びは見ない
        if any((t.pos_sub or '').startswith(('固有名詞', '数', '代名詞')) for t in (head, tail)):
            continue
        if _word(face):
            continue
        rd = R._hira(head.reading or '')
        rd_all = _reading(face)
        if not rd or not rd_all:
            continue
        cands = set()
        if len(head.surface) == 2 and len(tail.surface) == 1 and sub.startswith('接尾'):
            for f in R._dict_faces(rd, 24):
                if f == head.surface or len(f) != 2 or not kan(f) or (joyo and any(c not in joyo for c in f)):
                    continue
                if R._rank(f) >= 800 or _reading(f) != rd:
                    continue
                g = f + tail.surface
                if _target_ok(g) and _reading(g) == rd_all:
                    cands.add(g)
        # (b) は1字の語と2字以上の語の並び（刃＋医者）で、2字以上の語を残す形だけ（三化 → 酸化・並記 → 並木 のような
        # 1字どうしの並びは、珍しい複合語の字の読みが偶々合うだけのことが多い）
        one = [t for t in (head, tail) if len(t.surface) == 1]
        keep_tok = [t for t in (head, tail) if len(t.surface) >= 2]
        if os.environ.get('CN_COMPOUND_WHOLE_SAME') != '0' and len(one) == 1 and len(keep_tok) == 1:
            for f in R._dict_faces(rd_all, 24):
                if f == face or len(f) != len(face) or not kan(f) or (joyo and any(c not in joyo for c in f)):
                    continue
                kt = keep_tok[0]
                if f[kt.start - head.start:kt.end - head.start] != kt.surface:
                    continue                           # 2字以上の語は元のまま（配車・敗者 にしない）
                if _target_ok(f) and _reading(f) == rd_all:
                    cands.add(f)
        if len(cands) == 1 and not (os.environ.get('CN_COMPOUND_HEAD_KEY_RIVAL') != '0'
                                    and _key_rival(rd, tail.surface, face)):
            out.append((head.start, tail.end, cands.pop()))
    return out


@lru_cache(maxsize=2048)
def _key_rival(rd, tail, face):
    """頭の語の読み rd の1打違い（かな入力・ローマ字）の読みの語＋接尾の字が、辞書の複合語になるか（死因＋会: しいん の
    1打違い いいん → 委員会）。なれば同じ読みの語（試飲会）に決めない。"""
    R = _R()
    joyo = _joyo()
    vs = set()
    for im in ('kana', 'romaji'):
        try:
            vs.update(R._key_readings(rd, im))
        except Exception:
            pass
    for v in vs:
        for f in R._dict_faces(v, 24):
            if len(f) != 2 or not all(R._kanji(c) for c in f) or (joyo and any(c not in joyo for c in f)):
                continue
            g = f + tail
            if g != face and _target_ok(g):
                return g
    return None


@lru_cache(maxsize=1)
def _joyo():
    try:
        import kanji_doubt
        return frozenset(kanji_doubt.joyo_table())
    except Exception:
        return frozenset()


SUFFIX_RANK = 400   # 辞書の3字の漢語の終わりに付く字の多さの順位で、この内なら「よく付く接尾の字」


@lru_cache(maxsize=1)
def _suffix_ranks():
    """3字の漢字だけの辞書の語（seed_japanese の狭い側）の終わりの字の、語の数の多い順の順位。"""
    try:
        import seed_japanese
        seed_japanese._load()
        words = seed_japanese._NARROW or ()
    except Exception:
        return {}
    from collections import Counter
    R = _R()
    cnt = Counter(w[-1] for w in words if len(w) == 3 and all(R._kanji(c) for c in w))
    return {c: i for i, (c, _n) in enumerate(cnt.most_common())}


def _productive(ch):
    r = _suffix_ranks().get(ch)
    return r is not None and r < SUFFIX_RANK


def _both_productive(src, face):
    """書き換え src → face が、どちらも語の作りとして在りうる 語＋よく付く接尾の字 の並びどうしの取り替えか
    （利用量/利用料・参加社/参加者・出版者/出版社: 接尾の字どうし、清算書/精算書・配布先/配付先: 身近な語の頭どうし＋同じ接尾）。
    辞書に1語として無いことは誤りの証拠にならないので、こうした取り替えは書き換えずに紫まで（2026-12-11 レビュー）。
    CN_COMPOUND_SUFFIX_BOTH=0 で前のまま。"""
    if os.environ.get('CN_COMPOUND_SUFFIX_BOTH') == '0' or len(src) != len(face) or len(src) < 3:
        return False
    if src[:-1] == face[:-1] and src[-1] != face[-1]:
        return _productive(src[-1]) and _productive(face[-1])
    if src[-1] == face[-1] and src[:-1] != face[:-1] and len(src) - 1 >= 2:
        # 頭の語どうしが字を1つ以上同じ所に持つ同じ読みの語（清算/精算・配布/配付: 意味も近い）の時だけ。
        # 字を共有しない語（需要/受容・斜陽/社用）は、語の作りとして在りうる取り替えとは見ない
        if not any(a == b for a, b in zip(src[:-1], face[:-1])):
            return False
        return _productive(src[-1]) and _R()._rank(src[:-1]) <= HEAD_COMMON
    return False


@lru_cache(maxsize=4096)
def _classes(word):
    """語の意味の分類（分類語彙表）の中項目（1.20 人間 など）。表に無い表記（方々・皆さま）は 々 を開いた形・同じ読みの見出しで引く。"""
    try:
        import semantic_class as SC
    except Exception:
        return frozenset()
    got = set(SC.codes(word))
    if not got and '々' in word:
        w = ''.join(word[k - 1] if c == '々' and k else c for k, c in enumerate(word))
        got |= set(SC.codes(w))
    if not got:
        rd = _reading(word)
        for w in (SC.words_read(rd) if rd else ()):
            got |= set(SC.codes(w))
    return frozenset(c[:4] for c in got)


def _context_classes(line, s, e):
    """並び line[s:e] と の でつながる名詞（参加社の皆さま の 皆さま・会場の参加社 の 会場）の意味の分類の中項目。"""
    from morphology import tokenize
    toks = list(tokenize(line))
    out = set()
    for k, t in enumerate(toks):
        if t.start == e and t.surface == 'の' and k + 1 < len(toks) and toks[k + 1].pos == '名詞':
            out |= _classes(toks[k + 1].surface)
        if t.end == s and t.surface == 'の' and k > 0 and toks[k - 1].pos == '名詞' and toks[k - 1].end == t.start:
            out |= _classes(toks[k - 1].surface)
    return out


def _context_prefers(line, s, e, face):
    """周りの語の分類が、直し先（語と置く接尾の字）とだけ共通の中項目を持つか（参加者・者 と 皆さま が 1.20 人間）。"""
    src = line[s:e]
    ctx = _context_classes(line, s, e)
    if not ctx:
        return False
    if src[:-1] == face[:-1]:
        t_cls = _classes(face) | _classes(face[-1])
        o_cls = _classes(src) | _classes(src[-1])
    else:
        t_cls = _classes(face) | _classes(face[:-1])
        o_cls = _classes(src) | _classes(src[:-1])
    return bool(ctx & t_cls) and not (ctx & o_cls)


def repair_line(line, result, decided=()):
    """前の段が行を書き換えていない時だけ見る（位置は line のまま）。直した所に掛かる紫は外す。"""
    if not _on() or not isinstance(result, dict):
        return result
    import difflib
    done = result.get('corrected') or line
    if done != line:
        # 前の段が並びの中だけを読みの違う語に替えた所（斜陽車 → 使用者・刃医者 → 会社: 1打の打ち違いと見た直し）は、
        # 同じ読みの辞書の1語（社用車・歯医者）が1つに決まるなら、そちらを採る（打ち違い0の説明を先に）。
        # CN_COMPOUND_OVER_KEY=0 で前のまま
        if os.environ.get('CN_COMPOUND_OVER_KEY') == '0':
            return result
        try:
            marks = [m for m in propose(line) if len(m) == 3 and _head_same_mark(line, m)]
        except Exception:
            return result
        ops = [o for o in difflib.SequenceMatcher(None, line, done, autojunk=False).get_opcodes() if o[0] != 'equal']
        if not marks or not ops or not all(any(s <= o[1] and o[2] <= e for s, e, _f in marks) for o in ops):
            return result
        marks = [m for m in marks if any(m[0] <= o[1] and o[2] <= m[1] for o in ops)]
        if os.environ.get('CN_COMPOUND_OVER_KEY_KEEP') != '0':
            # 決めた所に掛かる当たりは、前の直しを戻す前に外す。全部外れたら前の直しのまま
            # （戻した行に前の直しの spans・changed が古いまま残らないように。2026-12-11 レビュー）。CN_COMPOUND_OVER_KEY_KEEP=0 で前のまま
            marks = [m for m in marks if not any(a < m[1] and m[0] < b for a, b in (tuple(x[:2]) for x in decided or ()))]
            if not marks or not all(any(s <= o[1] and o[2] <= e for s, e, _f in marks) for o in ops):
                return result
        result = dict(result, corrected=line, details=[d for d in (result.get('details') or ())
                                                       if not (isinstance(d, (list, tuple)) and d and d[0] in line
                                                               and any(line.find(d[0]) < e and s < line.find(d[0]) + len(d[0])
                                                                       for s, e, _f in marks))])
    else:
        try:
            marks = propose(line)
        except Exception:
            return result
    marks = [m for m in marks if not any(a < m[1] and m[0] < b for a, b in (tuple(x[:2]) for x in decided or ()))]
    # 前の段が読みの違う語に書き換えた所（斜陽車 → 使用者）は、同じ読みの語の方がまし（OVER_KEY）なのでここでは見ない
    both = [m for m in marks if done == line and _both_productive(line[m[0]:m[1]], m[2])]
    if both:
        # どちらも語の作りとして成り立つ取り替え（参加社の一覧／参加者の一覧）は、直さず紫も付けない。周りの語の意味の分類が
        # 直し先（者＝人）とだけ結びつく時（参加社の皆さま: 皆さま＝人）だけ直す（2026-12-11 うに「参考文献の語の分類から共通点を
        # 結び、補正を導く」）。CN_COMPOUND_SUFFIX_CONTEXT=0 で紫まで（12-11 の最初の直し）
        if os.environ.get('CN_COMPOUND_SUFFIX_CONTEXT') != '0':
            marks = [m for m in marks if m not in both or _context_prefers(line, m[0], m[1], m[2])]
        else:
            marks = [m for m in marks if m not in both]
            if not marks:
                odd = set(tuple(x[:2]) for x in (result.get('odd_spans') or ()))
                reasons = list(result.get('odd_reasons') or ())
                for s, e, face in both:
                    if any(a < e and s < b for a, b in odd):
                        continue
                    odd.add((s, e))
                    reasons.append((s, e, f'「{line[s:e]}」は辞書に1語として無い並びです。同じ読みの「{face}」かもしれません'))
                return dict(result, odd_spans=sorted(odd), odd_reasons=reasons)
    if not marks:
        return result
    new = line
    details = []
    for s, e, face in sorted(marks, key=lambda m: -m[0]):
        new = new[:s] + face + new[e:]
        details.append([line[s:e], face, '複合語の字の選び違い'])
    out = dict(result)
    hit = lambda x: any(x[0] < e and s < x[1] for s, e, _f in marks)
    for key in ('odd_spans', 'unsure_spans'):
        if out.get(key):
            out[key] = [x for x in out[key] if not hit(x)]
    if out.get('odd_reasons'):
        out['odd_reasons'] = [r for r in out['odd_reasons'] if not hit(r)]
    ops = [o for o in difflib.SequenceMatcher(None, line, new, autojunk=False).get_opcodes() if o[0] != 'equal']
    out.update({'corrected': new, 'changed': True,
                'details': list(result.get('details') or []) + details[::-1],
                'spans': [[o[3], o[4]] for o in ops], 'original_spans': [[o[1], o[2]] for o in ops]})
    return out
