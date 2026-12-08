**Languages:** [中文](README.md) | [English](README_en.md) | [日本語](README_ja.md)

# manga-mobi2cbz

Convert DRM-free MOBI / AZW / AZW3 / EPUB manga ebooks into standard CBZ comic packages with one command. Works on single files or entire libraries, keeps the reading order, writes comic metadata, and runs cross-platform.

> **Note:** Only DRM-free files are supported. Store-encrypted ebooks cannot be parsed and will never be silently converted into empty CBZ files.

## Features

- **Batch conversion** — a single file, a directory (recursive), or a glob path; supports `.mobi` / `.azw` / `.azw3` / `.epub`
- **Correct reading order** — extracts images in EPUB OPF spine order, falling back to natural filename sorting when no OPF exists; `10.jpg` never sorts before `2.jpg`
- **Covers and duplicates** — inserts a missing cover; keeps one copy when the same volume exists in multiple formats; keeps only the populated copy of mobi7/mobi8 dual-directory ebooks
- **Comic metadata** — writes ComicInfo.xml by default (title, series, volume, writer, publisher, year, language, page count, summary, etc.) using only reliable sources — no guessing, no empty tags
- **Image controls** — EXIF auto-rotation, mirroring, grayscale, format conversion, quality, scaling, border trimming, EXIF stripping; double-page spread marks; small/extra image removal
- **Page selection** — convert, unpack, or repack only selected pages, by number or filter expression (`1-3,5,7-*`, `name=*_cover*`)
- **Several ways to look inside** — inspect metadata, structure, resolution, TOC, and DRM status without unpacking (`--inspect`); read-only image list (`--list-images`); extract only (`--unpack`); pack an unpacked directory back into CBZ (`--repack`)
- **Safe resume** — skips valid existing targets, reconverts when the source is newer or the target is damaged, and writes a temporary package that replaces the target only after verification
- **Batch friendly** — per-file timeout, failure categories, quiet / compact summary, logs, JSON output, and four UI languages
- **Automation friendly** — `--json` for machine-readable results, `--json-out` for detailed records; progress and hints go to stderr so JSON stays clean

## Quick start

### Install

**Option 1: standalone executable (no Python required)**

