# -*- coding: utf-8 -*-
"""明示的な誤入力例・入力内容の引用範囲。語そのものの正誤や修正先は定義しない。

判定設計: GPT-6 / 2026-09-10〜11 / 48-XM・48-YB。
括弧だけでは保護しない。誤字の例・入力した文字列の引用と、実辞書の活用形を説明する記述を扱う。
"""
from cache_limits import size as _cache_size   # 控えの上限は cache_limits で1か所に（2026-10-24）
import re
from functools import lru_cache

KNOWLEDGE_VERSION = '2026-10-09a'

_ERROR_NOUN = r'(?:誤入力|誤変換|誤字|誤記|誤植|入力ミス|タイプミス|ミスタイプ|打ち間違い)'
# The label names the quoted spelling as data, even when the example is
# not explicitly erroneous. A copular assertion or direct example marker
# is required; merely mentioning input/output elsewhere is insufficient.
_INPUT_EXAMPLE = r'(?:入力|出力|表記)の?例'
_EXAMPLE_LABEL = r'(?:'+_ERROR_NOUN+r'(?:の?例)?|'+_INPUT_EXAMPLE+r')'
_AFTER = re.compile(r'\s*(?:という|といった)\s*' + _EXAMPLE_LABEL +
                    r'(?=$|[\s、。，．:：;；!?！？がはをにでとのだ])')
_BEFORE = re.compile(r'(?:'+_ERROR_NOUN+r'の?例|'+_INPUT_EXAMPLE+
                     r')\s*(?:[:：]|は|が|として(?:は|の)?)?\s*$')
# GPT-6 Astra: an explicit demonstration of an error describes its literal
# spelling. An unrelated error word elsewhere does not protect a quote.
_ERROR_DEMONSTRATION_BEFORE = re.compile(r'(?:誤り|間違い|'+_ERROR_NOUN+
    r')(?:の例)?を(?:示す|説明する|記録する)ため(?:に)?[、,\s]*$')
# 48-ZP: the quoted text is explicitly classified as an input/error example.
# Require the copular assertion; "は誤字を検出する" describes a function.
_CLASSIFIED_AFTER = re.compile(r'\s*(?:は|が|も)\s*'+_EXAMPLE_LABEL+r'\s*'
    r'(?:ではありませんでした|ではありません|ではなかった|ではない|でした|です|だった|だ)'
    r'(?=$|[\s、。，．:：;；!?！？がとねよ])')

# 48-ACD: a closed quoted expression is the object of an explicit judgment
# of linguistic acceptability. Keep the spelling being discussed. A normal
# action after the quote (正しく表示する / 自然に消える) is not this assertion.
_EXPRESSION_ASSERTION_AFTER = re.compile(
    r'\s*(?:は|が)\s*[、,]?\s*(?:(?:確かに|十分|一応|まだ|まず)\s*[、,]?\s*)?(?:(?:日本語|文法)(?:として|では)|文法的に)?\s*'
    r'(?:成立(?:している|していない|しない)|(?:不自然|自然)(?:な(?:表現|文|文章|言い方|語形))?(?:でした|だった|でしょう|です|であり|である|で、|だ)|(?:正しい|おかしい)(?:です|でしょう)?)'
    r'(?=$|[\s、。，．:：;；!?！？がとのねよかけ])')

# 入力・表記した文字列そのものを報告する引用も、表記が記述の対象になる。
# 裸の引用や「と書いた」全般には広げない（通常の文章の校正と区別）。
# 48-AKY: both the quotative と and the object を can report exact
# input text. The bare 打つ alternative remains quotative: を打ち消す
# describes a different action, not a keystroke report.
_TYPED_AFTER = re.compile(r'\s*(?:(?:と|を)\s*(?:キー入力|入力|タイプ|打鍵)'
                          r'(?:し|する|すれ|せず|せよ)|と\s*表記(?:し|する|すれ|せず|せよ)|と\s*打(?:った|って|ち|つ|て|とう))')
# Search and copy operations refer to the exact quoted character sequence.
_SEARCH_QUERY_AFTER = re.compile(r'\s*を\s*(?:検索|コピー)(?:し|する|すれ|せず|せよ|(?=$|[\s、。，．!?！？]))')
# 48-ACU: a reported inscription describes the literal written text.
# This does not cover the generic proofreading frame '...to kaita'.
_INSCRIPTION_AFTER = re.compile(r'\s*と\s*書いて(?:あります|ありました|あった|ある)(?=$|[\s、。，．!?！？とがのねよ])')
_PAIRS = {'「':'」','『':'』','“':'”','‘':'’','"':'"'}
_CLOSE = frozenset(_PAIRS.values())

# A closed quote can be the value asserted for an actual input/output
# label. Prove either the native subject/topic and complete copula, or
# the native quotative link and following nominal label. Another field
# and ordinary quotative actions provide no scope.
_IO_VALUE_LABEL = r'(?:入力|出力)'
_IO_VALUE_BEFORE = re.compile(r'(?P<label>'+_IO_VALUE_LABEL+r')[ 　]*(?P<case>は|が)[ 　]*$')
_IO_VALUE_NAMED_AFTER = re.compile(
    r'[ 　]*(?P<link>という|といった)[ 　]*(?P<label>'+_IO_VALUE_LABEL+r')')
_IO_VALUE_AFTER = re.compile(r'[ 　]*(?:ではありませんでした|ではありません|ではなかった|ではない|であった|である|でした|です|だった|だ)'
    r'(?=$|[ 　、。，．:：;；!?！？がとねよか])')

