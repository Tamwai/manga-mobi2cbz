**言語：** [中文](README.md) | [English](README_en.md) | [日本語](README_ja.md)

# manga-mobi2cbz

DRM フリーの MOBI / AZW / AZW3 / EPUB 漫画をワンコマンドで標準 CBZ コミックパッケージに変換します。1 冊でもライブラリ全体でも使え、読み順を保ち、漫画メタデータを書き込み、全プラットフォームで動作します。

> **注意：** DRM フリーのファイルのみ対応しています。ストアで暗号化された電子書籍は解析できず、空の CBZ が作られることもありません。

## 主な機能

- **一括変換** — 単一ファイル、ディレクトリ（再帰）、またはワイルドカード指定。`.mobi` / `.azw` / `.azw3` / `.epub` に対応
- **正しい読み順** — EPUB 標準の OPF spine 順で画像を抽出し、OPF が無い場合はファイル名の自然順にフォールバック。`10.jpg` は `2.jpg` より後に並びます
- **表紙と重複の処理** — 欠けた表紙を自動補完、同じ巻の複数形式は 1 つだけ処理、mobi7 / mobi8 の二重ディレクトリは内容のある方だけ保持
- **漫画メタデータ** — デフォルトで ComicInfo.xml を書き込み（タイトル、シリーズ、巻数、作者、出版社、年、言語、ページ数、あらすじなど）。信頼できる情報源があるフィールドだけ書き、推測や空タグは残しません
- **画像コントロール** — EXIF 自動旋正、鏡像反転、グレースケール、形式変換、品質、拡縮、白辺トリミング、EXIF 除去、見開きマーク、小画像・余分な画像の破棄
- **ページ指定** — ページ番号や抽出条件（`1-3,5,7-*`、`name=*_表紙*` など）で変換・解凍・再パックするページを選べます
- **内容を確認する手段** — 解凍せずにメタデータ・解像度・目次・DRM を確認（`--inspect`）、画像一覧を読み取り専用で表示（`--list-images`）、解凍のみ（`--unpack`）、解凍ディレクトリを CBZ に戻す（`--repack`）
- **安全な再開** — 有効な既存 CBZ はスキップ、ソースが新しいか目標が壊れていれば再変換。検証通過後にのみ一時パッケージで目標を置き換えます
- **バッチ向け** — ファイル単位タイムアウト、失敗原因別集計、サイレント・簡潔サマリー、ログ、JSON 出力、4 言語 UI
- **自動化向け** — `--json` で機械可読結果、`--json-out` で詳細レコードを保存。進捗やヒントは stderr へ出力され JSON を汚しません

## クイックスタート

### インストール

**方法 1: 実行ファイル（Python 不要）**

