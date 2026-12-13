# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳（GPL-3.0-or-later・ヘッダは keystroke_doubt.py と同じ）
"""品詞の並びで必ず誤りになる所を紫にする（2026-11-05 かな入力の担当・作った文の誤字の試験の見逃しから）。

文法の閉じた決まりだけを見る（特定の語や文字列には合わせない）:
  (a) 格助詞・係助詞のすぐ後ろの接尾（名詞:接尾 は前に名詞が要る）      書類を｜ら｜提出して
  (b) 文の途中（行頭・句読点・記号の直後でない所）の1字の平仮名の感動詞    毎朝｜う｜少し歩く
  (c) 名詞に付いた です・だ（終止）のすぐ後ろの自立の動詞・形容詞          家族｜です話し｜合った
  (d) 行の中で開きの無い閉じ括弧（行末でなく、後ろに文が続くもの）          見積もりは｜）｜を確認
  (e) 名詞のすぐ後ろの非自立の ん（な・の を挟まない）                       家族｜ん｜で話し合った
  (f) 接続詞のすぐ後ろの格助詞                                               商品が｜又で｜届いて
  (g) 文末の ます のすぐ後ろの は・を・に・の                                 取っておき｜ますは
  (h) 名詞のすぐ後ろの助動詞 う（う は動詞・助動詞の未然形に付く）             予定｜う｜です
  (i) 終助詞 よ・ね・わ・ぞ・ぜ のすぐ後ろの接続助詞 て・で                      通う｜よて｜いです
  (j) 格助詞と自立の動詞の間の、片仮名1字だけの名詞                            ゲームを｜ラ｜する
  (n) 文の終わりの接続詞で、前が 格助詞＋名詞                               連絡を｜四肢｜また（2026-11-07）
  (o) 副助詞のすぐ後ろの ください                                          だって｜ください（2026-11-07）
  (m) 自立の動詞の終止形のすぐ後ろの を                                       フフ行く｜を｜出した（2026-11-07）
  (s) 名詞・連体詞のすぐ後ろの平仮名の動詞（連用形でない）に て・た                自転車｜くやめ｜て（2026-11-25）
  (u) 動詞・助動詞のすぐ後ろの複数の接尾 ら・たち・ども                         空気を入れ｜ら（2026-11-27）
  (v) 係助詞 も のすぐ後ろの格助詞（が は除く）                                 重いん｜もで（2026-11-27）
  (t) 過去の た のすぐ後ろの まで で文が切れる                                  疲れていた｜まで｜、（2026-11-25）
  (l) 名詞のすぐ後ろの接続助詞 ので・のに（な・だ を挟まない）                台所｜ので｜金を（2026-11-07）
  (p) 動詞に付く助動詞が名詞・助詞のすぐ後ろ                                 相談｜た・駆使｜ました（2026-11-07）
  (ac) 1字の片仮名の名詞と片仮名の名詞の並びで1語でない所（既定オフ）          レ｜トーチ（2026-12-05）
  (ad) 助動詞の未然形のすぐ後ろの自立の語（未然形には う・ない などが付く）     そう｜だら｜傘（2026-12-05）
  (x) 平仮名の感動詞のすぐ後ろの て・で・た                                     水江｜おやっ｜て（2026-12-05）
  (k) かなとして続かない小書き（お｜ゃ）・付く先の無い ゛゜（kana_rules.bad_spots の 続き・濁点）  おゃく様・休たん゛
直し先は決めない（抜く字か打ち違いかは分からない）ので紫だけ。補正が既に直した行・紫のある所は触らない。
説明書の文669と作った正しい文140で当たり0。切り替え CN_POS_SEQ_ODD=0。
"""
import os

_STOP = set('。、，．！？!?　 「」『』（）()…・')
_VAUX = ('た', 'ます', 'まし', 'ませ', 'れる', 'られる', 'せる', 'させる', 'ず', 'ぬ', 'る', 'つ')


def _familiar_end_noun(surface):
    """動詞の言い切り＋名詞で終わる行（写真を切り抜きする道具・3都市間を走る列車）は、メモ・見出しの体言止めとして普通。
    名詞が身近な語（kango_tier の1段目）なら打ち違いの跡と見ない（2026-11-14 補正担当・全体評価の方針 v1 の1）。
    CN_POS_SEQ_END_FAMILIAR=0 で前のまま"""
    if os.environ.get('CN_POS_SEQ_END_FAMILIAR') == '0':
        return False
    try:
        import kango_tier
        if kango_tier.known_usage_tier(surface) == 1:
            return True
    except Exception:
        pass
    # 身近の表に無くても、辞書の1語の名詞（道すじ・感じ・天体・山脈）で、漢字1字の切れ端でない語は打ち違いの跡と見ない
    # （2026-11-14 全体評価の方針 v2 の I: 名詞の身近さでなく打ち違いの跡で決める）。CN_POS_SEQ_END_DICT=0 で身近の表だけ
    if os.environ.get('CN_POS_SEQ_END_DICT') == '0' or len(surface) < 2:
        return False
    try:
        from morphology import dictionary_inflections
        return any(r[0].startswith('名詞,') and not r[0].startswith(('名詞,固有名詞', '名詞,接尾', '名詞,非自立'))
                   and r[2] == surface for r in dictionary_inflections(surface) or ())
    except Exception:
        return False


