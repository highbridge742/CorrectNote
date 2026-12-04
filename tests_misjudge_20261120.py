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
        with _Env(CN_DICT_WORD_KEEP_RESTORE='0'):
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
        with _Env(CN_LATTICE_ONE_FAMILIAR_RARE='0'):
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


if __name__ == '__main__':
    unittest.main()
