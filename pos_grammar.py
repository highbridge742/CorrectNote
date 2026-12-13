# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# Copyright (C) 2026 Takahashi Yuu
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

"""
**品詞と活用の文法**（項目48-KS・2026-08-29）。

うにさんの指定（2026-08-29）:

    「文節の末尾が「い」だからイ形容詞、「な」だからナ形容詞、
      ウ段だから動詞。補助動詞には「て」が付く。
      名詞を認識したから、うしろに助詞がくる可能性を予測したり、
      品詞を判定したり、品詞の組み合わせとしての予測など
      動いていますか？無ければ検討してください。
      名詞、代名詞、副詞、連体詞、接続詞、感動詞、助詞は
      文の形が変わりません」

いままで、かな連続の「説明が付くか」（`corrector._kana_run_explained`）
は**語の表と機能語の表を敷き詰めるだけ**で、**活用を知らなかった**。
だから

    入り**ます** ・ 震え**ているように** ・ 早**くなったので**

のような**述語の尻尾**（漢字の語幹に続く活用語尾＋助動詞の連なり）が
「説明できない」になり、**異様の判定に使えなかった**（False の 85% が
正しい日本語・2026-08-28 の実測）。

ここでは、うにさんの挙げた文法をそのまま**閉じた類**として持つ:

    ・活用語尾の段（い段=連用形・あ段=未然形・え段=仮定形/一段語幹・
      ウ段=終止連体形・お段+う=意向形・っ/ん=音便）
    ・助動詞の**接続**（ます は連用形に、ない は未然形に、
      た/て は音便形に付く）
    ・**て + 補助動詞**（ている・ておく・てしまう・てもらう…は、
      て の後ろで動詞がもう一度活用を始める）
    ・イ形容詞の活用（い・く・くて・かった・ければ・さ・そう）
    ・語の表からの活用推定——**表の語が「い」で終わればイ形容詞、
      ウ段で終われば動詞**とみなし、語幹＋活用形も語として認める
      （わるい → わるかった、もどる → もどった）。ただし同梱辞書が
      形容動詞と示す語はイ形容詞にしない（48-VU）。同形のイ形容詞は残す
    ・形の変わらない品詞（名詞・代名詞・副詞・連体詞・接続詞・
      感動詞・助詞）は**表との完全一致**でそのまま置ける

**判定の向き**: この文法は**「説明が付く＝異様ではない」side にだけ**
使う（許す向き。多めに許しても、正しい文を守る側に倒れるだけ）。
説明が付かないことは「異様」の**必要条件**であって、単独の証拠には
しない——`odd_kana_spans` の敷居（長さ・繰り返しの形）と組で使う。

表は増やさない: 語は `oddness` の表（seed_japanese 778,340語）を
借り、機能語は `corrector` の名簿を借りる。**ここに在るのは
「つなぎ方」（文法）だけ**で、同じ意味の名簿を2つ作らない（決まり）。
"""

# 五十音の段（活用語尾に立つもの。ぢ・づ は現代仮名では稀だが含める）
_DAN_I = 'いきぎしじちぢにひびぴみり'      # 連用形（買い・書き・押し）
_DAN_A = 'あかがさざただなはばぱまやらわ'   # 未然形（買わ・書か・押さ）
_DAN_E = 'えけげせぜてでねへべぺめれ'      # 仮定形・一段語幹（書け・見え）
_DAN_U = 'うくぐすずつづぬふぶぷむゆる'    # 終止・連体形（買う・書く）
_DAN_O = 'おこごそぞとどのほぼぽもよろ'    # 意向形（買お+う・書こ+う）

# 五段の行（辞書形の末尾 → 未然/連用/仮定/意向の字と音便の字）。
# 「ウ段だから動詞」——表の語がウ段で終わっていたら、この行で
# 活用した形も同じ語とみなす（もどる → もどり・もどっ・もどれ）。
_GODAN_ROW = {
    'う': ('わ', 'い', 'え', 'お', 'っ'),
    'く': ('か', 'き', 'け', 'こ', 'い'),
    'ぐ': ('が', 'ぎ', 'げ', 'ご', 'い'),
    'す': ('さ', 'し', 'せ', 'そ', ''),
    'ず': ('ざ', 'じ', 'ぜ', 'ぞ', ''),
    'つ': ('た', 'ち', 'て', 'と', 'っ'),
    'づ': ('だ', 'ぢ', 'で', 'ど', 'っ'),
    'ぬ': ('な', 'に', 'ね', 'の', 'ん'),
    'ふ': ('は', 'ひ', 'へ', 'ほ', ''),
    'ぶ': ('ば', 'び', 'べ', 'ぼ', 'ん'),
    'ぷ': ('ぱ', 'ぴ', 'ぺ', 'ぽ', ''),
    'む': ('ま', 'み', 'め', 'も', 'ん'),
    'ゆ': ('', '', '', '', ''),
    'る': ('ら', 'り', 'れ', 'ろ', 'っ'),
}

# 敬称（名前の後ろに付く閉じた類）。`うにさんの` を名前と見るため。
_HONORIFICS = ('さん', 'さま', 'くん', 'ちゃん')

# 助詞は**置ける場所で分ける**（うにさんの「文の間だから助詞」）。
# 格助詞・係助詞は語のあとに付くが、終助詞（ね・よ・わ…）は
# **述語が閉じたあと**にしか立てない。1つの名簿（PARTICLES_1CHAR）で
# どこにでも置くと `わ|くわ|うし|ながら` のような読み方まで通ってしまう
# （実測: `わくわうし` が説明できてしまい、的を取りこぼした）。
_CASE_PARTICLES = frozenset('はがをにでとものへやか')
_FINAL_PARTICLES = frozenset('ねよさなぞぜわかも')

# 名詞の述語（名詞＋だ・です——形の変わらない品詞が述語になる形）
_NOUN_PRED = (
    ('だ', 'END'), ('です', 'END'), ('でした', 'END'), ('だった', 'TA'),
    ('だろう', 'END'), ('でしょう', 'END'), ('なら', 'END'),
    ('な', 'Bf'),                    # ナ形容詞の連体形（きれいな＋名詞）
)

# 助詞の追加ぶん（`corrector.PARTICLES_MULTI` に無い閉じた類）
_EXTRA_PARTICLES = frozenset((
    'ばかり', 'ぐらい', 'くらい', 'なんて', 'なんか', 'ずつ', 'すら',
    'やら', 'かな', 'っけ', 'とか', 'って', 'のみ',
    # **念押しの終助詞**（項目48-OU・2026-09-03。`だからってば`・
    # `私ったら`）。閉じた類
    'ってば', 'ったら',
    # 限りの副助詞 きり（ふたりきりで・それきり。2026-11-27 補正担当、例文 Tatoeba の正しい文 少女とふたりきりで に紫）
    'きり',
))

# 機能語の追加ぶん（corrector の名簿に無い閉じた類。**ここに足しても
# 補正の答えは変わらない**——この文法は印の判定にしか使わないため）
_EXTRA_FUNCS = frozenset((
    'どちら', 'こちら', 'そちら', 'あちら',      # 指示語の漏れ
    'してる', 'してた', 'してて',                # ている の縮み（話し言葉）
    # かなで書く副詞（**副詞＋名詞** は普通の並びなので、語×語の
    # 「直接つなげない」の外に出す。まず会議から・ほぼ全部）
    'まず', 'ほぼ', 'ごく', 'おそらく', 'ようやく', 'いったん',
    'たしかに', 'まさに', 'もともと',
    # する の文語の形（何をすべきか・せざるを得ない・2026-11-07 例文 Tatoeba の正しい文で紫）
    'すべき', 'すべきだ', 'すべきか', 'すべきで', 'せざる', 'せざるを', 'せざるをえない', 'せざるをえなかった',
    'するべき', 'するべきだ', 'するべきか', 'するべきで',
    # 話し言葉の決まった言い方（ごめんね・そしたら・もせずに・によらず・するなよ・どうするんだ・しっぱなし: 2026-11-07
    # 例文 Tatoeba の正しい文で紫）
    'ごめんね', 'ごめんなさい', 'そしたら', 'せずに', 'もせずに', 'によらず', 'によらない', 'じゃだめ', 'だめだ',
    'だめです', 'するなよ', 'やめなよ', 'なよ', 'どうするんだ', 'どうしよう', 'っぱなし', 'しっぱなし', 'やるべき',
))

# **1字の語幹を許す基本動詞**（なる・ある・いる・おる・でる・みる・ねる）。
# 語幹1字の活用推定を全部許すと `ひ|ら|ん`（干る の未然＋ん）のような
# 読み方で的を取りこぼすので、**閉じた白名簿**にする。
_BASIC_STEMS_1 = frozenset('なあいおでみね')

# 一段活用でありうる語幹の末尾（い段・え段——見る・食べる）。
# ウ段など他の段で終わる語幹の「る」は五段（ゆする・かえる…は
# 語幹末で分かれる。`ゆす|る` を一段と見て `ゆすかりた` を
# 「語幹＋借りた」と読んでしまった・実測）。
_ICHIDAN_TAIL = frozenset(_DAN_I + _DAN_E)

_TABLES = None


def _load_tables():
    """機能語の名簿は `corrector` から借りる（1回だけ・循環なし）。"""
    global _TABLES
    if _TABLES is not None:
        return _TABLES
    import corrector as C
    try:
        import oddness as O
        words = O._load() or frozenset()
    except Exception:
        words = frozenset()
    funcs = (set(C.PARTICLES_MULTI) | set(C.AUXILIARY_TAILS)
             | set(C.DEMONSTRATIVES) | set(C.FUNCTION_NOUNS)
             | set(C.BASIC_VERB_FORMS) | set(C.CONNECTIVES)
             | set(_EXTRA_PARTICLES) | set(_EXTRA_FUNCS)
             | {'よい', 'いい', 'ない'})
    funcs = {x for x in funcs if len(x) >= 2}
    global _VFUNCS, _ATAILS, _FNOUNS
    _VFUNCS = frozenset(x for x in C.BASIC_VERB_FORMS if len(x) >= 2)
    _ATAILS = frozenset(x for x in C.AUXILIARY_TAILS if len(x) >= 2)
    _FNOUNS = frozenset(x for x in C.FUNCTION_NOUNS if len(x) >= 2)
    _TABLES = (words, funcs, _CASE_PARTICLES)
    return _TABLES


# --- 活用のオートマトン ---------------------------------------------
#
# 状態:
#   Bf   語の頭に立てる位置（文節の頭・機能語のあと）
#   Bw   語を置いた直後（**語と語は直接つなげない**・項目48-IS の決まり
#        のまま。ただし活用する語＝動詞・形容詞は 副詞＋動詞 のように
#        直接続くので、活用の入口だけは許す）
#   S    漢字の語幹の直後（活用語尾がここから始まる）
#   R    連用形のあと（ます・た・て・たい が付ける）
#   MZ   未然形のあと（ない・ぬ・ん・ず・れる・せる）
#   E    仮定形・一段語幹のあと（る・れば・ば・ない・られる・ます…）
#   TSU  促音便（っ）のあと（た・て・たら・たり）
#   N    撥音便（ん）のあと（だ・で）
#   TE   て形のあと（**補助動詞がもう一度活用を始める**・GEN を通す）
#   TA   た形のあと（ら・り・そのまま終わり）
#   IST  イ形容詞の語幹のあと（い・く・くて・かった・ければ・さ・そう）
#   SOU  そう（様態）のあと（だ・です・に・な）
#   END  述語が閉じた（助詞・終助詞・です が付ける）
#   K    **1字の格助詞の直後**（項目48-RZ・2026-09-06）。END と同じ
#        ものが付けるが、次の文節の頭に**もう1つ格助詞**は置けない
#        （`もみ|と|に|もどります`——と の直後の に）。`Bk` へ ε
#   Bk   格助詞の直後の文節の頭。Bf と同じだが、が・を・に・へ・で
#        （1字の格助詞）は置けない。は・も（係助詞）・の・と（へと・
#        引用の と）は置ける
#
# 受け入れ: 連続の終わりに Bf/Bw/END/TA/TE/R/E/K/Bk で立っていること。
# （MZ・TSU・N・IST・S の途中では終われない——「〜かっ」は語ではない）

_PIECES = {
    'R': (
        ('ます', 'END'), ('ませ', 'END'), ('ました', 'TA'), ('まして', 'TE'),
        ('ません', 'END'), ('ませんでした', 'END'), ('ましょう', 'END'),
        ('ますまい', 'END'), ('まい', 'END'),
        ('た', 'TA'), ('て', 'TE'), ('た', 'IST'),      # たい はイ形容詞
        ('そう', 'SOU'), ('ながら', 'END'), ('つつ', 'END'),
        # 連用形＋がち（遅刻しがちだ・忘れがちな）は そう と同じく だ・な・に が続く（2026-11-28 補正担当・例文の正しい文）
        ('がち', 'SOU'),
        ('すぎ', 'E'),  # 48-AGP: continuative + excess, retaining ichidan endings
        ('なさい', 'END'), ('なさいます', 'END'), ('なさら', 'MZ'),
        ('なさっ', 'TSU'), ('なさる', 'END'),
        ('やす', 'IST'), ('にく', 'IST'), ('づら', 'IST'), ('がた', 'IST'),
        ('うる', 'END'), ('え', 'E'),    # 得る（可能）: 取り得る・あり得ない（48-SX）
        ('ちゃう', 'END'), ('ちゃっ', 'TSU'), ('ちゃい', 'R'),
        ('じゃう', 'END'), ('じゃっ', 'TSU'),
        # **ら抜き**（項目48-OU・2026-09-03）。一段の語幹末（E）にも
        # 同じ表が足されるので、`食べ＋れ＋る`・`見＋れ＋ます`・
        # `決め＋れ＋ない` が説明できる。**五段は可能動詞（書ける）が
        # 既に E で立つ**ので、ここは触らなくても届く
        ('れ', 'E'),
    ),
    'MZ': (
        ('な', 'IST'), ('ぬ', 'END'), ('ん', 'END'), ('ず', 'END'),
        ('ずに', 'END'), ('れ', 'E'), ('せ', 'E'), ('んとす', 'END'),
        ('され', 'E'), ('さ', 'E'),        # 使役・使役受身（待た**され**ます）
    ),
    'E': (
        ('る', 'END'), ('れば', 'END'), ('ば', 'END'), ('ろ', 'END'),
        ('よ', 'END'), ('よう', 'END'), ('られ', 'E'), ('させ', 'E'),
        ('な', 'IST'), ('ず', 'END'), ('ずに', 'END'), ('まい', 'END'),
        ('ん', 'END'), ('んとす', 'END'),
    ),
    'TSU': (
        ('た', 'TA'), ('たら', 'END'), ('たり', 'END'), ('て', 'TE'),
        # **ておく → とく**（項目48-OU・2026-09-03。話し言葉として
        # 決まった縮約。`やっとく`・`書いとく`）。`と` は て＋お の
        # 融合で、そのあとは おく（か行五段）の活用がそのまま続く
        ('とく', 'END'), ('とけ', 'E'), ('とか', 'MZ'), ('とき', 'R'),
        ('とい', 'TSU'), ('とこう', 'END'),
    ),
    'N': (
        ('だ', 'TA'), ('で', 'TE'),
        # **でおく → どく**（撥音便の側。`読んどく`）
        ('どく', 'END'), ('どけ', 'E'), ('どか', 'MZ'), ('どき', 'R'),
        ('どい', 'TSU'), ('どこう', 'END'),
    ),
    # **て形のあとの補助動詞**（項目48-OU）。`_gen_steps` が活用の
    # 入口（る・た・て・ん…）を出すので、ここに足すのは
    # **そこで作れない形**だけ:
    #   い抜き（ている → てる）の ます・ません・ない・なかった
    #   ていく → てく の きます・こう
    'TE': (
        ('ます', 'END'), ('ました', 'TA'), ('ません', 'END'),
        ('ませんでした', 'END'), ('な', 'IST'), ('なかった', 'TA'),
        # The omitted i of te-iru keeps its past and connective endings.
        # Negative -nai enters the adjective grammar at its stem -na.
        ('た', 'TA'), ('て', 'TE'),
        ('なけれ', 'E'), ('きます', 'END'), ('こう', 'END'),
        # **ているの → てんの**（項目48-PS・2026-09-03）。
        # `し**てんの**`・`やっ**てんの**`・`食べ**てんの**` は正しい口語。
        # これが無いと `してんの` が説明できず、芯の再構築が
        # **`進展の`** にしていた（初期で実測）。
        ('んの', 'END'), ('んのか', 'END'), ('んだ', 'END'),
        ('んです', 'END'), ('んですか', 'END'),
        # ているんだろう → てんだろ（残ってんだろ）・て＋やる（殴ってやる・泊めてやるよ。や は1字の語幹の白名簿に
        # 無いので、て の後ろの補助動詞としてだけ読む）・て＋みな＋よ（してみなよ）。2026-11-07 例文 Tatoeba の正しい文
        ('んだろ', 'END'), ('んだろう', 'END'),
        ('やる', 'END'), ('やろう', 'END'), ('やった', 'TA'), ('やって', 'TE'), ('やれ', 'E'), ('やり', 'R'),
        ('やら', 'MZ'), ('みなよ', 'END'), ('みな', 'END'),
    ) + ((
        # て＋終助詞の よ（やめてよ・まってよ・食べてよね）は頼む言い方の普通の形（2026-11-20 補正担当の例文の
        # 正しい文）。CN_POS_TE_YO=0 で前のまま
        ('よ', 'END'), ('よね', 'END'), ('よお', 'END'), ('よー', 'END'),
    ) if __import__('os').environ.get('CN_POS_TE_YO') != '0' else ()) + ((
        # て＋間投の さ（多すぎてさ、・食べてさ）も話し言葉の普通の形（2026-11-20 補正担当の例文の正しい文: てさ を たさ に
        # 替えていた）。CN_POS_TE_SA=0 で前のまま
        ('さ', 'END'), ('さあ', 'END'), ('さー', 'END'),
    ) if __import__('os').environ.get('CN_POS_TE_SA') != '0' else ()),
    'TA': (
        ('ら', 'END'), ('り', 'END'),
    ),
    'IST': (
        ('い', 'END'), ('く', 'Bf'), ('くて', 'TE'), ('かった', 'TA'),
        ('かったら', 'END'), ('ければ', 'END'), ('かろう', 'END'),
        ('さ', 'Bw'), ('そう', 'SOU'), ('すぎ', 'E'), ('さすぎ', 'E'),
    ),
    'SOU': (
        ('だ', 'END'), ('です', 'END'), ('でした', 'END'),
        ('に', 'Bf'), ('な', 'Bf'),
    ),
    'END': (
        ('し', 'END'), ('です', 'END'), ('でしょう', 'END'),
        ('だろう', 'END'), ('まい', 'END'), ('らし', 'IST'),
        ('みたい', 'END'), ('って', 'END'),
        # 用言の終わりの形＋準体の ん＋だ・です（しているんだ・行くんです・食べるんでしょう）。の の話し言葉の形。
        # これが無いと する・いる の後ろの んだ が説明できず、1打違いの別のかな（やだ）に直していた（うに 2026-11-02）
        ('んだ', 'END'), ('んだっ', 'TSU'), ('んです', 'END'), ('んでした', 'END'),
        ('んだろう', 'END'), ('んでしょう', 'END'),
        # 終止形＋べき（行くべきだ・話すべきか・するべきで・2026-11-07）
        ('べき', 'Bw'), ('べきだ', 'END'), ('べきか', 'END'), ('べきで', 'TE'),
    ),
}
_POS_BASIC_VERB = __import__('os').environ.get('CN_POS_BASIC_VERB') != '0'
# 連体形＋よう（するような・するようだ・あるように）と、準体の ん＋だい（何をしていたんだい）。
# 形式名詞 よう は語の表の引き方では する の後ろに付かなかった（2026-11-07 例文 Tatoeba の正しい文）。CN_POS_YOU_DAI=0 で前のまま
if __import__('os').environ.get('CN_POS_YOU_DAI') != '0':
    _PIECES['END'] += (('よう', 'Bf'), ('ような', 'Bf'), ('ように', 'Bf'), ('ようだ', 'END'), ('ようです', 'END'),
                       ('んだい', 'END'), ('のかい', 'END'))
    _PIECES['TA'] += (('んだい', 'END'), ('のかい', 'END'))

# 48-WK: て/でしまうの縮約は、しまうと同じワ行五段の活用を保つ。
# 無声の音便には「ちゃ」、有声の音便には「じゃ」を接続する。
# 連用形・一段語幹の既存の縮約にも否定・仮定・意向を補う。
def _shimau_contraction_pieces(prefix):
    return ((prefix + 'う', 'END'), (prefix + 'っ', 'TSU'),
            (prefix + 'い', 'R'), (prefix + 'わ', 'MZ'),
            (prefix + 'え', 'E'), (prefix + 'おう', 'END'))


_PIECES['TSU'] += _shimau_contraction_pieces('ちゃ')
_PIECES['N'] += _shimau_contraction_pieces('じゃ')
_PIECES['R'] = tuple(dict.fromkeys(
    _PIECES['R'] + _shimau_contraction_pieces('ちゃ')
    + _shimau_contraction_pieces('じゃ')))

# ては・では の縮まった形（見ちゃだめ・遊んじゃだめ・入っちゃだめです）。は まで含むので、格助詞の後ろと同じ K に入る
# （2026-11-05 うに「縮まった形が抜けていたなら同じようなパターンがあるかもしれない」: ちゃ＋いけない は立つのに
# ちゃ＋だめ が説明できず紫）。CN_POS_CHA_WA=0 で前のまま
if __import__('os').environ.get('CN_POS_CHA_WA') != '0':
    # 格助詞の後ろの K と違い、終助詞・助動詞（わ・ね・だ…）は直に付かない（ちゃわます は立たない）。後ろは次の文節だけ
    _PIECES['TSU'] += (('ちゃ', 'KC'),)
    _PIECES['N'] += (('じゃ', 'KC'),)
    _PIECES['R'] = tuple(dict.fromkeys(_PIECES['R'] + (('ちゃ', 'KC'),)))
# なければ・なくては の縮まった形（行かなきゃだめ・やらなくちゃいけない・高けりゃ）。ば・は まで含むので K に入る。
# CN_POS_NAKYA=0 で前のまま（2026-11-05 うに「縮まった形が抜けていたなら同じようなパターンがあるかもしれない」）
if __import__('os').environ.get('CN_POS_NAKYA') != '0':
    _PIECES['IST'] += (('きゃ', 'K'), ('くちゃ', 'K'), ('くっちゃ', 'K'), ('けりゃ', 'K'))
# ていく → てく の打ち消し・命令・連用（置いてかないで・持ってけ・走ってきます は前から）。CN_POS_TEKU=0 で前のまま
if __import__('os').environ.get('CN_POS_TEKU') != '0':
    _PIECES['TE'] += (('かな', 'IST'), ('かなかった', 'TA'), ('かなけれ', 'E'), ('け', 'END'))

