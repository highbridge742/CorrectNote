# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""直しが入ったのに、直した後の文がまだ不自然に高い費用の行へ紫を足す（2026-11-13・全体評価スレッド）。

なぜ
----
2か所打ち違えた行では、片方だけ直って残りが紫なしで通る行と、別の語が勝って文が崩れたまま紫なしで通る行が
出る（作った例: 「会員と梅木の手続き」が「会員と天気の手続き」）。どちらも直しが入ったので紫が消え、
画面では「直った」ように見える。直した後の文の費用（morphology.path_cost）を見ると、こういう行は正しい文より
はっきり高い所が残る。作った誤字692行の束で、紫なしで誤りが残った60行のうち27行に掛かり、
正しく直った88行では5行に余分な紫が付く（直しはそのまま）。

どうやって
----------
既存のファイルは変えない。install() が correction_entry.correct_line を外から包む。
1. 補正が文を書き換え、紫が1つも付いていない行だけ見る（直しの入らない行は見ない）。
2. 直した後の文の 1字あたりの費用 と、語3つの窓の 1字あたりの費用の最大 を出す。
3. 窓が線（WINDOW）を超えたらその窓に、行だけが線（PER_CHAR）を超えたら直した所に、紫を足す。線は作った正しい文
   190行の上から5%。紫は元の行の位置（直しに掛かる窓は、直す前の字の範囲まで広げる）。文は書き換えない。
IME は使わない（雲と PC で同じ答え）。特定の語や文字列には合わせない。

