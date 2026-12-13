# -*- coding: utf-8 -*-
"""
exe に同梱するもの（**`.py` ではないもの**）の名簿。

**名簿はここ1つにする。** 項目48-DK（`familiarity.json` と
`kanji_onkun.json` が spec に無く、exe に最初から入っていなかった）と
項目48-GC（速い側の材料を別の名簿から作っていて、いつのまにか
ずれていた）の、どちらも「**同じものを指す一覧が2つ以上あった**」
という同じ形の失敗だった。ここを唯一の名簿にして、使う側は全部
ここを読む。

    correctnote.spec   手元のビルド（build_exe.bat）
    kana_memo.spec     CI のビルド（build.yml）
    build_exe.bat      ビルドの**後**の点検（build/bundle_report.txt を読む）
    ci_smoke_test.py   出来上がったもので**読めているか**の見張り
    freshstate.py      初期状態を作るときの写し

**`.py` はここに書かない。** PyInstaller が import を辿って自動で
入れるし、`freshstate.py` は `*.py` を全部写す。ここに挙げるのは
「**自動では入らないもの**」だけ。

**育つデータ（`vocabulary.json`・`context_vec.json`・`charngram.json`
など）もここに書かない。** あれは同梱物ではなく、exe と同じフォルダに
実行時に作られるもの（`app.py` の `app_dir()`）。同梱すると、
配ったものに個人のメモや語彙が入ってしまう。
"""

import os
import sys
from collections import namedtuple

# name     ファイル名（exe の中では '.' 直下＝ sys._MEIPASS 直下に置く）
# module   「読めているか」を聞ける相手（`available()` を持つ）。無ければ None。
#          **1つのモジュールが表を2つ読むとき**は `'モジュール:関数'` と書く
#          （`kanji_onkun` は音訓表と読みの型の表の2つを読む・項目48-PD）
# why      **入っていないと何が起きるか**。静かに効かなくなるものばかりなので、
#          報告にそのまま出す
# required 手元のビルドで、無ければ**赤くする**もの
Item = namedtuple('Item', 'name module why required')

