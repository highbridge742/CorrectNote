# -*- coding: utf-8 -*-
"""区切り違いの変換を打った読みの語に戻す段（ime_split_join・2026-12-10 変換ミス担当 henkan_02）。

IME が語の途中で区切って別々に変換すると、読みは正しいまま字が崩れる（へんかん → 変｜か｜ン、いち → い｜血、
おなまえ → お｜奈前）。打った記録（ime_reconvert.typed_reverse の 'typed' の単位）が在る行で、
切れ端（1字の漢字・片仮名の語か珍しい語）を含む2〜4単位の窓の読みを、読みの格子（reading_lattice）の切り方と
辞書の表記で変換し直し、次のどれも満たす形が1つに決まるときだけ置く。

- 新しい語のどれかが、打った単位の切れ目をまたいで1語になる（区切り違いの形。読みの同じ別の漢字への置き換えは
  同音異義語の段の受け持ちで、ここでは見ない）
- 打った単位とちょうど同じ所の語は元の表記のまま（件 → 県 にしない）。単位の途中で切るのは、その単位が切れ端の時だけ
- 新しい漢字・片仮名の語はどれも打った漢字・片仮名に掛かる（かなの助詞 に を 二 にしない）、身近な語（COMMON 以下）、
  常用漢字だけ。片仮名は元の窓に2字以上の片仮名の単位が在る所だけ
- 区切りをまたいで作るのは名詞だけ（活用する語は打ち違いの行で 置き・向い を作った）。打った漢字をかなの用言にしない
- 感動詞・接頭詞・連体詞・助動詞・形式名詞・かなのままにする語の表（kana_keep_list）の語はかなのまま
- 助詞の単位を身近な1字の漢字とつながない（に気 → 二期）、かなで打った自立の語を取り込まない（とび上がった）
- 行の費用（morphology.path_cost）が GAIN 以上下がる
- 同じ切り方で、身近さの近い別の表記（変換／返還・公演／講演）が近い費用で並ぶなら、迷うので置かない（重なる窓も）

直した所の外に片仮名の切れ端（調べテイル・ありマセン・みまス）が残る行は直さない（1か所を直すと行の紫が消えて
残りが見えなくなるか、後ろの段が切れ端を読み直して別の語にする）。CN_IME_SPLIT_JOIN_LEFT=0 で前のまま直す。

12-10 henkan_04: 1字の漢字の単位だけが並び、並べた表記が語でない所（隊＋制 → 体制・意＋絵 → 家）も区切り違いと見る
（CN_IME_SPLIT_JOIN_ONES=0 で前のまま）。漢字の続く並びの身近さは1字の語を含む並びだけで見る（もう一度＋整理 は見ない、
CN_IME_SPLIT_JOIN_RUN1=0 で前のまま）。置いた漢字1字の後ろにかなの自立の語が続く形（対＋へん）は置かない。
切り替え: CN_IME_SPLIT_JOIN=0 で何もしない。ime_reconvert.repair_line の最後から呼ぶ。
"""
import os
from functools import lru_cache

RARE = 600          # 切れ端とみなす語の珍しさ（ime_reconvert._token_rarity）。1字の漢字・片仮名の語は珍しさを問わない
COMMON = 480        # 置く先の漢字・片仮名の語はどれもこれ以下（520 にすると 毎朝 は直るが 追い乗り・武士・火基金 が出る）
GAIN = 3000         # 行の費用の下がり
NEAR = 560          # 門の少し外: 置かないが、重なる窓も止める
TIE_MARGIN = 1500   # 同じ切り方の別の表記がこれより近い点なら迷う
TIE_RANK = 80       # …その語の身近さの差がこれより小さいとき
TOKEN_COST = 300    # 新しい窓の漢字・片仮名の語1つごとの足し（1語にまとまる形を先に）
MAX_UNITS = 4
MAX_READ = 10
STOP = set('、。，．,.!?！？\t 　「」『』（）()【】［］[]・…')
KANA_POS = ('感動詞', '接頭詞', '連体詞', '助動詞', '助詞', 'フィラー')
FORMAL_READ = ('もの', 'こと', 'ところ', 'とき', 'ため', 'わけ', 'うち', 'よう')   # 形式名詞は、新しく置く時はかなのまま


def _on():
    return os.environ.get('CN_IME_SPLIT_JOIN') != '0'


def _R():
    import ime_reconvert
    return ime_reconvert


@lru_cache(maxsize=1)
def _joyo():
    try:
        import kanji_doubt
        return kanji_doubt.joyo_table()
    except Exception:
        return frozenset()


