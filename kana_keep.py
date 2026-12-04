# CorrectNote — 誤字補正メモ帳
# Copyright (C) 2026 Takahashi Yuu
# SPDX-License-Identifier: GPL-3.0-or-later
"""
かなで書いた和語を、そのまま漢字に変えない段（kana_keep・補正担当・2026-11-01）。

うにさん 11-01 02:46Z: ひらがな・おもちゃ・あたりに・あたり・ずれ・ちいさい・おしえる・むすめ・ものさし・ひとつ は
「ひらがなのまま漢字にしなくてよいもの」。10-31 03:06Z「かなだけの行も、漢字にするべき部分は漢字に」の対象は
しょくじけん・変換ちゅう・でんわばんごう のような漢語。

決め手は語の成り立ち（語種）: 漢字の表記の字がどれも音読み（kanji_onkun.is_on_reading）で読める語（漢語:
電話・番号・食事・変換中）は漢字にする。訓読み・熟字訓・送り仮名の付く語（和語: 平仮名・玩具（おもちゃ）・辺り・
小さい・教える・娘・物差し・一つ）と、平仮名の和語を片仮名にしただけの形（ずれ→ズレ）は、かなで書いても自然なので、打ち違いを直したのではなく読みをそのまま漢字に
変えただけの所は、元のかなに戻す。打ち違いを直した所（読みが替わった所）は触らない。特定の語は名指ししない。
"""
import difflib
import os


def _kk_rule(rid):
    """ひらがなのまま通す一覧の決まりの向き（kana_keep_list・2026-11-14）。読めなければ True（今までどおり）"""
    try:
        import kana_keep_list
        return kana_keep_list.rule_on(rid)
    except Exception:
        return True


def _hira(s):
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in s or '')


def _is_hira(s):
    return bool(s) and all('ぁ' <= c <= 'ゖ' or c == 'ー' for c in s)


def _kanji(c):
    return '一' <= c <= '鿿' or c == '々'


_VOICE = str.maketrans('かきくけこさしすせそたちつてとはひふへほ', 'がぎぐげござじずぜぞだぢづでどばびぶべぼ')
_HALF = str.maketrans('はひふへほ', 'ぱぴぷぺぽ')


def _kata(c):
    return 'ァ' <= c <= 'ヶ' or c == 'ー'


def _loan_runs(line, fixed):
    """fixed の片仮名の並び（2字以上）のうち、line の同じ位置の平仮名をそのまま片仮名にした所で、並び全体が外来語
    （native_katakana が False）のものの (始め, 終わり)。行の長さが同じ所だけ見る"""
    if len(line) != len(fixed):
        return []
    out, i = [], 0
    while i < len(fixed):
        if not _kata(fixed[i]) or fixed[i] == 'ー':
            i += 1
            continue
        j = i
        while j < len(fixed) and _kata(fixed[j]):
            j += 1
        hira = ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in fixed[i:j])
        if j - i >= 2 and line[i:j] == hira and not native_katakana(fixed[i:j], hira):
            out.append((i, j))
        i = j
    return out