Download the package for your platform from [Releases](https://github.com/Tamwai/manga-mobi2cbz/releases):

- Windows: `manga-mobi2cbz-vX.Y.Z-windows-x64.exe` (or unzip the `.zip`)
- macOS / Linux: `manga-mobi2cbz-vX.Y.Z-<platform>-x64.tar.gz`, extract and run

Usage is identical to running from source — replace `python manga-mobi2cbz.py` in the examples below with the executable path:

```bash
manga-mobi2cbz.exe "D://ComicsLibrary"
```

**Option 2: run from source**

Requires Python 3.10+.

```bash
pip install mobi          # required
pip install pillow tqdm   # optional: image pipeline / progress bar (falls back gracefully)
```

### Convert a single file

```bash
python manga-mobi2cbz.py "D:\ComicsLibrary\Vol.01.mobi"
```

### Batch conversion

```bash
python manga-mobi2cbz.py "D:\ComicsLibrary"
```

Recursively finds all `.mobi` / `.azw` / `.azw3` / `.epub` files. Add `--top-only` for the top level only. Glob paths work too, e.g. `"D:\Comics\Vol*\*.epub"`, and `.` means the current directory.

### Dry-run preview

```bash
python manga-mobi2cbz.py "D:\ComicsLibrary" --dry-run
```

Only scans and prints the plan — no unpacking, packing, or output directories.

## Typical usage

### Output location

```bash
# Default: CBZ next to the source ebook
python manga-mobi2cbz.py "D:\ComicsLibrary"

# Custom directory: relative subdirectories are preserved
# Sample Series/001.mobi -> E:\CBZ_Output\Sample Series\001.cbz
python manga-mobi2cbz.py "D:\ComicsLibrary" --output-dir "E:\CBZ_Output"

# Flat: all CBZ files directly in the output directory
python manga-mobi2cbz.py "D:\ComicsLibrary" --output-dir "E:\CBZ_Output" --flatten
```

`--flatten` requires `--output-dir`. Flat mode skips same-name files unless `--overwrite` is given.

### Overwrite and resume policy

- Valid target already present → skipped (SKIP)
- Source newer than target, or target damaged → reconverted automatically
- Want to force a rebuild → `--overwrite`
- Delete the source after a successful conversion → `--delete` (never applied to failed or skipped files)

### Page selection and image filtering

```bash
# Only pages 1-3, 5, and 7 through the last page
python manga-mobi2cbz.py "Vol.01.mobi" --pages 1-3,5,7-*

# Select pages by filename (case-insensitive, * and ? are wildcards)
python manga-mobi2cbz.py "Vol.01.mobi" --pages "name=*_cover*"

# Drop images outside the OPF spine (ads, copyright pages, etc.)
python manga-mobi2cbz.py "Vol.01.mobi" --drop

# Drop small images, GIFs, or by resolution
python manga-mobi2cbz.py "Vol.01.mobi" --drop small=0.4,gif,res<200
```

Pages are 1-based. `--pages` locks the page set first, then `--drop` filters within it. Filter expressions use `,` for OR, `+` for AND, and a `-` prefix to exclude; `--list-images`, `--drop`, and `--pages` share the same vocabulary. If a filter leaves no images, that file is counted as failed and other files continue.

#### Filter word reference

The complete vocabulary shared by `--pages` / `--drop` / `--list-images`. Chinese and Japanese aliases (e.g. `封面` / `表紙`) and `[bracketed]` forms are also accepted.

| Category    | Word                                            | Meaning                                                                                 |
| ----------- | ----------------------------------------------- | --------------------------------------------------------------------------------------- |
| Disposition | `extra`                                         | Images outside the OPF spine                                                            |
| Mark        | `cover`                                         | Cover image (including auto-inserted)                                                   |
| Mark        | `double`                                        | Double-page spread mark                                                                 |
| Mark        | `animated`                                      | Animated GIF                                                                            |
| Mark        | `thumbnail` / `thumb`                           | Probable thumbnail                                                                      |
| Mark        | `overscale`                                     | Oversized page                                                                          |
| Mark        | `rotated_double`                                | Probable rotated spread                                                                 |
| Mark        | `anom`                                          | Anomalous-size marks (overscale and rotated spread)                                     |
| Mark        | `inferred`                                      | Inferred marks (rotated spread / thumbnail / cover insertion)                           |
| Mark        | `filter`                                        | Images dropped by filtering                                                             |
| Mark        | `append`                                        | Appended images                                                                         |
| Mark        | `drop`                                          | Images marked as dropped                                                                |
| Direction   | `landscape` / `portrait` / `square`             | Page orientation                                                                        |
| Color       | `gray` / `graya` / `rgb` / `rgba` / `index`     | Grayscale / gray+alpha / RGB / RGBA / indexed                                           |
| Depth       | `8bit` / `16bit` / `24bit` / `32bit`            | By bit depth                                                                            |
| Format      | `jpg` / `png` / `gif` / `webp` / `bmp` / `tiff` | By image format (`jpeg` equals `jpg`)                                                   |
| Param       | `small=X`                                       | Probable small image; X is a ratio (0 < X ≤ 1), default 0.5                             |
| Param       | `orient=X`                                      | EXIF-orientation anomalies; X = 1-8 for exact match, no value selects all               |
| Param       | `name=KEYWORD`                                  | Filename contains keyword; `*` / `?` act as wildcards                                   |
| Param       | `name==FILENAME`                                | Exact full-filename match (extension included)                                          |
| Param       | `res<n` / `res>n`                               | By resolution: `<` matches when either side is below N, `>` when either side is above N |
| Param       | `size<n` / `size>n`                             | By file size, with `b` / `k` / `m` / `g` suffixes (e.g. `size>1MB`)                     |

A `-` prefix negates a word (e.g. `-gif`); `off` / `no` / `0` / `false` / `none` disables filtering.

### Image processing, compression, and spread marks

```bash
# Auto-rotate pages with unusual EXIF orientation
python manga-mobi2cbz.py "Vol.01.cbz" --img-edit rotate

# Convert to JPEG, set width to 1200 px, strip EXIF (repeat as needed)
python manga-mobi2cbz.py "Vol.01.mobi" --img-edit format=jpeg --img-edit scale=1200w --img-edit strip

# Trim borders and compress a PNG-source library
python manga-mobi2cbz.py "D:\ComicsLibrary" --img-edit trim --compress 9

# Write double-page spread marks (width/height >= 2.0)
python manga-mobi2cbz.py "Vol.01.mobi" --double-page
```

`--img-edit` supports `rotate` / `flip` / `grayscale` / `format` / `quality` / `scale` / `trim` / `strip`, always applied in the order `rotate → flip → grayscale → format → quality → scale → trim → strip`, regardless of the order you type them. Repeating an operation with a different value is an error; the same value is ignored. It works in three places: before conversion output, before `--repack` packing, and in-place on an existing `.cbz`. Animated GIFs are left untouched.

ZIP packing is store-only by default because images are already compressed. `--compress 1-9` can shrink PNG-source manga substantially; JPEG sources benefit little.

### Metadata and filenames

```bash
# Override or add ComicInfo fields (repeatable, highest priority)
python manga-mobi2cbz.py "Vol.01.mobi" \
  --setinfo "Title=Sample Series" \
  --setinfo "Number=%number" \
  --setinfo "Summary=Vol. 1, First Edition"

# Edit an existing CBZ (unspecified fields keep their values)
python manga-mobi2cbz.py "Vol.01.cbz" --setinfo "Series=Sample Series"

# Rename output files with a template
python manga-mobi2cbz.py "D:\ComicsLibrary" --rename="%series [%03number]"

# Skip ComicInfo.xml entirely
python manga-mobi2cbz.py "Vol.01.mobi" --no-comicinfo
```

`--setinfo` field names must be standard ComicInfo fields; unknown fields are warned and ignored. Values can be literal text or placeholders: `%series` / `%number` / `%volume` / `%title` / `%writer` / `%publisher` / `%date` / `%language` / `%description` / `%filename` / `%leftN` / `%rightN` / `%subN_M` / `%03number`. `Manga` must be set explicitly to `Unknown` / `No` / `Yes` / `YesAndRightToLeft`.

`--rename` without a value uses the default template: series name plus an automatic volume/chapter marker (`[Vol.x]` / `[Ch.x]` / `[Vol.x][Ch.x]` / `[x]`, connected chapters `話005-006` → `[Ch.5-6]`). Preview with `--dry-run` first. `%description` can be long — pair it with `%subN_M` to take a slice.

### Inspection modes

```bash
# Sample one book's metadata / structure / images / resolution / DRM / TOC
python manga-mobi2cbz.py "D:\ComicsLibrary" --inspect

# Inspect all books and list images matching a filter
python manga-mobi2cbz.py "D:\ComicsLibrary" --inspect all,small=0.6

# Read-only image list (No. / name / dimensions / size / orientation / marks + stats)
python manga-mobi2cbz.py "Vol.01.mobi" --list-images
python manga-mobi2cbz.py "Vol.01.cbz" --list-images "jpeg,size>1MB"

# Extract only, into a <name>_<ext> directory beside the source
python manga-mobi2cbz.py "Vol.01.mobi" --unpack

# Pack an unpacked directory back into a CBZ (vol_cbz/ -> vol.cbz)
python manga-mobi2cbz.py "vol_cbz" --repack
python manga-mobi2cbz.py "D:\ComicsLibrary" --repack
```

`--inspect` samples one ebook by default; `--inspect all` checks every file. A DRM marker is informational — if images can still be extracted the book is reported as readable with a `drm` marker. Inspection and listing modes never write a CBZ. `--unpack` preserves the full mobi structure; `--repack` carries over the directory's ComicInfo.xml or generates a basic one.

### Automation integration

```bash
# One compact JSON line on stdout; human-readable hints on stderr
python manga-mobi2cbz.py "D:\ComicsLibrary" --json

# Write detailed results to a JSON file (auto-named if omitted)
python manga-mobi2cbz.py "D:\ComicsLibrary" --json-out result.json

# Large batches: quiet, compact summary, log file, no progress bar
python manga-mobi2cbz.py "D:\ComicsLibrary" --quiet --short-summary --log convert.log --no-progress
```

`--log` without a filename creates `manga-mobi2cbz_YYYYMMDD_HHMMSS.log`. Every output line has a timestamp, consistent in console and log. With `2>&1` the progress bar can mix into JSON — add `--no-progress`. Use `--language auto|zh-CN|zh-TW|ja|en` for the UI language, `--no-color` to disable ANSI colors, and `--debug` for debug logs.

## Parameter reference

### Input and file selection

| Parameter                     | Description                                                                                                      |
| ----------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| `target`                      | Required. An ebook file, a directory of ebooks, or a glob path with `*` / `?`; use `.` for the current directory |
| `--top-only`                  | Only files directly in the target directory, no recursion                                                        |
| `--min-size BYTES`            | Filter out ebooks smaller than this many bytes; default 1000 without a number, `0` disables                      |
| `--ext-priority EXTS`         | Which format to keep for same-name files; comma-separated high to low, default `azw3`                            |
| `--prefer auto\|mobi7\|mobi8` | Which copy of a dual-directory mobi to keep; default `auto` (mobi8 first, falls back to mobi7)                   |
| `--delete`                    | Delete the source ebook after a successful conversion (default: keep)                                            |
| `--overwrite`                 | Force regeneration when the target CBZ exists                                                                    |
| `--timeout SECONDS`           | Per-file timeout, default 600; `0` = no limit                                                                    |
| `--output-dir DIR`            | Output directory (auto-created), preserves relative subdirectories by default                                    |
| `--flatten`                   | Requires `--output-dir`; flattens all CBZ files into the output root                                             |

### Images and pages

| Parameter               | Description                                                                                                     |
| ----------------------- | --------------------------------------------------------------------------------------------------------------- |
| `--pages PAGES`         | Select pages: `5`, `1-3`, `7-*`, comma-mixed; filter words also accepted                                        |
| `--drop [EXPR]`         | Drop extra images or filter by condition; no value = `--drop extra`; repeatable (OR)                            |
| `--img-edit EDIT`       | Image pipeline, repeatable: `rotate` / `flip` / `grayscale` / `format` / `quality` / `scale` / `trim` / `strip` |
| `--compress LEVEL`      | ZIP compression 0-9; default 0 (store-only)                                                                     |
| `--double-page [VALUE]` | Spread detection, threshold 2.0 by default; `off` / `no` / `0` disables                                         |

### Metadata and naming

| Parameter               | Description                                        |
| ----------------------- | -------------------------------------------------- |
| `--no-comicinfo`        | Do not write ComicInfo.xml                         |
| `--setinfo FIELD=VALUE` | Override / add a ComicInfo field, repeatable       |
| `--rename[=TEMPLATE]`   | Rename the output CBZ; no value = default template |
| `--language LANG`       | `auto` / `zh-CN` / `zh-TW` / `ja` / `en`           |
| `--no-color`            | Disable ANSI colors                                |

### Inspection and modes

| Parameter                   | Description                                                        |
| --------------------------- | ------------------------------------------------------------------ |
| `--inspect [MODE][,FILTER]` | Inspect mode: `sample` (default) or `all`, with an optional filter |
| `--inspect-all`             | Same as `--inspect all`                                            |
| `--list-images [FILTER]`    | Read-only image list with an optional filter                       |
| `--unpack`                  | Extract only, no conversion                                        |
| `--repack`                  | Pack `_cbz` unpacked directories back into CBZ                     |
| `--dry-run`                 | Preview only, no writes                                            |

### Runtime control

| Parameter                  | Description                                                             |
| -------------------------- | ----------------------------------------------------------------------- |
| `--quiet`                  | Show only errors and the final summary                                  |
| `--short-summary`          | Show counts only for successes / skips; failures always list full paths |
| `--log [FILE]`             | Append all output to a log file; auto-named if omitted                  |
| `--json`                   | One compact JSON line on stdout                                         |
| `--json-out [FILE]`        | Write structured results to a JSON file; auto-named if omitted          |
| `--progress auto\|on\|off` | Progress bar policy, default `off`; written to stderr, not the log      |
| `--no-progress`            | Same as `--progress off`                                                |
| `--debug`                  | Debug logs to stderr                                                    |
| `--version`                | Show the version number                                                 |

Compatibility aliases: `--drop-extra` equals `--drop extra`, `--drop-small` equals `--drop small`.

## Parameter effectiveness matrix

Parameters that do not apply to a mode are silently ignored.

| Parameter        | mobi→cbz conversion          | `--unpack`           | `--list-images`                              | `--repack`                         | CBZ in-place fix        |
| ---------------- | ---------------------------- | -------------------- | -------------------------------------------- | ---------------------------------- | ----------------------- |
| `--img-edit`     | Applied before output        | Ignored              | Ignored                                      | Applied before writing images      | In-place re-encode      |
| `--drop`         | Filter / drop                | Ignored              | Ignored (use FILTER for read-only filtering) | Ignored                            | Ignored                 |
| `--pages`        | Selected pages only          | Keeps selected pages | Ignored                                      | Packs selected pages               | Selected pages only     |
| `--double-page`  | Writes DoublePage marks      | Ignored              | Ignored                                      | Existing marks kept with ComicInfo | Ignored                 |
| `--rename`       | Renames output               | Ignored              | Ignored                                      | Not applicable                     | In-place rename         |
| `--setinfo`      | ComicInfo override           | Ignored              | Ignored                                      | Override / generate ComicInfo      | In-place ComicInfo edit |
| `--no-comicinfo` | Not generated                | Ignored              | Ignored                                      | ComicInfo not carried back         | Ignored                 |
| `--delete`       | Deletes source after success | Ignored              | Ignored                                      | Not applicable                     | Not applicable          |

## Output

- The `.cbz` goes next to the source by default; `--output-dir` changes the location and `--flatten` flattens it
- Existing targets are skipped; `--overwrite` forces a rebuild; a temporary package replaces the target only after verification, so a failed check leaves the old file intact
- Empty, corrupt-header, or undersized ebooks are skipped during precheck with full paths and reasons logged
- Per-file and total elapsed times are shown, along with success / skip / fail counts and failure categories
- A failed file never blocks the rest of the batch

## Exit codes and JSON contract

Exit codes: `0` all successful (including all skipped), `1` some failures, `2` invalid arguments or path, `130` interrupted by the user.

`status` values in `--json` / `--json-out`:

| Mode         | `status`                                                | Failure detail                                                                                   |
| ------------ | ------------------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| Conversion   | `ok` / `skip` / `fail` / `timeout`                      | `reason`: `drm` / `corrupt` / `verify` / `comicinfo` / `no_images` / `pages_empty` / `other`     |
| Inspection   | `ok` / `drm` / `invalid` / `noimg` / `timeout` / `fail` | `--json` prints one slim line per file; `--json-out` writes full records (spine / toc / summary) |
| Modification | `modified` / `nochange` / `fail`                        | Failure reason in `reason`                                                                       |
| Dry run      | `will_skip` / `pending`                                 | Every record carries `dry_run: true`                                                             |

Common record fields: `source` / `status` / `target` / `reason` / `elapsed_sec`. Conversion records also include `series_source` / `number_source` / `volume_source` / `cover_source` / `dropped_small` / `dropped_filter` / `renamed`.

## FAQ

**The image order is wrong.**
Images are extracted in OPF spine order first, with natural filename sorting as a fallback. If it is still wrong, the source ebook's internal image names are likely inconsistent.

**The cover is missing.**
Some ebooks reference the cover only in OPF metadata, not in the spine. The tool scans for filenames containing cover / front and inserts one at the front; if the cover is already in the spine, the original order is kept. Rename the image and reconvert if keywords are absent.

**The output is very small.**
Dual-directory mobi keeps only the populated copy (mobi8 first). Use `--prefer mobi7` to force the other copy.

**A file seems stuck.**
The default per-file timeout is 600 seconds; use `--timeout 30` to skip sooner. Timed-out files are counted as failed while the rest of the batch continues.

**Why does `--output-dir` keep subdirectories?**
Relative subdirectories are preserved by default. Add `--flatten` to put everything in one directory.

**Are AZW / AZW3 / EPUB supported?**
Yes, all four input formats share the same pipeline. EPUB is unpacked safely as a ZIP container and uses OPF spine ordering. Encrypted EPUBs are skipped with a hint to remove DRM first.

**How do I preview a page selection?**
Add `--dry-run` to `--pages`, `--img-edit`, or `--rename` — nothing is written.

## Limitations

- DRM-encrypted ebooks are unsupported. They are reported and skipped; remove DRM yourself before converting
- A file exceeding `--timeout` is skipped and counted as failed, and late results never write to the target. Temporary directories created during unpacking are reclaimed by the program itself; any directory that could not be deleted immediately due to file locks is removed automatically on the next start
- Animated GIFs are not edited frame by frame and are kept as-is
- `--img-edit grayscale` converts to grayscale and saves as RGB with equal channels, not as a single-channel grayscale image

## License

This project is licensed under [GPL-3.0-only](./LICENSE).

Third-party dependencies:

- `mobi` (v0.4.1, maintained by Titusz Pan): GPL-3.0-only
- `pillow` (optional, image pipeline): MIT-CMU
- `tqdm` (optional, progress bar): dual-licensed MIT / MPL-2.0
- `pyinstaller` (packaging only): GPL-2.0-or-later (with bootloader distribution exception)

See [CHANGELOG_en.md](CHANGELOG_en.md) for the changelog.
