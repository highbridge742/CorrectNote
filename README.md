<h1>CorrectNote 説明書</h1>
<p class="muted">バージョン 1.20.1</p>
<p class="lang-switch"><a href="README.en.md">English</a></p>
<p class="store-badge"><a href="https://apps.microsoft.com/detail/9NJZGX71LHTZ?referrer=appbadge&amp;mode=direct"><img src="https://get.microsoft.com/images/ja%20dark.svg" width="200" alt="Microsoft Store から入手"></a> <a href="https://github.com/highbridge742/CorrectNote/releases/latest/download/CorrectNote.exe"><img src="assets/readme_manual/manual-091.svg" width="200" alt="GitHub から最新版を直接ダウンロード"></a></p>


<a name="intro"></a>
<section>
<h2>CorrectNoteとは</h2>
<p class="intro-copy">
効率よく文字を編集できるメモ帳です。<br>
文脈を理解し、誤字を自動で補正します。<br>
また、<br>
別ウィンドウ操作中の時でも入力欄を出してメモを取る機能や、<br>
近くの文字をコピー、複数の行を選択、カーソル移動などの基本操作を<br>
通常の2倍の早さで実行する機能があります。
</p>
<figure class="guide-shot intro-animation"><a href="assets/readme_manual/manual-001.gif"><img src="assets/readme_manual/manual-001.gif" width="800" height="420" alt="誤字が自動で直る様子、ブラウザの上で簡易入力に書いて欄へ入れる様子、日本語の区切りでカーソルを動かして行をコピーする様子を順に見せるアニメーション"></a></figure>
<hr style="border:0;border-top:1px solid var(--rule);margin:18px 0 22px;">

<div class="grid2">
<div class="card">
<h3><span class="dot"></span>オフラインで完結</h3>
<p style="margin-bottom:0">
ネット通信やAIは使いません。APIは不要、アカウントも不要です。<BR>
  入力した内容がパソコンの外に出ることはなく、すべてローカルで実行されます。
</p>
</div>
</div>
</section>

<a name="picture-index"></a>
<nav class="picture-index" aria-labelledby="contents-heading">
<a name="contents-heading"></a>
<h2>目次</h2>
<p>クリックで移動します。</p>
<div class="toc-columns">
<ol class="toc-column">
<li><a href="#screen">画面の見かた</a></li>
<li><a href="#predict">予測候補 ― 続きの文字を出す</a></li>
<li><a href="#choose">再変換 ― 候補から選び直す</a><ul><li><a href="#guide-reinput">再入力変換 ― 確定した語の読みを直して変換する</a></li></ul></li>
<li><a href="#quick">簡易入力ウィンドウ</a><ul><li><a href="#guide-quick">簡易入力ウィンドウで下書きし、Escで閉じて元の欄へ自動で貼り付ける</a></li></ul></li>
<li><a href="#quick-selected-text">選択した文字を簡易入力へ取り込む</a></li>
<li><a href="#pick">単語を拾って引用する</a><ul><li><a href="#guide-quote">カーソルを置き、本文をクリック／ドラッグして引用する</a></li></ul></li>
<li><a href="#bracket">括弧で括る</a><ul><li><a href="#guide-bracket">選択範囲をボタン／F2で括る</a></li></ul></li>
<li><a href="#listmode">箇条書き・選択範囲の文字種</a><ul><li><a href="#guide-list">本文の文字をクリック／ドラッグして1行ずつ並べる</a></li></ul></li>
<li><a href="#wordbook">単語帳</a><ul><li><a href="#guide-wordbook">文字を登録し、クリックで貼り付ける</a></li></ul></li>
<li><a href="#bulk-insert">一括挿入</a><ul><li><a href="#guide-bulk">複数行の指定位置に同じ文字を入れる</a></li></ul></li>
<li><a href="#lineselect">行をまるごと選ぶ</a></li>
<li><a href="#dragscroll">余白のドラッグでスクロール</a><ul><li><a href="#guide-right-scroll">右クリックしたままドラッグしてスクロールする</a></li></ul></li>
<li><a href="#overview">縮小表示 ― 右ダブルクリック</a><ul><li><a href="#guide-overview">右ボタンを2回押し、2回目を押したまま動かす</a></li></ul></li>
</ol>
<ol class="toc-column" start="14">
<li><a href="#edit">編集の基本機能</a><ul><li><a href="#guide-autosave">保存せずに閉じても次回続きを開く</a></li></ul></li>
<li><a href="#wheel-tabs">ホイールでタブを往復する</a><ul><li><a href="#guide-tabs">ホイールで別のタブへ切り替える</a></li></ul></li>
<li><a href="#search-replace">検索と置換</a><ul><li><a href="#guide-search-return">Ctrl＋Fで検索し、検索前の位置へ戻る</a></li></ul></li>
<li><a href="#goto">Ctrl＋G ― 行へ移る・文字を探す</a></li>
<li><a href="#bookmarks">ブックマーク</a><ul><li><a href="#guide-bookmarks">行番号のダブルクリックで登録し、ボタン／Alt＋上下で移動</a></li></ul></li>
<li><a href="#keyboard-layout">キーボードの配列と形</a></li>
<li><a href="#undo-redo">Undo／Redoの表示</a></li>
<li><a href="#ruler-rows">ルーラーで行に目印を置く</a></li>
<li><a href="#toolbar-settings">ボタンの表示と並べ替え</a></li>
<li><a href="#display">表示の設定</a><ul><li><a href="#guide-whitespace">表示メニューで空白の目印を表示する</a></li><li><a href="#guide-typing-pointer">本文に入力するとポインターが隠れる</a></li></ul></li>
<li><a href="#appearance">外見 ― 配色と装飾</a></li>
<li><a href="#ctrl-navigation">Ctrlキーによるカーソル移動</a><ul><li><a href="#guide-cursor">Ctrl＋左右キーで日本語向けにカーソル移動</a></li><li><a href="#guide-cursor-vertical">Ctrl＋上下キーで本文のまとまりを移動</a></li></ul></li>
<li><a href="#edit-shortcuts">編集のショートカット</a><ul><li><a href="#guide-capslock">CapsLockで文字を削除</a></li><li><a href="#guide-copy">F1でコピー</a></li><li><a href="#guide-enter">F3でエンター</a></li><li><a href="#guide-paste">F4でペースト</a></li></ul></li>
<li><a href="#shortcuts">ショートカット一覧</a></li>
<li><a href="#privacy">保存するもの</a></li>
<li><a href="#credits">ライセンスと出典</a></li>
</ol>
</div>
</nav>

<a name="screen"></a>
<section>
<hr class="section-rule">
<h2>画面の見かた</h2>
<p class="sec-intro">2つの画面レイアウトがあります。<br>
  <b>左右に並べる</b> と <b>1つにまとめる</b> のボタンで、いつでも切り替えられます。</p>
<figure class="guide-shot"><a href="assets/readme_manual/manual-002.png"><img src="assets/readme_manual/manual-002.png" width="502" height="103"></a><br>
  <figcaption>ウインドウ右上のボタンからレイアウトを切り替えます。</figcaption></figure>


<hr class="section-rule">

<h3><span class="dot"></span>左右に並べるレイアウト</h3>
<p>左の欄に文字を入力すると、自動で誤字や不自然な点を判定し、右に補正した文字を表示します。</p>
<table>
<tr><th>入力欄</th><th>補正欄</th></tr>
<tr><td>文字入力を<mark>性格</mark>に反映する</td><td>文字入力を<b>正確</b>に反映する</td></tr>
</table>

<hr class="section-rule">

<h3><span class="dot"></span>1つにまとめるレイアウト</h3>
<p>
入力欄と補正欄をひとつにまとめ、画面を広く使えるようにしたレイアウトです。<BR>
誤字は自動で補正され、入力した文字を置き換えます。
</p>
<table>
<tr><th>入力欄</th></tr>
<tr><td>文字入力を<mark>正確</mark>に反映する</td></tr>
</table>


<hr class="section-rule">

