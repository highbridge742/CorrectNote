# CorrectNote — 誤字補正メモ帳
# Copyright (C) 2026 Takahashi Yuu
# SPDX-License-Identifier: GPL-3.0-or-later
"""
かなのまま残った並びの「区切り」を読みの格子（reading_lattice・同梱辞書の読み＋連接）で決め、
表記は今までの置き方（last_keystroke._kanji_choices の候補・身近さの門）に任せる（補正担当・2026-10-25。
うにさん 06:13Z「右に書かれた平仮名も漢字に変換されない」、「新しい手を検討」スレッドの手1）。

守ること（「新しい手を検討」06:31Z）:
  - 既に漢字のある所は格子で替えない。かなだけの並びの中だけ。
  - 格子の費用は格子の中の差（1番と2番の切り方）にしか使わない。行の自然さ（morphology.path_cost）とは混ぜない。
  - 区切りに迷う（1番と2番の費用が近い）所は置かずに紫。
特定の語を名指ししない。reading_lattice が無ければ何もしない。
"""
import difflib
import os
import threading

_MAIN = threading.local()   # repair_line（かなの並びを置く本筋）の中か


def _kk_rule(rid):
    """ひらがなのまま通す一覧の決まりの向き（kana_keep_list・2026-11-14）。読めなければ True（今までどおり）"""
    try:
        import kana_keep_list
        return kana_keep_list.rule_on(rid)
    except Exception:
        return True

MIN_RUN = 3            # 見るかなの並びの長さ（字）
MIN_WORD = 2           # 置く語の読みの長さ
SEG_MARGIN = 800       # 1番と2番の切り方の費用の差がこれ未満なら迷い（紫）
_SEGMENT_ON = os.environ.get('CN_LATTICE_SEGMENT') == '1'   # 既定は切る（2026-11-21 試し: 正しい文に誤った書き換えが出る）
_KANA_FUNC_ON = os.environ.get('CN_LATTICE_KANA_FUNC') == '1'
_KANA_FUNC_POS = ('副詞', '連体詞', '接続詞')
_FORMAL_NOUNS = frozenset(('こと', 'もの', 'よう', 'ため', 'ところ', 'とき', 'はず', 'わけ', 'ほう', 'まま', 'うち'))
_SEG_LOG = None
_BAD_RANGES = []  # 格子が語を置けなかった文節の所（propose が足す）
_CLEARED = {}     # 外した紫（打った行 → (紫, 訳)）。purple_restore.py が見る
_CONTENT_POS = ('名詞',)   # 置く語は名詞だけ（動詞・形容詞のかなは書くつもりのかなが多い: ひいて・こされ・ふせ。2026-10-25 測り）


KATA_COMMON = 470   # 片仮名で置く外来語の身近さ（wordfreq の段）


def _hira(ch):
    return 'ぁ' <= ch <= 'ゖ' or ch == 'ー'


def _kanji(ch):
    return '一' <= ch <= '鿿' or ch == '々'


def kana_runs(text):
    """[(start, end)] かなだけの並び（MIN_RUN 以上）。"""
    out = []
    i = 0
    while i < len(text):
        if _hira(text[i]):
            j = i
            while j < len(text) and _hira(text[j]):
                j += 1
            if j - i >= MIN_RUN:
                out.append((i, j))
            i = j
        else:
            i += 1
    return out


COMMON_FACE = 470      # ime_reconvert._rank がこれ以下の表記（一般の文章でよく使う）だけ置く
_COPULA = ('だ', 'です', 'でし', 'だっ', 'で', 'じゃ')
OTHER_FACE = 600       # 同じ読みのほかの表記がこれ以下なら、どちらか決まらない


def _everyday_faces(rd, store, dict_index, LK):
    """読み rd の表記のうち、今までの置き方の門（本人の語・表に無い2字の漢語は置かない）を通るもの。"""
    try:
        faces = LK._kanji_choices(rd, store, dict_index)
    except Exception:
        faces = []
    own = _own_kept(rd, set(LK._own_faces(rd, store)))
    got = [f for f in faces if f in own or (not LK._not_everyday_kango(f) and LK._kango_reads_as(f, rd))]
    # 頭の 御 と お・ご だけが違う表記（御辞儀・お辞儀）は同じ語の書き方の違い。迷いに数えず、一般によく使う方だけ残す
    # （おじぎした が紫になっていた・2026-11-09 正しい文の試し）。CN_LATTICE_HONORIFIC_SAME=0 で前のまま
    if os.environ.get('CN_LATTICE_HONORIFIC_SAME') != '0':
        got = [f for f in got if not (f.startswith('御') and len(f) > 1
                                      and any(g != f and g[1:] == f[1:] and g[0] in 'おご' for g in got))]
    return got, own


def _own_kept(rd, own):
    """本人の語の表記のうち、置いてよいもの。辞書が平仮名でも書く名詞（うどん）を、一般の文章でほとんど使わない漢字の
    表記（饂飩）にする本人の語は外す（2026-11-03 うに 優先の行: 本人の語彙に入った珍しい表記で、平仮名で打った語が
    替わっていた。使うほど直しが崩れない・うに 10-22）。"""
    import os
    if not own or os.environ.get('CN_OWN_RARE_FACE') == '0':
        return own
    try:
        import ime_reconvert
        import reading_lattice
        reading_lattice.load()
        rows = reading_lattice._table.get(rd, ())
    except Exception:
        return own
    if not any(len(r) > 4 and r[0] == rd and r[4] == '名詞' for r in rows):
        # 同じ読みに一般によく使う名詞の表記（こし → 腰）が在れば、本人の語の珍しい表記（枯死: 同梱の語の表で入った語）は
        # その読みで書くつもりの語ではない見込みが高い。珍しい表記は置かない（2026-12-10 正しい文の紫の担当、作った
        # かなだけの正しい文 こしがいたくて → 枯死が）。CN_OWN_RARE_COMMON_NOUN=0 で前のまま
        if os.environ.get('CN_OWN_RARE_COMMON_NOUN') == '0' or not any(
                len(r) > 4 and r[4] == '名詞' and r[0] not in own and any('一' <= c <= '鿿' for c in r[0])
                and ime_reconvert._rank(r[0]) <= COMMON_FACE for r in rows):
            return own
    return {f for f in own if ime_reconvert._rank(f) <= OTHER_FACE}


def _kana_noun_ok(rd, prev='', nxt=''):
    """かなで書く名詞（こと・もの・ところ・とき・これ・いちばん）か。並びの中に在っても、ほかの名詞を置くのを止めない
    （2026-11-05 挙動関連担当の PC の測り: 用言＋かなの名詞＋助詞＋用言 の行が漢字にならない）。CN_LATTICE_KANA_NOUN=0。
    前後の語（の｜ところ｜で）と一緒に解析して、その位置の語の種類で見る（ところ・もの は1語だけでは 一般 になる）。"""
    if os.environ.get('CN_LATTICE_KANA_NOUN') == '0':
        return False
    try:
        from morphology import tokenize
    except Exception:
        return False
    subs = ('非自立', '代名詞', '副詞可能', '数')
    # 用言の後ろの そう・よう（きれ｜そう: 助動詞の語幹）もかなで書く語。CN_LATTICE_KANA_AUXSTEM=0
    if os.environ.get('CN_LATTICE_KANA_AUXSTEM') != '0':
        subs = subs + ('助動詞語幹',)
    for p, q in ((prev, nxt), ('', '')):
        try:
            toks = list(tokenize(p + rd + q))
        except Exception:
            continue
        at = [t for t in toks if t.start == len(p) and t.end == len(p) + len(rd)]
        if at and at[0].pos == '名詞' and any(k in (at[0].pos_sub or '') for k in subs):
            return True
    return False