# SP-MENTION / GPT-6 / 2026-09-13: the written form is being named or described.
# 48-AOX / GPT-6 Astra: an immediately preceding written-form label
# identifies the quoted spelling itself, as does the existing following label.
# Ordinary speech/writing and an unrelated label elsewhere remain correctable.
_SPELLING_LABEL = r'(?:表記|綴り|文字列|文字)'
_SPELLING_BEFORE = re.compile(_SPELLING_LABEL+r'\s*$')
_SPELLING_AFTER = re.compile(r'\s*(?:という|といった)\s*'+_SPELLING_LABEL+r'(?=$|[\s、。，．:：;；!?！？がはをにでとの])')
_NAMING_BEFORE = re.compile(r'(?:商品名|作品名|人名|名前|名称|表記|綴り)(?:は|が|[:：])\s*$')
_NAMING_AFTER = re.compile(r'\s*(?:は|が)(?:(?:登場人物|商品|作品)の)?(?:名前|名称|名)(?:です|だ|である|$)')
_DESCRIBED_AFTER = re.compile(r'\s*(?:は|が)(?:くだけた|小書きの|特殊な)?'+_SPELLING_LABEL+r'(?:です|だ|である|$)')
_BARE_NAME = re.compile(r'([^\s、。！？!?「」『』()（）]+?)(?=という(?:名前|名称|名)(?:の|を|は|が|です|$))')
_REWRITE_PAIR = re.compile(r'「([^「」]+)」を「([^「」]+)」に(?:直|補正|変換|書き換え)')
# 2026-10-16: a report that one quoted spelling became another (an
# erroneous correction or conversion) names both written forms.
# A bare quote, or an ordinary change of state, stays correctable.
_CHANGE_REPORT_PAIR = re.compile(r'「([^「」]+)」(?:が|は)「([^「」]+)」(?:に|へ)'
    r'(?:誤?(?:補正|変換)|置き換わ|書き換わ|(?:なる|なった|なってしまう|変わる|変わった)例)')
# 2026-11-17: 「A」は「B」に補正します is the writer declaring the
# correction to make, not reporting a wrong one. Only the target side is
# the writer's chosen spelling; the source side stays correctable.
# CN_CHANGE_REPORT_DECLARED=0 restores protecting both sides.
_DECLARED_TAIL = re.compile(r'(?:補正|変換)(?:します|しましょう|する(?:$|[。、]))')
def _declared_correction(line,match):
    import os
    if os.environ.get('CN_CHANGE_REPORT_DECLARED','1')=='0':return False
    if line[match.start():match.end()].endswith('誤補正') or '誤変換' in match.group(0):return False
    return bool(_DECLARED_TAIL.match(line,match.end()-2))
_JUDGED_REWRITE_PAIR = re.compile(
    r'[×✕✖]\s*「([^「」]+)」\s*[→⇒]\s*[○〇◯]\s*「([^「」]+)」')



# GPT-6 / 2026-09-11 / 48-YI: 字形が記述対象になった活用形を保持する。
# 裸の引用や「と書いた」を一律に止めず、実辞書の一語と説明の名詞を照合。
_FORM_LABEL = r'(?:語形|活用形|未然形|連用形|終止形|連体形|仮定形|命令形|語幹|言葉|ことば|単語|語)'
_FORM_AFTER = re.compile(r'\s*(?:という|といった)\s*' + _FORM_LABEL +
                         r'(?=$|[\s、。，．:：;；!?！？がはをにでとのもだ])')


_WORD_AFTER = re.compile(r'\s*(?:という|といった)\s*(?:言葉|ことば|単語|語)'
                         r'(?=$|[\s、。，．:：;；!?！？がはをにでとのもだ])')


@lru_cache(maxsize=_cache_size(4096))
def _native_mentioned_word(surface):
    from morphology import dictionary_inflections
    entries=dictionary_inflections(surface) or ()
    if any(not pos.startswith(('接頭詞,','名詞,接尾,','動詞,接尾,','記号,'))
           for pos,form,base,reading in entries):
        return True
    # Repeated interjections describe a voiced expression as one written unit.
    half=len(surface)//2
    if half and surface[:half]==surface[half:]:
        return any(pos.startswith(('感動詞,','副詞,'))
                   for pos,form,base,reading in dictionary_inflections(surface[:half]) or ())
    return False


def _unquoted_word_ranges(line,quoted):
    markers=tuple(_WORD_AFTER.finditer(line))
    if not markers:return []
    from morphology import tokenize
    tokens=tokenize(line);out=[]
    for marker in markers:
        edge=len(line[:marker.start()].rstrip())
        last=next((i for i in range(len(tokens)-1,-1,-1) if tokens[i].end==edge),None)
        if last is None:continue
        candidates=[]
        for first in range(last,-1,-1):
            token=tokens[first]
            if edge-token.start>32 or (first<last and token.end!=tokens[first+1].start):break
            if token.pos=='記号' or overlaps(token.start,edge,quoted):break
            if first<last and token.pos=='助詞':break
            # Do not freeze only the last noun of a compound or one auxiliary
            # from a compound predicate. The native whole word must be present.
            if first and tokens[first-1].end==token.start and tokens[first-1].pos!='記号':
                prior=tokens[first-1]
                # An unknown preceding piece does not establish a word
                # boundary. Nor is a bound verb after a noun a free word.
                if not prior.has_reading:
                    continue
                if (prior.pos in ('名詞','接頭詞') and (token.pos in ('名詞','助動詞')
                        or (token.pos=='動詞' and token.pos_sub.startswith(('非自立','接尾'))))):
                    continue
                if (prior.pos in ('動詞','形容詞','助動詞')
                        and token.pos in ('動詞','助動詞')):
                    continue
            if _native_mentioned_word(line[token.start:edge]):
                candidates.append((token.start,edge))
        if candidates:out.append(min(candidates))
    return out


