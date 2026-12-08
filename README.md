# manga-mobi2cbz

[中文](README.md) | [English](README_en.md) | [日本語](README_ja.md)

将无 DRM 的 MOBI / AZW / AZW3 / EPUB 漫画电子书转换为标准 CBZ 漫画包。支持单文件与整库批量处理，完整保留阅读顺序，自动生成漫画元数据，跨平台运行。

> **注意：** 本工具仅处理已去除 DRM 的文件。商店加密电子书无法解析，不会被静默转换为空包。

## 功能特性

- **批量转换** — 支持单文件、整目录（递归）与通配符路径；输入格式 `.mobi` / `.azw` / `.azw3` / `.epub`
- **阅读顺序还原** — 优先依据 EPUB 标准 OPF spine 顺序取图；无 OPF 时按文件名自然排序，`10.jpg` 不会排在 `2.jpg` 之前
- **封面补全与去重** — 自动补齐缺失封面；同一卷存在 mobi 与 azw3 等重复文件时仅处理一份；mobi 内 mobi7 / mobi8 双目录默认仅保留有内容的一份
- **漫画元数据** — 默认写入 ComicInfo.xml（标题、系列、卷号、作者、出版社、年份、语言、页数、简介等）；仅写入来源可靠的字段，不作推测、不生成空标签
- **图片处理管线** — 依据 EXIF 自动旋正、镜像、灰度、格式转换、质量控制、缩放、裁边、移除 EXIF；双页跨幅标记；过滤小图与冗余图片
- **页级选择** — 可仅转换 / 解包 / 重打包指定页，支持页码与筛选词（如 `1-3,5,7-*`、`name=*_封面*`）
- **查看模式** — 无需解包即可读取元数据、分辨率、目录结构、DRM 状态（`--inspect`）；只读图片清单（`--list-images`）；仅解压不转换（`--unpack`）；将解包目录重新打包为 CBZ（`--repack`）
- **安全续跑** — 目标文件已存在且校验通过时自动跳过；源文件更新或目标损坏时自动重转；所有输出先写入临时包，校验通过后方才替换目标
- **批处理支持** — 单文件超时、失败分类统计、静默 / 精简汇总、日志记录、JSON 输出、四种界面语言
- **自动化集成** — `--json` 输出机器可读结果，`--json-out` 落盘详细记录；进度与提示走 stderr，不污染 JSON 数据流

## 快速开始

### 安装

**方式一：可执行文件（免安装 Python）**