def _explained_nouns(a, spans, store, dict_index, LK, before='', doubts=None):
    """かなの文法で説明の付く並びの中の、漢字で書くのが普通の名詞だけを置く → [(start, end, 表記)]。
    形式名詞・代名詞（こと・もの・これ）・副詞（だいたい・いちばん）・形容動詞の語幹（きれい）、用言・助詞はかなのまま。
    格子は区切りにだけ使い、表記は今までの置き方の候補から選ぶ（格子の表記は 良吏・御宇 のような珍しい語のことがある）:
      - 続く名詞をつないだ読みが辞書の1語で、門を通る表記が1つだけ（ぎょう＋ばんごう → 行番号）ならそれ。
      - 1語なら、門を通る表記のうち一般の文章でよく使う（COMMON_FACE）か本人の語が1つだけのとき（りょうり → 料理）。
        2つ以上（こうえん → 公園・講演・公演）や、ほかの表記もある程度使われる語（はし → 橋・箸）は決まらないのでかなのまま。
    並びの中に置けない名詞があれば、その並びは置かない。（2026-10-31）"""
    try:
        import ime_reconvert
        from morphology import tokenize
    except Exception:
        return []
    out = []
    n = 0

    def fits(first, last):
        # 名詞の後ろに来られるのは助詞か断定（だ・です）。を の直後で後ろに助詞の無い名詞（お時間をいただき、）は
        # 述語の形（動詞の連用形）を名詞と見たもの。名詞の後ろに な（ごめな）も名詞ではない
        nxt = spans[last + 1] if last + 1 < len(spans) else None
        prev = spans[first - 1][2] if first > 0 else before
        # 名詞＋する・いたす（お願いいたします・連絡します）も名詞の後ろの形
        suru = nxt is not None and nxt[4] == '動詞' and nxt[3][:1] in 'しすさせ' or (nxt is not None and nxt[3].startswith('いた'))
        # 漢字で書く名詞が続く（しょくじ｜けん）も複合語の切れ目。後ろの名詞もこの並びで置けなければ並びごと置かない
        # （2026-11-05 挙動関連担当の PC の測り: 名詞＋名詞の行が漢字にならない）。CN_LATTICE_NOUN_NOUN=0
        noun_next = (nxt is not None and nxt[4] == '名詞' and any(_kanji(c) for c in nxt[2])
                     and len(nxt[3]) >= MIN_WORD and os.environ.get('CN_LATTICE_NOUN_NOUN') != '0')
        if nxt is not None and not (nxt[4] == '助詞' or (nxt[4] == '助動詞' and nxt[2] in _COPULA) or suru or noun_next):
            return False
        if prev == 'を' and (nxt is None or nxt[4] != '助詞') and not noun_next:
            return False
        return True

    while n < len(spans):
        s, e, face, rd, pos = spans[n]
        # 1字の読みを含む名詞の並び（ご｜ぜん｜ちゅう: 格子が 5・膳・中 と切る）も、つないだ3字以上の読みが辞書の1語で、
        # 門を通る漢字だけの表記が1つ（午前中）ならそれ。CN_LATTICE_JOIN_SHORT=0
        if pos == '名詞' and os.environ.get('CN_LATTICE_JOIN_SHORT') != '0' and (len(rd) < MIN_WORD or (
                n + 1 < len(spans) and len(spans[n + 1][3]) < MIN_WORD)):
            js = None
            m = n + 1
            while m < len(spans) and m < n + 4 and spans[m][4] == '名詞' and spans[m][2] != spans[m][3]:
                m += 1
                rdj = ''.join(x[3] for x in spans[n:m])
                if len(rdj) < 3:
                    continue
                fj, _own = _everyday_faces(rdj, store, dict_index, LK)
                fj = [f for f in fj if all(_kanji(c) for c in f)]
                if len(fj) == 1:
                    js = (m, fj[0])
            if js is not None and fits(n, js[0] - 1):
                out.append((a + s, a + spans[js[0] - 1][1], js[1]))
                n = js[0]
                continue
        # 格子が漢字の接頭詞（好・御）で切った並びの後ろに名詞（こう｜えんか｜いじょう）は、接頭詞がかなのまま残る置き方
        # （こう宴会場）になる。区切りが怪しいので置かず紫。CN_LATTICE_PREFIX_PURPLE=0
        if (pos == '接頭詞' and any(_kanji(c) for c in face) and n + 1 < len(spans) and spans[n + 1][4] == '名詞'
                and _adverb_word(rd) and not _joins_next(rd, spans[n + 1][3])):
            # 格子が漢字の接頭詞（猛）と切った読みが、それだけで1語の副詞（もう）なら、副詞＋名詞（もう｜むり）の並び。
            # 副詞はかなのまま、後ろの名詞は今までどおり見る（2026-12-10 正しい文の紫の担当、作ったかなだけの正しい文
            # もうむりかも に紫）。CN_LATTICE_PREFIX_ADVERB=0 で前のまま
            n += 1
            continue
        if (pos == '接頭詞' and any(_kanji(c) for c in face) and n + 1 < len(spans) and spans[n + 1][4] == '名詞'
                and os.environ.get('CN_LATTICE_PREFIX_PURPLE') != '0'):
            # 接頭詞の読みが お（お辞儀・お知らせ）なら、お＋語は和語の書き方でかなのままでよい（うに 11-01 和語はかなの
            # まま）。区切りの怪しさの紫は付けない（おじぎした が紫になっていた・2026-11-09）。CN_LATTICE_PREFIX_O=0 で前のまま
            if doubts is not None and not (rd == 'お' and os.environ.get('CN_LATTICE_PREFIX_O') != '0'):
                m_ = n + 1
                while m_ < len(spans) and spans[m_][4] == '名詞':
                    m_ += 1
                if not _kana_usual_run(''.join(x[3] for x in spans[n:m_])):
                    doubts.append((a + s, a + spans[m_ - 1][1]))
            return []
        if pos != '名詞' or not any(_kanji(c) for c in face):
            if pos == '名詞' and len(rd) >= MIN_WORD and not _kana_noun_ok(
                    rd, spans[n - 1][3] if n > 0 else '', spans[n + 1][3] if n + 1 < len(spans) else ''):
                return []
            n += 1
            continue
        # 続く名詞とつなぐと辞書の1語（行番号・電話番号）
        joined = None
        m = n + 1
        # 1字の読み（ご｜め → 米）はつながない。どの部分も2字以上の読み
        while m < len(spans) and m < n + 3 and spans[m][4] == '名詞' and any(_kanji(c) for c in spans[m][2]) \
                and len(spans[m][3]) >= MIN_WORD and len(rd) >= MIN_WORD:
            m += 1
            rdj = ''.join(x[3] for x in spans[n:m])
            fj, _own = _everyday_faces(rdj, store, dict_index, LK)
            fj = [f for f in fj if all(_kanji(c) for c in f)]
            if len(fj) == 1:
                joined = (m, fj[0])
        if joined is not None:
            m, f = joined
            if not fits(n, m - 1):
                return []
            out.append((a + s, a + spans[m - 1][1], f))
            n = m
            continue
        if len(rd) < MIN_WORD:
            return []
        # 後ろに漢語の名詞が続かない和語の名詞（歴史に｜ゆかり｜の・みどり｜色）も、かなで書いた語はかなのまま（和語の
        # 名詞はかなのまま・うに 11-01。2026-12-10 正しい文の紫の担当、例文の正しい文 ゆかり→縁）。かなの並びを置く本筋
        # （repair_line）の時だけ。紫の所に置く道（_place_over_purple: 戻るまえに）は前のまま。CN_LATTICE_WAGO_ALONE=0 で前のまま
        wago_alone = getattr(_MAIN, 'on', False) and os.environ.get('CN_LATTICE_WAGO_ALONE') != '0'
        if wago_alone and n + 1 < len(spans) and os.environ.get('CN_LATTICE_WAGO_ALONE_SURU') != '0':
            # 名詞＋する・いたす（おねがい｜します）は動詞の使い方で、和語の動詞は漢字（うに 11-22、お願いします 11-26）。
            # CN_LATTICE_WAGO_ALONE_SURU=0 で、する の前でもかなのまま
            q = spans[n + 1]
            if (q[4] == '動詞' and q[3][:1] in 'しすさせ') or q[3].startswith('いた'):
                wago_alone = False
        if os.environ.get('CN_LATTICE_WAGO_SKIP') != '0' and _kk_rule('lattice_wago_noun') and (wago_alone or (
                n + 1 < len(spans) and spans[n + 1][4] == '名詞' and any(_kanji(c) for c in spans[n + 1][2]))) \
                and _wago_noun(face, rd):
            # 和語の名詞（ひきつぎ）はかなのまま（うに 11-01 かなのままでよいのは和語）。並び全体を諦めず、
            # 続く漢語の名詞（しりょう）は置く（2026-11-04 うにの未解決タブ・作った例）
            n += 1
            continue
        # 話し言葉の縮まった形（いっか＝いいか）と同じ読みの名詞（一家）は、縮まる前の形が名詞を含まない読みなら置かない
        # （2026-12-10 正しい文の紫の担当、作った正しい文 まあいっか → まあ一家）。縮まった形の表は pos_grammar._COLLOQ_RETRY。
        # CN_LATTICE_COLLOQ_SKIP=0 で前のまま
        if os.environ.get('CN_LATTICE_COLLOQ_SKIP') != '0' and _colloq_not_noun(rd):
            n += 1
            continue
        # 名詞のすぐ後ろに名詞（がくせい｜けん）で、つないだ読みは辞書の1語でなく、後ろの語の表記が1つに決まらない
        # （券・権・件・県）なら、書くつもりの語が決まらない。かなのままにせず紫（決めるか紫・うに 10-18）
        # 前の名詞は表記が1つに決まり、後ろの名詞も2字以上の読みのときだけ（1字の読みの名詞が続く切り方
        # どうし｜た・おく｜と は、格子が用言の かな を名詞に切った形で、名詞の組ではない）
        if doubts is not None and n + 1 < len(spans) and spans[n + 1][4] == '名詞' \
                and any(_kanji(c) for c in spans[n + 1][2]) and len(spans[n + 1][3]) >= MIN_WORD:
            pf, pown = _everyday_faces(rd, store, dict_index, LK)
            pusual = [f for f in pf if f in pown or ime_reconvert._rank(f) <= COMMON_FACE]
            pother = [f for f in pf if f not in pusual and ime_reconvert._rank(f) <= OTHER_FACE]
            nf, nown = _everyday_faces(spans[n + 1][3], store, dict_index, LK)
            nusual = [f for f in nf if f in nown or ime_reconvert._rank(f) <= OTHER_FACE]
            if os.environ.get('CN_LATTICE_NO_TIME_TAIL') != '0' and len(rd) >= MIN_WORD:
                # 名詞のすぐ後ろ（複合語の後ろの要素）に時を表す名詞（昨日・明日）は来ない（ほんやく｜きのう → 機能）
                nusual = [f for f in nusual if not _time_noun(f)] or nusual
            if len(pusual) == 1 and not pother and len(nusual) >= 2:
                doubts.append((a + s, a + spans[n + 1][1]))
                return []
        toks = list(tokenize(rd))
        # 名詞の読みを解析が丸ごと 動詞＋助動詞（し｜ない）と読み、すぐ前が名詞（むり｜しない）なら、名詞＋する の形の
        # 用言で、同じ読みの名詞（市内）を置かない（2026-12-10 正しい文の紫の担当、作ったかなだけの正しい文
        # むりしないでね → 無理市内でね）。CN_LATTICE_PRED_READING=0 で前のまま
        if (os.environ.get('CN_LATTICE_PRED_READING') != '0' and len(toks) >= 2 and n > 0
                and spans[n - 1][4] == '名詞'
                and toks[0].pos == '動詞' and (toks[0].pos_sub or '') == '自立'
                and getattr(toks[0], 'base_form', '') in ('する', '為る')
                and all(t.pos in ('動詞', '助動詞') for t in toks)
                and ''.join(t.surface for t in toks) == rd):
            n += 1
            continue
        # かなで書くのが普通の語（副詞・副詞にもなる名詞・形容動詞の語幹: だいたい・いちばん・きれい）もかなのまま
        def _kana_kind(t):
            return t.pos == '副詞' or any(k in (t.pos_sub or '') for k in
                                         ('非自立', '代名詞', '数', '副詞可能', '形容動詞語幹'))
        after_noun = (n > 0 and spans[n - 1][4] == '名詞' and any(_kanji(c) for c in spans[n - 1][2])
                      and len(spans[n - 1][3]) >= MIN_WORD and os.environ.get('CN_LATTICE_NO_TIME_TAIL') != '0')
        # 格子が名詞と読み、すぐ後ろが を・が（副詞は を・が を取らない: いと｜を）なら、1語だけの解析の副詞（いと: 古語の
        # 副詞）は当てにしない。表記は、後ろの述語と組む例が Tatoeba（名詞＋格＋述語の組）に在る表記が1つのときだけ
        # （いと｜を｜察し → を・意図・察す）。漢語ならその表記、和語ならかなのまま。例が無ければ前のまま（副詞としてかな）。
        # CN_LATTICE_ADV_CASE=0 で前のまま（2026-11-08 手分けA）
        if (len(toks) == 1 and toks[0].pos == '副詞' and pos == '名詞' and n + 2 < len(spans)
                and spans[n + 1][4] == '助詞' and spans[n + 1][3] in ('を', 'が')
                and spans[n + 2][4] in ('動詞', '形容詞') and os.environ.get('CN_LATTICE_ADV_CASE') != '0'):
            pick = _case_pair_face(rd, spans[n + 1][3], spans[n + 2][2], store, dict_index, LK)
            if pick is not None:
                try:
                    import kana_keep as _kk
                    if _kk.is_kango(pick, rd) and fits(n, n):
                        out.append((a + s, a + e, pick))
                except Exception:
                    pass
                n += 1
                continue
        if len(toks) == 1 and _kana_kind(toks[0]) and not (
                after_noun and toks[0].pos_sub == '副詞可能' and pos == '名詞' and not _time_noun(face)):
            n += 1
            continue
        faces, own = _everyday_faces(rd, store, dict_index, LK)
        usual = [f for f in faces if f in own or ime_reconvert._rank(f) <= COMMON_FACE]
        # ほかの表記も一般に使われる語（はし → 橋・箸・端）は決まらない
        others = [f for f in faces if f not in usual and ime_reconvert._rank(f) <= OTHER_FACE]
        # 漢字で書く名詞のすぐ後ろ（複合語の後ろの要素）なら、時を表す名詞（昨日・明日）は候補にしない（翻訳｜機能）。
        # CN_LATTICE_NO_TIME_TAIL=0 で前のまま
        if after_noun:
            kept = [f for f in usual + others if not _time_noun(f)]
            if kept and len(kept) < len(usual + others):
                usual = [f for f in usual if f in kept] or [kept[0]]
                others = [f for f in others if f in kept and f not in usual]
        # 門を通る表記がその読みで1つだけの漢語（れんきゅう → 連休: 身近さの表で身近）は、一般の文章の順位が COMMON_FACE
        # より少し後ろでも表記は迷わない。決まらない紫にせず置く。CN_LATTICE_ONE_FAMILIAR=0
        # 一般に使わないほかの表記（牛にゅう: 順位が OTHER_FACE より後ろ）は数えない（ぎゅうにゅう が紫になっていた・
        # 2026-11-30 補正担当・作った正しい文）。CN_LATTICE_ONE_FAMILIAR_RARE=0 で前のまま
        _one = (len(others) == 1 if os.environ.get('CN_LATTICE_ONE_FAMILIAR_RARE') != '0'
                else len(faces) == 1 and others == faces)
        if not usual and _one and os.environ.get('CN_LATTICE_ONE_FAMILIAR') != '0':
            try:
                import kana_keep as _kk
                # 門の外のほかの表記（でんき → 電気: 門を通らない）が一般によく使われるなら決めない（伝記 にしない）
                raw_ = LK._kanji_choices(rd, store, dict_index) or []
                one_ = others[0]
                if _kk.is_kango(one_, rd) and len(one_) >= 2 \
                        and not any(f != one_ and ime_reconvert._rank(f) <= OTHER_FACE for f in raw_):
                    usual, others = [one_], []
            except Exception:
                pass
        if len(usual) > 1 and not others and os.environ.get('CN_LATTICE_OWN_RARE') != '0':
            # 本人の語で珍しい表記（順位が OTHER_FACE より後ろ）が並んだだけなら、一般に身近な表記が1つなら決める
            # （使うほど直らなくなる形にしない・2026-11-05 挙動関連担当の PC の測り: 411 と 717 の2つで止まっていた）
            common = [f for f in usual if ime_reconvert._rank(f) <= COMMON_FACE]
            if len(common) == 1 and all(f in common or ime_reconvert._rank(f) > OTHER_FACE for f in usual):
                usual = common
        # 迷う表記がどれも和語（はし → 橋・箸・端、すき → 好き・隙）なら、どれに決まってもかなのまま（和語はかなのまま・
        # うに 11-01）。迷いの紫を付けない。CN_LATTICE_AMBIG_WAGO=0
        if (len(usual) > 1 or others) and os.environ.get('CN_LATTICE_AMBIG_WAGO') != '0':
            try:
                import kana_keep as _kk
                if all(not _kk.is_kango(f, rd) for f in usual + others):
                    n += 1
                    continue
            except Exception:
                pass
        # 迷う表記がどれも漢字1字の語（ぎょう → 行・業）なら、同じ読みの1字の語はいくらでも在り、迷うのは書き手の
        # 打ち違いではなく読みの側。かなのまま紫にしない（2026-11-20 補正担当、うに 誤判定タブの正しい文。
        # 判断 POLICY.md F1）。CN_LATTICE_AMBIG_ONE_KANJI=0 で前のまま
        # ただし、並びの中で前の語が内容語（かいす｜せき の 介す: 動詞）のすぐ後ろの1字の語は、打ち違いの並びを格子が
        # 切った残りのことが多い（解析→かいすせき が紫も無く残っていた・2026-11-22 うに 147行）。前が機能語か並びの頭の
        # 時だけ紫にしない。CN_LATTICE_ONE_KANJI_AFTER_WORD=0 で前のまま
        if ((len(usual) > 1 or others) and os.environ.get('CN_LATTICE_AMBIG_ONE_KANJI') != '0'
                and all(len(f) == 1 and '一' <= f <= '鿿' for f in usual + others)
                and (os.environ.get('CN_LATTICE_ONE_KANJI_AFTER_WORD') == '0' or n == 0
                     or spans[n - 1][4] in ('助詞', '助動詞', '記号', '接頭詞'))):
            n += 1
            continue
        # 表記が決まらない漢語の名詞（かいだん → 階段・会談・怪談）も、すぐ後ろの 格助詞＋述語 と組む例が Tatoeba の組の
        # 表に在る表記が1つだけ（を｜階段｜上る）なら、その表記に決める（決めるか紫・かなだけの行も漢語は漢字。2026-12-10
        # 正しい文の紫の担当、作ったかなだけの正しい文 かいだんでころばないようにね に紫）。CN_LATTICE_AMBIG_CASE_PAIR=0 で前のまま
        if ((len(usual) > 1 or others) and n + 2 < len(spans) and spans[n + 1][4] == '助詞'
                and spans[n + 1][3] in ('を', 'が', 'に', 'で', 'へ', 'と', 'から')
                and spans[n + 2][4] in ('動詞', '形容詞') and fits(n, n)
                and os.environ.get('CN_LATTICE_AMBIG_CASE_PAIR') != '0'):
            pick = _case_pair_face(rd, spans[n + 1][3], spans[n + 2][2], store, dict_index, LK)
            try:
                import kana_keep as _kk
                if pick is not None and pick in usual + others and _kk.is_kango(pick, rd):
                    out.append((a + s, a + e, pick))
                    n += 1
                    continue
            except Exception:
                pass
        if (len(usual) > 1 or others) and doubts is not None and fits(n, n) \
                and os.environ.get('CN_LATTICE_AMBIG_PURPLE') != '0':
            # 表記が決まらない名詞（こうえん → 公園・講演）は、かなのまま黙らず紫（決めるか紫・うに 10-18）。
            # ほかの名詞は置く（2026-11-05 挙動関連担当の PC の測り: 2語目が決まらず行ごと止まる）。CN_LATTICE_AMBIG_PURPLE=0
            doubts.append((a + s, a + e))
            n += 1
            continue
        if len(usual) != 1 or others or not fits(n, n):
            return []
        out.append((a + s, a + e, usual[0]))
        n += 1
    return out


