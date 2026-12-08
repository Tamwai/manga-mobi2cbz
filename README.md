**语言：** [中文](README.md) | [English](README_en.md) | [日本語](README_ja.md)

# manga-mobi2cbz

把无 DRM 的 MOBI / AZW / AZW3 / EPUB 漫画电子书一键转换成标准 CBZ 漫画包。支持单本与整库批量处理，保留阅读顺序，自动生成漫画元数据，跨平台使用。

> **注意：** 只处理已去除 DRM 的文件。商店加密电子书无法解析，不会被静默转换成空包。

## 这个工具能做什么

- **批量转换** — 单个文件、整个目录（递归）或通配符路径；支持 `.mobi` / `.azw` / `.azw3` / `.epub`
- **正确的阅读顺序** — 优先按 EPUB 标准 OPF spine 顺序取图，没有 OPF 时按文件名自然排序；`10.jpg` 不会排在 `2.jpg` 前面
- **封面与重名图处理** — 自动补上缺失的封面；同一卷同时有 mobi 和 azw3 时只处理一份；mobi 内 mobi7 / mobi8 双目录默认只保留有内容的一份
- **漫画元数据** — 默认写入 ComicInfo.xml（标题、系列、卷号、作者、出版社、年份、语言、页数、简介等）；字段有可靠来源才写，不猜、不留空标签
- **可控的图片处理** — 按 EXIF 自动旋正、镜像、灰度、转格式、调质量、缩放、裁白边、去 EXIF；双页跨幅标记；剔除小图与多余图片
- **按页处理** — 只转换 / 解包 / 重打包指定页，页码或筛选词都可以选（如 `1-3,5,7-*`、`name=*_封面*`）
- **多种查看方式** — 不解包也能看元数据、分辨率、目录、DRM 状态（`--inspect`）；只读图片清单（`--list-images`）；只解压不转换（`--unpack`）；把解包目录装回 CBZ（`--repack`）
- **安全续跑** — 目标已存在且完好就跳过；源文件更新或目标损坏则自动重转；每个文件先写临时包、校验通过才替换目标
- **批处理友好** — 单文件超时、失败分类统计、静默 / 精简汇总、日志、JSON 输出、四种界面语言
- **自动化友好** — `--json` 输出机器可读结果，`--json-out` 落盘详细记录；进度与提示走 stderr，不污染 JSON 数据流

## 快速开始

### 安装

需要 Python 3.10+。

```bash
pip install mobi          # 必需
pip install pillow tqdm   # 可选：图片处理管线 / 进度条（缺失时自动降级）
```

### 转换一本

```bash
python manga-mobi2cbz.py "D:\ComicsLibrary\Vol.01.mobi"
```

### 转换整个漫画库

```bash
python manga-mobi2cbz.py "D:\ComicsLibrary"
```

递归查找目录下所有 `.mobi` / `.azw` / `.azw3` / `.epub`；加 `--top-only` 只看顶层。也可以传通配符，如 `"D:\Comics\卷*\*.epub"`，或 `.` 表示当前目录。

### 先看看会怎么做

```bash
python manga-mobi2cbz.py "D:\ComicsLibrary" --dry-run
```

只扫描并列出流程，不解压、不打包、不创建输出目录。

## 常用场景

### 输出放哪里

```bash
# 默认：CBZ 与源电子书同目录
python manga-mobi2cbz.py "D:\ComicsLibrary"

# 指定目录：默认保留源目录的相对子结构
# Sample Series/001.mobi → E:\CBZ_Output\Sample Series\001.cbz
python manga-mobi2cbz.py "D:\ComicsLibrary" --output-dir "E:\CBZ_Output"

# 平铺：所有 CBZ 直接放到输出目录根下
python manga-mobi2cbz.py "D:\ComicsLibrary" --output-dir "E:\CBZ_Output" --flatten
```

`--flatten` 必须和 `--output-dir` 一起用。平铺后同名文件默认跳过，想覆盖就加 `--overwrite`。

### 已有 CBZ 怎么办

- 目标已存在且完整性校验通过 → 跳过（SKIP）
- 源文件比目标新，或目标损坏 → 自动重转
- 漫画更新后想强制重做 → 加 `--overwrite`
- 转换成功后删除原电子书 → 加 `--delete`（失败或跳过的文件永远不会删）

### 挑图片、丢图片

```bash
# 只处理第 1-3、5、7 页到最后一页
python manga-mobi2cbz.py "Vol.01.mobi" --pages 1-3,5,7-*

# 按文件名选页（大小写不敏感，* 和 ? 为通配符）
python manga-mobi2cbz.py "Vol.01.mobi" --pages "name=*_封面*"

# 丢弃非 spine 中的多余图片（广告页、版权页等）
python manga-mobi2cbz.py "Vol.01.mobi" --drop

# 丢弃小图、GIF，或按分辨率筛
python manga-mobi2cbz.py "Vol.01.mobi" --drop small=0.4,gif,res<200
```

