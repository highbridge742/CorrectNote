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
前回の解析結果を控えておき、次の起動で作り直さずに済ませる。

うにさんの指摘（2026-08-11）:
「1000行あると待ち時間が長い」「前回終了時にキャッシュ保存して、
次回起動時に見たら速くなりませんか」。

977行のタブで解析に 6.08 秒かかっており、その内訳は
文脈語彙 0.6秒・内容語 0.5秒・**補正そのもの 5.0秒**。
補正の結果まで控えれば、起動時はこの全部を飛ばせる。

**なぜ控えを信じてよいか**

起動した時点では、まだ何も学習していない。語彙も文脈ベクトルも
判断も、前回保存したときのまま。つまり **入力がすべて同じ**なので、
計算し直しても同じ結果にしかならない。逆に言えば、
**入力のどれか1つでも違えば控えは使えない**。ここを取り違えると
「古い補正結果を、新しい語彙のもとで表示してしまう」ことになり、
「正しく書いたものを壊さない」に反する。だから照合は厳しくする:

  - 本文（タブの文字列そのもの）が1文字も違わないこと
  - 語彙・文脈ベクトル・辞書索引・判断・選び直しの**中身**が
    同じこと（ファイルの更新時刻ではなく**状態**を見る。
    起動時に英単語を覚え直すのでファイルは必ず書き換わり、
    更新時刻で見ると控えが一度も使えない）
  - 入力方式（かな／ローマ字）が同じこと
  - **直前に確定した語（recent_words）が空**であること。
    これは補正の材料になるが、起動直後は必ず空。空でない状態で
    作った控えは、起動時の状態と食い違うので使わない
  - エンジンの版（下の ENGINE_STAMP）が同じこと

ひとつでも合わなければ、控えをまるごと捨てて普通に解析する。
**疑わしいときは使わない**（設計原則3と同じ構え）。