def _case_pair_face(rd, case, pred_face, store, dict_index, LK):
    """読み rd の名詞の表記のうち、格 case と述語 pred_face（の言い切りの形）と組む例が Tatoeba の組の表に在るものが
    1つだけならそれ。無いか2つ以上なら None。"""
    try:
        import gzip
        import json
        from functools import lru_cache
        from morphology import tokenize
    except Exception:
        return None
    bases = set()
    for probe in (pred_face, pred_face + 'て'):
        toks = [t for t in tokenize(probe) if t.pos in ('動詞', '形容詞')]
        if toks and toks[0].start == 0:
            bases.add(getattr(toks[0], 'base_form', '') or toks[0].surface)
    if not bases:
        return None
    faces, _own = _everyday_faces(rd, store, dict_index, LK)
    hit = [f for f in faces if any(_tatoeba_pair(case, f, b) for b in bases)]
    return hit[0] if len(hit) == 1 else None


_PAIRS = None


def _tatoeba_pair(case, noun, pred):
    global _PAIRS
    if _PAIRS is None:
        _PAIRS = {}
        here = os.path.dirname(os.path.abspath(__file__))
        for fn in ('tatoeba_pairs.json.gz', 'tatoeba_case.json.gz'):
            try:
                import gzip
                import json
                with gzip.open(os.path.join(here, fn), 'rt', encoding='utf-8') as f:
                    _PAIRS.update(json.load(f).get('pairs') or {})
            except Exception:
                pass
    return _PAIRS.get(f'{case}\t{noun}\t{pred}', 0) > 0


def _inflected_here(s, e, toks):
    """[s, e) が、行の解析で ちょうど 用言＋助動詞（し｜ない・いたく｜ない）に切れているか。かなの文法の説明が用言と
    助動詞の並びで、格子だけが同じ読みの名詞（しない → 市内）に組んだ所は、書くつもりの用言のかな（2026-11-02 うに
    「しないデータ」が名詞に替わった）。名詞を置かない。"""
    inside = [t for t in toks if s <= t.start and t.end <= e]
    if not inside or inside[0].start != s or inside[-1].end != e:
        return False
    if any(t.start < s < t.end or t.start < e < t.end for t in toks):
        return False
    # 後ろがすぐ格助詞の を・が（しゃし｜ん｜を）なら、用言の言い切りではない（用言は の なしに を・が を取らない）。
    # 行の解析がかなの名詞を用言に切り損ねた形。CN_LATTICE_INFL_CASE=0
    if __import__('os').environ.get('CN_LATTICE_INFL_CASE') != '0' \
            and any(t.start == e and t.pos == '助詞' and t.surface in ('を', 'が') and '格助詞' in (t.pos_sub or '')
                    for t in toks):
        return False
    # 用言の後に助詞が続く所（ない｜か の ないか → 内科）も同じ（2026-11-02 うに「問題がないか」）
    if len(inside) >= 2 and inside[0].pos in ('動詞', '形容詞') and all(t.pos in ('助動詞', '助詞') for t in inside[1:]):
        return True
    # 用言の後ろの説明の ん・の（いい｜ん｜だ・行く｜ん｜です）も、用言の続き（2026-11-03 うに 未解決タブ: 言い切りの
    # 用言＋んだ を同じ読みの名詞にした）
    if len(inside) >= 2 and inside[0].pos in ('動詞', '形容詞') and inside[-1].surface in ('ん', 'の') \
            and all(t.pos in ('助動詞', '助詞') for t in inside[1:-1]) \
            and __import__('os').environ.get('CN_LATTICE_NODA') != '0':
        return True
    # て・で の直後の補助動詞（付いて｜しまい・書いて｜おく・見て｜いる）は用言の続き。同じ読みの名詞（姉妹）を置かない
    # （2026-11-07 うにの未解決タブ）。CN_LATTICE_TE_AUX=0 で前のまま
    if (__import__('os').environ.get('CN_LATTICE_TE_AUX') != '0' and inside[0].pos == '動詞'
            and (inside[0].pos_sub or '').startswith('非自立')
            and all(t.pos in ('助動詞', '助詞') for t in inside[1:])
            and any(t.end == s and t.surface in ('て', 'で') and '接続助詞' in (t.pos_sub or '') for t in toks)):
        return True
    # 助詞・助動詞だけに切れる所（ない｜か｜と の かと）を、格子が同じ読みの名詞（過渡）に組んだ形も書くつもりのかな
    return all(t.pos in ('助詞', '助動詞') for t in inside)


_CASE_HEADS = frozenset(('は', 'が', 'を', 'に', 'で', 'と', 'も', 'の', 'へ', 'から', 'まで', 'より'))