# ます・た・て … は連用形にも一段語幹にも付く
_PIECES['E'] = _PIECES['E'] + _PIECES['R']
# 解析済みの未然形は、接続先が限定される（するの せ・さ・しよ）。
_PIECES['MN'] = tuple(p for p in _PIECES['MZ'] if p[0] in ('ぬ', 'ん', 'ず', 'ずに'))
_PIECES['MR'] = (('れ', 'E'), ('せ', 'E'))
_PIECES['MO'] = (('う', 'END'),)
_PIECES['COND'] = (('ば', 'END'),)


def continuation_state(form):
    """解析された動詞の活用形を、続きの接続状態にする。未対応はNone。"""
    if form and form.startswith('命令'):
        return 'END'
    return {'連用形':'R', '未然形':'MZ', '未然ヌ接続':'MN',
            '未然レル接続':'MR', '未然ウ接続':'MO', '仮定形':'COND',
            '基本形':'END'}.get(form)


# 終助詞は述語のあとにだけ（買った**ね** ○ ／ 語の途中には置かない）
_PIECES['END'] = _PIECES['END'] + tuple(
    (c, 'END') for c in sorted(_FINAL_PARTICLES)) + _NOUN_PRED

# ★★ **格助詞の連続は説明が付かない**（項目48-RZ・2026-09-06・
# うにさんの指定「`もみとにもどります`、紫がないですね。`もみとの` が
# 変なのは AI なら分かります。`もみ` を名詞と捉えていますが、`とに` には
# 続かないでしょう」）。
#
# いままで1字の格助詞は END へ行き、END → ε → Bf → 1字の格助詞 と
# **際限なく並べられた**（もみ＋と＋に＋もどります が「説明が付く」）。
# 日本語で格助詞が2つ続くのは **へと**（駅へと向かう）と、**引用の と**
# （君にと思って）・**並立の と**（父と母とに——前にも と が要る）だけ。
# だから、1字の格助詞（が・を・に・へ・と・で・は・も）の直後は `K` に
# 置き、そこから始まる文節の頭（`Bk`）には **が・を・に・へ・で** を
# 置かない。`の`（との・への・での）・`は`・`も`（にも・とは）・`と`
# （へと・引用）は今までどおり。`_CASE_PARTICLES` の や・か・の は
# 格助詞ではなく（並立・疑問・連体）、`K` を作らない。
#
# **並立の と（AとBとに）は 48-RZ で立つ**（前の と を数えていない）。
# 実機メモ・正しい日本語1,500文で測って受け止める（項目48-RZ の実測）。
_K_INDUCING = frozenset('がをにへとではも')
_BLOCKED_AFTER_CASE = frozenset('がをにへで')
_PIECES['K'] = _PIECES['END']
_PIECES['KC'] = ()

# 状態からの ε 遷移（字を消費しない）
_EPS = {
    'R': ('Bw',),          # 連用中止・名詞化（読み、書き）
    'E': ('Bw',),          # 一段の連用形（見に行く の 見）
    'TE': ('Bf',),         # て＋補助動詞は語の表からも引ける（ておきます）
    'TA': ('END',),
    'SOU': ('END',),
    'END': ('Bf',),        # 連体形＋形式名詞（するもの・るとき）
    'K': ('Bk',),          # 格助詞の直後の文節（もう1つ格助詞は置けない・48-RZ）
    'KC': ('Bk',),         # ては・では の縮まった ちゃ・じゃ の直後の文節（だめ・いけない）
    'Ev': ('Bn',),         # 終止の直後（stems_only だけが作る状態・48-TH''''）
}

_ACCEPT = frozenset(('Bf', 'Bw', 'END', 'TA', 'TE', 'R', 'E', 'K', 'KC', 'Bk', 'Ev'))

# ★ **stems_only では、用言の END を「終止」と「接続」に分ける**（項目48-TH''''・
# 2026-09-06）。今までの END は 終止（やめ**る**・やめ**た**・ひど**い**・し**ます**）
# も 接続（やめ**たら**・やめ**れば**・ひどく**て**・やめる**し**）も同じ状態で、
# END → ε → Bf から**もう1つ用言を始められた**（おく＋ゆく・ほう＋れんぞう・
# てた＋とおす・ねらう＋いち）。日本語で終止形の直後に用言は立たない（連体形＋
# 名詞は名詞が要る——stems_only は名詞を引かない）。
#   Ev  用言が終止・連体・命令で終わった（る・う・た・ます・ぬ・ん・い・だ…）
#   Bn  Ev の直後の文節の頭——助詞・機能語・名詞の述語だけ（用言の語幹を始めない・
#       名詞を引かない）。機能語の表の動詞形（おく・いく・くる・する…＝
#       `BASIC_VERB_FORMS`）も終止形なら Ev へ落とす
# 接続の語尾（`_CONJ_PIECES`）は今までどおり END → Bf で次の用言に続く
# （やめたら行く・食べて寝る・やめるし行く）。stems_only 以外は何も変えない。
_PIECES['Ev'] = _PIECES['END']
_CONJ_PIECES = frozenset(('ながら', 'つつ', 'れば', 'ば', 'ず', 'ずに', 'たら', 'たり',
                          'かったら', 'ければ', 'し', 'って', 'く', 'くて', 'まして'))
_VERB_STATES = frozenset(('R', 'E', 'MZ', 'TSU', 'N', 'TE', 'IST', 'SOU', 'TA', 'S', 'Ev'))
_VFUNCS = frozenset()          # 機能語の表の動詞形（おく・いく・する…）
_ATAILS = frozenset()          # 助動詞の尾（ます・てた・ない…）——用言のあとにだけ
_FNOUNS = frozenset()          # 形式名詞（ほう・こと・とき…）——直後に用言は立たない


def _stems_target(st, piece, st2):
    """stems_only: 用言の状態から END に落ちる語尾のうち、接続でないものは Ev へ。"""
    if st2 == 'END' and st in _VERB_STATES and piece not in _CONJ_PIECES:
        return 'Ev'
    return st2


def _gen_steps(run, i):
    """漢字の語幹の直後（S）と て形のあと（TE）で始まる活用語尾。"""
    c = run[i]
    out = []
    if c in _DAN_I:
        out.append((i + 1, 'R'))
    if c in _DAN_A:
        out.append((i + 1, 'MZ'))
    if c in _DAN_E:
        out.append((i + 1, 'E'))
    if c in _DAN_U:
        out.append((i + 1, 'END'))
    if c == 'っ':
        out.append((i + 1, 'TSU'))
    if c == 'ん':
        out.append((i + 1, 'N'))
    if c in _DAN_O and i + 1 < len(run) and run[i + 1] == 'う':
        out.append((i + 2, 'END'))
    return out


def _possible_i_adjective(word):
    # 48-VU: 形容動詞の基本形を、末尾が「い」というだけでイ形容詞にしない。
    # 同形のイ形容詞が辞書にあれば許す。その他の語の推定は従来どおり。
    from morphology import dictionary_base_pos
    kinds = dictionary_base_pos(word)
    return (not kinds or any(p.split(',')[0] == '形容詞' for p in kinds)
            or not any(p.startswith('名詞,形容動詞語幹,') for p in kinds))


def _native_verb_family_allows(word, family):
    """48-AKT: an attested verb keeps its actual inflectional family.

    Unknown dictionary evidence retains the previous grammar fallback.
    Multiple native homographs keep every attested family available.
    """
    from morphology import dictionary_paradigms
    kana=all('ぁ'<=c<='ゖ' or c=='ー' for c in word)
    faces=(word,)
    if kana:
        from corrector import table_surfaces_for_reading
        faces=tuple(dict.fromkeys((word,*table_surfaces_for_reading(word,limit=12))))
    kinds={kind for face in faces
           for pos,kind,form,base,reading in dictionary_paradigms(face) or ()
           if pos.startswith('動詞,') and form=='基本形' and base==face
           and (not kana or reading==word)}
    return not kinds or any(kind.startswith(family) for kind in kinds)


_NOUN_SUFFIX_READINGS = ('ちゅう', 'じゅう', 'ずみ', 'しだい', 'ちょう', 'ぶん')


def _noun_only_kana(word):
    """48-DI / 2026-10-12: かなの並びが辞書で動詞以外（名詞・副詞…）としてだけ
    読まれるか（びょう＝病・秒）。そうなら五段の動詞として活用させない
    （びょ＋え で `びょえいん` が説明されていた）。言い切りの形そのもの
    （かんりょう＋ちゅう の切れ目）は前どおり読む。"""
    if not word or not all('ぁ' <= c <= 'ゖ' or c == 'ー' for c in word):
        return False
    from morphology import dictionary_paradigms
    from corrector import table_surfaces_for_reading
    faces = tuple(dict.fromkeys((word, *table_surfaces_for_reading(word, limit=12))))
    rows = [(pos, reading) for face in faces
            for pos, kind, form, base, reading in dictionary_paradigms(face) or ()
            if reading == word]
    return bool(rows) and not any(pos.startswith('動詞,') for pos, reading in rows)


def _looks_verb(word, words):
    """
    その表記は**用言（動詞）の形**か（項目48-MR・2026-08-31）。

    表に品詞は無いので、**活用の形**で見る:

        一段   `入れ` → `入れる` が表に在る
        五段   `書き` → い段を言い切りへ戻した `書く` が表に在る

    `全て` はどちらでもない（`全てる` も `全つ` も無い）ので、
    用言ではない。**閉じた活用の表だけで決まる**——語を並べた表を
    足すわけではない。
    """
    if not word:
        return False
    if word + 'る' in words:
        return True                      # 一段（入れ→入れる・見→見る）
    tail = word[-1]
    for u, row in _GODAN_ROW.items():
        if row[1] and row[1] == tail and word[:-1] + u in words:
            return True                  # 五段の連用形（書き→書く）
    return False


def is_quotative_particle(surface, pos):
    """Native quotation markers accept utterances, not only nominal case arguments.

    GPT-6 / 2026-09-11 / 48-YR. Keep ordinary/parallel と distinct.
    """
    return bool((pos or '').startswith('助詞:格助詞') and (
        (surface=='と' and '引用' in pos)
        or (surface=='という' and '連語' in pos)))


def is_functional_noun(token, dictionary_alternative=False):
    """Match a functional noun; optional native alternatives only propose repair boundaries."""
    if len(token)<=1 or token[0] not in _load_tables()[1]:
        return False
    if (token[1] or '').startswith('名詞:非自立'):
        return True
    if (not dictionary_alternative or len(token)<6 or not token[5]
            or not (token[1] or '').startswith('名詞')):
        return False
    from morphology import dictionary_inflections
    return any(pos.startswith('名詞,非自立,') and reading==token[2]
               for pos,form,base,reading in dictionary_inflections(token[0]) or ())


# 話し言葉の縮まった形を、元の形に戻して読み直す（じゃない＝ではない・らんない＝られない）。元のままで説明が
# 付かないときだけ試す（2026-11-06 うに「縮まった形が抜けていたなら同じようなパターンがあるかもしれない」:
# きれいじゃない・出かけらんなかった・わかんない が正しい文なのに紫）。CN_POS_COLLOQ_RETRY=0 で前のまま
_COLLOQ_RETRY = (('じゃな', 'ではな'), ('じゃあ', 'では'), ('じゃぁ', 'では'), ('らんな', 'られな'), ('んない', 'らない'), ('んなかった', 'らなかった'),
                 ('いっか', 'いいか'), ('こらへん', 'このあたり'), ('ってて', 'っていて'), ('んでて', 'んでいて'), ('いてて', 'いていて'), ('いでて', 'いでいて'))


# 数＋助数詞（いちじかん・なんじごろ・にじゅっぷん・さんかいめ）は、語の表に1語ずつは載らないが普通の語。
# 語と語は直接つなげない決まりのため、かなの行で いち＋じかん が説明できず、正しい「一時間遅らせて」「何時頃」の
# 逆読み（いちじかんおくらせて・なんじごろかえって）に紫が付いていた（2026-11-07・PC の本物の IME の道）。
# CN_POS_NUMERAL=0 で前のまま
_NUMERAL_WORDS = __import__('os').environ.get('CN_POS_NUMERAL') != '0'
_NUM_HEADS = ('いち', 'いっ', 'に', 'さん', 'よん', 'よ', 'し', 'ご', 'ろく', 'ろっ', 'なな', 'しち', 'はち', 'はっ',
              'きゅう', 'く', 'じゅう', 'じゅっ', 'じっ', 'ひゃく', 'ひゃっ', 'せん', 'まん', 'なん', 'すう', 'なん')
_NUM_COUNTERS = ('じかん', 'じ', 'ふん', 'ぷん', 'びょう', 'にち', 'かげつ', 'ねん', 'ねんかん', 'かい', 'かいめ', 'ど',
                 'ばん', 'ばんめ', 'まい', 'にん', 'こ', 'ほん', 'ぽん', 'ぼん', 'さつ', 'だい', 'けん', 'げん', 'さい',
                 'しゅうかん', 'つき', 'ぶ', 'ぱい', 'はい', 'ばい', 'えん', 'ばい', 'かしょ', 'しゅるい')
_NUM_TAILS = ('', 'ごろ', 'かん', 'め', 'はん')


_NUM_HEADS_LONG_FIRST = tuple(sorted(_NUM_HEADS, key=len, reverse=True))
_NUM_FIRST = frozenset(h[0] for h in _NUM_HEADS if h)


@__import__('functools').lru_cache(maxsize=65536)
def _numeral_counter(frag):
    """frag が 数（の読み、いくつ並んでもよい）＋助数詞（＋ごろ・かん・め・はん）か。
    （同じ断片を何度も聞くので覚えておく・頭の字が数の読みの頭でなければすぐ False・答えは同じ 2026-11-07）"""
    if len(frag) < 3 or frag[0] not in _NUM_FIRST:
        return False
    for tail in _NUM_TAILS:
        if tail and not frag.endswith(tail):
            continue
        body = frag[:len(frag) - len(tail)] if tail else frag
        for counter in _NUM_COUNTERS:
            if body.endswith(counter) and len(body) > len(counter) and _numeral_reading(body[:-len(counter)]):
                return True
    return False


@__import__('functools').lru_cache(maxsize=65536)
def _numeral_reading(s):
    if not s:
        return False
    for head in _NUM_HEADS_LONG_FIRST:
        if s.startswith(head) and (len(s) == len(head) or _numeral_reading(s[len(head):])):
            return True
    return False


@__import__('functools').lru_cache(maxsize=4096)
def _pure_adverb(word):
    """辞書の読みの行がどれも副詞の語（だんだん）。感動詞だけの語（さあ｜こい）も文節を閉じる。
    CN_POS_ADVERB_HEAD=0 で使わない。"""
    if __import__('os').environ.get('CN_POS_ADVERB_HEAD') == '0' or len(word) < 2:
        return False
    try:
        from morphology import dictionary_inflections
        rows = dictionary_inflections(word) or ()
    except Exception:
        return False
    if not rows:
        return False
    if all(str(r[0]).startswith('感動詞') for r in rows):
        return True
    return len(word) >= 3 and all(str(r[0]).startswith('副詞') for r in rows)


def explain_kana_run(run, *args, **kw):
    if _explain_kana_run(run, *args, **kw):
        return True
    if not run or __import__('os').environ.get('CN_POS_COLLOQ_RETRY') == '0':
        return False
    alt = run
    for a, b in _COLLOQ_RETRY:
        alt = alt.replace(a, b)
    if alt != run and _explain_kana_run(alt, *args, **kw):
        return True
    if _explain_pronoun_plural(run, *args, **kw):
        return True
    if _explain_one_wago_noun(run, *args, **kw):
        return True
    if _explain_o_prefix_noun(run, *args, **kw):
        return True
    if _explain_clause_split(run, *args, **kw):
        return True
    return _explain_ge(run, *args, **kw)


_CLAUSE_JOINS = ('から', 'ので', 'けど', 'けれど', 'のに')
_SPLIT_BUSY = []


def _explain_clause_split(run, *args, **kw):
    """用言の言い切り＋接続助詞（から・ので・けど）で文が2つに分かれる並びは、解析が接続助詞と次の字を1語（つよい｜からき）
    と読み違えることがある。接続助詞の後ろで分け、前は用言＋接続助詞で説明が付き、後ろも紫の無いかなの並びなら説明が付く
    （2026-12-10 正しい文の担当、作った正しい文 かぜがつよいからきをつけて に紫）。CN_POS_CLAUSE_SPLIT=0 で前のまま"""
    import os
    if os.environ.get('CN_POS_CLAUSE_SPLIT') == '0' or not run or _SPLIT_BUSY:
        return False
    try:
        from morphology import tokenize
    except Exception:
        return False
    _SPLIT_BUSY.append(1)
    try:
        for w in _CLAUSE_JOINS:
            p = run.find(w, 1)
            while p > 0:
                q = p + len(w)
                head, rest = run[:q], run[q:]
                if len(rest) >= 2:
                    tk = [t for t in tokenize(head) if t.end == p]
                    if (tk and tk[-1].pos in ('形容詞', '動詞', '助動詞') and _explain_kana_run(head, *args, **kw)
                            and not odd_kana_spans(rest)):
                        return True
                p = run.find(w, p + 1)
        return False
    except Exception:
        return False
    finally:
        _SPLIT_BUSY.pop()


def _explain_o_prefix_noun(run, *args, **kw):
    """お・ご＋語（おむかえ・おまつり・おでかけ）が、語の表に お・御・ご で始まる表記の名詞として在るなら、その所を
    名詞（もの）と見て説明が付くか確かめる。解析が お＋動詞（むかえ）と切り、おむかえにいく・おまつりにいく に紫が付いて
    いた（2026-12-10 正しい文の担当、作った正しい文 じゅくのおむかえよろしく）。表に在る お の語だけなので、余分に打った
    お（おとても）は見ない。並びの頭か助詞の後ろの お だけ。CN_POS_O_PREFIX_NOUN=0 で前のまま"""
    import os
    if os.environ.get('CN_POS_O_PREFIX_NOUN') == '0' or not run or ('お' not in run and 'ご' not in run):
        return False
    try:
        import reading_lattice as lat
        lat.load()
    except Exception:
        return False
    alt, k, hit = '', 0, False
    while k < len(run):
        if run[k] in 'おご' and (k == 0 or run[k - 1] in 'のをにがはもとでへや'):
            m = next((m for m in range(len(run), k + 2, -1)
                      if any(p == '名詞' and f[:1] in ('お', '御', 'ご') for f, _l, _r, _c, p in lat._table.get(run[k:m], ()))),
                     None)
            if m is not None:
                alt += 'もの'
                hit = True
                k = m
                continue
        alt += run[k]
        k += 1
    return hit and _explain_kana_run(alt, *args, **kw)


ONE_WAGO_RANK = 450   # 1字の和語の名詞（日・目・手・木・歯）の身近さ（ime_reconvert._rank）


def _explain_one_wago_noun(run, *args, **kw):
    """の＋1字＋助詞（ごみのひは・やすみのひは・ねこのめが）の1字が、身近な漢字1字の和語の名詞（日・目・手）の読みなら、
    その所を名詞（もの）と見て説明が付くか確かめる。解析が1字を動詞（干る）と読み、正しい文に紫と書き換え（ゴミのびは）が
    付いていた（2026-12-10 正しい文の担当、作った正しい文）。漢語の1字（市・家・話）は見ない。CN_POS_ONE_WAGO_NOUN=0 で前のまま"""
    import os
    if os.environ.get('CN_POS_ONE_WAGO_NOUN') == '0' or not run or len(run) < 3:
        return False
    try:
        import reading_lattice as lat
        import kana_lattice_place as K
        import ime_reconvert as R
        lat.load()
    except Exception:
        return False
    alt, hit = '', False
    k = 0
    while k < len(run):
        c = run[k]
        if (0 < k < len(run) - 1 and run[k - 1] == 'の' and run[k + 1] in 'はがをにもでへと' and _is_hira(c)
                and any(p == '名詞' and len(f) == 1 and _is_kanji(f) and K._wago_noun(f, c) and R._rank(f) <= ONE_WAGO_RANK
                        for f, _l, _r, _c, p in lat._table.get(c, ()))):
            alt += 'もの'
            hit = True
        else:
            alt += c
        k += 1
    return hit and _explain_kana_run(alt, *args, **kw)


# 人を指す代名詞（閉じた種類の語）と、それに付く複数の接尾。かなで書いた 代名詞＋ら・たち（かれら・ぼくら・きみたち・
# おれたち）は、語の表に 代名詞＋接尾 の組が無いと説明が付かず、正しい文に紫が付いていた（例文 かれらは彼の両足を…・
# 2026-12-10 正しい文の紫の担当(2)、ローマ字入力で回した例文の束）
_PRONOUN_KANA = ('かのじょ', 'かれ', 'ぼく', 'おれ', 'きみ', 'わたし', 'あたし', 'あなた', 'おまえ', 'われ',
                 'じぶん', 'あいつ', 'こいつ', 'そいつ', 'どいつ', 'やつ')
_PLURAL_KANA = ('たち', 'ども', 'がた', 'ら')


def _explain_pronoun_plural(run, *args, **kw):
    """かなの 代名詞＋複数の接尾（かれら・ぼくら・きみたち）を、語の表に在る わたしたち に置き換えた形で説明が付けば
    説明が付く。代名詞の前は並びの頭か助詞の後ろ（説明は置き換えた並び全体で確かめる）。CN_POS_PRONOUN_PLURAL=0 で前のまま"""
    import os
    import re
    if os.environ.get('CN_POS_PRONOUN_PLURAL') == '0' or not run:
        return False
    alt = re.sub('(?:%s)(?:%s)' % ('|'.join(_PRONOUN_KANA), '|'.join(_PLURAL_KANA)), 'わたしたち', run)
    return alt != run and _explain_kana_run(alt, *args, **kw)


def _explain_ge(run, *args, **kw):
    """用言の連用形・形容詞の語幹＋接尾の げ（寂し｜げ｜な・意味あり｜げ｜な・得意｜げ｜に）は、様子を言う そう と
    同じ所に立ち、形容動詞の語尾が続く。げ を そう に置き換えた形で説明が付けば説明が付く（2026-12-10 正しい文の紫の
    担当、作った正しい文 寂しげな影・意味ありげな笑み）。げ の後ろが な・に・だ・で・です か、並びの終わりの時だけ。
    CN_POS_GE_SOU=0 で前のまま"""
    import os
    import re
    if os.environ.get('CN_POS_GE_SOU') == '0' or 'げ' not in run:
        return False
    alt = re.sub('(?<=[ぁ-ゖ])げ(?=な|に|だ|で|$)', 'そう', run)
    return alt != run and _explain_kana_run(alt, *args, **kw)


