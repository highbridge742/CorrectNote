# -*- coding: utf-8 -*-
"""かなだけの行の和語の動詞を漢字に置く段（うに 2026-11-09 06:30Z 決め事カード「動詞は漢字」）。

11-01 の決まり（和語はかなのまま）を動詞についてだけ変える。和語の名詞・形容詞・ひらがなで書くのが普通の語
（いる・ある・する・なる・できる・いたす・くださる・いただく・もらう・くれる・あげる・おく・しまう・みる の補助の使い方）は
かなのまま。表記は、同じ読みの動詞の表記のうち、前の 名詞＋を/に/が の組が例文（tatoeba_pairs）に在るものが1つ
ならそれ、組が無ければ一般の文でいちばんよく使う表記が次の表記より GAP 以上よく使われるときだけ（はなす →
話す・離す・放す は決まらない＝かなのまま）。切り替え CN_WAGO_VERB_KANJI=0 で前のまま（何もしない）。
"""
import os


def _kk_rule(rid):
    """ひらがなのまま通す一覧の決まりの向き（kana_keep_list・2026-11-14）。読めなければ True（今までどおり）"""
    try:
        import kana_keep_list
        return kana_keep_list.rule_on(rid)
    except Exception:
        return True

GAP = 80
DOMINANT = 5
COMMON = 470
_KANA_VERBS = {'ある', 'いる', 'する', 'なる', 'できる', 'いたす', 'くださる', 'もらう', 'くれる', 'あげる', 'おく',
               'しまう', 'みる', 'いう', 'やる', 'おる', 'ござる', 'いらっしゃる', 'おっしゃる', 'なさる', 'まいる',
               'いただく', 'さしあげる', 'もうす', 'おいでになる'}
# 本動詞としても かなで書くのが普通の動詞（有る・居る・成る）。_KANA_VERBS には補助の使い方だけ かなの動詞（置く・見る）も入る
_KANA_MAIN_VERBS = frozenset(('ある', 'いる', 'する', 'なる', 'できる', 'おる', 'ござる'))
_AUX_BEFORE = ('て', 'で')
_VERB_ONLY_NEXT = ('まし', 'ます', 'ませ', 'ましょ', 'て', 'た', 'たい')


def _hira(s):
    return bool(s) and all('ぁ' <= c <= 'ゖ' for c in s)


def kana_only(line):
    body = [c for c in line if not c.isspace()]
    return bool(body) and all('ぁ' <= c <= 'ゖ' or c in 'ー、。，．！？!?「」『』（）()…・〜' for c in body) \
        and any('ぁ' <= c <= 'ゖ' for c in body)


def _kanji(c):
    return '一' <= c <= '鿿' or c == '々'


def _verb_faces(rd):
    import reading_lattice as lat
    lat.load()
    out = []
    for s, _l, _r, _c, pos in lat._table.get(rd, ()):
        if pos == '動詞' and any(_kanji(c) for c in s) and s not in out:
            out.append(s)
    try:
        import last_keystroke as LK
        from morphology import tokenize
        for f in LK._kanji_choices(rd, None, None) or ():
            if f in out or not any(_kanji(c) for c in f):
                continue
            t = list(tokenize(f))
            if len(t) == 1 and t[0].pos == '動詞':
                out.append(f)
    except Exception:
        pass
    return out


def _base(face):
    try:
        from morphology import tokenize
        t = list(tokenize(face))
        return t[0].base_form if len(t) == 1 and t[0].pos == '動詞' else None
    except Exception:
        return None


NOUN_RIVAL = 450   # 同じ読み（前後の字を足した読みも）に、これ以下の順位の漢字の名詞があれば動詞と決めない


