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
#
# ---------------------------------------------------------------
# 下の一覧は janome 同梱の IPAdic（mecab-ipadic）から導いたもの。
#   Derived from mecab-ipadic.
#   Copyright (c) 2003-2008 Nara Institute of Science and Technology.
#   All Rights Reserved. (BSD License)
#
# `COMMON_WORDS` の線引きは UniDic から導いたもの。
#   Derived from UniDic.
#   Copyright (c) 2011-2017, The UniDic Consortium.
#   All rights reserved. (modified BSD License)
# **作り直しても、この2つの表示は必ず残すこと。**
# ---------------------------------------------------------------

"""
**最初から持っているカタカナ語**（うにさんの指定・2026-08-11）。

これまで「カタカナの直し先はメモのどこかに正しく書いてある語だけ」
という作りだった。そのため**入れたばかりのアプリではカタカナ語の
補正が一度も効かない**（プセネタリウム も とせらっぐ も直らない）。
初期状態で測って分かったいちばん大きな穴（項目48-AW）。

うにさんの指示で方針を変えた:

  変えた前  外部の辞書もモデルも持ち込まない
  変えた後  **単語リストは持ち込む。学習済みモデルと通信は持ち込まない**

単語リストは中身が読めて検証できるので、「安全性がコードで
確かめられる」という軸と矛盾しない。

作り方は `seed_katakana_build.py`（開発時のみ）。
IPAdic の一般名詞のうち、**3文字以上のカタカナだけ**で、
生起コストが 8000 未満（＝珍しすぎないもの）を採った。
固有名詞は入れない（人名・地名は誤変換先になりやすく、
`looks_like_real_word` が固有名詞を実在の根拠にしないのと同じ理由）。

**COMMON_WORDS**（2026-08-12・項目48-BI）は、**ふつうに使う語**
（UniDic 基準で馴染みのずれが 0）。5文字以下の短い語をひらがなから
カタカナへ寄せてよいのは、この一覧に入っているときだけ。
`すくろーる → スクロール` は通り、`しゅぷーる → シュプール` は
通らない（実機のメモ tab0 493行。前後は「ぎょえん」「うにゅーん」
で、外来語のつもりではない）。

**表そのものではなく、線引きの結果だけをここに持つ。**
`familiarity.json` は exe に同梱していない（build.yml は
保護対象で触れない）ので、そちらに頼ると**黙って効かなくなる**
（項目48-AF の教訓）。

**AMBIGUOUS_WORDS**（2026-08-12・項目48-BH）は、そのうち
**同じ読みでカタカナ以外の表記も辞書にある**語。
`かたつむり`（蝸牛）・`さくら`（桜）・`ぼたん`（牡丹）など。
**ひらがなで書かれたものをカタカナへ寄せてよいのは、
この一覧に入っていない語だけ**（入っていたら、その人は
わざとひらがな／漢字で書いているかもしれない）。
"""

# 9094語
# 語の表は隣の圧縮データから読む（word_tables・2026-11-28・CN_WORD_TABLES_DATA）
import word_tables as _word_tables
_TABLES = _word_tables.load('seed_katakana', ('KATAKANA_WORDS', 'AMBIGUOUS_WORDS', 'COMMON_WORDS'))
KATAKANA_WORDS = _TABLES['KATAKANA_WORDS']

# 1691語（同じ読みでカタカナ以外の表記も辞書にある。ひらがなから寄せてはいけない）
AMBIGUOUS_WORDS = _TABLES['AMBIGUOUS_WORDS']

# 2381語（ふつうに使う語。5文字以下をひらがなから寄せてよいのはこれだけ）
COMMON_WORDS = _TABLES['COMMON_WORDS']