切り替え: CN_FIXED_STILL_ODD=0 で前のまま。
"""
import difflib
import functools
import os
import re

PER_CHAR = 1700     # 行の費用÷字数。正しい文190行の上から5%が 1686
WINDOW = 4100       # 語3つの窓の費用÷字数（3字より短い窓は3で割る）。正しい文190行の上から5%が 4072
SPAN = 3            # 窓の語数
_LIGHT = ('する', 'なる', 'ある', 'いる', 'できる', 'おる', 'くる', 'いく')
REASON = '直した後も、この辺りが文として不自然です'

_STRETCH = re.compile('[ぁ-ゖ][ー〜～]')
_orig = {}
STATS = {'lines': 0, 'marked': 0}


def _on():
    return os.environ.get('CN_FIXED_STILL_ODD') != '0'


def _num(name, default):
    try:
        return float(os.environ.get(name, '') or default)
    except ValueError:
        return default


def _symbol_only(surface):
    import unicodedata
    return bool(surface) and all(unicodedata.category(c)[0] in 'PSZ' for c in surface)


_DIGITS = re.compile('[0-9０-９]+')


def _num_face(text):
    """費用を測る時だけ、算用数字の並び（10・２０２４）を漢数字1字（十）にする。解析の費用は算用数字をとても重く見て
    （10時から が 十時から の3倍）、数字の入った正しい行の窓が線を超えていた（2026-11-26 補正担当:
    tests_last_keystroke_20261016 の 打ち合わせは10時から）。CN_FIXED_STILL_ODD_NUM=0 で前のまま"""
    if os.environ.get('CN_FIXED_STILL_ODD_NUM') == '0':
        return text
    return _DIGITS.sub('十', text)


def _suffix_chain(ts):
    """名詞の接尾が1つ以上並び、その後ろは助詞・助動詞だけ（化｜時｜に）。"""
    k = 0
    while k < len(ts) and ts[k].pos == '名詞' and str(ts[k].pos_sub or '').startswith('接尾'):
        k += 1
    return k > 0 and all(t.pos in ('助詞', '助動詞') for t in ts[k:])


def still_odd(text):
    """直した後の文 → 紫にする窓（始め, 終わり）・'fix'（直した所に付ける）・None。"""
    from morphology import tokenize, path_cost
    if not text or len(text) > 200:
        return None
    toks = [t for t in tokenize(text)]
    if not toks:
        return None
    whole = path_cost(_num_face(text))
    if whole is None:
        return None
    plain = text
    if _STRETCH.search(text) and os.environ.get('CN_FIXED_STILL_ODD_STRETCH') != '0':
        # 行ぜんたいの費用は、話し言葉の伸ばす音を抜いた形で見る
        plain = re.sub('(?<=[ぁ-ゖ])[ー〜～]+', '', text)
        whole = path_cost(_num_face(plain)) if plain else None
        if whole is None:
            return None
    best, where = 0.0, None
    mixed = mixed_loan_spans(text)
    tail = os.environ.get('CN_FIXED_STILL_ODD_WORD_TAIL') != '0'
    for i in range(len(toks)):
        j = min(len(toks), i + SPAN)
        if any(t.pos == '記号' for t in toks[i:j]):
            continue
        if tail:
            # 半角の括弧などを解析が名詞と読んだ字（記号だけの語）を含む窓は見ない。窓の終わりが語の途中（する の し・
            # される の さ）なら、後ろの助動詞・接尾・非自立の語まで含めて測る（語の途中で切ると費用が高く出る。
            # 2026-11-22 誤判定タブの正しい文: 「…ていたとします」の た｜と｜し）。CN_FIXED_STILL_ODD_WORD_TAIL=0 で前のまま
            if any(_symbol_only(t.surface) for t in toks[i:j]):
                continue
            while j < len(toks) and (toks[j].pos == '助動詞'
                                     or str(toks[j].pos_sub or '').startswith(('接尾', '非自立'))):
                j += 1
        a, b = toks[i].start, toks[j - 1].end
        if tail and os.environ.get('CN_FIXED_STILL_ODD_WORD_HEAD') != '0':
            # 窓の始めが語の途中（終わっ｜た｜皿を の た）なら、前の語まで含めて測る（尻の決まりと同じ。2026-11-25 うに
            # タイピング検査: 食べ終わった皿を の た皿を の形が線を超えて正しい所に紫）。CN_FIXED_STILL_ODD_WORD_HEAD=0 で前のまま
            h = i
            while _away_from_fix(text, a, b) and h > 0 and (toks[h].pos == '助動詞' or str(toks[h].pos_sub or '').startswith(('接尾', '非自立'))) \
                    and toks[h - 1].pos != '記号':
                h -= 1
            a = toks[h].start
        if any(x < b and a < y for x, y in mixed):
            continue        # 片仮名とひらがなを混ぜて書いた外来語（シャつ）を含む窓は、費用が書き方のせいで高い
        if (os.environ.get('CN_FSO_SUFFIX_CHAIN') != '0' and i > 0 and toks[i - 1].pos == '名詞'
                and toks[i - 1].end == toks[i].start and toks[i].start == a
                and _suffix_chain(toks[i:j])):
            continue        # 名詞に続く接尾だけの窓（最大｜化｜時 の 化時）は語の続き。接尾の並びの費用が高いだけ（2026-12-02）
        if _STRETCH.search(text[a:b]) and os.environ.get('CN_FIXED_STILL_ODD_STRETCH') != '0':
            continue        # ひらがなの後ろの伸ばす音（話し言葉の てねー・たー）を含む窓は、費用が書き方のせいで高い
        c = path_cost(_num_face(text[a:b]))
        if c is None:
            continue
        c = _aux_kana_cost(toks, i, j, text, a, b, c)
        # 頼む形の て・で＋終助詞（してね・来てね）は、解析の点で ね が重く出る。終助詞を抜いた窓の費用でも測り、軽いほう
        # （2026-11-30 補正担当・作った正しい文 あたたかくしてね）。CN_FIXED_STILL_ODD_TE_FINAL=0 で前のまま
        if (j - i >= 3 and str(toks[j - 1].pos_sub or '').startswith('終助詞') and toks[j - 2].surface in ('て', 'で')
                and toks[j - 1].end == b and os.environ.get('CN_FIXED_STILL_ODD_TE_FINAL') != '0'):
            c2 = path_cost(_num_face(text[a:toks[j - 1].start]))
            if c2 is not None:
                c = min(c, c2)
        v = c / max(3, b - a)
        if v > best:
            best, where = v, (a, b)
    if where is None:
        return None
    if best > _num('CN_FIXED_STILL_ODD_WINDOW', WINDOW):
        return where
    if whole / len(plain) > _num('CN_FIXED_STILL_ODD_CHAR', PER_CHAR):
        if _open_line(toks):
            # 改行は文の途中で入る（うに 2026-11-17「文が途中まで・途中からの行は想定する」）。行の終わり・始まりが文の
            # 途中なら、行ぜんたいを1つの文として測った費用（文の終わり・始まりの重さ）は根拠にしない。窓の測りは上のまま
            return None
        # 直しで行ぜんたいの費用が下がった（寄生に→帰省に）なら、行の高さは直しのせいではなく元からの
        # 語の珍しさ（辿り着く）。直した所に付けない（2026-12-01 うにの検討タブ・誤変換タブ）。CN_FIXED_STILL_ODD_LINE_IMPROVED=0 で前のまま
        orig = _ORIG[0]
        if isinstance(orig, str) and orig != text and os.environ.get('CN_FIXED_STILL_ODD_LINE_IMPROVED') != '0':
            # 読みが同じ直し（IME の同音の選び違い）に限る。読みの変わる直し（要る→する・大棹→大島）は、下がった費用が
            # 打ち違いの直しの確かさにならない（run849: 正しい文 要るの を するの にした行の紫が消えた）
            oc = path_cost(_num_face(orig)) if _same_line_reading(orig, text) else None
            if oc is not None and whole < oc:
                return None
        return 'fix'            # 行ぜんたいが高い: どこかは決められないので、直した所に付ける
    return None


def _aux_kana_cost(toks, i, j, text, a, b, c):
    """窓の中の て・で の後ろの漢字の補助動詞（て来た・て置く・て見る）を、かなで書いた形（てきた）でも測り、軽いほう
    の費用。補助動詞を漢字で書くのは書き方の違いで、文の崩れではない（2026-11-25 うに タイピング検査: なって来た
    の形の窓が線を超えて、正しい所に紫が付いた）。CN_FIXED_STILL_ODD_AUX_KANA=0 で前のまま"""
    if os.environ.get('CN_FIXED_STILL_ODD_AUX_KANA') == '0':
        return c
    from morphology import path_cost
    out, k, changed = [], a, False
    for n in range(i, j):
        t = toks[n]
        if (t.pos == '動詞' and str(t.pos_sub or '').startswith('非自立') and n > 0
                and toks[n - 1].surface in ('て', 'で') and any('一' <= ch <= '鿿' for ch in t.surface)
                and t.has_reading and t.reading):
            rd = ''.join(chr(ord(ch) - 0x60) if 'ァ' <= ch <= 'ヶ' else ch for ch in t.reading)
            out.append(text[k:t.start] + rd)
            k = t.end
            changed = True
    if not changed:
        return c
    c2 = path_cost(_num_face(''.join(out) + text[k:b]))
    return c2 if c2 is not None and c2 < c else c


def _away_from_fix(text, a, b):
    """窓 [a, b) が直した所（とその両隣の1字）に掛からないか。直した所の近くの窓は、直しの崩れを見る所なので
    今まで通りの測り方のまま（語の頭まで広げると線を下回り、崩れた直しの紫が消えた: bench 2026-11-25）。
    直す前の行が分からなければ偽。"""
    orig = _ORIG[0]
    if not isinstance(orig, str):
        return False
    ops = [o for o in difflib.SequenceMatcher(None, orig, text, autojunk=False).get_opcodes() if o[0] != 'equal']
    if ops and os.environ.get('CN_FIXED_STILL_ODD_SAME_READING_FAR') != '0':
        # かなを同じ読みの漢字に置いただけの所（かっ→買っ・ほん→本）は打ち違いの直しではないので、近さを測る直しに数えない
        # （2026-11-30 補正担当・作った正しい文 きのうかったほんを の た｜本を）。CN_FIXED_STILL_ODD_SAME_READING_FAR=0 で前のまま
        real = [o for o in ops if not _same_reading_op(orig, text, o)]
        if not real:
            return True
        ops = real
    return bool(ops) and not any(o[3] - 1 < b and a < o[4] + 1 for o in ops)


def _same_reading_op(orig, text, o):
    tag, i1, i2, j1, j2 = o
    src, dst = orig[i1:i2], text[j1:j2]
    if tag != 'replace' or not src or not all('ぁ' <= c <= 'ゖ' for c in src):
        return False
    try:
        from morphology import tokenize
        # 語の途中で切れた差分（か｜った → 買｜った）は、掛かる語の読みで見る
        cov = [t for t in tokenize(text) if t.start < j2 and j1 < t.end]
        if not cov:
            return False
        s0, e0 = cov[0].start, cov[-1].end
        a, b = i1 - (j1 - s0), i2 + (e0 - j2)
        if a < 0 or b > len(orig) or orig[a:i1] != text[s0:j1] or orig[i2:b] != text[j2:e0]:
            return False
        rd = ''.join(t.reading if t.reading and t.reading != '*' else t.surface for t in cov)
    except Exception:
        return False
    rd = ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in rd)
    return rd == orig[a:b]


_ORIG = [None]     # 直す前の行（still_odd を呼ぶ間だけ）


def _end_kept(surface):
    """名詞で終わる直した行の、終わりの語が直す前の行の終わりのままか。直しが行の終わりを名詞に替えた形
    （咲く → 差額）は、元は文として閉じていた行なので開いた行と見ない（2026-11-17 補正担当・検査の short2 の誤った直し）。
    CN_FIXED_STILL_ODD_OPEN_NOUN_KEPT=0 で前のまま"""
    orig = _ORIG[0]
    if os.environ.get('CN_FIXED_STILL_ODD_OPEN_NOUN_KEPT') == '0' or not isinstance(orig, str):
        return True
    if orig.rstrip().endswith(surface):
        return True
    # 直す前の行も名詞で終わっていた（作った例: 新規流力 → 新規入力: 見出しの名詞の打ち違いを直しただけ）なら、元から閉じた文では
    # ない（2026-12-01 うにの検討タブ）。CN_FIXED_STILL_ODD_OPEN_NOUN_ORIG=0 で前のまま
    if os.environ.get('CN_FIXED_STILL_ODD_OPEN_NOUN_ORIG') != '0':
        try:
            from morphology import tokenize
            body = [t for t in tokenize(orig.rstrip()) if t.pos != '記号']
        except Exception:
            body = []
        if body and body[-1].pos == '名詞':
            return True
    return False


def _open_line(toks):
    """行が文の途中で終わるか、文の途中から始まるか（格助詞・係助詞・接続助詞・読点で終わる／助詞・助動詞で始まる）。
    終助詞・句点で終わる行、接続詞で始まる行は文として見る（うに 2026-11-17「接続詞で始まる行は意図したもの」）。
    CN_FIXED_STILL_ODD_OPEN=0 で前のまま"""
    if os.environ.get('CN_FIXED_STILL_ODD_OPEN') == '0':
        return False
    body = [t for t in toks if not (t.pos == '記号' and t.surface not in ('、', '，', ','))]
    if not body:
        return False
    last, first = body[-1], body[0]
    if last.surface in ('、', '，', ','):
        return True
    if last.pos == '助詞' and not (last.pos_sub or '').startswith(('終助詞', '副助詞／並立助詞／終助詞')):
        return True
    if first.pos in ('助詞', '助動詞') and first is not last:
        return True
    if os.environ.get('CN_FIXED_STILL_ODD_OPEN_NOUN') != '0' and last.pos == '名詞' \
            and not any(t.surface in ('。', '．', '！', '？', '!', '?') for t in toks) \
            and _end_kept(last.surface):
        # 名詞で終わる行（入力ミス・誤入力したキー）も、文の途中の切れ目か見出し。行ぜんたいを1つの文として測らない
        # （2026-11-17 補正担当、うにの方針の続き）。CN_FIXED_STILL_ODD_OPEN_NOUN=0 で前のまま
        return True
    return False


def mixed_loan_spans(text):
    """片仮名とひらがなを混ぜて書いた外来語（スくりーん・シャつ）の所。かなの並び（片仮名・ひらがな・ー）のうち両方の字を
    含む頭の部分を片仮名にすると、世の中の片仮名の語になる所。補正は混ぜ書きの名詞をそのまま残す（tests_mixed_nominal_argument）
    ので、そこの費用の高さは直しの良し悪しの手がかりにならない（2026-11-15 v1.19.0 の CI）。
    CN_FIXED_STILL_ODD_MIXED_LOAN=0 で見ない。"""
    if os.environ.get('CN_FIXED_STILL_ODD_MIXED_LOAN') == '0':
        return []
    try:
        import corrector
    except Exception:
        return []

    def kata(x):
        return ''.join(chr(ord(c) + 0x60) if 'ぁ' <= c <= 'ゖ' else c for c in x)
    out = []
    for m in re.finditer('[ぁ-ゖァ-ヶー]+', text):
        run, base = m.group(), m.start()
        if not re.search('[ァ-ヶ]', run) or not re.search('[ぁ-ゖ]', run):
            continue
        for k in range(len(run), 1, -1):
            head = run[:k]
            if not re.search('[ァ-ヶ]', head) or not re.search('[ぁ-ゖ]', head):
                continue
            if corrector._katakana_known_or_compound(kata(head)):
                out.append((base, base + k))
                break
    return out


def _has_context(line, text):
    """直した後の文に、直しに掛からない内容語（名詞・動詞・形容詞・副詞）が1つでも在るか。直した語のほかに比べる
    文脈が無い行（直した語だけの行・記号と直した語だけの行）は、費用が高くても文として不自然かを決められない
    （2026-11-13 補正担当、PC の未解決タブの通し: 正しく直った語だけの行5行に紫が残った）。CN_FIXED_STILL_ODD_CONTEXT=0 で前のまま。"""
    if os.environ.get('CN_FIXED_STILL_ODD_CONTEXT') == '0':
        return True
    from morphology import tokenize
    changed = [(j1, j2) for tag, i1, i2, j1, j2 in
               difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes() if tag != 'equal']
    for t in tokenize(text):
        if t.pos not in ('名詞', '動詞', '形容詞', '副詞'):
            continue
        if t.pos == '動詞' and (getattr(t, 'base_form', '') or t.surface) in _LIGHT:
            continue        # する・なる などは前の語に付く形の動詞で、比べる文脈にならない
        if (getattr(t, 'pos_sub', '') or '').startswith(('接尾', '非自立')):
            continue        # 直した語に付く接尾（化・者）も、比べる文脈にならない（PC の通しで 直した語＋接尾 の行に紫が残った）
        if not any(a < t.end and t.start < max(b, a + 1) for a, b in changed):
            return True
    return False


def _still_odd_fields(line, text):
    """タブで区切った欄（打った行＋タブ＋メモ）は別々の文なので、欄ごとに見る。直しの入った欄だけ・前から。
    窓は行の位置に直して返す（直した所に付ける 'fix' は、その欄の直した所の範囲 ('fix', 始め, 終わり)）。
    2026-11-13 補正担当（PC の未解決タブ: 正しく直った2つ目の欄に、1つ目の欄の残りの紫がずれて付いた）。
    CN_FIXED_STILL_ODD_FIELDS=0 で前のまま。"""
    if os.environ.get('CN_FIXED_STILL_ODD_FIELDS') == '0' or '\t' not in text:
        return still_odd(text)
    changed = [(j1, j2) for tag, i1, i2, j1, j2 in
               difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes() if tag != 'equal']
    at = 0
    for field in text.split('\t'):
        a, b = at, at + len(field)
        at = b + 1
        if not field.strip() or not any(x < max(y, x + 1) and a <= x < b + 1 for x, y in changed):
            continue
        got = still_odd(field)
        if got is None:
            continue
        if got == 'fix':
            hit = [(x, y) for x, y in changed if a <= x < b + 1]
            return ('fix', hit[0][0], hit[-1][1])
        return (got[0] + a, got[1] + a)
    return None


def to_line(line, text, a, b):
    """直した後の文の範囲 [a, b) を、元の行の範囲にする。直しに掛かる所は直す前の字の範囲まで広げる。"""
    s = e = None
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes():
        if j2 <= a and not (j1 == j2 == a):
            continue
        if j1 >= b:
            break
        if tag == 'equal':
            lo, hi = i1 + max(a, j1) - j1, i1 + min(b, j2) - j1
        else:
            lo, hi = i1, i2
        s = lo if s is None else min(s, lo)
        e = hi if e is None else max(e, hi)
    if s is None or e is None or e <= s:
        return None
    return s, e


def _near_fix(line, text, where):
    """重い窓が、直した所に掛かるか、語1つを挟まずに隣り合うか。直した所から離れた窓は、直しの良し悪しの手がかりに
    ならない（正しい長い文で、1か所の書き換えから離れた「て＋名詞＋を」の窓に紫が付いた・2026-11-14 作った正しい文624行）。
    リリース検査160行では、この部品が効く行の窓は全部が直した所に掛かっていた。既定は見ない（CN_FIXED_STILL_ODD_NEAR=1 で見る）。"""
    if os.environ.get('CN_FIXED_STILL_ODD_NEAR') != '1':
        # 既定では見ない: PC のリリース検査で、直した所から離れた窓の紫が消え、誤りの残る2行が紫なしになった
        # （2打の打ち違いの行は、1つ直した後も離れた所にもう1つ残る）。正しい文で得た1行より損が大きい
        return True
    from morphology import tokenize
    changed = [(j1, max(j2, j1 + 1)) for tag, i1, i2, j1, j2 in
               difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes() if tag != 'equal']
    toks = list(tokenize(text))
    idx = [i for i, t in enumerate(toks) if t.start < where[1] and t.end > where[0]]
    if not idx:
        return True
    a = toks[max(0, idx[0] - 1)].start
    b = toks[min(len(toks) - 1, idx[-1] + 1)].end
    return any(x < b and y > a for x, y in changed)


def _kana_line_explained_same_reading(line, text):
    """かなだけで打った行（漢字・片仮名が無い）が、かなの文法で全部説明が付き（pos_grammar.odd_kana_spans が無い）、
    書き換えが全部 かなを同じ読みの漢字に置いただけ（ちょっとまってね → 待ってね）なら、打ち違いの直しは無い。直した後の
    行の費用の高さは、かなと漢字の混ざり方のせいで、直しの崩れの手がかりにならない（2026-12-10 正しい文の紫の担当、
    作ったかなだけの正しい文 ちょっと待ってね・おなか空いたなあ に紫）。CN_FSO_KANA_LINE_SAME_READING=0 で前のまま"""
    if os.environ.get('CN_FSO_KANA_LINE_SAME_READING') == '0':
        return False
    if not line or any('一' <= c <= '鿿' or 'ァ' <= c <= 'ヺ' for c in line):
        return False
    try:
        import pos_grammar
        if pos_grammar.odd_kana_spans(line):
            return False
        if same_reading_line(line, text):
            return True
        return _wago_verb_only(line, text)
    except Exception:
        return False


def _wago_verb_only(line, text):
    """書き換えが全部 wago_verb の「和語の動詞を漢字に」（読みから表記を選んだ置き換え、すいた → 空いた）で、逆に
    戻すと元の行になるか。解析が漢字の読みを別に取る（空い を あい）と same_reading_line は外れるが、置き換えは同じ
    読みの表記を選んだもの（2026-12-10 正しい文の紫の担当、作ったかなだけの正しい文 おなかすいたなあ に紫）。
    CN_FSO_KANA_LINE_WAGO_VERB=0 で前のまま"""
    if os.environ.get('CN_FSO_KANA_LINE_WAGO_VERB') == '0':
        return False
    det = _ORIG_DET[0]
    if not det or not all(isinstance(d, (list, tuple)) and len(d) >= 3 and d[2] == '和語の動詞を漢字に'
                          and isinstance(d[0], str) and d[0] and all('ぁ' <= c <= 'ゖ' for c in d[0])
                          and isinstance(d[1], str) for d in det):
        return False
    back = text
    for d in det:
        if back.count(d[1]) != 1:
            return False
        back = back.replace(d[1], d[0])
    return back == line


_ORIG_DET = [None]


def _only_same_reading(line, text):
    """書き換えが全部、かなを同じ読みの漢字に置いただけ（みずをのむ → みずを飲む）か。読みが変わらないので打ち違いの
    直しではなく、直した後の文の費用（かなのまま残る和語の名詞で高い）は直しの良し悪しの手がかりにならない
    （2026-11-14 補正担当: かなだけの正しい行で、和語の動詞を漢字にした行の かなの名詞 に紫が付いた）。
    既定は見る（前のまま）。CN_FIXED_STILL_ODD_SAME_READING=1 で同じ読みの行を外す（かなの誤字の行の数え直しが済むまで試し）。"""
    if os.environ.get('CN_FIXED_STILL_ODD_SAME_READING') != '1':
        return False
    return same_reading_line(line, text)


def _same_line_reading(a, b):
    """2つの行の解析の読みが同じか（寄生に → 帰省に）"""
    def rd(x):
        from morphology import tokenize
        got = ''.join(t.reading if t.reading and t.reading != '*' else t.surface for t in tokenize(x))
        return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in got)
    try:
        return rd(a) == rd(b)
    except Exception:
        return False


def same_reading_line(line, text):
    """書き換えが全部、かなを同じ読みの漢字に置いただけか（切り替えに依らない。correction_entry の守りも使う）"""
    def hira(x):
        return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in x)
    if any('一' <= c <= '鿿' or c == '々' for c in line):
        return False            # 元の行に漢字が在る行は、読みを行ぜんたいで比べられない
    try:
        from morphology import tokenize
        got = ''.join(t.reading if t.reading and t.reading != '*' else t.surface for t in tokenize(text))
    except Exception:
        return False
    return hira(got) == hira(line)


def _kept_kana_cost_only(result, text):
    """高い費用が、和語なのでかなに戻した語（kana_keep: 水 → みず）だけのせいか。戻す前の漢字を当てた文で still_odd が
    何も拾わないときだけ True。かなのまま打った誤字の行（きょうかえし のような打ち違いが残る行）は、漢字を当てても高いので
    紫を残す（2026-11-14 全体評価の指摘: 同じ読みの行を全部外すと、かなの誤字の行の紫が消えた）。"""
    kk = result.get('_kana_kept')
    if not kk:
        return False
    try:
        pre = kk[0]
        mixed = text
        for tag, i1, i2, j1, j2 in sorted(difflib.SequenceMatcher(None, pre, text, autojunk=False).get_opcodes(),
                                          key=lambda o: -o[3]):
            if tag == 'replace' and any('一' <= c <= '鿿' for c in pre[i1:i2]) and all('ぁ' <= c <= 'ゖ' for c in text[j1:j2]):
                mixed = mixed[:j1] + pre[i1:i2] + mixed[j2:]
        return mixed != text and still_odd(mixed) is None
    except Exception:
        return False


def _spelling_only_mixed(line, text):
    """漢字の在る行で、書き換えが全部、かなの語を同じ読みの漢字の表記に置いただけ（ぼく → 僕・すてき → 素敵）か。
    打ち違いを直していないので、行は書き換え前のまま紫の要らない行と見た行で、直した後の費用の窓で紫を足す訳が無い
    （2026-11-28 補正担当: 正しい文 …に入るとすぐ式が・…と白い車 に「直した後も不自然」の紫）。かなだけの行は
    _only_same_reading の決まり（かなの誤字が残る行）のまま。CN_FSO_SPELLING_ONLY=0 で前のまま。"""
    if os.environ.get('CN_FSO_SPELLING_ONLY') == '0':
        return False
    if not any('一' <= c <= '鿿' or c == '々' for c in line):
        return False
    try:
        from morphology import tokenize
    except Exception:
        return False

    def hira(x):
        return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in x)
    ops = [o for o in difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes() if o[0] != 'equal']
    if not ops:
        return False
    for tag, i1, i2, j1, j2 in ops:
        src, dst = line[i1:i2], text[j1:j2]
        if tag != 'replace' or not src or not all('ぁ' <= c <= 'ゖ' for c in src):
            return False
        if not any('一' <= c <= '鿿' for c in dst):
            return False
        try:
            rd = ''.join(t.reading if t.reading and t.reading != '*' else t.surface for t in tokenize(dst))
        except Exception:
            return False
        if hira(rd) != src:
            return False
    return True


_KANA_NOUN_NEXT = set('をがにはでともへの、。')


def _kana_noun_window(text, where, limit=6):
    """費用の窓（直した後も不自然）が、直していないひらがなの語（まど・かぜ）に掛かっていて、その語を同梱の表の同じ読みの
    漢字の語（窓）に置いた文では still_odd が何も拾わないなら、和語の名詞をかなのまま残したせいの高さで、打ち違いでは
    ないと見て紫を付けない。語は窓に掛かる2〜4字のひらがなで、次の字が助詞か句読点の所だけ（2026-11-30 補正担当・作った
    正しい文 かなだけの行の まどを開けると）。CN_FSO_KANA_NOUN=0 で前のまま。"""
    if os.environ.get('CN_FSO_KANA_NOUN') == '0':
        return False
    try:
        import corrector
        corrector._table_readings_for_surface('')
        table = corrector._TABLE_SURFACES or {}
    except Exception:
        return False
    s, e = where
    hira = lambda c: 'ぁ' <= c <= 'ゖ'
    tried = 0
    for a in range(max(0, s - 3), min(e, len(text))):
        if not hira(text[a]):
            continue
        for b in range(a + 2, min(a + 4, len(text) - 1) + 1):
            if b <= s or not all(hira(c) for c in text[a:b]) or text[b] not in _KANA_NOUN_NEXT:
                continue
            faces = sorted((c, f) for c, f in table.get(text[a:b], ()) if all('一' <= ch <= '鿿' for ch in f))
            if not faces:
                continue
            tried += 1
            if tried > limit:
                return False
            mixed = text[:a] + faces[0][1] + text[b:]
            try:
                if still_odd(mixed) is None:
                    return True
            except Exception:
                return False
    return False


def _mark(line, result):
    text = result.get('corrected')
    if not isinstance(text, str) or text == line or result.get('odd_spans'):
        return result
    STATS['lines'] += 1
    if not _has_context(line, text):
        return result
    if _only_same_reading(line, text) and _kept_kana_cost_only(result, text):
        return result
    _ORIG_DET[0] = result.get('details')
    try:
        explained = _kana_line_explained_same_reading(line, text)
    finally:
        _ORIG_DET[0] = None
    if explained:
        return result
    if _spelling_only_mixed(line, text):
        return result
    # 直しがどれも 謙譲の お＋動詞の連用形＋する の形に同じ読みの動詞を置いたもの（honorific_stem: 作った例 お町します →
    # お待ちします）なら、文の形が直しの決め手で、行の費用の高さ（敬語の形が重く出る）は見ない（2026-12-01 うにの
    # 誤変換タブ）。CN_FSO_HONORIFIC_STEM=0 で前のまま
    det = [d for d in result.get('details') or () if isinstance(d, (list, tuple)) and len(d) >= 3]
    if det and all(d[2] == 'お＋動詞＋する' for d in det) and os.environ.get('CN_FSO_HONORIFIC_STEM') != '0':
        return result
    # 直しがどれも 語の組（髪に書く → 紙に書く）で、同じ読みの語を置いただけなら、組の決め手で直した行で、行の費用の
    # 高さ（短い行で重く出る）は見ない（2026-12-06 うにの変換タブ）。CN_FSO_COLLOC_SAME=0 で前のまま
    if (det and all(d[2] == '語の組' for d in det) and os.environ.get('CN_FSO_COLLOC_SAME') != '0'
            and _same_line_reading(line, text)):
        return result
    _ORIG[0] = line
    try:
        where = _still_odd_fields(line, text)
    finally:
        _ORIG[0] = None
    if where is None:
        return result
    # 直した行に かなのまま残った和語の動詞（手紙を｜かく）を漢字にすると（例文の組で決まる時だけ: wago_verb）何も
    # 拾わないなら、高さは かなの動詞のせい。漢字にした行を答えにする（2026-12-01 うにの変換タブ）。
    # CN_FSO_WAGO_VERB=0 で前のまま
    if os.environ.get('CN_FSO_WAGO_VERB') != '0':
        try:
            import wago_verb
            wv = wago_verb.repair_line(line, dict(result))
            t2 = wv.get('corrected') if isinstance(wv, dict) else None
            if isinstance(t2, str) and t2 != text:
                _ORIG[0] = line
                try:
                    w2 = _still_odd_fields(line, t2)
                finally:
                    _ORIG[0] = None
                if w2 is None:
                    return wv
        except Exception:
            pass
    if (where == 'fix' or isinstance(where, tuple) and where[0] == 'fix') and os.environ.get('CN_FSO_KANA_NOUN_FIX') != '0' \
            and _kana_noun_window(text, (0, len(text)), limit=10):
        # 直した所が不自然と出ても、直していないかなの名詞（まえ）を漢字（前）に置くと何も拾わないなら、かなの名詞の
        # せいの高さ（2026-11-30 補正担当・作った正しい文 でかけるまえに、でんきをけしてね）。CN_FSO_KANA_NOUN_FIX=0 で前のまま
        return result
    if isinstance(where, tuple) and where[0] == 'fix':
        span = to_line(line, text, where[1], max(where[2], where[1] + 1))
    elif where == 'fix':
        ops = [o for o in difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes() if o[0] != 'equal']
        a, b = ops[0][1], ops[-1][2]
        span = (a, b) if b > a else (max(0, a - 1), min(len(line), a + 1))
    else:
        if not _near_fix(line, text, where):
            return result
        if _kana_noun_window(text, where):
            return result
        span = to_line(line, text, *where)
        # 窓の字が直す前の行のその所と同じ（直しに掛からない所）なら、その所の不自然さは直す前から
        # 在ったもので、直しの崩れではない（2026-12-01 うにの誤変換タブ）。ただし離れた2打の行では、残った打ち違いの
        # 印にもなるので（run850: 10行が紫から誤った書き換えに）既定は見ない。CN_FSO_WINDOW_UNCHANGED=1 で試す
        if (span is not None and line[span[0]:span[1]] == text[where[0]:where[1]]
                and os.environ.get('CN_FSO_WINDOW_UNCHANGED') == '1'):
            return result
    if span is None:
        return result
    out = dict(result)
    out['odd_spans'] = [span]
    out['odd_reasons'] = [(span[0], span[1], REASON)]
    STATS['marked'] += 1
    back = _guess_only_back(line, result, span)
    if back is not None:
        return back
    return out


GUESS_ONLY = ('常用外の字',)


RESPELL = ('紫の所の打ち違い',)


def _kanji_respell_only(det):
    """直しがどれも紫の所の読み直しで、元の所が漢字だけ（人が IME で確定した漢字の語）か。直した後もまだ不自然なら、
    読み直しは文を良くしていないので、元の漢字に戻して紫だけにする（2026-11-15 うにの画面: 漢字3字の語を
    1字だけ別の読みに替え、直した後も不自然の紫が残っていた）。CN_FSO_RESPELL_BACK=0 で前のまま。"""
    if os.environ.get('CN_FSO_RESPELL_BACK') == '0':
        return False
    return all(d[2] in RESPELL and isinstance(d[0], str) and d[0]
               and all('一' <= c <= '鿿' or c in '々〆ヶ' for c in d[0]) for d in det)


def _eats_particle(line, text, det, subs=('格助詞',)):
    """直しがどれも紫の所の読み直しで、読みの在る2字以上の名詞のすぐ後ろの格助詞を巻き込んで替え、直した後その名詞の
    後ろに助詞が無くなったか。直した後もまだ不自然なら、読み直しは名詞と助詞のつながりを壊しただけなので、戻して
    紫だけにする（2026-11-23 補正担当、うに 誤判定タブ: 名詞＋を＋っ の打ち違いが「名詞＋別のかな」に書き換わり、
    紫も残っていた）。CN_FSO_EATS_PARTICLE=0 で前のまま"""
    if os.environ.get('CN_FSO_EATS_PARTICLE') == '0' or not det or not all(d[2] in RESPELL for d in det):
        return False
    try:
        from morphology import tokenize
        tk = list(tokenize(line))
        nt = list(tokenize(text))
    except Exception:
        return False
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes():
        if tag == 'equal':
            continue
        for k, t in enumerate(tk):
            if (k == 0 or t.pos != '助詞' or not str(t.pos_sub or '').startswith(subs)
                    or not (i1 <= t.start and t.end <= i2)):
                continue
            p = tk[k - 1]
            if p.pos != '名詞' or not getattr(p, 'has_reading', True) or len(p.surface) < 2 or p.end != t.start:
                continue
            q = [u for u in nt if u.start == p.end]
            if q and q[0].pos != '助詞':
                return True
    return False


EATS_REASON = '直すと前の語の後ろの助詞が無くなるので、書き換えずに紫だけにしました'


STILL_ODD_REASON = '打った漢字を直しても、その所がまだ不自然なので、書き換えずに紫だけにしました'


def _kana_part_particle(line, i1, i2):
    """line[i1:i2] のかなの字が、元の行の解析で助詞の語（寝ぐせ｜で｜髪）にそっくり収まるか。IME の変換の残り
    （入力茶う の う）のような語でないかなは、打ち違いの直し（入力中）の所なので戻さない。"""
    try:
        from morphology import tokenize
        toks = list(tokenize(line))
    except Exception:
        return False
    kana = [k for k in range(i1, i2) if 'ぁ' <= line[k] <= 'ゖ']
    if not kana:
        return False
    for k in kana:
        t = [u for u in toks if u.start <= k < u.end]
        if not t or t[0].pos != '助詞' or t[0].start < i1 or t[0].end > i2:
            return False
    return True


def _still_odd_back(line, result):
    """打った漢字（IME で確定した漢字だけの所）を書き換えたのに、直した所に紫がまだ掛かっているなら、直しは文を
    良くしていないので元の字に戻して紫だけにする（2026-11-25 補正担当、正しい文2000行の壊した行: 客間に→客に・
    免許要るの→するの が紫付きで残っていた）。CN_FSO_STILL_ODD_BACK=0 で前のまま"""
    if os.environ.get('CN_FSO_STILL_ODD_BACK') == '0':
        return None
    text = result.get('corrected')
    odd = [tuple(x[:2]) for x in result.get('odd_spans') or ()]
    if not isinstance(text, str) or text == line or not odd:
        return None
    ops = [o for o in difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes() if o[0] != 'equal']
    if not ops:
        return None
    good = []
    for _tag, i1, i2, j1, j2 in ops:
        src = line[i1:i2]
        # 打ったかなを同じ字数のかなに替えた所も、直した所に紫が残るなら戻す（2026-11-28 補正担当・例文の正しい文:
        # あほくさい → あわくさい に紫）。CN_FSO_STILL_ODD_BACK_KANA=0 で前のまま
        # 替えた先もひらがなの時だけ（ぽけもん → ポケモン の片仮名・ねてない → 寝てない の漢字は、かなだけの行を
        # 外来語は片仮名・和語の動詞は漢字にする決まりの直しなので戻さない・2026-11-28 検査の全タブ比べ）
        kana_ok = (os.environ.get('CN_FSO_STILL_ODD_BACK_KANA') != '0' and src
                   and all('ぁ' <= c <= 'ゖ' for c in src) and j2 - j1 == i2 - i1
                   and (all('ぁ' <= c <= 'ゖ' for c in text[j1:j2])
                        # 記号（ね｜め → ね？・同じキーの記号の読み替え）も同じ。矢印で並べた行の左（打ったとおりの形）を
                        # 書き換えていた（2026-11-29 検査の全タブ比べ）。CN_FSO_BACK_KANA_SYMBOL=0 で batch753 のまま
                        or (os.environ.get('CN_FSO_BACK_KANA_SYMBOL') != '0' and text[j1:j2]
                            and all(__import__('unicodedata').category(c)[0] in 'PS' for c in text[j1:j2]))))
        # 打った漢字とかなをまたいで替えた所（で髪 → 手紙）も、直した所に紫が残るなら戻す（2026-12-06 補正担当、
        # うに 誤判定タブ: 寝ぐせで髪が → 寝ぐせ手紙が＋紫）。既定はオフ（CN_FSO_BACK_MIXED=1 で使う）: 寝ぐせ は
        # 交ぜ書きの読み（batch838）で直り、これは などの下場合 → などにした場合 の良い直しまで戻した（839 の写し比べ）
        mixed_ok = (os.environ.get('CN_FSO_BACK_MIXED') == '1' and src and any('一' <= c <= '鿿' for c in src)
                    and all('一' <= c <= '鿿' or c in '々' or 'ぁ' <= c <= 'ゖ' for c in src)
                    and _kana_part_particle(line, i1, i2))
        if not src or not (all('一' <= c <= '鿿' or c in '々' for c in src) or kana_ok or mixed_ok):
            good.append(False)
            continue
        # 紫が直した所そのものに重なる（隣に付くだけの紫は別の所の印なので見ない）
        # 字を消しただけの直し（差釣れ → 差れ）は、消した所に接する紫も直した所の紫に数える（2026-12-06 補正担当、
        # 写しのタブ: 打った漢字を消した後ろに紫が残っていた）。CN_FSO_BACK_DELETE_EDGE=0 で前のまま
        edge = os.environ.get('CN_FSO_BACK_DELETE_EDGE') != '0'
        good.append(any((a < j2 and j1 < b) if j2 > j1 else ((a <= j1 <= b) if edge else (a < j1 < b))
                        for a, b in odd))
    if not all(good):
        # 一部の直しだけが当たる行（説明ぶん→説明文 は良い直し、差釣れ→差れ には紫）は、当たる所だけ戻す。ほかの直しに
        # 紫が掛かっていない時だけ（2026-12-06 補正担当、写しのタブ）。CN_FSO_BACK_PARTIAL=0 で前のまま
        if os.environ.get('CN_FSO_BACK_PARTIAL') == '0' or not any(good):
            return None
        # 戻すのは漢字を消しただけの所だけ（漢字をかなに替えた所 出→で は他の直しと組の直しのことがある・束 one_slip-155）
        if any(g and j2 > j1 for g, (_tag, i1, i2, j1, j2) in zip(good, ops)):
            return None
        for g, (_tag, i1, i2, j1, j2) in zip(good, ops):
            if not g and any((a < j2 and j1 < b) if j2 > j1 else (a <= j1 <= b) for a, b in odd):
                return None
        parts, marks, at, pos = [], [], 0, 0
        for g, (_tag, i1, i2, j1, j2) in zip(good, ops):
            parts.append(text[at:j1])
            pos += j1 - at
            piece = line[i1:i2] if g else text[j1:j2]
            if g:
                marks.append((pos, pos + max(len(piece), 1)))
            parts.append(piece)
            pos += len(piece)
            at = j2
        parts.append(text[at:])
        new = ''.join(parts)
        keep = [x for x in result.get('odd_reasons') or () if not any(
            (x[0] < m[1] and m[0] < x[1]) for m in [(o[3], max(o[4], o[3] + 1)) for g, o in zip(good, ops) if g])]
        # 戻した所の後ろの紫は位置がずれるので、戻した字数の差で移す
        def mv(p):
            d = 0
            for g, (_tag, i1, i2, j1, j2) in zip(good, ops):
                if g and j2 <= p:
                    d += (i2 - i1) - (j2 - j1)
            return p + d
        kept = [(mv(x[0]), mv(x[1]), x[2]) for x in keep if len(x) >= 3
                and not any(o[3] <= x[0] <= o[4] for g, o in zip(good, ops) if g)]
        ops2 = [o for o in difflib.SequenceMatcher(None, line, new, autojunk=False).get_opcodes() if o[0] != 'equal']
        out = dict(result)
        reasons = kept + [(m0, m1, STILL_ODD_REASON) for m0, m1 in marks]
        out.update({'corrected': new, 'changed': new != line, 'spans': [[o[3], o[4]] for o in ops2],
                    'original_spans': [[o[1], o[2]] for o in ops2],
                    'details': [d for d in result.get('details') or () if not (
                        isinstance(d, (list, tuple)) and len(d) >= 2 and isinstance(d[1], str)
                        and (d[1] not in new or d[0] in [line[o[1]:o[2]] for g, o in zip(good, ops) if g]))],
                    'odd_spans': [[r[0], r[1]] for r in reasons], 'odd_reasons': reasons})
        out.pop('unsure_spans', None)
        return out

    marks = [(o[1], max(o[2], o[1] + 1)) for o in ops]
    out = dict(result)
    out.update({'corrected': line, 'changed': False, 'spans': [], 'original_spans': [], 'details': [],
                'odd_spans': marks, 'odd_reasons': [(a, b, STILL_ODD_REASON) for a, b in marks]})
    out.pop('unsure_spans', None)
    return out


def _eats_particle_pair(line, text):
    """助詞のすぐ後ろの助詞（僕と｜で｜車）を、その後ろの語と合わせて漢字の別の語に替え（で車→打者）、直した後その所に
    助詞が無くなったか（2026-11-25 補正担当、正しい文2000行の壊した行）。助詞が2つ続く形（とで・には・とも）は普通の
    書き方で、読み直しで1つを消すのは文の形を変える。重ねて打った同じ助詞を抜く直し（をを→を）は見ない（替える字が
    漢字を含む時だけ）。CN_FSO_EATS_PARTICLE_PAIR=0 で前のまま"""
    if os.environ.get('CN_FSO_EATS_PARTICLE_PAIR') == '0':
        return None
    try:
        from morphology import tokenize
        tk = list(tokenize(line))
        nt = list(tokenize(text))
    except Exception:
        return None
    marks = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes():
        if tag == 'equal':
            continue
        if not any('一' <= c <= '鿿' for c in text[j1:j2]):
            continue
        for k, t in enumerate(tk):
            if k == 0 or t.pos != '助詞' or not (i1 <= t.start < i2):
                continue
            p = tk[k - 1]
            if p.pos != '助詞' or p.end != t.start or p.end > i1:
                continue
            # 2つ続いて普通の形になるのは 格助詞＋格助詞・係助詞（と｜で・に｜は・と｜も）だけを見る
            if not (str(p.pos_sub or '').startswith('格助詞') and str(t.pos_sub or '').startswith(('格助詞', '係助詞'))):
                continue
            q = [u for u in nt if u.start == p.end]
            if q and q[0].pos != '助詞':
                marks.append((i1, max(i2, i1 + 1)))
                break
    return marks or None



def _eats_particle_back(line, result):
    """紫の所の読み直しが、2字以上の辞書の名詞のすぐ後ろの助詞（格助詞・係助詞）を巻き込んで消すなら、直した後に紫が
    無くても採らず、元の字に紫だけ（2026-11-25 補正担当、うに タイピング検査: 名詞＋は＋打ち違い の は まで別の字に
    替え、紫も消えていた。直した後の行が紫なしで読めることは、助詞を消した直しの決め手にならない）。
    CN_FSO_EATS_PARTICLE_ALWAYS=0 で前のまま"""
    if os.environ.get('CN_FSO_EATS_PARTICLE_ALWAYS') == '0':
        return None
    text = result.get('corrected')
    if not isinstance(text, str) or text == line:
        return None
    det = [d for d in result.get('details') or () if isinstance(d, (list, tuple)) and len(d) >= 3]
    if not _eats_particle(line, text, det, subs=('格助詞', '係助詞')):
        pair = _eats_particle_pair(line, text)
        if not pair:
            return None
        out = dict(result)
        if os.environ.get('CN_FSO_EATS_PAIR_QUIET') == '1':
            # 助詞が2つ続く形（とで・には）は普通の書き方なので、直しを戻した元の行には紫も付けない
            # （2026-11-28 補正担当、正しい文 …と僕とで車を…）。既定は紫だけのまま: 打ち違いの行（部署では＋打ち違い）の
            # 紫も消えた（束の two_apart で1行）。CN_FSO_EATS_PAIR_QUIET=1 で紫を付けない
            pair = []
        # 直しがどれも 打ったかな を同じ読みの漢字にしただけ（に｜はいって → に入って）なら、元の行は読みのとおりで
        # 打ち違いは無い。直しを戻し、紫も付けない（2026-11-30 補正担当・作った正しい文）。CN_FSO_EATS_PAIR_SAME_READING=0 で前のまま
        if pair and os.environ.get('CN_FSO_EATS_PAIR_SAME_READING') != '0':
            _ops = [o for o in difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes() if o[0] != 'equal']
            if _ops and all(_same_reading_op(line, text, o) for o in _ops):
                pair = []
        out.update({'corrected': line, 'changed': False, 'spans': [], 'original_spans': [], 'details': [],
                    'odd_spans': pair, 'odd_reasons': [(a, b, EATS_REASON) for a, b in pair]})
        out.pop('unsure_spans', None)
        return out
    ops = [o for o in difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes() if o[0] != 'equal']
    marks = [(o[1], max(o[2], o[1] + 1)) for o in ops]
    out = dict(result)
    out.update({'corrected': line, 'changed': False, 'spans': [], 'original_spans': [], 'details': [],
                'odd_spans': marks, 'odd_reasons': [(a, b, EATS_REASON) for a, b in marks]})
    out.pop('unsure_spans', None)
    return out


_IM = [None]


def _guess_only_back(line, result, span):
    """直しがどれも推し量りだけの直し（常用外の字を1打違いの身近な語に: 作った例 誤変換の佑 → 多角）で、直した後も
    その辺りが不自然なら、直しは戻して元の行に紫だけ（誤った直しより紫・2026-11-14 未解決タブ）。
    CN_FSO_GUESS_BACK=0 で前のまま"""
    if os.environ.get('CN_FSO_GUESS_BACK') == '0':
        return None
    det = [d for d in result.get('details') or () if isinstance(d, (list, tuple)) and len(d) >= 3]
    if not det:
        return None
    if (not all(d[2] in GUESS_ONLY for d in det) and not _kanji_respell_only(det)
            and not _eats_particle(line, result.get('corrected') or line, det)):
        return None
    ops = [o for o in difflib.SequenceMatcher(None, line, result.get('corrected') or line, autojunk=False).get_opcodes()
           if o[0] != 'equal']
    if not ops or not all(span[0] <= o[2] and o[1] <= span[1] for o in ops):      # 重なるか隣り合う
        return None
    # ローマ字入力の読み直しは打鍵の戻しで決めた形。紫が直した所と重ならず隣に在るだけなら、不自然なのは隣の別の語で、
    # 直しは戻さない（2026-11-19 うに: ローマ字の 黄阿木の補油国書 が 会議の に直らなくなった）。CN_FSO_RESPELL_BACK_ROMAJI_TOUCH=0 で前のまま
    if (_IM[0] == 'romaji' and not all(d[2] in GUESS_ONLY for d in det)
            and os.environ.get('CN_FSO_RESPELL_BACK_ROMAJI_TOUCH') != '0'
            and not any(o[1] < span[1] and span[0] < max(o[2], o[1] + 1) for o in ops)):
        return None
    out = dict(result)
    marks = [(o[1], max(o[2], o[1] + 1)) for o in ops]
    out.update({'corrected': line, 'changed': False, 'spans': [], 'original_spans': [], 'details': [],
                'odd_spans': marks,
                'odd_reasons': [(a, b, (f'「{line[a:b]}」は常用漢字の外の字で、打ち違いを戻すとより自然な文になります'
                                        if all(d[2] in GUESS_ONLY for d in det)
                                        else '前後の語とのつながりが辞書で確かめられません'))
                                for a, b in marks]})
    return out


def correct_line(line, *args, **kwargs):
    result = _orig['correct_line'](line, *args, **kwargs)
    if not _on() or not isinstance(line, str) or not isinstance(result, dict):
        return result
    _IM[0] = kwargs.get('input_method', args[3] if len(args) > 3 else 'kana')
    try:
        back = _eats_particle_back(line, result)
        if back is not None:
            return back
    except Exception:
        pass
    try:
        out = _mark(line, result)
    except Exception:
        return result
    finally:
        _IM[0] = None
    try:
        return _romaji_respell_mark(line, result, out, args, kwargs)
    except Exception:
        return out


import contextvars as _cv
_RESPELL_MARK = _cv.ContextVar('cn_fso_respell_mark', default=False)


def _romaji_respell_mark(line, before, out, args, kwargs):
    """ローマ字入力で、この段が直した所の外に足した紫（会議の｜補油国書: 2つ目の打ち違い）を、紫の所の読み直し
    （odd_respell のローマ字の打鍵の戻し: hoyukokusho → houkokusho）でもう1度見る。この段は読み直しの後にあるので、
    この紫は読み直しを通っていなかった（2026-11-19 うに: ローマ字で 会議の報告書 が直らない）。紫の残らない形が
    はっきり1つの時だけ採る。直した所に重なる紫は見ない。CN_FSO_ROMAJI_RESPELL=0 で前のまま"""
    im = kwargs.get('input_method', args[3] if len(args) > 3 else 'kana')
    if (im != 'romaji' or os.environ.get('CN_FSO_ROMAJI_RESPELL') == '0' or _RESPELL_MARK.get()
            or out is before or not out.get('odd_spans') or before.get('odd_spans')):
        return out
    text = out.get('corrected') or line
    if text == line:
        return out
    ops = [o for o in difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes() if o[0] != 'equal']
    if any(o[1] < sp[1] and sp[0] < max(o[2], o[1] + 1) for sp in out['odd_spans'] for o in ops):
        return out
    import correction_entry as ce
    store = args[0] if args else kwargs.get('store')
    decisions = kwargs.get('decisions', args[2] if len(args) > 2 else None)
    context_vec = kwargs.get('context_vec', args[4] if len(args) > 4 else None)
    dict_index = kwargs.get('dict_index', args[5] if len(args) > 5 else None)
    tok = _RESPELL_MARK.set(True)
    try:
        def run(t):
            return ce.correct_line(t, *args, **kwargs)
        got = ce._odd_respell(line, out, run, store, dict_index, context_vec, decisions, im)
    finally:
        _RESPELL_MARK.reset(tok)
    if not isinstance(got, dict) or got is out or (got.get('corrected') or line) == text or got.get('odd_spans'):
        return out
    return got


def install():
    import correction_entry as ce
    if 'correct_line' in _orig:
        return
    _orig['correct_line'] = ce.correct_line
    # 呼ぶ側（analysis_worker）は inspect.signature で引数を確かめる。包みが元の関数の引数の形を見せるようにする
    functools.update_wrapper(correct_line, ce.correct_line)
    ce.correct_line = correct_line


def uninstall():
    import correction_entry as ce
    fn = _orig.pop('correct_line', None)
    if fn is not None and ce.correct_line is correct_line:
        ce.correct_line = fn
    correct_line.__dict__.pop('__wrapped__', None)
