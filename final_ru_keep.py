# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""行の終わりの る を、同じキーの 。 に直した書き換えは、る で終わる形が動詞・助動詞の言い切り（もうねる・おきる）なら
採らない（2026-12-10 正しい文の紫の担当）。

なぜ
----
かな入力で 。 は Shift＋る。corrector は行の終わりの る を Shift の押し忘れと読んで 。 にすることがある（作ったかなだけの
正しい文「ねむいからもうねる」が「ねむいからもうね。」になった）。行の終わりに 。 を打たない文（チャット・メモ）は普通で、
動詞の言い切りの る は打ち違いの証にならない。間違った書き換えは紫より悪い（うに）。

どうやって
----------
既存のファイルは変えない。install() が correction_entry.correct_line を外から包む（functools.update_wrapper あり）。
元の行の終わり（後ろの空白は飛ばす）が る で、答えではその所だけが 。 になり、元の行の最後の語が る で終わる動詞か
助動詞なら、る に戻す。戻した所に重なる紫は外す（直した形の上で付けた紫なので）。
切り替え: CN_FINAL_RU_KEEP=0 で前のまま。特定の語や文字列には合わせない。
"""
import difflib
import functools
import os

_orig = {}


def _on():
    return os.environ.get('CN_FINAL_RU_KEEP') != '0'


def _verb_end(line, k):
    try:
        from morphology import tokenize
        toks = [t for t in tokenize(line[:k + 1]) if t.pos != '記号']
    except Exception:
        return False
    if not toks:
        return False
    t = toks[-1]
    return t.end == k + 1 and t.surface.endswith('る') and t.pos in ('動詞', '助動詞') and t.surface == t.base_form \
        and len(t.surface) >= 2


def keep(line, result):
    if not _on() or not isinstance(line, str) or not isinstance(result, dict):
        return result
    text = result.get('corrected')
    if not isinstance(text, str) or text == line:
        return result
    k = len(line.rstrip(' 　\t')) - 1
    if k < 0 or line[k] != 'る':
        return result
    ops = [o for o in difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes() if o[0] != 'equal']
    hit = [o for o in ops if o[0] == 'replace' and o[1] == k and o[2] == k + 1 and text[o[3]:o[4]] == '。']
    if not hit or not _verb_end(line, k):
        return result
    _t, i1, i2, j1, j2 = hit[0]
    new = text[:j1] + 'る' + text[j2:]
    out = dict(result)
    out['corrected'] = new
    out['changed'] = new != line
    ops2 = [o for o in difflib.SequenceMatcher(None, line, new, autojunk=False).get_opcodes() if o[0] != 'equal']
    out['spans'] = [[o[3], o[4]] for o in ops2]
    out['original_spans'] = [[o[1], o[2]] for o in ops2]
    out['details'] = [d for d in result.get('details') or ()
                      if not (isinstance(d, (list, tuple)) and len(d) >= 2 and d[0] == 'る' and d[1] == '。')]
    if new == line:
        # 書き換えが無くなった行の紫は、書き換えた形の上で付けたもの。元の行で付く紫は前の段の答えに無いので外す
        for key in ('odd_spans', 'unsure_spans', 'odd_reasons'):
            if key in result:
                out[key] = []
    return out


def correct_line(line, *args, **kwargs):
    result = _orig['correct_line'](line, *args, **kwargs)
    try:
        # 行の終わりの1字の読み分けをここでまとめて見る: 1語だけの行の 漢語＋か は 化（kana_lattice_place.ka_suffix_line）
        import kana_lattice_place
        result = kana_lattice_place.ka_suffix_line(line, result)
    except Exception:
        pass
    try:
        return keep(line, result)
    except Exception:
        return result


def install():
    import correction_entry as ce
    if 'correct_line' in _orig:
        return
    _orig['correct_line'] = ce.correct_line
    functools.update_wrapper(correct_line, ce.correct_line)
    ce.correct_line = correct_line


def uninstall():
    import correction_entry as ce
    fn = _orig.pop('correct_line', None)
    if fn is not None and ce.correct_line is correct_line:
        ce.correct_line = fn
    correct_line.__dict__.pop('__wrapped__', None)
