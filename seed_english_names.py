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
**英語の固有名詞と、5字以下の英単語**（項目48-ES・2026-10-14）。

`seed_english.py` は 6文字以上・小文字だけなので、英文の
スペースの入れ忘れ（`en_space.py`）が、固有名詞（`Justin` `Norway`
`Paris`）や短い語（`meat` `goat` `acre`）を「知らない綴り」として
割っていた。ここにある語は**触らない**（割らない・直さない）。
直し先にはしない。

作り方は `seed_english_names_build.py`（開発時のみ）。

  PROPER_NAMES  大文字で始まる見出し語を小文字にしたもの
  SHORT_WORDS   5字以下の小文字の語（ふつうに使う一覧だけ）
"""

# 37908語（固有名詞。小文字にしてある。**触らない**）
# 語の表は隣の圧縮データから読む（word_tables・2026-11-28・CN_WORD_TABLES_DATA）
import word_tables as _word_tables
_TABLES = _word_tables.load('seed_english_names', ('PROPER_NAMES', 'SHORT_WORDS'))
PROPER_NAMES = _TABLES['PROPER_NAMES']

# 7798語（5字以下のふつうの語。**触らない**）
SHORT_WORDS = _TABLES['SHORT_WORDS']