def _explain_kana_run(run, after_kanji=False, before_kanji=None,
                     kanji_stem='', is_word=None, bare_head=False,
                     no_words=False, stems_only=False, initial_state=None):
    """
    **かな連続が、語の表＋機能語＋活用の文法で説明できるか。**

    after_kanji:  直前が漢字（活用語尾・送り仮名がここから始まり得る）
    before_kanji: 直後が漢字（末尾の お/ご は次の語の接頭辞であり得る）。
                  **None は「分からない」**（今までどおり接頭辞であり得る
                  と読む）。**False（直後が漢字ではない）のときだけ**、
                  末尾の お/ご を接頭辞とは読まない（項目48-TJ・
                  2026-09-06。`よれごを確認` の `よれご` が
                  よれ＋ご で説明されて、`よごれ` に直せなくなっていた。
                  ご の次は を なので接頭辞ではあり得ない）
    kanji_stem:   直前の漢字の連続（`思` ＋ `いがけず` のように、
                  漢字＋かなでひとつの表の語になる形を引くため）
    is_word:      語かどうかを判定する関数（None なら表だけ）。
                  辞書の索引・本人の語彙を足すのに使う（きちんと・
                  ぴたり は表に無いが辞書には在る普通の語）
    stems_only:   **語の表を、動詞・形容詞の活用の根拠にだけ使う**読み
                  （項目48-TH・2026-09-06）。名詞の部品としては使わない。
                  `やめたら`（やめる＋たら）・`ひどくて`（ひどい＋くて）は
                  True、`きゅうずいを`（きゅう＋ずい＋を）は False。
                  **用言1つ＋活用語尾・機能語**の形だけ（48-TH'''）——裸の
                  連用形から次の語へ進まない（`かぎかえを`＝嗅ぎ＋替え＋を は
                  False）・用言の直後に用言を始めない
    no_words:     **語の表を使わない**読み（項目48-SQ・2026-09-06）。
                  機能語・活用・名前＋敬称だけで説明が付くか——
                  `しやすさ`（し＋やす＋さ）・`たかちゃん` は True、
                  `きゅうずいを`（きゅう＋ずい＋を＝語＋語）は False。
                  「内容語が1つも無い連続」には語彙で直すものが無い、
                  という判定に使う
    bare_head:    **連続が行の頭に立っている**（前に何も無い。項目48-RZ・
                  2026-09-06）。係助詞・格助詞は前の句が要るので、
                  **本当の行頭に裸の1字助詞は立てない**（48-KX の
                  かな版）。`もみとにもどります` は も＋みと＋に で
                  説明が付いていた——行頭の も を助詞に読んでいたから。
                  行頭でなければ（前が漢字・読点・括弧）今までどおり

    initial_state: 直前の活用状態が確定した場合の入口（R=連用形など）。
                   Noneなら従来どおり文節の頭から読む。

    戻り値: True（説明が付く＝異様とは言えない）／False（付かない）。
    **False は異様の必要条件であって、単独の証拠にしない。**
    """
    # 呼び手が直前の活用形を確定できるときだけ、その接続状態を使う。
    if initial_state is not None and initial_state not in _PIECES and initial_state != 'Bw':
        raise ValueError('unsupported grammatical state: ' + str(initial_state))
    if not run:
        return initial_state is None or initial_state in _ACCEPT
    # 48-XR: 表示用の解析と同じ根拠で、口語の助動詞表記を読む。
    # ここでは文字を書き換えず、後続の接続も通常の文法で検証する。
    if 'ぅ' in run:
        from morphology import colloquial_auxiliary_normal_form
        run = colloquial_auxiliary_normal_form(run)
    if 'ょ' in run:
        from morphology import colloquial_particle_normal_form
        original=kanji_stem+run if after_kanji and kanji_stem else run
        normalized=colloquial_particle_normal_form(original)
        run=normalized[len(kanji_stem):] if after_kanji and kanji_stem else normalized
    _tbl_words, funcs, p1 = _load_tables()
    if not _tbl_words:
        return True                      # 表が無ければ意見なし
    if is_word is None:
        words = _tbl_words
    else:
        class _W(object):
            def __contains__(self, frag):
                return frag in _tbl_words or bool(is_word(frag))
        words = _W()
    if _NUMERAL_WORDS:
        base_words = words

        class _Num(object):
            def __contains__(self, frag):
                return frag in base_words or _numeral_counter(frag)
        words = _Num()
    nouns = words               # 名詞の部品として引く表（48-TH）
    if no_words or stems_only:
        class _NoWords(object):
            def __contains__(self, frag):
                return False
        nouns = _NoWords()
        if no_words:
            words = nouns
    if initial_state is None and (run in nouns or run in funcs):
        return True
    n = len(run)
    # 末尾の お/ご は、次の語の接頭辞（お待ちください・「なんだお前」の
    # 切れ端）。直後が漢字でなくても、行やかぎ括弧の切れ目で同じ形が
    # できる（実測: `なんだお` に印が立ち、48-GL の「出しすぎ」になった）
    ends = {n}
    if n >= 3 and run[-1] in 'おご' and before_kanji is not False:
        ends.add(n - 1)                  # 次が漢字でないと分かれば読まない（48-TJ）

    # An attested original manner adjective owns its internal syllables.
    # A second path cannot explain a broken following verb by splitting
    # that modifier into a copula, case particle and unrelated noun.
    # Unknown words are not supplied with a hypothetical modifier.
    manner_ranges=[]
    if initial_state is None and not after_kanji and not no_words and not stems_only:
        from morphology import tokenize,dictionary_inflections
        native=tokenize(run)
        for index,token in enumerate(native):
            if not (token.has_reading and token.pos=='形容詞'
                    and token.infl_form=='連用テ接続' and token.surface==token.reading
                    and token.end<len(run)):continue
            before=native[index-1] if index else None
            if before is not None and not (before.has_reading and before.pos=='助詞'
                    and before.pos_sub.startswith(('格助詞','係助詞'))):continue
            if any(pos.startswith('形容詞,') and form==token.infl_form and rd==token.reading
                   for pos,form,base,rd in dictionary_inflections(token.surface) or ()):
                manner_ranges.append((token.start,token.end))
    seen = set()
    stack = [(0, initial_state or 'Bf')]
    if after_kanji:
        stack.append((0, 'S'))
        # 漢字の連続＋かなの頭が、表の語（思いがけず・引き継ぎ）。
        # **用言でなければ、その先は「文節の頭」として扱う**
        # （`Bf`・項目48-MR・2026-08-31）。「語と語を直接つなげない」の
        # 決まりは `たん|あご` `すき|にん` のような**かなだけの並び**を
        # 止めるためのもので、ここは**漢字が語の切れ目を保証している**:
        #
        #     全**て**ひらがなであり → 全て（漢字＋送り仮名）で1語が
        #                             閉じたあとの `ひらがな` は新しい語
        #
        # `Bw` のままだと `全て` のあとに語が置けず、うにさんの画面の
        # 誤検知（`てひらがなであり` に紫）になっていた。
        #
        # **用言（動詞）の形のときは `Bw` のまま**——連用形の直後は
        # 複合動詞の場所で、そこに語を置けるようにすると
        # `入れ|ちいさい`（`入れていない` の壊れた形）まで説明が
        # 付いてしまい、**本物の異様を取りこぼす**（実測。この形は
        # 下のイ形容詞の枝でも同じ理由で断っている）。
        # 48-VY: 形容動詞語幹＋「さ」は名詞。未然形の「さ」と区別する。
        # 漢字に続く送り仮名も含め、辞書の基本形・全品詞で裏付ける。
        # 普通名詞に「さ」を付ける推定や、語ごとの例外表は作らない。
        if kanji_stem:
            from morphology import dictionary_base_pos
            for k in range(min(12, n)):
                if run[k] != 'さ':
                    continue
                base = kanji_stem + run[:k]
                if any(p.startswith('名詞,形容動詞語幹,')
                       for p in (dictionary_base_pos(base) or ())):
                    stack.append((k + 1, 'Bw'))
        # 漢字の連続の**末尾から**語幹を探す（項目48-CD。`昨日見たはず` の
        # 語幹は `見` で、`昨日見` ではない。用言の漢字はいつも連続の終わりに在る）
        for _cut in range(len(kanji_stem) if after_kanji else 0):
            _ks = kanji_stem[_cut:]
            for k in range(1, min(6, n) + 1):
                w0 = _ks + run[:k]
                if w0 not in words:
                    continue
                stack.append((k, 'Bw' if _looks_verb(w0, words) else 'Bf'))
            # 漢字の語幹の動詞・形容詞（動く・早い）を活用させた形
            for k in range(0, min(4, n)):
                stem = _ks + run[:k]
                if (stem + 'い' in words and k < n
                        and _possible_i_adjective(stem + 'い')):
                    stack.append((k, 'IST'))
                for u, row in _GODAN_ROW.items():
                    if stem + u not in words or k >= n:
                        continue
                    a, i_, e, o, onb = row
                    c = run[k]
                    if not _native_verb_family_allows(stem+u,'五段'):
                        # カ変の `来る` も、書かれた形は一段と同じ並び
                        # （来た・来て・来ない・来ます・来れば・来よう。
                        # 項目48-CD・2026-10-11。`誰が来たのですか` に紫が立っていた）
                        if u=='る' and (_native_verb_family_allows(stem+u,'一段')
                                        or _native_verb_family_allows(stem+u,'カ変')):
                            stack.append((k,'E'))
                        continue
                    if c == u:
                        stack.append((k + 1, 'Ev' if stems_only else 'END'))
                    if c == a:
                        stack.append((k + 1, 'MZ'))
                    if c == i_:
                        stack.append((k + 1, 'R'))
                    if c == e:
                        stack.append((k + 1, 'E'))
                    if onb and c == onb:
                        stack.append((k + 1, 'TSU' if onb != 'ん' else 'N'))
                    if c == o and k + 1 < n and run[k + 1] == 'う':
                        stack.append((k + 2, 'Ev' if stems_only else 'END'))
                    if (u == 'る' and (_native_verb_family_allows(stem+u,'一段')
                                       or _native_verb_family_allows(stem+u,'カ変'))
                            and (not ('ぁ' <= stem[-1] <= 'ゖ') or stem[-1] in _ICHIDAN_TAIL)):
                        stack.append((k, 'E'))       # 一段（見る・出る）
    while stack:
        i, st = stack.pop()
        if (i, st) in seen or any(start<i<end for start,end in manner_ranges):
            continue
        seen.add((i, st))
        if i in ends and st in _ACCEPT:
            return True
        if i >= n:
            continue
        c = run[i]
        # ー は前の音の伸び（状態を変えずに読み飛ばす）
        if c == 'ー':
            stack.append((i + 1, st))
            continue
        # ε 遷移
        for st2 in _EPS.get(st, ()):
            if initial_state is not None and st in ('R', 'E') and st2 == 'Bw':
                continue  # 接続の検証では、途中の活用を名詞化して逃がさない
            # **stems_only では、裸の連用形・一段の語幹（R・E）から次の語へ
            # 進まない**（項目48-TH'''・2026-09-06）。連用形＋を（替えを）・
            # 連用形＋動詞（嗅ぎ替え）は文法としては立つが、この読みは
            # 「用言1つ＋活用語尾・機能語」で説明が付くかを聞いている。
            # 進ませると `かぎかえを`（嗅ぎ＋替え＋を）・`したれやなぎ`
            # （し＋垂れ＋や＋薙ぎ）まで「読める」になり、readcheck の直りを
            # 初期 −18／育ち −42 失った（f6）。用言は語尾（た・て・たら・
            # ます・る・ない…）を取ってから次へ
            if stems_only and st in ('R', 'E'):
                continue
            if stems_only and st2 == 'END' and st in ('TA', 'SOU'):
                st2 = 'Ev'                # た・そうだ は終止（48-TH''''）
            stack.append((i, st2))
        if st in ('S', 'TE'):
            for _nx in _gen_steps(run, i):
                if stems_only and _nx[1] == 'END':
                    _nx = (_nx[0], 'Ev')
                stack.append(_nx)
            if st == 'TE':
                # **て形のあとの補助動詞**（項目48-OU）。`_gen_steps`
                # だけでは い抜きの `てます`・`てない` が作れない
                for piece, st2 in _PIECES.get('TE', ()):
                    if run.startswith(piece, i):
                        stack.append((i + len(piece), st2))
                # 48-ABA: the same functional roster contains native
                # auxiliary verbs (ください), although AUXILIARY_TAILS
                # also includes them. After a proven て form, use their
                # actual inflection; a generic clause start cannot do so.
                from morphology import dictionary_inflections,native_potential_auxiliary
                for ln in range(2,min(12,n-i)+1):
                    piece=run[i:i+ln]
                    for pos,form,lemma,rd in dictionary_inflections(piece) or ():
                        if rd!=piece:continue
                        if not (piece in funcs and pos.startswith('動詞,非自立,')
                                or native_potential_auxiliary(piece,form,rd)):continue
                        target=continuation_state(form)
                        if target is None:continue
                        if form.startswith('命令') and any(c not in _FINAL_PARTICLES for c in run[i+ln:]):
                            continue
                        stack.append((i+ln,target))
            continue
        if st in _PIECES:
            for piece, st2 in _PIECES[st]:
                if run.startswith(piece, i):
                    if stems_only:
                        st2 = _stems_target(st, piece, st2)
                    stack.append((i + len(piece), st2))
            continue
        if st in ('Bf', 'Bw', 'Bk', 'Bn'):
            # 語のすぐ後ろの終助詞 ね・よ・さ で並びが終わる形（待ち合わせ｜ね・桜｜よ）は、だ を省いた話し言葉の
            # 言い切り（2026-11-20 補正担当の作った正しい文）。並びの最後の1字のときだけ。CN_POS_NOUN_NE=0 で前のまま
            # 漢字の語のすぐ後ろの1字だけの並び（友達｜よ」）も同じ（CN_POS_NOUN_NE_KANJI=0 で前のまま）
            if (st == 'Bf' and i == 0 and n == 1 and after_kanji and c in 'ねよさ' and not stems_only and not no_words
                    and __import__('os').environ.get('CN_POS_NOUN_NE') != '0'
                    and __import__('os').environ.get('CN_POS_NOUN_NE_KANJI') != '0'):
                stack.append((n, 'END'))
            if (st == 'Bw' and i == n - 1 and c in 'ねよさ' and not stems_only and not no_words
                    and __import__('os').environ.get('CN_POS_NOUN_NE') != '0'):
                stack.append((n, 'END'))
            if st in ('Bf','Bk') and initial_state is None and not no_words and not stems_only and c in 'おご':
                from reading_segments import native_honorific_request_heads
                # A real prefix and continuative can be an unfinished
                # request. This is source grammar, not a finite candidate.
                if native_honorific_request_heads(run[i:],allow_open=True):
                    stack.append((n,'END'))
                # 謙譲の お＋連用形＋し で言いさした形（ご迷惑をおかけし、）も読める（2026-11-20 例文の正しい文）。
                # CN_POS_HUMBLE_SHI=0 で前のまま
                elif (n - i >= 4 and run.endswith('し') and __import__('os').environ.get('CN_POS_HUMBLE_SHI') != '0'
                        and native_honorific_request_heads(run[i:-1],allow_open=True)):
                    stack.append((n,'END'))
            # 1字の格助詞（形の変わらない品詞は、表との一致で置ける。
            # 終助詞は END からだけ——「文の間だから助詞」の場所の決まり）
            # **格助詞の直後（Bk）には、もう1つ格助詞を置かない**（48-RZ）。
            # **本当の行頭に裸の1字助詞は立てない**（同・bare_head）
            if c in p1 and not (st == 'Bk' and c in _BLOCKED_AFTER_CASE) \
                    and not (bare_head and i == 0 and not after_kanji
                             and c != 'と'):   # 行頭の と は引用・続き（とのことですが）
                stack.append((i + 1, 'K' if c in _K_INDUCING else 'END'))
            # 名詞の述語（名詞＋だ・です・なら）
            for piece, st2 in _NOUN_PRED:
                if run.startswith(piece, i):
                    stack.append((i + len(piece), st2))
            # 機能語（2字以上）
            for ln in range(2, min(12, n - i) + 1):
                if run[i:i + ln] in funcs:
                    _f = run[i:i + ln]
                    # 助動詞の尾（てた・ます・ない…）は用言のあとにだけ——
                    # 文節の頭には立てない（`てた＋とおす`。漢字の直後の
                    # 連続の頭は 送り仮名＋尾 なので除く。48-TH''''）
                    if (_f in _ATAILS and st in ('Bf', 'Bk', 'Bn', 'Bw')
                            and not (after_kanji and i == 0)):
                        continue
                    stack.append((i + ln, 'Ev' if (
                        stems_only and (_f in _FNOUNS or (
                            _f in _VFUNCS and _f != 'あり'
                            and not _f.endswith(('て', 'で', 'ば', 'く')))))
                        else 'END'))
            # 語（**語と語は直接つなげない**——Bw からは置けない）
            if st in ('Bf', 'Bk'):
                for ln in range(2, min(12, n - i) + 1):
                    if run[i:i + ln] in nouns:
                        stack.append((i + ln, 'Bw'))
                        # 辞書で副詞だけの語（だんだん・ずいぶん）は、機能語の副詞（とても）と同じく次の文節の頭に
                        # なる（だんだん｜よく なって）。名詞にもなる語は前のまま（2026-11-20 補正担当の例文の
                        # 正しい文）。CN_POS_ADVERB_HEAD=0 で前のまま
                        if not no_words and not stems_only and _pure_adverb(run[i:i + ln]):
                            stack.append((i + ln, 'Bf'))
                # 名前＋敬称（うにさん・たろうくん）
                # 名前は**2字以上**（項目48-SQ・2026-09-06。1字＋敬称〔`せくん`〕は
                # 名前の形ではなく、打ち間違い `くせん → せくん` を説明していた）
                for k in range(2, min(4, n - i)):
                    for h in _HONORIFICS:
                        if run.startswith(h, i + k):
                            stack.append((i + k + len(h), 'Bw'))
            # 活用する語の推定: 表の語が「い」で終わればイ形容詞、
            # ウ段で終われば動詞（Bw からも置ける——副詞＋動詞の形）。
            # **動詞の語幹は2字以上**（1字の語幹を許すと `ひ|ら|ん` =
            # 干る の未然＋ん のような読み方で、的を取りこぼした・実測）。
            # イ形容詞は `よい`（語幹1字）が普通の語なので1字を許す。
            if stems_only and st in ('Bw', 'Bn'):
                continue                  # 用言の直後に用言を始めない（48-TH'''／48-TH''''）
            for ln in range(1, min(11, n - i) + 1):
                stem = run[i:i + ln]
                j = i + ln
                # A native continuative, including a one-kana stem, owns
                # its auxiliary tail. A nominal word ending at the same
                # position does not supply that inflectional evidence.
                if not no_words:
                    from morphology import dictionary_inflections
                    if any(pos.startswith('動詞,自立,') and form=='連用形' and rd==stem
                           for pos,form,base,rd in dictionary_inflections(stem) or ()):
                        # Share the actual auxiliary transitions, without
                        # using the bare stem as a newly invented noun.
                        for piece,state in _PIECES['R']:
                            if run.startswith(piece,j):
                                stack.append((j+len(piece),
                                    _stems_target('R',piece,state) if stems_only else state))
                    # 辞書の動詞の未然形（とら・いか）＋打ち消しの ぬ・ず・ずに（後れをとらぬように）。ない は機能語で
                    # 届くので、ぬ・ず だけ（2026-11-20 補正担当の例文の正しい文）。CN_POS_MIZEN_NU=0 で前のまま
                    if (not stems_only and len(stem) >= 2 and run.startswith(('ぬ', 'ず'), j)
                            and __import__('os').environ.get('CN_POS_MIZEN_NU') != '0'
                            and any(pos.startswith('動詞,自立,') and form == '未然形' and rd == stem
                                    for pos, form, base, rd in dictionary_inflections(stem) or ())):
                        for piece in ('ずに', 'ぬ', 'ず'):
                            if run.startswith(piece, j):
                                stack.append((j + len(piece), 'END'))
                    # 辞書の動詞の終止・連体形（する・くる・ある）は、その形で文節を閉じる（するような・するんだ・
                    # びっくりするでしょ）。1字の語幹の推定（干る）とは違い、辞書に在る活用の形だけ。CN_POS_BASIC_VERB=0 で前のまま
                    if (not stems_only and _POS_BASIC_VERB and len(stem) >= 2
                            and any(pos.startswith('動詞,自立,') and form=='基本形' and rd==stem
                                    for pos,form,base,rd in dictionary_inflections(stem) or ())):
                        stack.append((j,'END'))
                # イ形容詞は文節の頭から（動詞の語幹の直後には立たない
                # ——`入れ|ちいさい` を許すと的を取りこぼす・実測）
                # **stems_only では、活用形が2つ表に在る語だけを用言と読む**
                # （項目48-TH''・2026-09-06）。表に品詞は無いので、い で
                # 終わる語（こてい＝固定）や う で終わる語（きゅう＝級）が
                # 全部「用言」に見えて、打ち間違いまで説明していた。
                # 形容詞は 語幹＋い と 語幹＋く、五段は 終止形 と 連用形
                # （い段）、一段は 語幹＋る と 語幹 の両方
                # **1字の形容詞語幹は閉じた組**（よい・ない・こい・すい。48-TH''''）——
                # が＋い／が＋く（害・学）のような名詞の偶然が語幹に見えていた
                if (st in ('Bf', 'Bk') and j < n and (stem + 'い') in words
                        and _possible_i_adjective(stem + 'い')
                        and (not stems_only or ((stem + 'く') in words
                                                and (ln >= 2 or stem in 'よなこす')))):
                    stack.append((j, 'IST'))
                if j >= n:
                    continue
                # **1字の語幹は、音便（っ・ん）の形のときだけ**
                # （項目48-OU・2026-09-03）。1字の語幹を全部許すと
                # `ひ|ら|ん`（干る の未然＋ん）のような読み方で的を
                # 取りこぼす（元からの用心）。**音便は語幹と活用語尾が
                # 融合した形**なので、そこだけは他の読み方に化けない:
                #
                #     やってる ＝ **や**（やる）＋っ＋て＋る
                #     しってる ＝ **し**（知る）／まってて ＝ **ま**（待つ）
                #     よんどく ＝ **よ**（読む）＋ん＋どく
                #
                # 白名簿（`_BASIC_STEMS_1`）は今までどおり全部の活用を許す。
                #
                # **サ変の連用形 `し`**（項目48-PS・2026-09-03）。
                # `する` は**1字の語幹を持つ唯一の動詞**で、
                # `して`・`した`・`します`・`し**てんの**` はどれも
                # 正しい形。白名簿に足すと五段の推定まで開いてしまう
                # （`しる`＝知る の活用が全部立つ）ので、**ここだけ**の
                # 閉じた枝にする。これが無いと `してんの` が説明できず、
                # 芯の再構築が **`進展の`** にしていた（初期で実測）。
                if stem == 'し':
                    stack.append((j, 'R'))
                _onbin_only = (ln < 2 and stem not in _BASIC_STEMS_1)
                # イ音便（ひいた・きいた・しいて: 引く・聞く・敷く の く→い）も音便。い の直後が た・て・だ・で のときだけ
                # （2026-11-06 正しい文 風邪をひいたので が紫）。CN_POS_I_ONBIN=0 で前のまま
                if _onbin_only and not (run[j] in 'っん' or (
                        run[j] == 'い' and run[j + 1:j + 2] in ('た', 'て', 'だ', 'で')
                        and ((stem + 'く') in words or (stem + 'ぐ') in words)
                        and __import__('os').environ.get('CN_POS_I_ONBIN') != '0')):
                    continue
                c2 = run[j]
                for u, row in _GODAN_ROW.items():
                    if (stem + u) not in words:
                        continue
                    a, i_, e, o, onb = row
                    if stems_only and u != 'る' and (stem + i_) not in words:
                        continue                  # 連用形が無い＝用言ではない
                    if not _native_verb_family_allows(stem+u,'五段'):
                        if (u=='る' and not _onbin_only
                                and _native_verb_family_allows(stem+u,'一段')):
                            stack.append((j,'E'))
                        continue
                    if (c2 != u and _noun_only_kana(stem + u)
                            and not (stem[0] in 'おご' and (stem + u)[1:] in words)):
                        # 48-DI: 名詞の読みは活用させない（びょ＋え）。言い切りの形
                        # （とうちゃく｜まち・かんりょう｜ちゅう の切れ目）と、お／ご＋動詞
                        # （お＋まち）は前どおり読む（塞ぐと正しい文に紫が立った）
                        continue
                    if _onbin_only:
                        if onb and c2 == onb:
                            stack.append((j + 1,
                                          'TSU' if onb != 'ん' else 'N'))
                        continue
                    if c2 == u:
                        stack.append((j + 1, 'Ev' if stems_only else 'END'))
                    if c2 == a:
                        stack.append((j + 1, 'MZ'))
                    if c2 == i_:
                        stack.append((j + 1, 'R'))
                    if c2 == e:
                        stack.append((j + 1, 'E'))
                    if onb and c2 == onb:
                        stack.append((j + 1, 'TSU' if onb != 'ん' else 'N'))
                    if c2 == o and j + 1 < n and run[j + 1] == 'う':
                        stack.append((j + 2, 'Ev' if stems_only else 'END'))
                    if (u == 'る' and stem[-1] in _ICHIDAN_TAIL
                            and _native_verb_family_allows(stem+u,'一段')):
                        stack.append((j, 'E'))
    return False


