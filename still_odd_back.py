# -*- coding: utf-8 -*-
# CorrectNote — 誤字補正メモ帳
# SPDX-License-Identifier: GPL-3.0-or-later
"""
打った漢字を書き換えたのに、直した所そのものにまだ紫が掛かっている行は、元の字に戻して紫だけにする
（fixed_still_odd._still_odd_back を、全部の段の後で見る。2026-11-25 補正担当、正しい文2000行の 客間に→客に）。
切り替え: CN_FSO_STILL_ODD_BACK=0 で前のまま。
"""
import functools

_orig = {}


PARTICLE_REASON = '打った漢字の語の頭を助詞に替える直しになるので、書き換えずに紫だけにしました'


def kanji_to_particle_back(line, result):
    """紫の所の読み直しが、打った漢字だけの所（IME で確定した語）の頭を助詞に替える（赤い外鰓を → 赤いが怒りを）
    なら、元の字に戻して紫だけにする（2026-11-25 補正担当、正しい文2000行の壊した行）。漢字で確定した所の最初の
    字は語の頭で、そこが助詞に変わる直しは語の区切りから作り直していて、打ち違いの説明として遠い。
    CN_KANJI_TO_PARTICLE_BACK=0 で前のまま"""
    import os
    if os.environ.get('CN_KANJI_TO_PARTICLE_BACK') == '0' or not isinstance(result, dict):
        return None
    text = result.get('corrected')
    if not isinstance(text, str) or text == line:
        return None
    import fixed_still_odd as F
    det = [d for d in result.get('details') or () if isinstance(d, (list, tuple)) and len(d) >= 3]
    if not det or not all(d[2] in F.RESPELL for d in det):
        return None
    import difflib
    from morphology import tokenize
    nt = list(tokenize(text))
    marks = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes():
        if tag == 'equal':
            continue
        src = line[i1:i2]
        if not src or not all('一' <= c <= '鿿' for c in src) or j2 <= j1:
            continue
        head = next((t for t in nt if t.start == j1), None)
        if os.environ.get('CN_KANJI_TO_PARTICLE_ONE') != '0':
            # 漢字1字を打った読みが かな1字で、直しも かな1字: 1打の打ち違いを IME が漢字にした形（病院三いきます、
            # 2026-11-26 補正担当）。語の頭を作り直したのではない
            try:
                import correction_entry as _ce
                if _ce._one_kana_kanji_slip(src, text[j1:j2]):
                    continue
            except Exception:
                pass
        if (head is not None and head.pos == '助詞' and 'ぁ' <= text[j1] <= 'ゖ'
                and os.environ.get('CN_KANJI_TO_PARTICLE_TYPED') != '0'):
            # 漢字の所を打った読み（IME の確定）が、その助詞のかなで始まる（農野牛 のやうし → の｜友人）なら、助詞は
            # 打ったとおりの字で、IME が助詞ごと漢字にした形。語の頭を作り直したのではない（2026-11-26 補正担当・
            # bench hand_shift-79）
            try:
                import correction_entry as _ce
                got = _ce._typed_reading_around(line, i1, i2, ())
                hira = lambda x: ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in str(x))
                if got and got[0] == i1 and any(hira(r).startswith(head.surface) for r in got[2]):
                    continue
            except Exception:
                pass
        if (head is not None and head.pos == '助詞' and len(text[j1:j2]) == 1
                and os.environ.get('CN_KANJI_TO_PARTICLE_MARK_KEY') != '0'):
            # 漢字の所を打った読みが 2字で、清音＋゛のキーの隣のかな（かせ: か＋゛のつもりで せ）を濁音1字に読むと
            # 直した助詞（が）になるなら、゛の打ち違いを IME が漢字にした跡（2026-12-01 うにのタイプミスタブ）。
            # CN_KANJI_TO_PARTICLE_MARK_KEY=0 で前のまま
            try:
                import correction_entry as _ce
                import kana_layout as _kl
                got = _ce._typed_reading_around(line, i1, i2, ())
                hira = lambda x: ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in str(x))
                reads = list(got[2]) if got and got[0] == i1 and got[1] == i2 else []
                if not got and os.environ.get('CN_KANJI_TO_PARTICLE_MARK_IME') != '0':
                    # 打鍵の記録が無い行（貼り付け・開いたファイル）は、IME がその漢字を出した読み（逆変換）で見る
                    # （2026-12-02 PC の IME の記録で、かせ→枷 の行が紫に戻っていた）
                    try:
                        import ime_reconvert as _ir
                        r = _ir.ime_reverse_reading(line, i1, i2)
                        if r:
                            reads.append(r)
                    except Exception:
                        pass
                if any(len(hira(r)) == 2 and any(m == text[j1] for m, _d in _kl.mark_slip_candidates(hira(r)[0], hira(r)[1]))
                       for r in reads):
                    continue
            except Exception:
                pass
        if (head is not None and head.pos == '助詞' and os.environ.get('CN_KANJI_TO_PARTICLE_STRAY') != '0'):
            # 漢字の所を打った読み（かず）から隣のキーの余分な1打を抜くと助詞（が）になり、同じ直しで続く所も読み直した
            # （数で来 → ができ）形は、余分な1打で崩れた読みを IME が漢字にした跡（2026-11-26 補正担当 タイピング検査）
            try:
                import correction_entry as _ce
                if _ce._stray_key_kanji(line, line, text, i1, i2, text[j1:j2]):
                    continue
            except Exception:
                pass
        if head is not None and head.pos == '助詞' and 'ぁ' <= text[j1] <= 'ゖ':
            marks.append((i1, i2))
    if not marks:
        return None
    out = dict(result)
    out.update({'corrected': line, 'changed': False, 'spans': [], 'original_spans': [], 'details': [],
                'odd_spans': marks, 'odd_reasons': [(a, b, PARTICLE_REASON) for a, b in marks]})
    out.pop('unsure_spans', None)
    return out


