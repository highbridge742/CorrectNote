"""理由の文の無い紫を見直し、残す紫には理由の文を付ける（2026-11-14 補正担当・全体評価の方針 v2 の K・M）。

なぜ
----
紫の中に、理由の文の無いもの（辞書の段の中で付いた紫）が在る。理由の無い紫は、うにが画面で見て何が変なのか分からない。
また、メモの普通の書き方に付いた紫も在る（作った例: 煮込みする・開け閉めする・謙譲語・りんご・みかん・バナナ）。

どうやって
----------
既存のファイルは変えない。install() が correction_entry.correct_line を外から包む（答えが出た後に見る）。
理由の無い紫ごとに、元の行を解析して:
1. K: 紫が「名詞か動詞の連用形＋する」だけで、その名詞・動詞が辞書の1語なら外す（メモで動詞を名詞＋する で書く形）。
2. M: 紫が「・」で並べた語の1つの中に在り、その語が辞書の1語の名詞なら外す。
   常用外の字だけが理由の紫（kanji_doubt）も、並べた語の中で辞書の1語なら外す（常用外の字だけを理由にしない）。
3. 紫がちょうど辞書の1語の漢字2字以上の名詞で、すぐ後ろに接尾の語が付く（謙譲｜語・開口｜部）なら外す。
4. 残った理由の無い紫には、一般の理由の文を付ける。
書き換え（corrected）は変えない。特定の語や文字列には合わせない。

5. G: 直し先を決められず元の語に残した紫（文の形が続かない・隣のキー）で、紫の所の語がどれも
   辞書の語、隣に打ち違いの跡が無く、行の並びが切れていないなら外す（CN_ODD_REASON_UNDECIDED=0 で前のまま）。

7. R: お・ご＋連用形＋ください、拝＋漢字1字の漢語（CN_ODD_REASON_KEIGO=0）。S: 英大文字・数字・ハイフンの型番（CN_ODD_REASON_CODE=0）。
   T: 地名＋県・市・区・町・村（CN_ODD_REASON_PLACE=0）。どれも紫を付けない。
6. P: 行が名詞・接頭・数・記号だけ（見出し・ラベル）で、どの語も辞書の語なら紫を付けない（CN_ODD_REASON_LABEL=0）。

切り替え: CN_ODD_REASON_FILL=0 で前のまま（4 だけ止めるのは CN_ODD_REASON_TEXT=0）。
"""
import functools
import os

_orig = {}

GENERIC = '前後の語とのつながりが辞書で確かめられません'
_JOYO_OUT = '常用漢字の外の字'

# 直し先を決められなかった・採らなかった時に元の語へ残す紫の理由（全体評価の方針 v2 の F・G）
# F（1語・短い行のあまり使わない語）は名詞だけの行の P で見る。助詞の在る行の同音の選び違い（会議の死霊）は紫のまま
_UNDECIDED = ('直すと文の形が続かないので、直し先を決められない',
              'かな入力で隣のキーを打ったか')


# 弱い理由（打ち違いの見立てを言わない理由: 珍しい・組が少ない・品詞が分からない・決められなかった・片仮名の交じり・
# 常用外）。これだけの紫を P・G・R・S・T・M などの形で外してよい。何が何の打ち違いか・並べる記号か・隣のキー・抜け・
# 入れ替え などの見立てを言う理由が1つでも掛かる紫は、どの形でも残す（2026-11-14 全体評価）。一覧に無い理由は具体と見る
_WEAK_REASON = ('あまり使わない語です', GENERIC, '品詞として識別できない', '異様だと見たが、直し先を決められなかった',
                '直すと文の形が続かないので、直し先を決められない', 'は続けて置けない', '片仮名が混じっています',
                _JOYO_OUT, '組が例文に無いので決められない')


# 語の珍しさ・組ではなく、字の並びの形そのものを見た理由（前後の文が無くても打ち消されない）
_SHAPE_REASON = ('並べる「か」かもしれません', '「゛」「゜」の付く字がありません')


def _all_weak(texts):
    return all(any(k in t for k in _WEAK_REASON) for t in texts)


def _undecided(texts):
    return bool(texts) and all(any(k in t for k in _UNDECIDED) for t in texts)


_CODE = __import__('re').compile(r'[A-ZＡ-Ｚ0-9０-９][A-ZＡ-Ｚ0-9０-９\-－‐]*[A-ZＡ-Ｚ0-9０-９]')


def code_runs(line):
    """英大文字・数字・ハイフンだけで出来た並び（型番・略号: UD-27K）で、英字と数字の両方を含む所 [(始め, 終わり)]"""
    out = []
    for m in _CODE.finditer(line):
        t = m.group()
        if any(c.isdigit() for c in t) and any(c.isalpha() for c in t):
            a, b = m.start(), m.end()
            # 前後が英小文字につながる（英文の語の一部）なら見ない
            if (a > 0 and line[a - 1].isascii() and line[a - 1].isalpha()) or (b < len(line) and line[b].isascii() and line[b].isalpha()):
                continue
            out.append((a, b))
    return out


def _keigo_form(toks, a, b):
    """R: お・ご＋動詞の連用形＋ください（お申しつけください）と、拝＋漢字1字の漢語（拝受・拝読）は敬語の定型"""
    inside = [t for t in toks if t.end > a and t.start < b]
    if not inside:
        return False
    for n, t in enumerate(toks):
        if (t.pos == '接頭詞' and t.surface in ('お', 'ご', '御') and n + 2 < len(toks)
                and toks[n + 1].pos == '動詞' and (toks[n + 1].infl_form or '').startswith('連用')
                and toks[n + 2].surface.startswith('くださ') and _dict_entries(toks[n + 1].surface)):
            if t.start <= a and b <= toks[n + 2].end:
                return True
    first = inside[0]
    if (first.pos == '名詞' and len(first.surface) == 2 and first.surface[0] == '拝' and _kanji(first.surface)
            and _dict_noun(first.surface)):
        rest = inside[1:]
        return all(x.pos in ('動詞', '助動詞') and (x.base_form == 'する' or x.pos == '助動詞') for x in rest)
    return False


def _place_name(toks, a, b):
    """T: 地名＋県・市・区・町・村 の並びだけ（福岡県福岡市）"""
    inside = [t for t in toks if t.end > a and t.start < b]
    if not inside:
        return False
    run = [t for t in toks if str(t.pos_sub or '').startswith(('固有名詞:地域', '接尾:地域'))]
    if not all(t in run for t in inside):
        return False
    # 県・市 などは、すぐ前が地名の時だけ地名の続き（行の頭や括弧の後ろの 区 は切れ端）
    for t in inside:
        if str(t.pos_sub or '').startswith('接尾:地域'):
            n = toks.index(t)
            if n == 0 or not str(toks[n - 1].pos_sub or '').startswith('固有名詞:地域') or toks[n - 1].end != t.start:
                return False
    if not str(inside[0].pos_sub or '').startswith('固有名詞:地域'):
        return False
    return any(str(t.pos_sub or '').startswith('接尾:地域') and t.surface in ('都', '道', '府', '県', '市', '区', '町', '村', '郡')
               for t in run if t.start >= a - 4 and t.end <= b + 2)


def _label_cell(line, a, b):
    """タブ区切りの行で、a:b が1つの欄の中に収まり、その欄が見出し・ラベルの書き方（_label_line）か。"""
    if os.environ.get('CN_ODD_REASON_LABEL_CELL') == '0' or '\t' not in line:
        return False
    s0 = line.rfind('\t', 0, a) + 1
    e0 = line.find('\t', b)
    e0 = len(line) if e0 < 0 else e0
    if '\t' in line[a:b]:
        return False
    cell = line[s0:e0]
    if not cell.strip():
        return False
    try:
        from morphology import tokenize
        return _label_line(list(tokenize(cell)))
    except Exception:
        return False


def _label_line(toks):
    """行が名詞・接頭・数・記号だけで出来ていて（見出し・ラベルの書き方）、どの語も辞書の語として読めるか
    （全体評価の方針 v2 の P）。1字の切れ端は名詞か接尾として立つ時だけ"""
    words = [t for t in toks if t.pos != '記号']
    if os.environ.get('CN_ODD_REASON_DECIMAL') != '0':
        # 数字に挟まれた小数点（4.5 の .）は数の一部。解析が名詞と読んでも語として見ない（2026-11-22 補正担当、
        # うに 誤判定タブの正しい文 星n中x.y）。CN_ODD_REASON_DECIMAL=0 で前のまま
        words = [t for k, t in enumerate(toks) if t.pos != '記号' and not (
            t.surface in ('.', '．') and 0 < k < len(toks) - 1 and toks[k - 1].end == t.start
            and toks[k + 1].start == t.end and toks[k - 1].surface[-1:].isdigit() and toks[k + 1].surface[:1].isdigit())]
    if not words or not all(t.pos in ('名詞', '接頭詞') for t in words):
        return False
    for t in words:
        sub = str(t.pos_sub or '')
        # 数字だけの数（4.5 の 4・5）は読みの表が無くても数（CN_ODD_REASON_DECIMAL=0 で前のまま）
        if (sub.startswith('数') and t.surface.isdigit()
                and os.environ.get('CN_ODD_REASON_DECIMAL') != '0'):
            continue
        if not getattr(t, 'has_reading', True):
            return False
        if sub.startswith('数'):
            continue
        # 数字で始まる語（5つ・9本）は辞書に無くても数（B2。CN_ODD_REASON_NUM_START=0 で前のまま）
        if t.surface[:1].isdigit() and os.environ.get('CN_ODD_REASON_NUM_START') != '0':
            continue
        if any(c.isascii() and c.isalpha() or 'ａ' <= c <= 'ｚ' or 'Ａ' <= c <= 'Ｚ' for c in t.surface):
            return False
        if t.pos == '接頭詞' or sub.startswith('接尾'):
            continue
        if not _dict_entries(t.surface):
            return False
    return True


_KANJI_NUM = set('一二三四五六七八九十百千')


def _noun_count(toks, a, b):
    """[a, b) がちょうど 辞書の名詞1つ＋数の語（五つ・三本・5つ: 漢数字か数字で始まる、辞書の語か数）か。
    物と数を並べた数え方（星五つ・林檎二つ）。前後は行の端・助詞・記号・空白"""
    hit = [t for t in toks if t.start < b and a < t.end]
    if len(hit) != 2 or hit[0].start != a or hit[1].end != b or hit[0].end != hit[1].start:
        return False
    x, y = hit
    if x.pos != '名詞' or str(x.pos_sub or '').startswith(('固有名詞', '数', '接尾', '非自立')):
        return False
    if not getattr(x, 'has_reading', True) or not _dict_entries(x.surface):
        return False
    if not (y.surface[:1] in _KANJI_NUM or y.surface[:1].isdigit()) or y.pos != '名詞':
        return False
    loose = os.environ.get('CN_ODD_REASON_NOUN_COUNT_LOOSE') != '0'
    if not (str(y.pos_sub or '').startswith('数') or _dict_entries(y.surface)
            or (loose and y.surface[:1].isdigit() and len(y.surface) > 1 and getattr(y, 'has_reading', True))):
        return False
    n = toks.index(x)
    for k, z in enumerate(toks[max(0, n - 1):n] + toks[n + 2:n + 3]):
        # 数の後ろの断定の助動詞（星五つ｜です・でした）も、数え方の言い切り（2026-12-10 正しい文の紫の担当、作った正しい文
        # レビューの 星五つでした）。CN_ODD_REASON_NOUN_COUNT_COPULA=0 で前のまま
        if (z.start >= x.end and z.pos == '助動詞' and z.surface[:1] in ('で', 'だ')
                and os.environ.get('CN_ODD_REASON_NOUN_COUNT_COPULA') != '0'):
            continue
        if z.pos not in ('助詞', '記号') and z.surface.strip():
            # 数字で書いた数（5つ・2個）の前後は、数えた物の名詞の頭（炭酸＋湯2個）・数の後ろの 中（5つ中4つ）・
            # 読みの無い記号（＋）でもよい。数字の数は打ち違いで出来ない（2026-12-06 補正担当、写しのタブの正しい文:
            # 商品名の 炭酸湯2個・レビューの 星5つ中5つ）。CN_ODD_REASON_NOUN_COUNT_LOOSE=0 で前のまま
            before = z.end == x.start
            ok = loose and y.surface[:1].isdigit() and (
                (before and z.pos == '名詞' and not str(z.pos_sub or '').startswith(('数', '接尾')))
                or (not before and (str(z.pos_sub or '').startswith('非自立') or not getattr(z, 'has_reading', True))))
            if not ok:
                return False
    return True


def _unit_suffix(toks, a, b):
    """[a, b) の語がどれも接尾の漢字（科｜医）で、前の語とつないだ頭の所が表の1語（片仮名を交ぜた書き方の語＋科 の型）になり、
    その後ろが接尾の漢字だけなら、1語＋接尾の複合語。前後は行の端・助詞・助動詞・記号"""
    hit = [t for t in toks if t.start < b and a < t.end]
    if not hit or not all(str(t.pos_sub or '').startswith('接尾') and t.surface and all(
            '一' <= c <= '鿿' for c in t.surface) for t in hit):
        return False
    n0, n1 = toks.index(hit[0]), toks.index(hit[-1])
    nx = toks[n1 + 1] if n1 + 1 < len(toks) else None
    if nx is not None and nx.start == hit[-1].end and nx.pos not in ('助詞', '助動詞', '記号'):
        return False
    try:
        import seed_japanese
    except Exception:
        return False
    for i in range(n0 - 1, max(-1, n0 - 4), -1):
        if any(toks[k].end != toks[k + 1].start for k in range(i, n0)):
            break
        if toks[i].pos not in ('名詞', '接頭詞'):
            break
        pv = toks[i - 1] if i > 0 else None
        if pv is not None and pv.end == toks[i].start and pv.pos not in ('助詞', '記号'):
            continue
        face = ''.join(t.surface for t in toks[i:n0 + 1])
        if seed_japanese.is_unit(face) is True:
            return True
    return False


_QUOTE_VERBS = ('なる', 'いう', '言う', '思う', '考える', '書く', '聞く', '答える')


def _wa_quote(toks, a, b):
    """[a, b) がちょうど 係助詞の は＋引用の と で、と のすぐ後ろが言う・思う・なる の動詞か（言いかけの文を引いた形:
    これはと思った）"""
    hit = [t for t in toks if t.start < b and a < t.end]
    if len(hit) != 2 or hit[0].start != a or hit[1].end != b:
        return False
    x, y = hit
    if not (x.surface == 'は' and str(x.pos_sub or '').startswith('係助詞') and y.surface == 'と'
            and str(y.pos_sub or '').endswith('引用') and x.end == y.start):
        return False
    k = toks.index(y)
    nx = toks[k + 1] if k + 1 < len(toks) else None
    return (nx is not None and nx.start == y.end and nx.pos == '動詞'
            and (getattr(nx, 'base_form', '') or '') in _QUOTE_VERBS)


_LONE_PARTICLES = set('はがをにとでのもへや')


def _kana_list_run(line, toks, a, b):
    """紫の所に、解析が読めなかったひらがなの語（すす｜ぎとつけおきは）が在り、その語が「ひらがなのまま通す語の一覧」の
    3字以上の語を含み、その語を含むひらがなの並び全体が、一覧の語・表の語・辞書の語（2字以上）・助詞1字に切り分けられるか"""
    try:
        import kana_keep_list
        ws = [w for w in kana_keep_list.words() if len(w) >= 3]
        import seed_japanese
        from morphology import dictionary_inflections
    except Exception:
        return False
    bad = [t for t in toks if t.start < b and a < t.end and not getattr(t, 'has_reading', True)
           and t.surface and all(_hira_c(c) for c in t.surface)]
    for t in bad:
        hit = [w for w in ws if w in t.surface]
        if not hit:
            continue
        s0, e0 = t.start, t.end
        while s0 > 0 and _hira_c(line[s0 - 1]):
            s0 -= 1
        while e0 < len(line) and _hira_c(line[e0]):
            e0 += 1
        run = line[s0:e0]
        if not any(w in run for w in hit):
            continue
        wset = set(ws)

        def word(x):
            if len(x) == 1:
                return x in _LONE_PARTICLES
            return x in wset or seed_japanese.is_unit(x) is True or bool(dictionary_inflections(x))
        ok = [True] + [False] * len(run)
        for j in range(1, len(run) + 1):
            for i in range(max(0, j - 8), j):
                if ok[i] and word(run[i:j]):
                    ok[j] = True
                    break
        if ok[-1]:
            return True
    return False


def _plain_dict_span(line, toks, a, b):
    """紫の所の語がどれも辞書の語で、隣も打ち違いの跡でなく、行の並びが切れていないか（dict_word_keep と同じ見方）"""
    try:
        import dict_word_keep as K
    except Exception:
        return False
    hit = [t for t in toks if t.start < b and a < t.end]
    if not hit or not all(K._dict_word(t) for t in hit):
        return False
    if not any(t.pos in ('名詞', '動詞', '形容詞', '副詞', '形容動詞') for t in hit):
        return False
    n0, n1 = toks.index(hit[0]), toks.index(hit[-1])
    side = toks[max(0, n0 - 1):n0] + toks[n1 + 1:n1 + 2]
    if any(K._latin(t.surface) or t.pos in ('感動詞', 'フィラー', 'その他') or not getattr(t, 'has_reading', True)
           for t in side):
        return False
    if K._verb_run(toks[max(0, n0 - 1):n1 + 2]):
        return False
    return not K._breaks(line, hit[0].start, hit[-1].end)


