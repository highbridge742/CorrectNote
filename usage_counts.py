# -*- coding: utf-8 -*-
"""
補正の各段が「使われて効果があった／使われたが効果がなかった／使われていない」を数える（2026-10-24・うにさんの依頼）。

うにさん「使われていないものを外すと処理が軽くなるはず。各所に使われた・使われていないを測るものを入れておいて。
やや長期的に見ます」。数だけを持ち、文は持たない（行の中身・語・読みはどこにも残さない）。
補正の答えは1字も変えない: 包みは元の関数をそのまま呼び、戻り値をそのまま返す。

数える単位は**1行**（correction_entry.correct_line の1回）。同じ行の中で段が何度呼ばれても1回と数える
（補正は直した行で自分をもう一度呼ぶので、呼ばれた回数では膨らむ）。段ごとに3つの数を持つ:
    called  その段が呼ばれた行の数（処理の重さの目安）
    used    そのうち段が働いた行の数（直しを出した／答えか紫を変えた）
    effect  そのうち効果があった行の数
        直しの段（corrector の _xxx_fixes など）: 直しを出し、その直しが行の最後の答えに残った
            （出した直しの字が、元の行より多く答えに現れる。形の分からない返り値は、答えが変わったこと）
        行の結果を受け取って返す段（紫だけの段・語の組・ローマ字の入れ替わり）: 答えか紫を変えた
    使われていない = used が 0 の段（呼ばれても何も出さない段も入る。STAGES に名前があるので 0 のまま見える）

数は COUNTS（メモリ）にだけ足していく。書き出し・読み込みは snapshot()／merge() で呼び手（アプリ）がする。
"""

COUNTS = {}       # 段の名前 → [called, used, effect]
# 数えるか（2026-11-20 うにさん「他の記録の項目と同じ形のチェックボックス。既定オフ。オフの間は数えない＝処理を軽く」）。
# 本体はデバッグメニューのチェック（設定 debug_usage_counts）で、子は頼みに載った値（analysis_worker）で決める。
# オフの間は包みが元の関数を呼ぶだけ（行ごとの控えも作らない）。CN_USAGE_COUNTS_ALWAYS=1 で前の形（いつも数える）
ON = False


def counting():
    import os
    return ON or os.environ.get('CN_USAGE_COUNTS_ALWAYS') == '1'


def reset():
    """数えた分を 0 に戻す（デバッグメニューの窓のリセット）。"""
    COUNTS.clear()
STAGES = []       # 包んだ段の名前（呼ばれなくても一覧に出すため）
_DONE = set()
_SCOPE = []       # 行の中: [{段: 出した直しの list か None（出さなかった）か True（結果の段で変えた）/False}]


def _note(name, value):
    if not _SCOPE:
        return
    seen = _SCOPE[-1]
    old = seen.get(name)
    if value is None or value is False:
        seen.setdefault(name, value)
    elif value is True:
        seen[name] = True
    else:
        seen[name] = (old if isinstance(old, list) else []) + [value]


def _result_changed(result, ret):
    try:
        if not isinstance(ret, dict) or not isinstance(result, dict):
            return ret is not result
        return (ret.get('corrected') != result.get('corrected')
                or list(ret.get('odd_spans') or ()) != list(result.get('odd_spans') or ()))
    except Exception:
        return False


def _kept(fixes, line, final):
    """出した直しが最後の答えに残ったか。

    直しの字が元の行より多く答えに現れたら残った。加えて、元の行そのものに出した直し（位置つき）は、直した所の
    元の字が答えで減っていれば残った（かなの直し よんて→よんで が後の段で 読んで になると、直しの字は答えに
    現れないが、直しは効いている・2026-11-03）。(None, 値) の形の直しは字だけで見る（呼んだ行が分からない）。
    """
    if final == line:
        return False
    for entry in fixes:
        call_line, ret = entry if isinstance(entry, _Call) else (None, entry)
        if isinstance(ret, tuple) and len(ret) >= 2 and isinstance(ret[0], str) and not isinstance(ret[1], int):
            items = [(None, None, ret[0])]       # (直し先, 種類, …) の形（_design35_fix）
        else:
            items = ret if isinstance(ret, (list, tuple)) else [ret]
        shaped = False
        for f in items:
            if isinstance(f, (list, tuple)) and len(f) >= 3 and isinstance(f[2], str) and f[2]:
                shaped = True
                if final.count(f[2]) > line.count(f[2]):
                    return True
                s0, e0 = f[0], f[1]
                if (call_line == line and isinstance(s0, int) and isinstance(e0, int) and 0 <= s0 < e0 <= len(line)
                        and final.count(line[s0:e0]) < line.count(line[s0:e0])):
                    return True
        if not shaped:
            return True
    return False


class _Call(tuple):
    """(呼んだ行, 返り値)。呼んだ行が文字列でなければ None。"""
    __slots__ = ()


def _keep_sentinel(ret):
    # 「直さない」と決めた印（_design35_fix の _D35_KEEP など、ただの object）は働いた数に入れない
    return type(ret) is object