def noun_rival(run, s, e, verb_rank=NOUN_RIVAL):
    """run の s:e（動詞と読んだ所）が、そのまま・前後に2字まで足した読みで、身近な漢字の名詞（いえ → 家・
    くる＋ま → 車）にも、置く動詞の表記より身近な名詞として読めるか。格子の切り方の迷いなので動詞と決めない。"""
    import reading_lattice as lat
    import ime_reconvert as R
    lat.load()
    for a in range(max(0, s - 2), s + 1):
        for b in range(e, min(len(run), e + 2) + 1):
            for f, _l, _r, _c, pos in lat._table.get(run[a:b], ()):
                if pos == '名詞' and any(_kanji(c) for c in f) and R._rank(f) < min(verb_rank, NOUN_RIVAL):
                    return True
    return False


_LAST_BY_FRAME = [False]



def choose(rd, prev_noun=None, prev_particle=None, no_object=False, base_rank=False):
    """表記を1つ選ぶ（決まらなければ None）。前の 名詞＋助詞 の組で決めたときは _LAST_BY_FRAME[0] が True。"""
    import ime_reconvert as R
    _LAST_BY_FRAME[0] = False
    faces = _verb_faces(rd)
    if not faces:
        return None
    if prev_noun and prev_particle:
        try:
            import pair_choice
            tab = pair_choice._table()
            if tab:
                pairs = tab[0]
                cnt = sorted(((pairs.get('\t'.join((prev_particle, prev_noun, _base(f) or '')), 0), f) for f in faces),
                             reverse=True)
                cnt = [c for c in cnt if c[0] > 0]
                # 組が例文に在る表記が1つか、いちばん多い表記が次の DOMINANT 倍以上なら、それに決める（本を読む 509・選ぶ 8）
                if cnt and (len(cnt) == 1 or cnt[0][0] >= DOMINANT * cnt[1][0]):
                    _LAST_BY_FRAME[0] = True
                    return cnt[0][1]
                if len(cnt) > 1:
                    return None
        except Exception:
            pass
    # 表記の候補の漢字が意味で分かれ（止める・辞める）、例文の組で かな の基本形（やめる 489）が漢字の表記の合計
    # （284）以上なら、かなで書くのが普通の語。どの漢字にも決めない（もうやめてもいい → 辞めても にしていた・
    # 2026-11-20 補正担当・例文の正しい文）。CN_WAGO_VERB_KANA_USUAL=0 で前のまま
    if os.environ.get('CN_WAGO_VERB_KANA_USUAL') != '0':
        try:
            tot = _base_totals()
            kb = {_base(f) or _base_masu(f) or '' for f in faces} - {''}
            used = [b for b in kb if tot.get(b, 0) > 0]
            hb = {_hira_base(b, f) for f in faces for b in [_base(f) or _base_masu(f) or ''] if b} - {''}
            cs = sorted((tot.get(b, 0) for b in used), reverse=True)
            # 意味で分かれる: 2番目の表記も漢字の表記の合計の SPLIT_SHARE 以上（分かる 559・解る 12 は分かれない）
            if (len(cs) >= 2 and cs[1] >= SPLIT_SHARE * sum(cs) and hb
                    and max(tot.get(h, 0) for h in hb) >= sum(cs)):
                return None
        except Exception:
            pass
    rank = R._rank
    if base_rank:
        # 活用した形（出そ 536）は、基本形の順位（出す 403）でも見る（かなに戻した所の動詞・2026-11-29）
        def rank(f, _r=R._rank):
            b = _base(f)
            return min(_r(f), _r(b)) if b else _r(f)
    ranked = sorted(faces, key=rank)
    best = rank(ranked[0])
    if best > COMMON:
        return None
    if len(ranked) > 1 and rank(ranked[1]) < best + GAP:
        # 一般の順位で差が小さいとき（うち → 打ち 463・撃ち 518）は、例文の組の数を表記の基本形ごとに足して比べる
        # （打つ 102・撃つ 18）。いちばん多いのが次の DOMINANT 倍以上で、TOTAL_MIN 以上あれば決める
        if os.environ.get('CN_WAGO_VERB_TOTALS') == '0':
            return None
        tot = _base_totals()
        if no_object and os.environ.get('CN_WAGO_VERB_INTRANSITIVE') != '0':
            # 行の中で を の付く語が前に無い動詞（あけまして）は、目的語を取らない使い方。例文の組の数で、を の組が半分に
            # 満たない表記（明ける: が の組だけ）が1つだけなら、それに決める（開ける は を の組がほとんど。2026-11-17 うに:
            # あけましておめでとう → 開けまして）。CN_WAGO_VERB_INTRANSITIVE=0 で前のまま
            intr = [f for f in faces if _intransitive(_base(f) or _base_masu(f) or '')]
            if len(intr) == 1 and R._rank(intr[0]) <= COMMON + GAP:
                return intr[0]
            if intr:
                return None
        cnt = sorted(((tot.get(_base(f) or '', 0), f) for f in faces), reverse=True)
        if cnt and cnt[0][0] >= TOTAL_MIN and (len(cnt) == 1 or cnt[0][0] >= DOMINANT * max(cnt[1][0], 1)):
            if R._rank(cnt[0][1]) <= COMMON:
                return cnt[0][1]
        return None
    return ranked[0]