def _hira(s):
    return bool(s) and all('ぁ' <= c <= 'ゖ' for c in s)


def _wordish(s):
    """～ ー などの記号だけの「名詞」でない（中身が～ん・も～う は話し言葉の伸ばし）"""
    return any(c not in '～〜ー－-' for c in s)


def _kata(s):
    return bool(s) and all('ァ' <= c <= 'ヺ' or c == 'ー' for c in s)


def _suffix_alone(line, toks, i):
    """(a) の接尾が本当に前の語から離れているか。平仮名・片仮名の接尾は、前後に続く平仮名の並びが3字までの時だけ
    （さかさま・ことがら は平仮名の語の切り違い）。漢字の接尾は、後ろが助詞・助動詞・記号・行末なら1語の名詞の
    使い方（的に・後を）なので除く（例文4万文で31→1、2026-11-07。CN_POS_SEQ_SUFFIX_OLD=1 で前のまま）。"""
    if os.environ.get('CN_POS_SEQ_SUFFIX_OLD') == '1':
        return True
    t = toks[i]
    if _hira(t.surface) or _kata(t.surface):
        a, b = t.start, t.end
        while a > 0 and _hira(line[a - 1]):
            a -= 1
        while b < len(line) and _hira(line[b]):
            b += 1
        return b - a <= 3
    nx = toks[i + 1] if i + 1 < len(toks) else None
    return not (nx is None or nx.pos in ('助詞', '助動詞', '記号'))


def _te_suffix(toks, i):
    """(q) て・で（接続助詞・非自立の て）のすぐ後ろの、漢字の接尾だけの名詞（電池が着せてて｜系｜が）。
    て の後ろは句の始まりで、名詞に付く接尾は立たない（janome は て の後ろの1語の名詞を 一般 と読む: 急いで用を）。
    接尾と別の読みで1語の名詞になる字（後＝あと・側＝そば）は除く。
    例文24万文で当たり1（後を引く・除く読みで0）。2026-11-20 補正担当。CN_POS_SEQ_TE_SUFFIX=0 で前のまま。"""
    if os.environ.get('CN_POS_SEQ_TE_SUFFIX') == '0':
        return False
    t, p = toks[i], toks[i - 1]
    if not (t.pos == '名詞' and (t.pos_sub or '').startswith('接尾') and t.surface
            and all('\u4e00' <= c <= '\u9fff' for c in t.surface)):
        return False
    if not (p.surface in ('て', 'で') and ((p.pos == '助詞' and (p.pos_sub or '').startswith('接続助詞'))
                                         or (p.pos == '動詞' and (p.pos_sub or '').startswith('非自立')))):
        return False
    try:
        from morphology import dictionary_inflections
        rows = dictionary_inflections(t.surface) or ()
    except Exception:
        return False
    # 接尾と別の読みで1語の名詞にもなる字（後＝あと・側＝そば）は、て の後ろの1語の名詞の見込みが在るので除く
    own = t.reading if getattr(t, 'has_reading', True) else None
    return not any(str(r[0]).startswith(('名詞,一般', '名詞,副詞可能')) and len(r) > 3 and r[3] != own for r in rows)


INTERJ_SPANS = {}   # 行 → (x) の所（ローマ字の紫の読み直しも当てない。行ごとに最後の数行だけ持つ）
_TE_SUFFIX_SPANS = []   # spots が最後に見つけた (q) の所（mark_line が読み直しを当てない印に使う）


def _te_phrase_start(toks, i):
    """(q) の紫の始まり: て の前の動詞から（どこが打ち違いかは決めない。て の数を変えるだけの直しを採らせない）。"""
    j = i - 1
    while j > 0 and toks[j - 1].end == toks[j].start and toks[j - 1].surface in ('て', 'で') \
            and toks[j - 1].pos in ('助詞', '動詞'):
        j -= 1
    if j > 0 and toks[j - 1].end == toks[j].start and toks[j - 1].pos == '動詞':
        j -= 1
    return toks[j].start


def _all_hira(s):
    return bool(s) and all('ぁ' <= c <= 'ゖ' for c in s)


def _in_kana_word(line, a, b):
    """[a, b) を含むひらがなの並び（3字以上）が、表の語の読み（ひらがな＝平仮名）か。解析がかなで書いた語を
    動詞＋接尾（ひ｜ら）に切っただけ（2026-12-01 うにの誤判定タブ）。CN_POS_SEQ_KANA_WORD=0 で見ない"""
    if os.environ.get('CN_POS_SEQ_KANA_WORD') == '0' or not _all_hira(line[a:b]):
        return False
    try:
        import reading_lattice as lat
        lat.load()
    except Exception:
        return False
    lo, hi = a, b
    while lo > 0 and a - lo < 4 and '\u3041' <= line[lo - 1] <= '\u3096':
        lo -= 1
    while hi < len(line) and hi - b < 4 and '\u3041' <= line[hi] <= '\u3096':
        hi += 1
    for i in range(lo, a + 1):
        for j in range(hi, b - 1, -1):
            if j - i < 3:
                continue
            if any(p_ == '名詞' and any('一' <= c <= '鿿' for c in f) for f, _l, _r, _c, p_ in lat._table.get(line[i:j], ())):
                return True
    return False