@lru_cache(maxsize=_cache_size(2048))
def _native_inflected_form(surface):
    from morphology import dictionary_inflections
    return any(pos.startswith(('動詞,', '形容詞,', '助動詞,'))
               and form not in ('', '*', '基本形') and base != surface
               for pos, form, base, reading in dictionary_inflections(surface) or ())


def _unquoted_form_ranges(line, quoted):
    markers = tuple(_FORM_AFTER.finditer(line))
    if not markers:
        return []
    from morphology import tokenize
    tokens = tokenize(line)
    result = []
    for marker in markers:
        # 空白を説明ラベル側へ含めても、語の途中の末尾だけは取り出さない。
        edge = len(line[:marker.start()].rstrip())
        index = next((i for i in range(len(tokens)-1, -1, -1) if tokens[i].end == edge), None)
        token = tokens[index] if index is not None else None
        if (token is None or not token.has_reading
                or token.pos not in ('動詞', '形容詞', '助動詞')
                or token.infl_form in ('', '*', '基本形')
                or line[token.start:token.end] != token.surface
                or overlaps(token.start, token.end, quoted)):
            continue
        if index and tokens[index-1].end == token.start and tokens[index-1].pos != '記号':
            prior=tokens[index-1]
            if (not prior.has_reading or prior.pos in ('動詞','形容詞','助動詞')
                    or (prior.pos in ('名詞','接頭詞') and (token.pos=='助動詞'
                        or (token.pos=='動詞' and token.pos_sub.startswith(('非自立','接尾')))))):
                continue  # Do not freeze only the bound end of a larger expression.
        if _native_inflected_form(token.surface):
            result.append((token.start, token.end))
    return result


# 48-AAM / GPT-6 / 2026-09-12. A written uppercase code after an
# established noun names an item. Its letters are not stray kana keys.
# Require the original spelling, native noun and an actual right boundary;
# lowercase typing fragments and letters embedded in a word stay available.
_UPPER_IDENTIFIER = re.compile(r'(?<![A-Za-zＡ-Ｚａ-ｚ0-9０-９])'
    r'[A-ZＡ-Ｚ][A-ZＡ-Ｚ0-9０-９]{1,15}(?![A-Za-zＡ-Ｚａ-ｚ0-9０-９])')


@lru_cache(maxsize=_cache_size(4096))
def named_identifier_parts(line):
    matches=tuple(_UPPER_IDENTIFIER.finditer(line))
    if not matches:return []
    from morphology import tokenize,dictionary_inflections
    tokens=list(tokenize(line));out=[]
    for match in matches:
        start,end=match.span()
        following=next((t for t in tokens if t.start==end),None)
        if end<len(line) and not (line[end].isspace() or line[end] in '。、，．!?！？:：;；）」』】]'):
            if not (following and following.has_reading and following.pos=='助詞'):
                continue
        left=next((i for i,t in enumerate(tokens) if t.end==start),None)
        if left is None:continue
        heads=[]
        for i in range(left,-1,-1):
            token=tokens[i]
            if (not token.has_reading or token.pos!='名詞'
                    or (i<left and token.end!=tokens[i+1].start)):
                break
            head=line[token.start:start]
            if len(head)>24:break
            if not any('一'<=c<='鿿' or 'ァ'<=c<='ヶ' for c in head):continue
            if any(pos.startswith('名詞,') and not any(x in pos for x in ('非自立','接尾'))
                   for pos,form,lemma,reading in dictionary_inflections(head) or ()):
                heads.append(token.start)
        if heads:out.append((min(heads),start,end))
    return out


def named_identifier_ranges(line):
    return [(a,b) for a,code,b in named_identifier_parts(line)]


@lru_cache(maxsize=_cache_size(4096))
def _before_aside(line,pos):
    """pos のすぐ前が閉じた括弧の注記（空白を挟んでもよい）なら、その注記の前の位置。"""
    if __import__('os').environ.get('CN_LITERAL_GLOSS_SKIP_ASIDE')=='0':return None
    k=pos
    if k<=0 or line[k-1] not in ')）':return None
    close=line[k-1];open_='(' if close==')' else '（'
    j=line.rfind(open_,0,k-1)
    if j<0 or (k-1)-j>60 or any(c in '()（）' for c in line[j+1:k-1]):return None
    while j>0 and line[j-1] in ' 　':j-=1
    return j if j>0 else None


def native_reading_gloss_ranges(line):
    """48-ABC: the parenthesis explicitly repeats the preceding native reading.

    Compare original spellings only. Parentheses, a rare reading, or an
    unrelated kana phrase alone do not establish a reading annotation.
    Mixed katakana + hiragana glosses can include a repeated proper name.
    """
    matches=tuple(re.finditer(r'[（(]([^()（）\n]+)[）)]',line))
    if not matches:return []
    from morphology import tokenize,katakana_to_hiragana
    tokens=list(tokenize(line));out=[]
    for match in matches:
        if (match.group()[0],match.group()[-1]) not in (('（','）'),('(',')')):continue
        content=re.split('[、,]',match.group(1),maxsplit=1)[0]
        gloss=content.strip()
        if not gloss or not all('ぁ'<=c<='ゖ' or 'ァ'<=c<='ヶ' or c=='ー' for c in gloss):
            continue
        last=next((i for i,t in enumerate(tokens) if t.end==match.start()),None)
        if last is None:
            # 語と読みの括弧の間に、別の括弧の注記（語 (→ 出典)（よみ））が挟まる形は、注記を飛ばした所の語を見る
            # （2026-12-06 補正担当、写しのタブの正しい文）。CN_LITERAL_GLOSS_SKIP_ASIDE=0 で前のまま
            anchor=_before_aside(line,match.start())
            if anchor is not None:
                last=next((i for i,t in enumerate(tokens) if t.end==anchor),None)
        if last is None:continue
        reading=''
        for i in range(last,-1,-1):
            t=tokens[i]
            literal=bool(t.surface) and all('ぁ'<=c<='ゖ' or 'ァ'<=c<='ヶ' or c=='ー' for c in t.surface)
            if ((not t.has_reading and not literal) or t.pos=='記号' or match.start()-t.start>40
                    or (i<last and t.end!=tokens[i+1].start)):
                break
            # Kana gives its own written reading even when a name is not
            # in the dictionary. Kanji still needs native reading evidence.
            reading=(t.surface if literal else t.reading)+reading
            if (katakana_to_hiragana(reading)==katakana_to_hiragana(gloss)
                    and any('一'<=c<='鿿' for c in line[t.start:match.start()])):
                start=match.start(1)+len(content)-len(content.lstrip())
                out.append((start,start+len(gloss)))
                break
    return out