def propose(text, store, dict_index, surrounding=(), _skip=()):
    """[(start, end, 置く表記)] と 紫 [(start, end)]。置く表記は今までの置き方の候補の先頭。"""
    try:
        import reading_lattice as lat
        import last_keystroke as LK
    except Exception:
        return [], []
    places, doubts = [], []
    try:
        import pos_grammar
    except Exception:
        return [], []
    # 置くのは、文節の頭から始まるかなの並びだけ（行頭・記号の後・助詞の後）。漢字の語の尻尾に続くかな
    # （思ったより の たより・誤りがないか の がないか・食べてください の ください）は語の続きなので触らない
    try:
        import morphology
        toks_all = list(morphology.tokenize(text))
        starts = {0} | {t.end for t in toks_all if t.pos in ('助詞', '記号')}
        # 漢字で書いた用言の言い切り・連体の形（新しい｜ぷろじぇくと）の後ろも文節の頭。CN_LATTICE_AFTER_PRED=0
        if os.environ.get('CN_LATTICE_AFTER_PRED') != '0':
            starts |= {t.end for t in toks_all if t.pos in ('形容詞', '動詞') and t.infl_form == '基本形'
                       and any(_kanji(c) for c in t.surface) and (t.pos_sub or '') == '自立'}
            # 断定の で（おちそう｜で｜しんぱい）の後ろも文節の頭
            starts |= {t.end for t in toks_all if t.pos == '助動詞' and t.surface == 'で'}
        # 片仮名の語のすぐ後ろのかな（デバッグ｜めにゅー）も文節の頭と見る（送り仮名ではない）。CN_LATTICE_AFTER_KATA=0
        if os.environ.get('CN_LATTICE_AFTER_KATA') != '0':
            _gram = {t.start for t in toks_all if t.pos in ('助詞', '助動詞')}
            for _a0, _b0 in kana_runs(text):
                if _a0 > 0 and text[_a0] != 'ー' and 'ァ' <= text[_a0 - 1] <= 'ヶ' and _a0 not in _gram:
                    try:
                        _r0 = lat.best(text[_a0:_b0])
                    except Exception:
                        _r0 = None
                    # 格子が助詞・助動詞から読む並び（アプリ｜は…）は頭にしない
                    # 頭の1字が助詞の字（テレビ｜は｜いちじかん）で、残りが格子で語から読めるなら、その字は片仮名の名詞に付く
                    # 助詞と見て、頭はその後ろ（2026-12-10 正しい文の紫の担当、作ったかなだけの正しい文
                    # てれびはいちじかんまで → テレビ配置時間まで）。CN_LATTICE_AFTER_KATA_PARTICLE=0 で前のまま
                    if (os.environ.get('CN_LATTICE_AFTER_KATA_PARTICLE') != '0' and text[_a0] in _CASE_HEADS
                            and _b0 - _a0 > MIN_WORD + 1):
                        try:
                            _r1 = lat.best(text[_a0 + 1:_b0])
                        except Exception:
                            _r1 = None
                        if _r1 is not None and _r1.words and _r1.words[0][2] not in ('助詞', '助動詞'):
                            starts.add(_a0 + 1)
                            continue
                    if _r0 is not None and _r0.words and _r0.words[0][2] not in ('助詞', '助動詞'):
                        starts.add(_a0)
        # 漢字の語のすぐ後ろのかなの並びが、格子で助詞から読む形（週末｜は｜かぞく…）なら、その助詞の後ろも文節の頭
        # （行の解析がかなを はか｜ぞ｜く と切り損ねて、助詞の後ろが頭にならなかった）。CN_LATTICE_HEAD_PARTICLE=0
        if os.environ.get('CN_LATTICE_HEAD_PARTICLE') != '0':
            for _a0, _b0 in kana_runs(text):
                if _a0 > 0 and _kanji(text[_a0 - 1]) and _b0 - _a0 > MIN_WORD + 1:
                    try:
                        _r0 = lat.best(text[_a0:_b0])
                    except Exception:
                        _r0 = None
                    if _r0 is not None and _r0.words and _r0.words[0][2] == '助詞' \
                            and _r0.words[0][1] in _CASE_HEADS:
                        starts.add(_a0 + len(_r0.words[0][1]))
    except Exception:
        return [], []
    if _skip:
        starts -= set(_skip)
    chosen_p = {}
    for a0, b in kana_runs(text):
        # 並びの中の文節の頭（の｜ほせい の ほせい）から後ろを見る。左の頭から順に、説明の付かない最初の並び
        a, kana = None, None
        for p in sorted(x for x in starts if a0 <= x < b):
            if b - p < MIN_WORD + 1:
                break
            # かなの文法で説明の付く並び（よい・おいしい・している・いとこの）は書くつもりで書いたかな。触らない。
            # 説明の付かない並び（ほせい・じに）だけ、区切りを格子で決める
            try:
                explained = pos_grammar.explain_kana_run(text[p:b])
            except Exception:
                explained = True
            a, kana = p, text[p:b]
            chosen_p[(a0, b)] = p
            # 頭から説明の付く並び（は｜すいぞくかんに）は、かなで書くのが普通の語（助詞・形式名詞・用言）はかなのまま、
            # 漢字で書くのが普通の名詞だけを置く（うに 10-31「かなだけの行も、漢字にするべき部分は漢字に」）
            break
        if a is None:
            continue
        # 説明の付かない並びの頭が、そのまま片仮名にすると身近な片仮名の語（表の順位 KATA_COMMON 以内）になり、伸ばしか
        # 半濁音を含み（ぽけもん）、残りが助詞などで説明の付くなら、格子が語を知らなくても片仮名で置く（2026-11-17 うに:
        # 11/14 まで紫の無かった行に紫。格子は ぽ｜褻｜門 と読む）。CN_LATTICE_KATA_WHOLE=0 で前のまま
        if not explained and os.environ.get('CN_LATTICE_KATA_WHOLE') != '0':
            hit = _kata_whole(kana)
            if hit is not None:
                places.append((a, a + hit[0], hit[1]))
                continue
        if a == a0:
            hit = _kata_verb(kana)
            if hit is not None:
                places.append((a, a + hit[0], hit[1]))
                continue
        try:
            r = lat.best(kana)
        except Exception:
            continue
        if r is None or not r.words:
            continue
        # 文節の頭が助詞・助動詞から始まる切り方（た｜伏せ）は切り方そのものが成り立たない。置かない
        if r.words[0][2] in ('助詞', '助動詞'):
            continue
        at = 0
        spans = []
        for face, rd, pos, _ed in r.words:
            spans.append((at, at + len(rd), face, rd, pos))
            at += len(rd)
        if at != len(kana):
            continue
        run_places = []
        whole = True     # 格子が漢字と見た語を1つでも置けなければ、この並びは置かない（他｜伏せ の 伏せ だけ置く形を避ける）
        if explained:
            got = [x for x in _explained_nouns(a, spans, store, dict_index, LK, text[a - 1:a] if a else '', doubts)
                   if not _inflected_here(x[0], x[1], toks_all)]
            if not _IN_ALT and os.environ.get('CN_LATTICE_KEY_ALT') != '0':
                alt = _key_alt(text, a, b, kana, spans, sorted(got), store, dict_index, surrounding, _skip)
                if alt is not None:
                    places.append(alt)
                    continue
            places.extend(got)
            # 説明の付く並びでも、伸ばし・半濁音を含む身近な外来語の名詞（こーひー）は片仮名で置く。CN_LATTICE_KATA_ALONE=0
            if os.environ.get('CN_LATTICE_KATA_ALONE') != '0':
                def kata_ok(face, pos):
                    return bool(face) and all('ァ' <= c <= 'ヶ' or c == 'ー' for c in face) and pos == '名詞'
                # 続いた片仮名の語（すまーと｜ふぉん）はまとめて見る。どれも身近な外来語で、どれかが伸ばし・半濁音を含み、
                # 後ろが助詞・助動詞・並びの終わりのときだけ置く（スマート だけ置いて ふぉん を残さない）
                n_ = 0
                while n_ < len(spans):
                    if not kata_ok(spans[n_][2], spans[n_][4]):
                        n_ += 1
                        continue
                    m_ = n_
                    while m_ < len(spans) and kata_ok(spans[m_][2], spans[m_][4]):
                        m_ += 1
                    chain = spans[n_:m_]
                    nxt = spans[m_] if m_ < len(spans) else None
                    x0, x1 = a + chain[0][0], a + chain[-1][1]
                    if (all(_kata_common(c[2]) for c in chain) and x1 - x0 >= 3
                            and any(c in 'ーぱぴぷぺぽ' for c in text[x0:x1])
                            and (nxt is None or nxt[4] in ('助詞', '助動詞'))
                            and not any(g[0] < x1 and x0 < g[1] for g in got)):
                        places.extend((a + c[0], a + c[1], c[2]) for c in chain)
                    n_ = m_
            continue
        kata = []
        seg_of, sg = [], 0
        for _w in spans:
            if _w[4] in ('助詞', '助動詞'):
                sg += 1
            seg_of.append(sg)
        bad_seg = set()
        for _k, (s, e, face, rd, pos) in enumerate(spans):
            if _SEGMENT_ON and seg_of[_k] in bad_seg:
                continue
            if (os.environ.get('CN_LATTICE_KATAKANA') != '0' and face and all('ァ' <= c <= 'ヶ' or c == 'ー' for c in face)
                    and pos == '名詞' and len(rd) >= MIN_WORD and _kata_common(face)):
                # 外来語の名詞（にゅうりょくみす の ミス）は片仮名で置く（うに 11-01「外来語は片仮名に」）。漢字の語と
                # 一緒に置くときだけ（片仮名の語だけの並びは、平仮名の語の読み違いのことがある: ねこ）
                kata.append((a + s, a + e, face))
                continue
            if not any(_kanji(c) for c in face):
                # かなのままの内容の語（すいぞ｜区間 の すいぞ）が残る切り方は、切り方そのものが怪しい。置かない
                # 名詞のすぐ後ろの する（せいり｜する: サ変の名詞＋する）は内容の語ではない。CN_LATTICE_SURU=0
                if pos == '動詞' and rd == 'する' and face == rd and s > 0 \
                        and os.environ.get('CN_LATTICE_SURU') != '0' \
                        and any(x[1] == s and x[4] == '名詞' for x in spans):
                    continue
                # 格子がかなの表記で読む用言（とっ｜た）は和語の用言でかなのまま。並びは諦めない（漢字の用言と同じ）。
                # 後ろが助詞・助動詞か並びの終わりのときだけ。CN_LATTICE_KANA_VERB=0
                if (pos in ('動詞', '形容詞') and os.environ.get('CN_LATTICE_KANA_VERB') != '0'
                        and all(x[4] in ('助詞', '助動詞') for x in spans if x[0] == e)):
                    continue
                if _KANA_FUNC_ON and (pos in _KANA_FUNC_POS or (pos == '名詞' and rd in _FORMAL_NOUNS)):
                    # かなで書くのが普通の副詞・連体詞・接続詞（ゆっくり・この）と形式名詞（こと・よう）は、かなのまま残して
                    # 並びのほかの名詞は置く（2026-11-21 作り例の正しいかなの文: この1語のために行全体がかなのまま・紫）。
                    # CN_LATTICE_KANA_FUNC=0 で前のまま
                    continue
                if pos not in ('助詞', '助動詞') and len(rd) >= MIN_WORD:
                    if _SEGMENT_ON:
                        bad_seg.add(seg_of[_k]); _SEG_LOG is not None and _SEG_LOG.append((1, face, rd, pos))
                        continue
                    whole = False
                    break
                continue
            # 1字の読みの用言（き｜た・み｜て）も、すぐ後ろが助動詞か て・で なら用言の形。CN_LATTICE_VERB_ONE=0
            if pos == '動詞' and len(rd) == 1 and os.environ.get('CN_LATTICE_VERB_ONE') != '0' \
                    and any(x[0] == e and (x[4] == '助動詞' or (x[4] == '助詞' and x[3] in ('て', 'で'))) for x in spans):
                continue
            if pos in ('動詞', '形容詞') and len(rd) >= MIN_WORD and os.environ.get('CN_LATTICE_VERB_KANA') != '0':
                # 用言（よむ・かい）はかなのまま（和語はかなのまま・うに 11-01）。並び全体は諦めず、続く名詞は置く
                # （2026-11-05 挙動関連担当の PC の測り: 用言＋名詞＋助詞＋用言 の行が漢字にならない）。CN_LATTICE_VERB_KANA=0
                continue
            if _KANA_FUNC_ON and pos in _KANA_FUNC_POS and len(rd) >= MIN_WORD:
                # 漢字の表記もある副詞（すこし・あらためて）は、かなのまま残して並びの名詞は置く。CN_LATTICE_KANA_FUNC=0
                continue
            if pos not in _CONTENT_POS or len(rd) < MIN_WORD:
                if _SEGMENT_ON:
                    bad_seg.add(seg_of[_k]); _SEG_LOG is not None and _SEG_LOG.append((2, face, rd, pos))
                    continue
                whole = False
                break
            # 表記は今までの置き方の候補（本人の語彙→辞書→身近さの門）。格子の表記はそのまま使わない
            try:
                faces = LK._kanji_choices(rd, store, dict_index)
            except Exception:
                faces = []
            # 身近さの門は今までの置き方と同じ（本人の語は置く・表に無い2字の漢語は置かない）
            own = _own_kept(rd, set(LK._own_faces(rd, store)))
            raw = faces
            faces = [f for f in faces if f in own or (not LK._not_everyday_kango(f) and LK._kango_reads_as(f, rd))]
            if not faces and raw and raw[0] == face and len(raw) == 1 and len(rd) >= 3 \
                    and os.environ.get('CN_LATTICE_RARE_SKIP') != '0':
                # 格子の語が辞書でもその読みの唯一の表記（ぎだい → 議題）で、身近さの門だけを通らない語は、その語だけかなのまま
                # にして、並びのほかの身近な語（明日・会議・整理）は置く（区切りは確か。1語のために行全体をかなのまま・紫に
                # しない）。CN_LATTICE_RARE_SKIP=0 で前のまま
                continue
            if not faces:
                # 格子が珍しい漢字の語（みす → 御簾）に読んだ所でも、読みの片仮名が身近な外来語（ミス）なら片仮名で置く
                # （漢字の語と一緒に置くときだけ・下の run_places）。2026-11-06 PC の測り: ローマ字の かなだけの行で
                # 入力ミスを… が漢字にならない。CN_LATTICE_KATA_FALLBACK=0 で前のまま
                if _kata_fallback(face, rd, a, s, e, kata):
                    continue
                if _SEGMENT_ON:
                    bad_seg.add(seg_of[_k]); _SEG_LOG is not None and _SEG_LOG.append((3, face, rd, pos))
                    continue
                whole = False
                break
            # 名詞には送り仮名の付く表記（ほん → 掘ん）を選ばない（2026-11-05 挙動関連担当の PC の測り）
            whole_kanji = [f for f in faces if all(_kanji(c) for c in f)]
            if whole_kanji and os.environ.get('CN_LATTICE_NOUN_FACE') != '0':
                faces = whole_kanji
            chosen = faces[0]
            # 表記の候補が2つ以上（提示・定時）なら、すぐ後ろの 格助詞＋述語 と組む例が Tatoeba の組の表に在る表記が1つだけの
            # 時、その表記にする（で｜定時｜上がる。2026-12-10 正しい文の紫の担当、作ったかなだけの正しい文
            # きょうはていじであがります → 提示で）。CN_LATTICE_RUN_CASE_PAIR=0 で前のまま
            if (os.environ.get('CN_LATTICE_RUN_CASE_PAIR') != '0' and pos == '名詞' and len(faces) > 1
                    and _k + 2 < len(spans) and spans[_k + 1][4] == '助詞'
                    and spans[_k + 1][3] in ('を', 'が', 'に', 'で', 'へ', 'と', 'から')
                    and spans[_k + 2][4] in ('動詞', '形容詞')):
                _pick = _case_pair_face(rd, spans[_k + 1][3], spans[_k + 2][2], store, dict_index, LK)
                if _pick is not None and _pick in faces and _pick != chosen:
                    run_places.append((a + s, a + e, _pick))
                    continue
            # 名詞のすぐ後ろ（複合語の後ろの要素）に時を表す名詞（昨日・明日: 副詞にもなる名詞）は来ない。候補の先頭がそれで、
            # 格子の表記（機能）が候補の中にあり時の名詞でなければ、格子の表記にする（ほんやく｜きのう → 翻訳＋機能）。
            # CN_LATTICE_NO_TIME_TAIL=0 で前のまま
            if (chosen != face and face in faces and run_places and run_places[-1][1] == a + s
                    and os.environ.get('CN_LATTICE_NO_TIME_TAIL') != '0'
                    and _time_noun(chosen) and not _time_noun(face)):
                chosen = face
            # 格子の表記と候補の先頭の漢字が食い違うなら、区切りは同じでも語が決まらない＝置かない
            if {c for c in chosen if _kanji(c)} != {c for c in face if _kanji(c)}:
                # 漢字1字の語（かいぎ｜しつ の しつ: 候補の先頭は 悉）は1字では決まらない。すぐ前に置く名詞と
                # つないだ読みが辞書の1語（会議室）になり、格子の表記と同じなら、つないで置く。CN_LATTICE_JOIN_FIRST=0
                if (len(face) == 1 and _kanji(face) and run_places and run_places[-1][1] == a + s
                        and os.environ.get('CN_LATTICE_JOIN_FIRST') != '0'):
                    q = run_places[-1]
                    try:
                        j = LK._kanji_choices(text[q[0]:a + e], store, dict_index)
                    except Exception:
                        j = []
                    if j and j[0] == q[2] + face:
                        run_places[-1] = (q[0], a + e, j[0])
                        continue
                if _kata_fallback(face, rd, a, s, e, kata):
                    continue
                if _SEGMENT_ON:
                    bad_seg.add(seg_of[_k]); _SEG_LOG is not None and _SEG_LOG.append((4, face, rd, pos))
                    continue
                whole = False
                break
            run_places.append((a + s, a + e, chosen))
        if _SEGMENT_ON and bad_seg:
            # 格子の語を置けなかった文節（助詞・助動詞で区切った所）だけかなのまま残し、ほかの文節の語は置く
            # （こんどの｜どようびに｜ひっこしをします: 1語のために行全体がかなのまま・紫になっていた。2026-11-21
            # 作り例1948行で正しいかなの文148行の半分に紫）。置けなかった文節に掛かる語は置かない
            bad_rng = [(a + x[0], a + x[1]) for k_, x in enumerate(spans) if seg_of[k_] in bad_seg]
            run_places = [q for q in run_places if not any(lo_ < q[1] and q[0] < hi_ for lo_, hi_ in bad_rng)]
            if run_places:
                _BAD_RANGES.extend(bad_rng)
            kata = [q for q in kata if not any(lo_ < q[1] and q[0] < hi_ for lo_, hi_ in bad_rng)]
            if not run_places:
                whole = False
        # 名詞＋漢字1字の名詞（せいきゅう｜しょ → 請求＋署）は、つないだ読みが辞書の1語（請求書）ならそれにする
        # （1字の表記は 署・書・所 と決まらない）。CN_LATTICE_JOIN_ONE=0 で前のまま
        if whole and len(run_places) > 1 and os.environ.get('CN_LATTICE_JOIN_ONE') != '0':
            merged = [run_places[0]]
            for p in run_places[1:]:
                q = merged[-1]
                if q[1] == p[0] and len(p[2]) == 1 and all(_kanji(c) for c in q[2] + p[2]):
                    try:
                        j = LK._kanji_choices(text[q[0]:p[1]], store, dict_index)
                    except Exception:
                        j = []
                    if j and len(j[0]) == len(q[2]) + 1 and j[0].startswith(q[2]) and all(_kanji(c) for c in j[0]):
                        merged[-1] = (q[0], p[1], j[0])
                        continue
                merged.append(p)
            run_places = merged
            # つないでも辞書の1語にならない、名詞のすぐ後ろの漢字1字（見積もり｜署）は表記が決まらない（署・書・所）。
            # 並びは置かず紫にする。CN_LATTICE_LONE_ONE=0
            if os.environ.get('CN_LATTICE_LONE_ONE') != '0':
                lone = [p for k_, p in enumerate(run_places) if k_ > 0 and run_places[k_ - 1][1] == p[0]
                        and len(p[2]) == 1 and _kanji(p[2])]
                if lone:
                    whole = False
                    doubts.extend((p[0], p[1]) for p in lone)
        if whole and run_places and os.environ.get('CN_LATTICE_RUN_INFLECTED') != '0':
            # 行の解析が用言＋助詞と切る所（かい｜て｜から を 買い手 に）は、説明の付く並びと同じく置かない
            # （て・で で終わる所＝用言のて形だけ。ほかは行の解析がかなの行を切り損ねる: 先日・予算 を落としていた）
            run_places = [x for x in run_places if not (text[x[1] - 1] in 'てで' and _inflected_here(x[0], x[1], toks_all))]
        if whole and run_places and os.environ.get('CN_LATTICE_KEY_ALT') != '0':
            alt = None if _IN_ALT else _key_alt(text, a, b, kana, spans, run_places, store, dict_index,
                                                 surrounding, _skip)
            if alt is not None:
                places.append(alt)
                continue
        if whole and run_places:
            places.extend(run_places + kata)
        elif whole:
            # 漢字の語が無くても、伸ばし（めにゅー・こーひー）か半濁音（ぱそこん）を含む身近な外来語は片仮名で置く
            # （平仮名の語の読み違い ねこ→ネコ は伸ばしも半濁音も無い）。CN_LATTICE_KATA_ALONE=0 で前のまま
            if os.environ.get('CN_LATTICE_KATA_ALONE') != '0':
                kata = [x for x in kata if x[1] - x[0] >= 3
                        and any(c in 'ーぱぴぷぺぽ' for c in text[x[0]:x[1]])]
                places.extend(kata)
    # 並びの最初の文節の頭から何も置けず紫も無い並び（試験に｜おちそうで｜しんぱい: 格子が おちそうでしんぱい を
    # 読み損ねた）は、次の文節の頭から見直す（後ろの名詞 しんぱい を置く）。CN_LATTICE_NEXT_HEAD=0
    if os.environ.get('CN_LATTICE_NEXT_HEAD') != '0' and len(_skip) < 3:
        # 置いた所・紫の所の後ろに、まだ見ていない文節の頭があれば、そこから後ろを見直す（試験｜に｜おちそうで｜しんぱい）
        retry, skip = [], set(_skip)
        for (a0, b), p in chosen_p.items():
            got_ = [x[1] for x in places + doubts if a0 <= x[0] < b]
            last = max(got_) if got_ else p + 1
            q = min((q for q in starts if q >= last and q > p and b - q >= MIN_WORD + 1), default=None)
            if q is None:
                continue
            retry.append((q, b))
            skip |= {x for x in starts if a0 <= x < q}
        if retry:
            try:
                sp, sd = propose(text, store, dict_index, surrounding, tuple(sorted(skip)))
            except Exception:
                sp, sd = [], []
            places.extend(x for x in sp if any(q <= x[0] and x[1] <= b for q, b in retry))
            doubts.extend(x for x in sd if any(q <= x[0] and x[1] <= b for q, b in retry))
    if doubts and os.environ.get('CN_LATTICE_AMBIG_PURPLE') != '0':
        # 行の解析が用言と読む所（書いて｜あん｜の の あん: ある の縮まった形）は、格子の名詞の迷いではない
        doubts = [d for d in doubts
                  if not any(t.start == d[0] and t.pos in ('動詞', '形容詞', '助動詞', '助詞') for t in toks_all)]
        # 用言の語の中に収まる所（読んでてく**ださい**: ください の中の さい）も、名詞の迷いではない。CN_LATTICE_INSIDE_VERB=0
        if os.environ.get('CN_LATTICE_INSIDE_VERB') != '0':
            doubts = [d for d in doubts
                      if not any(t.start <= d[0] and d[1] <= t.end and len(t.surface) > d[1] - d[0]
                                 and (t.pos in ('動詞', '形容詞', '助動詞')
                                      # 漢字を含む語の中のかな（**やり**方・**お**昼）も、名詞の迷いではない
                                      or any('一' <= c <= '鿿' for c in t.surface))
                                 for t in toks_all)]
        # 行の解析で、迷いの所に掛かる語がどれも名詞でない（副詞・用言・機能語・形式名詞: どうにか・こと｜ない・
        # でかく｜なり）なら、格子が接頭詞や名詞に切った読みの迷いで、書いた語の迷いではない（2026-11-08 補正担当の
        # 正しい文の試し）。CN_LATTICE_NOUNLESS=0 で前のまま
        if os.environ.get('CN_LATTICE_NOUNLESS') != '0':
            def _nounless(d):
                over = [t for t in toks_all if t.start < d[1] and d[0] < t.end]
                if not over:
                    return False
                for t in over:
                    if t.pos == '名詞' and not (t.pos_sub or '').startswith('非自立'):
                        return False
                    if t.pos in ('接頭詞', '記号', 'フィラー', '感動詞'):
                        return False
                return any(t.pos in ('副詞', '形容詞', '動詞') and len(t.surface) >= 2 for t in over)
            doubts = [d for d in doubts if not _nounless(d)]
        # 行の解析がちょうどその所を形式名詞（名詞・非自立: ふり・ところ・ため）と読むなら、かなで書くのが普通の語で、
        # 表記の迷いではない（金持ちのふりをする が紫になっていた・2026-11-09）。CN_LATTICE_FORMAL_NOUN=0 で前のまま
        if os.environ.get('CN_LATTICE_FORMAL_NOUN') != '0':
            doubts = [d for d in doubts
                      if not any(t.start == d[0] and t.end == d[1] and t.pos == '名詞'
                                 and (t.pos_sub or '').startswith('非自立') for t in toks_all)]
            # 行の解析で、迷いの所に掛かる語がどれも 形式名詞・接尾（さん・こと）か 助詞・助動詞 なら、格子が機能語の並び
            # を別の名詞（こと｜しか → 今年・さん → 三）と読んだ迷いで、書いた語の迷いではない（ジャクソンさん の さん・
            # のことしか が紫になっていた・2026-11-09）。CN_LATTICE_FUNC_ONLY=0 で前のまま
            if os.environ.get('CN_LATTICE_FUNC_ONLY') != '0':
                def _func_only(d):
                    over = [t for t in toks_all if t.start < d[1] and d[0] < t.end]
                    return bool(over) and all(
                        t.pos in ('助詞', '助動詞') or (t.pos == '名詞' and (t.pos_sub or '').startswith(('非自立', '接尾')))
                        for t in over)
                doubts = [d for d in doubts if not _func_only(d)]
    return places, doubts