[Releases](https://github.com/Tamwai/manga-mobi2cbz/releases) からプラットフォームに対応したパッケージをダウンロードしてください:

- Windows: `manga-mobi2cbz-vX.Y.Z-windows-x64.exe`（または `.zip` を解凍して使用）
- macOS / Linux: `manga-mobi2cbz-vX.Y.Z-<platform>-x64.tar.gz`、解凍して実行

使い方はソース版と同一です。以下の例の `python manga-mobi2cbz.py` を実行ファイルのパスに置き換えてください:

```bash
manga-mobi2cbz.exe "D://ComicsLibrary"
```

**方法 2: ソースから実行**

Python 3.10+ が必要です。

```bash
pip install mobi          # 必須
pip install pillow tqdm   # 任意: 画像パイプライン / プログレスバー（無ければ自動フォールバック）
```

### 単一ファイルの変換

```bash
python manga-mobi2cbz.py "D:\ComicsLibrary\Vol.01.mobi"
```

### ライブラリ全体の一括変換

```bash
python manga-mobi2cbz.py "D:\ComicsLibrary"
```

ディレクトリ内の `.mobi` / `.azw` / `.azw3` / `.epub` を再帰的に探します。`--top-only` で直下のみ。ワイルドカード（例 `"D:\Comics\Vol*\*.epub"`）や `.`（カレントディレクトリ）も指定できます。

### ドライラン（事前確認）

```bash
python manga-mobi2cbz.py "D:\ComicsLibrary" --dry-run
```

スキャンして流れを表示するだけです。解凍・パッケージ化・出力ディレクトリ作成は行いません。

## 典型的な使い方

### 出力先の指定

```bash
# デフォルト: 元の電子書籍と同じディレクトリ
python manga-mobi2cbz.py "D:\ComicsLibrary"

# 指定ディレクトリ: 相対サブディレクトリ構造を保持
# Sample Series/001.mobi → E:\CBZ_Output\Sample Series\001.cbz
python manga-mobi2cbz.py "D:\ComicsLibrary" --output-dir "E:\CBZ_Output"

# フラット: すべての CBZ を出力ルート直下へ
python manga-mobi2cbz.py "D:\ComicsLibrary" --output-dir "E:\CBZ_Output" --flatten
```

`--flatten` は `--output-dir` と併用時必須です。フラット時に同名ファイルは `--overwrite` がない限りスキップされます。

### 既存 CBZ の扱い

- 有効な既存 CBZ があればスキップ（SKIP）
- ソースが新しい、または目標が壊れていれば自動再変換
- 強制的に作り直すなら `--overwrite`
- 成功後に元ファイルを削除するなら `--delete`（失敗・スキップしたファイルは削除しません）

### ページ選択と画像フィルタ

```bash
# 1〜3、5、7〜最終ページだけ処理
python manga-mobi2cbz.py "Vol.01.mobi" --pages 1-3,5,7-*

# ファイル名でページを選択（大小文字無視、* と ? がワイルドカード）
python manga-mobi2cbz.py "Vol.01.mobi" --pages "name=*_表紙*"

# OPF spine に無い余分な画像（広告・版権ページなど）を破棄
python manga-mobi2cbz.py "Vol.01.mobi" --drop

# 小画像・GIF・解像度で破棄
python manga-mobi2cbz.py "Vol.01.mobi" --drop small=0.4,gif,res<200
```

ページ番号は 1 始まりです。`--pages` でページを確定してから `--drop` で絞り込みます。抽出条件はカンマ = OR、`+` = AND、`-` 接頭辞 = 除外。`--list-images` / `--drop` / `--pages` で同じ語彙を使います。条件に一致する画像が 1 枚も無い場合、そのファイルは失敗として計上され、他のファイルは続行します。

#### 抽出条件語一覧

`--pages` / `--drop` / `--list-images` で共通の語彙一覧です。中国語・日本語の別名（`封面` / `表紙` など）と `[角括弧]` 記法も使えます。

| 区分     | 条件語                                          | 意味                                                                |
| -------- | ----------------------------------------------- | ------------------------------------------------------------------- |
| 処置     | `extra`                                         | OPF spine 外の余分な画像                                            |
| マーク   | `cover`                                         | 表紙（自動補完を含む）                                              |
| マーク   | `double`                                        | 見開きマーク                                                        |
| マーク   | `animated`                                      | アニメーション GIF                                                  |
| マーク   | `thumbnail` / `thumb`                           | 疑似サムネイル                                                      |
| マーク   | `overscale`                                     | 超大ページ                                                          |
| マーク   | `rotated_double`                                | 疑似回転見開き                                                      |
| マーク   | `anom`                                          | 異常サイズマーク（超大ページ・回転見開きを含む）                    |
| マーク   | `inferred`                                      | 推定マーク（回転見開き / サムネイル / 表紙補完など）                |
| マーク   | `filter`                                        | フィルタで破棄された画像                                            |
| マーク   | `append`                                        | 追加画像                                                            |
| マーク   | `drop`                                          | 破棄マーク付き画像                                                  |
| 向き     | `landscape` / `portrait` / `square`             | 横向き / 縦向き / 正方形                                            |
| 色彩     | `gray` / `graya` / `rgb` / `rgba` / `index`     | グレースケール / gray+alpha / RGB / RGBA / インデックス             |
| 階調     | `8bit` / `16bit` / `24bit` / `32bit`            | ビット深度別                                                        |
| 形式     | `jpg` / `png` / `gif` / `webp` / `bmp` / `tiff` | 画像形式別（`jpeg` は `jpg` と同等）                                |
| 引数付き | `small=X`                                       | 疑似小画像。X は比率（0 < X ≤ 1）、省略時 0.5                       |
| 引数付き | `orient=X`                                      | EXIF 方向異常画像。X = 1〜8 で完全一致、省略時は全異常              |
| 引数付き | `name=キーワード`                               | ファイル名に含まれれば一致。`*` / `?` はワイルドカード              |
| 引数付き | `name==ファイル名`                              | 拡張子込みの完全一致                                                |
| 引数付き | `res<n` / `res>n`                               | 解像度別：`<` は幅または高さが N 未満、`>` は N 超過                |
| 引数付き | `size<n` / `size>n`                             | ファイルサイズ別。`b` / `k` / `m` / `g` 接尾辞対応（例 `size>1MB`） |

`-` 接頭辞で単語を否定（例 `-gif`）。`off` / `no` / `0` / `false` / `none` でフィルタ無効。

### 画像処理・圧縮・見開きマーク

```bash
# EXIF で向きが異常なページを自動旋正
python manga-mobi2cbz.py "Vol.01.cbz" --img-edit rotate

# JPEG に変換、幅を 1200px に統一、EXIF を除去（必要なだけ繰り返し指定）
python manga-mobi2cbz.py "Vol.01.mobi" --img-edit format=jpeg --img-edit scale=1200w --img-edit strip

# 白辺をトリミングして PNG ソースのライブラリを圧縮
python manga-mobi2cbz.py "D:\ComicsLibrary" --img-edit trim --compress 9

# 見開きマークを書き込む（幅/高さ ≥ 2.0）
python manga-mobi2cbz.py "Vol.01.mobi" --double-page
```

`--img-edit` は `rotate` / `flip` / `grayscale` / `format` / `quality` / `scale` / `trim` / `strip` に対応し、記述順に関係なく `rotate → flip → grayscale → format → quality → scale → trim → strip` の順で適用されます。同じ操作を異なる値で重複指定するとエラー、同じ値なら無視されます。適用箇所は変換時、`--repack` パッキング時、既存 `.cbz` のその場修正の 3 か所です。アニメーション GIF は編集せずそのまま保持します。

ZIP はデフォルトで無圧縮です（画像自体が圧縮済み）。PNG ソースなら `--compress 1-9` で大幅に小さくなりますが、JPEG ソースの効果は限定的です。

### メタデータとファイル名

```bash
# ComicInfo フィールドを上書き・追加（繰り返し指定可、最優先）
python manga-mobi2cbz.py "Vol.01.mobi" \
  --setinfo "Title=Sample Series" \
  --setinfo "Number=%number" \
  --setinfo "Summary=Vol. 1, First Edition"

# 既存 CBZ を直接変更（未指定フィールドは元の値を保持）
python manga-mobi2cbz.py "Vol.01.cbz" --setinfo "Series=Sample Series"

# テンプレートで出力名を変更
python manga-mobi2cbz.py "D:\ComicsLibrary" --rename="%series [%03number]"

# ComicInfo.xml を書かない
python manga-mobi2cbz.py "Vol.01.mobi" --no-comicinfo
```

`--setinfo` のフィールド名は ComicInfo 標準フィールドである必要があり、範囲外は警告して無視します。値には固定テキストと `%series` / `%number` / `%volume` / `%title` / `%writer` / `%publisher` / `%date` / `%language` / `%description` / `%filename` / `%leftN` / `%rightN` / `%subN_M` / `%03number` プレースホルダが使えます。`Manga` は明示指定が必要で、`Unknown` / `No` / `Yes` / `YesAndRightToLeft` のいずれかです。

`--rename` に値を付けない場合のデフォルトは「シリーズ名 + 自動巻章マーカー」（`[Vol.x]` / `[Ch.x]` / `[Vol.x][Ch.x]` / `[x]`、連話 `話005-006` は `[Ch.5-6]`）です。まず `--dry-run` で確認すると安全です。`%description` は長くなりがちなので `%subN_M` と組み合わせて一部を切り出すとよいでしょう。

### 検査モード（変換なし）

```bash
# 1 冊をサンプル検査（メタデータ / 構造 / 画像 / 解像度 / DRM / 目次）
python manga-mobi2cbz.py "D:\ComicsLibrary" --inspect

# 全冊を検査し、条件に一致した画像を一覧
python manga-mobi2cbz.py "D:\ComicsLibrary" --inspect all,small=0.6

# 画像一覧（No. / ファイル名 / 解像度 / サイズ / 向き / マーク + 統計）を読み取り専用で表示
python manga-mobi2cbz.py "Vol.01.mobi" --list-images
python manga-mobi2cbz.py "Vol.01.cbz" --list-images "jpeg,size>1MB"

# 解凍のみ（ソースの隣に「元名_拡張子」ディレクトリを作成）
python manga-mobi2cbz.py "Vol.01.mobi" --unpack

# 解凍ディレクトリを CBZ に戻す（vol_cbz/ → vol.cbz）
python manga-mobi2cbz.py "vol_cbz" --repack
python manga-mobi2cbz.py "D:\ComicsLibrary" --repack
```

`--inspect` はデフォルトで 1 冊をランダム検査し、`--inspect all` で全冊検査します。DRM マークは参考情報で、画像が抽出できれば `drm` マーク付きで読める状態と判定します。検査と一覧は CBZ を書きません。`--unpack` は mobi の完全な構造を保持し、`--repack` は解凍ディレクトリ内の ComicInfo.xml を持ち越すか、無ければ基本版を生成します。

### 自動化連携

```bash
# stdout に 1 行のコンパクト JSON、人間向けヒントは stderr
python manga-mobi2cbz.py "D:\ComicsLibrary" --json

# 詳細結果を JSON ファイルへ（ファイル名省略時は自動生成）
python manga-mobi2cbz.py "D:\ComicsLibrary" --json-out result.json

# 大量処理向け: サイレント・簡潔集計・ログ・プログレスバーオフ
python manga-mobi2cbz.py "D:\ComicsLibrary" --quiet --short-summary --log convert.log --no-progress
```

`--log` にファイル名を付けないと `manga-mobi2cbz_YYYYMMDD_HHMMSS.log` を生成します。各行にタイムスタンプが付き、コンソールとログで一致します。`2>&1` で結合するとプログレスバーが JSON に混ざるため `--no-progress` を併用してください。`--language auto|zh-CN|zh-TW|ja|en` で表示言語、`--no-color` でカラー無効、`--debug` でデバッグログを切り替えられます。

## パラメータ早見表

### 入力とファイル選択

| パラメータ                    | 説明                                                                                               |
| ----------------------------- | -------------------------------------------------------------------------------------------------- |
| `target`                      | 必須。電子書籍ファイル、電子書籍を含むディレクトリ、`*` / `?` を含むワイルドカード。カレントは `.` |
| `--top-only`                  | 直下のファイルのみ処理し、サブディレクトリへ再帰しない                                             |
| `--min-size BYTES`            | 指定バイト未満を除外。数値省略時 1000、`0` で無効                                                  |
| `--ext-priority EXTS`         | 同名で拡張子だけ異なる場合に残す形式。カンマ区切りで優先度順、デフォルト `azw3`                    |
| `--prefer auto\|mobi7\|mobi8` | mobi7 / mobi8 のどちらを残すか。デフォルト `auto`（mobi8 優先、画像が無ければ mobi7）              |
| `--delete`                    | 変換成功後に元ファイルを削除（デフォルトは保持）                                                   |
| `--overwrite`                 | 既存 CBZ を強制的に作り直す                                                                        |
| `--timeout 秒`                | 1 ファイルのタイムアウト秒数。デフォルト 600、`0` は無制限                                         |
| `--output-dir DIR`            | 出力ディレクトリ（自動作成）、デフォルトで相対サブ構造を保持                                       |
| `--flatten`                   | `--output-dir` と併用、すべての CBZ を出力ルート直下へ                                             |

### 画像とページ

| パラメータ              | 説明                                                                                                                  |
| ----------------------- | --------------------------------------------------------------------------------------------------------------------- |
| `--pages PAGES`         | ページ指定: `5` / `1-3` / `7-*` / カンマ混在。抽出条件も使用可                                                        |
| `--drop [EXPR]`         | 余分な画像や条件付き画像を破棄。値なし = `--drop extra`、繰り返し指定可（OR）                                         |
| `--img-edit EDIT`       | 画像パイプライン、繰り返し指定可: `rotate` / `flip` / `grayscale` / `format` / `quality` / `scale` / `trim` / `strip` |
| `--compress LEVEL`      | ZIP 圧縮レベル 0-9、デフォルト 0（無圧縮）                                                                            |
| `--double-page [VALUE]` | 見開き検出、デフォルト閾値 2.0。`off` / `no` / `0` で無効                                                             |

### メタデータと命名

| パラメータ              | 説明                                                   |
| ----------------------- | ------------------------------------------------------ |
| `--no-comicinfo`        | ComicInfo.xml を生成しない                             |
| `--setinfo FIELD=VALUE` | ComicInfo フィールドを上書き・追加、繰り返し指定可     |
| `--rename[=TEMPLATE]`   | 出力 CBZ の名前を変更。値なし = デフォルトテンプレート |
| `--language LANG`       | `auto` / `zh-CN` / `zh-TW` / `ja` / `en`               |
| `--no-color`            | ANSI カラーを無効化                                    |

### 確認とモード

| パラメータ                  | 説明                                                           |
| --------------------------- | -------------------------------------------------------------- |
| `--inspect [MODE][,FILTER]` | 検査モード。`sample`（デフォルト）または `all`、抽出条件付き可 |
| `--inspect-all`             | `--inspect all` と同等                                         |
| `--list-images [FILTER]`    | 画像一覧を読み取り専用で表示、抽出条件付き可                   |
| `--unpack`                  | 解凍のみ、変換なし                                             |
| `--repack`                  | `_cbz` 解凍ディレクトリを CBZ に戻す                           |
| `--dry-run`                 | 確認のみ、書き込みなし                                         |

### 実行制御

| パラメータ                 | 説明                                                                      |
| -------------------------- | ------------------------------------------------------------------------- |
| `--quiet`                  | エラーと最終集計のみ表示                                                  |
| `--short-summary`          | 成功・スキップは件数のみ、失敗は常にフルパス                              |
| `--log [FILE]`             | 全出力をログへ追記、省略時は自動命名                                      |
| `--json`                   | stdout に 1 行のコンパクト JSON                                           |
| `--json-out [FILE]`        | 構造化結果を JSON ファイルへ、省略時は自動命名                            |
| `--progress auto\|on\|off` | プログレスバー方針、デフォルト `off`。stderr へ書き込み、ログには入らない |
| `--no-progress`            | `--progress off` と同等                                                   |
| `--debug`                  | デバッグログを stderr へ                                                  |
| `--version`                | バージョン番号を表示                                                      |

互換エイリアス: `--drop-extra` は `--drop extra`、`--drop-small` は `--drop small` と同等です。

## パラメータとモードの有効範囲

該当しないモードではパラメータは黙って無視されます。

| パラメータ       | mobi→cbz 変換               | `--unpack`         | `--list-images`                      | `--repack`                               | CBZ その場修正            |
| ---------------- | --------------------------- | ------------------ | ------------------------------------ | ---------------------------------------- | ------------------------- |
| `--img-edit`     | 出力前に適用                | 無視               | 無視                                 | 画像書き込み前に適用                     | その場再エンコード        |
| `--drop`         | フィルタ・破棄              | 無視               | 無視（読み取り専用は FILTER を使用） | 無視                                     | 無視                      |
| `--pages`        | 選択ページのみ              | 選択ページのみ残す | 無視                                 | 選択ページのみパック                     | 選択ページのみ            |
| `--double-page`  | DoublePage マークを書き込み | 無視               | 無視                                 | ComicInfo を持ち越す際に既存マークを維持 | 無視                      |
| `--rename`       | 出力名を変更                | 無視               | 無視                                 | 該当なし                                 | その場リネーム            |
| `--setinfo`      | ComicInfo を上書き          | 無視               | 無視                                 | ComicInfo を上書き・生成                 | その場で ComicInfo を編集 |
| `--no-comicinfo` | 生成しない                  | 無視               | 無視                                 | ComicInfo を持ち越さない                 | 無視                      |
| `--delete`       | 成功後に元を削除            | 無視               | 無視                                 | 該当なし                                 | 該当なし                  |

## 出力結果

- `.cbz` はデフォルトで元ファイルと同じ場所。`--output-dir` で変更、`--flatten` でフラット化
- 既存目標はスキップ、`--overwrite` で再生成。検証通過後にのみ一時パッケージで置き換えるため、検証失敗時は元ファイルが残ります
- 0 バイト・ヘッダ破損・サイズ不足のファイルは事前チェックでスキップし、理由とフルパスをログに出します
- ファイルごとの所要時間と合計、成功・スキップ・失敗件数、失敗原因別の内訳を表示します
- 失敗したファイルがあっても他のファイルは続行します

## 終了コードと JSON 契約

終了コード: `0` すべて成功（すべてスキップを含む）、`1` 失敗あり、`2` 引数またはパスのエラー、`130` ユーザーによる中断。

`--json` / `--json-out` の `status` 値:

| モード     | `status`                                                | 失敗の詳細                                                                                   |
| ---------- | ------------------------------------------------------- | -------------------------------------------------------------------------------------------- |
| 変換       | `ok` / `skip` / `fail` / `timeout`                      | `reason`: `drm` / `corrupt` / `verify` / `comicinfo` / `no_images` / `pages_empty` / `other` |
| 検査       | `ok` / `drm` / `invalid` / `noimg` / `timeout` / `fail` | `--json` は 1 ファイル 1 行、`--json-out` は全量（spine / toc / summary）                    |
| 変更       | `modified` / `nochange` / `fail`                        | 失敗理由は `reason`                                                                          |
| ドライラン | `will_skip` / `pending`                                 | 各レコードに `dry_run: true`                                                                 |

共通フィールド: `source` / `status` / `target` / `reason` / `elapsed_sec`。変換モードではさらに `series_source` / `number_source` / `volume_source` / `cover_source` / `dropped_small` / `dropped_filter` / `renamed` を持ちます。

## よくある質問

**画像順がおかしい。**
まず OPF spine 順で抽出し、OPF が無いか空ならファイル名の自然順にフォールバックします。それでも直らない場合は、元ファイル内の画像名が不揃いの可能性があります。

**表紙が無い。**
表紙が OPF メタデータだけで参照され spine に無い場合に起きます。cover / front を含むファイル名を探して先頭に補完します。キーワードが無い場合はリネームして再変換してください。

**変換後のサイズが極端に小さい。**
mobi7 / mobi8 の二重構成では内容のある一方だけを残します（mobi8 優先）。mobi7 を残したい場合は `--prefer mobi7`。

**処理が止まったように見える。**
デフォルトのタイムアウトは 600 秒です。`--timeout 30` で早くスキップできます。タイムアウトしたファイルは失敗として計上され、残りは続行します。

**`--output-dir` でサブディレクトリが残る。**
デフォルトで相対構造を保持するためです。全部を 1 か所にまとめるなら `--flatten` を付けてください。

**AZW / AZW3 / EPUB は使える？**
4 形式とも同じパイプラインで処理します。EPUB は ZIP コンテナとして安全に解凍し、OPF spine 順を使います。暗号化 EPUB は DRM 解除を促してスキップされます。

**ページ選択を確認したい。**
`--pages` / `--img-edit` / `--rename` に `--dry-run` を付ければ、書き込みなしで確認できます。

## 制限

- DRM 暗号化された電子書籍には非対応です。該当ファイルは通知してスキップします。変換前に DRM を解除してください
- `--timeout` を超えたファイルはスキップされ失敗として計上され、遅れて到達した結果は目標に書き込まれません。解凍時に生成される一時ディレクトリはプログラム自身が回収し、ファイルロックですぐに削除できなかったものは次回起動時に自動削除されます
- アニメーション GIF はフレーム単位で編集せずそのまま保持します
- `--img-edit grayscale` はグレースケール化した後、RGB の 3 チャンネル同一値で保存します（単一チャンネルの灰度画像にはなりません）

## ライセンス

このプロジェクトは [GPL-3.0-only](./LICENSE) ライセンスで提供されます。

サードパーティ依存:

- `mobi`（v0.4.1、Titusz Pan メンテナンス版）：GPL-3.0-only
- `pillow`（任意、画像パイプライン用）：MIT-CMU
- `tqdm`（任意、プログレスバー用）：MIT / MPL-2.0 デュアルライセンス
- `pyinstaller`（パッケージング時のみ）：GPL-2.0-or-later（bootloader 配布例外付き）

更新履歴は [CHANGELOG_ja.md](CHANGELOG_ja.md) を参照してください。