def _hira_base(base, face):
    """漢字の基本形（辞める）の かな の基本形（やめる）。読みは表記の読みの漢字の所を当てる。"""
    try:
        from morphology import dictionary_inflections
        for r in dictionary_inflections(base) or ():
            if str(r[0]).startswith('動詞') and len(r) > 3 and r[2] == base and r[3] not in ('*', ''):
                stem = r[3]
                tail = ''.join(c for c in base if '\u3041' <= c <= '\u3096')
                return stem + tail if not stem.endswith(tail) else stem
    except Exception:
        pass
    return ''


SPLIT_SHARE = 0.25
TOTAL_MIN = 20
INTR_MIN = 5
_TOTALS = []
_PARTS = []


def _base_masu(face):
    """連用形だけでは名詞と読まれる表記（明け）の動詞の基本形を、ます を付けて引く。"""
    try:
        from morphology import tokenize
        t = list(tokenize(face + 'ます'))
        return t[0].base_form if len(t) == 2 and t[0].pos == '動詞' and t[0].surface == face else None
    except Exception:
        return None


def _intransitive(base):
    """例文の組で、その動詞の組が INTR_MIN 以上あり、を の組が半分に満たないか（明ける: が 16）。"""
    if not _PARTS:
        out = {}
        try:
            import pair_choice
            tab = pair_choice._table()
            for k, v in (tab[0] if tab else {}).items():
                parts = k.split('\t')
                if len(parts) == 3:
                    d = out.setdefault(parts[2], [0, 0])
                    d[0] += v
                    if parts[0] == 'を':
                        d[1] += v
        except Exception:
            pass
        _PARTS.append(out)
    n, wo = _PARTS[0].get(base, (0, 0))
    return n >= INTR_MIN and wo * 2 < n


def _base_totals():
    """例文の 助詞＋名詞＋動詞 の組の数を、動詞の基本形ごとに足したもの。"""
    if _TOTALS:
        return _TOTALS[0]
    out = {}
    try:
        import pair_choice
        tab = pair_choice._table()
        for k, v in (tab[0] if tab else {}).items():
            parts = k.split('\t')
            if len(parts) == 3:
                out[parts[2]] = out.get(parts[2], 0) + v
    except Exception:
        pass
    _TOTALS.append(out)
    return out


_CASE_NEXT = ('で', 'の', 'を', 'が', 'は', 'に', 'も', 'と')