def _affix_compound(toks, a, b):
    """[a, b) を含む漢字・片仮名・数字の続きが接辞の形（affix_form）で、すぐ後ろが崩れた形でないか（B1）"""
    try:
        import affix_form
    except Exception:
        return False
    if not affix_form.affix_run(toks, a, b):
        return False
    i, j = affix_form.run_bounds(toks, a, b)
    nx = toks[j + 1] if j + 1 < len(toks) else None
    if nx is not None and nx.start == toks[j].end:
        s = nx.surface or ''
        nn = toks[j + 2] if j + 2 < len(toks) else None
        # する の活用として立たない形（喜怒すれ・下達せれ の型。すれば は立つ）
        if s in ('すれ', 'せれ') and not (nn is not None and nn.surface == 'ば'):
            return False
        # かな1字の自立語（解析が切れ端を語と見た所）
        if (len(s) == 1 and 'ぁ' <= s <= 'ゖ' and nx.pos in ('名詞', '動詞', '形容詞', '副詞', '感動詞', '連体詞')):
            return False
    return True


_E_TO_A = dict(zip('えけげせぜてでねへべぺめれ', 'あかがさざただなはばぱまら'))
_E_TO_O = dict(zip('えけげせぜてでねへべぺめれ', 'おこごそぞとどのほぼぽもろ'))


def _hira_c(c):
    return '\u3041' <= c <= '\u3096' or c == 'ー'


_VOWEL_ROWS = ('あかさたなはまやらわがざだばぱぁゃゎ', 'いきしちにひみりぎじぢびぴぃ', 'うくすつぬふむゆるぐずづぶぷぅゅ',
               'えけせてねへめれげぜでべぺぇ', 'おこそとのほもよろをごぞどぼぽぉょ')


def _unstretch(line):
    """ひらがなの後ろの伸ばす音（ー・〜・～）を、その字の母音のかな（お段は う: しよー → しよう）に置き換えた行。字数は同じ。
    伸ばす音が無ければ None"""
    out, hit = list(line), False
    for k in range(1, len(line)):
        if line[k] in 'ー〜～' and _hira_c(line[k - 1]):
            for v, row in zip('あいうえう', _VOWEL_ROWS):
                if line[k - 1] in row:
                    out[k] = v
                    hit = True
                    break
    return ''.join(out) if hit else None


def _stretch_pair(line, a, b, texts):
    """「A」と「B」は続けて置けない だけの紫で、行の伸ばす音を母音のかなに戻して解析し直すと、紫の所に A｜B の並びが
    もう無いなら、話し言葉の伸ばす音で解析が切り違えた所（作った正しい文: 班分けしよー）"""
    import re
    norm = _unstretch(line)
    if norm is None or not texts:
        return False
    pairs = []
    for t in texts:
        m = re.search('「([^」]+)」と「([^」]+)」は続けて置けない', t)
        if not m:
            return False
        pairs.append(m.groups())
    try:
        from morphology import tokenize
        nt = list(tokenize(norm))
    except Exception:
        return False
    # 伸ばす音が紫のすぐ近く（後ろ3字まで）に在ること
    if not any(norm[k] != line[k] for k in range(a, min(len(line), b + 3))):
        return False
    for x, y in zip(nt, nt[1:]):
        if x.start < b and a < y.end and (x.surface, y.surface) in pairs:
            return False
    hit = [t for t in nt if t.start < b and a < t.end]
    return bool(hit) and all(getattr(t, 'has_reading', True) for t in hit)


def _stretch_drop(line, a, b):
    """F5: 紫の所かその前3字までの、ひらがなとひらがなに挟まれた ー を取った行で、紫の所の語がどれも読みを持ち、
    どれも2字以上か助詞・助動詞で、ー の前後が1語にまとまる。"""
    ks = [k for k in range(max(1, a - 3), min(len(line) - 1, b)) if line[k] == 'ー'
          and _hira_c(line[k - 1]) and _hira_c(line[k + 1])]
    if len(ks) != 1:
        return False
    k = ks[0]
    norm = line[:k] + line[k + 1:]
    na, nb = (a if a <= k else a - 1), (b - 1 if b > k else b)
    try:
        from morphology import tokenize
        nt = list(tokenize(norm))
    except Exception:
        return False
    hit = [t for t in nt if t.start < max(nb, k + 1) and min(na, k - 1) < t.end]
    if not hit or not all(getattr(t, 'has_reading', True) for t in hit):
        return False
    if not any(t.start < k < t.end for t in nt):
        return False
    return all(len(t.surface) >= 2 or t.pos in ('助詞', '助動詞', '記号') for t in hit)


def _far_from_changes(line, done, a, b):
    """補正の書き換え（line → done）が line[a:b] にも、その両隣の字にも掛からないか。CN_ODD_REASON_FAR_CHANGE=0 で見ない"""
    if os.environ.get('CN_ODD_REASON_FAR_CHANGE') == '0':
        return False
    import difflib
    for tag, i1, i2, _j1, _j2 in difflib.SequenceMatcher(None, line, done, autojunk=False).get_opcodes():
        if tag != 'equal' and i1 <= b and a <= i2:
            return False
    return True


SHORT_KANA_NOUN_RANK = 650   # 漢字の表記の身近さ（ime_reconvert._rank）がこれ以下


def _short_kana_noun(toks, a, b):
    """[a, b) がちょうど、前が助詞・後ろが格助詞の、ひらがな2〜3字の辞書の名詞（一般）1語で、読みが表記のままか"""
    for k in range(1, len(toks) - 1):
        t = toks[k]
        if t.start != a or t.end != b:
            continue
        p, q = toks[k - 1], toks[k + 1]
        if not (2 <= len(t.surface) <= 3 and all('ぁ' <= c <= 'ゖ' for c in t.surface)):
            return False
        if t.pos != '名詞' or str(t.pos_sub or '') != '一般' or not getattr(t, 'has_reading', False):
            return False
        if p.pos != '助詞' or p.end != t.start or q.pos != '助詞' or q.start != t.end \
                or not str(q.pos_sub or '').startswith(('格助詞', '係助詞')):
            return False
        try:
            import ime_reconvert as R
            faces = [f for f in R._dict_faces(t.surface, 8) if any('一' <= c <= '鿿' for c in f)]
            return bool(faces) and min(R._rank(f) for f in faces) <= SHORT_KANA_NOUN_RANK
        except Exception:
            return False
    return False


def _short_kana_noun_head(line, toks, a, b):
    """[a, b) を含むひらがなの並びが助詞のすぐ後ろから始まり、頭の2〜3字が身近な漢字の表記の在る名詞の読みで、
    その表記に替えた行では 名詞＋助詞（格・係）に切れ、並びの残りの語がどれも読みを持つか"""
    try:
        import reading_lattice as lat
        lat.load()
        import ime_reconvert as R
        from morphology import tokenize
    except Exception:
        return False
    def hira(c):
        return 'ぁ' <= c <= 'ゖ'
    lo = None
    for x in range(a, max(0, a - 3) - 1, -1):
        if x == 0 or not all(hira(c) for c in line[x:a]):
            break
        if any(t.end == x and t.pos == '助詞' for t in toks):
            lo = x
            break
    if lo is None:
        return False
    hi = b
    while hi < len(line) and hira(line[hi]):
        hi += 1
    if not all(hira(c) for c in line[lo:b]):
        return False
    for n in (3, 2):
        piece = line[lo:lo + n]
        if lo + n >= hi or len(piece) != n:
            continue
        faces = [f for f, _l, _r, _c, p in lat._table.get(piece, ()) if p == '名詞'
                 and all('一' <= c <= '鿿' for c in f)]
        faces = [f for f in dict.fromkeys(faces) if R._rank(f) <= SHORT_KANA_NOUN_RANK]
        for face in faces[:2]:
            new = line[:lo] + face + line[lo + n:]
            end = lo + len(face) + (hi - lo - n)
            nt = [t for t in tokenize(new) if t.start < end and lo < t.end]
            if not nt or nt[0].start != lo or nt[0].surface != face or nt[0].pos != '名詞':
                continue
            if len(nt) < 2 or nt[1].pos != '助詞' or not str(nt[1].pos_sub or '').startswith(('格助詞', '係助詞')):
                continue
            if all(getattr(t, 'has_reading', True) for t in nt) and nt[-1].end >= end:
                return True
    return False


def _tsu_pairs(toks):
    """動詞（と後ろの接尾の動詞）＋助動詞 つ が2つ続く所 [(始め, 終わり)]（持ち｜つ｜持た｜れ｜つ）"""
    units = []
    k = 0
    while k < len(toks):
        t = toks[k]
        if t.pos == '動詞' and str(t.pos_sub or '') == '自立':
            j = k + 1
            while j < len(toks) and toks[j].pos == '動詞' and str(toks[j].pos_sub or '').startswith('接尾') \
                    and toks[j].start == toks[j - 1].end:
                j += 1
            if j < len(toks) and toks[j].surface == 'つ' and toks[j].pos == '助動詞' and toks[j].start == toks[j - 1].end:
                units.append((t.start, toks[j].end))
                k = j + 1
                continue
        k += 1
    return [(x[0], y[1]) for x, y in zip(units, units[1:]) if x[1] == y[0]]


def _prohibitive_nakare(toks, a, b):
    """[a, b) の中に、動詞（自立・基本形）か形式名詞 こと のすぐ後ろの ない の命令形（なかれ）が在り、[a, b) がその2語の
    中に収まるか"""
    for k in range(1, len(toks)):
        p, q = toks[k - 1], toks[k]
        if p.end != q.start or not (p.start <= a and b <= q.end):
            continue
        if not (q.pos == '形容詞' and str(q.infl_form or '').startswith('命令')
                and (getattr(q, 'base_form', '') or '') in ('ない', '無い', 'なし')):
            continue
        if (p.pos == '動詞' and str(p.pos_sub or '') == '自立' and str(p.infl_form or '') == '基本形') \
                or (p.surface == 'こと' and p.pos == '名詞'):
            return True
    return False


def _adj_verb_suffix_noun(toks, a, b):
    """[a, b) が 形容詞（自立・基本形）＋動詞（自立・連用形）の2語に収まり、動詞のすぐ後ろが名詞の接尾（方）か"""
    for k in range(len(toks) - 2):
        p, q, r = toks[k], toks[k + 1], toks[k + 2]
        if not (p.start == a and q.end == b and p.end == q.start and q.end == r.start):
            continue
        if (p.pos == '形容詞' and str(p.pos_sub or '') == '自立' and str(p.infl_form or '') == '基本形'
                and q.pos == '動詞' and str(q.pos_sub or '') == '自立' and str(q.infl_form or '').startswith('連用')
                and r.pos == '名詞' and str(r.pos_sub or '').startswith('接尾')):
            return True
    return False


def _nchi_spans(line, toks):
    """名詞＋んち（〜の家: トムんち）の ん から後ろの助詞まで [(始め, 終わり)]。話し言葉の縮まった形。"""
    import re
    out = []
    for m in re.finditer('んち(?=(は|って|に|で|の|へ|から|まで|も|が|を|だ|です|じゃ|、|。|$))', line):
        p = m.start()
        prev = [t for t in toks if t.end == p and t.pos == '名詞']
        if prev:
            q = m.end() + len(m.group(1) or '')
            if os.environ.get('CN_ODD_REASON_NCHI_TAIL') != '0':
                # 後ろに続く助詞・助動詞（僕んちだよ の だ・よ）も、んち の後ろの言い回しとして含める
                while True:
                    nx = [t for t in toks if t.start == q and t.pos in ('助詞', '助動詞')
                          and all('ぁ' <= c <= 'ゖ' for c in t.surface)]
                    if not nx:
                        break
                    q = nx[0].end
            out.append((p, q))
    return out


def _spoken_kana_words(line):
    """[(始め, 終わり)]: かなの語の作り方として紫の理由にならない所（2026-11-20 補正担当、うに 誤判定タブの正しい文。
    判断 POLICY.md F2・F3）。
    F2 CN_KANA_REDUP: 2字以上の同じかなの並びを繰り返した語（わうわう・もふもふ）。同じ打ち違いを2度続ける見込みは低い。
    F3 CN_SPOKEN_EE_ADJ: え段のかな＋ぇ・え・ー で終わる語を、あい・おい で終わる形に戻すと形容詞1語になるもの
    （おもしれぇ → おもしろい・すげぇ → すごい）。話し言葉の音の変化"""
    out = []
    runs = []
    k = 0
    while k < len(line):
        if _hira_c(line[k]):
            j = k
            while j < len(line) and _hira_c(line[j]):
                j += 1
            runs.append((k, j))
            k = j
        else:
            k += 1
    redup = os.environ.get('CN_KANA_REDUP') != '0'
    ee = os.environ.get('CN_SPOKEN_EE_ADJ') != '0'
    for s0, e0 in runs:
        w = line[s0:e0]
        if redup:
            # 並びの頭からの繰り返し（もふもふ｜だ）。後ろに残る所は助詞・助動詞だけ
            done_r = False
            for L in range(len(w), 3, -1):
                v = w[:L]
                for n in range(2, L // 2 + 1):
                    if L % n == 0 and v[:n] * (L // n) == v and len(set(v[:n])) > 1:
                        if L < len(w):
                            try:
                                from morphology import tokenize
                                rest = list(tokenize(w[L:]))
                            except Exception:
                                rest = None
                            if not rest or not all(t.pos in ('助詞', '助動詞') for t in rest):
                                continue
                        out.append((s0, s0 + L))
                        done_r = True
                        break
                if done_r:
                    break
        if ee:
            q = len(w)
            while q > 0 and w[q - 1] in 'ぇえー':
                q -= 1
            if 0 < q < len(w) and w[q - 1] in _E_TO_A:
                try:
                    from morphology import tokenize
                except Exception:
                    continue
                for st in range(0, q):
                    hit = False
                    for tab in (_E_TO_O, _E_TO_A):
                        cand = w[st:q - 1] + tab[w[q - 1]] + 'い'
                        tk = list(tokenize(cand))
                        if len(tk) == 1 and tk[0].pos == '形容詞' and tk[0].surface == cand:
                            out.append((s0 + st, e0))
                            hit = True
                            break
                    if hit:
                        break
    # F7: こそあど＋んだけ・んなに（それだけ・あれだけ の話し言葉の縮まった形: そんだけ・どんだけ）。
    # 2026-11-28 補正担当。CN_SPOKEN_N_DAKE=0 で前のまま
    if os.environ.get('CN_SPOKEN_N_DAKE') != '0':
        import re
        for m in re.finditer('[こそあど]ん(?:だけ|なに)', line):
            out.append((m.start(), m.end()))
    return out


def _rengo_case(toks, a, b):
    hit = [k for k, t in enumerate(toks) if t.start < b and a < t.end]
    if len(hit) != 2 or hit[1] != hit[0] + 1:
        return False
    t, q = toks[hit[0]], toks[hit[1]]
    return ((t.pos_sub or '').endswith('連語') and t.pos == '助詞' and q.pos == '助詞'
            and q.surface in ('は', 'も', 'を', 'が', 'の') and q.start == t.end)


def _reading_beside(line, toks, a, b):
    hit = [t for t in toks if t.start < b and a < t.end]
    if not hit or hit[0].start < a or hit[-1].end > b or not any(_kanji(t.surface) for t in hit):
        return False
    if any(not getattr(t, 'has_reading', True) for t in hit):
        return False
    rd = ''.join(t.reading or '' for t in hit)
    rd = ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in rd)
    if len(rd) < 2 or not all('ぁ' <= c <= 'ゖ' or c == 'ー' for c in rd):
        return False
    k = line.find(rd)
    while k >= 0:
        l0 = line[k - 1] if k > 0 else ''
        r0 = line[k + len(rd)] if k + len(rd) < len(line) else ''
        sep = lambda c: c == '' or not (c.isalnum() or '\u3041' <= c <= '\u30ff' or '\u4e00' <= c <= '\u9fff')
        if (k + len(rd) <= a or b <= k) and sep(l0) and sep(r0):
            return True
        k = line.find(rd, k + 1)
    return False


def _kana_reading_of_beside(line, toks, a, b):
    """紫の [a, b) が記号・空白で区切られたひらがなだけの並びで、同じ行に記号・空白で区切られて在る漢字の語
    （漢字を含む字句の続き）の読みとちょうど同じか（よるかつ — 夜活: 読みを書き添えた かな の側）。"""
    run = line[a:b]
    if len(run) < 2 or not all('ぁ' <= c <= 'ゖ' or c == 'ー' for c in run):
        return False
    sep = lambda c: c in ('', '・') or not (c.isalnum() or '\u3041' <= c <= '\u30ff' or '\u4e00' <= c <= '\u9fff')
    if not (sep(line[a - 1] if a > 0 else '') and sep(line[b] if b < len(line) else '')):
        return False
    i = 0
    while i < len(toks):
        if not _kanji(toks[i].surface) or toks[i].start < b and a < toks[i].end:
            i += 1
            continue
        j = i
        while j + 1 < len(toks) and toks[j + 1].start == toks[j].end and _kanji(toks[j + 1].surface):
            j += 1
        grp = toks[i:j + 1]
        s0, e0 = grp[0].start, grp[-1].end
        if (sep(line[s0 - 1] if s0 > 0 else '') and sep(line[e0] if e0 < len(line) else '')
                and all(getattr(t, 'has_reading', True) and t.reading for t in grp)):
            rd = ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in ''.join(t.reading for t in grp))
            if rd == run:
                return True
        i = j + 1
    return False