<h3><span class="dot"></span>色の意味</h3>
<p><img src="assets/readme_manual/manual-089.svg" width="914" height="52" alt="色の意味。薄い赤＝補正の候補がある箇所、紫＝不自然な文字列、薄い灰色＝マウスが乗っている語（選び直せる合図）、黄色＝検索で見つかった箇所。"></p>
<figure class="guide-shot"><a href="assets/readme_manual/manual-092.png"><img src="assets/readme_manual/manual-092.png" width="1064" height="490" alt="入力欄の「会議」が黄色、「いきまし」の「し」が薄い赤、「週末の予定はぬぇふぉです」が紫で塗られ、補正欄では「いきます」に直っている画面。"></a></figure>

<p>行番号に表示される茶色の縦線は、解析中の行を表します。
  解析が済むと補正を反映し、縦線が消えます。</p>
<figure class="guide-shot"><a href="assets/readme_manual/manual-093.png"><img src="assets/readme_manual/manual-093.png" width="1064" height="492" alt="4行の文を貼った直後、1〜4行目の行番号の右に茶色の縦線が出ている画面。"></a></figure>
<figure class="guide-shot"><a href="assets/readme_manual/manual-094.png"><img src="assets/readme_manual/manual-094.png" width="1064" height="492" alt="解析が済み、縦線が消えて語に色が付いた画面。"></a><figcaption>解析が済むと、接続詞や助詞は一回り小さく表示されます。</figcaption></figure>

</section>

<a name="predict"></a>
<section>
<hr class="section-rule">
<h2>予測候補 ― 続きの文字を出す</h2>
<p>
カーソルの右に文字がない時、後ろに続く予測候補を出します。<BR>
クリックで挿入するか、<span class="kbd">F5</span>キーを押すと候補を選べるようになります。
</p>
<figure class="guide-shot"><a href="assets/readme_manual/manual-095.gif"><img src="assets/readme_manual/manual-095.gif" width="1064" height="607" alt="「明日の会議で」の後ろに予測の候補が出て、F5で同じ場所のまま選べるようにし、↓で「は」を選んでEnterで入れると、続けて次の予測が出る様子。"></a></figure>
<p>
行頭では「・ ※ ◆ ■」のように見出し向けの候補を、文末では「？ ！ … ⇒」や閉じる括弧などの候補を出します。<BR>
行頭と文末の候補は、オプションで任意の文字を登録できます。
</p>
<figure class="guide-shot"><a href="assets/readme_manual/manual-096.gif"><img src="assets/readme_manual/manual-096.gif" width="1064" height="607" alt="空いた行の行頭で予測の候補が出て、F5で同じ場所のまま選べるようにし、↓で「※」を選んでEnterで入れる様子。"></a></figure>
<p>
再度<span class="kbd">F5</span>キーを押すと選択範囲が左に遡り、再変換を開始します。
</p>
<p class="guide-back"><a href="#picture-index">目次に戻る</a></p>
</section>

<a name="choose"></a>
<section>
<hr class="section-rule">
<h2>再変換 ― 候補から選び直す</h2>
<p class="sec-intro">確定済みの単語を再変換できます。</p>

<figure class="guide-shot"><a href="assets/readme_manual/manual-003.gif"><img src="assets/readme_manual/manual-003.gif" width="1064" height="527" alt="「会議の資料と見出しを確認します。」の末尾でF5を押すたび、候補を開く対象の語が「します」「確認」「見出し」「資料」と左へ移り、Escで閉じる様子。"></a></figure>

<p>
<span class="kbd">F5</span> を押すと、カーソル位置の単語が選択され、変換候補が開きます。<BR>
<span class="kbd">F5</span> を押すたびに、対象がひとつ左の語へ移ります。行の先頭まで来たら、前の行の末尾へ選択を遡ります。
</p>

<h3><span class="dot"></span>左右キーで対象を変更</h3>
<p>
<span class="kbd">←</span><span class="kbd">→</span> キーで<b>対象の語を前後に移せます</b>。<BR>
<span class="kbd">↑</span><span class="kbd">↓</span> キーで候補を選び、エンターまたはスペースで決定します。
</p>

<h3><span class="dot"></span>範囲選択で選ぶ</h3>
<p>
<b>範囲をドラッグで選んでから</b>右クリックすると、選んだ範囲で候補を探します。
</p>

<h3><span class="dot"></span>オンマウスで選ぶ</h3>
<p>
単語の上にマウスを少し止めると、その単語の候補の一覧が出ます。<BR>
<span class="kbd">↑</span><span class="kbd">↓</span> キーかクリックで選びます。単語ひとつに絞れない所や、URL の上では出ません。<BR>
編集メニューの「オンマウスで候補を出す」（初期値オン）で切り替えられます。
</p>

<h3><span class="dot"></span>候補の一覧から再入力変換へ</h3>
<p>
候補の一覧が開いているとき、上下キーで候補を選ぶ前に <span class="kbd">スペース</span> を押す（または <span class="kbd">Ctrl</span> を素早く2回押す）と、<BR>
<a href="#guide-reinput">再入力変換</a>が始まります。
</p>

<p class="guide-back"><a href="#picture-index">目次に戻る</a></p>
<hr class="section-rule">


<a name="guide-reinput"></a>
<article class="picture-guide">
<h3>再入力変換 ― 確定した語の読みを直して変換する</h3>
<p>選択範囲をひらがなに戻し、キーボードで編集を加えてから変換できます。</p>
<figure class="guide-shot"><a href="assets/readme_manual/manual-004.gif"><img src="assets/readme_manual/manual-004.gif" width="1102" height="427"></a></figure>
  
<p>F5キーを通さず、範囲を選択してスペースキーを押すだけでも再入力変換を開始できます。</p>
<p class="guide-note">範囲の外へカーソルを出すと、再入力変換は終わります。<br>字を変えていなければ元の字に戻り、字を変えていれば変換して終わります。</p>
<p class="guide-back"><a href="#picture-index">目次に戻る</a></p></article>
</section>

<a name="quick"></a>
<section>
<hr class="section-rule">
<h2>簡易入力ウィンドウ</h2>
<p class="sec-intro">別のアプリを使っている最中でも、下書きをすぐに書ける小さなウィンドウです。<BR>
  簡易入力はほかのウィンドウより手前に表示されます。</p>

<figure class="guide-shot"><a href="assets/readme_manual/manual-005.gif"><img src="assets/readme_manual/manual-005.gif" width="1256" height="590"></a></figure>
  
<a name="guide-quick"></a>
<article class="picture-guide">
<h3>簡易入力ウィンドウで下書きし、Escで閉じて元の欄へ自動で貼り付ける</h3>
<p>Escで簡易入力ウィンドウを閉じます。<BR>
  閉じると、開く前に使っていたウィンドウの入力欄へ内容をペーストします。</p>
  
<h3><span class="dot"></span>こんなときに使えます</h3>
<ul>
<li><b>思いつきをすぐにメモする。</b>作業中に浮かんだことを簡易入力へ書き、<span class="kbd">Esc</span> で閉じると本体のメモへ残せます。</li>
<li><b>Slackなどに送る文章を先に整える。</b> 簡易入力の中では <span class="kbd">Enter</span> が改行になるので、送信を気にせず複数行の下書きを書けます。Escで閉じると、初期設定では下書きが元の送信欄へ自動で貼り付けられます。</li>
</ul>

</section>

<a name="quick-selected-text"></a>
<section>
<hr class="section-rule">
<h2>文字を簡易入力へ取り込む</h2>
<p>範囲選択して簡易入力を開くと、文字を簡易入力ウィンドウに複製します。<BR>
  ブラウザに書かれた文字も取り込めます。</p>
<figure class="guide-shot"><a href="assets/readme_manual/manual-006.gif"><img src="assets/readme_manual/manual-006.gif" width="1066" height="560" alt="ブラウザのページで文字を選び、Ctrl+Insertで簡易入力を開くと、選んだ文字が入っている様子。"></a></figure>
  
<p>Excelのセルなど表の文字は、列の間をタブ、行の間を改行で区切って取り込みます。</p>

<p class="guide-back"><a href="#picture-index">目次に戻る</a></p>
</section>



<a name="pick"></a>
<section>
<hr class="section-rule">
<h2>単語を拾って引用する</h2>
<p class="sec-intro">近くの単語をカーソル位置に複製します。</p>

