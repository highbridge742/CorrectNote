# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""IME が変換した行に浮いて残った ゛゜（駅手間゛車・台所の゛転機・との゛が）を、打つ順の入れ替えとして直す。

なぜ
----
かな入力の ゛ は1つのキー。隣の字と打つ順が入れ替わると、付けられない字の後ろに ゛ が浮き、IME はそれを ゛ のまま
残して前後を変換する（まて゛ → てま゛ → 手間゛、のど → との゛）。うに 11-09「゛ は意図して押したか、゛ の隣のキーを
押したかったか」。stray_mark_guard（11-21）はかなだけの行で ゛ を消した答えを見直すが、IME が前後を漢字にした行は
打った読みが行に無いので届かず、答えに ゛ が残ったままになる（作った例の かなの入れ替え 47行のうち 12行が ゛ の
入れ替えで、直ったのは 0 行）。

どうやって
----------
既存のファイルは変えない。install() が correction_entry.correct_line を外から包む（かな入力の行だけ）。
1. 補正の答えに、直前の字に付けられない ゛゜ が残っているときだけ動く（ほかの段が直した行は見ない）。
2. 元の行でその ゛゜ の左右の語の打った読みを引く（IME の記録 kanji_guess.ime_readings_for を先に、
   無ければ辞書の読み）。
3. 打つ順を1か所だけ入れ替えた3つの形を作る（゛ を消す形は作らない）:
   次の字に付ける（ら ゛ て → らで）・前の字と入れ替える（たっ ゛ → だっ）・前の2字の順を入れ替えて付ける
   （て ま ゛ → まで）。
4. 行の読み全体の格子の費用（reading_lattice.best）で比べ、最も軽い形が次の形より MARGIN 以上軽いときだけ、
   その所を読みのかなに置いた行を補正に通し直し、IME の第1変換で表記を戻す（PC だけ。雲ではかなのまま）。
   通し直した答えのその所に紫が付くなら採らない。決まらない時は今の答えのまま（入口の紫はそのまま）。
