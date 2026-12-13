# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""よくある同音異義語を、相手の語（一緒に使う語・文の形）で書き分ける段（2026-12-10 同音異義語の担当、うに
「よくあるものに対して、単語と漢字を対応する」）。

なぜ
----
意外/以外・関心/感心・保証/保障・聞く/効く のような同じ読みの語は、どちらもよく使う語なので、使われやすさの差
（pair_choice・ime_reconvert の珍しさの門）では選び違いが見えず、紫も付かずに残る（これ意外の方法・環境に感心がある・
社会保証制度・薬が聞いて）。決め手は相手の語: 以外 は名詞のすぐ後ろ、意外 は な・と が続く、関心 は が＋ある・を＋持つ、
感心 は ＋する。その対応を表（doon_cue_table.py）にした。

どうやって
----------
既存のファイルは変えない。install() が correction_entry.correct_line を外から包む（functools.update_wrapper あり）。
1. 答えの行を形態素に切り、表の組の語（名詞は表記、動詞・形容詞は原形）を探す。前の段が書き換えた所・紫が語の外に
   はみ出す所・「」で括った語（言及）は見ない。行の頭の語は前の行から続く文かもしれないので、前の語を見る手がかりは使わない。
2. 書かれている語の手がかりが1つでも在れば何もしない（この表記で正しい）。例文（Tatoeba の組の回数 tatoeba_pairs）に
   書かれている語の組が KEEP_PAIR 回以上在っても何もしない。