def _is_hira(c):
    return 'ぁ' <= c <= 'ゖ' or c == 'ー'


def _is_kanji(c):
    return '一' <= c <= '鿿'


def _is_kata(c):
    return 'ァ' <= c <= 'ヶ'


def prolonged_small_vowel(text):
    """A small vowel that extends the preceding kana's own vowel sound."""
    if len(text)<2 or text[-1] not in 'ぁぃぅぇぉ':return False
    vowels=('あかさたなはまやらわがざだばぱゃ',
            'いきしちにひみりぎじぢびぴ',
            'うくすつぬふむゆるぐずづぶぷゅ',
            'えけせてねへめれげぜでべぺ',
            'おこそとのほもよろをごぞどぼぽょ')
    return text[-2] in vowels['ぁぃぅぇぉ'.index(text[-1])]

def prolonged_quotative(text):
    """A prolonged voice before と, including the expressive small っ."""
    for index,small in enumerate(text):
        if (small in 'ぁぃぅぇぉ' and prolonged_small_vowel(text[:index+1])
                and text[index+1:].startswith(('と','っと','ーと','ーっと'))):
            return True
    return False


def _exclamation_shape(run):
    """
    **擬音・かけ声・伸ばしの形**か（印を立てない側の門）。

    実機メモにはセリフ・鳴き声の材料がある（うほうほ・ふぎゃー・
    月夜さまーっ・ふぇぇん）。どれも語の表では説明が付かないが、
    **形そのものが「声」**であって誤字ではない。閉じた形で除く:

      ・2字2回（うほうほ・わうわう——ABAB は補正の道が別に持つ）
      ・末尾が促音・長音（かくごっ・ふぎゃー——叫び・伸ばし）
      ・小書きの母音を含む短いもの（くぅーん・ふぇぇん）
      ・短くて長音を含む（どりーん・すりーぷ）
    """
    if len(run) == 4 and run[:2] == run[2:]:
        return True
    if run[-1] in 'っー':
        return True
    if run.endswith('ーん'):
        return True                      # どりーん・つんぼよーん
    if len(run) <= 5 and any(c in 'ぁぃぅぇぉ' for c in run):
        # 48-AGM: a lone terminal small vowel is a voice spelling only when
        # its native word/inflection or vowel prolongation supports it.
        # A small glyph alone must not hide an otherwise unexplained stem.
        if len(run)>=4 and run[-1] in 'ぁぃぅぇぉ' and not any(c in 'ぁぃぅぇぉゃゅょ' for c in run[:-1]):
            from morphology import HAS_JANOME, tokenize, dictionary_inflections
            if not HAS_JANOME:return True
            large=run[:-1]+dict(zip('ぁぃぅぇぉ','あいうえお'))[run[-1]]
            prolonged=prolonged_small_vowel(run)
            if not (prolonged or dictionary_inflections(run) or dictionary_inflections(large)
                    or any(t.has_reading and t.pos in ('感動詞','フィラー') for text in (run,large) for t in tokenize(text))
                    or explain_kana_run(large,before_kanji=False)):
                return False
        return True
    if len(run) <= 4 and 'ー' in run:
        return True
    return False


def _completed_kana_attachment_spans(line):
    """An explicit field end closes two otherwise pending grammatical slots.

    A small unfinished fragment remains untouched. The evidence concerns the
    source POS and attachment, never a correction candidate or intended word.
    """
    from morphology import COLUMN_SEPARATOR, HAS_JANOME, tokenize
    if not HAS_JANOME:
        return ()
    from reading_segments import native_nominal_phrase_faces
    out = []
    left = 0
    for separator in COLUMN_SEPARATOR.finditer(line):
        right = separator.start()
        field = line[left:right].rstrip()
        if field and all('ぁ' <= c <= 'ゖ' or c == 'ー' for c in field):
            parts = tokenize(field)
            if (len(parts) >= 2 and parts[-2].surface == 'な'
                    and parts[-2].pos == '助動詞'
                    and parts[-2].infl_form == '体言接続'
                    and parts[-1].surface == 'も'
                    and parts[-1].pos == '助詞'
                    and parts[-1].end == len(field)):
                out.append((left, left + len(field)))
            if (len(parts) >= 4 and parts[0].pos == '助詞'
                    and parts[0].pos_sub == '副助詞'
                    and parts[1].surface == 'の'
                    and parts[1].pos_sub == '連体化'
                    and parts[2].pos == '動詞'
                    and parts[3].surface == 'た'
                    and parts[3].pos == '助動詞'
                    and native_nominal_phrase_faces(field[parts[3].end:])):
                out.append((left, left + len(field)))
        left = separator.end()
    return tuple(dict.fromkeys(out))



def _completed_orphan_attachment_spans(line):
    """A closed field cannot attach initial genitive の to an absent noun.

    Require a dependent nominal followed by quotative って and an existential
    auxiliary parse. Ordinary quoted names and open fragments stay outside.
    """
    from morphology import COLUMN_SEPARATOR, HAS_JANOME, tokenize
    if not HAS_JANOME:
        return ()
    out=[];left=0
    for separator in COLUMN_SEPARATOR.finditer(line):
        field=line[left:separator.start()].rstrip()
        parts=tokenize(field) if field.startswith('の') else ()
        if (len(parts)==5 and parts[0].surface=='の'
                and parts[0].pos=='助詞' and parts[0].pos_sub=='連体化'
                and parts[1].pos=='名詞' and parts[1].pos_sub.startswith('非自立')
                and parts[2].surface=='って' and parts[2].pos=='助詞'
                and parts[3].surface=='い' and parts[3].pos=='動詞'
                and parts[4].surface=='ます' and parts[4].pos=='助動詞'
                and parts[4].end==len(field)):
            out.append((left,left+len(field)))
        left=separator.end()
    return tuple(out)

def unexplained_shifted_predicate_tails(line):
    """Original native predicate stem plus a broken functional prefix.

    A visible terminal small vowel cannot be a prolongation of another
    vowel, a native voice spelling, or a quoted example here. No repaired
    word supplies the source boundary or the anomaly.
    """
    if not line or not any(c in line for c in 'ぁぃぅぇぉ'):return ()
    import re
    from morphology import (HAS_JANOME,tokenize,dictionary_inflections,
                            native_suru_form,native_sahen_compound_reading)
    from literal_examples import protected_ranges,overlaps
    if not HAS_JANOME:return ()
    protected=protected_ranges(line);out=[]
    for match in re.finditer(r'[^\t\r\n⇒→、,。！？!?;；]+',line):
        field=match.group().rstrip();end=match.start()+len(field)
        if not field or field[-1] not in 'ぁぃぅぇぉ':continue
        parts=tokenize(field)
        from types import SimpleNamespace
        from reading_segments import native_case_positions
        starts={0}|{p.start for p in parts if p.pos=='動詞' and p.has_reading}|{c+1 for c in native_case_positions(field,parts)}
        heads=list(parts)
        # Recover an exact original continuative at a source word/case
        # boundary even when the malformed suffix changed the best parse.
        # No repaired spelling or candidate supplies this stem.
        for start in sorted(starts):
            for cut in range(start+1,min(len(field)-1,start+18)):
                surface=field[start:cut]
                if not all('ぁ'<=c<='ゖ' for c in surface):continue
                if any(pos.startswith('動詞,自立,') and form=='連用形' and rd==surface
                       for pos,form,base,rd in dictionary_inflections(surface) or ()):
                    heads.append(SimpleNamespace(surface=surface,pos='動詞',pos_sub='自立',
                        infl_form='連用形',reading=surface,has_reading=True,start=start,end=cut))
        for head in heads:
            # The exact native inflection below proves the stem in kana
            # as well as kanji. Script choice alone cannot hide a broken tail.
            if not head.has_reading:continue
            forms=dictionary_inflections(head.surface) or ()
            stems=[]
            if (head.pos=='動詞' and head.pos_sub=='自立' and head.infl_form=='連用形'
                    and any(pos.startswith('動詞,自立,') and form==head.infl_form and rd==head.reading
                            for pos,form,base,rd in forms)):
                stems.append((head.end,head.reading))
            elif (head.pos=='名詞' and head.pos_sub=='サ変接続'
                    and (any(pos.startswith('名詞,サ変接続,') and rd==head.reading
                             for pos,form,base,rd in forms)
                         or native_sahen_compound_reading(head.surface)==head.reading)):
                # A malformed tail can swallow the source suru stem (しま).
                # Exact native suru forms recover only that existing boundary.
                following=field[head.end:]
                for size in range(1,min(3,len(following))+1):
                    literal=following[:size]
                    if native_suru_form(literal,'連用形',literal,False):
                        stems.append((head.end+size,head.reading+literal))
            for cut,reading in stems:
                tail=field[cut:]
                if (not 2<=len(tail)<=10 or not all('ぁ'<=c<='ゖ' for c in tail)
                        or any(c in tail[:-1] for c in 'ぁぃぅぇぉゃゅょ')
                        or prolonged_small_vowel(tail)):continue
                start=match.start()+head.start
                if overlaps(start,end,protected):continue
                prefix=tail[:-1]
                if not any(piece.startswith(prefix) and piece!=prefix for piece,state in _PIECES['R']):continue
                large=prefix+dict(zip('ぁぃぅぇぉ','あいうえお'))[tail[-1]]
                if any(explain_kana_run(value,no_words=True,initial_state='R',before_kanji=False)
                       for value in (tail,large)):continue
                out.append((start,end,match.start()+cut,reading+tail))
    # A complete original predicate owns an internal continuation with
    # the same functional tail. Keep separate predicates, never nested
    # stems created by an alternative best-token split of that predicate.
    unique=tuple(dict.fromkeys(out))
    return tuple(row for row in unique if not any(
        a<row[0] and b==row[1] and cut==row[2]
        for a,b,cut,reading in unique))



def _interrupted_sahen_past_spans(line, store):
    """Native object + sahen noun + stray verb + しました cannot connect."""
    if 'を' not in line or 'しました' not in line:
        return ()
    from corrector import make_tokenizer
    from literal_examples import protected_ranges, overlaps

    parts=list(make_tokenizer(store)(line))
    protected=protected_ranges(line)
    out=[]
    for i in range(len(parts)-6):
        obj,case,head,extra,suru,aux,past=parts[i:i+7]
        if (not obj[5] or not obj[1].startswith('名詞')
                or case[0]!='を' or not case[5]
                or not case[1].startswith('助詞:格助詞')
                or not head[5] or not head[1].startswith('名詞:サ変接続')
                or not extra[5] or len(extra[0])!=1
                or extra[0] in ('し','て')
                or not extra[1].startswith('動詞:自立')
                or suru[0]!='し' or not suru[5]
                or not suru[1].startswith('動詞:自立')
                or suru[6]!='連用形'
                or aux[0]!='まし' or not aux[5]
                or not aux[1].startswith('助動詞')
                or past[0]!='た' or not past[5]
                or not past[1].startswith('助動詞')
                or any(a[4]!=b[3] for a,b in
                       ((obj,case),(case,head),(head,extra),
                        (extra,suru),(suru,aux),(aux,past)))
                or overlaps(head[3],past[4],protected)):
            continue
        out.append((extra[3],suru[4]))
    return tuple(out)




def _interrupted_sahen_auxiliary_spans(line, store):
    """A non-independent verb cannot follow native し without a connective."""
    if 'を' not in line or 'まし' not in line:
        return ()
    from corrector import make_tokenizer
    from literal_examples import protected_ranges, overlaps

    parts = list(make_tokenizer(store)(line))
    protected = protected_ranges(line)
    out = []
    for i in range(len(parts)-6):
        obj, case, head, suru, extra, aux, past = parts[i:i+7]
        if (not obj[5] or not obj[1].startswith('名詞')
                or case[0] != 'を' or not case[5]
                or not case[1].startswith('助詞:格助詞')
                or not head[5] or not head[1].startswith('名詞:サ変接続')
                or suru[0] != 'し' or not suru[5]
                or not suru[1].startswith('動詞:自立') or suru[6] != '連用形'
                or extra[0] != 'い' or not extra[5]
                or not extra[1].startswith('動詞:非自立')
                or aux[0] != 'まし' or not aux[5]
                or not aux[1].startswith('助動詞')
                or past[0] != 'た' or not past[5]
                or not past[1].startswith('助動詞')
                or any(a[4] != b[3] for a, b in
                       ((obj, case), (case, head), (head, suru),
                        (suru, extra), (extra, aux), (aux, past)))
                or overlaps(head[3], past[4], protected)):
            continue
        out.append((suru[3], extra[4]))
    return tuple(out)


def _trailing_noun_after_polite_past_spans(line, store):
    """A bare noun after completed しました is not a sentence ending."""
    if 'を' not in line or 'ました' not in line:
        return ()
    from corrector import make_tokenizer
    from literal_examples import protected_ranges, overlaps

    parts=list(make_tokenizer(store)(line))
    protected=protected_ranges(line)
    out=[]
    for i in range(len(parts)-7):
        obj,case,head,suru,aux,past,extra,punct=parts[i:i+8]
        if (not obj[5] or not obj[1].startswith('名詞')
                or case[0]!='を' or not case[5]
                or not case[1].startswith('助詞:格助詞')
                or not head[5] or not head[1].startswith('名詞:サ変接続')
                or suru[0]!='し' or not suru[5]
                or not suru[1].startswith('動詞:自立') or suru[6]!='連用形'
                or aux[0]!='まし' or not aux[5]
                or not aux[1].startswith('助動詞')
                or past[0]!='た' or not past[5]
                or not past[1].startswith('助動詞')
                or len(extra[0])!=1 or not extra[5]
                or not extra[1].startswith('名詞') or len(extra[2])!=1
                or punct[0]!='。' or not punct[1].startswith('記号:句点')
                or any(a[4]!=b[3] for a,b in
                       ((obj,case),(case,head),(head,suru),(suru,aux),
                        (aux,past),(past,extra),(extra,punct)))
                or overlaps(head[3],extra[4],protected)):
            continue
        out.append((past[3],extra[4]))
    return tuple(out)


def _past_before_sahen_without_connective_spans(line, store):
    """A completed てた action cannot directly take another finite action."""
    if 'を' not in line or 'てた' not in line or 'します' not in line:
        return ()
    from corrector import make_tokenizer
    from literal_examples import protected_ranges, overlaps

    parts=list(make_tokenizer(store)(line))
    protected=protected_ranges(line)
    out=[]
    for i in range(len(parts)-7):
        obj,case,verb,te,past,head,suru,aux=parts[i:i+8]
        if (not obj[5] or not obj[1].startswith('名詞')
                or case[0]!='を' or not case[5]
                or not case[1].startswith('助詞:格助詞')
                or not verb[5] or not verb[1].startswith('動詞:自立')
                or verb[6]!='連用形'
                or te[0]!='て' or not te[5]
                or not te[1].startswith('動詞:非自立')
                or past[0]!='た' or not past[5]
                or not past[1].startswith('助動詞')
                or not head[5] or not head[1].startswith('名詞:サ変接続')
                or suru[0]!='し' or not suru[5]
                or not suru[1].startswith('動詞:自立') or suru[6]!='連用形'
                or aux[0]!='ます' or not aux[5]
                or not aux[1].startswith('助動詞')
                or any(a[4]!=b[3] for a,b in
                       ((obj,case),(case,verb),(verb,te),(te,past),
                        (past,head),(head,suru),(suru,aux)))
                or overlaps(verb[3],aux[4],protected)):
            continue
        out.append((te[3],past[4]))
    return tuple(out)


def _double_native_verb_polite_tail_spans(line, store):
    """Native し + native まし + てた lacks a valid verb connection."""
    if 'を' not in line or 'してた' not in line:
        return ()
    from corrector import make_tokenizer
    from literal_examples import protected_ranges, overlaps

    parts=list(make_tokenizer(store)(line))
    protected=protected_ranges(line)
    out=[]
    for i in range(len(parts)-6):
        obj,case,head,suru,second,te,past=parts[i:i+7]
        if (not obj[5] or not obj[1].startswith('名詞')
                or case[0]!='を' or not case[5]
                or not case[1].startswith('助詞:格助詞')
                or not head[5] or not head[1].startswith('名詞:サ変接続')
                or suru[0]!='し' or not suru[5]
                or not suru[1].startswith('動詞:自立') or suru[6]!='連用形'
                or not second[5] or second[2]!='まし'
                or not second[1].startswith('動詞:自立') or second[6]!='連用形'
                or te[0]!='て' or not te[5]
                or not te[1].startswith('動詞:非自立')
                or past[0]!='た' or not past[5]
                or not past[1].startswith('助動詞')
                or any(a[4]!=b[3] for a,b in
                       ((obj,case),(case,head),(head,suru),(suru,second),
                        (second,te),(te,past)))
                or overlaps(head[3],past[4],protected)):
            continue
        out.append((suru[3],te[4]))
    return tuple(out)


# 48-CP: 丁寧の ます は動詞の連用形（い段・え段・し・き）にしか付かない。
# 文末で閉じる ます の直前がそれ以外の字なら、述語が壊れている
# （`そうじをとました`・`しんぶんをよこます`・`いはます`）。
# 名詞の 真下（〜のました）・鱒（さけとます）と ますます・ですます は語
# なので除く。
_RENYOU_FINAL_KANA = frozenset('いきぎしじちぢにひびぴみりえけげせぜてでねへべぺめれ')
_POLITE_FINAL_TAILS = ('ませんでした', 'ましょう', 'ますか', 'ました', 'ません', 'ます')
_SENTENCE_CLOSERS = frozenset('。．.、，,！？!?」』）)】 \u3000\t\n')


def _mizen_before_verb_spans(line):
    """漢字を含む動詞の未然形（読ま・取り掛か）のすぐ後ろに、別の自立の動詞（する）が続く所。未然形の後ろは
    ない・れる・せる などの助動詞・接尾だけで、自立の動詞は続かない（2026-11-28 補正担当: 重い行の答え
    「取り掛かする」に紫が無かった）。CN_GRAMMAR_MIZEN_VERB=0 で前のまま"""
    import os
    if os.environ.get('CN_GRAMMAR_MIZEN_VERB') == '0' or not line:
        return ()
    try:
        from morphology import tokenize
        toks = list(tokenize(line))
    except Exception:
        return ()
    out = []
    for k in range(len(toks) - 1):
        t, u = toks[k], toks[k + 1]
        if t.pos != '動詞' or not str(t.pos_sub or '').startswith('自立') \
                or t.infl_form not in ('未然形', '体言接続特殊２'):
            continue
        if not any(_is_kanji(c) for c in t.surface) or t.end != u.start:
            continue
        if u.pos != '動詞' or not str(u.pos_sub or '').startswith('自立'):
            continue
        out.append((t.start, u.end))
    return tuple(out)


def _polite_tail_after_non_renyou_spans(line):
    """文末の丁寧の ます 類の直前が、連用形の字でない位置。"""
    if 'ま' not in line:
        return ()
    from literal_examples import protected_ranges, overlaps
    out = []
    n = len(line)
    i = 0
    while i < n:
        if not _is_hira(line[i]):
            i += 1
            continue
        j = i
        while j < n and _is_hira(line[j]):
            j += 1
        run, start, i = line[i:j], i, j
        if j < n and line[j] not in _SENTENCE_CLOSERS:
            continue
        for tail in _POLITE_FINAL_TAILS:
            if not run.endswith(tail):
                continue
            if len(run) > len(tail):
                head = run[:-len(tail)]
                ch = head[-1]
                if (ch not in _RENYOU_FINAL_KANA
                        and not (ch == 'の' and tail == 'ました')
                        and not (ch in 'とや' and tail == 'ます')
                        and not run.endswith(('ますます', 'ですます'))):
                    a = start + len(head) - 1
                    if not overlaps(a, j, protected_ranges(line)):
                        out.append((a, j))
            break
    return tuple(out)