def _unquoted_error_ranges(line,quoted):
    """The proposition named by an explicit error label is literal evidence.

    GPT-6 Astra / 2026-09-14. The same という誤変換 marker used after
    quotes also names an unquoted example. Sentence/quotation punctuation
    bounds it; unrelated error vocabulary elsewhere supplies no protection.
    """
    return _unquoted_label_ranges(line,quoted,_AFTER)


def _unquoted_label_ranges(line,quoted,pattern,field_bound=False):
    # The explicit original label names written characters as data. Share
    # the existing sentence/quote boundary; a spelling label also stops at
    # the source field edge. No dictionary word or repair supplies a span.
    out=[]
    separators='。！？!?、,;；:：\n\r「」『』“”‘’"()（）'+('\t⇒' if field_bound else '')
    for marker in pattern.finditer(line):
        if field_bound and any(c in marker.group(0) for c in '\t\n\r⇒'):continue
        end=len(line[:marker.start()].rstrip())
        start=end
        while start and line[start-1] not in separators:start-=1
        while start<end and line[start].isspace():start+=1
        if start<end and not overlaps(start,end,quoted):out.append((start,end))
    return out


def _attested_report_token(part,surface,base_form=None):
    """The original report token, including its reading and full native row."""
    from morphology import dictionary_inflections
    if base_form is None:base_form=surface
    if not part or not part.has_reading or part.surface!=surface or part.base_form!=base_form:return False
    return any(':'.join(x for x in pos.split(',') if x!='*')==part.pos+(':'+part.pos_sub if part.pos_sub else '')
               and rd==part.reading and base==part.base_form and ('' if form=='*' else form)==part.infl_form
               for pos,form,base,rd in dictionary_inflections(surface) or ())


def _input_output_value_report(line,start,end):
    """Prove an asserted or named value; never parse its quoted characters."""
    if not 0<=start<end<len(line) or _PAIRS.get(line[start])!=line[end]:return False
    from morphology import tokenize
    named=_IO_VALUE_NAMED_AFTER.match(line,end+1)
    if named:
        # The same input/output label may follow its named value. Its exact
        # native quotative link and noun belong to this field, not the quote.
        suffix=line[end+1:]
        parts=tokenize(suffix)
        for name in ('link','label'):
            lo,hi=named.span(name);lo-=end+1;hi-=end+1
            part=next((t for t in parts if t.start==lo and t.end==hi),None)
            if not _attested_report_token(part,named.group(name)):return False
            if name=='link' and (part.pos!='助詞' or part.pos_sub!='格助詞:連語'):return False
            if name=='label' and part.pos!='名詞':return False
        edge=named.end()-(end+1)
        following=next((t for t in parts if t.start>=edge and t.surface.strip(' 　')),None)
        if following is None:return all(c in ' 　' for c in suffix[edge:])
        if (not edge<=following.start<following.end<=len(suffix)
                or suffix[following.start:following.end]!=following.surface
                or not all(c in ' 　' for c in suffix[edge:following.start])):return False
        # A compound such as input-device or a suru action is not a label
        # for the quoted value. Sentence/field ends need no following word.
        if following.surface[0] in '\t\r\n⇒。！？!?、，,;；:：':return True
        if not following.has_reading:return False
        if following.pos=='助詞' and following.pos_sub in (
                '格助詞:一般','係助詞','連体化','並立助詞'):
            return _attested_report_token(following,following.surface)
        if following.pos=='助動詞' and following.base_form in ('だ','です'):
            return _attested_report_token(following,following.surface,following.base_form)
        return False
    label=_IO_VALUE_BEFORE.search(line[:start])
    if not label or not _IO_VALUE_AFTER.match(line,end+1):return False
    parts=tokenize(line[:start])
    matched=[]
    for name in ('label','case'):
        a,b=label.span(name);surface=label.group(name)
        part=next((t for t in parts if t.start==a and t.end==b),None)
        if not _attested_report_token(part,surface):return False
        if name=='label' and part.pos!='名詞':return False
        if name=='case' and not (part.pos=='助詞' and part.pos_sub in ('係助詞','格助詞:一般')):return False
        matched.append(part)
    return all(c in ' 　' for c in line[matched[0].end:matched[1].start]+line[matched[1].end:start])


class _ExplicitLinkRanges:
    """Ranges owned by one correction's existing resource scope."""
    def __init__(self):self.ranges={}
    def close(self):self.ranges.clear()


