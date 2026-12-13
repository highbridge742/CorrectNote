# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""
平仮名と片仮名が混ざった並び・平仮名で外来語らしい字（ー・小さい ぁぃぅぇぉ）を含む並びを、片仮名の語に寄せる
（2026-11-25 補正担当、うに タイピング検査・Fable 5.2 の提案 P3）。

打つ途中で片仮名への変換が一部だけ掛かった（カレーらいす）・外来語の平仮名の1打違い（すれーライス・ちぅっくいん）
は、片仮名にそろえると外来語の段（loanword）の表で読める。
  - 並びの一部（平仮名を1字以上含む）を片仮名にし、表の語にそのまま一致するか、外来語らしい字がある時だけ
    loanword.fix_katakana_word の1手で表の語に届くかを見る。
  - 直した後の行で、その語が1語として読め、後ろが助詞・助動詞・動詞・記号・行末で始まる時だけ採る。
  - 候補が2つ以上の別の語に割れたら、行の費用が一番低く、2番目より MARGIN 以上低い時だけ。
答えが元の行のまま（紫の有無は問わない）・かな入力の時だけ見る。CN_KANA_KATA_MIX=0 で前のまま。
"""
import functools
import os
import re

_orig = {}
MARGIN = 1500
MIN_LEN = 4
_RUN = re.compile('[ぁ-ゖァ-ヺー]+')
_LOANISH = set('ぁぃぅぇぉゎゔ')


def _on():
    return os.environ.get('CN_KANA_KATA_MIX') != '0'


def _hira(ch):
    return 'ァ' <= ch <= 'ヶ'


def _kata(s):
    return ''.join(chr(ord(c) + 0x60) if 'ぁ' <= c <= 'ゖ' else c for c in s)


def _loanish(sub):
    for i, c in enumerate(sub):
        if c in _LOANISH:
            return True
        if c == 'ー' and i > 0 and 'ぁ' <= sub[i - 1] <= 'ゖ':
            return True
    return False


def _lone_head(line, r0):
    """平仮名の並びが行頭か、空白・記号のすぐ後ろから始まる（並びの前に付く語が無い）。"""
    if r0 == 0:
        return True
    c = line[r0 - 1]
    return not (c.isalnum() or '一' <= c <= '鿿' or c == '々')


def fix(line, result, store):
    if not _on() or not isinstance(line, str) or not isinstance(result, dict):
        return result
    done = result.get('corrected') or line
    ops = []
    if done != line:
        # 別の段が書き換えた行は、その書き換えがみな表の語にそのまま一致する並びの中に収まる時だけ見る
        # （メールあどれす を あれどれす にした・2026-11-25）
        import difflib
        ops = [o for o in difflib.SequenceMatcher(None, line, done, autojunk=False).get_opcodes() if o[0] != 'equal']
    try:
        import loanword as LW
        from morphology import path_cost, tokenize
        vocab = LW._katakana_targets(store)
    except Exception:
        return result
    if not vocab:
        return result
    cands = {}
    # 元の行の解析で、助詞・助動詞が始まる位置（ケーキ｜という の と）。片仮名の語の後ろの平仮名が そこから始まる
    # 助詞なら、語の一部ではなく助詞（作った例: ケーキというのは を ケーキトいうのは にしうる・2026-12-01 うにの誤判定タブ）。
    # CN_KANA_KATA_MIX_PARTICLE=0 で前のまま
    func_at = set()
    content_end = set()
    if os.environ.get('CN_KANA_KATA_MIX_PARTICLE') != '0':
        try:
            _tl = list(tokenize(line))
            func_at = {t.start for t in _tl if t.pos in ('助詞', '助動詞')}
            content_end = {t.end for t in _tl if t.pos in ('名詞', '動詞', '形容詞', '副詞')}
        except Exception:
            func_at = set()
    for m in _RUN.finditer(line):
        run, r0 = m.group(0), m.start()
        has_kata = any('ァ' <= c <= 'ヺ' for c in run)
        if not has_kata and not _loanish(run):
            continue
        n = len(run)
        for i in range(n):
            for j in range(i + MIN_LEN, n + 1):
                sub = run[i:j]
                hira = [c for c in sub if 'ぁ' <= c <= 'ゖ']
                if not hira:
                    continue
                kata_in = any('ァ' <= c <= 'ヺ' for c in sub)
                loan = _loanish(sub)
                if not kata_in and not loan:
                    continue
                # 平仮名と片仮名が混ざる所は、境目が1つだけ（カレー｜らいす）
                if kata_in:
                    kinds = [('ぁ' <= c <= 'ゖ') for c in sub if c != 'ー']
                    if sum(1 for x, y in zip(kinds, kinds[1:]) if x != y) != 1:
                        continue
                    border = next((k for k in range(1, len(sub)) if ('ぁ' <= sub[k] <= 'ゖ') and not ('ぁ' <= sub[k - 1] <= 'ゖ')), None)
                    if border is not None and r0 + i + border in func_at:
                        continue
                    # 平仮名が前に在って片仮名の語が続く形（とき｜は｜ボタン）で、その平仮名が元の行の解析で内容の語の
                    # すぐ後ろの助詞・助動詞の頭なら、語の一部ではなく助詞（2026-12-03 うにの誤判定タブ: は＋片仮名の語 を 1語の片仮名にしていた）
                    if ('ぁ' <= sub[0] <= 'ゖ') and r0 + i in func_at and r0 + i in content_end \
                            and os.environ.get('CN_KANA_KATA_MIX_PARTICLE_HEAD') != '0':
                        continue
                if i == 1 and _lone_head(line, r0) and os.environ.get('CN_KANA_KATA_MIX_LONE_HEAD') != '0':
                    # 平仮名の並びの頭の1字だけを残して後ろを外来語にする形（よ｜かったー → よカッター・う｜にゅーん）。
                    # 並びの前に語が無ければ、残る1字は前の語に付く助詞にもなれず、元の並びは平仮名の言葉（良かったー）
                    # （2026-12-06 補正担当、写しのタブの正しい文）。CN_KANA_KATA_MIX_LONE_HEAD=0 で前のまま
                    continue
                w = _kata(sub)
                target = vocab.get(LW.katakana_to_hiragana(w))
                a, b = r0 + i, r0 + j
                if ops and not (target and all(a <= o[1] and o[2] <= b for o in ops)):
                    continue
                if not target and loan:
                    try:
                        target = LW.fix_katakana_word(w, store)
                    except Exception:
                        target = None
                if not target or target == sub:
                    continue
                new = line[:a] + target + line[b:]
                try:
                    tk = list(tokenize(new))
                except Exception:
                    continue
                pos, ok, nxt_ok = 0, False, False
                for k, t in enumerate(tk):
                    if pos == a and t.surface == target:
                        ok = True
                        e = a + len(target)
                        if k + 1 >= len(tk):
                            nxt_ok = True
                        else:
                            nt = tk[k + 1]
                            nxt_ok = nt.pos in ('助詞', '助動詞', '動詞', '記号') or not ('ぁ' <= nt.surface[0] <= 'ゖ')
                        break
                    pos += len(t.surface)
                if not (ok and nxt_ok):
                    continue
                c = path_cost(new)
                key = (a, b, target)
                cands[key] = (c, new)
    if not cands:
        return result
    ranked = sorted(cands.items(), key=lambda kv: kv[1][0])
    (a, b, target), (best, new) = ranked[0]
    others = [kv for kv in ranked[1:] if kv[0][2] != target]
    if others and others[0][1][0] - best < MARGIN:
        return result
    if path_cost(line) <= best:
        return result
    if new == done:
        return result
    if ops:
        lo, hi = min(o[3] for o in ops), max(o[4] for o in ops)
        if any(not (lo <= x[0] and x[1] <= max(hi, x[0] + 1)) or x[0] < lo for x in result.get('odd_spans') or ()):
            return result
        result = dict(result, odd_spans=[], odd_reasons=[])
    out = dict(result)
    out.update({'corrected': new, 'changed': True, 'spans': [[a, a + len(target)]], 'original_spans': [[a, b]],
                'details': [[line[a:b], target, 'かな入力']],
                'odd_spans': [x for x in result.get('odd_spans') or () if not (x[0] < b and a < x[1])],
                'odd_reasons': [r for r in result.get('odd_reasons') or () if not (r[0] < b and a < r[1])]})
    if out['odd_spans']:
        return result
    out['odd_reasons'] = []      # 紫が残らない行に理由だけ残さない（2026-11-25 検査: ちぅっくいん）
    out.pop('unsure_spans', None)
    return out


def correct_line(line, store=None, *args, **kwargs):
    result = _orig['correct_line'](line, store, *args, **kwargs)
    try:
        method = kwargs.get('input_method', args[2] if len(args) > 2 else 'kana')
        if method != 'kana':
            return result
        return fix(line, result, store)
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