KEY_ALT_MARGIN = int(os.environ.get('CN_LATTICE_KEY_ALT_MARGIN', '1000'))
_IN_ALT = False
_ALT_BAD_POS = ('未知', 'フィラー', '感動詞', '副詞', '接頭詞', '記号')


def ka_suffix_line(line, result):
    """答えの側: かなだけの1語の行（きょだいか）を 漢語＋か（巨大か）にした答えは、か を接尾の 化 にする（巨大化）。
    問いの か は文の終わりに付くもので、1語だけの行の 漢語＋か は 化 と読む（2026-12-13 うに 隣接キーのタブ、
    CN_LATTICE_KA_SUFFIX=0 で前のまま）。"""
    if os.environ.get('CN_LATTICE_KA_SUFFIX') == '0' or not isinstance(result, dict) or not isinstance(line, str):
        return result
    body = line.strip()
    done = result.get('corrected') or line
    if (len(body) < 3 or body != line or not body.endswith('か') or not all(_hira(c) for c in body)
            or result.get('odd_spans') or not done.endswith('か')):
        return result
    face = done[:-1]
    if len(face) < 2 or not all(_kanji(c) for c in face):
        return result
    try:
        if _reading_of(face) != body[:-1]:
            return result
    except Exception:
        return result
    out = dict(result)
    out.update({'corrected': face + '化', 'changed': True, 'spans': [[0, len(face) + 1]],
                'original_spans': [[0, len(body)]], 'details': [[body, face + '化', 'かな入力']]})
    return out


def _key_alt(text, a, b, kana, spans, run_places, store, dict_index, surrounding, _skip):
    """名詞だけの並び（やがい｜ぶんしょう → 野外＋文章）で、続いた名詞の組が辞書の1語でも身近な語でもないとき、並び全体を
    1打違い（隣のキー）に打ち直した読みを同じ置き方で置いてみる。置いた形が名詞で終わる句（形容詞・連体の形＋名詞:
    ながい文章）になり、行の自然さ（morphology.path_cost）が元の置き方より KEY_ALT_MARGIN 以上よく、二番とも離れて
    いれば、そちらで置く（うに 11-08「初期状態で補正できないなら直すべき」・本人の語彙に頼らない）。
    戻り値 (a, b, 置く表記) か None。CN_LATTICE_KEY_ALT=0 で見ない。"""
    if len(run_places) < 2 or any(x[4] != '名詞' for x in spans):
        return None
    if run_places[0][0] != a or run_places[-1][1] != b \
            or any(q[1] != p[0] for q, p in zip(run_places, run_places[1:])):
        return None
    try:
        import learned_gate
        import morphology
        from contextual_repair import key_repairs
    except Exception:
        return None
    if any(learned_gate._known_compound(q[2] + p[2]) for q, p in zip(run_places, run_places[1:])):
        return None
    here = ''.join(x[2] for x in run_places)
    try:
        base = morphology.path_cost(text[:a] + here + text[b:])
    except Exception:
        base = None
    if base is None:
        return None
    got = []
    for row in key_repairs(kana, text[a - 1:a] if a else '', text[b:b + 1]):
        rd = getattr(row, 'reading', row)
        if rd == kana or len(rd) != len(kana) or getattr(row, 'operation', '') != 'adjacent_substitution':
            continue
        alt_text = text[:a] + rd + text[b:]
        global _IN_ALT
        _IN_ALT = True
        try:
            sp, sd = propose(alt_text, store, dict_index, surrounding, _skip)
        except Exception:
            continue
        finally:
            _IN_ALT = False
        if any(a <= d[0] < b for d in sd):
            continue
        face = rd
        for s0, e0, f0 in sorted((x for x in sp if a <= x[0] and x[1] <= b), reverse=True):
            face = face[:s0 - a] + f0 + face[e0 - a:]
        faces_ = [face] if any(_kanji(c) for c in face) else []
        # 打ち直しが1つの名詞の中だけなら、ほかの名詞は元の置き方のまま、その名詞の所だけ打ち直した読み（かな）にした形も
        # 見る（やがい｜文章 → ながい｜文章: 打ち直した並びを置き直すと、語彙によっては 文章 が決まらない）
        diff = [k for k in range(len(rd)) if rd[k] != kana[k]]
        inside = [q for q in run_places if diff and q[0] - a <= diff[0] and diff[-1] < q[1] - a]
        if len(inside) == 1:
            q = inside[0]
            f2 = ''.join(rd[x[0] - a:x[1] - a] if x is q else x[2] for x in run_places)
            if f2 not in faces_ and any(_kanji(c) for c in f2):
                faces_.append(f2)
        for face in faces_:
            line2 = text[:a] + face + text[b:]
            try:
                toks = [t for t in morphology.tokenize(line2) if a <= t.start and t.end <= a + len(face)]
                cost = morphology.path_cost(line2)
            except Exception:
                continue
            if cost is None or not toks or toks[-1].pos != '名詞' or toks[0].pos in ('助詞', '助動詞'):
                continue
            if any(t.pos in _ALT_BAD_POS or (t.pos == '名詞' and len(t.surface) == 1 and not _kanji(t.surface))
                   for t in toks):
                continue
            got.append((cost, face))
    if not got:
        return None
    got.sort()
    if got[0][0] > base - KEY_ALT_MARGIN:
        return None
    if len(got) > 1 and got[1][0] - got[0][0] < KEY_ALT_MARGIN:
        return None
    return (a, b, got[0][1])


def _time_noun(face):
    """時を表す名詞（昨日・明日・先週: 解析の細分類が 副詞可能 の1語）か。"""
    try:
        import morphology
        toks = list(morphology.tokenize(face))
    except Exception:
        return False
    return len(toks) == 1 and toks[0].pos == '名詞' and toks[0].pos_sub == '副詞可能'


def _joined_word_ok(face, done, at, store, dict_index):
    """置く名詞 face と done[at:] に続く漢字の語をつないだ形が、辞書の語（またはその頭）か。"""
    try:
        import morphology
        import last_keystroke as LK
        from ime_reconvert import _freq
        toks = [t for t in morphology.tokenize(done[at:]) if t.start == 0]
        if not toks:
            return True
        t = toks[0]
        run = t.surface
        if not run or not all(_kanji(c) for c in run):
            return True
        rd = ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in (t.reading if t.has_reading else ''))
        wf = _freq() or {}
        joined = face + run
        if joined in wf:
            return True
        # 2字以上の漢字の語が続く（会議＋室 でなく 会議＋資料）ときは、別の語の並びとして普通
        if len(run) >= 2:
            return True
        frd = None
        return any(f == joined for f in (LK._kanji_choices(_reading_of(face) + rd, store, dict_index) or [])[:8])
    except Exception:
        return True


def _reading_of(face):
    try:
        import morphology
        return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c
                       for t in morphology.tokenize(face) for c in (t.reading if t.has_reading else t.surface))
    except Exception:
        return ''


def _kata_fallback(face, rd, a, s, e, kata):
    """格子が珍しい漢字の語（みす → 御簾）に読んだ名詞でも、読みの片仮名が身近な外来語（ミス）なら片仮名で置く。
    格子の表記がよく使う字（ばん → 版）なら外来語にしない。2026-11-06 PC の測り: ローマ字のかなだけの行で
    入力ミスを… が漢字にならない。CN_LATTICE_KATA_FALLBACK=0 で前のまま"""
    if os.environ.get('CN_LATTICE_KATA_FALLBACK') == '0' or len(rd) < MIN_WORD:
        return False
    try:
        import ime_reconvert
        if not any(_kanji(c) for c in face) or ime_reconvert._rank(face) <= OTHER_FACE:
            return False
    except Exception:
        return False
    kf = ''.join(chr(ord(c) + 0x60) if 'ぁ' <= c <= 'ゖ' else c for c in rd)
    if not _kata_common(kf):
        return False
    kata.append((a + s, a + e, kf))
    return True


def _adverb_word(rd):
    if os.environ.get('CN_LATTICE_PREFIX_ADVERB') == '0':
        return False
    try:
        from morphology import tokenize
        toks = list(tokenize(rd))
        return len(toks) == 1 and toks[0].pos == '副詞' and len(rd) >= 2
    except Exception:
        return False


def _joins_next(rd, nxt):
    """rd に後ろの読みの頭を足すと辞書の語になる（こう＋えん → 公園）か。なれば区切りが怪しい"""
    try:
        import ime_reconvert
        for k in range(1, len(nxt)):
            if ime_reconvert._dict_faces(rd + nxt[:k], 4):
                return True
    except Exception:
        return True
    return False


def _colloq_not_noun(rd):
    try:
        import pos_grammar
        from morphology import tokenize
        alt = rd
        for a, b in pos_grammar._COLLOQ_RETRY:
            if rd.startswith(a) or rd.endswith(a) or rd == a:
                alt = alt.replace(a, b)
        if alt == rd:
            return False
        toks = list(tokenize(alt))
        return bool(toks) and not any(t.pos == '名詞' for t in toks)
    except Exception:
        return False


def _wago_noun(face, rd):
    try:
        import kana_keep
        return not kana_keep.is_kango(face, rd)
    except Exception:
        return False


