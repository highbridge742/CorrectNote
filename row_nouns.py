# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""行の名詞（F5 の予測・自動候補・表記ゆれの統一が数える語）を、解析の子の答えから取る（2026-11-30 うにさん 23:45Z カード
「作り替える」＝本体が形態素の表を読まない形・CN_ROW_NOUNS_CHILD）。

・数え方（items）は前の f5_predict.row_noun_items と同じ: 長い行は頭の ROW_NOUNS_MAX 字まで（最後の区切りまで）を形態素に掛け、
  名詞で2字以上・数字だけでない・字を含む語を [(表記, 読み（平仮名・無ければ ''）), ...] で返す
・子（analysis_worker）は 'line' の答えに row_nouns を付ける（child_items: 本体と同じく「世の中の読み」を見て、行の控えを
  使わずに数える）。本体は届いた答えと控えから戻した答えの row_nouns を行の字で覚え（remember）、known で引く
・本体は形態素に掛けない。答えの無い行は None（数えない）
CN_ROW_NOUNS_CHILD=0 で前の形（本体で形態素に掛ける）。試験: tests_row_nouns_child_20261130
・子は補正で解いた形態素の控えを使い回す（2026-12-05・R-20261205-02）。CN_ROW_NOUNS_REUSE=0 で前の形（いつも解き直す）。
  試験: tests_row_nouns_reuse_20261205・tests_worker_scopes"""
import os

# 近くの行の名詞を数える時、長い行は頭の ROW_NOUNS_MAX 字だけを形態素に掛ける（2026-11-24 CN_PREDICT_ROW_NOUNS_CAP・公開版の
# 検査で、3万字の行を貼った後、行末の候補の下ごしらえがその行の全部を形態素に掛け、本体が 14〜20 秒止まった）。頭の中の最後の
# 区切りまで（語を途中で切らない）。CN_PREDICT_ROW_NOUNS_CAP=0 で前の形（行の全部）
ROW_NOUNS_MAX = 400
TAIL_BREAKS = '。、，,．.！？!?…「」『』（）()[]【】〈〉《》　 \t'
KEY = 'row_nouns'
LIMIT = 60000
_KNOWN = {}


def enabled(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_ROW_NOUNS_CHILD') != '0'


def head(line):
    if os.environ.get('CN_PREDICT_ROW_NOUNS_CAP') == '0' or len(line or '') <= ROW_NOUNS_MAX:
        return line
    part = line[:ROW_NOUNS_MAX]
    cut = max(part.rfind(ch) for ch in TAIL_BREAKS)
    return part[:cut + 1] if cut > 0 else part


def _hira(text):
    return ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in text or '')


def items(line, tokenize=None):
    """その行の名詞 [(表記, 読み), ...]。"""
    out = []
    try:
        if tokenize is None:
            from morphology import tokenize
        for t in tokenize(head(line)):
            s = (t.surface or '').strip()
            if t.pos == '名詞' and len(s) >= 2 and not s.isdigit() and any(ch.isalpha() for ch in s):
                yomi = (t.reading or '') if getattr(t, 'has_reading', True) else ''
                out.append((s, _hira(yomi) if yomi else ''))
    except Exception:
        out = []
    return out


def reuse_on(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_ROW_NOUNS_REUSE') != '0'


def _world_sensitive(t):
    """世の中の読みがあると形が変わり得る語: 頭の1字の感動詞（お・え…）と、それを1語に戻したかなの名詞（表記＝読みの平仮名）。"""
    s = t.surface or ''
    if t.pos == '感動詞' and len(s) == 1:
        return True
    return t.pos == '名詞' and len(s) >= 3 and t.reading == s and all('ぁ' <= c <= 'ゖ' or c == 'ー' for c in s)


def child_items(line, index=None):
    """子の中で数える: 本体と同じ「世の中の読み」を見て（本体は dict_index を読むと登録する）、行の控え（補正が使う形態素の控え）
    を使わない（控えは世の中の読み無しで作った形）。終われば元に戻す。"""
    import morphology
    world = getattr(index, 'is_world_reading', None) if index is not None and getattr(index, '_world', None) else None
    if reuse_on() and morphology._TOKENIZATION_CACHE.get() is not None:
        # 補正で解いた控えを使い回す（2026-12-05・R-20261205-02・同じ行を2回解かない）。控えは今の世の中の読み（無ければ無し）で
        # 作った形。下で使う読みが同じ（渡された読みが無い・今と同じ）なら同じ答え。違う時は、世の中の読みで変わり得る行
        # （_restore_interjection_split_nouns の通り道）だけ下で解き直す
        tokens = morphology.tokenize(head(line))
        if world is None or world is morphology._WORLD_READING or not any(_world_sensitive(t) for t in tokens):
            return items(line, lambda _text: tokens)
    saved = morphology._WORLD_READING
    token = morphology._TOKENIZATION_CACHE.set(None)
    try:
        if world is not None:
            morphology._WORLD_READING = world
        return items(line)
    finally:
        morphology._WORLD_READING = saved
        morphology._TOKENIZATION_CACHE.reset(token)


def remember(result):
    """答え（dict）の row_nouns を、行の字で覚える（本体）。"""
    if not isinstance(result, dict):
        return
    got = result.get(KEY)
    line = result.get('original')
    if got is None or not isinstance(line, str):
        return
    try:
        value = [(str(s), str(r)) for s, r in got]
    except Exception:
        return
    if len(_KNOWN) >= LIMIT and line not in _KNOWN:
        for k in [k for _, k in zip(range(len(_KNOWN) // 2), _KNOWN)]:
            del _KNOWN[k]
    _KNOWN[line] = value


def known(line):
    """覚えた行の名詞か None（まだ答えの無い行）。"""
    return _KNOWN.get(line)


def forget():
    _KNOWN.clear()