def explicit_link_ranges(line):
    """Use complete visible-link ranges without retaining text across requests."""
    from analysis_context import check_current_request
    from ime_session import retain
    check_current_request()
    cache,shared=retain(_ExplicitLinkRanges())
    ranges=cache.ranges.get(line)
    if ranges is None:
        from text_links import find_links
        ranges=tuple((link.start,link.end) for link in find_links(line))
        check_current_request()
        cache.ranges[line]=ranges
    result=list(ranges)
    check_current_request()
    return result


_KANA_QUOTE = re.compile(r'「([ぁ-ゖ゛゜ー]+)」')
_KANA_TYPED_AFTER = re.compile(r'\s*(?:の)?\s*(?:入力|打鍵|表記|綴り)')


def _kana_pair_quotes(line):
    """かな（゛゜を含む）だけのかぎ括弧の語句が打った字そのものの話である形（2026-11-19 うに 誤判定タブ:
    「さいでいか」は「さいて゛いか」入力の… の 「さいでいか」 を 最大化 に直していた。判断役 H）:
    H1 閉じ括弧のすぐ後ろが 入力・打鍵・表記・綴り（「…」入力の）。H2 1行に2つ在り、互いに同じ読みか2字までの違い
    （浮いた ゛゜ を前の字に合わせて比べる）で、表記を比べている。どちらも括弧の中を守る。CN_LITERAL_KANA_PAIR=0 で前のまま"""
    import os
    if os.environ.get('CN_LITERAL_KANA_PAIR')=='0':return []
    found=[m for m in _KANA_QUOTE.finditer(line)]
    out=[m.span(1) for m in found if _KANA_TYPED_AFTER.match(line,m.end())]
    if len(found)>=2:
        import unicodedata,difflib
        def norm(t):
            return unicodedata.normalize('NFC',t.replace('゛','\u3099').replace('゜','\u309a'))
        for i,a in enumerate(found):
            for b in found[i+1:]:
                x,y=norm(a.group(1)),norm(b.group(1))
                diff=sum(max(i2-i1,j2-j1) for tag,i1,i2,j1,j2 in difflib.SequenceMatcher(None,x,y,autojunk=False).get_opcodes() if tag!='equal')
                if diff<=2 and max(len(x),len(y))>=3:
                    out.extend((a.span(1),b.span(1)))
    return out


_ARROW_PAIR = re.compile(r'([^\s、。,，:：;；()（）「」『』\[\]【】→⇒]+)\s*[→⇒]\s*[（(「『【]?([^\s、。,，:：;；()（）「」『』\[\]【】→⇒]+)')


def _kanji_reads_as(face,reading):
    """face の漢字を1字ずつ字の読み（音・訓）に、かなをそのまま置いて reading になるか（雪ぐに＝ゆきぐに: 解析が
    雪ぐ と切って読めない並び）。漢字は1字ずつ字の表の読みだけ"""
    if not reading or not any('一'<=c<='鿿' for c in face):return False
    try:
        import kanji_onkun
    except Exception:
        return False
    def kh(c):return chr(ord(c)-0x60) if 'ァ'<=c<='ヶ' else c
    def isk(c):return '一'<=c<='鿿' or c=='々'
    def go(i,j):
        if i==len(face):return j==len(reading)
        c=face[i]
        if isk(c) and i+1<len(face) and isk(face[i+1]):
            # 2字以上の漢字の並び（最大化）は語の読みで見る（字ごとの読みの組み合わせ さい｜たい｜か を通さない）
            k=i
            while k<len(face) and isk(face[k]):k+=1
            try:
                import kana_keep
                r=''.join(kh(x) for x in (kana_keep._reading(face[i:k]) or ''))
            except Exception:
                r=''
            return bool(r) and reading.startswith(r,j) and go(k,j+len(r))
        if isk(c):
            for r in kanji_onkun.readings_of(c) or ():
                r=''.join(kh(x) for x in r)
                if r and reading.startswith(r,j) and go(i+1,j+len(r)):return True
            return False
        return j<len(reading) and kh(c)==reading[j] and go(i+1,j+1)
    try:
        return go(0,0)
    except Exception:
        return False


