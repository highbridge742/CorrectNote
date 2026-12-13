# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""打った平仮名を、隣の2字の入れ替えではない直し（隣のキー1字・Shift の付け外し・゛ の付け外し・1字足す）で書き換えた所に、
打った字の隣の2字を入れ替えただけの形が、同じくらいか軽い読みで切れるなら、書き換えを採らずに紫にする。

なぜ
----
かな入力では隣の2字の打つ順の入れ替わりがよく起きる。2026-12-10 かな入力の誤字(2) の束（本物の IME で変換した
入れ替わり 417 行）で、入れ替えれば読める所を別の種類の1打の直しで別の語にする書き換えが残っていた
（写真をっとた → つとた・遅くなってみすません → 見えません・片付けてからるね → からめる・はじかっに → しかっに）。
rival_exit_guard も同じ迷いを見るが、IME が置いた漢字のすぐ隣の所は見ず、入れ替えの形がはっきり（3000）軽い時だけ紫にする。
入れ替えは1打の打ち違いと同じくらい起きるので、迷ったら紫（うにの決まり: 間違った書き換えは紫より悪い）。

どうやって
----------
既存のファイルは変えない。install() が correction_entry.correct_line を外から包む（かな入力の行だけ）。
1. 打った行と答えを表の字どうしで並べ、替わった所（間が1字以内なら1つ）ごとに、打った行の字が平仮名だけの所を見る。
2. その所の書き換えだけを打った行に当てた形（採った形）を作る。読み（解析の読み）が打った行と同じ（かなを漢字にしただけ）
   か、読みが打った行の隣の2字の入れ替え1つ（採った直しが入れ替え）なら見ない。
3. 打った行のその所（前後1字を含む）の隣の2字を入れ替えた形を作り、読みの格子（reading_lattice.best）の費用を比べる。
   入れ替えた形が採った形より 1000（TIE）以上軽ければ、打った行に戻し、その所を紫にする。
4. 替えた所がどれも IME の変換した所（漢字・片仮名）に掛かる行は、打った読みの記録（odd_respell._typed_field_reading）の
   上で同じように比べる（隣2字の入れ替えか同じキーの Shift の面1字。doubtful_typed）。軽ければ替えた所を全部紫にする。
   CN_SWAP_RIVAL_TYPED=0 で見ない。