def spots(line):
    """[(start, end, 理由)]"""
    from morphology import tokenize
    toks = list(tokenize(line))
    out = []
    for i, t in enumerate(toks):
        p = toks[i - 1] if i else None
        head = p is None or p.surface in _STOP or p.pos == '記号'
        if (t.pos == '名詞' and (t.pos_sub or '').startswith('接尾') and p is not None and p.pos == '助詞'
                and p.end == t.start and _suffix_alone(line, toks, i)):
            out.append((t.start, t.end, f'「{p.surface}」のすぐ後ろに接尾の「{t.surface}」は続きません'))
        elif (p is not None and p.end == t.start and _te_suffix(toks, i)):
            out.append((_te_phrase_start(toks, i), t.end, f'「{p.surface}」のすぐ後ろに接尾の「{t.surface}」は続きません'))
            _TE_SUFFIX_SPANS.append(out[-1][:2])
        elif (t.pos == '名詞' and (t.pos_sub or '').startswith('接尾') and t.surface in ('ら', 'たち', 'ども', '達')
              and p is not None and p.pos in ('動詞', '助動詞') and p.end == t.start
              and os.environ.get('CN_POS_SEQ_VERB_PLURAL') != '0'
              and not _in_kana_word(line, p.start, t.end)):
            # (u) 動詞・助動詞のすぐ後ろの複数の接尾 ら・たち・ども（空気を入れ｜ら: 複数の接尾は名詞に付く。入れた の
            # 1打違いかもしれない）。2026-11-27 補正担当 bench one_slip-36。正しい文4000行で当たり0
            out.append((p.start, t.end, f'「{p.surface}」のすぐ後ろに接尾の「{t.surface}」は続きません'))
        elif (p is not None and p.pos == '助詞' and p.surface == 'も' and (p.pos_sub or '').startswith('係助詞')
              and t.pos == '助詞' and (t.pos_sub or '').startswith('格助詞') and t.surface != 'が'
              and p.end == t.start and os.environ.get('CN_POS_SEQ_MO_CASE') != '0'):
            # (v) 係助詞 も のすぐ後ろの格助詞（重いん｜もで: 格助詞は も の前に付く。でも・にも の順。誰もが は除く）
            # 2026-11-27 補正担当 bench one_slip-195。正しい文4000行で当たり0
            # 前が1字のかな（重い｜ん｜もで）なら、その字も紫に含める（打ち違いはその字の打鍵にもまたがりうる）
            q = toks[i - 2] if i >= 2 else None
            a = q.start if (q is not None and q.end == p.start and len(q.surface) == 1 and _hira(q.surface)) else p.start
            out.append((a, t.end, f'「も」のすぐ後ろに「{t.surface}」は続きません'))
        elif (p is not None and p.pos == '感動詞' and _hira(p.surface) and p.end == t.start
              and ((t.pos == '助詞' and t.surface in ('て', 'で') and (t.pos_sub or '').startswith('接続助詞'))
                   or (t.pos == '助動詞' and t.surface in _VAUX))
              and os.environ.get('CN_POS_SEQ_INTERJ_TE') != '0'):
            # (x) 平仮名の感動詞のすぐ後ろの接続助詞 て・で・動詞に付く助動詞（水江｜おやっ｜て｜いる: 感動詞は活用しないので
            # て・た は付かない。動詞の打ち違いが感動詞に読めた跡）。2026-12-05 補正担当 bench one_slip-75。CN_POS_SEQ_INTERJ_TE=0 で見ない
            # 直し先（動詞の打ち違いか、前の助詞の崩れか）は決まらないので、読み直しを当てない（水江おやって → 嫌って にしない）
            out.append((p.start, t.end, f'「{p.surface}」のすぐ後ろに「{t.surface}」は続きません'))
            _TE_SUFFIX_SPANS.append((p.start, t.end))
            INTERJ_SPANS.setdefault(line, set()).add((p.start, t.end))
        elif t.pos == '感動詞' and len(t.surface) == 1 and _hira(t.surface) and not head:
            out.append((t.start, t.end, f'文の途中の「{t.surface}」は前後の語とつながりません'))
        elif (p is not None and p.pos == '助動詞' and p.surface in ('です', 'だ') and p.end == t.start
              and not (i >= 2 and toks[i - 2].pos in ('動詞', '形容詞', '助動詞'))
              and t.pos in ('動詞', '形容詞') and (t.pos_sub or '').startswith('自立')
              and not (_hira(t.surface) and t.surface.endswith('っ'))):
            out.append((p.start, t.end, f'「{p.surface}」のすぐ後ろに「{t.surface}」は続きません'))
    # (ac) 片仮名の名詞が1字の片仮名の名詞と続き、つないでも辞書の1語でない所（レ｜トーチ）: 片仮名の語の中の打ち違いで、
    # 解析が語を割った跡。2026-12-05 補正担当 bench hand_shift-29（正しい文 8000 行で当たり0）。
    # 既定オフ（CN_POS_SEQ_KATA_SPLIT=1 で見る）: 写しの全タブで、辞書に無い正しい片仮名の語（技術の語）3行に紫が付いた
    if os.environ.get('CN_POS_SEQ_KATA_SPLIT') == '1':
        _kat = lambda x: bool(x) and all('ァ' <= c <= 'ヺ' or c == 'ー' for c in x)
        for p, t in zip(toks, toks[1:]):
            if (p.end == t.start and p.pos == '名詞' and t.pos == '名詞' and _kat(p.surface) and _kat(t.surface)
                    and min(len(p.surface), len(t.surface)) == 1 and p.surface != 'ー' and t.surface != 'ー'):
                try:
                    import kana_piece_word
                    if kana_piece_word._is_word(p.surface + t.surface):
                        continue
                except Exception:
                    continue
                out.append((p.start, t.end, f'「{p.surface + t.surface}」は語として読めません'))
    # (ad) 助動詞の未然形（だら・だろ・たら・れ…）のすぐ後ろに自立の名詞・動詞・形容詞・接頭詞（降りそう｜だら｜傘）:
    # 未然形の後ろには う・ない・れる などしか付かないので、活用の語尾の打ち違いの跡。直し先は決めない。
    # 2026-12-05 補正担当 bench two_apart-153（正しい文 8000 行で当たり0）。CN_POS_SEQ_AUX_MIZEN=0 で見ない
    if os.environ.get('CN_POS_SEQ_AUX_MIZEN') != '0':
        for p, t in zip(toks, toks[1:]):
            if (p.end == t.start and p.pos == '助動詞' and (getattr(p, 'infl_form', '') or '').startswith('未然')
                    and (t.pos in ('名詞', '接頭詞') or (t.pos in ('動詞', '形容詞') and (t.pos_sub or '').startswith('自立')))
                    and not (t.pos_sub or '')[:2] in ('接尾', '非自', '数')
                    and any(('一' <= c <= '鿿') or ('ぁ' <= c <= 'ヺ') for c in t.surface)):
                out.append((p.start, t.end, f'「{p.surface}」のすぐ後ろに「{t.surface}」は続きません'))
    # (w) 漢字1字の語のすぐ後ろに、同じ漢字で始まる動詞・形容詞（入｜入れ・見｜見え）: IME で同じ字を2度確定した跡。
    # 重ねた字が1語（人人・時時・代代）なら解析が1語に読むので当たらない。2026-11-29 補正担当・うにのタイピング検査
    # （正しい文 8000 行・誤字の束 692 行で当たり0）。CN_POS_SEQ_DOUBLE_KANJI=0 で見ない
    if os.environ.get('CN_POS_SEQ_DOUBLE_KANJI') != '0':
        for p, t in zip(toks, toks[1:]):
            if (len(p.surface) == 1 and '一' <= p.surface <= '鿿' and p.end == t.start
                    and t.surface[:1] == p.surface and t.pos in ('動詞', '形容詞')):
                out.append((p.start, t.end, f'「{p.surface}」が2度続いています（同じ字を2度確定したかもしれません）'))
    # (y) て・で で始まり動詞を含む並びが、すぐ後ろにもう一度同じ字で続く（して｜いる｜て｜いる: 打った文節を2度確定した跡）。
    # 2026-11-29 補正担当・うにのタイピング検査。CN_POS_SEQ_REPEAT_TE=0 で見ない
    if os.environ.get('CN_POS_SEQ_REPEAT_TE') != '0':
        for i in range(len(toks)):
            for k in (2, 3):
                a_, b_ = toks[i:i + k], toks[i + k:i + 2 * k]
                if len(b_) < k or a_[0].surface not in ('て', 'で') or a_[0].pos != '助詞':
                    continue
                if [t.surface for t in a_] != [t.surface for t in b_] or not any(t.pos == '動詞' for t in a_):
                    continue
                if any(x.end != y.start for x, y in zip(a_ + b_, (a_ + b_)[1:])):
                    continue
                out.append((b_[0].start, b_[-1].end, f'「{"".join(t.surface for t in a_)}」が2度続いています'))
                break
    # (aa) 接続助詞 ば のすぐ後ろの 係助詞・格助詞（離せば｜は）。ば の後ろには文が続くので、助詞から始まることは無い
    # （正しい文 8000 行で ば の後ろの助詞は なあ だけ。2026-11-29 補正担当・うにのタイピング検査）。CN_POS_SEQ_BA_PARTICLE=0 で見ない
    if os.environ.get('CN_POS_SEQ_BA_PARTICLE') != '0':
        for i in range(1, len(toks) - 1):
            t, n_ = toks[i], toks[i + 1]
            if (t.surface == 'ば' and t.pos == '助詞' and (t.pos_sub or '').startswith('接続助詞') and t.end == n_.start
                    and n_.pos == '助詞' and n_.surface in ('は', 'が', 'を', 'に', 'の', 'で', 'と', 'へ')
                    and toks[i - 1].pos in ('動詞', '助動詞', '形容詞') and toks[i - 1].end == t.start):
                if (n_.surface == 'と' and os.environ.get('CN_POS_SEQ_BA_TO_QUOTE') != '0' and i + 2 < len(toks)
                        and toks[i + 2].pos == '動詞' and toks[i + 2].start == n_.end):
                    # 〜ればと＋動詞（できればと思う・間に合えばと願う）は、ば の節を と で引く普通の言い方
                    # （2026-12-03 うにの誤判定タブ）。CN_POS_SEQ_BA_TO_QUOTE=0 で前のまま
                    continue
                out.append((t.start, n_.end, f'「ば」のすぐ後ろに「{n_.surface}」は続きません'))
    # (ab) 名詞のすぐ後ろの、語幹の無い形容詞の切れ端（地理｜く｜なって: 解析は くい の活用と読む）。形容詞の語尾を打った
    # 所が名詞に変換された跡（足りなく → 地理く）。子供くい（食い）のように くい そのものは除く（正しい文 8000 行で当たり0）。
    # 2026-11-29 補正担当。CN_POS_SEQ_KUI_STUB=0 で見ない
    if os.environ.get('CN_POS_SEQ_KUI_STUB') != '0':
        for i in range(1, len(toks)):
            t, p_ = toks[i], toks[i - 1]
            if (t.pos == '形容詞' and t.base_form == 'くい' and t.surface != 'くい' and p_.pos == '名詞'
                    and p_.end == t.start):
                out.append((p_.start, t.end, f'「{p_.surface}」のすぐ後ろに「{t.surface}」は続きません'))
    # (n) 行（文）の終わりの接続詞で、前が 格助詞＋名詞（連絡を｜四肢｜また）
    if os.environ.get('CN_POS_SEQ_ENDCONJ') != '0':
        for i, t in enumerate(toks):
            nxt = toks[i + 1] if i + 1 < len(toks) else None
            if (t.pos == '接続詞' and (nxt is None or nxt.surface in _STOP) and i >= 2
                    and toks[i - 1].pos == '名詞' and toks[i - 2].pos == '助詞'
                    and (toks[i - 2].pos_sub or '').startswith('格助詞')):
                out.append((toks[i - 1].start, t.end, f'文の終わりの「{t.surface}」は前の語とつながりません'))
    for i, t in enumerate(toks):
        p = toks[i - 1] if i else None
        if p is None or p.end != t.start:
            continue
        if t.surface == 'ん' and t.pos == '名詞' and (t.pos_sub or '').startswith('非自立') and p.pos == '名詞' and _wordish(p.surface):
            out.append((t.start, t.end, f'「{p.surface}」のすぐ後ろに「ん」は続きません'))
        elif (p.pos == '助詞' and (p.pos_sub or '').startswith('終助詞') and p.surface in ('よ', 'ね', 'わ', 'ぞ', 'ぜ')
              and t.pos == '助詞' and t.pos_sub == '接続助詞' and t.surface in ('て', 'で')):
            out.append((p.start, t.end, f'「{p.surface}」のすぐ後ろに「{t.surface}」は続きません'))
        elif (len(t.surface) == 1 and 'ァ' <= t.surface <= 'ヶ' and t.pos == '名詞' and p.pos == '助詞'
              and (p.pos_sub or '').startswith('格助詞') and i + 1 < len(toks) and toks[i + 1].start == t.end
              and toks[i + 1].pos == '動詞' and (toks[i + 1].pos_sub or '').startswith('自立')):
            out.append((t.start, t.end, f'「{p.surface}」と「{toks[i + 1].surface}」の間の「{t.surface}」は語になりません'))
        elif (t.surface in ('ので', 'のに') and t.pos == '助詞' and t.pos_sub == '接続助詞' and p.pos == '名詞'
              and not (p.pos_sub or '').startswith('非自立') and os.environ.get('CN_POS_SEQ_NODE') != '0'
              and not (t.surface == 'ので' and '副詞可能' in (p.pos_sub or '')
                       and os.environ.get('CN_POS_SEQ_NODE_TIME') != '0')):
            # (l) 名詞のすぐ後ろの接続助詞 ので・のに（な・だ を挟まない: 台所｜ので）
            # 時を表す名詞（今・昨日・前）の ので は「今の（物）で」と読める（今ので最後）。CN_POS_SEQ_NODE_TIME=0 で前のまま
            out.append((p.start, t.end, f'「{p.surface}」のすぐ後ろに「{t.surface}」は続きません'))
        elif (p.pos == '動詞' and _all_hira(p.surface) and getattr(p, 'infl_form', '') not in ('連用形', '連用タ接続', '')
              and ((t.pos == '助詞' and (t.pos_sub or '').startswith('接続助詞')
                    and t.surface in ('て', 'で', 'たり', 'だり', 'ても', 'でも'))
                   or (t.pos == '助動詞' and t.base_form == 'た'))
              and p.end == t.start and i >= 2 and toks[i - 2].end == p.start and toks[i - 2].pos in ('名詞', '連体詞')
              and not ((p.base_form or '').endswith('する') and p.surface.endswith('し'))
              and os.environ.get('CN_POS_SEQ_TE_FORM') != '0'):
            # (s) 名詞・連体詞のすぐ後ろの平仮名の動詞が連用形でないのに て・た が付く（自転車｜くやめ｜て・この｜ぼ｜た）
            # 2026-11-25 補正担当、うに タイピング検査・Fable 5.2。正しい文4000行で当たり0
            out.append((p.start, t.end, f'「{p.surface}」のすぐ後ろに「{t.surface}」は続きません'))
        elif (t.surface == 'まで' and t.pos == '助詞' and p.pos == '助動詞' and p.base_form == 'た' and p.end == t.start
              and (i + 1 == len(toks) or toks[i + 1].pos == '記号')
              and os.environ.get('CN_POS_SEQ_TA_MADE') != '0'):
            # (t) 過去の た のすぐ後ろの まで で文が切れる（疲れていた｜まで｜、: ので の1打違いかもしれない）
            # 2026-11-25 補正担当、うに タイピング検査・Fable 5.2。正しい文4000行で当たり0。したまでだ は続く語で除く
            out.append((p.start, t.end, f'「{p.surface}」のすぐ後ろの「まで」で文が切れています（「ので」の打ち違いかもしれません）'))
        elif (t.surface == 'を' and t.pos == '助詞' and p.pos == '動詞' and (p.pos_sub or '').startswith('自立')
              and getattr(p, 'infl_form', '') == '基本形' and os.environ.get('CN_POS_SEQ_VO') != '0'
              and not (i + 1 < len(toks) and toks[i + 1].base_form in ('得る', '得'))
              and not _names_command(toks, i)):
            # (m) 自立の動詞の終止形のすぐ後ろの を（の を挟まない: 行く｜を｜出した。〜するを得ない は除く）
            out.append((p.start, t.end, f'「{p.surface}」のすぐ後ろに「を」は続きません'))
        elif (t.surface in ('ください', '下さい') and t.pos == '動詞' and p.pos == '助詞'
              and (p.pos_sub or '').startswith('副助詞') and p.surface in ('だって', 'でも', 'さえ', 'こそ', 'すら')
              and os.environ.get('CN_POS_SEQ_KUDASAI') != '0'):
            # (o) 副助詞のすぐ後ろの ください（て・を を挟まない: つて｜だって｜ください）
            out.append((p.start, t.end, f'「{p.surface}」のすぐ後ろに「{t.surface}」は続きません'))
        elif t.surface == 'う' and t.pos == '助動詞' and p.pos == '名詞' and _wordish(p.surface):
            out.append((t.start, t.end, f'「{p.surface}」のすぐ後ろに「う」は続きません'))
        elif (p.pos == '接続詞' and t.pos == '助詞' and (t.pos_sub or '').startswith('格助詞') and t.surface != 'って'
              and not (t.surface in ('という', 'といった', 'とは') and os.environ.get('CN_POS_SEQ_TOIU') != '0')
              and not (len(p.surface) >= 2 and all('一' <= c <= '鿿' for c in p.surface))
              and not _also_common_noun(p.surface)):
            # 一方で（名詞の使い方）・だからって は除く。辞書が一般名詞としても持つ語（ただ＋で: 無料の意味）も除く
            out.append((p.start, t.end, f'接続詞「{p.surface}」のすぐ後ろに「{t.surface}」は続きません'))
        elif (p.pos == '助動詞' and p.surface == 'ます' and t.surface in ('は', 'を', 'に', 'の') and t.pos == '助詞'
              and (i + 1 == len(toks) or toks[i + 1].surface in _STOP)
              # 〜ますの「…」（言い方そのものを名前に挙げて、その中の字を言う書き方）は除く（2026-11-22 補正担当、
              # うに 誤判定タブの正しい文）。CN_POS_SEQ_MASU_QUOTE=0 で前のまま
              and not (t.surface == 'の' and i + 1 < len(toks) and toks[i + 1].start == t.end
                       and str(toks[i + 1].pos_sub or '') == '括弧開'
                       and os.environ.get('CN_POS_SEQ_MASU_QUOTE') != '0')):
            out.append((p.start, t.end, f'「ます」のすぐ後ろに「{t.surface}」は続きません'))
    # (p) 動詞に付く助動詞が名詞・助詞のすぐ後ろ（相談｜た・駆使｜まし・まで｜る）。
    # 正しい文1,004行と例文（Tatoeba）8万文で当たり0〜1・作った誤字の文で約45（2026-11-07）
    if os.environ.get('CN_POS_SEQ_AUX') != '0':
        for i, t in enumerate(toks):
            p = toks[i - 1] if i else None
            if p is None or p.end != t.start or any(a < t.end and p.start < b for a, b, _ in out):
                continue
            ps = p.pos_sub or ''
            if t.pos == '助動詞' and ((t.surface == 'た' and p.pos == '名詞' and not ps.startswith('数'))
                                     or (t.surface in ('ます', 'まし', 'ませ') and p.pos == '名詞')
                                     or (t.surface in _VAUX and p.pos == '助詞' and p.surface not in ('て', 'で', 'だけ', 'って')
                                         and t.surface != 'た' and (t.surface != 'つ' or (ps.startswith('格助詞') and p.surface != 'の'))
                                         and not (t.surface == 'まし' and (i + 1 == len(toks) or toks[i + 1].surface in _STOP)))) \
                    and not (t.surface == 'た' and any('ァ' <= c <= 'ヺ' for c in p.surface)):
                # て・で＋ます（知ってます）、片仮名の入った語＋た（キレた）、あなたがた・よりはまし は除く
                out.append((p.start, t.end, f'「{p.surface}」のすぐ後ろに「{t.surface}」は続きません'))
    # (q) 行（文）の終わりで、を のすぐ後ろの名詞で終わる（絵を｜民）・(s) 自立の動詞の終止形＋名詞で終わる（持つ｜抵抗）。
    # (r) 助詞のすぐ後ろの ずつ（は｜ずつ｜と: 大きい つ の打ち違い）。例文（Tatoeba）6千文で (q)(r) 0・(s) 2（2026-11-07）
    if os.environ.get('CN_POS_SEQ_END_NOUN') != '0':
        def _end_after(k):
            return k + 1 >= len(toks) or (toks[k + 1].surface in ('。', '！', '？', '!', '?') and k + 2 >= len(toks))
        for i, t in enumerate(toks):
            p = toks[i - 1] if i else None
            if p is None or p.end != t.start or any(a < t.end and p.start < b for a, b, _ in out):
                continue
            ps, ts = p.pos_sub or '', t.pos_sub or ''
            if (t.pos == '名詞' and ts.split(':')[0] in ('一般', 'サ変接続') and _end_after(i)
                    and ((p.surface == 'を' and p.pos == '助詞'
                          # を＋サ変の名詞で終わる（機能を追加・設定を変更）は、する を略したメモ・見出しの正しい形
                          # （2026-11-09 うに 未解決タブの誤判定の行）。CN_POS_SEQ_WO_SAHEN=0 で前のまま
                          and not (ts.startswith('サ変接続') and os.environ.get('CN_POS_SEQ_WO_SAHEN') != '0'))
                         or (p.pos == '動詞' and ps.startswith('自立') and getattr(p, 'infl_form', '') == '基本形'
                             and len(t.surface) >= 2 and not _familiar_end_noun(t.surface)))):
                out.append((p.start, t.end, f'「{p.surface}」のすぐ後ろの「{t.surface}」で文が終わります'))
            elif t.surface == 'ずつ' and t.pos == '助詞' and p.pos == '助詞':
                out.append((p.start, t.end, f'「{p.surface}」のすぐ後ろに「ずつ」は続きません'))
            elif (os.environ.get('CN_POS_SEQ_NOUN_TE') != '0' and t.pos == '助詞'
                  and ((t.surface == 'て' and p.pos == '名詞'
                        and ps.split(':')[0] not in ('形容動詞語幹', '非自立', '接尾', '代名詞'))
                       or (p.surface in ('が', 'を') and ps.startswith('格助詞') and ts.startswith('格助詞')
                           and t.surface in ('と', 'に', 'で', 'を', 'が')))):
                # (t) 名詞のすぐ後ろの接続助詞 て（待つ｜手｜て・億｜就｜て）・(u) が・を のすぐ後ろの格助詞（手紙が｜と｜説いた）。
                # 例文 Tatoeba 6千文で当たり0（2026-11-07）
                out.append((p.start, t.end, f'「{p.surface}」のすぐ後ろに「{t.surface}」は続きません'))
    try:
        import kana_rules
        for k, why in kana_rules.bad_spots(line):
            if why in ('続き', '濁点') and not any(x <= k < y for x, y, _ in out):
                a0 = k - 1 if why == '続き' and k > 0 else k
                out.append((a0, k + 1, '小書きの字が前の字に続きません' if why == '続き' else '「゛」「゜」の付く字がありません'))
    except Exception:
        pass
    # (d) 開きの無い閉じ括弧（前の行から続く括弧は行末か直後が句読点のことが多いので、前後に文字が続くものだけ）
    pairs = {'）': '（', ')': '(', '」': '「', '』': '『', '】': '【', '］': '［'}
    depth = {}
    for k, c in enumerate(line):
        if c in pairs.values():
            depth[c] = depth.get(c, 0) + 1
        elif c in pairs:
            o = pairs[c]
            if depth.get(o, 0):
                depth[o] -= 1
            elif os.environ.get('CN_POS_SEQ_CLOSE_BRACKET') != '0' and k > 0 and k + 1 < len(line) \
                    and line[k + 1] not in _STOP and line[k - 1] not in _STOP \
                    and not any(a <= k < b for a, b, _ in out) \
                    and not (os.environ.get('CN_POS_SEQ_CLOSE_LISTED') != '0'
                             and line[k - 1] in '/／・、，,' and line[k + 1] in '/／・、，,'):
                # 区切り（/・、）に挟まれた閉じ括弧は、記号を並べた一覧の1つ（、/。/）/)）。2026-12-06 補正担当、写しのタブの
                # 正しい文。CN_POS_SEQ_CLOSE_LISTED=0 で前のまま
                out.append((k, k + 1, f'「{c}」の前に「{o}」がありません'))
    return out