def _arrow_pair_ranges(line):
    """「A → B」「A ⇒ B」で、A と B が似た字（読み）の並び（2026-12-02 うに 写しの解析: 字の直し方の例を書いた行の
    A を B に直していた）。字の直しの例そのものなので両側を守る。似ていない並び（設定 → 表示 の道順）は対象外。
    既定は見ない（2026-12-02 写しの比べ: うにの試しのタブは「打ち違い ⇒ 正しい形」で左を直すのを見る行で、左を守ると
    直らなくなった・77行）。CN_LITERAL_ARROW_PAIR=1 で見る。
    既定でも、A と B の読みが同じ（表記だけ違う: かな ⇒ 漢字まじり）並びは両側を守る（打ち違いではなく書き分けの例。
    読みの違う 打ち違い ⇒ 正しい形 は左を直す・2026-12-02 写しの比べ）。CN_LITERAL_ARROW_SAME_READ=0 で前のまま"""
    import os
    if '→' not in line and '⇒' not in line:return []
    same_only=os.environ.get('CN_LITERAL_ARROW_PAIR')!='1'
    right_only=os.environ.get('CN_LITERAL_ARROW_RIGHT')!='0'
    if same_only and os.environ.get('CN_LITERAL_ARROW_SAME_READ')=='0' and not right_only:return []
    import difflib
    def hira(t):
        try:
            from morphology import tokenize
            r=''.join((x.reading if x.has_reading else x.surface) for x in tokenize(t))
        except Exception:
            r=t
        return ''.join(chr(ord(c)-0x60) if 'ァ'<=c<='ヶ' else c for c in r)
    out=[]
    for m in _ARROW_PAIR.finditer(line):
        a,b=m.group(1),m.group(2)
        if a==b or max(len(a),len(b))>16:continue
        if same_only and right_only:
            # 読みの違う「打ち違い → 正しい形」の右（書いた人が正しい形として書いた側: たごんのつながり ⇒ たんごのつながり の
            # 右）は書き換えない。左は今までどおり直す（うにの試しのタブ）。左と右が似た読みの時だけ（2026-12-10 正しい文の紫の
            # 担当、写しのタブ: 右の たんご を 単語 に、手まえ を 手前 に替えていた）。CN_LITERAL_ARROW_RIGHT=0 で前のまま
            ra_,rb_=hira(a),hira(b)
            if ra_!=rb_ and difflib.SequenceMatcher(None,ra_,rb_,autojunk=False).ratio()>=0.5:
                out.append(m.span(2))
        if same_only and os.environ.get('CN_LITERAL_ARROW_SAME_READ')=='0':continue
        if same_only:
            # A がかなだけ（書き分けの例）の時だけ。漢字まじりの A（待ち外の補正 → 間違いの補正）は同じ読みの誤変換の例で、
            # 左を直す（2026-12-02 写しの比べ）
            if not all('ぁ'<=c<='ゖ' or 'ァ'<=c<='ヺ' or c=='ー' for c in a):continue
            ra=hira(a)
            for k in range(len(b),0,-1):
                # B の頭だけが A と同じ読み（にゅうりょくみす ⇒ 入力ミスまで…）でもよい
                if hira(b[:k])==ra or (k==len(b) and _kanji_reads_as(b,ra)):
                    out.extend((m.span(1),(m.start(2),m.start(2)+k)))
                    break
            continue
        if (difflib.SequenceMatcher(None,a,b,autojunk=False).ratio()>=0.5 or
                difflib.SequenceMatcher(None,hira(a),hira(b),autojunk=False).ratio()>=0.6):
            out.extend((m.span(1),m.span(2)))
    return out


def kana_head_gloss_ranges(line):
    """かなの見出しのすぐ後ろの括弧に、その読みの漢字の語が並ぶ（きしゅ（奇手、鬼手）・おしょくじけん（お食事券、…））。
    括弧の中のどれかの語の読みが前のかなと同じなら、かなは書き手が示した読みの見出しで、漢字に替えない
    （2026-12-06 補正担当、写しのタブの正しい文。native_reading_gloss_ranges の向きを逆にした形）。
    CN_LITERAL_KANA_HEAD=0 で前のまま"""
    if __import__('os').environ.get('CN_LITERAL_KANA_HEAD')=='0':return []
    from morphology import tokenize,katakana_to_hiragana
    def kana(c):return 'ぁ'<=c<='ゖ' or 'ァ'<=c<='ヶ' or c=='ー'
    out=[]
    for match in re.finditer(r'[（(]([^()（）\n]+)[）)]?',line):
        end=match.start()
        start=end
        while start>0 and kana(line[start-1]):start-=1
        if end-start<2:continue
        head=katakana_to_hiragana(line[start:end])
        for item in re.split('[、,，・/]',match.group(1)):
            item=item.strip()
            if not item or not any('一'<=c<='鿿' for c in item):continue
            try:toks=list(tokenize(item))
            except Exception:break
            if not toks or any(not t.has_reading and not all(kana(c) for c in t.surface) for t in toks):continue
            rd=''.join(t.surface if all(kana(c) for c in t.surface) else (t.reading or '') for t in toks)
            if katakana_to_hiragana(rd)==head:
                out.append((start,end));break
    return out


_AFFIX_QUOTE = re.compile(r'[「『]([〜～\-－][ぁ-ゖァ-ヶー\-－]{1,6}|[ぁ-ゖァ-ヶー]{1,6}[〜～\-－])[」』]')


def affix_example_ranges(line):
    """かぎ括弧の中が、〜・- で前か後ろの切れ目を示したかなの並び（「〜い」「-たがる」「たか-」）は、語の一部の形を
    示す例そのもの（2026-12-06 補正担当、写しのタブの正しい文）。CN_LITERAL_AFFIX_QUOTE=0 で前のまま"""
    if __import__('os').environ.get('CN_LITERAL_AFFIX_QUOTE')=='0':return []
    return [m.span(1) for m in _AFFIX_QUOTE.finditer(line)]


_CHAR_LIST = re.compile(r'([ぁ-ゖァ-ヶ゛゜a-zA-Z0-9])([.／/,，])[ぁ-ゖァ-ヶ゛゜a-zA-Z0-9](?:\2[ぁ-ゖァ-ヶ゛゜a-zA-Z0-9]){1,}(?![ぁ-ゖァ-ヶ一-鿿a-zA-Z0-9゛゜])')
_ONE_CHAR_QUOTE = re.compile(r'[「『]([^「」『』\s])[」』]')


def char_list_ranges(line):
    """1字ずつを同じ区切り（. / ,）で3つ以上並べた一覧（隣接キーの「た/て/い/ち」・「ん.き.ま.こ.み」）と、かぎ括弧の中が
    1字だけ（「゛」「と」）の所は、字そのものの話（2026-12-06 補正担当、写しのタブの正しい文）。
    並べの頭は行の頭・空白・括弧・区切りの後ろだけ（語の途中から始まる並びは見ない）。CN_LITERAL_CHAR_LIST=0 で前のまま"""
    if __import__('os').environ.get('CN_LITERAL_CHAR_LIST')=='0':return []
    out=[]
    for m in _CHAR_LIST.finditer(line):
        a=m.start()
        if a and not (line[a-1].isspace() or line[a-1] in '「『（(：:、'):continue
        out.append(m.span())
    out.extend(m.span(1) for m in _ONE_CHAR_QUOTE.finditer(line))
    # 濁点と半濁点を並べた所（゛゜は、単体で書く）も記号そのものの話
    # 付く字の後ろの ゛゜（ぬるかった゛゜）は打ち違いの跡なので、前がかな・漢字でない所だけ
    out.extend(m.span() for m in re.finditer('(?<![ぁ-ゖァ-ヺ一-鿿々])(?:゛゜|゜゛)',line))
    return out