从 [Releases](https://github.com/Tamwai/manga-mobi2cbz/releases) 下载对应平台的打包文件：

- Windows：`manga-mobi2cbz-vX.Y.Z-windows-x64.exe`（或下载 `.zip` 解压后使用）
- macOS / Linux：`manga-mobi2cbz-vX.Y.Z-<platform>-x64.tar.gz`，解压后运行

用法与源码方式完全一致，将下文示例中的 `python manga-mobi2cbz.py` 替换为可执行文件路径即可：

```bash
manga-mobi2cbz.exe "D:\ComicsLibrary"
```

**方式二：Python 源码运行**

需要 Python 3.10 及以上版本。

```bash
pip install mobi          # 必需
pip install pillow tqdm   # 可选：图片处理管线 / 进度条（缺失时自动降级）
```

### 转换单个文件

```bash
python manga-mobi2cbz.py "D:\ComicsLibrary\Vol.01.mobi"
```

### 批量转换

```bash
python manga-mobi2cbz.py "D:\ComicsLibrary"
```

递归查找目录下所有 `.mobi` / `.azw` / `.azw3` / `.epub`；附加 `--top-only` 仅处理顶层。亦可传入通配符路径，如 `"D:\Comics\卷*\*.epub"`，或使用 `.` 表示当前目录。

### 试运行预览

```bash
python manga-mobi2cbz.py "D:\ComicsLibrary" --dry-run
```

仅扫描并列出处理计划，不解压、不打包、不创建输出目录。

## 典型用法

### 输出位置控制

```bash
# 默认：CBZ 与源电子书同目录
python manga-mobi2cbz.py "D:\ComicsLibrary"

# 指定输出目录：默认保留源目录的相对子结构
# Sample Series/001.mobi → E:\CBZ_Output\Sample Series\001.cbz
python manga-mobi2cbz.py "D:\ComicsLibrary" --output-dir "E:\CBZ_Output"

# 平铺：所有 CBZ 直接置于输出目录根下
python manga-mobi2cbz.py "D:\ComicsLibrary" --output-dir "E:\CBZ_Output" --flatten
```

`--flatten` 须与 `--output-dir` 配合使用。平铺模式下同名文件默认跳过，如需覆盖请附加 `--overwrite`。

### 重复转换与覆盖策略

- 目标已存在且完整性校验通过 → 跳过（SKIP）
- 源文件晚于目标，或目标损坏 → 自动重转
- 漫画更新后需强制重建 → 附加 `--overwrite`
- 转换成功后删除源电子书 → 附加 `--delete`（失败或跳过的文件不会被删除）

### 页面选择与图片过滤

```bash
# 仅处理第 1-3、5、7 页至最后一页
python manga-mobi2cbz.py "Vol.01.mobi" --pages 1-3,5,7-*

# 按文件名选页（大小写不敏感，* 与 ? 为通配符）
python manga-mobi2cbz.py "Vol.01.mobi" --pages "name=*_封面*"

# 丢弃非 spine 中的冗余图片（广告页、版权页等）
python manga-mobi2cbz.py "Vol.01.mobi" --drop

# 过滤小图、GIF，或按分辨率筛选
python manga-mobi2cbz.py "Vol.01.mobi" --drop small=0.4,gif,res<200
```

页码自 1 起。`--pages` 与 `--drop` 为「先选页、后过滤」的先后关系。筛选词以逗号表示「或」、`+` 表示「且」、`-` 前缀表示排除；`--list-images`、`--drop`、`--pages` 共用同一套词表。筛选后无剩余图片时，该文件计为失败，其余文件继续处理。

#### 筛选词速查

`--pages` / `--drop` / `--list-images` 共用的完整词表如下，亦支持中文与日文别名（如 `封面` / `表紙`）及 `[方括号]` 包裹写法。

| 类别 | 筛选词                                          | 说明                                                             |
| ---- | ----------------------------------------------- | ---------------------------------------------------------------- |
| 处置 | `extra`                                         | 非 spine 中的冗余图片                                            |
| 标记 | `cover`                                         | 封面图（含自动补位）                                             |
| 标记 | `double`                                        | 双页跨幅标记                                                     |
| 标记 | `animated`                                      | 动画 GIF                                                         |
| 标记 | `thumbnail` / `thumb`                           | 疑似缩略图                                                       |
| 标记 | `overscale`                                     | 超大尺寸页                                                       |
| 标记 | `rotated_double`                                | 疑似旋转跨页                                                     |
| 标记 | `anom`                                          | 异常尺寸标记（含超大页与旋转跨页）                               |
| 标记 | `inferred`                                      | 推断性标记（旋转跨页 / 缩略图 / 封面补位等）                     |
| 标记 | `filter`                                        | 已被筛选丢弃的图片                                               |
| 标记 | `append`                                        | 追加图片                                                         |
| 标记 | `drop`                                          | 已标记丢弃的图片                                                 |
| 方向 | `landscape` / `portrait` / `square`             | 横向 / 纵向 / 方形                                               |
| 色彩 | `gray` / `graya` / `rgb` / `rgba` / `index`     | 灰度 / 灰度+Alpha / RGB / RGBA / 索引色                          |
| 位深 | `8bit` / `16bit` / `24bit` / `32bit`            | 按位深筛选                                                       |
| 格式 | `jpg` / `png` / `gif` / `webp` / `bmp` / `tiff` | 按图片格式筛选（`jpeg` 等价 `jpg`）                              |
| 带参 | `small=X`                                       | 异常小图；X 为比例（0 < X ≤ 1），无参默认 0.5                    |
| 带参 | `orient=X`                                      | EXIF 方向异常图；X 取 1-8 精确匹配，无参选全部异常               |
| 带参 | `name=关键词`                                   | 文件名含关键词即命中；值含 `*` / `?` 时按通配符匹配              |
| 带参 | `name==文件名`                                  | 整个文件名（含扩展名）完全一致才命中                             |
| 带参 | `res<n` / `res>n`                               | 按分辨率筛选：`<` 匹配宽或高任一小于 N，`>` 匹配任一大于 N       |
| 带参 | `size<n` / `size>n`                             | 按文件大小筛选，支持 `b` / `k` / `m` / `g` 后缀（如 `size>1MB`） |

`-` 前缀对单个词取反（如 `-gif`）；`off` / `no` / `0` / `false` / `none` 关闭过滤。

### 图片处理、压缩与双页标记

```bash
# 依据 EXIF 信息校正方向异常的页面
python manga-mobi2cbz.py "Vol.01.cbz" --img-edit rotate

# 转换为 JPEG、统一宽度 1200 像素、移除 EXIF（可多次指定）
python manga-mobi2cbz.py "Vol.01.mobi" --img-edit format=jpeg --img-edit scale=1200w --img-edit strip

# 裁剪白边（容差 0.05），压缩 PNG 源漫画
python manga-mobi2cbz.py "D:\ComicsLibrary" --img-edit trim --compress 9

# 写入跨页标记（宽 / 高 ≥ 2.0 判定为双页）
python manga-mobi2cbz.py "Vol.01.mobi" --double-page
```

`--img-edit` 支持 `rotate` / `flip` / `grayscale` / `format` / `quality` / `scale` / `trim` / `strip`，固定执行顺序为 `rotate → flip → grayscale → format → quality → scale → trim → strip`，与书写顺序无关。同一操作重复但取值冲突时报错，取值相同则忽略。该参数适用于三种场景：转换输出前、`--repack` 打包前、已有 `.cbz` 就地修正。动画 GIF 不参与逐帧编辑，原样保留。

ZIP 默认不压缩（图片本身已经压缩）；PNG 源漫画使用 `--compress 1-9` 可显著减小体积，JPEG 源收益有限。

### 元数据与文件名

```bash
# 覆盖或新增 ComicInfo 字段，可多次指定，优先级最高
python manga-mobi2cbz.py "Vol.01.mobi" \
  --setinfo "Title=Sample Series" \
  --setinfo "Number=%number" \
  --setinfo "Summary=Vol. 1, First Edition"

# 修改已有 CBZ 的元数据（未指定字段保留原值）
python manga-mobi2cbz.py "Vol.01.cbz" --setinfo "Series=Sample Series"

# 按模板重命名输出文件
python manga-mobi2cbz.py "D:\ComicsLibrary" --rename="%series [%03number]"

# 不写入 ComicInfo.xml
python manga-mobi2cbz.py "Vol.01.mobi" --no-comicinfo
```

`--setinfo` 的字段名须为 ComicInfo 标准字段（白名单以外的字段将警告并忽略）。取值支持固定文本与 `%series` / `%number` / `%volume` / `%title` / `%writer` / `%publisher` / `%date` / `%language` / `%description` / `%filename` / `%leftN` / `%rightN` / `%subN_M` / `%03number` 占位符。`Manga` 字段需显式指定，取值为 `Unknown` / `No` / `Yes` / `YesAndRightToLeft`。

`--rename` 不带值时使用默认模板：系列名 + 自动卷章标记（`[Vol.x]` / `[Ch.x]` / `[Vol.x][Ch.x]` / `[x]`，连话 `話005-006` 标记为 `[Ch.5-6]`）。建议先以 `--dry-run` 预览。`%description` 可能过长，建议配合 `%subN_M` 截取片段。

### 查看模式

```bash
# 抽查单本内部信息（元数据 / 结构 / 图片 / 分辨率 / DRM / 目录）
python manga-mobi2cbz.py "D:\ComicsLibrary" --inspect

# 检查全部，并列出符合条件的图片
python manga-mobi2cbz.py "D:\ComicsLibrary" --inspect all,small=0.6

# 只读图片清单（序号 / 文件名 / 尺寸 / 大小 / 方向 / 标记 + 统计）
python manga-mobi2cbz.py "Vol.01.mobi" --list-images
python manga-mobi2cbz.py "Vol.01.cbz" --list-images "jpeg,size>1MB"

# 仅解压，输出至源文件旁的「源名_扩展名」目录
python manga-mobi2cbz.py "Vol.01.mobi" --unpack

# 将解包目录重新打包为 CBZ（vol_cbz/ → vol.cbz）
python manga-mobi2cbz.py "vol_cbz" --repack
python manga-mobi2cbz.py "D:\ComicsLibrary" --repack
```

`--inspect` 默认随机抽查 1 本，`--inspect all` 检查全部；DRM 标记仅作提示，存在 DRM 标记但能解出图片时仍视为可读。检查与清单模式均不生成 CBZ。`--unpack` 保留 mobi 的完整内部结构；`--repack` 会带回解包目录中的 ComicInfo.xml，不存在时生成基础版。

### 自动化集成

```bash
# stdout 输出单行 JSON，人类可读提示走 stderr
python manga-mobi2cbz.py "D:\ComicsLibrary" --json

# 详细结果写入 JSON 文件（省略文件名时自动生成时间戳文件）
python manga-mobi2cbz.py "D:\ComicsLibrary" --json-out result.json

# 大批量场景：静默、精简汇总、写日志、关闭进度条
python manga-mobi2cbz.py "D:\ComicsLibrary" --quiet --short-summary --log convert.log --no-progress
```

`--log` 不带文件名时生成 `manga-mobi2cbz_YYYYMMDD_HHMMSS.log`，每行输出均带时间戳，控制台与日志内容一致。使用 `2>&1` 合并重定向时进度条会混入 JSON，建议同时附加 `--no-progress`。

`--language auto|zh-CN|zh-TW|ja|en` 切换界面语言，`--no-color` 关闭彩色输出，`--debug` 输出调试日志。

## 参数速查

### 输入与文件选择

| 参数                          | 说明                                                                            |
| ----------------------------- | ------------------------------------------------------------------------------- |
| `target`                      | 必填。电子书文件、包含电子书的目录，或含 `*` / `?` 的通配符路径；当前目录用 `.` |
| `--top-only`                  | 仅处理目标目录顶层，不递归子目录                                                |
| `--min-size BYTES`            | 过滤小于指定字节数的电子书；不带数字默认 1000，`0` 关闭                         |
| `--ext-priority EXTS`         | 同目录同名仅扩展名不同时保留的格式；逗号分隔，自高至低，默认 `azw3`             |
| `--prefer auto\|mobi7\|mobi8` | mobi7 / mobi8 双目录保留哪份；默认 `auto`（优先 mobi8，无图则回退 mobi7）       |
| `--delete`                    | 转换成功后删除源电子书（默认保留）                                              |
| `--overwrite`                 | 目标 CBZ 已存在时强制重做                                                       |
| `--timeout 秒`                | 单文件超时秒数，默认 600，`0` 表示不限制                                        |
| `--output-dir DIR`            | 输出目录，自动创建，默认保留相对子目录结构                                      |
| `--flatten`                   | 配合 `--output-dir`，所有 CBZ 平铺至输出目录根下                                |

### 图片与页面

| 参数                    | 说明                                                                                                          |
| ----------------------- | ------------------------------------------------------------------------------------------------------------- |
| `--pages PAGES`         | 仅处理指定页；单页 `5`、区间 `1-3`、开区间 `7-*`、逗号混用；亦支持筛选词                                      |
| `--drop [EXPR]`         | 丢弃冗余图片或按条件过滤；不带值等价于 `--drop extra`；可重复指定（或的关系）                                 |
| `--img-edit EDIT`       | 图片处理管线，可多次指定：`rotate` / `flip` / `grayscale` / `format` / `quality` / `scale` / `trim` / `strip` |
| `--compress LEVEL`      | ZIP 压缩级别 0-9；默认 0（不压缩）                                                                            |
| `--double-page [VALUE]` | 双页跨幅检测；默认阈值 2.0，`off` / `no` / `0` 关闭                                                           |

### 元数据与命名

| 参数                    | 说明                                                |
| ----------------------- | --------------------------------------------------- |
| `--no-comicinfo`        | 不生成 ComicInfo.xml                                |
| `--setinfo FIELD=VALUE` | 覆盖 / 新增 ComicInfo 字段，可多次指定              |
| `--rename[=TEMPLATE]`   | 重命名输出 CBZ；无值 = 默认模板，可自定义占位符模板 |
| `--language LANG`       | `auto` / `zh-CN` / `zh-TW` / `ja` / `en`            |
| `--no-color`            | 关闭 ANSI 颜色输出                                  |

### 查看与模式

| 参数                        | 说明                                                            |
| --------------------------- | --------------------------------------------------------------- |
| `--inspect [MODE][,FILTER]` | 检查模式，`sample` 抽查 1 本（默认）或 `all` 全部；可附加筛选词 |
| `--inspect-all`             | 等价于 `--inspect all`                                          |
| `--list-images [FILTER]`    | 只读图片清单，可附加筛选词                                      |
| `--unpack`                  | 仅解压不转换                                                    |
| `--repack`                  | 将 `_cbz` 解包目录打包回 CBZ                                    |
| `--dry-run`                 | 试运行，仅打印流程不落盘                                        |

### 运行控制

| 参数                       | 说明                                           |
| -------------------------- | ---------------------------------------------- |
| `--quiet`                  | 仅显示错误与汇总                               |
| `--short-summary`          | 成功 / 跳过仅显示数量，失败仍列完整路径        |
| `--log [FILE]`             | 全部输出追加写入日志；省略文件名时自动生成     |
| `--json`                   | stdout 输出单行紧凑 JSON                       |
| `--json-out [FILE]`        | 结构化结果写入 JSON 文件；省略文件名时自动生成 |
| `--progress auto\|on\|off` | 进度条策略，默认 `off`；写 stderr，不进日志    |
| `--no-progress`            | 等价于 `--progress off`                        |
| `--debug`                  | 输出调试日志到 stderr                          |
| `--version`                | 显示版本号                                     |

兼容别名：`--drop-extra` 等价于 `--drop extra`，`--drop-small` 等价于 `--drop small`。

## 模式与参数生效矩阵

各模式下不生效的参数将被忽略。

| 参数             | mobi→cbz 转换        | `--unpack`   | `--list-images`            | `--repack`                  | CBZ 就地修正       |
| ---------------- | -------------------- | ------------ | -------------------------- | --------------------------- | ------------------ |
| `--img-edit`     | 转换输出前应用       | 忽略         | 忽略                       | 打包写图前应用              | 就地重编码         |
| `--drop`         | 过滤 / 丢弃          | 忽略         | 忽略（用 FILTER 只读筛选） | 忽略                        | 忽略               |
| `--pages`        | 仅处理选中页         | 仅保留选中页 | 忽略                       | 仅打包选中页                | 仅处理选中页       |
| `--double-page`  | 写入 DoublePage 标记 | 忽略         | 忽略                       | 带回 ComicInfo 时保留原标记 | 忽略               |
| `--rename`       | 输出改名             | 忽略         | 忽略                       | 不适用                      | 就地改名           |
| `--setinfo`      | 覆盖 ComicInfo       | 忽略         | 忽略                       | 覆盖 / 生成 ComicInfo       | 就地修改 ComicInfo |
| `--no-comicinfo` | 不生成               | 忽略         | 忽略                       | 不带回 ComicInfo            | 忽略               |
| `--delete`       | 成功后删源           | 忽略         | 忽略                       | 不适用                      | 不适用             |

## 输出结果

- `.cbz` 默认与源电子书同目录；`--output-dir` 可指定位置，`--flatten` 可平铺
- 目标已存在默认跳过；`--overwrite` 强制重做；输出先写入临时包，校验通过方才替换，校验失败不影响原文件
- 0 字节、文件头损坏、小于 `--min-size` 的文件在预处理阶段跳过，日志中给出完整路径与原因
- 每个文件显示耗时，汇总显示成功 / 跳过 / 失败数量、各类失败原因与总耗时
- 单个文件的失败不影响其余文件继续处理

## 退出码与 JSON 契约

退出码：`0` 全部成功（含全部跳过），`1` 存在失败，`2` 参数或路径错误，`130` 用户中断。

`--json` / `--json-out` 的 `status` 字段取值：

| 模式   | `status`                                                | 失败细分                                                                                     |
| ------ | ------------------------------------------------------- | -------------------------------------------------------------------------------------------- |
| 转换   | `ok` / `skip` / `fail` / `timeout`                      | `reason`：`drm` / `corrupt` / `verify` / `comicinfo` / `no_images` / `pages_empty` / `other` |
| 检查   | `ok` / `drm` / `invalid` / `noimg` / `timeout` / `fail` | `--json` 每文件一行，`--json-out` 写入全量（含 spine / toc / summary）                       |
| 修改   | `modified` / `nochange` / `fail`                        | 失败原因见 `reason`                                                                          |
| 试运行 | `will_skip` / `pending`                                 | 每条记录带 `dry_run: true`                                                                   |

每条记录共有字段：`source` / `status` / `target` / `reason` / `elapsed_sec`；转换模式另有 `series_source` / `number_source` / `volume_source` / `cover_source` / `dropped_small` / `dropped_filter` / `renamed`。

## 常见问题

**图片顺序不符合预期？**
优先依据 OPF spine 顺序取图；源文件无 OPF 或 spine 为空时按文件名自然排序。若顺序仍不正确，通常为源电子书内部图片命名不规范所致。

**封面缺失？**
部分文件的封面仅由 OPF 元数据指向而不在 spine 中。程序会扫描文件名含 cover / front 的图片并补至首位；封面已在 spine 中时保持原顺序。文件名不含上述关键词时可能遗漏，重命名后重新转换即可。

**输出文件体积明显偏小？**
双目录 mobi 默认仅保留有内容的一份（优先 mobi8），避免两份图片重复。如需保留 mobi7 请附加 `--prefer mobi7`。

**单个文件长时间无响应？**
默认 600 秒超时，可用 `--timeout 30` 更快跳过。超时文件计入失败，主流程继续处理后续文件。

**为什么 `--output-dir` 保留了子目录结构？**
默认保留源目录的相对结构；如需全部平铺请附加 `--flatten`。

**支持 AZW / AZW3 / EPUB 格式吗？**
支持，四种输入格式共用同一流程。EPUB 按 ZIP 容器安全解包，复用 OPF spine 顺序提取；加密 EPUB 无法读取，将跳过并提示先去除 DRM。

**如何预先确认选页结果？**
`--pages` / `--img-edit` / `--rename` 均可先附加 `--dry-run` 预览，不写入任何文件。

## 使用限制

- 不支持 DRM 加密的电子书。遇到此类文件将明确提示并跳过，不会生成空 CBZ；请先自行去除 DRM
- 超过 `--timeout` 的文件将被跳过并计入失败，迟到的转换结果不会写入目标；解包产生的临时文件由程序统一回收，个别因文件占用未能即时删除的目录将在下次启动时自动清除
- 动画 GIF 不支持逐帧编辑，原样保留
- `--img-edit grayscale` 将彩色图转为灰度后以 RGB 三通道等值保存，不生成单通道灰度图

## 许可证

本项目以 [GPL-3.0-only](./LICENSE) 许可发布。

第三方依赖：

- `mobi`（v0.4.1，Titusz Pan 维护版）：GPL-3.0-only
- `pillow`（可选，图片处理管线）：MIT-CMU
- `tqdm`（可选，进度条）：MIT / MPL-2.0 双许可
- `pyinstaller`（仅打包发布时使用）：GPL-2.0-or-later（含 bootloader 分发例外）

更新日志见 [CHANGELOG.md](CHANGELOG.md)。