ITEMS = (
    Item('CorrectNote_説明書.html', None,
         'メニューの「説明書をHTMLで展開」が出せなくなる',
         True),
    # 英語の説明書（2026-11-23）。英語で起動した時・英語で説明書を押した時だけ書き出す（app.py の CN_MANUAL_EN）
    Item('CorrectNote_manual_en.html', None,
         '英語の画面で説明書を押した時に英語の説明書が出せず、日本語の説明書を開く',
         False),
    Item('familiarity.json', 'familiarity',
         '書籍を基準にした並べ替えが丸ごと効かなくなる（新聞基準に戻る）',
         False),
    Item('kanji_onkun.json', 'kanji_onkun',
         '漢字から読みを推す道が細る',
         False),
    Item('kango_tier.json', 'kango_tier',
         '2字漢語の「一般的さの段」（項目48-OJ）が読めず、索引の並びがコスト順に'
         '戻り、課題・効率・参考 のような語彙に無い基本語が直し先になれない',
         False),
    Item('everyday_faces.json', 'everyday_faces',
         '同じ読みの2字漢語の「身近さ」の表（2026-10-18）が読めず、読み直しで表記が並んだとき'
         '（電気/伝記/電機）の最後の決め手が kango_tier の段だけに戻る（伝記 が 電気 に勝つ）',
         False),
    Item('suffix_readings.json', 'suffix_readings',
         '接尾の名詞の読みの表（2026-10-20）が読めず、かなのまま打った「辞書の語＋接尾」の複合語'
         '（ふくびきけん・しょうたいけん）を語と見られず、1打の直しで崩すことがある',
         False),
    Item('katakana_frag.json', 'katakana_frag',
         'カタカナ2字の「断片」の表（項目48-RO）が読めず、`セク`・`ヅメ` の'
         'ような語の切れ端に印が立たなくなる（費用表と世の読みは'
         'カタカナに対して読みの証拠でしかないため、表が無いと割れない）',
         False),
    Item('reading_patterns.json', 'kanji_onkun:patterns_available',
         '2字の語の読みの型（重箱・湯桶・訓訓・項目48-PD）が読めず、'
         '漢字を読みに開くときの順位が「音音を先に」だけに戻る',
         False),
    Item('seed_japanese.txt.gz', 'seed_japanese',
         '正しく書けた語を守る門（項目48-FC）が効かなくなる',
         False),
    Item('seed_japanese_cost.txt.gz', None,
         '表記の別読み（仮名＝かな・項目48-IS）が引けず、'
         '異様な塊をひらがなに開く道が細る',
         False),
    Item('seed_japanese_index.pickle.gz', None,
         '元費用表と同じ派生索引がなく、従来の表解析へ戻る',
         False),
    # メモリ使用量「低」の補正の子が読む、費用表の小さな形（2026-10-14・
    # compact_tables.py。生成は `python compact_tables.py build`）。
    Item('seed_japanese_compact.bin.gz', None,
         'メモリ使用量「低」でも費用表を元の形で読み、子のメモリが約150MB増える',
         False),
    Item('seed_japanese_compounds.json.gz', None,
         '元語表と同じ派生表がなく、複合語の分割を再集計する',
         False),
    Item('nominal_public_indices.json.gz', 'public_nominal_cache',
         '公開名詞索引の派生表がなく、初回の構築が長くなる',
         False),
    # 英文の品詞（2026-10-14・en_pos.py。生成は tools_local/en_pos/build_en_pos.py）。
    # 補正側（英文の空白の補正）も同じ表を読む。
    Item('en_pos.json.gz', 'en_pos',
         '英単語の品詞が分からず、英単語がすべて「英字」の大きさと色で出る',
         False),
    # 英単語の使われやすさ（2026-10-16・en_typo.py。生成は
    # tools_local/en_freq/build_en_freq.py。wordfreq 由来・CC BY-SA 4.0、
    # 表示は中の "license"）。
    Item('en_freq.json.gz', 'en_typo',
         '英文の5字以下の打ち違い（wnat・teh）と、文の中で決まる語'
         '（dont・come form・more then）が直らなくなる',
         False),
    # 英語の語の組と同じ音の語（2026-10-23・en_context.py。生成は
    # tools_local/en_context/build_en_context.py。語の組は Google Books Ngram
    # 由来・CC BY 3.0、同じ音は CMU Pronouncing Dictionary、表示は中の "license"）。
    Item('en_context.json.gz', 'en_context',
         '別の正しい語になった英語の打ち違い（come form・next weak・their is）'
         'が直らなくなる',
         False),
    # 程度の副詞（2026-10-26・degree_adverb.py。国立国語研究所『分類語彙表増補改訂版データベース』3.1920「程度」）。
    Item('degree_adverbs.json', 'degree_adverb:degree_words',
         '程度の副詞が名詞にかかった所（とても思い → とても重い）が分からず、直しも紫も出なくなる',
         False),
    # 常用漢字表（2026-10-26・kanji_doubt.py。2136字）。表の外の字を含む語を一度疑い、より自然な表記へ直す段。
    Item('joyo_kanji.json', 'kanji_doubt:joyo_table',
         '常用漢字表の外の字を含む語を疑う段が働かず、その語の直しも紫も出なくなる',
         False),
    # 常用漢字表の外で、ふだんの文によく出る字（2026-11-12・kanji_doubt.py。AI が判定した表）。常用漢字と同じに扱う。
    # ひらがなのまま通す語の一覧の初め（2026-11-14・kana_keep_list.py。きれい と決まりの3つの名前）。無ければ部品の中の写しで動く。
    Item('kana_keep_default.json', 'kana_keep_list:default_available',
         'ひらがなのまま通す語の一覧の初めの語と決まりの説明が、部品の中の写しになる（中身は同じ）',
         False),
    Item('everyday_kanji_extra.json', 'kanji_doubt:everyday_extra',
         'ふだん使う常用外の字（溜・嘘・噂）の語まで疑い、正しい文に紫や直しが出やすくなる',
         False),
    # 稀の表に在るが、ふだんの文章で使う2字の漢語（2026-12-10・rare_everyday.py。AI が1語ずつ判定した表）。
    Item('rare_everyday_judged.json', 'rare_everyday:words',
         'ふだんの漢語（一語・補語・肝要・船首）にも IME の稀の語の紫が付き、正しい文に紫が出やすくなる',
         False),
    # 候補の索引に持つ・持たない漢字だけの語（2026-11-13・dict_index.py。AI が日常の入力で判定した表）。
    Item('everyday_kango_judged.json', 'dict_index:judged_table',
         '候補に日常で使わない漢語（允可・掃蕩）が残り、費用で刈られた日常の語（樹海・草原）が候補に出ない',
         False),
    # 文変換の窓（2026-10-26・convert_window.py／context_skeleton.py。補正には使わない）。
    # JMdict（EDRDG・CC BY-SA 4.0）・WordNet 3.0・lemminflect（MIT）から作った表と、英語の2語の数。
    Item('jm_pred.json.gz', None,
         '文変換の窓の「英語の文法・名詞は日本語」で、動詞・形容詞が英語にならない',
         False),
    Item('jm_noun_kind.json.gz', None,
         '文変換の窓で、分類語彙表に無い名詞の種類（人・場所・時）が分からない',
         False),
    Item('en_infl.json.gz', None,
         '文変換の窓で、英語の動詞が活用しない（過去形・三単現が出ない）',
         False),
    Item('en_follow.json.gz', None,
         '文変換の窓で、動詞のすぐ後ろに目的語を置くか（meet 友達・talk to 友達）と、形容詞の後ろの前置詞（absent from）が決められない',
         False),
    # 分類語彙表の全部の類（2026-10-26・synonyms.py。作り方は tools_local/synonyms_20261026/build_synonyms.py）。
    # 分類語彙表の唯一の表: 候補欄の「― 類語 ―」の段・補正の semantic_class（名詞と述語の意味の類）・
    # 文変換の context_skeleton が引く（前の wlsp_nouns.json.gz・wlsp_verbs.json.gz はこれに置き換えた）。
    Item('wlsp_synonyms.json.gz', 'synonyms',
         '候補欄に類語の段が出ず、名詞と述語の意味の類で見分ける補正も効かなくなる',
         False),
    # 2層の語彙の下の層（2026-10-26・vocabulary.open_vocabulary。作り方は
    # tools_local/vocab_split_20261026/build_base_vocab.py）。初期状態の語彙（load_seed → 初回の準備の行）。
    # 確かめは load_base_rows（無ければ []）。'vocabulary' だけだと available() を探して
    # ci_smoke が止まっていた（vocabulary に available は無い・2026-11-16）。
    Item('base_vocab.json.gz', 'vocabulary:load_base_rows',
         '語彙が1層（vocabulary.json）に戻り、初回の準備で辞書の取り込みが走る',
         False),
    # 文変換の英文（2026-10-26・en_convert.py。作り方は tools_local/convert_v9_20261026/build_en_rev.py）。
    # JMdict 逆引き（CC BY-SA 4.0）・WordNet 3.0 の名詞の種類・lemminflect（MIT）の英語の原形。
    Item('en_rev.json.gz', None,
         '文変換の窓で、英文の「日本語の文法・名詞は英語」の並びが作れない（英文の倒置は出る）',
         False),
    # 日本語の語の使われやすさ（wordfreq の順位・2026-10-30）と、Tatoeba の文から採った語の組（CC BY 2.0 FR）。
    # 補正の後段（ime_reconvert・pair_choice・predicate_slip・collocation）が引く。2026-11-01: 名簿に無く、
    # 写し・公開先・exe に入っていなかった——無いと既定値に落ち、作業用のフォルダと答えが違った（未解決タブの
    # 「ギ゜）鵜番号を」が写しでは「行番号を」に直らなかった）
    Item('ja_wordfreq.json.gz', None,
         '補正の後段（IME の読み直し・語の組の選び分け・述語の打ち違い）が語の使われやすさを引けず、既定値に落ちて答えが変わる',
         False),
    Item('tatoeba_pairs.json.gz', None,
         '語の組の表（Tatoeba の文から採った語の組）が引けず、語の組で選び分ける補正が効かなくなる',
         False),
    # 2026-11-07〜08 に足された Tatoeba の数えの表（semantic_fit・kana_lattice_place が読む）。名簿に無く、exe に
    # 入らないところだった（2026-11-09 の 1.18.2 の下見で見つけた）
    Item('tatoeba_case.json.gz', None,
         '名詞＋格助詞＋述語 の組の表（Tatoeba の例文から数えた）が引けず、述語との組で選び分ける補正と、かなの行の'
         '語の置き方の手掛かりが細る',
         False),
    Item('tatoeba_no.json.gz', None,
         '名詞＋の＋名詞 の組の表（Tatoeba の例文から数えた）が引けず、名詞どうしの組で選び分ける補正が細る',
         False),
    Item('tatoeba_sahen.json.gz', None,
         '名詞＋格助詞＋サ変の名詞（する）の組の表（Tatoeba の例文から数えた）が引けず、かなで打った漢語のサ変動詞を'
         '漢字にする補正が細る',
         False),
    # 大きな語の表の圧縮データ（2026-11-28・word_tables。読み込み口の .py が読む。作り方は
    # tools_local/word_tables_20261128/README.md）
    Item('seed_english.tables.gz', 'word_tables',
         '英単語の名簿（直し先・触らない語）が読めず、補正が起動できない（前の .py があればそちらを読む）',
         True),
    Item('ngram_yomi.tables.gz', 'word_tables',
         '読みの3字の数えの表が読めず、補正が起動できない（前の .py があればそちらを読む）',
         True),
    Item('ngram_ja.tables.gz', 'word_tables',
         '字の3字の数えの表が読めず、補正が起動できない（前の .py があればそちらを読む）',
         True),
    Item('seed_english_names.tables.gz', 'word_tables',
         '英語の固有名詞・短い語の名簿が読めず、補正が起動できない（前の .py があればそちらを読む）',
         True),
    Item('seed_katakana.tables.gz', 'word_tables',
         '外来語の名簿が読めず、補正が起動できない（前の .py があればそちらを読む）',
         True),
    Item('NOTICE_sudachi.txt', None,
         'SudachiDict（Apache-2.0）の表示が配布物から落ちる',
         False),
    # アイコン（項目48-JR）。**2つとも要る**——`.ico` は Windows の
    # 窓とタスクバー（`iconbitmap`）、`.png` は `iconphoto`（Tk は
    # `.ico` を PhotoImage で読めない）。exe そのものの絵は
    # `correctnote.spec` / `kana_memo.spec` の `icon=` が別に持つ。
    Item('correctnote.ico', None,
         '窓とタスクバーのアイコンが Tk の羽根に戻る（Windows）',
         True),
    Item('correctnote.png', None,
         '`iconphoto` の逃げ道が無くなる（`.ico` が使えない環境で羽根に戻る）',
         True),
    # デバッグメニューのタイピング検査のお手本（typing_check.py・2026-11-24）
    Item('typing_check_samples.txt', None,
         'デバッグメニューのタイピング検査にお手本の文が出ない',
         False),
    # タイピング検査のお手本の語の別の読み（tools_local\make_typing_check_readings.py で作る・2026-11-25）
    Item('typing_check_readings.json', None,
         'タイピング検査で、別の読み（今年=こんねん など）で打った文が変換の不一致にならず不一致になる',
         False),
)