# 48-CU: する（し＋ます類）が直に付くのは、動作の名詞（旅行・電話）・
# 副詞（ゆっくり）・形容詞の く形（おおきく）だけ。それ以外の かなの塊が
# し＋ます の直前に裸で置かれていたら、その塊が壊れている
# （`くるまのかぎをにくしました`——くるまの・かぎを・しました はそれぞれ
# 成立し、説明の付かない にく だけが残る）。印はその塊だけに立てる。
# 五段サ行の連用形（なくし・かえし）として読めるなら壊れていない。
_SURU_POLITE_TAILS = ('しませんでした', 'しましょう', 'しますか', 'しました',
                      'しません', 'します')
_SURU_HEAD_DELIMITERS = frozenset('をがはもでへとに')


def _suru_head_is_sound(head, dict_index):
    """かなの塊 head に し＋ます が続いてよいか（辞書で確かめる）。"""
    from morphology import dictionary_base_pos, dictionary_inflections
    # 五段サ行の連用形（なくし・さがし）
    for surface in (dict_index.inflected_surfaces_for_reading(head + 'し') or ()):
        for pos, form, base, rd in dictionary_inflections(surface) or ():
            if pos.startswith('動詞,') and form.startswith('連用') and rd == head + 'し':
                return True
    # 動作の名詞・副詞（旅行・ゆっくり）。辞書は 寝坊・怪我 を普通名詞と
    # しか書かないので、2字以上の表記を持つ名詞の読みなら受ける。
    # 判定の決め手は「し の前の塊が、何の語の読みでもない」こと（にく）
    for surface in (dict_index.surfaces_for_reading(head) or ()):
        for pos in dictionary_base_pos(surface) or ():
            if pos.startswith(('名詞,', '副詞,')) and not pos.startswith(
                    ('名詞,接尾,', '名詞,非自立,', '名詞,固有名詞,')):
                return True
    # かなで書く副詞・動作の名詞そのもの（どきどき・うっかり）
    for pos in dictionary_base_pos(head) or ():
        if pos.startswith(('名詞,サ変接続,', '副詞,')):
            return True
    # かなで打った外来語の名詞（ぷれい＝プレイ・すきゃん＝スキャン）
    from reading_segments import native_katakana_nominal_face
    if native_katakana_nominal_face(head):
        return True
    # どう・こう・そう（機能語の表に在るもの）
    if head in _load_tables()[1]:
        return True
    # 謙譲の お／ご＋連用形・動作の名詞（おかけします・ごれんらくします）
    if len(head) >= 3 and head[0] in 'おご' and _suru_head_is_sound(head[1:], dict_index):
        return True
    if len(head) >= 3 and head[0] in 'おご':
        for surface in (dict_index.inflected_surfaces_for_reading(head[1:]) or ()):
            for pos, form, base, rd in dictionary_inflections(surface) or ():
                if pos.startswith('動詞,') and form.startswith('連用') and rd == head[1:]:
                    return True
    # 形容詞の連用形（おおきく・はやく）＋する
    if len(head) >= 2 and head[-1] == 'く':
        for surface in (dict_index.inflected_surfaces_for_reading(head) or ()):
            for pos, form, base, rd in dictionary_inflections(surface) or ():
                if pos.startswith('形容詞,') and form.startswith('連用') and rd == head:
                    return True
    return False


def _bare_head_before_suru_spans(line, dict_index):
    """し＋ます の直前に置けない かなの塊（48-CU）。"""
    if dict_index is None or 'しま' not in line:
        return ()
    from literal_examples import protected_ranges, overlaps
    out = []
    n = len(line)
    i = 0
    while i < n:
        if not _is_hira(line[i]):
            i += 1
            continue
        j = i
        while j < n and _is_hira(line[j]):
            j += 1
        run, start, i = line[i:j], i, j
        if j < n and line[j] not in _SENTENCE_CLOSERS:
            continue
        tail = next((t for t in _SURU_POLITE_TAILS if run.endswith(t)), None)
        if tail is None:
            continue
        cut = len(run) - len(tail)
        # 助詞の直後の塊だけを見る。前に何も無い行頭の連続と、漢字・
        # カタカナの直後の連続（送り仮名かもしれない）は区切りが言えない
        heads = []
        for p in range(cut - 1, -1, -1):
            if run[p] not in _SURU_HEAD_DELIMITERS:
                continue
            if p == 0 and start > 0 and not _is_hira(line[start - 1]) \
                    and line[start - 1] not in _SENTENCE_CLOSERS:
                pass                         # 漢字＋を（鍵を）の を は助詞
            elif p == 0:
                continue                     # 行頭の を・が… は語の頭
            heads.append(p + 1)
        # 行頭・句読点のあとの連続は、頭から し の前までも1つの塊として見る
        # （よろしくおねがいします の が・おとどけします の と は語の中）
        # 謙譲の お／ご は新しい語の頭（よろしく｜おねがいします）
        heads.extend(p for p in range(1, cut - 1) if run[p] in 'おご')
        if cut and (start == 0 or line[start - 1] in _SENTENCE_CLOSERS
                    or not (_is_kanji(line[start - 1]) or _is_kata(line[start - 1])
                            or _is_hira(line[start - 1]))):
            heads.append(0)
        if not heads:
            continue
        if any(h == cut for h in heads):
            continue                         # 助詞＋しました（しゅくだいをしました）
        if any(_suru_head_is_sound(run[h:cut], dict_index) for h in heads):
            continue
        # 区切りの字が無くても、し の直前の2字以上が語なら壊れていない
        # （もういちど｜かくにんします・さんまい｜よういします）
        if any(_suru_head_is_sound(run[k:cut], dict_index)
               for k in range(max(0, cut - 8), cut - 1)):
            continue
        # 印は、成立した句（かぎを）のすぐあとの塊に立てる。助詞が2つ
        # 続く位置（を｜に）の2つ目は、塊の中の字として扱う
        real = [h for h in heads if h and run[h - 1] in _SURU_HEAD_DELIMITERS
                and not (h >= 2 and run[h - 2] in _SURU_HEAD_DELIMITERS)]
        h = max(real) if real else max(heads)
        a, b = start + h, start + cut
        if not overlaps(a, b, protected_ranges(line)):
            out.append((a, b))
    return tuple(out)


# 48-CW: ような・みたいな は連体形で、次に名詞が要る。助詞1字で
# 連続が終わる（`きりがないようなも`）なら、名詞が抜けたか ように の
# 打ち間違い。ようなもの・ようなもん のように名詞が続く形は立たない。
_ATTRIBUTIVE_LIKE = ('みたいな', 'ような')


def _attributive_before_particle_spans(line):
    """ような／みたいな＋助詞1字で連続が終わる位置（48-CW）。"""
    if 'な' not in line:
        return ()
    from literal_examples import protected_ranges, overlaps
    out = []
    n = len(line)
    i = 0
    while i < n:
        if not _is_hira(line[i]):
            i += 1
            continue
        j = i
        while j < n and _is_hira(line[j]):
            j += 1
        run, start, i = line[i:j], i, j
        if j < n and line[j] not in _SENTENCE_CLOSERS:
            continue
        if len(run) < 4 or run[-1] not in 'もをがはで':
            continue
        # 行の終わり（打っている途中: ようなも＋の）は見ない。後ろに区切りが
        # 来て並びが閉じたときだけ（きりがないようなも　　（…））。
        if j >= n:
            continue
        for head in _ATTRIBUTIVE_LIKE:
            if run[:-1].endswith(head):
                a = start + len(run) - 1 - len(head)
                if not overlaps(a, j, protected_ranges(line)):
                    out.append((a, j))
                break
    return tuple(out)


# 48-CZ / AI の判断 / 2026-10-12: 文末の丁寧の ます類 が1字崩れた形。
# 動詞の連用形（いき・まってい）の直後で並びが
#   ・まか で終わる（ますか の す が抜けた：いきまか）
#   ・す で終わる（ます の ま が抜けた：いきす）
# 場合は、ます類 が崩れている。末尾が辞書の語（かえす＝返す・いす＝椅子）の
# 読みで終われるなら壊れていない。
def _verb_continuative_end(head, dict_index):
    """head の末尾が、2字以上の動詞の連用形の読みで終わるなら、その字数（最長）。"""
    from morphology import dictionary_inflections
    found = 0
    for k in range(2, min(6, len(head)) + 1):
        r = head[-k:]
        for surface in (dict_index.inflected_surfaces_for_reading(r) or ()):
            if any(pos.startswith('動詞,') and form.startswith('連用') and rd == r
                   for pos, form, base, rd in dictionary_inflections(surface) or ()):
                found = k
                break
    if not found and head.endswith(('てい', 'でい')):
        found = 2
    return found


def _ends_with_word_reading(run, dict_index, shortest=2):
    """run の末尾 shortest 字以上が、辞書の語の読み（活用形を含む）で終われるか。"""
    for k in range(shortest, min(6, len(run)) + 1):
        r = run[-k:]
        if dict_index.surfaces_for_reading(r, limit=1):
            return True
        if dict_index.inflected_surfaces_for_reading(r):
            return True
    return False


def _ends_with_noun_reading(run, dict_index):
    """run の末尾2字以上が、名詞・副詞の読みで終われるか（いま・あたま・たま）。"""
    from morphology import dictionary_base_pos
    if run.endswith(('ていま', 'でいま')):
        return False  # まってい＋ま は 待っています の崩れ（今 ではない）
    for k in range(2, min(6, len(run)) + 1):
        r = run[-k:]
        faces = list(dict_index.surfaces_for_reading(r) or ()) + [r]
        if r == 'いま' or any(pos.startswith(('名詞,', '副詞,'))
                              for face in faces for pos in dictionary_base_pos(face) or ()):
            return True
    return False


def _broken_polite_tail_spans(line, dict_index):
    """連用形の後ろの ます類 が1字崩れて文が終わる位置（48-CZ）。"""
    if dict_index is None or ('まか' not in line and 'す' not in line and 'またし' not in line):
        return ()
    from literal_examples import protected_ranges, overlaps
    out = []
    n = len(line)
    i = 0
    while i < n:
        if not _is_hira(line[i]):
            i += 1
            continue
        j = i
        while j < n and _is_hira(line[j]):
            j += 1
        run, start, i = line[i:j], i, j
        if j < n and line[j] not in _SENTENCE_CLOSERS:
            continue
        if (run.endswith('まか') and not run.endswith('ますか')
                and not _ends_with_noun_reading(run[:-1], dict_index)):
            # いまか（今か）・あたまか のように ま で終わる語なら壊れていない
            cut = len(run) - 2
        elif run.endswith('またし'):
            # 48-DJ: ました の し と た の入れ替わり（とどきまたし）
            cut = len(run) - 3
        elif (run.endswith('す') and not run.endswith(('ます', 'です'))
                and not _ends_with_word_reading(run, dict_index, shortest=3)):
            # 2字の読み（きす）は何にでも当たるので、3字以上の語（かえす）で見る
            cut = len(run) - 1
        else:
            continue
        head = run[:cut]
        if len(head) < 2 or not (_verb_continuative_end(head, dict_index)
                                 or run.endswith('またし') and len(head) >= 3
                                 and head.endswith('し')):
            continue
        a = start + cut
        if not overlaps(a, j, protected_ranges(line)):
            out.append((a, j))
    return tuple(out)


# 48-DG / 2026-10-12: 目的の に は連用形に付く（買いに行く・迎えに行く）。
# 終止形＋に＋行く（むかうにいきます）は崩れ。行くに行けない・言うに言えない
# の形は後ろが いけ／いえ なので当たらない。
_PURPOSE_GO_HEADS = ('いきま', 'いきた', 'いきたい', 'いく', 'いった', 'いって', 'いこう')


def _terminal_before_purpose_spans(line, dict_index):
    if dict_index is None or 'にい' not in line:
        return ()
    from morphology import dictionary_inflections
    from literal_examples import protected_ranges, overlaps
    out = []
    n = len(line)
    for a in range(2, n - 2):
        if line[a] != 'に' or not line.startswith(_PURPOSE_GO_HEADS, a + 1):
            continue
        if line.startswith('いくら', a + 1) or line.startswith('いくつ', a + 1):
            continue
        b = a
        while b > 0 and _is_hira(line[b - 1]):
            b -= 1
        head = line[b:a]
        if len(head) < 2 or head[-1] not in 'うくぐすずつぬぶむるゆふ':
            continue
        verb = 0
        for k in range(2, min(6, len(head)) + 1):
            r = head[-k:]
            for surface in (dict_index.inflected_surfaces_for_reading(r) or ()):
                if any(pos.startswith('動詞,') and form == '基本形' and rd == r
                       for pos, form, base, rd in dictionary_inflections(surface) or ()):
                    verb = k
                    break
        if not verb or _ends_with_noun_reading(head, dict_index):
            continue
        # 連用形としても読める並び（かう＝買う…ではなく かい）は終止形なので見る。
        span = (a - 1, a + 1)
        if not overlaps(span[0], span[1], protected_ranges(line)):
            out.append(span)
    return tuple(out)


# 48-DH / 2026-10-12: かな配列で を は Shift＋わ。Shift が抜けると わ になる
# （てがみわかきました）。わ を を に戻すと、かなの並びがまるごと成り立ち、
# 元のままでは成り立たないときだけ見る。でんわ・にわ のように わ で終わる語は除く。
def _unshifted_wo_spans(line, dict_index):
    if dict_index is None or 'わ' not in line:
        return ()
    from reading_segments import completed_native_reading
    from literal_examples import protected_ranges, overlaps
    out = []
    n = len(line)
    i = 0
    while i < n:
        if not _is_hira(line[i]):
            i += 1
            continue
        j = i
        while j < n and _is_hira(line[j]):
            j += 1
        run, start, i = line[i:j], i, j
        if 'わ' not in run[1:-1] or len(run) < 5:
            continue
        whole = None
        for k in range(1, len(run) - 1):
            if run[k] != 'わ' or not _is_hira(run[k - 1]):
                continue
            if _ends_with_word_reading(run[:k + 1], dict_index, shortest=2):
                continue
            if whole is None:
                whole = completed_native_reading(run)
            if whole:
                break
            if completed_native_reading(run[:k] + 'を' + run[k + 1:]):
                a = start + k
                if not overlaps(a, a + 1, protected_ranges(line)):
                    out.append((a, a + 1))
    return tuple(out)


# 48-DK / 2026-10-12: 文末の決まった語尾（ください・ですか・ますか…）が1打だけ
# 崩れた形（くだそい・まださい・でかす）。崩れた語尾を戻すと並びがまるごと成り立ち、
# 元のままでは成り立たないときだけ見る。
_POLITE_END_TAILS = ('てください', 'ください', 'ですか', 'ますか', 'ていました', 'ました', 'ません',
                     'でした', 'ています', 'ます')


def _one_key_from(text, tail):
    if text == tail:
        return False
    if len(text) == len(tail) - 1:
        # 1字の打ち落とし（たべした＝たべ［ま］した）
        return any(tail[:k] + tail[k + 1:] == text for k in range(len(tail)))
    if len(text) != len(tail):
        return False
    diff = [k for k in range(len(tail)) if text[k] != tail[k]]
    if len(diff) == 1:
        return True
    return (len(diff) == 2 and diff[1] == diff[0] + 1
            and text[diff[0]] == tail[diff[1]] and text[diff[1]] == tail[diff[0]])


def _broken_polite_end_spans(line, dict_index):
    return tuple((a, b) for a, b, tail in _broken_polite_end_frames(line, dict_index))


_POLITE_END_OMISSIBLE = ('てください', 'ていました', 'ました', 'ています', 'ます')


def _polite_end_head_fits(head, tail, dict_index):
    """語尾の前の並びが、その語尾を受けられる形か（たに＋でした は受けない）。"""
    from morphology import tokenize
    parts = tokenize(head)
    if not parts or parts[-1].pos == '助詞' and parts[-1].surface not in ('て', 'で'):
        return False
    if tail.startswith('ま') or tail in ('てください', 'ています', 'ていました'):
        if len(head) >= 3 and head.endswith('し') and tail != 'てください':
            return True  # サ変の連用形（べんきょうし）
        return bool(dict_index is not None and _verb_continuative_end(head, dict_index))
    if tail == 'ください':
        return head.endswith(('て', 'で'))
    return True


_SMALL_KANA_LARGE = str.maketrans('ぁぃぅぇぉっゃゅょゎ', 'あいうえおつやゆよわ')


def _small_kana_style(text, tail):
    """崩れた字が小さい仮名（くださぃ・よみますぅ）か。書き手の崩しとして残す。"""
    return any(a != b and a in 'ぁぃぅぇぉゃゅょゎ' for a, b in zip(text, tail))


def _broken_polite_end_of_run(run, dict_index=None):
    from reading_segments import completed_native_reading
    from morphology import tokenize
    checked = None
    if any(len(t) >= 3 and run.endswith(t) and len(run) > len(t)
           and not run[:-len(t)].endswith(('て', 'で'))
           and _polite_end_head_fits(run[:-len(t)], t, dict_index) for t in _POLITE_END_TAILS):
        return None                       # 語尾はそろっている（にくしました を でした と見ない）
    for tail in _POLITE_END_TAILS:
        for size in (len(tail), len(tail) - 1):
            k = len(run) - size
            if k < 2 or size < 2 or not _one_key_from(run[k:], tail):
                continue
            if size < len(tail) and tail not in _POLITE_END_OMISSIBLE:
                continue
            if size == len(tail) and _small_kana_style(run[k:], tail):
                continue                  # くださぃ は書き手の崩し（打ち間違いではない）
            if size == len(tail) and run[-1] != tail[-1] and run[-1] == run[-2]:
                continue                  # ますす は2度打ち（直さない設定のまま。か に替えない）
            if (tail == 'ます' and dict_index is not None
                    and (dict_index.surfaces_for_reading(run[k:], limit=1)
                         or dict_index.inflected_surfaces_for_reading(run[k:]))):
                continue                  # まち・なす は語の読み（かんごし＋まち）
            if not _polite_end_head_fits(run[:k], tail, dict_index):
                continue
            # 漢字・カタカナの後ろの並び（を＋おくりのした・が＋こわれのした）や長い並びは
            # 語尾に近い助詞の後ろだけで見る（やくそくを｜わすれいました）
            cut = max((q for q in range(1, k - 1) if run[q - 1] in 'をがにはでとも'), default=0)
            body = run[cut:] if cut else run
            if checked is None:
                checked = (completed_native_reading(run) or completed_native_reading(body)
                           or body.endswith(('した', 'します')) and len(body) >= 4
                           and bool(_noun_reading_faces(body[:-2]))
                           and not (dict_index is not None
                                    and _verb_continuative_end(body[:-2], dict_index)))
            if checked:
                return None               # ほぞん＋した は サ変（ました の崩れではない）
            # 元の語尾が機能語だけで読める（ですが・ますが）なら崩れではない
            if all(t.has_reading and t.pos in ('助詞', '助動詞')
                   for t in tokenize(run) if t.end > k):
                return None
            if (completed_native_reading(run[:k] + tail)
                    or cut and completed_native_reading(body[:k - cut] + tail)):
                return k, tail
    return None


def _broken_polite_end_frames(line, dict_index):
    if dict_index is None:
        return ()
    from reading_segments import completed_native_reading
    from literal_examples import protected_ranges, overlaps
    out = []
    parts = None
    n = len(line)
    i = 0
    while i < n:
        if not _is_hira(line[i]):
            i += 1
            continue
        j = i
        while j < n and _is_hira(line[j]):
            j += 1
        run, start, i = line[i:j], i, j
        if j < n and line[j] not in _SENTENCE_CLOSERS:
            continue
        frame = _broken_polite_end_of_run(run, dict_index)
        if frame:
            k, tail = frame
            if parts is None:
                from morphology import tokenize
                parts = tokenize(line)
            if _written_te_auxiliary(line, start + k, j, parts):
                continue
            if _written_nominal_de_iru(line, start + k, j, tail, parts):
                continue
            # 書いたとおりで辞書の動詞の活用（もたら｜した を でした の崩れと見ない）: 崩れの頭の字を含む語が
            # 辞書の読みを持つ自立の動詞で、その頭より前から始まり、残りが助動詞・助詞だけ（2026-11-20 補正担当の
            # 例文の正しい文）。CN_PG_POLITE_END_VERB=0 で前のまま
            if __import__('os').environ.get('CN_PG_POLITE_END_VERB') != '0':
                _v = next((t for t in parts if t.start < start + k + 1 and start + k < t.end), None)
                if (_v is not None and _v.pos == '動詞' and (_v.pos_sub or '') == '自立' and _v.has_reading
                        and _v.start < start + k and len(_v.base_form or '') >= 3
                        and all(t.pos in ('助動詞', '助詞') for t in parts if t.start >= _v.end and t.end <= j)):
                    continue
            if not overlaps(start + k, j, protected_ranges(line)):
                out.append((start + k, j, tail))
    return tuple(out)


# 2026-10-15（説明書の更新で、初期状態に自然な文「花びらが水面に浮かんでいた」を
# 入れると でいた に紫）: 動詞の て形（浮かん・楽しん・揺らい）の後ろの
# て／で＋補助動詞（いた・みた・いました）は、書いたとおりで文法どおり。
# でした は動詞の て形には付かないので、1打違いの「崩れ」と見る根拠が無い。
# 判定は行の語の区切りで見る（並びだけでは 浮か｜ん の かん を缶・勘と読む）。
_TE_AUXILIARY_VERBS = frozenset(('いる', 'おる', 'ある', 'みる', 'しまう', 'おく', 'いく', 'ゆく',
                                 'くる', 'もらう', 'いただく', 'くれる', 'くださる', 'あげる',
                                 'やる', 'みせる'))


def _auxiliary_chain_ok(text, verbs=_TE_AUXILIARY_VERBS):
    """text（て・で の後ろ）が 補助動詞＋助動詞の正しい活用の連なりか（いた・いました）。"""
    from morphology import tokenize, dictionary_inflections
    parts = tokenize(text)
    if (not parts or parts[0].start != 0 or parts[-1].end != len(text)
            or parts[0].pos != '動詞'):
        return False
    # 補助動詞として辞書に在る形か（単独で切ると しまった を しまる と読むので、
    # 解析の札ではなく辞書の 非自立 の活用で見る）
    head = parts[0]
    if not any(pos.startswith('動詞,非自立') and base in verbs
               and form == head.infl_form
               for pos, form, base, _reading in dictionary_inflections(head.surface) or ()):
        return False
    for before, part in zip(parts, parts[1:]):
        if not (part.has_reading and before.end == part.start):
            return False
        form = before.infl_form or ''
        if part.pos == '助動詞':
            base = part.base_form
            if base in ('た', 'たい'):
                ok = form.startswith('連用')
            elif base == 'ます':
                ok = before.pos == '動詞' and form.startswith('連用')
            elif base in ('ない', 'ぬ', 'ん', 'う', 'よう'):
                ok = form.startswith('未然')
            else:
                ok = False
        elif part.pos == '助詞':
            ok = part is parts[-1] and part.pos_sub.startswith('終助詞') and form.startswith('基本')
        else:
            ok = False
        if not ok:
            return False
    return parts[0].has_reading


