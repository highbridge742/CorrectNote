# -*- coding: utf-8 -*-
# CorrectNote — Copyright (C) 2026 Takahashi Yuu; GPL-3.0-or-later.
"""表記ゆれの統一の挙動側（2026-11-29 06:40Z・06:46Z うにさん）。

うにさん「予測変換の、タブ内の周囲でよく使われた単語だけ、表記ゆれを判定します。入力時に、よく使われた語と同一で表記が違うと
判定したものは、下線を付けず、候補の表記に自動補正します。根拠を表示していれば、表記ゆれを統一と書く。」

ここは語を集めて、打った行の補正の頼みに付けるところまで。直すのは補正の側（correction_entry.correct_line の tab_words）。
・語: 予測変換（F5 の行末の候補・f5_predict.around_nouns）と同じ決まり。その行の上下 f5_predict.AROUND_ROWS 行の名詞（2字以上・
  数字だけでない）を数え、数の多い順・同じなら近い順に f5_predict.NOUNS 語まで。打った行そのものは数えない（打ったゆれを
  数えない）。「よく使われた」＝MIN_COUNT 回以上
・読み: 形態素の読み（平仮名・f5_predict.row_noun_items）。読みの無い語は渡さない。IME の確定の読みは使わない（周りの行の語は
  打った時の読みが残っていない行が多い・同じ語の読みは形態素で同じに出る）
・渡すのは打った行（打った行の列 analysis_async.typed_rows）の 'line' の頼みだけ。組むだけの頼み・ほかの行（見えている範囲・
  裏・先読み）には付けない（語の表が変わっても、全部の行は解き直さない）
・形: task['tab_words'] = ((表記, 読み), ...)（数の多い順）。子は correction_entry.correct_line(tab_words=...) に渡す
  （補正の側・batch765・notation_unify）。受けない correct_line には渡さない
・控え: 子は、渡した語のうち「その行の読みに出る読みを持つ語」だけを答えの tab_words_used に残す（並びを決めた形）。解析の控え
  （analysis_cache）に残り、その行を後で解き直す時（打った行でない時）は、その語をもう一度渡す（打った時に統一した形が、起動し
  直しや解き直しで元に戻らない）。その行に関わらない語がいくら変わっても、その行の控えは外れない・解き直さない
CN_SPELLING_UNIFY=0 で付けない。試験: tests_spelling_unify_20261129"""
import os

MIN_COUNT = 2


def enabled(environ=None):
    environ = os.environ if environ is None else environ
    return environ.get('CN_SPELLING_UNIFY') != '0'


def limit():
    import f5_predict
    return f5_predict.NOUNS


def words_for(app, i):
    """打った行 i の上下でよく使われた語 ((表記, 読み, 回数), ...)。"""
    import f5_predict
    got = around_rows(app, i)
    if got is None:
        return ()
    rows, k = got
    return words_from_rows(rows, k, f5_predict.row_noun_items)


def around_rows(app, i):
    """打った行 i の上下 f5_predict.AROUND_ROWS 行（その行を含む）と、その中での i の位置。無ければ None。"""
    import f5_predict
    lines = list(getattr(app, '_prev_lines', None) or ())
    if not 0 <= i < len(lines):
        return None
    rows = f5_predict.AROUND_ROWS
    lo, hi = max(0, i - rows), min(len(lines) - 1, i + rows)
    return tuple(lines[lo:hi + 1]), i - lo


def words_from_rows(lines, i, items_of):
    """lines の i 行目の上下でよく使われた語 ((表記, 読み, 回数), ...)。items_of(行) は行の名詞 [(表記, 読み), ...]。
    本体（前の形）と子（2026-11-30 row_nouns・CN_ROW_NOUNS_CHILD）が同じ数え方を使う。"""
    count, near, reading = {}, {}, {}
    for r in range(len(lines)):
        if r == i or not (lines[r] or '').strip():
            continue
        for surface, yomi in items_of(lines[r]):
            count[surface] = count.get(surface, 0) + 1
            near[surface] = min(near.get(surface, 10 ** 9), abs(r - i))
            if yomi and surface not in reading:
                reading[surface] = yomi
    ranked = sorted(count, key=lambda s: (-count[s], near[s]))[:limit()]
    return tuple((s, reading[s], count[s]) for s in ranked if count[s] >= MIN_COUNT and reading.get(s))


def task_fields(app, i, units_only, previous=None):
    """line_task に足す項目。打った行は今の周りの語、ほかの行は前の答えが使った語（tab_words_used）だけ。"""
    if units_only or not enabled():
        return {}
    try:
        import analysis_async
        if i in analysis_async.typed_rows(app):
            import row_nouns
            if row_nouns.enabled():
                # 本体は形態素に掛けない: 上下の行を頼みに付け、子が同じ数え方で語を作る（2026-11-30 うにさん「作り替える」）
                got = around_rows(app, i)
                return dict(tab_words_rows=got) if got is not None else {}
            words = tuple((s, r) for s, r, _c in words_for(app, i))
        else:
            words = kept_words(previous)
    except Exception:
        return {}
    return dict(tab_words=words) if words else {}


def kept_words(result):
    """前の答えが使った語（その行に関わる語だけ）。"""
    used = (result or {}).get(USED_KEY) if isinstance(result, dict) else None
    try:
        return tuple((str(s), str(r)) for s, r in used or ())
    except Exception:
        return ()


USED_KEY = 'tab_words_used'


def relevant(words, row_reading):
    """渡した語のうち、その行の読みに読みが出る語（並びを決めた形）。row_reading は平仮名。"""
    reading = row_reading or ''
    return tuple(sorted({(str(s), str(r)) for s, r in words or () if r and r in reading}))


def carries_words(task):
    return bool((task or {}).get('tab_words'))