特定の語や文字列には合わせない。切り替え: CN_MARK_SWAP_FACE=0 で前のまま。
"""
import difflib
import functools
import os
import unicodedata

MARGIN = 1000   # stray_mark_guard・浮いた濁点の段と同じ線
DROP_SLACK = 500   # 消した読みより重くてもよい幅（台所の でんき 12059 対 てんき 11652 は通す）
_orig = {}
_BUSY = []
_KT = {c: c - 0x60 for c in range(0x30A1, 0x30F7)}
_MARKS = {'゛': '゙', '゜': '゚'}


def _hira(s):
    return (s or '').translate(_KT)


def _kana(ch):
    return 'ぁ' <= ch <= 'ゖ' or 'ァ' <= ch <= 'ヶ' or ch == 'ー'


def _join(ch, mark):
    x = unicodedata.normalize('NFC', _hira(ch) + mark)
    return x if len(x) == 1 and 'ぁ' <= x <= 'ゖ' else None


def stray_at(line):
    """直前の字に付けられない ゛゜ の位置（最初の1つ）。無ければ None"""
    for m, ch in enumerate(line or ''):
        if ch in _MARKS and (m == 0 or _join(line[m - 1], _MARKS[ch]) is None):
            return m
    return None


def _toks(line):
    from morphology import tokenize
    return [(t.start, t.end, _hira(t.reading if t.has_reading else t.surface)) for t in tokenize(line)]


def _ime(s):
    try:
        import kanji_guess
        return [_hira(r) for r in kanji_guess.ime_readings_for(s) if r]
    except Exception:
        return []


def _left(line, m, toks):
    """゛ の左の語の並び: [(始まり, 終わり, 読み), …]。読みが2字以上になるまで左へ広げる（行の頭なら空）"""
    if m == 0:
        return []
    out, a = [], m
    while a > 0 and sum(len(x[2]) for x in out) < 2 and len(out) < 4:
        if _kana(line[a - 1]):
            out.insert(0, (a - 1, a, _hira(line[a - 1])))
            a -= 1
            continue
        hit = None
        for w in range(1, min(a, 8) + 1):
            got = _ime(line[a - w:a])
            if got and all(c not in _MARKS for c in got[0]):
                hit = (a - w, a, got[0])
                break
        if hit is None:
            for s, e, r in toks:
                if s < a <= e and r:
                    hit = (s, a, r) if e == a else None
                    break
        if hit is None:
            return None
        out.insert(0, hit)
        a = hit[0]
    return out


def _right(line, m, toks):
    """゛ の右の語: (始まり, 終わり, 読み)"""
    n = m + 1
    if n >= len(line):
        return None
    if 'ァ' <= line[n] <= 'ヶ' and os.environ.get('CN_MARK_SWAP_KATA_RUN') != '0':
        # ゛ のせいで IME が片仮名にした並び（゛たい → ゛タイ）は並び全体を平仮名の読みにして置き直す
        e = n
        while e < len(line) and ('ァ' <= line[e] <= 'ヶ' or line[e] == 'ー'):
            e += 1
        return n, e, _hira(line[n:e])
    if _kana(line[n]):
        return n, n + 1, _hira(line[n])
    for w in range(1, min(len(line) - n, 8) + 1):
        got = _ime(line[n:n + w])
        if got and all(c not in _MARKS for c in got[0]):
            return n, n + w, got[0]
    for s, e, r in toks:
        if s == n and r:
            return s, e, r
    return None


def candidates(left, right, mark):
    out = {}
    x = _join(right[0], mark)
    if x:
        out['fwd'] = left + x + right[1:]
    if len(left) >= 2 and _kana(left[-1]):
        x = _join(left[-2], mark)
        if x:
            out['back'] = left[:-2] + x + left[-1] + right
        if x and left[-1] != left[-2]:
            out['swap2'] = left[:-2] + left[-1] + x + right
    return out


def plan(line):
    """(a, b, 置くかな, 形の名前) か None。a〜b は元の行の置き換える所（変わらない語の表記は残す）"""
    m = stray_at(line)
    if m is None:
        return None
    toks = _toks(line)
    lp, rp = _left(line, m, toks), _right(line, m, toks)
    if lp is None or not rp:
        return None
    left = ''.join(x[2] for x in lp)
    a = lp[0][0] if lp else m
    b, right = rp[1], rp[2]
    cs = candidates(left, right, _MARKS[line[m]])
    if not cs:
        return None
    pre = ''.join(r for s, e, r in toks if e <= a)
    post = ''.join(r for s, e, r in toks if s >= b)
    if any(s < a < e for s, e, r in toks) or any(s < b < e for s, e, r in toks):
        # 字句の途中で切った所は、その字句の読みが割れないので行の残りを表記のまま見る
        pre, post = _hira(line[:a]), _hira(line[b:])
    import reading_lattice as lat
    costs = []
    for name, t in cs.items():
        r = lat.best(pre + t + post)
        if r is not None:
            costs.append((r.cost, name, t))
    costs.sort()
    if not costs:
        return None
    if os.environ.get('CN_MARK_SWAP_DROP_REF') != '0':
        # ゛ を無いものとした読みより目立って不自然になる形は採らない（つもり゛す → つもりず）。消す形は候補にはしない
        d = lat.best(pre + left + right + post)
        if d is not None and costs[0][0] > d.cost + DROP_SLACK:
            return None
    if len(costs) > 1 and costs[1][0] - costs[0][0] < MARGIN and costs[1][2] != costs[0][2]:
        return None
    t, how = costs[0][2], costs[0][1]
    # 読みの変わらない左の語は表記のまま残す（台所の゛転機 → 台所の でんき。打った漢字をかなに戻さない）
    for s, e, r in lp:
        if t.startswith(r):
            a, t = e, t[len(r):]
        else:
            break
    if line[b - 1] != '゛' and len(t) >= len(rp[2]) and t.endswith(rp[2]) and rp[1] - rp[0] > 0 and rp[0] > m:
        b, t = rp[0], t[:len(t) - len(rp[2])]
    if not t and a == b:
        return None
    return a, b, t, how


def _split_mark(ch):
    """濁音・半濁音の字なら (清音, 印)。ほかは None"""
    d = unicodedata.normalize('NFD', ch)
    if len(d) == 2 and d[1] in ('\u3099', '\u309a') and 'ぁ' <= d[0] <= 'ゖ':
        return d[0], d[1]
    return None


def move_candidates(reading):
    """読みの中の濁点・半濁点を、隣の字との打つ順の入れ替え（て゛か → てか゛）で隣の字へ移した形 {読み: 名前}"""
    out = {}
    for i, ch in enumerate(reading):
        sm = _split_mark(ch)
        if not sm:
            continue
        base, mark = sm
        for j, name in ((i - 1, 'move_back'), (i + 1, 'move_fwd')):
            if not (0 <= j < len(reading)):
                continue
            x = _join(reading[j], mark)
            if not x or x == reading[j]:
                continue
            t = list(reading)
            t[i], t[j] = base, x
            out[''.join(t)] = name
    return out


def plan_move(line, odd):
    """紫の所（とその両隣の語）の読みで、濁点を隣の字へ移した形が目立って自然なら (a, b, 置くかな, 形の名前)。
    CN_MARK_MOVE=0 で見ない"""
    if os.environ.get('CN_MARK_MOVE') == '0' or not odd:
        return None
    toks = _toks(line)
    if not toks:
        return None
    rd = []
    for s0, e0, r in toks:
        face = line[s0:e0]
        if any('一' <= c <= '鿿' for c in face):
            got = _ime(face)
            if got:
                r = got[0]
        rd.append((s0, e0, _hira(r)))
    found = []
    for x in odd:
        s, e = x[0], x[1]
        idx = [i for i, t in enumerate(rd) if t[0] < e and s < t[1]]
        if not idx:
            continue
        lo, hi = max(idx[0] - 1, 0), min(idx[-1] + 1, len(rd) - 1)
        if any(not _hira(line[rd[i][0]:rd[i][1]]) or not rd[i][2] or not all(_kana(c) for c in rd[i][2])
               for i in range(lo, hi + 1)):
            continue
        a, b = rd[lo][0], rd[hi][1]
        win = ''.join(rd[i][2] for i in range(lo, hi + 1))
        pre = ''.join(rd[i][2] for i in range(lo))
        post = ''.join(rd[i][2] for i in range(hi + 1, len(rd)))
        cs = move_candidates(win)
        if not cs:
            continue
        import reading_lattice as lat
        here = lat.best(pre + win + post)
        costs = []
        for t, name in cs.items():
            r = lat.best(pre + t + post)
            if r is not None:
                costs.append((r.cost, name, t))
        if not costs or here is None:
            continue
        costs.sort()
        if costs[0][0] > here.cost - MARGIN:
            continue
        if len(costs) > 1 and costs[1][0] - costs[0][0] < MARGIN:
            continue
        t = costs[0][2]
        # 読みの変わらない両端の語は表記のまま残す（打った漢字をかなに戻さない）。ただし移した後の読みで語の境目が
        # そこに無い所（かずこ｜し → がすこし の し: 少し の中）は残さない（CN_MARK_MOVE_TRIM_BOUNDARY=0 で前のまま）
        cuts = None
        if os.environ.get('CN_MARK_MOVE_TRIM_BOUNDARY') != '0':
            bw = lat.best(pre + t + post)
            if bw is not None:
                cuts, q = {0}, 0
                for w in bw.words:
                    q += len(w[1])
                    cuts.add(q)
        p0 = len(pre)
        i = lo
        while i <= hi and t.startswith(rd[i][2]) and len(t) > len(rd[i][2]):
            if cuts is not None and p0 + len(rd[i][2]) not in cuts:
                break
            a, t, p0 = rd[i][1], t[len(rd[i][2]):], p0 + len(rd[i][2])
            i += 1
        j = hi
        while j >= i and t.endswith(rd[j][2]) and len(t) > len(rd[j][2]):
            if cuts is not None and p0 + len(t) - len(rd[j][2]) not in cuts:
                break
            b, t = rd[j][0], t[:len(t) - len(rd[j][2])]
            j -= 1
        found.append((a, b, t, costs[0][1]))
    return found[0] if len(found) == 1 else None


def _kana_content(text, s, e):
    """text の s〜e に掛かる語に、平仮名だけの自立の内容語（名詞・動詞・形容詞。副詞はかなで書くことが多いので見ない）があるか"""
    from morphology import tokenize
    for t in tokenize(text):
        if t.end <= s or t.start >= max(e, s + 1):
            continue
        sub = str(getattr(t, 'pos_sub', '') or '')
        if (t.pos in ('名詞', '動詞', '形容詞') and not sub.startswith(('非自立', '接尾'))
                and all('ぁ' <= c <= 'ゖ' for c in t.surface)):
            return True
    return False


def _map_spans(xs, a, b, delta):
    """通し直した行（a から読みのかなに置いた行）の位置を元の行の位置へ。置いた所の中は a〜b に寄せる"""
    w = b + delta

    def at(p, end):
        if p <= a:
            return p
        if p >= w:
            return p - delta
        return b if end else a
    out = []
    for x in xs or ():
        s, e = at(x[0], False), at(x[1], True)
        out.append((s, max(e, s + 1)) + tuple(x[2:]))
    return out


def _kana_piece_beside_kanji(text, s, e):
    """直した所に、かなだけの内容語（名詞・形容詞・連体詞など）が漢字の語と助詞なしで隣り合って残るか
    （本を じん四・新し ぶい・脚 だま・今 どの）。誤字が2つ重なった所を1つだけ入れ替えた時に出る"""
    from morphology import tokenize
    toks = list(tokenize(text))
    func = ('助詞', '助動詞', '記号')

    def kanji(t):
        return any('一' <= c <= '鿿' for c in t.surface)

    def pos(t):
        return getattr(t, 'pos', '') or ''
    for i, t in enumerate(toks):
        if t.end <= s or t.start >= max(e, s + 1):
            continue
        if kanji(t) or pos(t) in func or not all(_kana(c) for c in t.surface):
            continue
        if pos(t) == '動詞' and i > 0 and pos(toks[i - 1]) in func:
            continue
        for j in (i - 1, i + 1):
            if 0 <= j < len(toks) and kanji(toks[j]) and pos(toks[j]) not in func:
                return True
    return False


def correct_line(line, store, *a, **k):
    r = _orig['correct_line'](line, store, *a, **k)
    if os.environ.get('CN_MARK_SWAP_FACE') == '0' or not isinstance(line, str) or not isinstance(r, dict) or _BUSY:
        return r
    im = k.get('input_method', a[2] if len(a) > 2 else 'kana')
    if im != 'kana':
        return r
    try:
        out = r.get('corrected') or line
        moved = False
        if stray_at(out) is None:
            # 浮いた印は無いが、書き換えの無い答えに紫が残る行: 濁点を隣の字へ移した形を見る（読ん手柄 → 読んでから:
            # て゛か の ゛ と か の打つ順の入れ替え。2026-12-10 かな担当）。CN_MARK_MOVE=0 で前のまま
            if out != line or not r.get('odd_spans'):
                return r
            p = plan_move(line, [tuple(x[:2]) for x in r.get('odd_spans') or ()])
            moved = True
        else:
            p = plan(line)
        if not p:
            return r
        s, e, kana, how = p
        cand = line[:s] + kana + line[e:]
        _BUSY.append(1)
        try:
            r2 = _orig['correct_line'](cand, store, *a, **k)
        finally:
            _BUSY.pop()
        if not isinstance(r2, dict):
            return r
        fixed = r2.get('corrected') or cand
        ws, we = s, s + len(kana)
        if any(x[0] < we and ws < x[1] for x in r2.get('odd_spans') or ()):
            return r
        if (os.environ.get('CN_MARK_SWAP_KANJI_CLEAN') != '0' and any('一' <= c <= '鿿' for c in line[s:e])
                and (r2.get('odd_spans') or r2.get('odd_reasons'))):
            # IME が変換した漢字の語を入れ替えで別の読みにする直しは、行のほかの所にも紫が残るなら採らない（紙゛足りなく →
            # のみが足りなく: 誤字が2つ重なった所を1つだけ入れ替えた形。2026-12-10 まとめ役の束）。行が全部読める時だけ採る
            return r
        if stray_at(fixed) is not None:
            return r
        if moved and os.environ.get('CN_MARK_MOVE_KANA_WORD') != '0' and _kana_content(fixed, ws, we + (len(fixed) - len(cand))):
            # 移した後の所に、漢字にすべきかなの内容語（とどい・いざ｜てっ・日が｜し口）が残るなら、誤字が2つ重なった所か
            # 別の打ち違いを1つだけ直した形で確かめられないので採らない（2026-12-10 束: 手紙門どいた → 手紙がとどいた）
            return r
        # 移した形は下の _kana_content で見る（すこし のような副詞のかなは漢字の語の隣でも普通）
        if not moved and os.environ.get('CN_MARK_SWAP_KANA_PIECE') != '0' and _kana_piece_beside_kanji(fixed, ws, we + (len(fixed) - len(cand))):
            return r
        try:
            import ime_reconvert
            fixed2 = ime_reconvert.ime_face(line, fixed)
            if fixed2 and _hira(''.join(t[2] for t in _toks(fixed2))) == _hira(''.join(t[2] for t in _toks(fixed))):
                fixed = fixed2
        except Exception:
            pass
        delta = len(kana) - (e - s)
        ops = [o for o in difflib.SequenceMatcher(None, line, fixed, autojunk=False).get_opcodes() if o[0] != 'equal']
        res = dict(r2)
        res.update({'original': line, 'corrected': fixed, 'changed': bool(ops), 'spans': [[o[3], o[4]] for o in ops],
                    'original_spans': [[o[1], o[2]] for o in ops],
                    'details': list(r2.get('details') or ()) + [[line[s:e], kana, '濁点の打つ順の入れ替え' if moved
                                                                   else '浮いた濁点の打つ順の入れ替え']],
                    'odd_spans': _map_spans(r2.get('odd_spans'), s, e, delta),
                    'odd_reasons': _map_spans(r2.get('odd_reasons'), s, e, delta)})
        res.pop('unsure_spans', None)
        return res
    except Exception:
        return r


def install():
    if _orig or os.environ.get('CN_MARK_SWAP_FACE') == '0':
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