def wrap(module, attr, kind='fixes', label=None):
    """module.attr を数える包みに替える。kind: 'fixes'（直しを返す段）／'result'（行の結果を受け取って返す段）。"""
    name = label or f'{module.__name__}.{attr}'
    if name in _DONE:
        return
    fn = getattr(module, attr, None)
    if fn is None or not callable(fn):
        return
    if kind == 'result':
        def counted(line, result, *a, **k):
            ret = fn(line, result, *a, **k)
            if _SCOPE:
                _note(name, _result_changed(result, ret))
            # どの段が直したかを答えに残す（stage_names・答えは変えない）
            _sn = __import__('sys').modules.get('stage_names')
            if _sn is not None and getattr(_sn._local, 'book', None) is not None:
                _sn.note_result(name, result, ret)
            return ret
    else:
        def counted(*a, **k):
            ret = fn(*a, **k)
            if not _SCOPE:
                pass
            elif not ret or _keep_sentinel(ret):
                _note(name, None)
            else:
                _note(name, _Call((a[0] if a and isinstance(a[0], str) else None, ret)))
            return ret
    counted.__wrapped__ = fn
    counted._usage_counts = True
    counted.__name__ = getattr(fn, '__name__', attr)
    counted.__doc__ = getattr(fn, '__doc__', None)
    setattr(module, attr, counted)
    _DONE.add(name)
    STAGES.append(name)


def _wrap_entry(module):
    """行の入口。いちばん外の1回だけを1行として数える。"""
    fn = getattr(module, 'correct_line', None)
    if fn is None or getattr(fn, '_usage_counts', False):
        return

    def counted(line, *a, **k):
        if not _SCOPE and not counting():
            return fn(line, *a, **k)            # 数えない間は、行の控えも作らない
        outer = not _SCOPE
        if outer:
            _SCOPE.append({})
        try:
            ret = fn(line, *a, **k)
        except BaseException:
            if outer:
                _SCOPE.pop()
            raise
        if outer:
            seen = _SCOPE.pop()
            try:
                final = ret.get('corrected', line) if isinstance(ret, dict) else line
                for name, v in seen.items():
                    c = COUNTS.get(name)
                    if c is None:
                        c = COUNTS[name] = [0, 0, 0]
                    c[0] += 1
                    if v is True or isinstance(v, list):
                        c[1] += 1
                    if v is True or (isinstance(v, list) and _kept(v, line, final)):
                        c[2] += 1
            except Exception:
                pass
        return ret
    counted.__wrapped__ = fn
    counted._usage_counts = True
    counted.__name__ = 'correct_line'
    counted.__doc__ = fn.__doc__
    module.correct_line = counted


# corrector.correct_line から直に呼ばれる直しの段（2026-10-24 の corrector から拾った名前。無い名前は飛ばす）
CORRECTOR_STAGES = (
    '_abab_repair', '_adjective_tail_fixes', '_compose_kana_run_fixes', '_design35_fix', '_head_typo_fixes',
    '_ime_exact_respell', '_ime_one_key_respell', '_inflection_tail_fixes', '_kana_run_hand_fixes',
    '_kango_kana_fixes', '_katakana_go_after_fixes', '_katakana_modifier_fixes', '_known_head_intrusion_fixes',
    '_lagged_dakuten_fixes', '_misplaced_dakuten_fixes', '_misplaced_large_kana_fixes',
    '_misplaced_long_vowel_fixes', '_misplaced_small_kana_fixes', '_onbin_dakuten_fixes', '_parallel_pair_fixes',
    '_partial_loanword_fixes', '_particle_boundary_fixes', '_particle_merge_fixes', '_person_object_fixes',
    '_renyou_no_polite_fixes', '_reopen_mixed_run_fixes', '_resegment_fixes', '_run_reading_merge_fixes',
    '_sahen_homophone_fixes', '_scoped_tail_fix', '_shortcut_case_fixes', '_word_born_particle_fix',
)


# corrector.correct_line の中で直しを出す置き場（replacements.append の行）。鍵はその行のコードの字と、同じ字が
# 何度目か（#2 など）なので、corrector のほかの所を直しても鍵は変わらない。数えるのは置き場が直しを出した行と、
# その直しが最後の答えに残った行。段の名前の一覧に出すため、置き場は呼ばれなくても STAGES に入れる。
SITES = {}        # corrector の行番号 → 置き場の名前


def _site_names(module):
    # ソースは1行ずつ読み、置き場の行だけ残す（inspect.getsourcelines は corrector の全文を linecache に
    # 持ち続け、本体で約3MB 使っていた・2026-11-05 挙動関連担当の測り）
    path = getattr(module, '__file__', None) or ''
    if path.endswith(('.pyc', '.pyo')):
        path = path[:-1]
    out, seen = {}, {}
    try:
        with open(path, encoding='utf-8') as f:
            for k, text in enumerate(f, 1):
                t = text.strip()
                if t.startswith('replacements.append('):
                    seen[t] = seen.get(t, 0) + 1
                    out[k] = '本体 ' + t + (f' #{seen[t]}' if seen[t] > 1 else '')
    except Exception:
        return {}
    return out