def _written_te_auxiliary(line, a, b, parts):
    """書いた語尾 line[a:b] が、動詞の て形の後ろの て／で＋補助動詞か。"""
    written = line[a:b]
    if len(written) < 2 or written[0] not in 'てで':
        return False
    head = next((t for t in parts if t.end == a), None)
    if (head is None or head.pos != '動詞' or not head.has_reading
            or not (head.infl_form or '').startswith('連用')):
        return False
    # 読ん・泳い は で、書い・食べ・し は て（行の解析が て形と見た形と合うものだけ）
    voiced = head.surface.endswith('ん') or (head.surface.endswith('い')
                                            and head.base_form.endswith('ぐ'))
    if written[0] != ('で' if voiced else 'て'):
        return False
    if not any(t.start == a for t in parts):
        return False
    return _auxiliary_chain_ok(written[1:])


# 同日（うにさんの選択「紫を消す」）: 名詞・形容動詞の語幹の後ろの で＋いる
# （ひとりでいた・きれいでいた・へいきでいた・がくせいでいます）も、書いたとおりの
# 自然な文として崩れと見ない。書いた語尾が で＋いる・おる の正しい活用の連なりで、
# 頭が名詞のとき。名詞かどうかは次のどれかで見る:
#   ・崩れの候補が でした（名詞の後ろに付く語尾。へいき＋でした が読める）——
#     かなだけの名詞は行の解析が切り損ねる（へいき を へ＋いき）ので、候補の読みで見る
#   ・行の解析が頭を名詞・副詞と読む（はだし・がくせい。候補は ています でも、
#     がくせ＋い を いる の連用形と見ただけ）
#   ・で＋いる を だった に置き換えた行の解析が頭を名詞と読む（しあわせでいます は
#     し＋あわ＋せ と切れるが、しあわせだった なら 幸せ）。名詞＋で＋いる は
#     名詞＋だった と同じところで言える（reading_segments.nominal_de_iru_copula）
# でした の打ち間違い（あめでいた）とは見分けられないが、それも紫を付けない
# （うにさんが選んだ側）。名詞の後ろは いる・おる だけ（で＋みた は 一人で見た の
# ように別の語になるので候補のまま）。頭を動詞と読む行（わすれでいます）は候補のまま。
_NOMINAL_STATE_VERBS = frozenset(('いる', 'おる'))


def _written_nominal_de_iru(line, a, b, tail, parts):
    """書いた語尾 line[a:b] が、名詞の後ろの で＋いる・おる の連なりか。"""
    written = line[a:b]
    if (len(written) < 2 or written[0] != 'で'
            or not _auxiliary_chain_ok(written[1:], _NOMINAL_STATE_VERBS)):
        return False
    if tail.startswith('で'):
        return True
    from morphology import tokenize
    for words in (parts, tokenize(line[:a] + 'だった')):
        head = next((t for t in words if t.end == a), None)
        if head is not None and head.has_reading and head.pos in ('名詞', '副詞'):
            return True
    return False


# 48-DM / 2026-10-12: な は形容動詞の語幹のあとに付く。ただの名詞＋な＋名詞
# （かいしゃなでんわ）は に・の の打ち間違い（な と に は隣のキー）。
# 名詞の読みのどの表記にも 形容動詞語幹・連体詞 が無いときだけ見る。
_NA_FUNCTION_HEADS = ('ので', 'のに', 'のだ', 'のです', 'ら', 'ど', 'んて', 'んか', 'んで', 'く', 'い',
                      'かった', 'さい', 'がら', 'がい', 'がく', 'ければ')


def _noun_reading_faces(reading):
    from corrector import table_surfaces_for_reading
    from morphology import dictionary_base_pos
    faces = table_surfaces_for_reading(reading, limit=8) or ()
    return [(face, tuple(dictionary_base_pos(face) or ())) for face in faces]


# 48-DP / 2026-10-12: 許しの 〜ても いい の て を た と打った形（あけたもいい）。
# 動詞の連用形の読みの後ろの たも／だも ＋ いい・よい・かまわ だけを見る。
_PERMISSION_HEADS = ('いい', 'よい', 'かまわ', 'けっこう')


def _ta_for_te_permission_spans(line, dict_index):
    if dict_index is None or 'もいい' not in line and 'もよい' not in line and 'もかまわ' not in line \
            and 'もけっこう' not in line:
        return ()
    from literal_examples import protected_ranges, overlaps
    out = []
    for a in range(2, len(line) - 3):
        if line[a] not in 'ただ' or line[a + 1] != 'も':
            continue
        if not line.startswith(_PERMISSION_HEADS, a + 2):
            continue
        head = line[:a]
        k = 0
        while k < len(head) and _is_hira(head[len(head) - 1 - k]):
            k += 1
        if k < 2 or head.endswith(('また', 'まだ')) or not _verb_continuative_end(head[-k:], dict_index):
            continue
        if not overlaps(a, a + 1, protected_ranges(line)):
            out.append((a, a + 1))
    return tuple(out)


def _plain_noun_before_na_spans(line, dict_index):
    if dict_index is None or 'な' not in line:
        return ()
    from literal_examples import protected_ranges, overlaps
    out = []
    n = len(line)
    for a in range(2, n - 2):
        if line[a] != 'な' or not _is_hira(line[a - 1]) or not _is_hira(line[a + 1]):
            continue
        rest = line[a + 1:]
        if rest.startswith(_NA_FUNCTION_HEADS):
            continue
        if any(_noun_reading_faces(line[a + 1 - k:a + 1]) for k in range(2, min(6, a + 1) + 1)
               if all(_is_hira(c) for c in line[a + 1 - k:a + 1])):
            continue  # みんな・おとな のように な で終わる語
        head = None
        for k in range(min(6, a), 1, -1):
            r = line[a - k:a]
            if not all(_is_hira(c) for c in r):
                continue
            faces = _noun_reading_faces(r)
            if faces:
                head = (r, faces)
                break
        if head is None:
            continue
        r, faces = head
        if line[:a].endswith(('じゃ', 'では', 'でわ')) or rest.startswith('さ'):
            continue  # しずかじゃなさすぎ（ない の語幹）
        if r.endswith('の') and len(r) >= 3 and _noun_reading_faces(r[:-1]):
            continue  # ひも＋の＋ながさ（名詞＋の の後ろの語の頭）
        pos = [p for face, ps in faces for p in ps]
        if not faces[0][1] or not faces[0][1][0].startswith(('名詞,一般', '名詞,サ変接続')):
            continue
        if any(p.startswith(('名詞,形容動詞語幹', '連体詞', '形容詞', '副詞', '名詞,副詞可能',
                             '名詞,代名詞', '名詞,ナイ形容詞語幹'))
               for p in pos):
            continue
        tail = None
        for k in range(min(6, n - a - 1), 1, -1):
            t = line[a + 1:a + 1 + k]
            if all(_is_hira(c) for c in t):
                tf = _noun_reading_faces(t)
                if tf and tf[0][1] and tf[0][1][0].startswith('名詞'):
                    tail = t
                    break
        if tail is None or _starts_word_reading(line, a, dict_index):
            continue
        if not overlaps(a, a + 1, protected_ranges(line)):
            out.append((a, a + 1))
    return tuple(out)


# 48-DA / AI の判断 / 2026-10-12: 助詞1字が2回続く打ち間違い（へやののそうじ）。
# 語の中に同じ並びを持つもの（ものの・ののしる・ににんさんきゃく・ででむし）は除く。
# はは（母）・もも（桃）・とと は語なので見ない。
_DOUBLED_PARTICLES = ('をを', 'のの', 'にに', 'がが', 'でで', 'へへ')
_DOUBLED_PARTICLE_WORDS = ('ものの', 'ののし', 'ののさま', 'ににん', 'ででむし', 'ががいも',
                           'へへえ', 'へへん')


def _starts_word_reading(line, a, dict_index):
    """line[a:] が2字以上の語の読みで始まるか（そこに にもつ・かれが がっこう）。"""
    if dict_index is None:
        return True  # 確かめられないときは印を付けない
    for k in range(2, 7):
        r = line[a:a + k]
        if len(r) < k or not all(_is_hira(c) for c in r):
            break
        if dict_index.surfaces_for_reading(r, limit=1):
            return True
        if k >= 3:
            # のこり（残る の連用形＝名詞）。短い活用形（のそ・のそう）は数えない
            from morphology import dictionary_inflections
            for surface in (dict_index.inflected_surfaces_for_reading(r) or ()):
                if any(pos.startswith('動詞,') and form == '連用形' and rd == r
                       for pos, form, base, rd in dictionary_inflections(surface) or ()):
                    return True
    return False


def _doubled_particle_spans(line, dict_index=None):
    """名詞の後ろで助詞1字が2回続く位置（48-DA）。印は2つ目の1字。"""
    if not any(p in line for p in _DOUBLED_PARTICLES):
        return ()
    from literal_examples import protected_ranges, overlaps
    out = []
    for pair in _DOUBLED_PARTICLES:
        start = line.find(pair)
        while start >= 0:
            a = start + 1
            before = line[start - 1:start]
            after = line[start + 2:start + 3]
            near = line[max(0, start - 2):start + 6]
            if (before and (_is_hira(before) or '一' <= before <= '鿿' or 'ァ' <= before <= 'ヶ')
                    and after and not after in _SENTENCE_CLOSERS
                    and not any(w in near for w in _DOUBLED_PARTICLE_WORDS)
                    and not _starts_word_reading(line, a, dict_index)
                    and not overlaps(a, a + 1, protected_ranges(line))):
                out.append((a, a + 1))
            start = line.find(pair, start + 1)
    return tuple(out)


def _terminal_polite_connective_spans(line, store):
    """A polite connective with no following clause is an unfinished action."""
    if 'を' not in line or not line.endswith('しまして。'):
        return ()
    from corrector import make_tokenizer
    from literal_examples import protected_ranges, overlaps

    parts=list(make_tokenizer(store)(line))
    protected=protected_ranges(line)
    out=[]
    for i in range(len(parts)-6):
        obj,case,head,suru,aux,te,punct=parts[i:i+7]
        if (not obj[5] or not obj[1].startswith('名詞')
                or case[0]!='を' or not case[5]
                or not case[1].startswith('助詞:格助詞')
                or not head[5] or not head[1].startswith('名詞:サ変接続')
                or suru[0]!='し' or not suru[5]
                or not suru[1].startswith('動詞:自立') or suru[6]!='連用形'
                or aux[0]!='まし' or not aux[5]
                or not aux[1].startswith('助動詞')
                or te[0]!='て' or not te[5]
                or not te[1].startswith('助詞:接続助詞')
                or punct[0]!='。' or not punct[1].startswith('記号:句点')
                or any(a[4]!=b[3] for a,b in
                       ((obj,case),(case,head),(head,suru),(suru,aux),
                        (aux,te),(te,punct)))
                or overlaps(head[3],te[4],protected)):
            continue
        out.append((aux[3],te[4]))
    return tuple(out)


def _orphaned_particle_before_sahen_action_windows(parts,source=None):
    """Yield original sahen noun/orphaned case/suru source windows."""
    for i in range(2,len(parts)-3):
        left,link=parts[i-2:i]
        head,extra,suru,aux=parts[i:i+4]
        connective=(aux[0]=='て' and aux[5]
                    and aux[1].startswith('助詞:接続助詞'))
        polite=(aux[0]=='ます' and aux[5] and aux[1].startswith('助動詞'))
        prior_action=(left[5] and left[1].startswith('動詞:自立')
            and left[6] in ('連用形','連用タ接続')
            and link[0]=='て' and link[5] and link[1].startswith('助詞:接続助詞'))
        prior_object=(left[5] and left[1].startswith('名詞')
            and link[0]=='を' and link[5] and link[1].startswith('助詞:格助詞'))
        orphan=(extra[5] and ((extra[0]=='て'
            and extra[1].startswith('助詞:格助詞:連語') and prior_action and polite)
            or (extra[0]=='ん' and extra[1].startswith('助詞:格助詞')
                and prior_object and (connective or polite))))
        # A plain noun plus interrogative か cannot be the host of
        # this immediately attached する auxiliary chain. An interrogative
        # pronoun (何か), a finite alternative (読むかする), and a に result
        # complement have different original roles and do not enter here.
        nominal_question=(prior_object and polite and head[5]
            and head[1].startswith(('名詞:一般','名詞:サ変接続'))
            and extra[5] and extra[0]=='か'
            and extra[1].startswith(('助詞:副助詞','助詞:終助詞')))
        if (not head[5] or not (head[1].startswith('名詞:サ変接続') or nominal_question)
                or not (orphan or nominal_question) or suru[0]!='し' or not suru[5]
                or not suru[1].startswith('動詞:自立') or suru[6]!='連用形'
                or any(a[4]!=b[3] for a,b in
                       ((left,link),(link,head),(head,extra),
                        (extra,suru),(suru,aux)))):
            continue
        yield head,extra,aux


    # The best whole-line parse can swallow a known object into an unknown
    # token. Reuse the independently proved original noun/case boundary;
    # tokenize only its unchanged predicate. No candidate supplies this cut.
    if source and 'かし' in source:
        from reading_segments import native_object_predicate_frames
        from contextual_repair import _source_te_edges
        from morphology import tokenize
        bare=source.rstrip('。！？.!?')
        # Only lexical case frames and literal te/de seams belong here.
        # The higher-level completed-clause proof calls this validator too.
        frames={(edge,edge+cut,faces) for edge in (0,)+tuple(_source_te_edges(bare))
                for cut,faces in native_object_predicate_frames(bare[edge:])}
        for begin,cut,faces in sorted(frames):
            if source[cut-1:cut]!='を' or not faces:continue
            tail=tokenize(source[cut:])
            if len(tail)<4:continue
            head,extra,suru,aux=tail[:4]
            if (head.start or not all(t.has_reading for t in (head,extra,suru,aux))
                    or head.pos!='名詞' or head.pos_sub not in ('一般','サ変接続')
                    or extra.surface!='か' or extra.pos!='助詞'
                    or not extra.pos_sub.startswith(('副助詞','終助詞'))
                    or suru.surface!='し' or suru.pos!='動詞' or suru.pos_sub!='自立'
                    or suru.infl_form!='連用形' or aux.surface!='ます' or aux.pos!='助動詞'
                    or any(a.end!=b.start for a,b in zip(tail[:3],tail[1:4]))):continue
            def original(t):
                return (t.surface,t.pos+':'+t.pos_sub,t.reading,
                        cut+t.start,cut+t.end,t.has_reading,t.infl_form)
            yield original(head),original(extra),original(aux)


def _single_key_between_sahen_actions_spans(line, store):
    """A stray source key after て cannot attach to the next action."""
    if 'を' not in line or (('して' not in line or 'します' not in line)
                                 and 'んし' not in line and 'かし' not in line):
        return ()
    from corrector import make_tokenizer
    from literal_examples import protected_ranges, overlaps
    from kana_layout import intrusion_key_distance

    parts=list(make_tokenizer(store)(line))
    protected=protected_ranges(line)
    out=[]
    for i in range(len(parts)-8):
        obj,case,head,suru,te,extra,nexthead,nextsuru,aux=parts[i:i+9]
        if (not obj[5] or not obj[1].startswith('名詞')
                or case[0]!='を' or not case[5]
                or not case[1].startswith('助詞:格助詞')
                or not head[5] or not head[1].startswith('名詞:サ変接続')
                or suru[0]!='し' or not suru[5]
                or not suru[1].startswith('動詞:自立') or suru[6]!='連用形'
                or te[0]!='て' or not te[5]
                or not te[1].startswith('助詞:接続助詞')
                or not extra[5] or len(extra[0])!=1
                or not ((extra[0]=='と' and extra[1].startswith('助詞:格助詞:引用'))
                        or (len(extra[2])==1 and nexthead[2]
                            and (extra[1].startswith('助詞:副助詞')
                                 or extra[1].startswith('動詞:非自立') and extra[6]=='基本形')
                            and intrusion_key_distance(extra[2],nexthead[2][0])<=1.0))
                or not nexthead[5] or not nexthead[1].startswith('名詞:サ変接続')
                or nextsuru[0]!='し' or not nextsuru[5]
                or not nextsuru[1].startswith('動詞:自立')
                or aux[0]!='ます' or not aux[5]
                or not aux[1].startswith('助動詞')
                or any(a[4]!=b[3] for a,b in
                       ((obj,case),(case,head),(head,suru),(suru,te),
                        (te,extra),(extra,nexthead),(nexthead,nextsuru),(nextsuru,aux)))
                or overlaps(head[3],nextsuru[4],protected)):
            continue
        out.append((te[3],extra[4]))
    if 'てし' in line or 'んし' in line or 'かし' in line:
        for head,extra,aux in _orphaned_particle_before_sahen_action_windows(parts,line):
            if not overlaps(head[3],aux[4],protected):
                out.append((extra[3],extra[4]))
    return tuple(out)


def _orphaned_key_before_direct_action_windows(parts):
    """Yield native te-action seams with a bare auxiliary or stray quote."""
    from semantic_roles import native_verb_lexemes,RETURN_MOTION_ACTIONS
    for i in range(len(parts)-6):
        obj,case,verb,te,extra,nextverb,aux=parts[i:i+7]
        if (not obj[5] or not obj[1].startswith('名詞')
                or case[0]!='を' or not case[5]
                or not case[1].startswith('助詞:格助詞')
                or not verb[5] or not verb[1].startswith('動詞:自立')
                or verb[6] not in ('連用形','連用タ接続')
                or te[0]!='て' or not te[5]
                or not te[1].startswith('助詞:接続助詞')
                or not extra[5]
                or not ((extra[0]=='い' and extra[1].startswith('動詞:非自立')
                         and extra[6]=='連用形')
                        or (extra[0]=='と' and extra[1].startswith('助詞:格助詞:引用')
                            and native_verb_lexemes(nextverb[0],nextverb[6],nextverb[2])
                                & RETURN_MOTION_ACTIONS))
                or not nextverb[5] or not nextverb[1].startswith('動詞:自立')
                or nextverb[6]!='連用形'
                or aux[0]!='ます' or not aux[5]
                or not aux[1].startswith('助動詞')
                or any(a[4]!=b[3] for a,b in
                       ((obj,case),(case,verb),(verb,te),(te,extra),
                        (extra,nextverb),(nextverb,aux)))):
            continue
        yield verb,te,extra,aux


def _stray_key_before_next_object_spans(line, store):
    """An orphaned source key after て before another case/action."""
    if 'を' not in line or ('てと' not in line and 'てい' not in line) or 'ます' not in line:
        return ()
    from corrector import make_tokenizer
    from literal_examples import protected_ranges, overlaps

    parts=list(make_tokenizer(store)(line))
    protected=protected_ranges(line)
    out=[]
    for i in range(len(parts)-8):
        obj,case,verb,te,extra,nextnoun,nextcase,nextverb,aux=parts[i:i+9]
        after=parts[i+9] if i+9<len(parts) else None
        simple_action=(nextverb[5] and nextverb[1].startswith('動詞:自立')
            and nextverb[6]=='連用形' and aux[0]=='ます' and aux[5]
            and aux[1].startswith('助動詞'))
        sahen_action=(nextcase[0]=='を' and nextverb[5]
            and nextverb[1].startswith('名詞:サ変接続')
            and aux[0]=='し' and aux[5]
            and aux[1].startswith('動詞:自立') and aux[6]=='連用形'
            and after is not None and after[0]=='ます' and after[5]
            and after[1].startswith('助動詞'))
        last=after if sahen_action else aux
        if (not obj[5] or not obj[1].startswith('名詞')
                or case[0]!='を' or not case[5]
                or not case[1].startswith('助詞:格助詞')
                or not verb[5] or not verb[1].startswith('動詞:自立')
                or verb[6] not in ('連用形','連用タ接続')
                or te[0]!='て' or not te[5]
                or not te[1].startswith('助詞:接続助詞')
                or not extra[5]
                or not ((extra[0]=='と' and extra[1].startswith('助詞:格助詞:引用'))
                        or (extra[0]=='い' and extra[1].startswith('動詞:非自立')
                            and extra[6]=='連用形'))
                or not nextnoun[5] or not nextnoun[1].startswith('名詞')
                or nextcase[0] not in ('を','へ','に') or not nextcase[5]
                or not nextcase[1].startswith('助詞:格助詞')
                or not (simple_action or sahen_action)
                or any(a[4]!=b[3] for a,b in
                       ((obj,case),(case,verb),(verb,te),(te,extra),
                        (extra,nextnoun),(nextnoun,nextcase),
                        (nextcase,nextverb),(nextverb,aux)))
                or (sahen_action and aux[4]!=last[3])
                or overlaps(verb[3],last[4],protected)):
            continue
        out.append((te[3],extra[4]))
    if 'てい' in line or 'てと' in line:
        for verb,te,extra,aux in _orphaned_key_before_direct_action_windows(parts):
            if not overlaps(verb[3],aux[4],protected):
                out.append((te[3],extra[4]))
    return tuple(out)


def _stray_to_between_verb_and_sahen_past_spans(line, store):
    """A quote particle cannot join two direct finite actions after て."""
    if 'を' not in line or 'してと' not in line or 'しました' not in line:
        return ()
    from corrector import make_tokenizer
    from literal_examples import protected_ranges, overlaps

    parts=list(make_tokenizer(store)(line))
    protected=protected_ranges(line)
    out=[]
    for i in range(len(parts)-8):
        obj,case,verb,te,extra,nexthead,nextsuru,aux,past=parts[i:i+9]
        if (not obj[5] or not obj[1].startswith('名詞')
                or case[0]!='を' or not case[5]
                or not case[1].startswith('助詞:格助詞')
                or not verb[5] or not verb[1].startswith('動詞:自立')
                or verb[6]!='連用形'
                or te[0]!='て' or not te[5]
                or not te[1].startswith('助詞:接続助詞')
                or extra[0]!='と' or not extra[5]
                or not extra[1].startswith('助詞:格助詞:引用')
                or not nexthead[5] or not nexthead[1].startswith('名詞:サ変接続')
                or nextsuru[0]!='し' or not nextsuru[5]
                or not nextsuru[1].startswith('動詞:自立') or nextsuru[6]!='連用形'
                or aux[0]!='まし' or not aux[5]
                or not aux[1].startswith('助動詞')
                or past[0]!='た' or not past[5]
                or not past[1].startswith('助動詞')
                or any(a[4]!=b[3] for a,b in
                       ((obj,case),(case,verb),(verb,te),(te,extra),
                        (extra,nexthead),(nexthead,nextsuru),
                        (nextsuru,aux),(aux,past)))
                or overlaps(verb[3],past[4],protected)):
            continue
        out.append((te[3],extra[4]))
    return tuple(out)


