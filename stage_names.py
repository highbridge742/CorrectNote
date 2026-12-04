# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""補正の段の名前を答えに残す・段の順を一覧に書く（2026-11-29 うに「小さな2つを進めて」）。

なぜ
----
補正の本体（corrector.correct_line）は1つの長い関数で、直しの置き場（replacements.append）が50か所ほど在る。
答えの根拠（details）には直しの種類（かな入力・記号など）しか残らず、どの置き場が直したか後から追えなかった。
段の順も、外の段は correction_entry.STAGES に並ぶが、本体の中の順はコードの並びにしか無かった。

どうやって
----------
- 答えは変えない。corrector は1字も変えない（置き場の見分けは usage_counts と同じ鍵: 置き場の行のコードの字＋何度目か）。
- usage_counts の入れ物（corrector._usage_site_list が返す list）の append が、置き場ごとに note_site を呼ぶ。
  行の補正（一番外の correct_line）の間だけ、(元の字, 新しい字, 種類) → 置き場の名前 を覚える。
- correction_entry.STAGES の包みの並びの各段と、入口の中の段（usage_counts が数える correction_entry._odd_respell ほか）も、
  受け取った答えに無かった直しを足したら、その段の名前を覚える（内側の段が先）。
- 一番外の段（STAGES の最後）が、答えの details と同じ順の detail_stages を足す。本体の置き場ならその名前、
  外の段なら段の名前（correction_entry._odd_respell・collocation_repair.apply など）、分からなければ None。