切り替え: CN_SWAP_RIVAL_TIE=0 で前のまま。特定の語や文字列には合わせない。
"""
import difflib
import functools
import os

TIE = -1000  # 入れ替えの形が採った形よりこれだけ軽い時だけ迷いと見る（2026-12-10 束: 誤った書き換えは -1420 以下。0 では試験の ふまを → 服を（入れ替え まふを が -90）を紫にした。+2500 では ありかとう → ありがとう（+554〜+2225）・てた帳 → 手帳（+1277）も）
TIE_TYPED = -2200  # 打った読みの記録の上で比べる時の差（2026-12-10 束: 誤った書き換えは -2481 以下、正しい直しの 読ん手柄 →
# 読んでから は入れ替え よんてらが が -1883 軽く読めた）
_orig = {}
_KT = {c: c - 0x60 for c in range(0x30A1, 0x30F7)}
_WHY = '隣の2字の打つ順の入れ替わりとも読めるので、書き換えずに残しました。打ち違いかもしれません'
_WHY_TYPED = '打った読みの隣の2字の入れ替わりか Shift の打ち違いとも読めるので、書き換えずに残しました。打ち違いかもしれません'
_WHY_ONE_SWAP = '直し方が2通り考えられ（%s・%s）、決められないので書き換えずに残しました。打ち違いかもしれません'
ONE_SWAP_TIE = 4000  # 採った直しも入れ替え1つの時、別の入れ替え1つの形がこれ以内の重さなら迷いと見る（2026-12-10 束: 誤った書き換え
# もっらた → もったら（もらった +3460）・でまこった → までこった（こまった +3709）。正しい直しの別の入れ替えは +4641 以上か、行の語にならない形）
# 2026-12-12 全部の束（誤字・正しい文4つ・写しのタブ2つ）で差を記録して見直した: TIE は紫にした誤った書き換えが -3000 以下・
# 正しい直しが +744 以上、TIE_TYPED は誤った書き換えが -4499 以下・正しい直しは -1883（読ん手柄）以上で、どちらも境目の近く
# （±300 以内）に正しい文の行は無い。ONE_SWAP_TIE は候補を絞るだけで、別の形の行を通し直して書き換えも紫も無い時だけ紫にする
# （+1587 の 寒くなっのたで も通し直しで外れ、直る）。数はそのまま。
_WHY_OTHER = '直し先を決められず元の語に戻しました。打ち違いかもしれません'


def _hira(c):
    return 'ぁ' <= c <= 'ゖ' or c == 'ー'


def _reading(text):
    from morphology import tokenize
    return ''.join((t.reading if t.has_reading else t.surface) for t in tokenize(text)).translate(_KT)


def _cost(text, memo):
    if text not in memo:
        import reading_lattice as lat
        r = lat.best(text)
        memo[text] = None if r is None or not r.words else r.cost
    return memo[text]


def _one_swap(x, y):
    """y が x の隣の2字の入れ替え1つか"""
    if len(x) != len(y) or x == y:
        return False
    d = [i for i in range(len(x)) if x[i] != y[i]]
    return len(d) == 2 and d[1] == d[0] + 1 and x[d[0]] == y[d[1]] and x[d[1]] == y[d[0]]


def regions(line, out):
    """[(a, b, c, d)] 打った行と答えの替わった所（間が1字以内なら1つ）"""
    ops = [o for o in difflib.SequenceMatcher(None, line, out, autojunk=False).get_opcodes() if o[0] != 'equal']
    mg = []
    for _tg, a, b, c, d in ops:
        if mg and a - mg[-1][1] <= 1 and c - mg[-1][3] <= 1:
            mg[-1] = (mg[-1][0], b, mg[-1][2], d)
        else:
            mg.append((a, b, c, d))
    return mg


def doubtful(line, out, memo=None, details=(), check=None):
    """[(紫の始め, 終わり)] 打った行の、入れ替えの形と迷う書き換えの所。details は答えの直しの (打った字, 直した字, 種類)
    で、入れ替えの直し（うこ → こう）の2字は別の形として比べない（答えの字の並べがずれても、採った直しそのものなので）"""
    memo = {} if memo is None else memo
    swapped = set()
    for d in details or ():
        try:
            if len(d[0]) == 2 and (d[1] == d[0][::-1] or _reading(d[1]) == d[0][::-1]):
                swapped.add(d[0])
        except Exception:
            pass
    res = []
    rl = None
    for a, b, c, d in regions(line, out):
        if not all(_hira(ch) for ch in line[a:b]):
            continue
        # かなを漢字にしただけの所（空いろ → 空色）は見ない: 替えた先の字だけの読みが打った字と同じ
        if out[c:d] and _reading(out[c:d]) == line[a:b]:
            continue
        # かなを記号・英数字にした直し（めぬ → ？！・えふ → F）は、格子が記号の重さを語と同じ物差しで量れないので比べない
        # （2026-12-12 写し比べ 880、CN_SWAP_RIVAL_SYMBOL=0 で前のまま）
        if os.environ.get('CN_SWAP_RIVAL_SYMBOL') != '0' and out[c:d] and not any(_kana_or_kanji(ch) for ch in out[c:d]):
            continue
        s0 = line[:a] + out[c:d] + line[b:]
        r0 = _reading(s0)
        if rl is None:
            rl = _reading(line)
        if r0 == rl or _one_swap(rl, r0):
            continue
        c0 = _cost(r0, memo)
        if c0 is None:
            continue
        for i in range(max(0, a - 1), min(len(line) - 1, b + 1)):
            if not (_hira(line[i]) and _hira(line[i + 1])) or line[i] == line[i + 1] or line[i:i + 2] in swapped:
                continue
            s = line[:i] + line[i + 1] + line[i] + line[i + 2:]
            if os.environ.get('CN_SWAP_RIVAL_SMALL_HEAD') != '0' and _small_unattached(s, i):
                continue                       # 入れ替えた形が小書きを漢字の後ろに置く（詩ゅとう）: 打てても読めない形
            rs = _reading(s)
            if rs == r0:
                continue
            ct = _cost(rs, memo)
            if ct is not None and ct - c0 <= TIE:
                # check（補正に通し直して書き換えも紫も無いか）を渡されたら、入れ替えた形が文として読める時だけ迷いと見る
                if check is not None and not check(s):
                    continue
                res.append((min(a, i), max(b, i + 2)))
                break
    return res


def _kana_or_kanji(ch):
    o = ord(ch)
    return 0x3041 <= o <= 0x30FA or 0x4E00 <= o <= 0x9FFF or ch in '々ー'


def _small_unattached(s, i):
    """s の i・i+1 の字に、前の字が平仮名でない（漢字・記号・行の頭の）小書きの ゃゅょぁぃぅぇぉ が在るか
    （2026-12-12 写し比べ 880、CN_SWAP_RIVAL_SMALL_HEAD=0 で見ない）"""
    for k in (i, i + 1):
        if k < len(s) and s[k] in 'ゃゅょぁぃぅぇぉ' and (k == 0 or not _hira(s[k - 1])):
            return True
    return False


_SMALL = dict(zip('つやゆよあいうえおっゃゅょぁぃぅぇぉ', 'っゃゅょぁぃぅぇぉつやゆよあいうえお'))


def _kind(x, y):
    """y が x の隣2字の入れ替え1つ（swap）か、同じキーの Shift の面1字（shift）か、ほか（other）か"""
    if len(x) == len(y):
        d = [k for k in range(len(x)) if x[k] != y[k]]
        if len(d) == 2 and d[1] == d[0] + 1 and x[d[0]] == y[d[1]] and x[d[1]] == y[d[0]]:
            return 'swap'
        if len(d) == 1 and _SMALL.get(x[d[0]]) == y[d[0]]:
            return 'shift'
    return 'other'


def doubtful_typed(line, out, typed, memo=None):
    """IME が変換した所（漢字・片仮名）を書き換えた行を、打った読みの記録 typed の上で見る。答えの読みの替わった所に、
    打った読み（前後1字）の隣2字の入れ替えか同じキーの Shift の面1字を当てた読みが、格子で -TIE_TYPED（2200）以上軽ければ真。
    採った直しが入れ替え・Shift の面そのものの所は見ない（2026-12-10 束: っ型 → 塚田・遅れらて → 送りにて・
    紗しをん撮った → 紗しを劣った・パン画や → 半角や。正しい直しでは 0 行）"""
    memo = {} if memo is None else memo
    # 打った読みの記録は句読点・記号を持たないので、答えの読みもかなだけにして並べる（2026-12-10: 、 のずれで
    # hand_shift-45 今置て → 控えて の所が 、 まで広がり、打ち直しの見分けを外れて紫にしていた）
    rd = ''.join(ch for ch in _reading(out) if _hira(ch) or ch in '゛゜')
    c0 = _cost(rd, memo)
    if c0 is None or not typed:
        return False
    for a, b, c, d in regions(typed, rd):
        pa, pb = max(a - 1, 0), min(b + 1, len(typed))
        qa, qb = c - (a - pa), d + (pb - b)
        if qa < 0 or qb > len(rd) or rd[qa:c] != typed[pa:a] or rd[d:qb] != typed[b:pb]:
            continue
        if _kind(typed[pa:pb], rd[qa:qb]) != 'other':
            continue
        # 採った直しが打った字の半分も残さない所（手の位置のずれの打ち直し: うはて → あした）は、1打の形と比べない
        # （2026-12-10 誤字の束 hand_shift-31・45 の正しい直しを紫にした）
        import difflib
        if difflib.SequenceMatcher(None, typed[pa:pb], rd[qa:qb], autojunk=False).ratio() < 0.5:
            continue
        alts = []
        for i in range(max(0, a - 1), min(len(typed) - 1, b + 1)):
            if _hira(typed[i]) and _hira(typed[i + 1]) and typed[i] != typed[i + 1]:
                alts.append(typed[:i] + typed[i + 1] + typed[i] + typed[i + 2:])
        for i in range(max(1, a - 1), min(len(typed), b + 1)):
            if typed[i] in _SMALL:
                alts.append(typed[:i] + _SMALL[typed[i]] + typed[i + 1:])
        for s in alts:
            t = rd[:qa] + s[pa:pb] + rd[qb:]
            if t == rd:
                continue
            ct = _cost(t, memo)
            if ct is not None and ct - c0 <= TIE_TYPED:
                return True
    return False


def one_swap_rivals(line, out, memo=None):
    """[(打った行の所 (始め, 終わり), 別の形の行)] 採った直しが、打った行のかなの隣2字の入れ替え1つで答えもかなのままの所で、
    別の隣2字の入れ替え（前後2字まで）の形が格子で ONE_SWAP_TIE 以内の重さのもの（一番軽いもの1つ）"""
    memo = {} if memo is None else memo
    res = []
    rl = None
    for a, b, c, d in regions(line, out):
        if not (all(_hira(ch) for ch in line[a:b]) and out[c:d] and all(_hira(ch) for ch in out[c:d])):
            continue
        s0 = line[:a] + out[c:d] + line[b:]
        if rl is None:
            rl = _reading(line)
        r0 = _reading(s0)
        if not _one_swap(rl, r0):
            continue
        c0 = _cost(r0, memo)
        if c0 is None:
            continue
        best = None
        for i in range(max(0, a - 2), min(len(line) - 1, b + 2)):
            if not (_hira(line[i]) and _hira(line[i + 1])) or line[i] == line[i + 1]:
                continue
            s = line[:i] + line[i + 1] + line[i] + line[i + 2:]
            rs = _reading(s)
            if rs in (r0, rl):
                continue
            ct = _cost(rs, memo)
            if ct is not None and ct - c0 <= ONE_SWAP_TIE and (best is None or ct < best[0]):
                best = (ct, (min(a, i), max(b, i + 2)), s)
        if best:
            (lo, hi), s = best[1], best[2]
            wl, wh = lo, hi
            while wl > 0 and _hira(line[wl - 1]):
                wl -= 1
            while wh < len(line) and _hira(line[wh]):
                wh += 1
            res.append(((lo, hi), s, s0[wl:wh], s[wl:wh]))
    return res


def _map_spans(out, line, spans):
    """答えの上の所を打った行の上の所へ（字の並べで。揃わない所はその塊の端へ）"""
    ops = difflib.SequenceMatcher(None, out, line, autojunk=False).get_opcodes()

    def pos(p, end):
        for tg, a, b, c, d in ops:
            if a <= p < b or (end and a < p <= b):
                if tg == 'equal':
                    return c + (p - a)
                return d if end else c
        return len(line) if end else 0
    res = []
    for x in spans or ():
        s, e = pos(x[0], False), pos(x[1], True)
        if s < e:
            res.append((s, e) + tuple(x[2:]))
    return res


def _clean_check(run):
    """入れ替えた形の行を補正に通し、書き換えも紫も無い（同じ読みの漢字にしただけは書き換えと見ない）なら真"""
    def ok(s):
        _busy.append(1)
        try:
            rr = run(s)
        except Exception:
            return True
        finally:
            _busy.pop()
        if not isinstance(rr, dict):
            return True
        got = rr.get('corrected') or s
        return not rr.get('odd_spans') and (got == s or _reading(got) == _reading(s))
    return ok


def guard(line, result, run=None):
    if os.environ.get('CN_SWAP_RIVAL_TIE') == '0' or not isinstance(result, dict):
        return result
    out = result.get('corrected') or line
    if out == line or not any(_hira(c) for c in line):
        return result
    try:
        # 入れ替えた形も文として読める時だけ迷いと見る（舞台ごうして は読めない。2026-12-12 写し比べ 881:
        # たぶいごうして → タブ移行して を紫にしていた。CN_SWAP_RIVAL_TIE_CHECK=0 で前のまま）
        check = _clean_check(run) if run is not None and os.environ.get('CN_SWAP_RIVAL_TIE_CHECK') != '0' else None
        bad = doubtful(line, out, details=result.get('details') or (), check=check)
        why_bad = _WHY
        changed = [(a, max(b, a + 1)) for a, b, _c, _d in regions(line, out)]
        if not bad and os.environ.get('CN_SWAP_RIVAL_TYPED') != '0' and changed and all(
                any(not (_hira(ch) or ch in '゛゜') for ch in line[a:b]) for a, b in changed):
            # 替えた所がどれも IME の変換した所に掛かる行は、打った読みの記録の上で比べる（CN_SWAP_RIVAL_TYPED=0 で見ない）
            import odd_respell as O
            typed = O._typed_field_reading(line)
            if typed and typed != line and doubtful_typed(line, out, typed):
                bad = list(changed)
                why_bad = _WHY_TYPED
        if not bad:
            return result
        kept = [x for x in _map_spans(out, line, result.get('odd_spans'))
                if not any(x[0] < e and s < x[1] for s, e in changed + bad)]
        kwhy = [x for x in _map_spans(out, line, result.get('odd_reasons'))
                if not any(x[0] < e and s < x[1] for s, e in changed + bad)]
    except Exception:
        return result
    back = dict(result)
    back.update({'corrected': line, 'changed': False, 'spans': [], 'original_spans': [], 'details': []})
    back.pop('unsure_spans', None)
    odd = [tuple(x[:2]) for x in kept]
    why = [tuple(x) for x in kwhy]
    for s, e in bad:
        odd.append((s, e))
        why.append((s, e, why_bad))
    for s, e in changed:
        if not any(s < y and x < e for x, y in bad):
            odd.append((s, e))
            why.append((s, e, _WHY_OTHER))
    back['odd_spans'] = sorted(set(odd))
    back['odd_reasons'] = why
    return back


def correct_line(line, store, *a, **k):
    r = _orig['correct_line'](line, store, *a, **k)
    if os.environ.get('CN_SWAP_RIVAL_TIE') == '0' or not isinstance(line, str):
        return r
    im = k.get('input_method', a[2] if len(a) > 2 else 'kana')
    if im != 'kana':
        return r
    run = lambda s: _orig['correct_line'](s, store, *a, **k)
    r = guard(line, r, None if _busy else run)
    if os.environ.get('CN_SWAP_RIVAL_ONE_SWAP') == '0' or _busy:
        return r
    return guard_one_swap(line, r, run)


_busy = []


def guard_one_swap(line, result, run):
    """採った直しが入れ替え1つで、別の入れ替え1つの形も近い重さなら、別の形の行を通し直し、書き換えも紫も無ければ
    （その形も正しい文として読める）決められないので書き換えずに紫にする（CN_SWAP_RIVAL_ONE_SWAP=0 で見ない）"""
    if not isinstance(result, dict):
        return result
    out = result.get('corrected') or line
    if out == line:
        return result
    try:
        rivals = one_swap_rivals(line, out)
        bad = []
        _busy.append(1)
        try:
            for span, s, mine, theirs in rivals[:2]:
                rr = run(s)
                got = rr.get('corrected') or s if isinstance(rr, dict) else None
                # 書き換えも紫も無い（同じ読みの漢字にしただけは書き換えと見ない）
                if got is not None and not rr.get('odd_spans') and (got == s or _reading(got) == _reading(s)):
                    bad.append((span, mine, theirs))
        finally:
            _busy.pop()
        if not bad:
            return result
        changed = [(a, max(b, a + 1)) for a, b, _c, _d in regions(line, out)]
        kept = [x for x in _map_spans(out, line, result.get('odd_spans'))
                if not any(x[0] < e and s < x[1] for s, e in changed + [b[0] for b in bad])]
        kwhy = [x for x in _map_spans(out, line, result.get('odd_reasons'))
                if not any(x[0] < e and s < x[1] for s, e in changed + [b[0] for b in bad])]
    except Exception:
        return result
    back = dict(result)
    back.update({'corrected': line, 'changed': False, 'spans': [], 'original_spans': [], 'details': []})
    back.pop('unsure_spans', None)
    odd = [tuple(x[:2]) for x in kept]
    why = [tuple(x) for x in kwhy]
    for (s, e), mine, theirs in bad:
        odd.append((s, e))
        why.append((s, e, _WHY_ONE_SWAP % (mine, theirs)))
    for s, e in changed:
        if not any(s < y and x < e for (x, y), _m, _t in bad):
            odd.append((s, e))
            why.append((s, e, _WHY_OTHER))
    back['odd_spans'] = sorted(set(odd))
    back['odd_reasons'] = why
    return back




def install():
    if _orig or os.environ.get('CN_SWAP_RIVAL_TIE') == '0':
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