<figure class="guide-shot"><a href="assets/readme_manual/manual-008.gif"><img src="assets/readme_manual/manual-008.gif" width="1064" height="347"></a></figure>

<a name="guide-quote"></a>
<article class="picture-guide">
文字を選択していない状態で <b>F1</b> を押すと、引用モードを実行します。<BR>
  次に、単語をクリックするか範囲をドラッグすると、カーソル位置に複製し、引用モードを終わります。<BR>

<h3><span class="dot"></span>行番号を入力して引用する</h3>
<p>引用モードで行番号を入力して <span class="kbd">Enter</span> を押すと、その行の本文が入ります。<BR>
  <b>-1</b> は1行前、<b>+1</b> は1行後を複製します。</p>

<h3><span class="dot"></span>数式を入力して計算する</h3>
<p>引用モードで数式を入力して <span class="kbd">Enter</span> を押すと、補正欄に計算結果を表示します。</p>

<p class="guide-back"><a href="#picture-index">目次に戻る</a></p></article>
</section>


<a name="bracket"></a>
<section>
<hr class="section-rule">
<h2>括弧で括る</h2>
  <p>ツールバーのボタン、または<B>F2</B>で、文字を括弧で囲めます。</p>
  <figure class="guide-shot"><a href="assets/readme_manual/manual-009.gif"><img src="assets/readme_manual/manual-009.gif" width="1064" height="347" alt="「資料」を選び、「」ボタン、F2、F2、Escの順に押す様子。"></a></figure>
  
<a name="guide-bracket"></a>
<article class="picture-guide">
  
  <p>範囲を選択して押すと、選んだ文字を括弧で囲みます。<BR>
  選択していないときは、カーソルの位置に括弧を入れます。</p>
<p><span class="kbd">F2</span> を続けて押すと、括弧の種類が（）→「」→『』→【】→“” の順に変わります。<BR>
  <span class="kbd">Esc</span> で括弧を取り消します。</p>
  
<table class="keys">
<tr><th>ボタン</th><th>括弧の種類</th></tr>
<tr><td class="k">（）</td><td>丸括弧</td></tr>
<tr><td class="k">「」</td><td>かぎ括弧</td></tr>
<tr><td class="k">『』</td><td>二重かぎ括弧</td></tr>
<tr><td class="k">【】</td><td>すみ付き括弧</td></tr>
<tr><td class="k">“”</td><td>ダブルクォーテーション</td></tr>
</table>

<p class="guide-back"><a href="#picture-index">目次に戻る</a></p></article>
</section>


<a name="listmode"></a>
<section>
<hr class="section-rule">
<h2>箇条書き</h2><a name="guide-list"></a>
<article class="picture-guide">

<p>選択した順に1行ずつ並べます。</p>
  <figure class="guide-shot"><a href="assets/readme_manual/manual-010.gif"><img src="assets/readme_manual/manual-010.gif" width="1064" height="347" ></a></figure>


<p>メニューの <b>箇条書き</b> を押すと箇条書きモードを実行します。<BR>
  本文の単語をクリックするか、範囲をドラッグすると、カーソル行の下に複製します。<BR>
  複製後は箇条書きモードが継続しているので、次に選択した範囲がまた下の行に複製されます。<BR>
  <span class="kbd">Esc</span> で箇条書きモードを終わります。</p>


<h3><span class="dot"></span>簡易入力したあとの文字を整える</h3>  
<p>簡易入力を閉じて本文に文字を送り、背景色が付いている間に <b>箇条書き</b> を押すと、<BR>
  色の付いた部分を1行ずつ並べます。</p>

<p class="guide-back"><a href="#picture-index">目次に戻る</a></p></article>



<hr class="section-rule">

<h3><span class="dot"></span>選択範囲の文字種を変える</h3>
<p>選択範囲を <span class="kbd">F6</span> でひらがな、<span class="kbd">F7</span> でカタカナ、<span class="kbd">F8</span> で半角に変えます。<BR>
  <span class="kbd">F9</span> は JISかな配列の英数字キー列に変えます。</p>
  
<figure class="guide-shot"><a href="assets/readme_manual/manual-013.gif"><img src="assets/readme_manual/manual-013.gif" width="1064" height="347"></a><figcaption>確定済みの文字も、F6でひらがなになります。</figcaption></figure>

<p class="guide-back"><a href="#picture-index">目次に戻る</a></p></article>
</section>


<a name="wordbook"></a>
<section>
<hr class="section-rule">
<h2>単語帳</h2>
<p class="sec-intro">よく使う単語を登録しておき、クリックでペーストします。<BR>
別のアプリやブラウザなどにもペーストできます。</p>

  <figure class="guide-shot"><a href="assets/readme_manual/manual-016.gif"><img src="assets/readme_manual/manual-016.gif" width="1074" height="347"></a><figcaption>単語帳の語をクリックすると、カーソルの位置に入ります。<BR>
</figcaption></figure>

<h3><span class="dot"></span>登録</h3>
<p>単語帳の <b>追加</b> を押してから、本文の単語をクリックするか、範囲をドラッグすると登録できます。</p>

<figure class="guide-shot"><a href="assets/readme_manual/manual-017.png"><img src="assets/readme_manual/manual-017.png" width="200" height="160"></a></figure>

<p><span class="kbd">Ctrl+Alt+Insert</span> または <span class="kbd">Ctrl+Alt+Shift+-</span> で、別のアプリを使っている最中でも単語帳を開閉できます。</p>

<p>語を押したまま上下に動かすと、並べ替えられます。<BR>
  語を消すときは、右クリックして「消す」を選びます。</p>
<figure class="guide-shot"><a href="assets/readme_manual/manual-014.png"><img src="assets/readme_manual/manual-014.png" width="256" height="177" alt="単語帳の語をドラッグして並べ替えている画面。入る位置に線が出ています。"></a></figure>

<a name="guide-wordbook"></a>
<article class="picture-guide">
  
<p class="guide-back"><a href="#picture-index">目次に戻る</a></p></article>
</section>

<a name="bulk-insert"></a>
<section>
<hr class="section-rule">
<h2>一括挿入</h2>
<a name="guide-bulk"></a>
<article class="picture-guide">
<h3>複数行の指定位置に同じ文字を入れる</h3>
<p>選択した各行の同じ位置に、同じ文字をまとめて入れます。</p>
<p>範囲を選択して <b>一括挿入</b> を押します。<BR>
  「先頭から」か「末尾から」を選び、挿入位置を指定。挿入する文字を入力します。<BR>
  
<figure class="guide-shot"><a href="assets/readme_manual/manual-022.png"><img src="assets/readme_manual/manual-022.png" width="1064" height="492" alt="縦線が各行の選択部分の先頭へ移りました。"></a><figcaption>挿入位置に縦線が表示されます。</figcaption></figure>

<figure class="guide-shot"><a href="assets/readme_manual/manual-023.png"><img src="assets/readme_manual/manual-023.png" width="1064" height="492" alt="3行それぞれの選択部分の先頭へ「【確認】」が入りました。"></a><figcaption>各行に「【確認】」が入りました。</figcaption></figure>
<p><b>実行を戻す</b> で、直前の一括挿入を取り消します。<span class="kbd">Esc</span> で閉じます。</p>
<p class="guide-back"><a href="#picture-index">目次に戻る</a></p></article>
</section>

<a name="lineselect"></a>
<section>
<hr class="section-rule">
<h2>行をまるごと選ぶ</h2>

<p>選択の上下の端にある空白行を自動で外します。</p>
<figure class="guide-shot"><a href="assets/readme_manual/manual-027.gif"><img src="assets/readme_manual/manual-027.gif" width="1064" height="347" alt="2行目の空白行から5行目の空白行までドラッグし、離すと上下の空白行が選択から外れる様子。"></a><figcaption>離すと本文の行だけが選ばれます。</figcaption></figure>

<p>行番号をクリックすると、その行を選択します。<BR>
  上下にドラッグすると、複数の行を選べます。</p>
<figure class="guide-shot"><a href="assets/readme_manual/manual-026.gif"><img src="assets/readme_manual/manual-026.gif" width="1064" height="347" alt="行番号の2行目から4行目までドラッグして選び、続けてShift＋スペースとShift＋↑で選ぶ様子。"></a></figure>