def _kata(s):
    return ''.join(chr(ord(c) + 0x60) if 'ぁ' <= c <= 'ゖ' else c for c in s)


def _ok_char(c):
    return 'ぁ' <= c <= 'ゖ' or 'ァ' <= c <= 'ヺ' or c in 'ー々' or '一' <= c <= '鿿'


@lru_cache(maxsize=4096)
def _convs(reading, kata=False):
    """読みの格子の一番安い切り方で、語ごとに表記（格子の表記・辞書の表記・かな・片仮名）を替えた並び
    （表記, ((語の表記, 語の読み, 品詞), ...)）と、読み全体の辞書の1語の表記。"""
    R = _R()
    out = []
    try:
        import reading_lattice
        res = reading_lattice.best(reading)
    except Exception:
        res = None
    if res is not None and res.surface and not any(w[2] == '未知' for w in res.words):
        acc = [('', ())]
        for surf, key, pos, _o in res.words:
            opts = [surf] + (list(R._dict_faces(key, 12)) if R._strong(surf) else [])
            if pos != '名詞' or not R._strong(surf):
                opts.append(key)
            if kata and R._strong(surf):
                opts.append(_kata(key))
            acc = [(a + b, ws + ((b, key, pos),)) for a, ws in acc for b in dict.fromkeys(opts)][:128]
        out += acc
    poss = {}
    for surf, _l, _r, cost, pos in R._dict_table().get(reading, ()):
        poss.setdefault(surf, pos)
    for f in R._dict_faces(reading):
        out.append((f, ((f, reading, poss.get(f, '')),)))
    return tuple(out)


def _suspicious(text, u, toks):
    """打った単位 u が切れ端らしいか（1字・珍しい・固有名詞・解析の語の途中で切れている）。"""
    R = _R()
    if u[1] - u[0] == 1:
        return True
    for t in toks:
        if t.start < u[1] and u[0] < t.end and R._strong(t.surface):
            if len(t.surface) == 1 or R._token_rarity(t, toks) >= RARE or (t.pos_sub or '').startswith('固有名詞'):
                return True
            if not (u[0] <= t.start and t.end <= u[1]):
                return True
    return False


def _shape_ok(text, s, w, face, ws, toks):
    """候補の形の決まり（区切りをまたぐ・同じ所の語は元のまま・切れ端の単位だけ切る・かなのままの語）。"""
    R = _R()
    joyo = _joyo()
    orig = text[s:w[-1][1]]
    if not all(_ok_char(c) for c in face):
        return False
    if joyo and any('一' <= c <= '鿿' and c not in joyo and c not in orig for c in face):
        return False
    ubs = [(x[2] - w[0][2], x[3] - w[0][2], text[x[0]:x[1]]) for x in w]
    cross, rp, at = False, 0, s
    for f2, key, p2 in ws:
        a2, b2 = rp, rp + len(key)
        rp = b2
        prev = (text[:s] + face)[at - 1] if at > 0 else ''
        at += len(f2)
        strong = R._strong(f2)
        for ua, ub, uf in ubs:
            if (a2, b2) == (ua, ub):
                if R._strong(uf) and f2 != uf:
                    # 同じ所の語は元のまま（件 → 県 にしない）。語でない崩れた単位（奈前: 表に無く辞書の語でもない）だけ替える
                    ux = next(x for x in w if (x[2] - w[0][2], x[3] - w[0][2]) == (ua, ub))
                    if not (strong and p2 in ('名詞', '') and _garbled(uf) and _frag_unit(text, ux, toks)):
                        return False
                    cross = True
            elif (ua < a2 < ub or ua < b2 < ub) and R._strong(uf):
                ux = next(x for x in w if (x[2] - w[0][2], x[3] - w[0][2]) == (ua, ub))
                if not _suspicious(text, ux, toks):
                    return False
        if not strong:
            if p2 in ('動詞', '形容詞') and not key.startswith(('し', 'す', 'さ', 'せ')) \
                    and any(R._strong(uf) for ua, ub, uf in ubs if a2 < ub and ua < b2):
                return False                   # 打った漢字をかなの用言にしない（若伊 → わかい。する の し・す は別）
            continue
        over = [uf for ua, ub, uf in ubs if a2 < ub and ua < b2]
        # かなの単位・片仮名1字の切れ端だけから漢字を作らない（に → 二・まス → 増）
        if not any(any(R._kanji(c) for c in uf) or sum(R._katakana(c) for c in uf) >= 2 for uf in over):
            return False
        if any(R._katakana(c) for c in f2) and not any(sum(R._katakana(c) for c in uf) >= 2 for uf in over):
            return False
        if len(over) >= 2 and p2 not in ('名詞', '') and os.environ.get('CN_IME_SPLIT_JOIN_VERB') != '1':
            return False                       # 区切りをまたいで1語にするのは名詞だけ（打ち違いの行の 置き・向い を作らない）
        if len(over) >= 2:
            ou = [x for x in w if a2 < x[3] - w[0][2] and x[2] - w[0][2] < b2]
            if not _join_evidence(text, ou, toks):
                return False
            cross = True
    if cross and os.environ.get('CN_IME_SPLIT_JOIN_RUN') != '0':
        # 置いた語どうしが漢字で続く並び（意味＋雨）は、続けた並びが1語として表に在る時だけ
        rp, at, prev_k = 0, s, None
        for f2, key, p2 in ws:
            if prev_k is not None and R._kanji(f2[:1]) and R._kanji(prev_k[-1:]) and R._rank(prev_k + f2) >= 800:
                return False
            prev_k = f2 if R._strong(f2) else None
    return cross


