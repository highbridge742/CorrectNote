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
**語と語が、その順でくっつけるか**（項目48-HO）。

うにさんの指定（2026-08-21）:

    「アプリにAIは入れませんが、**開発しているのはAI**です。
      異様さがわかるのですから、**その基準を落とし込んで**ください」
    「**局所的な対応とならないよう留意して。** ピックアップした
      一部の単語だけ対応しては、大量の対応漏れが出ます」
    「さらに、**野外文章の異様さも、AIなら分かります**。踏み込んで」

### `野外文章` は、なぜ異様か

`野外` も `文章` も実在語で、**形だけ見れば `誤字補正` と同じ**
（項目48-FC が「殺意代価 と 誤字補正 は形として同じ」と書いたところ）。
違うのは**くっつき方**である。

    誤字補正   誤字**を**補正する      ← 目的語＋動作（動詞的名詞）
    文字入力   文字**を**入力する      ← 同じ
    野外活動   野外**で**行う活動      ← 場所が修飾できる相手
    **野外文章**  文章は場所の属性を持たない。
               `野外を文章する` とも `野外の文章` とも言えない

つまり **「後ろに立つ語が、そもそも後ろに立てる語か」**。
これは**手で並べる話ではなく、表から数えられる**。

### 手で並べた表は捨てた（局所的だったため）

前の版は接頭・接尾の漢字をこちらが書き下していた。**それは局所的**で、
挙げ漏らせばそのまま漏れになる。**全部やめて、次の3つに置き換えた**:

  1. **表の全部の語を割って、どの語がどの位置に立てるかを数える**
     （`seed_japanese.txt.gz` 778,340語 → 割れた組 50,944・
       前に立つ語 15,866・後ろに立つ語 18,392）
  2. **品詞**（接頭詞・接尾・サ変接続・数詞）は**解析から取る**
  3. くっつき方の規則（下の `is_odd_run`）

**数えた例**（後ろに立った回数）:

    活動 42 ／ 文字 39 ／ 変換 13 ／ 確認 9 ／ 戦争 9 ／ 入力 7
    **文章 1** ／ 仮名 1 ／ **代価 0** ／ **家事 0** ／ **帰任 0** ／ **流力 0**

### 何を「異様」と呼ぶか

助詞をはさまずに直接くっついた2語 (A, B) について、
**次のどれにも当てはまらないなら異様**:

    (1) A＋B を**表の語の中で見たことがある**（野外活動・文字入力）
    (2) B が**動詞的名詞（サ変接続）**   誤字補正・挙動確認・全文走査
    (3) B が**接尾**、A が**接頭詞**      効率化・必要性・再変換
    (4) どちらかが**数詞**               3日以内
    (5) B に**後ろに立った実績がある**    半角文字（文字 39回）
    (6) A が名詞で B が動詞なら、**複合動詞として表に在る**
        （見切れる ○ ／ 差釣れる ×）

**材料は増えない。** 表はすべて同梱の `seed_japanese.txt.gz` から
その場で作る。

### 実測（2026-08-21・うにさんの材料）—— **単独の門には使えない**

    うにさんの誤変換 30件       印 **13件**
      （野外文章・殺意代価・最大家事・差釣・雛仮名・簡易流力・
        田部井号・かな地軌・単語の触長利・奥悠久子帝・夕後…）
    正しい語・文・直し先 54件   印 **2件**（今書いた・今思うと）
    **実機メモ 全タブ 1,226行    印 102行（8%）**

**実機メモの8%は多すぎる。** 中身は `補正欄` `説明欄` `漢字塊`
`添付画像` `語彙読込` `選択切り替え` `辞書取り込み` `大陸選手権`
——**どれも正しく書けた生産的な複合語**で、778,340語の表に
入っていないだけ。

**「後ろに立った回数」で分けようとしても分かれない**（実測）:

    誤爆側  欄 0 ／ 塊 0 ／ 画像 1 ／ 指 0 ／ 余白 0 ／ 切り替え 0
    異様側  文章 1 ／ 代価 0 ／ 家事 0 ／ 帰任 0 ／ 仮名 1

**同じ値である。** 表が生産的な複合語を持っていないため、
「見たことがない」は「日本語に無い」を意味しない。

### **だから、これは門ではない。比べるときの材料である。**

**絶対の異様さは、同梱の材料からは出ない**（項目48-HP に5軸の実測）。
出るのは**直し先と比べたとき**だけ。この道具の使い道は:

  - **直し先を作るときの歯止め**（`can_join` が False の複合語を
    新しく作らない）——**refuse する向き**にだけ使う。安全側。
  - 診断（`probe_*` から呼んで、材料の性質を見る）

