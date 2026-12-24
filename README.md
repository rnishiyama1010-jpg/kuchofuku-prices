# kuchofuku-prices

Stock合同会社（stockmedia.biz）の空調服バッテリー比較ページで使う最安値データです。

- `products.json`：対象製品と検索条件（型番・除外語・参考価格）
- `fetch_prices.py`：Amazon（Creators API）・楽天市場・Yahoo!ショッピングのAPIで最安値を取得し、`prices.json` に書き出す
- `.github/workflows/update-prices.yml`：1日4回（日本時間 6・12・18・0時の予定、実際は遅れることがある）に自動実行
- `prices.json`：公開データ（GitHub Pages で配信）
- `fan.html`：ファン付ウェアのファン単体の最安値比較表（products.json の id が `F-` の製品。2026-12-23 公式・専門店で品番を確認）
- `set.html`：ファン付ウェアのファン＋バッテリーのセットの最安値比較表（products.json の id が `S-` の製品。「ばらで買うと」は table.html・fan.html の単品の最安値の合計。2026-12-24）
- `compat.html`：メーカー横断の互換性早見表（`prices.json` の最安値をボタンに表示）
- `compat-generations.html`：バートル・FZN・村上被服の世代別互換表（2026-10-09 公式資料で確認）

APIキーは GitHub の Secrets に保存し、このリポジトリには含めません。
製品を追加するときは `products.json` に1行足します。

アフィリエイト：楽天市場は楽天アフィリエイト（直接リンク）、Yahoo!ショッピングはバリューコマース（MyLink、sid=3791011 / pid=892765958）、Amazonはアソシエイト（stockmedia-22）。楽天・Yahoo!の商品URLは `prices.json` に素のまま保存し、ページ側で各ASPのリンクに包みます。

検索エンジン向けの設定：`table.html`・`fan.html`・`set.html`・`heated.html`・`shindan.html`・`heated-shindan.html` は `<meta name="robots" content="noindex, indexifembedded">` にしています。GitHub Pages の単体のURLは検索に出さず、stockmedia.biz のページに埋め込まれたときだけ、そのページの中身として Google に読ませるためです（Google の indexifembedded）。

Amazon（Creators API）について：
- Secrets に `AMAZON_CREDENTIAL_ID`・`AMAZON_CREDENTIAL_SECRET`・`AMAZON_CREDENTIAL_VERSION` が入っているときだけ取得する。ないときは従来どおり「価格を見る」。
- 使える条件は「過去30日で適格売上10件以上」。満たさないと API が 403 AssociateNotEligible を返し、その回は Amazon 列が空になる（Actions のログに理由が出る）。
- 取れるのはカート（おすすめ出品）の新品価格で、全出品者の最安値ではない。
- 規約（Product Advertising API ライセンス契約 4(n)(o)(q)）に合わせ、価格の横に取得時刻、近くに決まった注意書きとAmazon提供コンテンツの注記を出す。取得から24時間を過ぎた値はページ側で捨てる。商品URLは API が返したもの（stockmedia-22 入り）を改変せずに使う。