<h3><span class="dot"></span>キーボードで選ぶ</h3>
<p><b>Shift+スペース</b> で、カーソルのある行を選びます。<BR>
  もう一度押すとコピーします。<BR>

<figure class="guide-shot"><a href="assets/readme_manual/manual-028.gif"><img src="assets/readme_manual/manual-028.gif" width="1064" height="347" alt="1行目でShift+スペースを押して行を選び、もう一度押してコピーし、3行目の「貼り付け先：」の後ろでF4を押して貼り付ける様子。"></a></figure>

<h3><span class="dot"></span>行番号を右クリックしてスクロールする</h3>
<p>行番号を右クリックして <b>この行が上に来る位置にスクロール</b> を選ぶと、その行が画面の一番上に来ます。<BR>
  同じメニューで、中央に来る位置も選べます。</p>
<figure class="guide-shot"><a href="assets/readme_manual/manual-029.gif"><img src="assets/readme_manual/manual-029.gif" width="1064" height="527" alt="画面の下のほうにある9行目の行番号を右クリックし、「この行が上に来る位置にスクロール」を選ぶと、9行目が画面の一番上に来る様子。"></a><figcaption>9行目が画面の一番上に来ます。</figcaption></figure>
</section>

<a name="dragscroll"></a>
<section>
<hr class="section-rule">
<h2>余白のドラッグでスクロール</h2>
<p class="sec-intro">文字のない余白を右クリックしたまま上下に動かすと、画面がスクロールします。<BR>
  タッチ操作のモニターでは、1本指でなぞってスクロールできます。</p>
<a name="guide-right-scroll"></a>
<article class="picture-guide">
<h3>右クリックしたままドラッグしてスクロールする</h3>
<figure class="guide-shot"><a href="assets/readme_manual/manual-090.gif"><img src="assets/readme_manual/manual-090.gif" width="1064" height="492" alt="本文の右側の余白で右ボタンを押したまま上下に動かし、画面がスクロールする様子。"></a></figure>
<p class="guide-back"><a href="#picture-index">目次に戻る</a></p></article>
</section>

<a name="overview"></a>
<section>
<hr class="section-rule">
<h2>縮小表示 ― 右ダブルクリック</h2>
<p class="sec-intro">長いメモの中で、目当ての場所へすぐに移れます。</p>
<p>右ボタンをダブルクリックし、2回目を押したままにすると、文字が小さくなり広い範囲が見えます。<BR>
  そのまま上下に動かすとスクロールし、離すと元の大きさに戻ります。</p>
<a name="guide-overview"></a>
<article class="picture-guide">
<h3>右ボタンを2回押し、2回目を押したまま動かす</h3>
<figure class="guide-shot"><a href="assets/readme_manual/manual-033.gif"><img src="assets/readme_manual/manual-033.gif" width="1102" height="347" alt="本文の上で右ボタンを2回押し、押したまま下へ動かして離す様子。"></a><figcaption>押したまま動かし、離すと元の大きさに戻ります。</figcaption></figure>
<figure class="guide-shot"><a href="assets/readme_manual/manual-035.png"><img src="assets/readme_manual/manual-035.png" width="1064" height="492" alt="縮小中は、多くの行を一度に見渡せます。"></a></figure>
<p class="guide-back"><a href="#picture-index">目次に戻る</a></p></article>
</section>

<a name="edit"></a>
<section>
<hr class="section-rule">
<h2>編集の基本機能</h2>

<h3><span class="dot"></span>タブで複数のメモを開く</h3>
<p>＋ボタンで新しいタブを開きます。タブはドラッグで並べ替えられます。</p>
<table class="keys">
<tr><th>キー</th><th>動作</th></tr>
<tr><td class="k"><span class="combo"><span class="kbd">Ctrl</span>+<span class="kbd">Tab</span></span> /
<span class="combo"><span class="kbd">Ctrl</span>+<span class="kbd">PageDown</span></span></td><td>次のタブへ</td></tr>
<tr><td class="k"><span class="combo"><span class="kbd">Ctrl</span>+<span class="kbd">Shift</span>+<span class="kbd">Tab</span></span> /
<span class="combo"><span class="kbd">Ctrl</span>+<span class="kbd">PageUp</span></span></td><td>前のタブへ</td></tr>
<tr><td class="k"><span class="combo"><span class="kbd">Ctrl</span>+<span class="kbd">T</span></span></td><td>新しいタブを開く</td></tr>
<tr><td class="k"><span class="combo"><span class="kbd">Ctrl</span>+<span class="kbd">W</span></span></td><td>いまのタブを閉じる</td></tr>
</table>
<p>タブを右クリックすると、<b>先頭のタブに移動</b> や <b>別のウィンドウで表示する</b> を選べます。</p>
<figure class="guide-shot"><a href="assets/readme_manual/manual-038.png"><img src="assets/readme_manual/manual-038.png" width="1064" height="492" alt="3つ目のタブを右クリックし、一覧に「先頭のタブに移動」が出ている画面。"></a><figcaption>タブを右クリックした一覧です。</figcaption></figure>

<hr class="section-rule">

<a name="guide-autosave"></a>
<h3><span class="dot"></span>自動保存</h3>
<p>書いた内容は、タブごとに自動で保存します。<BR>
  保存せずに閉じても、次に開いたときに続きから書けます。</p>

<hr class="section-rule">

<h3><span class="dot"></span>バックアップ</h3>
<p>内容が変わったタブのバックアップを、1日に1つ作ります。1つのタブにつき5つまで残します。<BR>
  タブを右クリックすると、バックアップの一覧が出ます。選ぶと中身を見られます。<BR>
  <b>ファイル → 手動でバックアップを作成</b> で、その場で作ることもできます。</p>

<hr class="section-rule">

<h3><span class="dot"></span>コピーした範囲の表示</h3>
<p>コピーした範囲を白い枠で囲み、文字を大きくして示します。</p>

<hr class="section-rule">

<h3><span class="dot"></span>文字コードと改行</h3>
<p>開いたファイルの文字コード（UTF-8・Shift_JIS・UTF-16）と改行の形のまま保存します。<BR>
  <b>ファイル → このタブの文字コード</b> で変えられます。</p>
</section>

<a name="wheel-tabs"></a>
<section>
<hr class="section-rule">
<h2>ホイールでタブを往復する</h2>
<p>タブの上でホイールを回すと、隣のタブへ移ります。下へ回すと右、上へ回すと左です。<BR>
  本文の上では、右ボタンを押したままホイールを回します。</p>
<a name="guide-tabs"></a>
<article class="picture-guide">
<h3>ホイールで別のタブへ切り替える</h3>
<figure class="guide-shot"><a href="assets/readme_manual/manual-039.gif"><img src="assets/readme_manual/manual-039.gif" width="900" height="372" alt="ホイールで次のタブへ、逆回転で前のタブへ移動する様子"></a><figcaption>下へ回すと次のタブへ、上へ回すと前のタブへ移ります。</figcaption></figure>
<p class="guide-back"><a href="#picture-index">目次に戻る</a></p></article>
</section>

<a name="search-replace"></a>
<section>
<hr class="section-rule">
<h2>検索と置換</h2>
<p><span class="kbd">Ctrl+F</span> で検索、<span class="kbd">Ctrl+H</span> で置換を開きます。<BR>
  見つかった文字は、大きく表示して示します。</p>
<figure class="guide-shot"><a href="assets/readme_manual/manual-087.png"><img src="assets/readme_manual/manual-087.png" width="272" height="416" alt="「元の行に戻る」は、検索ウィンドウのいちばん下の行にあります。"></a></figure>
  
<p><b>全タブ検索</b> で、すべてのタブから探して一覧にします。<BR>
  文字を選んで <span class="kbd">Alt+I</span> を押しても、全タブ検索ができます。</p>
<a name="guide-search-return"></a>
<article class="picture-guide">
<h3>Ctrl＋Fで検索し、検索前の位置へ戻る</h3>
<p>検索で移動した後、<b>元の行に戻る</b> を押すと、検索前のカーソル位置へ戻ります。</p>
<figure class="guide-shot"><a href="assets/readme_manual/manual-086.png"><img src="assets/readme_manual/manual-086.png" width="1050" height="752" alt="本文の「会議」が見つかり、その位置へ移りました。"></a><figcaption>「会議」が見つかった位置へ移りました。</figcaption></figure>
  


