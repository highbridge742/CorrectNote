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
janome 内蔵辞書の読み索引。

語の選び直しの候補は、当初は個人語彙（vocabulary.json）だけから
作っていた。しかし個人語彙は「本人が使った語」しか持たないため、
「ひらがな」をドラッグしても「平仮名」が候補に出ない、という
不足が実機で確認された。

そこで janome の内蔵辞書（数十万語）全体を、
  読み  -> 表記の一覧   （ひらがな -> 平仮名, 片仮名...）
  表記  -> 読みの一覧   （時 -> とき, じ）
の両方向で引ける索引にする。「時ッ層」のように漢字が
別の読みで誤変換された場合、表記→読みの逆引きで
「じ」という読みも試せるようになる。

索引の構築には辞書全体の走査が必要で数秒かかるため、
初回に構築したら JSON に保存し、次回からはそれを読み込む。

この索引は手動候補と自動補正の読み復元・候補確認で使う。
空索引と使用可能な索引はresource_statusで区別する（48-WU）。
"""

import json
import os

try:
    from janome_import import (iter_janome_entries, HAS_JANOME,
                               _should_exclude, EXCLUDE_SUB_POS,
                               KANJI2_COST_LIMIT, is_two_kanji_noun)
except Exception:
    HAS_JANOME = False
    EXCLUDE_SUB_POS = ()
    KANJI2_COST_LIMIT = 5600

    def is_two_kanji_noun(surface, pos, sub_pos=None):
        return False

    def iter_janome_entries(min_len=1, max_len=8):
        return iter(())

    def _should_exclude(surface, pos, sub_pos, sub_sub_pos, cost):
        return False

# 索引に入れる品詞。候補として意味を持つ内容語だけに絞る。
# 名詞:接尾 も入れる（「時=じ」「層=そう」のような単漢字の読みは
# 接尾語として辞書に載っていることが多いため）。
#
# ただし実機の janome では辞書エントリから品詞が取れないビルドが
# あることが確認されている（診断で品詞が全件空文字だった）。
# 品詞での絞り込みだけに頼ると、そのようなビルドでは索引が
# 丸ごと空になるか、逆に何も絞り込めず地名・人名・難語まで
# 全部入ってしまう（実機で報告された症状）。
# そこで品詞が取れている場合の絞り込みに加え、
# 語彙取り込み機能（janome_import.py）が使っている
# _should_exclude（コスト・表記パターンによる除外。
# 固有名詞の地名接尾語・カタカナ固有名詞・記号混じり・
# 高コスト＝低頻度の語を弾く）を必ず併用する。
# これは品詞の有無に関係なく効くので、上のような環境でも機能する。
_TARGET_POS = ('名詞', '動詞', '形容詞', '副詞')
_EXCLUDE_SUB = ('数',) + EXCLUDE_SUB_POS

# 1つの読みに対して覚える表記の数。コストの低い（一般的な）順。
_MAX_SURFACES = 10
# 1つの表記に対して覚える読みの数。
_MAX_READINGS = 5

# 索引専用のコスト上限。語彙取り込み機能（GENERAL_COST_LIMIT=4500）より
# さらに厳しくする。「殺伐たる」「ただならぬ」「さしたる」のような
# 文語調の連体詞・形容表現はコストが 4300〜4900 あたりに集中しており、
# 4500 では素通りしてしまうことが実機の診断で分かった
# （地名・人名・難語が多すぎるという報告の主因）。
# 索引は候補を「たくさん見せる」場ではなく、
# 日常的に見て分かる語だけに絞るべきなので、取り込みより絞り込む。
_INDEX_COST_LIMIT = 4000


def _should_prune(surface, pos, sub_pos, sub_sub_pos, cost):
    """候補索引に入れるかどうかの判定。地名・人名・難語をまとめて弾く。"""
    # **漢字2字の名詞は KANJI2_COST_LIMIT（5600）まで索引に持つ**
    # （項目48-OJ・2026-09-02）。`_should_exclude` は 4500 で切るので
    # 先に見る。族の決まりは `janome_import.is_two_kanji_noun` ただ1つ。
    if is_two_kanji_noun(surface, pos, sub_pos):
        if cost is not None and cost <= KANJI2_COST_LIMIT:
            return False
        # 費用は一般性そのものではない。版付きAI分類で一般語と確認した
        # 二字名詞は索引に残す。個人語彙への追加や固有名詞の許可はしない。
        try:
            import kango_tier
            if kango_tier.tier(surface) <= 2:
                return False
        except Exception:
            pass
    if _should_exclude(surface, pos, sub_pos, sub_sub_pos, cost):
        return True
    if cost is not None and cost > _INDEX_COST_LIMIT:
        return True
    return False


# 候補に持つか持たないかを AI が日常の入力で読んで決めた漢字だけの語（2026-11-13 うに「一度も変換しなさそうな語が多い」
# 「樹海 が無い」・everyday_kango_judged.json）。drop: 費用では残るが日常に出ない語（允可・印加・想到・掃蕩・企劃・
# 漸騰・溯及）。add: 費用で刈られていた日常の語（樹海・草原・極上）と読み。加えた語は費用が高いので帯（異様判定の
# あと・F2 の候補）にだけ出る。世の中の読み（world）は変えない。CN_DICT_JUDGED=0 で前のまま
_JUDGED = None


def _load_judged():
    global _JUDGED
    if _JUDGED is not None:
        return _JUDGED
    _JUDGED = ({}, frozenset())
    if os.environ.get('CN_DICT_JUDGED') == '0':
        return _JUDGED
    here = os.path.dirname(os.path.abspath(__file__))
    for path in (os.path.join(here, 'everyday_kango_judged.json'), 'everyday_kango_judged.json'):
        try:
            with open(path, encoding='utf-8') as f:
                data = json.load(f)
            _JUDGED = ({k: frozenset(v) for k, v in (data.get('add') or {}).items()},
                       frozenset(data.get('drop') or ()))
            break
        except Exception:
            continue
    return _JUDGED


def judged_table():
    """AI の判定の表（everyday_kango_judged.json）を読めたか（bundle_manifest の確かめ用）。"""
    add, drop = _load_judged()
    return bool(add or drop)


def _judged(surface, reading):
    """True: 候補に持つ（AI が日常の語と見た）。False: 持たない。None: 前のまま費用で決める。"""
    add, drop = _load_judged()
    if surface in drop:
        return False
    if reading in add.get(surface, ()):
        return True
    return None


# キャッシュの形式が変わったら数字を上げる（古い索引を作り直させる）
CACHE_VERSION = 12  # AI-judged everyday kango (add/drop), 2026-11-13
# 索引として最低限あるべき読みの数。これを下回るものは
# 作りかけ・壊れた索引とみなして作り直す。
# （空の索引が保存されると、候補が一切出ないのに
#   「索引はある」と扱われて原因が分からなくなるため）
_MIN_READINGS = 5000

# 「世の中の語か」を答える集合に入れる読みの長さの上限。
# 長い読みは芯にならないので持たない（大きさを抑える）。
_WORLD_MAX_LEN = 12


def _is_kana(s):
    return all('\u3041' <= c <= '\u3096' or c == 'ー' for c in s)


class DictIndex:
    """
    janome 辞書の読み索引。初回構築＋キャッシュ。

    janome が無い環境ではすべて空を返す（候補が減るだけで壊れない）。
    """

    def __init__(self, cache_path=None):
        self.cache_path = cache_path
        self._by_reading = None    # reading -> [surface, ...]
        self._by_surface = None    # surface -> [reading, ...]
        # **刈り込む前の読み全部**（項目48-DY）。
        # `_by_reading` は地名・人名・難語を刈り込んだあとの
        # 10,584読みしか無い。それだと `かんむり` のような
        # **ふつうの語まで「知らない」**ことになる。
        # 「その並びは世の中の語か」を答えるためだけの集合。
        self._world = None         # {reading, ...}（刈り込まない）
        # **帯**（項目48-OJ・2026-09-02）: 2字漢語の帯（5600まで）のうち、
        # 従来の刈り込み（4000・_should_exclude）なら索引に無かった表記。
        # reading -> {surface, ...}。**①が立っていない道には見せない**
        # （`surfaces_for_reading(..., band=False)`）——造語の道が
        # `未提示 → 未定時`（未定 は帯）を作った（実測）
        self._band = None
        self._inflected = {}

    @property
    def ready(self):
        return self._by_reading is not None

    @property
    def resource_status(self):
        """追加読込なしで、使用できる読み索引の状態を報告する。"""
        if self._by_reading is None:
            state = 'not_initialized'
        elif self._by_reading:
            state = 'available'
        else:
            state = 'empty' if HAS_JANOME else 'missing_dependency'
        return {'state': state, 'readings': len(self._by_reading or {})}

    def ensure_built(self, progress=None):
        """
        索引を使える状態にする。キャッシュがあれば読み込み、
        無ければ辞書を走査して構築・保存する。

        戻り値: 使えるようになったら True
        """
        if self.ready:
            return bool(self._by_reading)
        if self._load_cache():
            self._register_world()
            return True
        if not HAS_JANOME:
            # janome が無ければ空索引として動く
            self._by_reading, self._by_surface = {}, {}
            return False
        self._build(progress)
        self._save_cache()
        self._register_world()
        return bool(self._by_reading)

    def _register_world(self):
        # 形態素解析が、感動詞に割れたかなの名詞（おてほん）を1語に戻す裏付けに使う
        if self._world:
            try:
                import morphology
                morphology._WORLD_READING = self.is_world_reading
            except Exception:
                pass

    # ------------------------------------------------------------
    # 引く
    # ------------------------------------------------------------
    def surfaces_for_reading(self, reading, limit=_MAX_SURFACES, band=True):
        """この読みを持つ表記の一覧（一般的な語から順に）。

        `band=False` なら**帯**（2字漢語の 4000〜5600・項目48-OJ）の表記を
        除く＝従来の索引と同じ顔ぶれ。**①（異様判定）が立っていない道**
        （造語の compose・48-MI の「ただ1つ」・(い) の辞書の先頭）はこちら。
        帯を見るのは `corrector._index_face`（①のあと）と F2 の候補。
        """
        if not self.ready or not reading:
            return []
        got = list(self._by_reading.get(reading, ()))
        if not band and self._band:
            _b = self._band.get(reading)
            if _b:
                got = [s for s in got if s not in _b]
        return got[:limit]

    def inflected_surfaces_for_reading(self, reading):
        """異様判定後の用言候補。一般名詞の頻度フィルターと混ぜない。"""
        return tuple(self._inflected.get(reading, ()))

    def is_world_reading(self, reading):
        """
        **その並びは、世の中に在る語の読みか**（項目48-DY）。

        `surfaces_for_reading` との違い（**使い分けること**）:

            surfaces_for_reading  刈り込んだあとの索引を引く。
                                  「このアプリが提案してよい語か」
            is_world_reading      **刈り込む前**の読み全部を引く。
                                  「日本語として在る並びか」

        後者は**触らない側に倒すため**だけに使う。地名・人名・
        難語も「在る」と答える。`かんむり` は刈り込みで索引から
        落ちているが、**世の中には在る**ので直してはいけない。

        実測（2026-08-16・38語で確かめた）:
            触ってはいけない語  16/16 が「在る」
            壊れている並び      20/22 が「無い」
            （例外の2つは `てんまん`（天満）と `かあちゃん`。
              どちらも本当に在る語なので、判定は正しい）
        """
        if not reading or not self._world:
            return False
        return reading in self._world

    def readings_for_surface(self, surface, limit=_MAX_READINGS):
        """この表記が持ちうる読みの一覧（時 -> とき, じ）。"""
        if not self.ready or not surface:
            return []
        return list(self._by_surface.get(surface, ()))[:limit]

    # ------------------------------------------------------------
    # 構築
    # ------------------------------------------------------------
    def _build(self, progress=None):
        # (コスト, 表記) を読みごとに集め、最後にコスト順で切り詰める。
        #
        # 品詞での絞り込みは「品詞が取れている場合だけ」行う。
        # janome のバージョンによっては辞書エントリから品詞を
        # 取り出せず、全件が空になることがある（実機の診断で判明）。
        # そのようなビルドでは品詞フィルタが無力化されるため、
        # 代わりに _should_exclude（語彙取り込み機能と共通の、
        # コストと表記パターンによる除外）を必ず併用する。
        # これにより、品詞が取れない環境でも地名・人名・難語を弾ける。
        by_reading = {}
        by_surface = {}
        world = set()
        band = {}
        inflected = {}
        from inflected_lexicon import include_entry
        n = 0
        for surface, reading, pos, sub_pos, sub_sub_pos, cost in \
                iter_janome_entries(min_len=1, max_len=18):
            if include_entry(surface, reading, pos, sub_pos):
                choices = inflected.setdefault(reading, {})
                value = cost if cost is not None else 100000
                choices[surface] = min(value, choices.get(surface, 100000))
            # 従来の名詞/世の読み/逆引きの母集合は増やさない。
            if len(surface) > 8:
                continue
            if pos and pos not in _TARGET_POS:
                continue
            if sub_pos and sub_pos in _EXCLUDE_SUB:
                continue
            if not reading or not _is_kana(reading):
                continue
            # **刈り込む前に控える**（項目48-DY）。
            # ここは「世の中に在る読みか」を答えるだけなので、
            # 地名・人名・難語も入れてよい（触らない側に倒すため）。
            if len(reading) <= _WORLD_MAX_LEN:
                world.add(reading)
            judged = _judged(surface, reading)
            if judged is False:
                continue      # AI が日常の入力に出ないと見た漢語（允可・掃蕩・企劃 の類）は候補に持たない
            if judged is not True and _should_prune(surface, pos, sub_pos, sub_sub_pos, cost):
                continue
            # 帯の印（従来の刈り込みなら落ちていた2字漢語・項目48-OJ）
            if (_should_exclude(surface, pos, sub_pos, sub_sub_pos, cost)
                    or (cost is not None and cost > _INDEX_COST_LIMIT)):
                band.setdefault(reading, set()).add(surface)
            by_reading.setdefault(reading, []).append((cost, surface))
            # 表記からの逆引きは、ドラッグ範囲に現れる短い語
            # （時・層・売っ など）にしか使わない。
            # 全ての表記を持つとキャッシュが極端に大きくなるため絞る。
            if len(surface) <= 4:
                by_surface.setdefault(surface, []).append((cost, reading))
            n += 1
            if progress and n % 50000 == 0:
                progress(n)

        # **同じ読みの表記は 段（kango_tier・AI の判断）→ コスト の順**
        # （項目48-OJ）。IPAdic のコストは新聞由来で 過大 < 課題・
        # 高率 < 効率 になるので、コストだけでは先頭が日常語にならない。
        try:
            import kango_tier as _kt
            _tier = _kt.tier
        except Exception:
            def _tier(_s):
                return 3

        def _dedup_sorted(pairs, limit):
            pairs.sort(key=lambda cv: (_tier(cv[1]), cv[0], cv[1]))
            out, seen = [], set()
            for _cost, v in pairs:
                if v in seen:
                    continue
                seen.add(v)
                out.append(v)
                if len(out) >= limit:
                    break
            return out

        self._by_reading = {r: _dedup_sorted(v, _MAX_SURFACES)
                            for r, v in by_reading.items()}
        self._by_surface = {s: _dedup_sorted(v, _MAX_READINGS)
                            for s, v in by_surface.items()}
        self._world = world
        self._band = band
        self._inflected = {rd: sorted(choices, key=lambda sf:
                            (not any('一' <= c <= '鿿' for c in sf), choices[sf], sf))[:12]
                           for rd, choices in inflected.items()}

    # ------------------------------------------------------------
    # キャッシュ
    # ------------------------------------------------------------
    def _save_cache(self):
        if not self.cache_path:
            return
        # 中身の乏しい索引は保存しない。保存してしまうと
        # 次回もそれを読み込んで、候補が出ない状態が固定される。
        if len(self._by_reading or {}) < _MIN_READINGS:
            return
        try:
            tmp = self.cache_path + '.tmp'
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump({'version': CACHE_VERSION,
                           'by_reading': self._by_reading,
                           'by_surface': self._by_surface,
                           'world': sorted(self._world or ()),
                           'inflected': self._inflected,
                           'band': {r: sorted(v) for r, v
                                    in (self._band or {}).items()}},
                          f, ensure_ascii=False)
            os.replace(tmp, self.cache_path)
        except Exception:
            pass    # キャッシュできなくても動作には支障がない

    def _load_cache(self):
        if not self.cache_path or not os.path.exists(self.cache_path):
            return False
        if self._load_compact_cache():
            return True
        try:
            with open(self.cache_path, encoding='utf-8') as f:
                data = json.load(f)
            if data.get('version') != CACHE_VERSION:
                return False        # 古い形式は作り直す
            inflected = data['inflected']
            if not isinstance(inflected, dict):
                return False
            by_reading = data['by_reading']
            by_surface = data['by_surface']
            # 空・極端に小さい索引は壊れているとみなして作り直す
            if len(by_reading) < _MIN_READINGS:
                return False
            self._inflected = inflected
            self._by_reading = by_reading
            self._by_surface = by_surface
            self._world = set(data.get('world') or ())
            self._band = {r: set(v) for r, v
                          in (data.get('band') or {}).items()}
            self._compact()
            self._save_compact_cache()
            return True
        except Exception:
            return False

    # 詰めた形の控え（2026-11-07・解析の子の起動）: 索引の JSON（6.6MB）を読んで詰め直すのに、子を作るたび
    # （最初の1行・簡易入力の最初の1字）と本体の起動で 約0.55秒（雲）かかっていた。詰めた形そのものを pickle で
    # 索引の隣に置き、索引のファイル（大きさ・更新時刻）と形の版が同じなら、それだけを読む（約0.05秒）。中身は
    # 詰め直したものと同じ物（鍵・値・順序）なので答えは同じ。書くのは本体だけ（子はアプリの場所へ書かない）。
    # CN_DICT_INDEX_PICKLE=0 で前の形（JSON を読んで詰める）。
    _COMPACT_SUFFIX = '.compact.pickle'
    _COMPACT_FORMAT = 1

    def _compact_path(self):
        return self.cache_path + self._COMPACT_SUFFIX if self.cache_path else None

    def _compact_stamp(self):
        import compact_tables
        st = os.stat(self.cache_path)
        shape = tuple((c.__name__, tuple(c.__slots__)) for c in
                      (compact_tables._Keys, compact_tables.CompactLists, compact_tables.CompactWords))
        return ('dict_index', self._COMPACT_FORMAT, CACHE_VERSION, st.st_size, st.st_mtime_ns,
                shape, compact_tables._Keys._BLOCK)

    def _compact_parts(self):
        return (self._by_reading, self._by_surface, self._inflected, self._world, self._band)

    @staticmethod
    def _compact_kinds():
        import compact_tables
        lists, words = compact_tables.CompactLists, compact_tables.CompactWords
        return (lists, lists, lists, words, lists)

    def _load_compact_cache(self):
        if os.environ.get('CN_DICT_INDEX_PICKLE') == '0':
            return False
        path = self._compact_path()
        if not path:
            return False
        if self._load_mapped_cache():
            return True
        if not os.path.exists(path):
            return False
        try:
            import safe_pickle   # 読んでよい種類だけ（2026-11-27）
            with open(path, 'rb') as f:
                stamp, parts = safe_pickle.load(f)
            if stamp != self._compact_stamp():
                return False
            parts = tuple(parts)
            if (len(parts) != 5 or not all(isinstance(part, kind) for part, kind in zip(parts, self._compact_kinds()))
                    or len(parts[0]) < _MIN_READINGS):
                return False
        except Exception:
            return False
        (self._by_reading, self._by_surface, self._inflected, self._world, self._band) = parts
        try:
            import multiprocessing
            if multiprocessing.parent_process() is None:
                self._save_mapped_cache(parts)   # pickle の控えから写像の控えへ（本体だけが書く）
        except Exception:
            pass
        return True

    def _save_compact_cache(self):
        if os.environ.get('CN_DICT_INDEX_PICKLE') == '0':
            return
        try:
            import multiprocessing
            if multiprocessing.parent_process() is not None:
                return          # 解析の子はアプリの場所へ書かない
            parts = self._compact_parts()
            if not all(isinstance(part, kind) for part, kind in zip(parts, self._compact_kinds())):
                return          # 詰められなかった（辞書のまま）ときは控えない
            if self._save_mapped_cache(parts):
                return
            import pickle
            path = self._compact_path()
            tmp = '%s.%d.tmp' % (path, os.getpid())
            with open(tmp, 'wb') as f:
                pickle.dump((self._compact_stamp(), parts), f, protocol=4)
            os.replace(tmp, path)
        except Exception:
            pass

    # 写像の控え（2026-11-07・mapped_tables）: 詰めた形の値の文字列と数の並びをファイルの頁で持ち、本体と解析の子で
    # 共有する（子1つ・本体で各 約10MB の専用メモリ）。名前に stamp の印を入れる（写像中は Windows で置き換えられない）。
    # 答えは同じ物。CN_TABLE_MMAP=0 で pickle の控え。
    def _mapped_path(self):
        try:
            import hashlib
            import mapped_tables
            if not mapped_tables.enabled():
                return None
            mark = hashlib.sha1(repr((mapped_tables._MAGIC, self._compact_stamp())).encode('utf-8')).hexdigest()[:12]
            return '%s.%s.mapped' % (self._compact_path(), mark)
        except Exception:
            return None

    def _load_mapped_cache(self):
        path = self._mapped_path()
        if not path or not os.path.exists(path):
            return False
        try:
            import mapped_tables
            ok, parts = mapped_tables.read(path, self._compact_stamp())
            if not ok:
                return False
            parts = tuple(parts)
            if (len(parts) != 5 or not all(isinstance(part, kind) for part, kind in zip(parts, self._compact_kinds()))
                    or len(parts[0]) < _MIN_READINGS):
                return False
        except Exception:
            return False
        (self._by_reading, self._by_surface, self._inflected, self._world, self._band) = parts
        return True

    def _save_mapped_cache(self, parts):
        path = self._mapped_path()
        if not path:
            return False
        try:
            import mapped_tables
            if not mapped_tables.write(path, self._compact_stamp(), tuple(parts)):
                return False
        except Exception:
            return False
        folder, base = os.path.split(self._compact_path())
        for name in os.listdir(folder or '.'):
            full = os.path.join(folder, name)
            if full != path and (name == base or (name.startswith(base + '.') and name.endswith('.mapped'))):
                try:
                    os.remove(full)     # 前の控え（写像中は消せない・次の時に消える）
                except Exception:
                    pass
        # 本体も写像の形に持ち替える（同じ物・頁を子と共有）
        self._load_mapped_cache()
        return True

    def _compact(self):
        """メモリ使用量「低」（2026-10-15）: 読み込んだ索引を小さな形で持つ
        （compact_tables。約 48MB → 約 12MB。鍵・値・順序は同じで、引くのは
        二分探索・約 12µs）。本体も解析の子も、索引はキャッシュから読むので
        どちらにも効く。形を変えられないとき（印の字が混じる等）は辞書のまま。"""
        try:
            import compact_tables
            # どの段階でも小さな形で持つ（2026-11-05: 本体と子で各 約40MB 減る。答えは同じ、速さは測って差なし）
            if not self._by_reading:
                return
            by_reading = compact_tables.CompactLists.of(self._by_reading)
            by_surface = compact_tables.CompactLists.of(self._by_surface)
            inflected = compact_tables.CompactLists.of(self._inflected)
            world = compact_tables.CompactWords.of(self._world or ())
            band = compact_tables.CompactLists.of(
                {r: sorted(v) for r, v in (self._band or {}).items()})
        except Exception:
            return
        self._by_reading, self._by_surface = by_reading, by_surface
        self._inflected, self._world, self._band = inflected, world, band

    def stats(self):
        """索引の状態（診断用）。"""
        return {
            'ready': self.ready,
            'readings': len(self._by_reading or {}),
            'surfaces': len(self._by_surface or {}),
            'has_janome': HAS_JANOME,
            'cache_path': self.cache_path,
        }