def _garbled(face):
    """漢字・片仮名の表記が、頻度の表にも辞書の1語にも無いか（奈前）。"""
    R = _R()
    return len(face) >= 2 and R._rank(face) >= 800 and not R._dict_word(face)


def _frag_unit(text, u, toks):
    """打った漢字・片仮名の単位 u が崩れた切れ端か（珍しい語・固有名詞・片仮名1字・字の種類の混ざり・解析の語の途中で切れる）。
    身近な1字の漢字の語（気・木・家）は切れ端と見ない。"""
    R = _R()
    f = text[u[0]:u[1]]
    if not R._strong(f):
        return False
    if len(f) == 1 and R._katakana(f):
        return True
    if any(R._katakana(c) for c in f) and any(R._kanji(c) or 'ぁ' <= c <= 'ゖ' for c in f):
        return True
    for t in toks:
        if t.start < u[1] and u[0] < t.end and R._strong(t.surface):
            if R._token_rarity(t, toks) >= RARE or (t.pos_sub or '').startswith('固有名詞'):
                return True
            if not (u[0] <= t.start and t.end <= u[1]):
                return True
    return False


def _join_evidence(text, ou, toks):
    """1語にまとめる単位の並び ou が区切り違いらしいか。
    - かなの単位が自立の語（とび・すぎ: 打った人がかなを選んだ語）なら違う
    - かなの単位が助詞・助動詞（に気 → 二期・の髪の → 上野）や、かなを含まない漢字の単位だけのまとめ（今日家 → 強化）は、
      崩れた切れ端（_frag_unit）が在る時だけ
    - それ以外（い＋血・お＋奈前・変＋か＋ン）は、どれかの単位が切れ端か1字"""
    R = _R()
    need = False
    kana = [u for u in ou if not R._strong(text[u[0]:u[1]])]
    for u in kana:
        ts = [t for t in toks if t.start < u[1] and u[0] < t.end]
        free = ('動詞', '形容詞', '名詞', '副詞')
        if os.environ.get('CN_IME_SPLIT_JOIN_RENTAI') != '0':
            # 連体詞・接続詞も自立の語（その＋語 → その後 にしない。2026-12-12 写し比べ 881 の記録入り、
            # CN_IME_SPLIT_JOIN_RENTAI=0 で前のまま）
            free += ('連体詞', '接続詞')
        if any(t.pos in free and len(t.surface) >= 2 and u[0] <= t.start and t.end <= u[1]
               for t in ts):
            return False
        if any(t.pos in ('動詞', '形容詞') for t in ts):
            return False                       # 活用する語のかな（宇＋し＋て → 牛て）は名詞に取り込まない
        if any(t.pos in ('助詞', '助動詞') for t in ts):
            need = True
    if not kana:
        need = True
    if any(_frag_unit(text, u, toks) for u in ou):
        return True
    # 1字の漢字の単位だけが2つ以上並び、並べた表記が語でない（隊＋制・府＋得）: 2字の語を IME が1字ずつ別々に変換した形
    if not kana and len(ou) >= 2 and os.environ.get('CN_IME_SPLIT_JOIN_ONES') != '0' \
            and all(u[1] - u[0] == 1 and R._kanji(text[u[0]]) for u in ou) and _garbled(text[ou[0][0]:ou[-1][1]]):
        return True
    if need:
        return False
    return any(u[1] - u[0] == 1 for u in ou if R._strong(text[u[0]:u[1]]))