def _letter_counter(line, toks, a, b):
    """紫の [a, b) の中に、前後に英数字の無い英字1字が在り、そのすぐ後ろが数の接尾（番目・回・個・n文字目 の 目）の
    並びか: 数を表す文字（n番目・x回目・n文字目）で、打ち残しの英字ではない。"""
    for i, t in enumerate(toks):
        c = t.surface
        if not (t.start < b and a < t.end and len(c) == 1 and (c.isascii() and c.isalpha() or 'ａ' <= c <= 'ｚ' or 'Ａ' <= c <= 'Ｚ')):
            continue
        l0 = line[t.start - 1] if t.start > 0 else ''
        if l0 and (l0.isascii() and l0.isalnum() or 'ａ' <= l0 <= 'ｚ' or 'Ａ' <= l0 <= 'Ｚ' or '０' <= l0 <= '９'):
            continue
        nxt = toks[i + 1:i + 3]
        if not nxt or nxt[0].start != t.end:
            continue
        if str(nxt[0].pos_sub or '').startswith('接尾:助数詞') or nxt[0].surface == '目':
            return True
        if (len(nxt) == 2 and nxt[0].pos == '名詞' and nxt[1].start == nxt[0].end
                and str(nxt[1].pos_sub or '').startswith('接尾') and nxt[1].surface == '目'):
            return True
    return False


GENERIC_LINK = '前後の語とのつながりが辞書で確かめられません'
COMMON_NOUN_RANK = 720
COMMON_NOUN_MARGIN = 50   # 同音同種の表記がこれだけ以上身近な時だけ、打ち違いかもしれないと見る（死霊 595・資料 433）   # odd_respell.TYPED_WORDS_RANK と同じ: これより身近な表記なら、確かに選んで確定した語


def _common_noun_slot(line, toks, a, b):
    """紫の [a, b) がちょうど1つの漢字だけの名詞（固有名詞・接尾でない、辞書に読みの在る、身近な表記）で、
    すぐ後ろが名詞の後ろに来る助詞（の・が・は・を・に・も・で・と・へ・から・まで）か。"""
    hit = [t for t in toks if t.start < b and a < t.end]
    if len(hit) != 1 or hit[0].start != a or hit[0].end != b:
        return False
    t = hit[0]
    sub = str(t.pos_sub or '')
    if (t.pos != '名詞' or len(t.surface) < 2 or not all('一' <= c <= '鿿' for c in t.surface)
            or sub.startswith(('固有名詞', '接尾', '数')) or not getattr(t, 'has_reading', True)):
        return False
    nxt = [u for u in toks if u.start == b]
    if not nxt:
        return False
    u = nxt[0]
    slot = (u.pos == '助詞' and u.surface in ('の', 'が', 'は', 'を', 'に', 'も', 'で', 'と', 'へ', 'から', 'まで'))
    if not slot and os.environ.get('CN_ODD_REASON_COMMON_NOUN_WIDE') != '0':
        # 名詞・形容動詞の語幹の後ろの だ・な・です（律儀な・高慢だった）と、サ変の名詞の後ろの する（洋行して）も
        # 名詞の置き場所（2026-11-20 例文の正しい文の紫）。CN_ODD_REASON_COMMON_NOUN_WIDE=0 で前のまま
        slot = ((u.pos == '助動詞' and u.surface in ('だ', 'な', 'です', 'でし', 'だっ', 'でしょ', 'だろ'))
                or (u.pos == '動詞' and getattr(u, 'base_form', '') == 'する' and sub.startswith('サ変')))
    if not slot:
        return False
    try:
        import ime_reconvert
        from morphology import tokenize
        mine = ime_reconvert._rank(t.surface)
        if mine > COMMON_NOUN_RANK:
            return False
        # 同じ読みで同じ種類の名詞のもっと身近な表記が在るなら、打ち違い・変換違いかもしれない（死霊 → 資料）。
        # 種類の違う同音（先年 と 専念: 時の名詞とサ変の名詞）は比べない
        rd = ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in (t.reading or ''))
        for f in ime_reconvert._dict_faces(rd, 12) if rd else ():
            if f == t.surface or ime_reconvert._rank(f) >= mine - COMMON_NOUN_MARGIN:
                continue
            ft = list(tokenize(f))
            if len(ft) == 1 and ft[0].pos == '名詞' and str(ft[0].pos_sub or '') == sub:
                return False
        return True
    except Exception:
        return False


def _attr_verb_kata(toks, a, b):
    """紫の [a, b) が 形容動詞の語幹＋な＋動詞の連用形（幸運な死に）で終わり、すぐ後ろが 方（死に方: 動詞の連用形＋方 は
    名詞）か。な は名詞の前に置く形で、連用形＋方 はその名詞なので、正しい並び。"""
    inside = [t for t in toks if a <= t.start and t.end <= b]
    nxt = [u for u in toks if u.start == b]
    # 形容詞の言い切りの形＋動詞の連用形＋方（汚い食べ方）も同じ（2026-11-28 補正担当）。CN_ODD_REASON_ADJ_VERB_KATA=0 で前のまま
    if (len(inside) >= 2 and inside[0].start == a and inside[-1].end == b and os.environ.get('CN_ODD_REASON_ADJ_VERB_KATA') != '0'
            and inside[-2].pos == '形容詞' and inside[-2].infl_form == '基本形' and inside[-2].end == inside[-1].start
            and inside[-1].pos == '動詞' and inside[-1].infl_form == '連用形'
            and bool(nxt) and nxt[0].surface == '方' and str(nxt[0].pos_sub or '').startswith('接尾')):
        return True
    if len(inside) < 3 or inside[0].start != a or inside[-1].end != b:
        return False
    x, na, v = inside[-3], inside[-2], inside[-1]
    return (bool(nxt) and nxt[0].surface == '方' and str(nxt[0].pos_sub or '').startswith('接尾')
            and v.pos == '動詞' and v.infl_form == '連用形' and str(v.pos_sub or '').startswith('自立')
            and na.surface == 'な' and na.pos == '助動詞'
            and str(x.pos_sub or '').startswith('形容動詞語幹')
            and x.end == na.start and na.end == v.start)


def _ime_one_noun(line, toks, a, b):
    hit = [t for t in toks if t.start < b and a < t.end]
    if (len(hit) != 2 or hit[0].start != a or hit[1].end != b or hit[0].end != hit[1].start
            or not all(len(t.surface) == 1 and _kanji(t.surface) and t.pos == '名詞' for t in hit)):
        return False
    try:
        import ime_class_mark
        words = ime_class_mark._ime_words(line)
    except Exception:
        return False
    if not words:
        return False
    return any(w[0] == a and w[1] == b and w[4] in ime_class_mark.NOUNISH for w in words)


def _on():
    return os.environ.get('CN_ODD_REASON_FILL') != '0'


def _kanji(s):
    return bool(s) and all('一' <= c <= '鿿' or c in '々' for c in s)


def _dict_entries(surface):
    try:
        from morphology import dictionary_inflections
        return [r for r in dictionary_inflections(surface) or () if r[2] == surface or r[1] != '*']
    except Exception:
        return []


def _dict_noun(surface):
    return any(r[0].startswith('名詞,') and not r[0].startswith(('名詞,固有名詞', '名詞,接尾', '名詞,非自立', '名詞,数'))
               and r[2] == surface for r in _dict_entries(surface))


def _dict_stem(t):
    """する の前に立つ語: 辞書の1語の名詞か、辞書に在る動詞の連用形"""
    if t.pos == '名詞':
        return _dict_noun(t.surface)
    if t.pos == '動詞' and (t.infl_form or '').startswith('連用'):
        return any(r[0].startswith('動詞,') and (r[1] or '').startswith('連用') for r in _dict_entries(t.surface))
    return False


def _suru_form(line, toks, a, b):
    inside = [t for t in toks if t.end > a and t.start < b]
    if len(inside) < 2 or inside[0].start != a or inside[-1].end != b:
        return False
    last = inside[-1]
    if last.pos != '動詞' or last.base_form != 'する':
        return False
    stems = inside[:-1]
    # 漢字1字の名詞が2つ以上に切れた並び（資料｜乳｜力｜し）は、1字ずつは辞書の語でも、つないだ形が辞書に無ければ IME が
    # 崩れた読みを字ごとに当てた跡（2026-11-20 簡易入力の試験 資料乳力します の紫が外れていた）。CN_ODD_REASON_SURU_PIECES=0 で前のまま
    if (os.environ.get('CN_ODD_REASON_SURU_PIECES') != '0' and len(stems) >= 2
            and sum(1 for t in stems if t.pos == '名詞' and len(t.surface) == 1 and _kanji_c(t.surface)) >= 2
            and not _dict_noun(''.join(t.surface for t in stems))):
        return False
    return all(_dict_stem(t) for t in stems)


def _kanji_c(c):
    return '一' <= c <= '鿿' or c == '々'


_SEP = '・･'
_EDGE = ' 　、。，．,.！？!?（）()「」『』'


def _list_item(line, a, b):
    """紫の所を含む「・」で並べた語（前か後ろが ・）。無ければ None"""
    s = a
    while s > 0 and line[s - 1] not in _SEP and line[s - 1] not in _EDGE:
        s -= 1
    e = b
    while e < len(line) and line[e] not in _SEP and line[e] not in _EDGE:
        e += 1
    if not ((s > 0 and line[s - 1] in _SEP) or (e < len(line) and line[e] in _SEP)):
        return None
    if any(c in _SEP or c in _EDGE for c in line[a:b]):
        return None
    return line[s:e]


def _suffixed_noun(toks, a, b):
    inside = [t for t in toks if t.end > a and t.start < b]
    if len(inside) != 1 or inside[0].start != a or inside[0].end != b:
        return False
    t = inside[0]
    if t.pos != '名詞' or len(t.surface) < 2 or not _kanji(t.surface) or not _dict_noun(t.surface):
        return False
    nxt = next((x for x in toks if x.start == b), None)
    if nxt is None or nxt.pos != '名詞' or not str(nxt.pos_sub or '').startswith('接尾'):
        return False
    # 接尾の語の後ろで語が終わる（助詞・記号・助動詞か行末）時だけ。後ろに名詞が続く（流布｜委｜書類）のは崩れた並び
    after = next((x for x in toks if x.start == nxt.end), None)
    return after is None or after.pos in ('助詞', '記号', '助動詞')


def _parallel_pair(toks, a, b):
    hit = [k for k, t in enumerate(toks) if t.start == a and t.end == b]
    if not hit:
        return False
    k = hit[0]
    t = toks[k]
    if t.pos != '名詞' or len(t.surface) != 2 or not _kanji(t.surface) or not _dict_noun(t.surface):
        return False
    for j in (k - 1, k + 1):
        if 0 <= j < len(toks):
            u = toks[j]
            if (u.pos == '名詞' and len(u.surface) == 2 and _kanji(u.surface) and u.surface != t.surface
                    and u.surface[0] == t.surface[0] and _dict_noun(u.surface)
                    and (u.end == t.start or t.end == u.start)):
                return True
    return False


def _joined_word(toks, a, b):
    """[a, b) がちょうど漢字を含む2つの名詞で、読みをつないだものが同梱の表の語の読みか。"""
    inside = [t for t in toks if a <= t.start and t.end <= b]
    if len(inside) != 2 or inside[0].start != a or inside[1].end != b or inside[0].end != inside[1].start:
        return False
    if any(t.pos != '名詞' or not t.reading for t in inside):
        return False
    if not any('一' <= c <= '鿿' for t in inside for c in t.surface):
        return False
    rd = ''.join(t.reading for t in inside)
    rd = ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in rd)
    try:
        import corrector
        corrector._table_readings_for_surface('仮名')
        spells = [w for _c, w in (corrector._TABLE_SURFACES or {}).get(rd) or ()]
    except Exception:
        return False
    # 表の表記が、片方の語はそのまま・もう片方はかなで書いた形（カギ＋括弧）のときだけ。両方とも別の漢字（期間車 ←
    # 機関車）は変換の選び違いなので紫のまま
    x, y = inside
    kana = lambda w: w and all('ぁ' <= c <= 'ゖ' or 'ァ' <= c <= 'ヶ' or c == 'ー' for c in w)
    for w in spells:
        if w.endswith(y.surface) and kana(w[:len(w) - len(y.surface)]):
            return True
        if w.startswith(x.surface) and kana(w[len(x.surface):]):
            return True
    return False