def native_katakana(face, reading):
    """片仮名だけの表記で、読みが和語（活用する語の形: ずれる の ずれ）か。外来語（てれび・こんぴゅーた）は False。"""
    if not face or not all(_kata(c) for c in face):
        return False
    try:
        import reading_lattice
        reading_lattice.load()
        rows = reading_lattice._table.get(reading, ())
    except Exception:
        return False
    # 片仮名の表記がよく使われ、同じ読みの漢字の表記（名詞の 御簾・動詞の 見す）はどれもめったに使わない語（ミス）は
    # 外来語（2026-11-04・にゅうりょくみす が 入力みす に戻っていた）
    if os.environ.get('CN_KANA_KEEP_LOAN_RANK') != '0':
        try:
            import ime_reconvert as _R
            kf = [row[0] for row in rows if row and row[0] and any(_kanji(c) for c in row[0])]
            if 0 < _R._rank(face) <= 470 and (not kf or min(_R._rank(f) for f in kf) > 650):
                return False
        except Exception:
            pass
    # 同じ読みに動詞・形容詞（活用する語＝和語）の行が在るもの（ずれる の ずれ）。名詞だけの読み（てれび・ぱそこん）は外来語
    if any(len(row) > 4 and row[4] in ('動詞', '形容詞') for row in rows):
        return True
    # 同じ読みの名詞に、平仮名の表記と漢字だけの表記が両方在るもの（うどん・饂飩、たばこ・煙草）は、平仮名で書くのが
    # 普通の語。片仮名にしない（2026-11-03 うに 未解決タブ「補正しなくてよい」）。漢字の表記の無い名詞（てれび・ぱそこん）は外来語
    if os.environ.get('CN_KANA_KEEP_KANJI_FACE') != '0':
        names = [row for row in rows if len(row) > 4 and row[4] == '名詞']
        kanji_faces = [row[0] for row in names if row[0] and all(_kanji(c) for c in row[0])]
        if any(row[0] == reading for row in names) and kanji_faces:
            return True
    return False


def _variants(r):
    """音読みの連濁・半濁・促音の形（番→ばん・ぱん、一→いっ）。"""
    out = {r}
    if r:
        out.add(r[0].translate(_VOICE) + r[1:])
        out.add(r[0].translate(_HALF) + r[1:])
        if r[-1] in 'つちくき':
            out.add(r[:-1] + 'っ')
    return out


def is_kango(face, reading):
    """表記の漢字がどれも音読みで、かなの字はそのままで、読みをちょうど言い切れるか。漢字の無い表記は False。"""
    import kanji_onkun as K
    if not face or not reading or not any(_kanji(c) for c in face):
        return False
    if any(not _kanji(c) for c in face):
        return False      # 送り仮名・かなの混ざる表記（小さい・物差し）は和語
    memo = {}

    def go(i, j):
        if i == len(face):
            return j == len(reading)
        key = (i, j)
        if key in memo:
            return memo[key]
        ok = False
        ch = face[i]
        cands = set()
        for r in K.readings_of(ch):
            if K.is_on_reading(ch, r):
                cands |= _variants(r)
        for r in cands:
            if r and reading.startswith(r, j) and go(i + 1, j + len(r)):
                ok = True
                break
        memo[key] = ok
        return ok
    return go(0, 0)


_SAHEN_TAIL = tuple('しじせぜすずさざ')


def is_kango_sahen(face, reading):
    """漢字1字の音読み＋サ変の活用の字（察し・適し・感じ: 察する・適する・感じる）か。字は音読みで、かなは活用の字
    だけなので漢語（漢字に）。音読みは2字の読み（さっ・てき・かん）だけ（1字の け は 消す の語幹と同じ形）。
    CN_KANA_KEEP_SAHEN=0 で前のまま（2026-11-08 手分けA）。"""
    if os.environ.get('CN_KANA_KEEP_SAHEN') == '0':
        return False
    if not face or len(face) < 2 or not _kanji(face[0]) or any(_kanji(c) for c in face[1:]):
        return False
    tail = face[1:]
    if tail[0] not in _SAHEN_TAIL or not reading.endswith(tail) or len(reading) - len(tail) < 2:
        return False
    return is_kango(face[0], reading[:-len(tail)])


def _reading(text):
    from morphology import tokenize
    out = []
    for t in tokenize(text):
        if _is_hira(t.surface):
            out.append(t.surface)
        elif t.has_reading and t.reading:
            out.append(_hira(t.reading))
        else:
            return ''
    return ''.join(out)