def drop_lone_reasons(result):
    """紫（odd_spans）にも迷い（unsure_spans）にも重ならない理由だけが残った行は、その理由を外す（画面では紫の無い所の
    理由だけが理由欄に出ていた: でばーた の「ー」と「た」・2026-11-25 検査スレッドの写し）。答えと紫は変えない。
    CN_DROP_LONE_REASONS=0 で前のまま"""
    import os
    if os.environ.get('CN_DROP_LONE_REASONS') == '0' or not isinstance(result, dict):
        return result
    reasons = result.get('odd_reasons') or ()
    if not reasons:
        return result
    marks = [tuple(x[:2]) for x in list(result.get('odd_spans') or ()) + list(result.get('unsure_spans') or ())]
    keep = [r for r in reasons if any(a < r[1] and r[0] < b for a, b in marks)]
    if len(keep) == len(reasons):
        return result
    out = dict(result)
    out['odd_reasons'] = keep
    return out


def _mazegaki(line, result):
    # 紫だけの行の交ぜ書きの語（寝ぐせ）を辞書の語にして紫を外す（dict_word_keep.mazegaki_purple）
    try:
        import dict_word_keep as _dwk
        mz = _dwk.mazegaki_purple(line, result)
        return mz if mz is not None else result
    except Exception:
        return result


def correct_line(line, store=None, *args, **kwargs):
    result = _orig['correct_line'](line, store, *args, **kwargs)
    try:
        import fixed_still_odd as F
        back = F._still_odd_back(line, result)
        if back is not None:
            return _mazegaki(line, back)
        import os
        tok = None
        occ = kwargs.get('occurrence_readings')
        if occ and os.environ.get('CN_KANJI_TO_PARTICLE_STRAY') != '0':
            # 打った記録（IME の確定）は段の中でだけ渡るので、ここでも見られるように渡す（_stray_key_kanji が読む）
            try:
                import ime_reconvert as _R
                tok = _R.TYPED.set((line, occ))
            except Exception:
                tok = None
        try:
            back = kanji_to_particle_back(line, result)
        finally:
            if tok is not None:
                _R.TYPED.reset(tok)
        result = back if back is not None else result
    except Exception:
        return result
    result = _mazegaki(line, result)
    try:
        return drop_lone_reasons(result)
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