def _unsupported_one_key_object_tail_spans(line, store):
    """An unlicensed one-key suffix after a known object is source-odd."""
    if 'を' not in line or store is None:
        return ()
    from corrector import make_tokenizer
    from morphology import dictionary_inflections
    from semantic_roles import nominal_roles, nominal_compound_support
    from ime_inverse_gate import exact_context_reading
    from kana_layout import single_key_drop_adjacency
    from literal_examples import protected_ranges, overlaps

    parts=list(make_tokenizer(store)(line))
    protected=protected_ranges(line)
    out=[]
    for i in range(len(parts)-3):
        head,tail,case,action=parts[i:i+4]
        if (not head[5] or not head[1].startswith('名詞:一般')
                or not nominal_roles(head[0])
                or not tail[5] or not tail[1].startswith('名詞:接尾')
                or len(tail[0])!=1
                or tail[1].startswith('名詞:接尾:サ変接続')
                or case[0]!='を' or not case[5]
                or not case[1].startswith('助詞:格助詞')
                or not (action[5] and action[1].startswith(('動詞:自立','名詞:サ変接続'))
                        or (action[5] and action[1].startswith('名詞')
                            and nominal_roles(action[0]) & {'container','place'}
                            and i+5<len(parts) and parts[i+4][5]
                            and parts[i+4][0] in ('に','へ')
                            and parts[i+4][1].startswith('助詞:格助詞')
                            and parts[i+5][5]
                            and parts[i+5][1].startswith('動詞:自立')
                            and action[4]==parts[i+4][3]
                            and parts[i+4][4]==parts[i+5][3]))
                or any(a[4]!=b[3] for a,b in ((head,tail),(tail,case),(case,action)))
                or dictionary_inflections(head[0]+tail[0])
                or nominal_compound_support(head[0],tail[0])
                or overlaps(head[3],tail[4],protected)):
            continue
        exact=exact_context_reading(line,head[3],tail[4])
        if (not exact or len(exact[1])!=2
                or exact[1][0][:2]!=(0,len(head[0]))
                or exact[1][0][2]!=head[2]
                or exact[1][1][:2]!=(len(head[0]),len(head[0])+len(tail[0]))
                or len(exact[1][1][2])!=1
                or exact[0]!=head[2]+exact[1][1][2]
                or single_key_drop_adjacency(exact[0],head[2]) is not True):
            continue
        out.append((tail[3],tail[4]))
    return tuple(out)


def _source_destination_connective_spans(line, store):
    """A noun/object followed by と and a destination action needs a link."""
    if 'を' not in line or 'と' not in line or 'へ' not in line or 'ます' not in line or store is None:
        return ()
    from corrector import make_tokenizer
    from morphology import dictionary_inflections
    from semantic_roles import nominal_roles
    from ime_inverse_gate import exact_context_reading
    from kana_layout import kana_key_distance
    from literal_examples import protected_ranges, overlaps

    parts=list(make_tokenizer(store)(line))
    protected=protected_ranges(line)
    out=[]
    for i in range(len(parts)-7):
        obj,case,head,link,destination,destcase,action,aux=parts[i:i+8]
        if (not obj[5] or not obj[1].startswith('名詞')
                or case[0]!='を' or not case[5]
                or not case[1].startswith('助詞:格助詞')
                or not head[5] or not head[1].startswith(('名詞:一般','動詞:自立'))
                or link[0]!='と' or not link[5]
                or not link[1].startswith(('助詞:並立助詞','助詞:格助詞:引用'))
                or not destination[5] or not destination[1].startswith('名詞')
                or 'place' not in nominal_roles(destination[0])
                or destcase[0]!='へ' or not destcase[5]
                or not destcase[1].startswith('助詞:格助詞')
                or not action[5] or not action[1].startswith('動詞:自立')
                or action[6]!='連用形'
                or aux[0]!='ます' or not aux[5]
                or not aux[1].startswith('助動詞')
                or any(a[4]!=b[3] for a,b in ((obj,case),(case,head),(head,link),
                       (link,destination),(destination,destcase),(destcase,action),(action,aux)))
                or not any(p.startswith('動詞,自立,') and f=='連用形' and rd==head[2]
                           for p,f,b,rd in dictionary_inflections(head[0]) or ())
                or overlaps(head[3],aux[4],protected)):
            continue
        exact=exact_context_reading(line,head[3],link[4])
        intended=head[2]+'て'
        if (not exact or exact[0]!=head[2]+'と'
                or kana_key_distance('と','て')>1.05):
            continue
        out.append((link[3],link[4]))
    return tuple(out)


def _source_one_key_before_adverbial_spans(line, store):
    """A one-key noun between an object case and adverbial adjective."""
    if 'を' not in line or store is None:
        return ()
    from corrector import make_tokenizer
    from morphology import dictionary_inflections
    from ime_inverse_gate import exact_context_reading
    from kana_layout import single_key_drop_adjacency
    from literal_examples import protected_ranges, overlaps

    parts=list(make_tokenizer(store)(line))
    protected=protected_ranges(line)
    out=[]
    for i in range(len(parts)-4):
        obj,case,extra,adverb,action=parts[i:i+5]
        if (not obj[5] or not obj[1].startswith('名詞')
                or case[0]!='を' or not case[5]
                or not case[1].startswith('助詞:格助詞')
                or not extra[5] or not extra[1].startswith('名詞:一般')
                or len(extra[0])!=1 or len(extra[2])!=1
                or not adverb[5] or not adverb[1].startswith('形容詞:自立')
                or not adverb[6].startswith('連用')
                or not action[5] or not action[1].startswith(('動詞:自立','名詞:サ変接続'))
                or any(a[4]!=b[3] for a,b in ((obj,case),(case,extra),
                       (extra,adverb),(adverb,action)))
                or dictionary_inflections(extra[0]+adverb[0])
                or overlaps(extra[3],adverb[4],protected)):
            continue
        exact=exact_context_reading(line,extra[3],adverb[4])
        if (not exact or exact[0]!=extra[2]+adverb[2]
                or single_key_drop_adjacency(exact[0],adverb[2]) is not True):
            continue
        out.append((extra[3],extra[4]))
    return tuple(out)


def _source_adnominal_particle_spans(line, store):
    """Source は interrupts a native modifier and its accusative head."""
    if 'は' not in line or 'を' not in line or store is None:
        return ()
    from corrector import make_tokenizer
    from ime_inverse_gate import exact_context_reading
    from kana_layout import single_key_drop_adjacency
    from literal_examples import protected_ranges, overlaps

    tokenize=make_tokenizer(store)
    parts=list(tokenize(line))
    protected=protected_ranges(line)
    out=[]
    for i in range(len(parts)-5):
        left,link,extra,noun,case,action=parts[i:i+6]
        genitive=(left[5] and left[1].startswith('名詞') and link[0]=='の'
                  and link[5] and link[1].startswith(('名詞:非自立','助詞:連体化')))
        adnominal=(left[5] and left[1].startswith('名詞:形容動詞語幹')
                   and link[0]=='な' and link[5]
                   and link[1].startswith('助動詞') and link[6]=='体言接続')
        if (not (genitive or adnominal)
                or extra[0]!='は' or not extra[5]
                or not extra[1].startswith('助詞:係助詞')
                or not noun[5] or not noun[1].startswith('名詞')
                or case[0]!='を' or not case[5]
                or not case[1].startswith('助詞:格助詞')
                or not action[5] or not action[1].startswith(('動詞:自立','名詞:サ変接続'))
                or any(a[4]!=b[3] for a,b in ((left,link),(link,extra),
                       (extra,noun),(noun,case),(case,action)))
                or overlaps(link[3],noun[4],protected)):
            continue
        exact=exact_context_reading(line,link[3],noun[4])
        intended=link[2]+noun[2]
        if (not exact or exact[0]!=link[2]+'は'+noun[2]
                or single_key_drop_adjacency(exact[0],intended) is not True):
            continue
        trial=line[:extra[3]]+line[extra[4]:]
        trial_parts=list(tokenize(trial))
        matched=False
        for j in range(len(trial_parts)-3):
            a,b,c,d=trial_parts[j:j+4]
            if (a[3]==left[3] and a[0]==left[0]
                    and b[0]==link[0] and c[0]==noun[0] and d[0]=='を'
                    and all(x[4]==y[3] for x,y in ((a,b),(b,c),(c,d)))
                    and (b[1].startswith('助詞:連体化') if genitive
                         else b[1].startswith('助動詞') and b[6]=='体言接続')
                    and c[1].startswith('名詞') and d[1].startswith('助詞:格助詞')):
                matched=True
                break
        if matched:out.append((extra[3],extra[4]))
    return tuple(out)


from cache_limits import size as _cache_size   # 控えの上限は cache_limits で1か所に（2026-10-24）
from functools import lru_cache


@lru_cache(maxsize=_cache_size(4096))
def closed_subject_topic_spans(line):
    """A closed N-ga-N-topic field lacks the predicate joining its two slots.

    The original native noun/case/topic identities establish this mark before
    any candidate. Open typing, relative clauses and literal examples stay out.
    """
    if not line or 'が' not in line:return ()
    from morphology import COLUMN_SEPARATOR,tokenize
    from reading_segments import native_lexical_phrase
    from literal_examples import protected_ranges,overlaps
    protected=protected_ranges(line);out=[];edge=0
    def legacy(value):
        return [(t.surface,t.pos+(':'+t.pos_sub if t.pos_sub else ''),t.reading,
                 t.start,t.end,t.has_reading,t.infl_form) for t in tokenize(value)]
    for separator in COLUMN_SEPARATOR.finditer(line):
        end=separator.start();start=edge;edge=separator.end()
        while start<end and line[start].isspace():start+=1
        while start<end and line[end-1].isspace():end-=1
        field=line[start:end]
        if not field or overlaps(start,end,protected):continue
        if native_lexical_phrase(field,legacy):continue
        parts=tokenize(field)
        if (len(parts)<4 or not all(t.has_reading for t in parts)
                or parts[-1].surface not in ('は','も')
                or parts[-1].pos!='助詞' or parts[-1].pos_sub!='係助詞'):continue
        cases=[i for i,t in enumerate(parts[:-1]) if t.pos=='助詞']
        if len(cases)!=1:continue
        i=cases[0];case=parts[i]
        if (case.surface!='が' or not case.pos_sub.startswith('格助詞')
                or i==0 or i==len(parts)-2):continue
        nouns=parts[:i]+parts[i+1:-1]
        if any(t.pos!='名詞' or t.pos_sub.startswith(('固有名詞','非自立','形容動詞'))
               for t in nouns):continue
        if not native_lexical_phrase(field[:case.start],legacy):continue
        out.append((start,end))
    return tuple(out)



def native_object_functional_tail_frames(text):
    """An unchanged object/verb and an unfinished functional prefix.

    Native case, actual continuative and positive object meaning establish
    the predicate head. The original functional prefix belongs to that
    verb even if a best parse invents an adjective or temporal noun inside
    it. The last unexplained key is excluded from this boundary proof.
    """
    from reading_segments import _native_source_clauses,native_object_predicate_contexts
    from morphology import dictionary_inflections
    from semantic_roles import native_verb_roles,nominal_roles
    from literal_examples import protected_ranges,overlaps
    if not text or 'を' not in text:return ()
    literal=protected_ranges(text);out=[]
    for offset,clause in _native_source_clauses(text):
        for begin,cut,objects in native_object_predicate_contexts(
                clause,include_written_mismatch=False):
            predicate=clause[cut:]
            if not (4<=len(predicate)<=18 and all('ぁ'<=c<='ゖ' for c in predicate)):
                continue
            if overlaps(offset+cut,offset+len(clause),literal):continue
            object_roles=frozenset().union(*(nominal_roles(word) for word in objects))
            if not object_roles:continue
            for edge in range(1,len(predicate)-1):
                head,tail=predicate[:edge],predicate[edge:]
                if not 2<=len(tail)<=10:continue
                # A literal complete/open auxiliary is normal. A merely
                # nominal reading of the final key does not close a verb.
                if (not any(piece.startswith(tail[:-1]) and piece!=tail[:-1]
                            for piece,state in _PIECES['R'])
                        or any(piece.startswith(tail) for piece,state in _PIECES['R'])
                        or explain_kana_run(tail,no_words=True,initial_state='R',before_kanji=False)):
                    continue
                forms=tuple(row for row in dictionary_inflections(head) or ()
                    if row[0].startswith('動詞,自立,') and row[1]=='連用形' and row[3]==head)
                if not forms or not (native_verb_roles(head,'連用形',head)&object_roles):continue
                out.append((offset+cut,offset+len(clause),offset+cut+edge,predicate))
    return tuple(dict.fromkeys(out))


def _native_object_predicate_mismatches(text):
    return tuple(dict.fromkeys((start,end) for start,end,cut,reading
        in native_object_functional_tail_frames(text)))


def _katakana_at(line, k):
    return 0 <= k < len(line) and ('ァ' <= line[k] <= 'ヺ' or line[k] == 'ー')


def _ideograph_at(line, k):
    return 0 <= k < len(line) and ('\u4e00' <= line[k] <= '\u9fff' or line[k] in '々〆')


_MENTION_EDGE = frozenset(' 　「」『』"“”（）()［］[]【】・、。，．,.:：;；/／')


def _lone_kana_mention(line, a, b):
    """line[a:b] のかな1字が、前後どちらも語に付いていない（行の端・空白・括弧・区切りに挟まれた）1字か。
    打ち違いの切れ端は前か後ろの語に付いて出る（にぱ家族・こ連絡）。前後とも語から離れた1字は、字そのものを
    書いたメモ（(ゅ と と の順が逆)・「ゃ」）と見て紫を付けない（2026-11-09 手分けA）。CN_POS_ODD_LONE_MENTION=0 で前のまま"""
    if __import__('os').environ.get('CN_POS_ODD_LONE_MENTION') == '0':
        return False
    left = line[a - 1:a] if a > 0 else ''
    right = line[b:b + 1]
    return (left == '' or left in _MENTION_EDGE) and (right == '' or right in _MENTION_EDGE)


def _impossible_connection_spans(line):
    """
    **いまの日本語の文では起こらない品詞のつながり**（2026-10-23・補正C）。

    かなが1打崩れると、解析は文語や珍しい読みまで持ち出して、無理に
    語の並びに切る（始め＋り・週に＋つ・掃除＋れ・作り＋ま＋なし＋た）。
    どの語も辞書に在るので「語に読める」ことになり、印が立たなかった。
    見るのは語ではなく**つながりそのもの**:

      ・文語の完了の助動詞（り・つ・けり）が語に直に付く
      ・名詞に受け身・可能の助動詞（る・らる）が直に付く（動詞にしか付かない）
      ・文語の形容詞（なし）に た が付く
      ・用言の直後にフィラー（ま・え）が来る
      ・用言の連用形に、仮名書きの固有名詞が直に付く（寝＋みす）
      ・体言に続く形（おん）の後に用言が来る

    正しい608行と説明書の 883 行では1つも立たない（実測）。
    **印だけ**——`odd_kana_spans`（直しの入口にもなる）には入れず、
    corrector の紫（`_odd_spans_for_line`）にだけ足す。入口にしたら
    文脈補正が `週につに` を `週にもつに` に崩した（実測）。
    """
    try:
        from morphology import tokenize
        from literal_examples import protected_ranges, overlaps
    except Exception:
        return ()
    try:
        ts = [t for t in tokenize(line) if t.surface.strip()]
    except Exception:
        return ()
    out = []

    def _anchored_kana(k):
        # 字句 k の前後（2つ前から1つ先）に、漢字・片仮名の字句があるか。かなばかりの並びは、解析が語の切れ目を
        # 当てずっぽうに引く（たま|ね|ぎ・かん|り|ょうご・つく|え|の）ので、品詞のつながりを見ても当てにならない。
        # 漢字・片仮名に接していれば、語の切れ目が確かな支えを持つ（2026-10-23・補正C v8。かなだけの正しい行に紫）
        for u in ts[max(0, k - 2):k + 2]:
            if any(not _is_hira(c) and c not in 'ー。、，．,.!?！？' for c in u.surface):
                return True
        # 助動詞の連なり（し｜まし｜だ）は語の切れ目が確か。連なりの頭の用言の前を支えに見る（2026-10-30）
        j = k
        while j > 0 and ts[j].pos == '助動詞' and ts[j - 1].end == ts[j].start:
            j -= 1
        if j < k and ts[j].pos == '動詞' and j > 0:
            for u in ts[max(0, j - 2):j]:
                if any(not _is_hira(c) and c not in 'ー。、，．,.!?！？' for c in u.surface):
                    return True
        return False

    for i, t in enumerate(ts):
        p = ts[i - 1] if i else None
        if p is None or p.end != t.start:
            continue
        if not _anchored_kana(i) and not (
                p.pos == '助詞' and p.pos_sub == '接続助詞' and p.surface in ('て', 'で')
                and any(not _is_hira(c) and c not in 'ー。、，．,.!?！？' for u in ts[max(0, i - 4):i] for c in u.surface)):
            # て・で の後ろは、前の用言（確認し｜て）の漢字が支え（2026-11-05）
            continue
        nx = ts[i + 1] if i + 1 < len(ts) else None
        a, b = p.start, t.end
        # 片仮名に接するかな（スク**り**ーン・シャ**つ**）は、片仮名の語の中の字の打ち違い。
        # 語として混在した綴りの判定は別の道（混在の名詞）に任せ、ここでは見ない
        if (all(_is_hira(c) for c in t.surface)
                and (_katakana_at(line, t.start - 1)
                     or (_katakana_at(line, t.end) and not _ideograph_at(line, t.start - 1)))):
            # 漢字の後・片仮名の前のかな（歯車**り**アイコン）は片仮名の語の中ではないので見る（2026-10-30）
            continue
        if (t.pos == '助動詞' and t.base_form == 'り' and t.surface in ('る', 'れ')
                and p.pos == '動詞' and p.infl_form == '仮定形' and p.surface[-1:] in 'えけげせぜてでねへべぺめれ'):
            # 辞書に無い可能動詞（沿え|る・沿え|れば）を、解析が 五段の仮定形＋文語の り と読んだ形（2026-10-30）
            continue
        if (t.pos == '助動詞' and t.base_form in ('り', 'つ', 'けり')
                and not (all(_is_hira(c) for c in p.surface + t.surface) and (p.surface + t.surface) in _load_tables()[0]
                         and __import__('os').environ.get('CN_POS_ODD_JOINED_WORD') != '0')):
            # 2つをつなぐと表の語になるかな（い｜つ＝いつ: 学校はいつ終わりますか・2026-11-07 例文 Tatoeba）は見ない
            pass
        elif t.pos == '助動詞' and t.base_form in ('る', 'らる') and p.pos == '名詞':
            pass
        elif (t.pos == '形容詞' and (t.infl_form or '').startswith('文語')
                and nx is not None and nx.start == t.end
                and nx.pos == '助動詞' and nx.base_form == 'た'):
            a, b = t.start, nx.end
        elif t.pos == 'フィラー' and p.pos == '動詞' and not line[t.start:].startswith(('まうす', 'もうす')):
            pass
        elif (t.pos == 'フィラー' and len(t.surface) == 1 and p.pos == '名詞'
                and nx is not None and nx.start == t.end and nx.pos == '名詞'):
            # 名詞と名詞の間に1字のフィラー（提出物＋ま＋締め切り）。の・が の打ち違いの跡（2026-10-30）
            a, b = p.start, nx.end
        elif (t.pos == '助詞' and t.surface == 'て' and (t.pos_sub or '').startswith('格助詞') and p.pos == '名詞'
              # 何て（なんて: 何てきれいな・何て言った）は話し言葉の正しい形。CN_NANTE_OK=0 で前のまま（2026-11-27 補正担当、
              # 例文 Tatoeba の正しい文 何てのどかな に紫）
              and not (p.surface == '何' and (p.pos_sub or '').startswith('代名詞')
                       and __import__('os').environ.get('CN_NANTE_OK') != '0')):
            # 名詞に 1字の て が格助詞として付く（状況＋て＋す・改札口＋て）。で の濁点が抜けた跡（2026-10-30）
            pass
        elif (t.pos == '助動詞' and t.surface == 'な' and t.base_form == 'だ'
                and nx is not None and nx.start == t.end and nx.pos == '動詞'
                and (nx.pos_sub or '').startswith('自立')):
            # 連体の な の後にすぐ用言（お世話＋な＋なっ・一覧＋な＋まとめ）。な は体言に続く（2026-10-30）
            a, b = p.start, nx.end
        elif (t.pos == '助動詞' and t.base_form in ('う', 'よう') and p.pos in ('動詞', '形容詞')
              and p.infl_form == '基本形' and __import__('os').environ.get('CN_POS_ODD_BASE_U') != '0'):
            # 意志・推量の う・よう が用言の言い切りの形に直に付く（読む＋う・食べる＋よう）。う は未然ウ接続の形
            # （読も・食べよ）に付く（2026-11-05 挙動関連担当の作った例「本を読むう。」に紫が無かった）
            pass
        elif (t.pos == '助詞' and t.pos_sub == '副助詞' and t.surface in ('くらい', 'ぐらい', 'ほど')
              and p.pos == '助詞' and p.pos_sub == '接続助詞' and p.surface in ('て', 'で')
              and __import__('os').environ.get('CN_POS_ODD_TE_KURAI') != '0'):
            # 接続助詞の て・で に程度の副助詞が直に付く（して＋くらい）。補助の動詞（ください・くれる）の打ち違いの跡
            # （2026-11-05 挙動関連担当の作った例: してくらさい が してくらいさ に直っていた）
            pass
        elif t.pos == '助動詞' and t.base_form == 'き' and p.pos == '名詞':
            # 文語の過去 き が名詞に直に付く（精算＋き）（2026-10-30）
            pass
        elif t.pos == '助詞' and t.surface == 'ば' and t.pos_sub == '接続助詞' and p.pos == '名詞':
            # 仮定の ば が名詞に直に付く（落とし物＋ば）。ば は用言の仮定形に付く（2026-10-30）
            pass
        elif t.pos == '助動詞' and t.base_form == 'だ' and p.pos == '助動詞' and p.base_form == 'ます':
            # ます の後に だ が来る（しまし＋だ）。た の濁点の打ち違いの跡（2026-10-30）
            pass
        elif t.pos == '助動詞' and t.base_form == 'たい' and p.pos == '助詞':
            # 願望の たい が助詞に直に付く（は＋たい）。たい は動詞の連用形に付く（2026-10-30）
            pass
        elif (t.pos == '名詞' and t.pos_sub == '一般' and len(t.surface) == 1 and _is_hira(t.surface)
                and t.surface not in 'ゐゑ'
                and not (line[t.start - 1:t.start] in ('「', '『', '"', '“', '（', '(', '・')
                         and line[t.end:t.end + 1] in ('」', '』', '"', '”', '）', ')', '・'))
                and not _lone_kana_mention(line, t.start, t.end)):
            # かな1字が普通の名詞と読まれた（にぱ家族・こ連絡・食べす に）。1字のかなの名詞は、いまの文では
            # ほぼ漢字で書く（目・木・絵）ので、打ち違いの切れ端（2026-10-30）
            a, b = t.start, t.end
        elif (t.pos == '名詞' and (t.pos_sub or '').startswith('固有名詞')
                and all(_is_hira(c) for c in t.surface)
                and p.pos == '動詞' and (p.infl_form or '').startswith('連用')):
            pass
        elif (p.pos == '動詞' and p.infl_form == '体言接続特殊'
                and t.pos == '動詞'):
            pass
        elif (p.pos == '助詞' and p.pos_sub.startswith('格助詞') and p.surface in ('へ', 'に', 'で', 'を', 'が')
                and t.pos == '助詞' and t.pos_sub.startswith('格助詞') and t.surface in ('を', 'が')):
            # 格助詞が2つ重なる（カレーへを）
            pass
        elif (p.pos == '助詞' and p.pos_sub == '並立助詞' and p.surface == 'と'
                and t.pos == '助詞' and t.pos_sub.startswith('格助詞')
                and 'と' not in line[:p.start]):
            # 並べる と の後に格助詞が来るのは、AとBとを のように並べるときだけ（靴とを・週末とに）
            pass
        elif (p.pos == '助詞' and p.pos_sub == '係助詞' and p.surface == 'は'
                and ((t.pos == '助動詞' and t.base_form == 'だ')
                     or (t.pos == '助詞' and t.pos_sub.startswith('格助詞')))):
            # は の後に格助詞・助動詞が直に来る（駅はで）
            pass
        elif (p.pos == '助動詞' and p.base_form == 'た' and t.pos == '助動詞'
                and t.base_form in ('ぬ', 'ない', 'ます', 'た', 'れる', 'られる', 'せる', 'させる', 'たい', 'まい', 'ん')):
            # た の後に、用言に付く助動詞が来る（送ったぬ）
            pass
        elif (t.pos == '助動詞' and t.base_form == 'らしい' and p.pos == '動詞'
                and (p.infl_form or '').startswith(('未然', '連用'))):
            # らしい は終わりの形・体言に付く（降りらしい）
            pass
        elif (p.pos == '動詞' and p.pos_sub == '非自立' and p.base_form == 'いる'
                and (p.infl_form or '').startswith('連用') and t.pos == '動詞' and t.pos_sub == '自立'):
            # 補助の いる の連用形に用言が直に付く（書いてい送った）
            pass
        elif (p.pos == '助動詞' and p.base_form in ('ます', 'た', 'です') and p.infl_form == '基本形'
                and t.pos == '助詞' and t.pos_sub == '係助詞' and t.surface == 'は'
                and (nx is None or line[t.end:].strip(' 　') in ('', '。', '．', '!', '！', '?', '？'))):
            # 言い切った後に は で文が終わる（寝ますは）。ありますは、… のように続くのは話し言葉にある
            pass
        elif (p.pos == '接頭詞' and p.surface in ('お', 'ご', '御') and t.pos == '動詞'
                and nx is not None and nx.start == t.end and nx.surface in ('て', 'で', 'た', 'だ')
                and nx.pos in ('助詞', '助動詞')):
            # 敬いの お・ご が動詞のて形・た形に直に付く（お＋据え＋て）。お は名詞か、動詞の連用形＋ください・になる・
            # する に付く（お待ちください・お書きになる）。て・た が続くのは1打違いの跡（作った例・2026-11-04）
            b = nx.end
        else:
            continue
        if not overlaps(a, b, protected_ranges(line)):
            out.append((a, b))
    return tuple(out)