def fill(line, result):
    if not _on() or not isinstance(line, str) or not isinstance(result, dict):
        return result
    odd = [x for x in result.get('odd_spans') or () if len(x) >= 2 and isinstance(x[0], int)]
    if not odd:
        return result
    reasons = [x for x in result.get('odd_reasons') or () if len(x) >= 2 and isinstance(x[0], int)]
    # K（前）: 連語の格助詞＋を の「続けて置けない」の理由は、重なる紫の理由に数えない
    if os.environ.get('CN_ODD_REASON_RENGO_CASE') != '0' and (result.get('corrected') or line) == line:
        try:
            from morphology import tokenize as _tk
            _tks = list(_tk(line))
            _gone = {tuple(x[:2]) for x in reasons if len(x) >= 3 and isinstance(x[2], str) and 'は続けて置けない' in x[2]
                     and _rengo_case(_tks, x[0], x[1])}
            reasons = [x for x in reasons if tuple(x[:2]) not in _gone]
        except Exception:
            _gone = set()
    else:
        _gone = set()
    why = {}
    for x in reasons:
        if len(x) >= 3 and isinstance(x[2], str) and x[2]:
            why.setdefault(tuple(x[:2]), []).append(x[2])
    done = result.get('corrected') or line
    try:
        from morphology import tokenize
        toks = list(tokenize(line))
    except Exception:
        return result
    drop, add, narrowed = set(), [], []
    label_line = done == line and _label_line(toks)
    spoken = _spoken_kana_words(line) if done == line else []
    for x in odd:
        a, b = x[0], x[1]
        key = (a, b)
        # K: 連語の格助詞（について・に関して・として）のすぐ後ろの は・も・を・が・の に掛かる「続けて置けない」だけの紫は、
        # 〜について を名詞のように扱う普通の書き方（2026-11-20 補正担当、判断 POLICY.md K）。CN_ODD_REASON_RENGO_CASE=0 で前のまま
        _tx = why.get(key, [])
        # 形容動詞の語幹＋な＋動詞の連用形＋方（幸運な死に方・楽な死に方）の「つながりが辞書で確かめられない」だけの紫は外す。
        # 連用形＋方 は名詞（2026-11-20 補正担当の例文の正しい文）。CN_ODD_REASON_ATTR_VERB_KATA=0 で前のまま
        if (done == line and os.environ.get('CN_ODD_REASON_ATTR_VERB_KATA') != '0'
                and all(t == GENERIC_LINK for t in _tx) and _attr_verb_kata(toks, a, b)):
            drop.add(key)
            continue
        # AL: 「品詞として識別できない（かなの並びに説明が付かない）」だけの紫の中の ひらがな4字以上の並びが、同梱の表の
        # 名詞の読み（4字以上: えこひいき＝依怙贔屓・おかわり＝お代り）で、そこを漢字の表記に替えると紫の所の語がどれも辞書で読めるなら、
        # 名詞をかなで書いただけ（2026-11-28 補正担当・例文の正しい文）。CN_ODD_REASON_KANA_NOUN=0 で前のまま
        # 紫の所そのものに理由が無い時は、紫の中の所の理由で見る（2026-11-30 補正担当・作った正しい文の にちようびは…）。
        # CN_ODD_REASON_KANA_NOUN_INNER=0 で前のまま
        # ひらがなだけの紫の時だけ（漢字の混じる紫 らあたらしい部署で… は打ち違いを含みうる）
        _txi = _tx or ([t for (x0, y0), ts in why.items() if a <= x0 and y0 <= b for t in ts]
                       if os.environ.get('CN_ODD_REASON_KANA_NOUN_INNER') != '0'
                       and all('ぁ' <= c <= 'ゖ' for c in line[a:b]) else [])
        if (_txi and all(t.startswith('品詞として識別できない') or 'は続けて置けない' in t or t == GENERIC for t in _txi)
                and done == line
                and os.environ.get('CN_ODD_REASON_KANA_NOUN') != '0' and _kana_noun_explained(line, a, b)):
            drop.add(key)
            continue
        # AX: AL の3字の名詞の読み（じかん＝時間）。表記が身近（SHORT_KANA_NOUN_RANK 以内）で、元の行の解析ではその読みが
        # 1語に切れていない（じ｜かん）時だけ（2026-11-30 補正担当・作った正しい文）。CN_ODD_REASON_KANA_NOUN3=0 で前のまま
        if (_txi and all(t.startswith('品詞として識別できない') or t == GENERIC for t in _txi)
                and done == line
                and os.environ.get('CN_ODD_REASON_KANA_NOUN3') != '0' and _kana_noun3_explained(line, toks, a, b)):
            drop.add(key)
            continue
        # AR: 「つながりが確かめられない」「品詞として識別できない」だけの紫が、ひらがな3字以上の辞書の語の読み（漢字の表記の在る
        # 語: めちゃ＝滅茶）の中に収まり、その語のすぐ後ろが形容詞か動詞（めちゃ｜うまい）なら、その語をかなで書いただけ
        # （2026-11-28 補正担当・例文の正しい文）。CN_ODD_REASON_KANA_ADVERB=0 で前のまま
        if (all(t.startswith('品詞として識別できない') or t == GENERIC or t == GENERIC_LINK for t in _tx)
                and done == line and os.environ.get('CN_ODD_REASON_KANA_ADVERB') != '0'
                and _kana_word_before_predicate(line, a, b)):
            drop.add(key)
            continue
        # AT: 理由の無い・「つながりが確かめられない」だけの紫が、助詞に挟まれた辞書のかなの名詞1語（仕事の｜ぐち｜を）
        # ちょうどに掛かり、その読みに身近な漢字の表記が在るなら、名詞をかなで書いただけ（2026-11-28 補正担当・例文の
        # 正しい文）。CN_ODD_REASON_SHORT_KANA_NOUN=0 で前のまま
        if (all(t == GENERIC or t == GENERIC_LINK for t in _tx) and done == line
                and os.environ.get('CN_ODD_REASON_SHORT_KANA_NOUN') != '0' and _short_kana_noun(toks, a, b)):
            drop.add(key)
            continue
        # AV: 理由が「品詞として識別できない」「つながりが確かめられない」だけの紫が、助詞のすぐ後ろのかなの並びの頭の
        # 2〜3字のかなの名詞（を｜くび｜にした: 解析が く｜びにした と切り違えた）に掛かり、その名詞を身近な漢字の表記に
        # 替えると 名詞＋助詞 に切れて並びが全部辞書で読めるなら、名詞をかなで書いただけ（2026-11-28 補正担当・例文の
        # 正しい文）。CN_ODD_REASON_SHORT_KANA_HEAD=0 で前のまま
        if (all(t.startswith('品詞として識別できない') or t == GENERIC or t == GENERIC_LINK for t in _tx)
                and done == line and os.environ.get('CN_ODD_REASON_SHORT_KANA_HEAD') != '0'
                and _short_kana_noun_head(line, toks, a, b)):
            drop.add(key)
            continue
        # AW: 「つながりが確かめられない」だけの紫が、動詞＋つ を2つ並べた形（持ちつ持たれつ・行きつ戻りつ）の中なら、文語の
        # 並べる つ（2026-11-28 補正担当・例文の正しい文）。CN_ODD_REASON_TSU_PAIR=0 で前のまま
        if (all(t == GENERIC or t == GENERIC_LINK for t in _tx) and done == line
                and os.environ.get('CN_ODD_REASON_TSU_PAIR') != '0'
                and any(s0 <= a and b <= e0 for s0, e0 in _tsu_pairs(toks))):
            drop.add(key)
            continue
        # AU: 「続けて置けない」だけの紫が、動詞の言い切りの形（・こと）＋ない の命令の形（嘆くなかれ・ことなかれ）に掛かるなら、
        # 文語の打ち消しの命令（2026-11-28 補正担当・例文の正しい文）。CN_ODD_REASON_NAKARE=0 で前のまま
        if (_tx and all('は続けて置けない' in t for t in _tx) and done == line
                and os.environ.get('CN_ODD_REASON_NAKARE') != '0' and _prohibitive_nakare(toks, a, b)):
            drop.add(key)
            continue
        # AS: 「つながりが確かめられない」だけの紫が、形容詞＋動詞の連用形に掛かり、その動詞のすぐ後ろが名詞を作る接尾
        # （汚い｜食べ｜方）なら、形容詞は 連用形＋接尾 の名詞に掛かっている（2026-11-28 補正担当・例文の正しい文）。
        # CN_ODD_REASON_ADJ_VERB_NOUN=0 で前のまま
        if (all(t == GENERIC or t == GENERIC_LINK for t in _tx)
                and os.environ.get('CN_ODD_REASON_ADJ_VERB_NOUN') != '0' and _adj_verb_suffix_noun(toks, a, b)):
            drop.add(key)
            continue
        # AO: 「続けて置けない」だけの紫が、動詞の連用形＋やがる（つけやがって・しやがった）の中だけに掛かるなら、話し言葉の
        # 補助の動詞（解析の辞書に やがる が無く や｜が に切った）。2026-11-28 補正担当。CN_ODD_REASON_YAGARU=0 で前のまま
        _inner = _tx or [t for (x0, y0), ts in why.items() if a <= x0 and y0 <= b for t in ts]
        if (_inner and all('は続けて置けない' in t or 'のつながりが変です' in t for t in _inner) and done == line
                and os.environ.get('CN_ODD_REASON_YAGARU') != '0'
                and any(x0 <= a and b <= y0 for x0, y0 in _yagaru_regions(line, toks))):
            drop.add(key)
            continue
        if (done == line and _tx and all('は続けて置けない' in t for t in _tx)
                and os.environ.get('CN_ODD_REASON_RENGO_CASE') != '0' and _rengo_case(toks, a, b)):
            drop.add(key)
            continue
        # B5: 紫の漢字の語の読みと同じかなの並びが、同じ行に記号・空白で区切られて在るなら、書き手が読みを書き添えた語
        # （よるかつ—夜活）。理由が無いか弱い理由だけの時（2026-11-20 補正担当、判断 POLICY.md B5）。CN_READING_BESIDE=0 で前のまま
        if (done == line and os.environ.get('CN_READING_BESIDE') != '0' and _all_weak(_tx)
                and _reading_beside(line, toks, a, b)):
            drop.add(key)
            continue
        # 数を表す英字1字＋数の接尾（そのn文字目・x回目・n番目）に掛かる弱い理由だけの紫は外す（2026-11-20 うにの
        # 誤判定タブ）。CN_ODD_REASON_LETTER_COUNTER=0 で前のまま
        if (done == line and os.environ.get('CN_ODD_REASON_LETTER_COUNTER') != '0' and _all_weak(_tx)
                and _letter_counter(line, toks, a, b)):
            drop.add(key)
            continue
        # 身近な漢字の名詞1語（先年・罫線）がそのまま名詞の置き場所（の・が・を…の前）に在り、理由が「つながりが辞書で
        # 確かめられない」だけの紫は外す。辞書の語を珍しさだけで紫にしない（うに: 日常語を珍しい語扱いしない・
        # 2026-11-20 誤判定タブ）。CN_ODD_REASON_COMMON_NOUN=0 で前のまま
        if (done == line and os.environ.get('CN_ODD_REASON_COMMON_NOUN') != '0'
                and all(t == GENERIC_LINK for t in _tx) and _common_noun_slot(line, toks, a, b)):
            drop.add(key)
            continue
        # B5 の かな の側: 紫の かな の並びが、同じ行に区切って書いた漢字の語の読みそのもの（よるかつ — 夜活）。
        # 書き手が読みを書き添えた所で、打ち違いではない（2026-11-20 うにの誤判定タブ）。CN_READING_BESIDE_KANA=0 で前のまま
        if (done == line and os.environ.get('CN_READING_BESIDE_KANA') != '0'
                and _kana_reading_of_beside(line, toks, a, b)):
            drop.add(key)
            continue
        if key in _gone:
            drop.add(key)
            continue
        # A3: 漢字1字＋1字の名詞の並び（残｜件）に掛かる弱い理由だけの紫は、PC の IME がその2字をちょうど1つの名詞として
        # 読むなら、IME の辞書に在る語（2026-11-20 補正担当、判断 POLICY.md A3）。IME が2字に割る並び（隣｜欄）は今のまま。
        # IME の無い所では何もしない。CN_ODD_REASON_IME_NOUN_PAIR=0 で前のまま
        if (done == line and os.environ.get('CN_ODD_REASON_IME_NOUN_PAIR') != '0' and _all_weak(_tx) and _tx
                and _ime_one_noun(line, toks, a, b)):
            drop.add(key)
            continue
        # F2・F3: 繰り返しのかなの語（わうわう・もふもふ）と、話し言葉の音の変化（おもしれぇ・すげぇ）の中の紫は外す
        if any(s0 <= a and b <= e0 for s0, e0 in spoken):
            drop.add(key)
            continue
        # F6: 名詞＋んち（〜の家: 友だちんち）の中だけの紫（2026-11-28 補正担当・例文の正しい文）。CN_ODD_REASON_NCHI=0 で前のまま
        if ((done == line or _far_from_changes(line, done, a, b)) and os.environ.get('CN_ODD_REASON_NCHI') != '0'
                and any(s0 <= a and b <= e0 for s0, e0 in _nchi_spans(line, toks))
                and all(t.startswith('品詞として識別できない') or 'は続けて置けない' in t or t == GENERIC
                        or t.startswith('漢字で書くはずの語がかなで残る') for t in _tx)):
            drop.add(key)
            continue
        # F4: 伸ばす音（しよー）で解析が切り違えた「続けて置けない」の紫（2026-11-22 補正担当、うに 誤判定タブの正しい文）。
        # CN_ODD_REASON_STRETCH_PAIR=0 で前のまま
        if (done == line and _tx and all('は続けて置けない' in t for t in _tx)
                and os.environ.get('CN_ODD_REASON_STRETCH_PAIR') != '0' and _stretch_pair(line, a, b, _tx)):
            drop.add(key)
            continue
        # F5: 語の中に入れた強める ー（すーごい）。ー を取ると紫の所の語がどれも辞書で読める（2026-11-28 補正担当）。
        # CN_ODD_REASON_STRETCH_DROP=0 で前のまま
        if (done == line and _tx and all('は続けて置けない' in t for t in _tx)
                and os.environ.get('CN_ODD_REASON_STRETCH_DROP') != '0' and _stretch_drop(line, a, b)):
            drop.add(key)
            continue
        texts = why.get(key, [])
        # 重なる紫の理由も見る（同じ所に具体の見立てが在れば外さない）
        over = [t for (s0, e0), ts in why.items() if s0 < b and a < e0 for t in ts]
        # AD（前）: 隣のキーの見立ての紫も、名詞＋動詞の連用形の語（右詰め）にちょうど掛かるなら外す（下の AD と同じ）
        if (over and all(t.endswith(KEYSLIP_TAIL) or t == GENERIC or 'は続けて置けない' in t for t in over)
                and done == line and _noun_renyo(toks, a, b)):
            drop.add(key)
            continue
        if os.environ.get('CN_ODD_REASON_WEAK_ONLY') != '0' and not _all_weak(over):
            # 外さない紫でも、理由の文が無ければ一般の理由を付ける（重なる紫の理由はその紫のもの）。
            # 重なる理由が IME の欄だけなら付けない（後の narrow_ime_field がその欄として狭める。2026-11-20 補正担当、
            # CN_ODD_REASON_IME_ONLY_NO_GENERIC=0 で前のまま）
            if not texts and not (over and all(t == IME_FIELD for t in over)
                                  and os.environ.get('CN_ODD_REASON_IME_ONLY_NO_GENERIC') != '0'):
                add.append(key)
            continue
        # 書き換えた所に掛かる紫は、元の行の形では見ない
        if done != line and line[a:b] != done[a:b]:
            if not texts:
                add.append(key)
            continue
        # H: 書き換えの無い行で、どの段も理由を付けていない紫（入口の本体の判定だけ）が、語2つ以上にわたって行の中身の
        # 全部に掛かるなら、裏付けの無い紫で行全体を疑うのは根拠が足りない（長さだけの決まりではなく、理由の無さと組にした扱い。
        # 弱い理由の紫まで外すと作った誤字692行のうち9行が紫を失ったので、理由の無い紫・行全体に限る。2026-11-15 全体評価の方針 1）。CN_ODD_REASON_WIDE_WEAK=0 で前のまま
        if (done == line and not over and os.environ.get('CN_ODD_REASON_WIDE_WEAK') != '0'
                and _wide_weak(line, toks, a, b)):
            drop.add(key)
            narrowed += _wide_slips(toks, a, b)
            continue
        reasonless = not texts
        # B1: 書き換えの無い行で、理由が無いか弱い理由（辞書で確かめられない・続けて置けない・異様だと見たが）だけの紫が、
        # 語の作り方どおりの複合語（打鍵ミス・1打鍵・先年・可変状態・行間幅・星5つ。漢字1字の語は端に1つまで）の中なら、
        # 表に無い・珍しいことだけが根拠なので紫にしない。続きのすぐ後ろが崩れた形（すれ・せれ・かな1字の自立語）なら残す
        # （2026-11-20 補正担当、うに 誤判定タブの正しい文。判断 POLICY.md B1・B2）。CN_ODD_REASON_AFFIX_COMPOUND=0 で前のまま
        if (done == line and os.environ.get('CN_ODD_REASON_AFFIX_COMPOUND') != '0'
                and all(t == GENERIC or 'は続けて置けない' in t or '異様だと見たが' in t for t in over)
                and _affix_compound(toks, a, b)):
            drop.add(key)
            continue
        joyo_only = bool(texts) and all(_JOYO_OUT in t for t in texts) and _all_weak(over)
        if reasonless and os.environ.get('CN_ODD_REASON_SURU') != '0' and _suru_form(line, toks, a, b):
            drop.add(key)
            continue
        if (reasonless or joyo_only) and os.environ.get('CN_ODD_REASON_LIST') != '0':
            item = _list_item(line, a, b)
            if item and _dict_noun(item):
                drop.add(key)
                continue
        # P: 名詞と接尾だけの見出し・ラベルの行で、どの語も辞書の語なら、組の少なさ・珍しさ・片仮名の交じりを紫の理由にしない
        # CN_ODD_REASON_LABEL=0 で前のまま
        # 紫が記号に掛かる所（片仮名の語のあいだの＊）は語の組の話ではないので見ない
        # タブで区切った表の行では、紫の掛かる1つの欄をそれだけで見る（副詞<TAB>主に連用修飾語になる の 副詞 は、
        # 1語だけの行と同じく見出しの語。2026-11-15 うに「49行目が問題ないのに、50や51に紫がつく」）。CN_ODD_REASON_LABEL_CELL=0 で前のまま
        # 打ち違いの戻しで行が自然になると見た紫（常用外の字を戻すと…: らい佑）は、見出しの形でも外さない（直し先を採らなかった
        # だけで打ち違いの見立てはある・2026-12-02 うに: らい佑 は 来週）。CN_ODD_REASON_LABEL_SLIP=0 で前のまま
        if (os.environ.get('CN_ODD_REASON_LABEL') != '0' and (label_line or (done == line and _label_cell(line, a, b)))
                and not (os.environ.get('CN_ODD_REASON_LABEL_SLIP') != '0'
                         and any('打ち違いを戻すと' in t for t in texts))
                and not any(t.pos == '記号' for t in toks if t.start < b and a < t.end)):
            drop.add(key)
            continue
        # R・S・T: 敬語の定型・型番・地名の並び。CN_ODD_REASON_KEIGO / _CODE / _PLACE =0 で前のまま
        if os.environ.get('CN_ODD_REASON_KEIGO') != '0' and _keigo_form(toks, a, b):
            drop.add(key)
            continue
        if os.environ.get('CN_ODD_REASON_CODE') != '0' and any(s0 <= a and b <= e0 for s0, e0 in code_runs(line)):
            drop.add(key)
            continue
        if os.environ.get('CN_ODD_REASON_PLACE') != '0' and _place_name(toks, a, b):
            drop.add(key)
            continue
        # F・G: 直し先を決められず元の語に残した紫で、元の語が辞書の語のまま行が続くなら紫にしない。CN_ODD_REASON_UNDECIDED=0 で前のまま
        if (not reasonless and os.environ.get('CN_ODD_REASON_UNDECIDED') != '0' and _undecided(texts)
                and _plain_dict_span(line, toks, a, b)):
            drop.add(key)
            continue
        # V: 頭の字が同じ漢字2字の名詞が2つ並ぶ並列の複合（産前｜産後・入学前｜入学後 の型）で、紫がその片方に
        # ちょうど掛かり、どちらも辞書の語なら、珍しさ・組の少なさを紫の理由にしない（2026-11-14 補正担当、
        # 未解決タブ34行目の型）。CN_ODD_REASON_PARALLEL=0 で前のまま
        if (not reasonless and os.environ.get('CN_ODD_REASON_PARALLEL') != '0' and _parallel_pair(toks, a, b)):
            drop.add(key)
            continue
        # W: 理由が無いか「辞書で確かめられません」だけの紫が、かなの表記のまま辞書に載る語（いっぽう・ところ）とその後ろの
        # 助詞だけに掛かるなら、かなで書いた正しい語（2026-11-14 未解決タブの正しい文）。CN_ODD_REASON_KANA_ENTRY=0 で前のまま
        if ((reasonless or all(GENERIC in t for t in texts)) and os.environ.get('CN_ODD_REASON_KANA_ENTRY') != '0'
                and _kana_entry_span(toks, a, b)):
            drop.add(key)
            continue
        # W2: 同じ紫で、解析が辞書に無いかなの語（かれら）を切れ端（かれ｜ら）に切った所。行の頭か漢字・片仮名・記号の後ろから
        # 助詞の前までのひらがなの並びが、IME の辞書で身近な漢字の名詞1語（彼ら）の読みなら、かなで書いた正しい語
        # （2026-11-29 補正担当・例文の正しい文）。CN_ODD_REASON_KANA_SPLIT_NOUN=0 で前のまま
        if ((reasonless or all(GENERIC in t for t in texts)) and done == line
                and os.environ.get('CN_ODD_REASON_KANA_SPLIT_NOUN') != '0'
                and _kana_split_noun(line, toks, a, b)):
            drop.add(key)
            continue
        # AE: 「A」と「B」は続けて置けない の紫が、擬態語の形（にょっきり・ぴったり: かな1〜2拍＋っ＋かな＋り）に掛かり、
        # 後ろが漢字（動詞）・と・、 なら、解析が辞書に無い擬態語を切り違えただけ（2026-11-29 補正担当・例文の正しい文
        # 水中からにょっきり突き出ていた）。CN_ODD_REASON_MIMETIC=0 で前のまま
        if (texts and any('は続けて置けない' in t for t in texts)
                and all('は続けて置けない' in t or GENERIC in t or t.startswith('異様だと見たが') for t in texts) and done == line
                and os.environ.get('CN_ODD_REASON_MIMETIC') != '0' and _mimetic_cover(line, a, b)):
            drop.add(key)
            continue
        # AF: 「A」と「B」は続けて置けない の紫が、1字＋の字（のの字・くの字・コの字: 字の形で形を言う言い方）とその前の
        # 助詞だけに掛かるなら、解析が1字を助詞と読んだだけ（2026-11-29 補正担当・例文の正しい文 ノブをのの字に回して）。
        # CN_ODD_REASON_NOJI=0 で前のまま
        if (texts and all('は続けて置けない' in t for t in texts) and done == line
                and os.environ.get('CN_ODD_REASON_NOJI') != '0'
                and any(m.start() - 1 <= a and b <= m.end() for m in _NOJI.finditer(line))):
            drop.add(key)
            continue
        # AG: 「A」と「B」は続けて置けない の紫で、A が かなの名詞＋から（あさから: 解析は古い形容詞 浅から と読む）で、
        # 名詞の所が同梱の表で漢字の語の読み（朝）なら、名詞＋から の読み違い（2026-11-30 補正担当・作った正しい文
        # あさからずっとあたまがいたい）。CN_ODD_REASON_NOUN_KARA=0 で前のまま
        if (texts and all('は続けて置けない' in t for t in texts) and done == line
                and os.environ.get('CN_ODD_REASON_NOUN_KARA') != '0'
                and all(_noun_kara_pair(t) for t in texts)):
            drop.add(key)
            continue
        # X: 「A」と「B」は続けて置けない の紫が、言い切りの動詞 A と、解析が動詞の連用形と見た B（名詞としても同じ表記で
        # 辞書に載る: 決まり・集まり）の2語だけに掛かり、B の後ろが行の終わりか助詞・記号なら、動詞が名詞を修飾する形
        # （後で守る決まり）。解析の品詞の取り違いなので紫にしない（2026-11-14 作った正しい文）。CN_ODD_REASON_VERB_NOUN=0 で前のまま
        if (texts and all('は続けて置けない' in t for t in texts) and os.environ.get('CN_ODD_REASON_VERB_NOUN') != '0'
                and _verb_then_noun(toks, a, b)):
            drop.add(key)
            continue
        # Y: 「感動詞」と「って」は続けて置けない の紫が、感動詞＋って（ば）だけに掛かる所は、呼び掛けを繰り返す話し言葉
        # （作った正しい文: ねえってばー）。CN_ODD_REASON_INTERJ_TTE=0 で前のまま
        if (texts and all('は続けて置けない' in t for t in texts) and os.environ.get('CN_ODD_REASON_INTERJ_TTE') != '0'
                and _interj_tte(toks, a, b)):
            drop.add(key)
            continue
        # Z: 「A」と「B」は続けて置けない の紫が、格の助詞のすぐ後ろで、解析がかなの和語の動詞（よける）を 助詞＋動詞の切れ端
        # （よ｜ける）に切った所に掛かるなら、切れ端をつないだ読みが辞書の動詞（除ける・避ける）。解析の切り違いなので紫にしない
        # （2026-11-14 作った正しい文）。CN_ODD_REASON_KANA_VERB=0 で前のまま
        if (texts and all('は続けて置けない' in t for t in texts) and os.environ.get('CN_ODD_REASON_KANA_VERB') != '0'
                and _split_kana_verb(toks, a, b)):
            drop.add(key)
            continue
        # AD: 隣のキー・つながり・続けて置けない の紫が、身近な名詞＋動詞の連用形の語（右詰め）にちょうど掛かるなら、
        # 名詞＋連用形の複合語（2026-11-16 うに 未解決タブの正しい文）。CN_ODD_REASON_NOUN_RENYO=0 で前のまま
        if (texts and all(t.endswith(KEYSLIP_TAIL) or t == GENERIC or 'は続けて置けない' in t for t in texts)
                and done == line and _noun_renyo(toks, a, b)):
            drop.add(key)
            continue
        # AE: 理由が無いか「辞書で確かめられません」だけの紫が、漢字2字のサ変の名詞（動作を言う語: 打鍵・反証）1つに
        # ちょうど掛かり、表に在る語（ime_reconvert の順位 800 未満）で、隣に打ち違いの跡が無いなら、あまり使わないだけの
        # 正しい語（2026-11-16 うに 未解決タブの正しい文）。既定オン（batch597、CN_ODD_REASON_SAHEN_WORD=0 で前のまま）。前は既定オフだった: 692行で
        # IME の選び違いの珍しいサ変の語（下達・流布）の紫が2行消えた。順位では打鍵・反証と分けられない
        if ((reasonless or all(t == GENERIC for t in texts)) and done == line
                and os.environ.get('CN_ODD_REASON_SAHEN_WORD') != '0' and _sahen_word(toks, a, b)
                # 行にほかの紫が在れば、隣に打ち違いの跡が在る見込み（2026-11-17 batch599: 短い束の 名詞＋は＋名詞 の打ち違い）
                and not any(tuple(y[:2]) != key for y in odd)
                and _plain_dict_span(line, toks, a, b)):
            drop.add(key)
            continue
        # AC: 「A」と「B」は続けて置けない の紫が、漢字だけの辞書の名詞2つにちょうど掛かるなら、名詞をつないだ複合語
        # （2026-11-16 うに 未解決タブの正しい文）。CN_ODD_REASON_NOUN_PAIR=0 で前のまま
        if (texts and all('は続けて置けない' in t for t in texts) and done == line and _noun_pair(toks, a, b)):
            drop.add(key)
            continue
        # AA: 「A」と「B」は続けて置けない の紫が、名詞＋動詞の連用形の漢字で出来た語（様子見）＋する だけに掛かるなら、
        # その名詞はする を付けて使う（2026-11-16 うに: かなで打った正しい文の紫）。CN_ODD_REASON_VERB_TAIL_SURU=0 で前のまま
        if (texts and all('は続けて置けない' in t for t in texts) and done == line and _verb_tail_suru(toks, a, b)):
            drop.add(key)
            continue
        # AG: 弱い理由だけの紫が、ちょうど 辞書の名詞＋数の語（星五つ）に掛かるなら、物と数を並べた数え方
        # （2026-11-22 補正担当、うに 誤判定タブの正しい文）。CN_ODD_REASON_NOUN_COUNT=0 で前のまま
        if (texts and _all_weak(texts) and done == line and len(odd) == 1
                and os.environ.get('CN_ODD_REASON_NOUN_COUNT') != '0' and _noun_count(toks, a, b)):
            drop.add(key)
            continue
        # AH: 弱い理由だけの紫が、表の1語（片仮名を交ぜた書き方を含む）に続く接尾の漢字だけに掛かるなら、1語＋接尾の
        # 複合語（2026-11-22 補正担当、うに 誤判定タブの正しい文）。CN_ODD_REASON_UNIT_SUFFIX=0 で前のまま
        if (texts and _all_weak(texts) and done == line
                and os.environ.get('CN_ODD_REASON_UNIT_SUFFIX') != '0' and _unit_suffix(toks, a, b)):
            drop.add(key)
            continue
        # AI: 理由が無いか「つながりが辞書で確かめられません」だけの紫が、は＋引用の と（＋言う・思う・なる）だけに掛かるなら、言いかけの
        # 文を引いた形（2026-11-22 補正担当、うに 誤判定タブの正しい文）。CN_ODD_REASON_WA_QUOTE=0 で前のまま
        if ((reasonless or all(t == GENERIC for t in texts)) and done == line
                and os.environ.get('CN_ODD_REASON_WA_QUOTE') != '0' and _wa_quote(toks, a, b)):
            drop.add(key)
            continue
        # AJ: 弱い理由だけの紫が、一覧の語（つけおき）を含むのに解析が読めなかったひらがなの語に掛かり、その並びが語に
        # 切り分けられるなら、日常語を解析が知らないだけ（2026-11-23 補正担当、うに 誤判定タブの正しい文・
        # 日常語を珍しい語として扱わない）。CN_ODD_REASON_KANA_LIST_RUN=0 で前のまま
        if ((reasonless or _all_weak(texts)) and done == line
                and os.environ.get('CN_ODD_REASON_KANA_LIST_RUN') != '0' and _kana_list_run(line, toks, a, b)):
            drop.add(key)
            continue
        # AF: 「AとBは続けて置けない」だけの紫が、2つの名詞をつないだ読みが同梱の表の1語の読み（表記違い: 鍵括弧 →
        # かぎかっこ＝カギ括弧・鉤括弧）になる所なら外す（2026-11-17 補正担当、うに: 以前紫の無かった 鍵括弧で閉じる）。
        # CN_ODD_REASON_JOINED_WORD=0 で前のまま
        if (texts and all('は続けて置けない' in t for t in texts) and done == line
                and os.environ.get('CN_ODD_REASON_JOINED_WORD') != '0' and _joined_word(toks, a, b)):
            drop.add(key)
            continue
        # AM: 「続けて置けない」だけの紫が、形容詞の語幹（ガル接続: くすぐった）にちょうど掛かり、すぐ後ろが がる・がり・がっ
        # なら、形容詞＋がる の普通の形（くすぐったがり屋）。解析が動詞＋た と切っただけ（2026-11-28 補正担当）。
        # CN_ODD_REASON_ADJ_GARU=0 で前のまま
        if (_tx and all('は続けて置けない' in t for t in _tx) and done == line
                and os.environ.get('CN_ODD_REASON_ADJ_GARU') != '0' and _adj_garu(line, a, b)):
            drop.add(key)
            continue
        # AN: 「続けて置けない」だけの紫の語の読みの頭が、同梱の表の名詞の読み（ほらふき＝法螺吹き）で、紫の所の漢字が
        # どれもその表記に在るなら、かなと漢字を交ぜて書いた名詞（ほら吹き）。表記に替えた行で語がどれも読めること
        # （2026-11-28 補正担当・例文の正しい文）。CN_ODD_REASON_MIXED_NOUN=0 で前のまま
        if (_tx and all('は続けて置けない' in t for t in _tx) and done == line
                and os.environ.get('CN_ODD_REASON_MIXED_NOUN') != '0' and _mixed_noun(line, toks, a, b)):
            drop.add(key)
            continue
        # AP: 「続けて置けない」だけの紫の所（ですます）が、頭の格の助詞1字（で）と、残りのかな3字以上の辞書の動詞の形
        # （すます）に切り直せるなら、解析が切り違えただけ（なしですます: で＋済ます）。2026-11-28 補正担当。
        # CN_ODD_REASON_PARTICLE_VERB=0 で前のまま
        if (_tx and all('は続けて置けない' in t for t in _tx) and done == line
                and os.environ.get('CN_ODD_REASON_PARTICLE_VERB') != '0' and _particle_then_verb(line, a, b)):
            drop.add(key)
            continue
        # AQ: 「続けて置けない」だけの紫が、名詞＋呼び掛けの よ（終助詞）と、すぐ後ろの代名詞（神よ｜我々）だけに掛かるなら、
        # 呼び掛けの後ろに文が続く普通の形（2026-11-28 補正担当・例文の正しい文）。CN_ODD_REASON_VOCATIVE=0 で前のまま
        if (_tx and all('は続けて置けない' in t for t in _tx) and done == line
                and os.environ.get('CN_ODD_REASON_VOCATIVE') != '0' and _vocative_pronoun(toks, a, b)):
            drop.add(key)
            continue
        # AK: 弱い理由だけの紫が、時の名詞（今・昨日: 副詞可能）か 名詞の の（そんなの）＋代名詞（彼・誰）の2語に
        # ちょうど掛かるなら、時を言う語・話し言葉の題目のすぐ後ろに人を言う語が来た普通の文（今彼の頭には・そんなの誰だって）。
        # 2026-11-28 補正担当。CN_ODD_REASON_TIME_PRONOUN=0 で前のまま
        if (texts and _all_weak(texts) and done == line
                and os.environ.get('CN_ODD_REASON_TIME_PRONOUN') != '0' and _time_pronoun(toks, a, b)):
            drop.add(key)
            continue
        # AB: 理由が無いか「辞書で確かめられません」だけの紫が、動作の名詞＋状態の語の複合語（判定不能）の後ろの語なら紫にしない
        # （2026-11-16 うに: かなで打った正しい文の紫）。CN_ODD_REASON_ACTION_STATUS=0 で前のまま
        if ((reasonless or all(t == GENERIC for t in texts)) and done == line and _action_status(toks, a, b)):
            drop.add(key)
            continue
        if reasonless and os.environ.get('CN_ODD_REASON_SUFFIXED') != '0' and _suffixed_noun(toks, a, b):
            drop.add(key)
            continue
        if reasonless:
            add.append(key)
    if not drop and (not add or os.environ.get('CN_ODD_REASON_TEXT') == '0'):
        return result
    out = dict(result)
    if drop:
        def keep(x):
            return not (len(x) >= 2 and isinstance(x[0], int) and tuple(x[:2]) in drop)
        for k in ('odd_spans', 'unsure_spans'):
            if k in result:
                out[k] = [x for x in result.get(k) or () if keep(x)]
        # 外した紫の中に収まる迷いの印（unsure）も、同じ説明で外す（アプリは両方を紫で描く・2026-11-28 補正担当）。
        # CN_ODD_REASON_DROP_UNSURE_INSIDE=0 で前のまま
        if out.get('unsure_spans') and os.environ.get('CN_ODD_REASON_DROP_UNSURE_INSIDE') != '0':
            out['unsure_spans'] = [x for x in out['unsure_spans']
                                   if not (len(x) >= 2 and any(d0 <= x[0] and x[1] <= d1 for d0, d1 in drop))]
        out['odd_reasons'] = [x for x in reasons if keep(x)]
    if add and os.environ.get('CN_ODD_REASON_TEXT') != '0':
        out['odd_reasons'] = list(out.get('odd_reasons') if 'odd_reasons' in out else reasons) + [
            (a, b, GENERIC) for a, b in add if (a, b) not in drop]
    have = [tuple(x[:2]) for x in out.get('odd_spans') or ()]
    narrowed = [(s0, e0, w) for s0, e0, w in narrowed if not any(x < e0 and s0 < y for x, y in have)]
    if narrowed:
        out['odd_spans'] = sorted(set(have) | {(s0, e0) for s0, e0, _ in narrowed})
        out['odd_reasons'] = list(out.get('odd_reasons') if 'odd_reasons' in out else reasons) + list(narrowed)
    return out