def _kata_whole(kana):
    """(長さ, 片仮名) か None。kana の頭の3字以上を片仮名にした形が身近な片仮名の語で、伸ばしか半濁音を含み、
    残りが空か文法で説明の付くかな。長いほうから見る。"""
    try:
        import pos_grammar
    except Exception:
        return None
    for n in range(len(kana), 2, -1):
        head, rest = kana[:n], kana[n:]
        if not any(c in 'ーぱぴぷぺぽ' for c in head) or not all('ぁ' <= c <= 'ゖ' or c == 'ー' for c in head):
            continue
        kata = ''.join(chr(ord(c) + 0x60) if 'ぁ' <= c <= 'ゖ' else c for c in head)
        if not _kata_common(kata):
            continue
        try:
            if rest and not pos_grammar.explain_kana_run(rest, after_kanji=True):
                continue
        except Exception:
            continue
        return n, kata
    return None


def _kata_verb(kana):
    """(長さ, 片仮名) か None。"""
    if os.environ.get('CN_LATTICE_KATA_VERB') != '0':
        # 片仮名の語＋る の動詞（みす｜って → ミスっても）。同梱の読みの表で「頭＋る」のただ1つの一番の表記が、頭を片仮名に
        # した形＋る で、後ろがら行の五段の活用の字（っ・ら・り・る・れ・ろ）なら、頭を片仮名で置く（2026-11-17 うにの
        # 未解決タブ・以前は直っていた行）。CN_LATTICE_KATA_VERB=0 で前のまま
        try:
            import last_keystroke as L
        except Exception:
            return None
        for n in range(len(kana) - 1, 1, -1):
            head, rest = kana[:n], kana[n:]
            if rest[:1] not in ('っ', 'ら', 'り', 'る', 'れ', 'ろ') or not all('ぁ' <= c <= 'ゖ' for c in head):
                continue
            kata = ''.join(chr(ord(c) + 0x60) for c in head)
            rows = L._seed_surfaces(head + 'る')
            if not rows:
                continue
            best = min(c for _f, c in rows)
            tops = [f for f, c in rows if c == best]
            if tops == [kata + 'る']:
                return n, kata
    return None


def _kata_common(face):
    try:
        import ime_reconvert as R
        rk = R._rank(face)
    except Exception:
        return False
    return 0 < rk <= KATA_COMMON


def _cuts_word(line, a, b):
    """置く所 line[a:b] の端が、辞書に読みのある副詞・連体詞・接続詞の語の途中に来るか（しか｜と の しかと・
    か｜どの の どの）。その語は解析が正しく切った語で、名詞を置くとその語を壊す（2026-11-20 正しい文の見直し:
    しかとは → 歯科とは・死ぬかどのように → 死ぬ角のように）。CN_LATTICE_CUT_WORD=0 で前のまま。"""
    if os.environ.get('CN_LATTICE_CUT_WORD') == '0':
        return False
    try:
        from morphology import tokenize
        for t in tokenize(line):
            if (t.pos in ('副詞', '連体詞', '接続詞') and getattr(t, 'has_reading', True) and len(t.surface) >= 2
                    and (t.start < a < t.end or t.start < b < t.end)):
                return True
            # かなで始まり漢字を含む辞書の1語（お｜前）の途中で切る所も同じ（そこがお前 → 顔＋前 の紫・2026-11-25
            # 補正担当、正しい文2000行）。CN_LATTICE_CUT_MIXED=0 で前のまま
            if (os.environ.get('CN_LATTICE_CUT_MIXED') != '0' and getattr(t, 'has_reading', True)
                    and len(t.surface) >= 2 and _hira(t.surface[0]) and any(_kanji(c) for c in t.surface)
                    and t.start < b < t.end):
                return True
            # 接頭詞の かな（お｜店・ご｜飯）を、すぐ後ろの漢字の語から切り離して前の語に付ける所も同じ
            if (os.environ.get('CN_LATTICE_CUT_MIXED') != '0' and t.pos == '接頭詞' and t.end == b
                    and t.surface and all(_hira(c) for c in t.surface) and b < len(line) and _kanji(line[b])):
                return True
    except Exception:
        return False
    return False


def _not_noun_word(line, a, b):
    """line[a:b] が1語で、辞書がその かな の語を名詞として持たない（ちょうど: 副詞だけ）か。名詞の表記を決める所ではない
    （2026-11-20 補正担当・例文の正しい文: ちょうど私の → 紫）。CN_LATTICE_DOUBT_NOUN_ONLY=0 で前のまま。"""
    if os.environ.get('CN_LATTICE_DOUBT_NOUN_ONLY') == '0':
        return False
    try:
        from morphology import tokenize, dictionary_inflections
        hit = [t for t in tokenize(line) if t.start < b and a < t.end]
        if not hit or hit[0].start != a or hit[-1].end != b:
            return False
        if (hit[0].pos == '名詞' and str(hit[0].pos_sub or '').startswith('非自立')
                and os.environ.get('CN_LATTICE_DOUBT_FORMAL_NOUN') != '0'
                and all(getattr(t, 'has_reading', True) for t in hit)
                and all(t.pos in ('助詞', '助動詞') or (t.pos == '動詞' and t.base_form == 'する') for t in hit[1:])):
            # 形式名詞（よう・こと・ため）で始まり、後ろが助詞・助動詞・する だけの所（出す｜よう｜に｜し）は、かなで書く
            # 普通の言い回しで、名詞の表記を決める所ではない（2026-12-03 うにの誤判定タブ）。CN_LATTICE_DOUBT_FORMAL_NOUN=0
            return True
        if hit[0].pos == '名詞':
            # 代名詞（いつ・どこ・これ）で始まり、後ろが助動詞・助詞だけの紫（いつ｜な｜の）も名詞の表記を決める所ではない
            # （2026-11-20 正しい文の見直し）。CN_LATTICE_DOUBT_PRONOUN=0 で前のまま
            return (os.environ.get('CN_LATTICE_DOUBT_PRONOUN') != '0' and len(hit) > 1
                    and str(hit[0].pos_sub or '').startswith('代名詞')
                    and all(getattr(t, 'has_reading', True) for t in hit)
                    and all(t.pos in ('助動詞', '助詞') for t in hit[1:]))
        if len(hit) > 1:
            # 名詞でない語（もう・あの・さあ）で始まり、語の切れ目で終わる紫（もう｜ここ・あの｜ペン）も、名詞の表記を決める
            # 所ではない。どの語も辞書に読みがあること。CN_LATTICE_DOUBT_LEAD_WORD=0 で前のまま（1語の所だけ）
            if (os.environ.get('CN_LATTICE_DOUBT_LEAD_WORD') == '0'
                    or any(not getattr(t, 'has_reading', True) for t in hit)
                    # 1字の かな の語に切れる所（ぎょ｜う｜ばん｜ご｜う）は切り方が崩れた印で、語の並びではない
                    # （2026-11-20 うに: ぎょうばんごうを が 行番号を にならなくなった）
                    # 付属の1字（接頭詞 ご・助動詞 り: もう｜こり｜ご｜り）は語の並びの中で普通に出るので見ない
                    or any(len(t.surface) == 1 and 'ぁ' <= t.surface <= 'ゖ'
                           and t.pos not in ('接頭詞', '助動詞', '助詞') for t in hit)
                    or hit[0].pos not in ('副詞', '連体詞', 'フィラー', '感動詞')):
                return False
        # すぐ後ろが格助詞（いと｜を）なら名詞の置き場所。副詞・連体詞に格助詞は付かない（2026-11-20 うに:
        # いとをさっして が 意図を にならなくなった）
        nxt = [t for t in tokenize(line) if t.start == b]
        if len(hit) == 1 and nxt and nxt[0].pos == '助詞' and str(nxt[0].pos_sub or '').startswith('格助詞'):
            return False
        rows = dictionary_inflections(hit[0].surface) or ()
        return bool(rows) and not any(str(r[0]).startswith('名詞') for r in rows)
    except Exception:
        return False


def _kana_usual_run(rd):
    """かなの並びを辞書がそのまま、かなで書くのが普通の名詞（形式名詞・形容動詞の語幹・副詞にもなる名詞）だけに読むか
    （ころ｜きれい）。格子が頭を漢字の接頭詞に切った読み（こ｜ろ…）は解析の読みと違い、区切りの怪しさの紫を付けない
    （2026-11-25 補正担当、正しい文2000行: 若いころきれいだった）。CN_LATTICE_PAIR_KANA_USUAL=0 で前のまま（偽）"""
    if os.environ.get('CN_LATTICE_PAIR_KANA_USUAL') == '0' or not rd:
        return False
    try:
        from morphology import tokenize
        tk = list(tokenize(rd))
    except Exception:
        return False
    return bool(tk) and ''.join(t.surface for t in tk) == rd and all(
        t.pos == '名詞' and str(t.pos_sub or '').startswith(('非自立', '形容動詞語幹', '副詞可能')) for t in tk)


def _doubt_marks(line, result, done, doubts):
    """置けなかったかなの名詞の組（表記が決まらない）に紫。ほかの補正が触った所・紫の所には付けない。"""
    if not doubts or done != line:
        return result
    doubts = [d for d in doubts if not _not_noun_word(line, d[0], d[1])]
    if not doubts:
        return result
    out = dict(result)
    out['odd_spans'] = list(result.get('odd_spans') or []) + [(x, y) for x, y in doubts]
    # 読みは合っていて表記だけ決まらない紫。打ち違いの戻し（odd_respell）は当てない（読みの1打を替えた別の語にしない）
    out['face_doubt_spans'] = [(x, y) for x, y in doubts]
    return out


PURPLE_PLACE_GAIN = 3000   # 紫の上に置くのは、行の並びの費用がこれだけ下がるとき


def _fix_places(text, places):
    """置く語の見直し（2026-11-20 補正担当・例文の正しい文）。
    て・で のすぐ後ろの は・も から始まる所（して｜はいかん → して配管）は、助詞の付いた用言の並びで、名詞を置く所ではない
    （CN_LATTICE_TE_PARTICLE=0 で前のまま）。
    接頭詞 ご・お のすぐ後ろの所（ご｜きげん → ご期限）は、接頭詞を含めた読みの辞書の語（ご機嫌）が在れば、その語の
    残りの表記に揃える。揃える表記が1つに決まらなければ置かない（CN_LATTICE_PREFIX_WORD=0 で前のまま）。"""
    if not places:
        return places
    try:
        from morphology import tokenize
        toks = list(tokenize(text))
    except Exception:
        return places
    out = []
    for p in places:
        a, b, face = p[0], p[1], p[2]
        if os.environ.get('CN_LATTICE_TE_PARTICLE') != '0':
            k = next((i for i, t in enumerate(toks) if t.start == a), None)
            if (k and toks[k].pos == '助詞' and toks[k].surface in ('は', 'も')
                    and toks[k - 1].end == a and toks[k - 1].pos == '助詞' and toks[k - 1].surface in ('て', 'で')
                    and str(toks[k - 1].pos_sub or '').startswith('接続助詞')):
                continue
        if (os.environ.get('CN_LATTICE_PREFIX_WORD') != '0' and a > 0 and text[a - 1] in 'ごお'
                and all(_hira(c) for c in text[a:b])
                and any(t.start == a - 1 and t.pos == '接頭詞' for t in toks)):
            try:
                import ime_reconvert
                faces = ime_reconvert._dict_faces(text[a - 1:b], 8) or ()
            except Exception:
                faces = ()
            tails = {f[1:] for f in faces if f[:1] in (text[a - 1], '御') and len(f) > 1}
            tails = {x for x in tails if x and not all(_hira(c) for c in x)}
            if tails and face not in tails:
                if len(tails) != 1:
                    continue
                p = (a, b, next(iter(tails))) + tuple(p[3:])
        out.append(p)
    return out


def _kept_kana_form(done, p):
    """かなの形を書き手が示した所で、漢字を置かない（2026-12-06 補正担当、写しのタブの正しい文）:
    かなのすぐ後ろが開き括弧で括弧の中が漢字で始まる読みの見出し（さんか（参加、賛歌…））（CN_LATTICE_READING_HEAD=0 で前のまま）、
    「」の中身がまるごとかな（読みは「しゅるい」）（CN_LATTICE_QUOTED_KANA=0 で前のまま）。"""
    if (os.environ.get('CN_LATTICE_READING_HEAD') != '0' and p[1] + 1 < len(done) and done[p[1]] in '（('
            and _kanji(done[p[1] + 1])):
        return True
    if os.environ.get('CN_LATTICE_QUOTED_KANA') != '0':
        a = done.rfind('「', 0, p[0] + 1)
        b = done.find('」', max(0, p[1] - 1))
        if (a >= 0 and b >= 0 and a < p[0] and p[1] <= b and '」' not in done[a + 1:p[0]]
                and all(_hira(c) for c in done[a + 1:b])):
            return True
    return False


def _place_over_purple(line, result, store, dict_index):
    was = getattr(_MAIN, 'on', False)
    _MAIN.on = False      # 紫の所に置く道は和語の名詞も前のまま置く（CN_LATTICE_WAGO_ALONE の外）
    try:
        return _place_over_purple_main(line, result, store, dict_index)
    finally:
        _MAIN.on = was