# 操作の名前（メニューの項目・ボタン）を選ぶ・押す動詞。動詞の終止形＋を の後ろにこれが来る（消すを選ぶ・
# 保存するをクリック）なら、動詞は項目の名前として書かれている
_PICK_VERBS = ('選ぶ', '押す', '選択', 'クリック', 'タップ', '実行', '指定', 'チェック')


def _names_command(toks, i):
    """toks[i] の を の後ろが、項目を選ぶ・押す動詞（選びます・押す・クリックする）なら True（2026-11-09 うに 誤判定:
    右クリックして消すを選びます の 消す を 外科 にしていた）。CN_POS_SEQ_VO_COMMAND=0 で前のまま。"""
    if os.environ.get('CN_POS_SEQ_VO_COMMAND') == '0' or i + 1 >= len(toks):
        return False
    n = toks[i + 1]
    if (n.base_form or n.surface) in _PICK_VERBS or n.surface in _PICK_VERBS:
        return True
    # 操作・参照を表す サ変の名詞＋する（参照してください・確認します）も同じ。画面の機能名（取り込む）を括弧なしで
    # 書いて を で受ける書き方（2026-11-15 全体評価: 未解決タブ37行目は正しい文）。CN_POS_SEQ_VO_SAHEN=0 で前のまま
    if (os.environ.get('CN_POS_SEQ_VO_SAHEN') != '0' and n.pos == '名詞' and (n.pos_sub or '').startswith('サ変接続')
            and i + 2 < len(toks) and toks[i + 2].pos == '動詞' and toks[i + 2].base_form == 'する'
            and toks[i + 2].start == n.end):
        return True
    return False