3. 手がかりが合う別の表記がちょうど1つで、強い手がかりなら直す。弱い手がかり（表の ?）・2つ以上なら直さず紫。
同じタブの他の行は見ない（行の中の、語のすぐ隣の語と助詞だけ）。特定の文字列ではなく、語の組の表で見る。
切り替え: CN_DOON_CUE=0 で前のまま。CN_DOON_CUE_FIX=0 で直さず紫だけ。
"""
import difflib
import functools
import os
from functools import lru_cache

import doon_cue_table   # 表（EXE と解析の控えの指紋が import の行でたどる）

RIVAL_OUTWEIGH = 50   # _attested: 相手の語の同じ組がこの倍以上なら書いた語の証にしない
KEEP_PAIR = 2      # 書かれている語の組が例文にこれだけ在れば、その表記で正しいと見る
_orig = {}
_NOUNISH = ('名詞',)
_PRED = ('動詞', '形容詞')


def _on():
    return os.environ.get('CN_DOON_CUE') != '0'


def _fix_on():
    return os.environ.get('CN_DOON_CUE_FIX') != '0'


def _kanji(c):
    return '一' <= c <= '鿿' or c == '々'


def _split(base):
    """原形を漢字の頭と送り仮名に（効く → 効, く・暖かい → 暖, かい）。"""
    k = 0
    while k < len(base) and _kanji(base[k]):
        k += 1
    return base[:k], base[k:]


@lru_cache(maxsize=1)
def _groups():
    """{表記: (読み, [(表記, 手がかりの組)...])}。手がかりは (種類, 語, 助詞, 弱い)。"""
    TABLE = doon_cue_table.TABLE
    rows = {}
    for raw in TABLE.splitlines():
        line = raw.split('#', 1)[0].strip()
        if not line:
            continue
        reading, word, *cues = line.split()
        parsed = []
        for c in cues:
            weak = c.endswith('?')
            c = c.rstrip('?')
            if c.startswith('+'):
                parsed.append(('after', c[1:], '', weak))
            elif c.endswith('+'):
                parsed.append(('before', c[:-1], '', weak))
            elif ':' in c:
                p, v = c.split(':', 1)
                parsed.append(('frame', v, p, weak))
            elif '.' in c:
                w, p = c.split('.', 1)
                parsed.append(('arg', w, p, weak))
        rows.setdefault(reading, []).append((word, tuple(parsed)))
    out = {}
    for reading, members in rows.items():
        for word, _cues in members:
            out[word] = (reading, members)
    return out


def _word(t):
    if t.pos in _PRED:
        return t.base_form or t.surface
    return t.surface


def _pred_surface(surface, word, alt):
    """活用した述語の表記を別の原形の表記に（分かれ＋た の 分かれる → 別れる なら 別れ）。原形のうち活用で変わる
    後ろの字が両方で同じ（同じ活用の型）ときだけ。違えば None。"""
    k = len(os.path.commonprefix([surface, word]))
    drop = len(word) - k
    if k == 0 or drop > len(alt) or not all(_kanji(c) or True for c in word[k:]):
        return None
    if alt[len(alt) - drop:] != word[k:] or any(_kanji(c) for c in word[k:]):
        return None
    stem = alt[:len(alt) - drop]
    if not stem or not any(_kanji(c) for c in stem):
        return None
    return stem + surface[k:]


def _same_shape(t, word):
    """その語が表の語の形か（名詞は表記そのもの、述語は原形と頭の漢字）。"""
    if t.pos in _PRED:
        return (t.base_form == word and t.surface.startswith(_split(word)[0]))
    return t.pos in _NOUNISH and t.surface == word


def _is_noun(t):
    return t.pos == '名詞' and t.has_reading and (t.pos_sub or '') not in ('非自立', '接尾', '数')


_TOPIC = {'が': ('が', 'は', 'も'), 'を': ('を', 'は', 'も'), 'に': ('に', 'には', 'にも')}


def _classes_of(n):
    try:
        import semantic_class
        return set(semantic_class.codes(n.surface))
    except Exception:
        return set()


def _is_person(n):
    """人を指す名詞か（分類語彙表 1.20〜1.24 の人・家族・仲間・人物・成員で、動物 1.55 でない。人名・彼・彼女も）。"""
    sub = n.pos_sub or ''
    if n.pos != '名詞':
        return False
    if os.environ.get('CN_DOON_PERSON_MORE') != '0' and (
            n.surface in ('私', 'わたし', 'あたし', '僕', 'ぼく', '俺', 'おれ')
            or (sub.startswith('接尾') and n.surface in ('さん', 'くん', '君', '様', 'さま', '氏', 'ちゃん'))):
        return True                      # 私と会う・ロングさんに会う（doon_26）
    if sub.startswith('固有名詞:人名') or n.surface in ('彼', '彼女', '彼ら', 'あなた', '君', '先生', 'みんな') \
            or (n.surface in ('誰', 'だれ', '誰か') and os.environ.get('CN_DOON_WHO') != '0'):   # 誰にも会いに（doon_15）
        return True
    cs = _classes_of(n)
    return any(c[:4] in ('1.20', '1.21', '1.22', '1.23', '1.24') for c in cs) and not any(c.startswith('1.55') for c in cs)


def _person_surface(w):
    """表記だけで人を指す語か（彼・トム は固有名詞なので 分類語彙表 と 人名の辞書で見る）。"""
    if w in ('彼', '彼女', '彼ら', 'あなた', '君', '先生', 'みんな', '私', '僕', '俺', '誰'):
        return True
    try:
        import semantic_class
        cs = set(semantic_class.codes(w))
    except Exception:
        cs = set()
    if any(c[:4] in ('1.20', '1.21', '1.22', '1.23', '1.24') for c in cs) and not any(c.startswith('1.55') for c in cs):
        return True
    try:
        from morphology import tokenize
        t = list(tokenize(w))
        return len(t) == 1 and (t[0].pos_sub or '').startswith('固有名詞:人名')
    except Exception:
        return False


def _is_animal(n):
    """動物を指す名詞か（分類語彙表 1.55 動物、人 1.20〜1.24 でない）。"""
    if n.pos != '名詞':
        return False
    cs = _classes_of(n)
    return any(c.startswith('1.55') for c in cs) and not any(c[:4] in ('1.20', '1.21', '1.22', '1.23', '1.24') for c in cs)


def _unit_noun(b):
    """数のすぐ後ろの単位の名詞か（1,000ユーロ・5キロ・3ドル: 分類語彙表 1.1962 助数詞だけの語）。CN_DOON_UNIT_NOUN=0 で見ない。"""
    if b.pos != '名詞' or os.environ.get('CN_DOON_UNIT_NOUN') == '0':
        return False
    cs = _classes_of(b)
    return bool(cs) and all(c == '1.1962' for c in cs)


def _number_end(toks, k):
    """toks[k] が数か、数＋助数詞（40・15分・３人）の終わりか。"""
    b = toks[k]
    if b.pos == '名詞' and (b.pos_sub or '').startswith('数'):
        return True
    return (((b.pos_sub or '').startswith('接尾') or _unit_noun(b)) and k >= 1 and toks[k - 1].end == b.start
            and (toks[k - 1].pos_sub or '').startswith('数'))


_TIME_COUNTERS = frozenset(('年', '月', 'ヶ月', 'か月', 'カ月', '日', '時間', '分', '秒', '週間', '年間', '日間', '世紀'))
_TIME_GAP = frozenset(('が', 'は', 'も', 'しか', 'ぐらい', 'くらい', 'ほど', 'ばかり', 'だけ', '近く'))


def _after_time_count(toks, i):
    """数＋時の助数詞（３年・１５分・一週間）のすぐ後ろか、間に が・しか・ぐらい など2つまで（１５分ぐらいしか経って）。
    CN_DOON_TIME_COUNT=0 で見ない。"""
    if os.environ.get('CN_DOON_TIME_COUNT') == '0':
        return False
    k = i - 1
    gap = 0
    while k >= 0 and toks[k].end == toks[k + 1].start and toks[k].pos == '助詞' and toks[k].surface in _TIME_GAP \
            and gap < 2:
        k -= 1
        gap += 1
    if k < 1 or toks[k].end != toks[k + 1].start:
        return False
    # 数＋助数詞＋半（1年半・2時間半）。CN_DOON_TIME_HALF=0 で見ない
    if toks[k].surface == '半' and k >= 2 and toks[k - 1].end == toks[k].start and os.environ.get('CN_DOON_TIME_HALF') != '0':
        k -= 1
    c = toks[k]
    return (c.surface in _TIME_COUNTERS and (c.pos_sub or '').startswith('接尾') and toks[k - 1].end == c.start
            and (toks[k - 1].pos_sub or '').startswith('数'))


def _is_time(n):
    """時・期間を表す名詞か（分類語彙表 1.16 時間・1.1960 期間。助数詞 1.1962 は見ない）。"""
    return n.pos == '名詞' and any(c.startswith('1.16') or c == '1.1960' for c in _classes_of(n))


def _thing_topic(toks, upto):
    """upto より前に、人でも時でもない名詞＋は・が・も が在るか（その服は｜彼に合わない: 主語が物なら 合う のまま）。"""
    for j in range(1, upto):
        q, n = toks[j], toks[j - 1]
        if q.surface in ('は', 'が', 'も') and q.pos == '助詞' and n.pos == '名詞' and n.end == q.start \
                and not _is_person(n) and not _is_time(n) and not (n.pos_sub or '').startswith('代名詞'):
            return True
    return False


_FORMAL_NOUNS = frozenset(('際', '時', 'とき', 'ため', '前', '後', 'たび', '度', '場合', 'こと', 'ところ', '間', 'うち',
                           'つもり', '予定', '約束'))   # 彼に会うつもり・予定（doon_19、CN_DOON_PLAN_NOUN=0 で前のまま）


def _modifies_noun(toks, i):
    """i の述語（と後ろの助動詞）のすぐ後ろが名詞か（合う｜服・合った｜服）。"""
    j = i + 1
    while j < len(toks) and toks[j].pos == '助動詞' and toks[j].start == toks[j - 1].end:
        j += 1
    return j < len(toks) and toks[j].pos == '名詞' and toks[j].start == toks[j - 1].end \
        and (toks[j].pos_sub or '') not in ('非自立', '接尾') \
        and (toks[j].surface not in _FORMAL_NOUNS
             or (toks[j].surface in ('つもり', '予定', '約束') and os.environ.get('CN_DOON_PLAN_NOUN') == '0'))     # 会う際・会うとき は 名詞の修飾でなく時を言う（2026-12-10 doon_14）


def _experience(toks, i):
    """X＋た＋こと＋（が・は・も）＋ある/ない（会ったことがある）で、X の前が が・は・も・に・と でなく、前に物の主語が無い
    （サイズが合ったことがない・足に合ったことがない は見ない。人＋に は <人>.に の手がかりが見る）。
    CN_DOON_EXPERIENCE=0 で見ない。"""
    if os.environ.get('CN_DOON_EXPERIENCE') == '0' or i < 1:
        return False
    b = toks[i - 1]
    if b.pos == '助詞' and b.surface in ('が', 'は', 'も', 'に', 'と'):
        return False
    if _thing_topic(toks, i):        # この靴は足に｜合ったことがない: 主語が物なら 合う のまま
        return False
    j = i + 1
    seq = toks[j:j + 4]
    if len(seq) < 3 or seq[0].surface != 'た' or seq[0].pos != '助動詞' or seq[1].surface != 'こと':
        return False
    k = 2
    if seq[k].pos == '助詞' and seq[k].surface in ('が', 'は', 'も'):
        k += 1
    if k >= len(seq):
        return False
    return seq[k].base_form in ('ある', 'ない') and seq[k].pos in ('動詞', '形容詞', '助動詞')


# 語＋な＋の/ん/ので/のに（以外なので・申請なんだ・腫瘍なのか・合成なので）は 名詞＋だ でも言える。この な は +な の手がかりにも、
# 名詞＋な の形（SHAPE）にもしない（2026-12-10 同音異義語の担当(2)。CN_DOON_NA_COPULA=0 で前のまま）
_NA_COPULA_NEXT = ('の', 'ん', 'ので', 'のに', 'のか', 'のだ', 'んだ', 'んです')


def _na_copula(toks, j):
    n = toks[j]
    return (n.surface == 'な' and j + 1 < len(toks) and toks[j + 1].start == n.end
            and toks[j + 1].surface in _NA_COPULA_NEXT and os.environ.get('CN_DOON_NA_COPULA') != '0')


def _hit(cue, toks, i):
    kind, w, p, _weak = cue
    t = toks[i]
    if kind == 'after':
        if w == '<経験>':
            return _experience(toks, i)
        if w == '<目的>':
            # 連用形＋に＋行く/来る（会いに行く・会いに来て）。CN_DOON_PURPOSE=0 で見ない
            if os.environ.get('CN_DOON_PURPOSE') == '0' or i + 2 >= len(toks) or (t.infl_form or '') != '連用形':
                return False
            q, v = toks[i + 1], toks[i + 2]
            return (q.surface == 'に' and q.pos == '助詞' and q.start == t.end and v.start == q.end
                    and v.pos == '動詞' and v.base_form in ('行く', '来る', 'くる', 'いく'))
        if i + 1 < len(toks) and toks[i + 1].start == t.end:
            n = toks[i + 1]
            if w == 'な' and _na_copula(toks, i + 1):
                return False
            return n.surface == w or (n.base_form == w and n.pos in _PRED)
        return False
    if kind == 'before':
        if w == '<時数>':
            # 立つ は 時の長さとも言える（1時間立っていた）ので、立つ を書いた所では見ない（建つ・絶つ だけ 経つ へ）
            return t.base_form != '立つ' and _after_time_count(toks, i)
        if i == 0 or toks[i - 1].end != t.start:
            return False
        b = toks[i - 1]
        if w == '<名>':
            # 英字の名前＋空白＋以外（brownfox 以外）も名詞の後ろ
            if not b.surface.strip() and i >= 2:
                b = toks[i - 2]
                if b.surface.isascii() and b.surface.strip():
                    return True
            return _is_noun(b) or (b.pos == '名詞' and (b.pos_sub or '').startswith('代名詞'))
        if w == '<数>':
            # 数のすぐ後ろ（1万人以上・5秒以上・3,500以上）。数＋助数詞（人・秒・件…）の後ろも
            if b.pos == '名詞' and (b.pos_sub or '').startswith('数'):
                return True
            return (((b.pos_sub or '').startswith('接尾') or _unit_noun(b)) and i >= 2 and toks[i - 2].end == b.start
                    and (toks[i - 2].pos_sub or '').startswith('数'))
        if w == '<動>':
            # 動詞の連用形のすぐ後ろ（だまし｜合う・話し｜合う）。CN_DOON_VERB_STEM=0 で見ない
            return b.pos == '動詞' and (b.infl_form or '').startswith('連用') and os.environ.get('CN_DOON_VERB_STEM') != '0'
        if w == '<非名>':
            # 名詞の後ろでない所 = 助詞（は・が・も…）の後ろ。空白・記号の後ろは名詞が切れただけのこともあるので見ない
            return b.pos == '助詞' and b.surface != 'の'
        return b.surface == w
    if kind == 'frame':
        # X＋助詞＋述語（間に副詞1つまで）
        if i + 2 >= len(toks):
            return False
        q = toks[i + 1]
        # 名詞を修飾する節の中の が は の にもなる（確率の高いもの）。述語のすぐ後ろが名詞の時だけ（CN_DOON_GA_NO=0 で見ない）
        ga_no = (p == 'が' and q.surface == 'の' and q.pos == '助詞' and os.environ.get('CN_DOON_GA_NO') != '0')
        if q.pos != '助詞' or q.start != t.end or (q.surface not in _TOPIC.get(p, (p,)) and not ga_no):
            return False
        for j in (i + 2, i + 3):
            if j >= len(toks):
                break
            n = toks[j]
            if n.pos in _PRED and (n.base_form == w or n.surface == w):
                return not ga_no or _modifies_noun(toks, j)
            if n.pos == '名詞' and n.surface == w:      # 関心が薄い の 薄 ではなく、名詞の述語（無い）は ない で
                return True
            if j == i + 2 and n.pos != '副詞':
                break
        return False
    if kind == 'arg':
        # 語＋助詞＋X（語は名詞。* はどの語でもよい）
        if i < 1:
            return False
        k = i - 1
        # 助詞と X の間の副詞1つ（部屋は｜とても｜暑い・彼女は｜まだ｜泣いている）は飛ばす（2026-12-10 版4）
        if toks[k].pos == '副詞' and k >= 1 and toks[k].start == toks[k - 1].end and _gap_on():
            k -= 1
        # を の手がかりと X の間の「名詞＋に・で・と・から・へ」1つ（道を｜私に｜聞いた）は飛ばす（CN_DOON_GAP_NI=0 で見ない）
        if (p == 'を' and k >= 3 and toks[k].pos == '助詞' and toks[k].surface in ('に', 'で', 'と', 'から', 'へ')
                and toks[k - 1].pos == '名詞' and toks[k - 1].end == toks[k].start
                and toks[k - 2].surface == 'を' and toks[k - 2].pos == '助詞' and toks[k - 2].end == toks[k - 1].start
                and (k < i - 1 or toks[k].end == t.start) and os.environ.get('CN_DOON_GAP_NI') != '0'):
            k -= 2
            if toks[k].end != toks[k + 1].start:
                return False
            q = toks[k]
            if k < 1 or toks[k - 1].end != q.start or w in ('<人>', '<時>', '<数>', '<動物>', '<キー>'):
                return False
            n = toks[k - 1]
            return w == '*' or n.surface == w or n.base_form == w or n.surface.endswith(w) and len(w) >= 2 and _is_noun(n)
        q = toks[k]
        # 格助詞＋は/も（彼に｜は｜会いたくない・駅に｜も｜着く）は 格助詞 と見る（CN_DOON_CASE_TOPIC）。
        # 格助詞＋の（問い合わせ｜へ｜の｜回答・友達｜と｜の｜約束）も同じ（へ は に とも見る。CN_DOON_CASE_NO=0 で見ない）
        case_no = (q.pos == '助詞' and q.surface == 'の' and k >= 2 and toks[k - 1].pos == '助詞'
                   and toks[k - 1].end == q.start and os.environ.get('CN_DOON_CASE_NO') != '0'
                   and (toks[k - 1].surface == p or (p == 'に' and toks[k - 1].surface == 'へ'))
                   and p in _CASE_TOPIC)
        if (q.pos == '助詞' and (q.surface in ('は', 'も') or case_no) and p in _CASE_TOPIC and k >= 2
                and (toks[k - 1].surface == p or case_no) and toks[k - 1].pos == '助詞' and toks[k - 1].end == q.start
                and (k < i - 1 or q.end == t.start) and _case_topic_on()):
            k -= 1
            q = toks[k]
            if w == '<時>':
                return False
            if k < 1 or toks[k - 1].end != q.start:
                return False
            n = toks[k - 1]
            if w == '*':
                return True
            if w == '<人>':
                return not (_modifies_noun(toks, i) or _thing_topic(toks, k - 1)) and _is_person(n)
            return n.surface == w or n.base_form == w or n.surface.endswith(w) and len(w) >= 2 and _is_noun(n)
        # 名詞を修飾する節の中の が は の にもなる（色｜の｜付いた 補正結果）。X が述語で、すぐ後ろが名詞の時だけ（CN_DOON_GA_NO）
        arg_ga_no = (p == 'が' and q.pos == '助詞' and q.surface == 'の' and t.pos in _PRED
                     and _modifies_noun(toks, i) and os.environ.get('CN_DOON_GA_NO') != '0')
        if q.pos != '助詞' or (q.surface not in _TOPIC.get(p, (p,)) and not arg_ga_no):
            return False
        if k == i - 1 and q.end != t.start:
            return False
        if w == '*':
            return not arg_ga_no
        if k < 1 or toks[k - 1].end != q.start:
            return False
        n = toks[k - 1]
        if w == '<数>':
            return k >= 1 and toks[k - 1].end == q.start and _number_end(toks, k - 1) and q.surface == p
        if w == '<動物>':
            return _is_animal(n)
        if w == '<キー>':
            return _is_key_name(toks, k - 1)
        if w in ('<人>', '<時>'):
            # 意味の分類で見る名詞（<人> 人・仲間・人名、<時> 時・期間）。<人>＋に＋X は、X が名詞を修飾する形
            # （彼に合う服）では見ない
            if w == '<人>' and (_modifies_noun(toks, i) or _thing_topic(toks, k - 1)):
                return False
            # <時> は助詞そのまま（今日｜も｜立っている・今日は立っている は 立つ のまま）
            if w == '<時>' and q.surface != p:
                return False
            return _is_person(n) if w == '<人>' else _is_time(n)
        return n.surface == w or n.base_form == w or n.surface.endswith(w) and len(w) >= 2 and _is_noun(n)
    return False


# キーボードのキーの名前（表の <キー>.を: Enterを推す → 押す）。1字の英字（Aを推す: A案）は名前と見ない
_KEY_NAMES = frozenset(x.lower() for x in (
    'Enter', 'Return', 'Esc', 'Escape', 'Tab', 'Shift', 'Ctrl', 'Control', 'Alt', 'AltGr', 'Space', 'Spacebar',
    'Insert', 'Ins', 'Delete', 'Del', 'Home', 'End', 'BackSpace', 'BS', 'PageUp', 'PgUp', 'PageDown', 'PgDn',
    'Fn', 'Win', 'Windows', 'Command', 'Cmd', 'Option', 'CapsLock', 'NumLock', 'ScrollLock', 'PrintScreen',
    'PrtSc', 'PrtScn', 'Pause', 'Break', 'Menu', 'Super', 'Meta',
    'エンター', 'リターン', 'エスケープ', 'タブ', 'シフト', 'コントロール', 'オルト', 'スペース', 'インサート',
    'デリート', 'ホーム', 'エンド', 'バックスペース', 'ページアップ', 'ページダウン', 'ファンクション', 'ウィンドウズ',
    'コマンド', 'オプション', 'キャプスロック', 'テンキー', 'キー', 'ボタン'))


def _is_key_name(toks, k):
    """toks[k] がキーの名前か（Enter・BS・F5・ESCキー・Ctrl＋C の C）。CN_DOON_KEY_NAME=0 で見ない。"""
    if os.environ.get('CN_DOON_KEY_NAME') == '0' or k < 0:
        return False
    n = toks[k]
    s = n.surface
    if s.lower() in _KEY_NAMES or (s.endswith('キー') and len(s) > 2):
        return True
    # F1〜F24（F｜5 と2つに切れる）
    if s.isdigit() and k >= 1 and toks[k - 1].surface in ('F', 'Ｆ') and toks[k - 1].end == n.start:
        return True
    # 組み合わせの後ろの1字（Ctrl＋C）
    if len(s) == 1 and s.isascii() and s.isalnum() and k >= 2 and toks[k - 1].surface in ('+', '＋') \
            and toks[k - 2].surface.lower() in _KEY_NAMES:
        return True
    return False


@lru_cache(maxsize=1)
def _pairs():
    try:
        import pair_choice
        got = pair_choice._table()
        return got[0] if got else {}
    except Exception:
        return {}


def _attested(toks, i, word):
    """書かれている語の組（名詞＋の＋名詞・名詞＋助詞＋述語・名詞＋助詞＋その語）が例文に KEEP_PAIR 回以上在るか。"""
    pairs = _pairs()
    if not pairs:
        return False
    t = toks[i]
    keys = []
    if t.pos == '名詞':
        try:
            import pair_choice
            for kind, left, right in pair_choice._contexts(toks, i):
                # 名詞＋する（保証する・追求する）はどの サ変の名詞にも付くので、その表記の証にしない
                if kind == '続' and right in ('する', 'できる', 'だ', 'です'):
                    continue
                keys.append('\t'.join((kind, word if left is None else left, word if right is None else right)))
        except Exception:
            pass
    else:
        k = i - 1
        # 手がかりの側と同じく、助詞と語の間の副詞1つは飛ばす（音楽を｜よく｜聞く も 音楽を聞く の組。同音異義語(2) の指摘）
        if k >= 1 and toks[k].pos == '副詞' and _gap_on():
            k -= 1
        if k >= 1 and toks[k].pos == '助詞':
            keys.append('\t'.join((toks[k].surface, toks[k - 1].surface, word)))
    groups = _groups()
    rivals = [w for w, _c in groups[word][1] if w != word] if word in groups else []

    def outweighed(k, c):
        # 書いた語の組が例文に少しだけ在り（彼に遭う 2回）、同じ形の相手の語の組がその RIVAL_OUTWEIGH 倍以上在る
        # （彼に会う 201回）なら、例文の誤りか別の使い方と見て、書いた語の証にしない（CN_DOON_ATTEST_RATIO=0 で前のまま）
        if os.environ.get('CN_DOON_ATTEST_RATIO') == '0':
            return False
        parts = k.split('\t')
        if len(parts) != 3 or not _person_surface(parts[1]):
            return False                 # 人の組だけ（テレビを観る は 見る の方が多くても 観る のまま）
        best = 0
        for r in rivals:
            rk = '\t'.join(r if x == word else x for x in parts)
            best = max(best, pairs.get(rk, 0))
        return best >= RIVAL_OUTWEIGH * c
    return any(pairs.get(k, 0) >= KEEP_PAIR and not outweighed(k, pairs.get(k, 0)) for k in keys)


CORPUS_MIN = 5     # 例文の組だけで見るとき、相手の表記の組がこれだけ例文に在ること（紫）
CORPUS_FIX = 5    # これ以上で候補が1つなら直す
CORPUS_LEAD = 5    # 候補が2つ以上でも、1番目が2番目のこれだけ倍以上なら1番目に決める


_CASE_TOPIC = ('に', 'で', 'と', 'から', 'へ')


def _case_topic_on():
    return os.environ.get('CN_DOON_CASE_TOPIC') != '0'


def _gap_on():
    return os.environ.get('CN_DOON_GAP') != '0'


def _shape_on():
    return os.environ.get('CN_DOON_SHAPE') != '0'


@lru_cache(maxsize=4096)
def _kind(word):
    """表の名詞の品詞の細分（サ変接続・形容動詞語幹・一般）。辞書の切り方で1語のときだけ。"""
    try:
        from morphology import tokenize
        ts = list(tokenize(word))
    except Exception:
        return ''
    if len(ts) != 1 or ts[0].pos != '名詞':
        return ''
    return ts[0].pos_sub or ''


def _shape_rivals(toks, i, word, members):
    """語の形の手がかり（表に書かない一般の決まり）: 名詞＋する で、書かれた名詞がサ変の名詞でなく、組の中のサ変の名詞が
    1つだけ（歓声する → 完成する）。名詞＋な で、書かれた名詞が形容動詞の語幹でなく、組の中の形容動詞の語幹が1つだけ
    （完成な → 閑静な）。[(表記, 手がかりの字)]"""
    t = toks[i]
    if t.pos != '名詞' or i + 1 >= len(toks) or toks[i + 1].start != t.end:
        return []
    n = toks[i + 1]
    mine = _kind(word)
    if n.pos == '動詞' and n.base_form == 'する' and mine and 'サ変' not in mine:
        want, mate = 'サ変', 'する'
    elif n.surface == 'な' and n.pos in ('助動詞', '助詞') and mine and '形容動詞' not in mine and not _na_copula(toks, i + 1):
        want, mate = '形容動詞', 'な'
    else:
        return []
    pairs = _pairs()
    # 辞書がサ変・形容動詞としていない名詞にも する・な が付く語がある（返信する・誤字して）。書かれた名詞に その形が例文に
    # 1度でも在れば見送り、相手の名詞はその形が例文に SHAPE_MIN 回以上在るものだけ（護持する のような稀な形に寄せない）
    if pairs.get('\t'.join(('続', word, mate)), 0):
        return []
    got = [w for w, _c in members if w != word and want in _kind(w)
           and pairs.get('\t'.join(('続', w, mate)), 0) >= SHAPE_MIN]
    if len(got) > 1:
        # 2つ以上なら、一般の文でずっとよく使う方（使われやすさの段が SHAPE_MARGIN 以上小さい）が1つのときだけ
        try:
            from ime_reconvert import _freq
            wf = _freq() or {}
        except Exception:
            wf = {}
        ranked = sorted((wf.get(w, 10 ** 6), w) for w in got)
        if ranked[0][0] + SHAPE_MARGIN <= ranked[1][0]:
            got = [ranked[0][1]]
    return [(got[0], mate)] if len(got) == 1 else []


SHAPE_MARGIN = 80
SHAPE_MIN = 5


def _corpus_on():
    return os.environ.get('CN_DOON_CORPUS') != '0'


_PRONOUN = frozenset(('私', '僕', '俺', '彼', '彼女', 'あなた', '君', '自分', '彼ら', '私たち', 'これ', 'それ', 'あれ'))
_GENERIC_PRED = frozenset(('ある', 'ない', 'いる', 'なる', 'する', 'できる', 'いい', '良い', 'よい', '悪い', '多い', '少ない',
                           '大きい', '小さい', '欲しい', 'ほしい', '無い', '有る', '出来る', '使う', '見る', '思う', '言う',
                           '分かる', 'わかる', '知る', '持つ', 'もつ', '作る', '入れる', '出す'))


def _frames(toks, i):
    """i の語を X とした例文の組の形 [(種類, 左, 右)]（X の所は None）。名詞は pair_choice と同じ形（名詞＋する は除く）、
    述語は 名詞＋助詞＋X と X（形容詞）＋名詞。"""
    t = toks[i]
    out = []
    try:
        import pair_choice
    except Exception:
        return out
    if t.pos == '名詞':
        for kind, left, right in pair_choice._contexts(toks, i):
            if kind == '続' and right in ('する', 'できる', 'だ', 'です'):
                continue
            # 形容詞の語幹＋さ・み・げ（篤さ・暑さ・厚さ）はどの形容詞にも付くので、組の証にしない
            if kind == '続' and right in ('さ', 'み', 'げ', 'そう', 'め', 'がる', 'すぎる'):
                continue
            # ある・ない・なる・いい のような どの名詞にも付く述語は、組の証にしない（機械がある → 機会 にしていた）
            if right in _GENERIC_PRED:
                continue
            # この・その はどの名詞にも付くので、組の証にしない（その週間は → 習慣 にしていた）
            if kind == '連体' and left in pair_choice._DEMONSTRATIVE:
                continue
            if any(x and x in _PRONOUN for x in (left, right)):
                continue
            out.append((kind, left, right))
        return out
    if i >= 2 and toks[i - 1].pos == '助詞' and toks[i - 1].end == t.start and toks[i - 2].end == toks[i - 1].start \
            and pair_choice._noun(toks[i - 2]) and (toks[i - 1].pos_sub or '').startswith('格助詞') \
            and not (toks[i - 2].pos_sub or '').startswith('代名詞'):
        out.append((toks[i - 1].surface, toks[i - 2].surface, None))
    if t.pos == '形容詞' and i + 1 < len(toks) and toks[i + 1].start == t.end and pair_choice._noun(toks[i + 1]) \
            and not (toks[i + 1].pos_sub or '').startswith('接尾'):     # 篤｜さ・暑｜さ の さ は名詞でなく接尾
        out.append(('連体', None, toks[i + 1].surface))
    return out


PRED_RARE = 20


@lru_cache(maxsize=1)
def _totals():
    out = {}
    for k, c in _pairs().items():
        _kind_, a, b = k.split('\t')
        out[a] = out.get(a, 0) + c
        out[b] = out.get(b, 0) + c
    return out


def _total(word):
    return _totals().get(word, 0)


KEEP_CLASS_DIGITS = 5    # 分類項目の頭5字（1.313 = 会議・講座 など）
KEEP_CLASS_MIN = 2       # 同じ分類の名詞がこれだけ組んでいれば見送る
_KEEP_CASES = ('を', 'が', 'に', 'で', 'と', 'へ', 'から')


def _class_keep(particle, verb, word, members):
    """書いた名詞と同じ意味の分類（頭 KEEP_CLASS_DIGITS 字、組の別の語と共通の分類は除く）の名詞が、その助詞＋述語と
    例文・語の組の表で組んでいれば、書いた名詞の組も自然と見て例文の組では直さない（講座を開く を 口座 にしない）。
    CN_DOON_CORPUS_CLASS_KEEP=0 で前のまま。"""
    if os.environ.get('CN_DOON_CORPUS_CLASS_KEEP') == '0' or particle not in _KEEP_CASES:
        return False
    others = set()
    names = {w for w, _c in members}
    for w in names:
        if w != word:
            others |= _noun_classes(w)
    mine = {c[:KEEP_CLASS_DIGITS] for c in _noun_classes(word) - others}
    others = {c[:KEEP_CLASS_DIGITS] for c in others}
    mine -= others
    if not mine:
        return False
    try:
        import correction_entry
        nouns = correction_entry._frame_nouns(particle, verb)
    except Exception:
        return False
    seen = 0
    for n in nouns:
        if n in names:
            continue
        if any(c[:KEEP_CLASS_DIGITS] in mine for c in _noun_classes(n)):
            seen += 1
            if seen >= KEEP_CLASS_MIN:
                return True
    return False


def _corpus_rivals(toks, i, word, members):
    """表の手がかりが無い所で、例文の組（tatoeba_pairs）だけで同じ組の別の表記を選ぶ。書かれている語の組は例文に1度も無く、
    別の表記の組が CORPUS_MIN 回以上在るものだけ。[(表記, 回数, 組の字)]"""
    pairs = _pairs()
    if not pairs:
        return []
    t = toks[i]
    best = {}
    for kind, left, right in _frames(toks, i):
        def key(x):
            return '\t'.join((kind, x if left is None else left, x if right is None else right))
        if pairs.get(key(word), 0):
            return []
        if t.pos == '名詞' and right is not None and left is None and _class_keep(kind, right, word, members):
            return []
        for w, _cues in members:
            if w == word or (t.pos in _PRED and _pred_surface(t.surface, word, w) is None):
                continue
            # 述語（訓）は同じ相手に両方の字を使えることが多い（戸を締める/閉める・音楽を聞く/聴く）。書かれている字が例文の中で
            # 相手の字より PRED_RARE 倍以上稀なときだけ（ホテルに突く → 着く）。名詞（漢語）はそのまま
            if t.pos in _PRED and _total(word) * PRED_RARE > _total(w):
                continue
            n = pairs.get(key(w), 0)
            if n >= CORPUS_MIN and n > best.get(w, (0, ''))[0]:
                shown = (left or w) + ('' if kind in ('続', '連体') else kind) + (right or w)
                best[w] = (n, shown)
    if not best and t.pos in _PRED and _class_on():
        best = _class_rivals(toks, i, word, members)
    return [(w, n, k) for w, (n, k) in sorted(best.items(), key=lambda z: -z[1][0])]


CLASS_MIN = 2      # 相手の述語と組む名詞のうち、同じ意味の分類の名詞がこれだけ在ること
CLASS_SEEN = 5     # 書かれた述語と組む名詞がこれだけ在って、その中に同じ分類の名詞が1つも無いこと
CLASS_RARE = 10    # 書かれた述語が例文の中で相手より これだけ倍以上稀なこと


def _class_on():
    return os.environ.get('CN_DOON_CLASS') != '0'


def _noun_classes(word, pos_sub=''):
    """名詞の意味の分類（分類語彙表の分類項目）。固有名詞は品詞の細分（地域・人名）を分類の代わりにする。"""
    out = set()
    try:
        import semantic_class
        out |= set(semantic_class.codes(word))
    except Exception:
        pass
    if pos_sub.startswith('固有名詞:地域') or pos_sub.startswith('固有名詞:人名'):
        out.add(pos_sub.split(':')[1])
    return out


@lru_cache(maxsize=4096)
def _frame_classes(particle, verb):
    """(助詞, 述語) と例文・語の組の表で組む名詞の、分類ごとの数 と 名詞の数。"""
    try:
        import correction_entry
        nouns = correction_entry._frame_nouns(particle, verb)
    except Exception:
        return {}, 0
    from morphology import tokenize
    count = {}
    for n in nouns:
        ts = list(tokenize(n))
        sub = ts[0].pos_sub or '' if len(ts) == 1 else ''
        for c in _noun_classes(n, sub):
            count[c] = count.get(c, 0) + 1
    return count, len(nouns)


def _class_rivals(toks, i, word, members):
    """例文に 名詞＋助詞＋述語 の組がそのまま無い所で、名詞の意味の分類で比べる（京都に付いた: に＋着く は 地域の名詞と
    何度も組み、に＋付く は1度も組まない → 着く）。書かれた述語が組む名詞の数が CLASS_SEEN 以上で、その中にこの名詞と
    同じ分類が1つも無く、相手の述語は同じ分類の名詞と CLASS_MIN 回以上組み、書かれた述語が例文で相手より CLASS_RARE 倍以上
    稀なときだけ。{表記: (分類の重なり, 組の字)}"""
    t = toks[i]
    k = i - 1
    if k >= 1 and toks[k].pos == '副詞' and _gap_on():
        k -= 1
    if k < 1 or toks[k].pos != '助詞' or not (toks[k].pos_sub or '').startswith('格助詞'):
        return {}
    n = toks[k - 1]
    if n.pos != '名詞' or (n.pos_sub or '').startswith('代名詞') or toks[k - 1].end != toks[k].start:
        return {}
    classes = _noun_classes(n.surface, n.pos_sub or '')
    if not classes:
        return {}
    p = toks[k].surface
    mine, seen = _frame_classes(p, word)
    if seen < CLASS_SEEN or any(mine.get(c) for c in classes):
        return {}
    best = {}
    for w, _cues in members:
        if w == word or _pred_surface(t.surface, word, w) is None:
            continue
        if _total(word) * CLASS_RARE > _total(w):
            continue
        theirs, _seen = _frame_classes(p, w)
        hit = max((theirs.get(c, 0) for c in classes), default=0)
        if hit >= CLASS_MIN:
            best[w] = (hit, n.surface + p + w)
    return best


def _quoted(line, a, b):
    return a > 0 and b < len(line) and line[a - 1] in '「『"“' and line[b] in '」』"”'


_ONBIN_HITS = set()   # find が た・て の形で直した所（前の段が書き換えた字でも、読みは同じなので直してよい）
ONBIN_SEEN = 50      # 書いた動詞が例文にこれだけ出て、を と組む名詞が1つも無いこと（勝つ・経つ）
ONBIN_OBJ = 20       # 直し先の動詞は を と組む名詞がこれだけ在ること


def _onbin_on():
    return os.environ.get('CN_DOON_ONBIN') != '0'


@lru_cache(maxsize=1)
def _onbin_index():
    """例文の組に出る動詞を、た・て に付く形の読み（かっ・よん）で引く表 {読み: [(原形, 形の字)]}。"""
    out = {}
    try:
        from morphology import tokenize
    except Exception:
        return out
    verbs = set()
    for k in _pairs():
        kind, _a, v = k.split('\t')
        if kind in ('を', 'に', 'が', 'で') and v and any(_kanji(c) for c in v):
            verbs.add(v)
    tail = {'う': ('っ',), 'つ': ('っ',), 'る': ('っ', ''), 'む': ('ん',), 'ぶ': ('ん',), 'ぬ': ('ん',), 'く': ('い', 'っ'),
            'ぐ': ('い',), 'す': ('し',)}
    for v in sorted(verbs):
        for e in tail.get(v[-1], ()):
            form = v[:-1] + e
            ts = list(tokenize(form + ('だ' if v[-1] in 'むぶぬぐ' else 'た')))
            if len(ts) == 2 and ts[0].pos == '動詞' and ts[0].base_form == v and ts[0].surface == form \
                    and ts[0].infl_form == '連用タ接続' and ts[0].reading:
                out.setdefault(ts[0].reading, []).append((v, form))
                break
    return out


def _onbin_rivals(toks, i):
    """名詞＋を＋動詞（た・て に付く形）で、書いた動詞が を と組まない動詞（朝ご飯を勝った）のとき、同じ読みの形
    （かっ → 買っ・飼っ）で を と組む動詞を、例文の組か名詞の意味の分類で選ぶ。[(新しい字, 原形, 決め手)]"""
    t = toks[i]
    if t.pos != '動詞' or t.infl_form != '連用タ接続' or not t.reading:
        return []
    return _obj_rivals(toks, i, ONBIN_SEEN, [(v, surf) for v, surf in _onbin_index().get(t.reading, ())])


VALENCY_SEEN = 10    # 組の中の動詞: 書いた動詞が例文にこれだけ出て、を と組む名詞が1つも無いこと（効く）


def _valency_rivals(toks, i, word, members):
    """同じ読みの組の中で、を を取らない動詞に を が付いた所（ことを効かれた・一覧を空いた）を、を を取る組の語へ。
    CN_DOON_VALENCY=0 で見ない。"""
    t = toks[i]
    if t.pos != '動詞' or os.environ.get('CN_DOON_VALENCY') == '0':
        return []
    cands = []
    for w, _c in members:
        if w == word:
            continue
        surf = _pred_surface(t.surface, word, w)
        if surf:
            cands.append((w, surf))
    return _obj_rivals(toks, i, VALENCY_SEEN, cands)


VALENCY_WO_SHARE = 0.1   # 書いた動詞の例文の組のうち を の組の割合がこれ以下（離す は を ばかりなので外れる）


@lru_cache(maxsize=4096)
def _wo_share(v):
    total = wo = 0
    for k, c in _pairs().items():
        kind, _a, b = k.split('\t')
        if b == v:
            total += c
            if kind == 'を':
                wo += c
    return wo / total if total else 1.0


def _obj_rivals(toks, i, seen_min, cands_in):
    t = toks[i]
    if i < 2:
        return []
    q, n = toks[i - 1], toks[i - 2]
    if q.surface != 'を' or q.pos != '助詞' or q.end != t.start or n.end != q.start:
        return []
    if not (_is_noun(n) or n.surface == 'こと') or (n.pos_sub or '').startswith('代名詞'):
        return []
    v0 = t.base_form
    try:
        import correction_entry
        # を と組む名詞が無いか2つまで（口を利く・お腹を空かせる）で、その名詞でもない動詞だけ
        objs0 = correction_entry._frame_nouns('を', v0)
        if len(objs0) > 2 or n.surface in objs0 or _total(v0) < seen_min or _wo_share(v0) > VALENCY_WO_SHARE:
            return []
    except Exception:
        return []
    # 使役（腹を空かせる・気を利かせる）は を を取る
    if i + 1 < len(toks) and toks[i + 1].start == t.end and toks[i + 1].base_form in ('せる', 'させる', 'す'):
        return []
    try:
        import correction_entry
    except Exception:
        return []
    pairs = _pairs()
    ncls = _noun_classes(n.surface, n.pos_sub or '')
    cands, exact, by_class = [], [], []
    for v, surf in cands_in:
        if v == v0:
            continue
        objs = len(correction_entry._frame_nouns('を', v))
        if objs < ONBIN_OBJ:
            continue
        cands.append((surf, v))
        c = pairs.get('を\t' + n.surface + '\t' + v, 0)
        if c:
            exact.append((c, surf, v))
        count, _tn = _frame_classes('を', v)
        k = sum(count.get(x, 0) for x in ncls)
        if ncls and k >= CLASS_MIN:
            by_class.append((k / max(objs, 1), surf, v))
    for got, why in ((exact, '例文で「{n}を{v}」と組むので'), (by_class, '「{n}」のような語を「を」で受けるのは「{v}」なので')):
        if not got:
            continue
        got.sort(reverse=True)
        if len(got) == 1 or got[0][0] >= CORPUS_LEAD * got[1][0]:
            _c, surf, v = got[0]
            return [(surf, v, why.format(n=n.surface, v=v))]
        return [(None, v, '') for _c, _s, v in got]
    if len(cands) == 1:
        surf, v = cands[0]
        # 直し先の 名詞＋を＋動詞 が例文の組にも意味の分類にも支えられない時は、候補が1つでも書き換えずに紫まで
        # （会議を明ける → 開ける: 書き換えた先も文にならない。2026-12-11 レビュー）。CN_DOON_OBJ_UNSUPPORTED=0 で前のまま
        if os.environ.get('CN_DOON_OBJ_UNSUPPORTED') != '0':
            return [(None, v, '')]
        return [(surf, v, f'「{v0}」は「を」を受けないので')]
    return [(None, v, '') for _s, v in cands]


# 一段の語には無い五段の活用の形（変えられる・変えれば は一段にも在るので見ない）
_GODAN_TAIL = {'っ': ('た', 'て'), 'り': None, 'ら': ('な', 'ず'), 'ろ': ('う',)}


def _conj_is(text, first, base):
    try:
        from morphology import tokenize
        toks = list(tokenize(text))
    except Exception:
        return False
    return bool(toks) and toks[0].surface == first and toks[0].base_form == base and toks[0].pos == '動詞'


@lru_cache(maxsize=1)
def _godan_shapes():
    """[(一段の語の 頭＋送り（る抜き）, 一段の語, [(五段の語, 頭, 頭の読み)...])]。変える の 変え に っ・り が続く形
    （変えった・変えりなさい）は 一段の 変える には無い活用なので、同じ読みの五段の語（帰る・返る）を書くつもり。"""
    out = []
    for word, (reading, members) in _groups().items():
        head, okuri = _split(word)
        if not head or not okuri.endswith('る') or not reading.endswith('る'):
            continue
        hr = reading[:len(reading) - len(okuri)]
        stem = hr + okuri[:-1]           # 変える → かえ
        if len(okuri) < 2:
            continue                     # 着る（着った は 着た の っ の打ち過ぎかもしれない）は見ない
        if not _conj_is(head + okuri[:-1] + 'て', head + okuri[:-1], word) \
                or _conj_is(head + okuri[:-1] + 'って', head + okuri[:-1] + 'っ', word):
            continue                     # 一段の語だけ（変えて が1語の 変える）
        godan = []
        for w2, _c in members:
            if w2 == word:
                continue
            h2, o2 = _split(w2)
            if o2 != 'る' or not h2:
                continue
            r2 = reading[:-1]
            if r2 != stem or not _conj_is(h2 + 'って', h2 + 'っ', w2):
                continue                 # 五段の語だけ（帰って が 帰っ＋て）
            godan.append((w2, h2, r2))
        if godan:
            out.append((head + okuri[:-1], word, godan))
    return out


def _godan_shape_hits(text, toks):
    """[(始め, 終わり, 直し先 or None, 理由)]。一段の語が五段の活用の形（変えった→帰った）。CN_DOON_GODAN_SHAPE=0 で見ない。"""
    if os.environ.get('CN_DOON_GODAN_SHAPE') == '0':
        return []
    out = []
    starts = {t.start: k for k, t in enumerate(toks)}
    for face, word, godan in _godan_shapes():
        pos = text.find(face)
        while pos >= 0:
            a = pos
            pos = text.find(face, pos + 1)
            b = a + len(face)
            if b >= len(text) or text[b] not in _GODAN_TAIL:
                continue
            tail = text[b]
            nxt = _GODAN_TAIL[tail]
            if nxt is not None and (b + 1 >= len(text) or not text.startswith(nxt, b + 1)):
                continue
            i = starts.get(a)
            if i is None or _quoted(text, a, b):
                continue
            hits = []
            for w2, h2, _r2 in godan:
                cues = next((c for w, c in _groups()[word][1] if w == w2), ())
                got = [c for c in cues if not c[3] and i > 0 and _hit(c, toks, i)]
                if got:
                    hits.append(w2)
            if len(hits) == 1:
                pick = hits[0]
            elif not hits:
                ranked = sorted(godan, key=lambda g: -_total(g[0]))
                top = ranked[0][0]
                second = _total(ranked[1][0]) if len(ranked) > 1 else 0
                pick = top if _total(top) >= 20 and _total(top) >= 2 * max(second, 1) else None
            else:
                pick = None
            if pick:
                h2 = _split(pick)[0]
                out.append((a, b + 1, h2 + tail, f'「{word}」には無い形なので「{pick}」（同じ読みの語）'))
            else:
                names = '・'.join(g[0] for g in godan)
                out.append((a, b + 1, None, f'「{text[a:b + 1]}」は「{word}」には無い形です。「{names}」かもしれません（同じ読みの語）'))
    return out


_ICHIDAN_ENDS = ('て', 'た', 'ない', 'なかっ', 'ます', 'ませ', 'よう', 'たい', 'させ', 'られ')


@lru_cache(maxsize=1)
def _ichidan_shapes():
    """[(五段の語の頭, 五段の語, [(一段の語, 一段の 頭＋送り（る抜き）)...])]。帰る の 帰 に て・た・ない が続く形（帰てしまう・帰ない）は
    五段の 帰る には無い活用なので、同じ読みの一段の語（変える）を書くつもり。一段の語は送り仮名2字以上だけ（_godan_shapes と同じ）。"""
    out = []
    shapes = _godan_shapes()
    by_godan = {}
    for face, word, godan in shapes:
        for w2, h2, _r2 in godan:
            by_godan.setdefault((w2, h2), []).append((word, face))
    for (w2, h2), ichi in by_godan.items():
        out.append((h2, w2, ichi))
    return out


def _ichidan_shape_hits(text, toks):
    """[(始め, 終わり, 直し先 or None, 理由)]。五段の語が一段の活用の形（帰てしまう→変えてしまう）。CN_DOON_ICHIDAN_SHAPE=0 で見ない。"""
    if os.environ.get('CN_DOON_ICHIDAN_SHAPE') == '0':
        return []
    out = []
    starts = {t.start: k for k, t in enumerate(toks)}
    for head, word, ichi in _ichidan_shapes():
        pos = text.find(head)
        while pos >= 0:
            a = pos
            pos = text.find(head, pos + 1)
            b = a + len(head)
            if not any(text.startswith(e, b) for e in _ICHIDAN_ENDS):
                continue
            i = starts.get(a)
            if i is None or _quoted(text, a, b):
                continue
            t = toks[i]
            if t.end != b or t.base_form == word:
                continue                 # janome が 帰る の活用と読めた所・前後と1語になった所は見ない
            own = next((c for w, c in _groups()[word][1] if w == word), ())
            if any(i > 0 and _hit(c, toks, i) for c in own):
                continue                 # 家に帰た は 帰った の っ の抜けかもしれない（五段の語の手がかりが合えば見ない）
            hits = []
            for w1, face in ichi:
                cues = next((c for w, c in _groups()[word][1] if w == w1), ())
                if any(not c[3] and i > 0 and _hit(c, toks, i) for c in cues):
                    hits.append((w1, face))
            # 帰ない は 帰らない の ら の抜けとも読める。一段の語の手がかりが1つだけ合う時だけ直し、ほかは紫
            pick = hits[0] if len(hits) == 1 else None
            if pick:
                out.append((a, b, pick[1], f'「{word}」には無い形なので「{pick[0]}」（同じ読みの語）'))
            else:
                names = '・'.join(w for w, _f in ichi)
                out.append((a, b, None, f'「{head}」は「{word}」には無い形です。「{names}」かもしれません（同じ読みの語）'))
    return out


def find(text):
    """[(始め, 終わり, 直し先 or None, 理由)]。直し先 None は紫だけ。"""
    groups = _groups()
    try:
        from morphology import tokenize
        toks = list(tokenize(text))
    except Exception:
        return []
    out = _godan_shape_hits(text, toks) + _ichidan_shape_hits(text, toks)
    shaped_spans = [(a, b) for a, b, _n, _w in out]
    touched = set()          # この find で直す・紫にすると決めた語（の番号）
    seen_out = 0
    prev_i = -1
    for i, t in enumerate(toks):
        if len(out) > seen_out:
            touched.add(prev_i)
            seen_out = len(out)
        prev_i = i
        if not t.has_reading or not any(_kanji(c) for c in t.surface):
            continue
        if any(a <= t.start < b for a, b in shaped_spans):
            continue
        if t.pos == '動詞' and _onbin_on() and t.base_form not in groups and not _quoted(text, t.start, t.end):
            ob = _onbin_rivals(toks, i)
            if len(ob) == 1 and ob[0][0]:
                surf, v, why = ob[0]
                out.append((t.start, t.end, surf, f'{why}「{surf}」（同じ読みの語）'))
                _ONBIN_HITS.add((text, t.start, t.end))
                continue
            if ob:
                names = '・'.join(v for _s, v, _w in ob)
                out.append((t.start, t.end, None, f'「{t.surface}」は前の語から見ると「{names}」かもしれません（同じ読みの語）'))
                continue
        # すぐ前（3語以内）の語をこの find で直すなら、その語を相手にする判断（前を見る手がかり・例文の組）はしない
        # （交通自己に遭った: 自己→事故 と同時に 自己 を人と見て 遭う→会う にしていた。CN_DOON_TOUCHED_NEAR=0 で前のまま）
        near = any(j in touched for j in range(max(0, i - 3), i)) and os.environ.get('CN_DOON_TOUCHED_NEAR') != '0'
        word = _word(t)
        g = groups.get(word)
        if not g or not _same_shape(t, word):
            continue
        if _quoted(text, t.start, t.end):
            continue
        _reading, members = g
        mine = next(c for w, c in members if w == word)

        def usable(c):
            # 行の頭の語は、前の行から続く文のこともある（改行は文の途中で入る）。前を見る手がかりは使わない
            return not ((i == 0 or near) and c[0] in ('before', 'arg'))
        own = [c for c in mine if usable(c) and _hit(c, toks, i)]
        if any(not c[3] for c in own):
            continue
        # 書かれている語の弱い手がかり（これ意外に＝思いのほか とも読める）が合うなら、直さず紫まで
        own_weak = bool(own)
        rivals = []
        for w, cues in members:
            if w == word:
                continue
            if t.pos in _PRED and _pred_surface(t.surface, word, w) is None:
                continue
            got = [c for c in cues if usable(c) and _hit(c, toks, i)]
            if got:
                rivals.append((w, got))
        if not rivals and not own and t.pos == '動詞':
            vr = _valency_rivals(toks, i, word, members)
            if vr and not _attested(toks, i, word):
                if len(vr) == 1 and vr[0][0]:
                    surf, v, why = vr[0]
                    out.append((t.start, t.end, surf, f'{why}「{surf}」（同じ読みの語）'))
                else:
                    names = '・'.join(v for _s, v, _w in vr)
                    out.append((t.start, t.end, None, f'「{t.surface}」は前の語から見ると「{names}」かもしれません（同じ読みの語）'))
                continue
        if not rivals and not own_weak and not near and _shape_on():
            shaped = _shape_rivals(toks, i, word, members)
            if shaped and not _attested(toks, i, word):
                w, mate = shaped[0]
                out.append((t.start, t.end, w, f'「{mate}」が続くので「{w}」（同じ読みの語）'))
                continue
        corpus = False
        if not rivals and not own_weak and not near and _corpus_on():
            rivals = _corpus_rivals(toks, i, word, members)
            corpus = bool(rivals)
        if not rivals:
            continue
        if _attested(toks, i, word):
            continue
        if corpus:
            # 例文の組だけが決め手。組の回数が CORPUS_FIX 以上で候補が1つなら直す、ほかは紫
            lead = len(rivals) == 1 or rivals[0][1] >= CORPUS_LEAD * rivals[1][1]
            if lead and rivals[0][1] >= CORPUS_FIX:
                w, n, key = rivals[0]
                new = w if t.pos not in _PRED else _pred_surface(t.surface, word, w)
                out.append((t.start, t.end, new, f'例文で「{key}」と組むのは「{new}」（同じ読みの語）'))
            else:
                names = '・'.join(w for w, _n, _k in rivals)
                out.append((t.start, t.end, None, f'「{t.surface}」は前後の語から見ると「{names}」かもしれません（同じ読みの語）'))
            continue
        strong = [r for r in rivals if not all(c[3] for c in r[1])]
        one = len(rivals) == 1
        # 強い手がかりの合う語が2つ以上でも、合った手がかりが全部同じ（エアコン.が は 効く・利く のどちらにも在る＝どちらも正しい）
        # なら、例文でよく使う方に直す（CN_DOON_SAME_CUE=0 で前のまま: 紫）
        if not one and len(strong) >= 2 and len(strong) == len(rivals) and os.environ.get('CN_DOON_SAME_CUE') != '0':
            sets = [{c[:3] for c in got if not c[3]} for _w, got in strong]
            if set.intersection(*sets):
                strong.sort(key=lambda r: -_total(r[0]))
                if _total(strong[0][0]) >= 2 * max(_total(strong[1][0]), 1):
                    strong = strong[:1]
                    one = True
        if one and strong and not own_weak:
            w, got = strong[0]
            new = w if t.pos not in _PRED else _pred_surface(t.surface, word, w)
            cue = next(c for c in got if not c[3])
            mate = {'<名>': '名詞のすぐ後ろなので', '<非名>': '助詞の後ろなので', '<数>': '数のすぐ後ろなので',
                    '<人>': '人を表す語と組むので', '<時>': '時を表す語と組むので',
                    '<動物>': '動物を表す語と組むので', '<動>': '動詞のすぐ後ろなので', '<キー>': 'キーの名前と組むので',
                    '<時数>': '時の長さと組むので', '<経験>': '「〜たことがある」の形なので', '<目的>': '「〜に行く・来る」の形なので',
                    '*': '助詞「' + cue[2] + '」の後ろなので'}.get(cue[1]) or '「' + cue[1] + '」と組むので'
            out.append((t.start, t.end, new, f'{mate}「{new}」（同じ読みの語）'))
        else:
            names = '・'.join(w for w, _ in rivals)
            out.append((t.start, t.end, None, f'「{t.surface}」は前後の語から見ると「{names}」かもしれません（同じ読みの語）'))
    return out


def _to_original(line, text):
    """答えの位置 → 元の行の位置（前の段が書き換えなかった所だけ）。"""
    blocks = [o for o in difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes() if o[0] == 'equal']

    def conv(a, b):
        for _tag, i1, i2, j1, j2 in blocks:
            if j1 <= a and b <= j2:
                return i1 + (a - j1), i1 + (b - j1)
        return None
    return conv


def _rewritten_span(line, text, a, b):
    """答えの a〜b を含む、前の段が書き換えた所の元の行の位置。"""
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes():
        if tag != 'equal' and j1 <= a and b <= j2:
            return i1, i2
    return None


def _cue_tail(text, b, why):
    """直しの理由の手がかりが語のすぐ後ろの字（「書」と組むので）なら、その字の数（2字まで）。違えば 0。"""
    if os.environ.get('CN_DOON_CUE_TAIL') == '0' or not why.startswith('「'):
        return 0
    cue = why[1:why.find('」')]
    return len(cue) if cue and len(cue) <= 2 and text[b:b + len(cue)] == cue else 0


def fix(line, result):
    if not _on() or not isinstance(line, str) or not isinstance(result, dict):
        return result
    out = _fix_once(line, result)
    # 直した語のすぐ後ろの語は、1回目は直した語を手がかりにしない（交通自己に会った）。直した後の行でもう一度見る
    # （交通事故に会った → 遭った）。CN_DOON_SECOND_PASS=0 で前のまま
    if out is not result and out.get('corrected') != result.get('corrected') \
            and os.environ.get('CN_DOON_SECOND_PASS') != '0':
        out = _fix_once(line, out, second=True)
    return out


def _fix_once(line, result, second=False):
    text = result.get('corrected') or line
    _ONBIN_HITS.clear()
    hits = find(text)
    if not hits:
        return result
    conv = _to_original(line, text)
    odd = [tuple(x[:2]) for x in result.get('odd_spans') or ()]
    fixes, marks = [], []
    for a, b, new, why in hits:
        o = conv(a, b)
        if o is None and new is not None and (text, a, b) in _ONBIN_HITS:
            # 前の段が書き換えた所（かｔら → 勝った）でも、読みが同じ字の入れ替えなら直す。元の行の位置は書き換えた所全体
            o = _rewritten_span(line, text, a, b)
        if o is None:
            continue
        if second and any(tuple(x[:2]) == o for x in odd):
            continue
        # 紫が語の外にはみ出す所は、ほかの段の見立て（打ち違い）に任せる
        if any(x < o[1] and o[0] < y and not (o[0] <= x and y <= o[1]) for x, y in odd):
            # 語＋すぐ後ろの手がかりの字（神聖書→申請書・視界者→司会者 の 書・者）までの紫は、語の直しで解ける
            # （2026-12-10 同音異義語の担当(2)）。CN_DOON_CUE_TAIL=0 で前のまま
            w = _cue_tail(text, b, why) if new is not None else 0
            if not w or line[o[1]:o[1] + w] != text[b:b + w] \
                    or any(x < o[1] and o[0] < y and not (o[0] <= x and y <= o[1] + w) for x, y in odd):
                continue
            o = (o[0], o[1] + w)
        if new is not None and _fix_on():
            fixes.append((a, b, new, why, o))
        else:
            marks.append((o, why))
    if not fixes and not marks:
        return result
    out = dict(result)
    if fixes:
        new_text = text
        for a, b, new, _why, _o in sorted(fixes, reverse=True):
            new_text = new_text[:a] + new + new_text[b:]
        ops = [x for x in difflib.SequenceMatcher(None, line, new_text, autojunk=False).get_opcodes() if x[0] != 'equal']
        out.update({'corrected': new_text, 'changed': new_text != line,
                    'spans': [[x[3], x[4]] for x in ops], 'original_spans': [[x[1], x[2]] for x in ops],
                    'details': list(result.get('details') or ()) + [[text[a:b], new, why] for a, b, new, why, _o in fixes]})
        done = [o for *_x, o in fixes]
        inside = lambda s: any(o[0] <= s[0] and s[1] <= o[1] for o in done)
        out['odd_spans'] = [x for x in result.get('odd_spans') or () if not inside(x)]
        out['odd_reasons'] = [r for r in result.get('odd_reasons') or () if not inside(r)]
    if marks:
        spans = list(out.get('odd_spans') or ())
        reasons = list(out.get('odd_reasons') or ())
        for o, why in marks:
            if not any(tuple(x[:2]) == o for x in spans):
                spans.append(o)
            reasons.append((o[0], o[1], why))
        out['odd_spans'] = spans
        out['odd_reasons'] = reasons
    return out


def correct_line(line, *args, **kwargs):
    result = _orig['correct_line'](line, *args, **kwargs)
    try:
        return fix(line, result)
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