# タイピング検査のキャラの絵（2026-12-04 16:48Z うにさん「直す」・R-20261205-01）。EXE は1つのファイルで配るので、
# EXE の中の typing_check_art へ入れる（name に '/' があれば、その前のフォルダへ置く。collect を見る）。
# CN_BUNDLE_TYPING_ART=0 で前の形（入れない）
TYPING_ART = tuple(
    Item('typing_check_art/chara_%s.png' % _face, None,
         'EXE のタイピング検査でキャラの絵（%s）が出ない（EXE の隣に typing_check_art を置けば出る）' % _face,
         False)
    for _face in ('normal', 'surprised', 'please', 'start', 'waiting', 'bind'))
if os.environ.get('CN_BUNDLE_TYPING_ART') != '0':
    ITEMS = ITEMS + TYPING_ART


def dest_folder(name):
    """EXE の中で置くフォルダ（PyInstaller の datas の2つ目）。'/' の無い名前は '.'（sys._MEIPASS 直下）。"""
    folder = name.rpartition('/')[0]
    return folder.replace('/', os.sep) if folder else '.'

# 使う側が name だけ欲しいとき
NAMES = tuple(i.name for i in ITEMS)

# 「読めているか」を聞ける相手がいるものだけ
WITH_MODULE = tuple(i for i in ITEMS if i.module)