LONE_MARK = '「゛」「゜」の付く字がありません'
KATA_ONE = '片仮名1字が混じっています'


def _wide_slips(toks, a, b):
    """H で行全体の理由の無い紫を外す時、その中の打ち違いの跡がはっきりした語だけは紫に残す: 濁点・半濁点だけの語（゛゜）と、
    解析が読みを付けられない1字（ギ）。どちらも正しい文には立たない（2026-11-17 補正担当: PC では行全体の紫しか無い行で、
    紫が全部外れていた）。珍しい語・かなの1字は見ない（正しい文の紫を戻さない）。CN_ODD_REASON_WIDE_SLIP=0 で前のまま"""
    if os.environ.get('CN_ODD_REASON_WIDE_SLIP') == '0':
        return []
    out = []
    for t in toks:
        if not (a <= t.start and t.end <= b):
            continue
        s = t.surface or ''
        if _lone_mark(t):
            out.append((t.start, t.end, LONE_MARK))
        elif (len(s) == 1 and not getattr(t, 'has_reading', True) and t.pos != '記号'
              and not (s.isascii() or 'ａ' <= s.lower() <= 'ｚ')):
            out.append((t.start, t.end, KATA_ONE if 'ァ' <= s <= 'ヺ' else GENERIC))
    return out


IME_FIELD = 'IME候補に原文があり、復元した読みの接続が異様です'


def _rare_token(t, toks):
    if os.environ.get('CN_ODD_REASON_IME_FIELD_RARE') == '0':
        return False
    try:
        import ime_reconvert as R
        if R._token_rarity(t, toks) < R.DOUBT_MARK:
            return False
        return not _familiar_parts(t.surface, R) and not _name_of_common_chars(t, R)
    except Exception:
        return False


def _name_of_common_chars(t, R):
    """解析が固有名詞（姓など）と読んだ漢字だけの語で、1字ずつがどれも身近な語（上・中）なら、字を並べた書き方
    （上中下）を名前と取り違えただけとみて、珍しい語と数えない（2026-11-17 うに 誤判定: 上中下 に紫）。
    CN_ODD_REASON_IME_FIELD_NAME_CHARS=0 で前のまま"""
    if os.environ.get('CN_ODD_REASON_IME_FIELD_NAME_CHARS') == '0':
        return False
    face = t.surface or ''
    if not str(t.pos_sub or '').startswith('固有名詞') or len(face) < 2 or not _han(face):
        return False
    try:
        import odd_respell as O
        return all(R._rank(c) <= O.COMMON_NEW for c in face)
    except Exception:
        return False


def _familiar_parts(face, R):
    """漢字だけの珍しい語が、解析で身近な部品（接頭＋名詞・名詞＋接尾の形）に分かれるか。部品の一番珍しいものの値で
    読み、どれも身近（odd_respell.COMMON_NEW 以内）なら珍しい語と数えない（2026-11-15 全体評価の方針、未解決タブ
    42・49行目）。語の一覧は作らない。CN_ODD_REASON_IME_FIELD_PARTS=0 で前のまま"""
    if os.environ.get('CN_ODD_REASON_IME_FIELD_PARTS') == '0' or not _han(face) or len(face) < 2:
        return False
    try:
        from morphology import tokenize
        import odd_respell as O
    except Exception:
        return False
    parts = [p for p in tokenize(face)]
    if len(parts) < 2 or ''.join(p.surface for p in parts) != face:
        return False
    return all(_han(p.surface) and R._rank(p.surface) <= O.COMMON_NEW for p in parts)


def _inflected_one(t):
    """1字のかなが、活用する語の活用した形（する の し）か。浮いたかなではない。CN_ODD_REASON_IME_FIELD_INFLECT=0 で前のまま"""
    if os.environ.get('CN_ODD_REASON_IME_FIELD_INFLECT') == '0':
        return False
    base = getattr(t, 'base_form', '') or ''
    return t.pos in ('動詞', '形容詞') and len(base) >= 2 and base != t.surface


def _kata(s):
    return bool(s) and all('ァ' <= c <= 'ヶ' or c == 'ー' for c in s)


def _han(s):
    return bool(s) and all('一' <= c <= '鿿' or c == '々' for c in s)