def _in_world_kana_word(line, a, b, dict_index):
    """[a, b) を含むひらがなの連続が、まるごと世の中の語の読み（とんかつ: 解析は とん｜かつ と割る）か。"""
    if dict_index is None or os.environ.get('CN_POS_SEQ_WORLD_KANA') == '0':
        return False
    i, j = a, b
    if not _hira(line[a:b]):
        return False
    while i > 0 and _hira(line[i - 1]):
        i -= 1
    while j < len(line) and _hira(line[j]):
        j += 1
    run = line[i:j]
    try:
        # 連続の頭から、または尾までの、[a, b) を覆う3字以上の語の読み
        for x in range(i, a + 1):
            for y in range(max(b, x + 3), j + 1):
                if (x == i or y == j) and dict_index.is_world_reading(line[x:y]):
                    return True
    except Exception:
        return False
    return False


def _left_alone(line, decisions):
    """紫を立てない所: 記述の対象（「〜」と入力します 等・literal_examples）と、うにさんが「もう直さない」と決めた文字列
    （decisions.left_alone_texts・決めた側が上）。"""
    out = []
    try:
        import literal_examples
        out += list(literal_examples.protected_ranges(line))
    except Exception:
        pass
    try:
        for w in (decisions.left_alone_texts() if decisions is not None else ()):
            if not w:
                continue
            k = line.find(w)
            while k >= 0:
                out.append((k, k + len(w)))
                k = line.find(w, k + 1)
    except Exception:
        pass
    return out