RESULT_LINE_OK = 'RESULT=OK'
RESULT_LINE_NG = 'RESULT=NG'


def collect(here, label):
    """
    同梱するものを集める。

    **在るものだけ挙げる。** PyInstaller は `datas` に挙げた実物が
    無いとビルドごと止まるので、挙げてよいのは実在するものだけ。
    無いものは**報告に出す**（止めない。CI を赤くしない）。

    戻り値: (datas, report_lines, missing_required)
        datas           Analysis に渡す [(元のパス, '.'), ...]
        report_lines    そのまま人が読める行の並び
        missing_required 必須なのに無かった名前
    """
    datas, lines, missing_required, missing_optional = [], [], [], []
    lines.append('=' * 60)
    lines.append(f'exe に同梱したもの（{label}）')
    lines.append('=' * 60)
    for item in ITEMS:
        path = os.path.join(here, item.name)
        if os.path.exists(path):
            datas.append((path, dest_folder(item.name)))
            size = os.path.getsize(path)
            lines.append(f'[OK] {item.name}  ({size:,} バイト)')
        elif item.required:
            missing_required.append(item.name)
            lines.append(f'[NG] {item.name} が**無い**')
            lines.append(f'     -> {item.why}')
        else:
            missing_optional.append(item.name)
            lines.append(f'[NG] {item.name} が**無い**（同梱せずに続ける）')
            lines.append(f'     -> {item.why}')
    lines.append('')
    if missing_required or missing_optional:
        lines.append('!! 足りないものがあります。'
                     'どれも「無ければ黙って効かない」造りなので、')
        lines.append('!! 出来上がった exe は**動くのに、その機能だけ静かに'
                     '効きません**。')
    else:
        lines.append('足りないものはありません。')
    lines.append('')
    lines.append('-' * 60)
    lines.append('exe と同じフォルダに、実行時に作られるもの（同梱しない）')
    lines.append('-' * 60)
    lines.append('  vocabulary.json / context_vec.json / dict_index.json /')
    lines.append('  session.json / settings.json /')
    lines.append('  decisions.json / last_choice.json / setup.json /')
    lines.append('  analysis_cache.json / ime_readings.json')
    lines.append('')
    lines.append('  ※ `charngram.json`（字の並びの表のうち育ったぶん）は')
    lines.append('    **もう作られません**（項目48-QL・2026-09-05。')
    lines.append('    同梱の `ngram_ja` の表だけを使います）。')
    lines.append('')
    lines.append('  **exe は、置いたフォルダを見ます。** 新しいフォルダで')
    lines.append('  動かせば、語彙もメモも空の**初期状態**から始まります')
    lines.append('  （初回起動で辞書を取り込むので、そのぶん時間がかかります）。')
    lines.append('  いまの語彙・メモのまま試したいときは、exe を')
    lines.append('  **そのデータの在るフォルダへ写して**動かしてください。')
    lines.append('')
    lines.append(RESULT_LINE_NG if (missing_required or missing_optional)
                 else RESULT_LINE_OK)
    return datas, lines, missing_required