<p class="guide-back"><a href="#picture-index">目次に戻る</a></p></article>
</section>

<a name="goto"></a>
<section>
<hr class="section-rule">
<h2>Ctrl＋G ― 行へ移る・文字を探す</h2>
<p class="sec-intro"><span class="kbd">Ctrl+G</span> で入力欄を出し、行番号か文字を入れて <span class="kbd">Enter</span> を押すと、その場所へ移ります。<BR>
  <span class="kbd">Esc</span> で閉じます。</p>
<figure class="guide-shot"><a href="assets/readme_manual/manual-048.png"><img src="assets/readme_manual/manual-048.png" width="1064" height="492" alt="Ctrl＋Gで出た入力欄に「公園」と入れた画面。"></a><figcaption>行番号か、探したい文字を入れます。</figcaption></figure>
<figure class="guide-shot"><a href="assets/readme_manual/manual-049.png"><img src="assets/readme_manual/manual-049.png" width="1064" height="492" alt="11行目の「公園」の末尾にカーソルが移った画面。"></a><figcaption>「公園」の末尾にカーソルが移りました。</figcaption></figure>
<p class="guide-back"><a href="#picture-index">目次に戻る</a></p>
</section>

<a name="bookmarks"></a>
<section>
<hr class="section-rule">
<h2>ブックマーク</h2>
<p>行番号をダブルクリックすると、その行にブックマークを付けます。<BR>
  <span class="kbd">Break</span> キーや <span class="kbd">Ctrl+Space</span> でも付け外しできます。<BR>
  <b>▲前のブックマーク</b> <b>▼次のブックマーク</b> または <span class="kbd">Alt+↑</span> <span class="kbd">Alt+↓</span> で、付けた行へ移ります。</p>
<a name="guide-bookmarks"></a>
<article class="picture-guide">
<h3>行番号のダブルクリックで登録し、ボタン／Alt＋上下で移動</h3>
<figure class="guide-shot"><a href="assets/readme_manual/manual-050.gif"><img src="assets/readme_manual/manual-050.gif" width="900" height="372" alt="ブックマークを付けて次・前の目印へ移動する様子"></a><figcaption>次・前のブックマークへ移ります。</figcaption></figure>
<p class="guide-back"><a href="#picture-index">目次に戻る</a></p></article>
<h3><span class="dot"></span>ブックマークで目次を作る</h3>
<p>ブックマークを付けた行は、本文の上の目次に自動で並びます。クリックするとその行へ移ります。</p>
</section>

<a name="keyboard-layout"></a>
<section>
<hr class="section-rule">
<h2>キーボードの配列と形</h2>
<p class="sec-intro">お使いのキーボードの配列と形を選べます。<BR>
  自動補正が、キーの押し間違いを探すときに使います。<BR>
  <b>表示 → キーボードの配列と形</b> から選びます。</p>
<figure class="guide-shot"><a href="assets/readme_manual/manual-055.png"><img src="assets/readme_manual/manual-055.png" width="1002" height="564" alt="表示メニューの「キーボードの配列と形」を開いた画面。"></a><figcaption>英字の配列・かなの配列・形を選びます。</figcaption></figure>
<table class="keys">
<tr><th>組</th><th>選べるもの</th><th>効く入力</th></tr>
<tr><td>英字の配列</td><td>QWERTY（日本語配列・JIS）・QWERTY（英語配列・US）・Dvorak・Colemak・Colemak-DH・Workman・Eucalyn・AZERTY（フランス語）・QWERTZ（ドイツ語）・その他（段を文字で指定）</td><td>ローマ字入力・英語</td></tr>
<tr><td>かなの配列</td><td>JISかな（標準）・親指シフト（NICOLA）・新JIS配列</td><td>かな入力</td></tr>
<tr><td>形</td><td>標準（段が少しずつずれている）・左右に分割（段ずれあり）・格子（縦横まっすぐに並ぶ）・左右に分割・格子</td><td>ローマ字入力・かな入力・英語</td></tr>
</table>
  
<p class="guide-back"><a href="#picture-index">目次に戻る</a></p>
</section>

<a name="undo-redo"></a>
<section>
<hr class="section-rule">
<h2>Undo／Redoの表示</h2>
<p><span class="kbd">Ctrl+Z</span> で戻した後は、次に戻すと消える文字に下線を付けます。<BR>
  やり直した後は、戻った文字に下線を付けます。</p>
<figure class="guide-shot"><a href="assets/readme_manual/manual-056.png"><img src="assets/readme_manual/manual-056.png" alt="次に取り消すと消える「大切な」を、オレンジ色の下線で示します。" width="1064" height="492"></a><figcaption>次に取り消すと消える「大切な」に下線が付きます。</figcaption></figure>
<figure class="guide-shot"><a href="assets/readme_manual/manual-057.png"><img src="assets/readme_manual/manual-057.png" alt="やり直しで戻った入力「新しい」を、オレンジ色の下線で示します。" width="1064" height="492"></a><figcaption>やり直しで戻った「新しい」に下線が付きます。</figcaption></figure>
<p class="guide-back"><a href="#picture-index">目次に戻る</a></p>
</section>

<a name="ruler-rows"></a>
<section>
<hr class="section-rule">
<h2>ルーラーで行に目印を置く</h2>
<p>上部の横線ボタン（─）を押すと、カーソルのある行に横線を置きます。<BR>
  同じ行でもう一度押すと消えます。横線は再起動後も残ります。</p>
<figure class="guide-shot"><a href="assets/readme_manual/manual-058.png"><img src="assets/readme_manual/manual-058.png" alt="2行目と4行目にルーラーを置いた例。別の行へ追加しても、先に置いた横線は残ります。" width="1064" height="492"></a><figcaption>2行目と4行目にルーラーを置いた例です。</figcaption></figure>
<p class="guide-back"><a href="#picture-index">目次に戻る</a></p>
</section>

<a name="toolbar-settings"></a>
<section>
<hr class="section-rule">
<h2>ボタンの表示と並べ替え</h2>
<p><b>ボタン → 表示と並べ替え…</b> から、表示するボタンと並び順を選べます。<BR>
  左端のチェックで表示を切り替え、<b>上へ</b>・<b>下へ</b> で順番を変えます。</p>
<figure class="guide-shot"><a href="assets/readme_manual/manual-060.png"><img src="assets/readme_manual/manual-060.png" alt="最新のボタン一覧で「単語帳」の表示をオフにした設定例。" width="297" height="420"></a><figcaption>「単語帳」の表示をオフにした例です。</figcaption></figure>
<figure class="guide-shot"><a href="assets/readme_manual/manual-061.png"><img src="assets/readme_manual/manual-061.png" alt="最新のボタン一覧で「ルーラー」を「簡易入力」の前へ移動した設定例。" width="297" height="420"></a><figcaption>「ルーラー」を「簡易入力」の前へ移した例です。</figcaption></figure>
<h3><span class="dot"></span>書式ボタン（B・I・U・S）</h3>
<p>選んだ文字を、ボールド・斜体・下線・取り消し線にします。初期状態で表示されるのはボールドだけです。<BR>
  書式ごとコピーすると、Excel や Word にもそのまま貼り付けられます。<BR>
  保存するテキストファイルには、書式は入りません。</p>
<p class="guide-back"><a href="#picture-index">目次に戻る</a></p>
</section>

<a name="display"></a>
<section>
<hr class="section-rule">
<h2>表示の設定</h2>
<h3><span class="dot"></span>フォント</h3>
<p><b>フォント → 種類・サイズを選択</b> で、文字の種類と大きさを変えます。<BR>
  <b>フォント → 品詞ごとのサイズ倍率と文字色</b> で、品詞ごとに文字の大きさと色を変えられます。</p>