def _glued_kata(toks):
    """漢字の名詞に前後を挟まれた片仮名の名詞（赤トン下）の位置。名詞が助詞を挟まず続き、つないだ形が辞書に無い時だけ
    （ローマ字・かなの打ち違いが漢字変換の間に片仮名の切れ端として残った形）。CN_ODD_REASON_IME_FIELD_GLUED=0 で見ない"""
    if os.environ.get('CN_ODD_REASON_IME_FIELD_GLUED') == '0':
        return []
    out = []
    for i in range(1, len(toks) - 1):
        p, t, q = toks[i - 1], toks[i], toks[i + 1]
        if not all(x.pos == '名詞' for x in (p, t, q)) or p.end != t.start or t.end != q.start:
            continue
        if not (_kata(t.surface) and _han(p.surface) and _han(q.surface)):
            continue
        # 表の片仮名の語（3字以上）＋漢字1字の接尾（テロップ｜風）は外来語の複合語の書き方
        if _known_loan(t.surface) and len(q.surface) == 1 and str(q.pos_sub or '').startswith('接尾'):
            continue
        try:
            if _dict_entries(p.surface + t.surface + q.surface) or _dict_entries(p.surface + t.surface):
                continue
        except Exception:
            continue
        out.append((p.start, q.end))
    return out


def _known_loan(face):
    """表に在る片仮名の語（3字以上: オンマウス・スクロールバー）。解析が読みを付けられないだけで、疑わしい語ではない
    （2026-11-20 補正担当、うに 誤判定タブの正しい文）。CN_ODD_REASON_IME_FIELD_LOAN=0 で前のまま"""
    if os.environ.get('CN_ODD_REASON_IME_FIELD_LOAN') == '0' or len(face) < 3 or not _kata(face):
        return False
    try:
        import corrector
        import seed_japanese
        kk = corrector._katakana_known_or_compound
        if kk(face):
            return True
        # 身近な片仮名の語2つをつないだ形（オン＋マウス・スクロール＋バー）。表の1語というだけ（シュア・チェン）では見ない
        import ime_reconvert

        def part(x):
            return kk(x) or (seed_japanese.is_unit(x) is True and ime_reconvert._rank(x) <= 530)
        return seed_japanese.is_unit(face) is True and any(
            part(face[:k]) and part(face[k:]) for k in range(2, len(face) - 1))
    except Exception:
        return False


def _listed_in_compound(t, toks):
    """珍しいが表に在る語（行間 618。表に無い 800 の 風位 は別）が、接辞の形の複合語（行間｜幅）の中に在る。
    IME の欄の紫を狭める時に疑わしい語に数えない（2026-11-20 補正担当、PC の 行間幅）。CN_ODD_REASON_IME_FIELD_COMPOUND=0 で前のまま"""
    if os.environ.get('CN_ODD_REASON_IME_FIELD_COMPOUND') == '0':
        return False
    try:
        import ime_reconvert as R
        if R._token_rarity(t, toks) >= 800:
            return False
    except Exception:
        return False
    return _affix_compound(toks, t.start, t.end)


def _lone_mark(t):
    """濁点・半濁点だけの語（゛・゜）。文の中に濁点だけが立つのは、かな入力で ゛ の1打が前の字に付かなかった跡なので、
    IME の欄の紫を狭めても残す（2026-11-17 補正担当・未解決タブ、PC では行の紫が全部外れていた）。
    CN_ODD_REASON_IME_FIELD_MARK=0 で前のまま"""
    if os.environ.get('CN_ODD_REASON_IME_FIELD_MARK') == '0':
        return False
    s = t.surface or ''
    return bool(s) and all(c in '゛゜\u3099\u309aﾞﾟ' for c in s)


def _nominalizer(t):
    """名詞の非自立の1字（出てくる｜の｜は の の）は、前の句を名詞にする語で、崩れた切れ端ではない
    （2026-11-17 うに 誤判定）。CN_ODD_REASON_IME_FIELD_NO=0 で前のまま"""
    return (os.environ.get('CN_ODD_REASON_IME_FIELD_NO') != '0' and t.pos == '名詞'
            and str(t.pos_sub or '').startswith('非自立'))


def narrow_ime_field(line, result):
    """下の _narrow_ime_field_core の前に、連語の格助詞＋を の「続けて置けない」の理由（K）を外す。その理由が
    IME の欄の紫の中の小さな紫として残ると、欄が狭まっても紫が広く残る（PC: 育ちについてを… の行の後ろ全部）。
    CN_ODD_REASON_RENGO_CASE=0 で前のまま"""
    if (os.environ.get('CN_ODD_REASON_RENGO_CASE') != '0' and isinstance(result, dict)
            and (result.get('corrected') or line) == line and result.get('odd_reasons')):
        try:
            from morphology import tokenize
            toks = list(tokenize(line))
            gone = {(r[0], r[1]) for r in result.get('odd_reasons') or ()
                    if len(r) >= 3 and isinstance(r[2], str) and 'は続けて置けない' in r[2] and _rengo_case(toks, r[0], r[1])}
            # B1 も同じ: IME の欄の紫の中の、接辞の形の複合語に掛かる弱い理由（行間｜幅）は小さな紫として残さない
            # （2026-11-20 PC: 雲では外れた 行間幅 が、IME の欄の紫に包まれて fill で外れず残った）
            if os.environ.get('CN_ODD_REASON_AFFIX_COMPOUND') != '0':
                gone |= {(r[0], r[1]) for r in result.get('odd_reasons') or ()
                         if len(r) >= 3 and isinstance(r[2], str)
                         and (r[2] == GENERIC or 'は続けて置けない' in r[2] or '異様だと見たが' in r[2])
                         and not any(len(y) >= 3 and (y[0], y[1]) == (r[0], r[1]) and y[2] != r[2]
                                     and not (y[2] == GENERIC or 'は続けて置けない' in y[2] or '異様だと見たが' in y[2])
                                     for y in result.get('odd_reasons') or ())
                         and _affix_compound(toks, r[0], r[1])}
        except Exception:
            gone = set()
        if gone:
            result = dict(result)
            result['odd_reasons'] = [r for r in result['odd_reasons'] if not (len(r) >= 2 and (r[0], r[1]) in gone)]
            result['odd_spans'] = [x for x in result.get('odd_spans') or () if (x[0], x[1]) not in gone]
    return _narrow_ime_field_core(line, result)


def _narrow_ime_field_core(line, result):
    """I: 「IME候補に原文があり、復元した読みの接続が異様です」だけの紫が、書き換えの無い行の中身全部に掛かる時は、
    行の中の疑わしい語（解析が読みを付けられない語・助詞でも助動詞でもない1字のかな）だけに狭める。無ければ外す。
    この理由は「今の形が IME の候補に在る」（今の形を支える）と「読みを戻すと接続が異様」（疑う）が同居していて、
    行全体を1つの紫にする根拠としては足りない（2026-11-15 全体評価の方針、未解決タブ41・42行目）。CN_ODD_REASON_IME_FIELD=0 で前のまま"""
    if os.environ.get('CN_ODD_REASON_IME_FIELD') == '0' or not isinstance(result, dict):
        return result
    if (result.get('corrected') or line) != line or not result.get('odd_spans'):
        return result
    reasons = [r for r in result.get('odd_reasons') or () if len(r) >= 3]
    from morphology import tokenize
    toks = list(tokenize(line))
    change = {}
    kept = {}
    for x in result['odd_spans']:
        a, b = x[0], x[1]
        texts = [r[2] for r in reasons if r[0] < b and a < r[1]]
        inner = []
        if (texts and not all(t == IME_FIELD for t in texts) and os.environ.get('CN_ODD_REASON_IME_FIELD_MIXED') != '0'
                and any(r[2] == IME_FIELD and (r[0], r[1]) == (a, b) for r in reasons)):
            # 行ぜんたいの IME の欄の紫の中に、ほかの理由の小さな紫も在る（長い行で起きやすい）。ほかの理由はその所だけに
            # 残し、IME の欄の紫は同じように狭める（2026-11-16 うに: 句点のない長い文の全体に紫）。
            # CN_ODD_REASON_IME_FIELD_MIXED=0 で前のまま（ほかの理由が在れば狭めない）
            inner = [r for r in reasons if r[2] != IME_FIELD and a <= r[0] and r[1] <= b and (r[0], r[1]) != (a, b)]
            if len(inner) != len([r for r in reasons if r[2] != IME_FIELD and r[0] < b and a < r[1]]):
                continue
        elif not texts or not all(t == IME_FIELD for t in texts):
            continue
        part_only = False
        if not _wide_weak(line, toks, a, b):
            # 行の一部だけの IME の欄の紫も、中に疑わしい語が1つも無ければ外す（疑わしい語が在れば今のまま）
            # （2026-11-17 うに 誤判定: 上中下 に紫）。CN_ODD_REASON_IME_FIELD_PART=0 で前のまま
            if inner or os.environ.get('CN_ODD_REASON_IME_FIELD_PART') == '0':
                continue
            part_only = True
        bad = [t for t in toks if a <= t.start and t.end <= b and (_lone_mark(t) or t.pos != '記号' and (
            (not getattr(t, 'has_reading', True) and not any(c.isascii() or 'ａ' <= c.lower() <= 'ｚ' for c in t.surface)
             and not _known_loan(t.surface))
            or (len(t.surface) == 1 and 'ぁ' <= t.surface <= 'ゖ' and t.pos not in ('助詞', '助動詞')
                and not _inflected_one(t) and not _nominalizer(t))
            # 珍しい語（風位）も疑わしい語（ime_reconvert の紫の門 DOUBT_MARK 以上。2026-11-15 PC の release_check:
            # 添付の風位目 の紫を外して誤字の印を失った）
            or (_rare_token(t, toks) and not _known_loan(t.surface) and not _listed_in_compound(t, toks))))]
        got = [(t.start, t.end) for t in bad]
        if part_only and (got or any(g0 < b and a < g1 for g0, g1 in _glued_kata(toks))):
            continue
        # 片仮名の切れ端を挟んだ名詞の並び（赤トン下）は1つの紫にまとめる（2026-11-15 雲の束 two_same_word-17 で全部の紫を外した）
        for g0, g1 in _glued_kata(toks):
            if a <= g0 and g1 <= b:
                got = [x for x in got if not (g0 <= x[0] and x[1] <= g1)] + [(g0, g1)]
        for r in inner:
            if not any(x[0] <= r[0] and r[1] <= x[1] for x in got):
                got.append((r[0], r[1]))
        if inner:
            kept[(a, b)] = inner
            merged = []
            for x in sorted(set(got)):
                if merged and x[0] < merged[-1][1]:        # 重なる紫は1つにまとめる（理由はそれぞれの所のまま）
                    merged[-1] = (merged[-1][0], max(merged[-1][1], x[1]))
                else:
                    merged.append(tuple(x))
            got = merged
        change[(a, b)] = sorted(set(got))
    if not change:
        return result
    out = dict(result)
    spans, rs = [], []
    for x in result['odd_spans']:
        k = (x[0], x[1])
        if k in change:
            spans += [tuple(v) for v in change[k]]
        else:
            spans.append(x)
    for r in result.get('odd_reasons') or ():
        k = (r[0], r[1]) if len(r) >= 2 else None
        if k in change:
            inside = [(x[0], x[1]) for x in kept.get(k, ())]
            rs += [(s0, e0, IME_FIELD) for s0, e0 in change[k]
                   if not any(s0 <= i0 and i1 <= e0 for i0, i1 in inside)]
        elif any(r in kept.get(kk, ()) for kk in change):
            rs.append(r)
        elif not any(r[0] < kb and ka < r[1] for ka, kb in change):
            rs.append(r)
    out['odd_spans'] = spans
    out['odd_reasons'] = rs
    return out


FILLER_ONE = '文の途中に1字が混じっています'


def drop_filler_in_word(line, result):
    """J: 「文の途中に1字が混じっています」だけの紫で、解析がかなの1字をフィラー・感動詞に読んだ所（まど の ま・
    つくえ の え）が、かなの並びを読みの格子で切ると2字以上の語の中に入るなら、解析の切り違い。紫にしない
    （2026-11-15 全体評価、かなで打った正しい文の紫）。書き換えの無い行だけ。CN_ODD_REASON_FILLER_WORD=0 で前のまま"""
    if os.environ.get('CN_ODD_REASON_FILLER_WORD') == '0' or not isinstance(result, dict):
        return result
    # 直しの有る行も、直しの所に掛からない紫なら見る（紫は元の行の位置。2026-11-30 補正担当・作った正しい文の
    # まど｜を 閉め）。CN_ODD_REASON_FILLER_WORD_FIXED=0 で前のまま
    done = result.get('corrected') or line
    if not result.get('odd_spans'):
        return result
    if done != line and (os.environ.get('CN_ODD_REASON_FILLER_WORD_FIXED') == '0'
                         or os.environ.get('CN_ODD_LINE_COORDS') == '0'):
        return result
    import re
    from morphology import tokenize
    try:
        import reading_lattice as L
    except Exception:
        return result
    changed = []
    if done != line:
        import difflib
        changed = [(o[1], max(o[2], o[1] + 1)) for o in difflib.SequenceMatcher(None, line, done, autojunk=False).get_opcodes()
                   if o[0] != 'equal']
    reasons = [r for r in result.get('odd_reasons') or () if len(r) >= 3]
    toks = list(tokenize(line))
    drop = set()
    for x in result['odd_spans']:
        a, b = x[0], x[1]
        if any(c0 < b + 1 and a - 1 < c1 for c0, c1 in changed):
            continue
        texts = [r[2] for r in reasons if r[0] < b and a < r[1]]
        if not texts or not all(t == FILLER_ONE for t in texts):
            continue
        ones = [t for t in toks if a <= t.start < b and len(t.surface) == 1 and t.pos in ('フィラー', '感動詞')]
        if not ones:
            continue
        ok = True
        for t in ones:
            m = next((m for m in re.finditer('[ぁ-ゖー]+', line) if m.start() <= t.start < m.end()), None)
            if m is None:
                ok = False
                break
            at, inside = m.start(), False
            for w in L.best(m.group()).words:
                n = len(w[1])
                if at <= t.start < at + n and n >= 2 and not w[2].startswith(('未知', '助詞', '助動詞', '感動', 'フィラ')):
                    inside = True
                at += n
            if not inside:
                ok = False
                break
        if ok:
            drop.add((a, b))
    if not drop:
        return result
    out = dict(result)
    out['odd_spans'] = [x for x in result['odd_spans'] if (x[0], x[1]) not in drop]
    out['odd_reasons'] = [r for r in result.get('odd_reasons') or () if not (len(r) >= 2 and (r[0], r[1]) in drop)]
    if 'unsure_spans' in result:
        out['unsure_spans'] = [x for x in result.get('unsure_spans') or () if (x[0], x[1]) not in drop]
    return out


_VOICED = {'か': 'が', 'き': 'ぎ', 'く': 'ぐ', 'け': 'げ', 'こ': 'ご', 'さ': 'ざ', 'し': 'じ', 'す': 'ず', 'せ': 'ぜ',
           'そ': 'ぞ', 'た': 'だ', 'ち': 'ぢ', 'つ': 'づ', 'て': 'で', 'と': 'ど', 'は': 'ばぱ', 'ひ': 'びぴ',
           'ふ': 'ぶぷ', 'へ': 'べぺ', 'ほ': 'ぼぽ'}


@functools.lru_cache(maxsize=1)
def _count_parts():
    """紫を外す側の数の言い方の部品: (数の読み, 助数詞の読み)。数は2拍以上（1拍の に・く・し は助詞や打ち違いと紛れる）に
    百・千・万と促音の形（いっ・ろっ・はっ・じゅっ）も、助数詞は連濁の形（ふん→ぷん・ほん→ぼん）も入れる。"""
    from correction_entry import _count_readings
    nums, counters = _count_readings()
    nums = set(nums) | {'ひゃく', 'せん', 'まん'}
    for n in list(nums):
        if n.endswith(('ち', 'く')) and len(n) >= 2:
            nums.add(n[:-1] + 'っ')
        if n.endswith('じゅう'):
            nums.add(n[:-3] + 'じゅっ')
            nums.add(n[:-3] + 'じっ')
    for h in ('さん', 'ろっ', 'はっ'):
        nums.add(h + 'びゃく' if h == 'さん' else h + 'ぴゃく')
    nums.add('さんぜん')
    more = set(counters)
    for c in counters:
        for v in _VOICED.get(c[:1], ''):
            more.add(v + c[1:])
    return nums, more


_ONE_MORA_NUMS = frozenset('にしごくよ')


def _count_spans(line):
    """行の中の かなの数の言い方（数の読みを1つ以上＋助数詞の読み）の所 [(a, b)]。"""
    try:
        nums, counters = _count_parts()
    except Exception:
        return []
    if not counters:
        return []
    out = []
    n = len(line)
    i = 0
    while i < n:
        best = None
        j = i
        # 数の読みを続けて取る（にじゅう｜ご・さん｜びゃく）
        while True:
            step = max((k for k in range(1, 6) if j + k <= n and line[j:j + k] in nums), default=0)
            if not step and j == i and line[j:j + 1] in _ONE_MORA_NUMS and (i == 0 or line[i - 1] in '、。 　'):
                # 1拍の数（ご・よ）は行頭か句読点の後で、2字以上の助数詞が続く時だけ（ごふん・よにん）
                j += 1
                for k in range(2, 6):
                    if j + k <= n and line[j:j + k] in counters:
                        best = (i, j + k)
                break
            if not step:
                break
            j += step
            for k in range(1, 6):
                if j + k <= n and line[j:j + k] in counters:
                    best = (i, j + k)
        if best and not _other_word(line[best[0]:best[1]]) and (
                i == 0 or line[i - 1] in 'のでにはがをともへや、。 　' or not ('ぁ' <= line[i - 1] <= 'ゖ' or '一' <= line[i - 1] <= '鿿')):
            out.append(best)
            i = best[1]
        else:
            i += 1
    return out