def _conversions(line, fixed):
    """[(元の開始, 元の終わり, 直した開始, 直した終わり)]: かなの並びを、読みを替えずに漢字の語にしただけの所。
    語の区切り（解析の語）まで広げる（あたり→辺り は あた｜り の り が同じ字として残る）。"""
    from morphology import tokenize
    toks = list(tokenize(fixed))
    out = []
    ops = difflib.SequenceMatcher(None, line, fixed, autojunk=False).get_opcodes()
    # 送り仮名を挟んで1語の中で替わった所（とりたて → 取り立て: と→取・た→立 の2つの替え）は1つにまとめて見る。
    # 分けて見ると語の区切りまで広げた所が元の行と合わず、和語の名詞が漢字のまま残っていた（2026-11-09 うにの未解決タブ）。
    # CN_KANA_KEEP_JOIN_OKURI=0 で前のまま
    if os.environ.get('CN_KANA_KEEP_JOIN_OKURI') != '0':
        joined = []
        for o in ops:
            if o[0] == 'equal':
                joined.append(o)
                continue
            if (len(joined) >= 2 and joined[-1][0] == 'equal' and joined[-2][0] == 'replace' and o[0] == 'replace'
                    and _is_hira(line[joined[-1][1]:joined[-1][2]])
                    and any(t.start < joined[-2][4] and joined[-2][3] < t.end and t.start < o[4] and o[3] < t.end
                            for t in toks)):
                p = joined[-2]
                joined[-2:] = [('replace', p[1], o[2], p[3], o[4])]
                continue
            joined.append(o)
        ops = joined
    for tag, i1, i2, j1, j2 in ops:
        if tag != 'replace' or not any(_kanji(c) or _kata(c) for c in fixed[j1:j2]):
            continue
        cover = [t for t in toks if t.end > j1 and t.start < j2]
        if not cover:
            continue
        s, e = min(t.start for t in cover), max(t.end for t in cover)
        # 広げた分は元の行と同じ字（equal の所）でなければならない
        if line[i1 - (j1 - s):i1] != fixed[s:j1] or line[i2:i2 + (e - j2)] != fixed[j2:e]:
            continue
        a, b = i1 - (j1 - s), i2 + (e - j2)
        if a < 0 or not _is_hira(line[a:b]):
            continue
        if _reading(fixed[s:e]) != line[a:b]:
            continue          # 読みが替わった所＝打ち違いの直し。触らない
        # 漢字の語と片仮名の語が続けて置かれた所（にゅうりょくみす → 入力ミス）は語ごとに見る。まとめて見ると
        # 漢語＋外来語の並びが漢語にならず、漢語の所までかなに戻っていた（2026-11-04）
        if len(cover) > 1 and os.environ.get('CN_KANA_KEEP_PER_WORD') != '0':
            parts, at, ok = [], a, True
            for t in cover:
                rd = _reading(t.surface) if any(_kanji(c) or _kata(c) for c in t.surface) else t.surface
                if not rd or line[at:at + len(rd)] != rd:
                    ok = False
                    break
                if rd != t.surface:
                    parts.append((at, at + len(rd), t.start, t.end))
                at += len(rd)
            # 漢語の名詞と和語の語が続けて置かれた所（にゅうりょくみ → 入力見）も語ごとに見る。まとめると漢語＋和語の
            # 並びが漢語にならず、漢語の所までかなに戻っていた（2026-11-20 うにの解決タブ）。CN_KANA_KEEP_PER_KANGO=0 で前のまま
            if ok and at == b and parts and any(
                    all(_kata(c) for c in fixed[x:y])
                    or (os.environ.get('CN_KANA_KEEP_PER_KANGO') != '0' and len(parts) > 1
                        and (is_kango(fixed[x:y], line[p_:q_]) or is_kango_sahen(fixed[x:y], line[p_:q_])))
                    for p_, q_, x, y in parts):
                # 漢語の名詞と一緒に置かれた動詞（入力｜見ています の 見）は、和語の名詞ではないので戻さない
                # （和語の動詞は漢字。1語の動詞だけを置いた所は今まで通り）
                if os.environ.get('CN_KANA_KEEP_PER_KANGO') != '0' and not any(
                        all(_kata(c) for c in fixed[x:y]) for _p, _q, x, y in parts):
                    verbs = {(t.start, t.end) for t in cover if t.pos == '動詞'}
                    parts = [pt for pt in parts if (pt[2], pt[3]) not in verbs]
                out.extend(parts)
                continue
        out.append((a, b, s, e))
    return out