@lru_cache(maxsize=1)
def _keep_words():
    try:
        import kana_keep_list
        return kana_keep_list.words()
    except Exception:
        return frozenset()


@lru_cache(maxsize=4096)
def _base_reading(base):
    from morphology import tokenize
    t = list(tokenize(base))
    return _R()._hira(''.join(x.reading or x.surface for x in t)) if t else ''


def _kana_words_ok(line, s, e, orig):
    """置いた所の語のうち、かなで書く語（感動詞・接頭詞・連体詞・助動詞・形式名詞・て/で の後ろの補助の動詞・
    形容詞・かなのままにする語の表 kana_keep_list の語）を漢字にしていないか。"""
    R = _R()
    from morphology import tokenize
    keep = _keep_words()
    toks = list(tokenize(line))
    for i, t in enumerate(toks):
        if not (t.start < e and s < t.end) or not R._strong(t.surface) or t.surface in orig:
            continue
        nxt = toks[i + 1] if i + 1 < len(toks) else None
        prv = toks[i - 1] if i > 0 else None
        if (len(t.surface) == 1 and prv is not None and prv.end == t.start and prv.start < s
                and all('ぁ' <= c <= 'ゖ' for c in prv.surface) and prv.pos in ('名詞', '動詞', '形容詞', '副詞', 'フィラー', '感動詞')):
            return False                       # かなの自立の語＋漢字1字（まい＋朝・ぐう＋前）は1語を取り込めなかった形
        if (len(t.surface) == 1 and nxt is not None and nxt.start == t.end and nxt.end > e
                and all('ぁ' <= c <= 'ゖ' for c in nxt.surface) and nxt.pos in ('名詞', '動詞', '形容詞', '副詞')):
            return False                       # 漢字1字＋かなの自立の語（対＋へん）も同じ
        if t.pos == '名詞' and nxt is not None and nxt.pos == '助動詞' and nxt.surface == 'た':
            return False                       # 名詞＋た は文にならない（亜と他 → 後た）
        if t.pos in KANA_POS or t.surface.startswith('御'):
            return False
        if t.pos in ('動詞', '形容詞') and os.environ.get('CN_IME_SPLIT_JOIN_VERB') != '1':
            return False                       # 活用する語は作らない（打ち違いの行の お来 → 置き）
        if t.pos == '名詞' and R._hira(t.reading or '') in FORMAL_READ:
            return False
        if t.pos in ('動詞', '形容詞') and t.start > 0 and line[t.start - 1] in 'てで':
            return False
        if keep and _base_reading(t.base_form or t.surface) in keep:
            return False
    return True