def protected_ranges(line):
    """記述対象のコードポイント範囲。閉じていない引用や裸の括弧は対象外。"""
    if not isinstance(line,str) or not line:
        return []
    stack=[];found=explicit_link_ranges(line);quoted=[]
    for pos,ch in enumerate(line):
        if ch=='"':
            back=pos-1
            while back>=0 and line[back]=='\\':back-=1
            if (pos-1-back)%2:continue
        if stack and ch==stack[-1][1]:
            start,_close=stack.pop()
            quoted.append((start,pos+1))
            if not line[start+1:pos].strip():continue
            if (_AFTER.match(line,pos+1) or _CLASSIFIED_AFTER.match(line,pos+1) or _TYPED_AFTER.match(line,pos+1) or
                    _EXPRESSION_ASSERTION_AFTER.match(line,pos+1) or _INSCRIPTION_AFTER.match(line,pos+1) or
                    _SEARCH_QUERY_AFTER.match(line,pos+1) or
                    _input_output_value_report(line,start,pos) or
                    (_FORM_AFTER.match(line,pos+1) and _native_inflected_form(line[start+1:pos])) or
                    _SPELLING_AFTER.match(line,pos+1) or _SPELLING_BEFORE.search(line[:start]) or
                    _NAMING_AFTER.match(line,pos+1) or
                    _DESCRIBED_AFTER.match(line,pos+1) or _NAMING_BEFORE.search(line[:start]) or
                    (_WORD_AFTER.match(line,pos+1) and _native_mentioned_word(line[start+1:pos])) or
                    _BEFORE.search(line[max(0,start-64):start]) or
                    _ERROR_DEMONSTRATION_BEFORE.search(line[max(0,start-64):start])):
                found.append((start+1,pos))
        elif ch in _PAIRS:
            stack.append((pos,_PAIRS[ch]))
        elif ch in _CLOSE:
            # 対応しない閉じ括弧をまたいで外側を保護しない。
            quoted.extend((start,pos+1) for start,_ in stack)
            stack.clear()
    quoted.extend((start,len(line)) for start,_ in stack)
    found.extend(m.span(1) for m in _BARE_NAME.finditer(line))
    for pattern in (_REWRITE_PAIR,_JUDGED_REWRITE_PAIR,_CHANGE_REPORT_PAIR):
        for match in pattern.finditer(line):
            if pattern is _CHANGE_REPORT_PAIR and _declared_correction(line,match):
                found.append(match.span(2));continue
            found.extend((match.span(1),match.span(2)))
    found.extend(_kana_pair_quotes(line))
    found.extend(_arrow_pair_ranges(line))
    found.extend(_unquoted_error_ranges(line,quoted))
    found.extend(_unquoted_label_ranges(line,quoted,_SPELLING_AFTER,field_bound=True))
    found.extend(_unquoted_form_ranges(line,quoted))
    found.extend(_unquoted_word_ranges(line,quoted))
    found.extend(named_identifier_ranges(line))
    found.extend(native_reading_gloss_ranges(line))
    found.extend(kana_head_gloss_ranges(line))
    found.extend(affix_example_ranges(line))
    found.extend(char_list_ranges(line))
    from mark_usage import intentional_ranges
    found.extend(intentional_ranges(line))
    merged=[]
    for a,b in sorted(found):
        if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
        else:merged.append((a,b))
    return merged


def masked_case_ranges(line,ranges):
    """Original grammatical cases still bound to a shielded lexical atom.

    Masking its letters removes content, not its boundary. An actual native
    case at that exact edge is not a newly sentence-initial particle. This
    supplies no noun meaning, reading or candidate for the protected text.
    """
    if not ranges:return []
    from morphology import tokenize,dictionary_inflections
    parts=tokenize(line);edges={b for a,b in ranges}
    for a,b in ranges:
        if a and b<len(line) and _PAIRS.get(line[a-1])==line[b]:edges.add(b+1)
    from copy import copy
    result=[];cases=[]
    for edge in sorted(edges):
        # A declared lexical edge can split an unread token, not an actual
        # known word. Reparse unchanged source letters at that exact edge.
        if any(p.has_reading and p.start<edge<p.end for p in parts):continue
        suffix=tokenize(line[edge:])
        if suffix and suffix[0].start==0:
            t=copy(suffix[0]);t.start=edge;t.end=edge+suffix[0].end;cases.append(t)
    for t in cases:
        if (t.start not in edges or not t.has_reading or t.pos!='助詞'
                or not t.pos_sub.startswith(('格助詞','係助詞','連体化','並立助詞'))):continue
        if not any(pos.startswith('助詞,'+t.pos_sub.replace(':',',')+',') and rd==t.reading
                   for pos,form,base,rd in dictionary_inflections(t.surface) or ()):continue
        # The following native head supports the case, not the entire
        # predicate. Its own anomalous auxiliary remains independently bad.
        from contextual_repair import _source_clause_bounds
        from reading_segments import native_surface_nominal_heads
        from semantic_roles import native_verb_roles,predicate_roles
        _,end=_source_clause_bounds(line,t.start,t.end)
        tail=line[t.end:end]
        following=tokenize(tail)
        valid=False
        if t.pos_sub in ('連体化','並立助詞'):
            edge=next((part.start for part in following if part.pos=='助詞'),len(tail))
            valid=bool(native_surface_nominal_heads(tail[:edge]))
        elif following and following[0].start==0 and following[0].has_reading:
            head=following[0]
            exact=any(pos.startswith(head.pos+','+head.pos_sub.replace(':',',')+',')
                and (form==head.infl_form or head.pos=='名詞' and not head.infl_form
                     and form=='*' and base==head.surface) and rd==head.reading
                for pos,form,base,rd in dictionary_inflections(head.surface) or ())
            role_cases=('が','を') if t.surface in ('は','も') else (t.surface,)
            if exact and head.pos=='動詞' and head.pos_sub=='自立':
                valid=any(native_verb_roles(head.surface,head.infl_form,head.reading,
                    subject=case=='が',case=None if case in ('を','が') else case,
                    tail=tail[len(head.surface):],before=t.surface) for case in role_cases)
            elif exact and head.pos=='名詞' and head.pos_sub=='サ変接続':
                from semantic_roles import SUBJECT_VERB_ROLES
                valid=any(SUBJECT_VERB_ROLES.get(head.surface) if case=='が'
                    else predicate_roles(head.surface,case=None if case=='を' else case)
                    for case in role_cases)
        if valid:result.append((t.start,t.end))
    return result