**印だけで直してはいけない。** うにさんの決まり
「**正しく書いたものを壊さない**」に反する。
"""

from cache_limits import size as _cache_size   # 控えの上限は cache_limits で1か所に（2026-10-24）
import os
import collections

MIN_WORDS = 100000

_WORDS = None
_LEFT = None
_RIGHT = None
_PAIR = None
_LOADED = False

# 後ろに立った実績が**これ以上**あれば、ふつうに後ろへ立つ語とみなす。
# 2 にしたのは、`文章`(1) `仮名`(1) と `補正`(2) `全体`(3) のあいだに
# 線が引けたため（2026-08-21 に実測。うにさんの材料）。
RIGHT_MIN = 2

# **位置・方向を表す1字の名詞**（項目48-HT）。
# 接頭辞と同じく「何にでも付く」ので、後ろとの相性を問わない。
# **閉じた類**である（新しく増えない）。解析の品詞は
# `名詞:一般` としか言わないため、ここで補う。
_POSITION_KANJI = set('上下左右前後内外中表裏奥端横縦先元底頭尾')

# **否定の接頭辞**（項目48-IP）。`不一致` `非対応` `未確定` `無関係` の
# 頭。後ろに付く相手を選ばないので、前の語との相性を問わない。
# 閉じた類（4字）。
_NEG_PREFIX = set('不非未無')

# **形容詞の語幹として名詞の頭に立つ1字**（項目48-SN・2026-09-06）。
# 強炭酸・厚爪・高濃度・低価格・長時間・軽自動車・大容量・新機能。
# 解析は `強` を 形容詞:自立（つよ）と切り、`厚` を 地域（あつ）と切る
# ——品詞では拾えない字を、**閉じた名簿**で補う。
# AI の判断で書き下した（Fable 5.1・2026-09-06）。語の一覧ではなく
# 「語幹1字＋名詞」という**文法の型**の側の名簿。
_ADJ_STEM_KANJI_1 = frozenset(
    '強弱高低厚薄長短軽重大小新古多少早遅速広狭深浅細太濃淡'
    '冷温熱寒暑安甘辛苦若近遠固硬柔軟良悪鋭鈍粗密')

# **何にでも付く接尾**（項目48-SN・2026-09-06）。`説明書付き` の
# （書, 付き）のように、接尾どうしの並びでも後ろがこれなら異様ではない。
_SUFFIX_TAIL_FREE = frozenset((
    '付き', '付', '入り', '済み', '済', '向け', '込み', '無し', '有り',
    '用', '別', '同士', '同然', '同様', '以外', '以来'))

# **位置・順序の2字の名詞**（項目48-LJ・2026-08-30）。`文節最後`
# `画面中央` のように、どんな名詞の後ろにも「Aの最後」の略記として
# 付く。(6-3) の位置の1字と同じ**閉じた文法の類**。
# AI の判断で書き下した名簿（Fable 5・2026-08-30）。
_POSITION_TAIL2 = frozenset((
    '最後', '最初', '最終', '先頭', '末尾', '冒頭', '直前', '直後',
    '前後', '途中', '中央', '上部', '下部', '内部', '外部', '左右',
    '上下', '手前', '周辺', '付近', '前半', '後半', '全体', '両端',
    '末端', '中間'))

# **形・集合を表す1字の名詞**（項目48-IS）。`漢字塊` `文字列` `語群`
# `上層` `光束` `断片` `集団` のように、どんな名詞の後ろにも付く。
# 位置名詞と同じ閉じた類。表には1字の語が無いので、これを書かないと
# `漢字塊` が異様に見え、門を外したあと `漢字会議` に直された（実測）。
_AGGREGATE_KANJI = set('塊群層列束片団帯')

#: **要素・単位をつくる1字の名詞**（項目48-NB・2026-08-31）。
#: 学術の文で「〜素」のように、何にでも付いて「その要素」を作る
#: （形態素・音素・語彙素・水素・酸素・元素・色素・要素／接頭辞・
#: 接尾辞／第一項）。解析はこれらを **名詞:接尾 とは言わず
#: 名詞:一般**と言う——形態素・音素・水素 は1語として辞書に在るので
#: ふだんは露わにならず、**辞書に無い組み合わせ（語彙素）だけが
#: 割れて異様に見えていた**。
#: `_POSITION_KANJI`・`_LAYOUT_KANJI`・`_AGGREGATE_KANJI` と同じ
#: **閉じた文法の類**（語を拾い集めた表ではない）。
_ELEMENT_KANJI = set('素辞項')

# **画面・文書の区画の1字**（項目48-JG・2026-08-25）。名詞の後ろに
# 自由に付く（空白行・補正欄・候補列・入力枠・4桁・2段・3頁）。
# 位置名詞と同じ閉じた類。`空白行` の印が誤りで、設計27 が
# `空白くい`（読み替え）へ引っぱっていた（うにさんの「補正の誤検知」）。
_LAYOUT_KANJI = set('行欄列枠桁段頁')


def _load():
    """Build the unchanged public tables, publishing only a current completion."""
    global _WORDS, _LEFT, _RIGHT, _PAIR, _LOADED
    if _LOADED:return _WORDS
    from analysis_context import check_current_request
    check_current_request()
    path=None;words=None;left,right,pair=_LEFT,_RIGHT,_PAIR
    for base in (os.path.dirname(os.path.abspath(__file__)),os.getcwd()):
        p=os.path.join(base,'seed_japanese.txt.gz')
        if os.path.exists(p):path=p;break
    try:
        if path is not None:
            from word_table import read_word_sets,read_compound_tables
            candidate,_narrow=read_word_sets(path)
            check_current_request()
            if len(candidate)>=MIN_WORDS:
                derived=read_compound_tables(path)
                check_current_request()
                if derived is not None:left,right,pair=derived
                else:
                    left=collections.Counter();right=collections.Counter();pair=set()
                    import re
                    kanji=re.compile(r'[\u4e00-\u9fff]+').fullmatch
                    for index,w in enumerate(candidate):
                        if not index&255:check_current_request(frequent=True)
                        if not (2<=len(w)<=6) or not kanji(w):continue
                        for i in range(1,len(w)):
                            a,b=w[:i],w[i:]
                            if a in candidate and b in candidate:
                                left[a]+=1;right[b]+=1;pair.add((a,b))
                words=candidate
    except Exception:
        words=None
        left,right,pair=_LEFT,_RIGHT,_PAIR
    check_current_request()
    _WORDS,_LEFT,_RIGHT,_PAIR=words,left,right,pair
    _LOADED=True
    return _WORDS

def available():
    return _load() is not None


def stats():
    if _load() is None:
        return {}
    return {'語': len(_WORDS), '割れた組': len(_PAIR),
            '前に立つ語': len(_LEFT), '後ろに立つ語': len(_RIGHT)}


def right_count(word):
    """その語が**複合語の後ろに立った回数**（診断用）。"""
    _load()
    return _RIGHT.get(word, 0) if _RIGHT is not None else 0


def _adverbial(pos):
    """
    **その品詞は「副詞として前を修飾する」側か**（項目48-KE・2026-08-27）。

    解析は副詞性を**2通りの書き方**で返す:

        `副詞:一般`         本物の副詞      一度・既に・すぐ・もっと
        `名詞:副詞可能`     名詞だが副詞にもなる  全部・今回・半分

    **見ていたのは後者だけだった。** そのため `一度無効にする` の
    (一度, 無効) が門を全部素通りして異様に立ち、設計27 が
    `一度向かうにして` に化けさせた（うにさん自身の文・実機メモ
    tab4:50。CLAUDE.md ★★③ に引く「一度無効にしたりして」そのもの）。

    **学び22 の型**——副詞性の門を片方の書き方にだけ掛けたので、
    もう片方がそこを迂回して素通りした。**決めているのはこの1か所**。
    """
    p = pos or ''
    return p.startswith('副詞') or '副詞可能' in p


#: **ナ形容詞の語幹が、裸のままでは用言の前に立てない語**
#: （項目48-NM'・2026-09-01・うにさんの指定）:
#:
#:     「**元気**の2つの顔
#:       ・**ナ形容詞（形容動詞）の語幹**としての顔——「元気な人」
#:         「元気に遊ぶ」「元気だ」のように「な・に・だ」を連れる
#:       ・**名詞**としての顔——「元気を出す」「元気がある」
#:         「元気の源」のように**格助詞（を・が・の）を連れて**
#:         そのものを指す
#:       『元気出して』は『元気**を**出して』から格助詞が省略された形。
#:       **AIならここまで行けるはずです。アプリの判定がすべてと
#:       思わないで。**」
#:
#: **格助詞は落とせる。活用語尾は落とせない。** `静か歩く` は
#: `静かが/静かを歩く` がどちらも成り立たないので、落ちたのは
#: 語尾「に」しかない＝**異様**。`元気出して` は「を」が落ちた形＝**自然**。
#:
#: 解析では分けられない（実測——`元気/静か/有力` は `〜がある`
#: `〜を出す` `〜の源` `〜な人` の**どの形でも** `名詞:形容動詞語幹`）。
#: **ここは AI の判断を焼いた表で分ける。**
#:
#: **掛ける側に持つ**（除外名簿にしない）——載っていない語は**黙る**。
#: 未知語が漏れたときに壊す側へ落ちないため（壊さない ＞ 直る）。
#:
#: **落としたのは2種類の「顔」**:
#:   名詞の顔  元気・自由・安全・無理・無駄・必要・便利・品薄…
#:   **副詞の顔**  大変助かる・十分足りる・散々言われた・突然消えた
#:                （「に」を入れると壊れる／意味が変わる。**IPAdic に
#:                  副詞の項が無く、全部 `名詞:形容動詞語幹` になる**）
#: **カタカナ語は1語も入れない**（`ラフ描く` `ムリある` `ダメ出す`
#: `クール入る` はどれも正しい日本語で、解析は全部 形容動詞語幹）。
#:
#: **出どころ**: 語の選別は **この AI（Claude Opus 4.6・2026-09-01）が
#: 日本語として判断した**もの。9人がかりで3通りに書き下し、
#: それぞれに反例を当てて叩いてから残した。**迷った語は載せない**
#: （確か・明らか・柔らか・大丈夫・見事・丁寧 は降りた）。
_NAADJ_STEM_ONLY = frozenset("""
静か 賑やか 穏やか 和やか 健やか 爽やか 鮮やか 細やか 軽やか 華やか
緩やか 冷ややか 滑らか 清らか 安らか 朗らか 速やか 平ら 愚か 密か
微か 厳か 豊か
綺麗 奇麗 きれい 素直 素敵 立派 健気 惨め 呑気 気楽 気軽 手軽
身近 不憫 大雑把 大切 新た
有力 有名 有能 優秀 良好 順調 適切 妥当 的確 明確 正当 厳密
精密 精巧 巧妙 絶妙 微妙 曖昧 重大 深刻 悲惨 凄惨 残念 素朴
高潔 温厚 謙虚 寛大 傲慢 冷酷 残酷 卑劣 陰険 快適 爽快 軽快
迅速 急速 頻繁 簡単 容易 単純 複雑 多彩 莫大 巨大 広大 壮大
偉大 強力 強大 強引 強硬 高価 安価 上品 下品 熱心 勤勉 怠惰
大胆 律儀 几帳面 敏感 鈍感 主要 丈夫 頑丈 清楚 質素 安易 無難
地道 露骨 唐突 悠長 円滑 良質 潤沢 頑固 柔軟
""".split())

#: **現代語の「なる」**。語幹の直後に来たら、**語が何であれ**
#: 「に」が落ちている（アクティブ**に**なっていない・品薄**に**
#: なっている・無効**に**なった）。ここだけ**名簿が要らない**——
#: うにさんの的の片方 `アクティブなっていない` はこの門で拾う
#: （カタカナ語を名簿に入れるのは族ごと危ない）。
_NAADJ_NARU = frozenset(('なっ', 'なり', 'なる'))

#: **語幹に直に付いてよい動詞**（ここでは何も言わない）。
#:   なら・なれ  文語（容易**ならぬ** 事態／静か**なれば**）
#:   ぶる・ぶっ  「〜のように振る舞う」（上品**ぶる**／謙虚**ぶって**）
_NAADJ_BARE_OK = frozenset(('なら', 'なれ', 'ぶる', 'ぶっ', 'ぶら', 'ぶれ'))

def _renyou_naadj_stem(a):
    """漢字で始まり、い段のひらがな1字で終わる語幹（好き・嫌い・大好き）。"""
    return (len(a) >= 2 and '一' <= a[0] <= '鿿' and a[-1] in _I_ROW_KANA
            and all('一' <= c <= '鿿' for c in a[:-1]))


_I_ROW_KANA = frozenset('いきぎしじちぢにひびぴみり')

#: 引用の「と」を落として語幹に直付きしうる、言う・思う の類の頭（48-CB）。
_QUOTATIVE_VERB_HEADS = ('言', '云', '思', '感', '叫', '呟', '囁', '申',
                         'いう', 'いっ', 'いわ', 'いい', 'いえ', 'おも')


def naadj_stem_bare(a, ap, b, bp):
    """
    **ナ形容詞の語幹が裸のまま用言の前に立っている**か（項目48-NM'）。

        静か|歩く      → 静か**に**歩く    異様（表に在る）
        アクティブ|なっ → アクティブ**に**なって  異様（門α）
        元気|出し      → 元気**を**出して   **自然**（表に無い）
        大変|助かる    → 副詞の顔          **自然**（表に無い）
    """
    if '形容動詞語幹' not in ap:
        return False
    if not (bp.startswith('動詞') or bp.startswith('形容詞')):
        return False
    if b in _NAADJ_BARE_OK and bp.startswith('動詞'):
        return False
    if b in _NAADJ_NARU and bp.startswith('動詞'):
        return True
    # **動詞の連用形から来た語幹（好き・嫌い・大好き）＋自立の動詞**も
    # 「に」が落ちた形（項目48-CB・2026-10-11）。`好き任して` は
    # 好き**に**任せて ではなく、`かくにん` の誤打が IME で化けたもの。
    # 漢字＋い段の送り仮名1字の語幹だけ（好く→好き・嫌う→嫌い）。
    # 副詞の顔を持つ `確か`（確か見た）・名詞の顔を持つ `幸せ`、
    # かなだけの `めちゃくちゃ`（めちゃくちゃ壊れる）はこの形に入らない。
    # `すぎる`（非自立）・`がる`（接尾）は 動詞:自立 でないので来ない。
    # する（サ変）と、言う・思う の類（引用の「と」が落ちた口語）は除く。
    if (bp.startswith('動詞:自立') and _renyou_naadj_stem(a)
            and not b.startswith(_QUOTATIVE_VERB_HEADS)
            and b not in ('する', 'し', 'さ', 'せ', 'すれ', 'しろ', 'せよ')):
        return True
    return a in _NAADJ_STEM_ONLY


#: **疑問の代名詞**（項目48-OX・2026-09-03）。閉じた表。
#: 名詞の直後に置けるのは「は・を・が が落ちた形」だから
_QUESTION_PRONOUNS = frozenset((
    '何', 'なに', 'なん', '誰', 'だれ', 'どこ', 'いつ', 'どれ',
    'どっち', 'どちら', 'どなた', 'いくつ', 'いくら',
))


def _hira(text):
    """カタカナの読みを ひらがな に（項目48-OV）。読めなければ空。"""
    if not text:
        return ''
    try:
        from morphology import katakana_to_hiragana
        return katakana_to_hiragana(text)
    except Exception:
        return text


def _kun_noun_1(a, ap, a_reading):
    """
    **1字の名詞で、解析が訓読みで読んでいる**か（項目48-OV・2026-09-03）。

    水（みず）・手（て）・目（め）・家（いえ）・車（くるま）・
    力（ちから）・技（わざ）——**それだけで立つ和語の名詞**。
    こういう1字の名詞は `水飲む`・`手洗う` のように**格助詞が落ちた
    口語**でふつうに動詞に直付きする（うにさんの検討・2026-09-03）。

    **音読みの1字は入れない**（本＝ほん・駅＝えき・差＝さ）。
    `差釣れ`（48-HT の的）が異様のまま残ることが要る。
    音読みの1字を通すかは**別に測る**（引き継ぎの次の段）。

    読みが取れない・表が読めないときは False（今までどおり）。
    """
    if len(a) != 1 or not ('一' <= a <= '鿿'):
        return False
    if not ap.startswith('名詞:一般'):
        return False
    if not a_reading:
        return False
    try:
        import kanji_onkun as _ok
        if not _ok.available():
            return False
        return _ok.kind_of(a, a_reading) == 'kun'
    except Exception:
        return False


#: **接尾どうしでも並べる組**（項目48-KZ(G)・2026-09-03）。
#: 実機メモ2,144行を走査して残った誤爆は `語系`（セム語系）だけ
#: ——ほかの3つ（次号・語派・強勢）は `a+b` が表の語なので自動で外れる。
# **複数の接尾**（者たち・人達・者ら・者ども・者共）は人を表す接尾の後ろにも付く閉じた文法の類（2026-11-07・補正担当。
# 例文 Tatoeba の正しい文 労働者たち・料理人達 に紫が付いていた）。CN_PLURAL_TAIL=0 で前のまま
# **かなの形式名詞**（分かる｜わけ・する｜まえ・乗る｜わけ）。解析が わける・まえる の動詞に読んでも、言い切りの動詞に
# 続くのは連体の形（2026-11-07・例文 Tatoeba の正しい文で (B) が紫にしていた）。CN_KZ_FORMAL_NOUN=0 で前のまま
_FORMAL_NOUN_KANA = frozenset(('わけ', 'まえ', 'ため', 'はず', 'ほう', 'うち', 'まま', 'ところ', 'とき', 'ふり', 'つもり'))
# 漢字1字で書く形式名詞（撮る｜分には・見る｜方が）。行の切れ端だけを解析すると 分 を 分る の動詞に読むことがある
# （2026-11-28 補正担当・例文の正しい文: 写真を撮る分には → 等分）。CN_KZ_FORMAL_NOUN_KANJI=0 で前のまま
_FORMAL_NOUN_KANJI = frozenset('分方訳為時事所筈様際内')
# 人・言葉の名に付く接尾（カンナダ語・マケイン氏）。社・店 は打ち違いの片仮名の切れ端にも付くので入れない
# （ジンテ社 → 自転車 の打ち違いを戻せなくなった）
_KATA_NAME_SUFFIX = frozenset(('語', '氏', '人', '族', '派'))

_PLURAL_TAIL = frozenset(('たち', '達', 'ら', 'ども', '共', '等'))

_SUFFIX_PAIR_OK = frozenset((
    ('語', '系'),
))


def _nominal_action_head(surface,pos,reading):
    """一字の名詞＋動作名詞を、訓読みだけで完成形と決めない。

    形容動詞語幹の別解を持つ字は、名詞の目的語と修飾語幹を
    この二語だけでは区別できない。既知の複合語や別の接続根拠に委ねる。
    口語の名詞＋動詞の既存規則は変更しない。
    """
    if not _kun_noun_1(surface,pos,reading):
        return False
    from morphology import dictionary_base_pos
    positions=dictionary_base_pos(surface)
    if positions is None:
        return False
    return not any(p.startswith('名詞,形容動詞語幹,') for p in positions)


def layout_position_pair(a, ap, b):
    """48-XT: 区画名1字に位置名が付く名詞句。判定と完成形で共有。"""
    return a in _LAYOUT_KANJI and _plain_noun(ap) and b in _POSITION_TAIL2


def can_join(a, ap, b, bp, a_reading=''):
    """
    **A の後ろに B がその順でくっつけるか**。

    a/b は表記、ap/bp は品詞（解析が返す文字列。`名詞,サ変接続,...`）。
    戻り値は True（くっつける）／False（**くっつけない＝異様**）／
    **None（意見なし）**。**None と False を混ぜないこと。**
    """
    words = _load()
    if words is None or not a or not b:
        return None
    ap, bp = ap or '', bp or ''
    from semantic_roles import unadorned_nominal_prefix_parts
    if ap.startswith('名詞') and bp.startswith('名詞') and unadorned_nominal_prefix_parts(a+b):
        return True
    # **品詞は解析の書き方（`名詞:接尾` のように `:` 区切り）に
    # 合わせて、部分一致で見る**（項目48-HO。`,接尾` で見ていて
    # 接尾辞が全部素通りし、`起動時` `変換中` `解決済み` が
    # 立ってしまった。2026-08-21 に実測して直した）。
    # (4) 数詞は数え方の話（3日以内・1本指）
    if '数' in ap or '数' in bp:
        return True
    # 48-CF: 解析が `1本` `1つ` を名詞:一般の1語に切っても、算用数字で
    # 始まる語は数え方の表現（1本指・1つ隣・2段目）。上の (4) と同じ類。
    if a[0].isdigit():
        return True
    # (3) 接頭詞・接尾・非自立は、くっつくのが仕事
    #     **前が接尾**の形も入れる（`1本指` の `本`＝助数詞は
    #     前の数に付いた語尾で、そこは語の境目）
    if '接頭' in ap or '接尾' in ap or '接尾' in bp or '非自立' in bp:
        return True
    # (3-1) **何にでも付く尾**（項目48-SN・`_SUFFIX_TAIL_FREE`。解析が接尾と
    #       言わない `同士`〔語彙素同士・友達同士〕もここで通す）
    if b in _SUFFIX_TAIL_FREE:
        return True
    # (3') **形容詞の語幹1字は名詞の頭に付く**（項目48-SN・2026-09-06。
    #      強風・高濃度・低価格・長時間）。解析は `強` を
    #      形容詞:自立（つよ）と切る。語幹1字＋名詞は複合名詞の**型**。
    #      解析が形容詞と言わない字（厚＝地域・薄・濃…）は閉じた名簿
    #      `_ADJ_STEM_KANJI_1` で補い、自然な複合語の分断を防ぐ。
    #      **動詞の連用形にも付く**（48-TE・2026-09-06。浅煎り・早起き・
    #      遅咲き・深煎り——形容詞語幹＋連用形の複合名詞。`浅煎りブレンド`
    #      に紫が立っていた）
    if (len(a) == 1 and '一' <= a <= '鿿' and bp.startswith(('名詞', '動詞'))
            and (ap.startswith('形容詞') or a in _ADJ_STEM_KANJI_1)):
        return True
    # (3'') **地名は何にでも付く**（項目48-SN。九州方言・東京在住・
    #       北海道産・現代九州）。固有名詞は 48-NG で `_plain_noun` から
    #       外してある（人名は誤変換の常連）が、**地域**は「Aの」の略記で
    #       どんな名詞にも付くし、名詞の後ろにも立つ
    if (('地域' in ap and len(b) >= 2 and _plain_noun(bp))
            or ('地域' in bp and len(a) >= 2 and _plain_noun(ap))):
        return True
    # 48-ACB: category + an attested member/name is nominal apposition.
    # Its lexical metadata is shared with morphology, not a second name list.
    from general_words import attested_apposition
    if (ap.startswith('名詞') and bp.startswith('名詞')
            and attested_apposition(a,b)):
        return True
    # (1) 表の語の中で、その並びを見たことがある
    if (a, b) in _PAIR or (a + b) in words:
        return True
    # Share positive nominal meaning with reading/candidate verification.
    # Known nouns alone are not proof; names and inflected fragments do
    # not inherit this compound relationship.
    from semantic_roles import nominal_compound_support
    if _plain_noun(ap) and _plain_noun(bp) and nominal_compound_support(a,b):
        return True
    # (1') **否定の接頭辞**（不・非・未・無）を頭に持つ語は、
    #      「A の 不一致」のように何にでも付く（型不一致・色不一致・
    #      数未確定）。否定の接頭辞は**閉じた文法の類**（4字）であって
    #      語の一覧ではない（項目48-IP。`型不一致` が正しいのに
    #      立っていた）。
    if len(b) >= 2 and b[0] in _NEG_PREFIX and b[1:] in words:
        return True
    # (1''') **ナ形容詞の語幹に、動詞・形容詞が直付き**は異様
    #        （項目48-NM・2026-09-01。うにさんの列挙）:
    #
    #     有力な／有力に／有力で／有力だ／有力なら／有力ならば／
    #     有力です／有力だった／有力だした／有力ではない／
    #     有力じゃない／有力でしょう／有力だろう／有力。／有力！
    #
    #   「だ」＝断定の助動詞。「な」＝その連体形。「に」「で」＝
    #   格助詞・接続助詞、または「だ」の連用形。
    #   ——**後ろに来られるのは「だ」の活用形と、助詞・記号だけ。**
    #
    #   **名詞は入れない。** うにさんの整理（2026-09-01）:
    #     「『重要ポイント』はナ形容詞ではなく、**複合名詞**。
    #       『重要』は…**基本は名詞**です」
    #   解析は 重要・自由・自然・安全・特殊 を全部 `形容動詞語幹` と
    #   言うが、**どれも名詞でもある**ので、名詞が続けば複合名詞
    #   （48-NA が既に「名詞どうしは作れる」と裁いている）。
    #   実測でも、名詞まで広げると **8件増えて全部が誤検知**だった
    #   （自由形態素・自然発生・単純計算・特殊動詞）。
    #
    #   **動詞・形容詞は複合名詞になりようがない**ので、ここだけ採る
    #   （静か**に**歩く の「に」が要る）。実機メモでは増減0——
    #   **いまの材料に当たりは無いが、判定としては正しい守り**。
    #   **一律に False にすると誤爆する**（項目48-NM'・2026-09-01）。
    #   `元気出して`（＝元気**を**出して・格助詞落ち）・`品薄続く`・
    #   `大変助かる`（副詞の顔）は全部正しい日本語。**表に載っている
    #   語だけ**が立つ（`naadj_stem_bare`）。
    if naadj_stem_bare(a, ap, b, bp):
        return False
    # (1'') **かな交じりの形容動詞語幹に、名詞が直付き**は異様
    #       （項目48-KW・2026-08-29。うにさんの一覧 `好き任`）。
    #       ナ形容詞は**「な」を経て**名詞に付く（好き**な**任務）——
    #       うにさんの文法「「な」だからナ形容詞」そのもの。語幹が
    #       直接付けるのは接尾（好き放題・静かさ＝上の (3) が先に
    #       通す）だけ。漢語の語幹（安全・簡易・重要）は自由に複合語を
    #       作る（安全確認）ので、**かなを含む語幹**（和語）に限る。
    #       `好き嫌い` `きれい事` は解析が1語に切るのでここへ来ない。
    if ('形容動詞語幹' in ap and any('ぁ' <= c <= 'ゖ' for c in a)
            and bp.startswith('名詞')):
        return False
    # (6) **名詞＋動詞**。
    #     `順序入れ替え` `直接呼ぶ` は目的語・副詞＋動作でふつうの形。
    #     `差釣れ` が異様なのは、**1字の名詞が動詞に直付き**だから
    #     （差を釣れる とは言えない）。**長さと副詞性で分ける。**
    if bp.startswith('動詞') or bp.startswith('形容詞'):
        if len(a) >= 2 or _adverbial(ap):
            return True
        # **1字の訓読みの名詞＋動詞は、格助詞の落ちた口語**
        # （項目48-OV・2026-09-03）。`水飲む`＝水**を**飲む・
        # `家帰る`＝家**に**帰る。`差釣れ`（音読み）は残る
        if _kun_noun_1(a, ap, a_reading):
            return True
        return (a + b) in words
    # The opposite order asks the value of a category (day/color/type),
    # not an arbitrary pronoun attached to an arbitrary noun.
    from semantic_roles import interrogative_nominal_support
    if ('代名詞' in ap and bp.startswith('名詞')
            and '固有名詞' not in bp and interrogative_nominal_support(a,b)):
        return True
    # (6') **名詞＋疑問の代名詞**（項目48-OX・2026-09-03）。
    #      `昼ご飯**何**にする` は「昼ご飯**は** 何にする」の
    #      **は が落ちた形**（助詞の省略の族・うにさんの検討）。
    #      **閉じた表**——人称の代名詞（彼・私・それ）は入れない
    #      （`ご飯彼` は異様のまま）
    if '代名詞' in bp and b in _QUESTION_PRONOUNS:
        return True
    # --- ここから **くっつき方の型** で見る（項目48-HT）---------
    # うにさんの問い（2026-08-21）:
    #   「**添付とは言葉として何の分類で、画像は何の分類ですか？**」
    #
    #     添付 ＝ **名詞・サ変接続**（動作性名詞。「添付する」と言える）
    #     画像 ＝ **名詞・一般**（具体物）
    #     関係 ＝ **動作＋その対象／結果物**（＝添付された画像）
    #
    # **単語を並べるのではなく、関係の型で見る。** 型は6つだけ。
    #
    # (2) **後ろが動作性名詞** ＝ 目的語＋動作
    #       誤字補正・文字入力・挙動確認・全文走査
    #     訓読みの一字名詞も目的語になる（本確認・水補給・技発動）。
    #     名詞＋動詞の口語接続と同じ判定を使い、文字数だけで退けない。
    #     音だけの一字断片は従来どおり別の根拠を必要とする。
    if 'サ変接続' in bp and (len(a) >= 2 or _nominal_action_head(a, ap, a_reading)):
        return True
    # (2') **前が動作性名詞** ＝ 動作＋対象／結果物／場所
    #       **添付画像**・補正欄・選択切り替え・変換候補
    #       ——ここが抜けていて `添付画像` が異様に見えていた
    if 'サ変接続' in ap and len(a) >= 2:
        return True
    # (2'') **後ろが送り仮名を持つ**＝動詞・形容詞の名詞化。
    #       目的語＋動作の形になる。
    #       辞書取り込み・語彙読み込み・行の組み合わせ
    if len(b) >= 2 and not ('一' <= b[-1] <= '鿿'):
        return True
    # (6-3) **位置・方向を表す1字の名詞**は、何にでも自由に付く。
    #       右余白・上半分・内側面・奥行き。
    #       **閉じた文法の類**（接頭辞と同じ扱い）であって、
    #       語を拾い集めた表ではない。解析はこれらを
    #       `名詞:一般` としか言わないので、ここで補う。
    if len(a) == 1 and a in _POSITION_KANJI:
        return True
    # (6-3') **後ろが位置・方向の1字名詞**も同じ（項目48-JG・2026-08-25）。
    #        用紙縦・画面上・枠外・行頭 のような「名詞＋向き」の略記は
    #        メモではふつうの形。うにさんの「異様さの誤検知」——
    #        `A4用紙縦1枚` の `用紙縦` に紫が付いていた。
    if len(b) == 1 and b in _POSITION_KANJI and len(a) >= 2:
        return True
    # (6-3'') **後ろが画面・文書の区画の1字**（行・欄・列・枠・桁・段・頁）
    #         も何にでも付く（項目48-JG）。空白行・補正欄・候補列・2段。
    #         `空白行` の印が誤りで、設計27 が `空白くい`（読み替え）へ
    #         引っぱっていた（うにさんの「補正の誤検知」）。
    if len(b) == 1 and b in _LAYOUT_KANJI and len(a) >= 2:
        return True
    # 48-AGH: a layout unit also heads a nominal modifier (column total,
    # row expectation value). Reuse the existing category and noun gate;
    # a one-character on-reading is not, by itself, an anomalous fragment.
    if a in _LAYOUT_KANJI and _plain_noun(ap) and _plain_noun(bp):
        return True
    # (6-4) **形・集合の1字名詞**は何の後ろにも付く（漢字塊・文字列）
    if len(b) == 1 and b in _AGGREGATE_KANJI and len(a) >= 2:
        return True
    # (6-4'') **要素・単位の1字名詞**も同じ（項目48-NB）。語彙素・
    #         形態素・接尾辞。**1字の尻尾を「後ろに立った実績」で
    #         数える形は測って落とした**——表の1字の尻尾は地名の接尾
    #         （町7399・駅2942・村1583）が桁違いに多く、床をどこに
    #         置いても `月`(72) が通って `引き月資料` の的が消えた。
    if len(b) == 1 and b in _ELEMENT_KANJI and len(a) >= 2:
        return True
    # 名詞に付く『例』は、その事柄の具体例を作る生産的な接尾用法。
    # 要素の単位（素・辞・項）とは分け、前が名詞の場合に限る。
    if b == '例' and _plain_noun(ap):
        return True
    # 48-CH: 『文』も同じく、名詞・語幹の後ろでその種類の文を作る
    # （正常文・疑問文・補正文）。要素の表（素辞項）とは別に置く。
    if b == '文' and len(a) >= 2 and ap.startswith('名詞'):
        return True
    # (6-4') **位置・順序の2字の名詞**（最後・最初・先頭・直後…）も
    #        何の後ろにも付く（項目48-LJ・2026-08-30。うにさんの
    #        「補正の誤検知」——`文節最後の文字` の 文節最後 に印が
    #        立ち、設計27 が別読み（もんせつさいご）経由で `隣接最後`
    #        へ、そこを塞ぐと `文節正誤` へ引っぱった。「Aの最後」の
    #        略記はメモではふつうの形。閉じた文法の類として名簿にする)
    # 48-XT: 行・列・欄などの区画名は1字でも位置の付加先になる。
    # A列末尾の「列」を長さだけで断らない。一般の1字名詞や
    # 人名へは広げず、既存の区画名と位置名の分類を共有する。
    if b in _POSITION_TAIL2 and (len(a) >= 2
            or layout_position_pair(a, ap, b)):
        return True
    # (6') **前が副詞になれる語**＝後ろを修飾する
    #       一番大切・最高品質・**一度無効**（項目48-KE で本物の副詞まで）
    #       副詞は**閉じた文法の類**（接頭辞・位置名詞と同じ扱い）で、
    #       後ろに立つ相手を選ばない——`一度` は `無効` と複合語を作って
    #       いるのではなく、`無効にする` という述語ごと修飾している。
    if _adverbial(ap):
        return True
    # (6'') **後ろが副詞にもなれる語**＝量・部分を表し、何にでも付く
    #       右半分・横幅全体・作業全部
    if _adverbial(bp):
        return True
    # (7) **切り方のずれ**。後ろが1字で、**前の最後の字＋後ろ**が
    #     語になるなら、`誤判定` を `誤判|定` と割っただけ。
    if len(b) == 1 and len(a) >= 2 and (a[-1] + b) in words:
        return True
    # (8) **名詞どうしの複合は、日本語では既定で作れる**（試し・48-NA）
    if ordinary_nominal_composition(a,ap,b,bp):
        return True
    # 48-CG: 訓読みの1字名詞（色・手・水）も、2字以上の名詞の前に立って
    # 複合名詞を作る（色見本・水不足）。音読みの1字（差・本）は
    # 今までどおり別の根拠を要る。
    if _kun_noun_1(a, ap, a_reading) and _plain_noun(bp) and len(b) >= 2:
        return True
    # (5) 後ろに立った実績があるか
    if _RIGHT.get(b, 0) >= RIGHT_MIN:
        return True
    return False


_NOUN_NG = ('固有名詞', '接尾', '接頭', '非自立', '代名詞', '数', '副詞可能')


def _plain_noun(pos):
    return (pos or '').startswith('名詞') and not any(
        x in (pos or '') for x in _NOUN_NG)


def ordinary_nominal_composition(a,ap,b,bp):
    """Existing productive ordinary-noun syntax, without semantic inference."""
    return bool(_plain_noun(ap) and _plain_noun(bp) and len(a)>=2 and len(b)>=2)


# 「する」の活用形（解析が動詞:自立として切る表記）。項目48-IX
_SURU_FORMS = frozenset(('し', 'する', 'した', 'して', 'します', 'しよう',
                         'しな', 'すれ', 'しろ', 'せ'))

# 連用形の尻尾（五段のい段・一段の語幹末）。項目48-JC・2026-08-25。
# 連用形は**い段**で終わる（買い・取り・押し・起き）。連体形は
# う段（閉じる・使う・付く）なので、この集合で連用形だけを選る。
_RENYOU_TAIL = frozenset('いきしちにひみりぎじびぴ')

# 単独では立てない小書きのかな（項目48-JG）
_SMALL_KANA = frozenset('ゃゅょぁぃぅぇぉっゎ')

# 行頭に裸で立てない1字の助詞（項目48-KX）。は・と・で・や は
# 文頭の言い回しがある（は？・と言えば・では・やはり の切れ端）ので
# 入れない。**閉じた類**。
_HEAD_PARTICLES = frozenset('もをへにが')

# 動詞の言い切りの尾（ウ段）。項目48-KZ (B)
_U_DAN_KZ = frozenset('うくぐすずつづぬふぶぷむゆる')


def _renyou_compound_head(text, spans, j):
    """spans[j] の動詞の連用形が、すぐ後ろの語と複合名詞を作る頭か（48-CK）。

    `続く打ち|間違い` は 続く が 打ち間違い を修飾しているだけで、
    動詞の言い切りに動詞が直付きしたのではない。表に 連用形＋後ろ が
    在るか、後ろが漢字で始まる名詞なら、その連用形は名詞の頭。
    """
    if j + 1 >= len(spans):
        return False
    b_s, b_e, b = spans[j]
    n_s, n_e, n = spans[j + 1]
    b_sf, n_sf = b[0] or '', n[0] or ''
    if n_s != b_e or not b_sf or not n_sf:
        return False
    # 送り仮名の無い1字の漢字を解析が動詞と読んでも（誤|補正 の 誤）、
    # 漢字の名詞が直に続くなら複合名詞の頭（誤補正・誤変換）。
    if (len(b_sf) == 1 and '一' <= b_sf <= '鿿'
            and (n[1] or '').startswith('名詞') and '一' <= n_sf[0] <= '鿿'):
        return True
    # 連用形の側に漢字が要る（打ち・貼り）。かなだけの `し`＋`て` は
    # 表に `して` が在っても複合名詞の頭ではない（`貸すして` を見逃した）。
    if b_sf[-1] not in _RENYOU_TAIL or not any('一' <= c <= '鿿' for c in b_sf):
        return False
    if (b_sf + n_sf) in (_load() or ()):
        return True
    return (n[1] or '').startswith('名詞') and '一' <= n_sf[0] <= '鿿'


def _is_unknown_fragment(surf, known, dict_index=None, kata_split=False):
    """
    **辞書に無い断片**か（項目48-JG・2026-08-25）。

    解析が読みを立てられなかったトークンのうち、
      ・小書きのかな1字（`ゅ`——単独では音にならない字）
      ・ひらがな2字以上（擬態語の形 `〜と` は除く。ぱちりと）
      ・カタカナ2〜4字で、**世の中の語ではない**もの
        （`アプリ` `アイコン` は辞書（IPAdic・2007年ごろ）に無いだけの
          普通の語。判定は `_katakana_word_known` ただ1つ・項目48-OY——
          AI の表・外来語の表・**同梱の費用の表**・**索引の読み**の4つ）
    を断片とみなす。戻り値: '' か 断片の種類。
    """
    if known or not surf:
        return ''
    if len(surf) == 1 and surf in _SMALL_KANA:
        return '小書き1字'
    hira = all('ぁ' <= c <= 'ゖ' for c in surf)
    if len(surf) >= 2 and hira:
        if surf.endswith('と'):
            return ''                     # 擬態語（ぱちりと・ぱたんと）
        return 'かな断片'
    kata = all('ァ' <= c <= 'ヶ' or c == 'ー' for c in surf)
    if 2 <= len(surf) <= 4 and kata:
        # **世の中の語かどうかは1か所で決める**（項目48-OY・48-GN）。
        # ただし**カタカナの連なりの途中で切れている**なら、
        # 世の中の語でも「1語を割った跡」（項目48-OY'）
        if not kata_split and _katakana_word_known(surf, dict_index):
            return ''
        return 'カタカナ断片'
    return ''


def in_reading_gloss(text, p):
    """
    位置 p が「**読みの注記**」の括弧の中か（項目48-NW・2026-09-01）。

        同音異義語（どうおん**い**ぎご）
        精肉（**せい**にく）

    注記の中は**書きたくて書いたかな**なので、解析はほぼ必ず壊れる
    （`せいにく` → せい(命令ｉ)＋にく(形容詞:非自立)）。**そこの
    活用形の接続を見てはいけない。**

    判定そのものは `corrector.is_reading_gloss`（項目48-LN・
    うにさんの規則「直前に漢字があり、括弧に入った平仮名は、
    平仮名として書きたい意図がある」）を**借りる**
    ——同じ判定をもう一度書かない（項目48-GN）。
    ここが足すのは「**注記の頭か**」を「**注記の中か**」に
    広げるところだけ。
    """
    if not text or p <= 0:
        return False
    j = max(text.rfind('（', 0, p), text.rfind('(', 0, p))
    if j < 0:
        return False
    # あいだに閉じ括弧があれば、その括弧はもう閉じている
    for c in ('）', ')'):
        k = text.find(c, j)
        if 0 <= k <= p:
            return False
    try:
        from corrector import is_reading_gloss
    except Exception:
        return False
    return bool(is_reading_gloss(text, j + 1))


def _katakana_word_known(surf, dict_index=None, spelling=False):
    """
    その**カタカナ語が、世の中に在る**か（項目48-OR・2026-09-03／
    **出どころを増やした 48-OY・同日**）。

    ★★ `spelling=True` は「**その綴りが在るか**」を聞く形
    （項目48-TY・2026-09-07）。**費用表だけは外す。**理由は下の
    48-RO の注記のとおり——費用表は読みごとにカタカナ綴りを
    **作って**持っているので、**綴りの証拠にならない**。
    聞き分けが要るのは、**この判定が向きの違う2つに使われている**から:

        異様か（紫を立てるか）  読めなければ「意見なし＝守る側」。
                                 広く採るのが安全（48-OY で足した）
        **生やしてよいか**       採ると**書いていないカタカナを画面に
        （48-SU の門）           出す**。広く採るのは危険な側

    同じ問いに見えて、**間違えたときに壊れる向きが逆**。だから
    出どころの数を引数1つで分ける（判定を2つ書かない・48-GN）。

    `クリック` `ドラッグ` `スクロール` は在る。`リュク` `カミス` は無い。

    ★★ **まず `katakana_frag` の断片の表を引く**（項目48-RO）——
    載っていれば **False**（＝印を立ててよい）。理由は下の本文。

    **出どころは4つ**（どれか1つでも在れば「世の中の語」。名簿は
    増やすだけで、消さない）:

        `general_words.is_general`            AI が焼いた表・版つき
        `loanword._katakana_seed_all`         同梱の外来語 9,094 語
        **`corrector._table_cost`**           同梱の費用の表（SudachiDict 由来）
        **`dict_index.is_world_reading`**     刈り込む前の読み

    **48-OY で後ろの2つを足した**（2026-09-03）。外来語の表は
    9,094 語しか無く、**短い日常語が抜けていた**——`ブレ`・`プレイ`・
    `タブ`・`ミス`・`メモ`・`ズレ`・`ブレイク` は載っていないのに、
    `出力ブレ`・`プレイ動画` に紫が立っていた。
    費用の表は `リュク`・`カミス` を持たないので、**断片は断片のまま**。

    どれも読めなければ **True**（意見なし＝守る側）。
    """
    if not surf or len(surf) < 2:
        return False
    if not all('ァ' <= c <= 'ヶ' or c == 'ー' for c in surf):
        return False
    # ★★ **断片の表を、いちばん先に引く**（項目48-RO・2026-09-05・
    # うにさんの報告「`解析課背中セク、`——まず `背中セク` が異様な
    # のでそう判定しないといけない。**セクが組織名である判定が変**」）。
    #
    # 下の4つのうち**費用表と世の読みは、カタカナに対しては
    # 読みの証拠であって綴りの証拠ではない**——費用表は読みごとに
    # そのカタカナ綴りを表記として持つ（`せく → セク:35 咳く:145`）。
    # 2字の読み 3,036 のうち 1,838（60%）にカタカナ形が在り、
    # たいてい最安。つまり `_table_cost('セク')` が返すのは
    # 「**せく と読む語が在る**」でしかなく、`セク` という綴りが
    # 語かどうかを1つも言っていない。**だから表で割る**
    # （`katakana_frag`・AI の判定・版と出どころつき）。
    # 表に無ければ何も言わない＝今までどおり下の4つで決める。
    try:
        import katakana_frag as _kf
        if _kf.is_fragment(surf):
            return False
    except Exception:
        pass
    try:
        from general_words import is_general
        if is_general(surf):
            return True
    except Exception:
        pass
    if not spelling:
        # ★★ **綴りを聞かれているときは、費用表を証拠にしない**
        # （項目48-TY）。この表だけが認めるカタカナ形は、
        # 語の綴りが実在する証拠にはならない。
        try:
            import corrector as _C
            if _C._table_cost(surf) is not None:
                return True
        except Exception:
            pass
    if dict_index is not None:
        try:
            from morphology import katakana_to_hiragana as _h
            if dict_index.is_world_reading(_h(surf)):
                return True
        except Exception:
            pass
    try:
        from loanword import _katakana_seed_all
        from morphology import katakana_to_hiragana
        return katakana_to_hiragana(surf) in (_katakana_seed_all() or {})
    except Exception:
        return True             # 表が読めない＝意見なし（守る側）


def _proper_noun_is_trusted(t, store, dict_index):
    """
    **その固有名詞は信用してよいか**（項目48-OR・2026-09-03・
    うにさんの指定「**人名や地名判定になるとそこから先に進まない。
    それらの判定はもっと後の段階で処理するべき**」）。

    ①（異様か判定する）では、固有名詞を**特別扱いしない**。
    解析が「これは人名／地名です」と言っただけで黙るから、
    `右田でブルクリック` に印が立たなかった（`右田`＝地域・
    `ブル`＝人名:姓 と読まれる）。**守るのは「本人の語」と
    「登録した姓」**で、そこは④（決める）で今までどおり守る
    （`_is_whole_proper_noun`・48-JL）。

    信用してよいのは4つ（**どれか1つでも当たれば今までどおり**）:

        (1) **本人の語彙に実績2以上**（育ちの 高橋・柚須）
        (2) **漢字だけで書かれた姓**——48-JL「苗字を登録することで、
            続く後ろを名前と保護する」の持ち場。**カタカナの姓は
            数えない**（`ブル` を人名:姓 と読むのは解析の当て推量で、
            日本語の姓としては書かれていない）
        (3) **カタカナは、人名でなければ信用する**（ドイツ＝地域:国・
            トヨタ＝組織。表記が固定していて当てずっぽうにならない）。
            **人名は、世の中のカタカナ語の表に在るときだけ**
            （IPAdic の人名は数が多く、`ブル`＝ダブル の千切れ まで
              「人名:姓」に化ける）
        (4) **読みが世の中に在る**（同音の普通語が在る）——
            索引は固有名詞を外して作ってあるので、ここが立つのは
            「その読みで書かれる普通の語が別に在る」ときだけ

    `store` も `dict_index` も無ければ **True**（意見なし＝今までどおり）。
    **そもそも落としてよい形か**は `_proper_noun_downgradable` が
    先に見る（ひらがなだけ／カタカナの連なりの端）。
    """
    if store is None and dict_index is None:
        return True
    surf = t[0] or ''
    if not surf:
        return True
    kata = all('ァ' <= c <= 'ヶ' or c == 'ー' for c in surf)
    rd = ''
    try:
        from morphology import katakana_to_hiragana
        rd = katakana_to_hiragana(t[2] or '') if len(t) > 2 else ''
    except Exception:
        rd = ''
    if not rd or not all('ぁ' <= c <= 'ゖ' or c == 'ー' for c in rd):
        return True             # 読みが取れない＝意見なし
    # 48-ABW: the exact attested spelling and reading, not a parser's guess
    # that an arbitrary unknown string might be somebody's name.
    from general_words import attested_noun
    if attested_noun(surf, rd):
        return True
    # (1) 本人の語彙に実績2以上
    if store is not None:
        try:
            if any(e.get('surface') == surf
                   and (e.get('count', 0) or 0) >= 2
                   for e in store.lookup(rd)):
                return True
        except Exception:
            return True
    pos = (t[1] or '') if len(t) > 1 else ''
    if kata:
        # (3) カタカナの固有名詞
        #   ・**人名以外**（地域・国・組織）は今までどおり信用する。
        #     `ドイツ`（地域:国）・`トヨタ`（組織）は表記が固定して
        #     いて、解析の当てずっぽうにならない。
        #     **測って受け止めた門**——ここを外したら
        #     `ドイツ語 → 同一かたり` を作った（実機メモ1行・2026-09-03）
        #   ・**人名**は、世の中のカタカナ語の表に在るときだけ信用する。
        #     IPAdic の人名は数が多く、`ブル`（＝ダブル の千切れ）の
        #     ような断片まで「人名:姓」に化ける
        # **人名は信用しない**（`_proper_noun_downgradable` が
        # 「カタカナの連なりの途中」に絞ってあるので、そこに立つ
        # 人名は**1つのカタカナ語を割った跡**）。
        # **48-OY で世の中の表を広げたので、`ブル` も「在る語」に
        # なった**——`_katakana_word_known` で裁くと
        # `右田でブルクリック` が届かなくなる。**門1つに任せる**
        return '人名' not in pos
    # (2) 漢字だけの姓
    if '姓' in pos and all('一' <= c <= '鿿' for c in surf):
        return True
    # (4) 同音の普通語が在る
    if dict_index is not None:
        try:
            if dict_index.is_world_reading(rd):
                return True
        except Exception:
            return True
    return False


def _kata_run_continues(toks, i):
    """
    位置 i のトークンの**隣にもカタカナが続いているか**（項目48-OR）。

    カタカナの連なりの**途中**で `固有名詞:人名` が現れるのは、
    **解析が1つのカタカナ語を割った跡**（`ブル|クリック`）。
    連なりの端に立つカタカナ語（`縦|シュー|という`）は、
    書いた人がそう書いた語なので触らない。
    """
    def _kata(c):
        return 'ァ' <= c <= 'ヶ' or c == 'ー'
    prev = (toks[i - 1][0] or '') if i > 0 else ''
    nxt = (toks[i + 1][0] or '') if i + 1 < len(toks) else ''
    return bool((prev and _kata(prev[-1])) or (nxt and _kata(nxt[0])))


def downgraded_tokens(toks, store=None, dict_index=None):
    """
    **信用できない固有名詞の「読みが立った」を落とした並び**を返す
    （項目48-OR・2026-09-03）。**判定はここ1つ**——`is_odd_run` と、
    印を受け取って開く側（`corrector._reopen_mixed_run_fixes` の
    断片の見立て）が**同じ並びを見る**ようにするため（学び22——
    片方だけに置くと、印は立つのに断片と数えられない、が起きる）。

    `store` も `dict_index` も無ければ**そのまま返す**（意見なし）。
    t[6]（活用形・48-NT）は落とさない。
    """
    if store is None and dict_index is None:
        return list(toks)
    out = []
    for i, t in enumerate(toks):
        if (len(t) > 5 and t[5] and '固有名詞' in (t[1] or '')
                and _proper_noun_downgradable(toks, i)
                and not _proper_noun_is_trusted(t, store, dict_index)):
            t = tuple(t[:5]) + (False,) + tuple(t[6:])
        out.append(t)
    return out


def _proper_noun_downgradable(toks, i):
    """
    **その固有名詞は、そもそも落としてよい形か**（項目48-OR・
    2026-09-03。**測って足した門**——紫の全行検品で出た誤検知2種を
    そのまま外す形にした）。

        ・**ひらがなだけの固有名詞は落とさない**
          `ひらがなを漢字にしたり` を janome は
          `ひ|ら|が|**なを**(人名:名)|漢字` と割る。ここを断片に
          数えると、**正しい文に紫が立つ**（実機メモ2行）。
          ひらがなは助詞・送り仮名が混ざる字種なので、断片として
          数えない（48-MV「ひらがなを含む印は開かない」と同じ理由）
        ・**カタカナは、連なりの途中に立つときだけ**落とす
          `ブル|クリック` は**1つのカタカナ語を割った跡**だが、
          `縦|シュー|という` の `シュー` は書いた人がそう書いた語
          （実機メモ1行）
    """
    surf = (toks[i][0] or '') if i < len(toks) else ''
    if not surf:
        return False
    if all('ぁ' <= c <= 'ゖ' or c == 'ー' for c in surf):
        return False
    if all('ァ' <= c <= 'ヶ' or c == 'ー' for c in surf):
        return _kata_run_continues(toks, i)
    return True


def _fragment_has_parallel_noun_context(text, start, end, tokenize_fn):
    """辞書未収録という証拠だけを、既存の名詞並列の正の証拠と照合する。"""
    if not all('一' <= c <= '鿿' for c in text[start:end]):
        return False
    while start > 0 and '一' <= text[start-1] <= '鿿':
        start -= 1
    while end < len(text) and '一' <= text[end] <= '鿿':
        end += 1
    from corrector import _parallel_noun_context
    return _parallel_noun_context(text, start, end, tokenize_fn)


def shortcut_case_spans(text, tokens):
    """キーの組合せ＋出＋名詞を、操作手段の格助詞の誤変換として検出。

    GPT-6による構造規則（2026-09-10）。出力/出口の語中や出身表現は対象外。
    """
    if '出' not in text or '+' not in text:
        return []
    from halfwidth import keyboard_chord_ranges
    out = []
    for a,b in zip(tokens,tokens[1:]):
        if not (a[0] == '出' and a[2] == 'で' and a[5]
                and (a[1] or '').startswith('名詞:接尾')
                and a[4] == b[3] and b[5]
                and (b[1] or '').startswith('名詞')
                and not any(x in (b[1] or '') for x in ('接尾','非自立','固有名詞'))):
            continue
        prefix=text[max(0,a[3]-96):a[3]]
        if any(end==len(prefix) for start,end in keyboard_chord_ranges(prefix)):
            out.append((a[3],a[4]))
    return out


_PROPERTY_BASE_SOURCE = None
_PROPERTY_BASES = set()


def ranked_property_prefix_spans(text, tokens, store=None):
    """順位接頭辞＋動作名詞＋性の、裏付けのない付加を検出する（48-XB）。

    GPT-6・2026-09-10。主/副は対象の順位を表すが、性が作る抽象的性質に
    自由には付かない。文法上の絶対禁止ではなく、狭い語構成の異様判定。
    既知の派生元・複合語に現れる派生元・別の既知語分割を先に照合する。
    """
    global _PROPERTY_BASE_SOURCE, _PROPERTY_BASES
    words = _load()
    if not words:
        return []
    out = []
    triples=list(zip(tokens,tokens[1:],tokens[2:]))
    # Productive prefix merging preserves lexical readings, not attestation
    # of the derived property. Retain the original native affix witnesses.
    for head,tail in zip(tokens,tokens[1:]):
        if (len(head)<6 or len(tail)<6 or len(head[0])!=3
                or head[0][:1] not in ('主','副') or 'サ変' not in (head[1] or '')
                or not head[5] or tail[0]!='性' or head[4]!=tail[3]):
            continue
        from morphology import _tokenize_janome
        native=_tokenize_janome(head[0])
        if (len(native)!=2 or ''.join(t.surface for t in native)!=head[0]
                or not all(t.has_reading for t in native)):
            continue
        parts=[(t.surface,t.pos+':'+t.pos_sub,t.reading,
                head[3]+t.start,head[3]+t.end,t.has_reading) for t in native]
        triples.append((parts[0],parts[1],tail))
    for a,b,c in triples:
        if any(len(t)<6 for t in (a,b,c)):
            continue
        if not (a[0] in ('主','副') and '接頭' in (a[1] or '')
                and len(b[0])==2 and 'サ変' in (b[1] or '') and b[5]
                and c[0]=='性' and '接尾' in (c[1] or '')
                and a[4]==b[3] and b[4]==c[3]):
            continue
        start,end=a[3],c[4]
        whole=a[0]+b[0]+c[0];base=a[0]+b[0]
        counterpart=('副' if a[0]=='主' else '主')+b[0]
        if text[start:end]!=whole or not all('一'<=ch<='鿿' for ch in whole):
            continue
        # 大きな未知複合語の内部へ、この4文字だけの判断を広げない。
        if ((start and '一'<=text[start-1]<='鿿')
                or (end<len(text) and '一'<=text[end]<='鿿')):
            continue
        if whole in words or base in words or counterpart in words:
            continue
        if whole[:2] in words and whole[2:] in words:
            continue
        if _PROPERTY_BASE_SOURCE is not words:
            _PROPERTY_BASES={w[:3] for w in words if len(w)>3 and w[0] in ('主','副')}
            _PROPERTY_BASE_SOURCE=words
        if base in _PROPERTY_BASES or counterpart in _PROPERTY_BASES:
            continue
        if store is not None:
            try:
                from vocabulary import entry_is_solid
                reading=''.join(t[2] or '' for t in (a,b,c))
                base_reading=''.join(t[2] or '' for t in (a,b))
                if any(e.get('surface')==sf and entry_is_solid(e)
                       for rd,sf in ((reading,whole),(base_reading,base))
                       for e in store.lookup(rd)):
                    continue
            except Exception:
                continue
        out.append((a[0],b[0]+c[0],start,end))
    return out


def past_tail_kanji_spans(text, tokens):
    """48-XP: 過去助動詞に直続する漢字1字を、語尾の文脈として判定。

    裸の姓より機能語の接続を優先する限定的な推定。姓＋敬称や格助詞、
    後続の名前を含む名詞句は対象外。設計/反証: GPT-6、2026-09-10。
    """
    import re
    from pos_grammar import _PIECES
    extensions={piece for piece,state in _PIECES['TA'] if len(piece)==1}
    out=[]
    for i in range(1,len(tokens)):
        a,b=tokens[i-1],tokens[i]
        if (len(a)<6 or len(b)<6 or a[4]!=b[3] or not a[5] or not b[5]
                or a[0] not in ('た','だ') or not (a[1] or '').startswith('助動詞')
                or len(b[0])!=1 or not ('一'<=b[0]<='鿿')
                or not (b[1] or '').startswith('名詞') or b[2] not in extensions):
            continue
        # 「た」という引用や文字名には適用しない。活用する前項が必要。
        if i<2 or tokens[i-2][4]!=a[3] or not (tokens[i-2][1] or '').startswith(('動詞','形容詞','助動詞')):
            continue
        # 肯定過去＋名詞は普通の連体修飾にもなる。まず否定過去と、
        # 既にたり/だりがある並列だけで、機能語としての完結を優先する。
        negative=tokens[i-2][0]=='なかっ' and (tokens[i-2][1] or '').startswith(('助動詞','形容詞'))
        # 別の文・別欄の列挙を、現在の句の証拠にしない。
        boundaries=list(re.finditer(r'[。！？!?\n\t]| {2,}|　',text[:a[3]]))
        clause_start=boundaries[-1].end() if boundaries else 0
        parallel=any(t[3]>=clause_start and t[0] in ('たり','だり')
                     and (t[1] or '').startswith('助詞') for t in tokens[:i-1])
        if not (negative or parallel):continue
        right=text[b[4]:]
        # 別欄の読み/正解は使わず、そこで現在の句の文脈を閉じる。
        right=re.split(r'\t| {2,}|　',right,maxsplit=1)[0].lstrip()
        if right and right[0] not in '、。，．!?！？;；)]）］」』':
            continue
        if in_reading_gloss(text,b[3]):
            continue
        out.append((a[3],b[3],b[4],b[2]))
    return out


def bare_katakana_modifier_spans(text,tokens):
    """48-XQ: カタカナ2字のナ形容詞語幹＋独立した1拍の名詞の未接続。

    既知の複合語・接尾辞は保持。誤打候補の有無を判定根拠にしない。
    """
    from morphology import dictionary_base_pos
    out=[]
    for a,b in zip(tokens,tokens[1:]):
        if (len(a)<6 or len(b)<6 or not a[5] or not b[5] or a[4]!=b[3]
                or len(a[0])!=2 or not all('ァ'<=c<='ヶ' or c=='ー' for c in a[0])
                or len(b[0])!=1 or not ('一'<=b[0]<='鿿')
                or (b[1] or '')!='名詞:一般' or len(b[2] or '')!=1):
            continue
        if not any(p.startswith('名詞,形容動詞語幹,') for p in (dictionary_base_pos(a[0]) or ())):
            continue
        if _run_is_word(text,a[3],b[4]) or can_join(a[0],a[1],b[0],b[1],a[2]) is not False:
            continue
        out.append((a[0],b[0],a[3],b[4]))
    return out


def case_particle_mismatch(a, ap, b, bp):
    """Existing consecutive-case restriction, using the actual source POS."""
    from pos_grammar import is_quotative_particle
    return ('格助詞' in ap and '格助詞' in bp and a not in ('から','へ')
            and not is_quotative_particle(b,bp))


def object_particle_mismatch(a, ap, b, bp):
    """Existing restriction after を, shared with explicit phrase choices."""
    from pos_grammar import is_quotative_particle
    return (a == 'を' and ap.startswith('助詞')
            and bp.startswith('助詞') and b not in ('も', 'ば')
            and not is_quotative_particle(b,bp))


def _source_object_predicate_spans(text,source_tokens,tokenize_fn,store,dict_index):
    """48-AMZ: expose a swallowed edge using the same unchanged object.

    The original unknown token must cross the independently proved case.
    Every exact ordinary noun reading must expose the same grammatical
    conflict in the untouched predicate. Frequency-only joins are ignored;
    no repaired word, missing predicate or shortened lexical word is used.
    """
    if not any(not t[5] for t in source_tokens):return ()
    from reading_segments import (_native_source_clauses,native_object_predicate_contexts,
        _native_nominal_reading_faces,native_nominal_case_boundary)
    from morphology import tokenize
    found=[]
    for offset,clause in _native_source_clauses(text):
        if not all('ぁ'<=c<='ゖ' or c=='ー' for c in clause):continue
        for begin,cut,faces in native_object_predicate_contexts(clause):
            edge=offset+cut
            if not any(t[3]<edge<t[4] and not t[5] for t in source_tokens):continue
            noun=clause[begin:cut-1]
            ordinary=_native_nominal_reading_faces(noun)
            exact=tuple(face for face in faces if face in ordinary)
            if not exact:continue
            proof=native_nominal_case_boundary(clause[begin:],tokenize(clause[begin:]),
                                               cut-begin-1,'を',exact)
            if proof is None or proof[1]:continue
            alternatives=[]
            for face in exact:
                prefix=face+'を';shadow=prefix+clause[cut:]
                native=tokenize_fn(shadow)
                # The spelling locator must still give the same native
                # ordinary noun reading, not a homographic name or suffix.
                if not any(t[3]==0 and t[4]==len(face) and t[5] and t[2]==noun
                        and t[1].startswith('名詞:')
                        and not any(kind in t[1] for kind in ('固有名詞','接尾','非自立'))
                        for t in native):
                    alternatives.append({});continue
                # complete_line=False keeps this one shared grammar call
                # from re-entering source projection recursively.
                rows=is_odd_run(shadow,tokenize_fn,with_spans=True,store=store,
                    dict_index=dict_index,skip_join=True,complete_line=False)
                # A locator spelling cannot impose its own homophone's
                # meaning on the original kana object. Native boundaries
                # locate the unchanged predicate; source grammar and meaning
                # are proved again at the original coordinates.
                for a,b in zip(native,native[1:]):
                    if a[3]<len(prefix):continue
                    def original(t):
                        return (*t[:3],t[3]+cut-len(prefix),t[4]+cut-len(prefix),*t[5:])
                    if source_past_attachment_mismatch(clause,original(a),original(b)):
                        rows.append((a[0],b[0],a[3],b[4]))
                alternatives.append({(edge+lo-len(prefix),edge+hi-len(prefix)):(left,right)
                    for left,right,lo,hi in rows if len(prefix)<=lo<hi<=len(shadow)})
            shared=set(alternatives[0]).intersection(*(set(x) for x in alternatives[1:]))
            found.extend((*alternatives[0][span],*span) for span in sorted(shared))
    return tuple(dict.fromkeys(found))


def _native_nominal_prefix_join_mismatch(text, a, b):
    """Use the original nominal slot and the same reading's actual noun POS.

    A continuative verb alone still has its productive one-character
    compounds. Only an independently owned nominal prefix with a matching
    dictionary noun interpretation shares the existing noun-join judgment.
    """
    if (len(a)<7 or len(b)<6 or not a[5] or not b[5]
            or a[1]!='動詞:自立' or a[6]!='連用形'
            or not _plain_noun(b[1]) or a[4]!=b[3]
            or text[a[3]:a[4]]!=a[0] or text[b[3]:b[4]]!=b[0]):return False
    from reading_segments import native_nominal_verb_prefix_ranges
    if (a[3],a[4]) not in native_nominal_verb_prefix_ranges(text):return False
    from morphology import dictionary_inflections
    nominal={':'.join(p for p in pos.split(',') if p!='*')
        for pos,form,base,rd in dictionary_inflections(a[0]) or ()
        if pos.startswith('名詞,') and rd==a[2]}
    return bool(nominal and all(can_join(a[0],pos,b[0],b[1],a[2]) is False
                               for pos in nominal))


def _common_noun_pos(surface):
    """表記が辞書に普通の名詞（固有名詞でない）として在るときの品詞（'名詞:副詞可能' の形）。"""
    try:
        from morphology import dictionary_inflections
        return tuple(dict.fromkeys(
            ':'.join(x for x in pos.split(',')[:3] if x != '*')
            for pos, form, base, reading in dictionary_inflections(surface) or ()
            if pos.startswith('名詞,') and '固有名詞' not in pos and base == surface))
    except Exception:
        return ()


def _katakana_compound_pair(row):
    """異様の対 (A, B, …) が、どちらも片仮名だけの身近な語（一般の文の表で 500 以内）か。"""
    try:
        a, b = row[0], row[1]
        if not (isinstance(a, str) and isinstance(b, str) and len(a) >= 2 and len(b) >= 2):
            return False
        kata = lambda w: all('ァ' <= c <= 'ヺ' or c == 'ー' for c in w)
        if not (kata(a) and kata(b)):
            return False
        import ime_reconvert
        return ime_reconvert._rank(a) <= 500 and ime_reconvert._rank(b) <= 500
    except Exception:
        return False


def _n_contracted_pair(text, start, end):
    """[start, end) が ら行の ん への縮まった形の語（わかん・知ん・くん・あん・てん）とその後ろの な・の・ね だけの所か。"""
    try:
        from morphology import tokenize
        toks = list(tokenize(text))
    except Exception:
        return False
    for i, t in enumerate(toks):
        if (t.start == start and t.pos == '動詞' and t.infl_form in ('未然特殊', '体言接続特殊') and t.surface.endswith('ん')
                and i + 1 < len(toks) and toks[i + 1].start == t.end and toks[i + 1].surface[:1] in 'なのね'
                and toks[i + 1].end >= end):
            return True
    return False


def is_odd_run(text, tokenize_fn, with_spans=False,
               store=None, dict_index=None, skip_join=False, complete_line=False,
               reading_reasons_out=None, preserve_unknown_source=False,
               _ime_display_out=None):
    """
    **その塊に「その順ではくっつけない語の並び」があるか**。

    with_spans=True なら (A, B, 始まり, 終わり) を返す（画面で色を
    付けるため・項目48-IR）。

    `tokenize_fn` は `corrector.make_tokenizer` が返す形
    （(表記, 品詞, 読み, 開始, 終了, 読みが確定か) の並び）。
    解析できない・表が無いときは **[]**（意見なし）。

    `store` / `dict_index` を渡すと、**信用できない固有名詞**の
    「読みが立った」を落とす（項目48-OR）。渡さなければ今までどおり
    （検査のモックや janome の無い環境は落とさない）。
    `skip_join=True` は **「表で見たことのない並び」（`can_join` が
    False）の判定だけを使わない**読み（項目48-SM・2026-09-06）。
    呼び手はこれと通常の読みを比べて、「印が立った理由は見たことのない
    並びだけか」を知る。

    戻り値: くっつけない並びの一覧（例 `[('野外', '文章')]`）。
    **空でも「正しい」という意味ではない。**
    """
    if not text or tokenize_fn is None:
        return []
    from morphology import original_spelling_facts
    spelling=original_spelling_facts(text)
    spelling_rows=[(f.original[:-1],f.original[-1],f.change_start,f.change_start+1)
                   if with_spans else (f.original[:-1],f.original[-1]) for f in spelling]
    from context_meaning import anomalous_frames
    for frame in anomalous_frames(text):
        a,b=frame['start'],frame['end'];row=('意味接続',frame['kind'],a,b)
        spelling_rows.append(row if with_spans else row[:2])
        if reading_reasons_out is not None:reading_reasons_out[a,b]=frame['reason']
    from ime_nominal_head import split_question_noun_frames
    for frame in split_question_noun_frames(text):
        a,b=frame['start'],frame['end'];row=('品詞文法','疑問と名詞内部のかなの区切り',a,b)
        spelling_rows.append(row if with_spans else row[:2])
        if reading_reasons_out is not None:reading_reasons_out[a,b]=frame['reason']
    from familiar_nominal import conditional_reference_frames
    for frame in conditional_reference_frames(text):
        a,b=frame['start'],frame['end'];row=('意味接続','条件と程度比較の状況指示',a,b)
        spelling_rows.append(row if with_spans else row[:2])
        if reading_reasons_out is not None:reading_reasons_out[a,b]=frame['reason']
    from ime_compound_contrast import frames as compound_frames
    for frame in compound_frames(text):
        a,b=frame['start'],frame['end'];row=('IME逆読み','接尾語だけの未登録複合',a,b)
        spelling_rows.append(row if with_spans else row[:2])
        if reading_reasons_out is not None:
            reading_reasons_out[a,b]='動詞の後の未登録複合が接尾語だけに分割されています'
    from relative_key_repair import frames as relative_frames
    for frame in relative_frames(text):
        a,b=frame['start'],frame['end'];row=('品詞文法','名詞を修飾する述語の前に受け先のない格',a,b)
        spelling_rows.append(row if with_spans else row[:2])
    from process_familiarity import frames as familiarity_frames
    for frame in familiarity_frames(text):
        a,b=frame['start'],frame['end'];row=('意味接続',frame.get('reason','単独の反復過程より一般的な程度変化'),a,b)
        spelling_rows.append(row if with_spans else row[:2])
        if reading_reasons_out is not None:reading_reasons_out[a,b]=row[1]
    from particle_frames import interrogative_extent_frames
    for frame in interrogative_extent_frames(text):
        a,b=frame['start'],frame['end'];row=('意味接続','思考する内容と具体物の道具格',a,b)
        spelling_rows.append(row if with_spans else row[:2])
        if reading_reasons_out is not None:
            reading_reasons_out[a,b]='思考の内容に具体物の道具格が入り、疑問と範囲の助詞の読みと競合しています'
    from particle_frames import converted_suru_connection_frames
    for frame in converted_suru_connection_frames(text):
        start,end=frame['verb_start'],frame['end']
        row=('サ変の接続','機能語の同音名詞',start,end)
        spelling_rows.append(row if with_spans else row[:2])
        if reading_reasons_out is not None:
            reading_reasons_out[start,end]='動作名詞と接続助詞の間が動詞ではなく同音の名詞になっています'
    from particle_frames import converted_connective_nominal_frames
    for frame in converted_connective_nominal_frames(text):
        start,end=frame['start'],frame['end']
        row=('品詞文法','実動詞の基本形と接続助詞の同音名詞',start,end)
        spelling_rows.append(row if with_spans else row[:2])
        if reading_reasons_out is not None:
            reading_reasons_out[start,end]='名詞の結合根拠がなく、直前の動詞に接続助詞の読みが続いています'
    from particle_frames import broken_accusative_adverb_frames
    for frame in broken_accusative_adverb_frames(text):
        start,end=frame['start'],frame['end']
        row=('品詞文法','物の目的語に動作がない',start,end)
        spelling_rows.append(row if with_spans else row[:2])
        if reading_reasons_out is not None:
            reading_reasons_out[start,end]='物の目的語の後が助詞・副詞だけで、帰る動作へ直接つながっています'
    from particle_frames import unlinked_past_predicate_frames
    for frame in unlinked_past_predicate_frames(text):
        start,end=frame['start'],frame['end']
        row=('品詞文法','過去形と終止述語の直結',start,end)
        spelling_rows.append(row if with_spans else row[:2])
        if reading_reasons_out is not None:
            reading_reasons_out[start,end]='過去形で終わった動作の後に、名詞や接続なしで別の終止述語が続きます'
    from particle_frames import broken_nominal_te_frames
    for frame in broken_nominal_te_frames(text):
        start,end=frame['start'],frame['end']
        row=('品詞文法','目的語の後の名詞に接続のてが直結',start,end)
        spelling_rows.append(row if with_spans else row[:2])
        if reading_reasons_out is not None:
            reading_reasons_out[start,end]='目的語に続くかなが名詞として分割され、て形の動詞を作れていません'
    from particle_frames import unheaded_nominalizer_frames
    for frame in unheaded_nominalizer_frames(text):
        start,end=frame['start'],frame['end']
        row=('名詞化の接続','節のない非自立名詞',start,end)
        spelling_rows.append(row if with_spans else row[:2])
        if reading_reasons_out is not None:reading_reasons_out[start,end]=frame['reason']
    from particle_frames import nominalized_existential_case_frames
    for frame in nominalized_existential_case_frames(text):
        start,end=frame['start'],frame['end']
        row=('名詞化の接続','存在述語の格',start,end)
        spelling_rows.append(row if with_spans else row[:2])
        if reading_reasons_out is not None:
            reading_reasons_out[start,end]='名詞化した節と存在述語の間に格を表す助詞がありません'
    if reading_reasons_out is not None:
        for f in spelling:reading_reasons_out[f.change_start,f.change_start+1]=f.reason
    if complete_line:
        from pos_grammar import _completed_kana_attachment_spans
        for start,end in _completed_kana_attachment_spans(text):
            row=('完成節の接続','未完ではない助詞・連体接続',start,end)
            spelling_rows.append(row if with_spans else row[:2])
            if reading_reasons_out is not None:
                reading_reasons_out[start,end]='完成した欄で連体形に受ける名詞がない、または副助詞の後の格接続が崩れています'
    if complete_line:
        from pos_grammar import _completed_orphan_attachment_spans
        for start,end in _completed_orphan_attachment_spans(text):
            row=('完成節の接続','文頭の連体助詞と引用・補助動詞',start,end)
            spelling_rows.append(row if with_spans else row[:2])
            if reading_reasons_out is not None:
                reading_reasons_out[start,end]='完成した欄で文頭の連体助詞に係る名詞がなく、引用と補助動詞が続いています'
    if complete_line:
        from particle_frames import interrupted_particle_frames
        for frame in interrupted_particle_frames(text,dict_index):
            a,b=frame['case_start'],frame['end']
            row=(text[a:frame['extra']+1],frame['topic'])
            spelling_rows.append(row+(a,b) if with_spans else row)
            if reading_reasons_out is not None:
                reading_reasons_out[a,b]=frame.get('reason','助詞間の巻き込み（文脈判定）')
    if complete_line:
        from particle_frames import closed_question_frames
        for frame in closed_question_frames(text):
            a,b=frame['start'],frame['end'];row=(frame['aux'],frame['tail'])
            spelling_rows.append(row+(a,b) if with_spans else row)
            if reading_reasons_out is not None:reading_reasons_out[a,b]='疑問文末の丁寧語と名詞の接続'
    if complete_line:
        from particle_frames import adnominal_topic_frames
        for frame in adnominal_topic_frames(text):
            a,b=frame['start'],frame['end'];row=(text[a:b-len(frame['topic'])],frame['topic'])
            spelling_rows.append(row+(a,b) if with_spans else row)
            if reading_reasons_out is not None:reading_reasons_out[a,b]='連体形と係助詞の間に名詞がない'
    from morphology import source_yoon_spans
    for a,b in source_yoon_spans(text):
        row=(text[a:a+1],text[a+1:b])
        spelling_rows.append(row+(a,b) if with_spans else row)
        if reading_reasons_out is not None:reading_reasons_out[a,b]='かなの小書き接続'
    if _load() is None:
        return spelling_rows
    # 48-ZM: a complete native reading of this whole kana clause precedes
    # anomaly judgments about a competing accidental token boundary.
    from reading_segments import intact_native_reading,native_context_ranges
    # A proved whole reading returns only the source-specific spelling rows.
    # Its unused pair-protection ranges need no separate enumeration.
    if intact_native_reading(text):
        return spelling_rows
    source_ranges=None
    def source_range_contains(start,end):
        # Enumerate the same original protection ranges only when a proposed
        # anomaly needs them. Empty anomaly paths have no range to protect.
        nonlocal source_ranges
        if source_ranges is None:
            source_ranges=native_context_ranges(text)
            if preserve_unknown_source:
                from reading_segments import source_opaque_object_ranges
                source_ranges+=tuple((a,z) for a,cut,z in source_opaque_object_ranges(text))
        return any(lo<=start and end<=hi for lo,hi in source_ranges)
    from morphology import mixed_kana_syllable_ranges
    syllables=mixed_kana_syllable_ranges(text)
    source_adjunct_edges = None
    try:
        toks = list(tokenize_fn(text))
    except Exception:
        return []
    # 位置は**解析が言う始まり・終わり**（t[3], t[4]）を使う。表記を
    # 足し上げると、解析が落とす空白・記号のぶんだけずれて、画面の
    # 色が隣の字に付く（項目48-IR で実測: 行頭の空白で `素帰任` が
    # `す／素` に）。無いときだけ足し上げる。
    # **信用できない固有名詞は「読みの立たない語」として扱う**
    # （項目48-OR・2026-09-03）。**落とすのは `downgraded_tokens`
    # ただ1つ**——`_plain_noun` の `_NOUN_NG` から固有名詞を外すのでは
    # ない（外すと 48-NA が 高橋佑 を「名詞どうし」と見て黙る。
    # 判定の順を変えるのではなく、**信じてよい固有名詞かどうか**を
    # 1か所で決める）。
    source_tokens = list(toks)
    toks = downgraded_tokens(toks, store, dict_index)
    #: 対のループで**隣を見る**ために、並びをそのまま持っておく
    #: （項目48-OY'。カタカナの連なりの途中かどうか）
    _tok_list = list(toks)
    spans, pos = [], 0
    for t in toks:
        surf = t[0] or ''
        try:
            s0, e0 = int(t[3]), int(t[4])
            if not (0 <= s0 <= e0 <= len(text)):
                raise ValueError
        except Exception:
            s0, e0 = pos, pos + len(surf)
        spans.append((s0, e0, t))
        pos = e0
    kanji = lambda c: '一' <= c <= '鿿'
    out = list(spelling_rows)
    meaning_conflict_rows=set()
    if complete_line:
        for left,right,start,end in _source_object_predicate_spans(
                text,source_tokens,tokenize_fn,store,dict_index):
            out.append((left,right,start,end) if with_spans else (left,right))
            if reading_reasons_out is not None:
                reading_reasons_out[start,end]=f'「{left}」と「{right}」は続けて置けない'
    if complete_line:
        from semantic_roles import subject_only_predicate_spans
        for obj, predicate, start, end in subject_only_predicate_spans(text, source_tokens):
            if not in_reading_gloss(text, start):
                out.append((obj, predicate, start, end) if with_spans else (obj, predicate))
                if reading_reasons_out is not None:
                    reading_reasons_out[start,end] = f'「{predicate}」は主体の状態を述べる語で、「{obj}を」という目的語への接続が不自然です'
    if complete_line:
        from semantic_roles import conflicting_object_predicates,object_predicate_conflict_reason
        for obj,predicate,start,end in conflicting_object_predicates(text,source_tokens):
            if not in_reading_gloss(text,start) and not _purpose_verb_before(source_tokens,start):
                meaning_conflict_rows.add((obj,predicate,start,end))
                out.append((obj,predicate,start,end) if with_spans else (obj,predicate))
                if reading_reasons_out is not None:
                    reading_reasons_out[start,end]=object_predicate_conflict_reason(obj,predicate)
    # 48-ACA: known words can still have an incongruous ordinary meaning.
    # Keep the source evidence and span identical for marks and repairs.
    from semantic_roles import unadorned_action_conflicts
    for left,right,start,end in unadorned_action_conflicts(text,source_tokens):
        out.append((left,right,start,end) if with_spans else (left,right))
        if reading_reasons_out is not None:
            reading_reasons_out[start,end]='加工していない物を表す素と、手順・動作を表す名詞の接続が不自然です'
    from semantic_roles import conflicting_nominal_compounds
    for left,right,start,end in conflicting_nominal_compounds(text,source_tokens):
        out.append((left,right,start,end) if with_spans else (left,right))
        if reading_reasons_out is not None:
            reading_reasons_out[start,end] = f'「{left}」は表示の面を表し、「{right}」という社会・商売の発展を表す語との接続が不自然です'
    # 48-YL: 語中の付かない印は、候補が見つかる前に原文の構造から判定する。
    from mark_usage import unattached_positions
    for position in unattached_positions(text):
        start,end=position-1,position+1
        a,b=text[position-1],text[position]
        out.append((a,b,start,end) if with_spans else (a,b))
        if reading_reasons_out is not None:
            reading_reasons_out[start,end]='直前の文字に付かない濁点・半濁点が語の途中に残っています'
    from reading_likelihood import nominal_slot_spans
    for a,b,start,end in nominal_slot_spans(text,source_tokens):
        if not in_reading_gloss(text,start):
            out.append((a,b,start,end) if with_spans else (a,b))
            if reading_reasons_out is not None:
                reading_reasons_out[start,end] = '読みの並びと後続の「を」への接続から、語の区切りが不自然だと判定しました'
    for a,b,start,end in bare_katakana_modifier_spans(text,source_tokens):
        out.append((a,b,start,end) if with_spans else (a,b))
    if complete_line:
        for start,tail_start,end,reading in past_tail_kanji_spans(text,source_tokens):
            a,b=text[start:tail_start],text[tail_start:end]
            out.append((a,b,start,end) if with_spans else (a,b))
    for a,b,start,end in ranked_property_prefix_spans(text,toks,store):
        out.append((a,b,start,end) if with_spans else (a,b))
    for a,b in shortcut_case_spans(text, toks):
        out.append(('キー操作', '出（格助詞の位置）', a, b) if with_spans
                   else ('キー操作', '出（格助詞の位置）'))
    # 「の」の後ろが丁寧語か名詞句かは、切り出す前の文脈で決める。
    # 部分文字列の末尾を、元の行の終わりと取り違えない。
    if complete_line:
        for root_start, tail_start, end, body in renyou_no_polite_spans(text,toks,tokenize_fn):
            first=text[root_start:tail_start];last=text[tail_start:end]
            out.append((first,last,root_start,end) if with_spans else (first,last))
    # **副詞＋に の後ろに用言が1つも無い**（項目48-NR）。対ではなく
    # 3語ぶんの並びを見るので、下の対のループとは別に置く。
    for i in range(1, len(spans) - 1):
        if adverb_ni_dangling(spans, i):
            _a = spans[i][2][0]
            _b = spans[i + 1][2][0]
            out.append((_a, _b, spans[i][0], spans[i + 1][1])
                       if with_spans else (_a, _b))
    # **活用形の接続が合わない**（項目48-NT）。品詞の対だけでは
    # 見きれないので、対のループとは別に置く。
    for i in range(len(spans) - 1):
        a_s, a_e, a = spans[i]
        b_s, b_e, b = spans[i + 1]
        if a_e != b_s:
            continue
        if any(lo<a_e<hi for lo,hi in syllables):
            continue
        # **読みの注記の中では見ない**（項目48-NW）。括弧の中の
        # かなは書きたくて書いたもので、解析はほぼ必ず壊れる。
        if in_reading_gloss(text, a_s):
            continue
        _prev = spans[i - 1][2] if i > 0 else None
        # 48-AAV: a kana common-noun reading may also be a verb stem.
        # Reuse its actual nominal-case proof before judging that competing
        # inflection. This applies within mixed-script sentences as well as
        # the whole-kana clause checked above; other anomaly ranges remain.
        if b[1].startswith(('助詞:格助詞:一般','助詞:係助詞','助詞:連体化')):
            from reading_segments import native_nominal_reading_context
            if native_nominal_reading_context(text,a_s,b_e,lambda _:source_tokens):
                continue
        if (infl_mismatch(a, b, _prev) or suffix_then_yougen(spans, i)
                or native_final_particle_inside_link(a,b,
                    spans[i+2][2] if i+2<len(spans) else None,_prev,text=text,parts=toks)
                or noun_past_aux_mismatch(a, b, text, dict_index)
                or polite_aux_mismatch(a, b, source_tokens[:i])
                or excess_aux_mismatch(a,b)
                or repeated_polite_aux_mismatch(_prev, a, b)
                or past_auxiliary_mismatch(a,b)
                or source_past_attachment_mismatch(text,tuple(a),tuple(b))
                or closed_nominal_volitional_mismatch(text,a,b,allow_line_end=complete_line)
                or mai_aux_mismatch(a,b)
                or negative_source_mismatch(a,b)
                or completed_tsu_source_mismatch(a,b,_prev,
                    spans[i+2][2] if i+2<len(spans) else None)
                or noncontinuative_independent_verb_mismatch(a,b)
                or causative_aux_mismatch(a, b)
                or passive_aux_mismatch(a, b)
                or orphan_sokuon_mismatch(a, b, _prev)
                or orphan_case_leading_mismatch(a, b, _prev)
                or auxiliary_te_mismatch(a, b)
                or desiderative_source_mismatch(text, a, b)
                or contracted_aux_mismatch(a, b)):
            _one = (a[0], b[0], a_s, b_e) if with_spans else (a[0], b[0])
            # **同じ対を二重に出さない**（項目48-NY）。語の対の表
            # （`_PAIR`）と構造の判定が同じ所を指すことがある
            # ——`号|し` は両方が言う。印は1つでよい。
            if _one not in out and not source_range_contains(a_s,b_e):
                out.append(_one)
    for i in range(len(spans) - 1):
        a_s, a_e, a = spans[i]
        b_s, b_e, b = spans[i + 1]
        if a_e != b_s:
            continue
        if any(lo<a_e<hi for lo,hi in syllables):
            continue
        a_sf, b_sf = a[0] or '', b[0] or ''
        ap, bp = a[1] or '', b[1] or ''
        # **助詞の「ん」に、漢字始まりの名詞が直付き**は異様
        # （項目48-KW・2026-08-29。うにさんの一覧 `平ん仮名`）。
        # 解析は ん を話し言葉の の（おれんち）と読むが、その形で
        # 漢字の名詞に続くのは「ん家（んち）」だけ。撥音 ん は
        # 語の途中の音であって、名詞と名詞の間には立てない。
        if (a_sf == 'ん' and ap.startswith('助詞')
                and bp.startswith('名詞')
                and b_sf and kanji(b_sf[0]) and b_sf[0] != '家'):
            if not source_range_contains(a_s,b_e):
                out.append((a_sf, b_sf, a_s, b_e) if with_spans
                           else (a_sf, b_sf))
            continue
        # **行頭の1字助詞に、漢字始まりの名詞が直付き**は異様
        # （項目48-KX・2026-08-29。うにさんの一覧 `も水戸に戻ります`
        # 〔もとにもどります〕・`に有力ミス`〔にゅうりょくみす〕）。
        # 係助詞・格助詞は**前の句が要る**——うにさんの文法
        # 「文の頭だから接続詞。文の間だから助詞」の裏返しで、
        # 文の頭に裸の助詞は立てない。**本当の行頭だけ**を見る
        # （読点や閉じ括弧のあとの助詞は、その前の句を受ける正しい形。
        # 実測: 「」を付与・（〜）に単語 まで見ると実機メモで36行が
        # 誤爆した。行頭だけなら立つのは的の4行だけ・誤爆0）。
        from literal_examples import masked_case_head_bound
        if (len(a_sf) == 1 and a_sf in _HEAD_PARTICLES
                and ap.startswith('助詞')
                and bp.startswith('名詞')
                and b_sf and kanji(b_sf[0])
                and not text[:a_s].strip(' \t　・')
                and not masked_case_head_bound(text,a_s,a_e,b_e)):
            if not source_range_contains(a_s,b_e):
                out.append((a_sf, b_sf, a_s, b_e) if with_spans
                           else (a_sf, b_sf))
            continue
        # **「を」の直後の助詞**は異様（項目48-KY・2026-08-29。
        # うにさんの指定「助詞が連続していたり」。を に続けてよい
        # 助詞は をも・をば だけ（閉じた類）。実機メモの実測:
        # 立つのは `判断をとくい`・`再起動をなどを` の誤りだけで、
        # 正しい助詞連続（ても・での・には・てから…）は
        # を を含まないので無傷）。
        if object_particle_mismatch(a_sf, ap, b_sf, bp):
            if not source_range_contains(a_s,b_e):
                out.append((a_sf, b_sf, a_s, b_e) if with_spans
                           else (a_sf, b_sf))
            continue
        # === 項目48-KZ: 品詞対の規則の束（2026-08-29・うにさんの指定を
        # 実機メモ1,494行＋中立文8,400文で測って締めた形。的の見本は
        # tools_local/cases/cases_pos_rules_20260829.tsv）================
        _kz = False
        # (A) **イ形容詞の言い切りに「だ」は付かない**（赤いだ）。
        #     です は付く——丁寧形（よいです が実機に20か所超・実測）
        if (ap.startswith('形容詞') and a_sf.endswith('い')
                and bp.startswith('助動詞') and b_sf == 'だ'):
            _kz = True
        # (C) **感動詞に付けないのは「格助詞」だけ**（はい**を**・
        #     ありがとう**に**）。括弧ごしは位置が切れるのでここへ来ない。
        #
        #     **2026-09-03 に絞った**（項目48-OW）。「助詞は付かない」と
        #     一律に書いていたので、**接続助詞まで止めていた**——
        #     `すみません**が**…`（janome は接続助詞と読む・実測）・
        #     `ごめん**けど**` は正しい日本語。
        #     置けないのは**格を示す助詞**（感動詞は文の成分にならない）で、
        #     接続助詞・終助詞・係助詞は置ける
        #     （すみませんが・はい**は**？・いや**ね**）
        elif ap.startswith('感動詞') and '格助詞' in bp:
            # 48-YR: 引用のと・というは発話そのものを受ける。
            # 旧規則の「格」は名詞の項の話であり、引用とは別。
            from pos_grammar import is_quotative_particle
            _kz = not is_quotative_particle(b_sf,bp)
        # (D) **格助詞は連続しない**（をに・がを）。から・へ だけは
        #     2つ目を取れる（ここ**からが**本番・駅**へと**向かう）。
        #     **並立助詞の と は数えない**（項目48-RZ・2026-09-06 に
        #     一度足して**測って外した**——解析が と を並立助詞と読むのは
        #     まさに `AとBとが`・`〜とのことですが` の並立・引用の形で、
        #     実機メモの正しい5行に紫が立った。`もみとにもどります` の
        #     ①は、かな連続の側の `pos_grammar`（K/Bk・行頭の裸の助詞）が
        #     立てる）
        elif case_particle_mismatch(a_sf,ap,b_sf,bp) and not (
                # 格助詞＋で＋も は 副助詞 でも（誰とでも・友達とでも・駅からでも）。解析が で と も に切るだけ。
                # CN_CASE_DEMO=0 で前のまま（2026-11-07 例文 Tatoeba の正しい文）
                b_sf == 'で' and i + 2 < len(spans) and spans[i + 2][0] == b_e
                and (spans[i + 2][2][0] or '') == 'も'
                and __import__('os').environ.get('CN_CASE_DEMO') != '0') and not (
                # 比べる より は格助詞の後ろにも付く（車でよりも・駅からより・彼により）。2026-11-28 補正担当・例文の
                # 正しい文。CN_CASE_YORI=0 で前のまま
                b_sf == 'より' and a_sf in ('で', 'に', 'と', 'から', 'へ')
                and __import__('os').environ.get('CN_CASE_YORI') != '0'):
            _kz = True
        # (H) **並立の や は次の名詞を要る**（犬やも・内容やが）。
        #     や の直後に係助詞・格助詞が来る形は並べる相手が無い
        #     （2026-10-30・補正担当）
        elif (a_sf == 'や' and ap.startswith('助詞:並立助詞')
              and b_sf in ('も', 'は', 'が', 'を', 'に')
              and bp.startswith(('助詞:係助詞', '助詞:格助詞'))):
            _kz = True
        # (H2) 助動詞の語幹の よう（〜のよう・このよう）は に・な・だ・で
        #     を要る。直後に係助詞・並立助詞は来ない（雨のようも）。
        #     接尾の そう（できそうもない）・知りようもない の よう は
        #     品詞が違うのでここへ来ない（2026-10-30・補正担当）
        elif (a_sf == 'よう' and ap.startswith('名詞:非自立:助動詞語幹')
              and bp.startswith(('助詞:係助詞', '助詞:並立助詞'))):
            _kz = True
        # (E) **名詞の読みを持たない接続詞に格助詞は付かない**
        #     （しかしを）。それゆえ・そのうえ・だから は名詞や
        #     言い回しに化けるので、閉じた名簿だけ
        elif (ap.startswith('接続詞') and '格助詞' in bp
                and a_sf in ('しかし', 'そして', 'つまり', 'ただし',
                             'なお', 'または', 'および', 'ちなみに')):
            _kz = True
        # (F) **同一の助動詞は2度続かない**（強調ぬぬ・実機の的）。
        #     ますます は副詞の1語なのでここへ来ない
        elif (ap.startswith('助動詞') and bp.startswith('助動詞')
                and a_sf == b_sf):
            _kz = True
        # (R2) **連体詞に助詞は付かない**（そのが）。ある だけは
        #      慣用（あるがまま）で除く
        elif (ap.startswith('連体詞') and bp.startswith('助詞')
                and a_sf != 'ある'
                # **この／その／あの／どの＋くらい・ぐらい・ほど** は程度の言い方
                # （項目48-TE・2026-09-06。`どのくらい日持ちしますか` に紫）
                and not (a_sf in ('この', 'その', 'あの', 'どの')
                         and b_sf in ('くらい', 'ぐらい', 'ほど'))):
            _kz = True
        # (S2) **イ形容詞の語幹だけ（送り仮名なし）に「て」が直付き**は
        #      異様（うにさんの案「文節最後の文字を隣接キーと疑ったら
        #      イ形容詞として自然に繋がったり」の①。`重て` ＝ 重い の
        #      い（Eキー）を て（Wキー・隣）と打った形。正しくは
        #      重い／重くて。動詞の て形（書いて・取って）は品詞が
        #      違うのでここへ来ない）
        if (ap.startswith('形容詞') and a_sf
                and all(kanji(c) for c in a_sf)
                and b_sf == 'て' and '接続助詞' in bp):
            _kz = True
        # (G) 接尾の連続を、その付加先・既知語・自由に付く類で確かめる。
        # 48-YS: 旧説明の「接尾に接尾は付かない」は誤り。
        # 形容詞＋句＋内のように、接尾で作った名詞へ位置名が付く。
        # 既にcan_joinが使う_POSITION_KANJIをここでも共有する。
        # 簡易流力のように、この根拠を持たない並びの判定は維持する。
        #
        #     実機メモ2,144行で「名詞:接尾 が2つ続く」組は **23種**あるが、
        #     **`名詞:接尾:一般` どうし**に絞ると **5種**に落ち、さらに
        #     **`a+b` が表の語でない**を足すと **2種**（`流力`＝的 と
        #     `語系`）だけになる（実測）。**閉じた表に書くのは `語系` 1語**。
        #     fpcheck の材料（1,500文）では 0件。
        #
        #     `流力` は**行の中でだけ**この形になる（塊単体で解析すると
        #     `流` が動詞になる）ので、測るときは必ず行で測ること。
        if ('名詞:接尾:一般' in ap and '名詞:接尾:一般' in bp
                and (a_sf, b_sf) not in _SUFFIX_PAIR_OK
                and b_sf not in _SUFFIX_TAIL_FREE       # 説明書付き（48-SN）
                and not (b_sf in _PLURAL_TAIL and __import__('os').environ.get('CN_PLURAL_TAIL') != '0')
                and b_sf not in _POSITION_KANJI         # 48-YS: 句内・書内等も既存の位置の類
                and (a_sf + b_sf) not in (_load() or ())
                and not _run_is_word(text, a_s, b_e)):
            _kz = True
        if _kz:
            if not source_range_contains(a_s,b_e):
                out.append((a_sf, b_sf, a_s, b_e) if with_spans
                           else (a_sf, b_sf))
            continue
        # (R3) **名詞＋終助詞1字＋名詞**（平ね仮名——48-KW の ん の
        #      一般化。両側とも漢字に接する形だけ。元気だね君 は
        #      前が助動詞なのでここへ来ない）
        if (ap.startswith('名詞') and a_sf and kanji(a_sf[-1])
                and len(b_sf) == 1 and b_sf in 'ねよわさぞぜ'
                and bp.startswith('助詞') and i + 2 < len(spans)):
            _n_s, _n_e, _nt = spans[i + 2]
            if (_n_s == b_e and (_nt[1] or '').startswith('名詞')
                    and _nt[0] and kanji(_nt[0][0])):
                if not source_range_contains(a_s,b_e):
                    out.append((a_sf + b_sf, _nt[0], a_s, _n_e) if with_spans
                               else (a_sf + b_sf, _nt[0]))
                continue
        # 助詞・助動詞・記号をはさむ形は「くっついて」いない
        if any(x in ap for x in ('助詞', '助動詞', '記号')):
            continue
        if any(x in bp for x in ('助詞', '助動詞', '記号')):
            continue
        # **辞書に無い断片が、漢字始まりの内容語に直付き**（項目48-JG・
        # 2026-08-25。うにさんの指定「異様であると認識しているのかが
        # 重要です。紫の表示がなければその判定が必要です」）。
        # `にゅ力ミス`（ゅ｜力）・`きょじえかく乱`（ょじえかく｜乱）・
        # `乳リュク`（乳｜リュク）・`背中セク` の型。相手が**漢字始まり**で
        # あることが誤爆の壁——擬音・かな崩し（ぴよピヨ・きゅいー）は
        # 相手がかな・カタカナ・長音なので立たない（2026-08-25 に
        # 実機メモ1,317行で測った。`tools_local/probe_odd_fragments.py`。
        # 誤爆は辞書に無いだけの一般語（アプリ 19件）で、それは
        # `general_words.py` の表が守る）。
        a_known = bool(a[5]) if len(a) > 5 else True
        b_known = bool(b[5]) if len(b) > 5 else True
        # **カタカナの連なりの途中で切れているトークンは、世の中の語
        # でも「1語を割った跡」**（項目48-OY'・2026-09-03）。
        # 48-OY で世の中の表を広げたら `ブル` も「在る語」になり、
        # `右田で**ブル|クリック**` の印が消えた。**カタカナの連なりは
        # ふつう1語**なので、途中で切れていること自体が跡になる。
        # `出力|ブレ`・`プレイ|動画`・`縦|シュー` は**連なりの端**
        # （相手が漢字）なので、ここには当たらない
        _a_split = _kata_run_continues(_tok_list, i)
        _b_split = _kata_run_continues(_tok_list, i + 1)
        _frag_hit = False
        for _fk, _other, _op, _o_known in (
                (None if ap == "副詞:擬音文脈" else _is_unknown_fragment(a_sf, a_known, dict_index, _a_split),
                 b_sf, bp, b_known),
                (None if bp == "副詞:擬音文脈" else _is_unknown_fragment(b_sf, b_known, dict_index, _b_split),
                 a_sf, ap, a_known)):
            if not _fk:
                continue
            if not _o_known:
                continue        # 相手は**辞書に載っている語**であること。
                                # janome の無い環境の簡易分割は全トークンが
                                # 「読み立たず」になるので、これが無いと
                                # 普通のかなにまで印が立つ（tests_mock で踏んだ）
            if not (_other and (kanji(_other[0])
                                or _katakana_word_known(_other,
                                                        dict_index))):
                continue        # 相手は漢字始まり（擬音・かな崩しの壁）
                                # **または、世の中のカタカナ語**
                                # （項目48-OR・2026-09-03）。この壁は
                                # 擬音・かな崩し（ぴよピヨ・きゅいー）を
                                # 止めるためのもので、**相手が表に在る
                                # カタカナ語なら崩れではなく内容語**
                                # ——漢字始まりの語と同じ資格。
                                # `ブル｜クリック` が立つのはこの枝
            if not (_op.startswith('名詞') or _op.startswith('動詞')):
                continue
            if _op.startswith('動詞') and _fk == 'カタカナ断片':
                continue        # 付けるオンオフ の形は見ない（実測）
            _frag_hit = True
            break
        # **小書きで終わる かなの断片に、未知のカタカナ断片が直付き**
        # （項目48-KS・2026-08-29。`にゅカミス` の型——にゅ｜カミス は
        # **両方とも**辞書に無いので、上の「相手は辞書に載っている語」の
        # 条件では拾えなかった。小書きで終わって切れる音（にゅ・きょ）は
        # 語の頭が千切れた印であって、擬音・かな崩し（ぴよピヨ）は
        # 小書きで終わらないので立たない）。
        if not _frag_hit:
            _a_fk = _is_unknown_fragment(a_sf, a_known, dict_index)
            _b_fk = _is_unknown_fragment(b_sf, b_known, dict_index)
            if (_a_fk and a_sf and a_sf[-1] in _SMALL_KANA
                    and _b_fk == 'カタカナ断片'):
                _frag_hit = True
        if _frag_hit:
            # The same whole-word evidence used before reconstruction also
            # owns internal parser fragments when producing anomaly marks.
            from corrector import _kata_run_is_word
            if _kata_run_is_word(text,a_s,b_e):
                continue
            # A proved source adjunct ends before this content word. A best
            # tokenization's unknown tail is not a word directly joined to it.
            if source_adjunct_edges is None:
                from reading_segments import (native_adverbial_reading_cuts,
                    _native_source_clauses,source_honorific_name_ranges)
                source_adjunct_edges = {start + cut
                    for start, clause in _native_source_clauses(text)
                    for cut in native_adverbial_reading_cuts(clause)}
                source_adjunct_edges.update(end for start,end in
                    source_honorific_name_ranges(text,case_only=True))
            if b_s in source_adjunct_edges:
                continue
        # 3字以上の片仮名の語（辞書に無い名前・言葉の名: カンナダ・マケイン）＋漢字の接尾（語・氏・人）は、名前に
        # 接尾を付けたふつうの形（2026-11-28 補正担当・例文の正しい文）。CN_KATA_NAME_SUFFIX=0 で前のまま
        if (_frag_hit and len(a_sf) >= 3 and all('ァ' <= c <= 'ヺ' or c == 'ー' for c in a_sf)
                and a_sf[0] not in 'ァィゥェォッャュョヮーヶヵ' and b_sf and all(kanji(c) for c in b_sf)
                and '接尾' in bp and b_sf in _KATA_NAME_SUFFIX and os.environ.get('CN_KATA_NAME_SUFFIX') != '0'):
            continue
        if _frag_hit and _fragment_has_parallel_noun_context(text, a_s, b_e, tokenize_fn):
            # 未知の漢字名詞について、未知断片/未知の名詞結合を重ねて異様としない。
            # 活用・助詞接続の規則はこの分岐より前で検査済み。
            continue
        if _frag_hit:
            if not source_range_contains(a_s,b_e):
                out.append((a_sf, b_sf, a_s, b_e) if with_spans
                           else (a_sf, b_sf))
            continue
        # **漢字の名詞＋「し／する」の直付き**は異様（項目48-IX・2026-08-23・
        # うにさんの指定「`田部井号して` が異様と判定できれば」）。
        # 動作名詞の解釈が無いままの「Nする」を検出する。辞書の一般名詞でも
        # 口語の動作用法はあるため、morphologyの文脈判定を先に反映する。
        # 旧説明の「誤字しては動作でない」は不適切（48-XSで訂正）。
        # **文法の類で除くもの**: 形容動詞語幹（`安定して`）、`〜化`
        # （化 がサ変を作る・`無効化して`）、`お／ご＋連用形＋する`
        # （敬語・`お渡しする`）、副詞にもなる語、数詞。カタカナ語は
        # 見ない（IPAdic は `ドラッグ` `クリック` を一般名詞と言うが
        # 外来語は自由にサ変化する。実機メモで 66 行が正しい文だった）。
        prev_sf = spans[i - 1][2][0] if i > 0 else ''
        # **1字の漢字の動詞に「し」が直付き**は異様（項目48-KX・
        # 2026-08-29。うにさんの一覧 `設計の見して`＝せっけいのみして）。
        # 連用形1字＋する は現代語に無い（`見し` は古語で、表には
        # 在るが**現代のメモに出たら打ち間違い**）。門は2つ:
        # **前に漢字が付くなら見ない**（`自走して` が 自|走|し と割れて
        # 誤爆した・実測）・**次の字まで含めて語になるなら見ない**
        # （`来し方`）。
        if (ap.startswith('動詞') and len(a_sf) == 1 and kanji(a_sf)
                and b_sf == 'し' and bp.startswith('動詞')
                and not (prev_sf and kanji(prev_sf[-1])
                         and i > 0 and spans[i - 1][1] == a_s)
                and text[a_s:b_e + 1] not in (_WORDS or ())
                and text[a_s:b_e + 2] not in (_WORDS or ())
                # 話し言葉の「見して」（＝見せて）: 後ろが て で、前が の（名詞の後ろに動詞が来ない形）で
                # なければ見ない（2026-12-06 うに: 設計を見して・単独の見して は自然、設計の見して は意味が
                # 通らない）。CN_KX_TE_SPOKEN=0 で前のまま
                and not (os.environ.get('CN_KX_TE_SPOKEN') != '0'
                         and text[b_e:b_e + 1] == 'て' and prev_sf != 'の')):
            if not source_range_contains(a_s,b_e):
                out.append((a_sf, b_sf, a_s, b_e) if with_spans
                           else (a_sf, b_sf))
            continue
        # (B) **動詞の言い切り（ウ段）に動詞は直接つながらない**
        # （項目48-KZ・うにさんの指定「動詞が連続しているときは、
        # 複合動詞の形になっているか見る」）。複合動詞は**連用形**から
        # 作る（読み始める）ので、ウ段のままの直付き（戻すすると・
        # ゆすかりた）は異様。**同じ語の繰り返し**（やるやる）は
        # 話し言葉なので見ない。
        if (ap == '動詞:自立' and a_sf and a_sf[-1] in _U_DAN_KZ
                and bp == '動詞:自立' and a_sf != b_sf
                and not (b_sf in _FORMAL_NOUN_KANA and __import__('os').environ.get('CN_KZ_FORMAL_NOUN') != '0')
                and not (b_sf in _FORMAL_NOUN_KANJI and __import__('os').environ.get('CN_KZ_FORMAL_NOUN_KANJI') != '0')
                and not _renyou_compound_head(text, spans, i + 1)):
            if not source_range_contains(a_s,b_e):
                out.append((a_sf, b_sf, a_s, b_e) if with_spans
                           else (a_sf, b_sf))
            continue
        if (a_sf and all(kanji(c) for c in a_sf)
                and ap.startswith('名詞')
                and not any(x in ap for x in ('サ変', '形容動詞', '副詞可能',
                                              '数', '非自立'))
                and not a_sf.endswith('化')
                # 代名詞＋する（何してるの・何してんの）は を の省いた話し言葉の形（2026-11-05 縮まった形の洗い出しで、
                # 何してるの が 為してるの に直っていた）。CN_ODD_PRONOUN_SURU=0 で前のまま
                and not ('代名詞' in ap and os.environ.get('CN_ODD_PRONOUN_SURU') != '0')
                and bp.startswith('動詞')
                and b_sf in _SURU_FORMS
                # 音読みの漢字を重ねた漢語（起票・検品）は、辞書がサ変と付けていなくても「する」が付く語の形
                # （動作の漢語の多くは辞書の穴）。迷う所なので、和語の名詞（花し）と1字の語（号し）だけ見る
                and not _kango_compound(a_sf, a[2] or '')
                and prev_sf not in ('お', 'ご')
                # **接頭詞が直前に付いているなら、接頭詞＋この字が1語**
                # （項目48-SN・2026-09-06。同梱し・再送し・未着し）。
                # 解析は `同梱` を 同(接頭詞)|梱 と切るので、`梱し` が
                # 名詞1字＋する に見えていた（うにさんの実機・紫）
                and not (i > 0 and spans[i - 1][1] == a_s
                         and '接頭' in (spans[i - 1][2][1] or ''))
                # 送り仮名まで含めて表の語（`見做|し`＝見做す）なら語の
                # 中の切れ目。`号し` だけが表に在っても `田部井号し` は
                # 無いので、漢字の連続ごと見る（48-IP と同じ `_run_is_word`）
                and not _run_is_word(text, a_s, b_e)):
            if not source_range_contains(a_s,b_e):
                out.append((a_sf, b_sf, a_s, b_e) if with_spans else (a_sf, b_sf))
            continue
        # **ナ形容詞の語幹＋用言は、下の2枚の壁に当たって
        # `can_join` まで届いていなかった**（項目48-NM'・2026-09-01）:
        #     「右は漢字始まり」  → `アクティブ|なっ` が落ちる
        #     「左が漢字終わりで右が名詞」 → `静か|歩く` が落ちる
        # **うにさんの的が2つとも印になっていなかった**（実測）。
        # 48-NM の注記の「実機メモでは増減0」は、判定が無いのでは
        # なく**判定まで道が通っていなかった**からだった。
        # **判定は `can_join` に置いたまま**（同じ判定を2度書かない・
        # 項目48-GN）、この形だけ先に聞きに行く。
        if naadj_stem_bare(a_sf, ap, b_sf, bp):
            if not _run_is_word(text, a_s, b_e):
                if not source_range_contains(a_s,b_e):
                    out.append((a_sf, b_sf, a_s, b_e) if with_spans
                               else (a_sf, b_sf))
            continue
        # 右は漢字始まりであること（かなへ続く形は送り仮名・活用で
        # 別の話・項目48-HN）。
        if not (a_sf and b_sf and kanji(b_sf[0])):
            continue
        if kanji(a_sf[-1]):
            # **前が、辞書に載っている姓なら意見しない**（項目48-JL・
            # うにさんの指定「**苗字を登録することで、続く後ろを名前と
            # 保護するべき**」）。名は1字でも2字でも辞書に無くて当然
            # （高橋佑・高橋ゆうた）。**読みが立っていること**（known）が
            # 条件——janome は未知語も固有名詞と推測する（48-JG で踏んだ）。
            # `奥悠久子帝` は姓が居ない（奥=固有名詞:一般・悠/久子=名）
            # ので印が立ち続ける。
            if '姓' in ap and a_known:
                continue
            # **両側とも、辞書に載っている固有名詞なら意見しない**
            # （項目48-JG・姓＋名の形）。`高橋佑`＝高橋（姓）＋佑（名）は
            # 表に無くて当然。ここを見ないと設計27 が名を読み替える
            # （高橋佑 → 高橋よう／高橋優雅・うにさんの「補正の誤検知」）。
            # 条件は2つとも要る:
            #   ・**読みが立っていること**（known）——janome は未知語も
            #     固有名詞と推測するので、品詞だけでは `子帝` まで黙る
            #   ・**両側**であること——`奥悠久子帝` は 久子（固有）＋帝
            #     （一般）の境で印が立ち続ける（片側だけで黙らせると
            #     本物の異様まで消えた。2026-08-25 に両方踏んだ）
            if '固有名詞' in ap and a_known \
                    and '固有名詞' in bp and b_known:
                continue
            # **漢字が境目で隣り合っている形**（元からの道・48-HN）。
            # **A の読みも渡す**（項目48-OV。1字の名詞が訓読みかを見る）
            if skip_join:
                continue                    # 見たことのない並びは見ない（48-SM）
            if can_join(a_sf, ap, b_sf, bp,
                        _hira(a[2] if len(a) > 2 else '')) is not False:
                continue
            # 解析が普通の名詞を固有名詞（毎日→新聞社の名）と読んだときは、辞書に在る普通の名詞の品詞でも確かめる
            # （2026-10-30・毎日|日記 に紫）
            if '固有名詞' in ap and any(
                    can_join(a_sf, alt, b_sf, bp, _hira(a[2] if len(a) > 2 else '')) is not False
                    for alt in _common_noun_pos(a_sf)):
                continue
            # 48-CJ: 解析が表の語を接頭詞＋1字に割った形（同|梱・全|件）は、
            # つないだ語のまま後ろとの並びを見る（同梱語彙・全件一括）。
            if i > 0 and spans[i - 1][1] == a_s:
                _pre = spans[i - 1][2]
                _joined = (_pre[0] or '') + a_sf
                if ((_pre[1] or '').startswith('接頭') and _joined in (_load() or ())
                        and can_join(_joined, '名詞:一般', b_sf, bp) is not False):
                    continue
        else:
            # **動詞の連用形＋名詞**（項目48-JC・2026-08-25。うにさんの指定
            # 「`買い脊柱` が異様という判定が要ります。異様ならさらに
            # 次の変換候補を追ってもらいます」・2026-08-24）。
            # `閉じる機能` と `買い脊柱` は品詞の組が同じなので品詞では
            # 割れない。分ける鍵は**活用形**——連用形は**い段**で終わる
            # （買い・取り・押し）、連体形は**う段**（閉じる・使う）。
            # 右だけ漢字始まりを要求すると実機メモ1,306行で**126行**が
            # 立つ（`正しい単語` `既に前`＝連体修飾と副詞。日本語の背骨）
            # ので、**A が動詞・B が名詞・A の尾がい段・A の頭が漢字**の
            # ときだけ見る → 誤爆は `伸ばし棒`（話し言葉の複合）の1行
            # （`tools_local/probe_odd_renyou.py`・2026-08-24 に測った）。
            if not bp.startswith('名詞'):
                continue                    # 動詞なら複合動詞（起き続け）
            # **後ろが副詞にもなれる語なら、複合語ではなく修飾**
            # （項目48-MR・2026-08-31。うにさんの画面の誤検知
            # `通常の文と異なり**全て**ひらがなであり、`——`全て` は
            # 述語を修飾していて、`異なり全て` という複合語ではない）。
            # `can_join` の (6'')「後ろが副詞にもなれる語＝何にでも
            # 付く」と**同じ判定**。48-JC の枝は `can_join` を通らない
            # ので、ここにも掛ける（学び22——片方だけに置くと、
            # そちらを迂回して素通りする）。
            if _adverbial(bp):
                continue
            if a_sf[-1] not in _RENYOU_TAIL:
                continue                    # 連体形（う段）は見ない
            if not kanji(a_sf[0]):
                continue
            # 48-CI: 名詞＋動詞の連用形（色付き・手書き・下書き）は
            # 既に名詞化した複合語で、名詞の前に立つ（色付き下線）。
            # 後ろが送り仮名で終わる連用形名詞（押し|忘れ・書き|込み）は
            # 複合動詞の名詞化。どちらも的（買い|脊柱）の形ではない。
            if (sum(1 for c in a_sf if kanji(c)) >= 2
                    or not kanji(b_sf[-1])):
                continue
            if ap.startswith('動詞'):
                # **後ろが1字の名詞なら見ない**（項目48-NC・2026-08-31）。
                # 連用形＋1字の名詞は、日本語でいちばん作りやすい
                # 複合名詞（伸ばし**棒**・押し**ピン**・引き**戸**・
                # 巻き**尺**・差し**歯**・貼り**紙**）。48-JC を入れた
                # ときの記録に「**誤爆は `伸ばし棒` の1行**」とある——
                # **その形が、後ろ1字**だった。的の `買い脊柱` は
                # 後ろが2字なので残る。
                #
                # **`can_join` にも聞く形（48-KF の枝と同じ門）は、
                # 測って落とした。** 紫の誤検知は2つ消える
                # （`繰り返し文字`・`繰り返し傾向`）が、育ちの
                # readcheck で**化けが1つ増えた**（157 → 158）。
                # 上の1字の門だけなら **直った +2・化け 据え置き**。
                if len(b_sf) == 1:
                    # The same original nominal slot already protects this
                    # head from verb rewrites. If its actual noun POS also
                    # exists, share the existing noun-join judgment here.
                    if skip_join or not _native_nominal_prefix_join_mismatch(text,a,b):
                        continue
                # **連用形＋動作性名詞は複合の型**（項目48-SN・2026-09-06。
                # 飛び散り防止・立ち入り禁止・吹き出し防止・書き込み禁止・
                # 取り扱い注意）。うにさんの実機で `飛び散り防止 →
                # 飛び入り防止` と化けた
                if 'サ変接続' in bp:
                    continue
            elif ap.startswith('名詞') and len(a_sf) >= 2:
                if skip_join:
                    continue                # 見たことのない並びは見ない（48-SM）
                # **動詞の名詞化が前に立つ形**（項目48-KF・2026-08-27）。
                # うにさんの正解メモ `引き月資料` ＝ **`引き継ぎ資料` の
                # タイプミス**（ひきつぎ を ひきつき と打った＝濁点の脱け）。
                # 解析は `引き` を **`名詞:一般`** と言う（`引き受け` の
                # ような名詞が辞書に在るため）ので、48-JC の枝
                # （`動詞` だけ）では落ちていた。**材料は在ったのに
                # 道が無かった**——`can_join('引き','名詞:一般','月',
                # '名詞:一般')` は元から **False** と言っている。
                #
                # **門は can_join そのもの。** 実機メモ全タブで測ると
                # （`tools_local/diag_stem_run.py`・2026-08-27）:
                #     can_join を要求しない形   12組（読み込み中・打ち補正・
                #                               押し間違い・付き入力…全部正しい）
                #     can_join が False だけ    **1組＝的そのものだけ・誤爆0**
                # 育ち・初期とも同じ数字。**動詞の枝と違って直に立てない**
                # のは、名詞のほうが正しい複合語をずっと多く作るため。
                if can_join(a_sf, ap, b_sf, bp) is not False:
                    continue
            else:
                continue                    # 形容詞・副詞・連体詞は見ない
        if ((not a_known or not b_known) and ap.startswith('名詞') and bp.startswith('名詞')
                and _fragment_has_parallel_noun_context(text, a_s, b_e, tokenize_fn)):
            continue
        # **塊まるごとが表の語なら、その中の並びは異様ではない**
        # （項目48-IP）。解析は `同音異義語` を `同音|異義|語` と
        # 割るので (同音, 異義) の対だけを見ると表に無いが、
        # 塊 `同音異義語` そのものは表に在る。送り仮名まで含めて
        # 語になる形（`見做|す`）も同じ。見るのは漢字の連続と、
        # その直後のかな2字まで。
        if _run_is_word(text, a_s, b_e):
            continue
        if not source_range_contains(a_s,b_e):
            out.append((a_sf, b_sf, a_s, b_e) if with_spans else (a_sf, b_sf))
    if complete_line:
        # Reuse the original noun/copula boundary when an unknown best-parse
        # token swallowed the next clause. That boundary supplies no anomaly;
        # the same native connection checks judge the unchanged remainder.
        # Each recursive scope is strictly shorter and retains its punctuation.
        from reading_segments import native_nominal_connective_boundaries
        for edge in native_nominal_connective_boundaries(text):
            reasons={} if reading_reasons_out is not None else None
            for left,right,start,end in is_odd_run(text[edge:],tokenize_fn,with_spans=True,
                    store=store,dict_index=dict_index,skip_join=skip_join,
                    complete_line=True,reading_reasons_out=reasons,
                    preserve_unknown_source=preserve_unknown_source):
                row=(left,right,start+edge,end+edge) if with_spans else (left,right)
                if row not in out:out.append(row)
            if reasons is not None:
                reading_reasons_out.update({(a+edge,b+edge):why for (a,b),why in reasons.items()})
    # **位置の順にそろえて返す**（項目48-NT・2026-09-01）。
    # `odd_spans` は「印は位置順に来る」前提で隣り合う印を繋いでいる:
    #
    #     if spans and s <= spans[-1][1]: spans[-1] = ...（繋ぐ）
    #
    # 上のループ（対で見る道）と、別に置いた道（活用形・副詞＋に）を
    # 足したので**順序が崩れ**、うしろの印が前の印を飲み込んだ
    # ——`解析課背中セク、` の `背中|セク`(3-7) が、読みの欄の
    # `かいせ|きか`(9-14) に吸われて**画面から消えた**（実測）。
    # **道を足すたびに崩れる**ので、出口でそろえる（学び22）。
    if with_spans and out and os.environ.get('CN_ODD_N_CONTRACT') != '0':
        # ら行の ん への縮まった形（わかん｜ない・知ん｜ないよ・くん｜ない・あん｜の・てん｜の）は話し言葉の正しい形。
        # 対で見る道が 未然特殊・体言接続特殊 の ん と後ろの な・の・ね の組を異様と見ていた（2026-11-05 うに「縮まった形が
        # 抜けていたなら同じようなパターンがあるかもしれない」）。CN_ODD_N_CONTRACT=0 で前のまま
        out=[row for row in out if not _n_contracted_pair(text,row[2],row[3])]
    if with_spans and out and os.environ.get('CN_ODD_KATA_COMPOUND') != '0':
        # 身近な片仮名の語2つの並び（スマート｜フォン・ノート｜パソコン）は外来語の複合語で、並べて置ける
        # （2026-11-06 巻き込みのスレッド: 正しい文の スマートフォン に紫）。CN_ODD_KATA_COMPOUND=0 で前のまま
        out=[row for row in out if not _katakana_compound_pair(row)]
    if with_spans:
        out.sort(key=lambda t: (t[2], t[3]))
    if with_spans and out:
        # Native grammar protects the written syntax, not an independently
        # established object/action meaning conflict at the same position.
        out=[row for row in out if row in meaning_conflict_rows
             or not source_range_contains(row[2],row[3])]
    # Search-candidate membership is only a source-side clue. An independently
    # malformed kana reading must explain the exact written field as well;
    # accepted candidate spellings are still checked by the common validator.
    # A lexical mark can be narrower than the IME's mistaken boundaries.
    # Preserve both independent source facts instead of treating the first
    # lexical finding as proof that a whole-field reading is unnecessary.
    if complete_line and not skip_join:
        try:
            from ime_inverse_gate import anomalous_source_fields
            marks=tuple((row[2],row[3]) for row in out) if with_spans else ()
            for start,end,reading in anomalous_source_fields(text,tokenize_fn,store,dict_index,marks,_ime_display_out):
                if source_range_contains(start,end):
                    continue
                if _numeral_time_field(text[start:end]):
                    continue
                row=('IME逆読み','原文候補と異様な読み',start,end)
                out.append(row if with_spans else row[:2])
                if reading_reasons_out is not None:
                    reading_reasons_out[start,end]='IME候補に原文があり、復元した読みの接続が異様です'
        except (ImportError,OSError,AttributeError):
            pass
    # 2026-10-26: 辞書に無い漢字の熟語（2字以上の漢字の連なり）が、する・できる の形に続くときは
    # サ変の名詞と見る。解析が 自＋走（動詞）のように割っても、その割れ目と後ろの する・できる の境は
    # 印にしない（正しい 自走できる を 自署できる にしない）。
    protected=_unknown_sahen_runs(text,source_tokens)
    if protected and with_spans:
        out=[row for row in out if not any(lo<=row[2] and row[3]<=hi for lo,hi in protected)]
    return out


_SAHEN_TAIL=('する','し','さ','せ','され','させ','でき','できる','できれ')


def _unknown_sahen_runs(text,tokens):
    """漢字だけの連なり（2字以上・解析が1字の動詞の語幹を含めて割ったもの）と、続く する・できる の範囲。"""
    out=[]
    toks=list(tokens or ())
    i=0
    while i<len(toks):
        j=i
        while (j<len(toks) and toks[j][0] and all('一'<=c<='鿿' for c in toks[j][0])
               and (j==i or toks[j][3]==toks[j-1][4])):
            j+=1
        run=toks[i:j]
        if (len(run)>=2 and sum(len(t[0]) for t in run)>=2
                and any((t[1] or '').startswith('動詞') and len(t[0])==1 for t in run)
                and j<len(toks) and toks[j][3]==run[-1][4]
                and (toks[j][1] or '').startswith('動詞') and toks[j][0] in _SAHEN_TAIL):
            out.append((run[0][3],toks[j][4]))
        i=max(j,i+1)
    return out


def _kango_compound(surface, reading):
    """漢字2字以上の語で、読みを字ごとの音読みに切り分けられる（漢語の複合語）か。表が無ければ False。"""
    if len(surface) < 2 or not reading:
        return False
    try:
        import kanji_onkun
        if not kanji_onkun.available():
            return False
    except Exception:
        return False

    def split(i, rest):
        if i == len(surface):
            return not rest
        return any(kanji_onkun.is_on_reading(surface[i], rest[:k]) and split(i + 1, rest[k:])
                   for k in range(1, min(4, len(rest)) + 1))
    try:
        return split(0, reading)
    except Exception:
        return False


#: 正の判定で見る「自立語の名詞」の細分類（項目48-KH）
_SELF_NOUN = ('一般', 'サ変接続', '形容動詞語幹')


def is_sound_run(text, tokenize_fn):
    """
    **【いまは誰も呼んでいない】**（2026-08-28・うにさんの指示
    「外しましょう。ただし、まだ消しません。無効にして、読まれない
    ようにします。**意図的にその状態にしてることがわかるように**する」）。

    唯一の呼び元だった `corrector._chunk_is_intact` が
    `_USE_48KH_SOUND_RUN = False` で切っている。**戻すならあの旗
    1つ。** 判定そのものは壊れていないので、そのまま残してある。
    理由は `corrector.py` の `_USE_48KH_SOUND_RUN` の上の説明
    （項目48-KP で根が直り、この迂回が要らなくなった）。

    ----------------------------------------------------------------

    **その塊は、品詞の並びとして日本語ができあがっているか**——
    **正の判定**（項目48-KH・2026-08-27）。

    うにさんの指定（2026-08-27）:

        「**切り替え時、が自然な文字列と判定されないことが問題です。
          これを正しいとする分析をします。詞の組み合わせは何ですか？**」

    答えは:

        切り替え時 ＝ `切り替え`（**名詞:一般**）＋ `時`（**名詞:接尾:副詞可能**）
        起動時・保存時・入力時・変換中 と**まったく同じ組み**

    `is_odd_run` は「異様か」を見る**負の判定**しか持っていなかった。
    異様ではないことと、**日本語としてできあがっていること**は別で、
    後者が無いと「読めない解釈」のほうが勝ってしまう:

        `切り替え時` の読みは、逆算で `きりかええじ` も作られる
        （`替` の音訓に **かえ** が在り、本文の送り仮名 `え` と
          繋ぐと **え が二重**になる）。これは「読めない」ので、
        芯の再構築が費用1.0で `きりかえし`（切り返し）へ寄せた。
        **正しい読み `きりかえじ` の側は自分で断れている**
        （「読める並びを覆すほど自然にならない・差5044」）。

    **だから、塊そのものを正しいと言える判定を持つ。**
    これはうにさんの実装方針6・点2「**『でした は正常』を正の判定で
    持つ**」と同じ形。

    ### 見るもの（**閉じた形**。語の一覧ではない）

        1. 最後が **`名詞:接尾` かつ `副詞可能`**——時・中・後・前・
           時点。**時や状態を表す言い回しを作る接尾**であって、
           これが付いた形は日本語として完成している
        2. その前が**自立語の名詞**（一般・サ変接続・形容動詞語幹）で
           **2字以上**・読みが立っている
        3. 隣り合う組が全部 `can_join` を通る（異様な並びは対象外）

    ### **副詞可能に限る**（実測で締めた・2026-08-27）

        `接尾:一般` まで広げると **`待ち外`**（うにさんの的
        `待ち外 ⇒ 間違い`）まで守ってしまう。`解決済み` も
        `接尾:一般` だが、いま壊れていないので広げる理由が無い。

    守らないことを確かめたもの（実測）: 二階席・切り替え時二階席・
    引き月資料・野外文章・空白行・漢字塊・素帰任・非欄仮名・
    殺意代価・最大家事・奥悠久子帝・簡易流力・補正欄・添付画像。

    戻り値: True（できあがっている＝触らない）／False（意見なし）。
    """
    try:
        toks = [t for t in (tokenize_fn(text) or ()) if t and t[0].strip()]
    except Exception:
        return False
    if len(toks) < 2:
        return False
    a, b = toks[-2], toks[-1]
    ap = a[1] or ''
    bp = b[1] or ''
    # 1. 最後は「副詞可能の接尾」
    if not (bp.startswith('名詞') and '接尾' in bp and '副詞可能' in bp):
        return False
    # 2. その前は自立語の名詞で2字以上、読みが立っていること
    if not ap.startswith('名詞'):
        return False
    if not any(k in ap for k in _SELF_NOUN):
        return False
    if len(a[0]) < 2:
        return False
    if len(a) > 5 and not (a[5] and b[5]):
        return False
    # 3. 並び全体が、くっつける形であること
    for i in range(len(toks) - 1):
        x, y = toks[i], toks[i + 1]
        if can_join(x[0], x[1] or '', y[0], y[1] or '') is False:
            return False
    return True


#: **活用形 → 後ろに来られる品詞の頭**（項目48-NT・2026-09-01・
#: うにさんの指定「**異様さとは、品詞の文法が間違っていることが
#: 大半だと思われます**」）。
#:
#: 品詞だけでは足りない——`書け`（仮定形）と `食べ`（連用形）は
#: どちらも `動詞:自立` で、後ろに来られるものが違う。
#: `corrector.make_tokenizer` の**7つ目に活用形**を通した（48-NT）。
#:
#: **厳密に決まるものだけ**を入れる（連用形・基本形は後ろが広すぎて
#: 使えない）。
#:
#: **出どころ**: 活用形の名前は janome（IPAdic）。後ろに来られる
#: ものは **この AI（Claude Opus 4.6・2026-09-01）が日本語文法として
#: 書き下した**もので、辞書から採ったのではない。CLAUDE.md の
#: 「AI の判断を材料にしてよい。ただし版と出どころを書く」に従う。
#:
#: **測って2度直した**（実機メモ全タブ 1,791行）:
#:   ・未然形の後ろの `れる`/`せる` を解析は **助動詞ではなく
#:     `動詞:接尾`** と言う（`さ|れ` が137件出た）→ 足した
#:   ・**助動詞の仮定形**（たら・なら）は後ろが自由
#:     （`〜したら多重起動`）→ **用言の仮定形だけ**に絞った
#:   ・**命令形は入れない**——理由は**2026-09-01 に変わった**。
#:     もとは「`とはいえ存在` で誤爆する」だったが、その誤爆は
#:     **項目48-NV（複合辞を1語にする）で消えた**（`とはいえ` は
#:     いま1語の接続詞で、`いえ`＝命令ｅ は出てこない）。
#:     残っていた `精肉（**せい**にく）` も **48-NW（読みの注記の中は
#:     見ない）** で消えた。**いまは誤爆0**。
#:     それでも入れないのは、**当たりも0**だから——実機メモ1,800行・
#:     readcheck 3,481語・fpcheck 1,500文の**すべてで差0**だった
#:     （2026-09-01 に測った）。「効果のあるものだけ入れる」。
#:     **入れても安全にはなったので、証拠が出たら足せる。**
_AFTER_INFL = {
    '未然形': ('助動詞', '動詞:接尾', '記号'),
    '未然ウ接続': ('助動詞', '動詞:接尾', '記号'),
    '未然ヌ接続': ('助動詞', '動詞:接尾', '記号'),
    '未然レル接続': ('助動詞', '動詞:接尾', '記号'),
    '未然特殊': ('助動詞', '動詞:接尾', '記号'),
    '仮定形': ('助詞:接続助詞', '記号'),
    # **命令形は入れない**（項目48-NX → **48-NZ(a) で撤去**）。
    #
    # 一度は入れた（2026-09-01・うにさんの「論理的に正しいものを
    # 重ねる」を受けて）。**入れた理由が間違っていた**——
    # 「命令形の後ろに自立語は来ない」は**論理的に正しくない**:
    #
    #     頑張れ**日本**       ← **呼びかけ**（呼格）。名詞が来る
    #     遅かれ**早かれ**壊れます ← 形容詞の命令形の慣用
    #     やめろ**ー**         ← 引き伸ばし
    #     宙に浮け**ない**     ← `浮け` は可能動詞。解析の取り違え
    #
    # うにさんの決まりは「**論理的に正しいもの**を重ねる」であって
    # 「誤爆が測れなければ入れる」ではない。**私の書いた文法が
    # 間違っていた**ので撤去する（実機メモでは当たりも誤爆も0
    # だった——**標本に無かっただけ**で、正しさの裏付けにならない）。
}

#: 上の表を**用言のときだけ**当てる活用形（助動詞は別の接続をする）
#: **未然形系も「用言のときだけ」**（項目48-NZ(b)）。
#: 助動詞の未然形は後ろが自由:
#:     そう**だろ**ー。   `だろ`(助動詞・未然形) ＋ `ー`(名詞)
#:     そう**でしょ**が。 `でしょ`(助動詞・未然形) ＋ `が`(接続助詞)
#: 的（`ほせ|い`・`こ|て`・`かいせ|きか`）は**全部 動詞**なので損は無い。
_INFL_YOUGEN_ONLY = ('仮定形', '未然形', '未然ウ接続', '未然ヌ接続',
                     '未然レル接続', '未然特殊')

#: **口語・叫び声の側は見ない**。`はわわー`・`知らなーい`・
#: `おもしれえ` は活用の形を崩して書くのがふつうで、打ち間違いでは
#: ない（SPEC の「叫び声・合図」と同じ向き）。
_INFL_SKIP_AFTER = ('助詞:終助詞', '感動詞', 'フィラー', '助詞:間投助詞')


#: **接尾辞のうち、直後に用言が来てよいもの**（項目48-NY）。
#:
#:   サ変接続      速度**化**する・重要**視**する
#:   助数詞        3**回**行く・二**度**見る・5**分**待つ
#:                 （数量詞は**副詞のように使える**——ここが要注意）
#:   副詞可能      少し**ずつ**進める・10分**ごと**確認する
#:   形容動詞語幹  積極**的**に…（「に」を挟むが、外しておく）
#:   助動詞語幹    面白**そう**…（同上）
#:   特殊          暑**さ**増す・寒**さ**和らぐ・高**さ**増す
#:                 ——**見出しの書き方では自然**（新聞の見出しに
#:                 そのまま出る形）。うにさんのメモも箇条書き・
#:                 体言止めが多い。**測って外した**（項目48-NZ(e)）
_SUFFIX_YOUGEN_OK = ('サ変接続', '助数詞', '副詞可能',
                     '形容動詞語幹', '助動詞語幹', '特殊')


def suffix_then_yougen(spans, i):
    """
    **接尾辞の直後に、自立の用言が来ていないか**（項目48-NY・
    2026-09-01・うにさんの指定）:

        「『田部井号して』に焦点を当てます。「号」は……
          **ここでは接尾辞と判定されています。
          接尾辞の次が接続助詞なのが異様です。**」

        田部井 / **号**(名詞:接尾:一般) / **し**(動詞:自立) / て
          → 接尾辞のうしろに助詞が無く、いきなり用言

    接尾辞は**前の語にくっついて名詞句を作る**ので、その名詞句は
    助詞を伴って文に入る。**助詞を飛ばして用言に繋がることはない**:

        田中**さん**行く   → 田中さん**が**行く
        子供**たち**走る   → 子供たち**が**走る
        東京**都**行く     → 東京都**へ**行く
        高**さ**増す       → 高さ**が**増す
        確認**済み**送る   → 確認済み**を**送る

    **外すもの**は2つ:

    (あ) `_SUFFIX_YOUGEN_OK` の細分類——サ変接続（速度**化**する）・
         助数詞（3**回**行く）・副詞可能（少し**ずつ**進める）ほか。

    (い) **数量表現の末尾**——接尾辞の並びを左へ辿って **名詞:数** に
         行き着くなら、そのまとまりは**副詞のように使える**:

             1行**分**開いていて   分←行(助数詞)←**1(数)**
             3日**分**残る         二人**分**作る

         `分` は IPAdic では `名詞:接尾:一般` で助数詞ではないので、
         (あ) では外れない。**測って見つけた**（実機メモで1件だけ
         誤爆した・2026-09-01）。(あ) と同じ理屈——数量詞は副詞的。
    """
    if i < 0 or i + 1 >= len(spans):
        return False
    a = spans[i][2]
    b = spans[i + 1][2]
    ap = a[1] or ''
    if not ap.startswith('名詞:接尾'):
        return False
    if any(x in ap for x in _SUFFIX_YOUGEN_OK):
        return False
    bp = b[1] or ''
    if not (bp.startswith('動詞:自立') or bp.startswith('形容詞:自立')):
        return False
    # (う) **サ変の「する」は 48-JC が見ている**（同じ判定を2度
    #      書かない・項目48-GN）。あちらは**接尾辞の前**まで見て
    #      `無効**化**して` を通し、`田部井**号**して` を止める。
    #      ここで重ねると `無効化して` を壊す（**測って踏んだ**）。
    if (b[0] or '') in _SURU_FORMS:
        return False
    # (え) **お／ご＋名詞＋ください** は頼みの言い方（お声がけください・ご協力ください。解析が
    #      がけ を接尾辞と読み、ください を自立の動詞とした・2026-10-30）
    if (b[0] or '') in ('ください', '下さい', 'くださいませ', '下さいませ'):
        j = i
        while j > 0 and (spans[j - 1][2][1] or '').startswith('名詞'):
            j -= 1
        if j > 0 and (spans[j - 1][2][1] or '').startswith('接頭詞') and spans[j - 1][2][0] in ('お', 'ご', '御'):
            return False
    # (い) 左へ辿って **数** に行き着けば数量表現
    j = i
    while j > 0:
        pp = spans[j - 1][2][1] or ''
        if pp.startswith('名詞:数'):
            return False
        if not pp.startswith('名詞:接尾'):
            break
        j -= 1
    return True


def renyou_no_polite_spans(text, toks, tokenize_fn=None):
    """連用形の後ろに『の』が紛れ、丁寧語が途切れている形を調べる。"""
    if 'の' not in text:
        return []
    import re
    import pos_grammar as pg
    from morphology import dictionary_base_pos
    out=[]
    for i,a in enumerate(toks):
        verbal=(len(a)>6 and (a[1] or '').startswith('動詞:自立') and a[6]=='連用形')
        nominal=(len(a)>6 and (a[1] or '').startswith('名詞:一般'))
        if not (len(a)>6 and a[5] and (verbal or nominal) and text[a[4]:a[4]+1]=='の'):
            continue
        start=a[4]
        m=re.match(r'の([ぁ-ゖー]{2,12})',text[start:])
        body=m.group(1) if m else ''
        end=start+len(m.group(0)) if m else start
        if not body.startswith('ま'):
            if not verbal:continue
            # 変換で名詞になった尾は、その読みが丁寧語として成立する場合だけ。
            if i+2>=len(toks):continue
            n,b=toks[i+1],toks[i+2]
            if not (n[0]=='の' and n[3]==start and n[4]==b[3]
                    and (b[1] or '').startswith('名詞') and b[5]):continue
            if any(p.startswith('名詞,') and not p.startswith(('名詞,接尾,','名詞,固有名詞,'))
                   for p in (dictionary_base_pos(a[0]) or ())):continue
            if i and toks[i-1][4]==a[3] and (toks[i-1][1] or '').startswith(('名詞','接頭詞')):
                continue
            body=b[2] or '';end=b[4]
            if end<len(text) and ('ぁ'<=text[end]<='ゖ' or '一'<=text[end]<='鿿'):
                continue
        if not body.startswith('ま'):continue
        # 丁寧語に見える部分が、元の既知名詞の途中なら切り取らない。
        if any(t[5] and (t[1] or '').startswith('名詞') and t[3]<=start+1<end<t[4]
               for t in toks):continue
        if not pg.explain_kana_run(body,no_words=True,initial_state='R',
                                   before_kanji=(end<len(text) and '一'<=text[end]<='鿿')):continue
        if nominal:
            if tokenize_fn is None:continue
            candidate=text[:start]+body+text[end:]
            if not any(len(t)>6 and t[5] and t[0]==a[0] and t[3]==a[3] and t[4]==a[4]
                       and (t[1] or '').startswith('動詞:自立') and t[6]=='連用形'
                       for t in tokenize_fn(candidate)):continue
        if text[a[3]:end] in (_load() or ()):continue
        out.append((a[3],start,end,body))
    return out



# 継続・結果状態の補助動詞。移動・方向・授受の動詞は、連用形に
# 直結して複合動詞や敬語にもなるため、この規則には含めない。
_TE_AUXILIARY_BASES = frozenset(('いる','居る','おる'))
# Existing bound shimau contractions, shared by source and candidate seams.
_SHIMAU_CONTRACTED_BASES = frozenset(('ちゃう','じゃう','ちまう','じまう'))


from functools import lru_cache


@lru_cache(maxsize=_cache_size(4096))
def _kana_nominal_alternative(text):
    """同じ読み全体に名詞があるなら、かな内部の動詞分割だけで禁止しない。"""
    if not (2<=len(text)<=16 and all('ぁ'<=c<='ゖ' or c=='ー' for c in text)):
        return False
    from corrector import table_surfaces_for_reading
    from morphology import dictionary_base_pos
    return any(any(p.startswith('名詞,') and '接尾' not in p
                   for p in (dictionary_base_pos(sf) or ()))
               for sf in table_surfaces_for_reading(text,limit=8))


def auxiliary_te_mismatch(a,b):
    """連用形を、て/でを介さず継続の補助動詞に直接つながない。"""
    if len(a)<7 or not a[6].startswith('連用'):
        return False
    # 自立した語の名詞別解は残す。使役/受身の接尾動詞まで、同音の
    # 短い名詞へ置き換えて接続を正当化しない。
    if a[1].startswith('動詞:自立') and _kana_nominal_alternative(a[0]+b[0]):
        return False
    return aspect_auxiliary_needs_te(a,b)


def excess_aux_mismatch(a,b):
    """Known wrong attachment to the native bound excess verb only."""
    if (len(a)<7 or len(b)<7 or not a[5] or not b[5] or a[4]!=b[3]
            or not b[1].startswith('動詞:非自立')):return False
    from morphology import dictionary_inflections,native_excess_head
    if not any(p.startswith('動詞,非自立,') and base in ('すぎる','過ぎる')
               and form==b[6] and reading==b[2]
               for p,form,base,reading in dictionary_inflections(b[0]) or ()):return False
    return native_excess_head(a[0],a[2]) is False


def euphonic_verb_attachment_mismatch(a,b):
    """An onbin stem cannot directly introduce a second verb.

    TUFS V-te (043), Japan Foundation BTS00084; reviewed by Astra 2026-09-24.
    Ordinary continuative compounds and dictionary whole verbs are separate.
    """
    if (len(a)<7 or len(b)<7 or not a[5] or not b[5] or a[4]!=b[3]
            or not a[1].startswith('動詞') or a[6]!='連用タ接続'
            or not b[1].startswith('動詞')):return False
    from morphology import dictionary_inflections
    own=[(p,f,base,rd) for p,f,base,rd in dictionary_inflections(a[0]) or ()
         if p.startswith('動詞,') and rd==a[2]]
    if not any(f=='連用タ接続' for p,f,base,rd in own):return False
    if any(f=='連用形' for p,f,base,rd in own):return False
    # Native contracted auxiliaries already contain te/de (teru, toku,
    # chau and their voiced forms). Reuse the existing euphonic paradigm
    # and suffix automaton instead of classifying them as a new verb.
    from contextual_repair import _modern_te_allowed,_grammatical_suffix
    from pos_grammar import _PIECES
    if any(_modern_te_allowed(a[0],a[2],link) is True
           and (any(piece==b[0] for piece,next_state in _PIECES[state])
                or _grammatical_suffix(b[0],state))
           for link,state in (('て','TSU'),('で','N'))):return False
    # A split contracted verb may end at its irrealis/onbin stem (doko + u,
    # chimat + ta). Its exact native lemma carries the same connective;
    # requiring this token alone to be a completed suffix loses valid forms.
    for pos,form,base,rd in dictionary_inflections(b[0]) or ():
        if not pos.startswith('動詞,') or form!=b[6] or rd!=b[2]:continue
        if any(_modern_te_allowed(a[0],a[2],link) is True
               and (_grammatical_suffix(base,state) or
                    base in _SHIMAU_CONTRACTED_BASES and
                    ((link=='て' and base.startswith('ち')) or
                     (link=='で' and base.startswith('じ'))))
               for link,state in (('て','TSU'),('で','N'))):return False
    compound=dictionary_inflections(a[0]+b[0]) or ()
    return not any(p.startswith('動詞,') and rd==a[2]+b[2]
                   for p,f,base,rd in compound)


def aspect_auxiliary_needs_te(a,b):
    """継続の補助動詞へ動詞を直結していないか。生成の検算とも共有する。"""
    if euphonic_verb_attachment_mismatch(a,b):return True
    if (len(a)<7 or len(b)<7 or not a[5] or not b[5] or a[4]!=b[3]
            or not a[1].startswith('動詞')
            or not b[1].startswith('動詞:非自立')):
        return False
    from morphology import dictionary_inflections
    entries=dictionary_inflections(b[0])
    if not entries:
        return False
    bases={base for pos,form,base,rd in entries if pos.startswith('動詞,非自立,')}
    if not bases or not bases.issubset(_TE_AUXILIARY_BASES):
        return False
    # 書き置く・飛び行く等が辞書に一語としてあれば、その複合動詞を残す。
    compound=dictionary_inflections(a[0]+b[0])
    if compound and any(pos.startswith('動詞,') for pos,form,base,rd in compound):
        return False
    return True


def contracted_aux_mismatch(a,b):
    """完了の口語縮約は格助詞の直後で自立した述語にならない。"""
    if (len(a)<7 or len(b)<7 or a[4]!=b[3] or not a[5] or not b[5]
            or not a[1].startswith('助詞:格助詞')
            or a[0] not in ('を','に','へ','で','から','より','まで')
            or not b[1].startswith('動詞:非自立')):
        return False
    from morphology import dictionary_inflections
    entries=dictionary_inflections(b[0]) or ()
    if any(pos.startswith(('名詞,','動詞,自立,')) for pos,form,base,rd in entries):
        return False
    bases={base for pos,form,base,rd in entries if pos.startswith('動詞,非自立,')}
    return bool(bases and bases.issubset(_SHIMAU_CONTRACTED_BASES))


def orphan_case_leading_mismatch(a,b,previous):
    """Case + bare nominalizer or unconnected suru stem + native action."""
    if (previous is None or len(a)<7 or len(b)<7 or not a[5]
            or previous[0]!='を' or not previous[1].startswith('助詞:格助詞')
            or previous[4]!=a[3] or a[4]!=b[3]
            or not b[5] or not b[1].startswith('動詞:自立')
            or b[6] not in ('連用形','連用タ接続')):
        return False
    if a[0]=='ん' and a[1].startswith('名詞:非自立'):
        return True
    from morphology import native_suru_form,dictionary_inflections,tokenize
    if (a[0]!='し' or not a[1].startswith('動詞:自立')
            or not native_suru_form(a[0],a[6],a[2],False)):
        return False
    if any(pos.startswith('動詞,') and reading==a[2]+b[2]
           for pos,form,base,reading in dictionary_inflections(a[0]+b[0]) or ()):
        return False
    from contextual_repair import _native_continuative_attachment
    native=tokenize(a[0]+b[0])
    return not (len(native)==2 and _native_continuative_attachment(*native))


def orphan_sokuon_mismatch(a,b,previous):
    """格助詞＋単独の促音＋自立動詞は、動詞の正しい活用として扱わない。"""
    return bool(previous is not None and len(a)>=6 and len(b)>=6
        and a[0]=='っ' and previous[4]==a[3] and a[4]==b[3]
        and previous[1].startswith('助詞:格助詞')
        and b[5] and b[1].startswith('動詞:自立'))


def causative_aux_mismatch(a,b):
    """使役の せる/させる は直前の動詞の活用型にも従う。"""
    return _derivational_aux_mismatch(a,b,'causative')


def passive_aux_mismatch(a,b):
    """受身・可能の接続。口語のら抜きは成立する別解として残す。"""
    return _derivational_aux_mismatch(a,b,'passive')


def _derivational_connection(left, right, auxiliary, expected_pos=None):
    """Native attachment: True/False, or None when the paradigm is unknown."""
    if not right or not left:return None
    allowed=('せる','させる','す','さす') if auxiliary=='causative' else ('れる','られる')
    bases={base for pos,kind,form,base,rd in right
           if base in allowed and pos.startswith(('動詞,接尾,','助動詞,'))}
    if not bases:return None
    considered=False
    for pos,kind,form,base,rd in left:
        if expected_pos is not None and pos.split(',')[0]!=expected_pos:continue
        group=('godan' if kind.startswith('五段') else 'ichidan' if kind.startswith('一段')
               else 'zahen' if kind.endswith('ズル') else 'sahen' if kind.startswith('サ変')
               else 'kahen' if kind.startswith('カ変') else None)
        if group is None or group=='zahen' and auxiliary=='causative':return None
        considered=True
        # 48-AHC / Astra / 2026-09-16: the short 五段 causatives use
        # the same irrealis attachment. さす also has an independent
        # interruption sense (読みさす), whose continuative is legitimate.
        # This is an existing suffix's native grammar, not a typo pair.
        if auxiliary=='causative' and 'さす' in bases and form=='連用形':
            return True
        if not form.startswith('未然') or form=='未然ウ接続':continue
        if auxiliary=='causative':
            if bases & {'せる','す'} and group=='godan':return True
            if 'せる' in bases and group=='sahen' and form=='未然レル接続':return True
            if bases & {'させる','さす'} and group in ('ichidan','kahen'):return True
        else:
            if 'れる' in bases and group in ('godan','ichidan','kahen'):return True
            if 'れる' in bases and group=='sahen' and form=='未然レル接続':return True
            if 'られる' in bases and group in ('ichidan','kahen','zahen'):return True
            if 'られる' in bases and group=='sahen' and form=='未然ヌ接続':return True
    return False if considered else None


@lru_cache(maxsize=_cache_size(4096))
def _native_derivational_reading_boundary(text, original_cut, auxiliary):
    """48-AFY / Astra: same kana, a native verb stem and a native auxiliary.

    A full parse may choose し+られ where しら+れ is the actual native
    inflection. This is evidence about that pair only, not the whole clause.
    Written kanji and unknown or classical-only paradigms do not gain it.
    """
    if not text or len(text)>24 or not all('ぁ'<=c<='ゖ' for c in text):return False
    from morphology import dictionary_paradigms
    for cut in range(1,len(text)):
        if cut==original_cut:continue
        left=[row for row in dictionary_paradigms(text[:cut]) or ()
              if row[0].startswith('動詞,自立,') and row[4]==text[:cut]]
        if not left:continue
        right=[row for row in dictionary_paradigms(text[cut:]) or () if row[4]==text[cut:]]
        if _derivational_connection(left,right,auxiliary) is True:return True
    return False


def _derivational_aux_mismatch(a,b,auxiliary):
    if (len(a)<7 or len(b)<7 or not a[5] or not b[5] or a[4]!=b[3]
            or not b[1].startswith(('動詞:接尾','助動詞'))
            or not a[1].startswith(('動詞','助動詞'))):return False
    from morphology import dictionary_paradigms
    status=_derivational_connection(dictionary_paradigms(a[0]),dictionary_paradigms(b[0]),
                                   auxiliary,a[1].split(':')[0])
    if status is not False:return False
    return not _native_derivational_reading_boundary(a[0]+b[0],len(a[0]),auxiliary)




def mai_aux_mismatch(a,b):
    """48-ACK: share actual native negative-volition attachment everywhere."""
    if (len(a)<7 or len(b)<7 or a[4]!=b[3] or not a[5] or not b[5]
            or b[0]!='まい' or not b[1].startswith('助動詞')):
        return False
    from contextual_repair import _native_mai_connection
    return _native_mai_connection(a[0],a[2],a[1].split(':')[0]) is False



def past_auxiliary_mismatch(a,b,include_finite_verbs=False,*,include_adjective_forms=False):
    """An actual past auxiliary requires an attested preceding connection.

    Auxiliary chains cannot borrow an unrelated noun. A native volitional
    verb stem (未然ウ接続) cannot take past た/き/けり. Other literary
    mizen connections remain outside this negative check: こし/せし exist.
    48-AJG / Astra / 2026-09-16: Daijisen き and けり (Kotobank
    word/き-471819 and word/けり-491129), native inflection identities.
    """
    if (min(len(a),len(b))<7 or not a[5] or not b[5] or a[4]!=b[3]
            or not b[1].startswith('助動詞')):return False
    # The actual modern adjective -ku form is not its past -katta stem.
    # Share exact native form/reading evidence in source and candidate checks;
    # classical auxiliaries and other adjective forms remain outside this seam.
    if a[1].startswith('形容詞') and (a[6]=='連用テ接続' or include_adjective_forms):
        from morphology import dictionary_inflections
        past=any(pos.startswith('助動詞,') and base=='た' and form==b[6] and rd==b[2]
                 for pos,form,base,rd in dictionary_inflections(b[0]) or ())
        forms=tuple(form for pos,form,base,rd in dictionary_inflections(a[0]) or ()
                    if pos.startswith('形容詞,') and rd==a[2])
        if past and a[6] in forms and '連用タ接続' not in forms:return True
    # Native modern non-Godan finite verbs cannot attach past た directly.
    # Source and candidate paths share the same actual form/readings and
    # existing te/ta attachment proof. Regional Godan and literary forms
    # remain outside this new negative source check.
    # NINJAL たら: https://mmsrv.ninjal.ac.jp/kamus/data/item3443.html
    if include_finite_verbs and a[1].startswith('動詞') and a[6]=='基本形':
        from morphology import dictionary_inflections,dictionary_paradigms
        past=any(pos.startswith('助動詞,') and base=='た' and form==b[6] and rd==b[2]
                 for pos,form,base,rd in dictionary_inflections(b[0]) or ())
        native=any(pos.startswith('動詞,') and kind.startswith(('一段','カ変','サ変'))
                   and form==a[6] and rd==a[2]
                   for pos,kind,form,base,rd in dictionary_paradigms(a[0]) or ())
        if past and native:
            from contextual_repair import _modern_te_allowed
            if _modern_te_allowed(a[0],a[2],b[0][0]) is False:return True
    auxiliary=a[1].startswith('助動詞')
    volitional=a[1].startswith('動詞') and a[6]=='未然ウ接続'
    if not (auxiliary or volitional) or a[6].startswith('連用'):return False
    from morphology import dictionary_inflections
    if not any(pos.startswith('助動詞,') and base in ('た','き','けり') and form==b[6] and rd==b[2]
               for pos,form,base,rd in dictionary_inflections(b[0]) or ()):return False
    return any(pos.split(',')[0]==a[1].split(':')[0] and form==a[6] and rd==a[2]
               for pos,form,base,rd in dictionary_inflections(a[0]) or ())


@lru_cache(maxsize=_cache_size(4096))
def source_past_attachment_mismatch(text,a,b):
    """The unchanged completed object predicate owns a newly attached past.

    A native-looking pair inside an unknown name is not source evidence.
    Candidate validation has its own positive completion requirement.
    """
    if not (min(len(a),len(b))>=7 and a[1].startswith('動詞') and a[6]=='基本形'
            and past_auxiliary_mismatch(a,b,include_finite_verbs=True)):
        return False
    from reading_segments import (_native_source_clauses,native_object_predicate_contexts,
                                  native_object_predicate_proof)
    for offset,clause in _native_source_clauses(text):
        if not offset<=a[3]<b[4]<=offset+len(clause):continue
        prefix=clause[:b[3]-offset]
        return any(native_object_predicate_proof(prefix[begin:],cut-begin,faces)
            for begin,cut,faces in native_object_predicate_contexts(prefix,allow_written_predicate=True))
    return False


def closed_nominal_volitional_mismatch(text,a,b,allow_line_end=False):
    """Native noun + volitional auxiliary at an explicit finished boundary.

    A written ordinary noun cannot supply the auxiliary's irrealis form.
    Whole-source analysis may also close at its actual line end; a fragment
    still needs punctuation, column closure, or an actual case particle.
    Kana colloquial forms and proper names are not this rule.
    """
    if (min(len(a),len(b))<7 or not a[5] or not b[5] or a[4]!=b[3]
            or not a[1].startswith('名詞:一般') or b[1]!='助動詞'
            or not any('一'<=c<='鿿' for c in a[0])
            or b[4]>=len(text) and not allow_line_end):
        return False
    from contextual_repair import _SEPARATOR
    if b[4]<len(text) and _SEPARATOR.match(text,b[4]) is None:
        from morphology import tokenize
        following=tokenize(text[b[4]:])
        if not (following and following[0].start==0 and following[0].has_reading
                and following[0].pos=='助詞' and following[0].pos_sub=='格助詞:一般'):
            return False
        # A case particle closes this noun only when its left boundary is
        # coherent. Adjacent particles immediately before the noun leave a
        # larger malformed segment; do not correct an isolated suffix.
        preceding=tokenize(text[:a[3]])
        if (len(preceding)>=2 and preceding[-1].end==a[3]
                and preceding[-2].end==preceding[-1].start
                and preceding[-1].pos=='助詞' and preceding[-2].pos=='助詞'):
            return False
    from morphology import dictionary_inflections
    auxiliary=tuple(row for row in dictionary_inflections(b[0]) or ()
                    if row[0].startswith('助動詞,') and row[2] in ('う','よう')
                    and row[1]==b[6]=='基本形' and row[3]==b[2])
    if not auxiliary:return False
    # Native nominal homographs (e.g. a written-as-kana suffix) retain
    # that interpretation instead of being forced into the auxiliary slot.
    if any(pos.startswith('名詞,') and rd==b[2]
           for pos,form,base,rd in dictionary_inflections(b[0]) or ()):
        return False
    left=dictionary_inflections(a[0]) or ()
    if not any(pos.startswith('名詞,一般,') and rd==a[2] for pos,form,base,rd in left):
        return False
    if any(pos.startswith(('動詞,','形容詞,','助動詞,')) and form.startswith('未然')
           and rd==a[2] for pos,form,base,rd in left):
        return False
    if dictionary_inflections(a[0]+b[0]):return False
    from literal_examples import protected_ranges,overlaps
    return not overlaps(a[3],b[4],protected_ranges(text))


def volitional_auxiliary_mismatch(a,b):
    """A native う/よう auxiliary needs an attested mizen attachment.

    This is positive candidate validation. A different kana homograph with
    the same POS and reading may supply the native unrealized form; noun
    homophones cannot. A nominal candidate also needs an attested same-reading
    irrealis form. This does not label unchanged colloquial input odd.
    """
    if (min(len(a),len(b))<7 or not a[5] or not b[5] or a[4]!=b[3]
            or not a[1].startswith(('名詞','動詞','形容詞','助動詞'))
            or not b[1].startswith('助動詞')):return False
    from morphology import dictionary_inflections
    if not any(pos.startswith('助動詞,') and base in ('う','よう') and rd==b[2]
               and form==b[6] for pos,form,base,rd in dictionary_inflections(b[0]) or ()):return False
    if a[1].startswith('名詞'):
        forms=tuple(dictionary_inflections(a[0]) or ())
        nominal=any(pos.startswith('名詞,') and rd==a[2] for pos,form,base,rd in forms)
        unrealized=any(pos.startswith(('動詞,','形容詞,','助動詞,')) and rd==a[2]
                       and form.startswith('未然') for pos,form,base,rd in forms)
        return nominal and not unrealized
    forms=[form for pos,form,base,rd in dictionary_inflections(a[0]) or ()
           if pos.split(',')[0]==a[1].split(':')[0] and rd==a[2]]
    return bool(forms and not any(form.startswith('未然') for form in forms))


def negative_aux_mismatch(a,b,*,include_adjective=False):
    """48-ANQ: a native negative needs the same attested irrealis head.

    GPT-6 Astra / 2026-09-20; source sharing / 2026-09-29. A source may
    parse native ない as an independent adjective after a malformed finite
    head. Its exact auxiliary reading/form still has to exist. Candidate
    validation keeps its original category requirement; unknown and dialect
    auxiliaries stay unclassified.
    Adjectives share their exact native continuative or classical irrealis form.
    https://www.jpf.go.jp/j/urawa/j_rsorcs/methods/dl/grammar_u2_01.pdf
    The accepted verb states are the existing pos_grammar continuation states.
    https://www.nihongokentei.jp/check/level3/bunpou-3-1.html
    """
    if (min(len(a),len(b))<7 or not a[5] or not b[5] or a[4]!=b[3]
            or not (a[1].startswith(('動詞','形容詞','助動詞','助詞:接続助詞'))
                    or a[1].startswith('名詞') and b[0]==b[2]=='ず')
            or not (b[1].startswith('助動詞')
                or (include_adjective or a[1].startswith('形容詞')) and b[1].startswith('形容詞:自立'))):
        return False
    from morphology import dictionary_inflections
    negative_bases={base for pos,form,base,rd in dictionary_inflections(b[0]) or ()
                    if pos.startswith('助動詞,') and base in ('ない','ぬ','ん')
                    and form==b[6] and rd==b[2]}
    if not negative_bases:return False
    # The native te/de link may omit iru before nai. It is not an
    # irrealis host for a newly generated literal nu. Nasal contractions
    # keep their existing treatment; this is candidate proof, not a new
    # label on unchanged colloquial source text.
    if a[1].startswith('助詞:接続助詞'):
        return (a[0] in ('て','で') and b[0]==b[2]=='ぬ' and 'ぬ' in negative_bases
                and any(pos.startswith('助詞,接続助詞,') and rd==a[2]
                        for pos,form,base,rd in dictionary_inflections(a[0]) or ()))
    # A newly generated native ず still requires an inflected host.
    # Known nominal fragments have no irrealis form; unchanged source
    # text remains outside negative_source_mismatch's narrower categories.
    # https://assets.mitsumura-tosho.co.jp/3417/4218/8941/07c-kokugo-ikou-k-h.pdf
    from pos_grammar import continuation_state
    forms=tuple((pos,form,base) for pos,form,base,rd in dictionary_inflections(a[0]) or ()
                if pos.split(',')[0]==a[1].split(':')[0] and rd==a[2])
    # Native adjectival auxiliaries use the continuative before ない:
    # たい -> たく, らしい -> らしく, ない -> なく. The copula uses で.
    # A verb's plain continuative or a past auxiliary is not this category.
    def allowed(pos,form,base):
        if pos.startswith('形容詞,'):
            # Modern く+ない and dictionary-attested classical から+ぬ
            # have different native forms; neither licenses a finite head.
            return (form=='連用テ接続' and 'ない' in negative_bases
                    or form=='未然ヌ接続' and bool(negative_bases.intersection(('ぬ','ん'))))
        return (continuation_state(form) in ('MZ','MN')
            or pos.startswith('助動詞,') and 'ない' in negative_bases
                and (form=='連用テ接続' or base=='だ' and form=='連用形'))
    return bool(forms and not any(allowed(*row) for row in forms))


def negative_source_mismatch(a,b):
    """Definite native ない attachment; nasal/contraction parses stay clues.

    ん/ぬ may be misparsed nasal inflection or nominalized の. Their
    candidate checks stay available, but do not declare the written source
    malformed from that single best parse. Unknown auxiliaries add no proof.
    """
    if (min(len(a),len(b))<7 or not a[5] or not b[5] or a[4]!=b[3]
            or not a[1].startswith(('動詞','形容詞','助動詞'))
            or not b[1].startswith(('助動詞','形容詞:自立'))):return False
    from morphology import dictionary_inflections
    if not any(pos.startswith('助動詞,') and base=='ない' and form==b[6] and rd==b[2]
               for pos,form,base,rd in dictionary_inflections(b[0]) or ()):return False
    # Repeated identical finite adjectives can be emphatic original speech.
    # The source label does not reinterpret that repetition as negation.
    if (a[1].startswith('形容詞') and a[2]==b[2]
            and a[6]==b[6]=='基本形'):return False
    return negative_aux_mismatch(a,b,include_adjective=True)


def finite_copula_aux_mismatch(a,b,previous=None):
    """48-AHZ/ANO: a finite native verb or polite auxiliary chain
    cannot itself become a nominal stem for an immediately attached copula.

    Native POS, form and reading prove both pieces. This is candidate
    validation, not a new anomaly label for an unchanged colloquial source.
    """
    # Conditional to links predicates; it cannot supply a nominal stem
    # for a new finite copula. Do not generalize this to causal kara-desu,
    # nominalizers, a quotative case particle, or unchanged source wording.
    if (min(len(a),len(b))>=7 and a[5] and b[5] and a[4]==b[3]
            and a[0]==a[2]=='と' and a[1].startswith('助詞:接続助詞')
            and b[1].startswith('助動詞')):
        from morphology import dictionary_inflections
        if (any(pos.startswith('助詞,接続助詞,') and rd==a[2]
                for pos,form,base,rd in dictionary_inflections(a[0]) or ())
                and any(pos.startswith('助動詞,') and base in ('だ','です','や')
                        and form==b[6]=='基本形' and rd==b[2]
                        for pos,form,base,rd in dictionary_inflections(b[0]) or ())):
            return True
    if (min(len(a),len(b))<7 or not a[5] or not b[5] or a[4]!=b[3]
            or not a[1].startswith(('動詞','助動詞')) or not b[1].startswith('助動詞')
            or a[6]!='基本形' and not a[1].startswith('動詞')):
        return False
    from morphology import dictionary_inflections
    left=tuple((base,form) for pos,form,base,rd in dictionary_inflections(a[0]) or ()
               if pos.split(',')[0]==a[1].split(':')[0] and form==a[6] and rd==a[2])
    right=tuple((base,form) for pos,form,base,rd in dictionary_inflections(b[0]) or ()
                if pos.startswith('助動詞,') and form==b[6] and rd==b[2])
    # 48-ANO: a finite verb also needs nominalization before finite だ/です.
    # Conditional なら and conjectural だろう are separate native forms.
    # Source wording, dialect and quotations gain no new anomaly label.
    if a[1].startswith('動詞'):
        # Native voiced past だ shares spelling with the copula. Keep
        # its positively proved euphonic verb connection as the same past.
        if b[0]=='だ' and any(base in ('た','だ') for base,form in right):
            from contextual_repair import _modern_te_allowed
            if _modern_te_allowed(a[0],a[2],b[0]) is True:return False
        from reading_segments import native_common_noun_reading
        return bool(left and any(base in ('だ','です','や') and form=='基本形'
                                 for base,form in right)
                    and not native_common_noun_reading(a[0],a[2]))
    # Polite past ました/でした keeps its politeness across native た.
    # A two-token-only check would admit another です after that past.
    if (previous is not None and len(previous)>=7 and previous[5]
            and previous[4]==a[3] and previous[1].startswith('助動詞')
            and any(base=='た' for base,form in left)
            and any(base in ('だ','です','や') and form=='基本形' for base,form in right)
            and any(pos.startswith('助動詞,') and base in ('ます','です')
                    and form==previous[6] and rd==previous[2]
                    for pos,form,base,rd in dictionary_inflections(previous[0]) or ())):
        return True
    # A finite negative retains the actual polite auxiliary immediately
    # before it. Do not mistake ません + finite です for plain ないです,
    # or the nominalizing んです. The continuative でし + た of the normal
    # polite past remains available. Bind all three exact native pieces.
    if (previous is not None and len(previous)>=7 and previous[5]
            and previous[4]==a[3] and previous[1].startswith('助動詞')
            and any(base in ('ぬ','ん') and form=='基本形' for base,form in left)
            and any(base in ('だ','です','や') and form=='基本形' for base,form in right)
            and any(pos.startswith('助動詞,') and base=='ます'
                    and form==previous[6]=='未然形' and rd==previous[2]
                    for pos,form,base,rd in dictionary_inflections(previous[0]) or ())):
        return True
    if (any(base in ('ます','です','つ','まい') for base,form in left)
            and any(base in ('だ','です','や') for base,form in right)):return True
    # 48-ANF / GPT-6 Astra / 2026-09-20: a completed native past or
    # copula is not a nominal stem for another finite だ. Conditional なら
    # has its own attachment and stays outside this candidate-only check.
    return (any(base in ('た','だ') for base,form in left)
            and any(base=='だ' and form=='基本形' for base,form in right))



def _terminal_polite_auxiliary_parts(previous,following):
    """Expose exact native past/copula pieces after a polite continuative.

    A best-parse conjunction cannot hide an unfinished auxiliary chain at
    the end of the changed predicate. The caller supplies that terminal
    scope; a conjunction with its own following clause is not reopened.
    This shares the existing finite-copula check, not a new source label.
    """
    if (min(len(previous),len(following))<7 or not previous[5] or not following[5]
            or previous[4]!=following[3] or not previous[1].startswith('助動詞')
            or previous[6]!='連用形' or not following[1].startswith('接続詞')):
        return ()
    from morphology import dictionary_inflections
    if not any(pos.startswith('助動詞,') and base in ('ます','です')
               and form==previous[6] and rd==previous[2]
               for pos,form,base,rd in dictionary_inflections(previous[0]) or ()):
        return ()
    word=following[0];found=[]
    for cut in range(1,len(word)):
        left=tuple(row for row in dictionary_inflections(word[:cut]) or ()
                   if row[0].startswith('助動詞,') and row[1]=='基本形' and row[2]=='た')
        right=tuple(row for row in dictionary_inflections(word[cut:]) or ()
                    if row[0].startswith('助動詞,') and row[1]=='基本形'
                    and row[2] in ('だ','です','や'))
        for lp,lf,lb,lr in left:
            for rp,rf,rb,rr in right:
                if lr+rr!=following[2]:continue
                edge=following[3]+cut
                a=(word[:cut],'助動詞',lr,following[3],edge,True,lf)
                b=(word[cut:],'助動詞',rr,edge,following[4],True,rf)
                if finite_copula_aux_mismatch(a,b,previous):found.append((a,b))
    unique=tuple(dict.fromkeys(found))
    return unique[0] if len(unique)==1 else ()


def modern_ba_mismatch(a,b):
    """Generated modern ba connects to its actual native conditional form."""
    return bool(a[5] and b[5] and a[4]==b[3]
        and b[0]=='ば' and b[1].startswith('助詞:接続助詞')
        and a[1].startswith(('動詞','形容詞','助動詞')) and a[6]!='仮定形')


@lru_cache(maxsize=_cache_size(4096))
def changed_modern_ba_allowed(original,changed):
    from morphology import tokenize
    from difflib import SequenceMatcher
    parts=tokenize(changed)
    blocks=None
    for left,right in zip(parts,parts[1:]):
        a=(left.surface,left.pos+':'+left.pos_sub,left.reading,left.start,left.end,left.has_reading,left.infl_form)
        b=(right.surface,right.pos+':'+right.pos_sub,right.reading,right.start,right.end,right.has_reading,right.infl_form)
        if not modern_ba_mismatch(a,b):continue
        if blocks is None:blocks=SequenceMatcher(None,original,changed,autojunk=False).get_matching_blocks()
        # A new neighboring repair does not rewrite an original literary link.
        if any(y<=left.start and right.end<=y+n for x,y,n in blocks):continue
        return False
    return True


@lru_cache(maxsize=_cache_size(4096))
def changed_conjunctive_case_allowed(changed,start,end):
    """48-AIH: a changed native te/de clause is not a direct object noun.

    Follow its own contiguous verb/auxiliary chain past the edit boundary.
    An independently attested nominal reading such as きって takes priority
    over an accidental verb split. Unchanged other clauses are not judged.
    This validates candidates; it does not create a source anomaly.
    """
    if 'を' not in changed:return True
    from morphology import tokenize
    from reading_segments import native_nominal_phrase_faces
    parts=tokenize(changed)
    for i,(left,right) in enumerate(zip(parts,parts[1:])):
        if not (left.has_reading and right.has_reading and left.end==right.start
                and left.surface in ('て','で') and left.pos=='助詞'
                and left.pos_sub=='接続助詞' and right.surface=='を'
                and right.pos=='助詞' and right.pos_sub.startswith('格助詞')):continue
        head=i
        while head and parts[head-1].end==parts[head].start:
            previous=parts[head-1]
            if not (previous.has_reading and previous.pos in ('動詞','助動詞')):break
            head-=1
        if not (parts[head].start<end and start<right.end):continue
        # A bound verb inside this chain cannot lend a noun homophone
        # to the whole phrase (きえ + い + て is not the noun 射手).
        if head<i and native_nominal_phrase_faces(changed[parts[head].start:left.end]):continue
        return False
    return True


def desiderative_aux_mismatch(a,b):
    """Native euphonic stems cannot host the desiderative auxiliary tai."""
    if (min(len(a),len(b))<7 or not a[5] or not b[5] or a[4]!=b[3]
            or not a[1].startswith('動詞:') or a[6]!='連用タ接続'
            or not b[1].startswith('助動詞')):
        return False
    from morphology import dictionary_inflections
    if not any(pos.startswith('助動詞,') and base=='たい'
               and form==b[6] and reading==b[2]
               for pos,form,base,reading in dictionary_inflections(b[0]) or ()):
        return False
    role=a[1].replace(':',',')+','
    forms=tuple(row for row in dictionary_inflections(a[0]) or ()
                if row[0].startswith(role) and row[3]==a[2])
    return (any(form==a[6] for pos,form,base,reading in forms)
            and not any(form=='連用形' for pos,form,base,reading in forms))


def desiderative_source_mismatch(text,a,b):
    """A following small vowel/glide still belongs to the source kana run."""
    return (desiderative_aux_mismatch(a,b)
            and not (b[4]<len(text) and text[b[4]] in 'ゃゅょぁぃぅぇぉャュョァィゥェォ'))


def noncontinuative_independent_verb_mismatch(a,b):
    """An attested non-continuative cannot directly compose an independent verb.

    Check native paradigms and same-surface alternatives, not merely the
    best tokenization. Unclassified/classical forms are not negative proof.
    """
    if (len(a)<7 or len(b)<7 or not a[5] or not b[5] or a[4]!=b[3]
            or a[1]!='動詞:自立' or b[1]!='動詞:自立'
            or not a[6].startswith(('未然','体言接続特殊'))):return False
    from morphology import dictionary_paradigms,dictionary_inflections
    rows=[row for row in dictionary_paradigms(a[0]) or () if row[4]==a[2]]
    modern=[row for row in rows if row[0].startswith('動詞,')
            and row[1].startswith(('五段','一段','サ変','カ変'))]
    if not modern or any(not row[2].startswith(('未然','体言接続特殊')) for row in modern):return False
    if any(not row[0].startswith('動詞,') or not row[1].startswith(('五段','一段','サ変','カ変'))
           for row in rows):return False
    return not any(pos.startswith('動詞,') and rd==a[2]+b[2]
                   for pos,form,base,rd in dictionary_inflections(a[0]+b[0]) or ())


def renyou_stray_noun_mismatch(a,b,line_end=False):
    """動詞の連用形に、語にならない名詞が直に続く（寝クス・出かけ牟田・寝麻酔で行が終わる）。

    連用形の後ろは 助動詞・助詞・動詞・接尾 か、連用形が名詞になった複合語
    （打ち間違い・開き括弧）。後ろがカタカナの名詞・固有名詞・行の最後の名詞で、
    続けても1語として在らないときだけ見る。
    """
    if (len(a)<7 or a[4]!=b[3] or a[1]!='動詞:自立' or a[6]!='連用形'):return False
    bp=b[1] or ''
    if not bp.startswith('名詞') or bp.startswith(('名詞:接尾','名詞:非自立','名詞:数','名詞:代名詞')):return False
    import re
    # かなだけの並びは解析が無理に切る（し＋ょくじちゅう）ので、後ろはカタカナか漢字の入った名詞に限る
    if re.fullmatch(r'[ぁ-ゖー]+',b[0] or ''):return False
    if not (re.fullmatch(r'[ァ-ヺ][ァ-ヺー]*',b[0] or '') or '固有名詞' in bp or line_end):return False
    # 行の最後というだけで見る所で、後ろが漢字1字の普通名詞なら、連用形＋1字の名詞の複合語（伸ばし＋棒・書き＋方・
    # 揚げ＋物）。切れ端と見ない（2026-11-17 補正担当、うに: 以前紫の無かった 伸ばし棒）。CN_RENYOU_ONE_KANJI_TAIL=0 で前のまま
    import os as _os
    if (line_end and not re.fullmatch(r'[ァ-ヺ][ァ-ヺー]*',b[0] or '') and '固有名詞' not in bp
            and re.fullmatch(r'[一-鿿]',b[0] or '') and _os.environ.get('CN_RENYOU_ONE_KANJI_TAIL')!='0'):return False
    import seed_japanese
    return not seed_japanese.is_unit((a[0] or '')+(b[0] or ''))


def _compound_renyou_head(toks, i):
    """toks[i] が複合動詞の連用形か（前の字句も動詞の連用形で続く・打ち＋違え、または1字句に漢字の塊が2つ・巻き込み）。"""
    import re
    a = toks[i]
    if len(re.findall(r'[一-鿿々]+', a[0] or '')) >= 2:
        return True
    if i > 0:
        p = toks[i - 1]
        return len(p) >= 7 and p[4] == a[3] and (p[1] or '').startswith('動詞') and p[6] == '連用形'
    return False


def renyou_stray_noun_spans(text, tokenize_fn):
    """`renyou_stray_noun_mismatch` の当たる範囲 (始まり, 終わり) の並び。

    直しの手がかりには渡さない（渡すと 掃除をし羽田→掃除を舌 のような
    読み直しを呼ぶ）。直せずに残った行へ紫だけを足すのに使う。
    """
    if not text or tokenize_fn is None:
        return []
    try:
        toks = list(tokenize_fn(text))
    except Exception:
        return []
    out = []
    import re
    for i in range(len(toks) - 1):
        last = all((t[1] or '').startswith('記号') for t in toks[i + 2:])
        if last and _compound_renyou_head(toks, i) and not re.fullmatch(r'[ァ-ヺ][ァ-ヺー]*', toks[i + 1][0] or '') \
                and '固有名詞' not in (toks[i + 1][1] or ''):
            # 複合動詞の連用形（巻き込み・打ち＋違え）は名詞になり、後ろの名詞と複合語を作る（巻き込み補正・
            # 書き換え処理）。行の最後の名詞というだけでは切れ端と見ない（2026-10-30・補正担当）
            continue
        if i > 0 and toks[i - 1][4] == toks[i][3] and (toks[i - 1][1] or '').startswith(('形容詞', '接頭詞')) \
                and re.fullmatch(r'[一-鿿々]+', toks[i - 1][0] or ''):
            # 形容詞の語幹・接頭詞（漢字だけ）＋動詞の連用形は名詞の複合語（浅＋煎り・固＋茹で・高＋跳び）で、後ろの名詞と
            # 複合語を作る（2026-10-31・補正担当）
            continue
        # 後ろの片仮名の名詞が3字以上の表の語で、その後ろが する の活用・助詞なら、読点を省いた連用中止
        # （数字を入れ、エンターしたら）。寝クス（2字）・出かけ牟田（漢字）は今のまま（2026-11-20 補正担当、
        # うに 誤判定タブの正しい文。判断 POLICY.md J）。CN_RENYOU_KATA_CLAUSE=0 で前のまま
        if (__import__('os').environ.get('CN_RENYOU_KATA_CLAUSE') != '0' and i + 2 < len(toks)
                and re.fullmatch(r'[ァ-ヺ][ァ-ヺー]{2,}', toks[i + 1][0] or '') and _unit_word(toks[i + 1][0])
                and ((toks[i + 2][1] or '').startswith('助詞')
                     or ((toks[i + 2][1] or '').startswith('動詞') and (toks[i + 2][0] or '')[:1] in 'しすせさ'))):
            continue
        if renyou_stray_noun_mismatch(toks[i], toks[i + 1], last):
            out.append((toks[i][3], toks[i + 1][4]))
    return out


def _unit_word(face):
    try:
        import seed_japanese
        return seed_japanese.is_unit(face) is True
    except Exception:
        return False


def stray_katakana_letter_spans(text):
    """ひらがなの直後に、カタカナが1字だけ挟まる・行の最後に付く所（降るラ沿い・送っフ）。

    カタカナ1字の語は、記号や行頭の後ろ（イ形容詞・サ変）か、話し言葉の終わり（だよネ）にしか
    立たない。ひらがなに続く1字で、後ろがひらがなか行の最後なら、打った読みの切れ端。
    """
    out = []
    n = len(text or '')
    for i in range(1, n):
        c = text[i]
        if not ('ァ' <= c <= 'ヺ') or c == 'ヶ':
            continue
        if not ('ぁ' <= text[i - 1] <= 'ゖ'):
            continue
        nxt = text[i + 1] if i + 1 < n else ''
        if nxt and (('ァ' <= nxt <= 'ヺ') or nxt == 'ー'):
            continue
        if not nxt:
            if c in 'ネヨナゾワサ':
                continue
        elif not ('ぁ' <= nxt <= 'ゖ'):
            # 後ろが漢字なら記号の名前（イ形容詞とナ形容詞）のことがあるので見ない
            continue
        if _katakana_letter_named(text, i):
            continue
        out.append((i, i + 1))
    return out


def _katakana_letter_named(text, i):
    """カタカナ1字 text[i] が、格助詞・係助詞（が・は・を・も）の後ろで、行の最後か助詞（で・の・に・と・が・は・を・も）の
    前に立つ（語尾がウ・語尾がウで終わる）。音や字を名指しした書き方で、打った読みの切れ端ではない（2026-12-07 補正担当、
    写しのタブの正しい文）。CN_KATA_LETTER_NAMED=0 で前のまま"""
    if os.environ.get('CN_KATA_LETTER_NAMED') == '0':
        return False
    nxt = text[i + 1] if i + 1 < len(text) else ''
    if nxt and nxt not in 'でのにとがはをも':
        return False
    try:
        from morphology import tokenize
        toks = list(tokenize(text))
    except Exception:
        return False
    p = next((t for t in toks if t.end == i), None)
    if p is None or p.pos != '助詞' or p.surface not in ('が', 'は', 'を', 'も') or i - p.start != 1:
        return False
    if nxt:
        q = next((t for t in toks if t.start == i + 1), None)
        if q is None or q.pos != '助詞':
            return False
    return True


def auxiliary_connection_mismatch(a,b,previous=None):
    """Reuse native grammar for both target ownership and its complete tail."""
    return bool(noncontinuative_independent_verb_mismatch(a,b)
        or causative_aux_mismatch(a,b)
        or passive_aux_mismatch(a,b)
        or auxiliary_te_mismatch(a,b)
        or desiderative_aux_mismatch(a,b)
        or completed_tsu_aux_mismatch(a,b)
        or orphan_sokuon_mismatch(a,b,previous)
        or orphan_case_leading_mismatch(a,b,previous)
        or (a[5] and b[5] and a[1].startswith('動詞')
            and b[1].startswith('動詞:非自立')
            and infl_mismatch(a,b,previous)))


@lru_cache(maxsize=_cache_size(4096))
def changed_auxiliary_chain_allowed(changed,start,end,original=None):
    """Validate changed native chains through their unchanged auxiliaries."""
    from morphology import tokenize
    parts=tokenize(changed)
    case_particles=('を','に','で','が','へ','と','は','も')
    matcher=None
    if original is not None:
        from difflib import SequenceMatcher
        matcher=SequenceMatcher(None,original,changed,autojunk=False)
        opcodes=matcher.get_opcodes()
        edits=[(c,d) for tag,a,b,c,d in opcodes if tag!='equal']
        def mapped_boundary(position,right=False):
            for tag,a,b,c,d in opcodes:
                if a<=position<=b:
                    if tag=='equal':return c+position-a
                    if position==a:return c
                    if position==b:return d
                    return d if right else c
            return len(changed)
        before_parts=tokenize(original);chains=[]
        # A broken native adjective/auxiliary seam owns its lexical head.
        # Repairing the attachment cannot invent an unrelated noun or verb.
        from morphology import dictionary_inflections
        for left,right in zip(before_parts,before_parts[1:]):
            if left.pos!='形容詞' or not left.has_reading or not right.has_reading:
                continue
            a=(left.surface,left.pos+':'+left.pos_sub,left.reading,left.start,left.end,True,left.infl_form)
            b=(right.surface,right.pos+':'+right.pos_sub,right.reading,right.start,right.end,True,right.infl_form)
            if not (negative_aux_mismatch(a,b,include_adjective=True)
                    or past_auxiliary_mismatch(a,b)):continue
            # An independently attested original modifier can end inside
            # the parser's apparent auxiliary. Its unchanged boundary owns
            # that prefix, not a fictitious adjective/negative attachment.
            # The remaining noun and every candidate chain are still checked.
            from reading_segments import native_adnominal_modifier_ranges
            if any(lo<=left.start and left.end<hi<right.end
                   and any(tag=='equal' and a0<=lo and hi<=b0
                           for tag,a0,b0,c,d in opcodes)
                   for lo,hi in native_adnominal_modifier_ranges(original)):
                continue
            if not any(tag!='equal' and (a0<right.end and left.start<b0
                       or a0==b0 and left.start<=a0<right.end)
                       for tag,a0,b0,c,d in opcodes):continue
            begin=mapped_boundary(left.start)
            candidate=next((t for t in parts if t.start==begin),None)
            if not candidate or not candidate.has_reading or candidate.pos!='形容詞':return False
            if candidate.infl_form=='ガル接続':
                # Keeping the lemma is insufficient when the proposal leaves
                # a bare adjective stem before a contracted te auxiliary.
                # Reuse the existing positive stem/tail grammar in this chain.
                edge=candidate.end
                for following in parts[parts.index(candidate)+1:]:
                    if following.start!=edge or not (following.pos=='助動詞'
                        or following.pos=='動詞' and following.pos_sub.startswith(('非自立','接尾'))
                        or following.pos=='名詞' and following.pos_sub.startswith('接尾')
                        or following.pos=='助詞' and following.pos_sub.startswith(('接続助詞','係助詞','終助詞'))):break
                    edge=following.end
                from contextual_repair import _allows_grammatical_tail
                forms=tuple(row for row in dictionary_inflections(candidate.surface) or ()
                            if row[0].startswith('形容詞,') and row[1]==candidate.infl_form
                            and row[3]==candidate.reading)
                if not _allows_grammatical_tail(forms,changed[candidate.end:edge],
                                               candidate.reading,candidate.surface):return False
            if candidate.base_form==left.base_form:continue
            # Kana and its native spelling can name the same lexical head.
            # Written homophones do not silently change an existing meaning.
            if any('一'<=c<='鿿' for c in left.base_form):return False
            original_readings={rd for pos,form,base,rd in dictionary_inflections(left.base_form) or ()
                               if pos.startswith('形容詞,') and form=='基本形'}
            candidate_readings={rd for pos,form,base,rd in dictionary_inflections(candidate.base_form) or ()
                                if pos.startswith('形容詞,') and form=='基本形'}
            if not original_readings.intersection(candidate_readings):return False
        for tag,a,b,c,d in opcodes:
            if tag=='equal':continue
            affected=[t for t in before_parts if t.start<b and a<t.end
                      or a==b and t.start<=a<t.end]
            left=min([c]+[mapped_boundary(t.start) for t in affected])
            right=max([d]+[mapped_boundary(t.end,True) for t in affected])
            chains.append((left,right))
    else:edits=chains=[(start,end)]
    from particle_frames import nominalized_existential_case_frames
    if original is not None:
        # Changing a preceding verb cannot hide the same faulty case/aru
        # attachment by making the parser reinterpret that verb as a noun.
        blocks=matcher.get_matching_blocks()
        for frame in nominalized_existential_case_frames(original):
            for block in blocks:
                if not (block.a<=frame['nominal_start'] and frame['end']<=block.a+block.size):continue
                a=mapped_boundary(frame['start']);z=mapped_boundary(frame['end'],True)
                if any(c<z and a<d or c==d and a<=c<z for c,d in edits):return False
    if any(a<frame['end'] and frame['start']<z or a==z and frame['start']<=a<frame['end']
           for frame in nominalized_existential_case_frames(changed) for a,z in edits):
        return False
    from particle_frames import unheaded_nominalizer_frames
    if any(a<frame['end'] and frame['start']<z or a==z and frame['start']<=a<frame['end']
           for frame in unheaded_nominalizer_frames(changed) for a,z in edits):
        return False
    mismatches=[]
    # Use each actual edit to locate its chain, not just the immediately
    # overlapping pair. A bad ます+です or つ+た can remain beyond the edit
    # while belonging to that same changed predicate. Separate clauses stop it.
    for begin,finish in chains:
        hit=[i for i,t in enumerate(parts) if t.start<finish and begin<t.end
             or begin==finish and t.start<=begin<t.end]
        if not hit:continue
        lo=max(0,hit[0]-1);hi=hit[-1]+1
        while hi<len(parts) and parts[hi-1].end==parts[hi].start:
            t=parts[hi]
            # The unchanged native suru form verbalizes the edited noun.
            # Its self-standing POS must not end the affected chain before
            # the very auxiliaries being validated. This proves no meaning
            # or noun+verb acceptability; it only retains the grammar check.
            from morphology import native_suru_form
            nominal_suru=(parts[hi-1].has_reading and parts[hi-1].pos=='名詞'
                and t.has_reading and t.pos=='動詞' and t.pos_sub=='自立'
                and t.base_form=='する'
                and native_suru_form(t.surface,t.infl_form,t.reading,False))
            if not (t.pos=='助動詞' or t.pos=='動詞' and t.pos_sub.startswith(('非自立','接尾'))
                    or nominal_suru
                    or t.pos=='助詞' and ('接続助詞' in t.pos_sub or '終助詞' in t.pos_sub)):break
            hi+=1
        # Retain a terminal best-parse conjunction only when its exact
        # native pieces continue this same polite auxiliary. A real next
        # clause, comma, quoted tail or another column supplies no scope.
        if (hi<len(parts) and parts[hi-1].end==parts[hi].start
                and parts[hi].pos=='接続詞'
                and not changed[parts[hi].end:].strip('。．.!！?？')):
            hi+=1
        native=[]
        for t in parts[lo:hi]:
            row=(t.surface,t.pos+(':'+t.pos_sub if t.pos_sub else ''),t.reading,
                 t.start,t.end,t.has_reading,t.infl_form)
            split=(_terminal_polite_auxiliary_parts(native[-1],row)
                   if native and t.pos=='接続詞'
                   and not changed[t.end:].strip('。．.!！?？') else ())
            native.extend(split or (row,))
        mismatches.extend((a[3],b[4]) for i,(a,b) in enumerate(zip(native,native[1:]))
            if auxiliary_connection_mismatch(a,b,native[i-1] if i else None)
            or past_auxiliary_mismatch(a,b,include_finite_verbs=True,include_adjective_forms=True) or volitional_auxiliary_mismatch(a,b)
            or finite_copula_aux_mismatch(a,b,native[i-1] if i else None)
            or negative_aux_mismatch(a,b) or polite_aux_mismatch(a,b,
                native[:i] if a[1].startswith('助動詞') else None))
    # An unknown best-parse token can swallow a known noun+ます. Original
    # case edges expose the same candidate seam for wide and narrow edits;
    # internal edges of known lexical words are never reopened here.
    edges=set()
    if matcher is not None and any(not t.has_reading and 'ま' in t.surface for t in parts):
        from reading_segments import native_case_positions
        blocks=matcher.get_matching_blocks()
        for position in native_case_positions(original,particles=case_particles):
            block=next((b for b in blocks if b.a<=position<b.a+b.size),None)
            if block is not None:edges.add(block.b+position-block.a+1)
    elif original is None and changed[end:].startswith('ま'):
        edges.add(start)
    for edge in edges:
        if not any(not t.has_reading and t.start<=edge<t.end for t in parts):continue
        local=tokenize(changed[edge:])
        if len(local)<2 or local[0].start!=0:continue
        a,b=((t.surface,t.pos+(':'+t.pos_sub if t.pos_sub else ''),t.reading,
              edge+t.start,edge+t.end,t.has_reading,t.infl_form) for t in local[:2])
        if original is None and a[4]!=end:continue
        if not any(c<b[4] and a[3]<d or c==d and a[3]<=c<b[4] for c,d in edits):continue
        if polite_aux_mismatch(a,b):mismatches.append((a[3],b[4]))
    if not mismatches:return True
    # An independently proved original-coordinate noun/case or full phrase
    # explains accidental native auxiliary parsing; an unproved tail does not.
    from reading_segments import (native_context_ranges,native_lexical_reading_faces,
        native_common_noun_reading,native_case_positions,native_nominal_case_boundary)
    proved=native_context_ranges(changed)
    cases=native_case_positions(changed,parts,case_particles)
    for a,b in mismatches:
        if any(lo<=a and b<=hi for lo,hi in proved):continue
        # 48-ANN / GPT-6 Astra / 2026-09-20: the complete native word
        # セレクション can be misparsed as several verbs in kana. The same
        # lexical-reading proof already used by moved-word boundaries owns
        # only its own internal seam, never a following malformed auxiliary.
        lo=a;hi=b
        kana=lambda char:'ぁ'<=char<='ゖ' or char=='ー'
        while lo and kana(changed[lo-1]):lo-=1
        while hi<len(changed) and kana(changed[hi]):hi+=1
        # A noun found only inside an unexplained kana word does not
        # establish a new word onset. Use the run edge or an actual native
        # nominal particle; a proved complete context is handled above.
        previous=next((t for t in parts if t.end==lo),None)
        run_edge=(lo==0 or previous is not None and previous.has_reading and (
            previous.pos in ('副詞','感動詞','接続詞','記号')
            or previous.pos=='名詞' and previous.pos_sub=='副詞可能'))
        lefts=sorted(({lo} if run_edge else set())|{t.end for t in parts
            if lo<=t.end<=a and t.has_reading and t.pos=='助詞'
            and t.pos_sub.startswith(('格助詞','係助詞','連体化'))})
        rights=[t.end for t in parts if b<=t.end<=hi]
        if any(native_lexical_reading_faces(changed[left:right])
               for left in reversed(lefts) for right in rights):continue
        # The same native genitive proof can expose の when the best
        # parse swallowed it into a verb (昨日 + のせ + ...). The right
        # word itself, rather than a suffix inside it, must cover the seam.
        from reading_segments import native_genitive_nominal_splits
        nominal_left=min([lo]+[t.start for t in parts if t.has_reading
            and t.pos=='名詞' and t.start<lo<=t.end])
        if any(nominal_left+cut+1<=a and native_lexical_reading_faces(
                changed[nominal_left+cut+1:right])
                for right in rights
                for cut,parents,heads in native_genitive_nominal_splits(changed[nominal_left:right])):
            continue
        # An unknown native token may swallow a real noun's final kana
        # and its case. Reuse that same exact noun/case projection rather
        # than inventing a lexical boundary inside the unknown fragment.
        nominal_cover=False
        for left in reversed(lefts):
            for right in cases:
                if not b<=right<=hi:continue
                word=changed[left:right]
                faces=tuple(face for face in native_lexical_reading_faces(word)
                            if native_common_noun_reading(face,word))
                if faces and native_nominal_case_boundary(changed,parts,right,changed[right],faces) is not None:
                    nominal_cover=True;break
            if nominal_cover:break
        if nominal_cover:continue
        return False
    return True


def completed_tsu_aux_mismatch(a,b):
    """The actual perfective auxiliary つ requires a continuative form.

    Evidence: School-Net, 古文 第2章「連用形接続の助動詞②」,
    https://www.gakko-net.co.jp/print/pdf/kobun_2_2_q.pdf
    48-ANV: the same native continuative requirement applies after
    auxiliaries too; past き has no such form. This candidate/positive
    predicate proof does not widen the separate source-anomaly ownership.
    Native lexical alternatives and unknown forms remain unclassified.
    """
    if (min(len(a),len(b))<7 or not a[5] or not b[5] or a[4]!=b[3]
            or b[0]!='つ' or not b[1].startswith('助動詞')
            or not a[1].startswith(('動詞','助動詞')) or a[6]=='連用形'):
        return False
    from morphology import dictionary_inflections
    if not any(p.startswith('助動詞,') and base=='つ' and form==b[6] and rd==b[2]
               for p,form,base,rd in dictionary_inflections(b[0]) or ()):
        return False
    # A native auxiliary pair remains inside the verb chain. The open
    # adjective stem きつ cannot replace that chain's past き + perfective つ.
    # Whole lexical words retain the common word-boundary validation.
    if a[1].startswith('動詞') and (dictionary_inflections(a[0]+b[0])
                                  or _kana_nominal_alternative(a[0]+b[0])):
        return False
    return native_tsu_connection(a) is False


def completed_tsu_source_mismatch(a,b,previous=None,following=None):
    """A guessed auxiliary inside an unknown kana noun is not source proof.

    Keep the inflection check shared, but require a written verb or an
    actual case-owned predicate ending before declaring source text odd.
    """
    if not a[1].startswith('動詞') or not completed_tsu_aux_mismatch(a,b):return False
    auxiliary=bool(following and len(following)>=7 and following[3]==b[4]
        and following[5] and following[1].startswith('助動詞'))
    if (following is not None and following[3]==b[4]
            and not following[1].startswith('記号') and not auxiliary):
        return False
    written=any('一'<=c<='鿿' for c in a[0])
    case_owned=bool(previous and previous[4]==a[3] and previous[5]
        and previous[1].startswith(('助詞:格助詞','助詞:係助詞')))
    # A native geminated continuative followed by an actual auxiliary
    # supplies inflection evidence even in a subjectless relative clause.
    # An ordinary kana noun fragment has no such small-tsu paradigm.
    euphonic=bool(auxiliary and a[6]=='連用タ接続' and a[0].endswith('っ'))
    return written or case_owned or euphonic


def native_tsu_connection(a):
    """Positive native attachment, shared with candidates retaining source つ."""
    if len(a)<7 or not a[5]:return None
    if not a[1].startswith(('動詞','助動詞')):return False
    from morphology import dictionary_inflections
    role=a[1].replace(':',',')+','
    forms=tuple(row for row in dictionary_inflections(a[0]) or ()
                if row[0].startswith(role) and row[3]==a[2])
    if not forms or not any(form==a[6] for pos,form,base,rd in forms):return None
    return any(form=='連用形' for pos,form,base,rd in forms)


def repeated_polite_aux_mismatch(previous, a, b):
    """48-ACP: a polite まして connective cannot directly take another ます.

    Ordinary してます contracts している and remains valid. Require the
    actual contiguous native auxiliary/particle/auxiliary roles so quoted
    words, lexical まして, and separate clauses are not this construction.
    """
    if (previous is None or min(len(previous),len(a),len(b))<7
            or not all(t[5] for t in (previous,a,b))
            or previous[4]!=a[3] or a[4]!=b[3]
            or previous[0]!='まし' or previous[6]!='連用形'
            or not previous[1].startswith('助動詞')
            or a[0]!='て' or not a[1].startswith('助詞:接続助詞')
            or not b[1].startswith('助動詞')
            or b[0] not in ('ます','まし','ませ','ましょ')):
        return False
    from morphology import dictionary_inflections
    return all(any(pos.startswith('助動詞,') and base=='ます' and rd==t[2]
                   and form==t[6] for pos,form,base,rd in dictionary_inflections(t[0]) or ())
               for t in (previous,b))


def polite_aux_mismatch(a, b, preceding=None):
    """48-XY: 丁寧のますは動詞の連用形に接続する。

    活用した表記の辞書別解まで確かめる。名詞のまま直結した形や
    基本形/音便形の接続を、候補の有無とは独立に調べる。
    設計/反証: GPT-6、2026-09-11。
    """
    if (min(len(a),len(b))<7 or not a[5] or not b[5] or a[4]!=b[3]
            or not b[1].startswith('助動詞') or b[0] not in ('ます','まし','ませ','ましょ')
            or not a[1].startswith(('名詞','動詞','形容詞','助動詞','助詞'))):
        return False
    if a[1].startswith('助詞:'):
        # Only native connective te/de can contract the aspect auxiliary.
        # Case, topic and final particles do not provide a continuative host.
        # Require the actual particle role, reading and auxiliary inflection.
        if a[1].startswith('助詞:接続助詞') and a[0] in ('て','で'):return False
        from morphology import dictionary_inflections
        if not a[1].startswith('助詞:接続助詞'):
            # A kana verb can be fragmented into final particles. Establish
            # its whole original host at the actual preceding case/clause
            # boundary before treating the pair as a syntax contradiction.
            if preceding is None:return False
            host=[a]
            for token in reversed(preceding):
                if token[4]!=host[0][3]:return False
                if (token[1].startswith('記号') or
                        token[1].startswith(('助詞:格助詞','助詞:係助詞'))):break
                if not all('ぁ'<=c<='ゖ' or c=='ー' for c in token[0]):return False
                host.insert(0,token)
            reading=''.join(token[0] for token in host)
            from reading_segments import native_continuative_reading_faces
            if native_continuative_reading_faces(reading):return False
        role=a[1].replace(':',',')+','
        return (any(pos.startswith(role) and rd==a[2]
                    for pos,form,base,rd in dictionary_inflections(a[0]) or ())
                and any(pos.startswith('助動詞,') and base=='ます' and rd==b[2]
                        and form==b[6] for pos,form,base,rd in dictionary_inflections(b[0]) or ()))
    if a[1].startswith('動詞') and a[6]=='連用形':
        return False
    # かなで書いた一つの名詞を、語中のますだけで丁寧語と断定しない。
    # 活用の途中に現れる接尾動詞までこの別解で守ることはしない。
    if a[1].startswith(('名詞','助動詞','動詞:自立')) and _kana_nominal_alternative(a[0]+b[0]):
        # A local noun homophone cannot consume an auxiliary that is already
        # attached to its actual native irrealis host. Missing context keeps
        # the nominal alternative; neither a candidate nor an unknown token
        # proves an original negative connection.
        native_negative=False
        if preceding and a[1].startswith('助動詞'):
            host=preceding[-1]
            if (len(host)>=7 and host[5] and host[4]==a[3]
                    and 0<=host[3] and host[4]-host[3]==len(host[0])
                    and a[4]-a[3]==len(a[0]) and b[4]-b[3]==len(b[0])
                    and host[1].startswith('動詞') and host[6].startswith('未然')
                    and host[6]!='未然ウ接続'):
                from morphology import dictionary_inflections
                native_role=host[1].replace(':',',')+','
                native_negative=(any(pos.startswith(native_role) and form==host[6] and rd==host[2]
                    for pos,form,base,rd in dictionary_inflections(host[0]) or ())
                    and any(pos.startswith('助動詞,') and base=='ない' and form==a[6] and rd==a[2]
                    for pos,form,base,rd in dictionary_inflections(a[0]) or ())
                    and any(pos.startswith('助動詞,') and base=='ます' and form==b[6] and rd==b[2]
                    for pos,form,base,rd in dictionary_inflections(b[0]) or ()))
        if not native_negative:return False
    from morphology import dictionary_inflections
    forms=dictionary_inflections(a[0])
    if forms is None:
        return False
    # The native independent verb せ (する/未然ヌ接続) cannot borrow the
    # renyou entry of the homographic suffix せる. Keep dictionary variants
    # within the actual verb role and reading; missing evidence stays unknown.
    if a[1].startswith('動詞:'):
        role=a[1].replace(':',',')+','
        forms=tuple(row for row in forms if row[0].startswith(role) and row[3]==a[2])
        if not forms:
            return False
    # 48-AHI: an actual auxiliary cannot borrow an independent verb's
    # continuative form (文語なし / verb なす). Share this negative
    # evidence between original anomaly detection and candidate proof.
    if a[1].startswith('助動詞'):
        forms=tuple(row for row in forms if row[0].startswith('助動詞,') and row[3]==a[2])
        if not forms:return False
        # 48-AHN: IPADIC also labels ござる / ある as auxiliaries.
        # Accept their own verb-type continuative paradigm, not a
        # homographic independent verb or special polite/negative auxiliary.
        from morphology import dictionary_paradigms
        if any(pos.startswith('助動詞,') and kind.startswith(('五段・','一段','サ変・','カ変・'))
               and form=='連用形' and reading==a[2]
               for pos,kind,form,base,reading in dictionary_paradigms(a[0]) or ()):
            return False
    # サ変の「し」は未然形と連用形が同形。辞書の一部に未然形の項
    # しかなくても、原形がするで対応する既知語なら連用形を失わない。
    if any(pos.startswith('動詞,') and form=='未然形'
           and base.endswith('する') and a[0]==base[:-2]+'し'
           for pos,form,base,reading in forms):
        return False
    if any(form=='連用形' and (pos.startswith('動詞,') or
            (pos.startswith('助動詞,') and base in ('れる','られる','せる','させる')))
           for pos,form,base,reading in forms):
        return False
    # 48-CM: 五段動詞の仮定形（え段）は、辞書に無い可能動詞の連用形と
    # 同じ形（差し込め|ます＝差し込める＋ます・浮け|ます）。五段の
    # 自立動詞のときだけ、その活用表で確かめて丁寧のますを認める。
    if a[1].startswith('動詞:自立') and a[0][-1:] in _E_DAN_KANA:
        from morphology import dictionary_paradigms
        if any(pos.startswith('動詞,自立') and kind.startswith('五段')
               and form=='仮定形' and reading==a[2]
               for pos,kind,form,base,reading in dictionary_paradigms(a[0]) or ()):
            return False
    return True


def noun_past_aux_mismatch(a, b, text, dict_index=None):
    """名詞に過去の「た」が直結する誤解析。語の途中・記号の注記は除く。"""
    if len(a) < 5 or len(b) < 5:
        return False
    if not ((a[1] or '').startswith('名詞')
            and (b[1] or '').startswith('助動詞') and b[0] == 'た'):
        return False
    if not (any('ぁ' <= c <= 'ゖ' or '一' <= c <= '鿿' for c in a[0])
            or (a[0] and all(c == 'ー' for c in a[0]))):
        return False
    start, end = a[3], b[4]
    while start > 0 and ('ぁ' <= text[start - 1] <= 'ゖ' or text[start - 1] == 'ー'):
        start -= 1
    while end < len(text) and ('ぁ' <= text[end] <= 'ゖ' or text[end] == 'ー'):
        end += 1
    whole = text[start:end]
    # 長音だけのトークンは直前のかなと合わせて見る。記号単独の注記は除く。
    if not any('ぁ' <= c <= 'ゖ' or '一' <= c <= '鿿' for c in text[start:b[3]]):
        return False
    # 助詞が続いても、名詞＋たに誤分割された一語の境界を保つ。
    if whole in (_load() or ()) or text[a[3]:b[4]] in (_load() or ()):
        return False
    # 漢字の直後は送り仮名・活用末尾かもしれない。一語の読みとして
    # 保護するのは独立したかな列だけ（語の一部を人名の読みなどで守らない）。
    if (dict_index is not None and not (start > 0 and '一' <= text[start - 1] <= '鿿')
            and all('ぁ' <= c <= 'ゖ' or c == 'ー' for c in whole)):
        try:
            if dict_index.is_world_reading(whole):
                return False
        except Exception:
            pass
    return True


def native_final_particle_inside_link(a, b, following, prev=None, *, text="", parts=()):
    """A native connective keeps the preceding source inflection open.

    A terminal particle at an utterance boundary remains protected. Only
    an exact native written irrealis, a final particle, and a contiguous
    te/de connective share the existing inflection check for that link.
    """
    if (following is None or any(len(t)<7 or not t[5] for t in (a,b,following))
            or not a[1].startswith('動詞:自立') or not a[6].startswith('未然')
            or not any('一'<=c<='鿿' for c in a[0])
            or not any('ぁ'<=c<='ゖ' for c in a[0])
            or not b[1].startswith('助詞:終助詞')
            or following[0] not in ('て','で')
            or following[0]!=following[2]
            or not following[1].startswith('助詞:接続助詞')
            or a[4]!=b[3] or b[4]!=following[3]
            or any(t[4]-t[3]!=len(t[0]) for t in (a,b,following))):return False
    from morphology import dictionary_inflections
    if dictionary_inflections(a[0]+b[0]+following[0]):return False
    for t in (a,b,following):
        if not any(pos.startswith(t[1].replace(':',',')+',')
                   and ('' if form=='*' else form)==t[6] and reading==t[2]
                   for pos,form,base,reading in dictionary_inflections(t[0]) or ()):
            return False
    if not infl_mismatch(a,following,prev):return False
    # A real later clause proves that this connective has not closed an
    # utterance or a quoted/named expression. Keep the original column,
    # native analysis and readings; its meaning is not borrowed by a.
    from morphology import source_column_bounds,tokenize
    field=source_column_bounds(text,a[3],following[4])
    if not field or any(text[t[3]:t[4]]!=t[0] for t in (a,b,following)):return False
    start=following[4]
    if any(t[3]==start and t[0]=='から' for t in parts):
        # A temporal particle outside this same original te/de link may
        # precede the independently proved later clause. Bind both original
        # representations before sharing its boundary; never skip an
        # arbitrary token or use the later action as this one's meaning.
        from particle_frames import _native_te_kara_end
        native=tokenize(text)
        link=next((t for t in native if (t.start,t.end)==following[3:5]),None)
        if link is None:return False
        edge=_native_te_kara_end(text,link,native)
        if edge is None:return False
        members=[following]+[t for t in parts if start<=t[3] and t[4]<=edge]
        actual=[(t.surface,t.pos+(':'+t.pos_sub if t.pos_sub else ''),t.reading,
                 t.start,t.end,t.has_reading,t.infl_form)
                for t in native if following[3]<=t.start and t.end<=edge]
        if len(actual)!=2 or members!=actual:return False
        start=edge
    return native_original_following_clause(text,start,field[1],parts)


def native_original_following_clause(text,start,field_end,parts,*,standalone_only=False):
    """Share exact original clause members, without a new action meaning.

    The caller owns the preceding anomaly. This only proves the unchanged
    following clause, including its full finite tail and original column.
    """
    from morphology import source_column_bounds,tokenize,dictionary_inflections
    if not source_column_bounds(text,start,field_end):return False
    tail=text[start:field_end].rstrip('。！？.!?')
    end=start+len(tail)
    owned=[t for t in parts if start<=t[3] and t[4]<=end]
    if (not owned or owned[0][3]!=start or owned[-1][4]!=end
            or not all(t[5] for t in owned)
            or any(x[4]!=y[3] for x,y in zip(owned,owned[1:]))
            or ''.join(t[0] for t in owned)!=tail):return False
    native=[t for t in tokenize(text) if start<=t.start and t.end<=end]
    parsed=tokenize(tail)
    if len(owned)!=len(native) or len(native)!=len(parsed):return False
    for actual,original,cut in zip(owned,native,parsed):
        if (actual[0]!=original.surface or actual[2]!=original.reading
                or actual[3:5]!=(original.start,original.end)
                or actual[1]!=original.pos+(':'+original.pos_sub if original.pos_sub else '')
                or actual[6]!=original.infl_form
                or (original.surface,original.reading,original.pos,original.pos_sub,
                    original.base_form,original.infl_form,original.has_reading,
                    original.start-start,original.end-start)
                !=(cut.surface,cut.reading,cut.pos,cut.pos_sub,cut.base_form,
                   cut.infl_form,cut.has_reading,cut.start,cut.end)):return False
    from reading_segments import native_written_relative_action
    from contextual_repair import _finite_written_predicate
    proof=() if standalone_only else native_written_relative_action(tail,allow_finite=True)
    if proof:
        if (_finite_written_predicate(proof[0])
                or _finite_written_predicate(tail)):return True
        # An action-noun proof names the native head, not its occupied
        # arguments. Retain that exact original head and check its own
        # full predicate suffix after the unchanged case/meaning proof.
        if any(head.pos=='名詞' and head.pos_sub=='サ変接続'
               and head.surface==proof[0]
               and _finite_written_predicate(tail[head.start:])
               for head in parsed):return True
    # A standalone native sahen + suru has no following argument whose
    # meaning needs to be inferred. Share its actual full inflection only
    # to locate this original boundary, never as a candidate sense proof.
    if len(native)<2:return False
    head,action=native[:2]
    if (head.pos!='名詞' or head.pos_sub!='サ変接続'
            or action.pos!='動詞' or action.pos_sub!='自立'
            or action.base_form!='する'
            or any(t.pos!='助動詞' for t in native[2:])
            or not any(pos.startswith('名詞,サ変接続,') and base==head.surface
                       and reading==head.reading
                       for pos,form,base,reading in dictionary_inflections(head.surface) or ())):
        return False
    from morphology import native_suru_form
    if not native_suru_form(action.surface,action.infl_form,action.reading,
                            allow_potential=False):return False
    forms=tuple(row for row in dictionary_inflections(action.surface) or ()
                if row[0].startswith('動詞,自立,') and row[1]==action.infl_form
                and row[2]=='する' and row[3]==action.reading)
    from contextual_repair import _allows_grammatical_tail
    return bool(_finite_written_predicate(tail) and _allows_grammatical_tail(
        forms,text[action.end:end],action.reading,action.surface))


def infl_mismatch(a, b, prev=None):
    """
    **前の語の活用形に、後ろの品詞が続けない**か（項目48-NT）。

    a, b は解析の語（7つ目に活用形が入っている形）。活用形が
    分からない環境（janome 無し・古い形）では**必ず False**。

        ほせ（未然レル接続）| い   ← `ほせい`（補正）が割れている
        こ（未然形）| て           ← `おくゆくこてい`
        かいせ（未然レル接続）| きか ← `かいせきかせなかせく`
        そも（未然ウ接続）| もそ    ← `そももそ`
    """
    if len(a) < 7:
        return False
    form = a[6] or ''
    # **(d) 直前が「数」なら見送る**（項目48-NZ(d)）。
    # 数の直後は助数詞なので、そこを用言と読んだ解析は壊れている:
    #     **1**つも動いていない  `つも` を 動詞:自立・未然ウ接続 と読む
    #     **2**つも残っている    （`一つも` は正しく 名詞:一般 になる
    #                             ので、**半角数字のときだけ**起きる）
    # 同じ事実は 48-NO（`_preceded_by_digit`）でも使っている。
    if prev is not None and (prev[1] or '').startswith('名詞:数'):
        return False
    ok = _AFTER_INFL.get(form)
    if not ok:
        return False
    ap = a[1] or ''
    if form in _INFL_YOUGEN_ONLY and not (ap.startswith('動詞')
                                          or ap.startswith('形容詞')):
        return False
    bp = b[1] or ''
    if any(bp.startswith(x) for x in ok):
        return False
    if any(bp.startswith(x) for x in _INFL_SKIP_AFTER):
        return False
    # **(c) 文語の 未然形＋ば**（項目48-NZ(c)）。
    #     **急が**ば回れ ／ **思わ**ば通ず ／ **death**ば…
    # いまの日本語でも諺・言い回しとして生きている。
    if form.startswith('未然') and (b[0] or '') == 'ば':
        return False
    # 48-CM: 五段動詞の仮定形（え段）に助動詞が続く形は、辞書に無い
    # **可能動詞**（差し込める・浮ける）を解析が取り違えた形。可能動詞の
    # 連用形・未然形は同じ え段 なので、ます・た・ない が正しく続く
    # （`差し込め|ます` に紫が立ち、`仕込めます` へ化けていた）。
    if (form == '仮定形' and ap.startswith('動詞') and bp.startswith('助動詞')
            and (a[0] or '')[-1:] in _E_DAN_KANA
            and (b[0] or '') in _POTENTIAL_AUX_HEADS):
        return False
    return True


#: え段のかな（可能動詞の語尾）と、可能動詞の連用形・未然形に続く
#: 助動詞の頭（48-CM）。
_E_DAN_KANA = frozenset('えけげせぜてでねへべぺめれ')
_POTENTIAL_AUX_HEADS = frozenset(('ます', 'ませ', 'まし', 'ましょ', 'た', 'ない',
                                  'なかっ', 'なく', 'ず', 'ぬ', 'ん', 'たい', 'たかっ',
                                  # 終止・連体の る と仮定の れ（沿え|る・沿え|れば）。解析は文語の り と読む
                                  'る', 'れ'))


#: 副詞＋に のあとが名詞のとき、**その名詞が動詞句になれる**印
#: （項目48-NR）。`すぐに**確認**`（サ変）・`非常に**困難**`
#: （形容動詞語幹）は述語になるので自然。
_ADV_NI_OK_TAIL = ('サ変接続', '形容動詞語幹', '接尾', '非自立', '数')


def adverb_ni_dangling(spans, i):
    """
    **副詞＋に の後ろに用言が1つも無い**か（項目48-NR・2026-09-01・
    うにさんの指定）:

        「『そのままに市内』に焦点を当てます。**そのまま：副詞。
          に：格助詞。後ろに来るべき品詞は、主に動詞（または
          動詞句）**。『そのままに』全体が文中で副詞（連用修飾語）
          として機能するため、原則として後ろには動詞（用言）が
          配置されます。」

        そのままに**市内** → そのままに**しない**

    **素直に「に の後ろは用言」とすると反例が多い**（実機メモで実測）:

        完全に別物 ／ 非常に困難 ／ 急に雨が降る ／ すぐに確認

    3つ重ねると、うにさんの的だけが残る（1,791行で **2件・誤爆0**）:

        (a) 前が**もともとの副詞**（副詞:一般／副詞:助詞類接続）。
            `完全``非常``急` は 名詞:形容動詞語幹 なので外れる
        (b) 後ろの名詞が**動詞句になれない**
            （`確認``完了` はサ変＝述語になる。`市内` はならない）
        (c) **その先に用言が1つも無い**＝修飾する相手が居ない
            （`実際に横**に並んで**`・`すぐに元**に戻す**` は自然）

    `spans` は `[(始まり, 終わり, 語), ...]`、`i` は「に」の位置。
    """
    if i < 1 or i + 1 >= len(spans):
        return False
    a = spans[i - 1][2]
    n = spans[i][2]
    b = spans[i + 1][2]
    if n[0] != 'に' or not (n[1] or '').startswith('助詞'):
        return False
    if not (a[1] or '').startswith('副詞'):
        return False
    bp = b[1] or ''
    if not bp.startswith('名詞'):
        return False
    if any(k in bp for k in _ADV_NI_OK_TAIL):
        return False
    for _, _, u in spans[i + 1:]:
        if u[0] and u[0][0] in '、。，．\t':
            break
        q = u[1] or ''
        if (q.startswith('動詞') or q.startswith('形容詞')
                or q.startswith('助動詞')):
            return False
    return True


def odd_spans(text, tokenize_fn, reasons_out=None,
              store=None, dict_index=None, preserve_unknown_source=False):
    """
    **異様と見た範囲**（項目48-IR・画面で紫にする）。

    `is_odd_run` の対を、重なる・隣り合うものはつないで (始まり, 終わり)
    の並びにする。表が無い・解析できないときは []（意見なし）。

    `reasons_out` を渡すと、**どの対でその印が立ったか**を
    `(始まり, 終わり, 理由の言葉)` で積む（項目48-MD・2026-08-31。
    候補一覧の「－ 補正根拠 －」の1行目）。**繋ぐ前の対ごと**に積む
    ——繋いだあとの範囲では「何と何が続けて置けないのか」が消える。
    渡さなければ何もしない（**答えは1文字も変わらない**）。
    """
    spans = []
    reading_reasons = {}
    ime_display={}
    for _a, _b, s, e in is_odd_run(text, tokenize_fn, with_spans=True, complete_line=True,
                                   store=store, dict_index=dict_index,
                                   reading_reasons_out=reading_reasons,
                                   preserve_unknown_source=preserve_unknown_source,
                                   _ime_display_out=ime_display):
        reason=reading_reasons.get((s,e), f'「{_a}」と「{_b}」は続けて置けない')
        # Whole-context reading proof does not extend the original fault's color.
        if _a=='IME逆読み':s,e=ime_display.get((s,e),(s,e))
        if reasons_out is not None:
            reasons_out.append((s,e,reason))
        if spans and s <= spans[-1][1]:
            spans[-1] = (spans[-1][0], max(spans[-1][1], e))
        else:
            spans.append((s, e))
    spans = _omitted_particle_clear(text, spans, reasons_out)
    return _colloq_clear(text, spans, tokenize_fn, store, dict_index, preserve_unknown_source, reasons_out)


_NUMERAL_RUN = __import__('re').compile('[〇一二三四五六七八九十百千万]+[時分秒度階回人日月年枚個本円歳週]')


def _numeral_time_field(field):
    """IME の逆読みで異様と出た所が、漢数字＋助数詞（四時・三十五度・二階）を含み、それを除くと身近な漢字の語だけ
    （午後・毎朝）か何も残らない所か。漢数字の読みは揺れる（四時 よじ・よんじ）ので、逆読みの食い違いは打ち違いの
    跡ではない（2026-11-06 PC の正しい文 午後四時 の紫）。CN_ODD_NUMERAL_FIELD=0 で前のまま"""
    import os
    if os.environ.get('CN_ODD_NUMERAL_FIELD') == '0' or not _NUMERAL_RUN.search(field or ''):
        return False
    rest = _NUMERAL_RUN.sub(' ', field).split()
    try:
        import morphology as _m
        toks = list(_m.tokenize(field))
        for mt in _NUMERAL_RUN.finditer(field):
            before = [t for t in toks if t.end == mt.start()]
            # 数の直前に1字の漢字が付く（差十五度: 三 の打ち違い）なら数の崩れかもしれない
            if before and len(before[-1].surface) == 1 and '一' <= before[-1].surface <= '鿿':
                return False
        import ime_reconvert as _R
        import morphology
        for piece in rest:
            for t in morphology.tokenize(piece):
                if t.pos in ('助詞', '記号'):
                    continue
                if not all('一' <= c <= '鿿' for c in t.surface) or _R._rank(t.surface) >= _R.DOUBT:
                    return False
        return True
    except Exception:
        return False


def _omitted_particle_clear(text, spans, reasons_out):
    """話し言葉の助詞の省き（傘忘れた・何食べる・鍵持った: を が抜けた形）は正しい言い方。範囲が、身近な漢字の名詞
    （一般・代名詞）とすぐ後ろの身近な漢字の動詞の2語だけのとき、印にしない（2026-11-06 正しい文の紫）。
    珍しい語（加太つける）は今までどおり。CN_ODD_OMITTED_PARTICLE=0 で前のまま"""
    import os
    if not spans or os.environ.get('CN_ODD_OMITTED_PARTICLE') == '0':
        return spans
    try:
        import morphology
        import ime_reconvert as _R
        toks = list(morphology.tokenize(text))
    except Exception:
        return spans
    kan = lambda w: bool(w) and all('一' <= c <= '鿿' for c in w)
    keep, gone = [], []
    for sp in spans:
        inside = [t for t in toks if sp[0] < t.end and t.start < sp[1]]
        ok = False
        if len(inside) == 2 and inside[0].start == sp[0] and inside[1].start == inside[0].end:
            n_, v_ = inside
            ok = (n_.pos == '名詞' and (n_.pos_sub or '').split(':')[0] in ('一般', '代名詞') and kan(n_.surface)
                  and v_.pos == '動詞' and (v_.pos_sub or '').startswith('自立') and '一' <= v_.surface[:1] <= '鿿'
                  and _R._rank(n_.surface) < _R.DOUBT and _R._rank(v_.base_form or v_.surface) < _R.DOUBT)
        (gone if ok else keep).append(sp)
    if gone and reasons_out is not None:
        reasons_out[:] = [r for r in reasons_out if not any(g[0] <= r[0] and r[1] <= g[1] for g in gone)]
    return keep


# 話し言葉の縮まった形で、字数の変わらないもの（わか**んない**＝わからない）。元の形に戻すと印が消える範囲は印にしない
_COLLOQ_SAME_LEN = (('んない', 'らない'), ('んなかった', 'らなかった'))
_COLLOQ_BUSY = []


def _colloq_clear(text, spans, tokenize_fn, store, dict_index, preserve_unknown_source, reasons_out):
    import os
    if not spans or _COLLOQ_BUSY or os.environ.get('CN_ODD_COLLOQ') == '0':
        return spans
    alt, where = text, []
    for a, b in _COLLOQ_SAME_LEN:
        k = alt.find(a)
        while k >= 0:
            # 前が かな の語（わか・でき）の時だけ（漢字の後ろ: 分か**んない** も同じ）
            if k > 0 and alt[k - 1] not in '、。 　\t':
                alt = alt[:k] + b + alt[k + len(a):]
                where.append((k, k + len(a)))
            k = alt.find(a, k + 1)
    if not where:
        return spans
    _COLLOQ_BUSY.append(1)
    try:
        alt_spans = odd_spans(alt, tokenize_fn, None, store, dict_index, preserve_unknown_source)
    except Exception:
        return spans
    finally:
        _COLLOQ_BUSY.pop()
    keep = [sp for sp in spans
            if not (any(sp[0] < e and s < sp[1] for s, e in where)
                    and not any(sp[0] < e and s < sp[1] for s, e in alt_spans))]
    if reasons_out is not None and len(keep) != len(spans):
        gone = [sp for sp in spans if sp not in keep]
        reasons_out[:] = [r for r in reasons_out if not any(g[0] <= r[0] and r[1] <= g[1] for g in gone)]
    return keep


def _run_is_word(text, start, end):
    """位置 start〜end を含む漢字の連続（＋直後のかな2字まで）が表の語か。"""
    words = _WORDS
    if not words:
        return False
    kanji = lambda c: '一' <= c <= '鿿'
    # **送り仮名を挟む複合語そのもの**（貼り付け・打ち間違い）も表の語
    # （項目48-CE・2026-10-11）。解析は `貼り|付け` と割るが、その対の
    # 範囲がちょうど表の語なら、並びは異様ではない。
    # ただし前に漢字が続くなら、その漢字の連続ごと下で見る（`号し` が表に
    # 在っても `田部井号し` は無い・2026-10-30 補正担当）
    if text[start:end] in words and not (start > 0 and kanji(text[start - 1])):
        return True
    rs, re_ = start, end
    while rs > 0 and kanji(text[rs - 1]):
        rs -= 1
    while re_ < len(text) and kanji(text[re_]):
        re_ += 1
    run = text[rs:re_]
    from semantic_roles import is_nominal_coordination
    if is_nominal_coordination(run):
        return True
    if run in words:
        return True
    tail = ''
    for ch in text[re_:re_ + 2]:
        if not ('ぁ' <= ch <= 'ん'):
            break
        tail += ch
        if (run + tail) in words:
            return True
    return False


if __name__ == '__main__':
    print(__doc__)
    print(stats())


def structural_anomaly_in_range(text,start,end,tokenize,store=None,dict_index=None):
    """48-ZI: use the same original-coordinate structural check after substitution.

    This is the existing grammar, not a new anomaly rule or a word-frequency
    decision. The lexical join heuristic remains excluded as in the repair
    candidate validator. Only the affected range is examined.
    """
    return any(a<end and start<b for _,_,a,b in is_odd_run(
        text,tokenize,with_spans=True,store=store,dict_index=dict_index,
        skip_join=True,complete_line=True))


def preserves_bound_verb(source,source_end,changed,changed_end,tokenize):
    """48-ZK: preserve a native unchanged bound verb at the replacement edge.

    GPT-6 / 2026-09-11. A compound such as 読み直す may become one native
    token after conversion. It remains verbal; a noun followed by a newly
    independent 直す does not retain the original grammatical attachment.
    """
    if tokenize is None:
        return True
    # SR-A/D: a native kana predicate remains one lexical unit even if the
    # original tokenizer cut its noun head. Do not turn 確認's reading into
    # another noun while leaving its にんできます fragment outside the edit.
    import re
    from reading_segments import completed_sahen_reading
    original=list(tokenize(source) or ())
    for match in re.finditer(r'[ぁ-ゖー]+',source):
        # A kana run that begins inside a written word (the く of 書く in
        # 書くなんして) is that word's okurigana plus what follows, not the
        # reading of a suru-noun; only a run starting at a word boundary can be.
        if any(len(t)>=5 and t[3]<match.start()<t[4] for t in original):
            continue
        if match.start()<source_end<match.end() and completed_sahen_reading(match.group()):
            before=source[match.start():source_end]
            after=source[source_end:match.end()]
            if (changed[changed_end:changed_end+len(after)]==after
                    and changed[max(0,changed_end-len(before)):changed_end]!=before):
                # A whole same-reading action may change spelling while
                # retaining its original suru chain. A fragment inside the
                # original noun still cannot supply this lexical boundary.
                from reading_segments import native_bare_action_faces
                from morphology import native_spelling_only
                from contextual_repair import _productive_predicate
                head=changed[match.start():changed_end]
                if (source[:match.start()]==changed[:match.start()]
                        and head in native_bare_action_faces(before)
                        and native_spelling_only(before,head)
                        and _productive_predicate(head+after,head)):
                    continue
                return False
    # A retained native te/de link also needs a predicate after a head edit.
    # Trim a repeated suffix only to locate the effective edit edge; the
    # original replacement coordinates and bound-verb check stay unchanged.
    left,right=source_end,changed_end
    while left and right and source[left-1]==changed[right-1]:
        left-=1;right-=1
    from contextual_repair import _modern_te_allowed,_productive_predicate
    for head,link in zip(original,original[1:]):
        if not (head[3]<left<=head[4] and head[4]==link[3]
                and head[5] and head[1].startswith('動詞:')
                and link[5] and link[1].startswith('助詞:接続助詞')
                and link[0] in ('て','で')
                and _modern_te_allowed(head[0],head[2],link[0]) is True):continue
        mapped=right+link[3]-left;finish=mapped+len(link[0])
        if changed[mapped:finish]!=link[0]:continue
        new_parts=list(tokenize(changed) or ())
        new_head=next((t for t in new_parts if t[4]==mapped),None)
        new_link=next((t for t in new_parts if t[3]==mapped and t[4]==finish),None)
        if (not new_head or not new_link or not new_head[5]
                or not _productive_predicate(changed[new_head[3]:finish],new_head[0],
                                             before=changed[:new_head[3]])):
            return False
    following=next((t for t in original if t[3]==source_end),None)
    previous=next((t for t in reversed(original) if t[4]==source_end),None)
    if (not following or not previous or len(following)<7 or len(previous)<7
            or not following[5] or not previous[5]
            or not following[1].startswith('動詞:非自立')
            or not previous[1].startswith('動詞') or previous[6]!='連用形'):
        return True
    from morphology import dictionary_inflections
    def native(t,prefix):
        return any(p.startswith(prefix) and f==t[6] and r==t[2]
                   for p,f,b,r in dictionary_inflections(t[0]) or ())
    if not native(following,'動詞,非自立,') or not native(previous,'動詞,'):
        return True
    # This check applies to the literal suffix that was outside the edit.
    size=following[4]-following[3]
    if changed[changed_end:changed_end+size]!=following[0]:
        return True
    for t in tokenize(changed) or ():
        if len(t)<7 or not t[5]:
            continue
        if t[3]==changed_end and t[1].startswith('動詞:非自立'):
            return native(t,'動詞,非自立,')
        if t[3]<changed_end and changed_end+size<=t[4] and t[1].startswith('動詞'):
            return native(t,'動詞,')
    return False


def preserves_completed_modifier(source,source_start,changed,changed_start,changed_end,tokenize):
    """48-ZX: a preserved finite modifier cannot directly modify a new verb.

    GPT-6 / 2026-09-11. The original native form supplies the left boundary.
    A new analysis which splits that form into fillers is not evidence for
    an unrelated predicate immediately after it. Nominal homographs remain
    possible; a wider repair can include the apparent modifier itself.
    """
    if tokenize is None:
        return True
    from contextual_repair import _completed_predicate_token
    previous=next((t for t in reversed(list(tokenize(source) or ()))
                   if t[4]==source_start),None)
    if not previous or not _completed_predicate_token(previous):
        return True
    size=previous[4]-previous[3]
    if changed_start<size or changed[changed_start-size:changed_start]!=previous[0]:
        return True
    changed_parts=list(tokenize(changed) or ())
    lexical=[t for t in changed_parts if changed_start<=t[3] and t[4]<=changed_end]
    # Candidate roles come from the full changed clause. Isolated でかく
    # may be an adjective, while the actual candidate is case で + かく.
    if (not lexical or lexical[0][3]!=changed_start or not lexical[0][5]
            or not lexical[0][1].startswith(('動詞','形容詞'))):
        return True
    first=lexical[0]
    from morphology import dictionary_inflections
    # Several modifiers can share a later nominal head: 小さい動くおもちゃ.
    # Follow the candidate's unchanged auxiliary chain only until its next
    # content word. That native noun is an attachment, not a new predicate.
    continuation=[t for t in changed_parts if changed_start<=t[3]]
    for part in continuation[1:]:
        if not part[5]:
            break
        if part[1].startswith(('助動詞','動詞:非自立','動詞:接尾')):
            continue
        if (part[1].startswith('名詞') and any(pos.startswith('名詞,') and rd==part[2]
                for pos,form,base,rd in dictionary_inflections(part[0]) or ())):
            return True
        break
    # A continuative form also used as a noun can receive an adnominal.
    return any(pos.startswith('名詞,') and reading==first[2]
               for pos,form,base,reading in dictionary_inflections(first[0]) or ())

def _purpose_verb_before(tokens,start):
    """述語の直前が「動詞の連用形と同じ表記の語＋に」（返しに行く・買いに来る）か。janome が 今日返し・明日買い を
    名詞＋接尾に切ると、目的語（本を）が後ろの 行く に係って見える。目的語はその連用形の動詞のもの。
    semantic_roles は同梱の名詞索引の CODE_SHA256 で固定なので、ここ（印を付ける所）で外す
    （2026-11-05 かな入力の担当: 正しい文「図書館で借りた本を今日返しに行く」の 行く が紫になっていた）。"""
    if __import__('os').environ.get('CN_ODD_PURPOSE_VERB')=='0':return False   # 0 で前のまま
    try:
        from morphology import dictionary_inflections
        k=next((i for i,t in enumerate(tokens) if t[3]==start),None)
        if k is None or k<2 or tokens[k-1][0]!='に' or not tokens[k-1][1].startswith('助詞'):return False
        return any(pos.startswith('動詞,') and form=='連用形'
                   for pos,form,*_ in dictionary_inflections(tokens[k-2][0]) or ())
    except Exception:
        return False