def _noun_renyou(run):
    """並びの頭が かなの名詞＋動詞の連用形＋助詞（かな｜うち｜での）なら、連用形の名詞化（かな打ち）として
    (開始, 終了, 表記) を返す。格子は連用形の名詞化を持たないので 金内・蚊な に読む。連用形の読みがそれだけで
    ふつうの名詞（かき → 柿）なら名詞と読めるので見ない（非自立の名詞 うち・ところ は前の名詞の後ろには来ない）。"""
    import reading_lattice as lat
    from morphology import tokenize
    for s in range(2, len(run) - 2):
        try:
            left = list(lat.best(run[:s]).words)
        except Exception:
            continue
        if len(left) != 1 or left[0][2] != '名詞':
            continue
        # 前の名詞は ふつうの名詞だけ（全部・今日・みんな の後ろの うち は 家・内）
        lt = list(tokenize(left[0][0]))
        if len(lt) != 1 or (lt[0].pos_sub or '') not in ('一般', 'サ変接続'):
            continue
        for e in range(s + 2, min(len(run), s + 4)):
            rd = run[s:e]
            if run[e] not in _CASE_NEXT or rd[-1] not in 'いきしちにひみりぎじびぴえけせてねへめれげぜでべぺ':
                continue
            tt = list(tokenize(rd))
            if len(tt) == 1 and tt[0].pos == '名詞' and not (tt[0].pos_sub or '').startswith('非自立'):
                continue
            pick = choose(rd)
            if not pick or not any(_kanji(c) for c in pick):
                continue
            b = _base(pick)
            if not b or b in _KANA_VERBS:
                continue
            # 音便の形（泣い・買っ・読ん）は連用形の名詞化にならない（泣き・買い・読み）。CN_WAGO_VERB_ONBIN=0 で前のまま
            if (os.environ.get('CN_WAGO_VERB_ONBIN') != '0'
                    and (pick[-1] in 'っん' or (pick[-1] == 'い' and b[-1] in 'くぐ'))):
                continue
            return (s, e, pick)
    return None


def _odd_parse(words):
    """格子の読みが文として当てにならない並びか: フィラー（おもしれえ の え）・動詞の後ろの1字の動詞（埋め｜得）。"""
    for k, w in enumerate(words):
        face, rd, pos = w[0], w[1], w[2]
        if pos == 'フィラー':
            return True
        if pos == '動詞' and len(rd) == 1 and k > 0 and words[k - 1][2] == '動詞':
            return True
    return False


def _in_reverted(s, e, same, reverted):
    """s:e が かなに戻した所に掛かり、戻した所と元のままの所をつないだ中に収まるか"""
    if not any(a < e and s < b for a, b in reverted):
        return False
    cover = sorted(list(same) + list(reverted))
    pos = s
    for a, b in cover:
        if a <= pos < b:
            pos = b
            if pos >= e:
                return True
    return pos >= e


_ONBIN_OK = {('い', 'て'): 'く', ('い', 'た'): 'く', ('い', 'で'): 'ぐ', ('い', 'だ'): 'ぐ'}


def _onbin_mismatch(pick, nxt):
    """選んだ表記が五段の音便の形（泣い・買っ・読ん）で、すぐ後ろの て/で・た/だ と動詞の行が合わないか（泣い＋で は
    泣いて の形にならない。い＋で は ぐ の動詞だけ・ん は で/だ だけ・っ は て/た だけ）。合わない表記は置かない
    （2026-12-10 正しい文の紫の担当、作ったかなだけの正しい文 はしらないでね → はしら泣いでね）。
    CN_WAGO_VERB_ONBIN=0 で前のまま"""
    if os.environ.get('CN_WAGO_VERB_ONBIN') == '0' or not pick or nxt not in ('て', 'で', 'た', 'だ'):
        return False
    try:
        b = _base(pick) or ''
    except Exception:
        return False
    if not b or b[-1] not in 'うくぐすつぬぶむる':
        return False
    tail = pick[-1]
    if tail == 'い' and b[-1] in 'くぐ' and not (b in ('行く', 'いく')):
        return _ONBIN_OK.get((tail, nxt)) != b[-1]
    if tail == 'ん' and b[-1] in 'ぬぶむ':
        return nxt not in ('で', 'だ')
    if tail == 'っ' and b[-1] in 'うつる':
        return nxt not in ('て', 'た')
    return False