def _other_word(run):
    """run が数の言い方でない語の読みでもあるか（ごはん=ご飯・しか=鹿: 表で数の漢字で始まらない語がある）。"""
    try:
        import corrector
        corrector._table_readings_for_surface('')
        faces = [w for _c, w in (corrector._TABLE_SURFACES or {}).get(run) or ()]
    except Exception:
        return True
    try:
        from ime_reconvert import _freq
        wf = _freq() or {}
    except Exception:
        wf = {}
    # 稀な語（胡粉=ごふん、wordfreq が COUNT_OTHER_RARE より大きい）は数の言い方を退けない
    return any(f[:1] not in '一二三四五六七八九十百千万〇' and not (wf.get(f) or 0) > COUNT_OTHER_RARE for f in faces)


COUNT_OTHER_RARE = 650


def drop_count_expression(line, result):
    """K: 紫が かなで書いた数の言い方（直した所に掛からない所）（しちじ・ごふん・ひゃくえん・いっかげつ: 数の読み＋助数詞の
    読み）と、その後ろの助詞・接尾の2字までの中だけなら、解析が数をかなの語に切り違えただけ。紫にしない
    （2026-11-30 補正担当・作った正しい文）。CN_ODD_REASON_COUNT=0 で前のまま"""
    if os.environ.get('CN_ODD_REASON_COUNT') == '0' or not isinstance(result, dict):
        return result
    if not result.get('odd_spans'):
        return result
    spans = _count_spans(line)
    if not spans:
        return result
    done = result.get('corrected') or line
    if done != line:
        # 直した所に掛かる数の言い方は見ない（紫は元の行の位置）
        import difflib
        ops = [o for o in difflib.SequenceMatcher(None, line, done, autojunk=False).get_opcodes() if o[0] != 'equal']
        spans = [(s0, e0) for s0, e0 in spans if not any(o[1] < e0 + 2 and s0 < max(o[2], o[1] + 1) for o in ops)]
    drop = set()
    for x in result['odd_spans']:
        a, b = x[0], x[1]
        if any(s <= a and b <= e + 2 and a < e for s, e in spans):
            drop.add((a, b))
    if not drop:
        return result
    out = dict(result)
    out['odd_spans'] = [x for x in result['odd_spans'] if (x[0], x[1]) not in drop]
    out['odd_reasons'] = [r for r in result.get('odd_reasons') or () if not (len(r) >= 2 and (r[0], r[1]) in drop)]
    if 'unsure_spans' in result:
        out['unsure_spans'] = [x for x in result.get('unsure_spans') or () if (x[0], x[1]) not in drop]
    return out


def drop_word_segment_run(line, result):
    """L: 紫が、直していないひらがなの並び（句読点・漢字・片仮名で区切った所）の中だけにあり、その並びが よく使う漢字
    だけの語の読みと語の間の助詞だけで切り切れる（せんしゅう｜の｜にちようび｜は）なら、かなだけで打った正しい語の
    並びで、解析の切り方（せんし｜ゅう…）が崩れただけ。紫にしない（2026-11-30 補正担当・作った正しい文）。
    CN_ODD_REASON_WORD_SEG=0 で前のまま"""
    if os.environ.get('CN_ODD_REASON_WORD_SEG') == '0' or not isinstance(result, dict):
        return result
    if not result.get('odd_spans'):
        return result
    done = result.get('corrected') or line
    import re
    from correction_entry import _common_word_segments
    ops = []
    if done != line:
        import difflib
        ops = [o for o in difflib.SequenceMatcher(None, line, done, autojunk=False).get_opcodes() if o[0] != 'equal']
    runs = [m.span() for m in re.finditer('[ぁ-ゖ]+', line)]
    drop = set()
    for x in result['odd_spans']:
        a, b = x[0], x[1]
        # 紫の端の句読点・空白（、さいき）は並びの外として見る（CN_ODD_REASON_WORD_SEG_EDGE=0 で前のまま）
        a2, b2 = a, b
        if os.environ.get('CN_ODD_REASON_WORD_SEG_EDGE') != '0':
            while a2 < b2 and line[a2] in _LINE_EDGE:
                a2 += 1
            while b2 > a2 and line[b2 - 1] in _LINE_EDGE:
                b2 -= 1
        run = next(((s0, e0) for s0, e0 in runs if s0 <= a2 and b2 <= e0), None)
        if run is None or a2 >= b2 or any(o[1] < run[1] and run[0] < max(o[2], o[1] + 1) for o in ops):
            continue
        # 語1つの並び（さいきん）は3字以上の時だけ（2字の語は打ち違いの切れ端と紛れる）
        one = 1 if (run[1] - run[0] >= 3 and os.environ.get('CN_ODD_REASON_WORD_SEG_ONE') != '0') else 2
        if _common_word_segments(line[run[0]:run[1]], one):
            drop.add((a, b))
    if not drop:
        return result
    out = dict(result)
    out['odd_spans'] = [x for x in result['odd_spans'] if (x[0], x[1]) not in drop]
    out['odd_reasons'] = [r for r in result.get('odd_reasons') or () if not (len(r) >= 2 and (r[0], r[1]) in drop)]
    if 'unsure_spans' in result:
        out['unsure_spans'] = [x for x in result.get('unsure_spans') or () if (x[0], x[1]) not in drop]
    return out


_LINE_EDGE = ' \t\u3000、。，．,.！？!?'


def _compound_line(line):
    """行が、身近な語だけをつないだ名詞の複合語1つだけで出来ているか（前後に何も無い行）。漢字・片仮名だけの行で、
    解析の語がどれも名詞で、どれも身近な語（ime_reconvert の表で odd_respell.COMMON_NEW 以内）。1字の漢字も
    それ自体が身近な語なら部品として認める。返すのは語の所 (a, b)、当たらなければ None。"""
    a, b = 0, len(line)
    while a < b and line[a] in _LINE_EDGE:
        a += 1
    while b > a and line[b - 1] in _LINE_EDGE:
        b -= 1
    body = line[a:b]
    if len(body) < 2 or not all(_han(c) or _kata(c) or c == 'ー' for c in body):
        return None
    try:
        from morphology import tokenize
        import ime_reconvert as R
        import odd_respell as O
    except Exception:
        return None
    toks = [t for t in tokenize(body)]
    if not toks or ''.join(t.surface for t in toks) != body:
        return None
    for t in toks:
        if t.pos != '名詞' or R._rank(t.surface) > O.COMMON_NEW:
            return None
    return a, b


def drop_compound_line(line, result):
    """前後に何も無い行が、身近な語をつないだ名詞の複合語1つだけなら、その語への紫を外す（2026-11-15 全体評価の
    方針: 前後の無い行では語を疑う根拠が語そのものにしか無く、部品がどれも身近な語なら根拠は弱い）。部品に
    珍しい語が在る行・かなの交じる行は今のまま。直しの入った行は見ない。CN_ODD_REASON_COMPOUND_LINE=0 で前のまま。"""
    if os.environ.get('CN_ODD_REASON_COMPOUND_LINE') == '0' or not isinstance(result, dict):
        return result
    if (result.get('corrected') or line) != line or not result.get('odd_spans'):
        return result
    where = _compound_line(line)
    if where is None:
        return result
    a, b = where
    drop = {tuple(x[:2]) for x in result.get('odd_spans') or () if a <= x[0] and x[1] <= b}
    if os.environ.get('CN_ODD_REASON_COMPOUND_STRONG') != '0':
        # 珍しさ・組の少なさではない、字の並びの形そのものの見立ての紫（片仮名の語のあいだの 化 は並べる か）は残す。
        # 行は文の途中で切れることがあり（うに 2026-11-17）、前後が無いことは形の見立てを打ち消さない。
        # CN_ODD_REASON_COMPOUND_STRONG=0 で前のまま
        why = {}
        for r in result.get('odd_reasons') or ():
            if len(r) >= 3 and isinstance(r[2], str):
                why.setdefault(tuple(r[:2]), []).append(r[2])
        drop = {k for k in drop if not any(any(m in t for m in _SHAPE_REASON) for t in why.get(k, ()))}
    if not drop:
        return result
    out = dict(result)
    out['odd_spans'] = [x for x in result.get('odd_spans') or () if tuple(x[:2]) not in drop]
    if 'odd_reasons' in result:
        out['odd_reasons'] = [x for x in result.get('odd_reasons') or () if tuple(x[:2]) not in drop]
    if 'unsure_spans' in result:
        out['unsure_spans'] = [x for x in result.get('unsure_spans') or () if tuple(x[:2]) not in drop]
    return out


def correct_line(line, *args, **kwargs):
    result = _orig['correct_line'](line, *args, **kwargs)
    try:
        result = fill(line, result)
    except Exception:
        return result
    try:
        result = narrow_ime_field(line, result)
    except Exception:
        return result
    try:
        result = drop_filler_in_word(line, result)
    except Exception:
        return result
    try:
        result = drop_count_expression(line, result)
    except Exception:
        pass
    try:
        result = drop_word_segment_run(line, result)
    except Exception:
        pass
    try:
        return drop_compound_line(line, result)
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


def _interj_tte(toks, a, b):
    inside = [t for t in toks if t.start < b and a < t.end and t.surface not in ('ー', '〜', '～')]
    if len(inside) < 2 or inside[0].pos != '感動詞' or inside[0].start != a:
        return False
    if inside[1].surface != 'って' or inside[1].start != inside[0].end:
        return False
    return all(t.surface == 'ば' and t.pos == '助詞' for t in inside[2:])


def _verb_then_noun(toks, a, b):
    inside = [t for t in toks if t.start < b and a < t.end]
    if len(inside) != 2:
        return False
    v, n = inside
    if not (v.start == a and n.end == b and v.end == n.start):
        return False
    if v.pos != '動詞' or not str(getattr(v, 'infl_form', '') or '').startswith('基本形'):
        return False
    if n.pos != '動詞' or not str(getattr(n, 'infl_form', '') or '').startswith('連用') or not any(_kanji(c) for c in n.surface):
        return False
    after = [t for t in toks if t.start >= n.end]
    if after and after[0].pos not in ('助詞', '記号', '助動詞'):
        return False
    try:
        import reading_lattice as lat
        lat.load()
        rd = ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in (n.reading or ''))
        return any(f == n.surface and p == '名詞' for f, _l, _r, _c, p in lat._table.get(rd, ()))
    except Exception:
        return False


def _kana_entry_span(toks, a, b):
    """紫の所の語が、ひらがなの表記のまま辞書に載る3字以上の語1つと、その後ろの助詞だけか（記号・゛ を含む所は見ない）。"""
    inside = [t for t in toks if t.start < b and a < t.end]
    words = [t for t in inside if t.pos != '助詞']
    if len(words) != 1:
        return False
    w = words[0]
    if w.pos not in ('名詞', '接続詞', '副詞'):
        return False                     # 活用する語（はれる）は打ち違いとも読めるので見ない
    if len(w.surface) < 3 or not all('ぁ' <= c <= 'ゖ' or c == 'ー' for c in w.surface):
        return False
    if inside and inside[0] is not w:
        return False
    try:
        import reading_lattice as lat
        lat.load()
        return any(f == w.surface and p == w.pos for f, _l, _r, _c, p in lat._table.get(w.surface, ()))
    except Exception:
        return False


_NOJI = __import__('re').compile('(?<=[をにがはでとも、])[ぁ-ゖァ-ヶA-Za-zＡ-Ｚａ-ｚ]の字')
_PAIR_TEXT = __import__('re').compile('「([^「」]+)」と「([^「」]+)」は続けて置けない')


def _noun_kara_pair(text):
    """理由の文の A が ひらがなの名詞の読み（2字以上・表で漢字の語）＋から か。"""
    m = _PAIR_TEXT.search(text)
    if not m:
        return False
    left = m.group(1)
    if not left.endswith('から') or len(left) < 4 or not all('ぁ' <= c <= 'ゖ' for c in left):
        return False
    try:
        import corrector
        corrector._table_readings_for_surface('')
        faces = (corrector._TABLE_SURFACES or {}).get(left[:-2]) or ()
        return any(any(corrector.is_kanji(c) for c in w) for _c, w in faces)
    except Exception:
        return False


_MIMETIC = __import__('re').compile('([ぁ-ゖ][ゃゅょ]?)っ([ぁ-ゖ])り(?=[一-鿿と、])')


def _mimetic_cover(line, a, b):
    """line[a:b] が擬態語の形（にょっきり）に掛かり、紫の中の、形より前にかなが無いか"""
    for m in _MIMETIC.finditer(line):
        if m.start() < b and a < m.end() and m.group(1)[0] not in 'ゃゅょっ':
            # 紫の頭が形の中か、形の前は漢字・片仮名だけ（後ろの動詞の送り仮名 突き｜出 は数えない）
            rest = [c for k, c in enumerate(line[a:b], a) if k < m.start() and 'ぁ' <= c <= 'ゖ']
            if not rest:
                return True
    # 繰り返しの擬音語（ざあざあ・ぐつぐつ・ぎゅうぎゅう: かな2〜3字の同じ並びが2度）の後ろが漢字（動詞）・と・、
    # でも同じ（2026-11-30 補正担当・例文の正しい文 外はざあざあ降りの雨）。CN_ODD_REASON_REDUP=0 で前のまま
    if __import__('os').environ.get('CN_ODD_REASON_REDUP') != '0':
        for m in _REDUP.finditer(line):
            unit = m.group(1)
            if (m.start() < b and a < m.end() and unit[0] not in 'ゃゅょっぁぃぅぇぉ'
                    and len(set(unit)) > 1
                    and not any(k < m.start() and 'ぁ' <= c <= 'ゖ' for k, c in enumerate(line[a:b], a))):
                return True
    return False


_REDUP = __import__('re').compile('([ぁ-ゖ][ゃゅょ]?[ぁ-ゖー])\\1(?=[一-鿿と、])')


def _kana_split_noun(line, toks, a, b):
    """W2: 紫 [a, b) が、ひらがなの並び S（行の頭か ひらがな以外の字の後ろから始まり、2つ以上の語に切られ、すぐ後ろが
    助詞）と、その助詞の中に収まり、S の読みに IME の辞書で身近な（KANA_SPLIT_RANK 以下）漢字の名詞が在り、その表記を
    解析が名詞1語と読むか。"""
    k = [i for i, t in enumerate(toks) if t.start < b and a < t.end]
    if not k:
        return False
    i = k[0]
    while i > 0 and toks[i - 1].end == toks[i].start and _all_kana(toks[i - 1].surface) and toks[i - 1].pos != '助詞':
        i -= 1
    st = toks[i].start
    if st > 0 and 'ぁ' <= line[st - 1] <= 'ゖ':
        return False
    j = i
    while j < len(toks) and toks[j].pos != '助詞' and _all_kana(toks[j].surface) and (j == i or toks[j - 1].end == toks[j].start):
        j += 1
    if j - i < 2 or j >= len(toks) or toks[j].pos != '助詞' or toks[j].start != toks[j - 1].end:
        return False
    en = toks[j - 1].end
    if not (st <= a and b <= toks[j].end):
        return False
    S = line[st:en]
    if len(S) < 3:
        return False
    try:
        import reading_lattice as lat
        import ime_reconvert as R
        from morphology import tokenize
        lat.load()
        for f, _l, _r, _c, p in lat._table.get(S, ()):
            if p != '名詞' or not any('一' <= c <= '鿿' for c in f) or R._rank(f) > KANA_SPLIT_RANK:
                continue
            ft = list(tokenize(f))
            if len(ft) == 1 and ft[0].pos == '名詞':
                return True
    except Exception:
        return False
    return False


KANA_SPLIT_RANK = 530


_CASE = ('を', 'に', 'が', 'で', 'と', 'へ', 'も')


def _all_kana(s):
    return bool(s) and all('ぁ' <= c <= 'ゖ' for c in s)


def _vocative_pronoun(toks, a, b):
    """AQ: [a, b) がちょうど 名詞＋よ（終助詞）＋代名詞。"""
    inside = [t for t in toks if t.start < b and a < t.end]
    if len(inside) != 3 or inside[0].start != a or inside[-1].end != b:
        return False
    n, y, p = inside
    return (n.pos == '名詞' and y.surface == 'よ' and y.pos == '助詞' and p.pos == '名詞'
            and (p.pos_sub or '').startswith('代名詞') and n.end == y.start and y.end == p.start)


def _particle_then_verb(line, a, b):
    """AP: line[a:b] が 格の助詞1字＋かな3字以上の辞書の動詞の形 で、前が名詞か語の終わりの かな・漢字。"""
    seg = line[a:b]
    if len(seg) < 4 or seg[0] not in 'でにとをが' or not all('ぁ' <= c <= 'ゖ' for c in seg):
        return False
    if a == 0:
        return False
    try:
        from morphology import dictionary_inflections
        return any(str(r[0]).startswith('動詞') for r in dictionary_inflections(seg[1:]) or ())
    except Exception:
        return False


def _yagaru_regions(line, toks):
    """AO: 動詞の連用形＋やがる の活用の形が在る所 [(始め, 終わり)]（前の語の頭から、後ろの て・た まで）。"""
    out = []
    try:
        from morphology import dictionary_inflections
    except Exception:
        return out
    import re
    for m in re.finditer('やが(?:っ[てた]|る|れ|り|ら[なね])', line):
        p = m.start()
        prev = [t for t in toks if t.end == p]
        if not prev:
            continue
        w = prev[0].surface
        ok = w == 'し' or any(str(r[0]).startswith('動詞') and (str(r[1]).startswith('連用') or
                                (str(r[1]) == '未然形' and w[-1:] in 'えけげせぜてでねべぺめれ'))
                              for r in dictionary_inflections(w) or ())
        if ok:
            out.append((prev[0].start, m.end()))
    return out