def _place_over_purple_main(line, result, store, dict_index):
    """かなの並び全体が「品詞として識別できない」紫（にゅうりょくみすがおおい: 入力＋ミス の語の並び）でも、格子が
    並びを語にぴったり切れて置ける語があり、置くと行の費用がはっきり下がるなら置いて、その紫を外す（2026-11-06
    うにの画面: かなだけの行の外来語の混ざった名詞が漢字・片仮名にならない）。前の段が直した行には触らない。
    CN_LATTICE_OVER_PURPLE=0 で前のまま"""
    if os.environ.get('CN_LATTICE_OVER_PURPLE') == '0':
        return result
    done = result.get('corrected') or line
    odd = [tuple(x[:2]) for x in result.get('odd_spans') or ()]
    changed = []
    if done != line:
        # 前の段が行の別の所を直した行（来月から新しい｜ぷろじぇくと…）でも、紫がどれも直していない所にあれば、直した行の上で
        # 同じく置く（直した所には重ねない）。CN_LATTICE_OVER_PURPLE_FIXED=0 で前のまま（直した行には触らない）
        if os.environ.get('CN_LATTICE_OVER_PURPLE_FIXED') == '0':
            return result
        ops0 = difflib.SequenceMatcher(None, line, done, autojunk=False).get_opcodes()
        changed = [(j1, j2) for tag, i1, i2, j1, j2 in ops0 if tag != 'equal']
        moved = []
        for a, b in odd:
            m = [(a - i1 + j1, b - i1 + j1) for tag, i1, i2, j1, j2 in ops0 if tag == 'equal' and i1 <= a and b <= i2]
            if not m:
                return result
            moved.append(m[0])
        odd = moved
    del _BAD_RANGES[:]
    try:
        places, _doubts = propose(done, store, dict_index)
    except Exception:
        return result
    bad_here = list(_BAD_RANGES)
    places = _fix_places(done, places)
    places = [p for p in places if not any(x <= p[1] and p[0] <= y for x, y in changed)]
    places = [p for p in places if not _kept_kana_form(done, p)]
    if not places:
        return result
    # 紫がどれも、置く語の並びの所（かなだけ）にあること
    lo, hi = min(p[0] for p in places), max(p[1] for p in places)
    if not all(all(_hira(c) for c in done[a:b]) for a, b in odd):
        return result
    # 置く語の外のかなの紫（えきの｜ちかくです: 行の解析が ちかく を形容詞に読んで です と合わないとした紫）も、
    # 置いたあとに残るかながどれも文法で説明できるときだけ外す（費用の差では外さない）。CN_LATTICE_OVER_PURPLE_OUT=0
    outside = not all(a <= hi and lo < b for a, b in odd)
    if outside and os.environ.get('CN_LATTICE_OVER_PURPLE_OUT') == '0':
        return result
    import morphology
    base = morphology.path_cost(done)
    new = done
    for s, e, face in sorted(places, reverse=True):
        new = new[:s] + face + new[e:]
    cost = morphology.path_cost(new)
    if base is None or cost is None:
        return result
    if outside or base - cost < PURPLE_PLACE_GAIN:
        # 費用で決まらなくても、置いたあとに残るかなの並びがどれも、かなの文法で説明できるなら置く
        # （入力ミス｜がおおくてこまる）。説明の付かない並びが残るなら打ち違いかもしれないので置かない
        try:
            import re
            import pos_grammar
            runs = [(m.start(), m.end()) for m in re.finditer('[ぁ-ゖー]+', new)]
            if not runs or not all(pos_grammar.explain_kana_run(new[a:b], after_kanji=a > 0 and not _hira(new[a - 1]))
                                   for a, b in runs):
                return result
        except Exception:
            return result
    ops = [o for o in difflib.SequenceMatcher(None, line, new, autojunk=False).get_opcodes() if o[0] != 'equal']
    if done == line and isinstance(_CLEARED, dict):
        # 付け直すのは、格子が語を置けなかった文節だけ（ほかの文節は語で切れた＝表記のかな）。どの文節も置けた行は付け直さない
        # （2026-11-21 Fable 5.2 の意見）
        rngs = []
        for lo_, hi_ in sorted(set(bad_here)):
            if rngs and lo_ <= rngs[-1][1]:
                rngs[-1] = (rngs[-1][0], max(rngs[-1][1], hi_))
            else:
                rngs.append((lo_, hi_))
        _CLEARED[line] = (rngs, [])
    out = dict(result)
    out.update({'original': line, 'corrected': new, 'changed': True,
                'details': list(result.get('details') or []) + [[done[s:e], f, '読みの区切り'] for s, e, f in places],
                'spans': [[o[3], o[4]] for o in ops], 'original_spans': [[o[1], o[2]] for o in ops],
                'unsure_spans': [], 'odd_spans': [], 'odd_reasons': []})
    if outside:
        # 外した紫の所（置いた後の行の位置）。後ろの段が直した行を解析し直して同じ所に紫を付け直さないよう渡す
        cleared = []
        for a, b in odd:
            for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, done, new, autojunk=False).get_opcodes():
                if tag == 'equal' and i1 <= a and b <= i2:
                    cleared.append((a - i1 + j1, b - i1 + j1))
        out['_purple_cleared'] = cleared
    return out

_I_ROW = 'きしちにひみりぎじぢびぴ'
_ROW_OF = {}
for _row in ('かきくけこ', 'さしすせそ', 'たちつてと', 'なにぬねの', 'はひふへほ', 'まみむめも', 'らりるれろ',
             'がぎぐげご', 'ざじずぜぞ', 'だぢづでど', 'ばびぶべぼ', 'ぱぴぷぺぽ'):
    for _c in _row:
        _ROW_OF[_c] = _row[1]


def _yoon_slip(line, result):
    """ゃゅょ の前がイ段でない（めなゅー: な＋ゅ は書けない）所は打ち違い。前の字を同じ行のイ段（に）か近いキーに替えて、
    かなの並びが身近な外来語（メニュー）になるものが1つだけなら片仮名にして直す。決まらなければ紫。
    ほかの補正が触った行・紫のある行には触らない（2026-11-06 うにの画面）。CN_LATTICE_YOON_SLIP=0 で前のまま"""
    if os.environ.get('CN_LATTICE_YOON_SLIP') == '0':
        return None
    done = result.get('corrected') or line
    if done != line or result.get('odd_spans'):
        return None
    try:
        from kana_layout import nearby_candidates
    except Exception:
        nearby_candidates = None
    for i, ch in enumerate(line):
        if ch not in 'ゃゅょ' or i == 0 or not _hira(line[i - 1]) or line[i - 1] in _I_ROW:
            continue
        k = i - 1
        a = k
        while a > 0 and (_hira(line[a - 1]) or line[a - 1] == 'ー'):
            a -= 1
        b = i + 1
        while b < len(line) and (_hira(line[b]) or line[b] == 'ー'):
            b += 1
        alts = set()
        if line[k] in _ROW_OF:
            alts.add(_ROW_OF[line[k]])
        if nearby_candidates is not None:
            try:
                alts |= {x for x, _d in nearby_candidates(line[k], max_dist=1.0, include_phonetic=False)
                         if x in _I_ROW}
            except Exception:
                pass
        hits = []
        for alt in sorted(alts):
            # 直した字から後ろへ、身近な片仮名の語になる一番長い並び（デバッグ｜めにゅー）
            for s0 in range(a, k + 1):
                for e0 in range(b, i, -1):
                    rd = line[s0:k] + alt + line[k + 1:e0]
                    face = ''.join(chr(ord(c) + 0x60) if 'ぁ' <= c <= 'ゖ' else c for c in rd)
                    if len(face) >= 3 and _kata_common(face):
                        hits.append((s0, e0, face))
                        break
                else:
                    continue
                break
        if len(hits) == 1:
            s0, e0, face = hits[0]
            new = line[:s0] + face + line[e0:]
            out = dict(result)
            out.update({'original': line, 'corrected': new, 'changed': True,
                        'details': list(result.get('details') or []) + [[line[s0:e0], face, 'かな入力']],
                        'spans': [[s0, s0 + len(face)]], 'original_spans': [[s0, e0]], 'unsure_spans': []})
            return out
        out = dict(result)
        out['odd_spans'] = [(a, b)]
        out['odd_reasons'] = list(result.get('odd_reasons') or []) + [(a, b, 'かなの小書き接続')]
        return out
    return None


ROLLIN_RUN = 24      # 1字抜きを試すかなの並びの長さの上限
ROLLIN_SHORT = 12    # これを超える並びでは、助詞・用言の字は抜かない
ROLLIN_READ = 3      # 抜いて置ける語の読みの長さの下限
ROLLIN_EXPLAINED_GAIN = 4000   # 説明の付く並びを紫にするのは、抜いて置いた行の費用がこれ以上下がるとき
ROLLIN_GAIN = 10000  # 抜いて置いた行の費用の下がりがこれ未満なら紫


def _rollin_delete(line, result, store, dict_index):
    """格子が何も置けないかなだけの行で、かな1字を抜くと抜いた所をまたいで漢字の名詞（身近な表記）が置ける
    （せつさ|めい → 説明: 巻き込みの余計な1字）なら、抜いて置く。抜く所の候補が2つ以上なら決めずに紫。
    前の段が触った行・紫のある行には触らない（2026-11-06 うにの画面: かなの巻き込みが紫も付かずに残る）。
    CN_LATTICE_ROLLIN=0 で前のまま"""
    if os.environ.get('CN_LATTICE_ROLLIN') == '0':
        return None
    done = result.get('corrected') or line
    if result.get('odd_spans'):
        return None
    if done != line:
        # 前の段がほかの所だけを直した行（せいきゅう → 請求）は、直した後の行で見る（直した所のかなの並びは見ない）。
        # CN_LATTICE_ROLLIN_AFTER=0 で前のまま
        if os.environ.get('CN_LATTICE_ROLLIN_AFTER') == '0':
            return None
        touched = [(o[3], o[4]) for o in difflib.SequenceMatcher(None, line, done, autojunk=False).get_opcodes()
                   if o[0] != 'equal']
        line = done
    else:
        touched = []
    # 浮いた濁点・半濁点の行は、その戻しの段（_lone_mark_fill ほか）に任せる。
    if '゛' in line or '゜' in line:
        return None
    # ローマ字の残った行（かいscあつ）は、英字の戻しの段に任せる
    if any(c.isascii() and c.isalpha() for c in line):
        return None
    # 書けない小書き（せいきく｜ゅう）の行は、その前の1字を抜く形だけ試す
    must = {q - 1 for q, c in enumerate(line)
            if c in 'ゃゅょ' and q and _hira(line[q - 1]) and line[q - 1] not in _I_ROW + 'ー'}
    import morphology
    found = []
    explained_runs = set()
    for a, b in kana_runs(line):
        if b - a > ROLLIN_RUN or b - a < ROLLIN_READ + 1:
            continue
        if any(x < b and a < y for x, y in touched):
            continue
        # 並びまるごとが活用の文法と機能語で説明の付く形（どのような: どの｜よう｜な）は抜かない（2026-11-07 例文 Tatoeba の
        # 正しい文で紫になり、後の段が どのように に替えていた）。CN_LATTICE_ROLLIN_EXPLAINED=0 で前のまま
        if os.environ.get('CN_LATTICE_ROLLIN_EXPLAINED') != '0':
            try:
                import pos_grammar
                if pos_grammar.explain_kana_run(line[a:b], before_kanji=b < len(line) and _kanji(line[b])):
                    # 説明の付く並びでも、1字抜くと漢字の名詞が置けて行の費用が大きく下がる形（でん｜なき｜だい →
                    # 電気代）は見る。紫にするだけ（決めない）。CN_LATTICE_ROLLIN_EXPLAINED_GAIN=0 で前のまま
                    if os.environ.get('CN_LATTICE_ROLLIN_EXPLAINED_GAIN') == '0':
                        continue
                    explained_runs.add((a, b))
            except Exception:
                pass
        # 抜く字が、元の並びの格子の切り方で長い語（拝見・下さい）や用言（いい）の中にあれば、その字は語の一部。抜かない
        # 並びの頭と、並びの中の助詞の後ろ（は｜ひがわり）から切った格子のどれかで語の中なら抜かない
        cover = {}
        try:
            import reading_lattice as lat
            heads = {a} | {a + t.end for t in morphology.tokenize(line[a:b]) if t.pos == '助詞' and t.end < b - a}
        except Exception:
            heads = {a}
        for h in sorted(heads):
            try:
                r0 = lat.best(line[h:b])
            except Exception:
                r0 = None
            if r0 is None or not r0.words:
                continue
            at = h
            for _f, rd, pos, _ed in r0.words:
                for q in range(at, at + len(rd)):
                    if q not in cover or len(rd) > cover[q][0]:
                        cover[q] = (len(rd), pos)
                at += len(rd)
        exp_func = set()
        if (a, b) in explained_runs:
            # 説明の付く並びでは、解析が助詞・助動詞や2字以上の名詞・動詞と読む字（ただい｜の｜かち の か）は抜かない
            try:
                exp_func = {a + q for t in morphology.tokenize(line[a:b])
                            if t.pos in ('助詞', '助動詞') or (t.pos in ('名詞', '動詞') and len(t.surface) >= 2)
                            for q in range(t.start, t.end)}
            except Exception:
                exp_func = set()
        for k in range(a, b):
            if line[k] in 'ー' or (must and k not in must) or k in exp_func:
                continue
            n0, pos0 = cover.get(k, (0, ''))
            if n0 >= ROLLIN_READ or (n0 >= 2 and pos0 in ('動詞', '形容詞', '助動詞')):
                continue
            # 長い並び（ROLLIN_SHORT 字を超える）では、助詞・用言の字（でんわ｜で｜よやく の で）も抜かない
            if b - a > ROLLIN_SHORT and pos0 in ('助詞', '動詞', '形容詞', '助動詞'):
                continue
            subs = ['']
            # 短い並びでは、近いキーへの打ち違い（1字の置き換え）も同じ形で見る。正しい文で出たので既定は抜きだけ（CN_LATTICE_SHIFT_SUB=1 で試す）
            if b - a <= ROLLIN_SHORT and not must and os.environ.get('CN_LATTICE_SHIFT_SUB') == '1':
                try:
                    from kana_layout import nearby_candidates
                    subs += [x for x, _dd in nearby_candidates(line[k], max_dist=1.0, include_phonetic=False)
                             if x != line[k] and _hira(x) and x != 'ー']
                except Exception:
                    pass
            for sub in subs:
                got = _rollin_try(line, k, sub, store, dict_index, cover)
                if got:
                    found.append((k, got[0], got[1], a, b, sub))
                    # 抜いた字の前後との入れ替わり（ともだ｜に｜ち → ともだちに）でも語が置けるなら、抜きか入れ替えか
                    # 決まらない。紫にする（2026-11-06 打つ順の入れ替えの束で、抜きが助詞を落とす誤り）。CN_LATTICE_ROLLIN_SWAPCHK=0
                    if not sub and os.environ.get('CN_LATTICE_ROLLIN_SWAPCHK') != '0':
                        # 抜いた字を前後3字までの別の所へ移しても（ねぼ｜し｜うた → ねぼうした）語が置けるなら決まらない
                        rest = line[:k] + line[k + 1:]
                        for j in range(max(a, k - 3), min(b, k + 4)):
                            if j in (k, k + 1) and j != k - 1:
                                continue
                            if j == k:
                                continue
                            jj = j if j < k else j - 1
                            if jj == k:
                                continue
                            moved = rest[:jj] + line[k] + rest[jj:]
                            if moved == line:
                                continue
                            try:
                                pl2, _d2 = propose(moved, store, dict_index)
                            except Exception:
                                continue
                            if any(p[0] <= jj + 1 and jj <= p[1] and p[1] - p[0] >= ROLLIN_READ and any(_kanji(c) for c in p[2]) for p in pl2):
                                found.append((jj, moved, pl2, a, b, 'move'))
                                break
            # 隣どうしの2字の打つ順の入れ替わり（りしょう → しりょう）。正しい文に紫が出たので既定は切（CN_LATTICE_SWAP=1 で試す）
            if (k + 1 < b and line[k + 1] != line[k] and _hira(line[k + 1]) and line[k + 1] not in 'ーゃゅょぁぃぅぇぉっ'
                    and not must and b - a <= ROLLIN_SHORT and os.environ.get('CN_LATTICE_SWAP') == '1'):
                n1, pos1 = cover.get(k + 1, (0, ''))
                if not (n1 >= ROLLIN_READ or (n1 >= 2 and pos1 in ('動詞', '形容詞', '助動詞'))):
                    got = _rollin_try(line, k, line[k + 1] + line[k], store, dict_index, cover, width=2)
                    if got:
                        found.append((k, got[0], got[1], a, b, line[k + 1] + line[k]))
    if not found:
        return None
    if any((f[3], f[4]) in explained_runs for f in found):
        if len(found) > 1 or found[0][5]:
            return None
        k, new, places, a, b, _sub = found[0]
        placed = new
        for s0, e0, face in sorted(places, reverse=True):
            placed = placed[:s0] + face + placed[e0:]
        base, cost = morphology.path_cost(line), morphology.path_cost(placed)
        if base is None or cost is None or base - cost < ROLLIN_EXPLAINED_GAIN:
            return None
        out = dict(result)
        out['odd_spans'] = [(a, b)]
        out['odd_reasons'] = list(result.get('odd_reasons') or []) + [(a, b, 'かな1字の打ち違いかもしれない')]
        return out
    return _rollin_finish(line, result, found)


