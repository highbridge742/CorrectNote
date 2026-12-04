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
# この表の一部は `seed_japanese_cost.txt.gz`（SudachiDict から作った
# 読み・費用の表）を材料にしている。
#   SudachiDict
#   Copyright (c) 2017-2026 Works Applications Co., Ltd.
#   Licensed under the Apache License, Version 2.0
#   http://www.apache.org/licenses/LICENSE-2.0
#   SudachiDict includes UniDic and a part of NEologd.
# **表を作り直しても、この表示は必ず残すこと**（Apache-2.0 の条件・
# `seed_japanese.py` の表示と同じ）。
# ---------------------------------------------------------------

"""
**日本語の「読み」の文字3連の出現回数**（2026-08-28・項目48-KL）。

打ち間違いは変換前のかな列で起きるので、表も読みの列で数えてある。
作り方は `ngram_yomi_build.py`。材料は2つ:

  1. **このアプリ自身の文書**（誤字の見本が載っている行は外して
     ある）を janome で読みに開いたもの——`^^`（頭）`$`（尾）付き
  2. **同梱の語の表**（`seed_japanese_cost`・SudachiDict 由来）の
     読みの**語内3連**を、費用から Zipf 風の重みで——印は付けない

中身は数えただけの表なので、**読んで確かめられる**。
"""


# 113203種（材料 10588連続 / 135092字）
# 語の表は隣の圧縮データから読む（word_tables・2026-11-28・CN_WORD_TABLES_DATA）
import word_tables as _word_tables
_TABLES = _word_tables.load('ngram_yomi', ('TRIGRAMS',))
TRIGRAMS = _TABLES['TRIGRAMS']


# ============================================================
# 読みの後続予測
# ============================================================
# 個人の入力履歴ではなく、上の同梱表だけから作る。候補生成側は
# 「異様」と判定した読みを復元するときだけ使い、自然な文を補正対象に
# する単独の根拠にはしない。reading_likelihood は原文の診断でも
# 前後の3連を使い、品詞接続などの独立した根拠と合わせる。
_BIGRAMS = None


def _bigram_counts():
    """3連表から、語中の「1字→次字」の回数を遅延構築する。"""
    global _BIGRAMS
    if _BIGRAMS is not None:
        return _BIGRAMS
    from analysis_context import check_current_request
    out = {}
    for index, (gram, count) in enumerate(TRIGRAMS.items()):
        if index % 512 == 0:
            check_current_request()
        if len(gram) != 3:
            continue
        left, right = gram[1], gram[2]
        if left in '^$' or right in '^$':
            continue
        key = left + right
        out[key] = out.get(key, 0) + count
    # Publish only a complete table; a cancelled local build is discarded.
    check_current_request()
    _BIGRAMS = out
    return out


def next_count(prefix, char):
    """
    一般的な日本語で ``prefix`` の直後に ``char`` が来た回数を返す。

    直前2字の3連を最優先し、表に無いときだけ直前1字の2連へ戻る。
    戻り値の第2要素は使えた文脈長（2 / 1 / 0）。
    """
    if not prefix or not char:
        return (0, 0)
    if len(prefix) >= 2:
        count = TRIGRAMS.get(prefix[-2:] + char, 0)
        if count:
            return (count, 2)
    count = _bigram_counts().get(prefix[-1] + char, 0)
    return (count, 1 if count else 0)


def order_next(prefix, chars):
    """次に来やすい字から並べ、各字を ``(字, 回数, 文脈長)`` で返す。"""
    ranked = [(char,) + next_count(prefix, char) for char in chars]
    ranked.sort(key=lambda item: (-item[2], -item[1], item[0]))
    return ranked


def continuation_cost(reading):
    """後続文字の条件付き確率の平均負対数。既存3連表だけを使う。"""
    import math
    values=[]
    for i in range(2,len(reading)):
        prefix=reading[i-2:i]
        options=_next_distribution(prefix)
        if not options:
            continue
        total=sum(options.values())
        count=options.get(reading[i],0)
        values.append(-math.log((count+1.0)/(total+len(options)+1.0)))
    return sum(values)/len(values) if values else None


from functools import lru_cache as _lru_cache

@_lru_cache(maxsize=1)
def _all_next_distributions():
    out={}
    for g,n in TRIGRAMS.items():
        if len(g)==3 and g[2] not in '^$':
            out.setdefault(g[:2],{})[g[2]]=n
    return out


def _next_distribution(prefix):
    return _all_next_distributions().get(prefix,{})
