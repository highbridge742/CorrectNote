# -*- coding: utf-8 -*-
"""紫の所の読み直し（odd_respell）の直しのうち、打った読みのままで身近な語になる所を別の読みの語に替える直しを採らない段
（typed_reading_keep・2026-12-10 変換ミス担当 henkan_05）。

IME の変換ミスの行（い｜血・他居｜へん｜失礼・貽貝な・保証期間）は、打った読み（IME の記録）は正しく、表記だけが違う。
紫の所の読み直しは、その読みを1打の打ち違いと見て別の読みの語（医師・とつれて・意外に・保障基金）にすることがある。
打った読みを辞書の語に並べ直すと、どの語も2字以上の身近な語（位置・大変失礼・意外な・保証期間）になり、残るかなが助詞・助動詞
だけなら、読みを替える決め手は無い（迷ったら紫）。その直しを戻して、その所を紫にする。

見ない所: 読みの分からない所（none・IME に聞いた読み）・読みが10字を超える所・直しが打った読みのまま（表記だけ替える）の所。
1字の漢字の語（三・居・塔: 同じ読みの語がいくらでも在る）や、打ち違いの読みに偶々ある語（あ＋記者）は、身近な語の並びと見ない。
読み全体が辞書の1語（いかいよう → 胃潰瘍）になる時も同じ（元の単位がどれも語の時は見ない。CN_TYPED_READING_KEEP_WHOLE=0）。
元の所が身近な語の単位だけ（衣類）の時は見ない（CN_TYPED_READING_KEEP_WORDS=0）。片仮名の語は元が片仮名の所だけ。
並べ直しの表記が所ごとに1つだけで、その表記の行を通し直して書き換えも紫も無ければ、紫にせずその表記に直す
（い血 → 位置、2026-12-12 レビュー、CN_TYPED_READING_KEEP_ONE=0 で紫のまま）。
切り替え: CN_TYPED_READING_KEEP=0 で前のまま。odd_respell.repair_line の最後から呼ぶ。
"""
import difflib
import os

COMMON = 480
MAX_READ = 10
KANA_OK = ('助詞', '助動詞')


def _on():
    return os.environ.get('CN_TYPED_READING_KEEP') != '0'


def _reading(text):
    from morphology import tokenize
    import ime_reconvert as R
    return R._hira(''.join((t.reading if t.has_reading else t.surface) for t in tokenize(text)))


def _common_parse(R, S, rd, face, kata, whole=True):
    """打った読み rd を、2字以上の身近な語と助詞・助動詞だけに並べ直せる表記（元の表記 face と違うもの）。"""
    out = []
    for f, ws in S._convs(rd, kata):
        if f == face or (not kata and any(R._katakana(c) for c in f)):
            continue                           # 片仮名の語（マイ）は、元が片仮名の所だけ
        strong = [w for w, _k, _p in ws if R._strong(w)]
        if not strong:
            continue
        if any(sum(1 for c in w if R._kanji(c) or R._katakana(c)) < 2 or R._rank(w) > COMMON for w in strong):
            continue
        if any(not R._strong(w) and p not in KANA_OK for w, _k, p in ws):
            continue
        out.append(f)
    if not out and whole and os.environ.get('CN_TYPED_READING_KEEP_WHOLE') != '0':
        # 読み全体が辞書の1語（いかいよう → 胃潰瘍: 珍しい語・常用外の字でも）なら、元の表記はその語の変換ミス
        try:
            import seed_japanese
        except Exception:
            seed_japanese = None
        for f in R._dict_faces(rd, 12):
            if f == face or len(f) < 2 or not all(R._kanji(c) for c in f) or len(rd) < 3:
                continue
            from morphology import tokenize
            if any((t.pos_sub or '').startswith('固有名詞') for t in tokenize(f)):
                continue                       # 地名（隠岐・佐久）は見ない
            if R._dict_word(f) or (seed_japanese is not None and seed_japanese.is_common_unit(f)):
                out.append(f)
    return out