def _rollin_try(line, k, sub, store, dict_index, cover, width=1):
    """k から width 字を sub に替えた（'' なら抜いた）行で、替えた所をまたいで漢字の名詞が置けるなら (行, 置く語) を返す。"""
    new = line[:k] + sub + line[k + width:]
    try:
        places, _d = propose(new, store, dict_index)
    except Exception:
        return None
    # 抜いたなら替えた所は new の k の手前と k の間、替えたなら new[k]
    if sub:
        hit = [p for p in places if p[0] <= k < p[1] and p[1] - p[0] >= ROLLIN_READ and any(_kanji(c) for c in p[2])]
    else:
        hit = [p for p in places if p[0] < k < p[1] and p[1] - p[0] >= ROLLIN_READ and any(_kanji(c) for c in p[2])]
    # 置く語が、替えた字のほかに元の並びの長い語・用言の字（こ｜ください の くさ）を飲み込むなら採らない
    def swallows(p):
        for q in range(p[0], p[1]):
            if sub and k <= q < k + len(sub):
                continue
            oq = q if (sub or q < k) else q + 1
            n1, pos1 = cover.get(oq, (0, ''))
            if n1 >= ROLLIN_READ + 1 or (n1 >= 2 and pos1 in ('動詞', '形容詞', '助動詞')):
                return True
        return False
    hit = [p for p in hit if not swallows(p)]
    return (new, places) if hit else None


def _rollin_finish(line, result, found):
    a, b = found[0][3], found[0][4]
    if len(found) > 1:
        out = dict(result)
        out['odd_spans'] = [(a, b)]
        out['odd_reasons'] = list(result.get('odd_reasons') or []) + [(a, b, 'かな1字の打ち違いかもしれない（直す所が決まらない）')]
        return out
    k, new, places, a, b, sub = found[0]
    import morphology
    placed = new
    for s0, e0, face in sorted(places, reverse=True):
        placed = placed[:s0] + face + placed[e0:]
    base, cost = morphology.path_cost(line), morphology.path_cost(placed)
    if base is None or cost is None or cost > base:
        return None
    if base - cost < ROLLIN_GAIN:
        # 並びの費用の下がりが小さい直しは決めずに紫（費用の下がりの小さい抜きに誤りが多い: 巻き込みの束 2026-11-06）
        out = dict(result)
        out['odd_spans'] = [(a, b)]
        out['odd_reasons'] = list(result.get('odd_reasons') or []) + [(a, b, 'かな1字の打ち違いかもしれない')]
        return out
    ops = [o for o in difflib.SequenceMatcher(None, line, placed, autojunk=False).get_opcodes() if o[0] != 'equal']
    out = dict(result)
    out.update({'original': line, 'corrected': placed, 'changed': True,
                'details': list(result.get('details') or []) + [[line[k:k + max(1, len(sub))], sub, 'かな入力']]
                + [[new[s0:e0], f, '読みの区切り'] for s0, e0, f in places],
                'spans': [[o[3], o[4]] for o in ops], 'original_spans': [[o[1], o[2]] for o in ops],
                'unsure_spans': []})
    return out


def _done_to_line(line, done, x, y):
    """done の [x, y) を line の位置に。同じ字の所の中に収まる時だけ（違えば None）"""
    if done == line:
        return (x, y)
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, line, done, autojunk=False).get_opcodes():
        if tag == 'equal' and j1 <= x and y <= j2:
            return (i1 + x - j1, i1 + y - j1)
    return None


def repair_line(line, result, store, dict_index):
    _MAIN.on = True
    try:
        return _repair_line_main(line, result, store, dict_index)
    finally:
        _MAIN.on = False


def _repair_line_main(line, result, store, dict_index):
    """result: ほかの補正の答え。かなのまま残った並び（ほかの補正が触っていない所）だけに置く。"""
    if not isinstance(result, dict):
        return result
    if result.get('odd_spans'):
        return _place_over_purple(line, result, store, dict_index)
    done = result.get('corrected') or line
    # かなだけで書いた行も、漢字で書くのが普通の名詞は漢字にする（うに 10-31 03:06Z「かなだけの行も、漢字にするべき
    # 部分は漢字に」。以前はかなだけの行を書くつもりのかなと見て触らなかった）
    try:
        places, doubts = propose(done, store, dict_index)
    except Exception:
        return result
    places = _fix_places(done, places)
    if not doubts or os.environ.get('CN_LATTICE_ROLLIN_ANY') != '0':
        got = _rollin_delete(line, result, store, dict_index)
        if got is not None:
            return got
    if not places:
        got = _yoon_slip(line, result)
        if got is not None:
            return got
        return _doubt_marks(line, result, done, doubts)
    changed = [(o[3], o[4]) for o in difflib.SequenceMatcher(None, line, done, autojunk=False).get_opcodes()
               if o[0] != 'equal']
    # ほかの補正が直した所には重ねない。ただし直した結果がかなのままで、置く語の中に収まる所（し゛かん → じかん の
    # 濁点の付け直し）は、直したかなの読みに漢字を置く
    def clash(p, x, y):
        if not (x < p[1] and p[0] < y):
            return False
        # 抜いただけの所（x == y: ぎ゜ょう → ぎょう の ゜ を抜いた）も、置く語の中なら同じ
        return not (p[0] <= x and y <= p[1] and x <= y and all(_hira(c) for c in done[x:y]))
    places = [p for p in places if not any(clash(p, x, y) for x, y in changed)]
    # 辞書が名詞として持たない1語（ちょうど: 副詞）は、名詞の表記を置く所ではない（置かず、紫も付けない）
    places = [p for p in places if not _not_noun_word(done, p[0], p[1]) and not _cuts_word(done, p[0], p[1])]
    places = [p for p in places if not _kept_kana_form(done, p)]
    # 置く名詞のすぐ後ろに漢字が続き、つないだ形（結果＋式）が辞書の語でない所は、その名詞で決まらない（結婚式 の
    # 打ち違いを 結果式 にしていた・2026-11-06 かなの試験）。置かずに紫。CN_LATTICE_KANJI_AFTER=0
    if places and os.environ.get('CN_LATTICE_KANJI_AFTER') != '0':
        keepp, bad = [], []
        for p in places:
            if p[1] < len(done) and _kanji(done[p[1]]) and all(_kanji(c) for c in p[2]) \
                    and not _joined_word_ok(p[2], done, p[1], store, dict_index):
                bad.append((p[0], p[1]))
            else:
                keepp.append(p)
        if bad:
            places = keepp
            if not places:
                out = dict(result)
                out['odd_spans'] = list(result.get('odd_spans') or []) + bad
                return out
    # 表記の決まらない名詞（紫）のすぐ隣に置く名詞（とう｜しお → 塩）は、2つで1つの語の打ち違いかもしれず、半分だけ
    # 漢字にすると間違った書き換えになる。置かず、紫だけ（2026-11-30 補正担当・束の手のずれ）。CN_LATTICE_NEXT_TO_DOUBT=0 で前のまま
    if places and doubts and os.environ.get('CN_LATTICE_NEXT_TO_DOUBT') != '0':
        nd = [p for p in places if not any(p[0] == d[1] or p[1] == d[0] for d in doubts)]
        if len(nd) < len(places):
            places = nd
            if not places:
                return _doubt_marks(line, result, done, doubts)
    if not places:
        return result
    # ほかの補正が迷った所（unsure）は、置く語でその所が全部埋まるときだけ置く（しょうひんばんごう → 商品番号）
    unsure = [tuple(u[:2]) for u in result.get('unsure_spans') or ()]
    # 行全体に掛かる迷い（もんだいがないかしらべる の 0〜行末）は、どこが迷いかを言っていない。置く所の確かめは
    # 下の行の自然さに任せる（かなだけの正しい行が 問題 にならず、かなのまま残っていた）。CN_LATTICE_UNSURE_WHOLE=0
    if unsure and os.environ.get('CN_LATTICE_UNSURE_WHOLE') != '0' and len(line) >= 2:
        unsure = [u for u in unsure if not (u[0] <= 0 and u[1] >= min(len(line), len(done)))]
    if unsure:
        lo, hi = min(p[0] for p in places), max(p[1] for p in places)
        if not all(lo <= u0 and u1 <= hi for u0, u1 in unsure):
            # 迷いが置く語に掛かって外にはみ出す所（ご｜ぜんちゅうはいそがしい）は、置いた後の行で迷いの所に残るかなが
            # どれも文法で説明できるときだけ置く。CN_LATTICE_UNSURE_EXPLAINED=0
            if os.environ.get('CN_LATTICE_UNSURE_EXPLAINED') == '0' or not all(
                    u0 < hi and lo < u1 for u0, u1 in unsure):
                return result
            try:
                import re
                import pos_grammar
                new_ = done
                for s_, e_, f_ in sorted(places, reverse=True):
                    new_ = new_[:s_] + f_ + new_[e_:]
                if not all(pos_grammar.explain_kana_run(m_.group(), after_kanji=m_.start() > 0 and not _hira(new_[m_.start() - 1]))
                           for m_ in re.finditer('[ぁ-ゖー]+', new_)):
                    return result
            except Exception:
                return result
    import morphology
    base = morphology.path_cost(done)
    new = done
    for s, e, face in sorted(places, reverse=True):
        new = new[:s] + face + new[e:]
    cost = morphology.path_cost(new)
    # 行の自然さは「置いて悪くならない」ことの確かめにだけ使う（格子の費用とは混ぜない）
    if base is None or cost is None or cost > base:
        return result
    ops = [o for o in difflib.SequenceMatcher(None, line, new, autojunk=False).get_opcodes() if o[0] != 'equal']
    if not ops:
        return result
    out = dict(result)
    out.update({'original': line, 'corrected': new, 'changed': True,
                'details': list(result.get('details') or []) + [[done[s:e], f, '読みの区切り'] for s, e, f in places],
                'spans': [[o[3], o[4]] for o in ops], 'original_spans': [[o[1], o[2]] for o in ops],
                'unsure_spans': []})
    # 置いた所のほかに表記の決まらない名詞があれば紫も残す（置けたから黙らない）。CN_LATTICE_AMBIG_PURPLE=0
    if doubts and os.environ.get('CN_LATTICE_AMBIG_PURPLE') != '0':
        keep = []
        for x, y in doubts:
            if any(x < p[1] and p[0] < y for p in places):
                continue
            d = sum(len(f) - (pe - ps) for ps, pe, f in places if pe <= x)
            if new[x + d:y + d] == done[x:y]:
                # 紫は元の行の位置（correction_entry の CN_ODD_LINE_COORDS）。置いた所でずらした位置にしない
                # （、ぎゅうにゅ のように前の置き方の字数の差だけずれていた・2026-11-30 補正担当）。
                # CN_LATTICE_DOUBT_LINE_COORDS=0 で前のまま
                if os.environ.get('CN_LATTICE_DOUBT_LINE_COORDS') != '0' and os.environ.get('CN_ODD_LINE_COORDS') != '0':
                    xy = _done_to_line(line, done, x, y)
                    if xy is not None:
                        keep.append(xy)
                    continue
                keep.append((x + d, y + d))
        if keep:
            out['odd_spans'] = list(out.get('odd_spans') or []) + keep
            out['face_doubt_spans'] = keep
    return out