def mark_line(line, result, dict_index=None, decisions=None):
    if os.environ.get('CN_POS_SEQ_ODD') == '0' or not isinstance(result, dict):
        return result
    if (result.get('corrected') or line) != line:
        return result
    try:
        del _TE_SUFFIX_SPANS[:]
        if len(INTERJ_SPANS) > 64:
            INTERJ_SPANS.clear()
        found = spots(line)
    except Exception:
        return result
    te_suffix = list(_TE_SUFFIX_SPANS)
    # かなの語の読みの中に立った印は外す（このお店でとんかつを: とん｜かつ＋を・2026-11-07 例文 Tatoeba）
    found = [f for f in found if not _in_world_kana_word(line, f[0], f[1], dict_index)]
    keep = _left_alone(line, decisions)
    found = [f for f in found if not any(x < f[1] and f[0] < y for x, y in keep)]
    taken = [tuple(x[:2]) for x in list(result.get('odd_spans') or ()) + list(result.get('unsure_spans') or ())]
    add = [(a, b, why) for a, b, why in found if not any(x < b and a < y for x, y in taken)]
    if not add:
        return result
    out = dict(result)
    out['odd_spans'] = sorted(set(taken) | {(a, b) for a, b, _ in add}) if not result.get('unsure_spans') else \
        list(result.get('odd_spans') or ()) + [(a, b) for a, b, _ in add]
    out['odd_reasons'] = list(result.get('odd_reasons') or ()) + add
    q = [(a, b) for a, b, _ in add if (a, b) in te_suffix]
    if q:
        # (q) は打ち違いの所が決まらない（て の前の動詞か・て の数か・接尾か）。1打の戻しを当てると て を1つ消して
        # 別の文にする（着せてて系→着せて時計）ので、読み直しを当てない（te_dropped と同じ face_doubt_spans）
        out['face_doubt_spans'] = list(result.get('face_doubt_spans') or ()) + q
    return out


def _also_common_noun(surface):
    """辞書がこの表記を一般名詞としても持つか（ただ: 接続詞・副詞・名詞）。CN_POS_SEQ_CONJ_NOUN=0 で前のまま（偽）。
    2026-11-09 補正担当の正しい文の試し（ただで差し上げます）。"""
    if os.environ.get('CN_POS_SEQ_CONJ_NOUN') == '0':
        return False
    try:
        from morphology import dictionary_inflections
        return any(r[0].startswith('名詞,一般') for r in (dictionary_inflections(surface) or ()))
    except Exception:
        return False