<figure class="guide-shot">
<a href="assets/readme_manual/manual-062.svg"><img src="assets/readme_manual/manual-062.svg" width="960" height="340" alt="品詞ごとのサイズ倍率の初期値。名詞・動詞・形容詞・副詞・助動詞は1.1倍、数詞は1.2倍、名詞（サ変）などその他は1.0倍。"></a>
<figcaption>品詞ごとのサイズ倍率（初期値）</figcaption>
</figure>
<figure class="guide-shot">
<a href="assets/readme_manual/manual-063.svg"><img src="assets/readme_manual/manual-063.svg" width="1000" height="420" alt="ライトモードとダークモードにおける品詞ごとの文字色の初期値。名詞（サ変）などその他の品詞は欄の文字色のまま。"></a>
<figcaption>品詞ごとの文字色（初期値）</figcaption>
</figure>

  <hr class="section-rule">
  
<h3><span class="dot"></span>ダークモード</h3>
<p><b>表示 → ダークモード</b> で切り替えます。ほかの配色は<a href="#appearance">外見</a>で選べます。</p>
<a name="memory-usage"></a>

<hr class="section-rule">

<a name="guide-whitespace"></a>
<article class="picture-guide">
<h3>表示メニューで空白の目印を表示する</h3>
<p><b>表示 → 見えない空白（半角・全角・タブ）を表示</b> で、空白に印を付けます。<BR>
  印は画面だけで、保存するファイルには入りません。</p>
<figure class="guide-shot"><a href="assets/readme_manual/manual-065.png"><img src="assets/readme_manual/manual-065.png" width="1064" height="492" alt="空白に目印が付きました。本文の文字そのものは変わりません。"></a><figcaption>空白に目印が付きました。</figcaption></figure>


<hr class="section-rule">

<a name="guide-typing-pointer"></a>
<article class="picture-guide">
<h3>本文に入力するとポインターが隠れる</h3>
<p>文字を入力すると、マウスポインターを隠します。マウスを動かすと戻ります。</p>
<p class="guide-back"><a href="#picture-index">目次に戻る</a></p></article>
</section>

<a name="appearance"></a>
<section>
<hr class="section-rule">
<h2>外見 ― 配色と装飾</h2>
<p class="sec-intro">アプリの色合いと、本文の裏に敷く薄い絵を選べます。<BR>
  <b>このアプリについて → 外見</b> から選びます。項目にマウスを乗せると、試しに表示されます。</p>
<figure class="guide-shot"><a href="assets/readme_manual/manual-068.png"><img src="assets/readme_manual/manual-068.png" width="1002" height="354" alt="「このアプリについて → 外見」を開いた画面。"></a><figcaption>配色・装飾・装飾の濃さを選びます。</figcaption></figure>
<table class="keys">
<tr><th>項目</th><th>選べるもの</th></tr>
<tr><td>配色</td><td>標準（ライト）・抹茶・空 ／ 標準（ダーク）・夜・炭</td></tr>
<tr><td>装飾</td><td>なし ／ 和文様・原稿・星空・桜・草木・墨と和紙・扇と帯・いきもの・波</td></tr>
<tr><td>装飾の濃さ</td><td>薄い・普通・濃い</td></tr>
</table>
<figure class="guide-shot"><a href="assets/readme_manual/manual-069.png"><img src="assets/readme_manual/manual-069.png" width="1002" height="437" alt="配色「抹茶」と装飾「桜」の画面。"></a><figcaption>配色「抹茶」＋装飾「桜」（濃さ：普通）</figcaption></figure>
<figure class="guide-shot"><a href="assets/readme_manual/manual-070.png"><img src="assets/readme_manual/manual-070.png" width="1002" height="437" alt="配色「夜」と装飾「星空」の画面。"></a><figcaption>配色「夜」＋装飾「星空」（濃さ：普通）</figcaption></figure>
<figure class="guide-shot"><a href="assets/readme_manual/manual-071.png"><img src="assets/readme_manual/manual-071.png" width="1002" height="437" alt="配色「空」と装飾「波」の画面。"></a><figcaption>配色「空」＋装飾「波」（濃さ：普通）</figcaption></figure>
<p class="guide-back"><a href="#picture-index">目次に戻る</a></p>
</section>

<a name="ctrl-navigation"></a>
<section>
<hr class="section-rule">
<h2>Ctrlキーによるカーソル移動</h2>
<a name="guide-cursor"></a>
<article class="picture-guide">
<h3>Ctrl＋左右キーで日本語向けにカーソル移動</h3>
<p>Ctrl＋左右キーで、助詞や句読点などの区切りごとにカーソルを動かします。<BR>
  Ctrlを押している間は、止まる場所に灰色の下線が出ます。</p>
<figure class="guide-shot"><a href="assets/readme_manual/manual-072.gif"><img src="assets/readme_manual/manual-072.gif" width="1064" height="347" alt="Ctrlを押したまま→を3回、←を1回押してカーソルが区切りごとに動く様子。Ctrlを押している間は止まる場所に下線が出ます。"></a><figcaption>Ctrlを押している間は、止まる場所に下線が出ます。</figcaption></figure>
</article>


  <hr class="section-rule">
  
<a name="guide-cursor-vertical"></a>
<article class="picture-guide">
<h3>Ctrl＋上下キーで本文のまとまりを移動</h3>
<p>Ctrl＋上下キーで、空白行で区切られたまとまりの先頭・末尾へ移ります。</p>
<figure class="guide-shot"><a href="assets/readme_manual/manual-076.svg"><img src="assets/readme_manual/manual-076.svg" width="960" height="320" alt="Ctrl上下キーで本文まとまりの先頭と末尾へ移動する図"></a><figcaption>Ctrl＋↑／↓で、まとまりの先頭／末尾へ移ります。</figcaption></figure>
<p class="guide-back"><a href="#picture-index">目次に戻る</a></p></article>
</section>

<a name="edit-shortcuts"></a>
<section>
<hr class="section-rule">
<h2>編集のショートカット</h2>
<a name="guide-capslock"></a>
<article class="picture-guide">
<h3>CapsLockで文字を削除</h3>
<p>CapsLock を BackSpace と同じように使えます。編集メニューでオン・オフできます。</p>


  <hr class="section-rule">
  
<a name="guide-copy"></a>
<article class="picture-guide">
<h3>F1でコピー</h3>
<p>選んだ文字を F1 でコピーします。選択していないときは、引用モードになります。</p>


  <hr class="section-rule">
  
<a name="guide-enter"></a>
<article class="picture-guide">
<h3>F3でエンター</h3>
<p>F3 で、Enter と同じように改行します。</p>
<figure class="guide-shot"><a href="assets/readme_manual/manual-082.gif"><img src="assets/readme_manual/manual-082.gif" width="1064" height="347" alt="「会議の資料」の後ろでF3を押し、行が分かれる様子。"></a><figcaption>カーソルの位置で改行します。</figcaption></figure>

<hr class="section-rule">

<a name="guide-paste"></a>
<article class="picture-guide">
<h3>F4でペースト</h3>
<p>F4 で、Ctrl+V と同じように貼り付けます。</p>
<p class="guide-back"><a href="#picture-index">目次に戻る</a></p></article>

</section>