# The protected lexical atom has no invented reading or semantic class.
# Its independently proved case/head edge lives only for this analysis.
from contextvars import ContextVar
from contextlib import contextmanager
_MASKED_CASE_CONTEXT=ContextVar('correctnote_masked_case_context',default=None)


@contextmanager
def masked_case_scope(source,ranges,masked,bound_cases):
    """Share the original case/head proof, never the entire predicate."""
    from morphology import tokenize
    proofs=[]
    if len(source)==len(masked):
        for start,end in bound_cases:
            if not 0<=start<end<=len(source):continue
            following=tokenize(source[end:])
            if not following or following[0].start!=0:continue
            stop=end+following[0].end
            if source[start:stop]==masked[start:stop]:
                proofs.append((start,end,stop))
    token=_MASKED_CASE_CONTEXT.set((masked,tuple(proofs)))
    try:yield
    finally:_MASKED_CASE_CONTEXT.reset(token)


@contextmanager
def masked_case_view(source,start,end):
    """Translate only an explicitly located source context into its view."""
    context=_MASKED_CASE_CONTEXT.get();proofs=[]
    if context is not None and 0<=start<=end<=len(source):
        original,bounds=context
        for a,b,stop in bounds:
            if start<=a<b<stop<=end and source[:stop]==original[:stop]:
                proofs.append((a-start,b-start,stop-start))
    token=_MASKED_CASE_CONTEXT.set((source[start:end],tuple(proofs)))
    try:yield
    finally:_MASKED_CASE_CONTEXT.reset(token)


def masked_case_head_bound(text,start,end,head_end):
    """A candidate keeps the same proved source edge and whole head."""
    context=_MASKED_CASE_CONTEXT.get()
    if context is None:return False
    original,bounds=context
    return ((start,end,head_end) in bounds
            and text[:head_end]==original[:head_end])


def proved_masked_word_ranges(line,ranges):
    """A partly protected, positively proved native word keeps its own edge.

    An entire clause proof never expands a mask across other source words.
    Native word membership alone is not proof of its grammatical connection.
    """
    from morphology import tokenize
    words=[(t.start,t.end) for t in tokenize(line) if t.has_reading
           and t.pos in ('名詞','動詞','形容詞','副詞','連体詞','感動詞')
           and any(t.start<=a<b<=t.end and (a,b)!=(t.start,t.end) for a,b in ranges)]
    if not words:return ()
    from reading_segments import native_context_ranges
    proved=set(native_context_ranges(line))
    return tuple(word for word in words if word in proved)


def masked_word_spelling_range(line,ranges,start,end,face):
    """Blank protection does not create a lexical boundary inside a word.

    This only withholds same-reading spelling at the original masked edge.
    A real key repair or a separate source word retains its own validation.
    """
    if not 0<=start<end<=len(line) or overlaps(start,end,ranges):return None
    edges={start for a,b in ranges if b==start}|{end for a,b in ranges if a==end}
    if not edges or line[start:end]==face:return None
    from morphology import tokenize,native_spelling_only
    if not native_spelling_only(line[start:end],face):return None
    for word in tokenize(line):
        if any(word.start<edge<word.end for edge in edges):
            return word.start,word.end
    return None


def overlaps(a,b,ranges):
    # 挿入点は範囲の内側だけを覆う。始点/終点の外側の文字は保持範囲を変えない。
    return any((x<a<y if a==b else a<y and x<b) for x,y in ranges)


def subtract_ranges(items,ranges):
    """範囲の外側の判定だけを残す。不正データは結果契約の検査へ渡す。"""
    if not isinstance(items,(list,tuple)):
        return items
    out=[]
    for item in items:
        if (not isinstance(item,(list,tuple)) or len(item)<2 or
                type(item[0]) is not int or type(item[1]) is not int or item[0]>=item[1]):
            out.append(item);continue
        pieces=[(item[0],item[1])]
        for x,y in ranges:
            next_pieces=[]
            for a,b in pieces:
                if b<=x or y<=a:next_pieces.append((a,b));continue
                if a<x:next_pieces.append((a,x))
                if y<b:next_pieces.append((y,b))
            pieces=next_pieces
        out.extend((a,b,*item[2:]) for a,b in pieces)
    return out