def wago_kana_respell(line, fixed):
    """かなで打った所を打ち違いとして読みごと直したとき（くたせさい→下さい）、直した語が和語なら漢字にせずかなで書く
    （くださいと打つ人は ください と書く・かなのままでよいのは和語 2026-11-01 うに）。漢語（電話）は漢字のまま。"""
    import os
    if os.environ.get('CN_RESPELL_WAGO_KANA') == '0' or not fixed or fixed == line or not _kk_rule('wago_respell'):
        return fixed
    from morphology import tokenize
    toks = list(tokenize(fixed))
    new = fixed
    for tag, i1, i2, j1, j2 in sorted(difflib.SequenceMatcher(None, line, fixed, autojunk=False).get_opcodes(),
                                      key=lambda o: o[3], reverse=True):
        if tag != 'replace' or not any(_kanji(c) for c in fixed[j1:j2]):
            continue
        if not _is_hira(line[i1:i2]) and not _typed_kana_head(line[i1:i2], fixed[j1:j2]):
            continue
        cover = [t for t in toks if t.end > j1 and t.start < j2]
        if not cover:
            continue
        s, e = min(t.start for t in cover), max(t.end for t in cover)
        if line[i1 - (j1 - s):i1] != fixed[s:j1] or line[i2:i2 + (e - j2)] != fixed[j2:e]:
            continue
        a, b = i1 - (j1 - s), i2 + (e - j2)
        if a < 0:
            continue
        rd = _reading(fixed[s:e])
        if not _is_hira(line[a:b]) and not (rd and _typed_kana_head(line[a:b], fixed[s:e], rd)):
            continue
        if not rd or rd == line[a:b]:
            continue          # 読みを替えない漢字化は repair_line の受け持ち
        try:
            if is_kango(fixed[s:e], rd):
                continue
            if os.environ.get('CN_RESPELL_WAGO_KANA_TOKENS') != '0':
                # 直した所が漢語＋助詞（返事を）にわたると、助詞の字で和語に見えていた（へんじほ → へんじを とかなに戻した。
                # 2026-11-17 補正担当・未解決タブ）。漢字を含む語ごとに見て、どれも漢語なら漢字のまま
                kan = [t for t in cover if any(_kanji(c) for c in t.surface)]
                if kan and all(is_kango(t.surface, _reading(t.surface) or '') for t in kan):
                    continue
        except Exception:
            continue
        new = new[:s] + rd + new[e:]
    return new


def _typed_kana_head(src, fixed, rd=None):
    """直した所の元（くだ対）が、かなで打った頭（くだ）＋打ち違いが変換された漢字の尻（対）で、頭が直した語の読み
    （ください）の頭と同じか。かなで打っていた語なので、和語ならかなで書く（2026-11-25 うに タイピング検査:
    待ってくだ対 → 下さい の形）。CN_RESPELL_WAGO_KANA_HEAD=0 で前のまま"""
    import os
    if os.environ.get('CN_RESPELL_WAGO_KANA_HEAD') == '0':
        return False
    k = 0
    while k < len(src) and _is_hira(src[k]):
        k += 1
    if k < 2 or k == len(src) or not all(_kanji(c) for c in src[k:]):
        return False
    if rd is None:
        rd = _reading(fixed)
    return bool(rd) and rd.startswith(src[:k])