页码从 1 起。`--pages` 与 `--drop` 是「先选页、再过滤」的关系。筛选词用逗号表示「或」、`+` 表示「且」、`-` 前缀表示排除；`--list-images`、`--drop`、`--pages` 共用这套词表。筛选后一张都不剩时，该文件计为失败，其他文件继续处理。

### 修图、压缩、双页标记

```bash
# 按 EXIF 把方向异常的页面转正
python manga-mobi2cbz.py "Vol.01.cbz" --img-edit rotate

# 转 JPEG、统一宽度 1200 像素、去掉 EXIF（可多次指定）
python manga-mobi2cbz.py "Vol.01.mobi" --img-edit format=jpeg --img-edit scale=1200w --img-edit strip

# 裁掉白边（容差 0.05），压缩 PNG 源漫画
python manga-mobi2cbz.py "D:\ComicsLibrary" --img-edit trim --compress 9

# 写入跨页标记（宽/高 ≥ 2.0 视为双页）
python manga-mobi2cbz.py "Vol.01.mobi" --double-page
```

`--img-edit` 支持 `rotate` / `flip` / `grayscale` / `format` / `quality` / `scale` / `trim` / `strip`，固定执行顺序为 `rotate → flip → grayscale → format → quality → scale → trim → strip`，与书写顺序无关。同一操作重复但值冲突会报错，值相同则忽略。它可用于三种场景：转换输出前、`--repack` 打包前、已有 `.cbz` 就地修正。动画 GIF 不参与逐帧编辑，会原样保留。

ZIP 默认不压缩（图片本身已经压过）；PNG 源漫画用 `--compress 1-9` 可明显减小体积，JPEG 源收益很小。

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

# 不写 ComicInfo.xml
python manga-mobi2cbz.py "Vol.01.mobi" --no-comicinfo
```

`--setinfo` 的字段名必须是 ComicInfo 标准字段（白名单外的字段会警告并忽略）。值支持固定文本和 `%series` / `%number` / `%volume` / `%title` / `%writer` / `%publisher` / `%date` / `%language` / `%description` / `%filename` / `%leftN` / `%rightN` / `%subN_M` / `%03number` 占位符。`Manga` 字段需要显式指定，取值为 `Unknown` / `No` / `Yes` / `YesAndRightToLeft`。

`--rename` 不带值时用默认模板：系列名 + 自动卷章标记（`[Vol.x]` / `[Ch.x]` / `[Vol.x][Ch.x]` / `[x]`，连话 `話005-006` 标 `[Ch.5-6]`）。先加 `--dry-run` 预览最稳妥。`%description` 可能过长，建议配合 `%subN_M` 截取片段。

### 看内容，不转换

```bash
# 抽查一本的内部信息（元数据 / 结构 / 图片 / 分辨率 / DRM / 目录）
python manga-mobi2cbz.py "D:\ComicsLibrary" --inspect

# 全部检查，并列出符合条件的图片
python manga-mobi2cbz.py "D:\ComicsLibrary" --inspect all,small=0.6

# 只读图片清单（序号 / 文件名 / 尺寸 / 大小 / 方向 / 标记 + 统计）
python manga-mobi2cbz.py "Vol.01.mobi" --list-images
python manga-mobi2cbz.py "Vol.01.cbz" --list-images "jpeg,size>1MB"

# 只解压，输出到源文件旁的「源名_扩展名」目录
python manga-mobi2cbz.py "Vol.01.mobi" --unpack

# 把解包目录装回 CBZ（vol_cbz/ → vol.cbz）
python manga-mobi2cbz.py "vol_cbz" --repack
python manga-mobi2cbz.py "D:\ComicsLibrary" --repack
```

`--inspect` 默认随机抽查 1 本，`--inspect all` 检查全部；DRM 标记仅作提示，有 DRM 标记但能解出图片时仍算可读。检查与清单模式都不会生成 CBZ。`--unpack` 保留 mobi 的完整内部结构；`--repack` 会带回解包目录里的 ComicInfo.xml，没有则生成基础版。

### 给脚本和其他程序用

```bash
# stdout 输出单行 JSON，人类可读提示走 stderr
python manga-mobi2cbz.py "D:\ComicsLibrary" --json

# 详细结果写入 JSON 文件（省略文件名自动生成时间戳文件）
python manga-mobi2cbz.py "D:\ComicsLibrary" --json-out result.json