<a name="shortcuts"></a>
<section>
<hr class="section-rule">
<h2>ショートカット一覧</h2>
<table class="keys">
<tr><th>キー</th><th>動作</th></tr>
<tr><td class="k"><span class="kbd">Ctrl</span>+<span class="kbd">N</span><br><span class="kbd">Ctrl</span>+<span class="kbd">T</span></td><td>新しいタブを開く</td></tr>
<tr><td class="k"><span class="kbd">Ctrl</span>+<span class="kbd">W</span></td><td>いまのタブを閉じる</td></tr>
<tr><td class="k"><span class="kbd">Ctrl</span>+<span class="kbd">O</span></td><td>開く</td></tr>
<tr><td class="k"><span class="kbd">Ctrl</span>+<span class="kbd">S</span></td><td>保存</td></tr>
<tr><td class="k"><span class="kbd">Ctrl</span>+<span class="kbd">F</span></td><td>検索</td></tr>
<tr><td class="k"><span class="kbd">Ctrl</span>+<span class="kbd">H</span></td><td>置換</td></tr>
<tr class="key-rule"><td colspan="2"></td></tr>
<tr><td class="k">余白を右ドラッグ</td><td>スクロール</td></tr>
<tr><td class="k">選択して <span class="kbd">スペース</span></td><td>選択範囲をひらがなに戻して編集する（<a href="#guide-reinput">再入力変換</a>）</td></tr>
<tr><td class="k"><span class="kbd">Ctrl</span> を素早く2回</td><td>カーソルのある単語をひらがなに戻して編集する</td></tr>
<tr><td class="k"><span class="kbd">Shift</span>+<span class="kbd">Space</span></td><td>行を選択する<br>2回押すとコピーする</td></tr>
<tr><td class="k"><span class="kbd">Shift</span>+<span class="kbd">Home</span><br><span class="kbd">Shift</span>+<span class="kbd">End</span></td><td>行頭 / 行末までを選択する<br>2回押すとコピーする</td></tr>
<tr class="key-rule"><td colspan="2"></td></tr>
<tr><td class="k"><span class="kbd">F1</span></td><td>選択範囲をコピーする<br>選択していないときは引用モード（<a href="#pick">詳しく</a>）</td></tr>
<tr><td class="k"><span class="kbd">F2</span></td><td>選択範囲を括弧で括る<br>選択していないときは括弧を入れる<br>続けて押すと括弧の種類が変わる</td></tr>
<tr><td class="k"><span class="kbd">Ctrl</span>+<span class="kbd">F2</span></td><td>直前の変換を括弧で括る</td></tr>
<tr><td class="k"><span class="kbd">Alt</span>+<span class="kbd">F2</span></td><td>カーソル位置に空の括弧を入れる</td></tr>
<tr><td class="k"><span class="kbd">F3</span></td><td>改行する<br>選択中はブラウザで検索する</td></tr>
<tr><td class="k"><span class="kbd">F4</span></td><td>貼り付け</td></tr>
<tr><td class="k"><span class="kbd">F5</span></td><td>カーソル位置の語を再変換する（<a href="#choose">詳しく</a>）<br>続けて押すと左の語へ移る</td></tr>
<tr><td class="k"><span class="kbd">F5</span> のあと <span class="kbd">←</span> <span class="kbd">→</span></td><td>再変換の対象の語を前後に移す</td></tr>
<tr><td class="k"><span class="kbd">F6</span><br><span class="kbd">F7</span></td><td>選択範囲をひらがな / カタカナへ変換</td></tr>
<tr><td class="k"><span class="kbd">F8</span><br><span class="kbd">F9</span></td><td>選択範囲を半角 / JISかな配列の英数字キー列へ変換</td></tr>
<tr><td class="k"><span class="kbd">CapsLock</span></td><td>カーソルの左の文字を消す</td></tr>
<tr><td class="k">右クリックしながら左クリック</td><td>選択範囲をコピーする<br>選択していないときは貼り付け</td></tr>
<tr class="key-rule"><td colspan="2"></td></tr>
<tr><td class="k"><span class="kbd">Ctrl</span>+<span class="kbd">G</span></td><td>行へ移る／文字を探す（<a href="#goto">詳しく</a>）</td></tr>
<tr><td class="k"><span class="kbd">Ctrl</span>+<span class="kbd">←</span><br><span class="kbd">Ctrl</span>+<span class="kbd">→</span></td><td>区切りごとにカーソルを移動する<br>Shiftも押すと選択する</td></tr>
<tr><td class="k"><span class="kbd">Ctrl</span>+<span class="kbd">↑</span><br><span class="kbd">Ctrl</span>+<span class="kbd">↓</span></td><td>まとまりの先頭／末尾へ移動する<br>Shiftも押すと選択する</td></tr>
<tr><td class="k">右ダブルクリック（押したまま）</td><td>縮小表示（離すと元に戻る）</td></tr>
<tr><td class="k">行番号を右クリック</td><td>その行を画面の上や中央へスクロール・ルーラーやブックマークを入れる（<a href="#lineselect">詳しく</a>）</td></tr>
<tr><td class="k"><span class="kbd">Ctrl</span>+<span class="kbd">Home</span></td><td>1行目に移動する<br>2回押すと元の行に戻る</td></tr>
<tr><td class="k"><span class="kbd">Ctrl</span>+<span class="kbd">End</span></td><td>最終行に移動する<br>2回押すと元の行に戻る</td></tr>
<tr class="key-rule"><td colspan="2"></td></tr>
<tr><td class="k"><span class="kbd">Break</span><br><span class="kbd">Ctrl</span>+<span class="kbd">Space</span><br>行番号ダブルクリック</td><td>ブックマークの付け外し</td></tr>
<tr><td class="k"><span class="kbd">Alt</span>+<span class="kbd">↑</span><br><span class="kbd">Alt</span>+<span class="kbd">↓</span></td><td>前 / 次のブックマークへ移動</td></tr>
<tr class="key-rule"><td colspan="2"></td></tr>
<tr><td class="k"><span class="kbd">Insert</span></td><td>引用モードの切り替え（<a href="#pick">詳しく</a>）</td></tr>
<tr><td class="k"><span class="kbd">=</span>（全角時 <span class="kbd">Shift</span>+<span class="kbd">-</span>）</td><td>引用モードの切り替え</td></tr>
<tr><td class="k"><span class="kbd">Ctrl</span>+<span class="kbd">C</span>（選択なし）</td><td>引用モードに入る</td></tr>
<tr class="key-rule"><td colspan="2"></td></tr>
<tr><td class="k"><span class="combo"><span class="kbd">Ctrl</span>+<span class="kbd">Insert</span></span><br><span class="combo"><span class="kbd">Ctrl</span>+<span class="kbd">Shift</span>+<span class="kbd">-</span></span></td><td>簡易入力ウィンドウを開く<br>別のアプリを使っている最中でも使える（<a href="#quick">詳しく</a>）</td></tr>
<tr><td class="k"><span class="combo"><span class="kbd">Ctrl</span>+<span class="kbd">Alt</span>+<span class="kbd">Insert</span></span><br><span class="combo"><span class="kbd">Ctrl</span>+<span class="kbd">Alt</span>+<span class="kbd">Shift</span>+<span class="kbd">-</span></span></td><td>単語帳を開く・閉じる<br>別のアプリを使っている最中でも使える（<a href="#wordbook">詳しく</a>）</td></tr>
<tr class="key-rule"><td colspan="2"></td></tr>
<tr><td class="k"><span class="combo"><span class="kbd">Ctrl</span>+<span class="kbd">Tab</span></span><br><span class="combo"><span class="kbd">Ctrl</span>+<span class="kbd">PageDown</span></span></td><td>次のタブへ</td></tr>
<tr><td class="k"><span class="combo"><span class="kbd">Ctrl</span>+<span class="kbd">Shift</span>+<span class="kbd">Tab</span></span><br><span class="combo"><span class="kbd">Ctrl</span>+<span class="kbd">PageUp</span></span></td><td>前のタブへ</td></tr>
<tr><td class="k">タブ上の右クリック</td><td>タブメニュー</td></tr>
<tr><td class="k">タブ上でホイール<br>右クリックしながらホイール</td><td>隣のタブへ移動</td></tr>
<tr class="key-rule"><td colspan="2"></td></tr>
<tr><td class="k"><span class="kbd">Ctrl</span>+<span class="kbd">B</span><br><span class="kbd">Ctrl</span>+<span class="kbd">2</span></td><td>ボールドのオン・オフ</td></tr>
<tr><td class="k"><span class="kbd">Ctrl</span>+<span class="kbd">I</span><br><span class="kbd">Ctrl</span>+<span class="kbd">3</span></td><td>斜体のオン・オフ</td></tr>
<tr><td class="k"><span class="kbd">Ctrl</span>+<span class="kbd">U</span><br><span class="kbd">Ctrl</span>+<span class="kbd">4</span></td><td>下線のオン・オフ</td></tr>
<tr><td class="k"><span class="kbd">Ctrl</span>+<span class="kbd">5</span></td><td>取り消し線のオン・オフ</td></tr>
</table>
</section>

