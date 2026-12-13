# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu
# SPDX-License-Identifier: GPL-3.0-or-later
"""稀の表に在るが、ふだんの文章でそのまま使う2字の漢語（rare_everyday_judged.json、AI が1語ずつ判定した表）。

last_keystroke._mark_rare_clauses は、IME が身近な同じ読みの語の代わりに稀の語（稀代・現官）を出した形を疑って
紫を付ける。稀の表（kango_tier の段3）には 一語・補語・語頭・狭義・船首・肝要・沐浴 のような、ふだん書く語も
多く入っていて、正しい文に紫が付いていた（2026-12-09 正しい文の束: 写しのタブ・例文）。うに「日常語を珍しい語扱い
しない」。表に在る語は、IME の稀の語の紫を付けない。CN_RARE_AI_EVERYDAY=0 で前のまま。
"""
import json
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
_WORDS = None


def words():
    global _WORDS
    if _WORDS is None:
        try:
            with open(os.path.join(_HERE, 'rare_everyday_judged.json'), encoding='utf-8') as f:
                _WORDS = frozenset(json.load(f).get('words', '').split())
        except Exception:
            _WORDS = frozenset()
    return _WORDS


def available():
    return bool(words())


def is_everyday(face):
    """face が AI の判定でふだんの文章の語か。CN_RARE_AI_EVERYDAY=0 の時は常に False。"""
    if os.environ.get('CN_RARE_AI_EVERYDAY') == '0':
        return False
    return face in words()