- python stage_names.py --write で、段の順の一覧（STAGE_ORDER.md）を書き出す。
切り替え: CN_STAGE_NAMES=0 で detail_stages を付けない。
"""
import functools
import os
import sys
import threading

# 本体の置き場（usage_counts の鍵）→ 名前。コードの並び（本体が直しを集める順）
SITE_NAMES = (
    ("本体 replacements.append((0, 1, '・', '記号'))", '文頭の？を箇条書きの・に'),
    ('本体 replacements.append((_ms, _me, _mf, _mc))', '場違いな小書きを隣のキーで戻す（設計38）'),
    ('本体 replacements.append((_ms, _me, _mf, _mc)) #2', '場違いな小書き（複合語の中の同じキー）'),
    ("本体 replacements.append((start, end, fixed, 'IT・PC操作'))", '英字の打ち違い（IT・PC 操作の語）'),
    ("本体 replacements.append((_cs, _ce, _ce_ent['surface'],", '確定した文節の範囲の読み直し'),
    ('本体 replacements.append((t_start, t_end, _ex[0], _ex[1]))', 'かなの頭が機能語の並びで残りが漢字の塊'),
    ('本体 replacements.append((t_start, t_end, new_surface, category))', '語の並びとして読める塊の置き直し'),
    ('本体 replacements.append((m_start, m_end, _ex[0], _ex[1]))', '漢字の頭＋かなの尾の塊'),
    ('本体 replacements.append(', '塊を左端から要素で割り直す'),
    ('本体 replacements.append((m_start, m_end, new_surface, category))', '文全体で読める塊の置き直し'),
    ("本体 replacements.append((m_start, m_end, _cg, 'その他'))", '塊の読み直し（解析の読み）'),
    ("本体 replacements.append((k_start, k_end, _cg, 'その他'))", '塊の読み直し（その他）'),
    ("本体 replacements.append((k_start, k_end, _tf, 'その他'))", 'どの門も壊れていないと言わない塊'),
    ('本体 replacements.append((k_start, k_end, _ex[0], _ex[1]))', '読める塊を打った読みで直す'),
    ('本体 replacements.append((k_start, k_end, new_surface,', '範囲が語を途中で切る塊'),
    ('本体 replacements.append((_pt_start, _pt_end,', '塊の頭を開く（1）'),
    ('本体 replacements.append((_pt_start, _pt_end, #2', '塊の頭を開く（2）'),
    ('本体 replacements.append((k_start, k_end, new_surface, category))', '読める塊を明らかに自然になる時だけ直す'),
    ('本体 replacements.append((a_start, a_end, fixed_surface,', '塊の置き換え（痩せすぎを除く）'),
    ("本体 replacements.append((run_start, run_end, as_romaji, 'IT・PC操作'))", 'ローマ字のつもりでかなのまま打った並び'),
    ("本体 replacements.append((run_start,run_end,_shift_plain,'かな入力'))", 'Shift の押し忘れ'),
    ("本体 replacements.append((run_start, run_end, _fold, 'かな入力'))", '連打を畳む（設計22）'),
    ("本体 replacements.append((run_start, run_end, _swp, 'かな入力'))", '隣り合う字の入れ替えの戻し'),
    ("本体 replacements.append((run_start, run_end, _c24[0], 'かな入力'))", '語の中の断片でない並びの戻し'),
    ('本体 replacements.append((start, end, cand_reading, category))', '読みの候補（ひらがなのまま）'),
    ('本体 replacements.append((_cov[0][0], _cov[0][1], _lu_x,', '漢字に隣接するかなの窓の組み直し'),
    ('本体 replacements.append((run_start, run_end, _fold,', '漢字隣のかな: 連打を畳む'),
    ('本体 replacements.append((run_start, run_end, _swp,', '漢字隣のかな: 入れ替えの戻し'),
    ('本体 replacements.append((run_start, run_end, _c24[0],', '漢字隣のかな: 断片でない並びの戻し'),
    ("本体 replacements.append((run_start, run_end, _dak, 'かな入力'))", '濁点のキーの隣を押した形'),
    ("本体 replacements.append((a, b, chosen, 'かな入力'))", 'ひらがなのまま直す（選んだ形）'),
    ('本体 replacements.append((a + c_s, a + c_e, _core_conv,', '窓と続くカタカナを1つに変換'),
    ('本体 replacements.append((a + c_s, a + c_e, core_fix,', '窓と続くカタカナの直し'),
    ("本体 replacements.append((_lu_a, _lu_b, _lu, 'かな入力'))", '漢字隣のかな: 語の途中から始まる窓'),
    ('本体 replacements.append((run_start, run_end, _wbp,', 'ここまで直らなかった並びの読み直し（48-RQ）'),
    ('本体 replacements.append((run_start, _khc_end, _khc,', '末尾の助詞を動かさない窓'),
    ("本体 replacements.append((_lu_a, _lu_b, _lu, 'かな入力')) #2", '漢字隣のかな: 同じ門の3本目'),
    ("本体 replacements.append((_pa, _pb, _pf, 'かな入力'))", '機能語の並びの後始末（48-IT）'),
    ('本体 replacements.append((start, end, _hp[0], _hp[1]))', '語尾を持つ語の同音異義語'),
    ('本体 replacements.append((start, end, new_surface, category))', '字数が大きく減らない直し'),
    ('本体 replacements.append((start, end, got[0], got[1]))', '1字の同音異義語（48-JK）'),
    ("本体 replacements.append((_st, _en, _rd, 'その他'))", '1字の漢字をかなの機能語に開く（設計36）'),
    ("本体 replacements.append((k_s, span_e, fixed, '外来語'))", '外来語（1語で読める）'),
    ("本体 replacements.append((h_s, h_s + _len, kata, '外来語'))", '片仮名の外来語（切れ目）'),
    ('本体 replacements.append( #2', 'かな→漢字（漢字と地続き）'),
    ("本体 replacements.append((_a, _b, _kj, 'かな入力'))", 'かな入力の漢字（読める並び）'),
    ("本体 replacements.append((h_s, h_s + _len, _kata, '外来語'))", '片仮名の外来語（切れ目・48-LP）'),
    ("本体 replacements.append((m_s, m_e, m_fix, '英語'))", '英語: かなのキーの記号が紛れた形'),
    ("本体 replacements.append((m_s, m_e, m_fix, '英語')) #2", '英語: 大文字の略語の打ち違い（48-LW）'),
    ("本体 replacements.append((e_s, e_e, fixed, '英語'))", '英語: 英単語の打ち違い'),
    ("本体 replacements.append((sp_s, sp_e, sp_fix, '英語'))", '英語: 半角スペースの入れ忘れ'),
    ("本体 replacements.append((_sk[0], _sk[1], _sk[2], '記号'))", '記号のつもりで打った同じキーのかな（48-EG）'),
    ("本体 replacements.append((_sh[0], _sh[1], _sh[2], 'サ変'))", 'サ変の す抜け'),
)
_NAME_OF = dict(SITE_NAMES)
_orig = {}
_local = threading.local()


def _on():
    return os.environ.get('CN_STAGE_NAMES') != '0'


def name_of(key):
    """usage_counts の置き場の鍵 → 段の名前（知らない置き場は鍵のまま）。"""
    return _NAME_OF.get(key, key)


def note_site(key, item, frame):
    """置き場 key が直し item（始まり, 終わり, 新しい字, 種類）を出した。frame は置き場の在る関数のフレーム。"""
    book = getattr(_local, 'book', None)
    if book is None or key is None:
        return
    try:
        f, line = frame, None
        while f is not None:
            if f.f_code.co_name == 'correct_line' and isinstance(f.f_locals.get('line'), str):
                line = f.f_locals['line']
                break
            f = f.f_back
        if line is None:
            return
        s, e, new, cat = item[:4]
        book.setdefault((line[s:e], str(new), str(cat)), name_of(key))
    except Exception:
        pass


def _keys(result):
    out = []
    for d in (result or {}).get('details') or () if isinstance(result, dict) else ():
        try:
            out.append((str(d[0]), str(d[1]), str(d[2])))
        except Exception:
            out.append(None)
    return out


def note_result(name, before, after):
    """結果を受け取って返す段 name が、before に無かった直し（details）を after に足したなら、その段の名前を覚える
    （先に覚えた名前＝内側の段を残す）。"""
    book = getattr(_local, 'book', None)
    if book is None:
        return
    try:
        had = set(_keys(before))
        for k in _keys(after):
            if k is not None and k not in had:
                book.setdefault(k, name)
    except Exception:
        pass


def _chain_wrap(fn, name):
    """包みの並びの1つ（name の段の correct_line）を、足した直しに段の名前を付ける包みにする。"""
    def labeled(line, *a, **k):
        if getattr(_local, 'book', None) is None:
            return fn(line, *a, **k)
        slot = []
        _local.stack.append(slot)
        try:
            ret = fn(line, *a, **k)
        finally:
            _local.stack.pop()
        note_result(name, slot[0] if slot else None, ret)
        if _local.stack and not _local.stack[-1]:
            _local.stack[-1].append(ret)
        return ret
    functools.update_wrapper(labeled, fn)
    labeled._stage_names = True
    return labeled


def _wraps_corrector(fn):
    """fn が correction_entry の入口の包みの並びでないか（__wrapped__ をたどって入口 correction_entry・usage_counts に
    着かない。corrector.correct_line を包む段の内側は触らない）。"""
    seen = set()
    while callable(fn) and id(fn) not in seen:
        seen.add(id(fn))
        m = getattr(fn, '__module__', None)
        if m in ('correction_entry', 'usage_counts'):
            return False
        if m in ('corrector', 'last_keystroke', 'contextual_repair'):
            return True
        fn = getattr(fn, '__wrapped__', None)
    return True


def _label_chain():
    """correction_entry.STAGES の段の内側の関数を _chain_wrap で包む（答えは変えない）。corrector.correct_line を包む段
    （pass_screen・respell_budget ほか）は触らない（触ると手のずれの束で答えが変わった）。"""
    import correction_entry as ce
    for name, _p in ce.STAGES:
        mod = sys.modules.get(name)
        orig = getattr(mod, '_orig', None) if mod is not None else None
        inner = orig.get('correct_line') if isinstance(orig, dict) else None
        if not callable(inner) or getattr(inner, '_stage_names', False) or _wraps_corrector(inner):
            continue
        iname = getattr(inner, '__module__', None) or '?'
        orig['correct_line'] = _chain_wrap(inner, 'correction_entry' if iname == 'usage_counts' else iname)


def label(result):
    """result の details と同じ順の、直した置き場の名前の並び（本体の外の段の直しは None）。"""
    book = getattr(_local, 'book', None) or {}
    out = []
    for d in (result or {}).get('details') or ():
        try:
            out.append(book.get((str(d[0]), str(d[1]), str(d[2]))))
        except Exception:
            out.append(None)
    return out


def correct_line(line, *args, **kwargs):
    if not _on() or getattr(_local, 'book', None) is not None:
        return _orig['correct_line'](line, *args, **kwargs)
    _local.book = {}
    _local.stack = []
    try:
        result = _orig['correct_line'](line, *args, **kwargs)
        note_result('stage_names の内側', None, result)
        if isinstance(result, dict) and result.get('details'):
            result = dict(result, detail_stages=label(result))
        return result
    finally:
        _local.book = None


def install():
    import correction_entry as ce
    if 'correct_line' in _orig:
        return
    _orig['correct_line'] = ce.correct_line
    try:
        _label_chain()
    except Exception:
        pass
    functools.update_wrapper(correct_line, ce.correct_line)
    ce.correct_line = correct_line


def uninstall():
    import correction_entry as ce
    fn = _orig.pop('correct_line', None)
    if fn is not None and ce.correct_line is correct_line:
        ce.correct_line = fn


def order_text():
    """段の順の一覧（Markdown）。外の段は correction_entry.STAGES の順（後ろほど外）、本体の置き場はコードの順。"""
    import correction_entry as ce
    import usage_counts as U
    import corrector
    sites = U._site_names(corrector)
    lines = ['# 補正の段の順', '',
             '`python stage_names.py --write` で作る一覧（手で直さない）。答えの `detail_stages` は、details と同じ順に',
             'どの段が直したか（本体の置き場ならその名前、外の段なら段の名前、分からなければ null）を持つ。', '',
             '## 1. 外の段（correction_entry.STAGES）', '',
             '上から順に掛ける。後ろの段ほど外側で、行の補正では一番外の段から呼ばれ、内側の答えを受け取って直す'
             '（答えを受け取ってから働くのは下から上の順）。', '']
    for k, (name, purpose) in enumerate(ce.STAGES, 1):
        short = purpose
        for mark in ('（', '。', '('):
            short = short.split(mark)[0]
        lines.append('%d. `%s` — %s' % (k, name, short.strip()))
    lines += ['', '## 2. 本体（corrector.correct_line）の直しの置き場', '',
              '本体はこの順に直しの候補を集め（後の置き場が前の候補を外すことがある）、最終検査（_check_replacement）を通った',
              '候補を始まりの位置の順に当てる。重なる候補は先に集めた方が残る。', '']
    order = sorted(sites.items())
    for k, (lineno, key) in enumerate(order, 1):
        lines.append('%d. %s（corrector.py %d 行目）' % (k, name_of(key), lineno))
    unknown = [key for _l, key in order if key not in _NAME_OF]
    if unknown:
        lines += ['', '名前の無い置き場（stage_names.SITE_NAMES に足す）: ' + '、'.join(unknown)]
    return '\n'.join(lines) + '\n'


if __name__ == '__main__':
    if '--write' in sys.argv:
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, 'STAGE_ORDER.md'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(order_text())
    else:
        sys.stdout.write(order_text())
