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
# 下の一覧は SCOWL（Spell Checker Oriented Word Lists）から導いたもの。
#   Derived from SCOWL (Spell Checker Oriented Word Lists).
#   Copyright 2000-2018 by Kevin Atkinson
#   Permission to use, copy, modify, distribute and sell these word
#   lists, the associated scripts, the output created from the scripts,
#   and its documentation for any purpose is hereby granted without fee,
#   provided that the above copyright notice appears in all copies and
#   that both that copyright notice and this permission notice appear in
#   supporting documentation.
# **作り直しても、この表示は必ず残すこと。**
# ---------------------------------------------------------------

"""
**最初から持っている英単語**（うにさんの指定・2026-08-11）。

これまで英単語の直し先は「メモのどこかに正しく書いてある語」だけ
だった。**入れたばかりのアプリでは英単語の補正が一度も効かない**
（項目48-AW）。

**このアプリは英語版も視野に入れている**（うにさんの指定）。
言語設定を英語にしている間は英語の辞書を主に見るが、
**日本語のままでも英単語の辞書は見に行く**のが理想、という指示。

作り方は `seed_english_build.py`（開発時のみ）。
SCOWL から、**米英どちらの綴りも**、6文字以上・小文字だけを
採った（項目48-BK / 48-BU）。

この一覧は**役目ごとに2つに分けてある**（項目48-BK。
カタカナ側の 48-BE / 48-BF と同じ考え）:

  ENGLISH_WORDS  **直し先になれる語**（SCOWL size 35・ふつうに使う語）
  EXTRA_WORDS    **触らない語**の追加分（size 70 まで広げたぶん）

**触らない側は広く、直し先は狭く。**
広い側が狭いと、`footer → rooter` `iconic → ironic`
`neighbours → neighbors` `callout → fallout` と
**正しく書けている語を壊す**。
直し先が広いと、`tkinter → tinter` `UniDic → Unific` と
**珍しい語へ引っぱられる**（どちらも実測）。

**広げすぎてもいけない**（項目48-BU）。ひとつ上の insane
（size 80）には `accomodate` が入っていて、うにさんが直したい
綴り間違いが「正しい語」になってしまう。
"""

# 57568語（**直し先になれる語**。ふつうに使う語だけ）
# 語の表は隣の圧縮データから読む（word_tables・2026-11-28・CN_WORD_TABLES_DATA）
import word_tables as _word_tables
_TABLES = _word_tables.load('seed_english', ('ENGLISH_WORDS', 'EXTRA_WORDS'))
ENGLISH_WORDS = _TABLES['ENGLISH_WORDS']

# 179370語（**触らない語**の追加分。直し先にはしない）
EXTRA_WORDS = _TABLES['EXTRA_WORDS']
