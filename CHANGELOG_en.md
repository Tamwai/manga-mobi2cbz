# Changelog

Only user-visible changes are recorded here. For older history, see the [Git commit log](https://github.com/Tamwai/manga-mobi2cbz/commits/main).

## [3.7.0] - 2026-12-08

### Changed

- An empty page selection no longer aborts the whole batch: that file is counted as failed, other files continue, and the summary and JSON are emitted normally
- Per-file timeouts now use a discardable background thread: the process no longer waits on a stuck unpacking task at exit, and late results never write to the target

### Fixed

- ComicInfo.xml page image references are updated after in-place format conversion
- `--unpack` no longer leaves temporary extraction directories behind for mobi files
- Output renaming avoids reserved Windows names (CON, NUL, COM1, etc.)
- Partially written ebook header metadata no longer causes already-parsed title and author values to be lost
- Concurrent instances no longer overwrite each other's temporary files

### Documentation

- Trilingual READMEs reorganized around user tasks: install, convert, adjust, inspect, and automate
- Trilingual changelogs now record only user-visible changes

## [3.6.5] - 2026-12-08

### Fixed

- License declarations unified to GPL-3.0-only across all files

### Documentation

- Added the third-party dependency license list

## [3.6.4] - 2026-10-24

### Fixed

- Out-of-bounds resource references inside ebooks no longer read files outside the extraction directory
- Failed `--unpack` runs no longer leave partial directories or remove existing user directories
- Dry-run and real unpacking now plan the same target directories

## [3.6.3] - 2026-09-24

### Fixed

- `--unpack` combined with `--pages small` no longer ignores the filter

## [3.6.2] - 2026-09-15

### Added

- A parameter / mode effectiveness matrix in the documentation

### Fixed

- `--pages small` failing on unpack and repack paths
- `--unpack` selecting or removing pages across mobi7 / mobi8 directories
- `--repack` failing when the output directory does not exist
- Crash when trimming borders on extremely small images
- CBZ modification failures in mixed-input runs not counted in the exit code
- `--help` / `--version` being blocked when `mobi` is missing
- Documentation promising unimplemented image operations

## [3.6.1] - 2026-09-07

### Fixed

- `--pages` filter word `small` not working
- `--delete` possibly removing the source after a conversion timeout
- Pure CBZ modification failures still returning exit code 0
- Missing error text during in-place CBZ fixes
- Preview errors being silently ignored

## [3.6.0] - 2026-09-05

### Added

- `--pages`: process only selected pages, with ranges, filter words, and glob filename matching
- `--img-edit`: rotation, mirroring, grayscale, format conversion, quality, scaling, border trimming, EXIF stripping
- `--drop` can be repeated; repeated conditions are combined with OR
- `--unpack` supports `--output-dir`
- `--list-images` adds orientation-anomaly marks and filtering
- `--inspect` summary reports the number of orientation-anomalous pages

### Fixed

- EXIF orientation read errors on big-endian TIFF images

## [3.5.4] - 2026-09-04

### Fixed

- `--dry-run` not taking effect in `--unpack` and `--repack` modes

## [3.5.3] - 2026-09-02

### Fixed

- Wrong exit code for invalid `--list-images` filter expressions
- Incorrect DRM flag offset

## [3.5.0] - 2026-08-28

### Added

- `-` prefix for excluding conditions in filter expressions
- `--repack` shows the pending list before running and hints when `--rename` is ignored

## [3.4.0] - 2026-08-26

### Changed

- Defined exit codes: 0 success, 1 failures, 2 argument errors
- `--inspect --json` includes an image-format distribution field

## [3.3.0] - 2026-08-25

### Added

- Image list summaries for format, orientation, and size ranges

## [3.2.0] - 2026-08-24

### Changed

- Small-image detection uses area, with one consistent rule for listing, preview, and dropping
- Inferred marks unified as `[inferred]`

## [3.1.0] - 2026-08-24

### Added

- `--repack`: pack unpacked directories back into CBZ
- `--list-images` / `--drop`: four-language filter aliases, filename filtering, and disposition filters
- `--setinfo` shows field changes before applying them

### Fixed

- Unpack directory name colliding with the source file
- Drive-relative path escape protection when extracting ZIP files