def check(line, before, after, faces=None):
    """直しの所のうち、戻すべき所 [(始め, 終わり)]（line の位置）。faces（辞書）を渡すと、所ごとの並べ直しの表記を入れる。"""
    import ime_reconvert as R
    import ime_split_join as S
    rw = R.typed_reverse(line)
    if not rw:
        return []
    phon, units = rw
    hits = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, before, after, autojunk=False).get_opcodes():
        if tag == 'equal':
            continue
        ws = [u for u in units if u[0] < max(i2, i1 + 1) and i1 < u[1]]
        if not ws or any(u[5] in ('none', 'ime') for u in ws):
            continue
        # 打った記録の無い所（貼り付け・記録の切れた行）は辞書の読み。IME の変換ミスなら打った読みと同じ
        if not any(u[5] in ('typed', 'dict') and R._strong(line[u[0]:u[1]]) for u in ws):
            continue
        if os.environ.get('CN_TYPED_READING_KEEP_DICT') == '0' and not any(u[5] == 'typed' for u in ws):
            continue
        ua, ub = ws[0][0], ws[-1][1]
        rd = R._hira(phon[ws[0][2]:ws[-1][3]])
        if not rd or len(rd) > MAX_READ:
            continue
        new = after[j1 - (i1 - ua):j2 + (ub - i2)]
        if _reading(new) == rd:
            continue
        # 元の所が身近な語の単位だけ（書＋衣類 の 衣類: 余分な1打を抜く直し）なら、IME の変換ミスの跡ではない
        strong_u = [line[x[0]:x[1]] for x in ws if R._strong(line[x[0]:x[1]])]
        if os.environ.get('CN_TYPED_READING_KEEP_WORDS') != '0' and strong_u and \
                all(len(f) >= 2 and R._rank(f) <= COMMON for f in strong_u):
            continue
        kata = any(sum(R._katakana(c) for c in line[x[0]:x[1]]) >= 2 for x in ws)
        # 元の単位がどれも語（衣類: 珍しくても辞書の語）なら、読み全体の辞書の語（異類）だけでは決めない
        words = strong_u and all(len(f) >= 2 and (R._rank(f) < 800 or R._dict_word(f)) for f in strong_u)
        got = _common_parse(R, S, rd, line[ua:ub], kata, whole=not words)
        if got:
            hits.append((ua, ub))
            if faces is not None:
                faces[(ua, ub)] = list(dict.fromkeys(got))
    return hits


def guard(result, out, line, run=None):
    if not _on() or not isinstance(out, dict) or not isinstance(result, dict) or out is result:
        return out
    before = result.get('corrected') or line
    after = out.get('corrected') or line
    if before != line or after == before:
        return out
    faces = {}
    try:
        hits = check(line, before, after, faces)
    except Exception:
        return out
    if not hits:
        return out
    one = _one_face(line, result, out, hits, faces, run)
    if one is not None:
        return one
    odd = [list(x) for x in (result.get('odd_spans') or ())]
    if all(any(x[0] < b and a < x[1] for x in odd) for a, b in hits):
        return result                          # 前の段の紫のまま
    keep = dict(result)
    part = _partial(line, after, out, hits) if os.environ.get('CN_TYPED_READING_KEEP_PARTIAL') != '0' else None
    if part is not None:
        # 当たりの所の直しだけを戻し、同じ読み直しのほかの所の直しは残す（2026-12-11 レビュー）。
        # CN_TYPED_READING_KEEP_PARTIAL=0 で前のまま（読み直しごと戻す）
        keep = part
        odd = [list(x) for x in (part.get('odd_spans') or ())]
    reasons = list(keep.get('odd_reasons') or ())
    for a, b in hits:
        if not any(x[0] < b and a < x[1] for x in odd):
            odd.append([a, b])
            reasons.append((a, b, '打った読みのままで身近な語になるので、読みを替える直しは決められない'))
    keep['odd_spans'] = sorted(odd)
    keep['odd_reasons'] = reasons
    return keep