_PERSON_TAILS = ('たち', 'ども', 'さま', 'さん', 'ちゃん', 'くん', 'ら')



def _one_token(s):
    """解析で1語になるか（彼ら）。"""
    try:
        from morphology import tokenize
        return len(list(tokenize(s))) == 1
    except Exception:
        return False


def odd_kana_spans(line, dict_index=None, store=None, preserve_unknown_source=True):
    """
    **行の中の、説明の付かない ひらがな連続**（項目48-KS の①-a）。

    紫の印にするための位置 [(始まり, 終わり), ...] を返す。
    敷居（**紫は答えを変えないが、出しすぎは害**・48-GL）:

      ・4字未満は見ない（短い断片は文脈が足りない）
      ・末尾2字が同じ字・擬音やかけ声の形は見ない（じゅるる・ふぎゃー）
      ・連続まるごとが**世の中の語の読み**なら黙る（にゅうりょく——
        かなで書いただけの正しい語。dict_index が居るときだけ引ける）
      ・語は 表＋辞書の索引＋本人の語彙 から引く（きちんと・ぴたり は
        表に無いが辞書に在る。本人が学習させた語も語彙で守られる）
      ・語の表・機能語・活用の文法のどれでも説明が付かないものだけ
    """
    if not line:
        return []
    # Share the same original native final-particle evidence as tokenization.
    # This changes only the analysis reading and preserves all source offsets.
    from morphology import colloquial_particle_normal_form
    line=colloquial_particle_normal_form(line)
    from morphology import original_spelling_facts
    out0 = [(f.change_start,f.change_start+1) for f in original_spelling_facts(line)]
    out0.extend(_completed_kana_attachment_spans(line))
    from reading_segments import native_reading_polite_mismatches
    out0.extend(native_reading_polite_mismatches(line))
    out0.extend(_native_object_predicate_mismatches(line))
    out0.extend(closed_subject_topic_spans(line))
    out0.extend(_interrupted_sahen_past_spans(line, store))
    out0.extend(_interrupted_sahen_auxiliary_spans(line, store))
    out0.extend(_trailing_noun_after_polite_past_spans(line, store))
    out0.extend(_past_before_sahen_without_connective_spans(line, store))
    out0.extend(_double_native_verb_polite_tail_spans(line, store))
    out0.extend(_terminal_polite_connective_spans(line, store))
    out0.extend(_polite_tail_after_non_renyou_spans(line))
    out0.extend(_mizen_before_verb_spans(line))
    out0.extend(_bare_head_before_suru_spans(line, dict_index))
    out0.extend(_attributive_before_particle_spans(line))
    out0.extend(_broken_polite_tail_spans(line, dict_index))
    out0.extend(_doubled_particle_spans(line, dict_index))
    out0.extend(_terminal_before_purpose_spans(line, dict_index))
    out0.extend(_unshifted_wo_spans(line, dict_index))
    out0.extend(_broken_polite_end_spans(line, dict_index))
    out0.extend(_plain_noun_before_na_spans(line, dict_index))
    out0.extend(_ta_for_te_permission_spans(line, dict_index))
    out0.extend(_single_key_between_sahen_actions_spans(line, store))
    out0.extend(_stray_key_before_next_object_spans(line, store))
    out0.extend(_stray_to_between_verb_and_sahen_past_spans(line, store))
    out0.extend(_unsupported_one_key_object_tail_spans(line, store))
    out0.extend(_source_destination_connective_spans(line, store))
    out0.extend(_source_adnominal_particle_spans(line, store))
    out0.extend(_source_one_key_before_adverbial_spans(line, store))
    out0.extend((cut,end) for start,end,cut,reading in unexplained_shifted_predicate_tails(line))
    from particle_frames import nominalized_existential_case_frames,converted_suru_connection_frames
    out0.extend((frame['start'],frame['end']) for frame in nominalized_existential_case_frames(line))
    out0.extend((frame['verb_start'],frame['end']) for frame in converted_suru_connection_frames(line))
    if dict_index is not None and store is not None and 'ー' in line:
        from reading_segments import odd_partial_loanwords
        from corrector import make_tokenizer
        out0.extend((a,b) for a,b,_h,_t,_s in
                    odd_partial_loanwords(line,dict_index,store,make_tokenizer(store)))
    from morphology import source_yoon_spans
    out0.extend(source_yoon_spans(line))
    def _is_word(frag):
        if len(frag) < 2:
            return False
        if dict_index is not None:
            try:
                if dict_index.readings_for_surface(frag):
                    return True
            except Exception:
                pass
        if store is not None:
            try:
                if store.reading_of(frag):
                    return True
            except Exception:
                pass
        return False

    from morphology import COLUMN_SEPARATOR
    column_starts=[0]+[match.end() for match in COLUMN_SEPARATOR.finditer(line)]
    out = out0
    n = len(line)
    i = 0
    while i < n:
        if not _is_hira(line[i]):
            i += 1
            continue
        j = i
        while j < n and _is_hira(line[j]):
            j += 1
        run = line[i:j]
        i0, i = i, j
        if len(run) < 4:
            continue
        if run[-1] == run[-2]:
            continue                     # じゅるる・じゅるるー
        if _exclamation_shape(run):
            continue
        prev = line[i0 - 1] if i0 > 0 else ''
        nxt = line[j] if j < n else ''
        # 2026-10-16: a kana counter right after a digit (5こ・3つ・4ど) is a
        # count, as in the correction entry (48-TG). The run is explained
        # when the kana after one such counter is (5こ＋あります). Several
        # counters can start the run (3つ＋うけとり・3つう＋けとり), so each
        # is tried; otherwise the whole run is judged as before.
        if prev.isdigit() or '０' <= prev <= '９':
            from corrector import _KANA_COUNTERS
            def _counted(rest):
                if not rest:
                    return True
                try:
                    if explain_kana_run(rest, before_kanji=bool(nxt) and _is_kanji(nxt),
                                        is_word=_is_word):
                        return True
                except Exception:
                    return False
                try:
                    return bool(dict_index is not None and dict_index.is_world_reading(rest))
                except Exception:
                    return False
            if any(_counted(run[len(c):]) for c in _KANA_COUNTERS if run.startswith(c)):
                continue
        # カタカナの直後も語幹の続き（カシコ**し**・ググ**った**・
        # サボ**り**——カタカナ語も活用するし、カタカナ＋かなで
        # 1語の表記もある）
        after = bool(prev) and (_is_kanji(prev) or _is_kata(prev)
                                or prev.isdigit() or '０' <= prev <= '９')
        before = bool(nxt) and _is_kanji(nxt)
        stem = ''
        if after and (_is_kanji(prev) or _is_kata(prev)):
            k = i0
            same = _is_kanji if _is_kanji(prev) else _is_kata
            while k > 0 and same(line[k - 1]):
                k -= 1
            stem = line[k:i0]
        # **本当の行頭**（前に空白しか無い）に立つ連続だけ、裸の1字助詞を
        # 頭に置かない（項目48-RZ。読点・括弧のあとは前の句を受ける形）
        column_start=next(start for start in reversed(column_starts) if start<=i0)
        _bare = not after and not line[column_start:i0].strip(' \t\u3000')
        try:
            ok = explain_kana_run(run, after_kanji=after,
                                  before_kanji=before, kanji_stem=stem,
                                  is_word=_is_word, bare_head=_bare)
        except Exception:
            ok = True
        if not ok and stem and _is_kanji(prev) and 'ごと' in run:
            # 48-CN': 送り仮名で終わる名詞＋配分の ごと（区切りごとに・
            # 切り替えごとの）。漢字の語幹＋送り仮名がちょうど語で、
            # 残りが説明できるときだけ。かなだけの連続（しごとが）には
            # 使わない——ごと を助詞に読むと 仕事 の打ち間違いが消える。
            p = run.find('ごと')
            if (p > 0 and (stem + run[:p] in _load_tables()[0]
                           or _is_word(stem + run[:p]))
                    and explain_kana_run(run[p + 2:], is_word=_is_word)):
                ok = True
        if (not ok and stem and _is_kanji(prev)
                and __import__('os').environ.get('CN_PG_OKURI_HEAD') != '0'):
            # 漢字＋送り仮名1〜2字でちょうど語（残｜りわずかな・終｜わりの）。残りのかなが
            # かな単独で説明できれば説明が付く（例文 Tatoeba の正しい文 今年も残りわずか の
            # り に紫が付き、2打違いの この へ替わっていた・2026-11-07）。CN_PG_OKURI_HEAD=0
            for _p in (1, 2):
                _rest = run[_p:]
                if len(_rest) < 2:
                    break
                _head = stem + run[:_p]
                if _head in _load_tables()[0] or _is_word(_head):
                    try:
                        if explain_kana_run(_rest, before_kanji=before, is_word=_is_word):
                            ok = True
                            break
                    except Exception:
                        pass
        if (not ok and stem and run.startswith(_PERSON_TAILS)
                and __import__('os').environ.get('CN_PG_PERSON_TAIL') != '0'):
            # 漢字・片仮名の語＋人の接尾（彼｜らは・労働者｜たちには・スミス｜さんに）。接尾を除いた残りが説明できれば
            # 説明が付く（例文 Tatoeba の正しい文 彼らはその計画に に紫が付いていた・2026-11-07）。CN_PG_PERSON_TAIL=0
            for _t in _PERSON_TAILS:
                if run.startswith(_t) and (_t in ('さん', 'さま', 'ちゃん', 'くん') or _is_word(stem + _t)
                                           or _is_word(stem[-1:] + _t) or _one_token(stem[-1:] + _t)):
                    # たち・ども・ら は 彼ら・者たち のように語になる時だけ（午後｜らかです は打ち違い）
                    _rest = run[len(_t):]
                    try:
                        if not _rest or explain_kana_run(_rest, before_kanji=before, is_word=_is_word):
                            ok = True
                    except Exception:
                        pass
                    if ok:
                        break
        if not ok and dict_index is not None:
            # かなで書いただけの、世の中に在る語（にゅうりょく）
            try:
                if dict_index.is_world_reading(run):
                    ok = True
            except Exception:
                pass
        # 前の名詞と読点が、かな単独の解析で失われた並列を説明する。
        # 補正側の共通入口と同じ判定を使い、印だけを後から隠さない。
        if not ok and len(run)>=4 and run[-2]=='と':
            try:
                from corrector import _comma_nominal_context, make_tokenizer
                if _comma_nominal_context(line,i0,run,make_tokenizer(store)):
                    ok=True
            except Exception:
                pass
        if not ok and not after:
            from reading_segments import short_nominal_reading
            if short_nominal_reading(run):
                ok = True
        if not ok:
            # 48-YY: The native original noun and its functional tail are
            # the same completion evidence used by the correction entry.
            try:
                from corrector import make_tokenizer
                from reading_segments import native_nominal_context, native_word_fragment_context
                tokenize=make_tokenizer(store)
                ok=(native_word_fragment_context(line,i0,j,tokenize)
                    or native_nominal_context(line,i0,j,tokenize))
            except Exception:
                pass
        if not ok:
            from reading_segments import intact_native_reading
            ok=intact_native_reading(run,allow_incomplete=False)
        if not ok:
            # 48-AKS: the same original-coordinate proof used by the
            # correction entry also explains a kana fragment after kanji.
            # A proved prefix never certifies the run's unexplained tail.
            from reading_segments import native_context_ranges
            ok=any(lo<=i0 and j<=hi for lo,hi in native_context_ranges(line))
        if not ok:
            ok=(_te_prefix_context(line, i0, j, before, _is_word) or _particle_split_context(line, i0, j, before, _is_word)
                or _one_noun_case_pair(line, i0, j, before, _is_word))
        if not ok:
            # A fragment split after kanji can omit the actual preceding
            # coordination. This original syntax is not candidate meaning
            # evidence and does not remove independent anomaly rows.
            from reading_segments import native_coordinated_syntax_ranges
            ok=any(lo<=i0 and j<=hi for lo,hi in native_coordinated_syntax_ranges(line))
        if not ok and preserve_unknown_source:
            from reading_segments import source_opaque_object_ranges
            ok=any(lo<=i0 and j<=hi for lo,cut,hi in source_opaque_object_ranges(line))
        if not ok:
            # A complete modifier is independent of the unknown nominal
            # head. Keep only the still unexplained remainder marked.
            from reading_segments import native_adnominal_modifier_ranges
            pending=[(i0,j)]
            for lo,hi in native_adnominal_modifier_ranges(line):
                split=[]
                for a,b in pending:
                    if hi<=a or b<=lo:split.append((a,b));continue
                    if a<lo:split.append((a,lo))
                    if hi<b:split.append((hi,b))
                pending=split
            out.extend(pending)
    return out


_TE_FINAL = ('ね', 'よ', 'よね', 'な', 'なあ', 'ねえ', 'ねー', 'なー')


def _te_prefix_context(line, i0, j, before, is_word):
    """かなの並びの頭が、名詞＋を＋動詞の て形 として原文の文脈で確かめられ（native_context_ranges が て形の所までを
    覆う: てをあらって・きをつけて）、残りが文末の助詞（ね・よ）か、それだけで説明の付くかなの並び（かえってね）なら
    説明が付く。行ぜんたいでは後ろの ね・続く動詞のせいで覆いが頭の2字だけになる（2026-12-10 正しい文の紫の担当、
    作ったかなだけの正しい文 きをつけてかえってね・てをあらってね に紫）。残りは別に確かめるので、確かめた頭が
    説明の無い尻尾を守ることはない。CN_PG_TE_PREFIX_CONTEXT=0 で前のまま"""
    import os
    if os.environ.get('CN_PG_TE_PREFIX_CONTEXT') == '0':
        return False
    from reading_segments import native_context_ranges
    from morphology import tokenize
    for k in range(i0 + 3, j):
        if line[k - 1] not in 'てで':
            continue
        try:
            if not any(lo <= i0 and hi == k for lo, hi in native_context_ranges(line[:k])):
                continue
            # 頭の終わりが動詞の て形 の て・で（接続助詞）の時だけ。格助詞の で（べっど｜で）は て形ではない
            # （2026-12-10 作った正しい文 べっどでねてた が ベッドでもてた に替わった）
            tk = [t for t in tokenize(line[i0:k]) if t.end == k - i0]
            if not tk or tk[-1].pos != '助詞' or not str(tk[-1].pos_sub or '').startswith('接続助詞'):
                continue
        except Exception:
            continue
        rest = line[k:j]
        if rest in _TE_FINAL:
            return True
        if len(rest) >= 3:
            try:
                if explain_kana_run(rest, before_kanji=before, is_word=is_word):
                    return True
            except Exception:
                pass
    return False


def _particle_split_context(line, i0, j, before, is_word):
    """かなの並びを 格助詞（に・で・へ・と・の・が）の後ろで2つに切り、前（くるまに・へやの）が原文の文脈で丸ごと
    確かめられ（native_context_ranges が切り目までを覆う）、後ろ（きをつけて）も丸ごと確かめられる
    （native_context_ranges か、上の て形の頭＋文末の助詞）なら説明が付く。行ぜんたいでは後ろの動詞まで覆いが
    届かない（2026-12-10 正しい文の紫の担当、作ったかなだけの正しい文 くるまにきをつけて が 豆の楽をつけて に
    書き換わっていた）。どちらの半分も別々に丸ごと確かめるので、確かめた半分が説明の無い所を守ることはない。
    CN_PG_PARTICLE_SPLIT_CONTEXT=0 で前のまま"""
    import os
    if os.environ.get('CN_PG_PARTICLE_SPLIT_CONTEXT') == '0':
        return False
    from reading_segments import native_context_ranges

    def whole(a, b):
        part = line[a:b]
        try:
            if any(lo == 0 and hi == len(part) for lo, hi in native_context_ranges(part)):
                return True
        except Exception:
            return False
        return _te_prefix_context(part, 0, len(part), before, is_word)

    for k in range(i0 + 3, j - 3):
        if line[k - 1] not in 'にでへとのが':
            continue
        if whole(i0, k) and whole(k, j):
            return True
    return False


def _one_noun_case_pair(line, i0, j, before, is_word):
    """かなの並びが 1字の名詞＋が・を・に＋述語 で始まり（はがいたくて・ちがでてる・きがきいてる）、その名詞の漢字1字の
    表記（歯・血・気）と 格助詞 と 述語の表記（痛い・出る・利く）の組が Tatoeba の組の表に在り、述語からの残りが
    説明の付くかなの並びなら説明が付く。1字の名詞はどの かな にも在るので、名詞だけでは決めず、組の例を手がかりに
    する（2026-12-10 正しい文の紫の担当、作ったかなだけの正しい文 はがいたくて・ちがでてる・きがきいてるね に紫）。
    CN_PG_ONE_NOUN_CASE_PAIR=0 で前のまま"""
    import os
    if os.environ.get('CN_PG_ONE_NOUN_CASE_PAIR') == '0':
        return False
    run = line[i0:j]
    if len(run) < 4 or run[1] not in 'がをに' or not ('ぁ' <= run[0] <= 'ゖ'):
        return False
    if i0 > 0 and _is_hira(line[i0 - 1]):
        return False
    rest = run[2:]
    try:
        import reading_lattice as lat
        import kana_lattice_place as K
        import wago_verb as W
        from morphology import tokenize
        lat.load()
        nouns = {f for f, _l, _r, _c, p in lat._table.get(run[0], ()) if p == '名詞' and len(f) == 1 and '一' <= f <= '鿿'}
        if not nouns:
            return False
        words = list(lat.best(rest).words)
        if not words or words[0][2] not in ('動詞', '形容詞'):
            return False
        rd = words[0][1]
        faces = {words[0][0]} | set(W._verb_faces(rd) or ())
        bases = set()
        for f in faces:
            for probe in (f, f + 'て'):
                tk = [t for t in tokenize(probe) if t.pos in ('動詞', '形容詞')]
                if tk and tk[0].start == 0:
                    bases.add(getattr(tk[0], 'base_form', '') or tk[0].surface)
        if not any(K._tatoeba_pair(run[1], n, b) for n in nouns for b in bases if b):
            return False
        if explain_kana_run(rest, before_kanji=before, is_word=is_word):
            return True
        return not odd_kana_spans(rest)
    except Exception:
        return False


def world_covered(text, dict_index):
    """
    **世の中の読み（2字以上・刈り込む前）と機能語で、すき間なく
    敷き詰められるか**（項目48-KV の確かめ・④の物差し）。

    `にゅうりょくみす` ＝ にゅうりょく（入力）＋みす（ミス）→ True。
    `にゆうりよくみす`（大書き）→ どこも読みにならない → False。
    dict_index が無ければ False（意見なし＝手は動かない）。
    """
    if not text or dict_index is None:
        return False
    _w, funcs, p1 = _load_tables()
    n = len(text)
    ok = [False] * (n + 1)
    ok[0] = True
    for i in range(n):
        if not ok[i]:
            continue
        if text[i] in p1:
            ok[i + 1] = True
        for ln in range(2, min(10, n - i) + 1):
            frag = text[i:i + ln]
            if frag in funcs:
                ok[i + ln] = True
                continue
            try:
                if dict_index.is_world_reading(frag):
                    ok[i + ln] = True
            except Exception:
                pass
    return ok[n]


if __name__ == '__main__':
    print(__doc__)
