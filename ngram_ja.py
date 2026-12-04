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
**日本語の文字3連の出現回数**（項目48-BM）。

「何にも属さない文字列」を見分けるための表。作り方は
`ngram_ja_build.py`。材料は**このアプリ自身の文書**
（README・説明書・.py のコメント）で、**わざと書いた誤字の見本が
載っている行は外してある**。

外から持ち込んだものは何も入っていない（うにさんの
「外に出さない」という軸のとおり）。中身は数えただけの表なので、
**読んで確かめられる**。
"""


# 29824種（材料 7301連続 / 82887字）
# 語の表は隣の圧縮データから読む（word_tables・2026-11-28・CN_WORD_TABLES_DATA）
import word_tables as _word_tables
_TABLES = _word_tables.load('ngram_ja', ('TRIGRAMS',))
TRIGRAMS = _TABLES['TRIGRAMS']