def _partial(line, after, out, hits):
    """読み直しの結果 out から、当たり hits（line の位置）に掛かる書き換えだけを打ったままに戻した結果。
    ほかに残る書き換えが無い・位置がずれて合わせられない時は None。"""
    ops = difflib.SequenceMatcher(None, line, after, autojunk=False).get_opcodes()
    hit = lambda i1, i2: any(a < max(i2, i1 + 1) and i1 < b for a, b in hits)
    if not any(tag != 'equal' and not hit(i1, i2) for tag, i1, i2, _j1, _j2 in ops):
        return None
    new, back = [], []
    for tag, i1, i2, j1, j2 in ops:
        if tag != 'equal' and hit(i1, i2):
            new.append(line[i1:i2])
            back.append(after[j1:j2])
        else:
            new.append(after[j1:j2])
    new = ''.join(new)
    if new == line or new == after:
        return None
    res = dict(out)
    nops = [o for o in difflib.SequenceMatcher(None, line, new, autojunk=False).get_opcodes() if o[0] != 'equal']
    res['corrected'] = new
    res['changed'] = True
    res['spans'] = [[o[3], o[4]] for o in nops]
    res['original_spans'] = [[o[1], o[2]] for o in nops]
    res['details'] = [d for d in (out.get('details') or ())
                      if not (isinstance(d, (list, tuple)) and len(d) >= 2 and d[1] and any(d[1] in b for b in back if b))]
    # 紫は打った行（line）の位置。当たりの所に掛かる紫は呼ぶ側で付ける
    return res


def _one_face(line, result, out, hits, faces, run):
    """打った読みの並べ直しの表記が所ごとに1つだけなら、紫にせずその表記に直す（IME の変換ミスの直し、2026-12-12 レビュー）。
    読み直しがほかの所も直している時・並べ直しが2つ以上の所がある時・直した行を通し直して書き換えか紫が残る時は None
    （今までどおり紫）。CN_TYPED_READING_KEEP_ONE=0 で見ない。"""
    if os.environ.get('CN_TYPED_READING_KEEP_ONE') == '0' or run is None:
        return None
    after = out.get('corrected') or line
    ops = [o for o in difflib.SequenceMatcher(None, line, after, autojunk=False).get_opcodes() if o[0] != 'equal']
    if any(not any(a < max(i2, i1 + 1) and i1 < b for a, b in hits) for _t, i1, i2, _j1, _j2 in ops):
        return None                            # ほかの所の直しも有る（_partial で見る）
    if any(len(faces.get(h) or ()) != 1 for h in hits):
        return None
    new, pos, spans, orig = [], 0, [], []
    for a, b in sorted(hits):
        if a < pos:
            return None
        new.append(line[pos:a])
        f = faces[(a, b)][0]
        at = sum(len(x) for x in new)
        new.append(f)
        spans.append([at, at + len(f)])
        orig.append([a, b])
        pos = b
    new.append(line[pos:])
    new = ''.join(new)
    if new == line:
        return None
    try:
        rr = run(new)
    except Exception:
        return None
    if not isinstance(rr, dict) or (rr.get('corrected') or new) != new or rr.get('odd_spans'):
        return None
    res = dict(result)
    nops = [o for o in difflib.SequenceMatcher(None, line, new, autojunk=False).get_opcodes() if o[0] != 'equal']
    res.update({'corrected': new, 'changed': True,
                'spans': [[o[3], o[4]] for o in nops], 'original_spans': [[o[1], o[2]] for o in nops],
                'details': list(result.get('details') or []) + [[line[a:b], new[x:y], '変換の選び違い']
                                                                for (a, b), (x, y) in zip(orig, spans)]})
    def shift(p):
        return p + sum((y - x) - (bb - aa) for (aa, bb), (x, y) in zip(orig, spans) if bb <= p)

    def keep(xs):
        return [type(x)([shift(x[0]), shift(x[1])] + list(x[2:])) for x in (xs or ())
                if not any(x[0] < b and a < x[1] for a, b in hits)]
    res['odd_spans'] = keep(result.get('odd_spans'))
    res['odd_reasons'] = keep(result.get('odd_reasons'))
    res.pop('unsure_spans', None)
    return res