def _mixed_noun(line, toks, a, b):
    """AN: [a, b) の語の読みの頭が表の名詞の読みで、[a, b) の漢字がどれもその表記に在り、残りがかなのまま続く。"""
    inside = [t for t in toks if t.start < b and a < t.end]
    if not inside or inside[0].start != a or inside[-1].end != b:
        return False
    X = line[a:b]
    kan = [c for c in X if '一' <= c <= '鿿']
    if not kan or all('一' <= c <= '鿿' for c in X):
        return False
    R = ''.join((t.reading or t.surface) for t in inside)
    try:
        import reading_lattice as lat
        lat.load()
        from morphology import tokenize
    except Exception:
        return False
    for k in range(len(R), 3, -1):
        rest = R[k:]
        if rest and not X.endswith(rest):
            continue
        for face, _l, _r, _c, p in lat._table.get(R[:k], ()):
            if p != '名詞' or face == X[:len(X) - len(rest)] or not all(c in face for c in kan):
                continue
            new = line[:a] + face + rest + line[b:]
            nb = a + len(face) + len(rest)
            got = [t for t in tokenize(new) if t.start < nb and a < t.end]
            if (got and all(getattr(t, 'has_reading', True) for t in got)
                    and any(t.start == a and t.end == a + len(face) and t.pos == '名詞' for t in got)):
                return True
    return False


def _adj_garu(line, a, b):
    """AM: line[a:b] が形容詞のガル接続の形で、後ろが がる・がり・がっ・がら。"""
    if not line.startswith(('がる', 'がり', 'がっ', 'がら', 'がれ'), b):
        return False
    try:
        from morphology import dictionary_inflections
        return any(str(r[0]).startswith('形容詞') and r[1] == 'ガル接続' for r in dictionary_inflections(line[a:b]) or ())
    except Exception:
        return False


def _kana_word_before_predicate(line, a, b):
    """AR: [a, b) を含むひらがなの並びの頭から、3字以上の辞書の語の読み（表に漢字の表記の在る語）が [a, b) を覆い、
    その語の終わりが助詞・句点・行頭の後ろから始まり、すぐ後ろが形容詞か動詞の語の頭か。"""
    try:
        import ime_reconvert
        from morphology import tokenize
    except Exception:
        return False

    def hira(c):
        return 'ぁ' <= c <= 'ゖ'
    if not all(hira(c) for c in line[a:b]):
        return False
    try:
        toks = list(tokenize(line))
    except Exception:
        return False
    starts = {t.start: t for t in toks}
    ends = {t.end: t for t in toks}
    hi = b
    while hi < len(line) and hira(line[hi]):
        hi += 1
    lo = a
    while True:
        # 語の頭は、行頭か、助詞・記号のすぐ後ろ
        if lo == 0 or (lo in ends and ends[lo].pos in ('助詞', '記号')):
            for j in range(hi, b - 1, -1):
                piece = line[lo:j]
                if len(piece) < 3:
                    continue
                nxt = starts.get(j)
                if nxt is None or nxt.pos not in ('形容詞', '動詞') or not str(nxt.pos_sub or '').startswith('自立'):
                    continue
                if any('一' <= c <= '鿿' for f in (ime_reconvert._dict_faces(piece, 8) or ()) for c in f):
                    return True
        if lo == 0 or not hira(line[lo - 1]) or a - lo >= 3:
            return False
        lo -= 1


def _kana_noun_explained(line, a, b):
    """AL: [a, b) の中のひらがなの並び（4字以上）が表の名詞の読みで、漢字の表記に替えた行で、その所の語が
    どれも読みを持ち、替えた表記が1語の名詞になる。"""
    try:
        import reading_lattice as lat
        lat.load()
        from morphology import tokenize
    except Exception:
        return False
    # 紫の所に掛かるひらがなの並びは、紫の外へ続く分も見る（いっ｜ぱつ打っ の いっぱつ）
    def hira(c):
        return 'ぁ' <= c <= 'ゖ'
    lo, hi = a, b
    while lo > 0 and lo > a - 4 and hira(line[lo - 1]) and hira(line[a]):
        lo -= 1
    while hi < len(line) and hi < b + 4 and hira(line[hi]) and hira(line[b - 1]):
        hi += 1
    seg = line[lo:hi]
    for i in range(len(seg)):
        for j in range(len(seg), i + 3, -1):
            piece = seg[i:j]
            if not all(hira(c) for c in piece) or lo + j <= a or lo + i >= b:
                continue
            faces = [f for f, _l, _r, _c, p in lat._table.get(piece, ()) if p == '名詞' and f != piece
                     and any('一' <= c <= '鿿' for c in f)]
            for face in faces[:2]:
                s0 = lo + i
                new = line[:s0] + face + line[lo + j:]
                nb = max(b, lo + j) - (j - i) + len(face)
                na = min(a, s0)
                toks = [t for t in tokenize(new) if t.start < nb and na < t.end]
                if not toks or not all(getattr(t, 'has_reading', True) for t in toks):
                    continue
                # 替えた表記が語の切れ目にちょうど収まり（彼｜ら のように 名詞＋接尾 に切れてもよい）、頭が名詞
                if not (any(t.start == s0 and t.pos == '名詞' for t in toks)
                        and any(t.end == s0 + len(face) for t in toks)):
                    continue
                return True
    return False


KANA_NOUN3_RANK = 500   # AX の漢字の表記の身近さ（ime_reconvert._rank）がこれ以下


def _kana_noun3_explained(line, toks, a, b):
    """AX: [a, b) の中のひらがな3字が表の名詞の読みで、身近な漢字だけの表記が在り、元の解析ではその3字が1語に
    切れていない。表記に替えた行で、その3字は1語の名詞になり、[a, b) の語がどれも読みを持つか"""
    try:
        import reading_lattice as lat
        lat.load()
        import ime_reconvert as R
        from morphology import tokenize
    except Exception:
        return False
    def hira(c):
        return 'ぁ' <= c <= 'ゖ'
    for i in range(a, b - 2):
        piece = line[i:i + 3]
        if not all(hira(c) for c in piece):
            continue
        if any(t.start == i and t.end == i + 3 for t in toks):
            continue
        # 3字の終わりは元の解析の語の切れ目（ら｜まし｜ます の ましま は語の途中で終わる）
        if not any(t.end == i + 3 for t in toks):
            continue
        faces = [f for f, _l, _r, _c, p in lat._table.get(piece, ()) if p == '名詞'
                 and all('一' <= c <= '鿿' for c in f)]
        faces = [f for f in dict.fromkeys(faces) if R._rank(f) <= KANA_NOUN3_RANK]
        for face in faces[:1]:
            new = line[:i] + face + line[i + 3:]
            nb = b - 3 + len(face)
            nt = [t for t in tokenize(new) if t.start < nb and a < t.end]
            if not nt or not all(getattr(t, 'has_reading', True) for t in nt):
                continue
            if not any(t.start == i and t.end == i + len(face) and t.pos == '名詞' for t in nt):
                continue
            return True
    return False


def _time_pronoun(toks, a, b):
    """AK: [a, b) がちょうど 時の名詞（副詞可能・漢字）か 名詞の の ＋代名詞 の2語。"""
    inside = [t for t in toks if t.end > a and t.start < b]
    if len(inside) != 2 or inside[0].start != a or inside[1].end != b or inside[0].end != inside[1].start:
        return False
    x, y = inside
    if y.pos != '名詞' or not (y.pos_sub or '').startswith('代名詞'):
        return False
    if x.pos == '名詞' and x.pos_sub == '副詞可能' and _kanji(x.surface):
        return True
    if x.surface == 'の' and x.pos == '名詞' and (x.pos_sub or '').startswith('非自立'):
        i = toks.index(x)
        return i > 0 and toks[i - 1].end == x.start and toks[i - 1].pos in ('連体詞', '動詞', '形容詞')
    return False


def _noun_pair(toks, a, b):
    """紫がちょうど、漢字だけの辞書の名詞2つ（行間｜幅・入力｜欄）に掛かるか。どちらも ime_reconvert の表に在る語
    （順位が PAIR_RANK 以内）なら、名詞をつないだ複合語。CN_ODD_REASON_NOUN_PAIR=0 で見ない"""
    # 既定はオフ（CN_ODD_REASON_NOUN_PAIR=1 で入る）: 検査スレッドの short2 で、打ち違いの4行（名詞2つに割れた誤変換）の
    # 紫が消えた。順位・品詞では 行間｜幅 と 電子｜腹 を分けられない（2026-11-16）
    if os.environ.get('CN_ODD_REASON_NOUN_PAIR') != '1':
        return False
    inside = [t for t in toks if t.end > a and t.start < b]
    if len(inside) != 2 or inside[0].start != a or inside[1].end != b or inside[0].end != inside[1].start:
        return False
    try:
        import ime_reconvert as R
    except Exception:
        return False
    for t in inside:
        if t.pos != '名詞' or not _kanji(t.surface) or not _dict_noun(t.surface) or R._rank(t.surface) > PAIR_RANK:
            return False
    return True


PAIR_RANK = 650


KEYSLIP_TAIL = 'は、かな入力で隣のキーを打ったか、一緒に押したかもしれません'


def _noun_renyo(toks, a, b):
    """紫がちょうど、身近な漢字の名詞＋動詞の連用形の語（右｜詰め・左｜寄せ・手｜書き）に掛かるか。名詞を前に置いて
    動詞の連用形を名詞にした複合語。CN_ODD_REASON_NOUN_RENYO=0 で見ない"""
    if os.environ.get('CN_ODD_REASON_NOUN_RENYO') == '0':
        return False
    inside = [t for t in toks if t.end > a and t.start < b]
    if len(inside) != 2 or inside[0].start != a or inside[1].end != b or inside[0].end != inside[1].start:
        return False
    x, y = inside
    try:
        import ime_reconvert as R
        import odd_respell as O
        from morphology import dictionary_inflections
    except Exception:
        return False
    if x.pos != '名詞' or not _kanji(x.surface) or not _dict_noun(x.surface) or R._rank(x.surface) > O.COMMON_NEW:
        return False
    if not ('一' <= y.surface[0] <= '鿿') or _kanji(y.surface) or not all('ぁ' <= c <= 'ん' for c in y.surface[1:]):
        return False
    rows = [r for r in dictionary_inflections(y.surface) or () if r[0].startswith('動詞,自立')
            and (r[1] or '').startswith('連用形') and r[2] != y.surface]
    return any(R._rank(r[2]) <= O.COMMON_NEW + 100 for r in rows)


def _sahen_word(toks, a, b):
    hit = [t for t in toks if t.start == a and t.end == b]
    if not hit:
        return False
    t = hit[0]
    if t.pos != '名詞' or len(t.surface) != 2 or not _kanji(t.surface):
        return False
    try:
        import ime_reconvert as R
    except Exception:
        return False
    if R._rank(t.surface) >= 800:
        return False
    # 後ろが続く形（助詞・助動詞・記号・行末・する の正しい形）でなければ、隣が打ち違いの跡（流布｜委・下達｜せ｜れ）。
    # 既定オフの理由だった IME の選び違いの紫の消えを、ここで止める（2026-11-16 batch597）
    if not _sahen_tail_ok(toks, t):
        return False
    # 行のほかの内容の語に珍しい語（ime_reconvert の DOUBT 以上）が在れば、打ち違いが行に広がっている見込み
    # （2026-11-17 batch601: 短い束の 名詞＋は＋珍しい名詞 の打ち違いで、紫が1つだけでも外していた）
    if any(u is not t and u.pos in ('名詞', '動詞', '形容詞') and R._strong(u.surface) and R._token_rarity(u, toks) >= R.DOUBT
           for u in toks):
        return False
    return any(r[0].startswith('名詞,サ変接続') and r[2] == t.surface for r in _dict_entries(t.surface))


def _sahen_tail_ok(toks, t):
    nxt = [x for x in toks if x.start == t.end]
    if not nxt:
        return True
    q = nxt[0]
    if q.pos in ('助詞', '助動詞', '記号'):
        return True
    if q.pos == '動詞' and getattr(q, 'base_form', '') == 'する' and q.surface in ('し', 'する', 'すれ', 'さ', 'しろ'):
        return True
    return False


def _verb_tail_noun(surface):
    """名詞が、身近な名詞＋動詞の連用形の漢字1字で出来た語（様子見・下見・味見の型）か。辞書の1語の名詞で、
    最後の漢字が辞書の動詞の連用形、前の部分も辞書の1語の名詞。"""
    if len(surface) < 2 or not _kanji(surface) or not _dict_noun(surface) or not _dict_noun(surface[:-1]):
        return False
    try:
        from morphology import dictionary_inflections
        rows = dictionary_inflections(surface[-1]) or ()
    except Exception:
        return False
    return any(r[0].startswith('動詞,') and (r[1] or '').startswith('連用') and r[2] != surface[-1]
               and r[2].startswith(surface[-1]) for r in rows)


def _verb_tail_suru(toks, a, b):
    """紫がちょうど 名詞（_verb_tail_noun）＋する の活用 に掛かるか。CN_ODD_REASON_VERB_TAIL_SURU=0 で見ない"""
    if os.environ.get('CN_ODD_REASON_VERB_TAIL_SURU') == '0':
        return False
    inside = [t for t in toks if t.end > a and t.start < b]
    if len(inside) != 2 or inside[0].start != a or inside[-1].end != b:
        return False
    n, v = inside
    return n.pos == '名詞' and v.pos == '動詞' and v.base_form == 'する' and _verb_tail_noun(n.surface)


def _action_status(toks, a, b):
    """理由が「辞書で確かめられません」だけの紫が、漢字2字以上の身近な語1つにちょうど掛かり、すぐ前が身近なサ変の名詞
    （判定・変更・確認）で、紫の語が状態を言う語（形容動詞の語幹・サ変の名詞・接尾: 不能・可能・完了・中止・不可）なら、
    動作＋状態の複合語（判定不能・変更可能）。CN_ODD_REASON_ACTION_STATUS=0 で見ない"""
    if os.environ.get('CN_ODD_REASON_ACTION_STATUS') == '0':
        return False
    try:
        import ime_reconvert as R
        import odd_respell as O
    except Exception:
        return False
    for i, t in enumerate(toks):
        if t.start == a and t.end == b:
            break
    else:
        return False
    if i == 0:
        return False
    y = toks[i - 1]
    if y.end != a or y.pos != '名詞' or t.pos != '名詞':
        return False
    if not (len(y.surface) >= 2 and _kanji(y.surface) and len(t.surface) >= 2 and _kanji(t.surface)):
        return False
    if R._rank(y.surface) > O.COMMON_NEW or R._rank(t.surface) > O.COMMON_NEW:
        return False
    ye = [r[0] for r in _dict_entries(y.surface) if r[2] == y.surface]
    te = [r[0] for r in _dict_entries(t.surface) if r[2] == t.surface]
    return (any(e.startswith('名詞,サ変接続') for e in ye)
            and any(e.startswith(('名詞,形容動詞語幹', '名詞,サ変接続', '名詞,接尾')) for e in te))


def _split_kana_verb(toks, a, b):
    """a:b が [格の助詞] 助詞のかな… で終わり、b から始まる動詞のかなの切れ端とつないだ形の基本形が辞書の動詞の読みか。"""
    toks = list(toks)
    inside = [i for i, t in enumerate(toks) if t.start < b and a < t.end]
    if not inside or toks[inside[0]].start != a or toks[inside[-1]].end != b:
        return False
    nxt = inside[-1] + 1
    if nxt >= len(toks):
        return False
    v = toks[nxt]
    if v.pos != '動詞' or v.start != b or not _all_kana(v.surface) or not _all_kana(v.base_form or ''):
        return False
    k = 0
    if toks[inside[0]].surface in _CASE and toks[inside[0]].pos == '助詞' and len(inside) > 1:
        k = 1
    piece = [toks[i] for i in inside[k:]]
    if not piece or not all(t.pos == '助詞' and _all_kana(t.surface) for t in piece):
        return False
    if any(t.end != u.start for t, u in zip(piece, piece[1:] + [v])):
        return False
    head = ''.join(t.surface for t in piece)
    base = head + v.base_form
    try:
        import wago_verb as W
        return bool(W._verb_faces(base))
    except Exception:
        return False


def _mark_char(c):
    """矢印・箇条書きの印などの記号（→ ・ ※ ★）は行の中身の字に数えない（2026-11-17 うに: ほしふる は紫なし、
    - ほしふる → だけ紫）。かな・漢字・英数字は数える。CN_ODD_REASON_BODY_SYMBOLS=0 で前のまま"""
    if os.environ.get('CN_ODD_REASON_BODY_SYMBOLS') == '0':
        return False
    import unicodedata
    return unicodedata.category(c)[0] in 'SP' and c not in 'ー々〆'


def _wide_weak(line, toks, a, b):
    """a:b が語2つ以上に掛かり、行の空白・記号を除いた字の全部を含むか。"""
    body = [i for i, c in enumerate(line) if not c.isspace() and c not in '・、。，．,.「」『』（）()[]【】〔〕!?！？…-－ー/／'
            and not _mark_char(c)]
    if not body:
        return False
    inside = [i for i in body if a <= i < b]
    words = [t for t in toks if t.start < b and a < t.end and t.pos not in ('記号',)]
    if len(words) >= 2 and len(inside) != len(body) and os.environ.get('CN_ODD_REASON_IME_FIELD_CLAUSE') != '0':
        # 読点・句点で区切った1つの節の中身全部（…が、｜メモ帳画面が出てくるのは、）も、行の中身全部と同じに見る
        # （2026-11-17 うに 誤判定: 前に節の在る行で、後ろの節の全体に紫）。CN_ODD_REASON_IME_FIELD_CLAUSE=0 で前のまま
        cut = set('、。，．,.!?！？')
        lo, hi = a, b
        while lo > 0 and line[lo - 1] not in cut:
            lo -= 1
        while hi < len(line) and line[hi] not in cut:
            hi += 1
        part = [i for i in body if lo <= i < hi]
        return bool(part) and all(a <= i < b for i in part)
    return len(words) >= 2 and len(inside) == len(body)