def _in_kango_compound(fixed, line, item, back, kept=()):
    """戻そうとした和語の名詞（奥行）が、漢字のまま残る漢語の名詞（固定）とすぐ続いて1つの複合語になっているか
    （奥行｜固定）。和語だけかなに戻すと おくゆき固定 のような かなと漢字の混ざった複合語になり、文として崩れる
    （2026-11-21 うに 隣接キータブ: 【奥行固定】）。ひらがなのまま通す一覧の語（ひらがな）は今まで通り戻す。
    CN_KANA_KEEP_COMPOUND=0 で前のまま"""
    a, b, s, e = item
    try:
        import kana_keep_list
        if line[a:b] in kana_keep_list.words():
            return False
        from morphology import tokenize
        toks = list(tokenize(fixed))
    except Exception:
        return False
    mine = [t for t in toks if s <= t.start and t.end <= e]
    if not mine or any(t.pos != '名詞' for t in mine):
        return False
    gone = [(x[2], x[3]) for x in back]
    for t in toks:
        if not (t.start == e or t.end == s):
            continue
        # 漢字のまま残すと決めた和語の名詞（横幅 の 幅）の隣の和語（横）も同じ複合語として残す
        if (t.pos == '名詞' and any(x[2] <= t.start and t.end <= x[3] for x in kept)
                and all('一' <= c <= '鿿' for c in t.surface)):
            return True
        if t.pos != '名詞' or len(t.surface) < 2 or not all('一' <= c <= '鿿' for c in t.surface):
            continue
        if not (t.start == e or t.end == s):
            continue
        if any(x < t.end and t.start < y for x, y in gone):
            continue
        return True
    return False


def repair_line(line, result, decided=()):
    if not isinstance(result, dict):
        return result
    fixed = result.get('corrected') or line
    if fixed == line:
        return result
    try:
        convs = _conversions(line, fixed)
    except Exception:
        return result
    loan = _loan_runs(line, fixed) if os.environ.get('CN_KANA_KEEP_LOAN_RUN') != '0' else []
    back = []
    for a, b, s, e in convs:
        if any(x < b and a < y for x, y in (decided or ())):
            continue
        # 片仮名の並び全体（ミス｜っても の ミス）が外来語なら、解析が並びを切った部分（ミ・スっ）を和語と見て戻さない
        # （2026-11-17 うにの未解決タブ みすっても）。CN_KANA_KEEP_LOAN_RUN=0 で前のまま
        if any(x < e and s < y for x, y in loan):
            continue
        try:
            face = fixed[s:e]
            if all(_kata(c) for c in face):
                if not _kk_rule('wago_katakana') or not native_katakana(face, line[a:b]):
                    continue
            elif not _kk_rule('wago_noun') or is_kango(face, line[a:b]) or is_kango_sahen(face, line[a:b]):
                continue
        except Exception:
            continue
        back.append((a, b, s, e))
    if back and os.environ.get('CN_KANA_KEEP_COMPOUND') != '0':
        kept = []
        while True:
            more = [x for x in back if x not in kept and _in_kango_compound(fixed, line, x, back, kept)]
            if not more:
                break
            kept += more
            back = [x for x in back if x not in more]
    if not back:
        return result
    new = fixed
    for a, b, s, e in sorted(back, key=lambda x: x[2], reverse=True):
        new = new[:s] + line[a:b] + new[e:]
    out = dict(result)
    out['corrected'] = new
    ops = [o for o in difflib.SequenceMatcher(None, line, new, autojunk=False).get_opcodes() if o[0] != 'equal']
    out['changed'] = bool(ops)
    out['spans'] = [[o[3], o[4]] for o in ops]
    out['original_spans'] = [[o[1], o[2]] for o in ops]
    # 戻したかなの語の位置（戻した後の行の位置）と戻す前の行。後ろの段（文の形の守り）が、戻したかなの和語の名詞
    # （ひるごはん）を説明の付かない並びと見て直しを丸ごと戻さないよう渡す（2026-11-06）
    try:
        pos, off = [], 0
        for a, b, s, e in sorted(back, key=lambda x: x[2]):
            pos.append((s + off, s + off + (b - a)))
            off += (b - a) - (e - s)
        out['_kana_kept'] = (fixed, pos)
    except Exception:
        pass
    kept = {fixed[s:e] for _a, _b, s, e in back}
    out['details'] = [d for d in (result.get('details') or []) if not (len(d) > 1 and d[1] in kept)]
    return out