def print_report(lines, label):
    """
    報告を画面（ビルドの記録）にも出す。**ここで絶対に落ちないこと。**

    GitHub Actions の Windows は**画面の文字集合が cp1252** で、
    日本語がそのまま出せない。`print` がそこで `UnicodeEncodeError`
    を投げ、**ビルドが丸ごと止まった**（2026-08-22・項目48-IL）。

    報告は「見えると助かるもの」であって、**ビルドを止めてよいもの
    ではない**。出せない字は置き換えてでも、必ず先へ進む。
    出す側（spec）で毎回書くと片方に書き忘れるので、**ここ1箇所**に
    置いて、`correctnote.spec` と `kana_memo.spec` の両方から呼ぶ。
    """
    enc = getattr(sys.stdout, 'encoding', None) or 'ascii'
    for line in lines:
        text = f'[{label}] {line}'
        try:
            print(text)
            continue
        except Exception:
            pass
        try:
            print(text.encode(enc, 'replace').decode(enc, 'replace'))
            continue
        except Exception:
            pass
        try:
            print(text.encode('ascii', 'replace').decode('ascii'))
        except Exception:
            pass                 # ここまで来たら、黙って先へ進む


def write_report(lines, here):
    """
    報告を `build/bundle_report.txt` に残す。

    **cp932 で書く。** `build_exe.bat` が `type` で出すので、
    日本語版 Windows のコンソール（cp932）で読めないと意味がない。
    """
    out_dir = os.path.join(here, 'build')
    try:
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, 'bundle_report.txt')
        try:
            with open(path, 'w', encoding='cp932', errors='replace') as f:
                f.write('\n'.join(lines) + '\n')
        except LookupError:      # cp932 の無い環境（Linux の CI など）
            with open(path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(lines) + '\n')
        return path
    except Exception:
        return None