def propose(text, input_method='kana'):
    """[(開始, 終了, 置く表記)]（text の位置）。"""
    if not _on() or not text or len(text) > 200:
        return []
    R = _R()
    if not R._strong(text):
        return []
    from morphology import tokenize, path_cost
    try:
        rw = R.typed_reverse(text)
    except Exception:
        return []
    if not rw:
        return []
    phon, units = rw
    if not any(u[5] == 'typed' for u in units) or any(u[5] == 'none' for u in units):
        return []
    toks = list(tokenize(text))
    frag = [t for t in toks if R._strong(t.surface) and (len(t.surface) == 1 or R._token_rarity(t, toks) >= RARE)]
    if not frag:
        return []
    here = path_cost(text)
    if here is None:
        return []
    found, ties, near_cut = [], [], set()
    for i in range(len(units)):
        for k in range(2, MAX_UNITS + 1):
            w = units[i:i + k]
            if len(w) < k:
                break
            s, e = w[0][0], w[-1][1]
            if any(c in STOP for c in text[s:e]):
                break
            reading = R._hira(phon[w[0][2]:w[-1][3]])
            if len(reading) > MAX_READ:
                break
            if not any(x[5] == 'typed' and R._strong(text[x[0]:x[1]]) for x in w):
                continue
            if not any(s <= t.start and t.end <= e for t in frag):
                continue
            if any(t.start < s < t.end or t.start < e < t.end for t in toks):
                continue
            kata = any(sum(R._katakana(c) for c in text[x[0]:x[1]]) >= 2 for x in w)
            cands = []
            for face, ws in _convs(reading, kata):
                if face == text[s:e] or not _shape_ok(text, s, w, face, ws, toks):
                    continue
                line = text[:s] + face + text[e:]
                if not _kana_words_ok(line, s, s + len(face), text[s:e]):
                    continue
                c = path_cost(line)
                if c is None:
                    continue
                nt = [t for t in tokenize(line) if t.start < s + len(face) and s < t.end and R._strong(t.surface)]
                worst = max([R._token_rarity(t) for t in nt] + [0])
                # 置いた漢字が窓の外の漢字とつながる（差ン→三 で 三＋歩）なら、つながった並びの身近さも見る
                a3, b3 = s, s + len(face)
                while a3 > 0 and R._kanji(line[a3 - 1]):
                    a3 -= 1
                while b3 < len(line) and R._kanji(line[b3]):
                    b3 += 1
                lk = len(face) - len(face.lstrip(''.join(c for c in face if R._kanji(c))))
                rk = len(face) - len(face.rstrip(''.join(c for c in face if R._kanji(c))))
                edges = ([(a3, s + lk)] if a3 < s and lk else []) + \
                    ([(s + len(face) - rk, b3)] if b3 > s + len(face) and rk else [])
                for x3, y3 in edges:
                    run = [t for t in tokenize(line) if t.start < y3 and x3 < t.end]
                    # 漢字の続く並び（差ン→三 で 三＋歩・非＋付け）。1字の語を含む並びだけ見る（もう一度＋整理 は見ない）
                    if len(run) >= 2 and (any(len(t.surface) == 1 for t in run) or os.environ.get('CN_IME_SPLIT_JOIN_RUN1') == '0'):
                        worst = max(worst, R._rank(line[run[0].start:run[-1].end]))
                # 格子の名詞の語（三歩・米版 の 三＋歩）は、語そのものの身近さも見る（表に無い組は 800）
                worst = max([worst] + [R._rank(f2) for f2, _k, p2 in ws
                                       if p2 in ('名詞', '') and len(f2) >= 2 and all(R._kanji(c) for c in f2)])
                cands.append((c + 2 * worst + TOKEN_COST * len(nt), c, worst, face, tuple(x[1] for x in ws), ws))
            if not cands:
                continue
            cands.sort(key=lambda x: (x[0], x[3]))
            best = cands[0]
            gain = here - best[1]
            tie = False
            for o in cands[1:]:
                if o[4] != best[4] or o[0] - best[0] >= TIE_MARGIN or len(o[5]) != len(best[5]):
                    continue
                for (f2, _k2, _p2), (f3, _k3, _p3) in zip(best[5], o[5]):
                    if f2 != f3 and R._strong(f2) and R._strong(f3) and abs(R._rank(f2) - R._rank(f3)) < TIE_RANK:
                        tie = True
            if tie:
                ties.append((s, e, gain))
                continue
            if gain >= GAIN and best[2] <= COMMON:
                found.append((s, e, best[3], gain))
            elif gain >= GAIN and best[2] < NEAR:
                # 身近さの門の少し外（毎朝 509）の形が一番よい窓は、その語の途中を端にする小さい窓の直し（舞い＋朝）を止める
                rp = 0
                for f2, key, _p in best[5]:
                    a2, b2 = rp, rp + len(key)
                    rp = b2
                    if R._strong(f2):
                        near_cut.update(x[0] for x in w if a2 < x[2] - w[0][2] < b2)
    out = []
    for s, e, face, gain in sorted(found, key=lambda x: (-x[3], x[1] - x[0])):
        if any(a < e and s < b for a, b, _f in out):
            continue
        if any(a < e and s < b and g >= gain for a, b, g in ties):
            continue
        if s in near_cut or e in near_cut:
            continue
        out.append((s, e, face))
    if out and os.environ.get('CN_IME_SPLIT_JOIN_LEFT') != '0':
        # 直す所の外に、語でない打った漢字の単位（城図・輪他紙・間数）が残る行は直さない（1か所を直すと行の紫が消えて
        # 残りの崩れが見えなくなる）
        runs, cur = [], []
        for u in units:
            if R._strong(text[u[0]:u[1]]) and (not cur or cur[-1][1] == u[0]):
                cur.append(u)
                continue
            if cur:
                runs.append(cur)
            cur = [u] if R._strong(text[u[0]:u[1]]) else []
        if cur:
            runs.append(cur)
        segs = []
        for run in runs:
            cur = []
            for u in run:
                if any(a < u[1] and u[0] < b for a, b, _f in out):
                    if cur:
                        segs.append(cur)
                    cur = []
                else:
                    cur.append(u)
            if cur:
                segs.append(cur)
        for run in segs:
            a0, b0 = run[0][0], run[-1][1]
            f = text[a0:b0]
            if any(x[5] == 'typed' for x in run) and not any(a < b0 and a0 < b for a, b, _f in out) \
                    and any(R._kanji(c) for c in f) and not any('ぁ' <= c <= 'ゖ' for c in f) and _garbled(f):
                return []
    return sorted(out)