# 大批量场景：静默、精简汇总、写日志、关进度条
python manga-mobi2cbz.py "D:\ComicsLibrary" --quiet --short-summary --log convert.log --no-progress
```

`--log` 不带文件名时生成 `manga-mobi2cbz_YYYYMMDD_HHMMSS.log`。每行输出都带时间戳，控制台与日志一致。使用 `2>&1` 合并重定向时，进度条会混进 JSON，建议同时加 `--no-progress`。`--language auto|zh-CN|zh-TW|ja|en` 切换界面语言，`--no-color` 关闭彩色输出，`--debug` 输出调试日志。

## 参数速查

### 输入与文件选择

| 参数 | 说明 |
| --- | --- |
| `target` | 必填。电子书文件、包含电子书的目录，或含 `*` / `?` 的通配符路径；当前目录用 `.` |
| `--top-only` | 只处理目标目录顶层，不递归子目录 |
| `--min-size BYTES` | 过滤小于指定字节数的电子书；不带数字默认 1000，`0` 关闭 |
| `--ext-priority EXTS` | 同目录同名仅扩展名不同时保留哪种格式；逗号分隔，从高到低，默认 `azw3` |
| `--prefer auto\|mobi7\|mobi8` | mobi7 / mobi8 双目录保留哪份；默认 `auto`（优先 mobi8，无图则回退 mobi7） |
| `--delete` | 转换成功后删除原电子书（默认保留） |
| `--overwrite` | 目标 CBZ 已存在时强制重做 |
| `--timeout 秒` | 单文件超时秒数，默认 600，`0` 表示不限制 |
| `--output-dir DIR` | 输出目录，自动创建，默认保留相对子目录结构 |
| `--flatten` | 配合 `--output-dir`，所有 CBZ 平铺到输出目录根下 |

### 图片与页面

| 参数 | 说明 |
| --- | --- |
| `--pages PAGES` | 只处理指定页；单页 `5`、区间 `1-3`、开区间 `7-*`、逗号混用；也支持筛选词 |
| `--drop [EXPR]` | 丢弃多余图片或按条件过滤；不带值等价于 `--drop extra`；可重复指定（或的关系） |
| `--img-edit EDIT` | 图片处理管线，可多次指定：`rotate` / `flip` / `grayscale` / `format` / `quality` / `scale` / `trim` / `strip` |
| `--compress LEVEL` | ZIP 压缩级别 0-9；默认 0（不压缩） |
| `--double-page [VALUE]` | 双页跨幅检测；默认阈值 2.0，`off` / `no` / `0` 关闭 |

### 元数据与命名

| 参数 | 说明 |
| --- | --- |
| `--no-comicinfo` | 不生成 ComicInfo.xml |
| `--setinfo FIELD=VALUE` | 覆盖 / 新增 ComicInfo 字段，可多次指定 |
| `--rename[=TEMPLATE]` | 重命名输出 CBZ；无值 = 默认模板，可自定义占位符模板 |
| `--language LANG` | `auto` / `zh-CN` / `zh-TW` / `ja` / `en` |
| `--no-color` | 关闭 ANSI 颜色输出 |

### 查看与模式

| 参数 | 说明 |
| --- | --- |
| `--inspect [MODE][,FILTER]` | 检查模式，`sample` 抽查 1 本（默认）或 `all` 全部；可附筛选词 |
| `--inspect-all` | 等价 `--inspect all` |
| `--list-images [FILTER]` | 只读图片清单，可附筛选词 |
| `--unpack` | 只解压不转换 |
| `--repack` | 把 `_cbz` 解包目录打包回 CBZ |
| `--dry-run` | 试运行，只打印流程不落盘 |

### 运行控制

| 参数 | 说明 |
| --- | --- |
| `--quiet` | 只显示错误与汇总 |
| `--short-summary` | 成功 / 跳过只显示数量，失败仍列完整路径 |
| `--log [FILE]` | 全部输出追加写入日志；省略文件名自动生成 |
| `--json` | stdout 输出单行紧凑 JSON |
| `--json-out [FILE]` | 结构化结果写入 JSON 文件；省略文件名自动生成 |
| `--progress auto\|on\|off` | 进度条策略，默认 `off`；写 stderr，不进日志 |
| `--no-progress` | 等价 `--progress off` |
| `--debug` | 输出调试日志到 stderr |
| `--version` | 显示版本号 |

兼容别名：`--drop-extra` 等价 `--drop extra`，`--drop-small` 等价 `--drop small`。

## 模式与参数生效矩阵

不生效的参数会被静默忽略。

| 参数 | mobi→cbz 转换 | `--unpack` | `--list-images` | `--repack` | CBZ 就地修正 |
| --- | --- | --- | --- | --- | --- |
| `--img-edit` | 转换输出前应用 | 忽略 | 忽略 | 打包写图前应用 | 就地重编码 |
| `--drop` | 过滤 / 丢弃 | 忽略 | 忽略（用 FILTER 只读筛选） | 忽略 | 忽略 |
| `--pages` | 只处理选中页 | 只保留选中页 | 忽略 | 只打包选中页 | 只处理选中页 |
| `--double-page` | 写入 DoublePage 标记 | 忽略 | 忽略 | 带回 ComicInfo 时保留原标记 | 忽略 |
| `--rename` | 输出改名 | 忽略 | 忽略 | 不适用 | 就地改名 |
| `--setinfo` | 覆盖 ComicInfo | 忽略 | 忽略 | 覆盖 / 生成 ComicInfo | 就地修改 ComicInfo |
| `--no-comicinfo` | 不生成 | 忽略 | 忽略 | 不带回 ComicInfo | 忽略 |
| `--delete` | 成功后删源 | 忽略 | 忽略 | 不适用 | 不适用 |

## 输出结果

- `.cbz` 默认与源电子书同目录；`--output-dir` 可改位置，`--flatten` 可平铺
- 目标已存在默认跳过；`--overwrite` 强制重做；输出先写临时包、校验通过才替换，校验失败不动原文件
- 0 字节、文件头损坏、小于 `--min-size` 的文件在预处理阶段跳过，日志里给出完整路径与原因
- 每个文件显示耗时，汇总显示成功 / 跳过 / 失败数量、各类失败原因与总耗时
- 失败文件不影响其他文件继续处理

## 退出码与 JSON 契约

退出码：`0` 全部成功（含全部跳过），`1` 有失败，`2` 参数或路径错误，`130` 用户中断。

`--json` / `--json-out` 的 `status` 字段取值：

| 模式 | `status` | 失败细分 |
| --- | --- | --- |
| 转换 | `ok` / `skip` / `fail` / `timeout` | `reason`：`drm` / `corrupt` / `verify` / `comicinfo` / `no_images` / `pages_empty` / `other` |
| 检查 | `ok` / `drm` / `invalid` / `noimg` / `timeout` / `fail` | `--json` 每文件一行，`--json-out` 写全量（含 spine / toc / summary） |
| 修改 | `modified` / `nochange` / `fail` | 失败原因在 `reason` |
| 试运行 | `will_skip` / `pending` | 每条记录带 `dry_run: true` |

每条记录共有字段：`source` / `status` / `target` / `reason` / `elapsed_sec`；转换模式另有 `series_source` / `number_source` / `volume_source` / `cover_source` / `dropped_small` / `dropped_filter` / `renamed`。

## 常见问题

**图片顺序乱了？**
优先按 OPF spine 顺序取图；源文件没有 OPF 或 spine 为空时按文件名自然排序。仍然不对的话，通常是源电子书内部图片命名不规范。

**封面丢了？**
部分文件的封面只由 OPF 元数据指向而不在 spine 中。程序会扫描文件名含 cover / front 的图片并补到首位；封面已在 spine 中则保持原顺序。文件名不含这些关键词时可能漏掉，改名后重转即可。

**转换后体积很小？**
双目录 mobi 默认只保留有内容的一份（优先 mobi8），避免两份图片重复。想保留 mobi7 就加 `--prefer mobi7`。

**某个文件卡住不动？**
默认 600 秒超时，可用 `--timeout 30` 更快跳过。超时文件计入失败，主流程继续处理后续文件。

**`--output-dir` 为什么保留了子目录？**
默认保留源目录的相对结构；想全部平铺就加 `--flatten`。

**支持 AZW / AZW3 / EPUB 吗？**
支持，四种输入格式走同一流程。EPUB 按 ZIP 容器安全解包，复用 OPF spine 顺序提取；加密 EPUB 无法读取，会跳过并提示先去 DRM。

**想先确认选页结果？**
`--pages` / `--img-edit` / `--rename` 都可以先加 `--dry-run` 预览，不写任何文件。

## 使用限制

- 不支持 DRM 加密的电子书。遇到此类文件会明确提示并跳过，不会生成空 CBZ；请先自行去除 DRM
- 超过 `--timeout` 的文件会被跳过并计入失败，晚到的转换结果不会写入目标；被阻塞的解包线程无法中途杀死，进程退出时直接丢弃，其占用的临时目录可能留在系统临时目录
- 动画 GIF 不支持逐帧编辑，会原样保留
- `--img-edit grayscale` 会把彩色图转为灰度后以 RGB 三通道等值保存，不会生成单通道灰度图

## 许可证

本项目使用 [GPL-3.0-only](./LICENSE) 许可。

第三方依赖：

- `mobi`（v0.4.1，Titusz Pan 维护版）：GPL-3.0-only
- `pillow`（可选，图片处理管线）：MIT-CMU
- `tqdm`（可选，进度条）：MIT / MPL-2.0 双许可
- `pyinstaller`（仅打包发布时使用）：GPL-2.0-or-later（含 bootloader 分发例外）

更新日志见 [CHANGELOG.md](CHANGELOG.md)。
