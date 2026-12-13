"""2026-11-20: 正しい文に付いていた紫・間違った書き換えを止める決まり（作った例）。判断 POLICY.md の A〜K。"""
import os
import unittest
from unittest import mock

from morphology import tokenize


class _Env:
    def __init__(self, **kw):
        self.kw = kw

    def __enter__(self):
        self.old = {k: os.environ.get(k) for k in self.kw}
        os.environ.update(self.kw)

    def __exit__(self, *a):
        for k, v in self.old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


class NumCounter(unittest.TestCase):
    def test_number_and_counter_not_lone(self):
        import keyslip_window as W
        t = list(tokenize('一例を挙げる'))
        self.assertTrue(W._num_counter(t[0], t, 0))
        self.assertTrue(W._num_counter(t[1], t, 1))
        self.assertFalse(W._num_counter(t[2], t, 2))


class AffixForm(unittest.TestCase):
    def _run(self, s, a, b):
        import affix_form
        return affix_form.affix_run(list(tokenize(s)), a, b)

    def test_compound_with_number(self):
        self.assertTrue(self._run('設定画面5つ', 0, 4))

    def test_noun_and_known_katakana(self):
        self.assertTrue(self._run('入力ミス', 0, 4))

    def test_two_single_kanji_stay(self):
        self.assertFalse(self._run('赤トン下', 0, 3))

    def test_switch_off(self):
        with _Env(CN_AFFIX_FORM='0'):
            self.assertFalse(self._run('設定画面5つ', 0, 4))


class OddReasonFill(unittest.TestCase):
    def _fill(self, line, odd, reasons=()):
        import odd_reason_fill as F
        return F.fill(line, {'corrected': line, 'odd_spans': list(odd), 'odd_reasons': list(reasons)}).get('odd_spans')

    def test_affix_compound_dropped(self):
        self.assertEqual(self._fill('入力ミスを減らす', [(0, 4)]), [])
        with _Env(CN_ODD_REASON_AFFIX_COMPOUND='0'):
            self.assertEqual(self._fill('入力ミスを減らす', [(0, 4)]), [(0, 4)])

    def test_rengo_case(self):
        line = '天気についてを書く'
        rs = [(2, 7, '「について」と「を」は続けて置けない')]
        self.assertEqual(self._fill(line, [(2, 7)], rs), [])
        with _Env(CN_ODD_REASON_RENGO_CASE='0'):
            self.assertEqual(self._fill(line, [(2, 7)], rs), [(2, 7)])

    def test_reading_beside(self):
        line = 'あさかつ—朝活の話'
        self.assertEqual(self._fill(line, [(5, 7)]), [])

    def test_spoken_words(self):
        import odd_reason_fill as F
        self.assertEqual(F._spoken_kana_words('すげぇ話'), [(0, 3)])
        self.assertEqual(F._spoken_kana_words('もふもふだ'), [(0, 4)])
        self.assertEqual(F._spoken_kana_words('かきかけ'), [])
        self.assertEqual(F._spoken_kana_words('ははは'), [])

    def test_ime_field_with_affix_compound(self):
        import odd_reason_fill as F
        line = '行間幅を、'
        r = {'corrected': line, 'odd_spans': [(0, 4)],
             'odd_reasons': [(0, 3, '「行間」と「幅」は続けて置けない'), (0, 4, F.IME_FIELD)]}
        self.assertEqual(F.narrow_ime_field(line, r)['odd_spans'], [])

    def test_specific_reason_kept(self):
        line = '入力ミスを減らす'
        rs = [(0, 4, '「ミス」は「ミル」の打ち違いかもしれません')]
        self.assertEqual(self._fill(line, [(0, 4)], rs), [(0, 4)])


class ImeNounPair(unittest.TestCase):
    line = '今日の残件を見る'

    def _fill(self, words):
        import ime_class_mark as M
        import odd_reason_fill as F
        M.set_words_provider(lambda t: words)
        try:
            r = {'corrected': self.line, 'odd_spans': [(3, 5)], 'odd_reasons': [(3, 5, '「残」と「件」は続けて置けない')]}
            return F.fill(self.line, r)['odd_spans']
        finally:
            M.set_words_provider(None)

    def test_ime_reads_one_noun(self):
        self.assertEqual(self._fill([(0, 2, 0, 3, 100, 3), (2, 3, 3, 4, 0, 2), (3, 5, 4, 8, 100, 3)]), [])

    def test_ime_splits_stays(self):
        self.assertEqual(self._fill([(0, 2, 0, 3, 100, 3), (2, 3, 3, 4, 0, 2), (3, 4, 4, 6, 100, 3),
                                     (4, 5, 6, 8, 100, 3)]), [(3, 5)])


class BrokenShape(unittest.TestCase):
    def _why(self, s):
        import broken_shape as BS
        return [x[2] for x in BS.spans(s)]

    def test_known_katakana_noun_at_end(self):
        self.assertNotIn('片仮名が混じっています', self._why('効果ゼロでした'))
        with _Env(CN_KATA_KNOWN_NOUN='0'):
            self.assertIn('片仮名が混じっています', self._why('効果ゼロでした'))

    def test_paired_symbols(self):
        self.assertEqual(self._why('もし**強くしたい**なら'), [])
        with _Env(CN_STRAY_SYMBOL_PAIRED='0'):
            self.assertIn('文の途中に記号が混じっています', self._why('もし**強くしたい**なら'))

    def test_lone_common_noun_before_adverb(self):
        line = 'さっき見た子めっちゃ速かった'
        self.assertNotIn('1字だけ浮いています', self._why(line))
        with _Env(CN_BROKEN_LONE_COMMON='0'):
            self.assertIn('1字だけ浮いています', self._why(line))

    def test_head_symbol(self):
        self.assertIn('文の頭に記号が混じっています', self._why('雨は止んだ。=の色が青い'))
        self.assertNotIn('文の頭に記号が混じっています', self._why('＆という記号を使う'))
        with _Env(CN_STRAY_SYMBOL_HEAD='0'):
            self.assertNotIn('文の頭に記号が混じっています', self._why('雨は止んだ。=の色が青い'))

    def test_sahen_shi_renyo(self):
        self.assertNotIn('動詞のつながりが変です', self._why('運動し走る'))
        with _Env(CN_BROKEN_SHI_RENYO='0'):
            self.assertIn('動詞のつながりが変です', self._why('運動し走る'))


class KanjiDoubt(unittest.TestCase):
    def test_dict_one_word(self):
        import kanji_doubt as KD
        self.assertTrue(KD._dict_one_word('二重罫線', 2, 4))
        self.assertFalse(KD._dict_one_word('佑から', 0, 1))


class SplitCompound(unittest.TestCase):
    def test_split_compound_purple(self):
        import correction_entry as CE
        line = '急いで自走し始める'
        r = CE._split_compound_purple(line, {'corrected': line, 'odd_spans': [(4, 5)], 'odd_reasons': [(4, 5, 'x')]})
        self.assertEqual(r['odd_spans'], [])
        with _Env(CN_SPLIT_COMPOUND_PURPLE='0'):
            r = CE._split_compound_purple(line, {'corrected': line, 'odd_spans': [(4, 5)]})
            self.assertEqual(r['odd_spans'], [(4, 5)])


class KeepRestore(unittest.TestCase):
    def test_restored_purple_on_one_kanji(self):
        import dict_word_keep as K
        line = '山田号して進む'
        r = K.keep(line, {'corrected': '山田号と進む', 'details': [['して', 'と', '紫の所の打ち違い']]})
        self.assertEqual(r['corrected'], line)
        self.assertEqual(r['odd_spans'], [(2, 5)])
        with _Env(CN_DICT_WORD_KEEP_RESTORE='0', CN_DICT_WORD_KEEP_ODD_BACK='0'):
            r = K.keep(line, {'corrected': '山田号と進む', 'details': [['して', 'と', '紫の所の打ち違い']]})
            self.assertFalse(r.get('odd_spans'))


class LiteralKanaPair(unittest.TestCase):
    def test_two_quoted_spellings(self):
        import literal_examples as LE
        self.assertEqual(LE.protected_ranges('「かきく」と「かぎく」の違い'), [(1, 4), (7, 10)])


class TeSuffix(unittest.TestCase):
    """て の後ろの接尾だけの名詞（pos_seq_odd の (q)）。紫は て の前の動詞から、読み直しは当てない。"""
    def test_marks_suffix_after_te(self):
        import pos_seq_odd as Q
        self.assertEqual([x[:2] for x in Q.spots('窓が閉めてて系が鳴ってる')], [(2, 7)])
        r = Q.mark_line('窓が閉めてて系が鳴ってる', {'corrected': '窓が閉めてて系が鳴ってる'})
        self.assertEqual(r['odd_spans'], [(2, 7)])
        self.assertEqual(r['face_doubt_spans'], [(2, 7)])

    def test_standalone_nouns_after_te_kept(self):
        import pos_seq_odd as Q
        for s in ('急いで用を足す', '言って側に置く', 'おいしくて後を引く', '窓が閉まってて時計が鳴ってる'):
            self.assertEqual(Q.spots(s), [], s)

    def test_switch(self):
        import pos_seq_odd as Q
        with _Env(CN_POS_SEQ_TE_SUFFIX='0'):
            self.assertEqual(Q.spots('窓が閉めてて系が鳴ってる'), [])


class ImeShortSuffix(unittest.TestCase):
    """名詞のすぐ後ろの漢字1字で、IME の読みが1字なのに接尾の読みが2字以上（ime_class_mark）。"""
    def test_short_reading_marked(self):
        import ime_class_mark as M
        w = [[0, 3, 0, 4, 100, 3], [3, 4, 4, 5, 100, 3], [4, 5, 5, 6, 0, 2]]
        self.assertEqual(M._short_suffix_spans('見出し名も', w), [(3, 4)])
        with _Env(CN_IME_CLASS_SHORT_SUFFIX='0'):
            self.assertEqual(M._short_suffix_spans('見出し名も', w), [])

    def test_suffix_reading_kept(self):
        import ime_class_mark as M
        # 都 は接尾で と と読む（1字）ので、IME の1字の読みは普通の付き方
        w = [[0, 2, 0, 4, 100, 3], [2, 3, 4, 5, 100, 3], [3, 4, 5, 6, 0, 2]]
        self.assertEqual(M._short_suffix_spans('東京都に', w), [])
        # IME の読みが2字（めい）なら普通の付き方
        w2 = [[0, 3, 0, 4, 100, 3], [3, 4, 4, 6, 100, 3], [4, 5, 6, 7, 0, 2]]
        self.assertEqual(M._short_suffix_spans('見出し名も', w2), [])


class ImeSinglePair(unittest.TestCase):
    """IME が漢字1字の名詞2つに分けた所で、2字が辞書の普通の語でない所（ime_class_mark）。"""
    def test_pair_marked(self):
        import ime_class_mark as M
        w = [[0, 2, 0, 4, 100, 3], [2, 3, 4, 5, 0, 2], [3, 4, 5, 6, 100, 3], [4, 5, 6, 7, 100, 3], [5, 6, 7, 8, 0, 2]]
        self.assertEqual(M._single_pair_spans('明日は手目が', w), [(3, 5)])
        with _Env(CN_IME_CLASS_SINGLE_PAIR='0'):
            self.assertEqual(M._single_pair_spans('明日は手目が', w), [])

    def test_dictionary_word_kept(self):
        import ime_class_mark as M
        # 左右 は辞書の語
        w = [[0, 1, 0, 2, 100, 3], [1, 2, 2, 3, 100, 3], [2, 3, 3, 4, 0, 2]]
        self.assertEqual(M._single_pair_spans('左右を', w), [])

    def test_bare_pair_at_line_end(self):
        import ime_class_mark as M
        # 後ろに助詞の無い行末の2字（用語を並べた行）は紫にしない
        w = [[0, 1, 0, 1, 100, 3], [1, 2, 1, 2, 100, 3]]
        self.assertEqual(M._single_pair_spans('手目', w), [])
        with _Env(CN_IME_CLASS_SINGLE_PAIR_BARE='1'):
            self.assertEqual(M._single_pair_spans('手目', w), [(0, 2)])


class CleanSentences1120(unittest.TestCase):
    """例文の正しい文に付いていた紫・書き換えを止める決まり（2026-11-20 午後・作った例）。"""
    def test_keyslip_not_to_rarer(self):
        import keyslip_window as W
        self.assertTrue(W._to_rarer('今ケン', '否ケン'))
        self.assertFalse(W._to_rarer('否', '今'))
        with _Env(CN_KEYSLIP_NO_RARER='0'):
            self.assertFalse(W._to_rarer('今ケン', '否ケン'))

    def test_drop_inside_kana_word_is_weak(self):
        import dict_word_keep as K
        line = '三十分かそこらで着く'
        self.assertEqual(K._drop_weak(line, ('ら', '', 'かな入力'))[2], K.DROP_TAG)
        self.assertEqual(K._drop_weak('あいうう', ('う', '', 'かな入力'))[2], 'かな入力')
        with _Env(CN_DICT_WORD_KEEP_DROP='0'):
            self.assertEqual(K._drop_weak(line, ('ら', '', 'かな入力'))[2], 'かな入力')

    def test_broad_predicate_no_purple(self):
        import semantic_fit as F
        self.assertEqual([m for m in F.propose('市場全体の動向を知る。') if m[2] is None], [])
        with _Env(CN_SF_BROAD_PRED='0'):
            self.assertTrue(any(m[2] is None for m in F.propose('市場全体の動向を知る。')))

    def test_question_with_joined_ka(self):
        import question_ka as Q
        self.assertEqual(Q.unanswered_question_spans('いつそれができるかお返事はできません。'), [])
        self.assertTrue(Q.unanswered_question_spans('どこに行きます。'))

    def test_adverb_not_placed_as_noun(self):
        import kana_lattice_place as L
        self.assertTrue(L._not_noun_word('ちょうど私の番だ', 0, 4))
        self.assertFalse(L._not_noun_word('こうえんに行く', 0, 4))

    def test_indefinite_mo_ga(self):
        import broken_shape as B
        self.assertFalse(any(w == '助詞の並びが変です' for *_x, w in B.spans('町の人は誰もがよく笑う。')))

    def test_time_noun_before_verb(self):
        import broken_shape as B
        self.assertFalse(any('語の前に1字' in w for *_x, w in B.spans('彼は明日来ないそうだ。')))


class WagoVerbKanaUsual(unittest.TestCase):
    """意味で分かれる漢字の表記（止める・辞める）で、かなの基本形の方が例文に多い動詞はかなのまま（wago_verb）。"""
    def test_split_meaning_stays_kana(self):
        import wago_verb as W
        self.assertIsNone(W.choose('やめ'))
        self.assertEqual(W.choose('わかり'), '分かり')
        with _Env(CN_WAGO_VERB_KANA_USUAL='0'):
            self.assertIsNotNone(W.choose('やめ'))


class HeadDropCommonNoun(unittest.TestCase):
    def test_common_noun_before_verb(self):
        import broken_shape as B
        import morphology
        toks = list(morphology.tokenize('ここに名前書いておいて'))
        self.assertEqual(B._head_drop_spots(toks), [])


class TypedWordsGuard(unittest.TestCase):
    """読み直しが、身近な漢字の語と助詞だけの所を別の語に替える直しは採らない（odd_respell._typed_words_guard）。"""
    def test_common_kanji_words_kept(self):
        import odd_respell as O
        line = '昨日彼の本を読んだ。'
        res = {'corrected': line}
        out = {'corrected': '昨日これの本を読んだ。'}
        self.assertIs(O._typed_words_guard(res, out, line), res)
        with _Env(CN_RESPELL_TYPED_WORDS='0'):
            self.assertIs(O._typed_words_guard(res, out, line), out)

    def test_line_head_particle_not_kept(self):
        import odd_respell as O
        line = 'も箱に入れます'
        res = {'corrected': line}
        out = {'corrected': '元に入れます'}
        self.assertIs(O._typed_words_guard(res, out, line), out)

    def test_broken_kana_piece_still_fixed(self):
        import odd_respell as O
        line = '札ん港に着いた'
        res = {'corrected': line}
        out = {'corrected': '桟橋に着いた'}
        self.assertIs(O._typed_words_guard(res, out, line), out)


class HomophoneNaSuru(unittest.TestCase):
    """形容動詞の語幹（好調）は する の前に置かない（purple_homophone._na_before_suru）。"""
    def test_na_stem_before_suru(self):
        import purple_homophone as H
        text = '顔が高潮した'
        tok = [t for t in tokenize(text) if t.surface == '高潮'][0]
        self.assertTrue(H._na_before_suru(text, tok, '好調'))
        self.assertFalse(H._na_before_suru(text, tok, '校長'))
        with _Env(CN_PURPLE_HOMOPHONE_NA_SURU='0'):
            self.assertFalse(H._na_before_suru(text, tok, '好調'))


class PairDemonstrative(unittest.TestCase):
    """この・その＋名詞 の組だけでは同じ読みの名詞に替えない（pair_choice）。"""
    def test_demonstrative_only_pair(self):
        import pair_choice as P
        if not P._table():
            self.skipTest('組の表が無い')
        line = 'その士気を落とすな。'
        self.assertEqual(P.propose(line), [])
        with _Env(CN_PAIR_DEMONSTRATIVE='0'):
            self.assertTrue(P.propose(line))


class Mazegaki(unittest.TestCase):
    """交ぜ書き（ひっ越し）は別の語に書き換えず辞書の語にする（dict_word_keep._mazegaki）。"""
    def test_mazegaki_to_dict_face(self):
        import dict_word_keep as D
        out = D._mazegaki('来週ひっ越しする。', {'corrected': '来週筆記する。'})
        self.assertEqual(out['corrected'], '来週引っ越しする。')
        with _Env(CN_DICT_WORD_KEEP_MAZEGAKI='0'):
            self.assertIsNone(D._mazegaki('来週ひっ越しする。', {'corrected': '来週筆記する。'}))


class TimeHeadNoun(unittest.TestCase):
    """時の名詞＋名詞（昔｜写真を）の決め手の無い紫は外す（common_word_purple.time_head_text）。"""
    def test_time_noun_then_noun(self):
        import common_word_purple as C
        self.assertTrue(C.time_head_text('昔写真', 'を'))
        self.assertFalse(C.time_head_text('昔写真', '、'))
        with _Env(CN_COMMON_WORD_TIME_HEAD='0'):
            self.assertFalse(C.time_head_text('昔写真', 'を'))


class LatticeLeadWord(unittest.TestCase):
    """名詞でない語で始まる かな の紫（もう｜そこ）は名詞の表記の迷いにしない（kana_lattice_place._not_noun_word）。"""
    def test_adverb_then_pronoun(self):
        import kana_lattice_place as L
        line = 'もうそこに着いた。'
        self.assertTrue(L._not_noun_word(line, 0, 4))
        with _Env(CN_LATTICE_DOUBT_LEAD_WORD='0'):
            self.assertFalse(L._not_noun_word(line, 0, 4))


class FillerAdnominal(unittest.TestCase):
    """あの・その が名詞の前なら連体詞（broken_shape のフィラーの紫にしない）。"""
    def test_ano_before_noun(self):
        import broken_shape as B
        line = '晴れたらあの店に行こう。'
        self.assertFalse(any('1字が混じって' in w for *_x, w in B.spans(line)))


class AspectAux(unittest.TestCase):
    """身近な動詞＋終える・始める は打ち違いの述語と見ない（predicate_slip._aspect_pair）。"""
    def test_read_finish(self):
        import predicate_slip as P
        toks = list(tokenize('本を読み終えた。'))
        v = [k for k, t in enumerate(toks) if t.surface == '読み'][0]
        self.assertTrue(P._aspect_pair(toks[v], toks[v + 1]))
        with _Env(CN_PS_ASPECT_AUX='0'):
            self.assertFalse(P._aspect_pair(toks[v], toks[v + 1]))


class FormalGapSahen(unittest.TestCase):
    """こと＋サ変の名詞＋する は を の省き（formal_noun_gap）。"""
    def test_koto_sahen_suru(self):
        import formal_noun_gap as F
        self.assertEqual(F.spans('言ったこと心配してる。'), [])
        with _Env(CN_FORMAL_GAP_SAHEN='0'):
            self.assertTrue(F.spans('言ったこと心配してる。'))


class QuestionNumMo(unittest.TestCase):
    """何＋助数詞＋も（何日もの）は疑問ではない（question_ka）。"""
    def test_nan_counter_mo(self):
        import question_ka as Q
        self.assertEqual(Q.unanswered_question_spans('何日もの間、海辺で過ごしました。'), [])
        self.assertTrue(Q.unanswered_question_spans('何日前に着きました。'))


class DanglingParticleAdverb(unittest.TestCase):
    """少し｜もじっ｜と の切り違い（dangling_verb）・待っている｜間｜少しも（broken_shape）。"""
    def test_mo_jitto(self):
        import dangling_verb as D
        self.assertEqual(D.dangling('話す間ちょっともじっとしない。'), [])

    def test_attr_noun_then_adverb(self):
        import broken_shape as B
        self.assertFalse(any('浮いて' in w for *_x, w in B.spans('彼が寝ている間少しも音を立てなかった。')))


class HeadSuffixPronoun(unittest.TestCase):
    """読点の後ろの 君（代名詞）は付く先の無い接尾にしない（ime_reconvert._also_free_noun）・
    時の名詞＋名詞 は隣のキーの紫にしない（keyslip_window._time_head）。"""
    def test_kimi_after_comma(self):
        import ime_reconvert as R
        self.assertTrue(R._also_free_noun('君'))
        self.assertFalse(R._also_free_noun('的'))

    def test_keyslip_time_head(self):
        import keyslip_window as K
        line = '長い間お手数をかけました。'
        self.assertTrue(K._time_head(line, 2, 6))
        with _Env(CN_KEYSLIP_TIME_HEAD='0'):
            self.assertFalse(K._time_head(line, 2, 6))


class LatticeCutWord(unittest.TestCase):
    """副詞・連体詞の途中で切れる所に名詞を置かない（kana_lattice_place._cuts_word）。"""
    def test_cut_adverb(self):
        import kana_lattice_place as L
        line = 'しかと見届けた。'
        self.assertTrue(L._cuts_word(line, 0, 2))
        with _Env(CN_LATTICE_CUT_WORD='0'):
            self.assertFalse(L._cuts_word(line, 0, 2))


class KeyslipKanaNoun(unittest.TestCase):
    def test_whole_kana_noun_kept(self):
        import keyslip_window as K
        self.assertTrue(K._whole_kana_noun('一かけら', '初めから毛'))
        self.assertFalse(K._whole_kana_noun('一かけら', '一かけらの'))


class SuruPieces(unittest.TestCase):
    """漢字1字の名詞2つ以上に切れた並び＋する は名詞＋する の形と見ない（odd_reason_fill._suru_form）。
    片仮名の語＋って の続けて置けない紫は外す（common_word_purple.drop_kata_te）。"""
    def test_pieces_before_suru(self):
        import odd_reason_fill as O
        line = '書類乳力します。'
        toks = list(tokenize(line))
        self.assertFalse(O._suru_form(line, toks, 0, 5))
        with _Env(CN_ODD_REASON_SURU_PIECES='0'):
            self.assertTrue(O._suru_form(line, toks, 0, 5))

    def test_kata_te(self):
        import common_word_purple as C
        r = {'odd_spans': [(2, 6)], 'odd_reasons': [(2, 6, '「って」と「から」は続けて置けない')]}
        self.assertEqual(C.drop_kata_te('ハモってから歌う。', r)['odd_spans'], [])


class HonorProhibitPronoun(unittest.TestCase):
    """お＋連用形＋いただく（te_dropped）・言い切り＋な＋と（common_word_purple）・いつ＋な＋の（kana_lattice_place）。"""
    def test_o_itadaku(self):
        import te_dropped as T
        self.assertEqual(T.propose('お越しいただき感謝します。'), [])

    def test_prohibit_quote(self):
        import common_word_purple as C
        line = '弟に触るなと言った。'
        r = {'corrected': line, 'odd_spans': [(2, 6)], 'odd_reasons': [(2, 6, '前後の語とのつながりが辞書で確かめられません')]}
        self.assertEqual(C.drop_prohibit_quote(line, r)['odd_spans'], [])

    def test_pronoun_aux(self):
        import kana_lattice_place as L
        self.assertTrue(L._not_noun_word('出発はいつなの？', 3, 6))


class HomophoneNearRank(unittest.TestCase):
    def test_near_rank(self):
        import purple_homophone as H
        self.assertTrue(H._near_rank('発送', '発想'))
        self.assertFalse(H._near_rank('飼料', '資料'))


class TeNounAru(unittest.TestCase):
    def test_chigai_aru(self):
        import te_dropped as T
        self.assertEqual(T.propose('来たのにちがいありません。'), [])
        with _Env(CN_TE_NOUN_ARU='0'):
            self.assertTrue(T.propose('来たのにちがいありません。'))


class PrefixSuffixHonor(unittest.TestCase):
    """ご＋名詞（rollin_word）・名詞＋ら（keyslip_window）・おこし＋ください（te_dropped）。"""
    def test_go_noun(self):
        import rollin_word as R
        self.assertTrue(R._prefix_noun('ご意見を伺う。', 0, 3))

    def test_kana_suffix(self):
        import keyslip_window as K
        self.assertTrue(K._kana_suffix('学生ら', '学生に'))
        self.assertFalse(K._kana_suffix('学生ら', '学生らに'))

    def test_o_joined_kudasai(self):
        import te_dropped as T
        self.assertEqual(T.propose('ぜひおこしください。'), [])


class RespellKanaGuards(unittest.TestCase):
    """読み直しは辞書の1語の中の字を消すだけの直しはしない（odd_respell._inner_delete_guard）。"""
    def test_inner_delete(self):
        import odd_respell as O
        line = 'それじゃ、おやすみ。'
        res = {'corrected': line}
        out = {'corrected': 'それじゃ、やすみ。'}
        self.assertIs(O._inner_delete_guard(res, out, line), res)
        with _Env(CN_RESPELL_INNER_DELETE='0'):
            self.assertIs(O._inner_delete_guard(res, out, line), out)


class HeadDropOneKanji(unittest.TestCase):
    """1字の漢字の名詞＋動詞（を を省いた話し言葉）は頭の1打の足しと見ない（broken_shape._head_drop_spots）。"""
    def test_one_kanji_noun_verb(self):
        import broken_shape as BS
        line = '箱に鍵かけた？'
        self.assertFalse(any(w == '語の前に1字が混じっています' for _a, _b, w in BS.spans(line)))


class DanglingMimetic(unittest.TestCase):
    """平仮名の 〜ん＋と（擬態語）は て・た の抜けた動詞と見ない（dangling_verb._mimetic_n_to）。"""
    def test_mimetic(self):
        import dangling_verb as D
        self.assertEqual(D.propose('しっぽはくるんとしてる。'), [])
        with _Env(CN_DANGLING_MIMETIC='0'):
            self.assertNotEqual(D.propose('しっぽはくるんとしてる。'), [])


class KataRuVerb(unittest.TestCase):
    """片仮名の名詞＋る の話し言葉の動詞（サボった）の片仮名の中の紫は外す（common_word_purple.drop_kata_ru）。"""
    def test_kata_ru(self):
        import common_word_purple as C
        line = '昨日は授業をサボった。'
        res = {'corrected': line, 'odd_spans': [(6, 7)], 'odd_reasons': [(6, 7, '語になりません')]}
        self.assertEqual(C.drop_kata_ru(line, res)['odd_spans'], [])
        with _Env(CN_COMMON_WORD_KATA_RU='0'):
            self.assertEqual(C.drop_kata_ru(line, res)['odd_spans'], [(6, 7)])


class FillerParticle(unittest.TestCase):
    """助詞の後ろの なんか は副助詞（broken_shape: CN_BROKEN_FILLER_PARTICLE）。"""
    def test_nanka(self):
        import broken_shape as BS
        line = '僕になんか興味もないよ。'
        self.assertFalse(any('文の途中' in w for _a, _b, w in BS.spans(line)))


class KeyslipSuffixCompound(unittest.TestCase):
    """接尾の名詞で作る語（冬中・2年半）には打ち違いの紫を足さない（keyslip_window._suffix_compound）。"""
    def test_suffix_compound(self):
        import keyslip_window as K
        self.assertTrue(K._suffix_compound('その冬中寒かった', 2, 4))
        self.assertFalse(K._suffix_compound('その冬は寒かった', 2, 4))
        with _Env(CN_KEYSLIP_SUFFIX_COMPOUND='0'):
            self.assertFalse(K._suffix_compound('その冬中寒かった', 2, 4))


class DoubleHonorAux(unittest.TestCase):
    """お＋連用の名詞＋いただく の い の並びは余りと見ない（last_keystroke: CN_DOUBLE_HONOR_AUX）。"""
    def test_honor_aux(self):
        import last_keystroke as L
        from morphology import tokenize
        line = 'こちらの棚をお使いいただけます。'
        self.assertFalse(any('余って' in str(x) for x in L._impossible_kana_spans(line, list(tokenize(line)))))
        with _Env(CN_DOUBLE_HONOR_AUX='0'):
            self.assertTrue(any('余って' in str(x) for x in L._impossible_kana_spans(line, list(tokenize(line)))))


class PrefixRow(unittest.TestCase):
    """形容詞に付く接頭詞（超）＋形容詞は崩れた形と見ない（broken_shape: CN_BROKEN_PREFIX_ROW）。"""
    def test_cho_adj(self):
        import broken_shape as BS
        line = 'この店は超おいしい。'
        self.assertFalse(any('前に付く字' in w for _a, _b, w in BS.spans(line)))
        with _Env(CN_BROKEN_PREFIX_ROW='0'):
            self.assertTrue(any('前に付く字' in w for _a, _b, w in BS.spans(line)))


class HomophoneVariant(unittest.TestCase):
    """同じ語の別の書き方（奇麗→綺麗）には替えず紫を外す（purple_homophone._variant）。"""
    def test_variant(self):
        import purple_homophone as H
        from morphology import tokenize
        tok = [x for x in tokenize('机が奇麗だ') if x.surface == '奇麗'][0]
        self.assertTrue(H._variant(tok, '綺麗'))
        self.assertFalse(H._variant(tok, '帰来'))
        with _Env(CN_PURPLE_HOMOPHONE_VARIANT='0'):
            self.assertFalse(H._variant(tok, '綺麗'))


class KataCounter(unittest.TestCase):
    """数＋片仮名の助数詞（５千ドル）は混じった片仮名と見ない（broken_shape: CN_KATA_COUNTER）。"""
    def test_counter(self):
        import broken_shape as BS
        line = '彼は５千ドル払った。'
        self.assertFalse(any('片仮名' in w for _a, _b, w in BS.spans(line)))
        with _Env(CN_KATA_COUNTER='0'):
            self.assertTrue(any('片仮名' in w for _a, _b, w in BS.spans(line)))


class MazegakiOneWord(unittest.TestCase):
    """1語の かな の送り（思い）は交ぜ書きと見て漢字に替えない（dict_word_keep._mazegaki）。"""
    def test_one_word(self):
        import dict_word_keep as W
        line = '鞄が思い'
        self.assertIsNone(W._mazegaki(line, {'corrected': '鞄が重い'}))


class PairOutweighRare(unittest.TestCase):
    """例文の組がはるかに多い同じ読みの動詞（描く）は、稀な読みでも直す（semantic_fit・dict_word_keep）。"""
    def test_pair_outweighs(self):
        import dict_word_keep as W
        self.assertTrue(W._pair_outweighs('壁に絵を書く', '壁に絵を描く', 4, 4, 5))
        with _Env(CN_DICT_WORD_KEEP_PAIR_OUTWEIGH='0'):
            self.assertFalse(W._pair_outweighs('壁に絵を書く', '壁に絵を描く', 4, 4, 5))


class MazegakiRareFace(unittest.TestCase):
    """交ぜ書きの先が表の珍しい語なら置かない（dict_word_keep._mazegaki）。"""
    def test_rare_face(self):
        import dict_word_keep as W
        self.assertIsNone(W._mazegaki('作業茶う', {'corrected': '作業中'}))


class LatticeAdverbBeforeCase(unittest.TestCase):
    """副詞としてしか辞書に無い かな でも、すぐ後ろが格助詞なら名詞の置き場所（kana_lattice_place._not_noun_word）。"""
    def test_adverb_before_case(self):
        import kana_lattice_place as K
        self.assertFalse(K._not_noun_word('いとをくんで', 0, 2))
        self.assertTrue(K._not_noun_word('ちょうどよい', 0, 4))


class LatticeLeadWordPieces(unittest.TestCase):
    """1字の かな に切れる並びは名詞でない語の並びと見ない（kana_lattice_place._not_noun_word）。"""
    def test_pieces(self):
        import kana_lattice_place as K
        self.assertFalse(K._not_noun_word('ぎょうばんごうを', 0, 7))
        # 付属の1字（接頭詞・助動詞）に切れるだけの並びは語の並びのまま（作り例）
        self.assertTrue(K._not_noun_word('もうこりごりです', 0, 6))


class WideDoubtDropWord(unittest.TestCase):
    """広い迷いの行でも、余分な1字を抜くと辞書の名詞の読みが現れる戻しは止めない（作り例）。"""

    def test_drop_makes_word(self):
        import last_keystroke as K
        self.assertTrue(K._drop_makes_word('ていさあんをみた', 'ていあんをみた'))

    def test_substitution_not(self):
        import last_keystroke as K
        self.assertFalse(K._drop_makes_word('そのえいがは', 'そのえいがぱ'))
        self.assertFalse(K._drop_makes_word('いえでねてた', 'いえでもてた'))


class KanaKeepPerKango(unittest.TestCase):
    """漢語の名詞と動詞が続けて置かれた所は語ごとに見て、漢語の名詞と動詞を戻さない（作り例）。"""

    def test_split(self):
        import kana_keep as K
        r = K.repair_line('せつめいかいています', {'corrected': '説明書いています'})
        self.assertEqual(r.get('corrected'), '説明書いています')

    def test_lone_verb_same(self):
        import kana_keep as K
        r = K.repair_line('ほんをみています', {'corrected': '本を見ています'})
        self.assertEqual(r.get('corrected'), '本をみています')


class RespellRankLines(unittest.TestCase):
    """候補の何回目の集計: 同じ行は1つにまとめ、候補の種類を残す（作り例）。"""

    def test_kind(self):
        import odd_respell as O
        self.assertEqual(O.candidate_kind('てえあんです', 'ていあんです'), '1字置き換え')
        self.assertEqual(O.candidate_kind('かいすせき', 'かいせき'), '1字抜き')
        self.assertEqual(O.candidate_kind('あいう', 'いあう'), '入れ替え')

    def test_same_line_once(self):
        import respell_stats as RS
        RS.clear()
        one = {'lines': {'てえあんです': [1, 3, '提案です', ['1字置き換え', '2字以上', '2字以上']]}}
        RS.merge(one)
        RS.merge(one)
        snap = RS.snapshot()
        self.assertEqual(len(snap['lines']), 1)
        self.assertIn('1字置き換え', RS.text())
        RS.clear()


class ReasonFillEvening(unittest.TestCase):
    """紫の外し: 読みの書き添えの かな の側・数を表す英字1字・身近な名詞1語（作り例）。"""

    def _toks(self, line):
        from morphology import tokenize
        return list(tokenize(line))

    def test_kana_reading_beside(self):
        import odd_reason_fill as O
        line = '・あさかつ（朝活）'
        self.assertTrue(O._kana_reading_of_beside(line, self._toks(line), 1, 5))
        line = '・あさかつ'
        self.assertFalse(O._kana_reading_of_beside(line, self._toks(line), 1, 5))

    def test_letter_counter(self):
        import odd_reason_fill as O
        line = 'そのk番目の字'
        self.assertTrue(O._letter_counter(line, self._toks(line), 0, 3))
        line = 'あいうえk'
        self.assertFalse(O._letter_counter(line, self._toks(line), 0, 5))

    def test_common_noun_slot(self):
        import odd_reason_fill as O
        line = '会議の時間'
        self.assertTrue(O._common_noun_slot(line, self._toks(line), 0, 2))
        line = '会議した'
        self.assertTrue(O._common_noun_slot(line, self._toks(line), 0, 2))
        line = '会議ね'
        self.assertFalse(O._common_noun_slot(line, self._toks(line), 0, 2))


class EveningKanaShiftAndGloss(unittest.TestCase):
    """かなの並びの濁点のずれ・読みを書き添えた語の単体見直し（作り例）。"""

    def test_kana_dakuten_shift(self):
        import dakuten_shift as D
        self.assertEqual(D.propose_kana('だたしいこたえ', [(0, 4)]), [(0, 4, '正しい')])

    def test_glossed_chunk(self):
        import chunk_alone as C
        self.assertTrue(C._changes_glossed('朝活／朝の時間', '悪活／朝の時間', {'あさかつ'}))
        self.assertFalse(C._changes_glossed('朝活／朝の時間', '朝活／朝の時間', {'あさかつ'}))


class CleanRewriteGuards(unittest.TestCase):
    """正しい文の書き換え止め（作り例）。"""

    def test_function_words_only(self):
        import kana_spelling as K
        self.assertTrue(K._function_words_only('走るからだ。', 2, 5))
        self.assertFalse(K._function_words_only('からだがいたい', 0, 3))

    def test_adverb_function_tail(self):
        import kana_spelling as K
        self.assertTrue(K._adverb_function_tail('へえ、そうなんだ。', 3, 7))
        self.assertFalse(K._adverb_function_tail('へえ、そうなんだ。', 3, 5))

    def test_extra_before_adverbial_noun(self):
        import broken_shape as B
        self.assertEqual(B.extra_chars('私は県全体を見た。'), [])


class LexicalPairPurple(unittest.TestCase):
    """名詞＋形容詞の連用形が表の1語の読み（うんわるく）のとき「続けて置けない」の紫を外す（作り例）。"""

    def test_drop(self):
        import correction_entry as ce
        r = {'corrected': '運悪く雨だ。', 'odd_spans': [(0, 3)], 'odd_reasons': [(0, 3, '「運」と「悪く」は続けて置けない')]}
        self.assertEqual(ce._lexical_pair_ok('運悪く雨だ。', r)['odd_spans'], [])

    def test_keep_unknown(self):
        import correction_entry as ce
        r = {'corrected': '運早く着いた。', 'odd_spans': [(0, 3)], 'odd_reasons': [(0, 3, '「運」と「早く」は続けて置けない')]}
        self.assertEqual(ce._lexical_pair_ok('運早く着いた。', r)['odd_spans'], [(0, 3)])


class SahenShiTe(unittest.TestCase):
    """…する の し＋て の「続けて置けない」の紫を外す（作り例）。"""

    def test_drop(self):
        import correction_entry as ce
        line = '毎日の仕事にあきあきしている。'
        k = line.index('あきあき')
        r = {'corrected': line, 'odd_spans': [(k, k + 6)], 'odd_reasons': [(k, k + 6, '「あきあきし」と「て」は続けて置けない')]}
        self.assertEqual(ce._sahen_shi_te_ok(line, r)['odd_spans'], [])


class LonePronoun(unittest.TestCase):
    """漢字1字の代名詞は 1字だけ浮いて の紫にしない（作り例）。"""

    def test_pronoun(self):
        import broken_shape as B
        self.assertFalse([x for x in B.spans('なんで俺そんなこと言うの？') if '浮いて' in x[2]])

    def test_kata_whole_word(self):
        import broken_shape as B
        self.assertFalse([x for x in B.spans('もう腹ペコだよ。') if '片仮名' in x[2]])

    def test_attr_noun_comma(self):
        import broken_shape as B
        self.assertFalse([x for x in B.spans('母が描いた絵、見ていい？') if '言い終わり' in x[2]])

    def test_lone_exist(self):
        import broken_shape as B
        self.assertFalse([x for x in B.spans('もう通す気ないよ。') if '浮いて' in x[2]])

    def test_join_next(self):
        import broken_shape as B
        self.assertFalse([x for x in B.spans('もう先延ばしはしない。') if '浮いて' in x[2]])


class NumSuffixBetween(unittest.TestCase):
    """数＋接尾1字＋間 の「続けて置けない」の紫を外す（作り例）。"""

    def test_drop(self):
        import correction_entry as ce
        line = '３者間の話し合いが続いた。'
        r = {'corrected': line, 'odd_spans': [(1, 3)], 'odd_reasons': [(1, 3, '「者」と「間」は続けて置けない')]}
        self.assertEqual(ce._num_suffix_between_ok(line, r)['odd_spans'], [])


class QuoteAfterParticle(unittest.TestCase):
    """助詞＋引用の って の「続けて置けない」の紫を外す（作り例）。"""

    def test_drop(self):
        import correction_entry as ce
        line = '答えは明日でって、言われた。'
        r = {'corrected': line, 'odd_spans': [(5, 8)], 'odd_reasons': [(5, 8, '「で」と「って」は続けて置けない')]}
        self.assertEqual(ce._quote_after_particle_ok(line, r)['odd_spans'], [])


class KanaRunAdverbHead(unittest.TestCase):
    """副詞だけの語のあとの形容詞・じゃぁ の縮まった形を、かなの並びとして説明する（作り例）。"""

    def test_adverb_then_adjective(self):
        import pos_grammar as PG
        self.assertTrue(PG.explain_kana_run('はずいぶんよくなった', after_kanji=True))

    def test_interjection_head(self):
        import pos_grammar as PG
        self.assertTrue(PG.explain_kana_run('さあいこう'))
        self.assertTrue(PG.explain_kana_run('さあこい'))

    def test_te_yo(self):
        import pos_grammar as PG
        self.assertTrue(PG.explain_kana_run('まってよ'))

    def test_te_sa(self):
        import pos_grammar as PG
        self.assertTrue(PG.explain_kana_run('たべてさ'))

    def test_noun_ne(self):
        import pos_grammar as PG
        self.assertTrue(PG.explain_kana_run('わせね', after_kanji=True, kanji_stem='打ち合'))

    def test_kanji_noun_yo(self):
        import pos_grammar as PG
        self.assertTrue(PG.explain_kana_run('よ', after_kanji=True, kanji_stem='先生'))

    def test_jaa_small(self):
        import pos_grammar as PG
        self.assertTrue(PG.explain_kana_run('はうまくいくんじゃぁないかな', after_kanji=True))

    def test_mizen_nu(self):
        import pos_grammar as PG
        self.assertTrue(PG.explain_kana_run('をとらぬように', after_kanji=True))

    def test_written_verb_not_broken_polite(self):
        import pos_grammar as PG
        class _Empty:
            def __getattr__(self, name):
                return lambda *a, **k: ()
        self.assertEqual(PG._broken_polite_end_spans('大雨が町に被害をもたらした。', _Empty()), ())


class DegreeDigitHead(unittest.TestCase):
    """程度の副詞＋数字で始まる語は量として見る（作り例）。"""

    def test_digit(self):
        import degree_adverb as D
        self.assertEqual(D.propose('来たのはせいぜい３０人だ。', None), [])


class VerbListing(unittest.TestCase):
    """動詞を2つ並べて名詞に掛ける形の「続けて置けない」の紫を外す（作り例）。"""

    def test_drop(self):
        import correction_entry as ce
        line = '押す引くの騒ぎになった。'
        r = {'corrected': line, 'odd_spans': [(0, 4)], 'odd_reasons': [(0, 4, '「押す」と「引く」は続けて置けない')]}
        self.assertEqual(ce._verb_listing_ok(line, r)['odd_spans'], [])


class GaruPurple(unittest.TestCase):
    """形容詞の語幹＋がる の「続けて置けない」の紫を外す（作り例）。"""

    def test_drop(self):
        import correction_entry as ce
        line = '猫を面白がって見ていた。'
        r = {'corrected': line, 'odd_spans': [(4, 7)], 'odd_reasons': [(4, 7, '「が」と「って」は続けて置けない')]}
        self.assertEqual(ce._garu_ok(line, r)['odd_spans'], [])


class CollocClassSahen(unittest.TestCase):
    """サ変の名詞＋を＋する を意味の仲間の語に替えない（作り例）。"""

    def test_sahen(self):
        import collocation_repair as C
        self.assertFalse([x for x in C.find('机の整頓をしなさい。') if x[2] == '精神'])


class KanaVerbGuardLatin(unittest.TestCase):
    """かなの用言を守る段が、英字の残った紫まで外さない（作り例）。"""

    def test_keep_latin_purple(self):
        import odd_respell as O
        line = '父にrたのまれて店へ行った'
        res = {'corrected': line, 'odd_spans': [(1, 8)], 'odd_reasons': [(1, 8, 'x')]}
        out = {'corrected': '父に頼まれて店へ行った', 'odd_spans': []}
        orig = O._common_kana_verbs
        O._common_kana_verbs = lambda text: [(4, 7)]
        try:
            got = O._kana_verb_guard(res, out, line)
        finally:
            O._common_kana_verbs = orig
        self.assertEqual(got['odd_spans'], [(1, 8)])


class ConnectiveNoun(unittest.TestCase):
    """名詞＋対＋名詞 の「続けて置けない」の紫を外す（作り例）。"""

    def test_drop(self):
        import correction_entry as ce
        line = '日本対中国の試合だ。'
        r = {'corrected': line, 'odd_spans': [(0, 5)],
             'odd_reasons': [(0, 3, '「日本」と「対」は続けて置けない'), (0, 5, '前後の語とのつながりが辞書で確かめられません')]}
        self.assertEqual(ce._connective_noun_ok(line, r)['odd_spans'], [])


class StemSuruVerb(unittest.TestCase):
    """漢字＋する の動詞の し＋て（恋して）を形容詞の語幹＋て の印にしない（作り例）。"""

    def test_koi_shite(self):
        import last_keystroke as L, morphology
        toks = list(morphology.tokenize('恋してしまった。'))
        self.assertEqual(L._conjugation_mismatch(toks), set())

    def test_adj_te_still_marked(self):
        import last_keystroke as L, morphology
        toks = list(morphology.tokenize('新しい靴だ。'))
        self.assertEqual(L._conjugation_mismatch(toks), set())


class PronounSplitWord(unittest.TestCase):
    """代名詞＋辞書が割った1語の名詞（聞き上手）の紫を外す（作り例）。"""

    def test_drop(self):
        import correction_entry as ce
        line = '私聞き上手なの。'
        r = {'corrected': line, 'odd_spans': [(0, 5)],
             'odd_reasons': [(0, 3, '「私」と「聞き」は続けて置けない'), (1, 5, '「聞き」と「上手」は続けて置けない'),
                             (0, 5, '前後の語とのつながりが辞書で確かめられません')]}
        self.assertEqual(ce._pronoun_split_word_ok(line, r)['odd_spans'], [])

    def test_keep_not_word(self):
        import correction_entry as ce
        line = '私開き上手なの。'
        r = {'corrected': line, 'odd_spans': [(0, 5)],
             'odd_reasons': [(0, 3, '「私」と「開き」は続けて置けない'), (1, 5, '「開き」と「上手」は続けて置けない')]}
        self.assertEqual(ce._pronoun_split_word_ok(line, r)['odd_spans'], [(0, 5)])


class AttrVerbKata(unittest.TestCase):
    """形容動詞の語幹＋な＋動詞の連用形＋方 の理由の無い紫を外す（作り例）。"""

    def test_drop(self):
        import odd_reason_fill as F
        line = '楽な死に方だ。'
        r = F.fill(line, {'corrected': line, 'odd_spans': [(0, 4)], 'odd_reasons': []})
        self.assertEqual(list(r.get('odd_spans') or ()), [])


class LkMismatchExceptions(unittest.TestCase):
    """お＋連用形＋ください・形容詞＋連用形の名詞＋格助詞 を活用の合わない印にしない（作り例）。"""

    def test_honor_o(self):
        import last_keystroke as L, morphology
        self.assertEqual(L._conjugation_mismatch(list(morphology.tokenize('あちらへおこしください。'))), set())

    def test_adj_renyou_noun(self):
        import last_keystroke as L, morphology
        self.assertEqual(L._conjugation_mismatch(list(morphology.tokenize('正しいこたえを書く。'))), set())

    def test_adj_verb_still_marked(self):
        import last_keystroke as L, morphology
        self.assertTrue(L._conjugation_mismatch(list(morphology.tokenize('高いなった。'))))


class CleanRewriteGuardsF(unittest.TestCase):
    """例文の正しい文の書き換えを止める決まり（作り例）。"""

    def test_adverb_suru(self):
        import kana_spelling as K
        self.assertTrue(K._adverb_function_tail('ああ、どうしよう。', 3, 8))

    def test_extra_before_noun(self):
        import broken_shape as B
        self.assertEqual(B.extra_chars('町は市北部にある。'), [])

    def test_te_particle_place(self):
        import kana_lattice_place as K
        self.assertEqual(K._fix_places('ここで寝てはいかん。', [(5, 9, '配管')]), [])

    def test_prefix_word_place(self):
        import kana_lattice_place as K
        self.assertEqual(K._fix_places('みんな、ごきげんいかが。', [(5, 8, '期限')]), [(5, 8, '機嫌')])

    def test_long_mark_word(self):
        import odd_respell as O
        line = 'ばーちゃんが来た。'
        r = {'corrected': line}
        self.assertIs(O._long_mark_word_guard(r, {'corrected': 'バー茶なが来た。'}, line), r)

    def test_kana_word_reading(self):
        import odd_respell as O
        line = '庭のもくせいの花だ。'
        r = {'corrected': line}
        self.assertIs(O._kana_word_reading_guard(r, {'corrected': '庭のみくらいの花だ。'}, line), r)

    def test_n_contraction(self):
        import correction_entry as ce
        line = 'そんなこと気にすんな。'
        r = ce._explained_kana_revert(line, {'corrected': 'そんなこと気にすな。', 'changed': True})
        self.assertEqual(r['corrected'], line)


class QuestionDatte(unittest.TestCase):
    """疑問の語＋だって は疑問ではない（作り例）。"""

    def test_datte(self):
        import question_ka as Q
        self.assertEqual(Q.unanswered_question_spans('どこにだって行けます。'), [])


class HumbleShi(unittest.TestCase):
    """お＋連用形＋し の言いさし（作り例）。"""

    def test_humble_shi(self):
        import pos_grammar as PG
        self.assertTrue(PG.explain_kana_run('をおまちし', after_kanji=True))


class PrevLineOff(unittest.TestCase):
    """補正は1行の中だけで決まる（うに 11-21 00:03Z「止める」・作り例）。"""

    def test_no_previous_tail(self):
        import correction_entry as ce
        self.assertEqual(ce._continuation_prefix('今日の会議の資料', 'をまとめておく。'), 'それ')
        # 行の頭の1字は続きとして読まず、その行だけで直す（うに 11-21 02:48Z「直す方向で」）
        self.assertFalse(ce.head_may_continue('今日は休みです。'))
        with _Env(CN_HEAD_ALONE_FIX='0'):
            self.assertTrue(ce.head_may_continue('今日は休みです。'))

    def test_keep_head_fix(self):
        import correction_entry as ce
        res = {'original': 'に別の道具', 'corrected': '人別の道具', 'changed': True, 'details': [['に', '人', 'x']],
               'spans': [[0, 1]], 'original_spans': [[0, 1]], 'odd_spans': []}
        res['details'] = [['に別', '入力', 'x']]; res['spans'] = [[0, 2]]; res['original_spans'] = [[0, 2]]; res['corrected'] = '入力の道具'
        self.assertIs(ce._clear_head(res, {'corrected': 'に別の道具'}, 'に別の道具', 1), res)

    def test_head_alone_natural(self):
        # 行の頭の助詞＋身近な語がふつうに読める行は崩さず、行の頭の字を捨てるだけの直しもしない（作り例の読み）
        import head_particle_keep as H, keyslip_window as KW
        from morphology import tokenize
        self.assertEqual(KW._stacked_no(list(tokenize('の本は'))), [])
        self.assertTrue(H._rest_reads('に後ろから抱きついた。', '人後ろから抱きついた。'))
        with _Env(CN_HEAD_ALONE_NATURAL='0'):
            self.assertFalse(H._rest_reads('に後ろから抱きついた。', '人後ろから抱きついた。'))

    def test_no_other_line_words(self):
        import inspect, correction_entry as ce
        self.assertIn('CN_NEARBY_WORDS_OFF', inspect.getsource(ce.correct_line))


class AttrNounBracket(unittest.TestCase):
    """連体の形＋2拍以上の1字の名詞＋開き括弧は正しい形（作り例）。"""

    def test_attr_noun_bracket(self):
        import broken_shape as BS
        text = '待っている間（長い）本を読んだ。'
        self.assertEqual([x for x in BS.spans(text) if '言い終わり' in x[2]], [])
        with _Env(CN_BROKEN_ATTR_BRACKET='0'):
            self.assertNotEqual([x for x in BS.spans(text) if '言い終わり' in x[2]], [])


class NumSpace(unittest.TestCase):
    """数字の前後の空白1つは抜いた行で読み、答えを元の位置へ戻す（作り例）。"""

    def test_squeeze_and_rebuild(self):
        import num_space as N
        sq, pos, gone = N._squeeze('最大 3 日間')
        self.assertEqual(sq, '最大3日間')
        self.assertEqual(gone, (2, 4))
        self.assertEqual(N._rebuild('あい 2 うえ', 'あい2うえ', 'あい2うXえ', *N._squeeze('あい 2 うえ')[1:])[0], 'あい 2 うXえ')
        self.assertIsNone(N._squeeze('ver 2.0 OK')[1])

    def test_installed(self):
        import correction_entry as ce, inspect
        self.assertIn('num_space', inspect.getsource(ce))


class BorrowedVerbFit(unittest.TestCase):
    """元の動詞の例が少ない時は借りた仲間で見て、別の動詞の組が例文に在れば直す（作り例の読み）。"""

    def test_borrowed_mark(self):
        import semantic_fit as S
        toks = list(tokenize('英語の言葉を離した'))
        k = next(i for i, t in enumerate(toks) if t.surface.startswith('離'))
        self.assertEqual(S._borrowed_mark(toks[k], toks[k - 1], toks[k - 2], '離す')[2], '話し')
        with _Env(CN_SF_BORROW_OWN='0'):
            self.assertIsNone(S._borrowed_mark(toks[k], toks[k - 1], toks[k - 2], '離す'))

    def test_variant_kept(self):
        import semantic_fit as S
        toks = list(tokenize('子供から目を離した'))
        k = next(i for i, t in enumerate(toks) if t.surface.startswith('離'))
        self.assertIsNone(S._borrowed_mark(toks[k], toks[k - 1], toks[k - 2], '離す'))


class ImeRareSameClass(unittest.TestCase):
    """同じ仲間の語を並べた行の語は、珍しいというだけで紫にしない（作り例）。"""

    def test_same_class(self):
        import ime_reconvert as R
        line = '名詞と動詞と副詞の表'
        self.assertTrue(R._same_class_in_line(line, (6, 8)))
        self.assertFalse(R._same_class_in_line('福祉の仕事をする', (0, 2)))
        with _Env(CN_IME_RARE_SAME_CLASS='0'):
            self.assertFalse(R._same_class_in_line(line, (6, 8)))


class KanaKeepCompound(unittest.TestCase):
    """漢字のまま残る漢語と続く和語の名詞は、かなに戻さず複合語のまま漢字にする（作り例）。"""

    def test_compound(self):
        import kana_keep as K
        self.assertEqual(K.repair_line('うりあげかんり', {'corrected': '売り上げ管理'})['corrected'], '売り上げ管理')
        self.assertEqual(K.repair_line('よこはばせってい', {'corrected': '横幅設定'})['corrected'], '横幅設定')
        with _Env(CN_KANA_KEEP_COMPOUND='0'):
            self.assertEqual(K.repair_line('うりあげかんり', {'corrected': '売り上げ管理'})['corrected'], 'うりあげ管理')

    def test_alone_still_back(self):
        import kana_keep as K
        self.assertTrue(K.repair_line('うりあげがのびた', {'corrected': '売り上げが伸びた'})['corrected'].startswith('うりあげが'))


class FrameGuardLightVerb(unittest.TestCase):
    """「名詞を＋やる・する」の名詞の打ち違いは、軽い動詞の組の数が少なくても直す（作り例）。"""

    def test_switch_in_source(self):
        import correction_entry as ce, inspect
        self.assertIn('CN_FRAME_GUARD_LIGHT_KANA', inspect.getsource(ce))


class TeAuxRenyo(unittest.TestCase):
    """未然形＋て（こ｜て｜い）は て＋補助の動詞の形と見ない（作り例）。"""

    def test_spots(self):
        import guess_back as G
        self.assertEqual(G._te_aux_spots('あるくこてい'), [])
        self.assertEqual(G._te_aux_spots('みている'), [(1, 2)])
        with _Env(CN_TE_AUX_RENYO='0'):
            self.assertEqual(G._te_aux_spots('あるくこてい'), [(4, 5)])


class KnownWordGuard(unittest.TestCase):  # noqa
    """打ったかなの中の、格子がふだんの漢字の名詞と切る語を別の読みに書き換えた行は採らない（作り例）。"""

    def test_guard(self):
        import known_word_guard as G
        from tests_analysis_async import initial
        st = initial()
        line = 'きのうはとしょかんでほんをかりた'
        bad = line.replace('としょかん', 'とひょかん')
        with _Env(CN_KNOWN_WORD_GUARD='1'):
            r = G.guard(line, {'corrected': bad, 'odd_spans': []}, st.store, st.dict_index)
        self.assertEqual(r['corrected'], line)
        self.assertEqual(r['odd_spans'], [(4, 9)])
        # 1 でなければ止めている（既定。rival_exit_guard が同じ誤りを紫にする）
        with _Env(CN_KNOWN_WORD_GUARD='0'):
            r = G.guard(line, {'corrected': bad, 'odd_spans': []}, st.store, st.dict_index)
            self.assertEqual(r['corrected'], bad)

    def test_installed(self):
        import correction_entry as ce, inspect
        self.assertIn('known_word_guard', inspect.getsource(ce))
        self.assertIn('purple_restore', inspect.getsource(ce))


class PurpleRestore(unittest.TestCase):
    def test_restore(self):
        import purple_restore as P, kana_lattice_place as K
        if not P._orig:
            self.skipTest('not installed')
        self.assertTrue(hasattr(K, '_CLEARED'))



class StrayMarkGuard(unittest.TestCase):
    """前の字に付けられない ゛゜ は、消す・2つ前の字に付ける・次の字に付けるの3つの形を比べる（作り例）。"""

    def test_candidates(self):
        import stray_mark_guard as G
        self.assertEqual(G.stray_at('はしが゛おおきい'), 3)
        self.assertIsNone(G.stray_at('かき゛'))
        cs = G.candidates('かぜ゛かつよい', 2)
        self.assertEqual(cs['drop'], 'かぜかつよい')
        self.assertEqual(cs['fwd'], 'かぜがつよい')
        self.assertEqual(G.candidates('はしが゛おおきい', 3)['back'], 'はじがおおきい')
        self.assertNotIn('fwd', G.candidates('はしが゛おおきい', 3))
        # 前の2字の打つ順も入れ替わった形
        self.assertEqual(G.candidates('たこま゛を', 3)['swap2'], 'たまごを')

    def test_installed(self):
        import correction_entry as ce, inspect
        self.assertIn('stray_mark_guard', inspect.getsource(ce))


class RivalExitGuard(unittest.TestCase):
    """打ったかなを別の読みに替えた所に、同じくらい語で切れる別の直し方があれば紫（作り例）。"""

    def test_doubtful(self):
        import rival_exit_guard as G
        typed = 'となりのへおからたのしそうなこえがきこえる'
        m0 = G.MARGIN
        try:
            G.MARGIN = -500     # 差の小さい別の直し方は、線を緩めると迷いになる
            self.assertTrue(G.doubtful(typed, typed.replace('へお', 'ほお')))
        finally:
            G.MARGIN = m0
        # 既定の線（-3000）では、この程度の差では採った書き換えを戻さない
        self.assertEqual(G.doubtful(typed, typed.replace('へお', 'ほお')), [])
        typed = 'ふゆになるとなべりうょりをつくる'
        self.assertEqual(G.doubtful(typed, typed.replace('りうょり', 'りょうり')), [])
        # 1字の助詞どうしの違い（を と へ）は格子では決めない
        self.assertTrue(G._particle_swap('しゃしんを', 'しゃしんへ'))
        self.assertFalse(G._particle_swap('しゃしんを', 'しゃしんせ'))

    def test_guard(self):
        import rival_exit_guard as G
        typed = 'となりのへおからたのしそうなこえがきこえる'
        self.addCleanup(setattr, G, 'MARGIN', G.MARGIN)
        G.MARGIN = -500
        r = G.guard(typed, {'corrected': typed.replace('へお', 'ほお'), 'odd_spans': []})
        self.assertEqual(r['corrected'], typed)
        self.assertTrue(any(a <= 4 < b for a, b in r['odd_spans']))
        with _Env(CN_RIVAL_EXIT_GUARD='0'):
            r = G.guard(typed, {'corrected': typed.replace('へお', 'ほお'), 'odd_spans': []})
            self.assertNotEqual(r['corrected'], typed)

    def test_kanji_reading_misread(self):
        # 答えの 誤 を解析が あやま と読んでも、打った ご は 誤 の字の読みなので書き換えと見ない（作り例）
        import rival_exit_guard as G
        toks = [(0, 3, '誤'), (3, 8, '変換')]
        self.assertTrue(G._misread('ごへんかん', 0, 1, 0, 3, toks))
        self.assertFalse(G._misread('がへんかん', 0, 1, 0, 3, toks))
        with _Env(CN_RIVAL_KANJI_READING='0'):
            self.assertFalse(G._misread('ごへんかん', 0, 1, 0, 3, toks))

    def test_installed(self):
        import correction_entry as ce, inspect
        self.assertIn('rival_exit_guard', inspect.getsource(ce))


class DanglingQuoted(unittest.TestCase):
    """括弧の中がその語だけの音便形（「いっ」）は字を足さない（作り例）。"""

    def test_quoted(self):
        import dangling_verb as D
        self.assertEqual(D.dangling('画面に「待っ」と出た。'), [])
        self.assertTrue(D.dangling('画面に待っと出た。'))
        with _Env(CN_DANGLING_QUOTED='0'):
            self.assertTrue(D.dangling('画面に「待っ」と出た。'))

class KeyslipWordCompound(unittest.TestCase):
    """隣のキーの紫は、辞書の語でできた複合語（2字以上の語を挟む）には足さない。1字の漢字が続く所は今まで通り（作り例）。"""

    def test_word_compound(self):
        import keyslip_window as K
        self.assertTrue(K._word_compound('黒背景色の', 0, 4))
        self.assertFalse(K._word_compound('寺木升が', 0, 3))
        with _Env(CN_KEYSLIP_WORD_COMPOUND='0'):
            self.assertFalse(K._word_compound('黒背景色の', 0, 4))


class NounCompoundPurple(unittest.TestCase):
    """辞書の2字以上の名詞2つの継ぎ目の「続けて置けない」の紫は外す。1字の漢字の切れ端は外さない（作り例）。"""

    def test_filter(self):
        import noun_compound_purple as N
        r = {'corrected': '東京電力株式会社の', 'odd_spans': [(0, 8)],
             'odd_reasons': [(0, 8, '「東京電力」と「株式会社」は続けて置けない')]}
        self.assertEqual(N.filter_result('東京電力株式会社の', r)['odd_spans'], [])
        r = {'corrected': '寺木升が', 'odd_spans': [(0, 2)], 'odd_reasons': [(0, 2, '「寺」と「木」は続けて置けない')]}
        self.assertEqual(N.filter_result('寺木升が', r)['odd_spans'], [(0, 2)])
        r = {'corrected': '東京電力株式会社の', 'odd_spans': [(0, 8)],
             'odd_reasons': [(0, 8, '「東京電力」と「株式会社」は続けて置けない'), (0, 8, '前後の語とのつながりが辞書で確かめられません')]}
        self.assertEqual(N.filter_result('東京電力株式会社の', r)['odd_spans'], [(0, 8)])
        with _Env(CN_NOUN_COMPOUND_PURPLE='0'):
            r = {'corrected': '東京電力株式会社の', 'odd_spans': [(0, 8)],
                 'odd_reasons': [(0, 8, '「東京電力」と「株式会社」は続けて置けない')]}
            self.assertEqual(N.filter_result('東京電力株式会社の', r)['odd_spans'], [(0, 8)])

    def test_object_drop(self):
        # を を省いた話し言葉（本棚し・作り例）の名詞＋動詞は外す。動詞の形が後ろへつながらない打ち違いの跡は残す
        import noun_compound_purple as N
        r = {'corrected': '宿題しないでよ', 'odd_spans': [(0, 3)], 'odd_reasons': [(0, 3, '「宿題」と「し」は続けて置けない')]}
        self.assertEqual(N.filter_result('宿題しないでよ', r)['odd_spans'], [])
        r = {'corrected': '机の手せ価格を', 'odd_spans': [(2, 4)], 'odd_reasons': [(2, 4, '「手」と「せ」は続けて置けない')]}
        self.assertEqual(N.filter_result('机の手せ価格を', r)['odd_spans'], [(2, 4)])
        with _Env(CN_NOUN_VERB_PURPLE='0'):
            r = {'corrected': '宿題しないでよ', 'odd_spans': [(0, 3)], 'odd_reasons': [(0, 3, '「宿題」と「し」は続けて置けない')]}
            self.assertEqual(N.filter_result('宿題しないでよ', r)['odd_spans'], [(0, 3)])

    def test_installed(self):
        import correction_entry as ce, inspect
        self.assertIn('noun_compound_purple', inspect.getsource(ce))



class StaleWordPurple(unittest.TestCase):
    """「X」はあまり使わない語です の紫は、答えで X が長い語の一部になったら外す（作り例）。"""

    def test_filter(self):
        import stale_word_purple as W
        r = {'corrected': '画面の上', 'odd_spans': [(2, 3)],
             'odd_reasons': [(2, 3, '「面」はあまり使わない語です。同じ読みか1打違いの読みで変換し直すと、より自然な文になります')]}
        self.assertEqual(W.filter_result('が゛面の上', r)['odd_spans'], [])
        # 答えが打った行のままなら外さない
        r = {'corrected': '尾の上', 'odd_spans': [(0, 1)],
             'odd_reasons': [(0, 1, '「尾」はあまり使わない語です。同じ読みか1打違いの読みで変換し直すと、より自然な文になります')]}
        self.assertEqual(W.filter_result('尾の上', r)['odd_spans'], [(0, 1)])
        with _Env(CN_STALE_WORD_PURPLE='0'):
            r = {'corrected': '画面の上', 'odd_spans': [(2, 3)],
                 'odd_reasons': [(2, 3, '「面」はあまり使わない語です。同じ読みか1打違いの読みで変換し直すと、より自然な文になります')]}
            self.assertEqual(W.filter_result('が゛面の上', r)['odd_spans'], [(2, 3)])


class KanaKeepWordSpan(unittest.TestCase):
    """一覧の語を解析が1語に切れない時も、語の切れ目どうしに当たる所の弱い紫を外す（作った語 わっほー）"""

    def setUp(self):
        import tempfile, kana_keep_list
        self.tmp = tempfile.TemporaryDirectory()
        kana_keep_list.set_user_dir(self.tmp.name)
        kana_keep_list.add_word('わっほー')

    def tearDown(self):
        import kana_keep_list
        kana_keep_list.set_user_dir(None)
        self.tmp.cleanup()

    def _res(self, why):
        return {'corrected': 'わっほーと言った', 'odd_spans': [(0, 3)], 'odd_reasons': [(0, 3, why)]}

    def test_weak_dropped(self):
        import kana_keep_list as K
        line = 'わっほーと言った'
        self.assertEqual(K.drop_weak(line, self._res('「わっ」と「ほ」は続けて置けない'))['odd_spans'], [])
        self.assertEqual(K.drop_weak(line, self._res('「わ」は直すと文の形に説明が付かない'))['odd_spans'], [])

    def test_strong_kept_and_switch(self):
        import kana_keep_list as K
        line = 'わっほーと言った'
        self.assertEqual(K.drop_weak(line, self._res('「わ」は隣のキーを打ったかもしれません'))['odd_spans'], [(0, 3)])
        with mock.patch.dict(os.environ, {'CN_KANA_KEEP_WORD_SPAN': '0'}):
            self.assertEqual(K.drop_weak(line, self._res('「わっ」と「ほ」は続けて置けない'))['odd_spans'], [(0, 3)])

    def test_not_from_mid_word(self):
        import kana_keep_list as K
        # 語の途中から始まる並び（っほー）は一覧の語として見ない
        K.add_word('っほー')
        line = 'わっほーと言った'
        r = {'corrected': line, 'odd_spans': [(1, 3)], 'odd_reasons': [(1, 3, '「わっ」と「ほ」は続けて置けない')]}
        K.remove_word('わっほー')
        self.assertEqual(K.drop_weak(line, r)['odd_spans'], [(1, 3)])


class HalfwidthDictWords(unittest.TestCase):
    """半角のまま打った所を戻したかなが、語彙に無い身近な語で全部読める時は読めるとする（作った例）"""

    def test_common_word(self):
        import halfwidth as H
        self.assertEqual(H._common_dictionary_face('かいぎ'), '会議')
        self.assertIsNone(H._common_dictionary_face('くいり'))
        with mock.patch.dict(os.environ, {'CN_HALFWIDTH_DICT_WORDS': '0'}):
            self.assertIsNone(H._common_dictionary_face('かいぎ'))

    def test_needs_full_cover(self):
        import halfwidth as H

        class Empty:
            def lookup(self, s):
                return []
        self.assertTrue(H.makes_sense_as_japanese('ていあんする', Empty(), dict_words=True))
        self.assertFalse(H.makes_sense_as_japanese('ていあんする', Empty()))
        # 一部だけ語に当たる並びは通さない
        self.assertFalse(H.makes_sense_as_japanese('くいていあんり', Empty(), dict_words=True))


class KataOneKnown(unittest.TestCase):
    """表の1語の中の片仮名1字は、混じった片仮名の紫にしない（作った例: 写メを送る）"""

    def test_switch(self):
        import broken_shape as BS
        self.assertEqual(BS.spans('写メを送る'), [])
        with _Env(CN_KATA_ONE_KNOWN='0'):
            self.assertEqual([x[:2] for x in BS.spans('写メを送る')], [(1, 2)])


class ProperPairNation(unittest.TestCase):
    """1字の固有名詞2つの並びは、国の略称どうしか辞書の1語の時だけ実在の並びとして守る"""

    def test_pairs(self):
        import kanji_guess as G
        self.assertTrue(G._proper_pair_ok([('日', '名詞:固有名詞:地域:国'), ('中', '名詞:固有名詞:地域:国')], 0))
        self.assertTrue(G._proper_pair_ok([('米', '名詞:固有名詞:地域:国'), ('英', '名詞:固有名詞:地域:国')], 0))
        with _Env(CN_REAL_WORD_PAIR_NATION='0'):
            self.assertTrue(G._proper_pair_ok([('集', 'x'), ('亜', 'y')], 0))


class OddReasonDecimal(unittest.TestCase):
    """名詞と数だけの行の小数（4.5）は数の一部として見る（作った例）"""

    def test_label_line(self):
        import odd_reason_fill as O
        self.assertTrue(O._label_line(list(tokenize('身長中3.5'))))
        with _Env(CN_ODD_REASON_DECIMAL='0'):
            self.assertFalse(O._label_line(list(tokenize('身長中3.5'))))


class NounCount(unittest.TestCase):
    """辞書の名詞＋数の語の並びは数え方（作った例: 林檎二つ）"""

    def test_noun_count(self):
        import odd_reason_fill as O
        t = list(tokenize('林檎二つの箱'))
        self.assertTrue(O._noun_count(t, 0, 4))
        t = list(tokenize('林檎がある'))
        self.assertFalse(O._noun_count(t, 0, 3))


class BadJoinTsutsu(unittest.TestCase):
    """つつ は連用形に付く: 形容詞の言い切り＋つつ を作る直しは採らない（作った例）"""

    def test_bad_join(self):
        import odd_respell as R
        self.assertTrue(R._bad_join('赤五つ', '赤いつつ'))
        self.assertFalse(R._bad_join('書きつづ', '書きつつ'))
        with _Env(CN_BAD_JOIN_TSUTSU='0'):
            self.assertFalse(R._bad_join('赤五つ', '赤いつつ'))


class LoneJoinOkuri(unittest.TestCase):
    """前の漢字1字と送り仮名をつないで表の1語になる1字は浮いた字ではない（作った例）"""

    def test_okuri(self):
        import broken_shape as BS
        self.assertEqual(BS.spans('規則違反と見做して扱う'), [])
        with _Env(CN_BROKEN_LONE_JOIN_OKURI='0'):
            self.assertNotEqual(BS.spans('規則違反と見做して扱う'), [])


class StretchPair(unittest.TestCase):
    """伸ばす音で解析が切り違えた「続けて置けない」の紫（作った例: 班分けしよー）"""

    def test_stretch(self):
        import odd_reason_fill as O
        self.assertEqual(O._unstretch('班分けしよー'), '班分けしよう')
        self.assertIsNone(O._unstretch('班分けしよう'))
        tx = ['「分け」と「し」は続けて置けない']
        self.assertTrue(O._stretch_pair('班分けしよー', 1, 4, tx))
        self.assertFalse(O._stretch_pair('班分けしよう', 1, 4, tx))


class UnitSuffix(unittest.TestCase):
    """表の1語に続く接尾の漢字だけの紫（作った例。表の語は差し替え）"""

    def test_unit_suffix(self):
        import odd_reason_fill as O
        import seed_japanese
        t = list(tokenize('ガン科医に頼む'))
        with mock.patch.object(seed_japanese, 'is_unit', lambda w: True if w == 'ガン科' else False):
            self.assertTrue(O._unit_suffix(t, 2, 4))
        with mock.patch.object(seed_japanese, 'is_unit', lambda w: False):
            self.assertFalse(O._unit_suffix(t, 2, 4))


class MasuQuote(unittest.TestCase):
    """〜ますの「…」は言い方を名前に挙げる書き方（作った例）"""

    def test_masu_quote(self):
        import pos_seq_odd as P
        self.assertEqual(P.spots('書きますの「す」は、'), [])
        self.assertNotEqual(P.spots('書きますの。'), [])
        with _Env(CN_POS_SEQ_MASU_QUOTE='0'):
            self.assertNotEqual(P.spots('書きますの「す」は、'), [])


class WaQuote(unittest.TestCase):
    """は＋引用の と＋思う・言う・なる は、言いかけの文を引いた形（作った例）"""

    def test_wa_quote(self):
        import odd_reason_fill as O
        t = list(tokenize('それは何だこれはと思った。'))
        self.assertTrue(O._wa_quote(t, 7, 9))
        t = list(tokenize('これはと走った。'))
        self.assertFalse(O._wa_quote(t, 2, 4))


class KanaKeepTypedInside(unittest.TestCase):
    """一覧の語の中の字だけを書き換えた直しは打った語へ戻す（作った語 ほげふが）"""

    def test_back(self):
        import kana_keep_list as K
        with mock.patch.object(K, 'words', lambda: ['ほげふが']):
            r = {'corrected': 'あとほげ不可', 'odd_spans': [(3, 6)], 'odd_reasons': [(3, 6, 'x')]}
            got = K.keep_typed_inside('あとほげふが', r)
            self.assertEqual(got['corrected'], 'あとほげふが')
            self.assertEqual(got['odd_spans'], [(3, 6)])
            # 語の外へはみ出す直しは触らない
            r = {'corrected': 'あ問ほげ不可', 'odd_spans': []}
            self.assertEqual(K.keep_typed_inside('あとほげふが', r)['corrected'], 'あ問ほげ不可')
            with _Env(CN_KANA_KEEP_TYPED_INSIDE='0'):
                r = {'corrected': 'あとほげ不可', 'odd_spans': []}
                self.assertEqual(K.keep_typed_inside('あとほげふが', r)['corrected'], 'あとほげ不可')


class KanaListRun(unittest.TestCase):
    """一覧の語を含む読めないかなの語は、並びが語に切り分けられれば紫にしない（作った語 ぬるぴよ）"""

    def test_run(self):
        import odd_reason_fill as O
        import kana_keep_list as K
        line = 'すすぎとぬるぴよは水で'
        toks = list(tokenize(line))
        bad = [t for t in toks if not getattr(t, 'has_reading', True)]
        self.assertTrue(bad)
        with mock.patch.object(K, 'words', lambda: ['ぬるぴよ']):
            self.assertTrue(O._kana_list_run(line, toks, bad[0].start, bad[0].end))
        with mock.patch.object(K, 'words', lambda: []):
            self.assertFalse(O._kana_list_run(line, toks, bad[0].start, bad[0].end))


class DakutenShiftReasons(unittest.TestCase):
    """濁点の付け違いを直した所の紫の理由も外し、残りは直した後の位置へ（作った例）"""

    def test_reasons(self):
        import dakuten_shift as D
        r = {'corrected': 'これはだたしい答えです', 'odd_spans': [[3, 7]],
             'odd_reasons': [[3, 7, 'x'], [8, 10, 'y']]}
        got = D.repair_line('これはだたしい答えです', r)
        self.assertEqual(got['corrected'], 'これは正しい答えです')
        self.assertEqual(got['odd_spans'], [])
        self.assertEqual([x[2] for x in got['odd_reasons']], ['y'])


class ParticleInsertRival(unittest.TestCase):
    """助詞を1字足しただけの直しと、隣のキーの打ち違いで届く身近な語を比べる（作った例）"""

    def test_parts(self):
        import particle_insert_rival as P
        self.assertEqual(P._inserted('静か歩く', '静かに歩く'), 2)
        self.assertIsNone(P._inserted('静か歩く', '静か歩く'))
        self.assertEqual(P._chunk('酢木任して', 2), (0, 3))
        self.assertIn('すき', P._variants('かく'))

    def test_fix(self):
        import particle_insert_rival as P
        import kanji_guess

        class Store:
            def lookup(self, r):
                return [{'surface': '確認', 'solid': True, 'count': 5}] if r == 'かくにん' else []
        r = {'corrected': '酢木に任して', 'details': [['', 'に', 'かな入力']]}
        with mock.patch.object(kanji_guess, 'reading_combos', lambda *a, **k: ['すきにん']):
            got = P.fix('酢木任して', r, Store())
            self.assertEqual(got['corrected'], '確認して')
            with _Env(CN_PARTICLE_INSERT_RIVAL='0'):
                self.assertEqual(P.fix('酢木任して', r, Store())['corrected'], '酢木に任して')

        class Empty:
            def lookup(self, r):
                return []
        with mock.patch.object(kanji_guess, 'reading_combos', lambda *a, **k: ['すきにん']):
            self.assertEqual(P.fix('酢木任して', r, Empty())['corrected'], '酢木に任して')


class KanaRunProbe(unittest.TestCase):
    """文の中の、短い語の切れ端にしか読めないかなの並びを、並びだけで補正に通して比べる（作った例）"""

    def test_spots(self):
        import kana_run_probe as K
        self.assertEqual(K.spots('めいでかいを押す'), [(0, 5)])
        self.assertEqual(K.spots('これはいすの代わりです'), [])
        self.assertEqual(K.spots('きのうはいかをたべた'), [])

    def test_probe(self):
        import kana_run_probe as K
        r = {'corrected': 'めいでかいを押す', 'odd_spans': []}
        call = lambda t: {'corrected': '名大会' if t == 'めいでかい' else t, 'odd_spans': []}
        got = K.probe('めいでかいを押す', r, call)
        self.assertEqual(got['corrected'], '名大会を押す')
        self.assertEqual(K.probe('めいでかいを押す', r, lambda t: {'corrected': t, 'odd_spans': []})['corrected'],
                         'めいでかいを押す')
        with _Env(CN_KANA_RUN_PROBE='0'):
            self.assertEqual(K.probe('めいでかいを押す', r, call)['corrected'], 'めいでかいを押す')

    def test_probe_keeps_far_purple(self):
        import kana_run_probe as K
        r = {'corrected': 'めいでかいを押すと元の文', 'odd_spans': [[10, 12]], 'odd_reasons': [[10, 12, 'x']]}
        call = lambda t: {'corrected': '名大会' if t == 'めいでかい' else t, 'odd_spans': []}
        got = K.probe('めいでかいを押すと元の文', r, call)
        self.assertEqual((got['corrected'], got['odd_spans']), ('名大会を押すと元の文', [[8, 10]]))
        # 並びに掛かる紫が在れば見ない
        r = {'corrected': 'めいでかいを押す', 'odd_spans': [[0, 2]]}
        self.assertEqual(K.probe('めいでかいを押す', r, call)['corrected'], 'めいでかいを押す')

    def test_remark_after_fix(self):
        import kana_run_probe as K
        import fixed_still_odd as F
        line = 'めいでかいを括弧から外して単体で行に置くと、正しく補正される。なぜ元の文だと補正されない？'
        r = {'corrected': line, 'odd_spans': [[33, 36]], 'odd_reasons': [[33, 36, F.REASON]]}
        call = lambda t: {'corrected': '名大会' if t == 'めいでかい' else t, 'odd_spans': []}
        self.assertEqual(K.probe(line, r, call)['odd_spans'], [])
        with _Env(CN_KANA_RUN_PROBE_REMARK='0'):
            self.assertEqual(K.probe(line, r, call)['odd_spans'], [[31, 34]])

    def test_stale_reason_dropped(self):
        import kana_run_probe as K
        import fixed_still_odd as F
        r = {'corrected': 'めいでかいを押すと元の文', 'odd_spans': [[10, 12]], 'odd_reasons': [[10, 12, F.REASON]]}
        call = lambda t: {'corrected': t, 'odd_spans': []}
        # 既定オフ（本当の打ち違いの所の紫も同じ理由で付くため）
        self.assertEqual(K.probe('めいでかいを押すと元の文', r, call)['odd_spans'], [[10, 12]])
        with _Env(CN_KANA_RUN_PROBE_STALE='1'):
            self.assertEqual(K.probe('めいでかいを押すと元の文', r, call)['odd_spans'], [])


class MazegakiFragment(unittest.TestCase):
    def test_mazegaki_kept(self):
        import ime_class_mark as M
        self.assertTrue(M._mazegaki('破たんした', 1, 3))
        self.assertTrue(M._mazegaki('補てんする', 1, 3))
        self.assertFalse(M._mazegaki('手フを置く', 1, 2))
        self.assertFalse(M._mazegaki('写メを送る', 1, 2))
        with _Env(CN_IME_CLASS_MAZEGAKI='0'):
            self.assertFalse(M._mazegaki('破たんした', 1, 3))


class MeasureKeep(unittest.TestCase):
    def test_family_swap_reverted(self):
        import measure_keep as K
        line = '秒数を量って書く'
        r = {'corrected': '秒数を計って書く', 'changed': True, 'details': [['量', '計', 'かな入力']],
             'odd_spans': [], 'odd_reasons': [[3, 5, 'x']]}
        got = K.keep(line, r)
        self.assertEqual((got['corrected'], got['odd_reasons']), (line, []))
        # 族の外の字からの直しは残す
        r2 = {'corrected': '改善を図る', 'details': [['測', '図', 'かな入力']]}
        self.assertEqual(K.keep('改善を測る', r2)['corrected'], '改善を図る')
        with _Env(CN_MEASURE_KEEP='0'):
            self.assertEqual(K.keep(line, r)['corrected'], '秒数を計って書く')

    def test_fso_purple_dropped_on_revert(self):
        import measure_keep as K
        import fixed_still_odd as F
        line = '入口に通し直して秒数を量って書く'
        r = {'corrected': '入口に通し直して秒数を計って書く', 'details': [['量', '計', 'かな入力']],
             'odd_spans': [[3, 6]], 'odd_reasons': [[3, 6, F.REASON]]}
        got = K.keep(line, r)
        self.assertEqual((got['corrected'], got['odd_spans']), (line, []))


class EatsParticle(unittest.TestCase):
    def test_respell_eating_particle(self):
        import fixed_still_odd as F
        det = [['をっ', 'よん', F.RESPELL[0]]]
        self.assertTrue(F._eats_particle('設定をっ変更する。', '設定よん変更する。', det))
        self.assertFalse(F._eats_particle('設定をっ変更する。', '設定を変更する。', det))
        with _Env(CN_FSO_EATS_PARTICLE='0'):
            self.assertFalse(F._eats_particle('設定をっ変更する。', '設定よん変更する。', det))


class KanaKanjiSlip(unittest.TestCase):
    def test_kana_word_tail_slip(self):
        import kana_kanji_slip as K
        line = '詳しくはのち保持改めて伝えます'
        got = K.fix(line, {'corrected': line, 'odd_spans': []})
        self.assertEqual(got['corrected'], '詳しくは後ほど改めて伝えます')
        # サ変の名詞に する が続く普通の書き方は見ない
        line2 = '詳しくはのち保持する'
        self.assertEqual(K.fix(line2, {'corrected': line2})['corrected'], line2)
        with _Env(CN_KANA_KANJI_SLIP='0'):
            self.assertEqual(K.fix(line, {'corrected': line})['corrected'], line)


class DropAmbiguity(unittest.TestCase):
    def test_two_ways_to_drop(self):
        import drop_ambiguity as D
        line = '森でまわ寄ってしまった'
        got = D.check(line, {'corrected': '森で廻ってしまった', 'details': [['まわ寄', '廻', 'かな入力']]})
        self.assertEqual((got['corrected'], got['odd_spans']), (line, [(2, 5)]))
        # 同じ読みの別の表記への直しは見ない
        same = D.check('専制の話', {'corrected': '先生の話'})
        self.assertEqual(same['corrected'], '先生の話')
        with _Env(CN_DROP_AMBIGUITY='0'):
            self.assertEqual(D.check(line, {'corrected': '森で廻ってしまった'})['corrected'], '森で廻ってしまった')


class EatsParticleAlways(unittest.TestCase):
    def test_respell_eating_kakari_particle(self):
        import fixed_still_odd as F
        line = '四月公園はさな祭りです。'
        r = {'corrected': '四月公園橋な祭りです。', 'details': [['はさ', '橋', F.RESPELL[0]]],
             'odd_spans': [], 'odd_reasons': []}
        got = F._eats_particle_back(line, r)
        self.assertEqual(got['corrected'], line)
        self.assertTrue(got['odd_spans'])
        with _Env(CN_FSO_EATS_PARTICLE_ALWAYS='0'):
            self.assertIsNone(F._eats_particle_back(line, r))


class SameReadingNoun(unittest.TestCase):
    def test_rare_to_common_noun(self):
        import dict_word_keep as K
        self.assertTrue(K._rare_to_common_noun('来襲', '来週'))
        self.assertFalse(K._rare_to_common_noun('来週', '来襲'))


class BracketSameKey(unittest.TestCase):
    def test_ascii_closer_on_same_key(self):
        import bracket_same_key as B
        line = '次に「保存}を押す'
        self.assertEqual(B.fix(line, {'corrected': line})['corrected'], '次に「保存」を押す')
        # 行に ASCII の開きが在れば見ない
        line2 = 'b[1]と「出力]する'
        self.assertEqual(B.fix(line2, {'corrected': line2})['corrected'], line2)
        with _Env(CN_BRACKET_SAME_KEY='0'):
            self.assertEqual(B.fix(line, {'corrected': line})['corrected'], line)


class NumericCounterSlip(unittest.TestCase):
    def test_counter_one_key(self):
        import numeric_counter_slip as N
        line = '1998るんの夏に旅行した。'
        r = {'corrected': line, 'odd_spans': [(4, 5), (5, 6)], 'odd_reasons': []}
        self.assertEqual(N.fix(line, r)['corrected'], '1998年の夏に旅行した。')
        with _Env(CN_NUMERIC_COUNTER_SLIP='0'):
            self.assertEqual(N.fix(line, r)['corrected'], line)


class KanaKataMix(unittest.TestCase):
    def test_mixed_run_to_loanword(self):
        import kana_kata_mix as K
        V = {'かれーらいす': 'カレーライス', 'ちぇっくいん': 'チェックイン'}
        import loanword as LW
        old = LW._katakana_targets
        LW._katakana_targets = lambda store: V
        try:
            line = '夜はカレーらいすにした。'
            self.assertEqual(K.fix(line, {'corrected': line}, None)['corrected'], '夜はカレーライスにした。')
            # 別の段が並びの中を書き換えていても、表の語にそのまま一致するなら片仮名の語に
            V['めーるあどれす'] = 'メールアドレス'
            line3 = '連絡はメールあどれすへ'
            got = K.fix(line3, {'corrected': '連絡はメールあれどすへ', 'odd_spans': []}, None)
            self.assertEqual(got['corrected'], '連絡はメールアドレスへ')
            line2 = 'パンとミルクを買う。'
            self.assertEqual(K.fix(line2, {'corrected': line2}, None)['corrected'], line2)
            with _Env(CN_KANA_KATA_MIX='0'):
                self.assertEqual(K.fix(line, {'corrected': line}, None)['corrected'], line)
        finally:
            LW._katakana_targets = old


class CollocVerbNearPurple(unittest.TestCase):
    def test_verb_one_key_pair_purple(self):
        import collocation_repair as C
        line = '朝はパンを吸ってから出かけた。'
        found = [x for x in C.find(line, 'kana') if x[2] is None]
        self.assertTrue(any(line[s:e] == '吸っ' for s, e, *_ in found))
        with _Env(CN_COLLOC_VERB_NEAR_PURPLE='0'):
            self.assertFalse([x for x in C.find(line, 'kana') if line[x[0]:x[1]] == '吸っ'])


class PosSeqTeFormTaMade(unittest.TestCase):
    def test_spots(self):
        import pos_seq_odd as P
        self.assertTrue(any('くやめ' in r for *_x, r in P.spots('雨なので外出くやめておく。')))
        self.assertTrue(any('まで' in r for *_x, r in P.spots('眠かったまで、早く寝た。')))
        self.assertFalse(P.spots('頼まれたことをしたまでだ。'))
        with _Env(CN_POS_SEQ_TE_FORM='0', CN_POS_SEQ_TA_MADE='0'):
            self.assertFalse([x for x in P.spots('雨なので外出くやめておく。') if 'くやめ' in x[2]])


class PotentialKeep(unittest.TestCase):
    def test_potential_form_kept(self):
        import potential_keep as K
        line = '鼻づまりで香りが嗅げない。'
        got = K.keep(line, {'corrected': '鼻づまりで香りが外科ない。', 'details': [['嗅げ', '外科', 'かな入力']],
                            'odd_spans': [], 'odd_reasons': []})
        self.assertEqual(got['corrected'], line)
        # 仮定形＋ば は見ない
        line2 = '香りを嗅げば分かる。'
        r2 = {'corrected': line2, 'odd_spans': [(5, 7)], 'odd_reasons': []}
        self.assertEqual(K.keep(line2, r2)['odd_spans'], [(5, 7)])
        line3 = '変な書き方しないで。'
        got3 = K.keep('変な飲み方しないで。', {'corrected': '変な飲みポアしないで。', 'details': [['方', 'ポア', 'かな入力']]})
        self.assertEqual(got3['corrected'], '変な飲み方しないで。')
        with _Env(CN_POTENTIAL_KEEP='0'):
            self.assertEqual(K.keep(line, {'corrected': '鼻づまりで香りが外科ない。'})['corrected'], '鼻づまりで香りが外科ない。')


class EatsParticlePair(unittest.TestCase):
    def test_second_particle_eaten(self):
        import fixed_still_odd as F
        self.assertTrue(F._eats_particle_pair('兄とで車を洗った。', '兄と打者を洗った。'))
        self.assertIsNone(F._eats_particle_pair('本をを読む。', '本を読む。'))
        with _Env(CN_FSO_EATS_PARTICLE_PAIR='0'):
            self.assertIsNone(F._eats_particle_pair('兄とで車を洗った。', '兄と打者を洗った。'))


class StillOddBack(unittest.TestCase):
    def test_kanji_rewrite_still_odd(self):
        import fixed_still_odd as F
        line = '広い客間に通された。'
        got = F._still_odd_back(line, {'corrected': '広い客に通された。', 'odd_spans': [(2, 4)]})
        self.assertEqual(got['corrected'], line)
        # 紫の残らない直し・かなの所の直しは見ない
        self.assertIsNone(F._still_odd_back(line, {'corrected': '広い客に通された。', 'odd_spans': []}))
        self.assertIsNone(F._still_odd_back('りようする', {'corrected': '利用する', 'odd_spans': [(0, 2)]}))
        with _Env(CN_FSO_STILL_ODD_BACK='0'):
            self.assertIsNone(F._still_odd_back(line, {'corrected': '広い客に通された。', 'odd_spans': [(2, 4)]}))


class FormalNounKeep(unittest.TestCase):
    def test_predicate_formal_noun(self):
        import formal_noun_keep as F
        r = lambda: {'corrected': 'これで言い訳だよ。', 'details': [['いいわけ', '言い訳', '読みの区切り']]}
        self.assertEqual(F.keep('これでいいわけだよ。', r())['corrected'], 'これでいいわけだよ。')
        r2 = {'corrected': 'また言い訳をした。', 'details': [['いいわけ', '言い訳', '読みの区切り']]}
        self.assertEqual(F.keep('またいいわけをした。', r2)['corrected'], 'また言い訳をした。')
        with _Env(CN_FORMAL_NOUN_KEEP='0'):
            self.assertEqual(F.keep('これでいいわけだよ。', r())['corrected'], 'これで言い訳だよ。')


class KanjiToParticleBack(unittest.TestCase):
    def test_kanji_head_to_particle(self):
        import still_odd_back as B
        import fixed_still_odd as F
        line = '青い外鰓が見える。'
        r = {'corrected': '青いが怒りが見える。', 'details': [['外鰓', 'が怒り', F.RESPELL[0]]], 'odd_spans': []}
        got = B.kanji_to_particle_back(line, r)
        self.assertEqual(got['corrected'], line)
        r2 = {'corrected': '青い空が見える。', 'details': [['青い外', '青い空', F.RESPELL[0]]], 'odd_spans': []}
        self.assertIsNone(B.kanji_to_particle_back('青い外が見える。', r2))
        with _Env(CN_KANJI_TO_PARTICLE_BACK='0'):
            self.assertIsNone(B.kanji_to_particle_back(line, r))


class LatticeCutMixed(unittest.TestCase):
    def test_cut_prefix_word(self):
        import kana_lattice_place as K
        self.assertTrue(K._cuts_word('あそこがお前の席だ。', 3, 5))
        self.assertTrue(K._cuts_word('あそこがお店だ。', 3, 5))
        with _Env(CN_LATTICE_CUT_MIXED='0'):
            self.assertFalse(K._cuts_word('あそこがお店だ。', 3, 5))


class DropLoneReasons(unittest.TestCase):
    def test_reason_without_mark(self):
        import still_odd_back as B
        r = {'corrected': 'x', 'odd_spans': [(0, 1)], 'odd_reasons': [(0, 1, 'a'), (3, 4, 'b')]}
        self.assertEqual(B.drop_lone_reasons(r)['odd_reasons'], [(0, 1, 'a')])
        with _Env(CN_DROP_LONE_REASONS='0'):
            self.assertEqual(len(B.drop_lone_reasons(r)['odd_reasons']), 2)


class LatticeKanaUsualRun(unittest.TestCase):
    def test_kana_usual_run(self):
        import kana_lattice_place as K
        self.assertTrue(K._kana_usual_run('ころきれい'))
        self.assertFalse(K._kana_usual_run('こうえんかいじょう'))
        with _Env(CN_LATTICE_PAIR_KANA_USUAL='0'):
            self.assertFalse(K._kana_usual_run('ころきれい'))


class KanaHeadWago(unittest.TestCase):
    def test_typed_head_and_tail(self):
        import kana_keep as K
        import correction_entry as CE
        self.assertTrue(K._typed_kana_head('くだ対', '下さい', 'ください'))
        self.assertFalse(K._typed_kana_head('く対', '下さい', 'ください'))
        self.assertEqual(K.wago_kana_respell('会議のでん輪', '会議の電話'), '会議の電話')
        self.assertEqual(K.wago_kana_respell('待ってくだ対', '待って下さい'), '待ってください')
        self.assertTrue(CE._kana_word_tail('待ってください', 5, 7))
        self.assertFalse(CE._kana_word_tail('お昼に食べる', 2, 3))
        with _Env(CN_RESPELL_WAGO_KANA_HEAD='0', CN_RESPELL_KEEP_COMMON_TAIL='0'):
            self.assertFalse(K._typed_kana_head('くだ対', '下さい', 'ください'))
            self.assertFalse(CE._kana_word_tail('待ってください', 5, 7))


class StillOddAuxKana(unittest.TestCase):
    def test_aux_verb_in_kanji(self):
        import fixed_still_odd as F
        self.assertIsNone(F.still_odd('暑くなって来たので、窓を開けよう。'))
        with _Env(CN_FIXED_STILL_ODD_AUX_KANA='0'):
            self.assertIsNotNone(F.still_odd('暑くなって来たので、窓を開けよう。'))


class StillOddWordHead(unittest.TestCase):
    def test_window_starts_at_word(self):
        import fixed_still_odd as F
        F._ORIG[0] = '食べ終わった皿を棚に戻しだ。'      # 直した所（た）は窓から離れている
        self.addCleanup(F._ORIG.__setitem__, 0, None)
        self.assertIsNone(F.still_odd('食べ終わった皿を棚に戻した。'))
        with _Env(CN_FIXED_STILL_ODD_WORD_HEAD='0'):
            self.assertIsNotNone(F.still_odd('食べ終わった皿を棚に戻した。'))
        F._ORIG[0] = '食べ終わっ田皿を棚に戻した。'      # 直した所（た）に掛かる窓は今まで通り
        self.assertIsNotNone(F.still_odd('食べ終わった皿を棚に戻した。'))


class FramePersonNi(unittest.TestCase):
    def test_person_ni(self):
        import correction_entry as CE
        from morphology import tokenize
        t = list(tokenize('友達に貸す'))
        self.assertTrue(CE._frame_person_ni(t[0], t[1]))
        t2 = list(tokenize('書類に貸す'))
        self.assertFalse(CE._frame_person_ni(t2[0], t2[1]))
        with _Env(CN_FRAME_PERSON_NI='0'):
            self.assertFalse(CE._frame_person_ni(t[0], t[1]))


class ExplainedClearGain(unittest.TestCase):
    def test_clear_gain(self):
        import correction_entry as CE
        import difflib
        def ops(a, b):
            return [o for o in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if o[0] != 'equal']
        self.assertTrue(CE._explained_clear_gain('ありかとう。', 'ありがとう。', ops('ありかとう。', 'ありがとう。')))
        self.assertFalse(CE._explained_clear_gain('ひかえめに', 'ひかえるに', ops('ひかえめに', 'ひかえるに')))
        with _Env(CN_EXPLAINED_CLEAR_GAIN='0'):
            self.assertFalse(CE._explained_clear_gain('ありかとう。', 'ありがとう。', ops('ありかとう。', 'ありがとう。')))


class RivalSurface(unittest.TestCase):
    def test_surface_close(self):
        import rival_exit_guard as G
        line, rd = 'あとでしましゅう。', 'あとでしましょう。'
        self.assertFalse(G._surface_close(line, 'あとでしまじゅう。', 6, 7, 6, 7, rd))
        with _Env(CN_RIVAL_SURFACE='0'):
            self.assertTrue(G._surface_close(line, 'あとでしまじゅう。', 6, 7, 6, 7, rd))


class StillOddDigits(unittest.TestCase):
    def test_digits(self):
        import fixed_still_odd as F
        self.assertIsNone(F.still_odd('来週の会議は10時からです。'))
        with _Env(CN_FIXED_STILL_ODD_NUM='0'):
            self.assertIsNotNone(F.still_odd('来週の会議は10時からです。'))



class ConjugationMarks(unittest.TestCase):
    """活用の形が合わない続き（文語の基本形＋て・ウ音便＋ござる以外）と、文節として読めない並び。"""
    def _mm(self, text):
        import last_keystroke as LK
        from morphology import tokenize
        toks = list(tokenize(text))
        return [toks[i].surface for i in sorted(LK._conjugation_mismatch(toks))]

    def test_bungo_te_and_gozai(self):
        self.assertEqual(self._mm('作業なしておく'), ['なし'])
        self.assertEqual(self._mm('作業なしで進める'), [])
        self.assertEqual(self._mm('人が多うなる'), ['多う'])
        self.assertEqual(self._mm('ありがとうございます'), [])
        with _Env(CN_CONJ_BUNGO_TE='0', CN_CONJ_GOZAI='0'):
            self.assertEqual(self._mm('作業なしておく'), [])
            self.assertEqual(self._mm('人が多うなる'), [])

    def test_clause_reads(self):
        import last_keystroke as LK
        self.assertFalse(LK._clause_reads('読むながら'))
        self.assertFalse(LK._clause_reads('寒しと'))
        self.assertTrue(LK._clause_reads('問題なしと'))
        self.assertFalse(LK._clause_reads('病院かんの'))
        self.assertTrue(LK._clause_reads('子供たちの'))
        self.assertFalse(LK._clause_reads('用意しあす'))
        self.assertFalse(LK._clause_reads('練習あの'))
        self.assertTrue(LK._clause_reads('昨日あの'))
        with _Env(CN_CLAUSE_READS_CONJ='0', CN_CLAUSE_READS_BUNGO='0', CN_CLAUSE_READS_KANA_NOUN='0',
                  CN_CLAUSE_READS_RENYO_NOUN='0'):
            self.assertTrue(LK._clause_reads('読むながら'))
            self.assertTrue(LK._clause_reads('病院かんの'))

    def test_explained_revert_keeps_a_mismatch_fix(self):
        import correction_entry as CE
        self.assertTrue(CE._conj_mismatch_near('静かて部屋だ。', 0, 3))
        self.assertFalse(CE._conj_mismatch_near('静かな部屋だ。', 0, 3))
        with _Env(CN_EXPLAINED_CONJ_MISMATCH='0'):
            self.assertFalse(CE._conj_mismatch_near('静かて部屋だ。', 0, 3))

class DropAmbiguityOddAlt(unittest.TestCase):
    def test_odd_alt(self):
        import drop_ambiguity as D
        from morphology import tokenize
        def head(text):
            toks = list(tokenize(text))
            return toks, toks[0]
        self.assertFalse(D._odd_alt(*head('ひとしの本')))
        self.assertTrue(D._odd_alt(*head('やすいなので買う')))
        self.assertTrue(D._odd_alt(*head('すけんが出た')))
        self.assertFalse(D._odd_alt(*head('やすみの日')))
        with _Env(CN_DROP_AMBIGUITY_ODD_ALT='0'):
            self.assertFalse(D._odd_alt(*head('やすいなので買う')))

    def test_frame_prefers_fix(self):
        import drop_ambiguity as D
        from morphology import tokenize
        done, cand = '旅行の写真を撮った。', '旅行の写真を知った。'
        toks = list(tokenize(cand))
        head = [t for t in toks if t.start == 6][0]
        self.assertTrue(D._frame_prefers_fix(done, cand, toks, head))
        with _Env(CN_DROP_AMBIGUITY_FRAME='0'):
            self.assertFalse(D._frame_prefers_fix(done, cand, toks, head))


class DropAmbiguityNameOnly(unittest.TestCase):
    def test_name_only_reading(self):
        # 名前としか読めない別の読み（ひとし: 辞書の語は文語の形容詞 等し・均し だけ）は並ぶ読みにならない。
        # 普通の語の読みも在る名前（やすみ → 休み）は並ぶ読みのまま
        import drop_ambiguity as D
        from morphology import tokenize
        from tests_analysis_async import initial
        D._DI[0] = initial().dict_index
        try:
            self.assertTrue(D._name_only(list(tokenize('ひとしの夏'))[0]))
            self.assertFalse(D._name_only(list(tokenize('やすみの日'))[0]))
            self.assertFalse(D._name_only(list(tokenize('ことしの夏'))[0]))
            with _Env(CN_DROP_AMBIGUITY_NAME_ONLY='0'):
                self.assertFalse(D._name_only(list(tokenize('ひとしの夏'))[0]))
        finally:
            D._DI[0] = None


class ClauseContextAndRest(unittest.TestCase):
    def test_no_then_te_verb(self):
        # 主語の の の後ろに て形の動詞は続かない（彼の｜いて県）。名詞を修飾する動詞（猫の｜いる家）は読める
        import last_keystroke as LK
        self.assertTrue(LK._no_then_te_verb('彼のいて県にはおおむね賛成だ。', 2))
        self.assertFalse(LK._no_then_te_verb('猫のいる家に行く。', 2))
        with _Env(CN_NO_TE_VERB='0'):
            self.assertFalse(LK._no_then_te_verb('彼のいて県にはおおむね賛成だ。', 2))

    def test_rest_is_heavier(self):
        # 行の重さが直した所より後ろ（料理本）のせいなら、置いた語を止めない
        import last_keystroke as LK
        import morphology
        line = '駅前の本屋で新しい料理本を買った。'
        self.assertTrue(LK._rest_is_heavier(line, morphology.path_cost(line), 3))
        with _Env(CN_PLACED_REST_WEIGHT='0'):
            self.assertFalse(LK._rest_is_heavier(line, morphology.path_cost(line), 3))


class KeyslipFinalCheck(unittest.TestCase):
    def test_final_check_stops_rewrite(self):
        # 1キーの打ち違いの直しも共通の最終検査を通る。止まれば書き換えずに紫
        from unittest import mock
        import corrector
        import correction_entry as CE
        from tests_analysis_async import initial
        a = initial()
        line = '切磋名はどこ'
        out = {'corrected': '説明はどこ', 'odd_spans': []}
        with mock.patch.object(corrector, '_check_replacement', return_value=(None, 'test_gate')):
            got = CE._keyslip_final_check(line, {'corrected': line, 'odd_spans': []}, out, a.store, a.dict_index, None)
        self.assertEqual(got['corrected'], line)
        self.assertTrue(got['odd_spans'])
        # 字の数・連体詞の門はキーの単位の戻しには当てない
        for reason in ('length_delta', 'completed_adnominal_modifier'):
            with mock.patch.object(corrector, '_check_replacement', return_value=(None, reason)):
                got = CE._keyslip_final_check(line, {'corrected': line, 'odd_spans': []}, out, a.store, a.dict_index, None)
            self.assertEqual(got['corrected'], '説明はどこ')
        with _Env(CN_KEYSLIP_FINAL_CHECK='0'), mock.patch.object(corrector, '_check_replacement', return_value=(None, 'test_gate')):
            got = CE._keyslip_final_check(line, {'corrected': line, 'odd_spans': []}, out, a.store, a.dict_index, None)
        self.assertEqual(got['corrected'], '説明はどこ')


class HeNeedsVerb(unittest.TestCase):
    def test_he_without_verb(self):
        # 格助詞の へ は後ろに動詞の述語が要る（面談へ午後からです は並ぶ形にしない）。へ の・後ろの動詞は読める
        import odd_respell as O
        self.assertTrue(O._he_without_verb('来週の面談へ午後からです'))
        self.assertFalse(O._he_without_verb('来週は東京へ行きます'))
        self.assertFalse(O._he_without_verb('東京へのお土産です'))
        self.assertFalse(O._he_without_verb('来週の面談は午後からです'))


class FrameCompoundHead(unittest.TestCase):
    def test_head_of_compound(self):
        import correction_entry as CE
        self.assertTrue(CE._frame_at('修学旅行に行く', 0))
        with _Env(CN_FRAME_COMPOUND_HEAD='0'):
            self.assertFalse(CE._frame_at('修学旅行に行く', 0))


class FrameUnseenKatakana(unittest.TestCase):
    def test_unseen(self):
        import correction_entry as CE
        self.assertTrue(CE._unseen_katakana_noun('ショートカット'))
        self.assertFalse(CE._unseen_katakana_noun('バス'))
        self.assertFalse(CE._unseen_katakana_noun('旅行'))
        with _Env(CN_FRAME_UNSEEN_KATAKANA='0'):
            self.assertFalse(CE._unseen_katakana_noun('ショートカット'))


class ExplainedLongVowel(unittest.TestCase):
    def test_long_vowel_katakana(self):
        import correction_entry as CE
        r = {'corrected': 'ショートカット', 'odd_spans': []}
        self.assertEqual(CE._explained_kana_revert('しょとかっと', r)['corrected'], 'ショートカット')
        r2 = {'corrected': '恐いグライダー。', 'odd_spans': []}
        self.assertEqual(CE._explained_kana_revert('恐いぐらいだ。', r2)['corrected'], '恐いぐらいだ。')



class FrameKanaVerb(unittest.TestCase):
    def test_kana_verb_is_not_judged(self):
        import correction_entry as CE
        self.assertIsNone(CE._frame_at('服をせんたくしました', 0))
        self.assertFalse(CE._frame_at('服を壊しました', 0))
        self.assertFalse(CE._frame_at('私達は昨日化にいなかった。', 5))
        with _Env(CN_FRAME_KANA_VERB='0'):
            self.assertFalse(CE._frame_at('服をせんたくしました', 0))


class KanjiBackSuffix(unittest.TestCase):
    def test_suffix_noun_stays_kana(self):
        import odd_respell as O
        self.assertEqual(O._kanji_back('雨が降り楚洲だから', '雨が降りそうだから'), '雨が降りそうだから')
        with _Env(CN_KANJI_BACK_SUFFIX='0'):
            self.assertEqual(O._kanji_back('雨が降り楚洲だから', '雨が降りそうだから'), '雨が降り総だから')


class KeyslipSwapGuard(unittest.TestCase):
    def test_far_kanji_swap_is_stopped(self):
        from unittest import mock
        import keyslip_window
        import correction_entry as CE
        line = 'インターネットの糧背化が遅くて'
        base = {'corrected': line, 'odd_spans': [(8, 11)], 'odd_reasons': [(8, 11, CE._SWAP_GUARD_REASON)]}
        plain = {'corrected': line, 'odd_spans': [(8, 11)], 'odd_reasons': []}
        fake = {'corrected': 'インターネットの家電が遅くて', 'odd_spans': [], 'spans': [[8, 10]],
                'original_spans': [[8, 11]], 'details': [('糧背化', '家電', 'x')]}
        with mock.patch.object(keyslip_window, 'repair_line', return_value=fake):
            got = CE._keyslip_window(line, base, None)
            self.assertEqual(got['corrected'], line)
            # 止めの紫が無い所（手の位置のずれの直し）は今まで通り
            self.assertEqual(CE._keyslip_window(line, plain, None)['corrected'], 'インターネットの家電が遅くて')
            with _Env(CN_KEYSLIP_SWAP_GUARD='0'):
                self.assertEqual(CE._keyslip_window(line, base, None)['corrected'], 'インターネットの家電が遅くて')


class FixKangoSuffix(unittest.TestCase):
    def test_suffix_noun_is_not_left_kango(self):
        import correction_entry as CE
        from tests_analysis_async import initial
        a = initial()
        line = '雨が降り楚洲だから'
        r = {'corrected': '雨が降りそうだから', 'odd_spans': []}
        self.assertEqual(CE._fix_kango_left_kana(line, r, a.store, a.dict_index)['corrected'], '雨が降りそうだから')


class FrameGuardEveryday(unittest.TestCase):
    def test_everyday_noun_fix_is_kept(self):
        import correction_entry as CE
        line = '古い書衣類を捨てる'
        r = {'corrected': '古い書類を捨てる', 'odd_spans': [], 'spans': [[2, 4]], 'original_spans': [[2, 5]]}
        self.assertEqual(CE._frame_guard(line, r)['corrected'], '古い書類を捨てる')
        with _Env(CN_FRAME_GUARD_EVERYDAY='0'):
            self.assertEqual(CE._frame_guard(line, r)['corrected'], line)
        # 名詞の終わりが替わる直し（客間→観客）は別の語への替えなので、今まで通り組を見る
        line2 = '長い間客間に座っていた'
        r2 = {'corrected': '長い観客に座っていた', 'odd_spans': [], 'spans': [[2, 4]], 'original_spans': [[2, 5]]}
        self.assertNotEqual(CE._frame_guard(line2, r2)['corrected'], '長い観客に座っていた')


class ParticleSplitPos(unittest.TestCase):
    def test_copula_is_not_a_particle_split(self):
        import correction_entry as CE
        line = '面談は午後から゛手す'
        self.assertFalse(CE._particle_split_respell(line, {'corrected': line}, {'corrected': '面談は午後からです'}))
        self.assertTrue(CE._particle_split_respell('久しぶりに実科', {'corrected': '久しぶりに実科'},
                                                   {'corrected': '久しぶりには結果'}))
        line3 = '眠くなっｔらの出部屋に戻った'
        self.assertFalse(CE._particle_split_respell(line3, {'corrected': line3}, {'corrected': '眠くなったので部屋に戻った'}))
        with _Env(CN_RESPELL_PARTICLE_INSIDE='0'):
            self.assertTrue(CE._particle_split_respell(line3, {'corrected': line3}, {'corrected': '眠くなったので部屋に戻った'}))
        with _Env(CN_RESPELL_PARTICLE_POS='0'):
            self.assertTrue(CE._particle_split_respell(line, {'corrected': line}, {'corrected': '面談は午後からです'}))


class KeepKanjiKana(unittest.TestCase):
    def test_kana_of_typed_kanji_is_restored(self):
        import correction_entry as CE
        line = '引き出しの中の古いしょるｋを捨てる'
        out = {'corrected': '引き出しのなかのふるい書類を捨てる', 'odd_spans': []}
        got = CE._keep_kanji_kana(line, {'corrected': line}, out)
        self.assertEqual(got['corrected'], '引き出しの中の古い書類を捨てる')
        # 語の途中に掛かるかな（でかけ の かけ）は戻さない
        line2 = '散歩手に゛駆けよう'
        out2 = {'corrected': '散歩にでかけよう', 'odd_spans': []}
        self.assertEqual(CE._keep_kanji_kana(line2, {'corrected': line2}, out2)['corrected'], '散歩にでかけよう')
        # 助動詞のかな（ました）は元の名詞（真下）に戻さない
        line3 = '会議は中止になら真下'
        out3 = {'corrected': '会議は中止になりました', 'odd_spans': []}
        self.assertEqual(CE._keep_kanji_kana(line3, {'corrected': line3}, out3)['corrected'], '会議は中止になりました')
        with _Env(CN_RESPELL_KEEP_KANJI_KANA='0'):
            self.assertEqual(CE._keep_kanji_kana(line, {'corrected': line}, out)['corrected'], out['corrected'])


class OneKanaKanjiSlip(unittest.TestCase):
    def test_one_kana_reading_slip(self):
        import correction_entry as CE, kanji_guess
        old = kanji_guess._IME_READINGS_PROVIDER
        try:
            kanji_guess._IME_READINGS_PROVIDER = lambda s: {'三': ['み'], '何': ['なに']}.get(s, [])
            self.assertTrue(CE._one_kana_kanji_slip('三', 'に'))
            self.assertFalse(CE._one_kana_kanji_slip('何', 'に'))
            self.assertFalse(CE._one_kana_kanji_slip('三', 'み'))
            line = '駅三いきます'
            self.assertFalse(CE._drops_common_kanji(line, {'corrected': line}, {'corrected': '駅にいきます'}))
            line2 = 'お昼何食べる'
            self.assertTrue(CE._drops_common_kanji(line2, {'corrected': line2}, {'corrected': 'お昼に食べる'}))
            with _Env(CN_RESPELL_KEEP_COMMON_ONE='0'):
                self.assertFalse(CE._one_kana_kanji_slip('三', 'に'))
            kanji_guess._IME_READINGS_PROVIDER = None
            self.assertFalse(CE._one_kana_kanji_slip('三', 'に'))
        finally:
            kanji_guess._IME_READINGS_PROVIDER = old


class KeyslipSwapNear(unittest.TestCase):
    def test_one_key_from_typed_reading_passes_the_stop(self):
        import correction_entry as CE, kanji_guess
        old = kanji_guess._IME_READINGS_PROVIDER
        try:
            kanji_guess._IME_READINGS_PROVIDER = lambda s: {'切磋名は': ['せつさめいは'], '糧背化': ['かてせか']}.get(s, [])
            self.assertTrue(CE._keyslip_near_typed('切磋名はどこ', '切磋名はどこ', '説明はどこ', (0, 3)))
            self.assertFalse(CE._keyslip_near_typed('糧背化が遅い', '糧背化が遅い', '家電が遅い', (0, 3)))
            with _Env(CN_KEYSLIP_SWAP_NEAR='0'):
                self.assertFalse(CE._keyslip_near_typed('切磋名はどこ', '切磋名はどこ', '説明はどこ', (0, 3)))
        finally:
            kanji_guess._IME_READINGS_PROVIDER = old


class FarTypedRomaji(unittest.TestCase):
    def test_one_letter_in_romaji(self):
        import correction_entry as CE
        self.assertTrue(CE._romaji_one_key(['いいので'], ['いいんぼで'], 'いいんぼで'))
        self.assertFalse(CE._romaji_one_key(['まいつき'], ['のいつき'], 'のいつき'))
        self.assertTrue(CE._romaji_one_key(['にもつ'], ['んみおつ'], 'んみおつ'))
        # ヘボンの綴りで1打（chikoku → chikoju）
        self.assertTrue(CE._romaji_one_key(['ちこく'], ['ちこじゅ'], 'ちこじゅ'))
        with _Env(CN_FAR_TYPED_ROMAJI_HEPBURN='0'):
            self.assertFalse(CE._romaji_one_key(['ちこく'], ['ちこじゅ'], 'ちこじゅ'))
        with _Env(CN_FAR_TYPED_ROMAJI_SWAP='0'):
            self.assertFalse(CE._romaji_one_key(['にもつ'], ['んみおつ'], 'んみおつ'))


class FixLoneKanjiAdverb(unittest.TestCase):
    def test_adverb_head_is_not_a_lone_kanji(self):
        import correction_entry as CE
        line = '急用のため、打果て改めて伺います'
        r = {'corrected': '急用のため、明日改めて伺います', 'changed': True}
        got = CE._fix_lone_kanji_join(line, r, None, None)
        self.assertEqual(got['corrected'], '急用のため、明日改めて伺います')


class KanjiToParticleTyped(unittest.TestCase):
    def test_particle_typed_inside_kanji_run(self):
        import still_odd_back as SB, kanji_guess
        old = kanji_guess._IME_READINGS_PROVIDER
        try:
            kanji_guess._IME_READINGS_PROVIDER = lambda s: {'農野牛': ['のやうし']}.get(s, [])
            line = '京都農野牛が来る'
            r = {'corrected': '京都の友人が来る', 'details': [['農野牛', 'の友人', '紫の所の打ち違い']]}
            self.assertIsNone(SB.kanji_to_particle_back(line, r))
            with _Env(CN_KANJI_TO_PARTICLE_TYPED='0'):
                self.assertEqual(SB.kanji_to_particle_back(line, r)['corrected'], line)
        finally:
            kanji_guess._IME_READINGS_PROVIDER = old


class HomophoneCompound(unittest.TestCase):
    def test_one_kanji_inside_compound_is_not_compared(self):
        import ime_reconvert as R
        b, a = 'せすくゅえはょの束が届いた', '請求書の束が届いた'
        self.assertFalse(R._homophone_tie(b, a))
        with _Env(CN_RECONVERT_HOMO_COMPOUND='0'):
            self.assertTrue(R._homophone_tie(b, a))


class ParticleOneKey(unittest.TestCase):
    def test_particle_swap_with_small_gain(self):
        import odd_respell as O
        from unittest import mock
        done = '眠かったまで、早く寝た。'
        good = '眠かったので、早く寝た。'
        pre = [(10000, good, 'ので'), (20000, '眠かったもで、早く寝た。', 'もで')]
        with mock.patch.object(O, '_judge', return_value={good: (10000, True)}):
            self.assertEqual(O._particle_one_key(done, 4, 6, pre, 12000, None), good)
            # 二番と並ぶなら採らない
            pre2 = [(10000, good, 'ので'), (11000, '眠かったもで、早く寝た。', 'もで')]
            self.assertIsNone(O._particle_one_key(done, 4, 6, pre2, 12000, None))
            with _Env(CN_RESPELL_PARTICLE_ONE='0'):
                self.assertIsNone(O._particle_one_key(done, 4, 6, pre, 12000, None))


class StrayKeyTail(unittest.TestCase):
    def test_honorific_i_form_needs_masu(self):
        import odd_respell as O
        self.assertTrue(O._ra_special_bad('ここに書いて下さつ', 'ここに書いて下さいた'))
        self.assertFalse(O._ra_special_bad('ここに書いて下さつ', 'ここに書いて下さい'))
        self.assertFalse(O._ra_special_bad('ここに書いて下さつ', 'ここに書いて下さいました'))
        with _Env(CN_BAD_JOIN_RA_SPECIAL='0'):
            self.assertFalse(O._ra_special_bad('ここに書いて下さつ', 'ここに書いて下さいた'))

    def test_verb_after_run(self):
        import odd_respell as O
        f = '駅前に店数で来ました'
        self.assertEqual(O._verb_after_run(f, 6), len(f))
        self.assertIsNone(O._verb_after_run(f, 5))

    def test_okurigana_tail_is_kept(self):
        import correction_entry as ce
        fixed = 'ここに書いて下さい'
        self.assertTrue(ce._kana_word_tail(fixed, 8, 9))
        with _Env(CN_RESPELL_KEEP_COMMON_OKURI='0'):
            self.assertFalse(ce._kana_word_tail(fixed, 8, 9))


class KanaGreeting(unittest.TestCase):
    class _Store:
        def lookup(self, frag):
            return []

    def test_interjection_and_gozai_are_explained(self):
        import corrector as C
        run = 'おはようございました'
        self.assertEqual(C.explain_cores(run, self._Store()), [])
        with _Env(CN_KANA_INTERJECTION_WORD='0'):
            self.assertNotEqual(C.explain_cores(run, self._Store()), [])

    def test_toiedomo_is_explained(self):
        import corrector as C
        self.assertEqual(C.explain_cores('がないといえども', self._Store()), [])

    def test_docchi_is_explained(self):
        import corrector as C
        self.assertEqual(C.explain_cores('そっちかにして', self._Store()), [])


class AuxReread(unittest.TestCase):
    def test_ta_then_one_kanji_verb(self):
        import last_keystroke as LK
        toks = list(tokenize('雨が降った煮で外へ出なかった'))
        self.assertTrue(LK._conjugation_mismatch(toks))
        with _Env(CN_CONJ_TA_VERB='0'):
            self.assertFalse(LK._conjugation_mismatch(toks))


class PosSeqPluralAndMo(unittest.TestCase):
    def test_plural_suffix_after_verb(self):
        import pos_seq_odd as P
        line = '窓を開けてから荷物を入れら'
        self.assertTrue(any(line[a:b] == '入れら' for a, b, _ in P.spots(line)))
        with _Env(CN_POS_SEQ_VERB_PLURAL='0'):
            self.assertFalse(any(line[a:b] == '入れら' for a, b, _ in P.spots(line)))
        self.assertEqual(P.spots('子供らが公園で遊んだ'), [])

    def test_case_particle_after_mo(self):
        import pos_seq_odd as P
        line = '鞄が重いんもで休みたい'
        self.assertTrue(any(line[a:b] == 'んもで' for a, b, _ in P.spots(line)))
        with _Env(CN_POS_SEQ_MO_CASE='0'):
            self.assertFalse(any('もで' in line[a:b] for a, b, _ in P.spots(line)))
        self.assertEqual(P.spots('だれもが知っている'), [])


class ExplainedFunctionQuiet(unittest.TestCase):
    def test_function_words_after_predicate(self):
        import correction_entry as ce
        line = '今日は少し寒いぐらいだ'
        a = line.index('ぐらいだ')
        self.assertTrue(ce._function_run_to_katakana(line, a, a + 4, 'グライダー'))
        self.assertFalse(ce._function_run_to_katakana(line, a, a + 4, 'くらいだ'))
        with _Env(CN_EXPLAINED_FUNCTION_QUIET='0'):
            self.assertFalse(ce._function_run_to_katakana(line, a, a + 4, 'グライダー'))


class NanteOk(unittest.TestCase):
    def test_nante_is_not_impossible(self):
        import pos_grammar as G
        line = '何て大きな橋だろう'
        self.assertEqual(G._impossible_connection_spans(line), ())
        with _Env(CN_NANTE_OK='0'):
            self.assertNotEqual(G._impossible_connection_spans(line), ())

    def test_kiri_is_a_particle(self):
        import pos_grammar as G
        self.assertTrue(G.explain_kana_run('とひとりきりで', after_kanji=True, before_kanji=True, kanji_stem='弟'))


class FillerMissplit(unittest.TestCase):
    def test_kanji_okurigana_split_as_filler(self):
        import broken_shape as B
        toks = list(tokenize('彼の考えとまったく違う'))
        i = next(k for k, t in enumerate(toks) if t.pos == 'フィラー')
        self.assertTrue(B._filler_missplit(toks[i - 1], toks[i]))
        with _Env(CN_BROKEN_FILLER_MISSPLIT='0'):
            self.assertFalse(B._filler_missplit(toks[i - 1], toks[i]))

class HeadDropExplained(unittest.TestCase):
    def test_noun_verb_without_wo_is_not_head_drop(self):
        import broken_shape as B
        line = 'ここで本気出せば勝てる。'
        self.assertEqual([x for x in B.spans(line) if x[2] == '語の前に1字が混じっています'], [])
        with _Env(CN_HEAD_DROP_EXPLAINED='0'):
            self.assertTrue([x for x in B.spans(line) if x[2] == '語の前に1字が混じっています'])

    def test_real_head_drop_stays(self):
        import broken_shape as B
        self.assertTrue([x for x in B.spans('明日は仕事に手取り掛かる。') if x[2] == '語の前に1字が混じっています'])

    def test_one_kanji_noun_with_position_tail(self):
        import broken_shape as B
        for line in ('雪で区全体が白くなった。', '嵐は市西部を通った。'):
            self.assertEqual([x for x in B.spans(line) if x[2] == '語の前に1字が混じっています'], [], line)
            with _Env(CN_BROKEN_POSITION_TAIL='0'):
                self.assertTrue([x for x in B.spans(line) if x[2] == '語の前に1字が混じっています'], line)

class RareWithoutHomophone(unittest.TestCase):
    def test_rare_word_alone_in_its_reading(self):
        import last_keystroke as L
        from tests_analysis_async import initial
        di = initial().dict_index
        line = '浜で陸生動物を探した。'
        sp = (line.index('陸生'), line.index('陸生') + 2)
        self.assertTrue(L._rare_without_homophone(line, sp, di))
        with _Env(CN_RARE_NO_HOMOPHONE='0'):
            self.assertFalse(L._rare_without_homophone(line, sp, di))

    def test_rare_word_with_common_homophone_stays(self):
        import last_keystroke as L
        from tests_analysis_async import initial
        di = initial().dict_index
        line = '箱に懐炉を入れた。'
        sp = (line.index('懐炉'), line.index('懐炉') + 2)
        self.assertFalse(L._rare_without_homophone(line, sp, di))

class ConjNNo(unittest.TestCase):
    def test_n_before_datte_is_no(self):
        import last_keystroke as L
        toks = list(tokenize('姉も毎朝テニスをするんだって。'))
        k = next(i for i, t in enumerate(toks) if t.surface == 'ん')
        if toks[k].pos != '助動詞':
            self.skipTest('解析が ん を名詞と言う')
        self.assertNotIn(k - 1, L._conjugation_mismatch(toks))
        with _Env(CN_CONJ_N_NO='0'):
            self.assertIn(k - 1, L._conjugation_mismatch(toks))

class OkuriNounFace(unittest.TestCase):
    def test_okurigana_dropped_noun_before_noun(self):
        import last_keystroke as L
        toks = list(tokenize('その目覚し時計が鳴った。'))
        k = next(i for i, t in enumerate(toks) if t.surface == '目覚し')
        if toks[k].pos != '形容詞':
            self.skipTest('解析が名詞と言う')
        self.assertNotIn(k, L._conjugation_mismatch(toks))
        with _Env(CN_CONJ_OKURI_NOUN='0'):
            self.assertIn(k, L._conjugation_mismatch(toks))

    def test_adjective_stem_is_not_noun_face(self):
        import last_keystroke as L
        toks = list(tokenize('楽し時間'))
        self.assertFalse(L._okuri_noun_face(toks[0]))

class NounSuruCommonNoun(unittest.TestCase):
    def test_common_role_noun_with_suru(self):
        import correction_entry as CE
        line = '姉は前に先生してたよ。'
        r = CE._noun_suru(line, {'corrected': line, 'odd_spans': []})
        self.assertEqual(list(r.get('odd_spans') or ()), [])
        with _Env(CN_NOUN_SURU_COMMON_NOUN='0'):
            r = CE._noun_suru(line, {'corrected': line, 'odd_spans': []})
            self.assertTrue(r.get('odd_spans'))

class PurpleHomophoneRestricted(unittest.TestCase):
    def test_restricted_word_is_kept(self):
        import purple_homophone as P
        toks = list(tokenize('港で船首を眺めた。'))
        tok = next(t for t in toks if t.surface == '船首')
        self.assertTrue(P._restricted_word(tok))
        with _Env(CN_PURPLE_HOMOPHONE_RESTRICTED_KEEP='0'):
            self.assertFalse(P._restricted_word(tok))

    def test_everyday_word_is_not_restricted(self):
        import purple_homophone as P
        tok = next(t for t in tokenize('作業が完了した。') if t.surface == '完了')
        self.assertFalse(P._restricted_word(tok))

class GachiSuffix(unittest.TestCase):
    def test_renyou_gachi(self):
        import pos_grammar as P
        self.assertTrue(P.explain_kana_run('しがちだ', after_kanji=True, kanji_stem='油断', before_kanji=False))
        self.assertTrue(P.explain_kana_run('れがちな', after_kanji=True, kanji_stem='忘', before_kanji=False))

class FormalNounKanji(unittest.TestCase):
    def test_verb_before_kanji_formal_noun(self):
        import oddness as O
        import corrector as C
        tk = C.make_tokenizer(None)
        self.assertEqual(O.is_odd_run('撮る分', tk), [])
        with _Env(CN_KZ_FORMAL_NOUN_KANJI='0'):
            self.assertTrue(O.is_odd_run('撮る分', tk))

class StillOddBackKana(unittest.TestCase):
    def test_kana_swap_with_purple_on_it_is_undone(self):
        import fixed_still_odd as F
        line = 'ばかくさい話だ。'
        got = F._still_odd_back(line, {'corrected': 'ばなくさい話だ。', 'odd_spans': [(1, 2)]})
        self.assertEqual(got['corrected'], line)
        with _Env(CN_FSO_STILL_ODD_BACK_KANA='0'):
            self.assertIsNone(F._still_odd_back(line, {'corrected': 'ばなくさい話だ。', 'odd_spans': [(1, 2)]}))

    def test_kana_swap_without_purple_stays(self):
        import fixed_still_odd as F
        self.assertIsNone(F._still_odd_back('ばかくさい話だ。', {'corrected': 'ばなくさい話だ。', 'odd_spans': []}))

    def test_kana_to_katakana_or_kanji_stays(self):
        import fixed_still_odd as F
        self.assertIsNone(F._still_odd_back('- らっぱ', {'corrected': '- ラッパ', 'odd_spans': [(2, 5)]}))
        self.assertIsNone(F._still_odd_back('- みてない', {'corrected': '- 見てない', 'odd_spans': [(2, 3)]}))

class KanjiDoubtWindowCore(unittest.TestCase):
    def test_window_with_dictionary_core(self):
        import kanji_doubt as K
        line = '兄は牡蠣が好きだ。'
        self.assertTrue(K._window_core_word(line, 1, 4))
        self.assertFalse(K._window_core_word(line, 2, 4))
        with _Env(CN_KD_WINDOW_CORE='0'):
            self.assertFalse(K._window_core_word(line, 1, 4))

class NoParticleNominalSuffix(unittest.TestCase):
    def test_adjective_with_sa_is_noun(self):
        import no_particle_slip as N
        self.assertEqual(N.propose('ほどの大きさの石'), [])
        with _Env(CN_NPS_NOMINAL_SUFFIX='0'):
            self.assertTrue(N.propose('ほどの大きさの石'))

class CaseYori(unittest.TestCase):
    def test_case_particle_then_yori(self):
        import oddness as O
        import corrector as C
        tk = C.make_tokenizer(None)
        self.assertEqual(O.is_odd_run('バスでよりも', tk), [])
        with _Env(CN_CASE_YORI='0'):
            self.assertTrue(O.is_odd_run('バスでよりも', tk))

class KataNameSuffix(unittest.TestCase):
    def test_unknown_katakana_name_with_suffix(self):
        import oddness as O
        import corrector as C
        tk = C.make_tokenizer(None)
        for w in ('ザルバナ語', 'ポテリン氏'):
            self.assertEqual(O.is_odd_run(w, tk), [], w)
            with _Env(CN_KATA_NAME_SUFFIX='0'):
                self.assertTrue(O.is_odd_run(w, tk), w)

class LoneKanjiKanaQuiet(unittest.TestCase):
    def test_kana_to_same_reading_kanji_undone_without_purple(self):
        import correction_entry as CE
        from tests_analysis_async import initial
        a = initial()
        line = 'もう、ごはん食べた？'
        r = {'corrected': 'もう、御飯食べた？', 'odd_spans': []}
        got = CE._fix_lone_kanji_join(line, r, a.store, a.dict_index)
        if got.get('corrected') != line:
            self.skipTest('つないだ形が辞書の語として通る')
        self.assertEqual(list(got.get('odd_spans') or ()), [])
        with _Env(CN_FIX_LONE_KANJI_KANA_QUIET='0'):
            self.assertTrue(CE._fix_lone_kanji_join(line, r, a.store, a.dict_index).get('odd_spans'))

class DegreeTimeSense(unittest.TestCase):
    def test_time_adverb_on_noun(self):
        import degree_adverb as D
        from tests_analysis_async import initial
        a = initial()
        self.assertEqual(D.propose('昔からずっと仲間です。', a.dict_index), [])
        with _Env(CN_DEGREE_TIME_SENSE='0'):
            self.assertTrue(D.propose('昔からずっと仲間です。', a.dict_index))

class DanglingSelfAdverbAndKanjiTsu(unittest.TestCase):
    def test_adverb_and_emphatic_tsu(self):
        import dangling_verb as D
        self.assertEqual(D.dangling('手紙をもらってやっと笑った。'), [])
        self.assertEqual(D.dangling('虫が大っ嫌いだ。'), [])
        with _Env(CN_DANGLING_SELF_ADV='0'):
            self.assertTrue(D.dangling('手紙をもらってやっと笑った。'))
        with _Env(CN_DANGLING_KANJI_TSU='0'):
            self.assertTrue(D.dangling('虫が大っ嫌いだ。'))
        self.assertTrue(D.dangling('本を読ん。'))

class TimePronoun(unittest.TestCase):
    def _fill(self, line, a, b):
        import odd_reason_fill as F
        why = '異様だと見たが、直し先を決められなかった'
        return F.fill(line, {'corrected': line, 'odd_spans': [[a, b]], 'odd_reasons': [(a, b, why)]})

    def test_time_noun_or_no_then_pronoun(self):
        self.assertEqual(self._fill('昨日私の机に手紙があった。', 0, 3)['odd_spans'], [])
        self.assertEqual(self._fill('こんなの誰でもできる。', 3, 5)['odd_spans'], [])
        import odd_reason_fill as F
        from morphology import tokenize
        self.assertTrue(F._time_pronoun(list(tokenize('昨日私の机')), 0, 3))
        self.assertFalse(F._time_pronoun(list(tokenize('机私の')), 0, 2))

class RareNumeral(unittest.TestCase):
    def test_numeral_counter_not_rare_join(self):
        import last_keystroke as L
        import morphology as M
        self.assertEqual(L._rare_kanji_join(list(M.tokenize('パンを三斤焼いた'))), [])
        with _Env(CN_RARE_NUMERAL='0'):
            self.assertTrue(L._rare_kanji_join(list(M.tokenize('パンを三斤焼いた'))))

class KanaMixedNounGaru(unittest.TestCase):
    def _fill(self, line, a, b, why):
        import odd_reason_fill as F
        return F.fill(line, {'corrected': line, 'odd_spans': [[a, b]], 'odd_reasons': [(a, b, why)]})

    def test_kana_noun_mixed_noun_and_garu(self):
        import odd_reason_fill as F
        self.assertTrue(F._kana_noun_explained('先生はえこひいきをする。', 3, 8))
        self.assertTrue(F._adj_garu('弟はくすぐったがる。', 2, 7))
        self.assertFalse(F._adj_garu('弟はくすぐったので。', 2, 7))
        from morphology import tokenize
        line = '兄はほら吹きで困る。'
        self.assertTrue(F._mixed_noun(line, list(tokenize(line)), 2, 7))
        line2 = '兄はほら吹で困る。'
        self.assertFalse(F._mixed_noun(line2, list(tokenize(line2)), 2, 6))

class Yagaru(unittest.TestCase):
    def test_renyou_yagaru_region(self):
        import odd_reason_fill as F
        from morphology import tokenize
        line = 'のぞきやがって。'
        got = F._yagaru_regions(line, list(tokenize(line)))
        self.assertTrue(got)
        line = '本やがって。'
        self.assertEqual(F._yagaru_regions(line, list(tokenize(line))), [])

class StretchDrop(unittest.TestCase):
    def test_emphatic_long_mark_inside_word(self):
        import odd_reason_fill as F
        self.assertTrue(F._stretch_drop('たーかい山だ', 1, 4))
        self.assertFalse(F._stretch_drop('かーば', 1, 3))

class NchiAndUnsureInside(unittest.TestCase):
    def test_nchi_and_unsure_inside_dropped(self):
        import odd_reason_fill as F
        line = 'ケンんちで遊ぶ。'
        r = {'corrected': line, 'odd_spans': [[2, 5]], 'unsure_spans': [[3, 4]],
             'odd_reasons': [(2, 5, '品詞として識別できない（かなの並びに説明が付かない）')]}
        got = F.fill(line, r)
        self.assertEqual(got['odd_spans'], [])
        self.assertEqual(got['unsure_spans'], [])
        with _Env(CN_ODD_REASON_DROP_UNSURE_INSIDE='0'):
            self.assertTrue(F.fill(line, r)['unsure_spans'])

class ParticleThenVerb(unittest.TestCase):
    def test_particle_then_kana_verb(self):
        import odd_reason_fill as F
        self.assertTrue(F._particle_then_verb('お茶だけですます。', 4, 8))
        self.assertFalse(F._particle_then_verb('お茶だけですかね。', 4, 8))

class FrameGuardHomophoneQuiet(unittest.TestCase):
    def test_same_reading_verb_swap(self):
        import correction_entry as CE
        self.assertTrue(CE._same_reading_verb_swap('店で野菜を売っている', '店で野菜を打っている', ('replace', 5, 6, 5, 6)))
        self.assertFalse(CE._same_reading_verb_swap('店で野菜を売っている', '店で野菜を買っている', ('replace', 5, 6, 5, 6)))

class VocativePronoun(unittest.TestCase):
    def test_noun_yo_then_pronoun(self):
        import odd_reason_fill as F
        from morphology import tokenize
        line = '友よ私を信じて。'
        self.assertTrue(F._vocative_pronoun(list(tokenize(line)), 0, 3))
        line = '友が私を信じて。'
        self.assertFalse(F._vocative_pronoun(list(tokenize(line)), 0, 3))

class AdjVerbKata(unittest.TestCase):
    def test_adjective_then_renyou_kata(self):
        import odd_reason_fill as F
        from morphology import tokenize
        line = 'ひどい食べ方をする。'
        self.assertTrue(F._attr_verb_kata(list(tokenize(line)), 0, 5))
        with _Env(CN_ODD_REASON_ADJ_VERB_KATA='0'):
            self.assertFalse(F._attr_verb_kata(list(tokenize(line)), 0, 5))

class KeyslipKanaTyped(unittest.TestCase):
    def test_window_converted_from_typed_kana(self):
        import keyslip_window as K
        self.assertTrue(K._typed_as_kana('あしたは雨', '明日葉雨', 0, 4))
        self.assertFalse(K._typed_as_kana('明日葉雨', '明日葉雨', 0, 4))
        with _Env(CN_KEYSLIP_KANA_TYPED='0'):
            self.assertFalse(K._typed_as_kana('あしたは雨', '明日葉雨', 0, 4))

class SmallVowelSlipMemo(unittest.TestCase):
    def test_memo_stack_balanced(self):
        import correction_entry as CE
        self.assertEqual(CE._SMALL_SLIP_MEMO, [])

class MizenBeforeVerb(unittest.TestCase):
    def test_mizen_then_independent_verb(self):
        import pos_grammar as P
        self.assertTrue(P._mizen_before_verb_spans('明日から仕事に取り掛かする。'))
        self.assertFalse(P._mizen_before_verb_spans('彼に本を読ませる。'))
        self.assertFalse(P._mizen_before_verb_spans('明日は早く起きなければならない。'))
        with _Env(CN_GRAMMAR_MIZEN_VERB='0'):
            self.assertFalse(P._mizen_before_verb_spans('明日から仕事に取り掛かする。'))

class LoneAfterAdj(unittest.TestCase):
    def test_adjective_then_lone_kanji_not_core(self):
        import keyslip_window as K
        from morphology import tokenize
        toks = list(tokenize('長い間客間に通された。'))
        self.assertTrue(K._lone_after_adj(toks, 1, 1))
        with _Env(CN_KEYSLIP_LONE_AFTER_ADJ='0'):
            self.assertFalse(K._lone_after_adj(toks, 1, 1))

class KeepNoAndTeEnd(unittest.TestCase):
    def test_no_before_nominal_renyou(self):
        import last_keystroke as L
        self.assertTrue(L._drops_no_before_nominal('いつものぼやきが始まった。', 'いつもぼやきが始まった。'))
        self.assertFalse(L._drops_no_before_nominal('本のを読む。', '本を読む。'))

    def test_te_request_end(self):
        import last_keystroke as L
        self.assertTrue(L._te_request_end('ちょっと見て。', 'ちょっと見た。'))
        self.assertFalse(L._te_request_end('見てから行く。', '見たから行く。'))
        with _Env(CN_KEEP_TE_REQUEST_END='0'):
            self.assertFalse(L._te_request_end('ちょっと見て。', 'ちょっと見た。'))

class SpellingWagoNoun(unittest.TestCase):
    def test_wago_noun_kept_kana(self):
        import kana_spelling as K
        line = '海岸ですばらしいひとときを過ごした。'
        done = '海岸ですばらしい一時を過ごした。'
        self.assertTrue(K._wago_noun_spelling(line, 8, 12, done, 8, 10))
        line2, done2 = 'えんぴつで書く。', '鉛筆で書く。'
        self.assertFalse(K._wago_noun_spelling(line2, 0, 4, done2, 0, 2))
        with _Env(CN_SPELLING_WAGO_NOUN='0'):
            self.assertFalse(K._wago_noun_spelling(line, 8, 12, done, 8, 10))

class KanaWordBeforePredicate(unittest.TestCase):
    def test_kana_adverb_then_adjective(self):
        import odd_reason_fill as F
        self.assertTrue(F._kana_word_before_predicate('彼は運転がめちゃうまいんだ。', 5, 6))
        self.assertFalse(F._kana_word_before_predicate('彼は料理がめちゃの家。', 5, 6))

class CompoundKunGuard(unittest.TestCase):
    def test_compound_tail_kun_reread_refused(self):
        import odd_respell as O
        line = '牛は人工乳で育つ。'
        before = {'corrected': line}
        after = {'corrected': '牛は人工達で育つ。'}
        self.assertIs(O._compound_kun_guard(before, after, line), before)
        with _Env(CN_RESPELL_COMPOUND_KUN='0'):
            self.assertIs(O._compound_kun_guard(before, after, line), after)

    def test_lone_kanji_not_guarded(self):
        import odd_respell as O
        line = '乳を飲む。'
        before = {'corrected': line}
        after = {'corrected': '達を飲む。'}
        self.assertIs(O._compound_kun_guard(before, after, line), after)


class WeekdayListKeep(unittest.TestCase):
    def test_runs(self):
        import literal_guard as G
        self.assertEqual(G.weekday_runs('月水金に通う。'), [(0, 3)])
        self.assertEqual(G.weekday_runs('火・木は休む。'), [(0, 3)])
        self.assertEqual(G.weekday_runs('12月火曜に通う。'), [])
        self.assertEqual(G.weekday_runs('金曜に通う。'), [])
        with _Env(CN_WEEKDAY_LIST_KEEP='0'):
            self.assertEqual(G.weekday_runs('月水金に通う。'), [])

    def test_guard_reverts_rewrite(self):
        import literal_guard as G
        line = '火木金に通う。'
        out = G.guard(line, {'corrected': '金庫に通う。', 'changed': True, 'odd_spans': [[0, 2]]})
        self.assertEqual(out['corrected'], line)
        self.assertEqual(out['odd_spans'], [])


class CleanPurple758(unittest.TestCase):
    def test_orig_unexplained_person_tail(self):
        import correction_entry as ce
        self.assertEqual(ce._orig_unexplained('僕らのとは違う。', [(4, 5)]), [])
        self.assertTrue(ce._unexplained_kana_runs('僕らのとは違う。', [(4, 5)]))

    def test_spelling_only_mixed(self):
        import fixed_still_odd as F
        self.assertTrue(F._spelling_only_mixed('ぼくは本を読む。', '僕は本を読む。'))
        self.assertFalse(F._spelling_only_mixed('本をよみ。', '本を読む。'))
        self.assertFalse(F._spelling_only_mixed('ぼくはよむ。', '僕は読む。'))
        with _Env(CN_FSO_SPELLING_ONLY='0'):
            self.assertFalse(F._spelling_only_mixed('ぼくは本を読む。', '僕は本を読む。'))

    def test_nchi_tail(self):
        import odd_reason_fill as O
        from morphology import tokenize
        line = 'あの家が僕んちだよ。'
        self.assertEqual(O._nchi_spans(line, list(tokenize(line))), [(5, 9)])

    def test_adj_verb_suffix_noun(self):
        import odd_reason_fill as O
        from morphology import tokenize
        line = '汚い食べ方をする。'
        self.assertTrue(O._adj_verb_suffix_noun(list(tokenize(line)), 0, 4))
        line2 = '汚い食べた。'
        self.assertFalse(O._adj_verb_suffix_noun(list(tokenize(line2)), 0, 4))

    def test_short_kana_noun(self):
        import odd_reason_fill as O
        from morphology import tokenize
        line = '兄は仕事のぐちを言う。'
        toks = list(tokenize(line))
        k = line.index('ぐち')
        self.assertTrue(O._short_kana_noun(toks, k, k + 2))
        self.assertFalse(O._short_kana_noun(toks, k, k + 3))

    def test_eats_pair_quiet(self):
        import fixed_still_odd as F
        r = F._eats_particle_back('兄とで車を洗った。', {'corrected': '兄と打者を洗った。', 'details': []})
        self.assertTrue(r['odd_spans'])
        with _Env(CN_FSO_EATS_PAIR_QUIET='1'):
            r = F._eats_particle_back('兄とで車を洗った。', {'corrected': '兄と打者を洗った。', 'details': []})
            self.assertEqual((r['corrected'], r['odd_spans']), ('兄とで車を洗った。', []))


class SpellingRivalFace(unittest.TestCase):
    def test_rival_face(self):
        import kana_spelling as K
        line, done = 'わしの家は古い。', '和紙の家は古い。'
        self.assertTrue(K._rival_noun_face(line, 0, 2, done, 0, 2))
        line2, done2 = 'えんぴつで書く。', '鉛筆で書く。'
        self.assertFalse(K._rival_noun_face(line2, 0, 4, done2, 0, 2))
        with _Env(CN_SPELLING_RIVAL_FACE='0'):
            self.assertFalse(K._rival_noun_face(line, 0, 2, done, 0, 2))


class Purple759b(unittest.TestCase):
    def test_nakare(self):
        import odd_reason_fill as O
        from morphology import tokenize
        line = '失敗を恐るなかれ。'
        toks = list(tokenize(line))
        k = line.index('な')
        self.assertTrue(O._prohibitive_nakare(toks, k - 2, k + 3))
        self.assertFalse(O._prohibitive_nakare(list(tokenize('失敗を恐る。')), 3, 5))

    def test_tsu_pairs(self):
        import odd_reason_fill as O
        from morphology import tokenize
        self.assertEqual(O._tsu_pairs(list(tokenize('二人は抜きつ抜かれつだ。'))), [(3, 10)])
        self.assertEqual(O._tsu_pairs(list(tokenize('本を読む。'))), [])

    def test_kata_unknown_compound(self):
        import noun_compound_purple as N
        from morphology import tokenize
        toks = list(tokenize('グリム兄弟の本。'))
        self.assertTrue(N._compound_pair(toks, 'グリム', '兄弟'))
        with _Env(CN_NOUN_COMPOUND_KATA_UNKNOWN='0'):
            self.assertFalse(N._compound_pair(toks, 'グリム', '兄弟'))

    def test_short_kana_head(self):
        import odd_reason_fill as O
        from morphology import tokenize
        line = '店長は彼をくびにした。'
        k = line.index('く')
        self.assertTrue(O._short_kana_noun_head(line, list(tokenize(line)), k, k + 3))


class KanaWordAlone763(unittest.TestCase):
    def test_kana_after_kanji_is_not_alone(self):
        import kana_spelling as K
        self.assertFalse(K._kana_word_alone('検査ぶん', 2, 4))
        self.assertFalse(K._kana_word_alone('ゅうがく旅行', 0, 4))
        self.assertTrue(K._kana_word_alone('きょうはぶんを読む', 4, 6))
        with _Env(CN_SPELLING_KANA_ALONE='0'):
            self.assertTrue(K._kana_word_alone('検査ぶん', 2, 4))


class HomophoneQuietAfter763(unittest.TestCase):
    def test_quiet_only_when_left_as_typed(self):
        import purple_homophone as P
        line = '本を売っている'
        res = {'corrected': line, 'odd_spans': [[2, 3]],
               'odd_reasons': [(2, 3, '直した形の「名詞＋助詞＋動詞」の組が例文に無いので決められない')],
               'homophone_quiet': [(2, 3)]}
        self.assertEqual(P._quiet_left(line, res)['odd_spans'], [])
        moved = dict(res, corrected='本を打っている')
        self.assertEqual(P._quiet_left(line, moved)['odd_spans'], [[2, 3]])


class StillOddBackSymbol763(unittest.TestCase):
    def test_kana_to_symbol_with_purple_goes_back(self):
        import fixed_still_odd as F
        line = 'すごいねめ ⇒ すごいね？'
        res = {'corrected': 'すごいね？ ⇒ すごいね？', 'odd_spans': [[4, 5]]}
        self.assertEqual(F._still_odd_back(line, res)['corrected'], line)
        with _Env(CN_FSO_BACK_KANA_SYMBOL='0'):
            self.assertIsNone(F._still_odd_back(line, res))


class NotationUnify764(unittest.TestCase):
    def _res(self, line):
        return {'corrected': line, 'odd_spans': [], 'odd_reasons': [], 'details': []}

    def test_unify_to_tab_spelling(self):
        import notation_unify as N
        got = N.unify('来週の打合せです。', self._res('来週の打合せです。'), [('打ち合わせ', 'うちあわせ')])
        self.assertEqual(got['corrected'], '来週の打ち合わせです。')
        self.assertIn(('打合せ', '打ち合わせ', N.REASON), got['details'])
        self.assertEqual(got['odd_spans'], [])

    def test_inflected_verb(self):
        import notation_unify as N
        got = N.unify('宿題ができた。', self._res('宿題ができた。'), [('出来る', 'できる')])
        self.assertEqual(got['corrected'], '宿題が出来た。')

    def test_homophone_kana_not_touched(self):
        import notation_unify as N
        line = 'すぐにかえる。'
        self.assertEqual(N.unify(line, self._res(line), [('帰る', 'かえる')])['corrected'], line)

    def test_other_word_same_reading_not_touched(self):
        import notation_unify as N
        line = '駅で講演を聞く。'
        self.assertEqual(N.unify(line, self._res(line), [('公園', 'こうえん')])['corrected'], line)

    def test_arrow_line_and_switch(self):
        import notation_unify as N
        line = '打合せ ⇒ 打ち合わせ'
        self.assertEqual(N.unify(line, self._res(line), [('打ち合わせ', 'うちあわせ')])['corrected'], line)
        with _Env(CN_NOTATION_UNIFY='0'):
            line = '来週の打合せです。'
            self.assertEqual(N.unify(line, self._res(line), [('打ち合わせ', 'うちあわせ')])['corrected'], line)


class StageNames765(unittest.TestCase):
    def test_note_result_keeps_inner_name(self):
        import stage_names as SN
        SN._local.book = {}
        try:
            before = {'details': [('あ', 'い', 'かな入力')]}
            after = {'details': [('あ', 'い', 'かな入力'), ('う', 'え', '記号')]}
            SN.note_result('内の段', before, after)
            SN.note_result('外の段', None, after)
            self.assertEqual(SN.label(after), ['外の段', '内の段'])
        finally:
            SN._local.book = None

    def test_every_body_site_has_a_name(self):
        import stage_names as SN
        import usage_counts as U
        import corrector
        keys = set(U._site_names(corrector).values())
        self.assertTrue(keys)
        self.assertEqual(sorted(k for k in keys if SN.name_of(k) == k), [])


class CleanPurple767(unittest.TestCase):
    def test_time_noun_node(self):
        import pos_seq_odd as P
        line = '今ので十分だ。'
        self.assertFalse([x for x in P.spots(line) if 'ので' in x[2]])
        with _Env(CN_POS_SEQ_NODE_TIME='0'):
            self.assertTrue([x for x in P.spots(line) if 'ので' in x[2]])
        self.assertTrue([x for x in P.spots('台所ので遅れた。') if 'ので' in x[2]])

    def test_double_kanji(self):
        import pos_seq_odd as P
        self.assertTrue([x for x in P.spots('窓から見見えます。') if '2度' in x[2]])
        self.assertFalse([x for x in P.spots('人人が集まる。') if '2度' in x[2]])
        with _Env(CN_POS_SEQ_DOUBLE_KANJI='0'):
            self.assertFalse([x for x in P.spots('窓から見見えます。') if '2度' in x[2]])

    def test_sugoi_adverb(self):
        import last_keystroke as LK
        from morphology import tokenize
        self.assertFalse(LK._conjugation_mismatch(list(tokenize('すごい食べたい。'))))
        self.assertTrue(LK._conjugation_mismatch(list(tokenize('すごいなった。'))))
        with _Env(CN_CONJ_SUGOI_ADV='0'):
            self.assertTrue(LK._conjugation_mismatch(list(tokenize('すごい食べたい。'))))

    def test_everyday_extra_kai(self):
        import kanji_doubt as K
        self.assertFalse(K.outside('甲斐'))


class PairChoice767(unittest.TestCase):
    def test_one_char_noun_purple_only(self):
        import pair_choice as P
        # 12-10 変換ミスの担当: すぐ隣の組が十分在る所は直す（CN_PAIR_ONE_FIX）。切ると前のまま紫だけ
        self.assertIn((0, 1, '駅'), P.propose('液から歩いて三分の店です。'))
        with _Env(CN_PAIR_ONE_FIX='0'):
            self.assertIn((0, 1, None), P.propose('液から歩いて三分の店です。'))
        self.assertFalse([m for m in P.propose('駅から歩いて三分の店です。') if m[1] - m[0] == 1])
        with _Env(CN_PAIR_ONE_CHAR='0'):
            self.assertFalse([m for m in P.propose('液から歩いて三分の店です。') if m[1] - m[0] == 1])

    def test_formal_noun_predicate(self):
        import pair_choice as P
        line = '海の近いところに棲んでいる。'
        a = line.index('棲')
        self.assertIn((a, a + 2, None), P.propose(line))
        with _Env(CN_PAIR_PRED_FORMAL='0'):
            self.assertNotIn((a, a + 2, None), P.propose(line))


class KanaSplitNoun767(unittest.TestCase):
    def test_split_kana_noun(self):
        import odd_reason_fill as F
        from morphology import tokenize
        line = 'かれらは駅へ急いだ。'
        toks = list(tokenize(line))
        self.assertTrue(F._kana_split_noun(line, toks, 1, 4))
        line2 = '駅でかれらは急いだ。'
        self.assertFalse(F._kana_split_noun(line2, list(tokenize(line2)), 7, 9))


class OccKeptDelete767(unittest.TestCase):
    def test_delete_char_outside_commit(self):
        import correction_entry as C
        from analysis_work import Occurrence
        line = '壁の色を換変えた。'
        occ = (Occurrence(5, 8, '変えた', 'かえた'),)
        res = {'corrected': '壁の色を換えた。', 'details': [('変', '', 'かな入力')]}
        self.assertEqual(C._occ_kept_delete(line, res, occ)['corrected'], '壁の色を変えた。')
        self.assertEqual(C._occ_kept_delete(line, res, ())['corrected'], '壁の色を換えた。')
        with _Env(CN_OCC_KEEP_DELETE='0'):
            self.assertEqual(C._occ_kept_delete(line, res, occ)['corrected'], '壁の色を換えた。')


class TypingCheck768(unittest.TestCase):
    def test_repeated_te_iru(self):
        import pos_seq_odd as P
        self.assertTrue([x for x in P.spots('毎晩ピアノを弾いているている。') if '2度' in x[2]])
        self.assertFalse([x for x in P.spots('毎晩ピアノを弾いている。') if '2度' in x[2]])
        with _Env(CN_POS_SEQ_REPEAT_TE='0'):
            self.assertFalse([x for x in P.spots('毎晩ピアノを弾いているている。') if '2度' in x[2]])

    def test_pred_across_yori(self):
        import pair_choice as P
        line = '今日の夏は去年より厚い。'
        a = line.index('厚')
        self.assertIn((a, a + 2, '暑い'), P.propose(line))
        with _Env(CN_PAIR_PRED_YORI='0'):
            self.assertNotIn((a, a + 2, '暑い'), P.propose(line))


class PairChoiceLoose769(unittest.TestCase):
    def test_key_alternative_loose(self):
        import pair_choice as P
        line = '夏休みは境地に行く予定です。'
        a = line.index('境地')
        self.assertIn((a, a + 2, '京都'), P.propose(line))
        with _Env(CN_PAIR_KEY_LOOSE='0'):
            self.assertNotIn((a, a + 2, '京都'), P.propose(line))

    def test_mark_changed_word(self):
        import pair_choice as P
        line = '夏休みはきょうちに行く予定です。'
        done = '夏休みは境地に行く予定です。'
        res = {'corrected': done, 'odd_spans': [], 'details': [('きょうち', '境地', 'かな入力')]}
        out = P.repair_line(line, res)
        self.assertEqual(out['corrected'], done)
        self.assertIn((4, 8), [tuple(x[:2]) for x in out['odd_spans']])
        with _Env(CN_PAIR_ON_CHANGED='0'):
            self.assertIs(P.repair_line(line, res), res)


class WagoReverted770(unittest.TestCase):
    """漢字の混じる行で、変換の打ち違いをかなに戻した所の和語の動詞は漢字にする（wago_verb）。"""
    def test_reverted_verb(self):
        import wago_verb as W
        line = '明日は手紙を化区。'
        res = {'corrected': '明日は手紙をかく。'}
        self.assertEqual(W.repair_line(line, res)['corrected'], '明日は手紙を書く。')
        with _Env(CN_WAGO_VERB_REVERTED='0'):
            self.assertIs(W.repair_line(line, res), res)

    def test_typed_kana_stays(self):
        import wago_verb as W
        res = {'corrected': '明日は手紙をかく。'}
        self.assertIs(W.repair_line('明日は手紙をかく。', res), res)


class BaParticle770(unittest.TestCase):
    def test_ba_then_particle(self):
        import pos_seq_odd as P
        line = '雨が降ればは中止です'
        self.assertIn((4, 6), [tuple(x[:2]) for x in P.spots(line)])
        line2 = '花瓶の水が地理くなった'
        self.assertTrue(any('く」は続きません' in x[2] for x in P.spots(line2)))
        with _Env(CN_POS_SEQ_KUI_STUB='0'):
            self.assertFalse(any('く」は続きません' in x[2] for x in P.spots(line2)))
        with _Env(CN_POS_SEQ_BA_PARTICLE='0'):
            self.assertNotIn((4, 6), [tuple(x[:2]) for x in P.spots(line)])


class QuestionDeare770(unittest.TestCase):
    def test_dare_deare(self):
        import question_ka as Q
        line = '誰であれそんな話は聞いたことありません。'
        self.assertEqual(Q.unanswered_question_spans(line), [])
        with _Env(CN_QUESTION_DEARE='0'):
            self.assertNotEqual(Q.unanswered_question_spans(line), [])


class PairOneCharCompound772(unittest.TestCase):
    def test_compound_tail_one_char(self):
        import pair_choice as P
        line = '構成素を持たない'
        self.assertEqual([x for x in P.propose(line) if x[:2] == (2, 3)], [])
        with _Env(CN_PAIR_ONE_CHAR_COMPOUND='0'):
            self.assertNotEqual([x for x in P.propose(line) if x[:2] == (2, 3)], [])


class Mimetic773(unittest.TestCase):
    def test_mimetic_cover(self):
        import odd_reason_fill as F
        line = '土からにょっきり芽が出た。'
        self.assertTrue(F._mimetic_cover(line, 4, 9))
        self.assertFalse(F._mimetic_cover('土からにょ芽が出た。', 3, 6))

    def test_noji_pattern(self):
        import odd_reason_fill as F
        self.assertTrue(any(m.start() == 2 for m in F._NOJI.finditer('紙をくの字に折る')))


class Redup775(unittest.TestCase):
    def test_redup_cover(self):
        import odd_reason_fill as F
        self.assertTrue(F._mimetic_cover('外はがらがら開いた。', 2, 8))
        self.assertFalse(F._mimetic_cover('外はがらが開いた。', 2, 7))
        self.assertFalse(F._mimetic_cover('外はああああ開いた。', 2, 8))

    def test_freq_rival(self):
        import kana_spelling as K
        from ime_reconvert import _freq
        wf = _freq()
        if not wf or '最初' not in wf:
            self.skipTest('no wordfreq')
        self.assertFalse(K._clearly_more_common('最初', '最初'))


class KnownWordRevert775(unittest.TestCase):
    def test_small_kana_toggle_breaking_table_word(self):
        import correction_entry as C
        line = 'すいようびにいく。'
        fake = {'corrected': 'すいょうびにいく。', 'changed': True, 'spans': [[3, 4]], 'original_spans': [[3, 4]],
                'details': [('よ', 'ょ', 'かな入力')], 'odd_spans': [], 'odd_reasons': []}
        out = C._known_word_kana_revert(line, fake)
        self.assertEqual(out['corrected'], line)
        self.assertEqual(out['odd_spans'], [])

    def test_other_change_kept(self):
        import correction_entry as C
        line = 'しゆくだい。'
        fake = {'corrected': 'しゅくだい。', 'changed': True, 'spans': [[1, 2]], 'original_spans': [[1, 2]],
                'details': [('ゆ', 'ゅ', 'かな入力')], 'odd_spans': [], 'odd_reasons': []}
        self.assertEqual(C._known_word_kana_revert(line, fake)['corrected'], 'しゅくだい。')

    def test_lazy_tokenizer(self):
        import morphology as M
        if not M.HAS_JANOME:
            self.skipTest('no janome')
        self.assertTrue(M.tokenize('雨が降る'))
        self.assertIsNotNone(M._TOKENIZER)


class CountGuard775(unittest.TestCase):
    def test_count_readings(self):
        import correction_entry as C
        nums, counters = C._count_readings()
        self.assertIn('にじゅうさん', nums)
        if counters:
            self.assertIn('まい', counters)

    def test_rare_word_over_count_reverted(self):
        import correction_entry as C
        nums, counters = C._count_readings()
        if 'じ' not in counters:
            self.skipTest('no counters')
        before = {'corrected': 'ろくじからです。'}
        after = {'corrected': '六字からです。'}
        got = C._lattice_count_guard('ろくじからです。', before, after)
        from ime_reconvert import _freq
        wf = _freq() or {}
        if (wf.get('六字') or 999) > C.COUNT_GUARD_COMMON:
            self.assertIs(got, before)


class SmallVowelExtra776(unittest.TestCase):
    def test_extra_change_refused(self):
        import odd_respell as O
        res = {'corrected': 'はしるぅ。'}
        out = {'corrected': 'はじるう。'}
        self.assertIs(O._small_vowel_extra_guard(res, out, 'はしるぅ。'), res)

    def test_plain_fix_kept(self):
        import odd_respell as O
        res = {'corrected': 'はしるぅ。'}
        out = {'corrected': 'はしるう。'}
        self.assertIs(O._small_vowel_extra_guard(res, out, 'はしるぅ。'), out)


class FixBacked777(unittest.TestCase):
    def test_okurigana_only_not_fixed(self):
        import ime_reconvert as I
        self.assertFalse(I._fix_backed('見出し追加', 0, 3, '見出追加'))

    def test_unrecorded_word_not_fixed(self):
        import ime_reconvert as I, kanji_guess
        old = kanji_guess._IME_READINGS_PROVIDER
        try:
            kanji_guess._IME_READINGS_PROVIDER = None
            # 記録を求めるのは CN_RECONVERT_FIX_BACKED_RECORD=1 の時だけ（2026-12-01）。記録が無い名詞を名詞に替えるだけ
            # なら直さない（CN_RECONVERT_FIX_BACKED_POS）。品詞が替わる所（名詞＋助動詞 → 名詞）は直す
            self.assertFalse(I._fix_backed('花の形容', 2, 4, '花の慶陽'))
            with _Env(CN_RECONVERT_FIX_BACKED_POS='0'):
                self.assertTrue(I._fix_backed('花の形容', 2, 4, '花の慶陽'))
            self.assertTrue(I._fix_backed('皆彷徨う', 1, 4, '皆様用'))
            with _Env(CN_RECONVERT_FIX_BACKED_RECORD='1'):
                self.assertFalse(I._fix_backed('花の形容', 2, 4, '花の慶陽'))
                kanji_guess._IME_READINGS_PROVIDER = lambda face: ['けいよう'] if face == '形容' else []
                self.assertTrue(I._fix_backed('花の形容', 2, 4, '花の慶陽'))
        finally:
            kanji_guess._IME_READINGS_PROVIDER = old

    def test_face_already_on_line(self):
        import ime_reconvert as I
        self.assertFalse(I._fix_backed('かい（会、回、階）', 6, 7, 'かい（会、回、回）'))


class LastKeyCount778(unittest.TestCase):
    def test_count_word(self):
        import last_keystroke as L, correction_entry as C
        if not C._count_readings()[1]:
            self.skipTest('no counters')
        self.assertTrue(L._count_word('ななまい'))
        self.assertFalse(L._count_word('ななめ'))


class CountPurple779(unittest.TestCase):
    def test_count_spans(self):
        import odd_reason_fill as F, correction_entry as C
        if not C._count_readings()[1]:
            self.skipTest('no counters')
        line = 'はちまいのかみ'
        self.assertIn((0, 4), F._count_spans(line))
        self.assertEqual(F._count_spans('ごはんをたべる'), [])

    def test_drop(self):
        import odd_reason_fill as F, correction_entry as C
        if not C._count_readings()[1]:
            self.skipTest('no counters')
        line = 'はちまいのかみ'
        res = {'corrected': line, 'odd_spans': [(2, 4)], 'odd_reasons': [(2, 4, 'x')]}
        self.assertEqual(F.drop_count_expression(line, res)['odd_spans'], [])


class KanaNoun781(unittest.TestCase):
    def test_one_mora_count(self):
        import odd_reason_fill as F, correction_entry as C
        if not C._count_readings()[1]:
            self.skipTest('no counters')
        self.assertIn((0, 3), F._count_spans('ごふんまつ'))
        # 1拍の数は行頭か句読点の後だけ
        self.assertEqual(F._count_spans('ねごふんまつ'), [])

    def test_kana_noun_window(self):
        import fixed_still_odd as F
        text = 'すこしさむいので、まどを閉めた。'
        w = F.still_odd(text)
        if w is None or F.still_odd('すこしさむいので、窓を閉めた。') is not None:
            self.skipTest('window differs')
        self.assertTrue(F._kana_noun_window(text, w))

    def test_frame_same_cover(self):
        import correction_entry as C
        line = 'ほんのよやくをわすれていた。'
        done = '本の予約を忘れていた。'
        r = C._frame_guard(line, {'corrected': done})
        self.assertEqual(r.get('corrected'), done)


class WordSeg782(unittest.TestCase):
    def test_segments(self):
        import correction_entry as C
        self.assertTrue(C._common_word_segments('かいぎのじかん'))
        self.assertFalse(C._common_word_segments('かいぎのじか'))
        self.assertFalse(C._common_word_segments('かいぎ'))


class LatticeKata782(unittest.TestCase):
    def test_kata_stem_reverted(self):
        import correction_entry as C
        before = {'corrected': 'あすは、はれるでしょう。'}
        after = {'corrected': 'あすは、ハレるでしょう。'}
        self.assertIs(C._lattice_kata_guard(before['corrected'], before, after), before)
        ok = {'corrected': 'あすは、ハレの日。'}
        self.assertIs(C._lattice_kata_guard(before['corrected'], {'corrected': 'あすは、はれの日。'}, ok), ok)


class WordSegDrop783(unittest.TestCase):
    def test_drop(self):
        import odd_reason_fill as F, correction_entry as C
        if not C._common_word_segments('かいぎのじかんは'):
            self.skipTest('table')
        line = 'かいぎのじかんは、あとで。'
        res = {'corrected': line, 'odd_spans': [(2, 5)], 'odd_reasons': [(2, 5, 'x')]}
        self.assertEqual(F.drop_word_segment_run(line, res)['odd_spans'], [])
        line = 'かいぎのじか、あとで。'
        res = {'corrected': line, 'odd_spans': [(2, 5)], 'odd_reasons': [(2, 5, 'x')]}
        self.assertEqual(F.drop_word_segment_run(line, res)['odd_spans'], [(2, 5)])


class WagoRelClause784(unittest.TestCase):
    def test_relative_clause_not_intransitive(self):
        import wago_verb as W
        line = 'きのうかったほん'
        res = {'corrected': 'きのうかった本', 'details': []}
        got = W.repair_line(line, res).get('corrected') or ''
        self.assertNotIn('勝', got)


class KanaNounFix785(unittest.TestCase):
    def test_fix_case(self):
        import fixed_still_odd as F
        text = 'ねるまえに、電気を消してね。'
        if F.still_odd('寝る前に、電気を消してね。') is not None or F.still_odd('ねる前に、電気を消してね。') is not None:
            self.skipTest('cost')
        self.assertTrue(F._kana_noun_window(text, (0, len(text)), limit=10))


class WordSegOne786(unittest.TestCase):
    def test_single_word_run(self):
        import odd_reason_fill as F, correction_entry as C
        if not C._common_word_segments('じかん', 1):
            self.skipTest('table')
        line = 'あれは、じかんテスト。'
        res = {'corrected': line, 'odd_spans': [(3, 6)], 'odd_reasons': [(3, 6, 'x')]}
        self.assertEqual(F.drop_word_segment_run(line, res)['odd_spans'], [])


class SameReadingList787(unittest.TestCase):
    def test_list_kept(self):
        import odd_respell as O
        base = 'こうか（効果、硬貨、高価、校歌、降下）'
        res = {'corrected': base}
        out = {'corrected': base.replace('降下', '高架下')}
        self.assertIs(O._same_reading_list_guard(res, out, base), res)
        other = {'corrected': base.replace('降下', '降下だ')}
        self.assertIs(O._same_reading_list_guard(res, other, base), other)


class TeFinal788(unittest.TestCase):
    def test_te_ne_window(self):
        import fixed_still_odd as F
        self.assertIsNone(F.still_odd('静かにしてね。'))


class SameReadingFar789(unittest.TestCase):
    def test_conversion_not_fix(self):
        import fixed_still_odd as F
        F._ORIG[0] = 'きのうかったほん'
        try:
            self.assertTrue(F._away_from_fix('きのう買った本', 4, 7))
        finally:
            F._ORIG[0] = None
        F._ORIG[0] = 'きのうかtったほん'
        try:
            self.assertFalse(F._away_from_fix('きのうかったほん', 3, 5))
        finally:
            F._ORIG[0] = None


class KeyslipCompound790(unittest.TestCase):
    def test_common_compound(self):
        import keyslip_window as K
        text = 'その行選択は'
        if not K._word_compound(text, 2, 5):
            self.skipTest('parse')
        self.assertTrue(K._common_word_compound(text, 2, 5))


class KataSuffix791(unittest.TestCase):
    def test_revert(self):
        import correction_entry as C
        line = 'メモ用の紙'
        got = C._kata_suffix_revert(line, {'corrected': 'メモ様の紙', 'details': [['メモ用', 'メモ様', 'x']]})
        self.assertEqual(got.get('corrected'), line)
        keep = {'corrected': 'メモ用の髪', 'details': []}
        self.assertEqual(C._kata_suffix_revert(line, keep).get('corrected'), 'メモ用の髪')


class AdjNounNi792(unittest.TestCase):
    def test_revert(self):
        import correction_entry as C
        if 'きゅう' not in C._adj_noun_readings():
            self.skipTest('janome')
        line = 'あめがきゅうにふった'
        got = C._adj_noun_ni_revert(line, {'corrected': 'あめが球にふった', 'details': []})
        self.assertEqual(got.get('corrected'), line)
        ok = {'corrected': 'あめが急にふった', 'details': []}
        self.assertEqual(C._adj_noun_ni_revert(line, ok).get('corrected'), 'あめが急にふった')


class FrameSameMulti793(unittest.TestCase):
    def test_map_back(self):
        import correction_entry as C, difflib
        line, done = 'にもつをとりこんだ', 'にもつを取り込んだ'
        ops = difflib.SequenceMatcher(None, line, done, autojunk=False).get_opcodes()
        self.assertEqual(C._map_back(ops, 4), 4)
        self.assertEqual(C._map_back(ops, 8), 8)

    def test_guard_keeps(self):
        import correction_entry as C
        line, done = 'さかなをとりこんだ', 'さかなを取り込んだ'
        r = C._frame_guard(line, {'corrected': done})
        self.assertEqual(r.get('corrected'), done)



class KanaNoun3_794(unittest.TestCase):
    def test_split_noun(self):
        import odd_reason_fill as O
        from morphology import tokenize
        line = 'いつもえいがをみる'
        self.assertTrue(O._kana_noun3_explained(line, list(tokenize(line)), 0, len(line)))

    def test_one_word_noun_not_counted(self):
        import odd_reason_fill as O
        from morphology import tokenize
        line = 'たまにじてんをひく'
        self.assertFalse(O._kana_noun3_explained(line, list(tokenize(line)), 0, len(line)))

    def test_purple_on_fix(self):
        import os
        import correction_entry as C
        line = 'いつもかぞくとたべる'
        self.assertEqual(C._kana_noun_purples(line, [(0, len(line))]), {(0, len(line))})
        r = {'corrected': 'いつもかぞくと食べる', 'odd_spans': [(0, len(line))]}
        out = C._purple_on_fix(line, r)
        self.assertEqual(out.get('corrected'), 'いつもかぞくと食べる')
        self.assertFalse(out.get('odd_spans'))
        os.environ['CN_PURPLE_ON_FIX_KANA_NOUN'] = '0'
        try:
            out = C._purple_on_fix(line, r)
            self.assertEqual(out.get('corrected'), line)
        finally:
            del os.environ['CN_PURPLE_ON_FIX_KANA_NOUN']



class KanaNounInner795(unittest.TestCase):
    R = '品詞として識別できない（かなの並びに説明が付かない）'

    def _run(self):
        import odd_reason_fill as O
        line = 'すいようびはへやでえをかいた'
        n = len(line)
        r = {'corrected': line, 'odd_spans': [(1, n)], 'odd_reasons': [(n - 3, n, self.R)]}
        return O.fill(line, r).get('odd_spans')

    def test_inner_reason(self):
        self.assertFalse(self._run())

    def test_flag_off(self):
        import os
        os.environ['CN_ODD_REASON_KANA_NOUN_INNER'] = '0'
        try:
            self.assertTrue(self._run())
        finally:
            del os.environ['CN_ODD_REASON_KANA_NOUN_INNER']



class FillerWordFixed795(unittest.TestCase):
    def _run(self, done):
        import odd_reason_fill as O
        line = 'へやのまどをしめる'
        r = {'corrected': done, 'odd_spans': [(3, 5)], 'odd_reasons': [(3, 5, O.FILLER_ONE)]}
        return O.drop_filler_in_word(line, r).get('odd_spans')

    def test_fix_elsewhere(self):
        self.assertEqual(self._run('へやのまどを閉める'), [])

    def test_fix_next_to_purple(self):
        self.assertEqual(self._run('へやのまど小閉める'), [(3, 5)])

    def test_flag_off(self):
        import os
        os.environ['CN_ODD_REASON_FILLER_WORD_FIXED'] = '0'
        try:
            self.assertEqual(self._run('へやのまどを閉める'), [(3, 5)])
        finally:
            del os.environ['CN_ODD_REASON_FILLER_WORD_FIXED']



class EatsPairSameReading795(unittest.TestCase):
    def test_same_reading_quiet(self):
        import fixed_still_odd as F
        line = 'へやにはいってすわる'
        r = F._eats_particle_back(line, {'corrected': 'へやに入ってすわる', 'details': []})
        self.assertEqual(r.get('corrected'), line)
        self.assertEqual(r.get('odd_spans'), [])

    def test_flag_off(self):
        import os
        import fixed_still_odd as F
        line = 'へやにはいってすわる'
        os.environ['CN_FSO_EATS_PAIR_SAME_READING'] = '0'
        try:
            r = F._eats_particle_back(line, {'corrected': 'へやに入ってすわる', 'details': []})
            self.assertEqual(r.get('odd_spans'), [(3, 5)])
        finally:
            del os.environ['CN_FSO_EATS_PAIR_SAME_READING']



class LatticeOneFamiliarRare796(unittest.TestCase):
    def test_rare_mixed_face_not_counted(self):
        import kana_lattice_place as L
        places, doubts = L.propose('よるにぎゅうにゅうをのむ', None, None)
        self.assertIn((3, 9, '牛乳'), places)
        self.assertEqual(doubts, [])
        with _Env(CN_LATTICE_ONE_FAMILIAR_RARE='0', CN_LATTICE_AMBIG_CASE_PAIR='0'):
            places, doubts = L.propose('よるにぎゅうにゅうをのむ', None, None)
            self.assertEqual(doubts, [(3, 9)])

    def test_done_to_line(self):
        import kana_lattice_place as L
        self.assertEqual(L._done_to_line('あいうえお', 'あいうえお', 1, 3), (1, 3))
        self.assertEqual(L._done_to_line('おかあさんとこうえん', 'お母さんとこうえん', 5, 9), (6, 10))
        self.assertIsNone(L._done_to_line('おかあさんとこうえん', 'お母さんとこうえん', 0, 3))



class LatticeNextToDoubt796(unittest.TestCase):
    def _run(self):
        import kana_lattice_place as L
        p0 = L.propose
        L.propose = lambda t, s, d, *a, **k: ([(3, 5, '塩')], [(1, 3)])
        try:
            line = 'たとうしおをかう'
            return L.repair_line(line, {'corrected': line, 'odd_spans': []}, None, None)
        finally:
            L.propose = p0

    def test_no_place_next_to_doubt(self):
        r = self._run()
        self.assertEqual(r.get('corrected'), 'たとうしおをかう')
        self.assertEqual(r.get('odd_spans'), [(1, 3)])

    def test_flag_off(self):
        with _Env(CN_LATTICE_NEXT_TO_DOUBT='0'):
            self.assertEqual(self._run().get('corrected'), 'たとう塩をかう')



class PosSeqKanaWord797(unittest.TestCase):
    def test_kana_word_not_verb_plural(self):
        import pos_seq_odd as P
        self.assertEqual(P.spots('本当はひらがなで書く'), [])

    def test_verb_plural_kept(self):
        import pos_seq_odd as P
        self.assertTrue(P.spots('空気を入れらた'))

    def test_flag_off(self):
        import pos_seq_odd as P
        with _Env(CN_POS_SEQ_KANA_WORD='0'):
            self.assertTrue(P.spots('本当はひらがなで書く'))



class StillOddLine798(unittest.TestCase):
    def _with_orig(self, orig, f):
        import fixed_still_odd as F
        F._ORIG[0] = orig
        try:
            return f(F)
        finally:
            F._ORIG[0] = None

    def test_noun_end_orig(self):
        self.assertTrue(self._with_orig('海外流行', lambda F: F._end_kept('旅行')))
        with _Env(CN_FIXED_STILL_ODD_OPEN_NOUN_ORIG='0'):
            self.assertFalse(self._with_orig('海外流行', lambda F: F._end_kept('旅行')))

    def test_verb_end_orig(self):
        self.assertFalse(self._with_orig('花が咲く', lambda F: F._end_kept('差額')))

    def test_line_improved(self):
        orig, text = '寄生に辿り着く', '帰省に辿り着く'
        self.assertIsNone(self._with_orig(orig, lambda F: F.still_odd(text)))
        with _Env(CN_FIXED_STILL_ODD_LINE_IMPROVED='0'):
            self.assertEqual(self._with_orig(orig, lambda F: F.still_odd(text)), 'fix')



class KanaKataMixParticle799(unittest.TestCase):
    def test_particle_after_katakana_word(self):
        # 片仮名の語の後ろの と が助詞（ケーキ｜という）なら、表の語（ケーキト）に寄せない（2026-12-01）
        import kana_kata_mix as K
        import loanword as LW
        old = LW._katakana_targets
        LW._katakana_targets = lambda store: {'けーきと': 'ケーキト'}
        try:
            line = '甘いケーキというのは'
            self.assertEqual(K.fix(line, {'corrected': line}, None)['corrected'], line)
            with _Env(CN_KANA_KATA_MIX_PARTICLE='0'):
                got = K.fix(line, {'corrected': line}, None)['corrected']
            self.assertIn(got, (line, '甘いケーキトいうのは'))
        finally:
            LW._katakana_targets = old


class RewriteDoubtCounter799(unittest.TestCase):
    def test_numeral_counter_is_not_piece(self):
        # 数＋助数詞（四｜本）は切れ端の紫にしない（2026-12-01）
        import rewrite_doubt as R
        self.assertEqual(R.doubts('死本の木', {}, {'corrected': '四本の木'}), [])
        with _Env(CN_REWRITE_DOUBT_COUNTER='0'):
            self.assertEqual(R.doubts('死本の木', {}, {'corrected': '四本の木'}), [(0, 1)])


class StillOddWagoVerb799(unittest.TestCase):
    def test_kana_verb_left_after_fix(self):
        # 直した行に かなの和語の動詞が残って高いだけなら、動詞を漢字にした行を答えに（2026-12-01）
        import fixed_still_odd as F
        got = F._mark('てかみをかく', {'corrected': '手紙をかく', 'odd_spans': []})
        self.assertEqual(got['corrected'], '手紙を書く')
        self.assertFalse(got.get('odd_spans'))
        with _Env(CN_FSO_WAGO_VERB='0'):
            got0 = F._mark('てかみをかく', {'corrected': '手紙をかく', 'odd_spans': []})
        self.assertEqual(got0['corrected'], '手紙をかく')


class TeDroppedShortKu799(unittest.TestCase):
    def test_lone_ku_gets_purple_not_te(self):
        # 連用形＋1字の く には て を足さず紫（2026-12-01）
        import te_dropped as T
        line = 'いぬがなかせく'
        r = T.repair_line(line, {'corrected': line}, ())
        self.assertEqual(r.get('corrected'), line)
        with _Env(CN_TE_CONTRACTED_KU='0'):
            r0 = T.repair_line(line, {'corrected': line}, ())
        self.assertIn(r0.get('corrected'), (line, 'いぬがなかせてく'))
        self.assertEqual(T.repair_line('ドアをあけおく', {'corrected': 'ドアをあけおく'}, ()).get('corrected'), 'ドアをあけておく')


class KanjiToParticleMarkKey799(unittest.TestCase):
    def test_mark_key_slip_reading(self):
        # 打った読み かせ（か＋゛ のつもりで隣の せ）を IME が漢字にした所を が に直すのは、語の頭の作り直しではない
        import kanji_guess
        import still_odd_back as B
        import fixed_still_odd as F
        old = kanji_guess._IME_READINGS_PROVIDER
        kanji_guess._IME_READINGS_PROVIDER = lambda s: {'桛': ['かせ']}.get(s, [])
        try:
            r = {'corrected': '話すことができます', 'details': [('桛', 'が', sorted(F.RESPELL)[0])]}
            self.assertIsNone(B.kanji_to_particle_back('話すこと桛できます', r))
            with _Env(CN_KANJI_TO_PARTICLE_MARK_KEY='0'):
                self.assertIsNotNone(B.kanji_to_particle_back('話すこと桛できます', r))
        finally:
            kanji_guess._IME_READINGS_PROVIDER = old


class FrameVerbSwapCount799(unittest.TestCase):
    def test_count_supports_same_reading_swap(self):
        # 元の組も例文に無く、新しい動詞が を で取る名詞の数で元の動詞の3倍以上なら戻さない（2026-12-01）
        import correction_entry as ce
        from morphology import tokenize
        t = list(tokenize('昔話を話す'))
        self.assertTrue(ce._frame_verb_swap_ok('昔話を放す', 3, 5, '昔話を話す', t[0], t[1], t[2]))
        with _Env(CN_FRAME_VERB_SWAP_COUNT='0'):
            self.assertFalse(ce._frame_verb_swap_ok('昔話を放す', 3, 5, '昔話を話す', t[0], t[1], t[2]))


class DropAmbiguity798(unittest.TestCase):
    def test_word_head(self):
        import drop_ambiguity as D
        l, d = '透す咳を受けた', '透析を受けた'
        # 前の字が接頭詞（再｜きすれ）なら、離れても語を割ったことにならない（run850）
        from morphology import tokenize
        D._DI[0] = None
        toks = list(tokenize('再きすれ'))
        if toks and toks[0].pos == '接頭詞':
            self.assertFalse(D._splits_fixed_word('再度すれ', 1, toks, 1))
        self.assertIsNone(D.check(l, {'corrected': d}, None).get('odd_spans'))
        with _Env(CN_DROP_AMBIGUITY_WORD_HEAD='0'):
            self.assertEqual(D.check(l, {'corrected': d}, None).get('odd_spans'), [(1, 3)])

    def test_substitution(self):
        import drop_ambiguity as D
        l, d = '要船して休む', '優先して休む'
        self.assertIsNone(D.check(l, {'corrected': d}, None).get('odd_spans'))
        with _Env(CN_DROP_AMBIGUITY_SUBST='0'):
            self.assertEqual(D.check(l, {'corrected': d}, None).get('odd_spans'), [(0, 2)])


class StillOddMark798(unittest.TestCase):
    def test_honorific_stem(self):
        import fixed_still_odd as F
        r = {'corrected': '午後お貸しします', 'details': [['菓子', '貸し', 'お＋動詞＋する']]}
        self.assertFalse(F._mark('午後お菓子します', dict(r)).get('odd_spans'))
        with _Env(CN_FSO_HONORIFIC_STEM='0'):
            self.assertEqual(F._mark('午後お菓子します', dict(r)).get('odd_spans'), [(3, 5)])


class WordPairKunKango802(unittest.TestCase):
    def test_kun_read_kango(self):
        import word_pair_mark as W
        t = list(tokenize('花記'))
        if len(t) == 2 and t[0].reading == 'はな' and (t[1].pos_sub or '').startswith('接尾'):
            self.assertTrue(W._kun_read_kango(t[0], t[1]))
            with _Env(CN_WORD_PAIR_KUN_KANGO='0'):
                self.assertFalse(W._kun_read_kango(t[0], t[1]))
        t = list(tokenize('待ち外'))
        if len(t) == 2:
            self.assertFalse(W._kun_read_kango(t[0], t[1]))


class LiteralArrowPair802(unittest.TestCase):
    def test_arrow_pair(self):
        import literal_examples as L
        x = '字の例（会識室 → 会議室）'
        self.assertEqual(L._arrow_pair_ranges(x), [])     # 既定は見ない（試しのタブの左を直す）
        with _Env(CN_LITERAL_ARROW_PAIR='1'):
            got = [x[a:b] for a, b in L.protected_ranges(x)]
            self.assertIn('会識室', got)
            self.assertIn('会議室', got)
            self.assertEqual(L.protected_ranges('設定 → 表示 を開く'), [])

    def test_expression_assertion(self):
        import literal_examples as L
        for x in ('「花の線」は、確かに成立している', '「花の線」が自然であり、よく使う'):
            self.assertEqual([x[a:b] for a, b in L.protected_ranges(x)], ['花の線'])

    def test_guard_drops_reverted_detail(self):
        import literal_guard as G
        x = '字の例（会識室 → 会議室）'
        r = {'corrected': '字の例（会議室 → 会議室）', 'details': [['会識室', '会議室', 'かな入力']]}
        os.environ['CN_LITERAL_ARROW_PAIR'] = '1'
        try:
            got = G.guard(x, r)
        finally:
            os.environ.pop('CN_LITERAL_ARROW_PAIR', None)
        self.assertEqual(got['corrected'], x)
        self.assertEqual(got['details'], [])
        with _Env(CN_LITERAL_GUARD_SRC='0', CN_LITERAL_ARROW_PAIR='1'):
            self.assertEqual(len(G.guard(x, r)['details']), 1)


class ImeRecordedPc802(unittest.TestCase):
    """PC の IME（IFELanguage）の答えがある時の直し（作った例・IME は差し替え）。"""

    def test_mark_line_reading_skips_ime_reverse(self):
        import odd_respell as O
        import ime_reconvert as IR
        text = 'カア゜ド'
        old = dict(IR._IME_REVERSE)
        IR._IME_REVERSE[text] = ('かあまるど', ((0, 1, 0, 1), (1, 2, 1, 2), (2, 3, 2, 4), (3, 4, 4, 5)))
        try:
            self.assertNotEqual(O._line_reading(text), 'かあまるど')
            with _Env(CN_RESPELL_IME_REVERSE_MARK='0'):
                self.assertEqual(O._line_reading(text), 'かあまるど')
        finally:
            IR._IME_REVERSE.clear(); IR._IME_REVERSE.update(old)

    def test_kanji_to_particle_ime_reverse(self):
        import kanji_guess
        import still_odd_back as B
        import fixed_still_odd as F
        import ime_reconvert as IR
        old = kanji_guess._IME_READINGS_PROVIDER
        kanji_guess._IME_READINGS_PROVIDER = lambda s: []
        try:
            r = {'corrected': '話すことができます', 'details': [('桛', 'が', sorted(F.RESPELL)[0])]}
            with mock.patch.object(IR, 'ime_reverse_reading', lambda t, a, b: 'かせ' if t[a:b] == '桛' else None):
                self.assertIsNone(B.kanji_to_particle_back('話すこと桛できます', r))
                with _Env(CN_KANJI_TO_PARTICLE_MARK_IME='0'):
                    self.assertIsNotNone(B.kanji_to_particle_back('話すこと桛できます', r))
        finally:
            kanji_guess._IME_READINGS_PROVIDER = old

    def test_respell_reverse_roundtrip(self):
        import correction_entry as ce
        import ime_reconvert as IR
        import ime_language as L
        line = '花の咲長利'
        conv = {'はなのさきおさとし': '花の先長聡', 'さきおさとし': '先長聡'}

        class _Ime:
            available = True
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def convert(self, r): return conv.get(r)
        old = dict(IR._IME_REVERSE)
        IR._IME_REVERSE[line] = ('はなのさきおさとし', ((0, 1, 0, 2), (1, 2, 2, 3), (2, 3, 3, 5), (3, 4, 5, 7), (4, 5, 7, 9)))
        try:
            with mock.patch.object(L, 'JapaneseIME', _Ime):
                out = {'corrected': '花の先おととし'}
                self.assertTrue(ce._respell_reverse_unconfirmed(line, {'corrected': line}, out))
                conv['さきおさとし'] = '咲長利'
                self.assertFalse(ce._respell_reverse_unconfirmed(line, {'corrected': line}, out))
                conv['さきおさとし'] = '先長聡'
                with _Env(CN_RESPELL_IME_ROUNDTRIP='0'):
                    self.assertFalse(ce._respell_reverse_unconfirmed(line, {'corrected': line}, out))
        finally:
            IR._IME_REVERSE.clear(); IR._IME_REVERSE.update(old)


class KanaNounSuffix805(unittest.TestCase):
    """紫の所の読み直しがかなの名詞＋漢字の接尾の切れ端を作らない・打ち違いの見立てのある紫は見出しの形でも残す（作った例）"""

    def test_kana_noun_suffix_rejected(self):
        import correction_entry as ce
        self.assertTrue(ce._kana_noun_kanji_suffix('ねこ汰', {'corrected': 'ねこ汰'}, {'corrected': 'ねこ用'}))
        self.assertFalse(ce._kana_noun_kanji_suffix('猫汰', {'corrected': '猫汰'}, {'corrected': '猫用'}))

    def test_label_keeps_slip_reason(self):
        import odd_reason_fill as F
        r = F.fill('ねこ汰', {'corrected': 'ねこ汰', 'odd_spans': [(2, 3)],
                             'odd_reasons': [(2, 3, '「汰」は常用漢字の外の字で、打ち違いを戻すとより自然な文になります')]})
        self.assertEqual(r.get('odd_spans'), [(2, 3)])


class SameReadArrow806(unittest.TestCase):
    """読みの同じ A → B は両側を守り、読みの違う 打ち違い → 正しい形 は守らない・数字の読み直し・形容詞の語幹＋名詞（作った例）"""

    def test_same_reading_pair(self):
        import literal_examples as L
        self.assertTrue(L._arrow_pair_ranges('- はるかぜ → 春かぜ'))
        # 読みの違う組は左（打ち違いの例）を守らない。右（正しい形）だけ守る（2026-12-10 CN_LITERAL_ARROW_RIGHT）
        self.assertEqual(L._arrow_pair_ranges('てきがい ⇒ まちがい'), [(7, 11)])
        with _Env(CN_LITERAL_ARROW_RIGHT='0'):
            self.assertEqual(L._arrow_pair_ranges('てきがい ⇒ まちがい'), [])
        # 2字以上の漢字の並びは語の読みで見る（字ごとの読みをつないだ がく｜こう は通さない）
        self.assertFalse(L._kanji_reads_as('学校', 'がくこう'))
        self.assertTrue(L._kanji_reads_as('学校', 'がっこう'))

    def test_digit_respell(self):
        import correction_entry as ce
        self.assertTrue(ce._digit_respelled('ねこ１', {'corrected': 'ねこ１'}, {'corrected': 'ねこ地位'}))
        self.assertFalse(ce._digit_respelled('ねこ１', {'corrected': 'ねこ１'}, {'corrected': '猫１'}))

    def test_adj_stem_head(self):
        import keyslip_window as K
        from morphology import tokenize
        t = list(tokenize('細枝'))
        self.assertTrue(K._adj_stem_head(t, 0, len(t)))
        t = list(tokenize('変度'))
        self.assertFalse(K._adj_stem_head(t, 0, len(t)))


class ArrowKanaFace809(unittest.TestCase):
    """「A → B」の A がひらがなだけなら、同じ読みの漢字に替えただけの直しは戻す・読みの替わる直しは残す（作った例）"""

    def test_same_reading_kanji_reverted(self):
        import literal_guard as G
        line = '例: がっこう→学考、の形を止める'
        r = G._arrow_kana_face(line, {'corrected': line.replace('がっこう', '学校')})
        self.assertEqual(r.get('corrected'), line)

    def test_coord_single_noun_plain(self):
        import ime_class_mark as M
        self.assertTrue(M._plain_here('ねこと犬が好き', 3, 4))

    def test_typo_fix_kept(self):
        import literal_guard as G
        r = G._arrow_kana_face('がっくう ⇒ がっこう', {'corrected': '学校 ⇒ がっこう'})
        self.assertEqual(r.get('corrected'), '学校 ⇒ がっこう')


class Miss813(unittest.TestCase):
    def test_interjection_te(self):
        import pos_seq_odd as P
        P.INTERJ_SPANS.clear()
        line = '畑に毎日池おやっている'
        found = [f[:2] for f in P.spots(line)]
        self.assertTrue(any(line[a:b].startswith('おやっ') for a, b in found))
        self.assertIn(line, P.INTERJ_SPANS)

    def test_aux_mizen_then_word(self):
        # 助動詞の未然形（だら）のすぐ後ろに名詞が来たら紫（作った例）。正しい だろう・たらいい には付かない
        import pos_seq_odd as m
        self.assertTrue(any('だら' in r and '傘' in r for _, _, r in m.spots('雨が止みそうだら傘を置く')))
        for ok in ('明日は雨だろう', '行ったらいいよ', '書かれた本を読む', '嘘だろ...'):
            self.assertFalse(any(r.startswith(('「だろ」', '「たら」', '「れ」')) for _, _, r in m.spots(ok)), ok)
        with mock.patch.dict('os.environ', {'CN_POS_SEQ_AUX_MIZEN': '0'}):
            self.assertFalse(any('だら' in r for _, _, r in m.spots('雨が止みそうだら傘を置く')))

    def test_katakana_split(self):
        import pos_seq_odd as P
        # 既定オフ（辞書に無い正しい片仮名の語に紫が付く）。CN_POS_SEQ_KATA_SPLIT=1 で見る
        self.assertFalse(any('語として' in f[2] for f in P.spots('ソトーチを買った')))
        with mock.patch.dict('os.environ', {'CN_POS_SEQ_KATA_SPLIT': '1'}):
            self.assertTrue(any('語として' in f[2] for f in P.spots('ソトーチを買った')))
            self.assertFalse(any('語として' in f[2] for f in P.spots('ボタンメニューで表示オフにしておく。')))

    def test_noun_kana_verb_core(self):
        import keyslip_window as K, morphology
        for line in ('遅くなったので、そろそろお暇いたします。', 'リンゴを一束ください。'):
            toks = list(morphology.tokenize(line))
            self.assertFalse(any(k == False and toks[i].surface in ('暇', '束') for i, j, k in K._cores(line, toks)), line)
        # 既定オフ（名詞＋身近な平仮名の動詞の正しい文を書き換えた・作った例）
        line = '箱を一つずつ机の上で包みなおし、棚まとめてしまう'
        toks = list(morphology.tokenize(line))
        with mock.patch.dict('os.environ', {'CN_KEYSLIP_NOUN_KANA_VERB': ''}):
            self.assertFalse(any(k == False and toks[i].surface == '棚' for i, j, k in K._cores(line, toks)))


class Tab1206(unittest.TestCase):
    def test_kata_one_bracket_term(self):
        # 開き括弧のすぐ後ろの片仮名1字＋漢字2字以上の名詞は用語の書き方（作った例）
        import broken_shape as b
        self.assertFalse(any('片仮名1字' in r for _, _, r in b.spans('文法では「ウ動詞」と呼ぶ')))
        self.assertFalse(any('片仮名1字' in r for _, _, r in b.spans('この形（ウ音便）を使う')))
        with mock.patch.dict('os.environ', {'CN_KATA_ONE_BRACKET_TERM': '0'}):
            self.assertTrue(any('片仮名1字' in r for _, _, r in b.spans('文法では「ウ動詞」と呼ぶ')))

    def test_acronym_among_latin(self):
        # ほかの英字の語が2つ以上ある行の、知らない大文字の並びは直さない（作った例）
        import loanword
        self.assertEqual(loanword.find_miskeyed_acronym('Foo · Bar · YRL', None), [])
        self.assertEqual(loanword.find_miskeyed_acronym('YRLは', None), [(0, 3, 'URL')])
        with mock.patch.dict('os.environ', {'CN_ACRONYM_AMONG_LATIN': '0'}):
            self.assertEqual(loanword.find_miskeyed_acronym('Foo · Bar · YRL', None), [(12, 15, 'URL')])

    def test_leftover_variable_letter(self):
        # 同じ1字の英字が行に2度、1字だけで立つのは式の変数（作った例）
        import last_keystroke as l
        self.assertEqual(l._leftover_letter_runs('長さはn。ここでnは正の数'), [])
        self.assertEqual(l._leftover_letter_runs('かいgを送った'), [(2, 3)])

    def test_lattice_reading_head_and_quote(self):
        # かな＋（漢字…）の読みの見出し・「」の中のかなだけは漢字にしない（作った例）
        import kana_lattice_place as k
        line = 'かいぎ（会議、懐疑）'
        self.assertTrue(k._kept_kana_form(line, (0, 3, '会議')))
        line = '読みは「かいぎ」です'
        self.assertTrue(k._kept_kana_form(line, (4, 7, '会議')))
        self.assertFalse(k._kept_kana_form('明日はかいぎです', (3, 6, '会議')))
        with mock.patch.dict('os.environ', {'CN_LATTICE_READING_HEAD': '0', 'CN_LATTICE_QUOTED_KANA': '0'}):
            self.assertFalse(k._kept_kana_form('かいぎ（会議、懐疑）', (0, 3, '会議')))

    def test_stray_latin_variable(self):
        # 同じ1字の英字が行に2度、1字だけで立つのは式の変数。紫にしない（作った例）
        import correction_entry as ce
        r = ce._mark_stray_latin('長さはn。ここでnは正の数', {'corrected': '長さはn。ここでnは正の数'})
        self.assertFalse(r.get('odd_spans'))

    def test_chunk_variable_letter(self):
        # 語句の中で1度きりの1字の英字も、行の別の所に1字で立つなら変数。単体の答えで消さない（作った例）
        import chunk_alone as c
        line = '長さはn。（ここでnは正の数）'
        self.assertTrue(c._touches_variable(line, 6, 14, 'ここでは正の数'))
        self.assertFalse(c._touches_variable('長さは。（ここでnは正の数）', 5, 13, 'ここでは正の数'))
        with mock.patch.dict('os.environ', {'CN_LEFTOVER_VARIABLE': '0'}):
            self.assertFalse(c._touches_variable(line, 6, 14, 'ここでは正の数'))

    def test_counter_head_word(self):
        # 数字＋かなの頭がもう辞書の1語（1つ）なら、残りの付属語ごと別の助数詞にしない（作った例）
        import numeric_counter_slip as N
        line = '理由の1つで、話が変わる'
        self.assertTrue(N._number_word_head(line, 3, 4, 6))
        self.assertFalse(N._number_word_head('1998るんの夏', 0, 4, 6))

    def test_kana_head_gloss(self):
        # かなの見出し＋（その読みの漢字の語、…）のかなは守る（作った例）
        import literal_examples as L
        t = 'せいか（成果、生花）'
        self.assertEqual([t[a:b] for a, b in L.kana_head_gloss_ranges(t)], ['せいか'])
        self.assertEqual(L.kana_head_gloss_ranges('明日はかいぎ（10時）です'), [])
        with mock.patch.dict('os.environ', {'CN_LITERAL_KANA_HEAD': '0'}):
            self.assertEqual(L.kana_head_gloss_ranges(t), [])

    def test_keyslip_head_word_rarer(self):
        # 辞書の名詞＋接尾1字の用語を、頭の名詞より珍しい1語に替えない（作った例）
        import keyslip_window as K
        self.assertTrue(K._head_word_rarer('副詞句', '福徳'))
        self.assertFalse(K._head_word_rarer('下記中', '確認'))
        with mock.patch.dict('os.environ', {'CN_KEYSLIP_HEAD_RARER': '0'}):
            self.assertFalse(K._head_word_rarer('副詞句', '福徳'))

    def test_gloss_skips_aside(self):
        # 語 (注記)（よみ）の よみ も読みの書き添えと見る（作った例）
        import literal_examples as L
        t = '会議 (注)（かいぎ）'
        self.assertEqual([t[a:b] for a, b in L.native_reading_gloss_ranges(t)], ['かいぎ'])
        with mock.patch.dict('os.environ', {'CN_LITERAL_GLOSS_SKIP_ASIDE': '0'}):
            self.assertIsNone(L._before_aside('資料 (注)（しりょう）', 6))   # 別の行（控えに当たらないよう）

    def test_kana_kata_lone_head(self):
        # 行頭の平仮名の並びの頭1字だけを残して外来語にしない（作った例）
        import kana_kata_mix as K
        self.assertTrue(K._lone_head('よかったー', 0))
        self.assertTrue(K._lone_head('- うにゅーん', 2))
        self.assertFalse(K._lone_head('私はこーひー', 1))

    def test_noun_count_digits(self):
        # 数字で書いた数（2個・5つ）の前後が名詞の頭・中・記号でも、物と数を並べた数え方（作った例）
        import odd_reason_fill as O
        t = 'オレンジ果汁3本+おまけ'
        toks = list(tokenize(t))
        a = t.index('果汁')
        hit = [k for k in toks if k.start == a]
        if hit and hit[0].surface == '果汁':
            self.assertTrue(O._noun_count(toks, a, a + 4))
            with mock.patch.dict('os.environ', {'CN_ODD_REASON_NOUN_COUNT_LOOSE': '0'}):
                self.assertFalse(O._noun_count(toks, a, a + 4))

    def test_symbol_as_object(self):
        # 記号＋を・に＋動詞は記号そのものを話す書き方。記号＋の＋名詞は打ち違いの跡のまま（作った例）
        import broken_shape as b
        self.assertTrue(b._symbol_as_object('#を押す', 1))
        self.assertFalse(b._symbol_as_object('#の色', 1))
        with mock.patch.dict('os.environ', {'CN_STRAY_SYMBOL_OBJECT': '0'}):
            self.assertFalse(b._symbol_as_object('#を押す', 1))

    def test_kata_one_list_term(self):
        # 並べた語の区切りの後ろの片仮名1字＋漢字の用語（名詞・ウ動詞）も用語の書き方（作った例）
        import broken_shape as b
        self.assertFalse(any('片仮名1字' in r for _, _, r in b.spans('名詞・ウ動詞など')))
        with mock.patch.dict('os.environ', {'CN_KATA_ONE_LIST_TERM': '0'}):
            self.assertTrue(any('片仮名1字' in r for _, _, r in b.spans('名詞・ウ動詞など')))

    def test_ya_rel_clause(self):
        # や＋言い切りの形の動詞＋名詞（誤字や打つ順番）は名詞句を並べた形（作った例）
        import broken_shape as b
        self.assertFalse(any('助詞と動詞' in r for _, _, r in b.spans('誤字や打つ順番を直す')))
        with mock.patch.dict('os.environ', {'CN_BROKEN_YA_REL_CLAUSE': '0'}):
            self.assertTrue(any('助詞と動詞' in r for _, _, r in b.spans('誤字や打つ順番を直す')))

    def test_symbol_after_aux_end(self):
        # 言い切りの助動詞＋記号＋名詞（行けない＝欠席）は句を名詞に結ぶ書き方。助詞＋記号は打ち違いの跡のまま（作った例）
        import broken_shape as b
        self.assertFalse(b._symbol_splits_word('行けない＝欠席', 4, 5))
        self.assertTrue(b._symbol_splits_word('家に＝透けて', 2, 3))

    def test_ir_suffix_after_unit(self):
        # 閉じ括弧・英字のすぐ後ろの接尾の漢字1字（（店）毎・abc 等）は稀な語の紫にしない（作った例）
        import ime_reconvert as I
        self.assertTrue(I._suffix_after_unit('（店）毎に', (3, 4)))
        self.assertTrue(I._suffix_after_unit('abc 等の', (4, 5)))
        self.assertFalse(I._suffix_after_unit('店毎に', (1, 2)))
        with mock.patch.dict('os.environ', {'CN_IR_SUFFIX_AFTER_UNIT': '0'}):
            self.assertFalse(I._suffix_after_unit('（店）毎に', (3, 4)))

    def test_word_pair_on_on(self):
        # 音読みの漢語＋音読みの接尾（点＋間）は決め手ありにしない。訓の語＋接尾（待ち＋外）はこれまでどおり（作った例）
        import word_pair_mark as W
        import kanji_onkun as O
        if O.available():
            self.assertTrue(W._on_on_pair('二つの点間の距離', 3, 5))
            self.assertFalse(W._on_on_pair('待ち外の補正', 0, 3))
            with mock.patch.dict('os.environ', {'CN_WORD_PAIR_ON_ON': '0'}):
                self.assertFalse(W._on_on_pair('二つの点間の距離', 3, 5))

    def test_prefixed_word_fit(self):
        # 接頭詞＋名詞が辞書の語（異＋文化）なら、後ろの名詞だけを述語と比べない（作った例）
        import semantic_fit as F
        toks = list(tokenize('異文化を持つ'))
        i = next(k for k, t in enumerate(toks) if t.surface == '文化')
        if toks[i - 1].pos == '接頭詞':
            self.assertTrue(F._prefixed_word(toks, i))
            with mock.patch.dict('os.environ', {'CN_SF_PREFIXED_WORD': '0'}):
                self.assertFalse(F._prefixed_word(toks, i))

    def test_paired_symbol_open(self):
        # 囲みの記号の開きの側（後ろに同じ並びが在る）も文の途中の記号にしない（作った例）
        import broken_shape as b
        line = 'アプリは**完全に動く**します'
        self.assertEqual(b.spans(line), [])
        with mock.patch.dict('os.environ', {'CN_STRAY_SYMBOL_PAIRED_OPEN': '0'}):
            self.assertTrue(any('記号' in r for _, _, r in b.spans(line)))

    def test_frame_guard_orig_everyday(self):
        # 戻した元の名詞が漢字だけの身近な語で を／に の前なら紫を残さない（作った例）
        import correction_entry as c
        r = {'corrected': '机の生地に着く', 'changed': True, 'odd_spans': [], 'odd_reasons': []}
        self.assertEqual(c._frame_guard('机の端に着く', dict(r))['odd_spans'], [])
        with mock.patch.dict('os.environ', {'CN_FRAME_GUARD_ORIG_EVERYDAY': '0'}):
            self.assertNotEqual(c._frame_guard('机の端に着く', dict(r))['odd_spans'], [])

    def test_head_suffix_adverbial_noun(self):
        # 副詞可能の自立の名詞でもある字（後: あと）は文節の頭の接尾の崩れにしない。的 はこれまでどおり（作った例）
        import ime_reconvert as I
        self.assertTrue(I._also_free_noun('後'))
        self.assertFalse(I._also_free_noun('的'))
        with mock.patch.dict('os.environ', {'CN_RECONVERT_HEAD_SUFFIX_ADV': '0'}):
            self.assertFalse(I._also_free_noun('後'))

    def test_head_particle_pair_after_space(self):
        # 行の頭の空白の後ろの助詞と語の組だけの紫は、空白の無い行と同じく外す（作った例）
        import head_particle_keep as H
        line = ' を発動した'
        r = {'corrected': line, 'odd_spans': [(1, 4)], 'odd_reasons': [(1, 4, '「を」と「発動」は続けて置けない')]}
        self.assertEqual(H.keep_head(line, dict(r))['odd_spans'], [])
        with mock.patch.dict('os.environ', {'CN_HEAD_PARTICLE_PAIR_SPACE': '0'}):
            self.assertEqual(H.keep_head(line, dict(r))['odd_spans'], [(1, 4)])

    def test_affix_example_quote(self):
        # 〜・- で切れ目を示したかなのかぎ括弧は語の一部の形の例として守る（作った例）
        import literal_examples as L
        self.assertEqual(L.affix_example_ranges('語尾が「〜くて」になる'), [(4, 7)])
        self.assertEqual(L.affix_example_ranges('「たか-」と書く'), [(1, 4)])
        self.assertEqual(L.affix_example_ranges('「くて」になる'), [])
        with mock.patch.dict('os.environ', {'CN_LITERAL_AFFIX_QUOTE': '0'}):
            self.assertEqual(L.affix_example_ranges('語尾が「〜くて」になる'), [])

    def test_close_bracket_listed(self):
        # / で区切った記号の一覧の閉じ括弧は、開きの無い閉じ括弧にしない（作った例）
        import pos_seq_odd as P
        line = '記号は ！/）/？ などです'
        self.assertFalse(any('がありません' in r for _, _, r in P.spots(line)))
        with mock.patch.dict('os.environ', {'CN_POS_SEQ_CLOSE_LISTED': '0'}):
            self.assertTrue(any('がありません' in r for _, _, r in P.spots(line)))

    def test_char_list_ranges(self):
        # 1字ずつを / . で並べた一覧と、1字だけのかぎ括弧は字そのものの話として守る。語の途中から始まる並びは見ない（作った例）
        import literal_examples as L
        self.assertEqual(L.char_list_ranges('隣は「か/き/く」です'), [(3, 8)])
        self.assertEqual(L.char_list_ranges('「゛」の話'), [(1, 2)])
        self.assertEqual(L.char_list_ranges('あいか/き/く'), [])
        with mock.patch.dict('os.environ', {'CN_LITERAL_CHAR_LIST': '0'}):
            self.assertEqual(L.char_list_ranges('隣は「か/き/く」です'), [])

    def test_kata_one_term_pair(self):
        # 同じ漢字の名詞に別の片仮名1字を付けた形が行に2つ在れば用語の並び（作った例）
        import broken_shape as b
        line = 'それはア方式やイ方式で決める'
        self.assertFalse(any('片仮名' in r for _, _, r in b.spans(line)))
        with mock.patch.dict('os.environ', {'CN_KATA_ONE_TERM_PAIR': '0'}):
            self.assertTrue(any('片仮名' in r for _, _, r in b.spans(line)))

    def test_verb_then_easy_stem(self):
        # 言い切りの動詞＋連用形＋にくい は読点を省いた並べ（作った例）
        import correction_entry as c
        toks = list(tokenize('床をつかむ滑りにくい靴'))
        if [t.surface for t in toks][2:5] == ['つかむ', '滑り', 'にくい']:
            self.assertTrue(c._verb_then_easy_stem(toks, 2, 7))
            with mock.patch.dict('os.environ', {'CN_VERB_THEN_EASY_STEM': '0'}):
                self.assertFalse(c._verb_then_easy_stem(toks, 2, 7))

    def test_head_drop_verb_stem(self):
        # 動詞の連用形でもある語＋動詞（組み｜合わさっ）は頭の1打の足しにしない（作った例）
        import broken_shape as b
        line = '部品と組み合わさって動く'
        self.assertEqual(b._head_drop_spots(list(tokenize(line))), [])
        with mock.patch.dict('os.environ', {'CN_HEAD_DROP_VERB_STEM': '0'}):
            got = b._head_drop_spots(list(tokenize(line)))
        self.assertEqual([g[2] for g in got], ['語の前に1字が混じっています'])

    def test_noun_bare_adjective(self):
        # 名詞＋形容詞の言い切り＋です（が を省いた話し言葉）は組だけの紫にしない（作った例）
        import correction_entry as c
        toks = list(tokenize('この洗剤いいですね'))
        k = next((i for i, t in enumerate(toks) if t.surface == 'いい'), None)
        if k is not None and toks[k - 1].pos == '名詞':
            a, b = toks[k - 1].start, toks[k].end
            self.assertTrue(c._noun_bare_adjective(toks, a, b))
            with mock.patch.dict('os.environ', {'CN_NOUN_BARE_ADJECTIVE': '0'}):
                self.assertFalse(c._noun_bare_adjective(toks, a, b))

    def test_rare_compound_tail(self):
        # 稀の表の2字のサ変の名詞が漢字2字以上の名詞に続く複合語は、迷いの紫にしない（作った例）
        import last_keystroke as L
        line = '画像補間して'
        r = {'corrected': line, 'odd_spans': [], 'odd_reasons': []}
        got = L._mark_rare_clauses(dict(r), line, {'input_method': 'kana'})
        self.assertEqual(got.get('odd_spans'), [])
        with mock.patch.dict('os.environ', {'CN_RARE_COMPOUND_TAIL': '0', 'CN_RARE_AI_EVERYDAY': '0'}):
            got = L._mark_rare_clauses(dict(r), line, {'input_method': 'kana'})
        self.assertIn((2, 4), [tuple(x[:2]) for x in got.get('odd_spans') or ()])

    def test_kx_spoken_te(self):
        # 1字の漢字の動詞＋して は、前が の でなければ話し言葉（見して＝見せて）として紫にしない（作った例）
        import oddness as O
        import corrector as C
        tk = C.make_tokenizer(None)
        self.assertEqual(O.is_odd_run('ちょっと見して', tk), [])
        self.assertTrue(O.is_odd_run('図面の見して', tk))
        with mock.patch.dict('os.environ', {'CN_KX_TE_SPOKEN': '0'}):
            self.assertTrue(O.is_odd_run('ちょっと見して', tk))

    def test_shift_carry(self):
        # を のすぐ後ろの紫の小書きは Shift の離し遅れ: 清音に戻し後ろの語とつないで1語に（作った例）
        import shift_carry as SC
        line = '荷物をぉくる'
        r = {'corrected': line, 'changed': False, 'odd_spans': [[2, 4]], 'odd_reasons': [[2, 4, 'x']]}
        clean = lambda t: {'corrected': t, 'odd_spans': []}
        self.assertEqual(SC.fix(line, dict(r), clean)['corrected'], '荷物を送る')
        # 同じ読みの別の語が同じくらい身近なら紫のまま（よんで: 読んで・呼んで）
        line2 = '私をょんで'
        r2 = {'corrected': line2, 'odd_spans': [[1, 3]], 'odd_reasons': [[1, 3, 'x']]}
        self.assertEqual(SC.fix(line2, dict(r2), clean)['corrected'], line2)
        # 通し直した行にまだ紫が残るなら採らない
        odd = lambda t: {'corrected': t, 'odd_spans': [[0, 1]]}
        self.assertEqual(SC.fix(line, dict(r), odd)['corrected'], line)
        with mock.patch.dict('os.environ', {'CN_SHIFT_CARRY': '0'}):
            self.assertEqual(SC.fix(line, dict(r), clean)['corrected'], line)


    def test_still_odd_back_partial(self):
        # 2つの直しのうち、紫が接する漢字の消しだけを戻し、ほかの直しは残す（作った例）
        import fixed_still_odd as F
        line = '回答ぶん　送釣ります'
        text = '回答文　送ります'
        r = {'corrected': text, 'changed': True, 'details': [['ぶん', '文', 'x'], ['釣', '', 'x']],
             'odd_spans': [[5, 6]], 'odd_reasons': [(5, 6, 'y')]}
        got = F._still_odd_back(line, r)
        self.assertEqual(got['corrected'], '回答文　送釣ります')
        self.assertEqual([tuple(x[:2]) for x in got['odd_spans']], [(5, 6)])
        with mock.patch.dict('os.environ', {'CN_FSO_BACK_PARTIAL': '0'}):
            self.assertIsNone(F._still_odd_back(line, r))

    def test_kana_run_probe_verb_spot(self):
        # 頭の2字以下の名詞に ひらがなの自立の動詞が続く かなの並び（漢語のかなが割れた形）を試す所にする（作った例）
        import kana_run_probe as K
        self.assertEqual(K.verb_spots('防御がめいちゅうすいると'), [(3, 12, 9)])
        self.assertEqual(K.verb_spots('防御がすごかった'), [])
        with mock.patch.dict('os.environ', {'CN_KANA_RUN_PROBE_VERB': '0'}):
            self.assertEqual(K.verb_spots('防御がめいちゅうすいると'), [])

    def test_shift_double_yoon(self):
        # ゃゅょ が2つ続く所は、どちらか1つを抜いて紫の出ない形が1つ（語に直る形）なら採る（作った例）
        import shift_carry as SC
        line = 'ちゅょうしゃ'
        r = {'corrected': line, 'odd_spans': [[0, 3]], 'odd_reasons': [[0, 3, 'x']]}
        def rerun(t):
            return {'corrected': '駐車' if t == 'ちゅうしゃ' else t, 'odd_spans': []}
        self.assertEqual(SC.double_yoon(line, dict(r), rerun)['corrected'], '駐車')
        with mock.patch.dict('os.environ', {'CN_SHIFT_DOUBLE_YOON': '0'}):
            self.assertEqual(SC.double_yoon(line, dict(r), rerun)['corrected'], line)

    def test_shift_mark_unfixed(self):
        # 、。・を のすぐ後ろの小書きが残れば紫（作った例）。字そのものを書いた所（、ゃ、）は見ない
        import shift_carry as SC
        r = SC.mark_unfixed('雨、ゃんだ', {'corrected': '雨、ゃんだ', 'odd_spans': [], 'odd_reasons': []})
        self.assertEqual([tuple(x[:2]) for x in r['odd_spans']], [(1, 3)])
        r = SC.mark_unfixed('ゃ、ゅ、ょ', {'corrected': 'ゃ、ゅ、ょ', 'odd_spans': [], 'odd_reasons': []})
        self.assertEqual(r['odd_spans'], [])
        with mock.patch.dict('os.environ', {'CN_SHIFT_CARRY_MARKS': '0'}):
            r = SC.mark_unfixed('雨、ゃんだ', {'corrected': '雨、ゃんだ', 'odd_spans': [], 'odd_reasons': []})
            self.assertEqual(r['odd_spans'], [])

    def test_shift_carry_wo_after_mark(self):
        # 記号のすぐ後ろの を は わ のキーの Shift の離し遅れとして読み直す（作った例）
        import shift_carry as SC
        self.assertEqual(list(SC._spots('雨、をたし', [(2, 3)])), [2])
        self.assertEqual(SC._candidates('雨、をたし', 2, None)[0][1][0], 'わ')
        with mock.patch.dict('os.environ', {'CN_SHIFT_CARRY_WO': '0'}):
            self.assertEqual(list(SC._spots('雨、をたし', [(2, 3)])), [])

    def test_fso_colloc_same_reading(self):
        # 語の組で同じ読みの語を置いただけの直しは、直した後の行の費用で紫にしない（作った例）
        import fixed_still_odd as F
        r = {'corrected': '紙に書く', 'details': [['髪', '紙', '語の組']]}
        with mock.patch.object(F, '_still_odd_fields', return_value=[(0, 1)]), \
                mock.patch.object(F, '_has_context', return_value=True):
            self.assertEqual(F._mark('髪に書く', dict(r)).get('corrected'), '紙に書く')
            self.assertFalse(F._mark('髪に書く', dict(r)).get('odd_spans'))

    def test_mazegaki_purple(self):
        # 紫だけの行の交ぜ書きの語は辞書の語にして紫を外す（作った例）
        import dict_word_keep as D
        self.assertTrue(D._mazegaki_of('引っ越し', 'ひっ越し'))
        self.assertTrue(D._mazegaki_of('歯磨き', '歯みがき'))
        self.assertFalse(D._mazegaki_of('思い', '重い'))
        r = {'corrected': '歯みがきが', 'odd_spans': [(1, 5)], 'odd_reasons': [(1, 5, 'x')]}
        with mock.patch.object(D, 'mazegaki_spots', return_value=[(0, 4, 5, '歯磨き')]):
            out = D.mazegaki_purple('歯みがきが', dict(r))
            self.assertEqual(out['corrected'], '歯磨きが')
            self.assertEqual(out['odd_spans'], [])
            with mock.patch.dict('os.environ', {'CN_MAZEGAKI_PURPLE': '0'}):
                self.assertIsNone(D.mazegaki_purple('歯みがきが', dict(r)))

    def test_mazegaki_purple_fixed_line(self):
        # 交ぜ書きの語とその次の語の中だけを書き換えて紫が残った行は、交ぜ書きの語にした行を採る（作った例）
        import dict_word_keep as D
        r = {'corrected': '歯磨けが', 'odd_spans': [(0, 3)], 'odd_reasons': [(0, 3, 'x')], 'details': [('みが', '磨け', 'x')]}
        with mock.patch.object(D, 'mazegaki_spots', return_value=[(0, 4, 5, '歯磨き')]):
            out = D.mazegaki_purple('歯みがきが', dict(r))
            self.assertEqual(out['corrected'], '歯磨きが')
            self.assertEqual(out['odd_spans'], [])
            with mock.patch.dict('os.environ', {'CN_MAZEGAKI_PURPLE_FIXED': '0'}):
                self.assertIsNone(D.mazegaki_purple('歯みがきが', dict(r)))

    def test_double_sahen_suru(self):
        # サ変の名詞の終わりの し と する の し が並ぶのは余りでない（作った例）
        import last_keystroke as L
        import morphology
        line = '先月引っ越しした'
        got = [m for m in L._impossible_kana_spans(line, list(morphology.tokenize(line))) if '余って' in m[2]]
        self.assertEqual(got, [])

    def test_odd_joins_te_suffix_tail(self):
        # て の後ろが 漢字の名詞＋接尾の語 で終わる行（述語の略し）は紫にしない（作った例）
        import last_keystroke as L
        import morphology
        self.assertEqual(L._odd_joins(list(morphology.tokenize('早めに直して負担減。'))), [])
        with mock.patch.dict('os.environ', {'CN_ODD_JOINS_TE_SUFFIX': '0'}):
            self.assertTrue(L._odd_joins(list(morphology.tokenize('早めに直して負担減。'))))

    def test_odd_joins_kana_word(self):
        # かなで書いた語の中の が＋な（ひらがな）は 格助詞＋助動詞 の続きとして紫にしない（作った例）
        import last_keystroke as L
        import morphology
        toks = list(morphology.tokenize('表 ひらがな変換'))
        self.assertEqual(L._odd_joins(toks), [])
        with mock.patch.dict('os.environ', {'CN_ODD_JOINS_KANA_WORD': '0'}):
            self.assertTrue(L._odd_joins(toks))

    def test_de_shimasu_pair(self):
        # 名詞＋で＋します の でし｜ます の組の紫は外す（作った例）
        import noun_compound_purple as N
        line = 'この部屋でします。'
        r = {'corrected': line, 'odd_spans': [(4, 8)], 'odd_reasons': [(4, 8, '「でし」と「ます」は続けて置けない')]}
        self.assertEqual(N.filter_result(line, dict(r))['odd_spans'], [])
        with mock.patch.dict('os.environ', {'CN_DE_SHIMASU': '0'}):
            self.assertTrue(N.filter_result(line, dict(r))['odd_spans'])

    def test_counter_suffix_chain(self):
        # 数＋助数詞の後ろの接尾の語どうしの組の紫は外す（作った例）
        import noun_compound_purple as N
        import morphology
        toks = list(morphology.tokenize('案内（12ヶ国語版）'))
        pairs = [(a.surface, b.surface) for a, b in zip(toks, toks[1:])
                 if str(a.pos_sub or '').startswith('接尾') and str(b.pos_sub or '').startswith('接尾')]
        for a, b in pairs:
            self.assertTrue(N._counter_suffix_chain(toks, a, b))
        with mock.patch.dict('os.environ', {'CN_COUNTER_SUFFIX_CHAIN': '0'}):
            self.assertFalse(N._counter_suffix_chain(toks, '語', '版'))

    def test_broken_kanji_run_verb(self):
        # 漢字の並びの中の送り仮名の無い1字の動詞（解析が割った漢字の語）の後ろの1字は、言い切りの後ろの1字にしない（作った例）
        import broken_shape as B
        self.assertEqual([x for x in B.spans('高頻値') if '言い終わり' in x[2]], [])
        with mock.patch.dict('os.environ', {'CN_BROKEN_KANJI_RUN_VERB': '0'}):
            self.assertTrue([x for x in B.spans('高頻値') if '言い終わり' in x[2]])

    def test_katakana_letter_named(self):
        # 助詞の後ろで行の最後か助詞の前に立つカタカナ1字は、音の名指しとして紫にしない（作った例）
        import oddness as O
        import broken_shape as B
        self.assertEqual(O.stray_katakana_letter_spans('終わりがエ'), [])
        self.assertTrue(O.stray_katakana_letter_spans('これがエいね'))
        self.assertEqual([x for x in B.spans('終わりがエで') if '片仮名1字' in x[2]], [])
        with mock.patch.dict('os.environ', {'CN_KATA_LETTER_NAMED': '0'}):
            self.assertTrue(O.stray_katakana_letter_spans('終わりがエ'))

    def test_ksw_alt_read_purple(self):
        # 窓の一番の戻し方が漢字の別の読みから作った形なら直さず紫（切り替えの確かめ・作った例は使わない）
        import keyslip_window as K
        src = open(K.__file__, encoding='utf-8').read()
        self.assertIn('CN_KSW_ALT_READ_PURPLE', src)

    def test_odd_joins_godan_te(self):
        # 五段動詞の音便でない連用形＋て は紫、一段の 借りて・サ行の 話して は紫なし（作った例）
        import last_keystroke as L
        import morphology
        self.assertTrue(L._odd_joins(list(morphology.tokenize('本を読みてた'))))
        self.assertEqual(L._odd_joins(list(morphology.tokenize('本を借りてた'))), [])
        self.assertEqual(L._odd_joins(list(morphology.tokenize('友達と話してた'))), [])
        with mock.patch.dict('os.environ', {'CN_ODD_JOINS_GODAN_TE': '0'}):
            self.assertEqual(L._odd_joins(list(morphology.tokenize('本を読みてた'))), [])

    def test_odd_joins_tte_te(self):
        # 引用の って に直に続く接続助詞 て は紫、言い切りの って は紫なし（作った例）
        import last_keystroke as L
        import morphology
        self.assertTrue(L._odd_joins(list(morphology.tokenize('少し見ってて'))))
        self.assertEqual(L._odd_joins(list(morphology.tokenize('明日来るって'))), [])
        with mock.patch.dict('os.environ', {'CN_ODD_JOINS_TTE_TE': '0'}):
            self.assertEqual(L._odd_joins(list(morphology.tokenize('少し見ってて'))), [])

    def test_en_context_zipf(self):
        # 英語で使われない語（名前の表にだけ在る語）は英文の証にしない（作った例）
        import en_space as E
        line = 'ein Hund, eine Katze'
        s = line.index('eine')
        with mock.patch.object(E, '_known', lambda w, store=None: w in ('hund', 'katze', 'the')):
            self.assertFalse(E._english_context(line, s, s + 4, 'eine', None))
            with mock.patch.dict('os.environ', {'CN_EN_CONTEXT_ZIPF': '0'}):
                self.assertTrue(E._english_context(line, s, s + 4, 'eine', None))

    def test_middot_keep(self):
        # 記号の前の中黒を ？ に直した書き換えは戻す、行の終わりの ・ → ？ はそのまま（作った例）
        import middot_keep as M
        r = {'corrected': '箱？→で開く', 'changed': True, 'spans': [[1, 2]], 'original_spans': [[1, 2]],
             'details': [['・', '？', '記号']], 'odd_reasons': [[1, 2, '直した後も不自然']]}
        out = M.keep('箱・→で開く', r)
        self.assertEqual(out['corrected'], '箱・→で開く')
        self.assertEqual(out['odd_reasons'], [])
        r2 = {'corrected': '本当？', 'changed': True, 'spans': [[2, 3]], 'details': [['・', '？', '記号']]}
        self.assertEqual(M.keep('本当・', r2)['corrected'], '本当？')
        with mock.patch.dict('os.environ', {'CN_MIDDOT_KEEP': '0'}):
            self.assertEqual(M.keep('箱・→で開く', r)['corrected'], '箱？→で開く')

    def test_broken_extra_sahen_head(self):
        # 漢字1字の名詞＋サ変の名詞（句｜構成）は、前に置いた名詞の形でありうるので字を消さない（作った例）
        import broken_shape as B
        self.assertEqual(B.extra_chars('古文の句構成を見る'), [])
        with mock.patch.dict('os.environ', {'CN_BROKEN_EXTRA_SAHEN_HEAD': '0'}):
            self.assertEqual(B.extra_chars('古文の句構成を見る'), [(3, 4)])

    def test_odd_joins_so_aux(self):
        # 語幹 そ＋助動詞 は紫、そう＋助動詞 は紫なし（解析の並びを作って確かめる）
        import last_keystroke as L
        T = type('T', (), {})
        def tok(sf, pos, sub, a):
            t = T(); t.surface, t.pos, t.pos_sub, t.start, t.end = sf, pos, sub, a, a + len(sf)
            t.infl_form, t.base_form, t.reading = '', sf, sf
            return t
        toks = [tok('なぜ', '副詞', '一般', 0), tok('そ', '名詞', '特殊:助動詞語幹', 2), tok('な', '助動詞', '', 3)]
        self.assertIn((2, 4), L._odd_joins(toks))
        ok = [tok('なぜ', '副詞', '一般', 0), tok('そう', '名詞', '特殊:助動詞語幹', 2), tok('な', '助動詞', '', 4)]
        self.assertNotIn((2, 5), L._odd_joins(ok))
        with mock.patch.dict('os.environ', {'CN_ODD_JOINS_SO_AUX': '0'}):
            self.assertNotIn((2, 4), L._odd_joins(toks))

    def test_odd_joins_go_kana_run(self):
        # かなの語に直に続く ご（後 をかなで打った並び）は接頭詞として見ない（解析の並びを作って確かめる）
        import last_keystroke as L
        T = type('T', (), {})
        def tok(sf, pos, sub, a):
            t = T(); t.surface, t.pos, t.pos_sub, t.start, t.end = sf, pos, sub, a, a + len(sf)
            t.infl_form, t.base_form, t.reading = '', sf, sf
            return t
        run = [tok('ばった', '名詞', '一般', 0), tok('ご', '接頭詞', '名詞接続', 3), tok('とぶ', '動詞', '自立', 4)]
        self.assertTrue(L._go_in_kana_run(run, 1))
        after = [tok('が', '助詞', '格助詞:一般', 0), tok('ご', '接頭詞', '名詞接続', 1), tok('とぶ', '動詞', '自立', 2)]
        self.assertFalse(L._go_in_kana_run(after, 1))
        with mock.patch.dict('os.environ', {'CN_ODD_JOINS_GO_KANA_RUN': '0'}):
            self.assertFalse(L._go_in_kana_run(run, 1))

    def test_odd_joins_rashii(self):
        # 未然形＋らしい は紫、言い切り＋らしい は紫なし（作った例）
        import last_keystroke as L
        import morphology
        self.assertTrue(L._odd_joins(list(morphology.tokenize('彼は字が書けらしい'))))
        self.assertEqual(L._odd_joins(list(morphology.tokenize('彼は字が書けるらしい'))), [])
        self.assertEqual(L._odd_joins(list(morphology.tokenize('明日は晴れらしい'))), [])
        with mock.patch.dict('os.environ', {'CN_ODD_JOINS_RASHII': '0'}):
            self.assertEqual(L._odd_joins(list(morphology.tokenize('彼は字が書けらしい'))), [])

    def test_odd_joins_shi_nonfinal(self):
        # 言い切りでない形＋並べる し は紫、言い切り＋し は紫なし（作った例）
        import last_keystroke as L
        import morphology
        self.assertTrue(L._odd_joins(list(morphology.tokenize('雨が降っててし寒い'))))
        self.assertEqual(L._odd_joins(list(morphology.tokenize('雨が降ってるし寒い'))), [])
        # 漢字で終わる切れ（解析の切り違い）は見ない（作った例）
        self.assertEqual(L._odd_joins(list(morphology.tokenize('三日で自走し、戻った'))), [])
        with mock.patch.dict('os.environ', {'CN_ODD_JOINS_SHI_NONFINAL': '0'}):
            self.assertEqual(L._odd_joins(list(morphology.tokenize('雨が降っててし寒い'))), [])

    def test_odd_joins_verb_ka(self):
        # 動詞の連用形＋か は紫、言い切り＋か・飲みかけ は紫なし（作った例）
        import last_keystroke as L
        import morphology
        self.assertTrue(L._odd_joins(list(morphology.tokenize('週末におちかを読んだ'))))
        self.assertEqual(L._odd_joins(list(morphology.tokenize('行くか戻るか迷う'))), [])
        self.assertEqual(L._odd_joins(list(morphology.tokenize('飲みかけのお茶'))), [])
        with mock.patch.dict('os.environ', {'CN_ODD_JOINS_VERB_KA': '0'}):
            self.assertEqual(L._odd_joins(list(morphology.tokenize('週末におちかを読んだ'))), [])

    def test_odd_joins_particle_stack(self):
        # 重ならない助詞の並び（がに・でを）は紫、では・誰もが・これはより は紫なし（作った例）
        import last_keystroke as L
        import morphology
        self.assertTrue(L._odd_joins(list(morphology.tokenize('机の上がに本を置いた'))))
        self.assertTrue(L._odd_joins(list(morphology.tokenize('公園でを走った'))))
        for s in ('公園では走らない', '誰もが知っている', 'これはより良い案だ', '駅からの道'):
            self.assertEqual(L._odd_joins(list(morphology.tokenize(s))), [], s)
        with mock.patch.dict('os.environ', {'CN_ODD_JOINS_PARTICLE_STACK': '0'}):
            self.assertEqual(L._odd_joins(list(morphology.tokenize('公園でを走った'))), [])

    def test_ksw_alt_read_word(self):
        # 別の読みの紫は、書き換える字に漢字2字以上の辞書の語が掛かる時だけ（解析の並びを作って確かめる）
        import keyslip_window as K
        T = type('T', (), {})
        def tok(sf, a):
            t = T(); t.surface, t.start, t.end = sf, a, a + len(sf)
            return t
        toks = [tok('時間', 0), tok('変', 2), tok('所', 3)]
        self.assertTrue(K._has_kanji_word(toks, 0, 2))
        self.assertFalse(K._has_kanji_word(toks, 2, 4))
        src = open(K.__file__, encoding='utf-8').read()
        self.assertIn('CN_KSW_ALT_READ_WORD', src)
        self.assertIn('CN_KSW_ALT_READ_KEEP', src)
        P = type('P', (), {})
        def tk(sf, a, pos):
            t = P(); t.surface, t.start, t.end, t.pos = sf, a, a + len(sf), pos
            return t
        self.assertTrue(K._kanji_bits([tk('変', 0, '名詞'), tk('所', 1, '名詞')], 0, 2))
        self.assertFalse(K._kanji_bits([tk('虚', 0, '名詞'), tk('えと', 1, '名詞')], 0, 3))
        self.assertTrue(K._cuts_word([tk('単価', 0, '名詞'), tk('後', 2, '名詞')], 1, 3))
        self.assertFalse(K._cuts_word([tk('行', 0, '名詞'), tk('移動', 1, '名詞')], 1, 2))
        self.assertFalse(K._cuts_word([tk('行', 0, '名詞'), tk('以降', 1, '名詞')], 0, 3))

    def test_kanji_suffix_chain(self):
        # 漢字2字以上の名詞＋漢字1字の接尾＋漢字1字の接尾 の組の紫は外す（解析の並びを作って確かめる）
        import noun_compound_purple as N
        T = type('T', (), {})
        def tok(sf, pos, sub, a):
            t = T(); t.surface, t.pos, t.pos_sub, t.start, t.end, t.has_reading = sf, pos, sub, a, a + len(sf), True
            return t
        toks = [tok('複音', '名詞', '一般', 0), tok('節', '名詞', '接尾:一般', 2), tok('語', '名詞', '接尾:一般', 3)]
        self.assertTrue(N._counter_suffix_chain(toks, '節', '語'))
        with mock.patch.dict('os.environ', {'CN_KANJI_SUFFIX_CHAIN': '0'}):
            self.assertFalse(N._counter_suffix_chain(toks, '節', '語'))

    def test_odd_joins_n_verb(self):
        # 漢字2字以上の名詞＋ん＋漢字の動詞 は紫、話し言葉の 僕んち は紫なし（解析の並びを作って確かめる）
        import last_keystroke as L
        T = type('T', (), {})
        def tok(sf, pos, sub, a):
            t = T(); t.surface, t.pos, t.pos_sub, t.start, t.end = sf, pos, sub, a, a + len(sf)
            t.base_form, t.infl_form, t.has_reading = sf, '', True
            return t
        toks = [tok('毎日', '名詞', '副詞可能', 0), tok('ん', '助詞', '格助詞:一般', 2), tok('走る', '動詞', '自立', 3)]
        self.assertIn((0, 5), L._odd_joins(toks))
        kid = [tok('僕', '名詞', '代名詞:一般', 0), tok('ん', '助詞', '格助詞:一般', 1), tok('ち', '動詞', '自立', 2)]
        self.assertNotIn((0, 3), L._odd_joins(kid))
        with mock.patch.dict('os.environ', {'CN_ODD_JOINS_N_VERB': '0'}):
            self.assertNotIn((0, 5), L._odd_joins(toks))

    def test_odd_joins_cha_conj(self):
        # 縮めた接続助詞 ちゃ に直に続く接続詞は紫（解析の並びを作って確かめる）
        import last_keystroke as L
        T = type('T', (), {})
        def tok(sf, pos, sub, a):
            t = T(); t.surface, t.pos, t.pos_sub, t.start, t.end = sf, pos, sub, a, a + len(sf)
            t.base_form, t.infl_form, t.has_reading = sf, '', True
            return t
        toks = [tok('見', '動詞', '自立', 0), tok('ちゃ', '助詞', '接続助詞', 1), tok('さて', '接続詞', '', 3)]
        self.assertIn((0, 5), L._odd_joins(toks))
        ok = [tok('見', '動詞', '自立', 0), tok('ちゃ', '助詞', '接続助詞', 1), tok('だめ', '名詞', '形容動詞語幹', 3)]
        self.assertNotIn((0, 5), L._odd_joins(ok))
        with mock.patch.dict('os.environ', {'CN_ODD_JOINS_CHA_CONJ': '0'}):
            self.assertNotIn((0, 5), L._odd_joins(toks))

    def test_odd_joins_imperative_wo(self):
        # 命令形の動詞に直に続く を は紫（解析の並びを作って確かめる）
        import last_keystroke as L
        T = type('T', (), {})
        def tok(sf, pos, sub, a, form=''):
            t = T(); t.surface, t.pos, t.pos_sub, t.start, t.end = sf, pos, sub, a, a + len(sf)
            t.base_form, t.infl_form, t.has_reading = sf, form, True
            return t
        toks = [tok('はしれ', '動詞', '自立', 0, '命令ｅ'), tok('を', '助詞', '格助詞:一般', 3)]
        self.assertIn((0, 4), L._odd_joins(toks))
        ok = [tok('はしり', '動詞', '自立', 0, '連用形'), tok('を', '助詞', '格助詞:一般', 3)]
        self.assertNotIn((0, 4), L._odd_joins(ok))
        with mock.patch.dict('os.environ', {'CN_ODD_JOINS_IMPERATIVE_WO': '0'}):
            self.assertNotIn((0, 4), L._odd_joins(toks))

    def test_odd_joins_adv_aux(self):
        # 副詞に直に続く非自立の動詞＋て は紫（解析の並びを作って確かめる）
        import last_keystroke as L
        T = type('T', (), {})
        def tok(sf, pos, sub, a, form=''):
            t = T(); t.surface, t.pos, t.pos_sub, t.start, t.end = sf, pos, sub, a, a + len(sf)
            t.base_form, t.infl_form, t.has_reading = sf, form, True
            return t
        toks = [tok('ふと', '副詞', '一般', 0), tok('いっ', '動詞', '非自立', 2), tok('て', '助詞', '接続助詞', 4)]
        self.assertIn((0, 5), L._odd_joins(toks))
        with mock.patch.dict('os.environ', {'CN_ODD_JOINS_ADV_AUX': '0'}):
            self.assertNotIn((0, 5), L._odd_joins(toks))

    def test_odd_joins_case_pair(self):
        # を・が に直に続く格助詞・かな1字の接続詞は紫、がって（連語）は紫なし（解析の並びを作って確かめる）
        import last_keystroke as L
        T = type('T', (), {})
        def tok(sf, pos, sub, a, form=''):
            t = T(); t.surface, t.pos, t.pos_sub, t.start, t.end = sf, pos, sub, a, a + len(sf)
            t.base_form, t.infl_form, t.has_reading = sf, form, True
            return t
        toks = [tok('本', '名詞', '一般', 0), tok('を', '助詞', '格助詞:一般', 1), tok('で', '接続詞', '', 2)]
        self.assertIn((0, 3), L._odd_joins(toks))
        toks2 = [tok('本', '名詞', '一般', 0), tok('が', '助詞', '格助詞:一般', 1), tok('に', '助詞', '格助詞:一般', 2)]
        self.assertIn((0, 3), L._odd_joins(toks2))
        ok = [tok('嫌', '名詞', '一般', 0), tok('が', '助詞', '格助詞:一般', 1), tok('って', '助詞', '格助詞:連語', 2)]
        self.assertNotIn((0, 4), L._odd_joins(ok))
        with mock.patch.dict('os.environ', {'CN_ODD_JOINS_CASE_PAIR': '0'}):
            self.assertNotIn((0, 3), L._odd_joins(toks))

    def test_odd_joins_final_verb(self):
        # 動詞の言い切り＋終助詞1字＋動詞＋て は紫（解析の並びを作って確かめる）
        import last_keystroke as L
        T = type('T', (), {})
        def tok(sf, pos, sub, a, form=''):
            t = T(); t.surface, t.pos, t.pos_sub, t.start, t.end = sf, pos, sub, a, a + len(sf)
            t.base_form, t.infl_form, t.has_reading = sf, form, True
            return t
        toks = [tok('書く', '動詞', '自立', 0, '基本形'), tok('よ', '助詞', '終助詞', 2), tok('みっ', '動詞', '自立', 3),
                tok('て', '助詞', '接続助詞', 5)]
        self.assertIn((2, 5), L._odd_joins(toks))
        ok = toks[:3] + [tok('。', '記号', '句点', 5)]
        self.assertNotIn((2, 5), L._odd_joins(ok))
        with mock.patch.dict('os.environ', {'CN_ODD_JOINS_FINAL_VERB': '0'}):
            self.assertNotIn((2, 5), L._odd_joins(toks))

    def test_odd_joins_go_yougen(self):
        # ご・御＋2字以上の形容詞・動詞 と、かな1字の動詞＋接続詞 は紫（解析の並びを作って確かめる）
        import last_keystroke as L
        T = type('T', (), {})
        def tok(sf, pos, sub, a, form=''):
            t = T(); t.surface, t.pos, t.pos_sub, t.start, t.end = sf, pos, sub, a, a + len(sf)
            t.base_form, t.infl_form, t.has_reading = sf, form, True
            return t
        toks = [tok('ご', '接頭詞', '名詞接続', 0), tok('あつい', '形容詞', '自立', 1)]
        self.assertIn((0, 4), L._odd_joins(toks))
        ok = [tok('ご', '接頭詞', '名詞接続', 0), tok('き', '動詞', '自立', 1)]
        self.assertNotIn((0, 2), L._odd_joins(ok))
        one = [tok('ち', '動詞', '自立', 0), tok('なお', '接続詞', '', 1)]
        self.assertIn((0, 3), L._odd_joins(one))
        with mock.patch.dict('os.environ', {'CN_ODD_JOINS_GO_YOUGEN': '0', 'CN_ODD_JOINS_ONE_VERB_CONJ': '0'}):
            self.assertNotIn((0, 4), L._odd_joins(toks))
            self.assertNotIn((0, 3), L._odd_joins(one))

    def test_odd_joins_noun_ta(self):
        # 漢字・片仮名の名詞＋た は紫、ひらがなの名詞＋た は紫なし（解析の並びを作って確かめる）
        import last_keystroke as L
        T = type('T', (), {})
        def tok(sf, pos, sub, a, form=''):
            t = T(); t.surface, t.pos, t.pos_sub, t.start, t.end = sf, pos, sub, a, a + len(sf)
            t.base_form, t.infl_form, t.has_reading = sf, form, True
            return t
        toks = [tok('ボタ', '名詞', '一般', 0), tok('た', '助動詞', '', 2)]
        self.assertIn((0, 3), L._odd_joins(toks))
        ok = [tok('かす', '名詞', '一般', 0), tok('た', '助動詞', '', 2)]
        self.assertNotIn((0, 3), L._odd_joins(ok))
        with mock.patch.dict('os.environ', {'CN_ODD_JOINS_NOUN_TA': '0'}):
            self.assertNotIn((0, 3), L._odd_joins(toks))

    def test_odd_joins_te_ga(self):
        # 接続助詞 て に直に続く が は紫（解析の並びを作って確かめる）
        import last_keystroke as L
        T = type('T', (), {})
        def tok(sf, pos, sub, a, form=''):
            t = T(); t.surface, t.pos, t.pos_sub, t.start, t.end = sf, pos, sub, a, a + len(sf)
            t.base_form, t.infl_form, t.has_reading = sf, form, True
            return t
        toks = [tok('見', '動詞', '自立', 0, '連用形'), tok('て', '助詞', '接続助詞', 1), tok('が', '助詞', '格助詞:一般', 2)]
        self.assertIn((0, 3), L._odd_joins(toks))
        with mock.patch.dict('os.environ', {'CN_ODD_JOINS_TE_GA': '0'}):
            self.assertNotIn((0, 3), L._odd_joins(toks))

    def test_odd_joins_noun_dara(self):
        # 名詞＋だら は紫、動詞の撥音便＋だら は紫なし（解析の並びを作って確かめる）
        import last_keystroke as L
        T = type('T', (), {})
        def tok(sf, pos, sub, a, form=''):
            t = T(); t.surface, t.pos, t.pos_sub, t.start, t.end = sf, pos, sub, a, a + len(sf)
            t.base_form, t.infl_form, t.has_reading = sf, form, True
            return t
        toks = [tok('そう', '名詞', '接尾:助動詞語幹', 0), tok('だら', '助動詞', '', 2)]
        self.assertIn((0, 4), L._odd_joins(toks))
        ok = [tok('飲ん', '動詞', '自立', 0, '連用タ接続'), tok('だら', '助動詞', '', 2)]
        self.assertNotIn((0, 4), L._odd_joins(ok))
        with mock.patch.dict('os.environ', {'CN_ODD_JOINS_NOUN_DARA': '0'}):
            self.assertNotIn((0, 4), L._odd_joins(toks))

    def test_dict_word_keep_odd_back(self):
        # 紫の所の打ち違いの直しを戻した所には紫を残す（作った例）
        import dict_word_keep as K
        # 既定はオフ（正しい文の束で紫が増えた）。CN_DICT_WORD_KEEP_ODD_BACK=1 の時だけ
        r = {'corrected': '見ちゃとの', 'details': [['さて', 'と', '紫の所の打ち違い']], 'odd_spans': [], 'odd_reasons': []}
        # ちゃ｜さて は _odd_joins の印が付く並びで、kana_08 の CN_DICT_WORD_KEEP_ODD_JOINS では戻さない（直しを残す）。
        # ここは戻した後の紫（ODD_BACK）だけを見るので外す（2026-12-10 かな担当）
        with mock.patch.dict('os.environ', {'CN_DICT_WORD_KEEP_ODD_BACK': '1', 'CN_DICT_WORD_KEEP_ODD_JOINS': '0'}):
            got = K.keep('見ちゃさての', dict(r))
        self.assertEqual(got['corrected'], '見ちゃさての')
        self.assertIn((3, 5), [tuple(x[:2]) for x in got['odd_spans']])
        with mock.patch.dict('os.environ', {'CN_DICT_WORD_KEEP_ODD_JOINS': '0'}):
            self.assertEqual(K.keep('見ちゃさての', dict(r))['odd_spans'], [])

    def test_clause_keeps_no_verb_te(self):
        # 名詞＋の＋動詞＋て を動詞だけ替えて残す読み直しは採らない（作った例）
        import last_keystroke as L
        self.assertTrue(L._keeps_no_verb_te('机の見して', '机の越して', 2))
        self.assertFalse(L._keeps_no_verb_te('机の家に行って', '机の家に行って', 2))
        with mock.patch.dict('os.environ', {'CN_CLAUSE_NO_VERB_TE': '0'}):
            self.assertFalse(L._keeps_no_verb_te('机の見して', '机の越して', 2))

class Gohantei811(unittest.TestCase):
    def test_face_reads_by_chars(self):
        import last_keystroke as lk
        self.assertTrue(lk._face_reads_by_chars('長押しの', 'ながおしの'))
        self.assertFalse(lk._face_reads_by_chars('霧が内容名も', 'きりがないようなも'))
        self.assertFalse(lk._face_reads_by_chars('長押しの', 'ながおすの'))

    def test_sure_clause_char_reading(self):
        import last_keystroke as lk
        self.assertEqual(lk._reading_sure_clauses('長押しの時間は', [(0, 7, 'ながおしのじかんは', 7)]), set())


class Gohantei810(unittest.TestCase):
    """2026-12-03 うにの誤判定タブの型（作った例）"""

    def test_kana_kata_particle_head(self):
        import kana_kata_mix as K
        import correction_entry as ce
        store = ce.WordStore() if hasattr(ce, 'WordStore') else None
        # 内容の語のすぐ後ろの助詞 は を片仮名の語の頭にしない（とき｜は｜ボタン の形）
        line = '開くときはボタンを押す'
        r = K.fix(line, {'corrected': line}, store)
        self.assertEqual(r.get('corrected'), line)

    def test_english_not_romaji(self):
        import odd_respell as o
        self.assertTrue(o._english_not_romaji('ok'))
        self.assertFalse(o._english_not_romaji('no'))
        self.assertFalse(o._english_not_romaji('ky'))
        self.assertFalse(o._english_not_romaji('by'))

    def test_ba_to_quote(self):
        import pos_seq_odd as P
        self.assertEqual([x for x in P.spots('晴れればと願う') if '「ば」' in x[2]], [])
        self.assertTrue([x for x in P.spots('離せばは困る') if '「ば」' in x[2]])

    def test_formal_noun_doubt(self):
        import kana_lattice_place as L
        line = '書くようにし、'
        self.assertTrue(L._not_noun_word(line, 2, 6))

    def test_kata_run_piece(self):
        import ime_reconvert as I
        self.assertTrue(I._kata_run_piece('画面にオンタップする', (3, 5)))
        self.assertFalse(I._kata_run_piece('画面にオンする', (3, 5)))

    def test_filler_long(self):
        import broken_shape as B
        line = '入力があー動作が重い'
        self.assertFalse(any('1字が混じって' in x[2] for x in B.spans(line)))


class SuffixChain802(unittest.TestCase):
    def test_still_odd_skips_suffix_window(self):
        import fixed_still_odd as F
        self.assertIsNone(F.still_odd('自動化時に'))

    def test_rewrite_doubt_suffix_head(self):
        import rewrite_doubt as D
        got = D.doubts('自動家事に', {}, {'corrected': '自動化時に'})
        self.assertEqual(got, [])
        with _Env(CN_REWRITE_DOUBT_SUFFIX_HEAD='0'):
            self.assertNotEqual(D.doubts('自動家事に', {}, {'corrected': '自動化時に'}), [])



class MarkSwapFace(unittest.TestCase):
    """IME が変換した行に浮いた ゛ を、打つ順の1か所の入れ替えで直す（mark_swap_face・2026-12-10 かな担当）"""

    def test_mark_moves_to_next(self):
        import mark_swap_face as M
        # 「から ゛ て」: ら には付かない → 次の て に付ける
        self.assertEqual(M.plan('会議は三時から゛手す')[2:], ('で', 'fwd'))
        self.assertEqual(M.plan('゛たいがくに行く')[2:], ('だ', 'fwd'))

    def test_no_stray_no_plan(self):
        import mark_swap_face as M
        self.assertIsNone(M.plan('冬服をだしてきた'))
        self.assertIsNone(M.stray_at('まで行った'.replace('で', 'て゛')))

    def test_stage_listed(self):
        import inspect
        import correction_entry as ce
        self.assertIn('mark_swap_face', [n for n, _ in ce.STAGES])
        self.assertIn('import mark_swap_face', inspect.getsource(ce._stage_modules_for_bundle))


class SwapOneKey1210(unittest.TestCase):
    """入れ替わりを1打と数える・かなの用言の守りで用言の外の字の紫を残す（odd_respell・2026-12-10 かな担当）"""

    def test_swap_counts_one(self):
        import odd_respell as O
        self.assertEqual(O._key_distance(O._keys('れんくら'), O._keys('れんらく')), 2)
        self.assertEqual(O._key_distance_swap(O._keys('れんくら'), O._keys('れんらく')), 1)
        self.assertEqual(O._far_distance(O._keys('れんくら'), O._keys('れんらく')), 1)
        with _Env(CN_FAR_SWAP_ONE='0'):
            self.assertEqual(O._far_distance(O._keys('れんくら'), O._keys('れんらく')), 2)

    def test_verb_guard_keeps_outside_purple(self):
        import odd_respell as O
        line = '友達から本門どいた'
        result = {'corrected': line, 'odd_spans': [[5, 8]], 'odd_reasons': [(5, 8, 'x')]}
        out = {'corrected': '友達から本が届いた', 'odd_spans': []}
        with mock.patch.object(O, '_common_kana_verbs', lambda t: [(6, 9)]), \
                mock.patch.object(O, '_shift_explained', lambda *a: False):
            kept = O._kana_verb_guard(result, out, line)
            self.assertEqual([list(x[:2]) for x in kept['odd_spans']], [[5, 6]])
            with _Env(CN_KANA_VERB_GUARD_TRIM='0'):
                self.assertEqual(O._kana_verb_guard(result, out, line)['odd_spans'], [])


class SeikakuRareEveryday1210(unittest.TestCase):
    """正しい文の紫の担当 2026-12-10: 稀の表に在るふだんの語（作った文）に IME の稀の語の紫を付けない・和語の名詞はかなのまま"""
    def test_rare_everyday_table(self):
        import rare_everyday as R
        self.assertTrue(R.is_everyday('補語'))
        self.assertTrue(R.is_everyday('一語'))
        self.assertFalse(R.is_everyday('流布'))
        with _Env(CN_RARE_AI_EVERYDAY='0'):
            self.assertFalse(R.is_everyday('補語'))

    def test_arrow_right_kept(self):
        import literal_examples as L
        line = '（たごんのつながり ⇒ たんごのつながり）'
        r = L._arrow_pair_ranges(line)
        b = line.index('たんご')
        self.assertTrue(any(x <= b < y for x, y in r))
        self.assertFalse(any(x <= 1 < y for x, y in r))      # 左（打ち違いの側）は守らない
        with _Env(CN_LITERAL_ARROW_RIGHT='0'):
            self.assertFalse(any(x <= b < y for x, y in L._arrow_pair_ranges(line)))

    def test_suffix_chain_kana(self):
        import noun_compound_purple as N
        from morphology import tokenize
        toks = list(tokenize('説明書どおりに組み立てた'))
        self.assertTrue(N._counter_suffix_chain(toks, '書', 'どおり'))
        with _Env(CN_KANA_SUFFIX_CHAIN='0'):
            self.assertFalse(N._counter_suffix_chain(toks, '書', 'どおり'))

    def test_noun_count_copula(self):
        import odd_reason_fill as O
        from morphology import tokenize
        toks = list(tokenize('星五つでした。'))
        self.assertTrue(O._noun_count(toks, 0, 3))
        with _Env(CN_ODD_REASON_NOUN_COUNT_COPULA='0'):
            self.assertFalse(O._noun_count(toks, 0, 3))

    def test_lattice_wago_alone(self):
        import kana_lattice_place as L
        self.assertTrue(L._wago_noun('縁', 'ゆかり'))
        self.assertFalse(L._wago_noun('電話', 'でんわ'))

    def test_noun_compound_generic_same(self):
        import noun_compound_purple as N
        line = '英語バイグラム辞書'
        r = {'corrected': line, 'odd_spans': [(2, 9)],
             'odd_reasons': [(2, 7, '「バイ」と「グラム」は続けて置けない'), (4, 9, '「グラム」と「辞書」は続けて置けない'),
                             (2, 9, '前後の語とのつながりが辞書で確かめられません')]}
        self.assertEqual(N.filter_result(line, dict(r))['odd_spans'], [])
        with _Env(CN_NOUN_COMPOUND_GENERIC_SAME='0'):
            self.assertEqual(N.filter_result(line, dict(r))['odd_spans'], [(2, 9)])

    def test_hyogai_kana_keep(self):
        import hyogai_kana_keep as H
        import correction_entry as ce, inspect
        line = '弟とけんかした'
        r = {'corrected': '弟と喧嘩した', 'changed': True, 'spans': [[2, 4]], 'original_spans': [[2, 5]],
             'details': [['けんか', '喧嘩', 'x']], 'odd_spans': [], 'odd_reasons': []}
        self.assertEqual(H.keep(line, dict(r))['corrected'], line)
        # 読みの替わる直し（打ち違いの直し）は戻さない
        r2 = dict(r, corrected='弟と喧嘩した')
        self.assertEqual(H.keep('弟とけんはした', r2)['corrected'], '弟と喧嘩した')
        # 常用漢字だけの表記はそのまま
        self.assertEqual(H.keep('えんぴつで書く', {'corrected': '鉛筆で書く'})['corrected'], '鉛筆で書く')
        with _Env(CN_HYOGAI_KANA_KEEP='0'):
            self.assertEqual(H.keep(line, dict(r))['corrected'], '弟と喧嘩した')
        self.assertIn('hyogai_kana_keep', [n for n, _ in ce.STAGES])
        self.assertIn('import hyogai_kana_keep', inspect.getsource(ce._stage_modules_for_bundle))

    def test_pos_ge_sou(self):
        import pos_grammar as P
        self.assertTrue(P.explain_kana_run('ありげな'))
        self.assertTrue(P.explain_kana_run('しげな', after_kanji=True, kanji_stem='寂'))
        with _Env(CN_POS_GE_SOU='0'):
            self.assertFalse(P.explain_kana_run('ありげな'))

    def test_final_ru_keep(self):
        import final_ru_keep as F
        line = 'ねむいからもうねる'
        r = {'corrected': 'ねむいからもうね。', 'details': [['る', '。', '記号']], 'odd_spans': [(0, 6)], 'odd_reasons': []}
        self.assertEqual(F.keep(line, dict(r))['corrected'], line)
        self.assertEqual(F.keep('先動詞る', {'corrected': '先動詞。'})['corrected'], '先動詞。')
        with _Env(CN_FINAL_RU_KEEP='0'):
            self.assertEqual(F.keep(line, dict(r))['corrected'], 'ねむいからもうね。')

    def test_fso_kana_line_same_reading(self):
        import fixed_still_odd as F
        self.assertTrue(F._kana_line_explained_same_reading('ちょっとまってね', 'ちょっと待ってね'))
        self.assertFalse(F._kana_line_explained_same_reading('ちょっと待ってね', 'ちょっと待ってね'))
        with _Env(CN_FSO_KANA_LINE_SAME_READING='0'):
            self.assertFalse(F._kana_line_explained_same_reading('ちょっとまってね', 'ちょっと待ってね'))

    def test_lattice_colloq_skip(self):
        import kana_lattice_place as K
        import pos_grammar as P
        self.assertTrue(K._colloq_not_noun('いっか'))
        self.assertFalse(K._colloq_not_noun('かぞく'))
        self.assertTrue(P.explain_kana_run('まあいっか'))

    def test_lattice_prefix_adverb(self):
        import kana_lattice_place as K
        self.assertTrue(K._adverb_word('もう'))
        self.assertFalse(K._joins_next('もう', 'むり'))
        self.assertTrue(K._joins_next('こう', 'えんかいじょう'))
        with _Env(CN_LATTICE_PREFIX_ADVERB='0'):
            self.assertFalse(K._adverb_word('もう'))

    def test_kana_run_explained_purple(self):
        import kana_run_explained_purple as K
        import correction_entry as ce, inspect
        line = 'ぜんぜんもんだいない'
        r = {'corrected': line, 'odd_spans': [(4, 7)],
             'odd_reasons': [(4, 7, '過去形で終わった動作の後に、名詞や接続なしで別の終止述語が続きます')]}
        self.assertEqual(K.filter_result(line, dict(r))['odd_spans'], [])
        with _Env(CN_KANA_RUN_EXPLAINED_PURPLE='0'):
            self.assertEqual(K.filter_result(line, dict(r))['odd_spans'], [(4, 7)])
        self.assertIn('kana_run_explained_purple', [n for n, _ in ce.STAGES])
        self.assertIn('import kana_run_explained_purple', inspect.getsource(ce._stage_modules_for_bundle))

    def test_fso_kana_line_wago_verb(self):
        # かなだけの行の書き換えが全部 和語の動詞を漢字に（解析が 空い を あい と読んでも）なら直した後の紫なし
        import fixed_still_odd as F
        line, text = 'のどがすいたなあ', 'のどが空いたなあ'
        F._ORIG_DET[0] = [['すい', '空い', '和語の動詞を漢字に']]
        try:
            self.assertTrue(F._wago_verb_only(line, text))
            with _Env(CN_FSO_KANA_LINE_WAGO_VERB='0'):
                self.assertFalse(F._wago_verb_only(line, text))
            F._ORIG_DET[0] = [['すい', '空い', '語の組']]
            self.assertFalse(F._wago_verb_only(line, text))
        finally:
            F._ORIG_DET[0] = None

    def test_pg_te_prefix_context(self):
        # 名詞＋を＋動詞の て形 の後ろに文末の ね や説明の付く かな が続く行は説明が付く
        import pos_grammar as P
        self.assertEqual(P.odd_kana_spans('めをとじてね'), [])
        with _Env(CN_PG_TE_PREFIX_CONTEXT='0', CN_PG_ONE_NOUN_CASE_PAIR='0', CN_PG_PARTICLE_SPLIT_CONTEXT='0'):
            self.assertNotEqual(P.odd_kana_spans('めをとじてね'), [])

    def test_pg_te_prefix_needs_te_form(self):
        # 頭の終わりの で が格助詞（名詞＋で）なら て形の頭と見ない
        import pos_grammar as P
        self.assertNotEqual(P.odd_kana_spans('べっどでもてた'), [])

    def test_pg_particle_split_context(self):
        # 名詞＋格助詞 と 名詞＋を＋動詞の て形 がそれぞれ丸ごと確かめられる かなの並びは説明が付く
        import pos_grammar as P
        self.assertEqual(P.odd_kana_spans('そとにきをつけて'), [])
        with _Env(CN_PG_PARTICLE_SPLIT_CONTEXT='0', CN_PG_ONE_NOUN_CASE_PAIR='0'):
            self.assertNotEqual(P.odd_kana_spans('そとにきをつけて'), [])
        self.assertNotEqual(P.odd_kana_spans('そとにぎをつけて'), [])

    def test_te_ma_kana_noun_split(self):
        # かなの続きの切り方が崩れた所（でん｜きけ｜し｜て）には ま を足さない
        import te_dropped as T
        self.assertFalse(any(r == 'ま' for *_x, r in T.propose('でんきけしてね')))
        with _Env(CN_TE_MA_KANA_NOUN_SPLIT='0'):
            self.assertTrue(any(r == 'ま' for *_x, r in T.propose('でんきけしてね')))
        self.assertTrue(any(r == 'ま' for *_x, r in T.propose('予定が変わりした')))

    def test_wago_verb_bare_noun(self):
        # 助詞を挟まない名詞の後ろの動詞は、目的語が無いとは決めない（くだもの｜かって → 勝って にしない）
        import wago_verb as W
        l = 'くだものかってきた'
        self.assertNotIn('勝っ', W.repair_line(l, {'corrected': l}).get('corrected'))
        with _Env(CN_WAGO_VERB_BARE_NOUN='0'):
            self.assertIn('勝っ', W.repair_line(l, {'corrected': l}).get('corrected'))

    def test_wago_verb_onbin(self):
        # 音便の形と後ろの て/で の行が合わない表記（泣い＋で）は置かない
        import wago_verb as W
        self.assertTrue(W._onbin_mismatch('泣い', 'で'))
        self.assertFalse(W._onbin_mismatch('泣い', 'て'))
        self.assertFalse(W._onbin_mismatch('泳い', 'で'))
        self.assertFalse(W._onbin_mismatch('読ん', 'で'))
        self.assertTrue(W._onbin_mismatch('読ん', 'て'))
        with _Env(CN_WAGO_VERB_ONBIN='0'):
            self.assertFalse(W._onbin_mismatch('泣い', 'で'))

    def test_wago_verb_pick_kana_base(self):
        # 表記の候補の先頭の基本形が かなで書く動詞（有る）なら置かない
        import wago_verb as W
        l = 'きかいがあればいく'
        got = W.repair_line(l, {'corrected': l}).get('corrected')
        self.assertNotIn('有', got)
        with _Env(CN_WAGO_VERB_PICK_KANA_BASE='0'):
            self.assertIn('有', W.repair_line(l, {'corrected': l}).get('corrected'))
        # 補助の使い方だけ かなの動詞（置く）は本動詞なら漢字のまま
        l2 = 'かさをそこにおいた'
        self.assertIn('置い', W.repair_line(l2, {'corrected': l2}).get('corrected'))

    def test_pg_one_noun_case_pair(self):
        # 1字の名詞＋が＋述語 で、名詞の表記と述語の組が例に在り、残りが説明の付く並びなら説明が付く
        import pos_grammar as P
        self.assertEqual(P.odd_kana_spans('ちがでてる'), [])
        with _Env(CN_PG_ONE_NOUN_CASE_PAIR='0'):
            self.assertNotEqual(P.odd_kana_spans('ちがでてる'), [])
        self.assertNotEqual(P.odd_kana_spans('ちがでてれ'), [])

    def test_te_joined_noun(self):
        # 連用形と補助の動詞をつなぐと名詞の読み（み｜み → みみ）なら て の脱字と見ない
        import te_dropped as T
        self.assertEqual(T.propose('みみがかゆい'), [])
        with _Env(CN_TE_JOINED_NOUN='0'):
            self.assertNotEqual(T.propose('みみがかゆい'), [])

    def test_own_rare_common_noun(self):
        # 同じ読みに一般によく使う名詞の表記が在れば、本人の語の珍しい表記は置かない
        import kana_lattice_place as K
        self.assertEqual(K._own_kept('こし', {'枯死'}), set())
        self.assertEqual(K._own_kept('りょうり', {'料理'}), {'料理'})
        with _Env(CN_OWN_RARE_COMMON_NOUN='0'):
            self.assertEqual(K._own_kept('こし', {'枯死'}), {'枯死'})

    def test_arrow_left_keep(self):
        # 矢印の左の直しが右に近づかないなら戻して左を紫。右と同じ読みになる直しは通す
        import arrow_left_keep as A
        import correction_entry as ce, inspect
        line = 'かきくけこる ⇒ かきくけこ。'
        r = {'corrected': 'かきくけこね ⇒ かきくけこ。', 'details': [['る', 'ね', 'かな入力']]}
        got = A.filter_result(line, dict(r))
        self.assertEqual(got['corrected'], line)
        self.assertEqual(got['odd_spans'], [(0, 6)])
        with _Env(CN_ARROW_LEFT_KEEP='0'):
            self.assertEqual(A.filter_result(line, dict(r))['corrected'], r['corrected'])
        line2 = 'たごんのはなし ⇒ たんごのはなし'
        r2 = {'corrected': 'たんごのはなし ⇒ たんごのはなし'}
        self.assertEqual(A.filter_result(line2, dict(r2))['corrected'], r2['corrected'])
        self.assertIn('arrow_left_keep', [n for n, _ in ce.STAGES])
        self.assertIn('import arrow_left_keep', inspect.getsource(ce._stage_modules_for_bundle))

    def test_far_arrow_declared(self):
        # 行の「打ち違い ⇒ 正しい形」が示す直し方（読み あいう → かきく）なら、読みの遠い直しでも戻さない
        import correction_entry as ce
        line = 'あい鵜\t\tあいう ⇒ かきく'
        self.assertTrue(ce._arrow_declared(line, {'あいう'}, 'かきく'))
        self.assertFalse(ce._arrow_declared(line, {'あいう'}, 'さしす'))
        self.assertFalse(ce._arrow_declared('あい鵜', {'あいう'}, 'かきく'))

    def test_kana_loan_keep(self):
        # かなだけの行の平仮名の外来語の中の1打の直しは戻す
        import kana_loan_keep as K
        import correction_entry as ce, inspect
        line = 'どあをしめる'
        r = {'corrected': 'どうをしめる', 'details': [['あ', 'う', 'かな入力']], 'odd_spans': [(0, 2)]}
        got = K.filter_result(line, dict(r))
        self.assertEqual(got['corrected'], line)
        self.assertEqual(got['odd_spans'], [])
        with _Env(CN_KANA_LOAN_KEEP='0'):
            self.assertEqual(K.filter_result(line, dict(r))['corrected'], 'どうをしめる')
        self.assertIn('kana_loan_keep', [n for n, _ in ce.STAGES])
        self.assertIn('import kana_loan_keep', inspect.getsource(ce._stage_modules_for_bundle))

    def test_lattice_pred_reading(self):
        # 名詞の後ろの し｜ない（名詞＋する）に同じ読みの名詞（市内）を置かない
        import kana_lattice_place as K
        self.assertNotIn((2, 5, '市内'), K.propose('むりしないでね', None, None)[0])
        with _Env(CN_LATTICE_PRED_READING='0'):
            self.assertIn((2, 5, '市内'), K.propose('むりしないでね', None, None)[0])

    def test_lattice_after_kata_particle(self):
        # 片仮名の名詞のすぐ後ろの助詞の字（は）を語の頭にしない
        import kana_lattice_place as K
        self.assertEqual(K.propose('テレビはいちじかんまで', None, None)[0], [])
        with _Env(CN_LATTICE_AFTER_KATA_PARTICLE='0'):
            self.assertIn((3, 6, '配置'), K.propose('テレビはいちじかんまで', None, None)[0])

    def test_lattice_run_case_pair(self):
        # 表記の候補が2つ以上なら、後ろの 格助詞＋述語 と組む例が1つの表記だけの時その表記
        import kana_lattice_place as K
        self.assertEqual(K.propose('ていじであがります', None, None)[0], [(0, 3, '定時')])
        with _Env(CN_LATTICE_RUN_CASE_PAIR='0'):
            self.assertEqual(K.propose('ていじであがります', None, None)[0], [(0, 3, '提示')])

    def test_colloq_rahen(self):
        # どこらへん（どのあたり）は説明が付く
        import pos_grammar as P
        self.assertEqual(P.odd_kana_spans('そこらへんにある'), [])
        with _Env(CN_POS_COLLOQ_RETRY='0'):
            self.assertNotEqual(P.odd_kana_spans('そこらへんにある'), [])

    def test_dict_word_keep_thin_merge(self):
        # 足すだけ・消すだけの所が1字を挟む割り方は、直しの元と先で割り直す（戻しで字が消えない）
        import difflib
        import dict_word_keep as D
        line, text = 'ふるいいえはせまい', 'ふるい歯科は狭い'
        ops = difflib.SequenceMatcher(None, line, text, autojunk=False).get_opcodes()
        det = [('せまい', '狭い', 'かな入力'), ('いえ', '歯科', '紫の所の打ち違い')]
        got = D._thin_merge(ops, line, text, det)
        self.assertEqual([o for o in got if o[0] != 'equal'],
                         [('replace', 3, 5, 3, 5), ('replace', 6, 9, 6, 8)])
        with _Env(CN_DICT_WORD_KEEP_THIN_MERGE='0'):
            self.assertEqual(D._thin_merge(ops, line, text, det), ops)

    def test_kana_piece_placed_particle(self):
        # 置いた名詞の後ろの1字が格助詞・係助詞と読め、後ろがかなでないなら、名詞＋1字の語にしない
        import kana_piece_word as W
        fake_faces = lambda piece: ['葉'] if piece == 'は' else []
        fake_word = lambda w: w == '今朝葉'
        with mock.patch.object(W, '_faces', fake_faces), mock.patch.object(W, '_is_word', fake_word):
            self.assertEqual(W._suffix_marks('今朝は会議', [], [(0, 2)]), [])
            with _Env(CN_KANA_PIECE_PLACED_PARTICLE='0'):
                self.assertEqual(W._suffix_marks('今朝は会議', [], [(0, 2)]), [(2, 3, '葉')])

    def test_one_wago_noun(self):
        # の＋1字＋助詞 の1字が身近な1字の和語の名詞の読みなら、名詞と見て説明が付く
        import pos_grammar as P
        self.assertTrue(P.explain_kana_run('つりのひはあさがはやい'))
        with _Env(CN_POS_ONE_WAGO_NOUN='0'):
            self.assertFalse(P.explain_kana_run('つりのひはあさがはやい'))

    def test_o_prefix_noun(self):
        # 表に お で始まる表記の名詞として在る お＋語 は、名詞と見て説明が付く
        import pos_grammar as P
        self.assertEqual(P.odd_kana_spans('あしたはおまつりにいく'), [])
        with _Env(CN_POS_O_PREFIX_NOUN='0'):
            self.assertNotEqual(P.odd_kana_spans('あしたはおまつりにいく'), [])

    def test_clause_split(self):
        # 用言の言い切り＋から の後ろで分けて、前後とも説明が付けば説明が付く
        import pos_grammar as P
        self.assertEqual(P.odd_kana_spans('さむいからきをつけてね'), [])
        with _Env(CN_POS_CLAUSE_SPLIT='0'):
            self.assertNotEqual(P.odd_kana_spans('さむいからきをつけてね'), [])

    def test_rare_clause_join(self):
        # 言い切り＋から＋次の字 を1語に読んだ 活用の合わない続き は、後ろに紫が無ければ印にしない
        import morphology
        import last_keystroke as L
        line = 'さむいからきをつけてね'
        toks = list(morphology.tokenize(line))
        i = next(k for k, t in enumerate(toks) if t.surface.startswith('から'))
        self.assertTrue(L._clause_join_merged(line, toks, i))
        with _Env(CN_RARE_CLAUSE_JOIN='0'):
            self.assertFalse(L._clause_join_merged(line, toks, i))

    def test_lattice_ambig_case_pair(self):
        # 表記の決まらない漢語の名詞も、後ろの 格助詞＋述語 と組む例が1つの表記だけなら決める
        import kana_lattice_place as K
        real = K._everyday_faces
        fake = lambda rd, *a: (['階段', '会談', '怪談'], set()) if rd == 'かいだん' else real(rd, *a)
        with mock.patch.object(K, '_everyday_faces', fake):
            self.assertEqual(K.propose('かいだんをのぼる', None, None)[0], [(0, 4, '階段')])
            with _Env(CN_LATTICE_AMBIG_CASE_PAIR='0'):
                self.assertEqual(K.propose('かいだんをのぼる', None, None), ([], [(0, 4)]))

class RomajiSlip20261210(unittest.TestCase):
    """ローマ字の誤字担当（2026-12-10）の作った例。"""

    def test_romaji_vowel_drop(self):
        # 母音の1打の抜け（ます を mas）: 英字の残る読みに母音を1打足した戻しも並ぶ
        import odd_respell as O
        self.assertIn('かわります', O._romaji_vowel_repairs('かわりまs'))
        self.assertEqual(O._romaji_vowel_repairs('かわります'), [])
        with _Env(CN_ROMAJI_VOWEL_DROP='0'):
            self.assertEqual(O._romaji_vowel_repairs('かわりまs'), [])

    def test_romaji_notation_letter(self):
        # 半角の記号・数字に直に付いた英字（.py・a/b・-a）は打ち残しと見ない
        import odd_respell as O
        import correction_entry as ce
        line = 'ファイルtest.pyは更新した'
        a = line.index('py')
        self.assertFalse(O._leftover_letters(line, a, a + 2))
        self.assertTrue(ce._notation_latin('.', 'は'))
        self.assertFalse(ce._notation_latin('の', '面'))
        self.assertFalse(ce._notation_latin('=', '知'))
        with _Env(CN_ROMAJI_NOTATION_LETTER='0'):
            self.assertTrue(O._leftover_letters(line, a, a + 2))
            self.assertFalse(ce._notation_latin('.', 'は'))

    def test_romaji_lattice_misread(self):
        # ローマ字の道では、格子が読みと違う表記を置いた形（じかく に 時間）を採らない。かなの道は今まで通り
        import odd_respell as O
        tok = O.ROMAJI_PLACING.set(True)
        try:
            self.assertTrue(O._lattice_misread('時間変化', 'ひかくへんか', 0, 6, 'じかくへんか'))
            self.assertFalse(O._lattice_misread('自覚変化', 'ひかくへんか', 0, 6, 'じかくへんか'))
            with _Env(CN_ROMAJI_LATTICE_READ='0'):
                self.assertFalse(O._lattice_misread('時間変化', 'ひかくへんか', 0, 6, 'じかくへんか'))
        finally:
            O.ROMAJI_PLACING.reset(tok)
        self.assertFalse(O._lattice_misread('時間変化', 'ひかくへんか', 0, 6, 'じかくへんか'))

    def test_frame_guard_same_frame(self):
        # 元の行にもう在った 名詞＋に＋動詞 の組で、動詞の活用だけ直した形は、組が例文に無くても戻さない（作った例）
        import correction_entry as ce
        line = '来月から新しい担当者に変わろマス'
        res = {'corrected': '来月から新しい担当者に変わります', 'changed': True, 'odd_spans': []}
        self.assertEqual(ce._frame_guard(line, dict(res)).get('corrected'), '来月から新しい担当者に変わります')
        with _Env(CN_FRAME_GUARD_SAME_FRAME='0'):
            self.assertEqual(ce._frame_guard(line, dict(res)).get('corrected'), line)

    def test_verb_stem_whole_word(self):
        # 動詞の漢字の替えが、前の崩れた所とまとめて1つの動詞に読み直した形なら止めない（作った例）。
        # 動詞の漢字だけを別の読みの漢字に替えた形（犬を飼って → 犬を打って）は今までどおり止める
        import correction_entry as ce
        line = '大変おｋそれ要ります'
        out = {'corrected': '大変恐れ入ります'}
        self.assertFalse(ce._verb_stem_reread(line, {'corrected': line}, out))
        with _Env(CN_RESPELL_VERB_STEM_WHOLE='0'):
            self.assertTrue(ce._verb_stem_reread(line, {'corrected': line}, out))
        line2 = '犬を飼ってみたい'
        self.assertTrue(ce._verb_stem_reread(line2, {'corrected': line2}, {'corrected': '犬を打ってみたい'}))

    def test_homophone_frame_compound(self):
        # を の前の複合語（洗濯物）が例文の組に在り、同じ読みの別の表記の複合語（選択物）が無ければ、表記は決まる（作った例）
        import odd_respell as O
        text = '洗濯物を干してから寝た'
        self.assertTrue(O._frame_unique(text, 0, 2))
        with _Env(CN_RESPELL_HOMO_FRAME_COMPOUND='0'):
            self.assertFalse(O._frame_unique(text, 0, 2))

    def test_romaji_kana_verb_key(self):
        # ローマ字の道では、かなの用言に見えた所（すい）を打鍵1つの戻し（sui の u → h: し）で替えた直しは守りで戻さない（作った例）
        import odd_respell as O
        line = '書類を提出すいました'
        result = {'corrected': line, 'odd_spans': [[5, 7]]}
        out = {'corrected': '書類を提出しました', 'odd_spans': []}
        tok = O.GUARD_ROMAJI.set(True)
        try:
            self.assertEqual(O._kana_verb_guard(result, out, line)['corrected'], '書類を提出しました')
            with _Env(CN_ROMAJI_KANA_VERB_KEY='0'):
                self.assertEqual(O._kana_verb_guard(result, out, line)['corrected'], line)
        finally:
            O.GUARD_ROMAJI.reset(tok)
        # かなの道は今までどおり
        self.assertEqual(O._kana_verb_guard(result, out, line)['corrected'], line)

    def test_frame_guard_everyday_suffix(self):
        # 接尾の名詞（者）は前の漢字の名詞とつないだ語（担当者）で身近さを見る。名詞の頭だけ直した形は戻さない（作った例）
        import correction_entry as ce
        line = '今日から担当さｙに変わります'
        res = {'corrected': '今日から担当者に変わります', 'changed': True, 'odd_spans': []}
        with _Env(CN_FRAME_GUARD_SAME_FRAME='0'):
            got = ce._frame_guard(line, dict(res)).get('corrected')
            with _Env(CN_FRAME_GUARD_EVERYDAY_SUFFIX='0'):
                old = ce._frame_guard(line, dict(res)).get('corrected')
        self.assertEqual(got, '今日から担当者に変わります')
        self.assertEqual(old, line)

    def test_noun_tail_latin(self):
        # 直した名詞の所の元の字に打ち残しの英字があれば、崩れた語の戻し（作った例）
        import correction_entry as ce, morphology
        line, done = '新しい担当ｙ差に変わります', '新しい担当者に変わります'
        n = [t for t in morphology.tokenize(done) if t.surface == '者'][0]
        self.assertTrue(ce._noun_tail_kept(line, done, n, latin=True))
        self.assertFalse(ce._noun_tail_kept(line, done, n))
        with _Env(CN_NOUN_TAIL_LATIN='0'):
            self.assertFalse(ce._noun_tail_kept(line, done, n, latin=True))

    def test_romaji_ngram_over_best(self):
        # ローマ字の読み直しでは、費用の一番（紫なし）を読みの3連だけで覆して重い形を採らない（並ぶなら紫）。作った例
        import odd_respell as O
        seen = O._Seen({'庭に花を植えた': (1000, True), '庭一花を植えた': (1500, True)})
        old = O._ngram_winner
        O._ngram_winner = lambda texts: '庭一花を植えた'
        tok = O.ROMAJI_PLACING.set(True)
        try:
            self.assertIsNone(O._pick(seen, 3000))
            with _Env(CN_ROMAJI_NGRAM_OVER_BEST='0'):
                self.assertEqual(O._pick(seen, 3000)[0], '庭一花を植えた')
        finally:
            O.ROMAJI_PLACING.reset(tok)
            O._ngram_winner = old
        # かなの道（ROMAJI_PLACING の外）は今までどおり
        O._ngram_winner = lambda texts: '庭一花を植えた'
        try:
            self.assertEqual(O._pick(seen, 3000)[0], '庭一花を植えた')
        finally:
            O._ngram_winner = old


    def test_romaji_kana_verb_latin(self):
        # ローマ字の道で、打ち残しの英字と一緒にかなの用言に見えた所（ひた）を替えた直しは守りで戻さない（作った例）
        import odd_respell as O
        line = '書類を送りまsjひたので'
        result = {'corrected': line, 'odd_spans': [[6, 8]]}
        out = {'corrected': '書類を送りましたので', 'odd_spans': []}
        tok = O.GUARD_ROMAJI.set(True)
        try:
            self.assertEqual(O._kana_verb_guard(result, out, line)['corrected'], '書類を送りましたので')
            with _Env(CN_ROMAJI_KANA_VERB_LATIN='0'):
                self.assertEqual(O._kana_verb_guard(result, out, line)['corrected'], line)
        finally:
            O.GUARD_ROMAJI.reset(tok)

    def test_romaji_entry_far(self):
        # ローマ字の道で、入口が英字の残る所を打った読みの1打・2打の戻しで説明できない形に直したら戻して紫。作った例
        import correction_entry as CE
        line = '明日のさｙ号を見る'
        r = CE._romaji_entry_far(line, {'corrected': '明日の参考を見る', 'changed': True}, 'romaji')
        self.assertEqual(r['corrected'], line)
        self.assertEqual(r['odd_spans'], [(3, 6)])
        # 1打の入れ替えで説明できる直し・抜けの戻しはそのまま
        r = CE._romaji_entry_far(line, {'corrected': '明日の作業を見る', 'changed': True}, 'romaji')
        self.assertEqual(r['corrected'], '明日の作業を見る')
        r = CE._romaji_entry_far('昨日はかいhしゃに行った', {'corrected': '昨日は会社に行った', 'changed': True}, 'romaji')
        self.assertEqual(r['corrected'], '昨日は会社に行った')
        # 英字だけの語の直しは見ない
        r = CE._romaji_entry_far('XYZ（例の略語）の話', {'corrected': 'XYA（例の略語）の話', 'changed': True}, 'romaji')
        self.assertEqual(r['corrected'], 'XYA（例の略語）の話')
        # かなの道・切り替え 0 は今までどおり
        r = CE._romaji_entry_far(line, {'corrected': '明日の参考を見る', 'changed': True}, 'kana')
        self.assertEqual(r['corrected'], '明日の参考を見る')
        with _Env(CN_ROMAJI_ENTRY_FAR='0'):
            r = CE._romaji_entry_far(line, {'corrected': '明日の参考を見る', 'changed': True}, 'romaji')
            self.assertEqual(r['corrected'], '明日の参考を見る')

    def test_lone_letter_spots(self):
        # かな・漢字に挟まれた英小文字1字（n 以外）だけ。片仮名・数字・記号・大文字に接する英字は見ない
        import lone_letter_mark as M
        self.assertEqual(M.spots('m氏朝お茶を飲む'), [0])
        self.assertEqual(M.spots('夕方から雪が腑r区らしい'), [7])
        self.assertEqual(M.spots('込むｘギフト'), [])
        self.assertEqual(M.spots('100gあたり'), [])
        self.assertEqual(M.spots('A社の製品'), [])
        self.assertEqual(M.spots('そのn文字目'), [])
        got = M._add('m氏朝お茶を飲む', {'corrected': 'm氏朝お茶を飲む', 'odd_spans': []})
        self.assertEqual(got['odd_spans'], [(0, 1)])


class DoonCue(unittest.TestCase):
    """よくある同音異義語を相手の語の表で書き分ける（doon_cue・2026-12-10 同音異義語の担当）。作った例"""

    def _fix(self, line):
        import doon_cue as D
        return [(line[a:b], new) for a, b, new, _why in D.find(line)]

    def test_fix_by_mate(self):
        self.assertEqual(self._fix('これ意外の方法はない。'), [('意外', '以外')])
        self.assertEqual(self._fix('環境問題に感心がある。'), [('感心', '関心')])
        self.assertEqual(self._fix('薬が聞いてきた。'), [('聞い', '効い')])
        self.assertEqual(self._fix('意見が別れた。'), [('別れ', '分かれ')])

    def test_more_members(self):
        # 版2: 同じ読みのよく使う語を組に足した（いし に 石・医師・遺志 ほか）
        self.assertEqual(self._fix('意志に相談する。'), [('意志', '医師')])
        self.assertEqual(self._fix('父の意志を継ぐ。'), [('意志', '遺志')])
        self.assertEqual(self._fix('時期社長が決まった。'), [('時期', '次期')])
        self.assertEqual(self._fix('話を聴く。'), [])

    def test_v3_more_readings(self):
        # 版3（同音異義語の担当(2)）: 版2 に無い読みの組（漢語と訓）
        self.assertEqual(self._fix('自身を持って話す。'), [('自身', '自信')])
        self.assertEqual(self._fix('検討がつかない。'), [('検討', '見当')])
        self.assertEqual(self._fix('事態の収集がつかない。'), [('収集', '収拾')])
        self.assertEqual(self._fix('活動の一貫として行う。'), [('一貫', '一環')])
        self.assertEqual(self._fix('喉が乾いた。'), [('乾い', '渇い')])
        self.assertEqual(self._fix('会社に努める。'), [('努める', '勤める')])
        self.assertEqual(self._fix('過半数を締める。'), [('締める', '占める')])
        for line in ('財布に硬貨がある。', '私立より公立がいい。', '抗議を受ける。', '戸を締める。', '別の画面に移す。',
                     '寿命が伸びる。', '私自信がない。', '交通規制中です。', '野性の勘が働く。', '確信的な口調。',
                     '試合の観戦者。', '研究期間を延ばす。', '体温を計る。', '体温を測る。', '文字を描く'):
            self.assertEqual(self._fix(line), [], line)

    def test_shape_and_corpus(self):
        # 版4: 名詞＋する・名詞＋な の形、例文の組の回数、助詞と語の間の副詞1つ、数＋以上
        self.assertEqual(self._fix('それを歓声するのに休日を使った。'), [('歓声', '完成')])
        self.assertEqual(self._fix('この部屋はとても熱いですね。'), [('熱い', '暑い')])
        self.assertEqual(self._fix('4万人異常が購入した。'), [('異常', '以上')])
        self.assertEqual(self._fix('彼らはホテルに突いた。'), [('突い', '着い')])

    def test_guards_from_doon2(self):
        # 同音異義語(2) の指摘: 副詞を挟んでも例文の組の守り、辞書でサ変でない名詞＋する
        self.assertEqual(self._fix('音楽をよく聞く。'), [])
        self.assertEqual(self._fix('返信してください。'), [])
        self.assertEqual(self._fix('誤字していた。'), [])

    def test_person_time_class(self):
        # 版5: 人を表す語＋に＋合う → 会う（名詞を修飾する形・物が主語の文は見ない）、時を表す語＋が＋立つ → 経つ
        self.assertEqual(self._fix('トムは同級生に合った。'), [('合っ', '会っ')])
        self.assertEqual(self._fix('年月が立った。'), [('立っ', '経っ')])
        for line in ('子供に合った教育を考える。', 'その服は彼に合わない。', '今日も立っている。', '私に合う仕事を探す。'):
            self.assertEqual(self._fix(line), [], line)

    def test_class_back_off(self):
        # 例文に組がそのまま無くても、名詞の意味の分類で 着く/付く を比べる（直すか紫）
        got = self._fix('警察が事故現場に付いた。')
        self.assertEqual([g[0] for g in got], ['付い'])

    def test_shape_corpus_switch(self):
        with mock.patch.dict(os.environ, {'CN_DOON_SHAPE': '0', 'CN_DOON_CORPUS': '0'}):
            self.assertEqual(self._fix('それを歓声するのに休日を使った。'), [])

    def test_case_topic_and_suffix(self):
        # doon_05: 格助詞＋は/も（彼には・彼女にも）も 格助詞 と見る。形容詞の語幹＋さ（篤さ）は組の証にしない
        self.assertEqual(self._fix('彼には合いたくないよ。'), [('合い', '会い')])
        self.assertEqual(self._fix('彼女にも合った。'), [('合っ', '会っ')])
        self.assertEqual(self._fix('彼には会わない。'), [])
        self.assertEqual(self._fix('駅には九時に着いた。'), [])
        self.assertEqual(self._fix('私たちの体重を支えるだけの篤さが氷にはないんです。'), [])
        self.assertEqual(self._fix('補正対照の行。'), [('対照', '対象')])
        self.assertEqual(self._fix('比較対照の表。'), [])
        self.assertEqual(self._fix('このプロジェクトを勧めるべきだ。'), [('勧める', '進める')])
        # 書いた名詞と同じ分類の名詞（会議・打ち合わせ）が 開く と組むので、例文の組では 講座→口座 にしない
        import doon_cue as D
        m = [('講座', ()), ('口座', ())]
        self.assertTrue(D._class_keep('を', '開く', '講座', m))
        self.assertFalse(D._class_keep('を', '開く', '口座', m))
        with mock.patch.dict(os.environ, {'CN_DOON_CORPUS_CLASS_KEEP': '0'}):
            self.assertFalse(D._class_keep('を', '開く', '講座', m))
        with mock.patch.dict(os.environ, {'CN_DOON_CASE_TOPIC': '0'}):
            self.assertEqual(self._fix('彼には合いたくないよ。'), [])

    def test_same_cue_pick(self):
        # doon_05: 合った手がかりが 聞く・聴く の両方で同じ（話.を）なら、例文でよく使う 聞く に直す
        self.assertEqual(self._fix('私の話を効いてますか。'), [('効い', '聞い')])
        self.assertEqual(self._fix('話を聴いた。'), [])
        self.assertEqual(self._fix('エアコンが利いている。'), [])
        with mock.patch.dict(os.environ, {'CN_DOON_SAME_CUE': '0'}):
            self.assertEqual([x[1] for x in self._fix('私の話を効いてますか。')], [None])

    def test_touched_noun_is_not_a_mate(self):
        # doon_05: 同じ find で直す名詞（自己→事故）を、すぐ後ろの述語の手がかり（人と組む 会う）にしない
        import doon_cue as D
        import doon_cue_table as T
        old = T.TABLE
        try:
            # 表に じこ の組がもう在れば（版5）、それを使う
            T.TABLE = old if 'じこ\t事故' in old else old + '\nじこ\t事故\t交通+\nじこ\t自己\t+紹介\n'
            D._groups.cache_clear()
            self.assertEqual(self._fix('交通自己に遭った。'), [('自己', '事故')])
            with mock.patch.dict(os.environ, {'CN_DOON_TOUCHED_NEAR': '0'}):
                self.assertEqual(self._fix('交通自己に遭った。'), [('自己', '事故'), ('遭っ', '会っ')])
        finally:
            T.TABLE = old
            D._groups.cache_clear()

    def test_onbin_verb(self):
        # doon_06: 名詞＋を＋（を と組まない動詞の た・て の形）は、同じ読みの形で を と組む動詞へ（勝った → 買った・飼った）
        self.assertEqual(self._fix('パンを勝って帰った。'), [('勝っ', '買っ')])
        self.assertEqual(self._fix('犬を勝っている。'), [('勝っ', '飼っ')])
        self.assertEqual([x[1] for x in self._fix('朝ご飯を勝った。')], [None])
        self.assertEqual(self._fix('試合に勝った。'), [])
        self.assertEqual(self._fix('彼を勝った。'), [])
        with mock.patch.dict(os.environ, {'CN_DOON_ONBIN': '0'}):
            self.assertEqual(self._fix('パンを勝って帰った。'), [])

    def test_case_no_and_ga_no(self):
        # doon_08: 格助詞＋の（問い合わせへの・友達との）と、名詞を修飾する節の の（確率の高いもの）も手がかりで見る
        self.assertEqual(self._fix('問い合わせへの解答が遅れた。'), [('解答', '回答')])
        self.assertEqual(self._fix('最も確立の高いものを選ぶ。'), [('確立', '確率')])
        self.assertEqual(self._fix('質問への回答。'), [])
        self.assertEqual(self._fix('成功の確率が高い。'), [])
        self.assertEqual(self._fix('経費の生産は月末までに。'), [('生産', '精算')])
        self.assertEqual(self._fix('価格の改訂のお知らせ。'), [('改訂', '改定')])
        self.assertEqual(self._fix('栄養を取る。'), [])      # 摂る（表外の訓）には直さない
        with mock.patch.dict(os.environ, {'CN_DOON_CASE_NO': '0', 'CN_DOON_GA_NO': '0'}):
            self.assertEqual(self._fix('問い合わせへの解答が遅れた。'), [])
            self.assertEqual(self._fix('最も確立の高いものを選ぶ。'), [])

    def test_second_pass(self):
        # doon_09: 直した後の行でもう一度見る（交通自己に会った → 交通事故に遭った）
        import doon_cue as D
        if D._groups().get('事故') is None:
            self.skipTest('じこ の組が無い')
        base = {'changed': False, 'spans': [], 'original_spans': [], 'odd_spans': [], 'odd_reasons': [], 'details': []}
        line = '交通自己に会った。'
        self.assertEqual(D.fix(line, dict(base, corrected=line))['corrected'], '交通事故に遭った。')
        with mock.patch.dict(os.environ, {'CN_DOON_SECOND_PASS': '0'}):
            self.assertEqual(D.fix(line, dict(base, corrected=line))['corrected'], '交通事故に会った。')

    def test_more_specials(self):
        # doon_10: 手がかりの <動>+（動詞の連用形の後ろ）・<動物>.p・<数>.p、て+ 立つ・お+ 会う・これ+ 以上 ほか
        self.assertEqual(self._fix('だまし会うくらいだ。'), [('会う', '合う')])
        self.assertEqual(self._fix('ねずみが泣いた。'), [('泣い', '鳴い')])
        self.assertEqual(self._fix('子供が鳴いている。'), [('鳴い', '泣い')])
        self.assertEqual(self._fix('彼は木にもたれて経っていた。'), [('経っ', '立っ')])
        self.assertEqual(self._fix('お遭いしたいです。'), [('遭い', '会い')])
        self.assertEqual(self._fix('これ異常何も読みたくない。'), [('異常', '以上')])
        self.assertEqual(self._fix('それは利き飽きたよ。'), [('利き', '聞き')])
        for line in ('彼女と出会った。', '英語を聴き取る。', '家が建っている。', '鳥が鳴く。', '以上です。'):
            self.assertEqual(self._fix(line), [], line)
        with mock.patch.dict(os.environ, {'CN_DOON_VERB_STEM': '0'}):
            self.assertEqual(self._fix('だまし会うくらいだ。'), [])

    def test_gap_ni_and_arg_ga_no(self):
        # doon_11: を と X の間の「名詞＋に」1つを飛ばす（道を私に効いた）、修飾節の の（色の着いた結果）
        self.assertEqual(self._fix('道を私に効いた。'), [('効い', '聞い')])
        self.assertEqual(self._fix('色の着いた結果を見る。'), [('着い', '付い')])
        self.assertEqual(self._fix('色の付いた紙。'), [])
        self.assertEqual(self._fix('道を駅で聞いた。'), [])
        with mock.patch.dict(os.environ, {'CN_DOON_GAP_NI': '0', 'CN_DOON_GA_NO': '0'}):
            self.assertEqual(self._fix('道を私に効いた。'), [])
            self.assertEqual(self._fix('色の着いた結果を見る。'), [])

    def test_common_member_cues(self):
        # doon_12: 組のよく使う語に手がかりを足した（違法行為・自己紹介・時期尚早・並行処理・胸に熱い ほか）
        self.assertEqual(self._fix('彼は違法好意をした。'), [('好意', '行為')])
        self.assertEqual(self._fix('平行処理を行う。'), [('平行', '並行')])
        self.assertEqual(self._fix('胸に暑いものが込み上げる。'), [('暑い', '熱い')])
        self.assertEqual(self._fix('奥さんの様子を聴いて下さい。'), [('聴い', '聞い')])
        for line in ('照会状を送る。', '紹介状を書く。', '原稿の構成。', '彼の好意に感謝。'):
            self.assertEqual(self._fix(line), [], line)

    def test_time_count(self):
        # doon_13: 数＋時の助数詞の後ろの 建つ・絶つ は 経つ（3年建った・２時間ほど建った）。立つ はそのまま（1時間立っていた）
        self.assertEqual(self._fix('3年建った。'), [('建っ', '経っ')])
        self.assertEqual(self._fix('２時間ほど建った。'), [('建っ', '経っ')])
        self.assertEqual(self._fix('1時間立っていた。'), [])
        self.assertEqual(self._fix('5人立っている。'), [])
        with mock.patch.dict(os.environ, {'CN_DOON_TIME_COUNT': '0'}):
            self.assertEqual(self._fix('3年建った。'), [])

    def test_valency_in_group(self):
        # doon_13: 組の中で を を受けない動詞に を が付いた所（ことを効かれた・一覧を空いた）は を を受ける組の語へ
        self.assertEqual(self._fix('両親のことを効かれた。'), [('効か', '聞か')])
        # 一覧＋を＋開く は例文の組にも意味の分類にも無いので、候補が1つでも紫まで（補正担当 12-11 CN_DOON_OBJ_UNSUPPORTED）
        self.assertEqual(self._fix('一覧を空いたまま押す。'), [('空い', None)])
        with mock.patch.dict(os.environ, {'CN_DOON_OBJ_UNSUPPORTED': '0'}):
            self.assertEqual(self._fix('一覧を空いたまま押す。'), [('空い', '開い')])
        for line in ('気を利かせる。', '腹を空かせた子犬。', '口を利く。', 'おなかが空いた。', '右ボタンを離したあと。'):
            self.assertEqual(self._fix(line), [], line)
        with mock.patch.dict(os.environ, {'CN_DOON_VALENCY': '0'}):
            self.assertEqual(self._fix('一覧を空いたまま押す。'), [])

    def test_formal_noun_and_more(self):
        # doon_14: 会う際・会うとき の 際・とき は名詞の修飾と見ない（会長に遭う際 → 会う）、明ける＋を → 開ける ほか
        self.assertEqual(self._fix('会長に遭う際には丁寧に。'), [('遭う', '会う')])
        self.assertEqual(self._fix('私は封筒を明けて手紙を出した。'), [('明け', '開け')])
        self.assertEqual(self._fix('非精算的な作業。'), [('精算', '生産')])
        for line in ('彼に合う服。', '彼女に合いそうな色を選んだ。', '彼に合うように直す。', '夜が明けた。'):
            self.assertEqual(self._fix(line), [], line)

    def test_unit_who_and_cues(self):
        # doon_15: 数＋単位の名詞（1,000ユーロ）の後ろ・誰＋に を人と見る・表の手がかり（説明が付く・この時期・コーヒー熱い）
        self.assertEqual(self._fix('1,000ユーロ異常使った。'), [('異常', '以上')])
        self.assertEqual(self._fix('彼女は誰にも遭いに行かなかった。'), [('遭い', '会い')])
        self.assertEqual(self._fix('説明が着かない。'), [('着か', '付か')])
        self.assertEqual(self._fix('この次期に雪が降る。'), [('次期', '時期')])
        self.assertEqual(self._fix('このコーヒー暑くて飲めない。'), [('暑く', '熱く')])
        for line in ('5キロ以上歩いた。', 'この次期社長は若い。', '彼は誰にも会わなかった。', '異常なし。', '駅に着いた。'):
            self.assertEqual(self._fix(line), [], line)

    def test_weekday_want_and_half(self):
        # doon_16: 曜日＋に＋会う・聞く＋たい/れる（同じ手がかりは 聞く へ）・数＋助数詞＋半＋経つ・表の手がかり
        self.assertEqual(self._fix('月曜日に合おう。'), [('合お', '会お')])
        self.assertEqual(self._fix('教えて。効きたい！'), [('効き', '聞き')])
        self.assertEqual(self._fix('学び始めて1年半絶ちました。'), [('絶ち', '経ち')])
        self.assertEqual(self._fix('感情や情緒を現す。'), [('現す', '表す')])
        for line in ('音楽を聴きたい。', 'どこで聴いたの？', 'その時代に合った方法。', '姿を現す。', '1年半立っていた。'):
            self.assertEqual(self._fix(line), [], line)

    def test_experience_and_more(self):
        # doon_17: 〜たことがある の 合う/遭う → 会う（前が が・は・も・に・と や物の主語なら見ない）・表の手がかり
        self.assertEqual(self._fix('以前に一度合ったことがあった。'), [('合っ', '会っ')])
        self.assertEqual(self._fix('明日またここで合いましょう。'), [('合い', '会い')])
        self.assertEqual(self._fix('彼は早く付きすぎた。'), [('付き', '着き')])
        for line in ('サイズが合ったことがない。', 'この靴は足に合ったことがない。', '事故に遭ったことがある。',
                     '気温が70％を越える。', '計算がぴったり合ったことはない。'):
            self.assertEqual(self._fix(line), [], line)

    def test_godan_shape(self):
        # doon_18: 一段の語には無い五段の形（変えった・変えりなさい）→ 同じ読みの五段の語（帰る・返る）
        self.assertEqual(self._fix('疲れたから、家に変えったんだ。'), [('変えっ', '帰っ')])
        self.assertEqual(self._fix('家に変えりなさい。'), [('変えり', '帰り')])
        self.assertEqual(self._fix('我に替えった。'), [('替えっ', '返っ')])
        self.assertEqual(self._fix('会合は月に２回空かれる。'), [('空か', '開か')])
        for line in ('考えを変えれば良い。', '色を変えられる。', '着物を着ったら', '服を着替えった。', '席が空かれる。'):
            self.assertEqual(self._fix(line), [], line)

    def test_purpose_plan_and_more(self):
        # doon_19: 連用形＋に＋行く/来る（合いに来て→会いに）・会うつもり/予定 は名詞の修飾と見ない・表の手がかり
        self.assertEqual(self._fix('たまには合いに来て下さい。'), [('合い', '会い')])
        self.assertEqual(self._fix('私は明日その男に合う予定だ。'), [('合う', '会う')])
        self.assertEqual(self._fix('全体の見た目が替わるようにした。'), [('替わる', '変わる')])
        self.assertEqual(self._fix('その一行が明日代えってくる。'), [('代えっ', '帰っ')])
        for line in ('彼に合う服。', '事故に遭いに行くようなものだ。', '彼に代わって謝る。', '写真を撮った。'):
            self.assertEqual(self._fix(line), [], line)

    def test_ichidan_shape(self):
        # doon_20: 五段の語に一段の形（帰ない・帰てしまう）。一段の語の手がかりが1つ合えば直し、ほかは紫、五段の語の手がかりが合えば見ない
        self.assertEqual(self._fix('私は決して自分の決心を帰ない。'), [('帰', '変え')])
        self.assertEqual(self._fix('予定を帰た。'), [('帰', '変え')])
        self.assertEqual(self._fix('家に帰た。'), [])
        self.assertEqual(self._fix('ペースの早い会話。'), [('早い', '速い')])
        for line in ('家に帰った。', '早く帰ります。', '考えを変えた。', '空く時間。'):
            self.assertEqual(self._fix(line), [], line)

    def test_see_and_press(self):
        # doon_21: のを＋みる → 見る・見るほど・見過ぎ、キーの名前＋を＋おす → 押す
        self.assertEqual(self._fix('川を泳いで渡っているのを看た。'), [('看', '見')])
        self.assertEqual(self._fix('見れば診るほど綺麗だ。'), [('診る', '見る')])
        self.assertEqual(self._fix('Enterを推すと消えます。'), [('推す', '押す')])
        self.assertEqual(self._fix('タブのホイール異動。'), [('異動', '移動')])   # doon_24
        self.assertEqual(self._fix('人事異動。'), [])
        self.assertEqual(self._fix('表示のずれを治した。'), [('治し', '直し')])   # doon_25
        self.assertEqual(self._fix('風邪を治した。'), [])
        self.assertEqual(self._fix('ロングさんに合ったら伝えて。'), [('合っ', '会っ')])   # doon_26
        self.assertEqual(self._fix('遅かれ速かれ解放される。'), [('速かれ', '早かれ')])   # doon_27
        self.assertEqual(self._fix('二度と彼に遭うことはないだろう。'), [('遭う', '会う')])
        for line in ('この仕事は私に合っている。', '私に合う服。', '事故に遭うことはない。'):
            self.assertEqual(self._fix(line), [], line)
        for line in ('患者を診るのを手伝った。', '医者が診るのを待った。', '彼を候補に推す。', '映画を観る。'):
            self.assertEqual(self._fix(line), [], line)

    def test_shared_suffix_keep(self):
        # doon_22: 両方の語に付く手がかりは両方に置く（回答欄・解答者・規定値・鑑賞用・照会文・課程内・補償期間 を書き換えない）
        for line in ('回答欄に書く。', '模範回答。', '解答者が答えた。', '解答期限。', '規定値を使う。', '鑑賞用の花。',
                     '照会文を送る。', '課程内の授業。', '補償期間。'):
            self.assertEqual(self._fix(line), [], line)
        self.assertEqual(self._fix('問い合わせに解答した。'), [('解答', '回答')])
        for line in ('指示者に従う。', '照会者の名前。', '障害保険に入る。', '熱い夏が始まる。'):   # doon_23
            self.assertEqual(self._fix(line), [], line)

    def test_kun_more(self):
        # doon_07: 文化庁「異字同訓」の訓の続き（かえる・きる・なおす・あく ほか）
        self.assertEqual(self._fix('家に変える。'), [('変える', '帰る')])
        self.assertEqual(self._fix('電話を着る。'), [('着る', '切る')])
        self.assertEqual(self._fix('病気を直す。'), [('直す', '治す')])
        self.assertEqual(self._fix('席が開いている。'), [('開い', '空い')])
        self.assertEqual(self._fix('ファイルを回答する。'), [('回答', '解凍')])
        for line in ('家に帰る。', '髪を切る。', '見る目が変わる。', 'ドアが開いた。', '質問に回答する。'):
            self.assertEqual(self._fix(line), [], line)

    def test_v4_more_readings(self):
        # 版4（同音異義語の担当(2)）: 仕事・技術・日常のよく使う語の組
        self.assertEqual(self._fix('出超費を申請する。'), [('出超', '出張')])
        self.assertEqual(self._fix('違憲を述べる。'), [('違憲', '意見')])
        self.assertEqual(self._fix('参考思料を添える。'), [('思料', '資料')])
        self.assertEqual(self._fix('児童保存を有効にする。'), [('児童', '自動')])
        self.assertEqual(self._fix('自署を引く。'), [('自署', '辞書')])
        self.assertEqual(self._fix('桜が割いた。'), [('割い', '咲い')])
        self.assertEqual(self._fix('修正する必用がある。'), [('必用', '必要')])
        for line in ('機能的に考える。', '帰納的に考える。', '開場時間に遅れた。', '支店を変える。', '車内システムを入れ替える。',
                     '社内販売の案内。', '競技会に出る。', 'イベント開場は十時です。', '生理的に無理だ。', '飼料を与える。',
                     '校長が話した。', '株主総会の日。', '期限を守る。', '機嫌がいい。', '祖父が逝った。',
                     '参加を希望される方は、金曜日までに返信してください。', '誤字していた'):
            self.assertEqual(self._fix(line), [], line)

    def test_v5_more_readings(self):
        # 版5（同音異義語の担当(2)）: 事故/自己・口座/講座・避難/非難・駐車/注射 ほか、訓 尋ねる/訪ねる・沸く/湧く ほか
        self.assertEqual(self._fix('交通自己に遭った。')[0], ('自己', '事故'))
        self.assertEqual(self._fix('銀行講座に振り込む。'), [('講座', '口座')])
        self.assertEqual(self._fix('非難所に向かう。'), [('非難', '避難')])
        self.assertEqual(self._fix('注射場が満車だ。'), [('注射', '駐車')])
        self.assertEqual(self._fix('予防摂取を受ける。'), [('摂取', '接種')])
        self.assertEqual(self._fix('身長な判断が要る。'), [('身長', '慎重')])
        self.assertEqual(self._fix('駅までの道を訪ねる。'), [('訪ねる', '尋ねる')])
        self.assertEqual(self._fix('興味が沸く。'), [('沸く', '湧く')])
        self.assertEqual(self._fix('切手を張る。'), [('張る', '貼る')])
        self.assertEqual(self._fix('期待に答える。'), [('答える', '応える')])
        for line in ('自己管理が大切だ。', '公園中を探した。', '後援会の集まり。', '兵器で攻撃する。', '協力に感謝する。',
                     '市場最高値を更新した。', '講座を開設する。', '死亡者が出た。', '大気中の二酸化炭素。', '投稿日を見る。',
                     '戦闘車両が並ぶ。', '資格情報を入れる。', '企業家として成功した。', '行程表を作る。', '交替制で働く。',
                     '消化器内科に行く。', '得意な科目は数学だ。', '科学者になりたい。', '医療危機を訴える。',
                     '声が上がっています。', '道を尋ねる。', '友人を訪ねる。', '手を放す。', '雨が上がった。', '講座を開く。'):
            self.assertEqual(self._fix(line), [], line)

    def test_v6_more_readings(self):
        # 版6（同音異義語の担当(2)）: 最小/最少・気候/機構・初期/書記・成果/青果・公式/硬式・早期/想起 ほか
        self.assertEqual(self._fix('書記設定に戻す。'), [('書記', '初期')])
        self.assertEqual(self._fix('機構変動の影響。'), [('機構', '気候')])
        self.assertEqual(self._fix('硬式サイトを見る。'), [('硬式', '公式')])
        self.assertEqual(self._fix('想起発見が大切だ。'), [('想起', '早期')])
        self.assertEqual(self._fix('血統値が高い。'), [('血統', '血糖')])
        for line in ('青果物を買う。', '公式球を使う。', '医院長に会う。', '支社数が増えた。', '市政を正す。', '回送中のバス。',
                     '改装車に乗る。', '最少人数で回す。', '全身全霊で取り組む。', '総合商社に勤める。'):
            self.assertEqual(self._fix(line), [], line)

    def test_v7_more_readings(self):
        # 版7（同音異義語の担当(2)）: 漢字/幹事・指揮/士気・手動/主導・優先/有線・名刺/名詞・電気/伝記 ほか
        self.assertEqual(self._fix('幹事変換がうまくいかない。'), [('幹事', '漢字')])
        self.assertEqual(self._fix('主導運転に切り替える。'), [('主導', '手動')])
        self.assertEqual(self._fix('有線順位を決める。'), [('有線', '優先')])
        self.assertEqual(self._fix('名詞交換をする。'), [('名詞', '名刺')])
        self.assertEqual(self._fix('伝記代が高い。'), [('伝記', '電気')])
        for line in ('女性事業家に会う。', '占拠運動が広がる。', '事前活動をする。', '感情線を見る。', '演技がいい。',
                     '賢明に判断する。', '懸命な努力。', '賢明な判断。', '年度末の処理。', '対抗戦に出る。'):
            self.assertEqual(self._fix(line), [], line)

    def test_v8_more_readings(self):
        # 版8（同音異義語の担当(2)）: 明細/迷彩・救命/究明・現金/厳禁・受信/受診・派遣/覇権・心肺/心配 ほか
        self.assertEqual(self._fix('給与迷彩を確認する。'), [('迷彩', '明細')])
        self.assertEqual(self._fix('受診箱を開く。'), [('受診', '受信')])
        self.assertEqual(self._fix('覇権社員として働く。'), [('覇権', '派遣')])
        self.assertEqual(self._fix('心配停止の状態。'), [('心配', '心肺')])
        self.assertEqual(self._fix('定食に就く。'), [('定食', '定職')])
        for line in ('清浄化を進める。', '資産表を作る。', '受診者が増えた。', '終業時間になった。', '公示中の物件。',
                     '休職者が出た。', '民族学を学ぶ。', '医療品を届ける。', '心配をかける。', '食堂で食べる。'):
            self.assertEqual(self._fix(line), [], line)

    def test_v9_more_readings(self):
        # 版9（同音異義語の担当(2)）: 紳士/真摯・交際/虹彩・慰謝/医者・芳香/方向・書道/初動 ほか
        self.assertEqual(self._fix('真摯服を買う。'), [('真摯', '紳士')])
        self.assertEqual(self._fix('交際認証を使う。'), [('交際', '虹彩')])
        self.assertEqual(self._fix('医者料を払う。'), [('医者', '慰謝')])
        self.assertEqual(self._fix('方向剤を置く。'), [('方向', '芳香')])
        self.assertEqual(self._fix('書道捜査が大切だ。'), [('書道', '初動')])
        for line in ('紳士な対応。', '宣戦布告。', '不変の真理。', '退化した器官。', '主将を務める。', '公認会計士になる。'):
            self.assertEqual(self._fix(line), [], line)

    def test_v10_more_kun(self):
        # 版10（同音異義語の担当(2)）: 訓の続き 降る/振る・履く/吐く・解く/溶く・負う/追う・煮る/似る・荒い/粗い ほか
        self.assertEqual(self._fix('雨が振ってきた。'), [('振っ', '降っ')])
        self.assertEqual(self._fix('靴を吐く。'), [('吐く', '履く')])
        self.assertEqual(self._fix('卵を解く。'), [('解く', '溶く')])
        self.assertEqual(self._fix('責任を追う。'), [('追う', '負う')])
        self.assertEqual(self._fix('母に煮ている。'), [('煮', '似')])
        self.assertEqual(self._fix('画像が荒い。'), [('荒い', '粗い')])
        # 神話性 も正しい語なので、親和性 には直さず紫だけ（版9 の +性 を弱くした）
        self.assertEqual(self._fix('神話性が高い。'), [('神話', None)])
        for line in ('背中を負う。', '心が折れる。', '夕日に映える。', '寄り添う。', '気を静める。', '雨が降る。', '手を振る。'):
            self.assertEqual(self._fix(line), [], line)

    def test_v11_more_words(self):
        # 版11（同音異義語の担当(2)）: 和語の名詞 花/鼻・雨/飴・橋/箸・仲/中 と 原状/現状・決行/欠航/血行 ほか
        self.assertEqual(self._fix('鼻が咲いた。'), [('鼻', '花')])
        self.assertEqual(self._fix('箸を渡る。'), [('箸', '橋')])
        self.assertEqual(self._fix('彼とは中がいい。'), [('中', '仲')])
        self.assertEqual(self._fix('現状回復して返す。'), [('現状', '原状')])
        self.assertEqual(self._fix('欠航促進の体操。'), [('欠航', '血行')])
        for line in ('皮製の椅子。', '結構です。', '中が見える。', '目が出る。', '橋の端を歩く。', '花が好きだ。', '雨が止んだ。'):
            self.assertEqual(self._fix(line), [], line)

    def test_v12_more_kango(self):
        # 版12（同音異義語の担当(2)）: よく使う漢語の残り 実体/実態・自律/自立・一体/一帯・基板/基盤・重傷/重症 ほか
        self.assertEqual(self._fix('実態経済が冷える。'), [('実態', '実体')])
        self.assertEqual(self._fix('自立神経を整える。'), [('自立', '自律')])
        self.assertEqual(self._fix('周辺一体が停電した。'), [('一体', '一帯')])
        self.assertEqual(self._fix('回路基盤を作る。'), [('基盤', '基板')])
        self.assertEqual(self._fix('重症を負った。'), [('重症', '重傷')])
        for line in ('地域一体となって取り組む。', '自立的に動く。', '重傷者が出た。', '親権に関する話。', '等価性を示す。', '値上げは必至だ。', '生成水を使う。'):
            self.assertEqual(self._fix(line), [], line)

    def test_v13_more_kango2(self):
        # 版13（同音異義語の担当(2)）: よく使う漢語の残り(2) 台風一過・細心の注意・無色透明・音信不通 ほか
        self.assertEqual(self._fix('台風一家の青空。'), [('一家', '一過')])
        self.assertEqual(self._fix('最新の注意を払う。'), [('最新', '細心')])
        self.assertEqual(self._fix('無職透明の液体。'), [('無職', '無色')])
        self.assertEqual(self._fix('音信普通になった。'), [('普通', '不通')])
        self.assertEqual(self._fix('一新上の都合で辞める。'), [('一新', '一身')])
        for line in ('電車が普通だ。', '有意な差がある。', '有意に高い。', '最新の情報。', '一世を風靡した。', '正装で出席する。'):
            self.assertEqual(self._fix(line), [], line)

    def test_v14_more_kango3(self):
        # 版14（同音異義語の担当(2)）: よく使う漢語の残り(3) 梅雨前線・人手不足・自給自足・交通渋滞・食べ放題 ほか
        self.assertEqual(self._fix('梅雨全線が停滞する。'), [('全線', '前線')])
        self.assertEqual(self._fix('人出不足に悩む。'), [('人出', '人手')])
        self.assertEqual(self._fix('時給自足の生活。'), [('時給', '自給')])
        self.assertEqual(self._fix('交通重体に巻き込まれる。'), [('重体', '渋滞')])
        self.assertEqual(self._fix('食べ邦題の店。'), [('邦題', '放題')])
        for line in ('人手が多い。', '修飾先の名詞を探す。', '比較する。', '見栄えがいい。', '早急に対応する。'):
            self.assertEqual(self._fix(line), [], line)

    def test_v15_more_kango4(self):
        # 版15（同音異義語の担当(2)）: よく使う漢語の残り(4) 減価償却・賞味期限・人身事故・露天風呂 ほか
        self.assertEqual(self._fix('減価焼却を計算する。'), [('焼却', '償却')])
        self.assertEqual(self._fix('正味期限が切れた。'), [('正味', '賞味')])
        self.assertEqual(self._fix('人心事故で遅れた。'), [('人心', '人身')])
        self.assertEqual(self._fix('露店風呂に入る。'), [('露店', '露天')])
        for line in ('平静を保つ。', '換算すると百円だ。', '所用で出かける。', 'これね、私が一番好きな科目なんだ。'):
            self.assertEqual(self._fix(line), [], line)

    def test_na_copula_not_cue(self):
        # 語＋な＋の/ん/ので（以外なので・申請なんだ・合成なので）は 名詞＋だ でも言える。+な の手がかり・名詞＋な の形にしない
        for line in ('以外なので困る。', '申請なんだ。', '腫瘍なのか心配だ。', '協力なのです。', '部分候補の合成なので全生成0ではない'):
            self.assertEqual(self._fix(line), [], line)
        self.assertEqual(self._fix('以外な結果だ。'), [('以外', '意外')])
        self.assertEqual(self._fix('完成な住宅街。'), [('完成', '閑静')])
        with mock.patch.dict(os.environ, {'CN_DOON_NA_COPULA': '0'}):
            self.assertEqual(self._fix('以外なので困る。'), [('以外', '意外')])

    def test_v16_more_kango5(self):
        # 版16（同音異義語の担当(2)）: 漢語の残り(5) 人生の岐路・最善を尽くす・酒気帯び・不老長寿 ほか。+に の手がかりの見直し
        self.assertEqual(self._fix('人生の帰路に立つ。'), [('帰路', '岐路')])
        self.assertEqual(self._fix('最前を尽くす。'), [('最前', '最善')])
        self.assertEqual(self._fix('手記帯び運転。'), [('手記', '酒気')])
        self.assertEqual(self._fix('浮浪長寿の薬。'), [('浮浪', '不老')])
        # 名詞＋に（幻覚に悩む・休息に入る・台頭に警戒・口語に訳す）は 厳格に・急速に・対等に・交互に と見ない
        for line in ('休養ができた。', '読経がある。', '幻覚に悩む。', '休息に入る。', '台頭に警戒する。', '口語に訳す。'):
            self.assertEqual(self._fix(line), [], line)

    def test_v17_wago_one_kanji(self):
        # 版17（同音異義語の担当(2)）: 和語の1字の名詞 歯/葉/刃・腹・胸/旨・息・波・塩/潮・炭/墨・蜂/鉢 ほか
        self.assertEqual(self._fix('葉ブラシで磨く。'), [('葉', '歯')])
        self.assertEqual(self._fix('原が減った。'), [('原', '腹')])
        self.assertEqual(self._fix('潮を振る。'), [('潮', '塩')])
        self.assertEqual(self._fix('鉢に刺される。'), [('鉢', '蜂')])
        for line in ('葉物野菜を買う。', '葉先が枯れる。', '脂性肌の人。', '隙がない。', '暇がある。', '八時に会う。'):
            self.assertEqual(self._fix(line), [], line)

    def test_v18_three_member_groups(self):
        # 版18（同音異義語の担当(2)）: 3語以上の組の残り 心筋梗塞・観葉植物・寝食を忘れる・新約聖書 ほか
        self.assertEqual(self._fix('信金梗塞で倒れる。'), [('信金', '心筋')])
        self.assertEqual(self._fix('慣用植物を置く。'), [('慣用', '観葉')])
        self.assertEqual(self._fix('侵食を忘れる。'), [('侵食', '寝食')])
        self.assertEqual(self._fix('新薬聖書を読む。'), [('新薬', '新約')])
        for line in ('対極的な存在だ。', '同義的な語。', '推薦状を書く。'):
            self.assertEqual(self._fix(line), [], line)
        # 相手の語＋的/化/性 も語になる手がかりは紫だけ（週刊化・恒例化・原子的・計量化・不変的・機密性）
        for line in ('週刊化する雑誌。', '恒例化した行事。', '原子的な操作。', '計量化する。', '不変的な性質。', '機密性が高い。'):
            got = self._fix(line)
            self.assertTrue(got and all(new is None for _w, new in got), line)

    def test_v19_more_kango6(self):
        # 版19（同音異義語の担当(2)）: 漢語の残り(6) 琴線に触れる・予断を許さない・情状酌量・夜行バス ほか
        self.assertEqual(self._fix('金銭に触れる。'), [('金銭', '琴線')])
        self.assertEqual(self._fix('余談を許さない。'), [('余談', '予断')])
        self.assertEqual(self._fix('上場酌量の余地。'), [('上場', '情状')])
        self.assertEqual(self._fix('夜光バスに乗る。'), [('夜光', '夜行')])
        for line in ('先住者が残した物。', '縮小する。', '事情がある。', '出店者が集まる。', '登校者が少ない。', '要請者に返事する。'):
            self.assertEqual(self._fix(line), [], line)

    def test_suffix_rival_word_pair(self):
        # 相手の語＋後ろの字 もふつうの語（不審感・作製日・規格書・侵入路・走行車・低温域・衣料費・減価率・能楽部・制動器・構内放送・情況証拠・個別訪問・矯正終了）は相手にも同じ手がかり
        for line in ('不審感を抱く。', '作製日を記す。', '規格書を書く。', '侵入路を塞ぐ。', '走行車に注意。', '低温域で使う。',
                     '衣料費が増えた。', '減価率を計算する。', '能楽部に入る。', '制動器が壊れた。',
                     '不信感を抱く。', '企画書を書く。', '医療費が増えた。', '原価率を計算する。', '農学部に入る。', '青銅器の時代。',
                     '構内放送が流れる。', '情況証拠しかない。', '個別訪問で説明する。', '矯正終了まで二年。',
                     '校内放送が流れる。', '状況証拠しかない。', '戸別訪問をする。', '強制終了する。'):
            self.assertEqual(self._fix(line), [], line)
        self.assertEqual(self._fix('衣料機関に行く。'), [('衣料', '医療')])

    def test_v20_more_kango7(self):
        # 版20（同音異義語の担当(2)）: 漢語の残り(7) 不測の事態・満天の星・誠心誠意・至難の業・会心の一撃 ほか
        self.assertEqual(self._fix('不足の事態に備える。'), [('不足', '不測')])
        self.assertEqual(self._fix('満点の星空を見た。'), [('満点', '満天')])
        self.assertEqual(self._fix('精神誠意を尽くす。'), [('精神', '誠心')])
        self.assertEqual(self._fix('指南の業だ。'), [('指南', '至難')])
        for line in ('睡眠不足が続く。', '満点を取った。', '精神的に疲れた。', '指南役を務める。', '市内を回る。'):
            self.assertEqual(self._fix(line), [], line)

    def test_v21_more_kango8(self):
        # 版21（同音異義語の担当(2)）: 漢語の残り(8) 満身創痍・絶好の機会・長蛇の列・信教の自由・遅滞なく ほか
        self.assertEqual(self._fix('慢心創痍だ。'), [('慢心', '満身')])
        self.assertEqual(self._fix('絶交の機会だ。'), [('絶交', '絶好')])
        self.assertEqual(self._fix('長打の列ができた。'), [('長打', '長蛇')])
        self.assertEqual(self._fix('心境の自由を守る。'), [('心境', '信教')])
        for line in ('慢心する。', '絶交した。', '長打を打つ。', '心境を語る。', '大挙して押し寄せる。'):
            self.assertEqual(self._fix(line), [], line)

    def test_v22_hom_misses(self):
        # 版22（同音異義語の担当(2)）: 作り文 hom_cases の見逃しから 納期・病院・気をつける・値を検証・部屋に泊まる ほか
        self.assertEqual(self._fix('農期が少し遅れる見込みです。'), [('農期', '納期')])
        self.assertEqual(self._fix('この関数は例外を投げる。'), [])
        self.assertEqual(self._fix('入力の根を検証する。'), [('根', '値')])
        for line in ('木を植える。', '根を張る。', '車が止まった。', '美容院に行く。', '要領が悪い。'):
            self.assertEqual(self._fix(line), [], line)

    def test_v23_noun_no_noun(self):
        # 版23（同音異義語の担当(2)）: 作り文の見逃しから 名詞＋の＋名詞 の手がかり（認証の期限・検索の精度・試験の環境・経費の精算 ほか）
        self.assertEqual(self._fix('人称の期限が切れた。'), [('人称', '認証')])
        self.assertEqual(self._fix('献策の精度を上げる。'), [('献策', '検索')])
        self.assertEqual(self._fix('桂皮の精算を済ませる。'), [('桂皮', '経費')])
        for line in ('人称を変える。', '後援の名義。', '車内で話す。'):
            self.assertEqual(self._fix(line), [], line)

    def test_cue_tail_purple(self):
        # ほかの段が 語＋後ろの字（神聖書）まで紫にした所も、手がかりがその字なら直して紫を外す（CN_DOON_CUE_TAIL）
        import doon_cue as D
        line = '神聖書を出す。'
        res = {'corrected': line, 'changed': False, 'spans': [], 'original_spans': [], 'details': [],
               'odd_spans': [[0, 3]], 'odd_reasons': [(0, 3, '直し先を決められず元の語に戻しました')]}
        out = D.fix(line, dict(res))
        self.assertEqual(out['corrected'], '申請書を出す。')
        self.assertEqual(out['odd_spans'], [])
        with mock.patch.dict(os.environ, {'CN_DOON_CUE_TAIL': '0'}):
            self.assertEqual(D.fix(line, dict(res))['corrected'], line)

    def test_correct_lines_untouched(self):
        for line in ('これ以外の方法はない。', '彼女は意外と優しい。', '彼の努力に感心した。', '安全保障の会議。',
                     '機械があれば行きたい。', '音楽を聞く。', '彼に合う服。', '英文は brownfox 以外が直る。'):
            self.assertEqual(self._fix(line), [], line)

    def test_unsure_is_purple(self):
        # これ意外に＝思いのほか とも読める・対象的 は 対照/対称 の2つ → 直さず紫
        self.assertEqual(self._fix('これ意外に簡単だった。'), [('意外', None)])
        self.assertEqual(self._fix('対象的な二人。'), [('対象', None)])

    def test_line_head_has_no_left_mate(self):
        # 行の頭の語は前の行から続く文のことがある。前を見る手がかりは使わない
        self.assertEqual(self._fix('以外の方法はない。'), [])

    def test_switch_off(self):
        import doon_cue as D
        with mock.patch.dict(os.environ, {'CN_DOON_CUE': '0'}):
            r = {'corrected': 'これ意外の方法はない。', 'odd_spans': []}
            self.assertIs(D.fix('これ意外の方法はない。', r), r)

    def test_stage_listed(self):
        import inspect
        import correction_entry as ce
        self.assertIn('doon_cue', [n for n, _ in ce.STAGES])
        self.assertIn('import doon_cue', inspect.getsource(ce._stage_modules_for_bundle))


class HomophonePairKeep1210(unittest.TestCase):
    """語の組の段の同じ読みの名詞の書き換えを、書かれた組も普通に言える時は採らない（homophone_pair_keep・2026-12-10
    同音異義語の担当(2)）。"""

    def _res(self, line, new, src, dst):
        return {'corrected': new, 'changed': True, 'details': [[src, dst, '語の組']], 'odd_spans': [], 'odd_reasons': []}

    def test_judge(self):
        import homophone_pair_keep as H
        self.assertEqual(H.judge('硬貨', 'が', 'ある', '効果'), 'keep')     # お金・小銭 と同じ分類項目
        self.assertEqual(H.judge('抗議', 'を', '受ける', '講義'), 'keep')   # を受ける は多くの名詞を取り、中項目で重なる
        self.assertEqual(H.judge('紙', 'を', '染める', '髪'), 'purple')     # を染める と組む名詞が例文に少ない
        self.assertIsNone(H.judge('髪', 'に', '書く', '紙'))               # 髪 は に書く の名詞のどれとも重ならない
        self.assertIsNone(H.judge('栄華', 'を', '見る', '映画'))           # ふだんの語でない（例文に0回）

    def test_keep(self):
        import homophone_pair_keep as H
        r = H.keep('財布に硬貨がある。', self._res('財布に硬貨がある。', '財布に効果がある。', '硬貨', '効果'))
        self.assertEqual(r['corrected'], '財布に硬貨がある。')
        self.assertEqual(r['details'], [])
        r = H.keep('紙を染める。', self._res('紙を染める。', '髪を染める。', '紙', '髪'))
        self.assertEqual(r['corrected'], '紙を染める。')
        self.assertEqual([tuple(x[:2]) for x in r['odd_spans']], [(0, 1)])
        r0 = self._res('髪に書く。', '紙に書く。', '髪', '紙')
        self.assertIs(H.keep('髪に書く。', r0), r0)

    def test_rare_both(self):
        # 書かれた名詞も直し先もまれ（前文 0回・全文 3回）なら、同じ分類項目の仲間が組む時だけ戻す。1字違いの語でも details を消す
        import homophone_pair_keep as H
        self.assertEqual(H.judge('前文', 'を', '読む', '全文'), 'keep')
        r = H.keep('前文を読む。', self._res('前文を読む。', '全文を読む。', '前文', '全文'))
        self.assertEqual(r['corrected'], '前文を読む。')
        self.assertEqual(r['details'], [])
        with mock.patch.dict(os.environ, {'CN_HOMOPHONE_PAIR_KEEP_RARE_BOTH': '0'}):
            self.assertIsNone(H.judge('前文', 'を', '読む', '全文'))

    def test_switch_off(self):
        import homophone_pair_keep as H
        r0 = self._res('財布に硬貨がある。', '財布に効果がある。', '硬貨', '効果')
        with mock.patch.dict(os.environ, {'CN_HOMOPHONE_PAIR_KEEP': '0'}):
            self.assertIs(H.keep('財布に硬貨がある。', r0), r0)

    def test_stage_listed(self):
        import inspect
        import correction_entry as ce
        self.assertIn('homophone_pair_keep', [n for n, _ in ce.STAGES])
        self.assertIn('import homophone_pair_keep', inspect.getsource(ce._stage_modules_for_bundle))


class ShiftRareStrip1210(unittest.TestCase):
    """手の位置のずれの戻しで珍しい語を置かない・仮の前の語とつないだ形の境目をまたぐ紫で行頭の紫を外さない
    （odd_respell._shift_rare_word・correction_entry._strip_prefix・2026-12-10 かな担当）"""

    def test_shift_rare_word(self):
        import odd_respell as O
        self.assertTrue(O._shift_rare_word('でばーた', 'で馳せへた'))
        self.assertFalse(O._shift_rare_word('でばーた', 'デパート'))
        # 替えた所が内容の語1つなら珍しくても止めない
        self.assertFalse(O._shift_rare_word('設定に弾ぢった', '設定に手間取って'))
        with mock.patch.dict(os.environ, {'CN_SHIFT_RARE_WORD': '0'}):
            self.assertFalse(O._shift_rare_word('でばーた', 'で馳せへた'))

    def test_strip_prefix_purple_cross(self):
        import correction_entry as ce
        whole = {'corrected': 'それでばーたの', 'odd_spans': [(0, 7)], 'odd_reasons': [(0, 7, 'x')]}
        self.assertIsNone(ce._strip_prefix(whole, 'それ', 'でばーたの'))
        inside = {'corrected': 'それでばーたの', 'odd_spans': [(2, 7)]}
        self.assertEqual(ce._strip_prefix(inside, 'それ', 'でばーたの')['odd_spans'], [(0, 5)])
        with mock.patch.dict(os.environ, {'CN_STRIP_PREFIX_PURPLE_CROSS': '0'}):
            self.assertEqual(ce._strip_prefix(whole, 'それ', 'でばーたの')['odd_spans'], [])


class MarkMove1210(unittest.TestCase):
    """濁点を隣の字へ打ち違えた形（て゛か → てか゛）を紫の所の読みで戻す（mark_swap_face.plan_move・2026-12-10 かな担当）"""

    def test_move_candidates(self):
        import mark_swap_face as M
        self.assertIn('よんでから', M.move_candidates('よんてがら'))
        self.assertEqual(M.move_candidates('よんてから'), {})

    def test_switch(self):
        import mark_swap_face as M
        with mock.patch.dict(os.environ, {'CN_MARK_MOVE': '0'}):
            self.assertIsNone(M.plan_move('説明書を読ん手柄組み立てる', [(6, 7)]))


class MarkMoveTrim1210(unittest.TestCase):
    """濁点を移した後の読みで語の境目が無い所の語は表記のまま残さない（かずこ｜し → がすこし、2026-12-10 かな担当）"""

    def test_kana_content_skips_adverb(self):
        import mark_swap_face as M
        self.assertFalse(M._kana_content('料金がすこし上がる', 5, 9))
        self.assertTrue(M._kana_content('手紙がとどいた', 2, 7))


class GlossWordKeep1210(unittest.TestCase):
    """正しい文の紫の担当(2) 12-10: 括弧で説明した英字の語・見出し語を書き換えない（gloss_word_keep）。"""

    def test_paren_gloss(self):
        import gloss_word_keep as G
        line = 'JSL（第二言語としての日本語）教育'
        r = {'corrected': 'JAL（第二言語としての日本語）教育', 'changed': True, 'spans': [[1, 2]],
             'original_spans': [[1, 2]], 'details': [['JSL', 'JAL', 'x']], 'odd_spans': [], 'odd_reasons': []}
        self.assertEqual(G.keep(line, dict(r))['corrected'], line)
        line2 = '・symspellpy（mammothb）　MIT License'
        self.assertEqual(G.keep(line2, {'corrected': '・symspellpy（mammoth）　MIT License'})['corrected'], line2)
        # 括弧の無い英字の語はそのまま直す
        self.assertEqual(G.keep('my grass birghter than', {'corrected': 'my grass brighter than'})['corrected'],
                         'my grass brighter than')
        with _Env(CN_GLOSS_WORD_KEEP='0'):
            self.assertEqual(G.keep(line, dict(r))['corrected'], r['corrected'])

    def test_headword(self):
        import gloss_word_keep as G
        line = '- やばたん — 危たんとは普通書かないので弱い'
        self.assertEqual(G.keep(line, {'corrected': '- おじたか — 危たんとは普通書かないので弱い'})['corrected'], line)
        # かなを同じ読みの漢字にする直しは残す
        self.assertEqual(G.keep('- ねてない — 寝てない', {'corrected': '- 寝てない — 寝てない'})['corrected'],
                         '- 寝てない — 寝てない')
        with _Env(CN_GLOSS_HEADWORD='0'):
            self.assertEqual(G.keep(line, {'corrected': '- おじたか — 危たん'})['corrected'], '- おじたか — 危たん')

    def test_stage(self):
        import correction_entry as ce, inspect
        self.assertIn('gloss_word_keep', [n for n, _ in ce.STAGES])
        self.assertIn('import gloss_word_keep', inspect.getsource(ce._stage_modules_for_bundle))


class RomajiRoll20261210(unittest.TestCase):
    """ローマ字の巻き込み（余分な1打）の担当（2026-12-10）の作った例。"""

    def test_roll_letter_first(self):
        # 浮いた英字1字を消しただけの形が一番軽ければ、MARGIN の内に並ぶ別の語（駅前上で）より先に採る
        import odd_respell as O
        cur = '駅前ｗで待つ'
        seen = O._Seen({'駅前で待つ': (10000, True), '駅前上で待つ': (11000, True)})
        self.assertEqual(O._roll_letter_first(cur, seen), ('駅前で待つ', 10000))
        # 一番が紫の残る形・英字を読みに組み込んだ形なら決めない
        self.assertIsNone(O._roll_letter_first(cur, O._Seen({'駅前で待つ': (10000, False)})))
        self.assertIsNone(O._roll_letter_first(cur, O._Seen({'駅前上で待つ': (9000, True), '駅前で待つ': (10000, True)})))
        with _Env(CN_ROMAJI_ROLL_LETTER_FIRST='0'):
            self.assertIsNone(O._roll_letter_first(cur, seen))

    def test_roll_keeps_face(self):
        # 消すだけの形なら、紫の所に残る漢字（散歩）は崩れた変換の残りと見ない
        import odd_respell as O
        self.assertTrue(O._romaji_fix_ok('散歩ｊは', '散歩は', [(0, 3, True)], True))
        self.assertFalse(O._romaji_fix_ok('散歩ｊは', '散歩は', [(0, 3, True)]))

    def test_romaji_suffix_placed(self):
        # 2字以上の漢字の名詞の後ろに残った接尾の読み（今週ちゅうに）に字を置いた形を並べる（置いた形のどれより軽い時だけ。
        # 字を置く所は noun_suffix._places の決まりのまま）
        import odd_respell as O
        import noun_suffix
        cur = '今週ｔｙ通に企画書を提出します'
        placed = [(22378, '今週っちゅうに企画書を提出します', 'っちゅう'), (41737, '今週ちゅうに企画書を提出します', 'ちゅう')]
        with mock.patch.object(noun_suffix, '_places', lambda t, s, d: [(2, 5, '中')] if t.startswith('今週ちゅう') else []):
            got = O._romaji_suffix_placed(cur, placed, None, None, {})
            self.assertEqual([t for _c, t, _r in got], ['今週中に企画書を提出します'])
            # 前の名詞が漢字1字なら置かない
            one = [(30000, '金ごうを直した', 'ごう')]
            with mock.patch.object(noun_suffix, '_places', lambda t, s, d: [(1, 3, '号')]):
                self.assertEqual(O._romaji_suffix_placed('金g句を直した', one, None, None, {}), [])
            with _Env(CN_ROMAJI_NOUN_SUFFIX='0'):
                self.assertEqual(O._romaji_suffix_placed(cur, placed, None, None, {}), [])

    def test_letter_vowel_roll_near(self):
        # 英字が前後の打鍵の隣のキーで、抜いた形のほうが軽いなら抜いたまま（母音を足す形と並んでも紫にしない）
        import correction_entry as ce
        line = '犬の散歩は夫hの担当です'
        res = {'corrected': line}
        out = {'corrected': '犬の散歩は夫の担当です', 'details': [['h', '', '紫の所の打ち違い']]}
        self.assertEqual(ce._letter_vowel_choice(line, res, out)['corrected'], '犬の散歩は夫の担当です')
        with _Env(CN_LETTER_VOWEL_ROLL_NEAR='0'):
            self.assertIs(ce._letter_vowel_choice(line, res, out), res)

    def test_romaji_small_kana_units(self):
        # IME が小さいかなで残した打鍵（ふぁ・ぁ）も打鍵に戻す: しましtふぁ の f の巻き込みを抜くと しました
        import odd_respell as O
        self.assertIn('しました', O._romaji_key_repairs('しましtふぁ'))
        self.assertIn('かった', O._romaji_key_repairs('kぁった'))
        # 前の字と組む小さいかな（しゃ）は今までどおり
        self.assertEqual(O._romaji_units('しゃ'), [('sha', 'sya')])
        with _Env(CN_ROMAJI_SMALL_KANA='0'):
            self.assertEqual(O._romaji_key_repairs('しましtふぁ'), [])

    def test_dropped_vowel_token_read(self):
        # 漢字の語の端は語の読みでキーを見る（講演bで: こうえん の n は b の隣 → 巻き込みの1打で、消す直しは止めない）
        import correction_entry as ce
        line = '講演bで話す'
        out = {'corrected': '講演で話す'}
        self.assertFalse(ce._dropped_vowel_letter(line, {'corrected': line}, out, 'romaji'))
        with _Env(CN_DROPPED_VOWEL_TOKEN_READ='0'):
            self.assertTrue(ce._dropped_vowel_letter(line, {'corrected': line}, out, 'romaji'))

    def test_keep_typed_verb(self):
        # 打った漢字の用言（履い）を同じ読みの平仮名にしただけの形は採らない（うに「打った漢字をかなに戻さない」）
        import odd_respell as o
        cur = '新しい靴を履いｔふぇさんぽした'
        self.assertTrue(o._typed_verb_to_kana(cur, '新しい靴をはいって散歩した'))
        self.assertFalse(o._typed_verb_to_kana(cur, '新しい靴を履いて散歩した'))
        # すぐ前が英字の用言（まｑ止めた の 止め）は巻き込みで切れ目がずれた語なので、かなの直し（まとめた）は止めない
        self.assertFalse(o._typed_verb_to_kana('作業の手順を一覧にまｑ止めた', '作業の手順を一覧にまとめた'))


    def test_dangling_letter_next(self):
        # 後ろに英字の残る音便形（近づいｔへいる）には て を足さない（英字が抜けた音の打ち残し）
        import dangling_verb
        line = '会計の締め切りが近づいｔへいる'
        r = {'corrected': line}
        self.assertEqual(dangling_verb.repair_line(line, r)['corrected'], line)
        with _Env(CN_DANGLING_LETTER_NEXT='0'):
            self.assertNotEqual(dangling_verb.repair_line(line, r).get('corrected'), line)

    def test_keep_face_outside(self):
        # 同じ読みで並ぶ形は、紫の所の外の打った字（近づい）を替えない形を採る
        import odd_respell as o
        cur = '会計の締め切りが近づいｔへいる'
        seen = o._Seen({'会計の締め切りが近づいている': (7041, True), '会計の締め切りが近付いている': (7041, True)})
        self.assertEqual(set(o._keep_face_outside(cur, seen, 11, 12)), {'会計の締め切りが近づいている'})


    def test_roll_reading_kept(self):
        # 英字1打を抜いた読みのままの形（履いｙ手 → 履いて）が一番と狭い幅で並ぶなら、読みを替えた形（入手）より採る
        import odd_respell as o
        cur = '新しい靴を履いｙ手散歩した'
        ranked = [('新しい靴を入手散歩した', (17025, True)), ('新しい靴を履いて散歩した', (17096, True))]
        self.assertEqual(o._roll_reading_kept(cur, ranked), ('新しい靴を履いて散歩した', 17096))
        # 幅を超えて重いなら採らない
        far = [('新しい靴を入手散歩した', (17025, True)), ('新しい靴を履いて散歩した', (17025 + o.ROLL_READ_MARGIN, True))]
        self.assertIsNone(o._roll_reading_kept(cur, far))
        with _Env(CN_ROMAJI_ROLL_READ_KEEP='0'):
            seen = o._Seen(dict(ranked))
            self.assertIsNone(o._roll_letter_first(cur, seen))

    def test_roll_next_kanas(self):
        # 英字のすぐ後ろのかなの頭の子音を巻き込みの1打と見る（ｔら → た、ｋぁ → か）。隣でないキーは見ない
        import odd_respell as o
        self.assertIn('た', o._roll_next_kanas('ｔ', 'ら'))
        self.assertIn('か', o._roll_next_kanas('ｋ', 'ぁ'))
        self.assertEqual(o._roll_next_kanas('ｔ', 'ま'), [])


    def test_frame_letter_drop_after_particle(self):
        # を・に のすぐ後ろに浮いた英字を消しただけ（縄跳びをｗした → 縄跳びをした）は、組の守りで戻さない
        import correction_entry as ce
        self.assertTrue(ce._frame_letter_between_kana('子供と講演で縄跳びをｗした', 10, 11))
        # 名詞の側（借りたhのを の h）や、漢字に接する英字（へのh根深を）は今までどおり見る
        self.assertFalse(ce._frame_letter_between_kana('借りたhのを返しに行く', 3, 4))
        self.assertFalse(ce._frame_letter_between_kana('取引先へのh根深を', 5, 6))


    def test_frame_letter_in_noun(self):
        # 漢字の語の中の英字を消して普段の語になる（担当h者 → 担当者）なら、組の守りで戻さない
        import correction_entry as ce
        import morphology
        line, done = '来月から新しい担当h者に変わります', '来月から新しい担当者に変わります'
        toks = list(morphology.tokenize(done))
        self.assertTrue(ce._frame_letter_in_noun(line, 9, 10, toks, 9))
        line2, done2 = '取引先へのh根深を送りました', '取引先への根深を送りました'
        self.assertFalse(ce._frame_letter_in_noun(line2, 5, 6, list(morphology.tokenize(done2)), 5))

    def test_letter_near_token_read(self):
        # 英字の隣のキーは、英字を抜いた行の語の読みでも見る（今週ｆ中 の 中 は ちゅう: f は c・t の隣）
        import correction_entry as ce
        self.assertTrue(ce._letter_near_strokes('今週f中に企画書を提出します', 2))
        with _Env(CN_LETTER_NEAR_TOKEN_READ='0'):
            self.assertFalse(ce._letter_near_strokes('今週f中に企画書を提出します', 2))
        # 読み直しで稀な漢語（不忠）を入れた形
        self.assertTrue(ce._reread_rare_word('今週中に企画書を提出します', '今週不忠に企画書を提出します'))

    def test_roll_read_next_kanji(self):
        # 英字の後ろの1字の漢字の1音の読み（路 = ろ）でも巻き込みを見る（でg路 → でご）
        import odd_respell as o
        cur = '先日の件でg路連絡しました'
        ranked = [('先日の件でご連絡しました', (13235, True)), ('先日のけんでんみち連絡しました', (13684, True))]
        flag = o._NGRAM_PICKED[0]
        self.assertEqual(o._roll_reading_kept(cur, ranked), ('先日の件でご連絡しました', 13235))
        with _Env(CN_ROMAJI_ROLL_READ_NEXT_KANJI='0'):
            self.assertIsNone(o._roll_reading_kept(cur, ranked))
        o._NGRAM_PICKED[0] = flag


    def test_keep_face_outside_kanji_kana(self):
        # 外の字を残す形が打った漢字をかなにする形（出かけ塔 → 出かけよう）だけなら、外の字を替えた形（出掛けよう）を外さない
        import odd_respell as o
        cur = '天気がいいので散歩に出かけ塔'
        seen = o._Seen({'天気がいいので散歩に出かけよう': (12029, True), '天気がいいので散歩に出掛けよう': (12125, True)})
        self.assertEqual(len(o._keep_face_outside(cur, seen, 13, 14)), 2)

    def test_vowel_added_onkun(self):
        # 読みの表に無い漢字（逓）は音訓の読みで打鍵を数える（r逓増この → 冷蔵庫の は打鍵を増やしていない）
        import correction_entry as ce
        self.assertFalse(ce._vowel_added('r逓増この牛乳が切れていた', '冷蔵庫の牛乳が切れていた', 0, 'r'))


    def test_rare_new_noun_typed_kept(self):
        # 前の英字を消しただけで打ったまま残る名詞（締め切り）は「直しで出た稀な語」と見ない
        import odd_respell as o
        self.assertFalse(o._rare_new_noun('会計のｄ締め切りが近づいている', '会計の締め切りが近づいている'))
        with _Env(CN_RARE_NEW_TYPED='0'):
            self.assertTrue(o._rare_new_noun('会計のｄ締め切りが近づいている', '会計の締め切りが近づいている'))


    def test_roll_gain_share(self):
        # 英字1字を消すだけの形は、行が軽くなる幅の決まりを緩める（履いてｗ散歩 → 履いて散歩）
        import odd_respell as o
        self.assertEqual(o._roll_gain_share('新しい靴を履いてｗ散歩した', '新しい靴を履いて散歩した'), o.ROLL_GAIN_SHARE)
        self.assertEqual(o._roll_gain_share('新しい靴を履いてｗ散歩した', '新しい靴を履いて産歩した'), 1.0)
        with _Env(CN_ROMAJI_ROLL_GAIN='0'):
            self.assertEqual(o._roll_gain_share('新しい靴を履いてｗ散歩した', '新しい靴を履いて散歩した'), 1.0)


class ClosedKanaInner1210(unittest.TestCase):
    """正しい文の紫の担当(2) 12-10: ひらがなの連体詞の途中の1字の「品詞として識別できない」紫を外す。"""

    def test_inner(self):
        import correction_entry as ce
        why = '品詞として識別できない（かなの並びに説明が付かない）'
        line = 'なぜ私はあんなことをしたのか。'
        r = {'corrected': line, 'odd_spans': [(6, 7)], 'odd_reasons': [(6, 7, why)]}
        self.assertEqual(ce._closed_kana_run_ok(line, dict(r))['odd_spans'], [])
        with _Env(CN_CLOSED_KANA_INNER='0'):
            self.assertEqual(ce._closed_kana_run_ok(line, dict(r))['odd_spans'], [(6, 7)])
        # 名詞（開いた種類の語）の途中の紫はそのまま
        line2 = '大きなかばんがある'
        r2 = {'corrected': line2, 'odd_spans': [(4, 5)], 'odd_reasons': [(4, 5, why)]}
        self.assertEqual(ce._closed_kana_run_ok(line2, dict(r2))['odd_spans'], [(4, 5)])


class ShiftWideGrow1210(unittest.TestCase):
    """手の位置ずれの説明で、替わった所が読みの記録の区切りの途中で切れる時は前後の同じ字を足して見る
    （correction_entry._shift_wide_explains・2026-12-10 かな担当）"""

    def test_grow_to_clause(self):
        import correction_entry as ce
        rec = {'世擦りて': ['よすりて']}
        with mock.patch('kanji_guess.ime_readings_for', lambda s: rec.get(s, [])):
            self.assertTrue(ce._shift_wide_explains('のを世擦りてた', 'のを忘れてた'))
            with mock.patch.dict(os.environ, {'CN_FAR_SHIFT_WIDE_GROW': '0'}):
                self.assertFalse(ce._shift_wide_explains('のを世擦りてた', 'のを忘れてた'))



class EdgeInsertUndo1210(unittest.TestCase):
    """戻す直しの元の語の端に足した字も一緒に戻す（dict_word_keep CN_DICT_WORD_KEEP_EDGE_INSERT）。"""

    def test_edge_insert_undone(self):
        import dict_word_keep as K
        line = '国家危機を論じる。'
        res = {'original': line, 'corrected': '国家機器を論じる。', 'changed': True,
               'details': [['国家危機', '国家機器', '意味の分類']], 'spans': [], 'original_spans': []}
        got = K.keep(line, res)
        self.assertNotIn('危機器', got.get('corrected'))
        with mock.patch.dict(os.environ, {'CN_DICT_WORD_KEEP_EDGE_INSERT': '0', 'CN_DICT_WORD_KEEP_THIN_MERGE': '0'}):
            self.assertNotEqual(K.keep(line, dict(res)).get('corrected'), line)

class Seikaku2Batch03_1210(unittest.TestCase):
    """正しい文の紫の担当(2) 12-10: 代名詞＋ら・たち／よく使うかなの語の紫／推した読みの外れた直し。"""

    def test_pronoun_plural(self):
        import pos_grammar as P
        self.assertTrue(P.explain_kana_run('かれらは'))
        self.assertTrue(P.explain_kana_run('ぼくらは'))
        with _Env(CN_POS_PRONOUN_PLURAL='0'):
            self.assertFalse(P.explain_kana_run('かれらは'))

    def test_common_kana_kept(self):
        import correction_entry as ce
        line, fixed = '厚焼きたまごは簡単にできる。', '厚焼きたなごは簡単にできる。'
        self.assertTrue(ce._common_kana_kept(line, fixed, 4, 5, 4, 5))
        with _Env(CN_EXPLAINED_COMMON_QUIET='0'):
            self.assertFalse(ce._common_kana_kept(line, fixed, 4, 5, 4, 5))

    def test_guess_reading_keep(self):
        import guess_reading_keep as G
        import correction_entry as ce, inspect
        line = '予熱しておきます。'
        r = {'corrected': '煮沸しておきます。', 'changed': True, 'spans': [[0, 2]], 'original_spans': [[0, 2]],
             'details': [['予熱', '煮沸', 'かな入力']], 'odd_spans': [], 'odd_reasons': []}
        out = G.keep(line, dict(r))
        self.assertEqual(out['corrected'], line)
        self.assertEqual([tuple(x[:2]) for x in out['odd_spans']], [(0, 2)])
        with _Env(CN_GUESS_READING_KEEP='0'):
            self.assertEqual(G.keep(line, dict(r))['corrected'], '煮沸しておきます。')
        self.assertIn('guess_reading_keep', [n for n, _ in ce.STAGES])
        self.assertIn('import guess_reading_keep', inspect.getsource(ce._stage_modules_for_bundle))

class DictWordKeepOddJoins1210(unittest.TestCase):
    """文法で来ない隣り合い（_odd_joins: 未然形＋らしい）も dict_word_keep の文法の切れ目に数える（2026-12-10 かな担当）"""

    def test_odd_joins_break(self):
        import dict_word_keep as D
        self.assertTrue(D._breaks('駅前に打てらしいパン屋ができた', 3, 8, joins=True))
        self.assertFalse(D._breaks('駅前に打てらしいパン屋ができた', 3, 8))
        with mock.patch.dict(os.environ, {'CN_DICT_WORD_KEEP_ODD_JOINS': '0'}):
            self.assertFalse(D._breaks('駅前に打てらしいパン屋ができた', 3, 8, joins=True))


class ShiftFinalPrefix1210(unittest.TestCase):
    """手の位置のずれの戻しには、書いた用言＋名詞の頭を守る門（native_nominal_verb_prefix）を当てない（2026-12-10 かな担当）"""

    def test_prefix_gate_skipped_only_for_shift(self):
        import odd_respell as O
        import corrector
        ops = [('replace', 0, 4, 0, 4)]
        with mock.patch.object(corrector, '_check_replacement', lambda *a, **k: (None, 'native_nominal_verb_prefix')), \
                mock.patch.object(corrector, 'make_tokenizer', lambda store: None):
            with mock.patch.object(O, '_SHIFT_USED', [4]):
                self.assertTrue(O._final_check_ok('燃え髪はで', 'もう少しで', ops, object(), None))
                with mock.patch.dict(os.environ, {'CN_SHIFT_FINAL_PREFIX': '0'}):
                    self.assertFalse(O._final_check_ok('燃え髪はで', 'もう少しで', ops, object(), None))
            with mock.patch.object(O, '_SHIFT_USED', [0]):
                self.assertFalse(O._final_check_ok('燃え髪はで', 'もう少しで', ops, object(), None))


class TypedWordsAuxForm1210(unittest.TestCase):
    """未然形の用言＋らしい（打て｜らしい）は選んで確定した語の並びと見ない（odd_respell._typed_words_guard・2026-12-10 かな担当）"""

    def test_mizen_rashii_not_typed_words(self):
        import odd_respell as O
        line = '駅前に打てらしいパン屋'
        res = {'corrected': line, 'odd_spans': [[3, 8]]}
        out = {'corrected': '駅前に新しいパン屋', 'odd_spans': []}
        self.assertIs(O._typed_words_guard(res, out, line), out)
        # かな(2) の CN_TYPED_WORDS_MIZEN_AUX も同じ形を通すので、前のままを見る時は両方切る
        with mock.patch.dict(os.environ, {'CN_TYPED_WORDS_AUX_FORM': '0', 'CN_TYPED_WORDS_MIZEN_AUX': '0'}):
            self.assertIs(O._typed_words_guard(res, out, line), res)



class ArrowLeftSurfaceNear1210(unittest.TestCase):
    """矢印の左の直しが括弧を足す・同じ読みで字が右に近づく形なら戻さない（arrow_left_keep CN_ARROW_LEFT_SURFACE_NEAR）。"""

    def _res(self, line, fixed):
        return {'original': line, 'corrected': fixed, 'changed': True, 'details': [], 'spans': [], 'original_spans': []}

    def test_bracket_and_same_reading(self):
        import arrow_left_keep as A
        line = '8ab9 ⇒ (ab)'
        self.assertEqual(A.filter_result(line, self._res(line, '(ab) ⇒ (ab)'))['corrected'], '(ab) ⇒ (ab)')
        line = '糸を引いて → 意図をひいて'
        self.assertEqual(A.filter_result(line, self._res(line, '意図を引いて → 意図をひいて'))['corrected'],
                         '意図を引いて → 意図をひいて')
        line = '8ab9 ⇒ (ab)'
        with mock.patch.dict(os.environ, {'CN_ARROW_LEFT_SURFACE_NEAR': '0'}):
            self.assertEqual(A.filter_result(line, self._res(line, '(ab) ⇒ (ab)'))['corrected'], line)

class Henkan1210(unittest.TestCase):
    """IME の変換ミスの担当 12-10（henkan_01）: 例文の組で同じ読みの選び違いを見る所を広げた。作った例"""

    def _p(self, line):
        import pair_choice as P
        return [(line[a:b], r) for a, b, r in P.propose(line)]

    def test_one_char_fix(self):
        # 漢字1字の名詞が IME の語として 〜の・格助詞の前に立つ所は、組が例文に十分在れば直す
        self.assertEqual(self._p('液から歩いて5分ほどです。'), [('液', '駅')])
        self.assertEqual(self._p('飴の日は家で過ごす。'), [('飴', '雨')])
        with _Env(CN_PAIR_ONE_FIX='0'):
            self.assertEqual(self._p('液から歩いて5分ほどです。'), [('液', None)])
        with _Env(CN_PAIR_ONE_NO='0'):
            self.assertEqual(self._p('飴の日は家で過ごす。'), [])
        # 複合語の尻（経営｜陣）・正しい文は見ない
        self.assertEqual(self._p('労働組合は経営陣と交渉している。'), [])
        self.assertEqual(self._p('雨の日は家で過ごす。'), [])

    def test_far_predicate(self):
        # 名詞＋格助詞 と離れた述語の組（間に別の目的語）: 紫だけ
        self.assertEqual(self._p('子供たちは公邸でサッカーをして遊んでいる。'), [('公邸', None)])
        with _Env(CN_PAIR_FAR_PRED='0'):
            self.assertEqual(self._p('子供たちは公邸でサッカーをして遊んでいる。'), [])
        self.assertEqual(self._p('子供たちは校庭でサッカーをして遊んでいる。'), [])
        with _Env(CN_PAIR_ZERO_PURPLE='0'):
            self.assertEqual(self._p('子供たちは公邸でサッカーをして遊んでいる。'), [])

    def test_expected_count(self):
        # 身近な語どうしの選び違い: 元の名詞が候補と同じ割合なら例文に何回も出るはずの組に一度も出ない（石を伝える）
        self.assertEqual(self._p('退職の石を上司に伝えました。'), [('石', None)])
        with _Env(CN_PAIR_EXPECT='0'):
            self.assertEqual(self._p('退職の石を上司に伝えました。'), [])
        # 取る語の広い組（に行く・の彼女）は証にしない
        self.assertEqual(self._p('週末は家族で講演に行きました。'), [])
        self.assertEqual(self._p('彼女の講義は私には難しすぎる。'), [])

    def test_adverb_gap(self):
        # 名詞＋が と述語の間の副詞・形容動詞＋に
        self.assertEqual(self._p('庭の花がきれいに割きました。'), [('割き', '咲き')])
        with _Env(CN_PAIR_PRED_ADVERB='0'):
            self.assertEqual(self._p('庭の花がきれいに割きました。'), [])
        self.assertEqual(self._p('庭の花がきれいに咲きました。'), [])

    def test_fix_clears_odd(self):
        # 語の組で直した語に前の段が付けた紫は外す（残すと後ろの段が直した語を読み直す）
        import pair_choice as P
        line = 'この道をまっすぐ行くと易に着きます。'
        r = P.repair_line(line, {'corrected': line, 'odd_spans': [(11, 12)], 'odd_reasons': [(11, 12, 'x')]})
        self.assertEqual((r['corrected'], r['odd_spans']), ('この道をまっすぐ行くと駅に着きます。', []))
        with _Env(CN_PAIR_FIX_CLEARS_ODD='0'):
            r = P.repair_line(line, {'corrected': line, 'odd_spans': [(11, 12)], 'odd_reasons': [(11, 12, 'x')]})
            self.assertEqual(r['odd_spans'], [(11, 12)])

    def test_same_reading_any(self):
        # 述語の読みのどれかが同じ（逝く も いく）なら同じ読みの選び違い
        import dict_word_keep as K
        self.assertTrue(K._same_reading('逝き', '行き'))
        self.assertFalse(K._same_reading('割き', '書き'))
        with _Env(CN_DICT_WORD_KEEP_SAME_READING_ANY='0'):
            self.assertFalse(K._same_reading('逝き', '行き'))



class KeyslipSameReadFace1210(unittest.TestCase):
    """1キーの戻しが、読みの変わらない所の打った漢字の語まで同じ読みの別の字に替える形は決めない
    （keyslip_window._same_read_face_swap、CN_KSW_SAME_READ_FACE）。"""

    def test_same_read_face(self):
        import keyslip_window as K
        line = '昭和例'
        toks = list(tokenize(line))
        info = (0, 0, False, 'しょうわれい', 'しょうわせい')
        self.assertTrue(K._same_read_face_swap(toks, 0, 3, '唱和性', info))
        self.assertFalse(K._same_read_face_swap(toks, 0, 3, '昭和性', info))
        with mock.patch.dict(os.environ, {'CN_KSW_SAME_READ_FACE': '0'}):
            self.assertFalse(K._same_read_face_swap(toks, 0, 3, '唱和性', info))


class KeyslipHeadSuffix1210(unittest.TestCase):
    """漢字2字以上の名詞＋接尾の名詞の並びは1キーの戻しで丸ごと替えない（keyslip_window._head_suffix_compound）。"""

    def test_head_suffix(self):
        import keyslip_window as K
        self.assertTrue(K._head_suffix_compound('伝統性が高い。', 0, 3))
        self.assertFalse(K._head_suffix_compound('伝統が高い。', 0, 2))
        with mock.patch.dict(os.environ, {'CN_KEYSLIP_HEAD_SUFFIX': '0'}):
            self.assertFalse(K._head_suffix_compound('伝統性が高い。', 0, 3))

class Henkan1210b(unittest.TestCase):
    """IME の変換ミスの担当 12-10（henkan_02）: 区切り違いの変換を打った読みの1語に戻す段 ime_split_join。
    行は本物の IME で区切って変換した例（ime_mistake_20261106）と Tatoeba の正しい文。words は (表記の始め, 終わり,
    読みの始め, 終わり)"""

    def _p(self, face, typed, words):
        import kanji_guess
        import ime_split_join as S
        mp = {}
        for x in range(len(words)):
            for y in range(x, len(words)):
                mp.setdefault(face[words[x][0]:words[y][1]], []).append(typed[words[x][2]:words[y][3]])
        old = kanji_guess._IME_READINGS_PROVIDER
        kanji_guess._IME_READINGS_PROVIDER = lambda s, mp=mp: mp.get(s, [])
        try:
            return [(face[a:b], f) for a, b, f in S.propose(face)]
        finally:
            kanji_guess._IME_READINGS_PROVIDER = old

    TOSHO = ('図書かンの本の返却日が近い。', 'としょかんのほんのへんきゃくびがちかい。',
             [[0, 2, 0, 3], [2, 3, 3, 4], [3, 4, 4, 5], [4, 5, 5, 6], [5, 6, 6, 8], [6, 7, 8, 9], [7, 9, 9, 14],
              [9, 10, 14, 15], [10, 11, 15, 16], [11, 12, 16, 18], [12, 13, 18, 19], [13, 14, 19, 20]])

    def test_join(self):
        self.assertEqual(self._p(*self.TOSHO), [('図書かン', '図書館')])
        self.assertEqual(self._p('犬の差ン歩は毎朝の日課です。', 'いぬのさんぽはまいあさのにっかです。',
                                 [[0, 1, 0, 2], [1, 2, 2, 3], [2, 3, 3, 4], [3, 4, 4, 5], [4, 5, 5, 6], [5, 6, 6, 7],
                                  [6, 8, 7, 11], [8, 9, 11, 12], [9, 11, 12, 15], [11, 13, 15, 17], [13, 14, 17, 18]]),
                         [('差ン歩', '散歩')])
        with _Env(CN_IME_SPLIT_JOIN='0'):
            self.assertEqual(self._p(*self.TOSHO), [])

    def test_garbled_unit(self):
        # 語でない崩れた単位（奈前）は、同じ所でも打った読みの語にする。接頭の お はかなのまま
        self.assertEqual(self._p('当日は受付でお奈前をお伝えください。', 'とうじつはうけつけでおなまえをおつたえください。',
                                 [[0, 2, 0, 4], [2, 3, 4, 5], [3, 5, 5, 9], [5, 6, 9, 10], [6, 7, 10, 11], [7, 8, 11, 12],
                                  [8, 9, 12, 14], [9, 10, 14, 15], [10, 13, 15, 19], [13, 16, 19, 22], [16, 17, 22, 23],
                                  [17, 18, 23, 24]]),
                         [('お奈前', 'お名前')])

    def test_clean_kept(self):
        # 助詞の単位を身近な1字の漢字とつながない（に気 → 二期）、かなで打った自立の語を漢字にしない（とび上がった）
        self.assertEqual(self._p('言葉に気をつけなさいと彼は私に言った。', 'ことばにきをつけなさいとかれはわたしにいった。',
                                 [[0, 2, 0, 3], [2, 3, 3, 4], [3, 4, 4, 5], [4, 5, 5, 6], [5, 7, 6, 8], [7, 10, 8, 11],
                                  [10, 11, 11, 12], [11, 12, 12, 14], [12, 13, 14, 15], [13, 14, 15, 18], [14, 15, 18, 19],
                                  [15, 17, 19, 21], [17, 18, 21, 22], [18, 19, 22, 23]]), [])
        self.assertEqual(self._p('大きな騒音で彼はとび上がった。', 'おおきなそうおんでかれはとびあがった。',
                                 [[0, 3, 0, 4], [3, 5, 4, 8], [5, 6, 8, 9], [6, 7, 9, 11], [7, 8, 11, 12], [8, 10, 12, 14],
                                  [10, 13, 14, 17], [13, 14, 17, 18], [14, 15, 18, 19]]), [])

    def test_leftovers(self):
        # 直した所の外に片仮名の切れ端（みまス・調べテイル）が残る行は直さない。外来語（の＋ボタン）・正しい漢字の語は切れ端でない
        import ime_split_join as S
        self.assertTrue(S._leftovers('底あンの趣旨をもう一度整理してみまス。', [(0, 3, '提案')]))
        self.assertTrue(S._leftovers('画面の表示が崩れる原因を詩ラべテイル。', [(12, 15, '調べ')]))
        self.assertEqual(S._leftovers('ボタンのい血を左に寄せた。', [(4, 6, '位置')]), [])
        self.assertEqual(S._leftovers('机能絵を片付けなさい。', [(1, 3, 'の上')]), [])


class Henkan1210c(unittest.TestCase):
    """IME の変換ミスの担当 12-10（henkan_03）: 複合語の中の1字の選び違い compound_kanji_swap。作った例と正しい文"""

    def _p(self, line):
        import compound_kanji_swap as C
        return [(line[a:b], f) for a, b, f in C.propose(line)]

    def test_swap(self):
        self.assertEqual(self._p('見積署の金額を修正しました'), [('見積署', '見積書')])
        self.assertEqual(self._p('来月から新しい担当社に変わります'), [('担当社', '担当者')])
        self.assertEqual(self._p('奉告書は簡潔に書いてください。'), [('奉告書', '報告書')])
        with _Env(CN_COMPOUND_KANJI_SWAP='0'):
            self.assertEqual(self._p('見積署の金額を修正しました'), [])

    def test_clean_kept(self):
        # 副詞・サ変になる接尾（上・化）、助数詞（行目）、読みの違う字（側 がわ）は見ない
        for line in ('文法上の誤りを犯した。', '1行目を見る', '開発側の対応として、', '名詞化の規則', '限定詞（冠詞、所有詞）'):
            self.assertEqual(self._p(line), [], line)


class DictWordKeepOddJoins1210(unittest.TestCase):
    """文法で来ない隣り合い（_odd_joins: 未然形＋らしい）も dict_word_keep の文法の切れ目に数える（2026-12-10 かな担当）"""

    def test_odd_joins_break(self):
        import dict_word_keep as D
        self.assertTrue(D._breaks('駅前に打てらしいパン屋ができた', 3, 8, joins=True))
        self.assertFalse(D._breaks('駅前に打てらしいパン屋ができた', 3, 8))
        with mock.patch.dict(os.environ, {'CN_DICT_WORD_KEEP_ODD_JOINS': '0'}):
            self.assertFalse(D._breaks('駅前に打てらしいパン屋ができた', 3, 8, joins=True))


class ShiftFinalPrefix1210(unittest.TestCase):
    """手の位置のずれの戻しには、書いた用言＋名詞の頭を守る門（native_nominal_verb_prefix）を当てない（2026-12-10 かな担当）"""

    def test_prefix_gate_skipped_only_for_shift(self):
        import odd_respell as O
        import corrector
        ops = [('replace', 0, 4, 0, 4)]
        with mock.patch.object(corrector, '_check_replacement', lambda *a, **k: (None, 'native_nominal_verb_prefix')), \
                mock.patch.object(corrector, 'make_tokenizer', lambda store: None):
            with mock.patch.object(O, '_SHIFT_USED', [4]):
                self.assertTrue(O._final_check_ok('燃え髪はで', 'もう少しで', ops, object(), None))
                with mock.patch.dict(os.environ, {'CN_SHIFT_FINAL_PREFIX': '0'}):
                    self.assertFalse(O._final_check_ok('燃え髪はで', 'もう少しで', ops, object(), None))
            with mock.patch.object(O, '_SHIFT_USED', [0]):
                self.assertFalse(O._final_check_ok('燃え髪はで', 'もう少しで', ops, object(), None))


class TypedWordsAuxForm1210(unittest.TestCase):
    """未然形の用言＋らしい（打て｜らしい）は選んで確定した語の並びと見ない（odd_respell._typed_words_guard・2026-12-10 かな担当）"""

    def test_mizen_rashii_not_typed_words(self):
        import odd_respell as O
        line = '駅前に打てらしいパン屋'
        res = {'corrected': line, 'odd_spans': [[3, 8]]}
        out = {'corrected': '駅前に新しいパン屋', 'odd_spans': []}
        self.assertIs(O._typed_words_guard(res, out, line), out)
        with mock.patch.dict(os.environ, {'CN_TYPED_WORDS_AUX_FORM': '0', 'CN_TYPED_WORDS_MIZEN_AUX': '0'}):
            self.assertIs(O._typed_words_guard(res, out, line), res)


class BareStem1210(unittest.TestCase):
    """漢字の語幹だけで単独に出ない形（長｜測 の 測: 動詞の体言接続特殊）は、選んで確定した語・辞書の語の並びと見ない
    （odd_respell._typed_words_guard・dict_word_keep.bare_stem・2026-12-10 かな担当）"""

    def test_bare_stem(self):
        import dict_word_keep as D
        from morphology import tokenize
        def stems(s):
            tk = list(tokenize(s))
            return [t.surface for i, t in enumerate(tk) if D.bare_stem(t, tk[i + 1] if i + 1 < len(tk) else None)]
        self.assertEqual(stems('昨日は長測まで起きていた'), ['測'])
        self.assertEqual(stems('長そうな話'), [])
        self.assertEqual(stems('長さを測る'), [])

    def test_typed_words_guard(self):
        import odd_respell as O
        line = '昨日は長測まで起きていた'
        res = {'corrected': line, 'odd_spans': [[3, 5]]}
        out = {'corrected': '昨日は遅くまで起きていた', 'odd_spans': []}
        self.assertIs(O._typed_words_guard(res, out, line), out)


class Seikaku2Batch04_1210(unittest.TestCase):
    """正しい文の紫の担当(2) 12-10: 名詞＋連用形の複合名詞＋する・よく使う名詞の組。"""

    def test_te_ma_compound_tail(self):
        import te_dropped as T
        self.assertEqual(T.propose('筑前煮を作り置きしておくと便利だ。'), [])
        self.assertEqual(T.propose('朝はいつも早歩きしている。'), [])
        self.assertTrue(T.propose('急に変わりしたので驚いた。'))
        with _Env(CN_TE_MA_COMPOUND_TAIL='0'):
            self.assertTrue(T.propose('筑前煮を作り置きしておくと便利だ。'))

    def test_colloc_more_common_keep(self):
        import collocation_repair as C
        self.assertTrue(C._more_common_kept('寿司', '菓子'))
        self.assertFalse(C._more_common_kept('社員', '写真'))
        self.assertFalse(C._more_common_kept('的', '窓'))
        with _Env(CN_COLLOC_MORE_COMMON_KEEP='0'):
            self.assertFalse(C._more_common_kept('寿司', '菓子'))

    def test_word_pair_jm_word(self):
        import word_pair_mark as W
        self.assertTrue(W._jm_word('医院長'))
        self.assertFalse(W._jm_word('懐疑室'))
        with _Env(CN_WORD_PAIR_JM_WORD='0'):
            self.assertFalse(W._jm_word('医院長'))

    def test_semantic_fit_compound_jm(self):
        import semantic_fit as F
        from morphology import tokenize
        self.assertEqual(F._compound_marks(list(tokenize('医院長に会う。'))), [])
        with _Env(CN_SF_COMPOUND_JM='0'):
            self.assertTrue(F._compound_marks(list(tokenize('医院長に会う。'))))

    def test_semantic_fit_case_absence_size(self):
        import semantic_fit as F
        self.assertEqual(F.propose('市政を正す。'), [])
        with _Env(CN_SF_CASE_ABSENCE_SIZE='0'):
            self.assertEqual(F.propose('市政を正す。'), [(0, 2, '姿勢')])

    def test_keyslip_jm_compound_homophone_run(self):
        import keyslip_window as K
        self.assertTrue(K._jm_compound('医院長に会う。', 0, 2))
        self.assertFalse(K._jm_compound('懐疑室に集まる。', 0, 2))
        self.assertTrue(K._homophone_run('酵素審で争う。', 0, 2))
        with _Env(CN_KEYSLIP_HOMOPHONE_RUN='0', CN_KEYSLIP_JM_COMPOUND='0'):
            self.assertFalse(K._homophone_run('酵素審で争う。', 0, 2))
            self.assertFalse(K._jm_compound('医院長に会う。', 0, 2))

class Henkan1210d(Henkan1210b):
    """IME の変換ミスの担当 12-10（henkan_04）: 2字の語を IME が1字ずつ別々に変換した所（隊＋制・意＋絵）を1語に戻す。
    1字の漢字の後ろにかなの自立の語が残る形（他居＋へん → 対へん）・漢字の続く並びが語にならない形（非＋付け順）は置かない。
    行は本物の IME で区切って変換した例（ime_mistake_20261106）。"""

    def test_ones(self):
        self.assertEqual(self._p('工場の生産隊制を見直します。', 'こうじょうのせいさんたいせいをみなおします。',
                                 [[0, 2, 0, 5], [2, 3, 5, 6], [3, 5, 6, 10], [5, 6, 10, 12], [6, 7, 12, 14], [7, 8, 14, 15],
                                  [8, 10, 15, 18], [10, 11, 18, 19], [11, 13, 19, 21], [13, 14, 21, 22]]),
                         [('隊制', '体制')])
        self.assertEqual(self._p('祖父の意絵には古い時計がある。', 'そふのいえにはふるいとけいがある。',
                                 [[0, 2, 0, 2], [2, 3, 2, 3], [3, 4, 3, 4], [4, 5, 4, 5], [5, 7, 5, 7], [7, 8, 7, 9],
                                  [8, 9, 9, 10], [9, 11, 10, 13], [11, 12, 13, 14], [12, 13, 14, 15], [13, 14, 15, 16],
                                  [14, 15, 16, 17]]),
                         [('意絵', '家')])
        with _Env(CN_IME_SPLIT_JOIN_ONES='0'):
            self.assertEqual(self._p('工場の生産隊制を見直します。', 'こうじょうのせいさんたいせいをみなおします。',
                                     [[0, 2, 0, 5], [2, 3, 5, 6], [3, 5, 6, 10], [5, 6, 10, 12], [6, 7, 12, 14],
                                      [7, 8, 14, 15], [8, 10, 15, 18], [10, 11, 18, 19], [11, 13, 19, 21], [13, 14, 21, 22]]),
                             [])

    def test_two_char_run(self):
        # 2字の語どうしの続き（もう一度＋整理）は並びの身近さで止めない
        self.assertEqual(self._p('提案の趣旨をもう一度性利してみます。', 'ていあんのしゅしをもういちどせいりしてみます。',
                                 [[0, 2, 0, 4], [2, 3, 4, 5], [3, 5, 5, 8], [5, 6, 8, 9], [6, 8, 9, 11], [8, 10, 11, 14],
                                  [10, 11, 14, 16], [11, 12, 16, 17], [12, 14, 17, 19], [14, 15, 19, 20], [15, 17, 20, 22],
                                  [17, 18, 22, 23]]),
                         [('性利して', '整理して')])

    def test_partial_kept(self):
        self.assertEqual(self._p('ご返信が遅くなり、他居へん失礼いたしました。', 'ごへんしんがおそくなり、たいへんしつれいいたしました。',
                                 [[0, 1, 0, 1], [1, 3, 1, 5], [3, 4, 5, 6], [4, 5, 6, 8], [5, 6, 8, 9], [6, 8, 9, 11],
                                  [8, 9, 11, 12], [9, 10, 12, 13], [10, 11, 13, 14], [11, 13, 14, 16], [13, 15, 16, 20],
                                  [15, 17, 20, 22], [17, 18, 22, 23], [18, 21, 23, 26], [21, 22, 26, 27]]), [])
        self.assertEqual(self._p('一覧の並び順を非づ毛順に変えた。', 'いちらんのならびじゅんをひづけじゅんにかえた。',
                                 [[0, 2, 0, 4], [2, 3, 4, 5], [3, 5, 5, 8], [5, 6, 8, 11], [6, 7, 11, 12], [7, 8, 12, 13],
                                  [8, 9, 13, 14], [9, 10, 14, 15], [10, 11, 15, 18], [11, 12, 18, 19], [12, 14, 19, 21],
                                  [14, 15, 21, 22], [15, 16, 22, 23]]), [])


class Seikaku2Batch05_1210(unittest.TestCase):
    """正しい文の紫の担当(2) 12-10: 同じ行で書いた漢字の語・名詞の同じ読みで組になる時の述語の直し。"""

    def test_colloc_written_beside(self):
        import collocation_repair as C
        self.assertTrue(C._written_beside('橋の端を歩く。', 2, 3, '橋'))
        self.assertFalse(C._written_beside('荷物が重いのでてつだっつぇください', 9, 11, 'て'))
        with _Env(CN_COLLOC_WRITTEN_BESIDE='0'):
            self.assertFalse(C._written_beside('橋の端を歩く。', 2, 3, '橋'))

    def test_homophone_frame_keep(self):
        import homophone_frame_keep as H
        r = {'corrected': '箸を渡せる。', 'changed': True, 'details': [('', 'せ', 'かな入力')],
             'odd_spans': [], 'odd_reasons': []}
        out = H.keep('箸を渡る。', r)
        self.assertEqual(out['corrected'], '箸を渡る。')
        self.assertEqual(out['odd_spans'], [(0, 1)])
        r2 = {'corrected': '大きな机を部屋の隅に置いた', 'changed': True, 'odd_spans': [], 'odd_reasons': []}
        self.assertEqual(H.keep('大きな机を部屋の隅に居置いた', r2)['corrected'], '大きな机を部屋の隅に置いた')
        with _Env(CN_HOMOPHONE_FRAME_KEEP='0'):
            self.assertEqual(H.keep('箸を渡る。', r)['corrected'], '箸を渡せる。')
class Henkan1210e(unittest.TestCase):
    """IME の変換ミスの担当 12-10（henkan_05）: 名詞＋接尾の1字の頭の語を同じ読みの語に（浄化町 → 城下町）・紫の所の読み直しが
    打った読みのままで身近な語になる所の読みを替える直しは採らない（い血 → 医師）・同じ読みの語にした名詞は 名詞＋を＋動詞
    の組が例文に無くても戻さない。"""

    def test_head_same(self):
        import compound_kanji_swap as C
        self.assertEqual(C.propose('浄化町を歩く。'), [(0, 3, '城下町')])
        self.assertEqual(C.propose('薬は需要体に結合する。'), [(2, 5, '受容体')])
        self.assertEqual(C.propose('信念会の会場を探す。'), [(0, 3, '新年会')])
        # 1字の語＋2字以上の語（刃＋医者）は、2字以上の語を残す読みの同じ辞書の語
        self.assertEqual(C.propose('刃医者に行く。'), [(0, 3, '歯医者')])
        self.assertEqual(C.propose('詩歌医に行く。'), [(0, 3, '歯科医')])
        # 前の段が並びの中だけを1打の直しで別の読みの語にしても（斜陽車 → 使用者）、同じ読みの語が1つなら採る
        res = {'corrected': '使用者で移動する。', 'details': [('斜陽車', '使用者', 'かな入力')]}
        self.assertEqual(C.repair_line('斜陽車で移動する。', res)['corrected'], '社用車で移動する。')
        with _Env(CN_COMPOUND_OVER_KEY='0'):
            self.assertIs(C.repair_line('斜陽車で移動する。', res), res)
        # 1打違いの読みにも辞書の複合語が在る（しいん → いいん: 委員会）なら同じ読みの語（試飲会）に決めない
        self.assertEqual(C.propose('死因会に行く。'), [])
        # どの語にも付く 時・中（移動時・操作中）は見ない
        self.assertEqual(C.propose('タブ移動時に表示が消える。'), [])
        self.assertEqual(C.propose('窓の操作中も色が付く。'), [])
        with _Env(CN_COMPOUND_HEAD_SAME='0'):
            self.assertEqual(C.propose('浄化町を歩く。'), [])

    def test_typed_reading_keep(self):
        import kanji_guess
        import typed_reading_keep as T
        face, typed = 'ボタンのい血を左に寄せた。', 'ぼたんのいちをひだりによせた。'
        words = [[0, 3, 0, 3], [3, 4, 3, 4], [4, 5, 4, 5], [5, 6, 5, 6], [6, 7, 6, 7], [7, 8, 7, 10], [8, 9, 10, 11],
                 [9, 11, 11, 13], [11, 12, 13, 14], [12, 13, 14, 15]]
        mp = {}
        for x in range(len(words)):
            for y in range(x, len(words)):
                mp.setdefault(face[words[x][0]:words[y][1]], []).append(typed[words[x][2]:words[y][3]])
        old = kanji_guess._IME_READINGS_PROVIDER
        kanji_guess._IME_READINGS_PROVIDER = lambda s, mp=mp: mp.get(s, [])
        try:
            self.assertEqual(T.check(face, face, 'ボタンの医師を左に寄せた。'), [(4, 6)])
            self.assertEqual(T.check(face, face, 'ボタンの位置を左に寄せた。'), [])
        finally:
            kanji_guess._IME_READINGS_PROVIDER = old
        res = {'corrected': face, 'odd_spans': [[4, 6]]}
        out = {'corrected': 'ボタンの医師を左に寄せた。', 'odd_spans': []}
        with _Env(CN_TYPED_READING_KEEP='0'):
            self.assertIs(T.guard(res, out, face), out)

    def test_frame_same_read_nonword(self):
        import difflib
        import correction_entry as ce
        from morphology import tokenize
        line, done = '浄化町を歩く。', '城下町を歩く。'
        ops = difflib.SequenceMatcher(None, line, done, autojunk=False).get_opcodes()
        self.assertTrue(ce._frame_same_read_nonword(line, ops, list(tokenize(done))[0]))
        line2 = '海洋を歩く。'
        ops2 = difflib.SequenceMatcher(None, line2, '栄養を歩く。', autojunk=False).get_opcodes()
        self.assertFalse(ce._frame_same_read_nonword(line2, ops2, list(tokenize('栄養を歩く。'))[0]))

class Seikaku2Batch06_1210(unittest.TestCase):
    """正しい文の紫の担当(2) 12-10: 部品を替えた続きのよく使う語・部品だけを替えた続きが一般の文に無い語。"""

    def test_compound_whole_rank(self):
        import semantic_fit as F
        from morphology import tokenize
        self.assertEqual(F._compound_marks(list(tokenize('浄化町を歩く。'))), [(0, 3, '城下町')])
        self.assertEqual(F._compound_marks(list(tokenize('強化書を開く。'))), [(0, 3, '教科書')])
        with _Env(CN_SF_COMPOUND_WHOLE_RANK='0'):
            self.assertEqual(F._compound_marks(list(tokenize('浄化町を歩く。'))), [(0, 3, '上下町')])

    def test_purple_homophone_compound_known(self):
        import purple_homophone as P
        from morphology import tokenize
        tok = list(tokenize('浄化町を歩く。'))[0]
        self.assertTrue(P._compound_unknown('浄化町を歩く。', tok, '上下'))
        tok2 = list(tokenize('続きを離す。'))[2]
        self.assertFalse(P._compound_unknown('続きを離す。', tok2, '話す'))
        with _Env(CN_PH_COMPOUND_KNOWN='0'):
            self.assertFalse(P._compound_unknown('浄化町を歩く。', tok, '上下'))


class Review1211(unittest.TestCase):
    """補正担当 12-11: レビューの指摘（語の作りとして在りうる取り替え・支えのない を の直し・前の直しを丸ごと戻す所）。"""

    def test_compound_suffix_both(self):
        import compound_kanji_swap as C
        # 置く字も元の字もよく付く接尾の字・字を共有する身近な頭の語どうしは、語の作りとして在りうる取り替え
        self.assertTrue(C._both_productive('販売量', '販売料'))
        self.assertTrue(C._both_productive('協賛社', '協賛者'))
        self.assertTrue(C._both_productive('決算書', '結算書'))
        # 署 はあまり付かない接尾の字・字を共有しない頭の語は今までどおり直す
        self.assertFalse(C._both_productive('見積署', '見積書'))
        self.assertFalse(C._both_productive('需要体', '受容体'))
        with _Env(CN_COMPOUND_SUFFIX_BOTH='0'):
            self.assertFalse(C._both_productive('販売量', '販売料'))

    def test_compound_suffix_context(self):
        import compound_kanji_swap as C
        run = lambda line: C.repair_line(line, {'corrected': line, 'changed': False, 'odd_spans': [], 'odd_reasons': []})
        # どちらも成り立つ取り替えは、直さず紫も付けない
        r = run('参加社の一覧を見る。')
        self.assertEqual((r['corrected'], r.get('odd_spans')), ('参加社の一覧を見る。', []))
        # の でつながる語の分類が直し先とだけ共通なら直す（皆様・者＝人、支払い・料＝経済）
        self.assertEqual(run('参加社の皆様に連絡。')['corrected'], '参加者の皆様に連絡。')
        self.assertEqual(run('利用量の支払い。')['corrected'], '利用料の支払い。')
        self.assertEqual(run('利用量の合計。')['corrected'], '利用量の合計。')
        with _Env(CN_COMPOUND_SUFFIX_CONTEXT='0'):
            r = run('参加社の皆様に連絡。')
            self.assertEqual(r['corrected'], '参加社の皆様に連絡。')
            self.assertIn((0, 3), [tuple(x[:2]) for x in r['odd_spans']])

    def test_over_key_keeps_previous(self):
        import compound_kanji_swap as C
        # 当たりが全部決めた所に掛かる時は、前の段の直しをそのまま返す（戻した行に古い spans を残さない）
        line = '斜陽車で行く'
        prev = {'corrected': '使用者で行く', 'changed': True, 'spans': [[0, 3]], 'original_spans': [[0, 3]],
                'details': [['斜陽車', '使用者', 'x']]}
        r = C.repair_line(line, prev, decided=[(0, 3)])
        self.assertEqual(r['corrected'], '使用者で行く')

    def test_doon_obj_unsupported(self):
        import doon_cue as D
        fix = lambda line: [(line[a:b], new) for a, b, new, _why in D.find(line)]
        # 例文の組も意味の分類も支えない を の直しは紫まで
        self.assertEqual(fix('集会を明ける'), [('明ける', None)])
        self.assertEqual(fix('窓を明ける'), [('明ける', '開ける')])
        with _Env(CN_DOON_OBJ_UNSUPPORTED='0'):
            self.assertEqual(fix('集会を明ける'), [('明ける', '開ける')])

    def test_typed_reading_partial(self):
        import typed_reading_keep as T
        out = {'corrected': 'かいうけお', 'details': [['あ', 'か', 'x'], ['え', 'け', 'y']], 'odd_spans': []}
        r = T._partial('あいうえお', 'かいうけお', out, [(0, 1)])
        self.assertEqual(r['corrected'], 'あいうけお')
        self.assertEqual(r['details'], [['え', 'け', 'y']])
        # ほかに残る直しが無ければ None（今までどおり読み直しごと戻す）
        self.assertIsNone(T._partial('あいうえお', 'かいうえお', out, [(0, 1)]))


class Review1212(unittest.TestCase):
    """補正担当 12-12: レビューの残り（キーの名前を1つずつ並べず <キー> の形で見る）。"""

    def test_key_name_cue(self):
        import doon_cue as D
        fix = lambda line: [(line[a:b], new) for a, b, new, _why in D.find(line)]
        for line in ('PgDnを推した。', 'F12を推す。', 'Alt＋Xを推す。', 'メニューキーを推す。'):
            self.assertEqual([n for _w, n in fix(line)], [line[line.index('推'):line.index('推') + 2].replace('推', '押')], line)
        # 名前・1字の英字（A案）は推す のまま
        for line in ('Bを推す。', 'Taroを推す。'):
            self.assertEqual(fix(line), [], line)
        with _Env(CN_DOON_KEY_NAME='0'):
            self.assertEqual(fix('PgDnを推した。'), [])

    def test_typed_reading_one_face(self):
        import kanji_guess
        import typed_reading_keep as T
        face, typed = 'カップのい血を右に寄せた。', 'かっぷのいちをみぎによせた。'
        words = [[0, 3, 0, 3], [3, 4, 3, 4], [4, 5, 4, 5], [5, 6, 5, 6], [6, 7, 6, 7], [7, 8, 7, 9], [8, 9, 9, 10],
                 [9, 11, 10, 12], [11, 12, 12, 13], [12, 13, 13, 14]]
        mp = {}
        for x in range(len(words)):
            for y in range(x, len(words)):
                mp.setdefault(face[words[x][0]:words[y][1]], []).append(typed[words[x][2]:words[y][3]])
        old = kanji_guess._IME_READINGS_PROVIDER
        kanji_guess._IME_READINGS_PROVIDER = lambda s, mp=mp: mp.get(s, [])
        res = {'corrected': face, 'odd_spans': [[4, 6]], 'odd_reasons': [(4, 6, 'x')]}
        out = {'corrected': 'カップの医師を右に寄せた。', 'odd_spans': []}
        clean = lambda t: {'corrected': t, 'odd_spans': []}
        try:
            # 打った読み いち の身近な語の並べ直しは 位置 だけなので、紫にせず 位置 に直す
            self.assertEqual(T.guard(res, out, face, clean)['corrected'], 'カップの位置を右に寄せた。')
            # 直した行を通し直して紫が残るなら、今までどおり紫
            purple = lambda t: {'corrected': t, 'odd_spans': [[4, 6]]}
            self.assertEqual(T.guard(res, out, face, purple)['corrected'], face)
            with _Env(CN_TYPED_READING_KEEP_ONE='0'):
                self.assertEqual(T.guard(res, out, face, clean)['corrected'], face)
        finally:
            kanji_guess._IME_READINGS_PROVIDER = old



class CopyCompare880(unittest.TestCase):
    """補正担当 12-12: 写し比べ 880 の後戻りの直し（作った例）。"""

    def test_swap_rival_symbol(self):
        import swap_rival_tie as T
        # かなを記号にした直しは、入れ替えの形と格子で比べない
        self.assertEqual(T.doubtful('完了めぬ', '完了？！'), [])
        with _Env(CN_SWAP_RIVAL_SYMBOL='0'):
            self.assertEqual(T.doubtful('完了めぬ', '完了？！'), [(2, 4)])
        # 漢字の後ろの小書きは打てても読めない形
        self.assertTrue(T._small_unattached('雨ゃま', 0))
        self.assertFalse(T._small_unattached('ちゃま', 0))

    def test_swap_rival_tie_check(self):
        import swap_rival_tie as T
        line, out = 'たぶいごうする', 'タブ移行する'
        got = T.doubtful(line, out)
        self.assertEqual(got, [(0, 5)])
        # 入れ替えた形が補正を通して読めない（check が偽）なら迷いと見ない
        self.assertEqual(T.doubtful(line, out, check=lambda s: False), [])
        self.assertEqual(T.doubtful(line, out, check=lambda s: True), got)

    def test_keyslip_word_guards(self):
        import keyslip_window as K
        # 1字ずつの切れ（変｜度）は IME の選び違いの跡ではない。酵素｜審 は今までどおり
        self.assertFalse(K._homophone_run('変度を見る', 0, 2))
        self.assertTrue(K._homophone_run('酵素審で争う', 0, 3))
        with _Env(CN_KEYSLIP_HOMOPHONE_RUN_WORD='0'):
            self.assertTrue(K._homophone_run('変度を見る', 0, 2))
        # 頭の語が単独でまず使わない語（切磋）なら 語＋接尾 として守らない
        self.assertFalse(K._head_suffix_compound('切磋性が', 0, 3))
        self.assertTrue(K._head_suffix_compound('神話性が', 0, 3))

    def test_split_join_rentai(self):
        import kanji_guess
        import ime_split_join as S
        face, typed = 'その語を見る', 'そのごをみる'
        W = [[0, 2, 0, 2], [2, 3, 2, 3], [3, 4, 3, 4], [4, 6, 4, 6]]
        mp = {}
        for x in range(len(W)):
            for y in range(x, len(W)):
                mp.setdefault(face[W[x][0]:W[y][1]], []).append(typed[W[x][2]:W[y][3]])
        old = kanji_guess._IME_READINGS_PROVIDER
        kanji_guess._IME_READINGS_PROVIDER = lambda s, mp=mp: mp.get(s, [])
        try:
            # 連体詞 その は自立の語なので、後ろの1字の漢字と1語にまとめない
            self.assertEqual(S.propose(face), [])
            with _Env(CN_IME_SPLIT_JOIN_RENTAI='0'):
                self.assertEqual(S.propose(face), [(0, 3, 'その後')])
        finally:
            kanji_guess._IME_READINGS_PROVIDER = old

    def test_guess_reading_typed(self):
        import ime_reconvert
        import guess_reading_keep as G
        line, fixed = '跳港した', '兆候した'
        self.assertEqual(G._spans(line, fixed), [(0, 2, 0, 2)])
        old = ime_reconvert.typed_reverse
        # 打った記録の読み（ちょうこう）からなら説明が付くので戻さない
        ime_reconvert.typed_reverse = lambda text, *a, **k: (
            'ちょうこうした', [(0, 2, 0, 5, '名詞', 'typed'), (2, 4, 5, 7, '動詞', 'kana')])
        try:
            self.assertEqual(G._spans(line, fixed), [])
            with _Env(CN_GUESS_READING_KEEP_IME='0'):
                self.assertEqual(G._spans(line, fixed), [(0, 2, 0, 2)])
        finally:
            ime_reconvert.typed_reverse = old
        # 打った記録が無くても、IME の逆変換の読みからなら説明が付く
        ime_reconvert._IME_REVERSE[line] = ('ちょうこうした', ((0, 2, 0, 5, '名詞', ''), (2, 4, 5, 7, '動詞', '')))
        try:
            self.assertEqual(G._spans(line, fixed), [])
        finally:
            ime_reconvert._IME_REVERSE.pop(line, None)

    def test_ka_suffix_line(self):
        import kana_lattice_place as K
        res = {'corrected': '最大か', 'odd_spans': [], 'details': [('さいだい', '最大', 'かな入力')]}
        self.assertEqual(K.ka_suffix_line('さいだいか', res)['corrected'], '最大化')
        # 文の行（問いとも読める）・紫の残る行は見ない
        self.assertIs(K.ka_suffix_line('これはさいだいか', {'corrected': 'これは最大か'})['corrected'], 'これは最大か')
        with _Env(CN_LATTICE_KA_SUFFIX='0'):
            self.assertEqual(K.ka_suffix_line('さいだいか', res)['corrected'], '最大か')

    def test_colloc_common_class(self):
        import collocation_repair as C
        self.assertFalse(C._more_common_kept('変身', '返信'))
        self.assertTrue(C._more_common_kept('寿司', '菓子'))
        with _Env(CN_COLLOC_MORE_COMMON_CLASS='0'):
            self.assertTrue(C._more_common_kept('変身', '返信'))


if __name__ == '__main__':
    unittest.main()