def repair_line(line, result):
    if (os.environ.get('CN_WAGO_VERB_KANJI') == '0' or not isinstance(result, dict)
            or not _kk_rule('wago_verb_kanji')):
        return result
    done = result.get('corrected') or line
    import reading_lattice as lat
    import difflib
    ops0 = difflib.SequenceMatcher(None, line, done, autojunk=False).get_opcodes()
    # 元の行と同じ字の所（直しの入っていない所）だけを見る
    same = [(o[3], o[4]) for o in ops0 if o[0] == 'equal']
    # 漢字の混じる行では、変換の打ち違いを補正がかなに戻した所（だ素佐生 → だそう）だけを見る。打った人は そこを
    # 変換していたので、戻したかなの中の和語の動詞は漢字にする（2026-11-29 補正担当・タイピング検査）。
    # 動詞は戻した所に掛かり、戻した所と元のままの所の中に収まるものだけ。CN_WAGO_VERB_REVERTED=0 で前のまま
    reverted = None
    if not kana_only(line):
        if os.environ.get('CN_WAGO_VERB_REVERTED') == '0':
            return result
        reverted = [(o[3], o[4]) for o in ops0 if o[0] == 'replace' and any(_kanji(c) for c in line[o[1]:o[2]])
                    and _hira(done[o[3]:o[4]])]
        if not reverted:
            return result
    new = done
    reps = []
    i = 0
    while i < len(done):
        if not ('ぁ' <= done[i] <= 'ゖ'):
            i += 1
            continue
        j = i
        while j < len(done) and 'ぁ' <= done[j] <= 'ゖ':
            j += 1
        run = done[i:j]
        # くだけた形の形容詞（おもしれえ）は元の形容詞（おもしろい）に戻して読む。字の数は同じなので位置はずれない
        adj = []
        try:
            import colloquial_adj
            run, adj = colloquial_adj.normalize(run)
        except Exception:
            adj = []
        try:
            r = lat.best(run)
            words = list(r.words) if r else []
        except Exception:
            words = []
        at = i
        prev = []
        # 解析（morphology）で並びの中の語の頭になる位置。格子の動詞がそこから始まらない（かんが｜える: 解析は かんがえる で
        # 1語）なら、語の途中を切った読みなので置かない（2026-11-09 うに「かんがえる が補正される」→ かんが得る）。
        # CN_WAGO_VERB_TOKEN_EDGE=0 で前のまま
        heads = None
        if os.environ.get('CN_WAGO_VERB_TOKEN_EDGE') != '0':
            try:
                from morphology import tokenize as _tok
                heads = {i + t.start for t in _tok(run)}
            except Exception:
                heads = None
        if os.environ.get('CN_WAGO_VERB_ODD_PARSE') != '0' and _odd_parse(words):
            words = []   # くだけた言い方（おもしれえ → 苧/も/知れ/え）は格子の読みが当てにならないので置かない
        for k, w in enumerate(words):
            face, rd, pos = w[0], w[1], w[2]
            s, e = at, at + len(rd)
            at = e
            # を の後ろで文が終わる所の名詞（てがみをかく。の かく → 核）は、述語の無い文になる。読みが動詞の終止形の形で、
            # 前の 名詞＋を の組が動詞の表記を決めるときだけ動詞として見る（手紙を書く）。CN_WAGO_VERB_END_NOUN=0 で前のまま
            end_noun = (pos == '名詞' and k == len(words) - 1 and prev and prev[-1][2] == '助詞' and prev[-1][1] == 'を'
                        and (j == len(done) or done[j] in '。．.!！?？、') and rd[-1] in 'うくぐすつぬぶむる'
                        and os.environ.get('CN_WAGO_VERB_END_NOUN') != '0')
            if end_noun:
                pos = '動詞'
            if reverted is not None and not _in_reverted(s, e, same, reverted):
                prev.append((face, rd, pos, s, e))
                continue
            if pos != '動詞' or len(rd) < 2 or (reverted is None and not any(a <= s and e <= b for a, b in same)) \
                    or (heads is not None and s not in heads) \
                    or any(a < e - i and s - i < b for a, b, _w in adj):
                prev.append((face, rd, pos, s, e))
                continue
            before = prev[-1] if prev else None
            # て/で の後ろの動詞は補助の使い方（よんでいる）。ただし で の前が名詞なら格助詞（いえでまつ）
            aux_te = before and before[2] in ('助詞',) and before[1] in _AUX_BEFORE
            if aux_te and before[1] == 'で' and len(prev) >= 2 and prev[-2][2] == '名詞' \
                    and os.environ.get('CN_WAGO_VERB_DE_CASE') != '0':
                aux_te = False
            if aux_te:
                prev.append((face, rd, pos, s, e))
                continue
            bf = _base(face) if any(_kanji(c) for c in face) else None
            if bf is None:
                try:
                    from morphology import tokenize
                    tt = list(tokenize(rd))
                    bf = tt[0].base_form if len(tt) == 1 and tt[0].pos == '動詞' else None
                except Exception:
                    bf = None
            hb = None
            for f in _verb_faces(rd):
                hb = hb or _base(f)
            kb = None
            try:
                from morphology import tokenize
                tt = list(tokenize(rd + 'ます')) if not rd.endswith(('る', 'う', 'く', 'す', 'つ', 'ぬ', 'ぶ', 'む', 'ぐ')) else list(tokenize(rd))
                kb = tt[0].base_form if tt and tt[0].pos == '動詞' else None
            except Exception:
                pass
            if kb in _KANA_VERBS:
                prev.append((face, rd, pos, s, e))
                continue
            pn = pp = None
            if before and before[2] == '助詞' and before[1] in ('を', 'に', 'が') and len(prev) >= 2:
                pn, pp = prev[-2][0], before[1]
                # 前の名詞はもう置いた行の表記（手紙）で引く
                got = done[prev[-2][3]:prev[-2][4]]
                pn = got if any(_kanji(c) for c in got) else pn
            # 助詞が並びの頭で、すぐ前が漢字の名詞（本｜をよんで）なら、その名詞で組を引く
            if before and before[2] == '助詞' and before[1] in ('を', 'に', 'が') and len(prev) == 1 and i > 0 \
                    and _kanji(done[i - 1]):
                try:
                    from morphology import tokenize
                    tk = [t for t in tokenize(done[:i]) if t.end == i and t.pos == '名詞']
                    if tk:
                        pn, pp = tk[-1].surface, before[1]
                except Exception:
                    pass
            no_obj = not any(x[2] == '助詞' and x[1] == 'を' for x in prev) and not (i > 0 and done[:i].rstrip().endswith('を'))
            # 動詞（＋た・ない などの助動詞）がすぐ後ろの名詞に掛かる形（かった｜本）は、その名詞が目的語になれる
            # （本を買った）ので、目的語を取らない使い方とは決めない（2026-11-30 補正担当・作った正しい文
            # きのうかったほんを → 勝った本 にしていた）。CN_WAGO_VERB_RELCLAUSE=0 で前のまま
            if no_obj and os.environ.get('CN_WAGO_VERB_RELCLAUSE') != '0':
                kk = k + 1
                while kk < len(words) and words[kk][2] == '助動詞':
                    kk += 1
                noun_next = (kk < len(words) and words[kk][2] == '名詞') or (
                    kk == len(words) and j < len(done) and _kanji(done[j]))
                if kk > k + 1 and noun_next and words[kk - 1][1] in ('た', 'だ', 'ない', 'ぬ'):
                    no_obj = False
            # 動詞のすぐ前が助詞を挟まない名詞（おみやげ｜かって）なら、を・が の抜けた話し言葉で、目的語が無いとは
            # 決めない（2026-12-10 正しい文の紫の担当、作ったかなだけの正しい文 おみやげかってきたよ → 勝って）。
            # CN_WAGO_VERB_BARE_NOUN=0 で前のまま
            if (no_obj and before is not None and before[2] == '名詞' and before[4] == s
                    and os.environ.get('CN_WAGO_VERB_BARE_NOUN') != '0'):
                no_obj = False
            pick = choose(rd, pn, pp, no_object=no_obj,
                          base_rank=reverted is not None and os.environ.get('CN_WAGO_VERB_REVERTED_BASE') != '0')
            if end_noun and not _LAST_BY_FRAME[0]:
                pick = None
            # かなに戻した所では、前に 名詞＋を/に があるのに例文の組で決まらない表記は置かない（後ろの組の守り
            # _frame_guard が行ごと元に戻して、打ち違いの漢字が残る: コートを｜だそう）
            if (reverted is not None and before and before[2] == '助詞' and before[1] in ('を', 'に')
                    and not _LAST_BY_FRAME[0]):
                pick = None
            # 組（手紙を書く）で決めた表記は、同じ読みの名詞（下記）より確か。名詞との比べは組の無い時だけ
            # すぐ後ろが動詞にしか付かない語（まし・ませ・て・た）なら名詞とは読めないので、名詞との比べはしない
            nxt = words[k + 1] if k + 1 < len(words) else None
            verb_only_next = (nxt is not None and nxt[2] in ('助動詞', '助詞') and nxt[1] in _VERB_ONLY_NEXT
                              and os.environ.get('CN_WAGO_VERB_NEXT') != '0')
            if pick and not _LAST_BY_FRAME[0] and not verb_only_next and os.environ.get('CN_WAGO_VERB_NOUN_RIVAL') != '0':
                import ime_reconvert as _R
                if noun_rival(run, s - i, e - i, _R._rank(pick)):
                    pick = None
            if pick and _onbin_mismatch(pick, done[e:e + 1]):
                pick = None
            # 選んだ表記の基本形が かなで書く動詞（有る＝ある・成る＝なる）なら置かない。格子の切り方（あれ｜ばいく）で
            # かなの動詞の読みが別の動詞（荒れる）に読まれても、表記の候補の先頭が かなで書く動詞になる（2026-12-10 正しい文の
            # 紫の担当、作った正しい文 きかいがあればいく → 有れば）。CN_WAGO_VERB_PICK_KANA_BASE=0 で前のまま
            if pick and os.environ.get('CN_WAGO_VERB_PICK_KANA_BASE') != '0':
                try:
                    _pb = _base(pick)
                    if _pb and _hira_base(_pb, pick) in _KANA_MAIN_VERBS:
                        pick = None
                except Exception:
                    pass
            if pick and pick != rd:
                reps.append((s, e, pick))
            prev.append((face, rd, pos, s, e))
        if reverted is None and not any(i <= a < j for a, _b, _f in reps) and os.environ.get('CN_WAGO_VERB_COMPOUND') != '0':
            got = _noun_renyou(run)
            if got and any(a <= i + got[0] and i + got[1] <= b for a, b in same):
                reps.append((i + got[0], i + got[1], got[2]))
        i = j
    if not reps:
        return result
    for s, e, f in sorted(reps, reverse=True):
        new = new[:s] + f + new[e:]
    out = dict(result)
    ops = [o for o in difflib.SequenceMatcher(None, line, new, autojunk=False).get_opcodes() if o[0] != 'equal']
    out.update({'corrected': new, 'changed': bool(ops), 'spans': [[o[3], o[4]] for o in ops],
                'original_spans': [[o[1], o[2]] for o in ops],
                'details': list(result.get('details') or []) + [[done[s:e], f, '和語の動詞を漢字に'] for s, e, f in reps]})
    return out