class _SiteList(list):
    def append(self, item):
        list.append(self, item)
        # どの置き場が直したかを答えに残す（stage_names・答えは変えない）
        try:
            import sys
            _sn = sys.modules.get('stage_names')
            if _sn is not None and getattr(_sn._local, 'book', None) is not None:
                _f = sys._getframe(1)
                _sn.note_site(SITES.get(_f.f_lineno), item, _f)
        except Exception:
            pass
        if _SCOPE:
            try:
                import sys
                name = SITES.get(sys._getframe(1).f_lineno)
                if name is not None:
                    _note(name, [item])
            except Exception:
                pass


def _wrap_sites(module):
    if getattr(module, '_usage_site_list', None) is None or getattr(module._usage_site_list, '_usage_counts', False):
        return
    SITES.update(_site_names(module))
    for name in sorted(set(SITES.values())):
        if name not in _DONE:
            _DONE.add(name)
            STAGES.append(name)

    names = tuple(sorted(set(SITES.values())))

    def make():
        if _SCOPE:
            seen = _SCOPE[-1]
            for n in names:
                seen.setdefault(n, None)      # 呼ばれた（置き場の前まで来たかは問わない。本体が回った行）
        return _SiteList()
    make._usage_counts = True
    make.__wrapped__ = module._usage_site_list
    module._usage_site_list = make


def install():
    """補正の段を包む。何度呼んでも1回だけ。失敗しても補正には触らない。"""
    try:
        import corrector
        for attr in CORRECTOR_STAGES:
            wrap(corrector, attr)
        _wrap_sites(corrector)
    except Exception:
        pass
    try:
        import last_keystroke
        wrap(last_keystroke, 'repair')
        wrap(last_keystroke, 'repair_ime_clause')
        # correction_entry は呼ぶたびに `from last_keystroke import …` で引くので、モジュールの名前を包めば数えられる
        wrap(last_keystroke, 'mark_stray_kanji', kind='result')
        wrap(last_keystroke, 'mark_impossible_kana', kind='result')
    except Exception:
        pass
    for mod in ('collocation_repair', 'romaji_swap_repair'):
        try:
            wrap(__import__(mod), 'apply', kind='result')
        except Exception:
            pass
    try:
        import correction_entry
        # 後から足した段（2026-10-25〜30）も、それぞれ1段として数える
        for attr in ('_mark_impossible_connections', '_mark_leftover_letters', '_lattice_place', '_word_pair_mark',
                     '_renyou_tail_slip', '_degree_adverb', '_dangling_verb', '_impossible_slip', '_kanji_doubt',
                     '_ime_reconvert', '_honorific_stem', '_pair_choice', '_nearby_one_key', '_rival_repair', '_learned_gate', '_predicate_slip',
                     '_question_ka', '_formal_noun_gap', '_odd_respell', '_kana_keep', '_yoon_slip',
                     '_te_dropped', '_broken_shape', '_keep_converted'):
            wrap(correction_entry, attr, kind='result')
        _wrap_entry(correction_entry)
    except Exception:
        pass


def snapshot():
    """いまの数（段 → [called, used, effect]）。呼ばれていない段も [0, 0, 0] で入れる。"""
    out = {n: [0, 0, 0] for n in STAGES}
    for n, c in COUNTS.items():
        out[n] = list(c)
    return out


def take():
    """いまの数を渡して、手元の数を 0 に戻す（書き出すたびに足し込む呼び手向け。二重に数えない）。
    数えた行が無ければ None（worker の答えに毎行載せても荷を増やさない）。"""
    if not COUNTS:
        return None
    out = {n: list(c) for n, c in COUNTS.items()}
    COUNTS.clear()
    return out


def merge(saved):
    """前に書き出した数を足し込む（数だけ。知らない形は読まない）。"""
    if not isinstance(saved, dict):
        return
    for n, c in saved.items():
        if (isinstance(n, str) and isinstance(c, (list, tuple)) and len(c) == 3
                and all(isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in c) and c[2] <= c[1] <= c[0]):
            cur = COUNTS.setdefault(n, [0, 0, 0])
            for i in range(3):
                cur[i] += c[i]


def table():
    """3つに分けた一覧: (効果があった, 使われたが効果がなかった, 使われていない) それぞれ [(段, called, used, effect)]。"""
    snap = snapshot()
    eff = sorted(((n, c, u, e) for n, (c, u, e) in snap.items() if e > 0), key=lambda x: -x[3])
    none = sorted(((n, c, u, e) for n, (c, u, e) in snap.items() if u > 0 and e == 0), key=lambda x: -x[2])
    unused = sorted(((n, c, u, e) for n, (c, u, e) in snap.items() if u == 0), key=lambda x: -x[1])
    return eff, none, unused