**この控えはユーザーのメモそのもの**（原文と補正結果）を含むので、
`.gitignore` に入れてリポジトリへは絶対に上げないこと。
"""

import json
import threading
import os
import time
import zlib

# エンジンの版。**補正の中身を変えたら必ず上げること。**
# 上げ忘れると、古い版の結果を新しいエンジンのものとして表示して
# しまう。開発中（.py で動かしているとき）は下の
# `_engine_source_stamp()` が原型ファイルの大きさも見るので
# 自動で食い違いに気付けるが、exe では効かない。
# 2026-08-11c: 項目48-U（前の語に付く語の手前では割らない）で
# 補正の答えが変わった（実機のメモで10行）。上げないと、
# 古い答えを新しいエンジンのものとして表示してしまう。
# 2026-08-11d: 項目48-V（正しく読めた語の途中から窓を始めない）。
# 2026-08-11e: 項目48-W（読めているカタカナ語は溶かさない）。
# 2026-08-11f: 項目48-AA（わざと書いた単体の濁点を消さない）。
# 2026-08-11g: 項目48-AE（連接コストで「読める」を判断する）。
# 2026-08-11j: 項目48-AM（残す側の物差しを絞った。_is_solid）。
# 2026-08-11k: 項目48-AP（送り仮名が無ければ、語幹の読みは使わない）。
# 2026-08-11m: 項目48-AQ（記号が語と数を繋いでいたら式・識別子）。
#              **`l` は数字の1と紛れるので飛ばした。**
# 2026-08-11n: 項目48-AU（漢字1文字は「解析が崩れた印」にしない）。
# 2026-08-11p: 項目48-AV（候補そのものの近さを、支持の証拠にしない）。
# 2026-08-12a: 項目48-AO（打つ順番が入れ替わった濁点・半濁点）／
#              48-AY（48-AV の取り消し）／48-AW・48-BA・48-BB
#              （最初から持っている単語リスト）。
# 2026-08-12b: 項目48-BH〜48-BM（ひらがな→カタカナの種／英語側の
#              audit／文字の並びの検品）。
# 2026-08-12c: 項目48-BN（文字の並びの表をメモから育てる）。
# 2026-08-12d: 項目48-BO / 48-BP（解析の速さ。**補正結果は1行も
#              変わらない**が、控えの作り方が変わるので上げる）。
#              **この表は ENGINE_STAMP を上げなくても育つ**ので、
#              見分けに `charngram` を足した。
# 2026-08-12e: 項目48-BT（控えの見分けを件数から revision へ）／
#              48-BU（触らない語を SCOWL size 70 へ広げた。
#              `callout → fallout` が消える）。
# 2026-08-12f: 項目48-BV（文脈語彙の控えの見分けを shape_revision へ）。
#              消したはずの語が文脈語彙に残っていた。
# 2026-08-13a: 項目48-BY（方針2に「証拠の太さ」の関門を足した）。
#              共通の共起相手が1語だけの類似度を信じていて、
#              `判断の精度` が `判断の制度` に化けていた。
# 2026-08-19a: 項目48-FU（シフトを押し損ねた拗音を漢字にして戻す。
#              `きようちよう ⇒ 強調`）。**新しい直しが増える**ので
#              上げる。実機メモは1行も変わらない（見本の門で守る）。
# 2026-08-19b: 項目48-FX（濁音・半濁音は2打鍵。1文字違いは隣接キーの
#              ときだけ。隣接判定は入力方式で変わる）。
#              **触らなくなるものが増える**（実機メモ 89 → 86 行）。
# 2026-08-19c: 項目48-FY（`つあがり` はローマ字限定。ローマ字では
#              かな1文字の違いが**脱字**のことがあるので通す）。
#              ローマ字入力のときだけ答えが変わる。
# 2026-08-19d: 項目48-FZ（混合塊の経路にも 48-FX の門を通す）。
#              `_resolve_reading_list` / `_resolve_kanji_split` へ
#              `input_method` を渡した。
# 2026-08-19e: 項目48-GB（打ち切りの取りこぼしを直した＋読みの木）。
#              **速さだけの変更ではない**——打ち切りが取りこぼして
#              いた候補が見えるようになるので、まれに答えが変わる
#              （実機メモ・readcheck では diff 0行だった）。
# 2026-08-19f: 項目48-GC（木の取りこぼしを直した＋先の見込み）。
#              置き換えの費用表を `ALL_KANA` で作っていたので、
#              **を・ゐ・ゎ を含む読みへ辿り着けなかった**。
#              取りこぼしていた候補が戻るので、答えが変わりうる
#              （実機メモ・readcheck では diff 0行だった）。
# 2026-08-19g: 項目48-GE（読みを割り出すビームを、読みの木に乗せた）。
#              `set` を回す順で決まっていた**同点の決着**が、
#              並べ直した木の順に変わる。readcheck で1件動いた
#              （化けが別の化けになっただけ。合計は同じ。
#                しかも前の版では**種次第でどちらにもなっていた**）。
# 2026-08-19h: 項目48-GG（末尾の機能語を「途中まで」剥がした形も
#              芯の候補にする）。`あぎらかを → あきらかを`。
#              **新しく届く直しが増える**ので上げる。
# 2026-08-19i: 項目48-GH（直前が漢字のとき剥がした窓の先頭を、
#              2文字までなら**全部**戻す）。`昨日こもれひを →
#              昨日こもれびを`。**新しく届く直しが増える**。
# 2026-08-19j: 項目48-GI（ひらがな連続の道にも、48-FX の
#              「1文字違いは隣のキーのときだけ」を掛けた）。
#              **触らなくなるものが増える**（`こかかん → こうかん`
#              が止まる。かな入力では `きーぼーそ` も止まる）。
# 2026-08-19k: 項目48-GJ（ひらがな連続で先頭を助詞と見て切るのは、
#              **直前に語があるときだけ**）／項目48-GK（**拗音で
#              終わる読みを「活用の断片」扱いしない**。辞書・解除・
#              削除・場所・後者・神社… 534件が直し先として
#              見えていなかった）。**答えが大きく変わる。**
# 2026-08-20a: 項目48-GZ（門の掛け忘れ 5例目・6例目）。
#              **独立したひらがな連続の道**に、芯の再構築が持って
#              いた形だけの門5つを同じに掛けた（末尾の機能語を
#              剥がすと1文字／`を` を含む／終わりが機能語の途中／
#              擬態語／語頭・語末に立たない文字——端は**切った端
#              にだけ**）。あわせて**芯の頭側**に「守る語＋1文字は
#              触らない」を足した。`1つにする。→ 1つくる。` と
#              `ああつにする。→ あいつにする。` が**触らない**に
#              変わる。**触らなくなるものが増える**（実機メモは
#              1行だけ変わる）。
# 2026-08-20b: 項目48-HA（設計25(甲)＋(乙)）。**IME が確定した
#              「表記 → 打った読み」の対を覚え、逆算より先に使う。**
#              `奥悠久子帝` のように**逆算では読みが1つも作れない**
#              塊でも、打った行なら読みが手に入る（項目48-GU の壁①②
#              が消える）。**土俵が広がる向きの変更**なので、
#              いままで「読めないから触らない」で守られていた塊が
#              判断の対象になる（項目48-GU の但し書き）。
#              **対が空なら答えは1件も変わらない**（差していない
#              ときは素通り）。見分けに `ime_readings` を足した。
# 2026-08-20c: 項目48-HB（設計25(乙) の引き方を変えた・案B）。
#              表記の完全一致では**実質引けなかった**（実機51行で
#              変わった行 0・項目48-HA §7-b。対は「IME が一度に
#              確定した範囲」、エンジンが聞くのは「塊」で、塊は語では
#              ないため）。**塊の中を対の表記で切り分けて読みを
#              組み立てる**ようにした（`該当あの範囲` ＝ `該当`＋
#              `あ`＋`の`＋`範囲`）。かなは素通し・覆えない字は逆算で
#              補い、**対を1つも使わない組み立ては返さない**。
#              **1文字だけの対は塊の中では使わない**（`表→おもて` が
#              `時刻表` に紛れないように）。**対が空なら答えは
#              1件も変わらない**のは今までどおり。
# 2026-09-06a: 項目48-RZ〜48-SC（格助詞の連続・人名＋を＋叙述動詞・濁点の
#              位置ずれ・語の列として組み直す道を起こした）で答えが変わる。
# 2026-10-09a: 候補キャッシュを語彙identity/revisionごとに分離。
# 2026-10-22a: v1.15.1。補正（corrector・contextual_repair・last_keystroke・loanword・oddness）の
#              答えが変わるので、古い控えを使わない（public_nominal_cache も同じ印で作り直し）。
# 2026-10-24a: v1.16。10-23・10-24 の束（文節の道・語の組・打鍵間隔・シフトの抜け・キー傾向・
#              形式名詞をかなのまま 等）で補正の答えが変わるので、古い控えを使わない（public_nominal_cache も同じ印）。
ENGINE_STAMP = '2026-10-24a'

# 控えの形式の版。作りを変えたら上げる（古い控えは捨てられる）。
CACHE_VERSION = 1
# 控えを小さくした形の版（2026-11-30・CN_CACHE_SLIM・試験 tests_cache_slim_20261130）: 元の字と同じ補正後の字（c）を書かない・
# 1行の診断（meta.diagnosis）はタブごとの表（'diag'）に1回だけ書いて番号で持つ。前の版のアプリは読まずに捨てる
SLIM_CACHE_VERSION = 2


def slim_on():
    return os.environ.get('CN_CACHE_SLIM') != '0'


def cache_version():
    return SLIM_CACHE_VERSION if slim_on() else CACHE_VERSION

# 控えに残す行数の上限（全タブ合計）。メモが極端に大きいときに
# 控えのほうが重くならないようにする。
MAX_CACHED_LINES = 20000


def _crc(text):
    return zlib.crc32(text.encode('utf-8', 'ignore'))


def _vocab_stamp(store):
    """
    語彙の見分け。**中身から作る**（ファイルの更新時刻ではない）。

    起動時に英単語を覚え直すので vocabulary.json は毎回書き換わる。
    更新時刻で見ると控えが一度も使えない。中身を見れば、
    「同じメモから同じものを覚え直しただけ」なら同じ値になる。

    ★★ **回数と最終使用時刻は、そもそも持っていない**
    （項目48-QG・2026-09-05）。見分けに使うのは
    **語の顔ぶれと、立っているか（solid）**だけ。
    順番に依らないよう XOR で畳む（並べ替えの手間を省くため）。
    """
    # 同じ語彙（同じ store・同じ revision）なら前の答えを使う（2026-11-20 うにさん「文字を打って確定してから、本文に
    # 文字が反映されるまでも重い」: 打鍵のあとの段取りで、控えの指紋のために全語を1回 37ms かけて数え直していた）。
    # revision は語彙が少しでも変わると進む（vocabulary.revision）。CN_VOCAB_STAMP_MEMO=0 で前の形（毎回数える）
    memo_key = None
    if os.environ.get('CN_VOCAB_STAMP_MEMO') != '0':
        try:
            memo_key = (id(store), store.revision())
        except Exception:
            memo_key = None
        if memo_key is not None and _VOCAB_STAMP_MEMO.get('key') == memo_key:
            return list(_VOCAB_STAMP_MEMO['value'])
    try:
        from vocabulary import entry_is_solid as _entry_is_solid
        entries = store.to_list()
    except Exception:
        return None
    n = 0
    total = 0
    mixed = 0
    for e in entries:
        n += 1
        # **`count` ではなく `solid` を見る**（項目48-QG）。巡1の
        # あいだメモリ上には `count`（solid の写し）も居るが、
        # **見分けが写しのほうを見ていると、巡4 で写しを外した
        # 瞬間に指紋が固まる**（＝古い控えを読み続ける）。
        # 読み方の本体は `vocabulary.entry_is_solid` 1本（48-GN）。
        c = 1 if _entry_is_solid(e) else 0
        total += c
        mixed ^= _crc(f"{e.get('reading')}\t{e.get('surface')}\t{c}")
    if memo_key is not None:
        _VOCAB_STAMP_MEMO.clear()
        _VOCAB_STAMP_MEMO.update(key=memo_key, value=(n, total, mixed))
    return [n, total, mixed]


_VOCAB_STAMP_MEMO = {}


def _context_vec_stamp(context_vec):
    """文脈ベクトルの見分け（語数と、共起相手の総数）。"""
    if context_vec is None:
        return None
    try:
        co = context_vec._co
        return [len(co), sum(len(v) for v in co.values())]
    except Exception:
        return None


def _small_store_stamp(obj, methods):
    """
    判断（decisions）・選び直し（choices）の見分け。

    どちらも件数は多くない（実機で 0〜数件）ので、中身をそのまま
    文字列にして畳んでよい。**件数だけでは足りない**: 1つ取り消して
    1つ足すと件数が変わらないため。

    ### ★★ 件数は `len(obj)` で採らない（項目48-QY・2026-09-05）

    `len(DecisionStore)` は**3つの台帳を全部**数える
    （`_rejected` ＋ `_protected` ＋ **`_odd_only`**）。ところが
    `_odd_only`（紫を下げるだけの台帳・48-QU）は**補正の答えを
    1バイトも変えない**ので、ここに入れてはいけない——入れると
    **「紫を1つ下げた」だけで、次の起動でディスクの控えが全部外れる**
    （＝全タブを解析し直す）。

    **見るのは `methods` で渡されたぶんだけ**にする。そうすれば
    「何を見分けに使うか」は**呼び手の1か所で決まる**（48-GN）。
    """
    if obj is None:
        return None
    parts = []
    for name in methods:
        try:
            got = getattr(obj, name)()
        except Exception:
            return None
        parts.append(sorted(repr(x) for x in (got or ())))
    return [sum(len(p) for p in parts), _crc(repr(parts))]


def _charngram_stamp():
    """
    文字の並びの表の見分け（項目48-BN）。

    **この表はメモから育つ**ので、`ENGINE_STAMP` を上げなくても
    中身が変わる。控えたまま使うと、育つ前の判断が残る。
    育てた行数と3連の種類だけ見れば足りる。
    """
    try:
        import charngram
        return list(charngram.stats())
    except Exception:
        return []


def _dict_index_stamp(dict_index):
    if dict_index is None:
        return None
    try:
        st = dict_index.stats()
        return [st.get('readings'), st.get('surfaces')]
    except Exception:
        return None


def _engine_source_stamp(app_dir):
    """
    エンジンの原型ファイルの見分け。

    開発中は .py が手元にあるので、その大きさを見て
    「エンジンが変わったのに ENGINE_STAMP を上げ忘れた」を
    自動で拾う。exe では原型が無いので空になり、
    ENGINE_STAMP と APP_VERSION だけが頼りになる。
    """
    # **最初に呼ばれたとき（起動時の読み込み）の大きさを覚えて、以後は
    # それを返す**（項目48-IW・2026-08-23・実機で発覚）。
    #
    # 保存のたびにディスクを見ると、**動いているエンジンと指紋がずれる**:
    # 古いエンジンで起動したまま `corrector.py` を差し替え、閉じるときに
    # 控えを保存 → 指紋は新しいファイルの大きさ・答えは古いエンジン。
    # 起動し直したアプリは指紋が一致するので**古い答えをそのまま使う**
    # （`外しょつする → 外ショーツする` が直した後も残った）。
    # 指紋は「この答えを出したエンジン」を表すものなので、読み込んだ
    # ときの大きさで固定する。
    global _ENGINE_SOURCES_SEEN
    with _ENGINE_SOURCES_LOCK:      # 起動の準備（prewarm_engine_sources）が作っている途中なら待つ
        _seen = _ENGINE_SOURCES_SEEN
        if _seen is not None and _seen[0] == app_dir:
            return list(_seen[1])
        out = [[name, size, crc] for name, size, crc in _engine_source_files(app_dir)]
        _ENGINE_SOURCES_SEEN = (app_dir, list(out))
        return out


def prewarm_engine_sources(app_dir):
    """起動の準備のあいだに、裏のスレッドで指紋を作っておく（2026-11-01）。原型の .py を全部読むので、ディスクに
    無いとき（起動の直後）は 0.4秒ほどかかる。控えを読むとき（最初の解析）に本体の手で作ると、そのぶん起動が遅れる。
    読み込んだときの姿で固定するのは今までどおり（作った1回を以後も返す）。"""
    try:
        threading.Thread(target=_engine_source_stamp, args=(app_dir,), daemon=True,
                         name='engine-sources').start()
    except Exception:
        pass



# 手で並べた見張りの一覧（起点）。ここから import をたどって、補正の段を漏れなく拾う（_engine_source_files）。
# データの表（.gz など）は、ここに書いたものと同梱の表（bundle_manifest）。
_ENGINE_SOURCES_LISTED = ('analysis_worker.py', 'analysis_async.py', 'analysis_work_app.py',
    'analysis_work.py', 'tab_analysis.py', 'initial_setup.py', 'janome_import.py',
    'corrector.py', 'vocabulary.py', 'kana_layout.py',
    'halfwidth.py', 'romaji_source.py', 'romaji_repair.py', 'loanword.py', 'morphology.py',
    'kanji_guess.py', 'context_vec.py', 'dict_index.py',
    'okurigana.py', 'naturalness.py', 'charngram.py',
    'ngram_ja.py', 'ngram_yomi.py',
    'literal_examples.py', 'reading_segments.py', 'reading_likelihood.py',
    'contextual_repair.py', 'last_keystroke.py', 'inflected_lexicon.py', 'reading_likelihood.py',
    'semantic_roles.py', 'mark_usage.py',
    'repaired_spelling.py', 'kana_spelling.py', 'particle_frames.py',
    'small_vowel_repair.py', 'ime_inverse_gate.py',
    'ime_language.py', 'ime_candidates.py', 'ime_session.py',
    'oddness.py', 'pos_grammar.py',
    # **単語リストも補正の答えを変える**（項目48-BU で
    # 触らない語を広げたら `callout` の扱いが変わった）。
    # 中身だけ差し替えたときに気付けるよう、ここに置く。
    'seed_english.py', 'seed_katakana.py',
    # 英文のスペースの入れ忘れ（項目48-ES）と、その名簿。
    # キーボードの配列の表（項目48-KB）
    'en_space.py', 'seed_english_names.py', 'keyboard_layout.py',
    # 英語の打ち違いと、その使われやすさの表（2026-10-16）
    'en_typo.py', 'en_freq.json.gz',
    # 前後の語で決める英語の取り違えと、その語の組の表（2026-10-23）
    'en_context.py', 'en_context.json.gz',
    # **1語として在るかの表**（項目48-FC）。
    # 差し替えると補正の答えが変わるので見張る。
    'seed_japanese.py', 'seed_japanese.txt.gz',
    # 補正の後段（correction_entry から呼ぶ段とその表・2026-10-30）。ここに無いと、段を
    # 差し替えても控えの古い答えが残る（語の組を直したのに画面で直らなかった）
    'correction_entry.py', 'collocation_repair.py', 'collocation_table.py',
    'ime_reconvert.py', 'ja_wordfreq.json.gz', 'honorific_stem.py', 'pair_choice.py',
    'tatoeba_pairs.json.gz', 'word_pair_mark.py', 'renyou_tail_slip.py', 'semantic_class.py',
    'nearby_one_key.py')

# たどっても答えを変えない画面・保存の側のモジュール。ここで止める（中身を見ず、その先へもたどらない）。
# 漏れても困るのは「画面だけ直しても控えを捨てる」ことだけ（起動のあとの解析がやり直しになる）で、答えは古くならない。
_ENGINE_SOURCES_UI = frozenset((
    'app', 'appearance', 'appearance_art', 'boundary_colors', 'editor_guides', 'emoji_color', 'ui_projection',
    'text_edit', 'text_format', 'text_navigation', 'text_links', 'bookmark_tracking', 'recent_files', 'session',
    'file_format', 'settings', 'pos_font', 'ime_watch', 'ime_events', 'quick_analysis', 'memory_usage',
    'cache_limits', 'usage_counts', 'ui_lang', 'ui_lang_en'))

# 補正の答えに関わらないファイル（指紋に入れない・その先もたどらない）。挙動側の直しやタイピング検査の例文を書き換えるたびに、
# 全部のタブの控えを捨てて全行を解き直していた（2026-11-29 16:06Z うにさん「処理を軽くできるところがないか検討して」）。
# CN_ENGINE_STAMP_TRIM=0 で前の形。試験: tests_engine_stamp_trim_20261130
_ENGINE_SOURCES_NOT_RESULTS = frozenset(('ime_burst', 'ime_intake_core', 'typing_pointer', 'quiet_errors', 'file_same',
                                         'tsf_worker'))      # 子の窓のメッセージの受け渡し（答えに関わらない）
_DATA_NOT_RESULTS = frozenset(('typing_check_samples.txt', 'typing_check_readings.json'))


def _stamp_trim_on():
    return os.environ.get('CN_ENGINE_STAMP_TRIM') != '0'


_IMPORT_LINE = None
_DATA_SUFFIXES = ('.gz', '.bin', '.pickle', '.json', '.txt', '.tsv')


def _import_lines(text):
    """text の import の行の (from の名前, import の名前たち)。'import' の字を探してその行だけ照らす
    （全部の行に正規表現を当てると、原型 14MB で 0.15秒かかった・こちらは 0.01秒）。"""
    out = []
    at = text.find('import')
    while at >= 0:
        start = text.rfind('\n', 0, at) + 1
        end = text.find('\n', at)
        if end < 0:
            end = len(text)
        match = _IMPORT_LINE.match(text, start, end)
        if match:
            out.append(match.groups())
        at = text.find('import', end)
    return out


def _engine_source_files(app_dir):
    """エンジンの原型ファイルを (名前, 大きさ, 中身の CRC32) で返す（2026-11-01）。

    起点（_ENGINE_SOURCES_LISTED と correction_entry・corrector・analysis_worker）から、ファイルの中の
    import の行（関数の中の import も）を字でたどり、手元に .py があるモジュールを全部拾う。correction_entry
    から呼ぶ段（odd_respell・rival_repair など）を手の一覧に足し忘れると、その段だけ差し替えても控えの古い
    答えが残っていた。大きさだけでなく中身の指紋で見る（同じ大きさの書き換えも拾う）。画面の側
    （_ENGINE_SOURCES_UI）では止める。データの表は、手の一覧と同梱の表（bundle_manifest の表の全部。
    モジュールの中に名前が書いてある表を探すと、拾えたのは同梱の表と同じ組で、探すのに 0.1秒かかった）。"""
    global _IMPORT_LINE
    import re
    if _IMPORT_LINE is None:
        _IMPORT_LINE = re.compile(r'^[ \t]*(?:from[ \t]+([A-Za-z_]\w*)[\w.]*[ \t]+import\b|import[ \t]+([A-Za-z_][\w \t,.]*))', re.M)
    try:
        from bundle_manifest import NAMES as bundled
    except Exception:
        bundled = ()
    bundled = set(bundled)
    found = {}

    def read(name):
        try:
            with open(os.path.join(app_dir, name), 'rb') as handle:
                if name.endswith('.gz'):
                    # gzip の終わりの8バイトは中身の CRC32 と大きさ（表を全部読まずに中身の指紋になる）
                    size = os.fstat(handle.fileno()).st_size
                    handle.seek(max(0, size - 8))
                    found[name] = (size, zlib.crc32(handle.read()))
                    return None
                data = handle.read()
        except Exception:
            return None
        found[name] = (len(data), zlib.crc32(data))
        return data

    todo = [n[:-3] for n in _ENGINE_SOURCES_LISTED if n.endswith('.py')]
    todo += ['correction_entry', 'corrector', 'analysis_worker']
    data_names = [n for n in _ENGINE_SOURCES_LISTED if not n.endswith('.py')]
    data_names += sorted(n for n in bundled if n.endswith(_DATA_SUFFIXES))
    trim = _stamp_trim_on()
    if trim:
        data_names = [n for n in data_names if n not in _DATA_NOT_RESULTS]
    seen = set()
    while todo:
        module = todo.pop()
        if module in seen or module in _ENGINE_SOURCES_UI or (trim and module in _ENGINE_SOURCES_NOT_RESULTS):
            continue
        seen.add(module)
        data = read(module + '.py')
        if data is None:
            continue
        text = data.decode('utf-8', 'replace')
        for first, names in _import_lines(text):
            for name in ([first] if first else names.split(',')):
                name = name.strip().split(' ')[0].split('.')[0]
                if name and name not in seen:
                    todo.append(name)
    for name in data_names:
        if name not in found:
            read(name)
    return sorted((name,) + found[name] for name in found)

_ENGINE_SOURCES_SEEN = None
_ENGINE_SOURCES_LOCK = threading.Lock()


def _ime_readings_stamp(ime_readings):
    """
    **IME の読みの対**の見分け（設計25(乙)・項目48-BN と同じ形）。

    この置き場は**打つたびに育つ**ので、`ENGINE_STAMP` を上げなくても
    補正の答えが変わる。控えたまま使うと、**対を覚える前の判断**が
    残る（`奥悠久子帝` を打つ前に解析した行が、そのまま残る）。
    """
    if ime_readings is None:
        return None
    try:
        return list(ime_readings.stamp())
    except Exception:
        return None


def _morphology_backend():
    try:
        from morphology import HAS_JANOME
        return 'janome' if HAS_JANOME else 'fallback'
    except Exception:
        return 'fallback'


def _keyboard_stamp(keyboard):
    """キーボードの配列と形（項目48-KB）。隣接キーが変わるので控えも別。"""
    try:
        import keyboard_layout
        return keyboard_layout.spec_text(keyboard)
    except Exception:
        return 'qwerty_jis/standard'


def build_fingerprint(app_dir, app_version, input_method, recent_words,
                      store=None, context_vec=None, dict_index=None,
                      decisions=None, choices=None, ime_readings=None,
                      keyboard=None):
    """
    「この控えを作ったときの状況」をひとまとめにする。

    recent_words: 直前に確定した語。**空でないなら控えは作らない**
        （起動直後は必ず空なので、食い違いのもとになる）。
    戻り値: 照合に使う辞書。作ってはいけない状況なら None。
    """
    if recent_words:
        return None
    return {
        'cache_version': cache_version(),
        'engine': ENGINE_STAMP,
        'app_version': app_version,
        'engine_sources': _engine_source_stamp(app_dir),
        'input_method': input_method,
        'keyboard': _keyboard_stamp(keyboard),
        'morphology_backend': _morphology_backend(),
        'vocab': _vocab_stamp(store),
        'context_vec': _context_vec_stamp(context_vec),
        'dict_index': _dict_index_stamp(dict_index),
        'charngram': _charngram_stamp(),
        'ime_readings': _ime_readings_stamp(ime_readings),
        'decisions': _small_store_stamp(
            decisions, ('rejected_list', 'protected_list')),
        'choices': _small_store_stamp(choices, ('all_records',)),
        # ひらがなのまま通す語の一覧（kana_keep_list・2026-11-14 うにさん）。一覧が変われば控えは使わない
        'kana_keep': _kana_keep_stamp(),
    }


def _kana_keep_stamp():
    try:
        import kana_keep_list
        return kana_keep_list.version()
    except Exception:
        return None


# 48-WN: 正常/未完を取り違えないため、診断と停止理由も保存する。
_RESULT_METADATA = ('analysis_status', 'stop_reason', 'diagnostic_cycle',
                    'diagnostic_limit', 'diagnosis', 'search_reports', 'contextual_choices',
                    # 表記ゆれの統一でその行が使った語（spelling_unify・2026-11-29）。起動し直した後の解き直しにもう一度渡す
                    'tab_words_used',
                    # どの段が直したか（details と同じ順・補正担当 batch766 stage_names・2026-11-29）
                    'detail_stages',
                    # 行の名詞（F5 の予測・自動候補が本体で形態素に掛けずに数える・row_nouns・2026-11-30）
                    'row_nouns')


def _pack(result):
    """
    1行ぶんの結果を、控えに残せる形にする。

    `correct_line` が返す鍵をそのまま持つ（`changed` は
    original と corrected から作り直せるので持たない）。
    **鍵を増やしたら、ここと `_unpack` の両方に足すこと。**
    足し忘れると、その情報だけが控え経由で失われる。
    """
    packed = {
        'o': result.get('original', ''),
        'c': result.get('corrected', ''),
        'd': [list(x) for x in (result.get('details') or ())],
        's': [list(x) for x in (result.get('spans') or ())],
        'u': [list(x) for x in (result.get('unsure_spans') or ())],
        'os': [list(x) for x in (result.get('original_spans') or ())],
        # 異様と見た範囲（項目48-IR・紫）
        'od': [list(x) for x in (result.get('odd_spans') or ())],
        # **なぜ異様と見たのか**（項目48-MD・2026-08-31）。
        # 候補一覧の「－ 補正根拠 －」だけが読む。控えから欠けても
        # 画面がその場で測り直せるので、古い控えでも困らない。
        'or': [list(x) for x in (result.get('odd_reasons') or ())],
    }


    from copy import deepcopy
    packed['meta'] = {key: deepcopy(result[key]) for key in _RESULT_METADATA if key in result}
    if slim_on() and packed['c'] == packed['o']:
        del packed['c']             # 読む時は元の字（_unpack）
    if kept_answer(result):
        packed['x'] = 1
    # その行がタブ全体の語（文脈）のどの鍵を読んだか（analysis_context.Reads・2026-11-20）。11-08 から補正は行の中で
    # 決めるので、ふつうは空。控えに残すと、起動し直した後に1字打っても、読んでいない行は解き直さずに済む
    # （前は戻した行に記録が無く、文脈が少しでも動くと全部の行がやり直しになっていた）
    evidence = result.get('_context_evidence')
    if isinstance(evidence, dict) and evidence.get('version') == 1:
        packed['ce'] = {key: (list(value) if isinstance(value, tuple) else value) for key, value in evidence.items()}
    return packed


def _unpack(item, diag=None):
    """控えから1行ぶんの結果に戻す。diag: そのタブの診断の表（小さくした形・番号から元の診断に戻す）。"""
    original = item.get('o', '')
    corrected = item.get('c', original)
    result = {
        'original': original,
        'corrected': corrected,
        'changed': corrected != original,
        'details': [tuple(x) for x in (item.get('d') or ())],
        'unsure_spans': [tuple(x) for x in (item.get('u') or ())],
        'spans': [tuple(x) for x in (item.get('s') or ())],
        'original_spans': [tuple(x) for x in (item.get('os') or ())],
        'odd_spans': [tuple(x) for x in (item.get('od') or ())],
        'odd_reasons': [tuple(x) for x in (item.get('or') or ())],
    }


    if item.get('x'):
        result['deferred_stages'] = list(_KEPT_STAGES)
    from copy import deepcopy
    metadata = item.get('meta') or {}
    if not isinstance(metadata, dict):
        raise ValueError('invalid analysis result metadata')
    result.update({key: deepcopy(metadata[key]) for key in _RESULT_METADATA if key in metadata})
    ref = result.get('diagnosis')
    if isinstance(ref, dict) and set(ref) == {'@'}:
        try:
            result['diagnosis'] = deepcopy(diag[int(ref['@'])])
        except Exception:
            raise ValueError('invalid analysis result diagnosis')
    try:
        import result_intern
        result_intern.intern(result)        # 同じ中身の診断・探した記録は1つの物に（本体の私用メモリ・2026-12-01）
    except Exception:
        pass
    if 'row_nouns' in result:
        try:
            import row_nouns
            row_nouns.remember(result)      # 控えから戻した行の名詞も、本体で数えずに使う（2026-11-30）
        except Exception:
            pass
    evidence = item.get('ce')
    if isinstance(evidence, dict) and evidence.get('version') == 1:
        # restored_without_proof の見分け（_context_evidence の有無）を変えないよう、別の名前で持つ（app が文脈の
        # 照合だけに使う）
        result['_disk_context_evidence'] = {key: (tuple(value) if isinstance(value, list) else value)
                                            for key, value in evidence.items()}
    return result


def _read_back(item, diag=None):
    """Says the row came from this file, and so has no record of what it used (tab_analysis.restored_without_proof)."""
    return dict(_unpack(item, diag), _from_file=True)


def _with_diag(item, diag):
    """小さくした形の行: 診断の番号を、そのタブの表の診断に戻した行（元の行は変えない）。番号の無い行はそのまま。"""
    meta = item.get('meta') if isinstance(item, dict) else None
    ref = meta.get('diagnosis') if isinstance(meta, dict) else None
    if not (isinstance(ref, dict) and set(ref) == {'@'}):
        return item
    try:
        value = diag[int(ref['@'])]
    except Exception:
        raise ValueError('invalid analysis result diagnosis')
    return dict(item, meta=dict(meta, diagnosis=value))


class _DiagTable:
    """1つのタブの中の診断を1回だけ書く表（小さくした形）。pack(r) は _pack(r) の診断を番号に替える。"""

    def __init__(self, pack):
        self.rows = []
        self._index = {}
        self._pack = pack

    def pack(self, result):
        packed = self._pack(result)
        meta = packed.get('meta') if isinstance(packed, dict) else None
        if not slim_on() or not meta or 'diagnosis' not in meta:
            return packed
        value = meta['diagnosis']
        try:
            key = json.dumps(value, ensure_ascii=False, sort_keys=True)
        except Exception:
            return packed
        i = self._index.get(key)
        if i is None:
            i = self._index[key] = len(self.rows)
            self.rows.append(value)
        meta['diagnosis'] = {'@': i}
        return packed


def reusable_result(result):
    """A value can be cached only after its computation actually completed."""
    return (isinstance(result, dict) and bool(result)
            and not result.get('pending') and not result.get('analysis_error')
            and result.get('analysis_status') != 'incomplete'
            # the typed row's first answer, a heavy step left out (correction_entry defer_heavy): not final
            and not result.get('deferred_stages'))


# A row read back from this file has no record of what it used (used_keys: up to 480 KB a row, so not saved). After a
# word has moved nobody can say whether its answer still holds, but it is still the best answer there is: it stays,
# marked, and is read again when the hands stop (2026-11-05: such rows fell out at every save, and each restart read them again).
_KEPT_STAGES = ('restored',)


def kept_answer(result):
    """A finished row kept across a move, waiting to be read again."""
    return (isinstance(result, dict) and bool(result)
            and tuple(result.get('deferred_stages') or ()) == _KEPT_STAGES
            and not result.get('pending') and not result.get('analysis_error')
            and result.get('analysis_status') != 'incomplete')


def keep_answer(result):
    return result if kept_answer(result) else dict(result, deferred_stages=list(_KEPT_STAGES))


def _tab_kana(text):
    """そのタブにかな（平仮名・片仮名）が1字以上あるか（analysis_work.tab_has_kana）。分からなければ None。"""
    try:
        from analysis_work import tab_has_kana
        return tab_has_kana(text)
    except Exception:
        return None


_SAVE_LOCK = threading.Lock()
_SAVED_GENERATION = [0]
_GENERATION_COUNTER = [0]


def next_generation():
    """save の generation に渡す番号（呼んだ順に大きくなる）。"""
    with _SAVE_LOCK:
        _GENERATION_COUNTER[0] += 1
        return _GENERATION_COUNTER[0]


def save(path, fingerprint, tabs, partial=None, generation=None, keep_texts=None):
    """
    控えを書き出す。

    partial: {タブの本文: [1行ぶんの結果 or None, ...]}——**途中まで解析したタブの、済んだ行だけ**
        （2026-10-27 うにさん「動作が重い」。最後の行まで終わったタブしか残さなかったので、
        大きなタブは閉じるたびに最初からやり直していた）。鍵は tabs と同じ（本文全体＋指紋）。
        None の行は次の起動で解析し直す。
    generation: 裏で書くとき（app の見回り）の番号（next_generation）。もっと新しい番号が
        既に書いていたら書かない。

    tabs: {タブの本文（文字列）: [1行ぶんの結果, ...]}
        本文そのものを鍵にするので、タブの並べ替えにも耐える。
    fingerprint が None（作ってはいけない状況）なら、
    **古い控えを消して**何も書かない。残しておくと、次の起動で
    食い違った控えを読もうとしてしまう。
    """
    if not path:
        return False
    if fingerprint is None:
        try:
            if os.path.exists(path):
                os.remove(path)
        except Exception:
            pass
        return False
    yields = _save_yields()
    entries = []
    total = 0
    for text, results in (tabs or {}).items():
        if not text or results is None:
            continue
        if any(not reusable_result(r) for r in results):
            continue        # 打ち切られた行を次回起動の完成済み結果にしない
        lines = text.split('\n')
        if len(lines) != len(results):
            continue        # 食い違っている控えは残さない
        if total + len(lines) > MAX_CACHED_LINES:
            continue
        total += len(lines)
        table = _DiagTable(_pack)
        packed_rows = _encoded_list(results, table.pack) if yields else [table.pack(r) for r in results]
        entry = {'text': text, 'tab_has_kana': _tab_kana(text), 'results': packed_rows}
        if table.rows:
            entry['diag'] = table.rows
        entries.append(entry)
    done_texts = {e['text'] for e in entries}
    for text, results in (partial or {}).items():
        if not text or results is None or text in done_texts:
            continue
        lines = text.split('\n')
        if len(lines) != len(results):
            continue
        kept = [r if (reusable_result(r) or kept_answer(r)) and r.get('original') == line else None
                for r, line in zip(results, lines)]
        if not any(r is not None for r in kept):
            continue
        if total + len(lines) > MAX_CACHED_LINES:
            continue
        total += len(lines)
        table = _DiagTable(_pack)
        packed_rows = (_encoded_list(kept, lambda r: None if r is None else table.pack(r)) if yields
                       else [None if r is None else table.pack(r) for r in kept])
        entry = {'text': text, 'tab_has_kana': _tab_kana(text), 'partial': True, 'results': packed_rows}
        if table.rows:
            entry['diag'] = table.rows
        entries.append(entry)
    # 本体のメモリの控え（12タブ）から落ちた、まだ開いているタブの控え（2026-11-15 うにさん: 戻ったタブを大きく
    # 解き直していた）。書き直す前のファイルに同じ指紋で在れば、そのまま残す（中身は前に書いた形のまま・照合は読む時に
    # load_all と同じ）。keep_texts＝いま開いているタブの本文の鍵。既定はオン（2026-11-15・既存の試験の3件を片付けてから）。CN_ANALYSIS_DISK_KEEP=0 で前の形
    if keep_texts and os.environ.get('CN_ANALYSIS_DISK_KEEP') != '0':
        have = {e['text'] for e in entries}
        for entry in _entries_on_disk(path, fingerprint, use_memo=yields):
            text = entry.get('text')
            if not isinstance(text, str) or text in have or text not in keep_texts:
                continue
            n = len(text.split('\n'))
            if total + n > MAX_CACHED_LINES:
                continue
            total += n
            have.add(text)
            entries.append(entry)
    if not entries:
        try:
            if os.path.exists(path):
                os.remove(path)
        except Exception:
            pass
        return False
    data = {'fingerprint': fingerprint, 'tabs': entries}
    with _SAVE_LOCK:
        if generation is not None:
            if generation < _SAVED_GENERATION[0]:
                return False        # もっと新しい中身が、もう書かれている
            _SAVED_GENERATION[0] = generation
        try:
            if yields:
                encoded = [_encode_entry(e) for e in entries]
                text = _dumps_cache(fingerprint, encoded)
            else:
                text = json.dumps(data, ensure_ascii=False)
            import file_same
            if file_same.same(path, text):
                if yields:
                    _remember_written(path, fingerprint, entries, encoded)
                return True
            tmp = path + '.tmp'
            with open(tmp, 'w', encoding='utf-8') as f:
                f.write(text)
            os.replace(tmp, path)
            if yields:
                _remember_written(path, fingerprint, entries, encoded)
            return True
        except Exception:
            _DISK_MEMO.pop(os.path.abspath(path), None)
            return False


def _save_yields():
    """控えの書き出しを、本体の糸を長く待たせない形でするか（2026-11-29・CN_ANALYSIS_SAVE_YIELD=0 で前の形）。

    11-29 03時台のうにさんの記録（字なし）: 30秒ごと（裏で書き出す見回りの間合い）に本体が 0.4〜1.0秒止まり、その間の本体の
    糸の CPU は 0（裏の糸が GIL を持ったまま）。json.dumps（控え全体・数MB）と前のファイルの json.load は、どちらも1回の C の
    呼び出しで終わるまで GIL を離さない。書き出す字は変えずに、小分けに作って合間に手放し、自分が書いたファイルは読み直さない。
    試験: tests_cache_save_yields_20261129"""
    return os.environ.get('CN_ANALYSIS_SAVE_YIELD') != '0'


_YIELD_EVERY = 200      # この数の欄を作るごとに GIL を手放す（1行ぶんの結果1つで数十µs）
# 手放すのは本当に寝る 1ms。time.sleep(0) はすぐ取り戻すので、待っている本体の糸の「5ms で譲らせる」が毎回初めからになり、
# かえって本体が 0.2〜0.5秒待たされた（11-29 この PC：手放さない 最長50ms・sleep(0) 195〜501ms・sleep(0.001) 17ms）
_YIELD_S = 0.001
_YIELD_DEPTH = 4        # 控え → tabs → 1タブ → results → 1行ぶん（ここから下は json.dumps 1回）


class _Encoded(str):
    """もう JSON の字にした値（_dumps_yielding はそのまま並べる）。"""


def _pack_or_none(result):
    return None if result is None else _pack(result)


def _encoded_list(items, pack):
    """[pack(x) for x in items] の JSON の字。1行ずつ詰めて字にし、詰めた形はすぐ捨てる（全部を詰めた
    数十万の小さな表を作って持ち、最後にまとめて捨てると、捨てる間も GIL を離さなかった・11-29 写しで最後に 0.72秒。
    書き出し全体も 2.1秒 → 0.45秒）。"""
    parts = []
    for i, item in enumerate(items):
        parts.append(json.dumps(pack(item), ensure_ascii=False))
        if i % _YIELD_EVERY == _YIELD_EVERY - 1:
            time.sleep(_YIELD_S)
    return _Encoded('[' + ', '.join(parts) + ']')


def _dumps_yielding(obj):
    """json.dumps(obj, ensure_ascii=False) と1字も違わない字を、小分けに作る。合間に少し寝て GIL を手放す。"""
    parts = []
    count = [0]

    def leaf(value):
        parts.append(json.dumps(value, ensure_ascii=False))
        count[0] += 1
        if count[0] % _YIELD_EVERY == 0:
            time.sleep(_YIELD_S)

    def walk(value, depth):
        if isinstance(value, _Encoded):
            parts.append(str.__str__(value))
        elif depth >= _YIELD_DEPTH or not value:
            leaf(value)
        elif isinstance(value, dict):
            if not all(isinstance(key, str) for key in value):
                leaf(value)         # 字でない鍵は json.dumps の決まりで字にする（そのまま任せる）
                return
            parts.append('{')
            for i, (key, item) in enumerate(value.items()):
                parts.append(', ' if i else '')
                parts.append(json.dumps(key, ensure_ascii=False))
                parts.append(': ')
                walk(item, depth + 1)
            parts.append('}')
        elif isinstance(value, (list, tuple)):
            parts.append('[')
            for i, item in enumerate(value):
                if i:
                    parts.append(', ')
                walk(item, depth + 1)
            parts.append(']')
        else:
            leaf(value)
    walk(obj, 0)
    return ''.join(parts)


class _WrittenEntry(dict):
    """自分が書いたファイルの1タブの欄。中身は書いた字のまま（.json）で持ち、dict としては鍵 text だけを見せる
    （_entries_on_disk を使う所は text しか読まない）。書く時は .json をそのまま並べる。"""
    __slots__ = ('json',)

    def __init__(self, text, encoded):
        dict.__init__(self, text=text)
        self.json = encoded


def _encode_entry(entry):
    return entry.json if isinstance(entry, _WrittenEntry) else _dumps_yielding(entry)


def _dumps_cache(fingerprint, encoded_entries):
    """json.dumps({'fingerprint': fingerprint, 'tabs': entries}, ensure_ascii=False) と同じ字（欄は作った字で渡す）。"""
    return '{"fingerprint": %s, "tabs": [%s]}' % (_dumps_yielding(fingerprint), ', '.join(encoded_entries))


# 自分が最後に書いた控えのファイル: {絶対パス: ((時刻, 大きさ), 指紋の JSON, [_WrittenEntry])}。ファイルが書いた時の
# ままなら、読み直さずにこれを使う（_entries_on_disk・CN_ANALYSIS_SAVE_YIELD）。持つのは書いた字だけ（ファイルと同じ大きさ）
_DISK_MEMO = {}


def _stat_key(path):
    st = os.stat(path)
    return (st.st_mtime_ns, st.st_size)


def _remember_written(path, fingerprint, entries, encoded):
    key = os.path.abspath(path)
    try:
        kept = [_WrittenEntry(e.get('text'), j) for e, j in zip(entries, encoded)]
        _DISK_MEMO[key] = (_stat_key(path), json.dumps(fingerprint, ensure_ascii=False), kept)
    except Exception:
        _DISK_MEMO.pop(key, None)


def _entries_on_disk(path, fingerprint, use_memo=False):
    """ファイルに書いてある控えの欄（同じ指紋の時だけ・形は書いたまま）。"""
    if use_memo:
        memo = _DISK_MEMO.get(os.path.abspath(path))
        try:
            if memo is not None and memo[0] == _stat_key(path):
                # 照合は読んだ時と同じ（ファイルの指紋＝書いた指紋を JSON で読み戻したもの）
                if json.loads(memo[1]) != fingerprint:
                    return []
                return [e for e in memo[2] if isinstance(e, dict)]
        except Exception:
            pass
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    except Exception:
        return []
    if not isinstance(data, dict) or data.get('fingerprint') != fingerprint:
        return []
    return [e for e in data.get('tabs') or () if isinstance(e, dict)]


def lookup(path, fingerprint, text):
    """ファイルの控えから、この本文の行の結果（済んだタブなら全部、途中のタブなら済んでいない行は None）。
    照合は起動の時の load_all と同じ。無ければ None。"""
    out, partial = load_all(path, fingerprint)
    if text in out:
        return out[text]
    return partial.get(text)


def load(path, fingerprint):
    """
    控えを読む。状況が少しでも違えば {} を返す（使わない）。

    戻り値: {タブの本文: [1行ぶんの結果, ...]}（最後の行まで済んだタブだけ）
    """
    return load_all(path, fingerprint)[0]


def load_all(path, fingerprint):
    """load と同じ。2つ目に、途中まで済んだタブ {タブの本文: [1行ぶんの結果 or None, ...]} も返す。"""
    if not path or fingerprint is None or not os.path.exists(path):
        return {}, {}
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    except Exception:
        return {}, {}
    if not isinstance(data, dict):
        return {}, {}
    if data.get('fingerprint') != fingerprint:
        return {}, {}   # 状況が違う。まるごと捨てる
    out = {}
    partial = {}
    for entry in data.get('tabs') or ():
        if entry.get('partial'):
            try:
                text = entry['text']
                diag = entry.get('diag')
                results = [None if x is None else _read_back(_with_diag(x, diag)) for x in entry['results']]
            except Exception:
                continue
            lines = text.split('\n')
            if len(lines) != len(results) or entry.get('tab_has_kana') != _tab_kana(text):
                continue
            if any(r is not None and (not (reusable_result(r) or kept_answer(r)) or r['original'] != l)
                   for r, l in zip(results, lines)):
                continue
            partial[text] = results
            continue
        try:
            text = entry['text']
            diag = entry.get('diag')
            results = [_read_back(_with_diag(x, diag)) for x in entry['results']]
        except Exception:
            continue
        if any(not reusable_result(r) for r in results):
            continue
        if len(text.split('\n')) != len(results):
            continue
        # 控えの中身と本文が食い違っていないかも見る
        # （ここが崩れていたら、その控えは信用できない）。
        # 半角→全角はタブにかなが在るときだけ（2026-10-26）。作ったときと違えば使わない
        if entry.get('tab_has_kana') != _tab_kana(text):
            continue
        if any(r['original'] != l
               for r, l in zip(results, text.split('\n'))):
            continue
        out[text] = results
    return out, partial