def _leftovers(line, marks):
    """直した行の、直した所の外に残る崩れた切れ端（片仮名1字の語・表に無い片仮名の語 マセン・アリマシタ。漢字の語は
    珍しさで見ると正しい語（机・連れ）にも付くので見ない）。区切り違いの変換は
    1行に何か所も出るので、1か所を直して行の紫が消えると残りが見えなくなる（請求書の発行が…ありマセン）。"""
    R = _R()
    from morphology import tokenize
    # 直した後の行で見る（直した所の位置もずらす）
    new, spans, d = line, [], 0
    for s, e, f in sorted(marks):
        spans.append((s + d, s + d + len(f)))
        d += len(f) - (e - s)
    for s, e, f in sorted(marks, key=lambda m: -m[0]):
        new = new[:s] + f + new[e:]
    toks = list(tokenize(new))
    out = []
    for t in toks:
        if any(t.start < e and s < t.end for s, e in spans):
            continue
        prev = [p for p in toks if p.end == t.start]
        # 格助詞のすぐ後ろのかな1字の助動詞（機能を＋つ＋活かし）は文法で来ない切れ端
        if (len(t.surface) == 1 and t.pos == '助動詞' and prev and prev[0].pos == '助詞'
                and prev[0].surface in ('を', 'が', 'に', 'へ') and (prev[0].pos_sub or '').startswith('格助詞')):
            out.append((t.start, t.end))
            continue
        if not R._strong(t.surface) or (t.pos_sub or '').startswith('固有名詞'):
            continue
        if not all(R._katakana(c) for c in t.surface):
            continue
        # 用言・助動詞のかなに続く片仮名（調べ＋テイル・あり＋マセン・ま＋ス）は活用の尻が片仮名になった切れ端。
        # 助詞の後ろの片仮名（の＋ボタン）は外来語
        after_kana = bool(prev) and 'ぁ' <= prev[0].surface[-1] <= 'ゖ' and prev[0].pos != '助詞'
        if after_kana or (len(t.surface) == 1 and not prev) or R._token_rarity(t, toks) >= 800:
            out.append((t.start, t.end))
    return out


def repair_line(line, result, input_method='kana', decided=()):
    """前の段が行を書き換えていない時だけ見る（位置は line のまま）。直した所に掛かる紫は外す。"""
    if not _on() or not isinstance(result, dict):
        return result
    done = result.get('corrected') or line
    if done != line:
        return result
    try:
        marks = propose(line, input_method)
    except Exception:
        return result
    marks = [m for m in marks if not any(a < m[1] and m[0] < b for a, b in (tuple(x[:2]) for x in decided or ()))]
    if not marks:
        return result
    import difflib
    new = line
    details = []
    for s, e, face in sorted(marks, key=lambda m: -m[0]):
        new = new[:s] + face + new[e:]
        details.append([line[s:e], face, '区切り違いの変換'])
    # 直した所の外に崩れた片仮名の切れ端が残る行（調べテイル・ありマセン）は直さない: 1か所を直すと行の紫が消え、
    # 残りが見えなくなるか、後ろの段がその切れ端を読み直して別の語にする（みまス → ます）。前の段の紫のまま
    if os.environ.get('CN_IME_SPLIT_JOIN_LEFT') != '0' and _leftovers(line, marks):
        return result
    out = dict(result)
    inside = lambda x: any(s <= x[0] and x[1] <= e for s, e, _f in marks) or \
        any(x[0] < e and s < x[1] for s, e, _f in marks)
    for key in ('odd_spans', 'unsure_spans'):
        if out.get(key):
            out[key] = [x for x in out[key] if not inside(x)]
    if out.get('odd_reasons'):
        out['odd_reasons'] = [r for r in out['odd_reasons'] if not inside(r)]
    ops = [o for o in difflib.SequenceMatcher(None, line, new, autojunk=False).get_opcodes() if o[0] != 'equal']
    out.update({'corrected': new, 'changed': True,
                'details': list(result.get('details') or []) + details[::-1],
                'spans': [[o[3], o[4]] for o in ops], 'original_spans': [[o[1], o[2]] for o in ops]})
    return out