<a name="privacy"></a>
<section>
<hr class="section-rule">
<h2>保存するもの</h2>
<p>書いた内容と設定は、お使いのPCの中だけに保存します。どれも外へは送りません。</p>
<table class="keys">
<tr><th>保存するもの</th><th>中身</th></tr>
<tr><td>タブの本文（session.json）</td><td>開いているタブの内容。閉じたタブの本文は残りません</td></tr>
<tr><td>解析の控え（analysis_cache.json）</td><td>解析の結果の控え。<b>タブの本文の文字がそのまま入ります</b>（次の起動で解き直さずに済ませるため）。閉じたタブや消した本文の分は残りません</td></tr>
<tr><td>バックアップ（backups）</td><td>内容が変わったタブを1日に1つ。残す数を0にすると、確認のあとで今ある分も消えます</td></tr>
<tr><td>学んだ語彙・選び直しの記録</td><td>補正のために覚えた語と、候補から選び直した表記</td></tr>
<tr><td>単語帳（word_book.json）</td><td>単語帳に登録した語</td></tr>
<tr><td>設定（settings.json）</td><td>メニューやボタンの設定</td></tr>
</table>

<h3><span class="dot"></span>消し方</h3>
<p>アプリを閉じてから、次のフォルダを消すと、保存したものが全部消えます。</p>
<ul>
<li><b>exe 版</b>：exe と同じ場所にある <b>data</b> フォルダと <b>savedata</b> フォルダ</li>
<li><b>Microsoft Store 版</b>：%LOCALAPPDATA%\Packages\（CorrectNote のパッケージ）\LocalCache\Local\CorrectNote</li>
</ul>

<h3><span class="dot"></span>気を付けること</h3>
<ul>
<li><b>簡易入力とクリップボード</b>：ほかのアプリから簡易入力を開くと、選んだ字を取り込むために <span class="kbd">Ctrl+C</span> を送ります。このため、クリップボードの中身が置き換わります。<span class="kbd">Esc</span> で閉じても内容は本文へ入り、元のアプリへ貼り付けます。</li>
<li><b>本文のファイルのリンク</b>：ファイルのパス（C:\…・\\サーバー\…・file:///…）をクリックすると、エクスプローラーでそのファイルを選んだ状態にします。実行したり、関連付けで開いたりはしません。拡張子を抜いたパスは、同じフォルダで名前の合うファイルを選びます（いくつかあれば更新日時が最新のもの）。フォルダのパスはそのフォルダを開きます。ネットワークの共有フォルダ（\\…）の時だけ確認が出ます。http・https のリンクはブラウザーで開きます。</li>
<li><b>説明書のバッジ</b>：アプリは通信しませんが、この説明書をブラウザで開くと、Microsoft Store のバッジの画像をインターネットから読み込みます。</li>
<li><b>削除の記録</b>：デバッグ用の削除の記録は、既定でオフです。前の版の deletion_log.txt が残っていれば、消してかまいません。</li>
</ul>
<p class="guide-back"><a href="#picture-index">目次に戻る</a></p>
</section>

<a name="credits"></a>
<section>
<hr class="section-rule">
<h2>ライセンスと出典</h2>
<p>CorrectNote は GNU General Public License v3.0 で公開しています。改変したり組み込んだりして配布する場合は、その配布物のソースコードも同じライセンスで公開する必要があります。<br>Copyright (C) 2026 Takahashi Yuu</p>
<p>補正や品詞の判定には、次の公開データとソフトウェアを使っています。</p>
<ul>
<li><b>語の意味の分類と類語</b>：国立国語研究所(2004)『分類語彙表増補改訂版データベース』(ver.1.0.1)（体・用・相・その他の全ての類）。<a href="https://creativecommons.org/licenses/by-nc-sa/3.0/">CC BY-NC-SA 3.0</a></li>
<li><b>日本語の辞書</b>：IPA辞書 mecab-ipadic-2.7.0-20070801（奈良先端科学技術大学院大学・情報処理推進機構）。<a href="https://github.com/taku910/mecab/blob/master/mecab-ipadic/COPYING">IPADIC License</a></li>
<li><b>日本語の形態素解析</b>：Janome（Tomoko Uchida）。<a href="https://www.apache.org/licenses/LICENSE-2.0">Apache License 2.0</a></li>
<li><b>英単語の組の多さ</b>（英文の補正と、文変換の前置詞などのつながり）：Google Books Ngram をもとにした SymSpell 英語バイグラム辞書（Wolf Garbe）。<a href="https://creativecommons.org/licenses/by/3.0/">CC BY 3.0</a>（SymSpell は <a href="https://github.com/wolfgarbe/SymSpell/blob/master/LICENSE">MIT License</a>）</li>
<li><b>単語の使われやすさ（英語・日本語）</b>：wordfreq（Robyn Speer）。<a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a></li>
<li><b>英単語の発音（同じ音の語）</b>：CMU Pronouncing Dictionary（Carnegie Mellon University）。<a href="https://github.com/cmusphinx/cmudict/blob/master/LICENSE">BSD License</a></li>
<li><b>英単語の品詞</b>：WordNet 3.0（Princeton University）。<a href="https://wordnet.princeton.edu/license-and-commercial-use">WordNet License</a></li>
<li><b>日本語と英語の対訳</b>（文変換の英語の語・名詞の種類・述語の訳）：JMdict（Electronic Dictionary Research and Development Group）。<a href="https://www.edrdg.org/edrdg/licence.html">CC BY-SA 4.0</a></li>
<li><b>英単語の活用形</b>：lemminflect（Brad Jascob）。<a href="https://github.com/bjascob/LemmInflect/blob/master/LICENSE">MIT License</a></li>
<li><b>常用漢字の表</b>：KANJIDIC2（Electronic Dictionary Research and Development Group）。<a href="https://www.edrdg.org/edrdg/licence.html">CC BY-SA 4.0</a></li>
<li><b>常用漢字の表</b>：kanji-data（David Gouveia）。<a href="https://github.com/davidluzgouveia/kanji-data/blob/master/LICENSE">MIT License</a></li>
<li><b>日本語の1語として在る表記</b>：SudachiDict（Works Applications Co., Ltd.。UniDic と NEologd の一部を含む）。<a href="https://www.apache.org/licenses/LICENSE-2.0">Apache License 2.0</a></li>
<li><b>書籍を基準にした語の並べ替え・漢字の音訓</b>：UniDic（The UniDic Consortium）。<a href="https://clrd.ninjal.ac.jp/unidic/">修正 BSD License</a></li>
<li><b>漢字の音訓（補い）</b>：Unihan データベース（Unicode, Inc.）。<a href="https://www.unicode.org/license.txt">Unicode License</a></li>
<li><b>英単語の一覧</b>（英単語の品詞と使われやすさの表の範囲）：SCOWL（Kevin Atkinson）。<a href="http://wordlist.aspell.net/scowl-readme/">SCOWL License</a></li>
<li><b>英単語の組の多さ</b>（辞書ファイルの入手元）：symspellpy（mammothb）。<a href="https://github.com/mammothb/symspellpy/blob/master/LICENSE">MIT License</a></li>
<li><b>日本語の例文</b>：<a href="https://tatoeba.org/">Tatoeba</a>（Tatoeba Association）。<a href="https://creativecommons.org/licenses/by/2.0/fr/">CC BY 2.0 FR</a></li>
</ul>
<p class="guide-back"><a href="#picture-index">目次に戻る</a></p>
</section>

<footer>CorrectNote 説明書</footer>

## 使い方

### exe をそのまま使う

[Releases](../../releases) から `CorrectNote.exe` をダウンロードして、好きなフォルダに置いて実行します。Python のインストールは不要です。

### ソースから実行する

Python 3.9 以降と tkinter（通常は Python に同梱）が必要です。

```
pip install janome
py app.py
```

janome は必須です。`py check_janome.py` で確認できます。

### 自分でビルドする

```
build_exe.bat
```

をダブルクリックすると、`dist\CorrectNote.exe` を作ります。PyInstaller と janome を先に入れてください。別の Python を使うときは、`CORRECTNOTE_PYTHON` に `python.exe` のパスを指定します。

## テスト

```
py tests_mock.py
```

janome の無い環境用のテストです。実辞書・Windows 画面の検査は `python ci_smoke_test.py`、公開前の確認は `python release_checks.py` で行います。

## ライセンス

GNU General Public License v3.0（[LICENSE](LICENSE)）で公開しています。

このソフトウェアを改変・組み込みして配布する場合、GPL の定めにより、その配布物のソースコードも同じライセンスで公開する必要があります。

Copyright (C) 2026 Takahashi Yuu
